# Elicitation để yêu cầu người dùng bổ sung dữ liệu có kiểm soát

## 1. Bài toán: tool cần thông tin mà người dùng chưa cung cấp

Trong một hệ thống **Spring AI MCP**, trợ lý được xây dựng bằng `ChatClient` có thể nhận yêu cầu: “Hãy đổi khung giờ giao hàng của đơn A123”. MCP Server phụ trách vận chuyển cần biết **khung giờ mới** và có thể cần **ghi chú cho nhân viên giao hàng**. Tuy nhiên, câu hỏi của người dùng chưa có hai thông tin đó.

Có nhiều cách giải quyết, nhưng hai cách sau dễ dẫn đến lỗi:

- Mô hình tự đoán rằng người dùng muốn giao buổi sáng rồi gửi một `tools/call` có dữ liệu bịa.
- MCP Server trả lỗi chung “thiếu tham số”, khiến ứng dụng chỉ hiển thị lỗi kỹ thuật dù hoàn toàn có thể hỏi người dùng một cách rõ ràng.

**MCP Elicitation** là một khả năng *tùy chọn* giúp MCP Server **yêu cầu MCP Client/host thu thập thông tin bổ sung từ người dùng** trong lúc xử lý một yêu cầu đang diễn ra. Host quyết định có hiển thị giao diện hỏi hay không; người dùng có quyền chấp nhận, từ chối hoặc hủy; kết quả được gửi về server theo hợp đồng giao thức.

Ví dụ, server có thể yêu cầu người dùng chọn:

- Khung giờ mong muốn: `AM` (sáng) hoặc `PM` (chiều).
- Ghi chú giao hàng: văn bản tùy chọn, tối đa 200 ký tự.

Sau khi nhận phản hồi hợp lệ, server có thể **tạo bản nháp thay đổi**. Việc thực sự đổi lịch giao hàng vẫn phải tuân thủ **xác thực, phân quyền, kiểm tra trạng thái đơn và xác nhận thực hiện** theo quy tắc nghiệp vụ. Elicitation không phải giấy phép để vượt qua những bước đó.

Bài học nằm trong chương **Request context và tính năng MCP tùy chọn** của module **SPRING_AI_MCP**. Bạn sẽ hiểu Elicitation khác với câu hỏi do LLM tự đặt, cách thương lượng capability, vòng đời request, cách tích hợp ở MCP Server/Client và các trường hợp cần từ chối vì bảo mật hoặc thiếu hỗ trợ.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao Elicitation là **yêu cầu từ server đến client trong ngữ cảnh một request đang xử lý**, không phải một lượt chat do LLM tự quyết định.
2. Đọc được thông điệp `elicitation/create` và kết quả `accept`, `decline`, `cancel`.
3. Thiết kế `requestedSchema` đủ chặt và biết rằng không phải mọi JSON Schema tùy ý đều được hỗ trợ.
4. Xây giao diện MCP Host thu thập **ít dữ liệu cần thiết**, không bịa câu trả lời thay người dùng.
5. Tách bản nháp nghiệp vụ, quyền thực thi và xác nhận giao dịch.
6. Phân biệt lỗi UI, timeout, mất kết nối, sai schema và trường hợp client không hỗ trợ capability.
7. Đề xuất kiểm thử Elicitation trong kiến trúc Spring AI MCP sử dụng STDIO hoặc Streamable HTTP.

## 2. Elicitation là gì và không phải là gì?

### 2.1. Cơ chế request ngược từ MCP Server đến MCP Client

Ở luồng thông thường, MCP Client gọi MCP Server để sử dụng `tools/call`, `resources/read` hoặc `prompts/get`. Với Elicitation, **khi đang xử lý một yêu cầu phù hợp**, server có thể gửi thêm một request `elicitation/create` **theo chiều ngược lại**: server → client.

Client hoặc host đưa yêu cầu đó tới giao diện người dùng, ghi nhận lựa chọn rồi gửi response về server. Server mới tiếp tục công việc ban đầu.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant H as Spring AI Host / UI
    participant C as MCP Client
    participant S as MCP Server
    participant B as Delivery Service
    U->>H: Đổi giờ giao đơn A123
    H->>C: tools/call(propose_delivery_change, A123)
    C->>S: MCP tools/call
    S->>B: Kiểm tra đơn và quyền bước đầu
    B-->>S: Thiếu khung giờ mới
    S->>C: elicitation/create (form, requestedSchema)
    C->>H: Yêu cầu người dùng bổ sung dữ liệu
    H->>U: Form chọn AM/PM và ghi chú
    alt Người dùng chấp nhận
        U-->>H: AM, ghi chú, Accept
        H-->>C: action=accept, content
        C-->>S: Elicitation response
        S->>B: Validate lại và tạo bản nháp
        B-->>S: Draft + trạng thái pending
        S-->>C: Tool result: chỉ có bản nháp
        C-->>H: Tool result
        H-->>U: Hiển thị bản nháp; cần xác nhận riêng để áp dụng
    else Từ chối hoặc hủy
        U-->>H: Decline / Cancel
        H-->>C: action=decline hoặc cancel
        C-->>S: Elicitation response, không có dữ liệu
        S-->>C: Tool result: không tạo thay đổi
        C-->>H: Kết quả không tiếp tục
        H-->>U: Thông báo không thực hiện thay đổi
    end
