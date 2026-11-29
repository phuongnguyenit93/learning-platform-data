# Theo dõi số lần gọi, độ trễ, tỷ lệ lỗi và timeout theo công cụ

## 1. Vì sao cần quan sát theo từng MCP tool?

Trong module **SPRING_AI_MCP**, Spring AI cho phép ứng dụng AI tích hợp **Model Context Protocol (MCP)** để sử dụng **tools**, **resources** và **prompts** qua hợp đồng thống nhất. Khi một `ChatClient` cho model lựa chọn công cụ, yêu cầu có thể đi qua nhiều lớp: Host, model provider, Spring AI `ToolCallback`, MCP Client, transport STDIO hoặc HTTP, MCP Server, rồi dịch vụ nghiệp vụ.

Một hệ thống có thể trả câu trả lời đúng nhưng vẫn có vấn đề đáng kể:

- `orders.lookup` chậm vì Orders Service, dù tổng thời gian model trả lời có vẻ bình thường;
- `shipping.quote` bị gọi ba lần cho cùng một câu hỏi do retry;
- `payments.refund` đã thực thi nhưng MCP Client timeout, khiến Host chưa biết trạng thái giao dịch;
- `catalog.search` trên Server bên ngoài có tỷ lệ lỗi cao nhưng tổng số request hệ thống vẫn đạt SLA;
- sau khi Server cập nhật `tools/list`, một callback cũ tiếp tục gọi tool đã không còn tồn tại;
- một tenant sử dụng quá nhiều công cụ, lấn át năng lực phục vụ các tenant khác.

Nếu chỉ đo `ChatClient.call().content()` mất bao lâu, ta không biết **tool nào đang được gọi, gọi bao nhiêu lần, chậm ở chặng nào, thất bại theo loại lỗi gì và timeout ở đâu**.

Bài học thuộc chương **Quan sát hệ thống và tối ưu hiệu năng**, tập trung xây bốn chỉ số cốt lõi **theo từng tool**:

1. **Số lần gọi (call count):** phân biệt một yêu cầu logic của người dùng với các lượt thử MCP và các lời gọi backend.
2. **Độ trễ (latency):** đo từng giai đoạn, tỷ lệ phần trăm phân vị p50/p95/p99, và ngân sách end-to-end.
3. **Tỷ lệ lỗi (error rate):** xác định tử số, mẫu số và lớp lỗi; không trộn `CallToolResult.isError` với JSON-RPC/HTTP hoặc timeout.
4. **Timeout rate:** xác định timeout ở model, MCP Client, MCP Server và downstream; giữ trạng thái kết quả nghiệp vụ chưa rõ khi cần.

Sau bài học, bạn có thể thiết kế metric, trace, log và test để biết **công cụ nào ảnh hưởng đến trải nghiệm**, đồng thời không làm lộ dữ liệu nhạy cảm khi quan sát.

> **Nguyên tắc:** đo tại đúng ranh giới, định nghĩa outcome không nhập nhằng, và không nhầm “Client hết thời gian chờ” với “Server chắc chắn chưa thực hiện hành động”.

## 2. Một lượt hội thoại có thể tạo nhiều loại lời gọi

Giả sử người dùng hỏi:

> “Đơn DH-2048 đang ở trạng thái nào và phí vận chuyển tới khu vực của tôi là bao nhiêu?”

Model có thể đề xuất hai tools: `orders.lookup` và `shipping.quote`. Phía Host có thể retry khi gặp lỗi mạng. Riêng `shipping.quote` lại gọi Orders Service và Shipping API.

```mermaid
flowchart LR
    U[Người dùng] --> H[Host / ChatClient]
    H --> M[Model provider]
    M -. đề xuất tool .-> H
    H --> G[ToolCallback + Execution Gate]
    G --> C[MCP Client]
    C --> S[MCP Server]
    S --> O[Orders Service]
    S --> P[Shipping API]
    C -. result / error .-> G
    G -. tool result .-> H
    H --> M
    M --> H
    H --> U
```

Cần xác định rõ **đơn vị đếm**:

| Đơn vị | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **User request / workflow** | Có bao nhiêu lượt yêu cầu người dùng? | Một câu hỏi về đơn DH-2048. |
| **Model call** | Host gửi bao nhiêu request tới provider? | Một lượt chọn tool, một lượt tổng hợp cuối. |
| **Logical tool invocation** | Có bao nhiêu lần Host quyết định thực thi một tool theo nhu cầu nghiệp vụ? | Một lần tra đơn, một lần tính giá. |
| **MCP tool attempt** | Có bao nhiêu lần `tools/call` thực sự được gửi/chờ? | `shipping.quote` retry 1 lần: có 2 attempts. |
| **MCP Server handler execution** | Server bắt đầu chạy handler bao nhiêu lần? | Có thể 2 nếu cả hai attempts tới Server. |
| **Downstream attempt** | Backend nhận bao nhiêu lời gọi? | Shipping API được Server thử 3 lần. |
| **Tool result seen by model** | Model nhận bao nhiêu kết quả tool? | Có thể chỉ nhận một kết quả cuối đã tổng hợp. |

**Không cộng những loại đếm trên thành một “call count” duy nhất.** Chúng đo các lớp khác nhau. Một Client timeout không biết chắc Server đã bắt đầu handler; một Server có thể thực thi lại do retry của Client dù Host chỉ nhận một kết quả logic.

### 2.1. Ví dụ đếm khi có retry

Giả sử một workflow gọi `shipping.quote` một lần, MCP Client thử tối đa hai attempts; cả hai tới Server. Mỗi lần Server thử gọi Shipping API tối đa hai attempts. Kết quả lý thuyết nếu tất cả retry đều xảy ra:

```text
User workflow count          = 1
Logical shipping.quote count = 1
MCP tools/call attempts      = 2
Server handler executions    = 2
Shipping API attempts        = 4
Model calls                  = 2 (nếu có một lượt chọn tool và một lượt cuối)
```

Số thực tế phụ thuộc lỗi đến sớm/muộn, gateway retry, caching và Server xử lý idempotency. Chỉ có **instrumentation ở từng ranh giới** mới xác minh được thực tế; không suy luận số backend attempts bằng phép nhân trong mọi trường hợp.

### 2.2. Đếm request bắt đầu hay kết thúc?

Một counter tăng lúc **bắt đầu** cho biết lưu lượng được nhận. Một counter tăng khi **kết thúc** với nhãn outcome cho biết phân loại thành công/thất bại. Hai counter này không nhất thiết bằng nhau tại cùng thời điểm vì request có thể đang chạy.

Mô hình dễ hiểu:

- `app.mcp.tool.attempts.started`: tăng khi gateway bắt đầu một MCP attempt.
- `app.mcp.tool.attempts.completed`: tăng đúng **một lần** khi attempt có terminal outcome.
- `app.mcp.tool.inflight`: gauge số attempt đang chờ, tăng khi bắt đầu và giảm trong `finally`.
- `app.mcp.tool.logical.calls`: tăng cho một yêu cầu tool logic của Host, **không** tăng ở mỗi retry.
- `app.mcp.tool.retry.attempts`: đếm số attempts bổ sung, có thể suy từ attempts trừ logical calls nếu phạm vi so sánh giống nhau, nhưng nên ghi riêng khi policy cần.

Đây là **tên metric do ứng dụng đề xuất**, không phải metric mặc định của Spring AI hay MCP Java SDK.

## 3. Các ranh giới đo: Host, Client, Server và downstream

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant H as Host / Spring AI
    participant M as Model
    participant C as MCP Client
    participant S as MCP Server
    participant D as Backend
    U->>H: Câu hỏi
    Note over H: workflow span bắt đầu
    H->>M: Model lượt 1
    M-->>H: Tool proposal
    H->>H: Policy/validation
    H->>C: Tool invocation
    Note over H,C: Client attempt timer bắt đầu
    C->>S: tools/call
    Note over S: Server handler timer bắt đầu
    S->>D: Downstream attempt
    D-->>S: Dữ liệu hoặc lỗi
    S-->>C: CallToolResult hoặc error
    Note over S: Server handler timer kết thúc
    C-->>H: Kết quả hoặc exception
    Note over H,C: Client attempt timer kết thúc
    H->>M: Model lượt 2
    M-->>H: Câu trả lời
    H-->>U: Response
    Note over H: workflow span kết thúc
```

Một lời gọi có thể có các độ trễ khác nhau:

| Điểm đo | Thời gian bao gồm | Không chắc bao gồm |
| --- | --- | --- |
| **Host workflow duration** | Từ lúc nhận user request đến phản hồi/đóng stream. | Công việc backend tiếp tục chạy sau timeout của Host. |
| **Model request duration** | Model/provider round trip, có thể có streaming. | Thời gian tool chạy trong ứng dụng. |
| **Tool callback duration** | Policy, queue và gọi MCP, chuyển đổi response. | Model đã dùng trước khi đề xuất tool. |
| **MCP Client attempt duration** | Gửi request qua transport, đợi response/lỗi/timeout. | Thời gian backend xử lý **sau** khi Client ngừng chờ. |
| **MCP Server handler duration** | Validate, authorization, service calls, serialization gần handler. | Thời gian trước khi request vào handler hoặc sau response ở client. |
| **Downstream call duration** | Đợi Orders/Shipping API, DB/gRPC. | Chi phí model hoặc callback khác. |
| **Queue/acquire wait duration** | Chờ semaphore, worker, connection pool. | Bản thân xử lý nghiệp vụ sau khi được cấp tài nguyên. |

Nếu Client thấy 12 giây nhưng Server handler chỉ chạy 2 giây, cần xem transport/proxy/queue/serialization. Nếu Server handler mất 11 giây, trong đó Shipping API mất 10 giây, cần tối ưu backend hoặc thay timeout/retry policy thay vì chỉ chỉnh prompt model.

### 3.1. Không khẳng định mọi span đều tự truyền qua MCP

Spring Boot/Micrometer có thể tạo trace span trong cùng ứng dụng và qua những HTTP clients được instrument. Nhưng **MCP qua STDIO hoặc Streamable HTTP không mặc nhiên bảo đảm end-to-end trace context propagation** trong mọi phiên bản Spring AI/MCP Java SDK.

Nếu Host, Client và Server có hỗ trợ context propagation theo transport và instrumentation đang dùng, có thể có một trace xuyên thành phần. Nếu chưa có, cần tương quan bằng **correlation ID và span links** phù hợp, không tự thêm những trường JSON-RPC chuẩn không tồn tại hoặc nhồi trace headers vào `arguments` do model điều khiển.

### 3.2. Nơi tạo trace gốc

Một trace thường bắt đầu từ HTTP request ở Host hoặc từ job/message mà Host xử lý. Ghi rõ user workflow ID nội bộ và kết nối MCP Server theo `configuredServerId`. Một MCP Server có thể tự tạo trace gốc riêng nếu không nhận được context; không được giả định hai trace có cùng ID mà không có cơ chế truyền hợp lệ.

## 4. Định nghĩa outcome nhất quán trước khi đo tỷ lệ lỗi

Tỷ lệ lỗi chỉ có ý nghĩa khi mọi nhóm thống nhất thế nào là thành công, lỗi và timeout.

Một enum **của ứng dụng**:

| Outcome | Nghĩa tại ranh giới MCP Client | Có phải thành công nghiệp vụ? |
| --- | --- | --- |
| `success` | Client nhận `CallToolResult` không đánh dấu lỗi và dữ liệu đáp ứng contract. | Chỉ khi đã kiểm tra dữ liệu nghiệp vụ/authorization. |
| `tool_error` | Nhận `CallToolResult.isError=true`. | Không; handler/tool báo lỗi. |
| `rpc_error` | Nhận JSON-RPC `error` (ví dụ method/params sai). | Không. |
| `transport_error` | HTTP/STDIO/streaming hỏng, session lỗi, không có response MCP hợp lệ. | Chưa xác định đối với thao tác ghi. |
| `timeout` | Client hoặc deadline đo tại ranh giới này hết hạn. | Chưa xác định đối với thao tác ghi. |
| `cancelled` | Host/Client có yêu cầu hủy và kết thúc chờ theo policy. | Không chứng minh Server rollback. |
| `unknown` | Không đủ thông tin để phân loại hoặc còn tranh chấp kết quả. | Chưa thể kết luận. |
| `denied` | Host policy chặn **trước** khi gửi `tools/call`. | Không có MCP attempt; nên ghi ở metric policy riêng. |

**Quan trọng:** `denied` không nên đưa vào mẫu số `MCP attempts` nếu Host thực sự **không gửi request**. Nó thuộc một counter khác, ví dụ `app.mcp.tool.policy.decisions` với `decision=deny`. Nếu tính cả những lượt bị chặn trước khi gọi Server vào “MCP success rate”, mẫu số sẽ sai.

### 4.1. Ba bề mặt lỗi MCP không giống nhau

Ví dụ **tool execution error**:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "result": {
    "content": [
      {"type": "text", "text": "SHIPPING_API_TIMEOUT: chưa thể tính giá."}
    ],
    "isError": true
  }
}
```

