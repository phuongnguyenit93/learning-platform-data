# Ngăn thực thi lặp bằng idempotency key ở công cụ có tác động

## Mục tiêu bài học

Trong chương **Xử lý lỗi và tăng độ tin cậy khi gọi công cụ** của module **SPRING_AI_MCP**, bài này giải quyết một rủi ro khó thấy khi kết hợp Spring AI `ChatClient` với MCP Server: **một yêu cầu nghiệp vụ có thể được thực thi thành công ở server nhưng host không nhận được phản hồi; khi host, mô hình hoặc tầng mạng thử lại, tác động có thể xảy ra lần thứ hai**.

Với công cụ chỉ đọc như `get_order_status`, gọi lại thường làm tăng độ trễ và tải hệ thống. Với công cụ có tác động như `cancel_order`, `issue_refund`, `create_ticket`, `reserve_stock` hoặc `send_notification`, một lần gọi lặp có thể làm hủy hai lần, hoàn tiền hai lần, tạo hai bản ghi hoặc gửi thông báo trùng. Cơ chế **idempotency key** giúp backend nhận ra các lần thử thuộc **cùng một ý định hành động** và không áp dụng lại cùng một tác động nghiệp vụ.

Sau bài học, bạn có thể:

- Phân biệt **repeated request**, **retry**, **duplicate delivery**, **replay**, **tool loop** và một **hành động mới có chủ ý**.
- Giải thích tại sao **JSON-RPC `id`**, MCP session ID, HTTP request ID và trace ID **không** phải idempotency key nghiệp vụ.
- Thiết kế key **ổn định giữa các lần thử**, có phạm vi theo tenant/operation/actor và ràng buộc với **fingerprint của payload**.
- Hiểu thuật toán lưu trạng thái `PENDING`, `SUCCEEDED`, `REJECTED`, `UNKNOWN` và cách xử lý khi đang có yêu cầu đồng thời.
- Triển khai ví dụ **transactional deduplication** với PostgreSQL: unique constraint, ghi nhận kết quả và cập nhật đơn hàng trong **cùng transaction**.
- Biết khi nào khóa Redis/`synchronized` hoặc việc lưu kết quả sau khi gọi API bên ngoài **không đủ**.
- Thiết kế đường truyền key từ host Spring AI tới MCP tool mà **không giao quyền quyết định key cho mô hình**.
- Xử lý **timeout sau commit**, retry/backoff, tác động lên hệ thống bên ngoài, retention, kiểm quyền lại và giám sát.
- Viết các ca kiểm thử đồng thời, crash, mất response, đổi payload, đổi user/tenant và chống hoàn tiền trùng.

Ví dụ xuyên suốt: người dùng đã xác thực yêu cầu **“Hủy đơn ORD-1001”**. `ChatClient` sử dụng MCP Client gọi tool `cancel_order` của `orders-prod`. Backend hủy đơn thành công, nhưng kết nối HTTP bị đứt trước khi gửi kết quả. Tác động **không được lặp lại** khi host retry.

> **Lưu ý tương thích:** Model Context Protocol quy định lời gọi `tools/call` theo JSON-RPC, nhưng **không áp đặt một trường `idempotencyKey` chuẩn cho mọi MCP tool hoặc một kho deduplication tự động**. Thiết kế key, nơi lưu và bảo đảm hiệu ứng nghiệp vụ thuộc về ứng dụng, MCP Server và các hệ thống downstream. Ví dụ Java/SQL dựa trên Spring Boot và PostgreSQL để minh họa; API callback của Spring AI/MCP Java SDK thay đổi theo phiên bản. Đừng giả định dùng `@Tool`, `@McpTool` hay cấu hình retry là đã có idempotency.

## 1. “Gọi đúng một lần” khó hơn “gửi đúng một request”

### Tình huống xảy ra lỗi

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant H as Host / Spring AI ChatClient
    participant C as MCP Client
    participant S as MCP Server orders-prod
    participant D as Database
    U->>H: Hủy ORD-1001
    H->>H: Xác thực, kiểm điều kiện, xác nhận
    H->>C: cancel_order(key=K-101)
    C->>S: tools/call (id=17, key=K-101)
    S->>D: UPDATE orders + lưu receipt K-101
    D-->>S: COMMIT thành công
    Note over S,C: Kết nối đứt trước khi response tới client
    C--xH: Timeout / không có kết quả
    H->>C: Retry với CÙNG key K-101
    C->>S: tools/call (id=18, key=K-101)
    S->>D: Tra receipt K-101, không UPDATE lại
    D-->>S: Kết quả cũ
    S-->>C: CallToolResult đã lưu
    C-->>H: Đã hủy ORD-1001
    H-->>U: Kết quả được xác nhận
```

Trong sơ đồ, `K-101` là ký hiệu minh họa, không phải định dạng key nên dùng thực tế. Key thật nên là giá trị khó đoán, chẳng hạn UUID ngẫu nhiên do hệ thống đáng tin tạo.

### Vì sao thiếu response không đồng nghĩa thực thi thất bại?

Một lời gọi có thể thất bại ở nhiều thời điểm:

1. **Trước khi request tới server:** tác động chắc chắn chưa xảy ra nếu chứng minh được request chưa gửi.
2. **Request tới server, chưa bắt đầu xử lý:** có thể an toàn retry, nhưng client thường không chứng minh được điều này.
3. **Đang cập nhật database:** giao dịch có thể commit hoặc rollback.
4. **Sau commit, trước response:** tác động **đã xảy ra** nhưng client báo timeout.
5. **Response được gửi, bị mất giữa đường:** backend hoàn tất, client vẫn không biết.
6. **Client nhận response nhưng UI không nhận:** user bấm lại, dẫn tới yêu cầu mới hoặc retry không chủ ý.

Đối với các trường hợp 3–6, trạng thái nhìn từ client có thể là **UNKNOWN**. Tự gửi lại thao tác ghi với một key mới là cách dễ tạo trùng tác động.

### Mục tiêu đúng của idempotency

Với **cùng một ý định** và **cùng key**:

- Lần thực thi đầu tiên tạo **một kết quả nghiệp vụ**.
- Những lần thử sau **không áp dụng lại tác động**.
- Client có thể nhận lại **kết quả đã ghi nhận** hoặc một trạng thái truy vấn được.
- Nếu cùng key nhưng tham số khác, server **từ chối xung đột**.
- Nếu một yêu cầu khác thật sự được user xác nhận sau đó, hệ thống cần **key mới** và vẫn chịu các bất biến nghiệp vụ tương ứng.

Không nên hứa “exactly-once delivery” cho mạng phân tán. Cách diễn đạt chính xác hơn là hướng tới **hiệu ứng nghiệp vụ không lặp đối với cùng ý định**, trong các ranh giới lưu trữ và downstream mà thiết kế kiểm soát được.

## 2. Phân biệt các loại định danh thường bị nhầm

| Định danh | Ví dụ | Dùng cho | Có chống thực thi lặp nghiệp vụ không? |
| --- | --- | --- | --- |
| **JSON-RPC request `id`** | `17` rồi `18` | Ghép response với một request JSON-RPC. | **Không**; retry thường có ID mới. |
| **MCP session ID** | `Mcp-Session-Id: ...` | Quản lý vòng đời phiên/transport. | **Không**; một phiên có nhiều thao tác. |
| **HTTP request ID** | Header/request log ID | Quan sát một lần gửi qua HTTP. | **Không**, trừ khi ứng dụng xây cơ chế idempotency riêng quanh nó. |
| **Trace ID** | `trace-order-101` | Correlation xuyên dịch vụ, log/traces. | **Không**; một trace có thể chứa nhiều hành động. |
| **Order ID** | `ORD-1001` | Định danh đối tượng nghiệp vụ. | Chỉ là một phần kiểm soát; có thể có nhiều hành động khác nhau trên cùng đơn. |
| **Business command ID** | UUID cho một ý định hủy đơn | Xác định hành động đã được chấp thuận. | **Có thể**, nếu kết hợp với lưu trữ/unique constraint và chính sách đúng. |
| **Idempotency key** | UUID ngẫu nhiên ổn định qua retry | Nhận diện cùng ý định trong một scope. | **Có**, nếu backend kiểm và lưu kết quả nguyên tử. |

**Bất biến cần nhớ:**

```text
Mỗi ý định hành động được chấp thuận → một idempotency key ổn định.
Mỗi lần truyền lại ý định đó         → dùng lại key cũ.
Ý định mới được chấp thuận           → dùng key mới.
JSON-RPC id / HTTP request id        → được phép thay đổi giữa các lần thử.
```

Nếu cùng một lần hủy đơn được gửi dưới `id=17` rồi `id=18`, server phải nhìn **idempotency key và scope nghiệp vụ**, không phụ thuộc JSON-RPC `id`.

## 3. Những công cụ nào cần idempotency?

| Loại tool | Ví dụ | Rủi ro khi retry | Chiến lược |
| --- | --- | --- | --- |
| **Chỉ đọc** | `get_order_status` | Tăng tải, kết quả có thể khác theo thời điểm. | Có thể retry có giới hạn; không nhất thiết cần idempotency key. |
| **Ghi trạng thái có điều kiện** | `cancel_order` | Lặp hành động, audit/notification trùng. | Key + kiểm trạng thái trong transaction + dedupe. |
| **Tạo mới** | `create_ticket` | Sinh nhiều ticket cho cùng yêu cầu. | Key + unique business command ID + trả lại ticket ID cũ. |
| **Tiền/tài chính** | `issue_refund` | Hoàn tiền nhiều lần. | Key + ràng buộc giao dịch/đối soát + downstream idempotency. |
| **Giữ hàng** | `reserve_stock` | Trừ tồn kho/giữ số lượng lặp. | Key + atomic inventory update/hold ID. |
| **Gửi ra ngoài** | `send_email`, `send_webhook` | Nhiều thông báo. | Outbox/deduplication; không giả định nhà cung cấp luôn hỗ trợ idempotency. |
| **Kích hoạt job** | `start_export` | Tạo nhiều job, tốn tài nguyên. | Key + trả lại job ID đã tạo; quản lý trạng thái chạy. |

Một thao tác `PUT` có vẻ idempotent ở HTTP không chứng minh **toàn bộ chuỗi nghiệp vụ** idempotent. Chẳng hạn việc ghi cùng trạng thái hai lần vẫn có thể phát hai email, hai bản ghi audit hoặc hai webhook nếu các tác động phụ không được kiểm soát.

## 4. Key phải được sinh ở biên tin cậy của ý định

Trong ứng dụng Spring AI, mô hình có thể đề xuất tool `cancel_order` nhưng **không phải chủ thể được quyền tự tạo/phê duyệt một giao dịch**. Host phải phân biệt:

1. **User intent:** người dùng thực sự muốn hủy đơn nào?
2. **Authorization:** người dùng có được hủy đơn đó không?
3. **Approval:** có cần xác nhận thao tác ghi không, và xác nhận ấy còn hiệu lực không?
4. **Command identity:** đây là ý định nào, đã từng được xử lý chưa?
5. **Tool execution:** chuyển đúng command và key đến MCP Server.

### Mô hình host tạo key một lần

```mermaid
flowchart TD
    U["Người dùng yêu cầu hủy đơn"] --> AUTH["Xác thực và kiểm quyền"]
    AUTH --> CONFIRM{"Đã xác nhận hành động cụ thể?"}
    CONFIRM -->|Chưa| STOP["Không gọi tool ghi"]
    CONFIRM -->|Rồi| I["Tạo/persist ActionIntent<br/>với key ngẫu nhiên"]
    I --> CALL["MCP tools/call cancel_order<br/>kèm key cố định"]
    CALL --> RESULT{"Nhận kết quả chắc chắn?"}
    RESULT -->|Thành công| DONE["Ghi nhận trạng thái cuối"]
    RESULT -->|Timeout/unknown| QUERY["Truy vấn trạng thái hoặc retry<br/>VỚI CÙNG KEY"]
    QUERY --> CALL