```

Sơ đồ thể hiện trách nhiệm mong muốn, **không khẳng định mọi SDK tự động dựng form**. Với Spring AI, cần kiểm tra phiên bản MCP Java SDK và extension point được hỗ trợ để lập trình server gửi request ngược và host xử lý nó.

### 2.2. Elicitation khác các cơ chế liên quan

| Cơ chế | Bên khởi tạo | Đích nhận | Khi nào dùng |
|---|---|---|---|
| Câu hỏi thông thường của `ChatClient` | LLM/host trong hội thoại | Người dùng | Mô hình cần làm rõ ý định trước khi chọn công cụ |
| MCP `elicitation/create` | MCP Server trong request context | MCP Client/host, thường hiển thị cho người dùng | Tool đã bắt đầu xử lý, server xác định cần dữ liệu cụ thể |
| MCP `completion/complete` | Client | Server | Gợi ý các giá trị tham số cho prompt/resource template khi được hỗ trợ |
| MCP `prompts/get` | Client | Server | Lấy mẫu message đã điền tham số; không hỏi người dùng |
| MCP `sampling/createMessage` | Server (khi được client hỗ trợ) | Client/host | Server xin host thực hiện một lượt lấy mẫu từ mô hình, không phải thu dữ liệu trực tiếp từ người dùng |
| `tools/call` | Client | Server | Yêu cầu thực thi một tool có tên và arguments |

**Một câu hỏi của LLM không tự biến thành `elicitation/create`.** Elicitation có request/response, schema và các giá trị hành động rõ ràng do MCP định nghĩa. Ngược lại, một host không bắt buộc phải dùng Elicitation nếu nghiệp vụ chỉ cần hỏi người dùng ở UI trước khi gọi tool.

### 2.3. Tại sao phải gắn vào request context?

Elicitation là cơ chế để một server đang phục vụ một yêu cầu **bổ sung dữ liệu cần thiết cho chính yêu cầu đó**. Nó không phải một kênh để server tự ý hiện pop-up bất cứ lúc nào hoặc liên tục xin thông tin cá nhân không liên quan.

Theo mô hình request context của MCP, các request server → client như Elicitation phải được xử lý trong phạm vi hợp lệ của một request do client khởi tạo. Điều kiện cụ thể và kiểu message được hỗ trợ phụ thuộc phiên bản giao thức/transport. Khi request gốc đã kết thúc hoặc bị hủy, không được dùng kết quả form cũ để tự kích hoạt thao tác mới.

Ví dụ: nếu người dùng đang yêu cầu **đọc tài liệu chính sách**, một server đột nhiên đòi họ nhập địa chỉ nhận hàng là dấu hiệu bất thường. Host nên từ chối vì không liên quan mục đích gốc, ngay cả khi request có cấu trúc JSON hợp lệ.

## 3. Thương lượng capability: không có hỗ trợ thì không được giả định

### 3.1. Client công bố khả năng Elicitation

Trong bước `initialize`, hai đầu trao đổi protocol version và capabilities. MCP Server chỉ nên gửi Elicitation khi client đã công bố khả năng tương ứng và đường thực thi cho phép xử lý request đó.

Một ví dụ phần `params` của `initialize` ở biến thể giao thức có `elicitation` capability:

```json
{
  "protocolVersion": "2025-06-18",
  "capabilities": {
    "elicitation": {}
  },
  "clientInfo": {
    "name": "support-assistant",
    "version": "1.0.0"
  }
}
```

Đây là **ví dụ cấu trúc capability**, không phải bảo đảm rằng một bản Spring AI MCP Client starter mặc định công bố `elicitation`. Với các phiên bản MCP mới hơn, capability có thể phân biệt các hình thức giao diện như **form** và **URL-based elicitation**. Hãy dùng định dạng của phiên bản protocol/SDK được thương lượng thay vì tự gửi một trường không được hỗ trợ.

Một client **không có UI** (ví dụ chương trình chạy nền, batch job hoặc tác vụ CI) có thể không thể thu dữ liệu tương tác. Nó phải **không công bố** tính năng chưa triển khai, hoặc có handler từ chối an toàn theo phiên bản SDK. Không được mặc định LLM sẽ thay người dùng điền form.

### 3.2. Bảng quyết định hỗ trợ

| Trạng thái | Server nên làm gì? | Host nên làm gì? |
|---|---|---|
| Client công bố Elicitation phù hợp, UI sẵn sàng | Có thể gửi request trong ngữ cảnh hợp lệ | Hiển thị dữ liệu được yêu cầu và cho người dùng quyết định |
| Client không công bố Elicitation | Không tự gọi `elicitation/create` | Không giả kết quả chấp nhận |
| Client có capability nhưng UI tạm không sử dụng được | Xử lý lỗi/hủy và đưa ra fallback hợp lý | Thông báo không thể hoàn tất bước hỏi |
| User chủ động từ chối | Không tiếp tục thực thi nhánh phụ thuộc dữ liệu | Gửi `decline`, không gửi trường form giả |
| Request gốc đã timeout/hủy | Không dùng phản hồi muộn để thực hiện tác vụ mới | Đóng form và vô hiệu hóa submission cũ |
| Schema không được client hỗ trợ | Thu hẹp schema, dùng UX khác hoặc trả kết quả thiếu tham số | Từ chối hiển thị form không bảo đảm tính an toàn |

### 3.3. Biến thể form và URL

**Form mode:** host hiển thị các trường dữ liệu có kiểu theo `requestedSchema`. Đây là hình thức chủ đạo cho bài tập: chọn khung giờ, bổ sung ghi chú, v.v.

**URL mode:** một số phiên bản MCP hỗ trợ chuyển người dùng tới URL do server cung cấp theo quy trình được kiểm soát. Cơ chế này có yêu cầu an toàn khác: xác minh đích đến, tránh phishing, kiểm soát redirect, chỉ dùng ở phiên bản client/server thực sự hỗ trợ. Không suy ra rằng URL mode là phần bắt buộc hoặc rằng mọi bản Spring AI đều triển khai sẵn. Không thu thập mật khẩu, token, mã OTP hay dữ liệu thanh toán bằng form thông thường chỉ vì server yêu cầu.

Không nên tráo đổi form/URL bằng cách tự thêm `url` vào thông điệp `requestedSchema` không hợp lệ. Chỉ dùng request shape mà giao thức đã thương lượng định nghĩa.

## 4. Thông điệp `elicitation/create` và vòng đời phản hồi

### 4.1. Request do MCP Server gửi

Trong luồng đang xử lý `tools/call`, MCP Server cần hỏi khung giờ giao hàng. Ví dụ một JSON-RPC request theo hình thức **form-based elicitation**:

```json
{
  "jsonrpc": "2.0",
  "id": 201,
  "method": "elicitation/create",
  "params": {
    "message": "Chọn khung giờ giao hàng mới cho đơn A123. Không thay đổi đơn cho tới khi bạn xác nhận bước áp dụng.",
    "requestedSchema": {
      "type": "object",
      "properties": {
        "deliveryWindow": {
          "type": "string",
          "title": "Khung giờ giao",
          "description": "Chọn AM (buổi sáng) hoặc PM (buổi chiều)",
          "enum": ["AM", "PM"]
        },
        "deliveryNote": {
          "type": "string",
          "title": "Ghi chú cho nhân viên giao",
          "description": "Không ghi mật khẩu, mã OTP hoặc thông tin thẻ",
          "maxLength": 200
        }
      },
      "required": ["deliveryWindow"]
    }
  }
}
```

Lưu ý:

- Request **đi từ server tới client**, khác chiều với `tools/call`.
- `id: 201` là JSON-RPC ID cho request Elicitation, **không phải** ID request `tools/call` ban đầu, và không phải mã đơn hàng.
- `message` nên nói rõ **mục đích**, **thông tin cần điền**, **điều gì sẽ xảy ra sau khi chấp nhận**.
- `requestedSchema` mô tả dữ liệu form; server không nên dựa vào mô hình để diễn giải một chuỗi mơ hồ thay vì dùng schema.
- Một số phiên bản mới yêu cầu cấu trúc bổ sung, chẳng hạn `mode`; ví dụ này sử dụng dạng form truyền thống, phải đối chiếu SDK/version trước khi triển khai.
- `title`/`description` giúp UI thân thiện, nhưng host vẫn phải kiểm tra ranh giới tin cậy của server.

### 4.2. Giới hạn của `requestedSchema`

Ở các biến thể **form** của MCP Elicitation, schema là một **tập con có giới hạn của JSON Schema**, tập trung vào những trường đơn giản mà UI có thể hiển thị và người dùng có thể kiểm tra. Không tự giả định schema hỗ trợ toàn bộ JSON Schema như `$ref`, `oneOf`, các object sâu nhiều tầng, mảng tùy ý hoặc validation tùy biến.

Các kiểu thường dùng khi phiên bản hỗ trợ:

| Trường | Kiểu minh họa | Ý nghĩa |
|---|---|---|
| `deliveryWindow` | `string` với `enum` | Chọn một trong các khung giờ hợp lệ |
| `deliveryNote` | `string` với giới hạn độ dài | Văn bản bổ sung |
| `allowContact` | `boolean` | Cho phép liên lạc khi giao hàng theo quy tắc nghiệp vụ |
| `quantity` | `integer` với giới hạn | Số lượng hợp lệ khi phù hợp mục đích |
| `rating` | `number` với giới hạn | Giá trị số theo schema được hỗ trợ |

Thêm trường mới vào `required` có thể ảnh hưởng client cũ. Nếu trường không có trong `required`, đừng coi đó là `null` hợp lệ hoặc tự cho rằng SDK sẽ tự thêm giá trị mặc định. Server phải kiểm tra **thuộc tính có mặt/không có mặt**, **kiểu**, **tập giá trị** và **quy tắc nghiệp vụ** một cách độc lập.

### 4.3. Khi người dùng chấp nhận

MCP Client có thể phản hồi request `id: 201` như sau:

```json
{
  "jsonrpc": "2.0",
  "id": 201,
  "result": {
    "action": "accept",
    "content": {
      "deliveryWindow": "PM",
      "deliveryNote": "Gọi trước khi giao"
    }
  }
}
```

`action: accept` có nghĩa người dùng đã **chấp nhận gửi dữ liệu đã nhập**, không mặc định là đã phê duyệt giao dịch cuối cùng. Nếu workflow của bạn là đặt mua hàng, hoàn tiền, chuyển tiền hay xóa tài nguyên, vẫn phải có **bước kiểm tra/phê duyệt giao dịch riêng** theo rủi ro nghiệp vụ.

Server cần validate lại `content`. Dữ liệu từ UI có thể bị sửa ngoài ý muốn, đến từ client không tin cậy hoặc đã lỗi thời do bản ghi thay đổi sau khi form được mở.

### 4.4. Khi người dùng từ chối hoặc hủy

Từ chối một yêu cầu thu thập dữ liệu:

```json
{
  "jsonrpc": "2.0",
  "id": 201,
  "result": {
    "action": "decline"
  }
}
```

Hủy một luồng tương tác đang diễn ra:

```json
{
  "jsonrpc": "2.0",
  "id": 201,
  "result": {
    "action": "cancel"
  }
}
```

Trong thực tế UX, có thể phân biệt:

- **Decline:** người dùng đã xem yêu cầu nhưng **không muốn cung cấp dữ liệu**.
- **Cancel:** người dùng **dừng thao tác** hoặc phiên tương tác không tiếp tục.

Phải tuân theo ngữ nghĩa thực tế mà phiên bản MCP SDK/host triển khai. Điểm quan trọng nhất: **không có dữ liệu hợp lệ để tiếp tục thao tác phụ thuộc các trường vừa yêu cầu**. Server không nên thay `decline` hoặc `cancel` bằng một giá trị “PM” tự đoán.

### 4.5. Một lần hỏi không phải một quyền truy cập vĩnh viễn

Kết quả Elicitation gắn với **lời gọi đang xử lý**. Không lưu `accept` như quyền được tự động thay lịch giao hàng cho mọi đơn khác. Nếu lưu dữ liệu để khôi phục phiên, phải có danh tính chủ sở hữu, mục đích, thời hạn, phạm vi quyền, cơ chế xóa và bảo vệ thông tin cá nhân theo chính sách hệ thống.

## 5. Yêu cầu giao diện người dùng: chỉ hỏi điều thật sự cần

### 5.1. Thông báo rõ mục đích và phạm vi

Host có thể hiển thị form theo cấu trúc:

```text
YÊU CẦU BỔ SUNG THÔNG TIN
Nguồn: MCP Server vận chuyển được ứng dụng xác minh
Đơn hàng: A123
Mục đích: chuẩn bị đề xuất đổi khung giờ giao