Ví dụ **JSON-RPC error**:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "error": {
    "code": -32601,
    "message": "Method not found"
  }
}
```

**Transport error** có thể không có JSON-RPC message nào, ví dụ STDIO process thoát hoặc HTTP connection bị đóng khi Client đang chờ. **Timeout** cũng có thể không tạo một `CallToolResult`.

Vì vậy counter theo outcome phải được đặt ở tầng **biết chính xác bề mặt nào vừa nhận**. Không parse text `SHIPPING_API_TIMEOUT` như một protocol error chuẩn; đó chỉ là mã nghiệp vụ minh họa.

### 4.2. Timeout thuộc tầng nào?

Một workflow có thể timeout ở:

- Model provider khi chọn công cụ;
- Host overall deadline trước khi callback bắt đầu;
- MCP Client khi chờ `tools/call`;
- MCP Server khi đợi backend;
- Shipping API HTTP client hoặc database;
- Reverse proxy do stream idle.

Các sự kiện này có thể **liên quan nhưng không được tự cộng như những MCP timeout độc lập**. Một downstream timeout có thể được Server trả thành `CallToolResult.isError=true` trước khi Client timeout. Ở phía Client, outcome khi đó là **`tool_error`**, còn tại Server sẽ có **downstream timeout**; cùng một sự cố có hai quan sát ở hai ranh giới.

Giải pháp: giữ **layer/source labels** và phân biệt metric của từng thành phần. Không ghi thêm `timeout` ở Client nếu Client đã nhận một `CallToolResult` lỗi đúng hạn.

## 5. Công thức số lần gọi, tỷ lệ lỗi và tỷ lệ timeout

Giả sử chúng ta đang đo **MCP Client attempts đã kết thúc** trong một cửa sổ 5 phút, tại Server cấu hình `orders-prod`, tool `orders.lookup`.

**Số lần gọi:**

```text
attempts_started_total = số lần gửi attempt thực tế
attempts_completed_total = số attempt có terminal outcome
logical_calls_total = số lần nghiệp vụ Host yêu cầu tool logic
retry_attempts_total = số attempts thêm sau attempt đầu
```

Tại một thời điểm, `started - completed` có thể dương vì có requests đang chạy hoặc đã mất telemetry. Không dùng hiệu số như một inflight gauge vĩnh viễn khi process restart, counter reset hay dữ liệu từ nhiều pods chưa được cộng đúng.

**Tỷ lệ lỗi theo completed attempts:**

```text
error_rate =
  (tool_error + rpc_error + transport_error + timeout)
  / all_completed_attempts
```

Cần quyết định rõ `cancelled` và `unknown` có được tính vào **mẫu số** hay theo dõi riêng. Ví dụ này đưa **mọi terminal outcomes** vào mẫu số, nhưng **không tính cancelled/unknown vào tử số error rate**; chúng có các tỷ lệ riêng. Nếu sản phẩm coi cancellation do hệ thống là lỗi, hãy tạo **một SLI khác** và đặt tên rõ thay vì âm thầm sửa định nghĩa.

**Tỷ lệ timeout ở MCP Client:**

```text
client_timeout_rate =
    completed_attempts{outcome="timeout"}
    / all_completed_attempts

client_timeout_share_of_failures =
    completed_attempts{outcome="timeout"}
    / completed_attempts{outcome in ERROR_OUTCOMES}
```

Hai công thức khác nhau: tỷ lệ timeout trên **toàn lưu lượng** và tỷ trọng timeout trong **các lần thất bại**.

### 5.1. Ví dụ tính số cụ thể

Trong 5 phút, một tool có:

| Outcome | Số attempt |
| --- | ---: |
| `success` | 920 |
| `tool_error` | 30 |
| `rpc_error` | 5 |
| `transport_error` | 10 |
| `timeout` | 25 |
| `cancelled` | 8 |
| `unknown` | 2 |
| **Tổng completed** | **1.000** |

Theo **định nghĩa trên**:

- Error attempts = 30 + 5 + 10 + 25 = **70**.
- Error rate = 70 / 1.000 = **7%**.
- Timeout rate = 25 / 1.000 = **2,5%**.
- Timeout share of failures = 25 / 70 ≈ **35,7%**.
- Cancelled rate = 8 / 1.000 = **0,8%**.
- Unknown rate = 2 / 1.000 = **0,2%**.

Nếu chỉ lấy `tool_error` làm lỗi, error rate sẽ thành 3%, **bỏ sót** JSON-RPC, transport và timeout. Ngược lại, nếu cộng downstream timeout vào số lỗi Client lần nữa sẽ **đếm đôi cùng một attempt**.

### 5.2. Cửa sổ và mẫu số phải nhất quán

Không tính p95 theo một cửa sổ 1 giờ nhưng error rate theo cửa sổ 1 phút rồi suy diễn hai chỉ số diễn biến cùng lúc. Cần xác định:

- đơn vị thời gian (`1m`, `5m`, `1h`);
- mỗi metric đo **logical calls**, **MCP attempts** hay **Server handler executions**;
- phạm vi `configuredServerId`, tool, môi trường và region;
- cách xử lý retry, cancellation, requests chưa hoàn tất;
- cách xử lý counter reset khi process restart.

Trong hệ thống lưu lượng thấp, 1 lỗi trên 2 attempts tạo error rate 50% nhưng chưa đủ để khẳng định xu hướng dài hạn; alert cần thêm **ngưỡng lưu lượng tối thiểu** hoặc cửa sổ dài hơn.

## 6. Độ trễ: trung bình, phân vị và phân phối

### 6.1. Đo từ thời điểm nào đến thời điểm nào?

Một `MCP client attempt latency` nên có định nghĩa cụ thể:

> Thời gian từ **ngay trước khi Client bắt đầu gửi `tools/call`** đến lúc Client nhận response hoàn chỉnh hoặc kết thúc chờ bằng timeout/exception.

Nó có thể bao gồm serialize, transport, queue ở Server, handler và thời gian truyền response; nhưng **không bao gồm** thời gian model suy nghĩ trước khi đề xuất tool.

Một `Server handler latency` bắt đầu khi Server xử lý request và kết thúc khi handler trả/throw theo SDK. Đo hai chặng để tìm phần chênh lệch, nhưng không đơn giản lấy hiệu giữa p95 Client và p95 Server để ước lượng p95 network; **phân vị không cộng/trừ được như thời gian của cùng một trace**.

### 6.2. Vì sao cần p50/p95/p99?

| Chỉ số | Cách hiểu | Hạn chế |
| --- | --- | --- |
| **Average (mean)** | Độ trễ trung bình toàn bộ observations. | Dễ bị đuôi phân phối che khuất, và không mô tả mức người dùng chậm nhất. |
| **p50** | Khoảng 50% observations có latency ≤ giá trị này. | Không thấy tail latency. |
| **p95** | Khoảng 95% observations ≤ giá trị này. | Cần đủ sample để có ý nghĩa. |
| **p99** | Khoảng 99% observations ≤ giá trị này. | Nhạy với mẫu nhỏ, nhưng hữu ích cho tail latency. |
| **Histogram bucket** | Đếm observations trong các ngưỡng thời gian. | Cần chọn buckets phù hợp với SLA. |
| **Max** | Latency lớn nhất được ghi trong cửa sổ/kiểu aggregation. | Có thể bị phụ thuộc reset/window semantics của backend. |

Giả sử `orders.lookup` có p50 = 110 ms, p95 = 650 ms, p99 = 1,8 s. Nếu SLA tool là “95% trong 500 ms”, p50 đẹp **không bù được** p95 vượt mục tiêu.

### 6.3. Không làm tròn timeout thành latency thấp

Nếu MCP Client chờ 10 giây rồi timeout, latency của attempt đó là **khoảng 10 giây**, không phải 0. Nếu chỉ ghi `Timer` trong nhánh success, p95 đo được có thể rất thấp dù 10% requests timeout.

Vì vậy timer nên được ghi trong `finally` cho **mọi terminal attempt**, bất kể success/tool error/timeout/transport failure. Đồng thời, nếu backend vẫn chạy sau Client timeout, `Client timer` dừng tại mốc Client hết hạn, còn `Server timer` có thể tiếp tục tới khi Server thực sự kết thúc. Hai chỉ số có phạm vi riêng.

### 6.4. Histogram hay client-side percentile?

Dùng histogram buckets nếu cần **tổng hợp nhiều instances/pods** và tính p95/p99 trên toàn cụm. Không nên lấy trung bình các giá trị p95 của từng pod; phép tính đó không cho p95 toàn hệ thống.

Micrometer Timer có thể tạo histogram/SLO buckets phù hợp registry. Cần cấu hình ngưỡng theo mục tiêu thực tế, ví dụ 100 ms, 300 ms, 1 s, 3 s, 10 s; đánh giá overhead/cardinality trước khi bật bucket rất chi tiết cho mọi tool.

## 7. Bộ metric đề xuất cho từng công cụ

Tên dưới đây là **quy ước đề xuất của ứng dụng**, không cam kết Spring AI/MCP SDK phát ra các metric này theo mặc định.

| Metric Micrometer | Loại | Labels ít cardinality | Mục đích |
| --- | --- | --- | --- |
| `app.mcp.tool.attempts.started` | Counter | `server_id`, `tool` | Tần suất bắt đầu MCP attempt. |
| `app.mcp.tool.attempts.completed` | Counter | `server_id`, `tool`, `outcome` | Thành công/lỗi/timeout của mỗi attempt đã kết thúc. |
| `app.mcp.tool.duration` | Timer + histogram | `server_id`, `tool` | Độ trễ Client attempts, tính cả lỗi. |
| `app.mcp.tool.inflight` | Gauge/LongTaskTimer | `server_id`, `tool` | Số request đang chờ ở Client. |
| `app.mcp.tool.logical.calls` | Counter | `server_id`, `tool` | Số nhu cầu tool logic do Host phát. |
| `app.mcp.tool.policy.decisions` | Counter | `server_id`, `tool`, `decision` | Tool bị chặn trước khi MCP gửi đi. |
| `app.mcp.server.handler.duration` | Timer | `server_id`, `tool` | Độ trễ thực thi Server handler. |
| `app.mcp.downstream.duration` | Timer | `service`, `operation` | Độ trễ service phụ thuộc. |
| `app.mcp.downstream.failures` | Counter | `service`, `failure_kind` | Lỗi backend riêng biệt. |
| `app.mcp.tool.late_responses` | Counter | `server_id`, `tool` | Response nhận sau timeout/close. |
| `app.mcp.catalog.refresh.duration` | Timer | `server_id`, `kind` | Độ trễ `tools/list`, `resources/list`, `prompts/list`. |
| `app.mcp.connection.state` | Gauge | `server_id`, `state` theo thiết kế | Tình trạng ready/disconnected. |

**Không dùng tên metric giống nhau cho dữ liệu Client và Server nếu hai bên đo khác thứ tự/định nghĩa.** Bảng đã tách `app.mcp.tool.duration` (phía Client) khỏi `app.mcp.server.handler.duration`.

### 7.1. Chọn nhãn trước khi instrument

Labels hữu ích:

- `server_id`: giá trị từ **Host configuration**/registry, không lấy một chuỗi tùy ý trong response.
- `tool`: tên công cụ được ánh xạ từ **catalog đã duyệt**.
- `outcome`: enum ổn định như `success`, `tool_error`, `rpc_error`, `transport_error`, `timeout`, `cancelled`, `unknown`.
- `transport`: chỉ có nhóm giá trị nhỏ như `stdio`, `streamable_http` nếu có ý nghĩa.
- `environment`: dev/staging/prod do deployment cấu hình.
- `service` và `operation` ở downstream: tập hữu hạn.

Không đưa `orderId`, `ticketId`, user ID, tenant ID chưa được giới hạn, raw URI, prompt, exception message, session ID, JSON-RPC ID, request ID hoặc tự do tool arguments thành **metric labels**. Những giá trị thay đổi theo request gây **high cardinality**, làm tăng số time series, bộ nhớ, chi phí và nguy cơ lộ dữ liệu.

### 7.2. Ví dụ bùng nổ cardinality

Nếu có:

```text
8 MCP Servers
× 20 tools/server
× 7 outcome values
× 4 environments
= 4.480 tổ hợp labels cho một counter
```

Đó còn chưa tính histogram buckets, regions, pods và labels khác. Nếu thêm một `orderId` khác nhau cho mỗi request, số time series có thể tăng theo số đơn hàng, **không còn bị chặn bởi danh mục tool hữu hạn**.

Hãy giới hạn Server/tool labels theo allowlist; nếu tool động chưa được phê duyệt, dùng tên gộp như `other` và ghi chi tiết có kiểm soát vào trace/log, thay vì tạo series tùy ý.

## 8. Kiến trúc ba tín hiệu: metrics, traces, logs

```mermaid
flowchart TD
    A[Spring AI Host + MCP Client] --> M[Metrics: Counter Timer Gauge]
    A --> T[Traces: workflow/model/tool spans]
    A --> L[Structured Logs: request phase & error]
    B[MCP Server + Backend] --> M
    B --> T
    B --> L
    M --> O[Monitoring backend: time series]
    T --> R[Tracing backend]
    L --> G[Log storage]
    O --> D[Dashboard + Alerts]
    R --> D
    G --> D