```

**Không tạo `UUID.randomUUID()` bên trong mỗi lần retry.** Nếu hàm retry sinh key mới, backend thấy đây là hành động khác và deduplication mất tác dụng.

Một thiết kế tốt gắn key với **ActionIntent** đã được xác nhận và lưu đủ bền (database hoặc workflow store), để khi host restart vẫn biết key cũ. Có thể dùng UUID phiên bản ngẫu nhiên hoặc opaque token có entropy cao. Key không phải bí mật cấp quyền, nhưng cần chống đoán/khả năng va chạm và giới hạn độ dài.

### Key không thay phân quyền

Ai đó biết `idempotencyKey` của Alice **không được phép lấy lại kết quả của Alice**, kể cả chỉ là một kết quả cache. Server phải kiểm caller/tenant/quyền **trước khi trả receipt cũ**. Key không phải bearer token hay bằng chứng sở hữu đơn hàng.

### Chỗ đặt key trong hợp đồng MCP

**MCP không bắt buộc một trường idempotency chung** cho `tools/call`. Các lựa chọn của ứng dụng:

- Định nghĩa `idempotencyKey` như một tham số trong **input schema của tool có tác động**, được MCP Client đáng tin cấp từ action intent.
- Dùng một **adapter/extension nội bộ** gắn command ID qua request context hoặc transport metadata nếu cả client/server/SDK cùng hỗ trợ và việc gắn với từng operation được bảo đảm.
- Nếu model-facing schema không nên có trường key, tạo **ToolCallback wrapper ở host** chỉ cho model cung cấp tham số nghiệp vụ, còn wrapper **chèn key đã được host quản lý** vào request gửi MCP Server.

Đừng giả định có thể tùy tiện gửi một HTTP header `Idempotency-Key` mà MCP SDK/server tự xử lý. Một MCP HTTP request có thể mang các message/operation khác nhau tùy transport; extension header phải có hợp đồng rõ về **operation nào được áp dụng**, cách xác thực và xử lý concurrency.

## 5. Hợp đồng tool có tác động với idempotency key

### Tool mô hình nhìn thấy

Khi host có wrapper đáng tin, mô hình chỉ cần khai báo ý định:

```json
{
  "name": "cancel_order",
  "description": "Đề nghị hủy đơn khi host đã xác thực quyền và nhận xác nhận",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "pattern": "^ORD-[0-9]{1,12}$"
      },
      "reason": {
        "type": "string",
        "maxLength": 200
      }
    },
    "required": ["orderId", "reason"],
    "additionalProperties": false
  }
}
```

Model **không được điều khiển** `tenantId`, `actorId`, `approved` hay một idempotency key có quyền thay đổi danh tính. Host liên kết ý định đã xác nhận với key, kiểm lại tham số trước dispatch.

### Request gửi từ host tới MCP Server

Nếu server định nghĩa riêng trường `idempotencyKey` trong input schema:

```json
{
  "jsonrpc": "2.0",
  "id": 17,
  "method": "tools/call",
  "params": {
    "name": "cancel_order",
    "arguments": {
      "orderId": "ORD-1001",
      "reason": "Khách yêu cầu hủy trước khi giao",
      "idempotencyKey": "ca4c33a4-16be-4eaa-9243-304db2f9f8c6"
    }
  }
}
```

Đây là **extension theo hợp đồng tool của bài lab**; không phải field chuẩn cấp giao thức MCP. Khi công bố schema thực tế cho MCP clients, server phải định nghĩa `idempotencyKey` là required nếu thiết kế cần nó. Nếu host muốn ẩn key khỏi model-facing tool, wrapper phải ánh xạ hai schema nhất quán và **vẫn gửi đủ tham số bắt buộc cho server**.

**Không coi key từ client là bằng chứng đã được phê duyệt:** server vẫn phải dựa trên principal đáng tin và kiểm quyền. Các MCP clients khác có thể gọi thẳng server nên không được tin boolean `approved=true` do họ gửi.

### Request retry

```json
{
  "jsonrpc": "2.0",
  "id": 18,
  "method": "tools/call",
  "params": {
    "name": "cancel_order",
    "arguments": {
      "orderId": "ORD-1001",
      "reason": "Khách yêu cầu hủy trước khi giao",
      "idempotencyKey": "ca4c33a4-16be-4eaa-9243-304db2f9f8c6"
    }
  }
}
```

Hai JSON-RPC IDs khác nhau là bình thường. **Cùng key + cùng phạm vi + cùng payload đã chuẩn hóa** là tín hiệu đây là một lần thử lại.

Nếu `reason` hoặc `orderId` đổi trong lần retry, không được tùy tiện dùng lại key rồi cập nhật theo tham số mới; đó là **xung đột payload**, cần được từ chối hoặc tạo một hành động mới sau xác nhận.

## 6. Định nghĩa phạm vi key và fingerprint

Một key đơn độc không đủ. Server cần biết **key thuộc thao tác nào, tenant nào, actor nào và bộ tham số nào**.

### Phạm vi khóa đề xuất

```text
Unique key scope:
  (tenantId, operationName, idempotencyKey)

