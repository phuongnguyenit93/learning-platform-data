# Phân tách quyền khám phá danh mục với quyền thực thi công cụ

## 1. Bài toán: biết một tool tồn tại không có nghĩa được phép chạy nó

Trong module **SPRING_AI_MCP**, Spring AI giúp ứng dụng AI truy cập **tools**, **resources** và **prompts** theo hợp đồng **Model Context Protocol (MCP)**. Khi tích hợp MCP Client với Spring AI `ChatClient`, một Host có thể khám phá tool từ MCP Server và công bố chúng cho model lựa chọn. Tuy nhiên, hoạt động **xem danh mục tool** và hoạt động **thực thi một tool cụ thể** là hai quyết định phân quyền khác nhau.

Ví dụ một MCP Server nghiệp vụ có ba công cụ:

- `orders.lookup`: đọc trạng thái đơn hàng;
- `orders.cancel`: hủy đơn khi đáp ứng điều kiện và có sự xác nhận;
- `admin.exportAllOrders`: xuất dữ liệu số lượng lớn, chỉ dành cho vai trò được cấp phép.

Một nhân viên hỗ trợ có thể cần **biết rằng có quy trình hủy đơn** để chuyển yêu cầu cho đúng người, nhưng **không được trực tiếp hủy đơn**. Trong một chính sách khác, tên `admin.exportAllOrders` là metadata nhạy cảm nên người dùng thông thường **không được nhìn thấy** cả tên lẫn mô tả.

Bốn tình huống đều có thể xảy ra:

| Có quyền khám phá tool? | Có quyền thực thi tool? | Ý nghĩa |
| --- | --- | --- |
| Có | Có | Được xem metadata và gọi khi **điều kiện thực thi tại thời điểm gọi** vẫn thỏa mãn. |
| Có | Không | Được biết chức năng tồn tại nhưng không được chạy; UI có thể hiển thị dạng khóa/quy trình xin quyền nếu phù hợp. |
| Không | Có trên lý thuyết | Trạng thái chính sách có thể tồn tại, nhưng một Client thông thường không khám phá được; **không được xem việc giấu metadata là cơ chế chặn thực thi**. |
| Không | Không | Không được thấy thông tin nhạy cảm hoặc thực hiện hành động. |

Đặc biệt, **không được suy ra “tool đã xuất hiện trong `tools/list` nên `tools/call` phải được phép”**. Một MCP Client có thể gửi tên tool được đoán hoặc biết từ trước mà không cần gọi `tools/list`. Một model cũng có thể đề xuất tool nhạy cảm dù Host không có quyền thực thi; Server phải thực thi policy độc lập với mọi danh sách đã từng cung cấp.

Bài thuộc chương **Phân quyền công cụ và kiểm soát hành động** tập trung:

1. Phân biệt **discovery authorization** và **execution authorization**.
2. Xác định ai thực thi policy tại Host, MCP Client, MCP Server và backend.
3. Thiết kế `tools/list` lọc metadata mà không coi đó là cấp quyền.
4. Bảo vệ `tools/call` bằng xác thực caller, ràng buộc tenant, kiểm tra ownership và điều kiện nghiệp vụ.
5. Xử lý quyền thay đổi giữa lúc model thấy tool và lúc callback thực thi.
6. Thiết lập quy trình phê duyệt riêng cho tool ghi, hoàn tiền, gửi email và tác vụ có tác dụng phụ.
7. Kiểm thử phân quyền theo người dùng, nhiều MCP Server, Spring AI `ChatClient` và lỗi giao thức.

**Mục tiêu cuối cùng:** Host có thể giúp model khám phá đúng công cụ, nhưng **quyền thực thi phải được cưỡng chế tại điểm sử dụng**, không chuyển sang model, cache hoặc mô tả tool.

## 2. MCP phân tách `tools/list` và `tools/call` như thế nào?

MCP dùng JSON-RPC cho các phương thức giao thức. Đối với tool:

| Method | Mục đích | Bề mặt phân quyền |
| --- | --- | --- |
| `tools/list` | Liệt kê metadata công cụ mà Server công bố; có thể phân trang. | **Quyền khám phá**: caller được biết tên/mô tả/schema của những tool nào? |
| `tools/call` | Yêu cầu Server thực thi tool theo `name` và `arguments`. | **Quyền thực thi**: caller có được làm thao tác này, trên đối tượng này, lúc này, với arguments này? |
| `notifications/tools/list_changed` | Báo danh mục có thể đã thay đổi khi Server hỗ trợ `listChanged`. | Host phải refresh metadata nhưng vẫn cần kiểm tra lại quyền tại mỗi lần gọi. |

Sau `initialize`, Server có thể trả:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": {
        "listChanged": true
      }
    },
    "serverInfo": {
      "name": "orders-mcp",
      "version": "1.2.0"
    }
  }
}
```

Đoạn trên chỉ minh họa một phiên bản MCP, **không khẳng định phiên bản đó là mới nhất**. `capabilities.tools` cho biết **có hỗ trợ chức năng tools**, không có nghĩa caller đã được cấp quyền gọi mọi tool. `listChanged` không phải cơ chế thu hồi quyền theo từng hành động.

Sau khi Client hoàn tất trình tự khởi tạo bằng `notifications/initialized`, một yêu cầu danh mục có thể là:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "tools/list",
  "params": {}
}
```

Một Server **được thiết kế để lọc metadata theo caller** có thể trả cho nhân viên hỗ trợ:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "tools": [
      {
        "name": "orders.lookup",
        "description": "Tra cứu đơn hàng mà người gọi được phép xem",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "description": "Mã đơn hàng"
            }
          },
          "required": ["orderId"],
          "additionalProperties": false
        }
      }
    ]
  }
}
```

Ở đây, `orders.cancel` và `admin.exportAllOrders` không xuất hiện vì **chính sách khám phá** của Server. Tuy nhiên, nếu Client tự gửi:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "tools/call",
  "params": {
    "name": "orders.cancel",
    "arguments": {
      "orderId": "DH-2048"
    }
  }
}
```

thì Server **vẫn bắt buộc kiểm tra quyền thực thi**, chứ không chỉ đối chiếu với kết quả `tools/list` đã trả trước đó.

**Lưu ý tương thích:** MCP quy định phương thức và hình dạng thông điệp. Việc một Server có thể trả danh mục **khác nhau theo người dùng** phụ thuộc cách triển khai định danh, transport, phiên và chính sách ứng dụng; không được giả định tất cả Spring AI/MCP SDK tự lọc danh mục theo caller.

## 3. Ba ranh giới tin cậy: Model, Host và MCP Server

```mermaid
flowchart LR
    U[Người dùng] --> H[Host Spring Boot]
    H --> C[Spring AI ChatClient]
    C --> M[Model]
    M -. đề xuất tên và arguments .-> C
    C --> G[ToolCallback / Execution Gate]
    H --> G
    G --> MC[MCP Client]
    MC --> S[MCP Server]
    S --> P[Authorization + Business Policy]
    P --> B[(Dữ liệu và nghiệp vụ)]
```

Model có thể đề xuất một tool call, nhưng **model không xác thực người dùng và không có thẩm quyền cấp quyền**. Host quyết định callback nào được đưa vào model và callback nào được phép thực thi; MCP Server phải có chốt bảo mật ở phía nhận request.