```

Ba tín hiệu hỗ trợ nhau:

| Tín hiệu | Trả lời tốt câu hỏi | Điểm yếu nếu dùng riêng |
| --- | --- | --- |
| **Metrics** | “5 phút qua tool nào lỗi nhiều? p95 có tăng không?” | Không luôn chỉ ra request cụ thể bị kẹt ở đâu. |
| **Traces** | “Request này mất thời gian ở model hay Shipping API?” | Sampling có thể bỏ qua một số requests; không thay số đếm toàn hệ thống. |
| **Logs** | “Tại sao policy từ chối/tool báo invalid args?” | Dễ lộ dữ liệu và khó tính SLI chính xác nếu log bị sampling. |

### 8.1. Tracing span topology đề xuất

```text
host.workflow
  ├── model.call (tool selection)
  ├── tool.logical.invoke: orders.lookup
  │    └── mcp.client.tools_call: orders-prod / orders.lookup
  │         └── mcp.server.tools_call (nếu context propagation có)
  │              └── downstream.orders.get
  ├── tool.logical.invoke: shipping.quote
  │    └── mcp.client.tools_call: shipping-prod / shipping.quote
  │         └── mcp.server.tools_call (nếu context propagation có)
  │              ├── downstream.orders.get
  │              └── downstream.shipping.quote
  └── model.call (final response)
```

Đây là **tên span minh họa**, không phải danh sách span Spring AI mặc định. Cần xác minh tracing instrumentation của release đang dùng; nếu MCP Server không nhận trace context, hai bên có thể có trace khác nhau và liên kết bằng correlation metadata được phép thay vì giả định quan hệ parent/child tự có.

### 8.2. Traces không thay counters khi có sampling

Nếu tracing sampling chỉ giữ 10% requests, không thể đếm số tools đã gọi bằng cách đếm spans rồi nhân 10 một cách mù quáng, đặc biệt khi sampling không đều theo loại lỗi. Số lần gọi/error rate chính thức nên đến từ **metrics được instrument cho mọi attempt**, trừ khi hệ thống thiết kế một cơ chế sampling có thống kê rõ ràng khác.

## 9. Xây baseline dashboard trước khi tối ưu

Dashboard nên giúp nhóm vận hành đi từ tổng quan tới một tool cụ thể.

| Panel | Phạm vi | Phép đo |
| --- | --- | --- |
| **Calls/min theo tool** | `server_id` + `tool` | `rate(attempts.started)` hoặc tăng của counter trong cửa sổ. |
| **Outcome breakdown** | Tool và outcome | Đếm `success`, `tool_error`, `rpc_error`, `transport_error`, `timeout`, v.v. |
| **Error rate** | Tool | Tổng outcomes lỗi / mọi completed attempts. |
| **Timeout rate** | Tool | `timeout` / mọi completed attempts. |
| **p50/p95/p99 latency** | Tool | Từ histogram/SLI đã thống nhất. |
| **In-flight requests** | Tool | Gauge requests đang đợi hoặc LongTaskTimer. |
| **Retry amplification** | Tool | MCP attempts / logical tool calls, đúng cửa sổ. |
| **Client vs Server latency** | Tool và Server | So sánh các phép đo cùng phạm vi với trace để phân tích chênh lệch. |
| **Downstream errors/latency** | Service/operation | Phân biệt API/backend chậm với transport. |
| **Top contributors** | Tool | Xếp theo tổng error attempts, timeout attempts hoặc latency budget. |

### 9.1. Hai cách xếp hạng lỗi mang ý nghĩa khác

- **Error rate cao:** tool A lỗi 50 trên 100 requests = 50%; nghiêm trọng theo tỷ lệ nhưng lưu lượng nhỏ.
- **Số lỗi tuyệt đối cao:** tool B lỗi 1.000 trên 50.000 requests = 2%; có thể gây nhiều tác động người dùng hơn.

Cần xem **cả tỷ lệ và số lượng**, thêm mức độ quan trọng nghiệp vụ. Tool hoàn tiền 2 lỗi có thể cần điều tra ưu tiên hơn tool tìm kiếm công khai 100 lỗi nếu hậu quả là giao dịch chưa rõ trạng thái.

### 9.2. Theo dõi việc tăng retry

Nếu `logical_calls` ổn định nhưng `attempts.started` tăng đột ngột, có thể retry policy hoặc backend đã xấu đi. Tuy nhiên tỷ lệ giữa hai counter có thể không chính xác trên cửa sổ rất nhỏ nếu các logical calls và attempts chưa hoàn tất cùng cửa sổ. Để phân tích đáng tin, dùng cửa sổ đủ rộng, correlation trong trace, hoặc metric `retry_attempts` riêng.

## 10. SLI/SLO theo công cụ và error budget

**SLI (service level indicator)** là phép đo về chất lượng dịch vụ; **SLO (service level objective)** là mục tiêu mong muốn theo một khoảng thời gian. SLA là cam kết ở cấp sản phẩm/hợp đồng, không đồng nghĩa SLO nội bộ.

Ví dụ SLO cho `orders.lookup` (minh họa, không phải mặc định MCP):

- **Availability SLI:** 99,5% completed MCP attempts là success, theo cửa sổ 30 ngày. Chính sách phải nói rõ cách tính cancellation và outcome unknown.
- **Latency SLI:** 95% completed attempts trả kết quả hợp lệ trong ≤ 600 ms.
- **Timeout SLI:** ≤ 0,2% completed attempts kết thúc vì timeout của MCP Client.
- **Data integrity SLI:** 100% kết quả được dùng cho nghiệp vụ phải qua authorization và validation; đây không phải metric latency.

Với `payments.refund`, SLI có thể phải ưu tiên **độ chính xác, số giao dịch trùng, số trạng thái UNKNOWN và thời gian reconciliation**, chứ không chỉ p95.

### 10.1. Error budget

Nếu SLO success rate là 99,5% trên một cửa sổ có 100.000 completed attempts, ngân sách lỗi là:

```text
Allowed unsuccessful attempts
= total attempts × (1 − target success rate)
= 100.000 × 0,005
= 500 attempts
```

Công thức hữu ích cho đo “burn rate”, nhưng chỉ khi success/error được định nghĩa rõ. Nếu `cancelled` do người dùng chủ động không nên tính lỗi, phải tách nó theo chính sách SLI ngay từ đầu. Không đổi cách tính giữa chừng để dashboard đẹp hơn.

### 10.2. Alert theo tốc độ tiêu hao, không chỉ một spike nhỏ

Một tool ít lưu lượng có thể tạo error rate 100% trong 1 phút chỉ vì một request duy nhất. Nên cân nhắc:

- Tối thiểu số completed attempts trong cửa sổ;
- cửa sổ ngắn và dài để phân biệt burst với sự cố kéo dài;
- nhiều mức độ nghiêm trọng theo loại tool;
- theo dõi số errors tuyệt đối bên cạnh phần trăm;
- SLO burn-rate thay vì threshold không có ngữ cảnh;
- cảnh báo riêng cho `UNKNOWN` outcome của tool ghi.

Một ngưỡng latency nên dựa trên **baseline và nghiệp vụ**, không tùy tiện áp 500 ms cho cả tool tìm kiếm và công cụ chạy báo cáo vốn mất hàng chục giây.

## 11. Cách đặt nhãn, bảo mật và giới hạn cardinality

Observability có thể trở thành **kênh rò rỉ dữ liệu** nếu metrics/logs/traces lưu các giá trị do model hoặc Server bên ngoài cung cấp.

### 11.1. Những giá trị tuyệt đối không dùng làm metric tag

- API key, Bearer token, OAuth session, mật khẩu và HTTP authorization headers;
- `Mcp-Session-Id`, raw request ID/correlation ID, địa chỉ người dùng;
- `orderId`, `customerId`, email, số điện thoại, mã ticket của cá nhân;
- tool arguments và kết quả `CallToolResult.content[]` thô;
- prompt text, resources, những URI chứa query parameters nhạy cảm;
- exception message có thể lồng input/URL/token của người dùng.

Những giá trị đó có thể cần được **redact** hoặc không ghi cả trong logs/traces. Chỉ ghi correlation ID vào log có phân quyền và thời hạn lưu trữ phù hợp; không biến nó thành time-series label.

### 11.2. Tool name từ Server ngoài cũng cần kiểm soát

Tool metadata do MCP Server công bố có thể có tên bất thường hoặc tên mới liên tục. Đừng đưa **bất kỳ** tên nào Server trả về thành label không giới hạn. Host nên có registry/allowlist tên tool đã duyệt; tool khác được gộp thành `unknown_tool` hoặc `other` và ghi chi tiết vào log riêng có kiểm soát.

Nếu cần xem per-tenant, cân nhắc **bảng/trace truy vấn có phân quyền** thay vì gắn tenant ID của từng khách hàng vào Prometheus metrics. Có thể dùng nhóm tenant hữu hạn (`tier=enterprise/smb`), miễn đó là phân loại không nhạy cảm và có cardinality kiểm soát.

### 11.3. Sampling, retention và quyền đọc dashboard

Tracing chi tiết có thể chứa metadata về resource path hoặc nghiệp vụ. Chính sách phải quy định quyền xem, TTL, redaction và sampling. Metric tổng hợp thường giữ lâu hơn raw traces, nhưng labels vẫn phải tránh nhận diện cá nhân.

Một dashboard được xem bởi nhiều nhóm không nhất thiết được phép tiết lộ tên tool admin, danh sách khách hàng hoặc danh mục tài nguyên nội bộ. **Quyền xem observability cũng là một phần của bảo mật**.

## 12. Spring Boot Actuator và Micrometer: phát metric bằng code

Spring Boot có hệ sinh thái **Micrometer** và **Actuator** để đo counters, timers, gauges và xuất dữ liệu cho monitoring backend. Spring AI có thể cung cấp các observations/metrics riêng theo phiên bản; cần kiểm tra những gì release thực tế đã instrument, tránh **ghi trùng cùng một call** vì vừa bật auto-instrumentation vừa thêm wrapper tự chế.

Bộ dependencies minh họa cho một ứng dụng Spring Boot có endpoint Prometheus:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
```

