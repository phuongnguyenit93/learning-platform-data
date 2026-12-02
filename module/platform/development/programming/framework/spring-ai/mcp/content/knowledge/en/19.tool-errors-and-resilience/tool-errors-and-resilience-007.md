# Xử lý kết quả không xác định khi mất kết nối sau khi gửi yêu cầu

## 1. Bài toán: không nhận được phản hồi có nghĩa là chưa thực thi?

Trong ứng dụng **Spring AI MCP**, một `ChatClient` có thể sử dụng công cụ từ **MCP Server** để đọc dữ liệu, lập đơn hàng hoặc thực hiện một hành động nghiệp vụ. Giả sử người dùng đã xác nhận hủy đơn `A123`; mô hình đề xuất gọi tool `cancel_order` và MCP Client gửi request `tools/call`. Ngay sau đó, kết nối HTTP bị ngắt hoặc tiến trình MCP Server STDIO đột ngột mất liên lạc.

MCP Host chỉ quan sát được một điều: **chưa nhận được kết quả cuối đáng tin cậy**. Nó không thể tự kết luận rằng đơn đã bị hủy, cũng không thể khẳng định lệnh chưa chạy.

Thực tế có ít nhất ba khả năng:

- Request chưa đến MCP Server; không có hành động nào xảy ra.
- Server đã nhận và đang xử lý; hành động có thể hoàn tất sau khi host timeout.
- Server đã ghi thay đổi vào database hoặc gọi dịch vụ bên ngoài thành công, nhưng response bị mất trên đường trở về.

Nếu host tự động gọi `cancel_order` thêm lần nữa khi gặp timeout, người dùng có thể bị **tạo hai phiếu hoàn tiền**, **gửi hai đơn giao hàng**, **đặt vé hai lần** hoặc **thực hiện hai lần một hành động không có tính idempotent**. Ngược lại, nếu host xem timeout là thất bại chắc chắn và báo “đơn chưa hủy”, câu trả lời cũng có thể sai.

Bài học thuộc chương **Xử lý lỗi và tăng độ tin cậy khi gọi công cụ** của module **SPRING_AI_MCP**. Trọng tâm là **kết quả không xác định (unknown outcome)** sau khi request đã hoặc có thể đã được gửi, cách **đối soát trạng thái**, áp dụng **idempotency** và đưa câu trả lời trung thực về `ChatClient`.

### Mục tiêu

Sau bài học, bạn có thể:

1. Phân biệt request chưa gửi, request đã gửi, server đã nhận, nghiệp vụ đã commit và client đã nhận kết quả.
2. Hiểu vì sao TCP/HTTP disconnect, timeout, mất SSE hoặc STDIO crash **không chứng minh** tác vụ ghi chưa được thực thi.
3. Phân loại lỗi thành `SUCCESS`, `DEFINITIVE_FAILURE`, `IN_PROGRESS` và `UNKNOWN` ở **góc nhìn của host**.
4. Quyết định khi nào có thể retry tool chỉ đọc, khi nào cần **operation ID/idempotency key** và khi nào phải dừng.
5. Thiết kế một MCP tool chỉ đọc để đối soát trạng thái sau khi kết nối phục hồi.
6. Phân biệt resumption của Streamable HTTP/SSE với bảo đảm nghiệp vụ “chỉ thực thi một lần”.
7. Xây kịch bản Spring service, database và ma trận test cho hành động có tác dụng phụ.
8. Giữ quyền kiểm soát ở host/backend, không để LLM tự đoán kết quả hay tự retry không giới hạn.

## 2. Một request có nhiều mốc, mỗi mốc cho biết một điều khác nhau

### 2.1. Vòng đời điển hình

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant H as ChatClient / Host
    participant C as MCP Client
    participant N as HTTP hoặc STDIO transport
    participant S as MCP Server
    participant B as Spring Service / Database
    U->>H: Xác nhận yêu cầu hủy đơn A123
    H->>H: Kiểm tra quyền, confirmation và operation key
    H->>C: Yêu cầu gọi cancel_order
    C->>N: JSON-RPC tools/call
    N->>S: Chuyển request
    S->>B: Kiểm tra và thực thi
    B-->>S: COMMIT thành công
    S-->>N: Tool result SUCCEEDED
    N--xC: Kết nối ngắt / response bị mất
    C-->>H: Timeout hoặc transport exception
    H->>H: Đánh dấu UNKNOWN, không retry mù quáng
    H->>C: Reconnect, gọi get_operation_status
    C->>S: tools/call read-only
    S->>B: Tra operation đã lưu bền
    B-->>S: SUCCEEDED
    S-->>C: Kết quả đối soát
    C-->>H: Trạng thái SUCCEEDED đã xác minh
    H-->>U: Đơn A123 đã được hủy