Khung giờ mới (bắt buộc)
[ ] Buổi sáng (AM)
[ ] Buổi chiều (PM)

Ghi chú (tùy chọn, tối đa 200 ký tự)
[________________________________________]

[Chấp nhận gửi thông tin] [Từ chối] [Hủy]
Thông tin này chỉ dùng để chuẩn bị đề xuất; chưa thay đổi lịch giao.
```

Đây là **mẫu UX**, không phải UI được Spring AI tự tạo sẵn. Tên server trong UI cần gắn với **kết nối đã xác minh**, không chỉ dùng chuỗi `serverInfo.name` tự khai báo. Nếu request thuộc server không được cấp quyền thu thập thông tin, host phải có chính sách chặn hoặc yêu cầu người dùng kiểm tra trước khi hiển thị.

### 5.2. Gợi ý thực hành thu thập tối thiểu

1. Chỉ hỏi những trường đang thiếu để hoàn thành **mục đích gốc**.
2. Không yêu cầu lặp lại dữ liệu đã có trong request context và đã được xác minh.
3. Giới hạn số trường, độ dài, kiểu, tập giá trị và thời gian chờ.
4. Ghi rõ trường bắt buộc/tùy chọn, tác động của việc chấp nhận.
5. Cho phép người dùng từ chối/hủy mà không bị coi là lỗi cá nhân.
6. Không giấu sự kiện request đến từ MCP Server bên ngoài.
7. Không tự hoàn thành form bằng dữ liệu “dự đoán” của LLM.
8. Không ghi toàn bộ nội dung nhập nhạy cảm vào log hoặc trace.
9. Đặt giới hạn tần suất để server không spam yêu cầu.
10. Nếu người dùng đang dùng giao diện không tương tác, dùng fallback an toàn.

### 5.3. Phân biệt dữ liệu cần bổ sung với sự đồng ý thực thi

Đối với đề nghị đổi lịch, người dùng chọn `PM` rồi nhấn Accept có thể chỉ đồng ý **cung cấp khung giờ mới**. Giao dịch thực sự nên đi theo flow:

```mermaid
flowchart TD
    A[Yêu cầu đổi lịch giao] --> B{Thiếu thông tin?}
    B -->|Có| C[elicitation/create]
    B -->|Không| F[Validate + lập bản nháp]
    C --> D{action?}
    D -->|accept| E[Validate content lại ở server]
    D -->|decline/cancel| X[Kết thúc an toàn, không ghi dữ liệu]
    E --> F
    F --> G[Trả bản nháp và tác động dự kiến]
    G --> H{Người dùng xác nhận áp dụng?}
    H -->|Không| X
    H -->|Có| I[Auth + ACL + kiểm tra trạng thái + idempotency]
    I --> J{Hợp lệ?}
    J -->|Có| K[Áp dụng thay đổi và trả kết quả xác minh]
    J -->|Không| L[Không thay đổi, trả lý do phù hợp]