Ví dụ `application.yml` trong một deployment đã được bảo vệ:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      show-details: never
```

Trong môi trường production, **không công khai `/actuator/prometheus` ra Internet**. Cần giới hạn network, authentication/authorization và phạm vi truy cập phù hợp. Nếu dùng Kubernetes/Prometheus, có thể để scraper nội bộ lấy dữ liệu qua endpoint riêng theo chính sách.

**Lưu ý phiên bản:** thuộc tính Spring Boot, tên registry, support của Spring AI observation và cách chuyển tên metric sang Prometheus có thể khác giữa các release. Những ví dụ dưới là **metrics custom** với tên do ứng dụng tự đặt; không phải cam kết các metric này xuất hiện chỉ nhờ thêm starter.

### 12.1. Phân biệt counter và timer

- **Counter:** chỉ tăng, hữu ích cho số attempts, số lỗi và số timeout. Một counter không nên bị giảm khi request kết thúc.
- **Timer:** ghi thời lượng của một khoảng có điểm bắt đầu/kết thúc; thường có count và total time, có thể bật histogram.
- **Gauge:** biểu diễn trạng thái hiện thời như số MCP calls đang chờ hoặc số connection READY; không dùng làm tổng số lần gọi.
- **LongTaskTimer:** hữu ích cho tác vụ đang chạy lâu, nhưng phải xác minh cách registry và version hỗ trợ.

Khi muốn tính error rate bằng một counter có label `outcome`, hãy increment **đúng một lần trong nhánh terminal**. Tăng counter `timeout` lúc Client timeout rồi lại tăng `success` khi late response đến sẽ làm cùng attempt bị **đếm đôi**. Late response nên có **metric sự kiện riêng**, không sửa kết quả terminal đã ghi ở Client.

## 13. Java 17 + Micrometer: instrument một MCP attempt

Mẫu sau đo **một attempt thực tế**, không đo toàn bộ logical tool invocation hay toàn bộ workflow. Nó có ba mục đích: giới hạn tool keys, ghi latency kể cả khi exception, và phân loại **một terminal outcome cho mỗi attempt**.

Các kiểu `ToolRef`, `ToolReply`, `McpRpcFailure` và `McpTransportFailure` dưới đây là **domain/adapter types do ứng dụng tự định nghĩa**. Chúng **không phải** tên class/exception bắt buộc của MCP Java SDK.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

record ToolRef(String configuredServerId, String originalToolName) {}

record ToolReply(boolean isError, String safeSummary) {}

interface ToolWireCaller {
    // Adapter phải ánh xạ lỗi SDK sang các nhóm exception rõ ràng.
    ToolReply send(ToolRef ref, Map<String, Object> arguments)
            throws Exception;
}

class McpRpcFailure extends Exception {
    McpRpcFailure(String message) { super(message); }
}

class McpTransportFailure extends Exception {
    McpTransportFailure(String message) { super(message); }
}

final class MeteredMcpAttemptGateway {

    private final MeterRegistry registry;
    private final ToolWireCaller wireCaller;
    private final Set<ToolRef> approvedToolKeys;

    MeteredMcpAttemptGateway(
            MeterRegistry registry,
            ToolWireCaller wireCaller,
            Set<ToolRef> approvedToolKeys) {
        this.registry = Objects.requireNonNull(registry);
        this.wireCaller = Objects.requireNonNull(wireCaller);
        this.approvedToolKeys = Set.copyOf(approvedToolKeys);
    }

    ToolReply callOnce(
            ToolRef tool,
            Map<String, Object> arguments) throws Exception {

        // Không tạo metric series cho tool name tùy ý do model nhập.
        // Chốt quyền thực thi theo caller/workflow vẫn phải có ở Host
        // và kiểm tra lại ở MCP Server.
        if (!approvedToolKeys.contains(tool)) {
            throw new SecurityException("Tool không được Host duyệt");
        }

        String serverId = tool.configuredServerId();
        String toolName = tool.originalToolName();

        Counter.builder("app.mcp.tool.attempts.started")
                .tags("server_id", serverId, "tool", toolName)
                .register(registry)
                .increment();

        long started = System.nanoTime();
        String outcome = "unknown";

        try {
            ToolReply result = wireCaller.send(tool, arguments);
            if (result == null) {
                throw new IllegalStateException("MCP adapter trả null");
            }

            // Adapter phải parse response hợp lệ/structuredContent
            // trước khi xây ToolReply được xem là success.
            outcome = result.isError() ? "tool_error" : "success";
            return result;

        } catch (TimeoutException ex) {
            outcome = "timeout";
            throw ex;

        } catch (McpRpcFailure ex) {
            outcome = "rpc_error";
            throw ex;

        } catch (McpTransportFailure ex) {
            outcome = "transport_error";
            throw ex;

        } finally {
            long elapsedNanos = Math.max(0L,
                    System.nanoTime() - started);

            Timer.builder("app.mcp.tool.duration")
                    .tags("server_id", serverId, "tool", toolName)
                    .description("MCP Client attempt latency")
                    .serviceLevelObjectives(
                            Duration.ofMillis(100),
                            Duration.ofMillis(300),
                            Duration.ofSeconds(1),
                            Duration.ofSeconds(3),
                            Duration.ofSeconds(10))
                    .register(registry)
                    .record(elapsedNanos, TimeUnit.NANOSECONDS);

            Counter.builder("app.mcp.tool.attempts.completed")
                    .tags("server_id", serverId,
                          "tool", toolName,
                          "outcome", outcome)
                    .register(registry)
                    .increment();
        }
    }
}
```

### 13.1. Vì sao đoạn Java không tự retry?

`callOnce(...)` ghi **một physical MCP attempt**. Một orchestrator có thể thử lại tool đọc ở bên ngoài, khi đó mỗi lần gọi `callOnce(...)` tạo một observation mới. Nếu wrapper tự retry bên trong rồi chỉ ghi một counter, metric `attempts` sẽ **thiếu** những request thực tế gửi tới Server.

Ngược lại, nếu muốn đo một **logical invocation**, hãy có wrapper khác bên ngoài retry loop:

```text
start logical invocation counter/timer
    attempt #1 -> meteredMcpGateway.callOnce(...)
    if transient read-only failure and budget remains:
        attempt #2 -> meteredMcpGateway.callOnce(...)
end logical invocation with aggregate outcome
```

Không gọi cả logical metric lẫn attempt metric bằng cùng một tên nếu có ý nghĩa khác nhau.

### 13.2. Khi cần bổ sung outcome `cancelled`

Ví dụ trên thể hiện các lỗi `TimeoutException`, RPC và transport; exception khác được ghi `unknown`. Nếu adapter có một loại cancellation riêng đã được xác minh, thêm `catch` trước `finally` để gán `outcome="cancelled"`. **Không tự coi mọi interruption/connection close là người dùng cancel**; có thể là lỗi kỹ thuật hoặc SDK shutdown.

Adapter cũng phải phân biệt `CallToolResult.isError=true` với exception khi serialize/validate output. Một result `isError=false` nhưng thiếu `structuredContent` đã hứa có thể được phân loại **contract error** trong adapter riêng, không mặc nhiên là success.

### 13.3. Đo inflight gauge mà không tạo series vô hạn

Có thể quản lý `AtomicInteger` cho từng `ToolRef` đã duyệt. Khi một attempt bắt đầu, tăng gauge; khi kết thúc ở `finally`, giảm. Đăng ký một gauge **một lần cho mỗi tool**, không tạo một gauge mới cho mỗi request hoặc dùng `requestId` làm tag.

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