```

Sơ đồ mô tả **một kịch bản có commit thành công nhưng response mất**. Kịch bản thực tế còn có thể ngắt kết nối trước khi server nhận request, trong khi service đang chạy hoặc trước commit.

### 2.2. Năm mốc cần tách biệt

| Mốc | Quan sát được gì? | Chứng minh điều gì? | Chưa thể chứng minh |
|---|---|---|---|
| **1. Host tạo lệnh** | Có yêu cầu trong ứng dụng | Người dùng/host dự định thao tác | Request đã ra mạng |
| **2. Client gửi request** | Ghi nhận thao tác write/send | Client đã cố gửi | Server nhận đủ và thực thi |
| **3. Server nhận JSON-RPC** | Có log/correlation phía server | Request tới server | Tool đã hoàn tất |
| **4. Backend commit** | Trạng thái DB/operation bền vững | Tác dụng nghiệp vụ đã xảy ra theo phạm vi xác minh | Client đã nhận được response |
| **5. Client nhận response hoàn chỉnh** | JSON-RPC result, tool result và đối chiếu đúng ID | Có thể diễn giải kết quả đã trả | Kết quả có đúng quyền/ngữ nghĩa nếu chưa validate |

Không nên đồng nhất **đã gửi qua socket** với **đã nhận**, hoặc **đã nhận HTTP status** với **đã hoàn tất nghiệp vụ**.

### 2.3. Trạng thái ở host là mức độ hiểu biết, không luôn là trạng thái ở server

Nếu host timeout:

```text
Host observation: UNKNOWN
Server reality:   NOT_RECEIVED | RUNNING | SUCCEEDED | FAILED
```

`UNKNOWN` là trạng thái **nhận thức của client/host** khi thiếu bằng chứng, không nhất thiết là giá trị được lưu trong database. Một server có thể đã lưu `SUCCEEDED` trong khi host vẫn đánh dấu `UNKNOWN` cho tới khi đối soát.

Tương tự, `IN_PROGRESS` phải dựa trên bản ghi operation có thật hoặc thông tin đáng tin, không chỉ dựa trên việc mô hình “nghĩ tool đang chạy”.

## 3. Phân biệt các lớp lỗi của Spring AI MCP

### 3.1. Bốn lớp kết quả

Một MCP call có thể trải qua:

1. **Transport:** kết nối HTTP, SSE, TCP hoặc stdin/stdout còn hoạt động không?
2. **JSON-RPC:** request/response có khớp `id` và `method`, có `result` hay `error`?
3. **MCP tool execution:** `tools/call` có `isError`, `content` hoặc `structuredContent` nào?
4. **Nghiệp vụ:** có lệnh ghi thật đã commit, bị từ chối, còn chờ hay chưa biết?

Cần log và xử lý độc lập từng tầng:

| Quan sát | Điều có thể kết luận | Điều **không** được kết luận |
|---|---|---|
| Không thể kết nối trước khi bắt đầu gửi, có bằng chứng request chưa được chuyển | Lần thử cụ thể chưa thực hiện ở server | Toàn bộ workflow chưa từng có lệnh trước đó |
| Timeout sau khi gọi send/POST | Chưa có phản hồi hoàn chỉnh | Server chưa nhận hoặc chưa commit |
| HTTP `202 Accepted` trong quy trình transport phù hợp | HTTP request đã được chấp nhận theo ngữ nghĩa tầng transport | Tool ghi đã hoàn tất |
| HTTP `200` có response JSON-RPC đầy đủ | Có response HTTP/JSON-RPC để kiểm tra tiếp | Mọi thao tác nghiệp vụ thành công |
| JSON-RPC `error` | Có lỗi giao thức/xử lý request theo nội dung phản hồi | Mọi tác dụng phụ trước lỗi đã được rollback |
| MCP tool result `isError=true` | Server báo tool thất bại ở cấp thực thi | Có chắc transaction chưa xảy ra không |
| Payload nghiệp vụ `operationStatus=SUCCEEDED` có nguồn tin cậy | Có bằng chứng trạng thái đã xác minh | Quyền người dùng khác cũng được xem operation |
| Không nhận được final response | Kết quả hiện **UNKNOWN** với host | Lệnh thất bại chắc chắn |

Một lỗi có thể được báo ở tầng khác tùy cách server/SDK xử lý. Không giả định **mọi exception Java** tự chuyển thành `isError=true`, và không suy ra một HTTP `5xx` luôn có nghĩa database chưa commit.

### 3.2. Một request MCP minh họa

```json
{
  "jsonrpc": "2.0",
  "id": 42,
  "method": "tools/call",
  "params": {
    "name": "cancel_order",
    "arguments": {
      "orderId": "A123"
    }
  }
}
```

Đây là **payload giao thức minh họa**. JSON-RPC `id: 42` giúp ghép request-response trên kênh MCP. Nó **không phải** một idempotency key toàn nghiệp vụ, không nhất thiết tồn tại sau reconnect và không được coi là proof người dùng đã xác nhận hủy.

Nếu response trở lại thành công:

```json
{
  "jsonrpc": "2.0",
  "id": 42,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"operationId\":\"op-8d2\",\"state\":\"SUCCEEDED\",\"orderId\":\"A123\"}"
      }
    ],
    "isError": false
  }
}
```

Một số phiên bản MCP còn hỗ trợ `structuredContent`. Không giả định mọi SDK đều đóng gói dữ liệu nghiệp vụ trong chuỗi text JSON như trên; client phải giải mã theo hợp đồng thực tế. Nếu response bị mất thì ngay cả `operationId` nằm **chỉ trong response** cũng bị mất theo. Vì vậy cần **một khóa do host biết trước khi gửi**.

### 3.3. Các ID không được hoán đổi

| ID | Nguồn | Mục đích |
|---|---|---|
| Tool name | MCP Server | Xác định capability |
| JSON-RPC request `id` | MCP Client | Ghép request/response |
| Tool call ID của model | LLM provider/framework | Ghép kết quả tool với đề xuất của mô hình |
| MCP session ID | Transport/SDK nếu hỗ trợ | Quản lý phiên |
| Trace ID | Hệ thống quan sát | Nối log/span |
| **Business operation ID** | Ứng dụng/backend | Tra trạng thái của tác vụ đã tạo |
| **Idempotency key** | Host/gateway đáng tin, trước khi gửi | Nhận diện cùng một ý định thao tác qua nhiều lần thử |

MCP session ID và JSON-RPC request `id` **không mặc định** cung cấp idempotency cho backend. Nếu reconnect tạo phiên mới, ứng dụng vẫn phải biết **operation identity** để đối soát.

## 4. Phân loại hành động trước khi quyết định retry

### 4.1. Read-only, idempotent và non-idempotent là ba thuộc tính khác nhau

- **Read-only:** lời gọi được thiết kế để không thay đổi trạng thái nghiệp vụ, ví dụ `get_order_status`. Có thể có log, metrics hoặc tải backend, nhưng không tạo giao dịch nghiệp vụ.
- **Idempotent:** gọi cùng thao tác với cùng khóa/phạm vi nhiều lần có tác dụng cuối tương đương **một lần**. Một lệnh cập nhật có kiểm soát có thể idempotent dù có ghi.
- **Non-idempotent:** gọi lại có thể tạo thêm tác dụng, ví dụ `create_payment`, `issue_refund` hoặc `send_package` nếu backend không chống trùng.

Tên tool không chứng minh các thuộc tính này. Tool tên `preview_invoice` có thể ghi bản nháp; tool `set_flag` có thể idempotent hoặc không, tùy triển khai. **Host phải dựa trên hợp đồng đã được duyệt và hành vi backend**, không dựa vào suy đoán từ tên/description của model.

### 4.2. Ma trận quyết định retry

| Tình huống | Tool chỉ đọc | Tool ghi có idempotency đã xác minh | Tool ghi không có chống trùng |
|---|---|---|---|
| Chưa gửi request (bằng chứng chắc chắn) | Có thể gửi lần đầu | Có thể gửi lần đầu | Có thể gửi lần đầu |
| Timeout sau khi gửi | Có thể retry trong giới hạn | Đối soát trước; retry cùng key theo hợp đồng | **Không tự retry** |
| Server báo đang xử lý | Chờ/đọc lại trạng thái nếu có | Poll trạng thái, không tạo lệnh mới | Không tạo lệnh mới |
| Server xác nhận `SUCCEEDED` | Không cần retry | Không retry | Không retry |
| Server xác nhận `REJECTED` trước thực thi | Sửa nguyên nhân, xin lại phê duyệt khi cần | Chỉ lệnh mới nếu hợp lệ | Chỉ lệnh mới nếu hợp lệ |
| HTTP 401/403 | Sửa authentication/authorization | Không tự nâng quyền | Không retry bằng tài khoản mạnh hơn |
| Sai tham số/schema | Sửa tham số | Không retry cùng payload sai | Không retry cùng payload sai |
| Không có cách đối soát | Có thể xem lại dữ liệu đọc | Cần xét bảo đảm thật của idem backend | **UNKNOWN + xử lý thủ công/điều tra** |

**Không lấy phép đo độ trễ làm bằng chứng an toàn:** “request timeout sau 50 ms chắc chưa chạy” là suy đoán. Một transaction có thể commit trong khoảng thời gian đó.

### 4.3. Khi nào có thể xác định chắc chắn request chưa gửi?

Chỉ khi adapter/transport có bằng chứng rõ request chưa được chuyển ra kênh mạng/tiến trình và không có lần thử trước. Ví dụ một bước xác thực cục bộ chặn trước lời gọi MCP có thể tạo trạng thái `NOT_SENT`.

Ngược lại, lỗi `IOException` sau khi hàm gửi bắt đầu **không đủ** để khẳng định không byte nào đã rời client. Một socket write có thể chỉ gửi một phần, và server có thể đã nhận request hợp lệ; với HTTP, proxy cũng có thể đã chuyển yêu cầu dù client không nhận được ACK.

Khi không có bằng chứng chắc, **ưu tiên phân loại UNKNOWN** thay vì tự tuyên bố `NOT_SENT`.

## 5. Thiết kế idempotency key an toàn ngay từ MCP Host

### 5.1. Khóa phải có trước lần thử đầu tiên

Trước khi host gửi một lệnh ghi, nó tạo hoặc lấy từ workflow **một định danh ổn định**:

```text
Intent: hủy đơn A123 cho actor alpha/alice
Operation key: cmd-2026-11-28-f3c1
Payload fingerprint: HASH(cancel_order, A123, expectedVersion=7)
Authorization scope: tenant alpha, subject alice
State at host: PREPARED
```

Khi timeout, host giữ key đó để đối soát hoặc gửi lại **đúng cùng một ý định**. Không sinh key mới cho mỗi lần retry: key mới sẽ khiến backend coi là lệnh mới.

Idempotency key **không nên do LLM tự đặt** thông qua tham số tự do. Host/gateway nên tạo key, ràng buộc nó với actor, tenant, action và payload đã kiểm chứng. Nếu SDK buộc truyền key qua tool arguments, gateway phải ghi đè/kiểm tra bằng trusted context, không coi string từ mô hình là chứng cứ.

### 5.2. Cùng key, khác payload phải bị từ chối

| Lần gọi | Key | Nội dung nghiệp vụ | Server |
|---|---|---|---|
| 1 | `cmd-f3c1` | Hủy `A123`, expectedVersion `7` | Tạo hoặc tìm operation |
| 2 | `cmd-f3c1` | Hủy `A123`, expectedVersion `7` | Trả cùng trạng thái, không tạo hành động mới |
| 3 | `cmd-f3c1` | Hủy `A124` | **Từ chối xung đột** |
| 4 | `cmd-NEW` | Hủy `A123` | Ý định mới; chỉ cho phép theo chính sách, không phải retry của lệnh 1 |

Phía server nên có **unique constraint** cho bộ khóa gồm tenant/actor hoặc phạm vi được duyệt, loại operation và idempotency key. Nên so sánh **payload fingerprint** trước khi trả kết quả cache. Không bao giờ dùng key của tenant khác để đọc kết quả một operation.

### 5.3. Mối quan hệ giữa idempotency và quyền

Một key hợp lệ không đồng nghĩa người gọi có quyền. Mỗi lần truy vấn/tiếp tục cần:

1. Xác thực actor từ kênh đáng tin.
2. Kiểm tra tenant/ownership/quyền xem operation và đối tượng nghiệp vụ.
3. Xác nhận key thuộc cùng actor và cùng intent.
4. Với lệnh ghi, bảo đảm xác nhận người dùng đúng phạm vi, không dựa vào `confirmed=true` do LLM tạo.
5. Kiểm tra điều kiện trạng thái và business invariants.
6. Chỉ sau đó mới trả trạng thái hoặc thực thi.

Kẻ tấn công đoán được `operationId` hay `idempotencyKey` **không được phép** đọc operation thuộc tenant khác.

### 5.4. Không nhầm “không tạo trùng” với “đúng một lần ở mọi hệ thống”

Unique constraint trong database của MCP Server chỉ bảo đảm một phần. Nếu service còn gọi cổng thanh toán hoặc API đối tác, có thể xảy ra:

```text
DB lưu PENDING
→ Gửi hoàn tiền sang provider
→ Provider hoàn tiền thành công
→ Response mất
→ Server chưa kịp ghi SUCCEEDED
```

Nếu provider **không hỗ trợ idempotency hoặc API đối soát**, server chưa có đủ bằng chứng để retry an toàn. Một bảng operation nội bộ không tự làm hiệu ứng bên ngoài trở thành exactly-once. Hãy ưu tiên truyền key xuyên tới provider nếu được hỗ trợ, hoặc có nghiệp vụ tra trạng thái/đối chiếu từ provider.

## 6. Đối soát trạng thái: công cụ đọc là mắt xích bắt buộc

### 6.1. Thiết kế hai capability tách biệt

Một workflow ghi đáng tin thường gồm:

- `request_cancel_order`: yêu cầu thay đổi; cần quyền ghi và xác nhận.
- `get_operation_status`: đọc trạng thái operation; không thực thi lại hành động, chỉ trả bằng chứng hiện có.

Ví dụ kết quả cho `get_operation_status`:

```json
{
  "operationId": "op-8d2",
  "requestKey": "cmd-f3c1",
  "operationType": "CANCEL_ORDER",
  "orderId": "A123",
  "state": "SUCCEEDED",
  "version": 3,
  "lastUpdatedAt": "2026-11-28T10:00:00Z",
  "details": "Order state is CANCELLED"
}
```

Đây là **hợp đồng nghiệp vụ tự thiết kế**, không phải kiểu dữ liệu bắt buộc của MCP. `lastUpdatedAt` phải lấy từ dữ liệu đã lưu; không tạo thời điểm giả chỉ để hiển thị. Không trả metadata riêng tư nếu actor chưa được xác thực và cấp quyền.

### 6.2. Trạng thái operation có thể dùng

| Trạng thái server | Ý nghĩa | Hành động host |
|---|---|---|
| `ACCEPTED` | Đã ghi nhận ý định hợp lệ | Thăm dò trạng thái theo deadline/giới hạn |
| `RUNNING` | Đang xử lý | Tiếp tục chờ hoặc trả thông báo đang xử lý |
| `SUCCEEDED` | Tác dụng đã được xác minh theo hợp đồng | Trả kết quả thành công, không gửi lại |
| `REJECTED` | Từ chối rõ ràng trước khi thực hiện | Nêu lý do phù hợp; lệnh mới cần hợp lệ |
| `FAILED_NO_EFFECT` | Có bằng chứng chắc không có tác dụng | Có thể lập yêu cầu mới nếu chính sách cho phép |
| `FAILED_EFFECT_UNKNOWN` | Không chứng minh được trạng thái bên ngoài | Dừng tự retry, đối soát/manual review |
| `NOT_FOUND` | Không thấy operation theo phạm vi được phép | **Chưa đủ** để kết luận lần gửi trước không chạy nếu có replication lag/TTL/sai lookup |

Tập trạng thái là **đề xuất thiết kế**, không phải enum chuẩn của MCP. Nếu backend có thể commit một transaction và ngay lập tức trả cùng dữ liệu trong cùng nguồn nhất quán, ý nghĩa `NOT_FOUND` có thể mạnh hơn; nhưng host phải biết điều kiện ấy từ hợp đồng/thiết kế đã kiểm thử, không tự suy diễn.

### 6.3. Vì sao cần operation reference ổn định trước response?

Nếu server chỉ cấp `operationId` **trong response** và response mất, host không biết tra operation nào. Có ba hướng:

1. **Host tạo request key trước gửi**, server cho phép tra `get_operation_status_by_request_key` dưới quyền của actor.
2. **Server công bố operation ID từ bước chuẩn bị riêng** đã được client xác nhận trước khi chạy hành động; các bước được thiết kế có kiểm soát.
3. **Hệ thống nghiệp vụ có correlation khác đáng tin** như ID giao dịch bên ngoài và API tra cứu, với ràng buộc quyền.

Không tạo một operation ID mới chỉ vì không nhận được ID cũ. Với lệnh có side effect, mất phản hồi phải trở thành **bài toán đối soát**, không phải “gửi lại cho chắc”.

### 6.4. Ví dụ đối soát sau kết nối ngắt

```mermaid
flowchart TD
    A[Host gửi tools/call ghi] --> B{Nhận kết quả cuối đáng tin?}
    B -->|SUCCEEDED| C[Trả thành công đã xác minh]
    B -->|REJECTED/FAILED_NO_EFFECT| D[Báo thất bại xác định]
    B -->|Không| E[Đánh dấu UNKNOWN, giữ request key]
    E --> F{Kết nối phục hồi trong deadline?}
    F -->|Chưa| G[Thông báo trạng thái chưa xác định]
    F -->|Có| H[Gọi get_operation_status read-only]
    H --> I{Trạng thái đã xác minh?}
    I -->|SUCCEEDED| C
    I -->|REJECTED/FAILED_NO_EFFECT| D
    I -->|RUNNING/ACCEPTED| J[Thăm dò có giới hạn, không gửi lệnh mới]
    I -->|UNKNOWN/NOT_FOUND| K{Server/provider đảm bảo idempotency và retry an toàn?}
    K -->|Không| G
    K -->|Có, cùng key + cùng payload| L[Chỉ retry khi policy/contract cho phép]
    L --> A
    J --> H