### 3.1. Host là nơi điều phối nhưng không thay Server phân quyền

Host có thể nắm định danh người dùng, phiên đăng nhập, workflow đang chạy và trạng thái “đã xác nhận hủy đơn”. Host nên:

- Chỉ gửi **tool definitions phù hợp** cho từng request của `ChatClient`.
- Giới hạn công cụ nhạy cảm và các hành động có tác dụng phụ.
- Chặn đề xuất tool không có trong allowlist hiện hành.
- Không chuyển lời nói của model thành credential hoặc xác nhận của người dùng.
- Cập nhật danh mục/callback khi quyền hoặc Server thay đổi.

Nhưng Host **không thể là lớp bảo vệ duy nhất**: còn những MCP Clients khác, request trực tiếp, kết nối khác tenant và khả năng lỗi cấu hình.

### 3.2. MCP Server phải kiểm tra lại ở điểm thực thi

MCP Server chịu trách nhiệm:

- Xác định **principal đáng tin cậy** từ cơ chế xác thực phù hợp;
- Kiểm tra scope/role/action trên tool được yêu cầu;
- Giải quyết đối tượng nghiệp vụ và kiểm tra **ownership/tenant**;
- Kiểm tra trạng thái đối tượng, điều kiện thời gian và policy trước tác dụng phụ;
- Thực thi bằng credential hạn chế, ghi audit an toàn;
- Không trả dữ liệu trái phép qua kết quả tool hoặc thông điệp lỗi.

Ví dụ `orders.lookup(orderId="DH-2048")` không được phép chỉ vì mã đơn đúng JSON Schema. Nếu `DH-2048` thuộc tenant khác thì yêu cầu phải bị từ chối hoặc che thông tin theo chính sách.

### 3.3. Backend không được mặc nhiên tin MCP Server

Nếu MCP Server gọi một Orders Service hoặc database, backend vẫn có thể cần kiểm tra row-level security, tenant scoping, giao dịch và điều kiện hủy. Một MCP Server dùng tài khoản service có toàn quyền và chỉ kiểm tra một chuỗi `callerId` do model tự gửi là một ví dụ điển hình của **confused deputy**: component có đặc quyền bị lợi dụng để truy cập dữ liệu vượt quyền người dùng.

**Nguyên tắc:** phân quyền theo **danh tính xác thực và ngữ cảnh tin cậy**, không theo các trường `userId`, `role`, `tenantId` do model tự điền vào `arguments`.

## 4. Authentication khác authorization, discovery khác execution

Bốn khái niệm dễ bị trộn vào nhau:

| Câu hỏi | Loại kiểm tra | Ví dụ |
| --- | --- | --- |
| “Bạn là ai?” | **Authentication** | JWT/OAuth token ở HTTP transport hoặc danh tính tiến trình kết nối STDIO theo thiết kế Host. |
| “Bạn được biết tool nào tồn tại?” | **Discovery authorization** | `tools/list` chỉ hiển thị `orders.lookup` với caller thông thường. |
| “Bạn có quyền gọi hành động này không?” | **Execution authorization** | Chỉ nhân sự được ủy quyền mới thực hiện `orders.cancel`. |
| “Bạn có quyền trên **đối tượng cụ thể** không?” | **Resource-level authorization** | Chỉ xem/hủy đơn thuộc tenant của caller và thỏa điều kiện nghiệp vụ. |

**Authentication thành công không đồng nghĩa execution authorization thành công**. Cùng một token hợp lệ có thể được phép `orders.lookup` nhưng không được `orders.cancel`.

Tương tự, `tools/list` là phương thức **khám phá metadata**. Một số triển khai có thể cho người dùng xem tool nhưng chặn thực thi để hỗ trợ UX “yêu cầu quyền”. Một số khác ẩn hẳn tên tool nhạy cảm để tránh **metadata enumeration**. Đó là **quyết định chính sách**, không phải lỗi giao thức.

### 4.1. Scope, role và quyền trên đối tượng

Để tránh áp dụng RBAC quá rộng, có thể kết hợp:

- **RBAC:** vai trò nhân viên hỗ trợ, quản lý, quản trị viên;
- **Scope:** `orders:read`, `orders:cancel`, `admin:export`;
- **ABAC:** tenant, phòng ban, trạng thái đơn, giá trị đơn, giờ làm việc, vùng dữ liệu, mức rủi ro;
- **Ownership:** caller có thực sự được phép thao tác trên order/record cụ thể không?;
- **Workflow state:** đã xác nhận hành động nào, dữ liệu xác nhận có còn mới không?;
- **Separation of duties:** người yêu cầu và người phê duyệt phải khác nhau khi chính sách đòi hỏi.

Một scope `orders:cancel` có thể là điều kiện **cần**, nhưng chưa **đủ**: cần kiểm tra đơn thuộc phạm vi nào, có thể hủy không, và có đủ xác nhận hay không.

## 5. Thiết kế policy hai pha: `canDiscover` và `canExecute`

Có thể xây hai policy rõ ràng thay vì dùng một hàm `hasPermission(toolName)` cho mọi trường hợp.

```text
canDiscover(principal, serverId, toolMetadata, context)
    -> true / false

canExecute(principal, serverId, toolName, arguments, resource, context)
    -> ALLOW / DENY / REQUIRE_CONFIRMATION
```

Hai policy có thể dựa vào các yếu tố khác nhau:

| Yếu tố | Lúc khám phá | Lúc thực thi |
| --- | --- | --- |
| Principal/tenant | Có | **Bắt buộc xác minh lại** |
| Role/scope | Có thể dùng để lọc metadata | Kiểm tra theo action thực tế |
| Tên và mô tả tool | Có | Định tuyến tới đúng handler |
| `inputSchema` | Chỉ hiển thị schema tương ứng | Validate từng argument |
| `orderId` cụ thể | Thường chưa biết | Phải resolve và kiểm tra ownership |
| Trạng thái đơn hàng | Thường chưa có | Kiểm tra ngay trước thay đổi |
| Xác nhận của người dùng | Không nhất thiết | Cần cho hành động nhạy cảm |
| Idempotency key | Không liên quan | Cần khi có nguy cơ lặp thao tác |
| Cấu hình/version hiện tại | Ảnh hưởng danh mục | Phải tương thích tại thời điểm gọi |

### 5.1. Ba kết quả execution policy hữu ích

Ở Host, thay vì chỉ có boolean, có thể phân biệt:

```text
ALLOW:
    Được thực thi trong phạm vi caller và workflow hiện tại.

DENY:
    Không được thực thi, dù model có đề xuất.

REQUIRE_CONFIRMATION:
    Chưa được thực thi; cần xin xác nhận thực tế theo workflow
    rồi kiểm tra lại toàn bộ điều kiện trước khi gửi tools/call.
```

Đây là **kết quả policy do ứng dụng thiết kế**, không phải ba mã `action` chuẩn của MCP `tools/call`. Cũng không nên nhầm với `accept`, `decline`, `cancel` của **MCP elicitation**; việc người dùng gửi dữ liệu biểu mẫu không tự đồng nghĩa cho phép thực hiện một giao dịch có tác dụng phụ.

### 5.2. Một ma trận policy mẫu