final class ToolInflightRegistry {
    private final ConcurrentHashMap<ToolRef, AtomicInteger> values =
            new ConcurrentHashMap<>();

    ToolInflightRegistry(MeterRegistry meters, Set<ToolRef> knownTools) {
        for (ToolRef ref : knownTools) {
            AtomicInteger value = new AtomicInteger(0);
            values.put(ref, value);

            Gauge.builder("app.mcp.tool.inflight", value, AtomicInteger::get)
                    .tags("server_id", ref.configuredServerId(),
                          "tool", ref.originalToolName())
                    .register(meters);
        }
    }

    void started(ToolRef ref) {
        AtomicInteger value = values.get(ref);
        if (value != null) {
            value.incrementAndGet();
        }
    }

    void finished(ToolRef ref) {
        AtomicInteger value = values.get(ref);
        if (value != null) {
            value.decrementAndGet();
        }
    }
}
```

Đoạn này chỉ minh họa **registry cố định**; khi Server thêm/gỡ tools, phải quản lý lifecycle của gauge/meter và giới hạn cardinality. Không được để `finished` gọi hai lần hoặc gọi khi chưa `started`, vì gauge có thể thành số âm; production code cần theo dõi scope bằng cơ chế close/finally bảo đảm một lần.

### 13.4. Không đo latency bằng thời gian hệ thống

Sử dụng `System.nanoTime()` đo elapsed time **trong cùng tiến trình**. Không dùng `System.currentTimeMillis()` cho phép đo độ trễ ngắn nếu đồng hồ có thể bị chỉnh. Không truyền giá trị nanoTime thô từ Host sang Server để trừ trực tiếp, vì ticker của hai tiến trình không có cùng điểm gốc.

## 14. Java/JUnit 5: kiểm tra metric không đếm đôi

Có thể kiểm thử instrumentation **không cần MCP Server hoặc model thật** bằng Micrometer `SimpleMeterRegistry` và một fake `ToolWireCaller`.

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.junit.jupiter.api.Test;

import java.util.Map;
import java.util.Set;
import java.util.concurrent.TimeoutException;

import static org.junit.jupiter.api.Assertions.*;

class MeteredMcpAttemptGatewayTest {

    private final ToolRef tool =
            new ToolRef("orders-prod", "orders.lookup");

    @Test
    void successCountsOneCompletedAttemptAndOneTimerRecord()
            throws Exception {

        try (var meters = new SimpleMeterRegistry()) {
            ToolWireCaller fake = (ref, args) ->
                    new ToolReply(false, "OK");

            var gateway = new MeteredMcpAttemptGateway(
                    meters, fake, Set.of(tool));

            gateway.callOnce(tool, Map.of("orderId", "DH-2048"));

            double successes = meters
                    .get("app.mcp.tool.attempts.completed")
                    .tags("server_id", "orders-prod",
                          "tool", "orders.lookup",
                          "outcome", "success")
                    .counter()
                    .count();

            Timer timer = meters.get("app.mcp.tool.duration")
                    .tags("server_id", "orders-prod",
                          "tool", "orders.lookup")
                    .timer();

            assertEquals(1.0, successes);
            assertEquals(1L, timer.count());
        }
    }

    @Test
    void timeoutHasOneTerminalOutcomeAndLatencyRecord()
            throws Exception {

        try (var meters = new SimpleMeterRegistry()) {
            ToolWireCaller fake = (ref, args) -> {
                throw new TimeoutException("client deadline exceeded");
            };

            var gateway = new MeteredMcpAttemptGateway(
                    meters, fake, Set.of(tool));

            assertThrows(TimeoutException.class,
                    () -> gateway.callOnce(tool, Map.of()));

            double timeouts = meters
                    .get("app.mcp.tool.attempts.completed")
                    .tags("server_id", "orders-prod",
                          "tool", "orders.lookup",
                          "outcome", "timeout")
                    .counter()
                    .count();

            long observations = meters.get("app.mcp.tool.duration")
                    .tags("server_id", "orders-prod",
                          "tool", "orders.lookup")
                    .timer()
                    .count();

            assertEquals(1.0, timeouts);
            assertEquals(1L, observations);
        }
    }

    @Test
    void unapprovedToolDoesNotProduceMcpAttempt()
            throws Exception {

        try (var meters = new SimpleMeterRegistry()) {
            var gateway = new MeteredMcpAttemptGateway(
                    meters,
                    (ref, args) -> new ToolReply(false, "OK"),
                    Set.of(tool));

            var notApproved =
                    new ToolRef("admin-prod", "admin.exportAllOrders");

            assertThrows(SecurityException.class,
                    () -> gateway.callOnce(notApproved, Map.of()));

            assertNull(meters.find("app.mcp.tool.attempts.started")
                    .tags("server_id", "admin-prod",
                          "tool", "admin.exportAllOrders")
                    .counter());
        }
    }
}
```

Đây là JUnit mẫu và cần Micrometer/JUnit/Jackson/SDK dependencies phù hợp với project. Các class trong ví dụ là domain/test types của bài; nếu tách file Java thực tế, phải sắp xếp import, visibility và package theo cấu trúc dự án.

**Giới hạn:** `SimpleMeterRegistry` chứng minh counters và Timer được cập nhật, **không chứng minh exporter Prometheus đã scrape, histogram buckets đã được xuất đúng hoặc traces xuyên MCP đã được nối**. Những việc đó cần integration test exporter và transport riêng.

## 15. PromQL: đọc số lần gọi, error rate, timeout rate và p95

Khi dùng **Prometheus registry** với các metric custom trong bài, tên Micrometer thường được chuyển từ dấu chấm sang dấu gạch dưới và bổ sung hậu tố như `_total` cho counter hoặc `_seconds_bucket` cho timer histogram. **Phải xác minh tên thực tế ở endpoint được bảo vệ `/actuator/prometheus`**, vì quy tắc naming và exporter version có thể khác.

Các truy vấn dưới đây giả định tên series:

- `app_mcp_tool_attempts_started_total`
- `app_mcp_tool_attempts_completed_total`
- `app_mcp_tool_duration_seconds_bucket`

### 15.1. Requests/giây và số lần trong 5 phút

```promql
sum by (server_id, tool) (
  rate(app_mcp_tool_attempts_started_total[5m])
)
```

```promql
sum by (server_id, tool) (
  increase(app_mcp_tool_attempts_started_total[5m])
)
```

Truy vấn đầu là **attempts/giây trung bình trong cửa sổ 5 phút**; muốn đổi thành attempts/phút có thể nhân 60. Truy vấn thứ hai cho số attempts tăng trong cửa sổ, và Prometheus có thể ngoại suy giá trị fractional do sampling/counter reset; không nhất thiết là một số nguyên chính xác của log nghiệp vụ.

### 15.2. Error rate theo từng tool

```promql
sum by (server_id, tool) (
  rate(
    app_mcp_tool_attempts_completed_total{
      outcome=~"tool_error|rpc_error|transport_error|timeout"
    }[5m]
  )
)
/
clamp_min(
  sum by (server_id, tool) (
    rate(app_mcp_tool_attempts_completed_total[5m])
  ),
  0.000001
)
```

Truy vấn phản ánh chính sách ở mục 5: `cancelled` và `unknown` nằm trong **mẫu số**, không nằm trong tử số. Nếu nhóm vận hành chọn một định nghĩa SLI khác, **đổi truy vấn và chú thích dashboard cùng lúc**.

`clamp_min` tránh phép chia với mẫu số gần 0, **không khiến số liệu có ít sample trở nên đáng tin**. Với lưu lượng 0, có thể không xuất hiện một time series ở kết quả; alert cần xử lý thiếu dữ liệu theo policy.

### 15.3. Timeout rate

```promql
sum by (server_id, tool) (
  rate(
    app_mcp_tool_attempts_completed_total{outcome="timeout"}[5m]
  )
)
/
clamp_min(
  sum by (server_id, tool) (
    rate(app_mcp_tool_attempts_completed_total[5m])
  ),
  0.000001
)
```

Đây là **timeout của MCP Client attempt** được wrapper ghi, không phải toàn bộ timeout của model hay downstream. Nếu Shipping API timeout rồi Server trả `isError=true` đúng hạn, Client outcome là `tool_error`, không phải `timeout`.

### 15.4. p95 latency từ histogram

Khi Timer/exporter phát các bucket đã cấu hình:

```promql
histogram_quantile(
  0.95,
  sum by (le, server_id, tool) (
    rate(app_mcp_tool_duration_seconds_bucket[5m])
  )
)
```

Kết quả đơn vị **giây** theo Prometheus Timer histogram. Để hiển thị ms, nhân 1.000 trong dashboard. Query phải có nhãn `le` cho classic histogram; nếu dùng native histogram/registry khác, cú pháp có thể khác.

**Không tính p95 toàn cụm bằng `avg(p95_của_từng_instance)`.** Phải tổng hợp buckets trước rồi mới tính quantile. Nếu histogram không được bật, `_bucket` có thể không tồn tại; metric counter/timer thông thường không tự cho phép suy ra p95.

### 15.5. Top công cụ nhiều lỗi tuyệt đối

```promql
topk(
  10,
  sum by (server_id, tool) (
    increase(
      app_mcp_tool_attempts_completed_total{
        outcome=~"tool_error|rpc_error|transport_error|timeout"
      }[1h]
    )
  )
)
```

Dùng cùng lúc với top error rates để tránh bỏ qua công cụ ít lưu lượng nhưng có tỷ lệ thất bại cao.

### 15.6. Query cần lọc theo môi trường thực tế

Nếu monitoring chứa dev, staging, prod hoặc nhiều cụm, thêm nhãn `environment`/`cluster` của deployment (khi đã cấu hình) để không trộn môi trường. Không để dashboard “prod p95” vô tình tổng hợp cả load test staging.

## 16. OpenTelemetry/tracing: tương quan model, MCP và backend

Một trace hữu ích cho phép khoanh vùng:

- Model lượt đầu chậm hay tool phase chậm?
- Tool callback đang chờ semaphore hay đã gửi `tools/call`?
- MCP Server mất thời gian ở handler hay Shipping API?
- Có retry nào tạo thêm attempts?
- Timeout ở Host hay ở downstream?
- Response tới muộn sau deadline hay trước khi Host ngừng chờ?

### 16.1. Span names và thuộc tính được phép

Ví dụ các attributes **có cardinality hợp lý**:

```text
span: app.mcp.client.tools_call
  mcp.server.id = "shipping-prod"
  mcp.tool.name = "shipping.quote"
  mcp.transport = "stdio"
  mcp.protocol.version = "2025-06-18"
  app.tool.attempt.number = 2
  app.tool.outcome = "timeout"
  app.workflow.class = "shipping_quote"
```

Tên span/attribute ở trên là **quy ước của ứng dụng**, không phải danh sách thuộc tính OpenTelemetry semantic conventions bắt buộc. Chỉ dùng `configuredServerId` tin cậy; không đặt raw order ID, customer email, token, prompt hoặc structured content vào span attributes.