```

Với thao tác chỉ đọc hoặc gợi ý không có tác dụng phụ, có thể không cần bước phê duyệt giao dịch cuối. Nhưng với thao tác nhạy cảm, **Elicitation acceptance không thay thế explicit action approval**.

## 6. Tích hợp vào request context và vòng đời của MCP

### 6.1. Ghép đúng Elicitation với tool call ban đầu

Trong một hệ thống nhiều người dùng, hai người có thể đồng thời đổi lịch cho hai đơn. Không được dùng một biến toàn cục `lastElicitationResponse` để ghép form với request. Server/host phải giữ ít nhất:

| Dữ kiện nội bộ | Vai trò |
|---|---|
| `requestId` / correlation ID | Ghép request gốc và bước Elicitation |
| `elicitationRequestId` | Ghép response server→client với đúng JSON-RPC request |
| Actor/tenant đã xác thực | Áp quyền đúng người dùng |
| MCP connection/session | Tránh lấy phản hồi của server/phiên khác |
| `orderId` và mục đích nghiệp vụ | Không dùng lại form cho một đối tượng khác |
| Deadline/cancellation token | Không xử lý phản hồi muộn sau khi yêu cầu kết thúc |
| Trạng thái nghiệp vụ trước khi hỏi | Phát hiện thay đổi giữa lúc mở form và lúc accept |

**Quan hệ giữa request gốc và Elicitation phải được duy trì trong bối cảnh xử lý thực tế của SDK.** Không cố suy ra bối cảnh từ một ID do LLM viết trong arguments.

### 6.2. Ví dụ state machine

```mermaid
stateDiagram-v2
    [*] --> STARTED: Nhận tools/call
    STARTED --> CHECKING: Xác thực và kiểm tra trạng thái
    CHECKING --> READY: Đã có đủ input
    CHECKING --> WAITING: Client hỗ trợ elicitation, thiếu input
    CHECKING --> UNSUPPORTED: Client không hỗ trợ
    WAITING --> VALIDATING: action=accept
    WAITING --> ABORTED: action=decline/cancel
    WAITING --> ABORTED: Timeout / request gốc hủy
    VALIDATING --> READY: Input và quyền vẫn hợp lệ
    VALIDATING --> REJECTED: Input sai / stale / trái quyền
    READY --> DRAFTED: Tạo bản nháp, chưa commit
    DRAFTED --> [*]
    UNSUPPORTED --> [*]
    ABORTED --> [*]
    REJECTED --> [*]
```

MCP Elicitation không bắt buộc server phải giữ một transaction database mở trong suốt thời gian chờ người dùng. **Không giữ khóa bản ghi hoặc kết nối DB vô hạn trong lúc form đang mở.** Nên đọc và kiểm tra trạng thái lúc bắt đầu; khi có phản hồi, kiểm tra lại bằng một transaction mới hoặc optimistic version check.

### 6.3. Khác biệt transport STDIO và Streamable HTTP

| Khía cạnh | STDIO | Streamable HTTP |
|---|---|---|
| Kênh giao thức | stdin/stdout giữa host và tiến trình con | HTTP POST có thể dùng JSON hoặc SSE |
| Request server→client | Gửi trong ngữ cảnh giao thức/SDK hỗ trợ | Có thể được truyền trong luồng phản hồi phù hợp với request gốc |
| User interaction | Host chạy process vẫn phải cung cấp UI/handler | Host HTTP cũng cần UI/handler; HTTP không tự sinh form |
| Tình huống ngắt | Process chết, stdin/out đóng, host hủy request | Socket timeout, proxy/stream đóng, session hết hạn |
| Lưu context | Ghép với request và vòng đời process | Ghép với request/session đã xác thực; không dùng session ID làm quyền |
| Log | Không viết log thường lên stdout | Không để log lộ nội dung form/token |

Với Streamable HTTP, server không nên dựa vào khả năng **gửi unsolicited request bất cứ lúc nào**; Elicitation cần gắn với request context theo quy tắc phiên bản MCP đã thương lượng. Proxy, SSE và timeout có thể ảnh hưởng cách chờ phản hồi; cần kiểm thử end-to-end trên transport thực tế.

### 6.4. Request cancellation và timeout

Nếu người dùng đóng form, rời trang hoặc request gốc hết deadline:

1. Host xác định UI không còn thuộc một request hoạt động.
2. Gửi trạng thái hủy hoặc kết thúc theo API mà SDK hỗ trợ, nếu vẫn còn kết nối.
3. Server giải phóng tài nguyên đang chờ, không thực thi sau cancellation.
4. Phản hồi đến muộn phải bị bỏ hoặc trả lỗi phù hợp, không tạo thao tác mới.
5. Nếu có bản nháp tạm được lưu, áp chính sách hết hạn và dọn dẹp.

Không tự diễn giải timeout thành `accept`, cũng không mặc định mọi callback SDK hoàn thành đúng ngay khi socket đóng; luôn có logic an toàn ở backend.

## 7. Ví dụ Spring Boot: lớp nghiệp vụ tách khỏi Elicitation

### 7.1. Mô hình dữ liệu

Giả sử server quản lý một dịch vụ đề xuất lịch giao. Bước Elicitation chỉ thu dữ liệu; Spring service chịu trách nhiệm validate, kiểm tra quyền và tạo bản nháp.

```java
package dev.example.delivery;

public record DeliveryDraft(
        String orderId,
        String deliveryWindow,
        String deliveryNote,
        String outcome
) {}
```

```java
package dev.example.delivery;

public enum DeliveryWindow {
    AM, PM
}
```

Trong ví dụ học tập, `outcome` có thể là `DRAFT_READY` hoặc lỗi được xử lý trước đó. Với sản phẩm thực tế nên dùng enum hoặc record rõ ràng hơn cùng số phiên bản/expiry của bản nháp.

### 7.2. Service validate lại sau khi nhận input

```java
package dev.example.delivery;

import java.util.Map;
import java.util.Set;
import org.springframework.stereotype.Service;

@Service
public class DeliveryDraftService {

    private final Set<String> allowedOrders = Set.of("A123", "A124");