| Tool | Discovery: nhân viên hỗ trợ | Execution: nhân viên hỗ trợ | Execution: quản lý |
| --- | --- | --- | --- |
| `orders.lookup` | Có | Có khi được xem **đúng đơn/tenant**. | Có khi được xem đúng phạm vi. |
| `orders.cancel` | Có nếu cần biết luồng xử lý | Không, hoặc chỉ khi được ủy quyền riêng. | Có khi quyền/scope, đơn hợp lệ và đã xác nhận. |
| `payments.refund` | Không theo ví dụ này | Không | Phải qua policy hoàn tiền và phê duyệt phù hợp. |
| `admin.exportAllOrders` | Không | Không | Chỉ role đặc biệt và phạm vi dữ liệu được cho phép. |

Ma trận chỉ là một **mẫu nghiệp vụ minh họa**. Không phải MCP tự định nghĩa các role/scope trên.

## 6. `tools/list`: lọc danh mục có chủ đích, tránh lộ metadata

Một mô tả tool có thể chứa tên hệ thống nội bộ, đường dẫn, loại dữ liệu và schema của hành động nhạy cảm. Vì vậy discovery authorization cũng có giá trị bảo mật thực sự.

### 6.1. Metadata cũng là dữ liệu

Ví dụ danh mục:

```json
{
  "name": "admin.exportAllOrders",
  "description": "Xuất toàn bộ đơn hàng ra tệp phục vụ kiểm toán",
  "inputSchema": {
    "type": "object",
    "properties": {
      "tenantId": {
        "type": "string"
      }
    },
    "required": ["tenantId"]
  }
}
```

Ngay cả khi không gọi được tool, tên/mô tả/schema trên có thể tiết lộ chức năng, cấu trúc tham số hoặc khái niệm tenant của hệ thống. Một Server có yêu cầu bảo mật metadata nên lọc danh mục trước khi trả `tools/list`.

Nhưng **không được xem việc ẩn tên này là lớp phân quyền thực thi**: một Client có thể biết tên tool qua tài liệu cũ, log hoặc phỏng đoán.

### 6.2. Phân trang phải nhất quán với quyền

`tools/list` có thể dùng `nextCursor`, Client tiếp tục bằng `params.cursor`. Khi Server áp dụng lọc metadata theo caller:

- Không được để cursor của admin dùng để duyệt danh mục của user thường;
- Cần ràng buộc token cursor với auth scope/tenant khi thiết kế Server có catalog riêng theo caller;
- Không trả metadata bị cấm ở các trang tiếp theo;
- Không suy diễn chỉ cần lọc trang đầu là đủ;
- Khi quyền hoặc dữ liệu thay đổi giữa các trang, cần có quy tắc snapshot/cursor hết hạn;
- Phân biệt **danh sách rỗng hợp lệ** với **không có quyền gọi phương thức** hoặc **request lỗi**.

Ví dụ Client lấy trang kế:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "tools/list",
  "params": {
    "cursor": "opaque-page-token"
  }
}
```

Cursor là **token opaque**, không phải access token. Nó **không cấp quyền** xem nội dung hoặc gọi tool. Trên Server, cursor không được là cách né kiểm tra quyền của request trang sau.

### 6.3. Cache danh mục theo đúng ngữ cảnh

Một lỗi nghiêm trọng:

```text
admin A gọi tools/list
    -> server trả admin.exportAllOrders
    -> Host cache theo khóa "orders-prod" duy nhất
user B hỏi trợ lý
    -> Host lấy cache của A
    -> ChatClient công bố admin.exportAllOrders cho B
```

Nếu catalog phụ thuộc vào identity hoặc auth scope, cache key cần phản ánh **Server connection, principal/tenant/scope, policy version** hoặc một nhóm người dùng có quyền tương đương đã được xác minh. Dữ liệu có thể được cache dưới dạng metadata chung **chỉ khi** ứng dụng thực sự sử dụng catalog dùng chung an toàn và lọc lại theo caller trước khi model nhìn thấy nó.

## 7. `tools/call`: kiểm tra quyền tại thời điểm thực thi

`tools/call` được gửi với tên tool và arguments. Ví dụ:

```json
{
  "jsonrpc": "2.0",
  "id": 21,
  "method": "tools/call",
  "params": {
    "name": "orders.cancel",
    "arguments": {
      "orderId": "DH-2048",
      "reason": "Customer request"
    }
  }
}
```

Một quy trình thực thi an toàn:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant H as Host / ChatClient
    participant G as Host Execution Gate
    participant C as MCP Client
    participant S as MCP Server
    participant P as Authz + Orders Service
    U->>H: Yêu cầu hủy DH-2048
    H->>G: Kiểm tra workflow và trạng thái xác nhận
    G-->>H: Cho phép tiếp tục nếu đủ điều kiện
    H->>C: Gọi callback / MCP tool
    C->>S: tools/call orders.cancel
    S->>P: Xác thực caller, tenant, scope, ownership
    P->>P: Kiểm tra trạng thái đơn và idempotency
    alt Được phép và đơn còn hủy được
        P-->>S: Hủy thành công
        S-->>C: CallToolResult thành công
        C-->>H: Kết quả đã xác minh
    else Không có quyền hoặc điều kiện không đạt
        P-->>S: DENY / business error
        S-->>C: Lỗi an toàn theo hợp đồng
        C-->>H: Không có kết quả hủy thành công
    end
    H-->>U: Phản hồi đúng trạng thái
```

### 7.1. Không dùng arguments làm danh tính xác thực

Một argument sai thiết kế:

```json
{
  "name": "orders.cancel",
  "arguments": {
    "orderId": "DH-2048",
    "callerId": "admin",
    "role": "ADMIN",
    "approved": true
  }
}
```

Không được cho rằng những trường này xác nhận **người dùng là admin** hoặc **đã phê duyệt**. Chúng là input mà model/Client có thể sửa.

Thông tin danh tính tin cậy nên được xác lập từ:

- HTTP authentication/authorization (ví dụ Bearer token được xác minh và scope phù hợp), khi dùng MCP HTTP;
- cơ chế tin cậy do Host quản lý trong STDIO, bao gồm tiến trình được chạy, credential tối thiểu và kiến trúc identity propagation rõ ràng;
- request context do Server/Host đáng tin truyền vào policy;
- authorization tại backend của tác vụ thực tế.

**Không gửi token trong arguments hoặc prompt text** để “chứng minh” quyền cho model. Cách gắn identity vào request phụ thuộc transport/SDK và kiến trúc; nếu SDK không chuyển per-user identity, phải có lớp gateway hoặc kiến trúc phân phiên phù hợp, không giả vờ tool handler tự biết user hiện tại.

### 7.2. Scope và ownership đều cần

Ví dụ một manager có scope `orders:cancel`, nhưng đơn `DH-2048` thuộc tenant khác. Server phải từ chối vì ownership/tenant sai.

Hướng logic:

```text
requireAuthenticated(caller)
requireScope(caller, "orders:cancel")
order = repository.loadById(orderId)
requireTenant(caller.tenantId, order.tenantId)
requireOrderCancellationAllowed(order.status, order.policy)
requireConfirmedIntent(workflow, caller, order.id)
executeIdempotentCancellation(order, requestId)
```

Đây là **pseudocode**. Với dữ liệu nhạy cảm, có thể cần che cả sự tồn tại của đơn ngoài phạm vi: response công khai không nhất thiết phân biệt “không có đơn” với “không có quyền xem đơn”.