**Chú ý:** `attempt.number` chỉ nên là số nhỏ đã giới hạn trong span, không nhất thiết dùng làm metric tag; giá trị request ID và correlation có thể được đưa vào tracing metadata có phân quyền nếu policy cho phép, nhưng không được biến thành metric dimension.

### 16.2. Gắn Observation quanh adapter

Micrometer Observation có thể dùng để tạo span/timer theo instrumentation và registry đã cấu hình. Một mô hình **giả mã Java theo API Observation**:

```java
// Ví dụ minh họa trong ứng dụng có ObservationRegistry đã cấu hình.
// Đừng dùng cùng tên metric với Timer custom nếu điều đó đếm trùng.

Observation observation =
        Observation.createNotStarted("app.mcp.client.tools_call",
                observationRegistry)
            .lowCardinalityKeyValue("mcp.server.id", configuredServerId)
            .lowCardinalityKeyValue("mcp.tool.name", originalToolName);

observation.start();
try (Observation.Scope scope = observation.openScope()) {
    return mcpGateway.callTool(arguments);
} catch (Exception exception) {
    observation.error(exception);
    throw exception;
} finally {
    observation.stop();
}
```

Cần đối chiếu **đúng Micrometer/Spring AI version**, cấu hình ObservationHandlers/tracing bridge, export sampling và cách MCP SDK chuyển context. Việc tạo một Observation ở Host **không tự làm span phía Server trở thành child** khi đi qua STDIO/HTTP.

### 16.3. Chuyển context qua MCP không được tự giả định

Với HTTP, tracing có thể chuyển qua headers nếu instrumented HTTP client/server có hỗ trợ và header đó được phép. Với STDIO, cần cơ chế tương quan tương thích SDK/giao thức; không tự chèn `traceparent` vào `params.arguments` của tool nếu đó không phải tham số nghiệp vụ. Nếu dùng extension, phải ghi rõ hợp đồng và version.

Khi không có propagation, đo riêng hai phía và liên hệ bằng **timestamp, configured server ID, request correlation phù hợp và logs có kiểm soát**. Không tạo một trace graph giả khẳng định quan hệ parent/child mà hệ thống chưa truyền.

### 16.4. Span của model khác span tool

Một model call có thể cần nhiều tokens và thời gian, không phụ thuộc tốc độ MCP Server. Phải tách `model.provider.request` khỏi `mcp.client.tools_call`. Khi model lượt cuối timeout **sau khi tool ghi đã commit**, trace phải cho thấy tool thành công và model thất bại; ứng dụng không được tự retry tool vì nhìn thấy overall chat exception.

## 17. Gắn metric với retry, cancellation và late response

### 17.1. Một attempt chỉ có một terminal outcome

Một mẫu state machine instrumentation:

```mermaid
stateDiagram-v2
    [*] --> STARTED: Gửi MCP attempt
    STARTED --> SUCCESS: Nhận result isError!=true và hợp đồng hợp lệ
    STARTED --> TOOL_ERROR: Nhận result isError=true
    STARTED --> RPC_ERROR: JSON-RPC error
    STARTED --> TRANSPORT_ERROR: Disconnect/parse lỗi transport
    STARTED --> TIMEOUT: Client deadline exceeded
    STARTED --> CANCELLED: Cancellation được xác nhận ở Host
    STARTED --> UNKNOWN: Không phân loại được
    TIMEOUT --> LATE_RESULT: Response tới muộn (sự kiện riêng)
    SUCCESS --> [*]
    TOOL_ERROR --> [*]
    RPC_ERROR --> [*]
    TRANSPORT_ERROR --> [*]
    CANCELLED --> [*]
    UNKNOWN --> [*]
    LATE_RESULT --> [*]
```

**Đây là mô hình đo lường của ứng dụng**, không phải MCP protocol state machine. Một attempt đã được ghi terminal `TIMEOUT` không chuyển lại `SUCCESS` trong counter completed khi một response muộn tới: thay vào đó, ghi `late_response` và thực hiện reconciliation nếu có tác dụng phụ.

### 17.2. Sự kiện late response phải được đo riêng

Nếu Server trả một result sau khi Client timeout, có thể đo:

- `app.mcp.tool.late_responses` tăng một lần;
- thời gian chênh giữa mốc timeout và lúc nhận late result, nếu transport còn quan sát được;
- outcome thật của backend nếu được xác minh;
- số thao tác cần reconciliation và thời gian xử lý.

Không phải mọi Client/transport đều giữ khả năng thấy late response sau khi pending request đã bị xóa. Khi không thấy nó, **không báo late_response=0 như bằng chứng Server không tiếp tục xử lý**; chỉ là Client không quan sát được event.

### 17.3. Retry amplification

Một logical call có thể sinh nhiều attempts. Theo dõi:

```text
retry_amplification =
    mcp_attempts_started
    / logical_tool_calls_started
```

Hệ số 1,0 thường là một attempt trên mỗi logical call. Hệ số 1,6 có thể là nhiều retry hoặc calls phụ thêm; cần kiểm tra đúng quan hệ mapping và cùng cửa sổ. Không dùng công thức đó nếu một logical call cố ý bao gồm nhiều MCP calls với nghĩa khác nhau mà chưa tách khái niệm.

Một câu hỏi người dùng có thể gọi nhiều tools độc lập; đó **không tự là retry amplification**. Cần có `logicalInvocationId` trong trace nội bộ (không làm label) để xác nhận attempts nào thuộc cùng logical action.

### 17.4. Cancellation không chứng minh rollback

Khi Host timeout và gửi `notifications/cancelled` (nếu SDK/phiên bản hỗ trợ), có thể đo hai chỉ số:

- Client yêu cầu cancel: `cancellation_requested`.
- Backend có xác nhận dừng trước side effect hay không: `cancellation_effective` hoặc trạng thái nghiệp vụ tương ứng, chỉ khi có bằng chứng.

Không gọi cả hai đều `cancelled` rồi cho rằng không có giao dịch được thực hiện. Với `orders.cancel`, `payments.refund` và `email.send`, trạng thái `UNKNOWN` có thể cần được reconcile bằng operation ID/idempotency thay vì retry mù.

## 18. Quan sát khi danh mục, phiên và Server thay đổi

Lời gọi theo từng tool không chỉ có tên tool. Trong Host nhiều MCP Servers, cần giữ khóa:

```text
ToolKey = (configuredServerId, originalMcpToolName)
ConnectionIdentity = (configuredServerId, connectionEpoch)
```

Một Server có thể thay đổi tool list, schema hoặc phiên kết nối. Khi Client nhận `notifications/tools/list_changed` trong phiên có công bố `listChanged`:

1. Ghi metric/event refresh (nếu Host xử lý).
2. Gọi lại `tools/list` với toàn bộ pagination.
3. Validate kết quả và publish snapshot mới nguyên tử.
4. Rebuild/adjust callbacks cho request mới sau khi kiểm tra policy.
5. Ghi `catalogGeneration` vào trace/log nội bộ khi cần.
6. Không cho callbacks của epoch cũ vượt qua execution gate.

**Không dùng `list_changed` để suy ra Server đã thương lượng lại capabilities**; phiên bản giao thức/capabilities thuộc handshake. Nếu Server reconnect/reinitialize, ghi `connection_epoch` mới trong telemetry **tracing/logs**, nhưng không tạo một metric label epoch tăng vô hạn.

### 18.1. Các metric bổ trợ cho lifecycle

| Metric | Tại sao có ích? |
| --- | --- |
| `app.mcp.client.connections.ready` | Biết Server nào đang khả dụng. |
| `app.mcp.client.reconnects` | Nhận diện flapping connection. |
| `app.mcp.catalog.refresh.failures` | Danh mục có lỗi khi refresh/phân trang. |
| `app.mcp.catalog.tools.count` | Số tools đã publish theo từng Server. |
| `app.mcp.tool.policy.decisions` | Biết model/Host thường bị chặn công cụ nào. |
| `app.mcp.tool.schema.violations` | Phát hiện contract drift sau deploy. |

Chỉ dùng số phiên/epoch làm **giá trị event log/trace** hoặc metric aggregate theo Server, không gắn epoch vào nhãn Prometheus nếu nó không bị giới hạn.

### 18.2. Nhiều Server và trùng tên tool

`orders-prod/search` và `catalog-external/search` là **hai tool khác nhau**. Nếu chỉ dùng label `tool="search"` và bỏ `server_id`, một Server có lỗi cao có thể bị che bởi Server còn lại. Trên dashboard, nên lọc/nhóm theo cả hai và thêm transport/environment khi cần.

Không lấy `serverInfo.name` tự công bố để quyết định một Server có đặc quyền nội bộ; đó là metadata, không phải identity bảo mật.

## 19. Load test và tìm nút thắt hiệu năng

Metric chỉ phát huy giá trị khi được dùng để quyết định tối ưu thật, không phải chạy theo một con số p95 mà không biết nguyên nhân.

### 19.1. Ba kiểu tải cần thử

| Kiểu tải | Mục tiêu | Quan sát |
| --- | --- | --- |
| **Steady state** | Lưu lượng tương đối ổn định. | Baseline throughput, p50/p95, error/timeout rate. |
| **Burst traffic** | Tăng đột ngột số tool calls. | Queue wait, inflight, pool saturation, load shedding. |
| **Fault/degradation** | Downstream tăng độ trễ hoặc lỗi. | Retry amplification, timeout classification, circuit breaker và recovery. |

Với Server dùng STDIO, số process, mức CPU/RAM và giới hạn concurrent requests có thể khác HTTP Server chạy tập trung. Không giả định mọi transport có cùng throughput hay cùng overhead.

### 19.2. Một quy trình đo và tối ưu

1. **Đặt baseline**: số calls/s, p50/p95/p99, success/timeout rate theo tool.
2. **Tái hiện tải**: lượng requests/tenants phù hợp môi trường test, không dùng credential sản xuất hoặc dữ liệu nhạy cảm.
3. **Đọc trace**: xác định chặng chậm nhất, phân biệt model/provider, callback queue, transport và downstream.
4. **Tối ưu đúng tầng**: ví dụ giảm query DB, thêm index, giới hạn retry, điều chỉnh pool, cache an toàn, giảm số tool calls không cần thiết.
5. **Chạy lại cùng workload**: so throughput, p95, lỗi, CPU/memory và tỷ lệ timeout.
6. **Kiểm tra hậu quả**: cải thiện p95 nhưng tăng lỗi hoặc giảm tính nhất quán dữ liệu không phải tối ưu thành công.

### 19.3. Đừng tối ưu sai bằng cách giảm timeout quá mức

Nếu `shipping.quote` p95 là 1,8 giây, đặt MCP Client timeout 500 ms có thể làm dashboard “response time” thấp hơn nhưng timeout rate tăng mạnh; đây là **cắt ngắn công việc**, không phải cải thiện hiệu năng.

Tối ưu hợp lệ nên cải thiện **tốc độ và tỷ lệ hoàn tất có ích**. Cần xem p95 **đi cùng success/error rate** và định nghĩa timeout. Nếu latency chỉ đo trên success mà bỏ timeout, dashboard có thể đưa ra kết luận sai.