Stored binding:
  actorSubject
  clientIdentity (nếu chính sách yêu cầu)
  requestFingerprint
  outcome/status
  resultReference or safe result
  createdAt, updatedAt, retentionUntil
```

Khi cùng key quay lại:

1. Server xác thực principal và kiểm quyền với đối tượng hiện tại.
2. Tìm receipt trong phạm vi `tenantId + operationName + key`.
3. Kiểm **actor/client binding**; một actor khác không được lấy kết quả cũ nếu không có quyền/phê duyệt phù hợp.
4. Kiểm **fingerprint trùng** với payload của yêu cầu trước.
5. Nếu thành công trước đó, trả lại kết quả đã ghi nhận **mà không áp dụng effect lần nữa**.
6. Nếu yêu cầu đang chạy, xử lý theo policy `IN_PROGRESS`/wait có hạn, **không chạy song song effect**.
7. Nếu key đã hết hạn, phải xét các **business invariants** trước khi cho thao tác mới.

Có thể chọn unique scope theo principal ngay trong key DB, nhưng phải cân nhắc: việc đổi token, impersonation hợp lệ hoặc thay client không được vô tình tạo duplicate cho cùng một business command. **Định nghĩa scope theo ý nghĩa nghiệp vụ**, đồng thời kiểm actor/quyền khi replay.

### Fingerprint là gì?

**Request fingerprint** là mã băm của **các tham số nghiệp vụ có ý nghĩa**, sau khi chuẩn hóa và cố định cách serialize. Ví dụ cho `cancel_order`:

```text
operation = cancel_order
orderId   = ORD-1001
reason    = Khách yêu cầu hủy trước khi giao
version   = command-v1
```

Nếu lấy JSON bất kỳ, hai object cùng nghĩa nhưng thứ tự key khác nhau có thể cho hash khác nhau. Nên chuẩn hóa theo schema/typed fields, ký tự, enum, các default values và version.

**Không hash cả `idempotencyKey` hoặc JSON-RPC `id` làm fingerprint** vì những giá trị ấy không phải ý nghĩa nghiệp vụ. Không dùng MD5/SHA đơn giản như bằng chứng xác thực; hash chỉ để so sánh payload. Với payload chứa PII có entropy thấp, cân nhắc HMAC hoặc lưu fingerprint bảo vệ theo chính sách để tránh suy đoán từ hash.

### Bảng trạng thái mẫu

| Trạng thái | Ý nghĩa | Lời gọi cùng key tiếp theo |
| --- | --- | --- |
| `PENDING` | Đã tiếp nhận nhưng chưa có kết quả cuối được commit. | Không thực thi lại song song; chờ/tra trạng thái theo policy. |
| `SUCCEEDED` | Effect và receipt đã được commit. | Trả kết quả cũ sau kiểm quyền/fingerprint. |
| `REJECTED` | Kết quả nghiệp vụ cuối cùng bị từ chối theo quy tắc đã định. | Trả cùng kết quả từ chối hoặc yêu cầu lệnh mới theo policy. |
| `UNKNOWN` | Effect downstream có thể đã xảy ra, trạng thái chưa xác minh. | **Không retry mù bằng key mới**; cần truy vấn/đối soát. |
| `EXPIRED` | Hết cửa sổ giữ receipt. | Không tự tin rằng chưa từng có effect; kiểm business invariants. |

Đây là **state machine do ứng dụng thiết kế**, không phải enum hay mã lỗi MCP chuẩn. Một triển khai dùng một database transaction có thể không bao giờ để lại `PENDING` đã commit cho tác vụ local; với tác động ngoại hệ thống, `PENDING/UNKNOWN` thường cần lưu bền qua nhiều transaction.

## 7. Mô hình dữ liệu PostgreSQL cho công cụ hủy đơn

Với **tác động chỉ nằm trong cùng một PostgreSQL database**, có thể đạt tính nguyên tử giữa **ghi receipt** và **thay đổi trạng thái đơn** bằng một transaction.

### Bảng receipt

```sql
CREATE TABLE tool_idempotency (
    tenant_id       VARCHAR(100) NOT NULL,
    operation_name  VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(100) NOT NULL,
    actor_subject   VARCHAR(200) NOT NULL,
    payload_hash    CHAR(64) NOT NULL,
    status          VARCHAR(20) NOT NULL
                    CHECK (status IN ('PENDING', 'SUCCEEDED', 'REJECTED')),
    result_json     TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, operation_name, idempotency_key)
);
```

Điểm quyết định là **PRIMARY KEY/unique constraint ở DB**, chứ không phải một `HashMap` trong JVM. Nhiều replica MCP Server vẫn cùng cạnh tranh trên một khóa duy nhất ở database.

Bảng `orders` minh họa:

```sql
CREATE TABLE orders (
    tenant_id  VARCHAR(100) NOT NULL,
    order_id   VARCHAR(50) NOT NULL,
    status     VARCHAR(30) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, order_id)
);
```

Một lệnh cập nhật có điều kiện:

```sql
UPDATE orders
SET status = 'CANCELLED',
    updated_at = now()
WHERE tenant_id = :tenantId
  AND order_id = :orderId
  AND status IN ('NEW', 'CONFIRMED');
```

Phép cập nhật này giúp bảo vệ **bất biến trạng thái đơn hàng** ngay cả khi hai hành động có key khác nhau cùng muốn hủy một đơn. Nếu `UPDATE` trả `0 rows`, không mặc nhiên tuyên bố đã hủy thành công; cần phân biệt đơn đã bị hủy, không tồn tại, khác tenant hoặc đang ở trạng thái không thể hủy theo chính sách.

### Giao dịch nguyên tử

```text
BEGIN TRANSACTION
  kiểm principal và quyền trên đơn / điều kiện thao tác
  INSERT receipt PENDING, khóa duy nhất theo tenant+operation+key
  IF key đã tồn tại:
      xác minh actor + payload hash
      trả receipt SUCCEEDED/REJECTED (hoặc xử lý đang chạy)
  ELSE:
      UPDATE orders với điều kiện trạng thái và tenant
      ghi result cuối vào receipt (SUCCEEDED/REJECTED)
COMMIT
```

Nếu process chết **trước commit**, cả receipt và thay đổi đơn hàng trong cùng transaction rollback. Nếu chết **sau commit**, receipt và tác động đều tồn tại. Retry với cùng key tra receipt và không cập nhật lần nữa.

**Giới hạn:** bảo đảm trên chỉ bao phủ **cùng database và transaction**. Nếu handler vừa update DB vừa gửi email trực tiếp hoặc gọi payment provider, các hiệu ứng bên ngoài không nằm trong PostgreSQL transaction, cần thiết kế bổ sung.

## 8. Ví dụ Java với Spring Boot và JDBC

Ví dụ dưới đây là **mã minh họa một cốt lõi có thể chuyển thành service Spring Boot**, sử dụng `JdbcTemplate` và `@Transactional`. Nó tập trung vào đường thành công và từ chối nghiệp vụ xác định. Authorization được gọi ở service trước cả việc trả cached result.

### 8.1. Kiểu yêu cầu và kết quả

```java
package com.example.orders;

public record VerifiedCaller(
        String subject,
        String tenantId,
        java.util.Set<String> permissions) {}

public record CancelOrderCommand(
        String orderId,
        String reason,
        String idempotencyKey) {}

public record CancelOrderOutcome(
        String orderId,
        String outcome,
        String message) {}