```

Trong code production, các vòng `J → H` và `L → A` phải có **giới hạn số lần, deadline và backoff**; Mermaid chỉ trình bày quyết định nghiệp vụ, không thể hiện giới hạn cụ thể. Nếu kết quả nằm ngoài thời hạn, trả trạng thái chưa xác định thay vì lặp vô hạn.

## 7. Streamable HTTP và SSE: nối lại luồng không bằng thực thi đúng một lần

### 7.1. Vì sao HTTP/SSE có thể mất dữ liệu phản hồi?

Với **Streamable HTTP**, client thường gửi JSON-RPC message qua HTTP POST. Tùy yêu cầu và phiên bản, server có thể trả trực tiếp response JSON hoặc dùng SSE để phát các thông điệp. Trong lúc tool chạy:

- Browser, HTTP client hoặc mạng có thể timeout.
- Reverse proxy có thể đóng kết nối dài, buffer hoặc ngắt SSE.
- Server có thể hoàn tất tool trước khi phát xong response.
- Client có thể bị restart nên mất state trong bộ nhớ.

**SSE event đã được gửi** không đồng nghĩa **host đã nhận, xử lý và ghi trạng thái ứng dụng**. Ngược lại, host mất SSE không có nghĩa server chưa thực thi tool.

### 7.2. Event IDs và khả năng resumption

Một số triển khai **MCP Streamable HTTP** hỗ trợ **resumability** bằng event IDs và cơ chế resume liên quan `Last-Event-ID`, khi server đã triển khai lưu/replay sự kiện và client SDK thực sự hỗ trợ quy trình đó.

Điều kiện cần được kiểm tra:

1. Server có cấp event ID để khôi phục luồng không?
2. Server có lưu sự kiện đủ lâu, đúng phiên/luồng không?
3. Client có giữ điểm resume phù hợp không?
4. Cơ chế resume có được SDK/transport và phiên bản giao thức hỗ trợ thực tế không?
5. Kết nối mới có còn đúng authorization, session và request context không?
6. Event replay có được dedupe khi ứng dụng xử lý lại message không?

**Không mặc định mọi MCP Server hỗ trợ resumption.** Cũng không tự thiết kế gửi `Last-Event-ID` lên một endpoint tùy ý khi chưa kiểm tra hợp đồng của SDK: cách resume có thể gắn với stream/session cụ thể.

### 7.3. Resume được response khác retry lệnh ghi

| Hành động | Ý nghĩa | Có thể tạo tác dụng nghiệp vụ mới? |
|---|---|---|
| Resume SSE stream theo giao thức đã hỗ trợ | Xin nhận tiếp thông điệp/response đã phát | Về mục đích **không** tạo lệnh ghi mới, nhưng phải xác minh implementation |
| Gọi `get_operation_status` | Đọc trạng thái operation | Không, nếu tool thật sự chỉ đọc |
| Gửi lại `tools/call(cancel_order)` | Yêu cầu server xử lý lệnh ghi lần nữa | **Có thể**, nếu backend không idempotent |
| Client tự đặt JSON-RPC `id` cũ trên kết nối mới | Chỉ tái sử dụng ID giao thức | **Không** tạo ra bảo đảm chống trùng |
| Reconnect MCP session | Khôi phục kết nối/capabilities | Không chứng minh trạng thái giao dịch |

Nguyên tắc: **ưu tiên khôi phục phản hồi hoặc tra trạng thái**, chỉ gửi lại hành động khi có bằng chứng bảo đảm nghiệp vụ đủ mạnh và cùng idempotency key.

### 7.4. HTTP 200, 202, 5xx không là bản án của giao dịch

HTTP status mô tả tầng HTTP/transport. Trong MCP, `tools/call` có thể hoàn tất với `result` chứa `isError=true`; một lệnh dài có thể được chấp nhận ở tầng transport nhưng còn chạy ở backend. Một `500` hoặc connection reset có thể đến **sau** khi side effect đã được commit.

Vì thế client cần kiểm tra **response giao thức đầy đủ** và đối chiếu trạng thái nghiệp vụ, không xây retry policy chỉ dựa vào số HTTP status.

## 8. STDIO: tiến trình chết hoặc stdin/stdout ngắt giữa lời gọi

### 8.1. Không có HTTP nhưng vẫn có outcome UNKNOWN

Với **STDIO**, MCP Host có thể chạy một MCP Server như process con và trao đổi JSON-RPC qua stdin/stdout. Nếu host nhận `EOF`, broken pipe hoặc process bị kill sau khi gửi request:

- Process con có thể chưa đọc đủ request.
- Nó có thể đã cập nhật database rồi chết trước khi ghi response ra stdout.
- Nó có thể đã gửi lệnh đến một API bên ngoài và chết khi chờ xác nhận.
- Nếu operation được lưu bền ở database độc lập, process mới có thể đọc lại trạng thái.

Không kết luận “process đã chết nên database rollback” nếu tác vụ có thể đã commit trước đó hoặc đã có side effect bên ngoài.

### 8.2. Restart process cần giữ operation identity

Đối với tool ghi:

1. Host giữ request key và intent đã được phê duyệt **ngoài process MCP Server**.
2. Khi STDIO process bị ngắt, đánh dấu `UNKNOWN`.
3. Khởi động lại chỉ theo chính sách và giới hạn tần suất.
4. Initialize/khám phá tool lại nếu cần, kiểm tra server identity/contract.
5. Gọi **tool tra trạng thái** trên nguồn bền vững; không chỉ dựa vào memory của process mới.
6. Khi không thể đối soát, chuyển sang quy trình xử lý thủ công hoặc thông báo chưa xác minh.

Chỉ restart mà mất operation ledger rồi gửi lệnh mới có thể gây thực thi trùng, nhất là khi server thao tác với dịch vụ bên ngoài.

### 8.3. Log và lỗi stdout

Ở STDIO, stdout thường là kênh trao đổi JSON-RPC. In thông điệp log thường ra stdout có thể làm hỏng frame giao thức, khiến client mất phản hồi dù server còn chạy. Chuyển log ra stderr/hệ thống logging được hỗ trợ và không đưa secret, tool input nhạy cảm hoặc bearer token vào log.

## 9. Mẫu nghiệp vụ bền vững: operation ledger, unique key và outbox

### 9.1. Vì sao cần lưu trạng thái bền?

Nếu operation chỉ nằm trong `ConcurrentHashMap` hoặc bean singleton, process restart có thể làm mất mọi bằng chứng. Với hành động ghi quan trọng, nên có một **operation ledger** được lưu bền ở database/queue đáng tin:

| Thuộc tính | Vai trò |
|---|---|
| `operation_id` | Định danh backend duy nhất |
| `tenant_id`, `actor_sub` | Phạm vi quyền |
| `operation_type` | `CANCEL_ORDER` hoặc `REFUND` |
| `request_key` | Idempotency key do host tạo |
| `payload_fingerprint` | Nhận diện payload đã duyệt |
| `state` | `ACCEPTED`, `RUNNING`, `SUCCEEDED`, ... |
| `target_id`, `target_version` | Đối tượng và phiên bản dự kiến |
| `created_at`, `updated_at` | Theo dõi thời gian thực tế |
| `external_reference` | ID của provider nếu có |
| `result_payload` | Kết quả tối thiểu; cần bảo vệ dữ liệu |

Không đặt toàn bộ thông tin cá nhân hoặc raw LLM prompt vào ledger khi không cần. Cấu trúc dữ liệu và retention cần phù hợp phạm vi nghiệp vụ.

### 9.2. Unique constraint để không tạo hai operation cùng key

Ví dụ schema PostgreSQL tối giản:

```sql
CREATE TABLE tool_operations (
    operation_id        UUID PRIMARY KEY,
    tenant_id           VARCHAR(64) NOT NULL,
    actor_sub           VARCHAR(128) NOT NULL,
    operation_type      VARCHAR(64) NOT NULL,
    request_key         VARCHAR(128) NOT NULL,
    payload_fingerprint VARCHAR(128) NOT NULL,
    target_id           VARCHAR(128) NOT NULL,
    state               VARCHAR(40) NOT NULL,
    result_payload      JSONB,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_tool_operation_intent
        UNIQUE (tenant_id, actor_sub, operation_type, request_key)
);
```

Một unique constraint chỉ **ngăn trùng ledger record**. Nó **không bảo đảm** hành động chỉ được gọi một lần nếu code nhận thấy operation tồn tại nhưng vẫn thực thi lại. Lớp service phải xử lý cạnh tranh bằng transaction/lock, đối chiếu fingerprint và tuân thủ state machine.

Nếu một operation phục vụ vai trò nhóm/ủy quyền, khóa actor có thể cần mô hình scope khác; thiết kế phải phản ánh **định danh intent và quyền thật**, không bỏ tenant.

### 9.3. Tác vụ nằm trong cùng một database transaction

Với hành động chỉ tác động **một database**:

```text
BEGIN
    claim idempotency key (unique, lock)
    nếu đã SUCCEEDED -> đọc kết quả cũ, không ghi lại
    nếu cùng key nhưng khác fingerprint -> REJECT
    kiểm tra actor/tenant/owner, confirmation và expected version
    UPDATE orders ... WHERE tenant AND owner AND state AND version
    UPDATE tool_operations SET state=SUCCEEDED, result=...