### 19.4. Công cụ đọc và công cụ ghi có chính sách khác

Một tool đọc như `catalog.search` có thể retry có giới hạn khi lỗi transient và còn deadline. Một tool ghi như `payments.refund` không được tự retry chỉ vì Client timeout. Với tool ghi, KPI quan trọng gồm:

- tỷ lệ outcome `unknown`;
- thời gian reconciliation;
- số lần idempotency dedupe;
- số lỗi quyền/approval;
- số side effect trùng (mục tiêu thường là 0);
- p95 completion xác thực, không chỉ client timeout.

Đừng hy sinh tính đúng đắn giao dịch để tối ưu độ trễ tổng hợp.

## 20. Ma trận kiểm thử metrics, tracing và timeout theo tool

Kiểm thử observability không cần phụ thuộc vào model tạo ngôn ngữ tự nhiên. Có thể dùng **fake MCP Client/Server**, scripted tool results, clock giả, `SimpleMeterRegistry` và spy ghi số lần gọi thật. Sau đó bổ sung integration test trên STDIO/Streamable HTTP để kiểm tra exporter và tracing.

| Mã | Tình huống | Chỉ số và assertion phải đúng |
| --- | --- | --- |
| MET-01 | Một `tools/call` thành công. | Started +1, completed `success` +1, Timer count +1. |
| MET-02 | Hai lần gọi tool khác nhau. | Phân tách `server_id`/`tool`, không gộp sai. |
| MET-03 | Một logical call, hai MCP attempts do retry. | Logical calls +1, attempts started +2, mỗi attempt có outcome riêng. |
| MET-04 | Server retry downstream ba lần. | Downstream attempts +3; MCP Client attempt không tự tăng thành +3. |
| MET-05 | `CallToolResult.isError=true`. | `tool_error` +1, không ghi `success`. |
| MET-06 | JSON-RPC `error`. | `rpc_error` +1, không ghi `tool_error` nếu không có CallToolResult. |
| MET-07 | STDIO process EOF khi chờ. | `transport_error` +1, Timer count +1. |
| MET-08 | HTTP session lỗi. | `transport_error` hoặc nhóm lỗi phù hợp; không giả business success. |
| MET-09 | MCP Client deadline hết. | `timeout` +1, Timer record xấp xỉ thời gian chờ thật. |
| MET-10 | Shipping API timeout nhưng Server trả lỗi tool đúng hạn. | Server downstream timeout +1; Client chỉ `tool_error` +1. |
| MET-11 | Model lượt đầu timeout chưa gọi tool. | Model timeout metric tăng; MCP tool attempts không tăng. |
| MET-12 | Model lượt cuối timeout sau tool thành công. | Tool `success` giữ nguyên; model timeout ghi riêng, không gọi lại tool ghi. |
| MET-13 | Tool bị policy chặn trước MCP. | Policy deny +1; MCP attempt started/completed không tăng. |
| MET-14 | Input/schema lỗi trước MCP call. | Validation metric tăng; không có MCP attempt nếu Host đã chặn. |
| MET-15 | Tool Server handler lỗi validation sau MCP call. | Client đo đúng RPC hoặc tool error theo surface thực tế. |
| MET-16 | Một attempt ném exception bất ngờ. | Completed `unknown` +1, Timer count +1, không làm mất exception. |
| MET-17 | Host gửi cancellation. | Ghi cancel requested, không tự khẳng định backend rollback. |
| MET-18 | Response tới muộn sau Client timeout. | Không tạo completed success lần hai; late response metric tăng nếu quan sát được. |
| MET-19 | Late response không còn quan sát được vì transport đóng. | Không suy ra backend chưa chạy chỉ vì late response count = 0. |
| MET-20 | Tool ghi timeout sau khi đã commit. | Trạng thái UNKNOWN/reconcile; không retry mù, audit ghi đúng. |
| MET-21 | Hai Server cùng công bố `search`. | Metrics phân biệt theo `configuredServerId`. |
| MET-22 | Server ngoài công bố tool name mới liên tục. | Không tạo label vô hạn; nhóm `other` hoặc chặn theo registry. |
| MET-23 | User A/B cùng Host. | Không dùng user ID/order ID làm metric tag; không lộ nội dung trace. |
| MET-24 | Host reconnect sau Server restart. | Metrics theo Server/tool tiếp tục; connection epoch không làm nổ labels. |
| MET-25 | `tools/list_changed` khi refresh. | Catalog refresh metrics tách với tool execution attempts. |
| MET-26 | Callback cũ bị gọi sau connection CLOSED. | Execution gate chặn; không có MCP attempt thực sự. |
| MET-27 | Tool nhanh nhưng queue lâu. | Callback duration cao, Server handler duration thấp; trace hiện queue span. |
| MET-28 | Histogram có 100 samples. | Tổng count đúng; p95 được tính từ buckets khi exporter hỗ trợ. |
| MET-29 | Histogram chưa bật buckets. | Dashboard p95 không hiển thị số giả; cảnh báo thiếu series. |
| MET-30 | Lưu lượng thấp chỉ một lỗi. | Alert dùng min-volume/window phù hợp, không bắn cảnh báo tùy tiện. |
| MET-31 | Pod restart làm counter reset. | `rate`/`increase` dùng counter semantics; không trừ raw counters theo hai thời điểm. |
| MET-32 | Deployment có vùng dev/staging/prod. | Query production không vô tình tổng hợp test environment. |
| MET-33 | Trace sampling 10%. | Metrics vẫn đếm mọi attempt; không suy total requests từ raw spans. |
| MET-34 | Prometheus scrape không thành công. | Test phân biệt không có dữ liệu với metric value 0. |
| MET-35 | Endpoint `/actuator/prometheus` mở ra Internet. | Security test chặn truy cập trái phép, chỉ scraper có quyền đọc. |
| MET-36 | Backend trả data nhạy cảm trong exception text. | Redaction/log policy chặn secret trong metrics, logs và traces. |
| MET-37 | Caller bị thu hồi quyền giữa hai lượt. | Metrics policy phản ánh deny hiện tại, không có tool ghi ngoài quyền. |
| MET-38 | Nhiều tool attempts song song. | Inflight gauge tăng/giảm đúng, không âm hoặc bị rò sau timeout. |
| MET-39 | Test lỗi khi serialize structured output. | Không ghi success khi contract validation chưa đạt. |
| MET-40 | Tool output chứa prompt injection. | Không biến dữ liệu bên ngoài thành metric label hoặc chính sách thực thi. |

### 20.1. Test luồng retry ở đúng tầng

```text
given logicalInvocation = "shipping.quote"
and retryPolicy permits one retry for a transient read-only failure
and fakeMcpCaller first attempt -> transport_error
and fakeMcpCaller second attempt -> success

when Host invokes logical tool once

then logical_calls_started == 1
and mcp_attempts_started == 2
and mcp_completed{outcome="transport_error"} == 1
and mcp_completed{outcome="success"} == 1
and mcp_duration_timer_count == 2
and model_final_result_uses_successful_second_attempt
```

Test thực tế nên dùng **spy** để chứng minh hai `tools/call` đã thực sự được gửi, không chỉ thấy count +2 từ một bug tăng counter.

### 20.2. Test timeout + late response không đếm hai lần

```text
given MCP Client attempt id=41 and client timeout at t=10s
and Server returns a response for id=41 at t=12s

when Client timeout is emitted

then completed_attempts{outcome="timeout"} increases by exactly 1
and attempt_latency is recorded near 10s
and Host does not mark business success

when late response arrives and is observable

then completed_attempts{outcome="success"} does not increase for id=41
and late_response_event_count increases by 1
and business reconciliation is performed if action had side effects
```

Điểm đo lifecycle phải cho phép xác định **một attempt đã terminal**. Nếu SDK đã hủy pending response và không bao giờ đưa late result lên Host, integration test vẫn phải xác minh **không có double counting** tại Client; Server có thể có số liệu riêng về handler hoàn thành.

### 20.3. Test histogram và Prometheus exporter thật

`SimpleMeterRegistry` không tạo ra cùng kết quả export như Prometheus registry. Để kiểm tra p95 dashboard, nên có integration test:

1. Khởi tạo Spring Boot test context với Prometheus registry.
2. Gọi vài MCP attempts giả có latency được kiểm soát.
3. Scrape endpoint trong môi trường test có quyền truy cập.
4. Kiểm tra series và labels thực tế: `_count`, `_sum` và các `_bucket` khi histogram được bật.
5. Kiểm tra PromQL/dashboard có đúng tên metric/label sau conversion.
6. Xác minh không xuất hiện `orderId`, `userId`, raw arguments hoặc tokens.

Không nên assert p95 chính xác bằng một phép tính tùy ý trên mẫu cực nhỏ: histogram p95 là **ước lượng từ buckets**, và time-series scrape/rate có tính chất cửa sổ.

## 21. Kịch bản vận hành: theo dõi một đợt chậm và xác định nguyên nhân

Giả sử dashboard báo `shipping-prod / shipping.quote`:

| Chỉ số | Trước deploy | Sau deploy |
| --- | ---: | ---: |
| MCP calls/giây | 20 | 20 |
| p50 Client latency | 170 ms | 180 ms |
| p95 Client latency | 800 ms | 3,5 s |
| Timeout rate | 0,1% | 4,2% |
| Tool error rate | 0,8% | 1,0% |
| Retry amplification | 1,04 | 1,60 |
| Downstream Shipping API p95 | 500 ms | 3,1 s |
| MCP Server queue p95 | 30 ms | 60 ms |

Những số này là **dữ liệu minh họa**. Chúng gợi ý Shipping API chậm làm tăng timeout và retry; không chứng minh nguyên nhân tuyệt đối khi chưa xem traces/changes.

### 21.1. Quy trình điều tra theo bằng chứng

1. **Xác định phạm vi:** chỉ `shipping.quote` chậm hay mọi tools trên Server?
2. **Kiểm tra thời điểm:** thay đổi có trùng lúc deploy, config timeout/retry, hoặc sự cố downstream?
3. **So Client với Server:** nếu cả hai p95 tăng tương tự, nhiều khả năng nằm trong handler/downstream; nếu chỉ Client tăng, xét transport/queue/network.
4. **Truy trace một số requests chậm:** xem thời gian model, callback wait, Server handler, Shipping API, retry.
5. **Kiểm tra số attempts:** retry amplification tăng có khiến Shipping API quá tải hơn không?
6. **Soạn hành động giảm tải:** giới hạn retry/concurrency, bật circuit breaker, thay timeout hợp lý hoặc rollback release nếu cần.
7. **Kiểm chứng lại:** xem p95, timeout rate, error rate và completed business requests cùng cải thiện hay không.

### 21.2. Ba kết luận sai cần tránh