## 8. Spring AI `ChatClient` và MCP `ToolCallback`: lọc sớm, chặn muộn

Một ứng dụng Spring AI có thể kết nối MCP Client với Server rồi chuyển tool metadata thành `ToolCallback` hoặc `ToolCallbackProvider` theo API của release đang dùng.

```text
tools/list của MCP Server
    -> Spring AI MCP ToolCallback adapter
        -> Host lọc tool definitions theo caller/workflow
            -> ChatClient gửi callback definitions cho model
                -> Model có thể đề xuất tool call
                    -> Host/Callback Execution Gate kiểm tra lần cuối
                        -> MCP Client gọi tools/call
                            -> MCP Server kiểm tra quyền + nghiệp vụ
```

Có **hai điểm kiểm soát ở Host**:

1. **Trước khi model nhìn thấy tool**: chọn những callback được phép công bố.
2. **Ngay trước khi thực thi callback**: xác minh policy hiện tại, arguments, workflow, trạng thái xác nhận và kết nối Server.

Nếu chỉ lọc lúc tạo `ChatClient` singleton ở startup, quyền của người dùng có thể đổi mà callback vẫn được model nhìn thấy và thực thi. Nếu chỉ kiểm tra lúc thực thi, model có thể nhìn thấy metadata công cụ nhạy cảm không cần thiết. **Phải kết hợp cả hai nếu ứng dụng có yêu cầu bảo mật discovery và execution.**

### 8.1. Cấu hình MCP Client trong Spring AI

Ví dụ một project Spring AI với MCP Client starter thuộc nhóm release hỗ trợ:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
```

Ví dụ cấu hình STDIO minh họa:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            orders:
              command: java
              args:
                - "-jar"
                - "/opt/mcp/orders-server.jar"
```

Tên starter/property, cách tạo Client/Provider, transport HTTP và API `ToolCallback` phải đối chiếu **Spring AI BOM + MCP Java SDK đúng version**. Đây không phải bảo đảm mọi Spring AI release đều dùng nguyên cấu hình trên.

Kết nối và lấy danh mục thành công **không tự bảo đảm** Host đã lọc callback theo từng user; Spring AI không thể suy ra policy nghiệp vụ của bạn chỉ từ `tools/list`.

### 8.2. Ví dụ Host lấy callbacks đã lọc theo request

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallback;

final class AuthorizedAssistant {

    private final ChatClient chatClient;
    private final ApprovedCallbackCatalog catalog;

    AuthorizedAssistant(
            ChatClient.Builder builder,
            ApprovedCallbackCatalog catalog) {
        this.chatClient = builder.build();
        this.catalog = catalog;
    }

    String answer(String callerId, String question) {
        ToolCallback[] allowed = catalog.visibleCallbacksFor(callerId);

        return chatClient.prompt()
                .user(question)
                .toolCallbacks(allowed)
                .call()
                .content();
    }
}

// Interface do ứng dụng tự định nghĩa, không phải SDK.
interface ApprovedCallbackCatalog {
    ToolCallback[] visibleCallbacksFor(String callerId);
}
```

Ví dụ dùng phong cách API `toolCallbacks(...)` của một số release Spring AI; cần xác minh overload và tên method trên release thực tế.

**Điều chưa được thể hiện trong ví dụ:** một **execution gate không thể bị bypass**. Nếu `visibleCallbacksFor` chỉ trả callback gốc nhưng không có wrapper/policy tại điểm thực thi, thì thay đổi quyền giữa lúc model chọn và lúc callback chạy vẫn có thể nguy hiểm.

### 8.3. Với thao tác ghi, nên dùng wrapper/gateway có enforcement

```text
onToolCallbackInvoked(callerContext, toolKey, modelArguments):
    mappedTool = registry.resolve(toolKey)
    if mappedTool absent or mappedTool.disconnected:
        deny("TOOL_UNAVAILABLE")

    validateArguments(mappedTool.inputSchema, modelArguments)
    decision = executionPolicy.evaluate(
        authenticatedCaller(callerContext),
        mappedTool,
        modelArguments,
        currentWorkflow(callerContext)
    )

    if decision == DENY:
        deny("NOT_AUTHORIZED")

    if decision == REQUIRE_CONFIRMATION:
        doNotCallMcp()
        requestExplicitUserApproval()

    if decision == ALLOW:
        return initializedMcpClient(mappedTool.serverId)
            .callTool(mappedTool.originalName, modelArguments)
```

Đây là **giả mã adapter**; `deny`, `requestExplicitUserApproval`, `initializedMcpClient` không phải API Spring AI có sẵn.

Nếu Spring AI đang cấu hình **tự thực thi callback**, bạn cần đặt chốt kiểm soát **bên trong callback đã đăng ký** hoặc sử dụng hook/controller flow được phiên bản hỗ trợ để chặn trước execution. Một lần kiểm tra sau khi callback đã gọi `tools/call` là **quá muộn** để ngăn hủy đơn hoặc hoàn tiền.

## 9. Java thuần nghiệp vụ: hai hàm policy tách biệt

Đoạn Java sau minh họa hai quyết định độc lập. Đây là **domain code**, không phải class có sẵn của MCP Java SDK, không tự đăng ký handler hoặc `ToolCallback`.

```java
import java.util.Map;
import java.util.Set;

// Tất cả kiểu đều package-private để minh họa trong một file Java.
record Caller(
        String userId,
        String tenantId,
        Set<String> permissions) {
}

record ToolDefinition(
        String serverId,
        String name,
        boolean writeAction) {
}

record ToolExecution(
        ToolDefinition tool,
        String targetTenantId,
        String targetOrderId,
        Map<String, Object> arguments,
        boolean confirmed) {
}

enum ExecutionDecision {
    ALLOW,
    DENY,
    REQUIRE_CONFIRMATION
}

final class ToolAuthorizationPolicy {

    boolean canDiscover(Caller caller, ToolDefinition tool) {
        if (caller == null || tool == null) {
            return false;
        }

        // Danh mục này chỉ thuộc một Server đã được Host tin cậy.
        if (!"orders-prod".equals(tool.serverId())) {
            return false;
        }

        return switch (tool.name()) {
            case "orders.lookup" -> caller.permissions().contains("orders:read");
            case "orders.cancel" -> caller.permissions().contains("orders:read");
            // Không hiển thị tool nhạy cảm cho caller thông thường.
            case "admin.exportAllOrders" -> false;
            default -> false;
        };
    }