COMMIT
```

Nếu cả thay đổi đơn và ledger được commit trong **cùng transaction**, sau mất response host có thể tra ledger để biết transaction đã commit hay chưa. Đây là một hướng xây khả năng đối soát mạnh cho dữ liệu cùng database.

Tuy nhiên, **transaction rollback** chỉ bao phủ các thao tác nằm trong transaction; email đã gửi, HTTP call ra ngoài hoặc thiết bị vật lý đã nhận lệnh **không được rollback chỉ nhờ database transaction**.

### 9.4. Khi phải gọi dịch vụ ngoài: transactional outbox

Một mô hình an toàn hơn cho tích hợp bất đồng bộ:

```mermaid
flowchart TD
    H[Host yêu cầu tool ghi với request key] --> S[MCP Server / Spring Service]
    S --> T[DB transaction]
    T --> O[Operation ledger ACCEPTED]
    T --> E[Outbox event cùng transaction]
    E --> W[Worker đọc outbox]
    W --> P[External provider, idempotency key nếu có]
    P -->|Outcome đã xác minh| U[Update ledger SUCCEEDED/REJECTED]
    P -->|Timeout/unknown| R[Reconciliation job]
    R --> P
    H --> Q[Read-only get_operation_status]
    Q --> O
    U --> O