- **“p50 không đổi, hệ thống vẫn ổn.”** p95 và timeout tăng có thể làm nhiều người dùng đợi lâu.
- **“Giảm Client timeout sẽ sửa p95.”** Cắt request sớm có thể tăng tỷ lệ thất bại.
- **“Nhiều tool errors tức là model chọn sai công cụ.”** Có thể backend timeout hoặc Server trả lỗi nghiệp vụ; trace/response surface quyết định nguyên nhân.

### 21.3. Báo cáo sau sự cố

Một báo cáo tốt nên có: thời gian bắt đầu/kết thúc, Server/tool bị ảnh hưởng, sample counts, biểu đồ p95/error/timeout trước–sau, root cause có bằng chứng, mitigation, ảnh hưởng nghiệp vụ, số giao dịch có outcome UNKNOWN và kế hoạch test ngăn tái phát.

Không chụp/công bố raw tool results chứa dữ liệu người dùng khi chia sẻ báo cáo incident.

## 22. Bài tập thực hành và thảo luận

### Bài 1. Số lần gọi tăng do retry

Một yêu cầu người dùng làm model chọn `orders.lookup` một lần. MCP Client gọi hai attempts vì lần đầu timeout; Server nhận cả hai. `logical_calls=1`, `client_attempts=2`, `server_handlers=2`.

Hãy phân biệt ba bộ đếm. Đâu là số hợp lý để đo **nhu cầu nghiệp vụ**, đâu là số để đo **lưu lượng tải lên MCP Server**?

### Bài 2. Tính error rate và timeout rate

Trong một cửa sổ 10 phút của `catalog.search` có: 400 success, 20 tool errors, 5 RPC errors, 10 transport errors, 15 timeouts, 30 cancelled và 20 unknown. Hãy tính error rate và timeout rate theo quy tắc bài này (mọi terminal outcome nằm trong mẫu số; cancelled/unknown không nằm trong tử số lỗi).

**Gợi ý:** tổng completed = 500; lỗi tính vào tử số = 50; error rate = 10%; timeout rate = 3%.

### Bài 3. Downstream timeout nhưng Client không timeout

Shipping API hết hạn, Server trả `CallToolResult.isError=true` trước deadline Client. Team tăng `client_timeout_count` và `tool_error_count` cùng lúc cho một attempt.

Hãy chỉ ra lỗi đếm đôi. Cần đo downstream timeout và Client outcome ở hai nơi như thế nào?

### Bài 4. p95 tổng cụm

Ba pods có số lượng requests khác nhau; mỗi pod xuất một giá trị p95. Nhóm vận hành tính trung bình p95 của ba pods làm p95 toàn hệ thống.

Vì sao không đúng? Hãy mô tả cách dùng histogram buckets để tính p95 toàn cụm bằng `histogram_quantile`.

### Bài 5. Giảm timeout nhưng tỷ lệ lỗi tăng

`orders.lookup` có p95 là 1,2 giây. Một developer giảm MCP Client timeout xuống 500 ms; sau đó dashboard p95 của các request hoàn tất nhanh giảm nhưng timeout rate tăng từ 0,2% lên 15%.

Có thể kết luận ứng dụng nhanh hơn và đáng tin hơn không? Cần so SLO nào?

### Bài 6. Tool name động tạo cardinality

MCP Server bên ngoài liên tục công bố `report_001`, `report_002`, ... mỗi lượt chạy, và Host đưa nguyên tool name thành Prometheus label.

Điều gì xảy ra với time-series cardinality? Hãy xây giới hạn catalog/allowlist và chính sách `other` để không gây bùng nổ labels.

### Bài 7. Kết quả tới muộn sau timeout

Client chờ `payments.refund` 10 giây rồi timeout; Server trả success ở giây 12. Có nên sửa bộ đếm `timeout` thành `success` khi response muộn? Phân biệt metric Client terminal outcome với kết quả nghiệp vụ đã reconcile.

### Bài 8. Model cuối lỗi sau tool thành công

`orders.cancel` thành công và backend đã commit. Sau đó provider model lỗi khi sinh câu trả lời. Host ghi toàn workflow là failure rồi retry cả `orders.cancel`.

Hãy đề xuất cách trace span riêng, lưu outcome của tool, ngăn retry thao tác ghi và báo trạng thái chính xác.

### Bài 9. Log chứa dữ liệu cá nhân

Một developer gắn `orderId`, `customerEmail` và raw `arguments` vào `Counter.tags(...)` để debug. Vì sao nguy hiểm cả về bảo mật lẫn hiệu năng? Những giá trị nào nên nằm trong metrics, những gì chỉ được phép trong logs có redaction?

### Bài 10. Hai Server cùng công bố `search`

Host có `orders-prod/search` và `knowledge-external/search`. Dashboard chỉ nhóm theo `tool="search"`. Server ngoài lỗi 90% nhưng tổng error rate của `search` chỉ 3%.

Cần đổi key/grouping như thế nào để tìm đúng Server có lỗi? Vì sao `serverInfo.name` không nên là identity bảo mật?

### Bài 11. Đếm policy denial

Host chặn `admin.exportAllOrders` vì người dùng không có quyền và không gửi `tools/call`. Có nên tăng `MCP attempts` không? Hãy thiết kế counter policy riêng và test không phát request thực tế.

### Bài 12. Không có dữ liệu và số 0

Một dashboard sau deploy không thấy metric p95 của `shipping.quote`. SRE diễn giải “latency = 0 ms”. Những khả năng khác là gì: exporter không scrape, tool không được gọi, histogram không bật, tên metric đổi, hoặc lỗi datasource?

### Bài 13. Truyền trace qua STDIO

Host có OpenTelemetry spans nhưng MCP Server chạy STDIO không nhận trace context. Có thể khẳng định trace Server là child của Host không? Hãy nêu cơ chế tương quan được kiểm chứng và những gì không được thêm vào tool arguments.

### Bài 14. Load test sau thay đổi retry

Sau một đợt tối ưu, p95 `shipping.quote` giảm nhẹ nhưng retry amplification tăng từ 1,1 lên 2,2, downstream CPU đạt 95% và timeout tăng. Bạn có nên kết luận tối ưu thành công? Hãy đề xuất cách so throughput hữu ích, p95, error/timeout rate và tài nguyên.

### Bài 15. Thiết kế SLO riêng cho tool ghi

`payments.refund` có p95 Client latency 300 ms nhưng 1% attempts timeout ở trạng thái UNKNOWN và có 2 giao dịch bị gửi lặp. Hãy chọn SLI/SLO ưu tiên cao hơn p95, đưa ra cách dùng idempotency/reconciliation và kiểm thử chống giao dịch trùng.

## 23. Checklist triển khai quan sát MCP trong Spring AI

Trước khi phát hành một ứng dụng Spring AI + MCP có monitoring, hãy xác minh:

- [ ] Đã ghi rõ **logical calls**, MCP Client attempts, Server executions và downstream attempts là các đơn vị đếm khác nhau.
- [ ] Counters started/completed và inflight gauge có định nghĩa, phạm vi và lifecycle nhất quán.
- [ ] Mỗi terminal MCP attempt ghi **đúng một** outcome; late response là sự kiện riêng.
- [ ] `CallToolResult.isError`, JSON-RPC error, transport error, timeout và cancellation được phân loại riêng.
- [ ] Thời gian đo callback, Client, Server, downstream và model **không bị gộp** thành một metric mơ hồ.
- [ ] Timers ghi **cả lỗi/timeout**, không chỉ những request thành công.
- [ ] Có histogram/SLO buckets phù hợp để tính p95/p99 trên nhiều instances.
- [ ] Dashboard phân biệt **error rate, timeout rate, cancelled rate, unknown rate** theo định nghĩa rõ.
- [ ] PromQL đã được kiểm tra với **tên metric thực tế** sau exporter mapping.
- [ ] Có dashboard số calls, lỗi tuyệt đối, tỷ lệ lỗi, p95, inflight và retry amplification theo tool.
- [ ] Labels chỉ dùng `configuredServerId`, tool đã duyệt, outcome enum và những trường hữu hạn.
- [ ] Không dùng user/order/ticket/transaction/session IDs, token hoặc raw arguments làm metric tags.
- [ ] Tracing được xác minh ở từng tầng; không mặc định Spring AI/MCP SDK tự propagate qua mọi transport.
- [ ] Traces/logs có quyền xem, redaction, sampling và retention theo chính sách dữ liệu.
- [ ] Endpoint Actuator/Prometheus **không công khai** cho người không được phép.
- [ ] Policy denial được đo riêng và **không bị đếm là MCP attempt** nếu chưa gửi request.
- [ ] Metrics phản ánh retries, timeouts và cancellation theo ranh giới đúng.
- [ ] Có cảnh báo cho tool ghi có `UNKNOWN` outcome và reconciliation bị chậm.
- [ ] Khi Server reconnect hoặc catalog đổi, tool names/labels không vượt giới hạn cardinality.
- [ ] Có unit tests Micrometer, integration tests exporter và transport, fault-injection tests.
- [ ] Load test đo đồng thời latency, error rate, timeout rate, throughput và backend saturation.
- [ ] Spring AI, MCP Java SDK, Spring Boot/Micrometer version và transport mode được ghi rõ khi so sánh trước–sau.
- [ ] Mọi thay đổi instrumentation có owner và định nghĩa dashboard/SLI để tránh metric đếm đôi.

## 24. Tổng kết

**Theo dõi số lần gọi, độ trễ, tỷ lệ lỗi và timeout theo công cụ** trong Spring AI + MCP đòi hỏi hiểu đúng **một tool invocation có thể đi qua nhiều lớp và nhiều lần thử**. Hãy đo logical calls ở Host, MCP attempts ở Client, handler executions ở Server và downstream attempts tại backend; không dùng một counter thay cho tất cả.

Đối với mỗi MCP attempt, ghi **một outcome terminal** như `success`, `tool_error`, `rpc_error`, `transport_error` hoặc `timeout`. Định nghĩa error rate và timeout rate bằng tử số/mẫu số rõ ràng; ghi Timer cho cả những attempts thất bại; dùng histogram buckets để tính p95/p99 trên nhiều instances thay vì trung bình phân vị của từng pod.

Spring Boot Actuator/Micrometer có thể hỗ trợ xuất metrics; tracing/logging giúp tìm chặng chậm và lỗi cụ thể. Nhưng cần **xác minh instrumentation của đúng Spring AI/MCP Java SDK và transport**, vì không phải mọi span hoặc trace context tự truyền qua STDIO/HTTP. PromQL và dashboard cũng phải được xác minh bằng metric names thực tế sau export.

Cuối cùng, metrics không chỉ là công cụ tối ưu hiệu năng mà còn phục vụ **độ tin cậy và an toàn**: phân biệt timeout Client với trạng thái nghiệp vụ, không retry mù tool ghi, đo late results/reconciliation, kiểm soát cardinality, không làm lộ dữ liệu qua labels/logs và kiểm thử chống double counting. Một hệ thống được quan sát tốt không chỉ biết **tool nào chậm hoặc lỗi**, mà còn biết **chậm ở đâu, có bao nhiêu lần gọi thật, tác động tới người dùng thế nào và cần sửa lớp nào**.