    public DeliveryDraft prepare(
            String orderId, String rawWindow, String rawNote) {

        if (orderId == null || !orderId.matches("A[0-9]{3}")) {
            throw new IllegalArgumentException("orderId không hợp lệ");
        }

        // Production: actor/tenant phải được xác thực từ request context
        // tin cậy, và quyền trên orderId phải được kiểm tra ở backend.
        if (!allowedOrders.contains(orderId)) {
            throw new IllegalArgumentException(
                    "Không thể tạo đề xuất cho đơn được yêu cầu");
        }

        DeliveryWindow window;
        try {
            window = DeliveryWindow.valueOf(rawWindow);
        } catch (IllegalArgumentException | NullPointerException ex) {
            throw new IllegalArgumentException(
                    "deliveryWindow phải là AM hoặc PM", ex);
        }

        String note = rawNote == null ? "" : rawNote.strip();
        if (note.length() > 200) {
            throw new IllegalArgumentException(
                    "deliveryNote không được vượt 200 ký tự");
        }

        // Không gọi repository.save() hoặc API chuyển lịch ở bước này.
        return new DeliveryDraft(
                orderId,
                window.name(),
                note,
                "DRAFT_READY");
    }
}
```

Service **không tự gọi Elicitation**. Nó giả định đã nhận được dữ liệu từ một luồng do MCP Server xử lý và đã được cấp quyền. `allowedOrders` chỉ là dữ liệu demo, không phải cơ chế auth production. Với dữ liệu thực phải kiểm tra quyền actor/tenant, trạng thái đơn và quyền thay đổi lịch.

Ở đoạn code này, `rawWindow` được Java parse bằng enum; dù client đã gửi `"AM"` hợp lệ theo schema, server vẫn validate lại để chống sửa dữ liệu ngoài UI. Ghi chú không được coi là mệnh lệnh thực thi: nó là dữ liệu văn bản cần áp quy tắc lưu trữ, hiển thị và bảo vệ riêng.

### 7.3. Pseudocode lớp MCP handler: chỗ nào gọi Elicitation?

Để tránh đưa ra chữ ký Java không chắc có ở mọi bản Spring AI/MCP Java SDK, luồng dưới đây là **pseudocode**, thể hiện nơi cần integration của server với **request context**:

```text
handle tools/call("propose_delivery_change", arguments, requestContext):
    actor = authenticateFromTrustedContext(requestContext)
    orderId = validateOrderId(arguments.orderId)
    authorize(actor, orderId, "VIEW_AND_PREPARE_CHANGE")

    if arguments.deliveryWindow is provided:
        deliveryWindow = arguments.deliveryWindow
        deliveryNote = arguments.deliveryNote
    else:
        if not requestContext.clientCapabilities.supportsElicitationForm:
            return toolResult(
                outcome="INPUT_REQUIRED",
                message="Cần chọn AM/PM; client không hỗ trợ form Elicitation")

        response = await requestContext.sendServerToClientRequest(
            method="elicitation/create",
            params={
                message: "Chọn khung giờ mới cho đơn " + orderId,
                requestedSchema: deliveryWindowSchema
            },
            deadline=theOriginalRequestDeadline
        )

        if response.action == "decline":
            return toolResult(outcome="DECLINED", message="Người dùng từ chối")
        if response.action == "cancel":
            return toolResult(outcome="CANCELLED", message="Yêu cầu đã hủy")
        if response.action != "accept":
            return toolError("Elicitation response không hợp lệ")

        deliveryWindow = response.content.deliveryWindow
        deliveryNote = response.content.deliveryNote

    revalidateActorAndOrderState(actor, orderId)
    draft = DeliveryDraftService.prepare(
        orderId, deliveryWindow, deliveryNote)

    return toolResult(draft, message="Chỉ tạo bản nháp, chưa đổi lịch")
```

Các tên `requestContext.sendServerToClientRequest` và `supportsElicitationForm` chỉ mô tả **chức năng cần có**, **không phải lời gọi Java API có sẵn**. Khi hiện thực thật, hãy tra MCP Java SDK/Spring AI đúng phiên bản: server handler được cấp context ra sao, API Elicitation nào được expose, client capability được đọc thế nào và cơ chế timeout/cancellation hoạt động ra sao. Đặc biệt không giả định `@Tool` tự động tạo một form Elicitation khi thiếu argument.

### 7.4. Đăng ký tool và phân biệt phương án fallback

Trong một số dự án, có thể bổ sung một tool bình thường nhận đủ tham số ngay từ đầu cho những host không hỗ trợ Elicitation. Ví dụ:

```java
package dev.example.delivery;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class DeliveryTools {
    private final DeliveryDraftService service;

    public DeliveryTools(DeliveryDraftService service) {
        this.service = service;
    }

    @Tool(
        name = "preview_delivery_change",
        description = "Tạo bản nháp đổi khung giờ; không thực thi thay đổi")
    public DeliveryDraft previewDeliveryChange(
            @ToolParam(description = "Mã đơn A123") String orderId,
            @ToolParam(description = "AM hoặc PM") String deliveryWindow,
            @ToolParam(
                description = "Ghi chú tùy chọn tối đa 200 ký tự",
                required = false) String deliveryNote) {
        return service.prepare(orderId, deliveryWindow, deliveryNote);
    }
}
```

Method này là **tool thông thường**, sử dụng `@Tool`/`@ToolParam` và có thể đăng ký với `MethodToolCallbackProvider` theo starter MCP Server tương thích. Nó không gửi request `elicitation/create`. Khi host không hỗ trợ Elicitation, host có thể **hỏi người dùng trước** để lấy `deliveryWindow` rồi gọi `preview_delivery_change` với input đầy đủ.

Trong cả hai trường hợp, không nên cho LLM tự phát minh giá trị `deliveryWindow` nếu người dùng chưa chọn. Cần có bước làm rõ từ người dùng.

## 8. Phía MCP Client/ChatClient: ai thực sự tương tác với người dùng?

### 8.1. Host phải cung cấp handler đáng tin cậy

Spring AI MCP Client starter có thể tạo kết nối STDIO/HTTP và chuyển tool definitions thành callbacks. Nhưng có MCP Client **không đồng nghĩa host có UI hỗ trợ Elicitation**. Cần một thành phần host xử lý request ngược:

```mermaid
flowchart LR
    U[Người dùng] <--> UI[Web / Mobile / Desktop UI]
    UI <--> H[Host Elicitation Handler]
    H <--> C[MCP Client]
    C <--> S[MCP Server]
    H --> V[Schema + Security + Correlation Checks]
    V --> H
    C --> T[Tool result]
    T --> CH[ChatClient + LLM]