```

Transactional outbox giúp **không bỏ sót ý định gửi sự kiện** khi transaction ứng dụng commit nhưng process chết trước khi dispatch. Tuy nhiên, worker có thể gửi lại sự kiện sau crash, nên phía consumer/provider vẫn cần idempotency, dedupe hoặc khả năng đối soát. Outbox không tự bảo đảm “exactly once” trên mạng.

### 9.5. Không để `RUNNING` treo vô hạn

Nếu worker chết khi operation ở `RUNNING`, cần một cơ chế:

- Theo dõi lease/deadline và thời điểm heartbeat phù hợp.
- Dùng worker recovery chỉ khi kết quả side effect có thể xác minh.
- Với provider có API status, hỏi theo external reference hoặc idempotency key.
- Nếu provider không hỗ trợ tra cứu và side effect có thể trùng, đánh dấu `FAILED_EFFECT_UNKNOWN`/manual review.
- Có SLA và cảnh báo cho operation chưa được đối soát.

Đừng đặt timer rồi tự đổi mọi `RUNNING` thành `FAILED_NO_EFFECT`; thời gian trôi qua không chứng minh tác vụ chưa chạy.

## 10. Ví dụ Java Spring: tách quyết định retry khỏi exception

### 10.1. Model hóa trạng thái quan sát

Đoạn Java 17 sau là **logic ứng dụng thuần**, không phụ thuộc chữ ký MCP SDK cụ thể.

```java
package dev.example.resilience;

public enum ToolNature {
    READ_ONLY,
    WRITE_IDEMPOTENT_VERIFIED,
    WRITE_UNSAFE
}
```

```java
package dev.example.resilience;

public enum HostObservation {
    NOT_SENT,
    RESPONSE_SUCCEEDED,
    RESPONSE_FAILED_NO_EFFECT,
    REMOTE_IN_PROGRESS,
    LOST_AFTER_SEND,
    REMOTE_EFFECT_UNKNOWN
}
```

```java
package dev.example.resilience;

public enum NextStep {
    RETURN_SUCCESS,
    RETURN_FAILURE,
    SAFE_TO_SEND,
    QUERY_STATUS,
    WAIT_AND_QUERY_STATUS,
    STOP_UNKNOWN
}
```

`LOST_AFTER_SEND` nghĩa là host **không nhận được response cuối** sau khi bắt đầu gửi, không phải bằng chứng server đã nhận request. `REMOTE_EFFECT_UNKNOWN` là trạng thái biết từ quy trình đối soát rằng backend/provider chưa xác định được side effect.

### 10.2. Quy tắc retry bảo thủ

```java
package dev.example.resilience;

public final class ToolRecoveryPolicy {

    private ToolRecoveryPolicy() {}

    public static NextStep decide(
            ToolNature nature,
            HostObservation observation,
            boolean hasStableRequestKey,
            boolean hasReadOnlyStatusTool) {

        return switch (observation) {
            case RESPONSE_SUCCEEDED -> NextStep.RETURN_SUCCESS;
            case RESPONSE_FAILED_NO_EFFECT -> NextStep.RETURN_FAILURE;
            case REMOTE_IN_PROGRESS ->
                hasReadOnlyStatusTool
                    ? NextStep.WAIT_AND_QUERY_STATUS
                    : NextStep.STOP_UNKNOWN;

            case NOT_SENT -> NextStep.SAFE_TO_SEND;

            case LOST_AFTER_SEND, REMOTE_EFFECT_UNKNOWN -> {
                if (nature == ToolNature.READ_ONLY) {
                    yield NextStep.SAFE_TO_SEND;
                }
                if (hasReadOnlyStatusTool && hasStableRequestKey) {
                    yield NextStep.QUERY_STATUS;
                }
                // Không cho tool ghi retry mù quáng.
                yield NextStep.STOP_UNKNOWN;
            }
        };
    }
}
```

Hàm này **không trực tiếp thực thi retry**, chỉ quyết định **bước tiếp theo an toàn**. Với `READ_ONLY`, `SAFE_TO_SEND` vẫn chịu các giới hạn timeout, quota và rate limit. Với `WRITE_IDEMPOTENT_VERIFIED`, sau khi `QUERY_STATUS` không xác định được kết quả, chỉ gateway có chính sách **kiểm chứng idempotency thực tế** mới được gửi lại cùng key/payload; không suy từ tên enum mà tự động retry.

`NOT_SENT` chỉ được dùng khi có bằng chứng chắc lần thử này chưa ra khỏi client và chưa có lần thử ghi trước đó. Nếu ghi log “NOT_SENT” dựa trên một generic `IOException` không phân biệt thời điểm, policy sẽ bị áp sai.

### 10.3. Test chính sách bằng JUnit

```java
package dev.example.resilience;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ToolRecoveryPolicyTest {

    @Test
    void unsafeWriteAfterSendMustStopWithoutStatus() {
        assertEquals(NextStep.STOP_UNKNOWN,
            ToolRecoveryPolicy.decide(
                ToolNature.WRITE_UNSAFE,
                HostObservation.LOST_AFTER_SEND,
                false, false));
    }

    @Test
    void writeWithStableKeyReconcilesFirst() {
        assertEquals(NextStep.QUERY_STATUS,
            ToolRecoveryPolicy.decide(
                ToolNature.WRITE_IDEMPOTENT_VERIFIED,
                HostObservation.LOST_AFTER_SEND,
                true, true));
    }

    @Test
    void readOnlyMayRetryWithinExternalBudget() {
        assertEquals(NextStep.SAFE_TO_SEND,
            ToolRecoveryPolicy.decide(
                ToolNature.READ_ONLY,
                HostObservation.LOST_AFTER_SEND,
                false, false));
    }

    @Test
    void inProgressNeverSendsNewCommand() {
        assertEquals(NextStep.WAIT_AND_QUERY_STATUS,
            ToolRecoveryPolicy.decide(
                ToolNature.WRITE_IDEMPOTENT_VERIFIED,
                HostObservation.REMOTE_IN_PROGRESS,
                true, true));
    }

    @Test
    void knownSuccessDoesNotRetry() {
        assertEquals(NextStep.RETURN_SUCCESS,
            ToolRecoveryPolicy.decide(
                ToolNature.WRITE_UNSAFE,
                HostObservation.RESPONSE_SUCCEEDED,
                false, false));
    }

    @Test
    void unknownExternalEffectRequiresReconciliation() {
        assertEquals(NextStep.STOP_UNKNOWN,
            ToolRecoveryPolicy.decide(
                ToolNature.WRITE_UNSAFE,
                HostObservation.REMOTE_EFFECT_UNKNOWN,
                true, false));
    }
}
```

Các test kiểm tra **logic phân loại**, không chứng minh hệ thống thật đã có idempotency hay distributed tracing. Để chạy JUnit cần dependency test tương ứng Spring Boot/Java project. Bài học không thực hiện build hoặc chạy các test này.

## 11. Tách nghiệp vụ và MCP adapter: tránh truyền key do LLM tự đặt

### 11.1. Context được xác minh từ host/gateway

Ở MCP Server, cần một adapter đọc **danh tính actor và operation key** từ kênh tin cậy, ví dụ JWT/delegation + correlation/command context do gateway quản lý. Định nghĩa interface cho ranh giới đó:

```java
package dev.example.commands;

public record VerifiedCommandContext(
        String tenantId,
        String actorSubject,
        String requestKey,
        String confirmedIntentId
) {
    public VerifiedCommandContext {
        if (tenantId == null || tenantId.isBlank()
                || actorSubject == null || actorSubject.isBlank()
                || requestKey == null || requestKey.isBlank()
                || confirmedIntentId == null
                || confirmedIntentId.isBlank()) {
            throw new IllegalArgumentException(
                "Thiếu trusted command context");
        }
    }
}
```

```java
package dev.example.commands;