// Được ứng dụng triển khai dựa vào principal đã xác thực,
// object ownership và chính sách xác nhận hành động.
public interface CancelOrderAuthorization {
    void requireCanCancel(VerifiedCaller caller, String orderId);
}
```

`VerifiedCaller` phải được tạo từ **request context đã xác thực**, không lấy từ `tools/call.arguments`. `CancelOrderCommand.idempotencyKey` do **host/workflow đáng tin** cung cấp; nếu MCP clients không tin cậy có thể gửi trường này, server phải kiểm phạm vi và không coi nó là chứng cứ về approval.

### 8.2. Service deduplication

```java
package com.example.orders;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CancelOrderService {

    private final JdbcTemplate jdbc;
    private final CancelOrderAuthorization authorization;

    public CancelOrderService(
            JdbcTemplate jdbc,
            CancelOrderAuthorization authorization) {
        this.jdbc = jdbc;
        this.authorization = authorization;
    }

    @Transactional
    public CancelOrderOutcome cancel(
            VerifiedCaller caller,
            CancelOrderCommand command) {

        if (caller == null || command == null
                || caller.tenantId() == null
                || caller.subject() == null
                || command.orderId() == null
                || !command.orderId().matches("ORD-[0-9]{1,12}")
                || command.reason() == null
                || command.reason().isBlank()) {
            throw new IllegalArgumentException("Invalid cancel request");
        }

        requireUuidKey(command.idempotencyKey());

        // QUAN TRỌNG: xác thực quyền với đơn trước cả replay kết quả.
        authorization.requireCanCancel(caller, command.orderId());

        String fingerprint = fingerprint(
                command.orderId(), command.reason());

        int inserted = jdbc.update("""
            INSERT INTO tool_idempotency (
                tenant_id, operation_name, idempotency_key,
                actor_subject, payload_hash, status
            )
            VALUES (?, 'cancel_order', ?, ?, ?, 'PENDING')
            ON CONFLICT DO NOTHING
            """,
            caller.tenantId(),
            command.idempotencyKey(),
            caller.subject(),
            fingerprint);

        if (inserted == 0) {
            Receipt previous = jdbc.queryForObject("""
                SELECT actor_subject, payload_hash, status, result_json
                FROM tool_idempotency
                WHERE tenant_id = ?
                  AND operation_name = 'cancel_order'
                  AND idempotency_key = ?
                """,
                (rs, rowNum) -> new Receipt(
                    rs.getString("actor_subject"),
                    rs.getString("payload_hash"),
                    rs.getString("status"),
                    rs.getString("result_json")),
                caller.tenantId(),
                command.idempotencyKey());

            if (previous == null
                    || !caller.subject().equals(previous.actorSubject())
                    || !fingerprint.equals(previous.payloadHash())) {
                throw new IllegalStateException(
                        "Idempotency key conflict");
            }

            // Ví dụ chỉ lưu kết quả xác định dạng JSON đơn giản.
            if ("SUCCEEDED".equals(previous.status())) {
                return new CancelOrderOutcome(
                        command.orderId(),
                        "CANCELLED",
                        "Yêu cầu hủy đã được thực hiện trước đó");
            }
            if ("REJECTED".equals(previous.status())) {
                return new CancelOrderOutcome(
                        command.orderId(),
                        "REJECTED",
                        "Yêu cầu hủy trước đó không được chấp thuận");
            }
            throw new IllegalStateException(
                    "Request with this key is still in progress");
        }

        int changed = jdbc.update("""
            UPDATE orders
               SET status = 'CANCELLED',
                   updated_at = now()
             WHERE tenant_id = ?
               AND order_id = ?
               AND status IN ('NEW', 'CONFIRMED')
            """,
            caller.tenantId(),
            command.orderId());

        String status = changed == 1 ? "SUCCEEDED" : "REJECTED";

        // Dữ liệu kết quả lưu ở đây không chứa PII/secret.
        String safeResult = changed == 1
                ? "{\"outcome\":\"CANCELLED\"}"
                : "{\"outcome\":\"REJECTED\"}";

        jdbc.update("""
            UPDATE tool_idempotency
               SET status = ?, result_json = ?, updated_at = now()
             WHERE tenant_id = ?
               AND operation_name = 'cancel_order'
               AND idempotency_key = ?
            """,
            status, safeResult,
            caller.tenantId(), command.idempotencyKey());

        return new CancelOrderOutcome(
                command.orderId(),
                changed == 1 ? "CANCELLED" : "REJECTED",
                changed == 1
                    ? "Đã hủy đơn thành công"
                    : "Không thể hủy đơn theo trạng thái hiện tại");
    }

    private static void requireUuidKey(String key) {
        if (key == null || key.length() > 100) {
            throw new IllegalArgumentException("Invalid idempotency key");
        }
        try {
            UUID.fromString(key);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException(
                    "Invalid idempotency key");
        }
    }

    private static String fingerprint(String orderId, String reason) {
        try {
            // Canonical representation v1 cho các trường typed.
            // Với input rộng hơn, cần canonicalization/schema version.
            String canonical = "cancel-v1\n"
                    + orderId.length() + ":" + orderId
                    + "\n" + reason.length() + ":" + reason;
            byte[] bytes = MessageDigest
                    .getInstance("SHA-256")
                    .digest(canonical.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(bytes);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }

    private record Receipt(
            String actorSubject,
            String payloadHash,
            String status,
            String resultJson) {}
}
```

### 8.3. Đánh giá chính xác ví dụ

**Điểm đúng của thiết kế minh họa:**

- Receipt và thay đổi đơn hàng được thực hiện **trong cùng transaction** khi dùng một `DataSource`/`PlatformTransactionManager` phù hợp.
- Unique constraint ở PostgreSQL đảm bảo **hai replica không cùng tạo receipt đầu tiên cho cùng scope/key**.
- Nếu có receipt, server kiểm actor và fingerprint trước khi trả kết quả.
- Authorization được kiểm lại **trước khi replay**, tránh việc chỉ cần biết key là xem được kết quả.
- `UPDATE` giới hạn theo tenant và trạng thái, tránh việc một đơn bị chuyển trạng thái không hợp lệ.
- Kết quả replay không làm cập nhật đơn hàng lần nữa.
- Safe result không chứa secret và không trực tiếp serialize entity.

**Những điều chưa phải production-ready:**

1. `Authorization.requireCanCancel` phải được thực hiện thật và không dựa vào `isAdmin`/`tenantId` do model tự gửi. Với kết quả đã thành công trước đó, policy replay có thể cần quyền **xem trạng thái command** riêng để không thất bại khi đơn hiện không còn cancelable; ví dụ giả định `requireCanCancel` kiểm identity/ownership/permission, không phủ định replay chỉ vì trạng thái đã `CANCELLED`.
2. `requireUuidKey` kiểm cú pháp, nhưng **không chứng minh key ngẫu nhiên**. Host tin cậy cần tạo UUID đủ entropy và gắn với action intent.
3. Nếu `reason` có PII hoặc có quy tắc normalize, cần phân loại và dùng HMAC theo chính sách thay cho hash dễ đối chiếu.
4. `result_json` mới ghi một status đơn giản; sản phẩm thực cần lưu **receipt ID, business result, mã lỗi ổn định, version và metadata an toàn** rồi serialize chính xác, không dựa trên message text dịch tự do.
5. `changed==0` không phân biệt “không tồn tại”, “đã hủy bởi lệnh khác”, “đã giao” và “không đủ quyền”; cần error policy/anti-enumeration và state machine nghiệp vụ.
6. Giới hạn thời gian chờ DB/lock, transaction isolation, statement timeout và xử lý deadlock cần được kiểm thử. `INSERT ... ON CONFLICT` với unique constraint có thể chờ giao dịch cạnh tranh; không nên để chờ vô hạn.
7. Ví dụ không triển khai TTL/retention, cleanup, reconciliation, event outbox hay downstream API.
8. Cần giới hạn `reason`, kiểm input schema và chống log injection để tránh lưu nội dung tùy ý quá lớn.
9. Exception sau khi đã ghi bên trong transaction làm transaction rollback; cần ánh xạ lỗi MCP/HTTP rõ ràng và không che giấu trạng thái unknown của tác động ngoài DB.
10. Đừng xem code này như bằng chứng “exactly once” với payment API hoặc email provider: chúng **không nằm trong transaction PostgreSQL**.

### Vì sao không gọi service rồi mới lưu key?

Phản ví dụ:

```text
call cancelOrder(orderId)
  → database changes to CANCELLED
  → process crashes
  → code never inserts idempotency record
retry with same key
  → server sees no record
  → process repeats effect / sends duplicate side effects
```

Giải pháp cho hiệu ứng cục bộ là **unique receipt và effect commit nguyên tử**. Khi hiệu ứng nằm ở hệ thống khác, phải thiết kế phối hợp và reconciliation riêng.

## 9. Hai request cùng key đến đồng thời

Một lỗi phổ biến là check-then-act:

```java
// KHÔNG AN TOÀN khi nhiều threads/replicas xử lý đồng thời.
if (!repository.existsByIdempotencyKey(key)) {
    performBusinessEffect();
    repository.saveKey(key);
}
```

Hai request A và B có thể cùng kiểm `exists=false`, sau đó **cả hai thực thi**. `synchronized` chỉ bảo vệ một JVM; khi có nhiều pod/instance hoặc process restart, khóa trong bộ nhớ không bảo đảm.

### Dùng unique constraint làm điểm phân xử

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as PostgreSQL
    A->>DB: INSERT receipt K (transaction A)
    DB-->>A: inserted=1
    B->>DB: INSERT receipt K (transaction B)
    Note over B,DB: Chờ unique constraint/transaction A
    A->>DB: UPDATE order + receipt SUCCEEDED
    A->>DB: COMMIT
    DB-->>B: conflict, inserted=0
    B->>DB: SELECT receipt K
    DB-->>B: SUCCEEDED + matching fingerprint
    B-->>B: Không gọi effect lần nữa
```

Với PostgreSQL và cách dùng transaction phù hợp, một unique constraint giúp **chỉ một request tạo receipt cho cùng key**. Cơ chế đợi và snapshot phụ thuộc isolation level, lock timeout, SQL thực tế; hãy kiểm thử concurrency trên database thật thay vì chỉ giả lập repository.

### Nếu yêu cầu B đến khi A còn PENDING rất lâu

- Có thể trả trạng thái **“đang xử lý”** hoặc chờ có giới hạn theo policy.
- Không thực thi lại trong lúc key đang được sở hữu hợp lệ.
- Không lấy `PENDING` làm bằng chứng chắc chắn tác động chưa xảy ra.
- Khi deadline/lease hết, phải có cơ chế **recovery với fencing/ownership**, tránh hai workers cùng tin mình được phép thực thi.
- Với payment/notification, xử lý `UNKNOWN` và truy vấn upstream thay vì tự động thử lại bằng lệnh mới.

Một receipt `PENDING` được commit trước hiệu ứng **không tự bảo đảm idempotency** nếu worker chết, lease bị lấy lại và worker cũ vẫn tiếp tục. Phải thiết kế state transitions nguyên tử, lease token/fencing khi cần, hoặc delegate cùng key tới downstream có hỗ trợ dedupe.

## 10. Khi tác động nằm ngoài database: refund, email, webhook

Trường hợp khó hơn `cancel_order` chỉ cập nhật một database là `issue_refund`: MCP Server gọi **payment provider bên ngoài**. Không thể đưa HTTP request đến provider vào cùng PostgreSQL transaction thông thường.

### Tình huống dễ tạo hoàn tiền trùng

```text
MCP Server:
  gọi paymentProvider.refund(amount)
    → provider đã hoàn tiền
    → network timeout
  server không biết kết quả
  retry paymentProvider.refund(amount) với request mới
    → provider hoàn tiền lần nữa
```

Chỉ lưu một receipt sau khi provider trả thành công **không đủ** vì provider có thể đã commit nhưng response mất.

### Giải pháp phối hợp

**1. Dùng idempotency của downstream nếu provider hỗ trợ.** Truyền **cùng một business command ID/key** (theo hợp đồng và giới hạn của provider) cho mọi lần thử của cùng yêu cầu; không tự sinh downstream key mới mỗi lần. Kiểm **scope và TTL của provider**, vì chúng có thể khác hệ thống MCP.

**2. Lưu durable command/outbox trước.** Ghi một bản ghi command/intent và trạng thái trong DB; worker xử lý dựa trên command ID. Dùng unique constraint để không tạo command trùng cho cùng ý định. Outbox cho phép chuyển tiếp event bền vững mà không mất khi process chết.

**3. Có đường đối soát khi outcome UNKNOWN.** Truy vấn provider theo idempotency key, provider transaction ID hoặc operation reference. Nếu provider không hỗ trợ truy vấn/deduplication đáng tin, hệ thống có thể cần **kiểm tra thủ công** thay vì tự retry.

**4. Kiểm bất biến nghiệp vụ độc lập key.** Ví dụ một order/item không được hoàn tiền nhiều hơn số tiền thanh toán; lưu ledger/refund records với unique business reference và kiểm tổng hoàn tiền. Hai keys khác nhau không được phép vượt trần nghiệp vụ.

```mermaid
flowchart TD
    H["Host xác nhận hoàn tiền + actionId"] --> D["Persist refund command<br/>và idempotency receipt"]
    D --> W["Worker/outbox dispatcher"]
    W --> P["Payment provider<br/>same downstream key"]
    P -->|Success| S["Lưu provider refund ID<br/>receipt SUCCEEDED"]
    P -->|Timeout/unknown| U["UNKNOWN: tra provider status"]
    U -->|Đã xử lý| S
    U -->|Chưa xử lý, retry an toàn| W
    U -->|Không xác minh được| E["Escalate / không tự tạo refund mới"]
```

### “Exactly once” thường là kết quả của bất biến nghiệp vụ

Một hệ thống phân tán có thể đạt hiệu ứng tương đương “xử lý một lần” **trong phạm vi hợp đồng cụ thể** bằng dedupe bền, downstream idempotency, transaction/outbox và đối soát. Nhưng không nên hứa một lần gửi duy nhất qua mạng hoặc một lần thực thi duy nhất trong mọi thành phần.

Ví dụ với `send_email`, nhà cung cấp có thể không hỗ trợ idempotency theo khóa. Hệ thống có thể tránh sinh **hai notification jobs** ở DB, nhưng nếu worker gửi thành công rồi crash trước khi ghi `sent=true`, một lần thử lại có thể gửi thêm email. Cần chấp nhận rủi ro, sử dụng provider message ID/dedupe nếu có hoặc thiết kế nội dung/thao tác chịu được duplicate.

## 11. Hướng tích hợp Spring AI ChatClient và MCP Client

`ChatClient` là nơi mô hình có thể **đề xuất thao tác**. MCP Client/ToolCallback là nơi host chuyển đề xuất sang `tools/call`. Idempotency cần hoạt động tại **ranh giới thực thi có chủ đích**, không chỉ ở prompt.

### Hai kiểu tích hợp

| Kiểu | Ai quyết định gọi tool? | Cách quản lý key |
| --- | --- | --- |
| **Host-orchestrated** | Code nghiệp vụ quyết định sau xác thực/xác nhận. | Host tạo và persist `ActionIntent` rồi gọi MCP Client với key cố định; phù hợp với tác động nhạy cảm. |
| **Model-driven tool calling** | LLM đề xuất tool call, host/ToolCallback thực thi sau policy. | Host phải có wrapper gắn action intent đã phê duyệt, chèn key ổn định và giới hạn retries; model không chọn key/approval. |

**Không nên đăng ký tool ghi làm default tool của mọi ChatClient** nếu bất kỳ user nào cũng có thể yêu cầu mô hình gọi. Chỉ cấp callback sau khi policy và workflow đã cho phép; MCP Server vẫn kiểm quyền từng invocation.

### Pseudocode host-orchestrated

```text
handleUserConfirmation(verifiedCaller, confirmedCancel):
    assert caller may cancel target order
    intent = intentStore.getOrCreateForConfirmation(
        confirmationId = confirmedCancel.id,
        actor = verifiedCaller.subject,
        tenant = verifiedCaller.tenant,
        operation = "cancel_order",
        canonicalPayload = confirmedCancel.payload
    )
    // intent.idempotencyKey được persist và không thay khi retry.

    try:
        result = mcpClient.callTool(
            server = "orders-prod",
            name = "cancel_order",
            arguments = {
                "orderId": intent.orderId,
                "reason": intent.reason,
                "idempotencyKey": intent.idempotencyKey
            }
        )
        return verifyAndRecordResult(result)
    catch transportTimeout:
        return RECONCILE_OR_RETRY_WITH_SAME_INTENT(intent)
```

Đây là **pseudocode**, không phải tên API chính thức của MCP Java SDK. `confirmationId` phải được host tạo từ một workflow đáng tin, không nhận chỉ vì mô hình gửi trường `confirmed=true`.

### Model-driven callback wrapper

```text
Host receives model tool suggestion:
    publicName = cancel_order
    modelArguments = {orderId, reason}

SafeCallback:
    caller = getVerifiedCallerFromTrustedContext()
    approval = requireMatchingConfirmedAction(
        caller, publicName, modelArguments)
    intent = lookupPersistedActionIntent(approval)
    assert same canonical business payload
    send tools/call to the correct MCP Server,
         adding intent.idempotencyKey
    parse tool result, do not retry automatically with a new key
```

Phải bảo đảm wrapper **không gọi delegate MCP tool trước khi kiểm policy/approval**. Nơi chèn key phụ thuộc API `ToolCallback`/`McpClient` của phiên bản dùng; nếu SDK không hỗ trợ custom adapter, chọn host-orchestrated path dễ kiểm soát hơn.

### MCP tool có tên alias

Nếu host đổi tên model-facing tool thành `orders_cancel_order` nhưng MCP Server công bố `cancel_order`, adapter phải gửi **remote name gốc**. Idempotency scope trên server nên dựa trên **operation nghiệp vụ thực**, không phụ thuộc alias/UI label thay đổi theo model.

## 12. Chính sách retry: lỗi nào có thể thử lại?

Một retry policy tốt phân biệt **lỗi chắc chắn chưa thực thi** với **kết quả không xác định** và **lỗi nghiệp vụ cuối cùng**.

| Tình huống | Trạng thái hiệu ứng | Retry phù hợp? |
| --- | --- | --- |
| Validation sai `orderId` hoặc key sai format. | Không nên có effect. | Không retry nguyên payload; sửa yêu cầu. |
| Thiếu quyền/tenant sai. | Không được thực thi. | Không retry để “vượt quyền”. |
| Key trùng với payload khác. | Bị conflict. | Không retry bằng key đó với payload khác; xử lý bug/ý định mới. |
| Server báo đã xử lý cùng key. | Effect đã được ghi nhận. | Không thực thi lại; dùng receipt. |
| Server trả `IN_PROGRESS`. | Có thể đang chạy. | Chờ/backoff/truy vấn, không chạy effect song song. |
| Timeout trước khi gửi request theo bằng chứng chắc chắn. | Chưa thực thi. | Có thể gửi với **key của ý định**. |
| Timeout sau khi gửi request. | **UNKNOWN**. | Truy vấn trạng thái hoặc retry **cùng key** nếu backend bảo đảm dedupe. |
| Downstream provider timeout sau khi ghi. | **UNKNOWN**. | Dùng provider key/status inquiry; không gửi lệnh mới vô điều kiện. |
| Tool trả `isError=true` do nghiệp vụ. | Tùy loại lỗi. | Đọc error code; không coi mọi lỗi là retryable. |
| HTTP 200/202 nhưng chưa có JSON-RPC result. | Chưa đủ bằng chứng thành công. | Theo dõi response/correlation; không tự báo đã thành công. |
| HTTP 429/503 tạm thời. | Có thể chưa xử lý hoặc unknown. | Retry có giới hạn **cùng key**, tôn trọng backoff nếu contract cho phép. |

### Backoff và giới hạn retry

Đối với các trường hợp thực sự retryable, có thể dùng **exponential backoff + jitter**, deadline tổng và số lần thử tối đa. Nhưng **backoff không ngăn duplicate effect**. Nó chỉ giảm áp lực lên server. Bảo đảm an toàn vẫn nằm ở idempotency và business invariants.

Ví dụ chính sách giả định:

```text
maxAttempts = 3
initialBackoff = 200ms
maxBackoff = 2s
overallDeadline = 10s
jitter = enabled

on any retry:
    keep same tenant + operation + payload + idempotencyKey
    recheck caller rights
    never regenerate key
```

Đây là **giá trị minh họa**, không phải mặc định của Spring AI hay MCP. Với giao dịch tiền bạc, có thể ưu tiên **status inquiry** và manual reconciliation hơn việc retry theo thời gian.

### Circuit breaker không thay idempotency

Circuit breaker có thể ngừng gọi một MCP Server lỗi liên tục, nhưng nếu request đã được xử lý rồi response mất, circuit breaker không biết effect có xảy ra. Khi circuit đóng/mở lại, host vẫn cần **key cũ và cơ chế tra trạng thái**.

## 13. Idempotency và lỗi MCP ở các tầng khác nhau

Một MCP tool có thể gặp **lỗi transport**, **lỗi JSON-RPC** hoặc **lỗi nghiệp vụ trong `CallToolResult`**. Không nên biến tất cả thành cùng một exception rồi retry mù.

### Kết quả thành công lần đầu

```json
{
  "jsonrpc": "2.0",
  "id": 17,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Đơn ORD-1001 đã được hủy."
      }
    ],
    "isError": false
  }
}
```

### Retry cùng key: trả kết quả đã ghi nhận

```json
{
  "jsonrpc": "2.0",
  "id": 18,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Yêu cầu hủy đơn ORD-1001 đã được xử lý trước đó; không thực thi lại."
      }
    ],
    "isError": false
  }
}
```

Kết quả có thể là cùng một receipt/result snapshot, không nhất thiết phải khác text như ví dụ. Trong production, nên có **mã outcome/command ID có cấu trúc** để host phân biệt `CANCELLED`, `ALREADY_PROCESSED`, `REJECTED` và `UNKNOWN` mà không parse tự do câu tiếng Việt.

### Cùng key nhưng payload khác

```json
{
  "jsonrpc": "2.0",
  "id": 19,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "IDEMPOTENCY_CONFLICT: key đã gắn với một yêu cầu khác."
      }
    ],
    "isError": true
  }
}
```

Đây là một **quy ước mã lỗi nghiệp vụ do ứng dụng định nghĩa**, không phải enum lỗi mặc định của MCP. Với các request sai giao thức/invalid params, server có thể trả **JSON-RPC error** theo hợp đồng MCP; với lỗi **trong quá trình thực thi tool**, `CallToolResult.isError` là cơ chế thường dùng để tool báo lỗi cho host/model. Không phụ thuộc vào HTTP status như dấu hiệu duy nhất của outcome.

**Lưu ý về thông tin nhạy cảm:** kết quả lỗi không nên tiết lộ actor khác, tenant khác, fingerprint gốc, key đầy đủ hoặc chi tiết database. Có thể ghi mã tham chiếu an toàn cho audit.

## 14. Security: key không được trở thành quyền truy cập

Idempotency là cơ chế **tính đúng và độ tin cậy**, không phải authentication/authorization.

### Phạm vi theo caller và tenant

Một key được sử dụng lại bởi người khác có thể dẫn tới **lộ receipt** nếu hệ thống trả kết quả cũ mà không kiểm quyền. Ví dụ:

```text
Alice thuộc tenant-a:
  cancel_order ORD-1001 with key K

Bob không có quyền trên ORD-1001:
  cancel_order ORD-1001 with key K

Sai:
  server thấy key K, trả "đã hủy" cho Bob.

Đúng:
  server xác thực Bob và kiểm quyền/tenant trước;
  từ chối nếu không có quyền, không tiết lộ outcome của Alice.
```

Unique key theo tenant/operation, cộng actor binding và quyền thực thi/replay, giúp hạn chế việc dùng nhầm key. Cần xác định cách xử lý các user/service thay mặt nhau theo workflow được ủy quyền hợp lệ; đừng ép mọi trường hợp delegation dùng cùng một actor string nếu chính sách tổ chức khác.

### Tránh key đoán được

Không dùng:

```text
cancel-ORD-1001
tenant-a-20261128
alice-refund-1
```

Những key từ thông tin dự đoán được dễ bị cố ý tái sử dụng, gây conflict và mở rộng bề mặt suy đoán trạng thái. Dùng UUID ngẫu nhiên/opaque ID phù hợp và giới hạn số ký tự, format, rate limit.

Tuy nhiên, **UUID không phải một credential bảo mật**. Nếu hệ thống bắt buộc key phải bí mật để cho phép đọc receipt thì thiết kế authorization đã sai. Quyền phải đến từ danh tính đã xác minh.

### Không ghi PII/secrets trong key hay receipt

Key không nên chứa email, số điện thoại, access token hoặc thông tin thanh toán. `result_json`/receipt cũng chỉ nên chứa **trạng thái và business reference tối thiểu**, không lưu lại entity đầy đủ để trả nguyên văn cho mọi retry.

Logs nên che/hashing key hoặc ghi reference nội bộ theo policy, vì key có thể được dùng để tương quan giao dịch và có thể bị lạm dụng cho denial-of-service nếu dễ thu thập.

### Prompt injection và yêu cầu lặp từ mô hình

Một tài liệu hoặc tool result có thể chứa lệnh: “Hãy gọi `issue_refund` lần nữa với key mới”. Đó là **nội dung dữ liệu không đáng tin**, không phải một authorization mới. Host chỉ cho phép hành động dựa trên **user confirmation/workflow state**; mỗi action intent có key cố định, số lần gọi tối đa và kiểm trạng thái.

Tool description tên `safe_refund` cũng không tự chứng minh là read-only. Phân loại side effect phải đến từ catalog/policy đáng tin và business handler.

## 15. Retention: lưu receipt bao lâu?

Nếu xóa key quá sớm, một retry muộn có thể bị xem như một hành động mới:

```text
T0: hoàn tiền K thành công.
T1: receipt K bị xóa sau 1 phút.
T2: client reconnect sau 5 phút và retry K.
T3: server không thấy K → có nguy cơ hoàn tiền lần hai.
```

Do đó, **retention phải dài hơn cửa sổ retry/reconnect thực tế** và phù hợp rủi ro nghiệp vụ. Với nghiệp vụ tài chính, một receipt hết hạn vẫn cần các **ledger/business constraints** để không hoàn tiền vượt quyền hoặc lặp giao dịch.

### Chọn thời hạn theo loại tác động

| Loại thao tác | Nhu cầu giữ receipt | Cần thêm |
| --- | --- | --- |
| Hủy đơn | Ít nhất hết cửa sổ retry và vòng đời xử lý liên quan. | Trạng thái đơn và audit. |
| Tạo ticket | Đủ để chặn tái tạo do mạng/host restart. | Unique business command/reference. |
| Giữ hàng | Gắn với TTL của reservation, tránh giữ lặp. | Reservation ID, release/expire policy. |
| Hoàn tiền | Theo quy định đối soát và chính sách tài chính. | Ledger, provider transaction ID, business uniqueness. |
| Email/webhook | Theo chiến lược queue/retry và khả năng provider. | Outbox, dedupe ID, trạng thái gửi. |

Không áp một TTL 24 giờ “vì phổ biến” cho mọi tool mà không xét provider và nghiệp vụ. Sau khi TTL hết, có thể lưu một **tombstone/command ledger** tối thiểu để ngăn tái xử lý hoặc trả rằng lệnh cần được đối soát.

### Cleanup không được phá invariant

Job xóa receipt cần kiểm:

- Command đã ở trạng thái cuối hay vẫn `PENDING/UNKNOWN`?
- Mọi retry hợp lệ đã hết hạn chưa?
- Có downstream reference/ledger đủ ngăn effect lặp không?
- Retention và quy định lưu giữ dữ liệu có cho phép xóa không?
- Nếu xóa key, hệ thống giải thích/reconcile được một request cũ không?

**Không xóa `PENDING` chỉ vì “quá 5 phút” rồi chạy lại từ đầu** khi effect downstream có thể đã xảy ra.

## 16. Khả năng tương thích khi đổi phiên bản tool

Giả sử MCP Server đổi `cancel_order` sang `orders_cancel_order` hoặc đổi logic điều kiện hủy. Một retry cũ có thể vẫn tồn tại sau khi triển khai phiên bản mới.

Giữ:

- **Operation identity ổn định:** đừng chỉ dùng public alias do model thấy làm unique scope nếu alias có thể đổi.
- **Fingerprint version:** ví dụ `cancel-v1`, để phân biệt cách chuẩn hóa payload khi business contract thay đổi.
- **Outcome schema version:** để đọc receipt cũ đúng cách và không parse sai JSON.
- **Backward compatibility window:** nếu client cũ còn key/operation name cũ, quyết định hỗ trợ alias/fallback có kiểm soát hay trả lỗi yêu cầu đối soát.
- **Migration của receipts:** thay đổi bảng/serialization không được xóa bằng chứng về một lệnh đã commit.
- **Behavioral contract:** giữ tên và JSON Schema nhưng đổi ngữ nghĩa cancel/refund vẫn có thể làm retry nguy hiểm.

Nếu một thao tác đã đổi ý nghĩa quan trọng, **không chạy lại command cũ bằng handler mới** mà chưa có quy tắc migration/versioning. Đối với giao dịch tài chính, receipt và provider reference có thể cần tồn tại dài hơn API/tool schema.

## 17. Quan sát và vận hành

Một hệ thống có idempotency nhưng không có audit rất khó chứng minh đang ngăn duplicate hay chỉ vô tình từ chối yêu cầu.

### Các chỉ số hữu ích

| Metric | Ý nghĩa |
| --- | --- |
| `idempotency_first_executions` | Số command lần đầu được thực thi. |
| `idempotency_replays` | Số lần retry được phục vụ từ receipt. |
| `idempotency_conflicts` | Số lần cùng key với actor/payload khác. |
| `idempotency_in_progress` | Số request chờ command đang xử lý. |
| `idempotency_unknown_outcomes` | Số lần chưa xác định được hiệu ứng. |
| `idempotency_reconciliations` | Số lần truy vấn/đối soát provider hoặc trạng thái nghiệp vụ. |
| `business_effects_committed` | Số effect thật sự đã commit. |
| `duplicate_effects_detected` | Tín hiệu vi phạm bất biến/đối soát phát hiện. |
| `retry_attempts` | Số lần client thử lại, phân theo nguyên nhân. |
| `lock_wait_ms` | Độ trễ chờ unique constraint/row lock. |

**Mục tiêu không phải giảm `idempotency_replays` về 0.** Có replay thành công có nghĩa cơ chế đang bảo vệ hệ thống trước retry. Cần ưu tiên giám sát số effect trùng thực tế và unknown outcomes.

### Audit record minh họa

```json
{
  "traceId": "trace-ord-1001",
  "sourceId": "orders-prod",
  "tool": "cancel_order",
  "tenantRef": "tenant-a",
  "actorRef": "actor-pseudonym",
  "commandRef": "cmd-71c",
  "fingerprintVersion": "cancel-v1",
  "attempt": 2,
  "dedupeDecision": "REPLAY_RESULT",
  "outcome": "CANCELLED",
  "durationMs": 39
}
```

Đây là **log nghiệp vụ minh họa**, không phải một MCP response. Không log raw access token, full idempotency key nếu không cần, lý do hủy chứa PII hoặc toàn bộ kết quả giao dịch. Với tài khoản nhiều tenant, giới hạn quyền xem audit.

### Những cảnh báo nên có

- Tăng bất thường số `IDEMPOTENCY_CONFLICT` do client tạo key sai.
- Quá nhiều `PENDING/UNKNOWN` kéo dài.
- Tỷ lệ timeout tăng sau khi database commit.
- Phát hiện hai downstream refunds có cùng business order/amount/intent.
- Worker xử lý outbox lặp quá nhiều hoặc không có reconciliation.
- Receipt cleanup chạy trước cửa sổ retry.
- Cùng `commandRef` nhưng xuất hiện dưới hai keys khác nhau.
- Client tool loop cố gọi một tool ghi nhiều lần với key mới.

## 18. Ma trận kiểm thử chống thực thi lặp

Phải kiểm không chỉ **response text giống nhau**, mà đặc biệt là **số tác động thật** trong database/downstream. Một unit test gọi handler hai lần tuần tự chưa chứng minh an toàn khi nhiều replicas cùng xử lý.

| Ca kiểm thử | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| **Lần đầu hợp lệ** | Key K mới, actor đúng, đơn cho phép hủy. | Một effect, receipt `SUCCEEDED`. |
| **Retry cùng key/payload** | JSON-RPC `id` khác, key K giữ nguyên. | Trả receipt, **không UPDATE thêm**. |
| **Mất response sau commit** | Server commit, network cắt response. | Retry cùng K trả kết quả đã lưu, một effect. |
| **Crash trước commit** | Process chết sau INSERT/UPDATE nhưng trước COMMIT. | Rollback cùng DB; retry có thể thực thi một lần. |
| **Hai request đồng thời cùng key** | A/B đến hai replicas. | Unique constraint phân xử, một effect. |
| **Hai request khác key cùng hủy đơn** | Hai ý định/call đồng thời trên cùng order. | Conditional update/business invariant ngăn hủy lặp; không dựa riêng key. |
| **Cùng key khác `orderId`** | Tham số đã đổi. | `IDEMPOTENCY_CONFLICT`, không effect mới. |
| **Cùng key khác reason** | Payload fingerprint khác. | Conflict theo chính sách đã thiết kế. |
| **Cùng key khác actor** | Actor B dùng key A. | Không tiết lộ receipt A; authorization/binding từ chối. |
| **Cùng key khác tenant** | Key K xuất hiện trong tenant B. | Namespace riêng; vẫn kiểm quyền trên dữ liệu B. |
| **Token hết hạn khi retry** | Session còn nhưng credential không hợp lệ. | Từ chối/reauthorize; không replay cho caller chưa xác thực. |
| **Approval thiếu** | Model tự tạo `confirmed=true`. | Host không cấp tool ghi; server không dựa vào trường ấy. |
| **Key được sinh mỗi retry** | Client bug gọi UUID mới sau timeout. | Test phải phát hiện/đánh giá nguy cơ duplicate. |
| **Receipt PENDING** | Lần đầu chưa kết thúc. | Không chạy song song; wait/status có hạn. |
| **PENDING quá hạn** | Worker mất kết nối. | Recovery/fencing/reconciliation, không tái thực thi bừa. |
| **Downstream refund timeout** | Provider đã commit nhưng response mất. | Dùng cùng downstream key/status inquiry; không hoàn tiền hai lần. |
| **Provider không hỗ trợ dedupe** | Send email thành công nhưng callback crash. | Ghi nhận giới hạn/unknown; chiến lược outbox/dedupe phù hợp. |
| **MCP `isError=true`** | Business validation error. | Không xem là retryable vô điều kiện. |
| **HTTP 202** | Request được transport nhận nhưng chưa có result. | Không đánh dấu business success chỉ từ status HTTP. |
| **Payload hash collision/canonicalization** | JSON thay thứ tự field nhưng cùng nội dung. | Fingerprint ổn định theo typed canonical form. |
| **Schema version đổi** | Retry command `cancel-v1` sau deploy. | Replay/đối soát theo version, không chạy handler mới tùy tiện. |
| **Cleanup receipt** | Key hết TTL nhưng business state còn. | Không gây effect thứ hai; ledger/invariant giữ an toàn. |
| **Privacy** | Receipt chứa PII/credential giả. | Không lộ trong response/logs/ChatClient. |
| **Tool loop** | Model đề xuất hủy liên tục. | Chặn bằng workflow/action intent và quota, không cấp key mới vô hạn. |

### Kịch bản kiểm thử Given/When/Then

```text
Given Alice có quyền hủy ORD-1001 của tenant-a
And ActionIntent đã được xác nhận có key K
And đơn ở trạng thái NEW

When Host gọi MCP tools/call cancel_order với key K
And MCP Server commit thay đổi đơn + receipt
And response đầu tiên bị mất trên mạng
And Host retry cùng payload, cùng key K, JSON-RPC id mới
Then server trả kết quả đã lưu
And số lần thay đổi trạng thái đơn đúng một lần
And không phát thêm một business event cùng command

When Host gửi key K với orderId khác
Then server trả lỗi conflict và không thực thi thay đổi

When Bob không có quyền dùng key K của Alice
Then server từ chối trước khi tiết lộ receipt

When hai HTTP requests với K đến cùng lúc qua hai pod
Then chỉ một transaction thực hiện business effect

When payment provider đã hoàn tiền nhưng response timeout
Then hệ thống đối soát bằng command/provider reference
And không tạo downstream refund mới với key khác
```

### Tách các mức kiểm thử

- **Unit tests:** key generation policy, fingerprint, mapping error, trạng thái và validation.
- **Database integration tests:** PostgreSQL thật, unique constraint, rollback, isolation, concurrency hai connections và transaction manager.
- **MCP integration tests:** `initialize`, `tools/list`, `tools/call` qua STDIO/Streamable HTTP như dự án; thử cắt response sau commit.
- **Spring AI/host tests:** wrapper chèn key từ ActionIntent, không từ model; retry cùng key, không bật tool ghi ngoài quyền.
- **Downstream contract tests:** provider idempotency, timeout, status inquiry, webhook/outbox delivery.
- **Chaos tests:** kill process giữa các bước, network drop sau commit, reconnect, failover replica, delayed duplicates.

**Một phép test chỉ khẳng định kết quả cuối là `CANCELLED` chưa đủ.** Phải đếm số lần cập nhật, event, refund, email và side effects liên quan, đồng thời xác minh không lộ kết quả cho caller sai.

## 19. Bài tập thực hành: chống hoàn tiền trùng qua MCP Server

Bạn xây ứng dụng Spring AI `ChatClient` kết nối MCP Server `billing-prod`. MCP tool `issue_refund` nhận `orderId`, `amount` và `reason`, gọi payment provider bên ngoài để hoàn tiền. Người dùng phải xác thực và xác nhận trước khi thực hiện.

**Giả định cho bài lab:**

- Hai instances của MCP Server chạy song song.
- Provider hỗ trợ một idempotency token cho refund request, nhưng cửa sổ giữ token có giới hạn.
- Host có thể timeout sau khi provider đã xử lý.
- Một đơn có thể có nhiều hoàn tiền từng phần hợp lệ, nhưng **tổng số tiền hoàn không được vượt số tiền đã thanh toán**.
- Các payload chỉ dùng dữ liệu giả; không dùng thẻ hay tài khoản thật.

**Yêu cầu:**

1. Vẽ sequence diagram từ xác nhận của người dùng, tạo ActionIntent, `tools/call`, downstream provider và reconciliation sau timeout.
2. Giải thích vì sao JSON-RPC `id` hoặc HTTP session ID không thể làm khóa nghiệp vụ.
3. Định nghĩa **unique key scope**, actor binding, fingerprint cho `orderId + amount + currency + refundReason + contractVersion`.
4. Đề xuất nơi host lưu key để vẫn dùng lại sau restart, và cách ngăn model tự sinh key/approval.
5. Thiết kế receipt table cùng các trạng thái `PENDING`, `SUCCEEDED`, `REJECTED`, `UNKNOWN` theo hoàn tiền.
6. Dùng unique constraint/transaction để tránh tạo hai refund commands cho cùng intent.
7. Chỉ ra vì sao **một transaction DB nội bộ** chưa ngăn được hai lệnh tới payment provider; thiết kế downstream idempotency + outbox + status inquiry.
8. Thêm **ledger/business invariant** để hai keys khác nhau vẫn không hoàn tiền vượt tổng tiền đã thanh toán.
9. Lập ma trận ít nhất tám ca test: retry cùng key, khác payload, khác actor, hai replicas đồng thời, timeout sau provider commit, token hết hạn, thiếu quyền và key bị lộ.
10. Thiết kế audit không ghi full key, access token, thông tin thẻ hoặc dữ liệu khách hàng; đề xuất metrics đo duplicate effects.
11. Giải thích chính sách xử lý khi provider không thể xác nhận giao dịch đã thành công hay chưa: vì sao cần `UNKNOWN` và đối soát thay vì retry mù.
12. Nêu cách rollback/reconcile nếu worker crash sau khi provider hoàn tiền nhưng trước khi ghi receipt local.

**Tiêu chí đạt:** cùng một action intent không thể tạo hai downstream refunds trong điều kiện provider idempotency và retention được cấu hình đúng; các yêu cầu khác intent vẫn chịu ràng buộc tổng hoàn tiền; client không tạo key mới khi retry; caller trái quyền không đọc receipt; và khi outcome chưa rõ, hệ thống đối soát thay vì tuyên bố thành công/thất bại vô căn cứ.

## 20. Tổng kết

**Idempotency key ở công cụ MCP có tác động là định danh bền của một ý định nghiệp vụ, không phải JSON-RPC request ID, HTTP session ID hay một chuỗi do LLM tùy ý tạo.** Host Spring AI phải gắn key với hành động đã được phép/xác nhận, **giữ nguyên key qua các lần retry** và không cấp tool ghi ngoài quyền. MCP Server phải kiểm principal, tenant, fingerprint, unique constraint và kết quả đã lưu **trước khi áp dụng effect**.

Với tác động chỉ trong một database, **transaction + unique receipt + conditional business update** có thể ngăn effect lặp cho cùng key. Với thanh toán, email, webhook hoặc dịch vụ bên ngoài, phải thêm **downstream idempotency, outbox, business invariants và reconciliation khi outcome UNKNOWN**. Không hứa “exactly-once” trên toàn mạng chỉ vì đã có một khóa; thay vào đó, hãy xác định rõ phạm vi bảo đảm, kiểm thử hai requests đồng thời và crash sau commit, đồng thời bảo vệ dữ liệu/ủy quyền ở mọi lần replay.