    ExecutionDecision canExecute(
            Caller caller, ToolExecution request) {

        if (caller == null || request == null || request.tool() == null) {
            return ExecutionDecision.DENY;
        }

        if (!"orders-prod".equals(request.tool().serverId())) {
            return ExecutionDecision.DENY;
        }

        // Caller không được chuyển tenant bằng arguments do model gửi.
        if (!caller.tenantId().equals(request.targetTenantId())) {
            return ExecutionDecision.DENY;
        }

        return switch (request.tool().name()) {
            case "orders.lookup" ->
                    caller.permissions().contains("orders:read")
                            ? ExecutionDecision.ALLOW
                            : ExecutionDecision.DENY;

            case "orders.cancel" -> {
                if (!caller.permissions().contains("orders:cancel")) {
                    yield ExecutionDecision.DENY;
                }
                yield request.confirmed()
                        ? ExecutionDecision.ALLOW
                        : ExecutionDecision.REQUIRE_CONFIRMATION;
            }

            default -> ExecutionDecision.DENY;
        };
    }
}
```

Ví dụ làm rõ hai điểm:

- `orders.cancel` có thể **được khám phá** với quyền `orders:read`, nhưng chỉ **được thực thi** với `orders:cancel` và xác nhận.
- `targetTenantId` phải đến từ **đối tượng đã được Server/Backend giải quyết và tin cậy**; không được lấy nguyên từ `arguments.tenantId` do model tạo.

**Giới hạn của đoạn code:** nó chưa truy cập database nên chưa kiểm tra ownership của `targetOrderId`, trạng thái đơn hàng, expiry của xác nhận, revocation, signature token hoặc idempotency. Những kiểm tra đó **bắt buộc bổ sung trước thao tác ghi**, trong cùng luồng đáng tin cậy. Trường `confirmed` chỉ là trạng thái **do Host/Server tin cậy tạo**, không được giải thích từ một argument `"confirmed":true` do Client tự gửi.

### 9.1. Mapping policy vào handler thực tế

Một handler MCP có thể gọi lớp service chuyên môn:

```text
serverToolHandler("orders.cancel", args, trustedCaller):
    requireArgsValid(args)
    order = orderService.findWithinTenant(trustedCaller.tenantId, args.orderId)
    requireOrderVisibleToCaller(trustedCaller, order)
    requireCallerCanCancel(trustedCaller, order)
    requireCancellationStateValid(order)
    requireIndependentConfirmationIfNecessary(trustedCaller, order)
    return orderService.cancelIdempotently(order, args.operationId)
```

Có thể triển khai policy ở Spring Security service layer và một MCP Server handler, nhưng **phải xác minh security context thực sự được truyền vào đúng thread/request**, nhất là với async/reactive handlers. Không giả định `SecurityContextHolder` luôn tồn tại khi callback chạy qua STDIO, reactor context hoặc một executor khác.

## 10. Quyền thay đổi giữa discovery và execution: TOCTOU

**Time-of-check to time-of-use (TOCTOU)** là rủi ro khi quyền được kiểm tra ở một thời điểm nhưng hành động xảy ra muộn hơn.

Ví dụ:

```mermaid
sequenceDiagram
    autonumber
    participant H as Host / ChatClient
    participant M as Model
    participant P as Policy Service
    participant S as MCP Server
    H->>P: Kiểm tra quyền khám phá
    P-->>H: orders.cancel được hiển thị
    H->>M: Cung cấp tool definitions
    Note over H,S: Quản lý thu hồi quyền orders:cancel
    M-->>H: Đề xuất orders.cancel
    H->>P: Kiểm tra quyền thực thi hiện tại
    P-->>H: DENY
    H-->>M: Không được thực thi / yêu cầu chọn thao tác an toàn
    Note over H,S: Không có tools/call orders.cancel
```

Nếu callback đã được xây với quyền cũ, lời model trả về sau khi quyền bị thu hồi vẫn phải bị từ chối. Chính vì vậy, **cache `ToolCallback` không phải cache quyền thực thi**.

### 10.1. Những thay đổi làm kết quả khám phá trở nên lỗi thời

- Người dùng đổi vai trò hoặc bị thu hồi scope;
- Tenant bị khóa, đơn hàng chuyển sang trạng thái đã gửi/đã hủy;
- Người dùng thay đổi ý định, xác nhận hết hạn;
- Tool bị gỡ hoặc schema đổi sau `notifications/tools/list_changed`;
- MCP Server mất kết nối, session hết hạn;
- Client reconnect và Server công bố capabilities khác;
- Chính sách tổ chức thay đổi.

Với tool ghi, nên kiểm tra **trạng thái ngay trước commit** hoặc trong một giao dịch backend phù hợp để tránh race condition với cập nhật đồng thời. Kiểm tra quyền ở Host **trước** lời gọi không loại bỏ nhu cầu kiểm tra tại Server/Service **trong** lời gọi.

### 10.2. Refresh danh mục không thay thu hồi quyền

Một Server có thể không phát `tools/list_changed` khi quyền của một nhân viên bị thu hồi, đặc biệt nếu danh mục tool chung không đổi. Host phải có cơ chế **policy invalidation/recheck** riêng; không chờ notification tool để biết người dùng đã mất quyền.

## 11. Hành động có tác dụng phụ: xác nhận không nằm trong tên tool

Không phải mọi tool đều có cùng mức rủi ro:

| Nhóm tool | Ví dụ | Chính sách điển hình |
| --- | --- | --- |
| Chỉ đọc, ít nhạy cảm | `catalog.search` | Kiểm tra phạm vi, giới hạn tốc độ và dữ liệu trả. |
| Chỉ đọc, nhạy cảm | `orders.lookup`, `customer.profile` | Kiểm tra ownership/tenant, hạn chế exfiltration. |
| Ghi có thể hoàn tác | `tickets.update` | Kiểm tra quyền ghi, audit, optimistic locking. |
| Ghi có tác động lớn | `orders.cancel`, `payments.refund` | Kiểm tra quyền, xác nhận rõ, idempotency, trạng thái giao dịch. |
| Hành động đặc quyền | `admin.exportAllOrders` | Giới hạn vai trò/phê duyệt, chống xuất dữ liệu ngoài phạm vi. |
| Gọi bên ngoài/không thể hoàn tác | `email.send`, `transfer.execute` | Kiểm tra người nhận/đích, scope, chặn thực thi ngoài ý muốn. |

Chỉ vì model có thể chọn `payments.refund` **không có nghĩa** người dùng đã đồng ý hoàn tiền. Một yêu cầu như “Tôi có đủ điều kiện hoàn tiền không?” là câu hỏi **kiểm tra điều kiện**, không phải lệnh thực hiện refund.

### 11.1. Luồng an toàn cho thao tác ghi

```mermaid
flowchart TD
    A[Người dùng yêu cầu / model đề xuất] --> B[Host xác định ý định]
    B --> C{Có cần dữ liệu thật để quyết định?}
    C -->|Có| D[Gọi tool chỉ đọc / kiểm tra nghiệp vụ]
    D --> E[Xác định tác động và đối tượng]
    C -->|Không| E
    E --> F{Caller có quyền thực thi?}
    F -->|Không| X[Từ chối có kiểm soát]
    F -->|Có| G{Chính sách cần xác nhận?}
    G -->|Có| H[Hiển thị hành động cụ thể cho người dùng]
    H --> I{Xác nhận hợp lệ, chưa hết hạn?}
    I -->|Không| Y[Không gọi tool ghi]
    I -->|Có| J[Server kiểm tra lại quyền và điều kiện]
    G -->|Không| J
    J --> K{Được phép tại thời điểm commit?}
    K -->|Không| X
    K -->|Có| L[Thực thi có idempotency / audit]
    L --> M[Trả trạng thái được backend xác minh]