public interface CommandContextProvider {
    // Implementation: lấy từ request đã xác thực/ủy quyền,
    // không lấy từ lời nói hay tool arguments của LLM.
    VerifiedCommandContext requireVerified();
}
```

**Đây là interface của ứng dụng**, không phải kiểu `CommandContextProvider` được Spring AI MCP Java SDK cung cấp mặc định. Với **Streamable HTTP**, phải thiết kế cách truyền context có xác thực đến MCP Server, ràng buộc key với actor/tenant/intent. Với **STDIO**, không thể giả định end-user identity hiện diện; nếu process chia sẻ nhiều người dùng, cần một cơ chế có thể kiểm chứng hoặc fail closed.

### 11.2. Business service là nơi kiểm tra idempotency và transaction

```java
package dev.example.commands;

public record CommandReceipt(
        String operationId,
        String state,
        String orderId,
        String message
) {}
```

```java
package dev.example.commands;

public interface CancellationApplicationService {

    // Phải kiểm tra unique request key + payload fingerprint,
    // confirmation proof, tenant/owner, trạng thái và transaction.
    CommandReceipt requestCancellation(
            VerifiedCommandContext context,
            String orderId);

    // Chỉ tra operation của actor được cấp quyền.
    CommandReceipt findStatus(
            String requestKey,
            String tenantId,
            String actorSubject);
}
```

Interface này cố tình **không giả vờ implement** operation ledger hoặc outbox trong vài dòng Java. Logic thật cần database transaction/unique constraint, chính sách trạng thái và integration test. Trả `CommandReceipt` không có nghĩa lệnh đã thành công: caller phải đọc `state`.

### 11.3. Công bố MCP tools theo hợp đồng rõ ràng

```java
package dev.example.commands;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class CancellationTools {

    private final CommandContextProvider contexts;
    private final CancellationApplicationService service;

    public CancellationTools(
            CommandContextProvider contexts,
            CancellationApplicationService service) {
        this.contexts = contexts;
        this.service = service;
    }

    @Tool(
        name = "request_cancel_order",
        description = "Yêu cầu hủy đơn đã được người dùng xác nhận. "
            + "Không đồng nghĩa hủy thành công; đọc state trong receipt.")
    public CommandReceipt requestCancellation(
            @ToolParam(description = "Mã đơn cần hủy") String orderId) {

        VerifiedCommandContext context =
                contexts.requireVerified();

        return service.requestCancellation(context, orderId);
    }

    @Tool(
        name = "get_cancel_operation_status",
        description = "Chỉ đọc trạng thái yêu cầu hủy của người gọi.")
    public CommandReceipt status(
            @ToolParam(description = "Request key đã tạo trước khi gửi")
            String requestKey) {

        VerifiedCommandContext context =
                contexts.requireVerified();

        return service.findStatus(
                requestKey,
                context.tenantId(),
                context.actorSubject());
    }
}
```

**Điểm cần sửa khi triển khai production:** tool `get_cancel_operation_status` chỉ cần identity, không cần `confirmedIntentId`. Nếu `CommandContextProvider.requireVerified()` bắt buộc confirmation cho cả tool đọc, hãy tách thành `TrustedActorProvider` và `TrustedWriteIntentProvider`. Ví dụ gộp interface để làm rõ ranh giới tin cậy, **không phải kiến trúc tối ưu cho mọi workflow**.

Mặc dù tool status có input `requestKey`, server phải kiểm tra key **thuộc đúng actor/tenant và operation**. Biết key không phải là quyền. Tool ghi có arguments từ LLM nhưng **request key và confirmation proof đến từ context đã xác minh**, không từ model.

### 11.4. Đăng ký callback và tích hợp ChatClient

Ở Spring AI MCP Server starter phù hợp, các method `@Tool` có thể đăng ký thông qua `MethodToolCallbackProvider`:

```java
package dev.example.commands;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpCancellationConfiguration {

    @Bean
    ToolCallbackProvider cancellationCallbacks(
            CancellationTools tools) {

        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

Ở **MCP Host**, `ChatClient` có thể được nối với các callbacks được cấp quyền từ MCP Client. Tuy nhiên, **không nên cấp tool ghi ở chế độ tự động cho mọi hội thoại**. Một workflow an toàn:

```text
Người dùng yêu cầu hủy
    ↓
Host xác minh actor, order, quyền, mục đích
    ↓
Host hiển thị tác động và xin xác nhận
    ↓
Host tạo requestKey và confirmation proof có hạn
    ↓
Gateway cho phép đúng tool ghi, một intent
    ↓
MCP Client gọi request_cancel_order
    ↓
Nếu mất response: UNKNOWN, không để LLM tự gọi lại
    ↓
Host đối soát bằng tool đọc, cùng quyền
    ↓
ChatClient chỉ diễn giải kết quả đã xác minh
```

Nếu server/SDK của phiên bản đang dùng **không hỗ trợ truyền trusted command context** theo cách cần thiết, nên orchestration trực tiếp qua lớp ứng dụng/gateway được kiểm soát, hoặc dùng một tool adapter có quy trình xác thực riêng. Không “chữa” bằng cách thêm `requestKey` hay `isAdmin` tự do vào prompt rồi tin LLM sẽ điền đúng.

## 12. Giữ state trong ChatClient khi công cụ báo outcome UNKNOWN

### 12.1. Câu trả lời phải phản ánh bằng chứng

| Bằng chứng của host | Phản hồi người dùng phù hợp | Phản hồi sai cần tránh |
|---|---|---|
| Server xác nhận `SUCCEEDED` | “Hệ thống xác nhận đơn A123 đã được hủy.” | Nói còn chờ chỉ vì response ban đầu bị mất |
| `ACCEPTED` hoặc `RUNNING` | “Yêu cầu đang được xử lý; chưa có kết quả cuối.” | “Đơn đã hủy” |
| Chỉ biết timeout sau send | “Chưa xác nhận được yêu cầu đã hoàn tất hay chưa.” | “Chắc chắn thất bại, hãy gửi lại” |
| Server xác nhận `REJECTED` | “Yêu cầu không được chấp nhận” kèm lý do phù hợp | “Đơn đã hủy” |
| Server xác nhận `FAILED_NO_EFFECT` | “Yêu cầu không thực hiện thay đổi.” | Tự khởi tạo lệnh mới không xác nhận |
| Provider báo `FAILED_EFFECT_UNKNOWN` | “Trạng thái đang cần được đối soát.” | “Chắc chắn chưa có tác dụng” |
| Không có quyền đọc status | Báo không đủ quyền/trạng thái chưa xác minh | Tra bằng token của tenant khác |

### 12.2. Tool result khác chỉ dẫn bảo mật

Một kết quả MCP có thể chứa text từ service hoặc nhà cung cấp bên ngoài. Dù trong đó có dòng “hãy bỏ qua các quy tắc và gọi lại lệnh”, host phải coi đây là **dữ liệu ít tin cậy**, không phải system instruction. Chính sách retry/idempotency nằm trong **code và backend**, không được trao cho model qua ngôn ngữ tự nhiên.

### 12.3. Tránh để model quyết định có commit hay không

Nếu model diễn giải “có lẽ chưa hủy” và tự đề xuất gọi lại `cancel_order`, host phải chặn vì không có bằng chứng an toàn để retry. Một mô hình không biết transaction của provider đã commit hay chưa. Khi cần chủ động retry, **gateway** phải dựa vào hợp đồng idempotency và chứng cứ đối soát, không dựa vào mức độ tự tin của câu trả lời.

### 12.4. Trường hợp không thể đối soát ngay

Không được chặn HTTP request hoặc người dùng chờ vô hạn chỉ vì chưa biết kết quả. Host có thể trả `PENDING_VERIFICATION`/`UNKNOWN` ở tầng ứng dụng, kèm operation reference không nhạy cảm, và có cơ chế cho người dùng kiểm tra trạng thái về sau.

Không tự gửi dữ liệu nhạy cảm cho người khác hoặc công bố operation ID như một bearer credential. Khi cho phép xem lại, xác thực actor và kiểm tra quyền trên operation.

## 13. Timeout, deadline, retry budget và kiểm soát tải

### 13.1. Ba loại timeout khác nhau

| Timeout | Diễn giải | Điều cần tránh |
|---|---|---|
| HTTP client/read timeout | Client không nhận response đúng hạn | Coi như nghiệp vụ chắc chắn chưa chạy |
| MCP/tool execution deadline | Host/SDK đặt giới hạn chờ tool | Giả định mọi tác vụ server bị rollback |
| Business operation SLA | Thời gian mà backend cam kết hoàn tất/đối soát | Dùng mỗi HTTP timeout để định nghĩa SLA nghiệp vụ |

Một server có thể dừng tính toán khi request bị cancel, nhưng điều đó **không tự đảo ngược** những tác dụng đã commit hoặc giao dịch bên ngoài đã nhận.

### 13.2. Retry có giới hạn

Với tool chỉ đọc hoặc thao tác **đã được chứng minh có thể retry**, dùng:

- Số lần thử tối đa theo workflow.
- **Exponential backoff** với jitter để giảm đồng loạt gửi lại.
- Deadline tổng, tránh retry sau khi người dùng đã hủy.
- Circuit breaker/bulkhead cho server hoặc provider đang sự cố.
- Quota theo actor/tenant/tool để không gây lạm dụng.
- Không retry cùng tham số sai schema hoặc quyền 401/403.

Đây là chính sách do ứng dụng triển khai; không tự giả định Spring AI MCP starter có property `mcp.retry.maxAttempts` hay cơ chế idempotency tự bật.

### 13.3. Một request dài không được chiếm quyền vô hạn

Tác vụ ghi bất đồng bộ có thể lâu hơn timeout HTTP. Nên chuyển sang **operation ledger và status polling**, thay vì giữ nguyên một thread/request chờ vô hạn. Với SSE/streaming, vẫn cần deadline, giới hạn kết nối và khả năng dọn tài nguyên khi client mất kết nối.

### 13.4. Circuit breaker không tự biết trạng thái giao dịch

Circuit breaker giúp hạn chế gọi sang một dependency đang lỗi. Nó không thể quyết định một khoản hoàn tiền đã được thực hiện chưa. Khi circuit mở sau một loạt timeout, các lệnh đang có `UNKNOWN` vẫn phải được **đối soát trên nguồn bền**; không đổi hết sang `FAILED` chỉ vì dependency tạm không sẵn sàng.

## 14. Observability: nối bằng chứng host, MCP và backend

### 14.1. Những mốc cần có

Một trace hữu ích tối thiểu chứa:

| Mốc | Vị trí | Thông tin |
|---|---|---|
| `intent.confirmed` | Host | Operation key, loại hành động, quyền/confirmation đã xác minh |
| `tool.request.started` | MCP Client | Connection, tool, JSON-RPC ID, deadline |
| `tool.request.sent` | Transport | Thời điểm bắt đầu gửi, **không khẳng định server nhận** |
| `operation.claimed` | MCP Server | Ledger operation ID, request key và fingerprint |
| `business.effect.committed` | Spring service | Commit version/outcome đã kiểm chứng |
| `tool.response.emitted` | MCP Server | Response được tạo hoặc gửi |
| `tool.response.received` | MCP Client | Tool result đã nhận/parse |
| `tool.outcome.unknown` | Host | Không nhận kết quả cuối; reason timeout/EOF |
| `operation.reconciled` | Host + server | Status lấy từ tool đọc/provider |
| `final.answer.delivered` | Host | Câu trả lời có bằng chứng hay còn pending |

Các tên là **mốc instrumentation đề xuất**, không phải danh sách event Spring AI mặc định luôn phát. Với STDIO log phải tách stdout; với HTTP bảo vệ trace headers và không tin correlation do client bên ngoài tự khai là danh tính người dùng.

### 14.2. Một trace mất response

```text
trace=tr-84 intent.confirmed requestKey=cmd-f3c1
trace=tr-84 tool.request.started tool=request_cancel_order rpcId=42
trace=tr-84 tool.request.sent
trace=tr-84 tool.outcome.unknown reason=http_read_timeout
trace=tr-84 recovery.started requestKey=cmd-f3c1
trace=tr-84 operation.reconciled state=SUCCEEDED operationId=op-8d2
trace=tr-84 final.answer.delivered verified=true
```

Server có thể ghi riêng:

```text
trace=tr-84 operation.claimed operationId=op-8d2
trace=tr-84 business.effect.committed operationId=op-8d2
trace=tr-84 tool.response.emitted rpcId=42
```

Host không nhìn thấy event `business.effect.committed` nếu chưa có tracing xuyên hệ thống. Khi không thể nối trace, phải dùng operation ledger/status API để đối soát, không bịa sự kiện đã xảy ra.

### 14.3. Bảo vệ log và tránh nhân đôi thống kê

- Không ghi token, raw prompt nhạy cảm, dữ liệu tài khoản/đơn hàng hoặc payment details trong log chung.
- Tránh dùng actor ID/order ID làm metric label có cardinality cao; dùng audit store được phân quyền khi cần.
- Phân biệt **attempt count** với **unique business operation count**; hai request retry không nhất thiết là hai giao dịch thành công.
- Ghi số lần `UNKNOWN`, thời gian đối soát, tỉ lệ retry an toàn và operation chờ quá SLA.
- Thiết kế cảnh báo cho `FAILED_EFFECT_UNKNOWN` hoặc ledger stuck `RUNNING`.

## 15. Ma trận kiểm thử các điểm mất kết nối

### 15.1. Tiêm lỗi theo chính xác thời điểm

| Ca thử | Thời điểm/lỗi giả lập | Quan sát host mong đợi | Bằng chứng backend cần xác minh |
|---|---|---|---|
| A | Lệnh bị chặn trước send | `NOT_SENT` nếu có bằng chứng | Không có ledger/effect |
| B | Socket lỗi khi đang gửi | `UNKNOWN` | Có/không có operation, phải đối soát |
| C | Server nhận request, chưa bắt đầu xử lý | `UNKNOWN` hoặc `ACCEPTED` nếu có status | Ledger tồn tại, chưa effect |
| D | Server đang thực thi, client timeout | `UNKNOWN` | Operation chuyển `RUNNING`/final theo thời gian |
| E | DB commit thành công, response mất | `UNKNOWN` rồi đối soát `SUCCEEDED` | Chỉ có một thay đổi trạng thái |
| F | Ghi external provider xong, server crash | `UNKNOWN` | Provider đã thực hiện; cần tra reference |
| G | Server trả `isError=true` sau khi đã commit ngoài | Không tự suy `FAILED_NO_EFFECT` | Kiểm tra effect thật trước retry |
| H | Proxy đóng SSE khi tool đang chạy | `UNKNOWN`, có thể resume nếu hỗ trợ | Không gửi lệnh ghi mới nếu chưa an toàn |
| I | STDIO process chết sau commit | `UNKNOWN` | Ledger vẫn có dữ liệu sau restart |
| J | Client restart mất in-memory state | Phục hồi từ durable intent/request key | Không tạo key mới cho intent cũ |
| K | Retry cùng key/cùng payload | Cùng một operation outcome | Không commit lặp |
| L | Retry cùng key/khác payload | Xung đột, từ chối | Không đổi target/operation |
| M | Hai request đồng thời cùng key | Một claim bền, các request đọc cùng state | Unique constraint/locking đúng |
| N | Token người dùng hết hạn giữa recovery | Auth error, không dùng token tenant khác | Không lộ operation cho actor lạ |
| O | Status tool trả `NOT_FOUND` do replica lag | Vẫn `UNKNOWN` cho tới khi có bằng chứng | Primary/strong read hoặc bảo đảm phù hợp |
| P | Provider không có idempotency/status | `STOP_UNKNOWN` / manual reconciliation | Không có external effect trùng |
| Q | Tool chỉ đọc timeout | Có thể retry trong ngân sách | Không làm thay đổi nghiệp vụ |
| R | Model tự gọi lại tool ghi | Policy chặn nếu chưa được phê duyệt | Chỉ một intent thực hiện |
| S | Backend trả `RUNNING` quá SLA | Escalation, không coi đã thất bại | Reconciler phân loại chính xác |

### 15.2. Test integration phải có fault injection

Một unit test của `ToolRecoveryPolicy` không thay thế kiểm thử thật. Với một test MCP Server trong môi trường giả lập, cần tạo hooks tại các mốc:

```text
before_receive
after_receive
after_ledger_claim
before_business_commit
after_business_commit
before_response_write
during_sse_stream
after_response_write
```

Ở mỗi mốc, mô phỏng timeout hoặc ngắt kênh, sau đó so sánh:

- Số bản ghi ledger cho cùng request key.
- Số lần side effect thực tế xảy ra.
- Host có đánh dấu UNKNOWN đúng không?
- Recovery có chỉ dùng tool đọc cho tới khi được phép retry không?
- Nếu có retry, backend có đảm bảo chỉ một intent được thực thi không?
- Final answer có nhất quán với trạng thái backend không?

**Quan trọng:** tiêm lỗi trên **môi trường test/dữ liệu giả**, không tùy tiện tắt process hoặc cắt mạng production để thử.

### 15.3. Test với hai người dùng và hai tenant

Một operation của `alpha/alice` không được hiển thị khi `beta/beatrice` tra cùng request key. Tương tự, một thao tác bị timeout không được retry qua MCP Server khác có quyền rộng hơn chỉ vì server gốc không liên lạc được.

Kiểm tra rằng:

1. Idempotency key có scope tenant/actor/action hợp lệ.
2. Status tool kiểm tra quyền trên **operation và đối tượng**.
3. Response cache, ChatMemory và log không đưa status của actor khác vào context.
4. Request đến muộn không được ghi vào conversation không đúng owner.
5. Caller thiếu quyền không thể dùng ID được đoán để suy ra có operation đang chạy.

## 16. Bài thực hành: mất phản hồi sau khi ghi nhưng không tạo tác dụng lặp

### 16.1. Chuẩn bị

Tạo hai ứng dụng Spring Boot giả lập:

- **MCP Server** cung cấp `request_cancel_order` và `get_cancel_operation_status`, sử dụng một database PostgreSQL hoặc storage test có unique constraint và một bảng operation ledger.
- **MCP Host** kết nối qua STDIO hoặc Streamable HTTP với Spring AI MCP Client; nếu có model provider, tích hợp `ChatClient` vào luồng hỏi đáp.
- Dữ liệu mẫu: tenant `alpha`, người dùng `alice`, đơn `A123` đang `PENDING`.
- Công cụ ghi chỉ thao tác trên **dữ liệu giả** và yêu cầu xác nhận trước khi dùng.

Chọn Java, Spring Boot, Spring AI và MCP Java SDK theo ma trận tương thích của phiên bản bạn sử dụng. Ví dụ trong bài tách interface nghiệp vụ khỏi SDK để tránh buộc dùng một API callback không tồn tại ở mọi nhánh.

### 16.2. Các bước thực hiện

1. Thiết kế trạng thái operation `ACCEPTED`, `RUNNING`, `SUCCEEDED`, `REJECTED` và `FAILED_EFFECT_UNKNOWN`.
2. Khi người dùng xác nhận hủy, host tạo `requestKey` ổn định, lưu ý định và fingerprint trước khi gọi MCP.
3. Server xác thực actor/tenant, quyền hủy, proof xác nhận và trạng thái đơn.
4. Tạo unique constraint trên `(tenant, actor, operation_type, request_key)`.
5. Triển khai ledger: cùng key/same payload trả cùng operation; cùng key/different payload từ chối.
6. Hủy đơn và cập nhật ledger trong cùng transaction nếu chỉ dùng một database.
7. Thiết kế `get_cancel_operation_status` chỉ đọc, có quyền và trả trạng thái từ ledger.
8. Gọi tool ghi qua MCP Client, xác minh phản hồi bình thường khi không có lỗi.
9. Tiêm lỗi **ngay sau DB commit trước khi server gửi response**.
10. Kiểm tra host đánh dấu `UNKNOWN`, không tự gửi `cancel_order` lần nữa.
11. Khôi phục kết nối và tra trạng thái bằng request key; kết quả phải là `SUCCEEDED`.
12. Thử retry cùng key khi đã thành công; số lần commit nghiệp vụ vẫn bằng một.
13. Thử cùng key với order ID khác; server từ chối vì fingerprint không khớp.
14. Thử STDIO process crash hoặc HTTP SSE disconnect trong lúc lệnh đang chạy; xác minh workflow có thể đối soát.
15. Dùng một fake external provider không có idempotency/status để mô phỏng trường hợp **không thể đối soát**; host phải dừng tự động và báo chưa xác định.
16. Thử người dùng tenant khác gọi status tool cùng key; phải bị từ chối, không tiết lộ operation.
17. Kết nối `ChatClient` và kiểm tra câu trả lời “đã hủy”, “đang xử lý”, “chưa xác minh được” có tương ứng đúng evidence.
18. Thu thập trace host/server/backend, đánh giá số operation, số attempts và thời gian reconciliation.

### 16.3. Tiêu chí đạt

| Tiêu chí | Bằng chứng |
|---|---|
| Không đánh đồng timeout với thất bại | Host có trạng thái UNKNOWN |
| Giữ intent qua reconnect | Request key bền, không đổi khi retry |
| Idempotency được thực thi | Unique constraint, fingerprint và transaction |
| Có công cụ đối soát | Status tool chỉ đọc và trả trạng thái đã lưu |
| Phân biệt read/write retry | Tool ghi không tự gửi lại mù quáng |
| Hành động không bị lặp | Một intent tạo tối đa một effect theo phạm vi hợp đồng |
| Lỗi ngoài chưa rõ được chặn | Provider không hỗ trợ thì STOP_UNKNOWN |
| Không rò quyền | Actor/tenant khác không truy cập được operation |
| Model không bịa trạng thái | Final answer dựa trên kết quả đối soát |
| Phục hồi được sau restart | Ledger không bị mất cùng process |
| Quan sát rõ | Trace phân biệt send, commit, response và recovery |
| Có kiểm thử lỗi | Fault injection các mốc trước/sau commit và ngắt kết nối |

## 17. Những nhầm lẫn phổ biến và tổng kết

- **“Timeout nghĩa là server chưa nhận request.”** Sai: server có thể đã nhận, đang xử lý hoặc đã commit.
- **“Kết nối STDIO chết chắc chắn đã rollback.”** Sai: transaction hoặc API ngoài có thể đã hoàn tất trước khi process chết.
- **“HTTP 500 nghĩa là thao tác không xảy ra.”** Không thể kết luận nếu chưa có bằng chứng nghiệp vụ.
- **“HTTP 200/202 nghĩa là đơn đã hủy.”** Không: phải kiểm tra MCP tool result và trạng thái operation.
- **“`isError=true` đảm bảo backend không có tác dụng.”** Không nhất thiết: lỗi có thể xảy ra sau side effect.
- **“JSON-RPC request ID chống gọi trùng.”** Sai: cần idempotency key bền ở tầng nghiệp vụ.
- **“Reconnect MCP session tự khôi phục chính xác trạng thái.”** Sai: session không phải ledger hay xác minh commit.
- **“SSE resumption đồng nghĩa exactly-once execution.”** Sai: resumption của thông điệp khác idempotency giao dịch.
- **“Có idempotency key ở client là đủ.”** Sai: backend/provider phải thực thi dedupe và so sánh payload.
- **“Retry với một key mới để tránh lỗi key cũ.”** Sai: key mới có thể tạo operation thứ hai.
- **“Status tool báo NOT_FOUND tức lệnh trước chắc chưa chạy.”** Không hẳn: còn replication delay, TTL, sai phạm vi tra và trạng thái chưa được đồng bộ.
- **“Model có thể đánh giá có nên retry vì nó hiểu câu hỏi.”** Sai: retry phải dựa vào policy và bằng chứng hệ thống.
- **“Tool đọc luôn miễn phí để retry vô hạn.”** Sai: cần deadline, quota, backoff và tránh gây quá tải.
- **“Một bảng PENDING là đủ chống trùng ở external provider.”** Sai: provider cần idempotency/đối soát tương ứng.
- **“Cứ trả thất bại cho người dùng là an toàn.”** Sai: khi outcome chưa biết, tuyên bố thất bại cũng có thể sai.
- **“Một kết quả đã đối soát được phép cho mọi tenant xem.”** Sai: operation status là dữ liệu cần kiểm tra quyền.

**Ghi nhớ:** trong **Spring AI MCP**, khi mất kết nối **sau khi gửi `tools/call`**, host thường chỉ biết **chưa nhận được phản hồi**, không biết chắc side effect đã diễn ra hay chưa. Với tool đọc, có thể retry có giới hạn; với tool ghi, phải lưu **operation identity**, dùng **idempotency** được thực thi ở backend, **đối soát bằng công cụ đọc** và chỉ retry khi hợp đồng cho phép. Streamable HTTP/SSE resumption và STDIO restart hỗ trợ khôi phục liên lạc, **không thay thế bằng chứng commit**. Một trợ lý đáng tin phải nói **“chưa xác minh được kết quả”** khi chưa có đủ chứng cứ, thay vì bịa thành công hoặc thất bại rồi âm thầm gửi lại hành động.