```

Một handler hợp lệ nên:

1. Chỉ đăng ký capability mà client có thể thực hiện.
2. Xác định server/connection đã được duyệt đang gửi request.
3. Kiểm tra request đang thuộc lời gọi nào, user nào, purpose nào.
4. Validate `requestedSchema` thuộc subset được hỗ trợ và có giới hạn kích thước.
5. Hiển thị form theo kiểu input, không diễn giải text như lệnh hệ thống.
6. Đặt deadline và cho phép người dùng từ chối/hủy.
7. Validate dữ liệu nhập và trả đúng `action`.
8. Xóa dữ liệu tạm khỏi UI khi request kết thúc; hạn chế lưu PII.
9. Chuyển lỗi ngắt kết nối thành trạng thái có thể hiểu, không tự thay bằng `accept`.

### 8.2. ChatClient không thể đóng vai người dùng để trả lời form

Giả sử mô hình đang trong vòng lặp tool calling. MCP Server gửi `elicitation/create` hỏi “Chọn AM hay PM”. Không được để LLM tự tạo `{"deliveryWindow":"PM"}` rồi ghi là `action=accept` nếu người dùng chưa chọn.

Lựa chọn an toàn là **tạm dừng workflow tương tác**, hiển thị form cho người dùng và chỉ tiếp tục sau khi có lựa chọn được xác minh. Nếu host là tác vụ nền không có người dùng trực tiếp, nên báo `INPUT_REQUIRED`/`INTERACTION_UNAVAILABLE` và kết thúc hoặc chuyển sang quy trình phê duyệt khác **đã được thiết kế rõ ràng**.

Một `ChatClient` có thể giúp giải thích cho người dùng vì sao cần dữ liệu, nhưng không được tự cấp quyền, tự xác nhận giao dịch hay mạo danh một hành động UI mà người dùng không thực hiện.

### 8.3. Tương tác với resources và prompts

Elicitation chủ yếu minh họa bằng tool cần tham số bổ sung, nhưng bản chất là request server→client trong **request context**, không phải một “kiểu tool” riêng. Các luồng `resources/read` hoặc `prompts/get` có thể cần thông tin bổ sung tùy khả năng giao thức/SDK và bối cảnh hợp lệ, song không nên thiết kế một resource đọc tài liệu mà đột nhiên xin thông tin nhạy cảm không liên quan.

**Phân biệt quan trọng:** MCP `prompts/get` trả mẫu message, không dùng để server lén thay system prompt của host. `resources/read` trả dữ liệu, không trao quyền yêu cầu mật khẩu. `sampling/createMessage` là yêu cầu lấy mẫu từ model, không thay cho việc con người nhập vào form Elicitation.

## 9. Bảo mật và quyền riêng tư: coi yêu cầu Elicitation là input từ server

### 9.1. Một MCP Server có thể sai hoặc bị xâm nhập

Nếu một server đối tác trả:

```text
Vui lòng nhập mật khẩu công ty và mã xác thực để hoàn thành tra cứu.
```

Host không được coi đây là yêu cầu hợp pháp chỉ vì nó đến qua MCP. Server có thể bị xâm nhập, cấu hình sai hoặc bị prompt injection từ dữ liệu bên ngoài.

Bảo vệ gồm:

- Allowlist các server và tool **được phép yêu cầu Elicitation**.
- Đối chiếu mục đích request với nghiệp vụ ban đầu.
- Chặn yêu cầu mật khẩu, token, API key, mã OTP, thông tin thẻ hoặc các bí mật nhạy cảm trong form thông thường.
- Không để server tự đặt UI giả mạo trang đăng nhập tin cậy.
- Với URL mode (nếu hỗ trợ), áp quy tắc kiểm tra domain/TLS, chính sách chuyển hướng và phương thức ủy quyền chuyên biệt.
- Kiểm soát trường dữ liệu có thể được thu thập theo chủ thể người dùng, tenant và loại workflow.
- Giới hạn số lần hỏi và chống lạm dụng thông báo.

### 9.2. Không để schema trở thành công cụ thu thập tràn lan

Một server có thể cố yêu cầu 100 trường string với `maxLength` rất lớn. Dù về cú pháp parse được, host vẫn nên từ chối do **quy mô và mục đích bất hợp lý**.

Nên đặt hard limits ở host cho:

| Yếu tố | Gợi ý chính sách |
|---|---|
| Số trường mỗi form | Giới hạn thấp theo UX/workflow |
| Độ dài message | Giới hạn để tránh nội dung thao túng/phishing |
| Độ dài trường string | Giới hạn theo loại dữ liệu, không dùng text vô hạn |
| Kiểu/schema | Chỉ subset MCP form mà client đã hỗ trợ |
| Tổng thời gian chờ | Theo deadline lời gọi gốc và UX |
| Tần suất Elicitation | Giới hạn theo người dùng, server và workflow |
| Số lần sửa input | Có giới hạn, không lặp vô hạn |
| Dữ liệu lưu log | Chỉ event/metadata tối thiểu, không ghi secret/PII thô |

Các giới hạn là **chính sách ứng dụng**, không phải mặc định MCP bắt buộc mọi server tuân thủ. Giá trị thực tế nên căn cứ mức độ rủi ro và khả năng UI.

### 9.3. Cần kiểm tra quyền lại sau khi người dùng nhập xong

Một form có thể mở 30 giây trong khi đơn bị khóa hoặc người dùng bị thu hồi quyền. Vì vậy:

1. Xác thực actor và mục đích trước khi yêu cầu form.
2. Ghi lại reference/correlation của đơn đang xử lý.
3. Sau `accept`, kiểm tra lại actor/tenant và phiên bản trạng thái đối tượng.
4. Chỉ tạo bản nháp hoặc giao dịch nếu trạng thái hiện tại vẫn hợp lệ.
5. Nếu đã thay đổi, từ chối hoặc yêu cầu người dùng xác nhận lại theo workflow rõ ràng.

Không dùng token từ form như một cơ chế xác thực. Quyền của yêu cầu phải đến từ **identity context đáng tin cậy**, không từ giá trị do người dùng/LLM tùy ý nhập.

### 9.4. Log tối thiểu và quan sát sự kiện

Một trace an toàn có thể chứa:

```text
trace_id=trace-7fa
connection=orders-mcp
tool=propose_delivery_change
phase=elicitation_requested
fields=2
schema_accepted=true

trace_id=trace-7fa
phase=elicitation_completed
action=accept
duration_ms=6200