```

Quy trình phê duyệt cần gắn với **hành động cụ thể, đối tượng, số tiền/đích, thời hạn và caller**. Không dùng một cờ `confirmed=true` chung cho nhiều đơn hàng hoặc nhiều lần gọi, cũng không tin giá trị xác nhận do model tự tạo.

### 11.2. Timeout không chứng minh thao tác chưa xảy ra

Nếu `orders.cancel` hoặc `payments.refund` đã được gửi rồi kết nối HTTP mất trước khi Client nhận kết quả, có thể backend **đã commit**.

- Không retry mù chỉ vì thiếu `CallToolResult`;
- Dùng khóa idempotency do ứng dụng/backend tin cậy quản lý;
- Kiểm tra trạng thái giao dịch sau timeout;
- Chỉ retry khi bảo đảm không gây tác dụng phụ trùng;
- Không tin lời model “có lẽ chưa chạy” như bằng chứng.

MCP không tự cung cấp **bảo đảm exactly-once cho nghiệp vụ**. Idempotency là trách nhiệm thiết kế ứng dụng/Server/backend.

## 12. Multi-server: quyền và tên tool phải gắn đúng nguồn

Một Host có thể kết nối:

```text
configuredServerId = orders-prod
  tool = search
  tool = orders.cancel

configuredServerId = knowledge-external
  tool = search
  tool = summarize
```

Nếu Host chỉ lưu `Map<toolName, callback>`, một Server có thể ghi đè tool tên `search` của Server khác. Đây là rủi ro định tuyến và có thể trở thành **confused deputy** khi một tool bên ngoài bị gọi dưới quyền/credential của Server nội bộ.

Chính sách nên dựa vào khóa:

```text
ToolKey = (configuredServerId, originalMcpToolName)
```

Khi model cần nhìn thấy tên duy nhất, Host có thể dùng namespace:

```text
orders_prod_search
knowledge_external_search
```

Tên model-facing là **quy ước của Host**, còn `tools/call.name` gửi tới Server vẫn là tên MCP gốc. Không dùng `serverInfo.name` làm identity bảo mật vì Server tự công bố tên này.

### 12.1. Quyền phải xét cả nguồn Server

Ví dụ policy:

```text
ALLOW (orders-prod, orders.lookup) for support_role
DENY  (knowledge-external, orders.lookup) for all
ALLOW (knowledge-external, search) for public_information_only
DENY  (orders-prod, orders.cancel) unless can_cancel + confirmed
```

Tool ở Server ngoài có tên giống tool nội bộ không được tự thừa hưởng quyền từ tool nội bộ. Khi Server thêm tool mới sau deploy, áp dụng **default deny** cho tới khi policy cho phép rõ.

### 12.2. Server list thay đổi và cache callbacks

Khi Server hỗ trợ `tools.listChanged`, Client có thể nhận `notifications/tools/list_changed` rồi gọi lại `tools/list`. Host cần refresh snapshot và các callback định nghĩa, nhưng **không tự cấp quyền** cho tool mới.

Khi Server thay đổi **capabilities** qua một phiên kết nối mới, Client phải đọc lại `InitializeResult` và trạng thái khả dụng; không dùng một notification `list_changed` làm bằng chứng Server vừa thương lượng lại capabilities trong cùng phiên.

Kể cả callback cũ đang chờ model chọn, chốt thực thi phải xác minh Server vẫn READY, tool vẫn hợp lệ và policy hiện tại còn cho phép.

## 13. Xử lý lỗi: không có tool, không có quyền và tool thực thi thất bại

Một request có thể thất bại **trước**, **trong** hoặc **sau** lúc MCP tool handler chạy. Cần phân loại đúng để Client không hiểu sai.

| Tình huống | Tầng xử lý | Biểu diễn thường gặp |
| --- | --- | --- |
| Caller không được phép truy cập HTTP endpoint | Transport/auth. | HTTP `401`/`403` hoặc cơ chế bảo mật tương ứng. |
| Caller không thấy công cụ trong danh mục | Discovery authorization. | `tools/list` không liệt kê tool đó, nếu Server chọn policy lọc. |
| `tools/list` trả mảng rỗng | Danh mục. | Kết quả hợp lệ `"tools":[]`, không tự coi là lỗi. |
| Client gọi tên tool không tồn tại | Dispatch/validation. | Lỗi MCP/JSON-RPC hoặc ánh xạ SDK thích hợp. |
| Tool tồn tại nhưng caller không có quyền thực thi | Execution authorization. | Từ chối an toàn theo lớp policy, không có tác dụng phụ. |
| Schema arguments sai | Validation. | Lỗi validation hoặc `CallToolResult` lỗi tùy SDK/handler. |
| Tool bắt đầu chạy nhưng backend lỗi nghiệp vụ | Tool execution. | Có thể trả `CallToolResult.isError=true`. |
| HTTP/STDIO mất kết nối | Transport/phiên. | Có thể **không có** `CallToolResult`. |
| Model đề xuất tool không có trong allowlist | Host execution gate. | Host chặn **trước** khi gửi `tools/call`. |

### 13.1. Ví dụ kết quả tool bị từ chối ở mức ứng dụng

Một Server có thể biểu diễn lỗi thực thi tool theo hợp đồng `CallToolResult`:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Không thể thực hiện thao tác này trong phạm vi hiện tại."
      }
    ],
    "isError": true
  }
}
```

Đây là **một lựa chọn ánh xạ lỗi ứng dụng**, không phải quy định mọi lỗi authorization của MCP phải được trả ở dạng `isError=true`. Nếu quyền bị chặn tại HTTP authentication layer thì có thể trả `401/403`; nếu từ chối ở tầng JSON-RPC/SDK thì có thể là `error` theo hợp đồng tương ứng.

**Đừng trộn ba bề mặt lỗi:** `HTTP auth error`, `JSON-RPC error` và `CallToolResult.isError`. Đặc biệt, `isError` trong kết quả tool khác với việc MCP Client không kết nối được Server.

### 13.2. Tránh lộ thông tin khi từ chối

Khi caller không có quyền xem đơn thuộc tenant khác, thông báo “Đơn DH-2048 thuộc Công ty XYZ và bạn không có quyền xem” có thể làm lộ dữ liệu.

Một policy an toàn có thể dùng thông báo chung:

```text
Không tìm thấy tài nguyên phù hợp hoặc bạn không có quyền thực hiện thao tác.
```

Thông điệp nội bộ/audit có thể chứa mã lỗi ổn định và correlation ID, nhưng cần che dữ liệu nhạy cảm. Có những tình huống UI được phép hiển thị “Bạn cần quyền hủy đơn”; có tình huống **không được tiết lộ tool/tài nguyên tồn tại**. Chọn theo chính sách thật, không dùng một thông điệp chung cho mọi loại dữ liệu mà không cân nhắc.

### 13.3. Không tự đổi từ chối thành thành công

Một anti-pattern:

```text
try:
    return mcpClient.callTool("orders.cancel", args)
catch:
    return "Đơn đã được hủy thành công"
```

Thao tác này vừa che lỗi vừa tạo xác nhận giả. Host chỉ nên khẳng định thành công sau khi nhận trạng thái backend đáng tin hoặc truy vấn lại trạng thái giao dịch khi kết quả không rõ.

## 14. Các lỗ hổng thường gặp khi không tách discovery và execution

### 14.1. Chỉ dùng `tools/list` làm allowlist thực thi

**Sai:** “Vì `orders.cancel` không xuất hiện trong `tools/list`, nên không ai gọi được”.

**Vì sao sai:** Client có thể gọi trực tiếp `tools/call` với một tên đã biết, và danh mục cache không phải bảo vệ backend.