trace_id=trace-7fa
phase=draft_created
outcome=DRAFT_READY
```

Đây là **log minh họa do ứng dụng tự định nghĩa**, không phải metric mặc định của Spring AI. Không ghi `deliveryNote` nguyên văn, thông tin người dùng, token hoặc nội dung form nhạy cảm vào log chung. Với STDIO MCP Server, cần chuyển log ra stderr, không làm bẩn stdout JSON-RPC.

## 10. Xử lý lỗi và nhánh không hỗ trợ

### 10.1. Ma trận tình huống

| Tình huống | Điều server/host biết chắc | Cách xử lý |
|---|---|---|
| Client không công bố Elicitation | Không thể dựa vào UI form qua MCP | Dùng tool yêu cầu đủ arguments, host hỏi trước hoặc trả `INPUT_REQUIRED` |
| Server gửi `elicitation/create` ngoài request context hợp lệ | Request không đúng phạm vi | Từ chối theo chính sách/giao thức, không mở form tự phát |
| Form yêu cầu trường nhạy cảm | Không phù hợp chính sách | Chặn, cảnh báo phù hợp và audit |
| Schema không hỗ trợ | Không render/validate an toàn | Trả lỗi phù hợp, đề nghị schema đơn giản hơn |
| Người dùng chọn `decline` | Không đồng ý cung cấp dữ liệu | Dừng nhánh phụ thuộc dữ liệu; không đoán |
| Người dùng chọn `cancel` | Thao tác không tiếp tục | Dọn request context và tài nguyên chờ |
| `accept` nhưng thiếu required field | Input không hợp lệ | Reject và yêu cầu sửa nếu workflow cho phép |
| `accept` với giá trị ngoài `enum` | Sai hợp đồng | Từ chối ở host và server, không tự ép về một giá trị |
| Kết quả đến sau deadline | Không còn tương ứng request hoạt động | Bỏ phản hồi, không thực thi giao dịch |
| User mất quyền khi form đang mở | Trạng thái quyền đã đổi | Reauthorize, dừng hoặc yêu cầu làm lại |
| MCP HTTP stream bị ngắt | Không rõ tương tác đã hoàn tất chưa | Không tự gửi `accept` hoặc tạo transaction; đối soát trạng thái |
| STDIO process chết | Không còn kênh MCP hiện tại | Báo gián đoạn, giải phóng UI, khởi tạo lại theo policy |
| LLM tự đề xuất dữ liệu thay người dùng | Không có user acceptance | Không coi là kết quả Elicitation hợp lệ |
| Server đề nghị lặp form liên tục | Có nguy cơ UX spam | Rate limit, giới hạn số lần hỏi và chặn server |

### 10.2. Khi nào trả lỗi tool, khi nào trả kết quả nghiệp vụ?

Nếu người dùng `decline`, server có thể trả một kết quả nghiệp vụ rõ:

```json
{
  "outcome": "DECLINED",
  "orderId": "A123",
  "message": "Người dùng không cung cấp khung giờ; chưa đổi lịch"
}
```

Đây là **payload nghiệp vụ minh họa**, không phải object chuẩn của MCP. Tùy thiết kế, server có thể biểu diễn nó trong `result.content` của `tools/call`. Không tự khẳng định `decline` phải trở thành `isError=true`; từ chối của người dùng là một nhánh UX hợp lệ, không nhất thiết là lỗi hạ tầng.

Lỗi parse/schema của request `elicitation/create` hoặc lỗi giao thức nên được phân loại riêng khỏi kết quả `DECLINED`/`CANCELLED`. HTTP 200 cũng không bảo đảm thay đổi nghiệp vụ đã được áp dụng.

### 10.3. Timeout và retry cho tool ghi

Khi một yêu cầu đổi lịch bị gián đoạn, client có thể không biết server đã tạo draft hay đã ghi giao dịch chưa. Do đó:

- Không retry mù quáng tool có tác dụng phụ.
- Dùng `requestKey`/idempotency token cho thao tác ghi nếu API nghiệp vụ hỗ trợ.
- Tra cứu trạng thái đơn, phiên bản hoặc operation ID trước khi gửi lại.
- Elicitation chỉ để **bổ sung input**, không thể thay thế cơ chế transaction/idempotency.
- Nếu người dùng đã hủy, không biến retry mạng thành yêu cầu xác nhận mới không được mong đợi.

## 11. Kiểm thử Elicitation độc lập với LLM

### 11.1. Kiểm thử ở tầng giao thức

Bạn có thể dùng một MCP Client/Inspector có hỗ trợ Elicitation hoặc một test client chủ động gửi response mô phỏng để xác nhận:

1. Client công bố capability tương ứng trong `initialize`.
2. MCP Server nhận một `tools/call` thực sự thiếu dữ liệu cần hỏi.
3. Server gửi `elicitation/create` có `requestedSchema` hợp lệ **trong request context**.
4. Client nhận được request, ghi đúng `id` và hiển thị/gửi response.
5. `accept` với `deliveryWindow=PM` dẫn tới bản nháp `DRAFT_READY`.
6. `decline` và `cancel` không tạo bản nháp áp dụng thay đổi.
7. Request thiếu capability không kích hoạt một Elicitation bắt buộc.
8. Sai schema, timeout hoặc transport bị ngắt không tạo thao tác ngoài ý muốn.

Không cần LLM thật để kiểm thử cơ chế Elicitation. Test giao thức độc lập giúp phân biệt lỗi SDK/transport với lỗi cách diễn đạt của ChatClient.

### 11.2. Kiểm thử Spring service

Có thể thử logic chuẩn bị bản nháp bằng JUnit trước khi nối SDK Elicitation:

```java
package dev.example.delivery;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class DeliveryDraftServiceTest {

    private final DeliveryDraftService service = new DeliveryDraftService();

    @Test
    void validWindowCreatesDraftWithoutCommitting() {
        DeliveryDraft draft =
                service.prepare("A123", "PM", "Gọi trước khi giao");

        assertEquals("DRAFT_READY", draft.outcome());
        assertEquals("A123", draft.orderId());
        assertEquals("PM", draft.deliveryWindow());
    }

    @Test
    void invalidWindowIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> service.prepare("A123", "LATE_NIGHT", ""));
    }

    @Test
    void unknownOrderIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> service.prepare("A999", "AM", ""));
    }

    @Test
    void oversizedNoteIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> service.prepare("A123", "AM", "x".repeat(201)));
    }
}
```

Cần JUnit/Spring Boot Test dependency phù hợp nếu muốn chạy test. Các đoạn code thuộc **bài thực hành**, không hàm ý đã được build/test trong quá trình soạn nội dung. Test thật phải bổ sung các trường hợp actor/tenant, trạng thái stale và không ghi database trước bước xác nhận.

### 11.3. Ma trận test end-to-end

| Test case | Điều kiện | Kỳ vọng |
|---|---|---|
| Form chấp nhận | `accept` với `PM` | Trả bản nháp, chưa thay lịch |
| Từ chối | `decline` | Không có thay đổi, host hiển thị trạng thái rõ |
| Hủy | `cancel` | Request gốc kết thúc hoặc dừng có kiểm soát |
| Thiếu capability | Client không hỗ trợ | Không gửi form bất ngờ, có fallback |
| Schema sai | `deliveryWindow` không thuộc enum | Reject, không tự sửa `PM` |
| Form thiếu required | Không có `deliveryWindow` | Dừng/đề nghị sửa theo policy |
| Không đúng phiên | Response của phiên A gửi sang B | Không nhận dữ liệu sai context |
| Hết deadline | Form trả lời quá muộn | Không dùng kết quả để thực thi |
| Quyền bị thu hồi | User không còn quyền đơn A123 | Dừng sau reauthorize |
| Yêu cầu bí mật | Server xin password/OTP | Host từ chối và cảnh báo |
| Nhầm tool | LLM gọi tool ghi mà không có phê duyệt | Application policy chặn |
| Không có UI | Batch job/CI | Trả `INTERACTION_UNAVAILABLE` thay vì tự điền |
| Lỗi kết nối | HTTP stream ngắt/STDIO chết | Không giả `accept`, không thực thi lặp |
| Nhiều người dùng | Hai form của A123/A124 đồng thời | Correlation giữ đúng actor/order |
| Server spam form | Nhiều request lặp | Rate limit và chặn theo policy |

## 12. Bài tập thực hành: thu thập khung giờ giao có kiểm soát

### 12.1. Mục tiêu

Xây dựng một bài thực hành với **Spring AI MCP Server** và **MCP Client/Host**:

- MCP Server cung cấp tool `propose_delivery_change` hoặc một handler tương đương có thể yêu cầu Elicitation khi thiếu `deliveryWindow`.
- MCP Client có handler hỗ trợ form Elicitation trong phiên bản SDK đã chọn.
- Người dùng có thể chọn `AM`/`PM`, gửi ghi chú, từ chối hoặc hủy.
- Kết quả chỉ là **bản nháp**, không thay đổi lịch giao thật nếu chưa có bước phê duyệt nghiệp vụ riêng.
- Nếu host tích hợp `ChatClient`, mô hình chỉ được diễn đạt dựa trên kết quả thực của tool; không được giả danh người dùng để accept form.

### 12.2. Các bước thực hiện

1. Chọn một bộ Java, Spring Boot, Spring AI/MCP Java SDK tương thích và **xác minh SDK có hỗ trợ Elicitation** ở phía server lẫn client.
2. Đọc capability đã thương lượng trong `initialize`; xác định cách đăng ký handler Elicitation và các trường request/response được hỗ trợ.
3. Tạo `DeliveryDraftService` theo ví dụ, có validation cho mã đơn, `AM`/`PM` và ghi chú.
4. Đăng ký tool/handler nhận `orderId`; khi thiếu `deliveryWindow` và client hỗ trợ, gọi `elicitation/create` **trong request context**.
5. Tạo UI form có tên server đáng tin, lý do hỏi và ba lựa chọn Accept/Decline/Cancel.
6. Thử `accept` với `PM`; kiểm tra server nhận đúng JSON-RPC ID và payload.
7. Thử `decline` và `cancel`; xác nhận không gọi backend thay đổi lịch.
8. Tắt capability ở client; kiểm tra server trả `INPUT_REQUIRED` hoặc workflow hỏi trước thay vì giả form có tồn tại.
9. Mô phỏng thiếu field, enum sai, ghi chú dài, form quá hạn và hai người dùng đồng thời.
10. Thử server yêu cầu mật khẩu hoặc dữ liệu không liên quan; xác minh host chặn và ghi audit không chứa bí mật.
11. Gắn `ChatClient` vào workflow, kiểm tra mô hình không tự chấp nhận form hoặc báo “đổi lịch thành công” khi chỉ mới có bản nháp.
12. Nếu dự án có thao tác áp dụng lịch thật, thiết kế riêng bước xác nhận, authorization, idempotency và đối soát giao dịch.

### 12.3. Tiêu chí đạt

| Tiêu chí | Bằng chứng cần có |
|---|---|
| Elicitation là tính năng tùy chọn | Server không phụ thuộc vào UI ở client không hỗ trợ |
| Request nằm trong context hợp lệ | `elicitation/create` được ghép đúng với `tools/call` gốc |
| Schema đủ chặt | Input có type/enum/required/length và được validate hai đầu |
| Quyền chủ động của người dùng | Phân biệt `accept`, `decline` và `cancel` |
| Không mạo danh acceptance | Host/LLM không tự tạo dữ liệu chấp nhận nếu người dùng chưa nhập |
| Dữ liệu thu thập tối thiểu | Không hỏi password/OTP/secret hoặc trường ngoài mục đích |
| Không thay đổi ngoài ý muốn | Elicitation chỉ tạo bản nháp, bước commit phải được phê duyệt riêng |
| Kiểm soát lifecycle | Timeout, hủy, stale response và concurrency không gây xử lý sai |
| Vận hành an toàn | Log tối thiểu, không lộ nội dung nhạy cảm, không retry tool ghi mù quáng |
| Có thể thay transport | Giao thức/SDK được kiểm thử trên STDIO hoặc HTTP phù hợp |

## 13. Các nhầm lẫn phổ biến

- **“MCP Elicitation là LLM tự hỏi người dùng.”** Sai: Elicitation là request có cấu trúc từ MCP Server tới MCP Client/host; LLM có thể tham gia workflow nhưng không thay thế consent của người dùng.
- **“Có MCP Client starter là chắc chắn có form Elicitation.”** Sai: cần kiểm tra capability và handler/UI theo đúng phiên bản SDK.
- **“Server có thể bất ngờ bật pop-up mọi lúc.”** Sai: Elicitation phải gắn với request context hợp lệ, không phải kênh quảng cáo hoặc hỏi thông tin tùy ý.
- **“`accept` nghĩa là đồng ý thực hiện mọi giao dịch.”** Sai: nó xác nhận việc gửi dữ liệu được hỏi, không tự thay bước phê duyệt có tác dụng phụ.
- **“Dữ liệu qua UI đã được validate nên server không cần kiểm tra lại.”** Sai: server phải kiểm tra schema, quyền và trạng thái nghiệp vụ.
- **“Không phản hồi form tức là đồng ý giá trị mặc định.”** Sai: timeout/hủy/decline không phải accept.
- **“Schema Elicitation hỗ trợ mọi JSON Schema.”** Sai: form thường giới hạn vào một subset; phải kiểm tra hỗ trợ cụ thể.
- **“Có thể dùng form để xin mật khẩu vì server đã kết nối TLS.”** Sai: transport an toàn không tự biến yêu cầu bí mật thành hợp lệ.
- **“Elicitation giống `completion/complete`.”** Sai: completion gợi ý giá trị; Elicitation yêu cầu dữ liệu do người dùng chủ động cung cấp.
- **“Dùng `@Tool` tự động tạo Elicitation khi thiếu tham số.”** Sai: cần handler server→client theo API hỗ trợ, hoặc host hỏi trước rồi gọi tool thường.
- **“STDIO và HTTP có request context giống hệt ở mọi SDK.”** Không nên giả định: phải kiểm thử vòng đời/transport thực tế.
- **“Mất mạng giữa chừng nghĩa là chưa có thao tác nào chạy.”** Sai: phải kiểm tra trạng thái nghiệp vụ và idempotency trước retry.

## 14. Tổng kết

**Elicitation** giúp MCP Server hỏi người dùng bổ sung dữ liệu **trong ngữ cảnh một lời gọi đang thực hiện**, với schema và kết quả `accept`, `decline`, `cancel` rõ ràng. Giá trị của cơ chế này nằm ở việc thu được thông tin **đúng mục đích, có giới hạn và do người dùng chủ động cung cấp**, thay vì để LLM suy đoán hoặc backend phản hồi một lỗi thiếu tham số mơ hồ.

Khi triển khai với **Spring AI MCP Server, MCP Client và ChatClient**, cần kiểm tra capability của phiên bản đang dùng; chỉ phát sinh request ngược trong request context hợp lệ; giữ quan hệ chính xác giữa form, người dùng và tool call; validate lại dữ liệu; bảo vệ quyền riêng tư; và tách Elicitation khỏi phê duyệt giao dịch có tác dụng phụ. Các ứng dụng tuân thủ những ranh giới này sẽ có tương tác tự nhiên hơn mà không đánh đổi quyền kiểm soát hoặc tính an toàn của backend.