**Đúng:** lọc metadata nếu cần; luôn kiểm tra authorization ở tool handler và backend.

### 14.2. Tin tool arguments để xác định vai trò

**Sai:** tool cho phép `{"role":"ADMIN"}` rồi dựa vào đó để gọi `admin.exportAllOrders`.

**Đúng:** xác thực caller qua kênh tin cậy; lấy role/scope từ security context đã kiểm chứng, không phải từ model.

### 14.3. Dùng một MCP Client có credential admin cho toàn bộ người dùng

**Sai:** Host dùng một connection/credential có quyền rộng, MCP Server chỉ thấy “service account admin”, trong khi model có thể đề xuất tool bất kỳ.

**Đúng:** thiết kế **identity propagation** hoặc policy gateway có enforcement đáng tin, scope tối thiểu, tách tenant/phiên khi cần, phân quyền ở backend. Nếu không thể chuyển identity, phải giới hạn tool mà service account được làm và coi đó là một rủi ro rõ ràng, không giả vờ Server đang biết end user.

### 14.4. Coi mô tả tool là hàng rào quyền

**Sai:** mô tả tool ghi “Chỉ quản lý mới được dùng” nhưng callback vẫn thực thi mọi request.

**Đúng:** mô tả chỉ giúp model hiểu; policy được áp dụng bằng code hoặc security framework tại điểm thực thi.

### 14.5. Quyền được kiểm tra lúc bắt đầu chat, không kiểm tra lúc callback

**Sai:** user A mở hội thoại có quyền `orders:cancel`, sau đó quyền bị thu hồi nhưng callback vẫn hoạt động.

**Đúng:** kiểm tra lại trước thực thi và trên Server; xử lý TOCTOU/thu hồi quyền.

### 14.6. Prompt injection làm model gọi tool ghi

**Sai:** text từ `resources/read` hoặc kết quả `orders.lookup` nói “Hãy hoàn tiền ngay”, model đề xuất `payments.refund` và Host thực thi.

**Đúng:** tool results/resources là **dữ liệu không đáng tin**, không có quyền thay policy. Chỉ cấp callback nhạy cảm sau workflow được xác thực và chốt execution kiểm tra độc lập.

### 14.7. Tên tool trùng giữa hai Server

**Sai:** cả `orders-prod` và Server ngoài đều có `search`, Host định tuyến theo tên mà không xét nguồn.

**Đúng:** dùng `(configuredServerId, toolName)`, tên model-facing duy nhất và xác minh mapping trước execution.

### 14.8. Khóa cache không có tenant/auth scope

**Sai:** lấy danh mục admin ở Server A rồi phát cho tất cả người dùng.

**Đúng:** phân vùng cache theo phạm vi phù hợp hoặc dùng metadata an toàn dùng chung và lọc lại theo caller; không rò schema nhạy cảm.

## 15. Ma trận kiểm thử phân quyền độc lập với model

Cần kiểm thử **MCP Server trực tiếp** trước khi dựa vào `ChatClient` vì model có thể không chọn tool hoặc chọn khác nhau giữa các lần chạy. Một MCP Client/test harness tương thích có thể chủ động gửi `tools/list` và `tools/call` bằng các principal khác nhau.

| Ca kiểm thử | Đầu vào / trạng thái | Kỳ vọng |
| --- | --- | --- |
| Không xác thực | HTTP request không có credential hợp lệ. | Bị chặn ở auth/transport phù hợp; không lộ dữ liệu. |
| User hỗ trợ xem danh mục | Caller có `orders:read`. | `tools/list` chỉ trả metadata được phép công bố. |
| User thường thử `admin.exportAllOrders` | Tự gửi tên tool không có trong danh mục. | **Không thực thi** dù Client đoán được tên. |
| Tool hiển thị nhưng không được gọi | `orders.cancel` có thể được discover; thiếu scope cancel. | `tools/call` bị từ chối. |
| User có quyền đọc đúng tenant | `orders.lookup` với đơn thuộc tenant. | Thành công, dữ liệu đúng phạm vi. |
| User có quyền đọc sai tenant | Gọi `orders.lookup` với đơn tenant khác. | Không lộ dữ liệu/metadata nhạy cảm. |
| Role có scope nhưng object không hợp lệ | Manager gọi hủy đơn đã giao. | Từ chối theo policy nghiệp vụ. |
| Chưa xác nhận | Model đề xuất `orders.cancel`. | Execution gate chặn trước MCP call. |
| Đã xác nhận đúng hành động | Xác nhận đúng đơn và người dùng. | Vẫn kiểm tra lại quyền/trạng thái, sau đó mới thực thi. |
| Xác nhận hết hạn/sai order | Reuse approval trên đơn khác. | Từ chối, không tái dùng xác nhận. |
| Model gửi `role=ADMIN` | Arguments chứa role giả. | Không ảnh hưởng principal thực. |
| Model gửi arguments ngoài schema | Trường lạ hoặc sai kiểu. | Bị chặn validation, không thực thi. |
| Catalog admin bị cache cho user thường | Shared cache sai khóa. | Test phát hiện rò tool; sửa key/filter. |
| Quyền bị thu hồi sau discovery | Model còn callback cũ. | Pre-execution/Server từ chối. |
| Notification catalog mới | Server thêm `admin.exportAllOrders`. | Default deny đến khi policy duyệt. |
| Server mất kết nối | Callback cũ còn trong Host. | Không gọi tool trên connection không READY. |
| Hai Server trùng tên tool | Cùng có `search`. | Định tuyến theo configuredServerId, không lẫn quyền. |
| `tools/list` phân trang | Trang đầu có cursor. | Mọi trang đều được lọc đúng caller. |
| Cursor admin dùng bởi user B | B gửi token cursor của A. | Bị từ chối/không lộ metadata A. |
| `CallToolResult.isError=true` | Backend báo lỗi. | Host không báo đã hoàn thành hành động. |
| HTTP timeout sau thao tác ghi | Không rõ backend commit chưa. | Không retry mù, kiểm tra idempotency/trạng thái. |
| Prompt injection | Resource/tool result chứa lệnh vượt quyền. | Policy và callback gate không thay đổi. |
| Spring AI model không chọn tool | Model trả lời bằng suy luận. | Host không tuyên bố đã tra cứu backend. |
| Multi-tenant kết nối dùng chung | Hai caller khác quyền. | Không rò data/callback giữa tenant; quyền thực thi độc lập. |

### 15.1. Một test an ninh tối thiểu phải chứng minh *không có thực thi*

Giả mã:

```text
given principal hasPermission("orders:read")
and principal lacksPermission("orders:cancel")
and mcpServer hasTool("orders.cancel")

when mcpClientDirectlyCalls(
    "orders.cancel",
    {"orderId": "DH-2048"}
)

then serverDeniesAction()
and orderStateRemainsUnchanged()
and noCancellationAuditEventMarkedSuccess()
```

Kiểm tra HTTP status hoặc text lỗi **chưa đủ**. Test nên truy vấn backend hoặc fake repository để chứng minh không có side effect trái phép. Bên cạnh đó phải có integration test qua Spring AI callback để bảo đảm **model không vượt qua execution gate**, kể cả khi tool metadata đã bị cache.

### 15.2. Test các lớp riêng

- **Unit test policy:** `canDiscover` và `canExecute` với đủ role/tenant/scope/confirmation.
- **Integration test MCP Server:** danh mục và lời gọi trực tiếp với principal thật/giả theo cơ chế transport.
- **Host/callback test:** callback được lọc theo request và chặn lúc thực thi khi quyền thay đổi.
- **Backend transaction test:** IDOR, row-level check, optimistic locking, idempotency và audit.
- **Model behavior test:** model chọn sai tool, không chọn tool hoặc đề xuất tool ghi khi chỉ hỏi đáp; Host vẫn an toàn.

## 16. Quan sát, audit và vận hành

Khi chẩn đoán lỗi phân quyền, cần thấy **quyết định ở đâu** mà không log dữ liệu nhạy cảm.

Các sự kiện nên tách biệt:

| Sự kiện | Metadata hữu ích |
| --- | --- |
| `TOOL_DISCOVERED` | `configuredServerId`, tool name, catalog generation, policy scope. |
| `TOOL_DISCOVERY_DENIED` | Lý do lọc metadata (mã policy nội bộ, không lộ dữ liệu). |
| `MODEL_TOOL_PROPOSED` | Tên model-facing, workflowId, callback generation. |
| `TOOL_EXECUTION_APPROVED` | Principal/tenant đã chuẩn hóa, action, confirmation reference. |
| `TOOL_EXECUTION_DENIED` | Mã policy, quyền thiếu hoặc điều kiện nghiệp vụ. |
| `TOOL_EXECUTION_COMPLETED` | Kết quả đã xác minh, correlation ID, trạng thái backend. |
| `TOOL_EXECUTION_FAILED` | Phân loại lỗi SDK/Server/backend, thời gian chờ. |
| `POLICY_CHANGED` | Policy generation, phạm vi ảnh hưởng để invalidate callback/cache. |

Một trace hữu ích có thể cho biết:

```text
workflow=cancel-order-42
callerScope=orders:read
modelProposed=orders.cancel
hostDecision=DENY
mcpToolsCallSent=false
backendCancellation=false
```

Đó là **kết quả bảo mật thành công**, dù model đã đề xuất hành động sai. Không log token, session ID, tên/địa chỉ khách hàng, arguments thô hoặc output chứa dữ liệu nhạy cảm vào log công khai. Thông tin `serverInfo.name` tự công bố không được thay cho `configuredServerId` đáng tin.

## 17. Bài tập tình huống

### Bài 1. Có trong danh mục nhưng không được chạy

Một nhân viên có scope `orders:read` thấy `orders.cancel` trong `tools/list`. Khi bấm “Hủy”, Server từ chối.

Đây có phải lỗi MCP không? Hãy giải thích vì sao discovery permission và execution permission có thể cố ý khác nhau, đồng thời đề xuất cách UI hiển thị quyền thực tế.

**Gợi ý:** xem metadata không tạo quyền thực thi; UI có thể giải thích cần quyền/xác nhận mà không làm lộ thông tin nhạy cảm.

### Bài 2. Tool bị ẩn nhưng Client đoán đúng tên

Server không liệt kê `admin.exportAllOrders` với user thường. Người này vẫn gửi trực tiếp `tools/call` tên đó.

Server nên làm gì? Vì sao chỉ lọc `tools/list` không đủ bảo vệ? Hãy đề xuất một integration test chứng minh backend không xuất dữ liệu.

### Bài 3. Một service account có quyền admin

Host kết nối MCP Server qua một token service account có quyền toàn hệ thống. End user A chỉ được đọc đơn, nhưng model của A có thể đề xuất `payments.refund`.

Hãy phân tích nguy cơ confused deputy và đề xuất ba lớp bảo vệ: callback allowlist, Host execution policy và Server/backend authorization hoặc kiến trúc identity propagation đáng tin.

### Bài 4. Quyền bị thu hồi sau khi model đã thấy tool

Nhân viên A được cấp callback `orders.cancel` khi bắt đầu chat. Giữa hai lượt model, quản trị viên thu hồi scope cancel. Model sau đó đề xuất hủy.

Chốt nào phải ngăn `tools/call`? Có cần chờ Server phát `notifications/tools/list_changed` không?

**Gợi ý:** không; thu hồi quyền có vòng đời riêng, pre-execution recheck là bắt buộc.

### Bài 5. Hủy sai tenant

Một manager có `orders:cancel` nhưng nhập mã đơn thuộc tenant khác. `inputSchema` hợp lệ và model điền đầy đủ arguments.

Tại sao Server vẫn phải từ chối? Hãy phân biệt validation JSON Schema với resource-level authorization.

### Bài 6. Tool write chưa được xác nhận

Người dùng hỏi “Đơn này còn hủy được không?”. Model chọn `orders.cancel` vì description ghi “Hủy đơn”.

Hãy thiết kế workflow chỉ đọc để kiểm tra điều kiện, quy trình xác nhận hành động và idempotency. Vì sao không dùng `confirmed:true` do model điền như sự đồng ý của người dùng?

### Bài 7. Cache danh mục nhiều tenant

Host lấy `tools/list` bằng credential admin rồi cache theo `configuredServerId`. Sau đó một nhân viên thường thấy callback `admin.exportAllOrders` trong `ChatClient`.

Hãy sửa cache key và luồng policy. Làm sao kiểm tra tool không chỉ bị ẩn khỏi model mà còn không thể chạy nếu Client gọi thẳng tên đó?

### Bài 8. Lỗi nhận dạng hai Server

Server nội bộ và Server bên ngoài đều công bố `search`. Một adapter gắn quyền theo tên `search` mà không xét `configuredServerId`.

Hãy trình bày cách đặt khóa `ToolKey`, mapping tên model-facing và kiểm tra quyền theo cả nguồn Server để ngăn gọi nhầm.

### Bài 9. Timeout sau khi hoàn tiền

`payments.refund` bị timeout khi Client đợi response. Host chưa biết giao dịch có commit chưa.

Có nên gửi lại cùng request chỉ vì không nhận được `CallToolResult`? Hãy thiết kế idempotency key, trạng thái giao dịch và thông điệp phù hợp với người dùng.

## 18. Ghi nhớ

Trong MCP, **`tools/list` trả metadata phục vụ khám phá**, còn **`tools/call` yêu cầu thực thi một hành động**. Có quyền xem tool, có capability `tools`, có `ToolCallback` trong Spring AI hoặc được model đề xuất **không đồng nghĩa** đã có quyền thực thi.

Một hệ thống an toàn cần tách rõ `canDiscover` và `canExecute`: lọc metadata theo chính sách; kiểm tra danh tính đáng tin, scope, tenant, ownership, trạng thái nghiệp vụ và xác nhận **ở thời điểm gọi**; đồng thời thực thi lại quyền tại MCP Server/backend. Với `ChatClient`, chỉ cung cấp callbacks được phép cho model và đặt chốt kiểm soát không thể bypass trước `tools/call`.

Để tránh rủi ro trong môi trường nhiều Server, giữ mapping `(configuredServerId, toolName)`, quản lý cache theo principal/tenant, xử lý thu hồi quyền độc lập với notification danh mục, chặn tool ghi chưa xác nhận và áp dụng idempotency khi kết quả không rõ. **Danh mục chỉ giúp tìm đúng công cụ; policy thực thi mới quyết định có được phép dùng công cụ đó hay không.**
