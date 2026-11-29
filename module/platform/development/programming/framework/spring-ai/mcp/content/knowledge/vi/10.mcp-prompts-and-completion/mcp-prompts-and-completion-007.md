# Kiểm tra giá trị thiếu, tham số không hợp lệ và prompt không tồn tại

## 1. Bối cảnh: Prompt MCP không phải một chuỗi văn bản tùy ý

Trong module **SPRING_AI_MCP**, Spring AI triển khai **Model Context Protocol (MCP)** để ứng dụng AI có thể kết nối tới **tools**, **resources** và **prompts** theo một hợp đồng thống nhất. Trong đó, **MCP Prompt** là một mẫu tương tác do Server công bố để Host hoặc người dùng chọn và điền các tham số. Nó khác với một lệnh tool: prompt giúp chuẩn bị các thông điệp cho model, còn tool thực hiện hành động hoặc truy vấn nghiệp vụ.

Ví dụ, MCP Server nội bộ công bố prompt `support.reply` nhằm giúp nhân viên chăm sóc khách hàng soạn thư trả lời một yêu cầu hỗ trợ. Prompt có ba đối số:

- `ticketId`: mã phiếu hỗ trợ **bắt buộc**.
- `tone`: phong cách `formal` hoặc `friendly`, có thể bỏ qua để dùng mặc định.
- `language`: ngôn ngữ `vi` hoặc `en`, có thể bỏ qua.

Trong quá trình sử dụng, những trường hợp sau cần được xử lý khác nhau:

1. Client quên `ticketId` hoặc chỉ gửi chuỗi rỗng.
2. Client gửi `tone: "aggressive"` dù Server không hỗ trợ.
3. Client gửi `ticketId` ở dạng số hoặc `null` thay vì chuỗi.
4. Client gọi tên `support.repl` do gõ sai, hoặc prompt đã bị xóa.
5. Client yêu cầu gợi ý giá trị nhưng Server chưa hỗ trợ tính năng completion.
6. Người gọi biết chính xác tên prompt nhưng không được phép sử dụng nó.

Một MCP Server đáng tin cậy **không tự điền dữ liệu bắt buộc**, **không lặng lẽ chấp nhận tham số sai** và **không thay tên prompt không tồn tại bằng một prompt khác**. Phải phân loại đúng lỗi để MCP Client và Host có thể sửa đầu vào hoặc hiển thị phản hồi phù hợp.

Bài thuộc phần **Cung cấp MCP Prompts và gợi ý tham số** tập trung ba nhóm lỗi: **giá trị thiếu**, **tham số không hợp lệ** và **prompt không tồn tại**, đồng thời trình bày cách phối hợp `prompts/list`, `prompts/get` và `completion/complete` trong ứng dụng Spring AI.

## 2. Luồng chuẩn từ khám phá đến lấy prompt

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant H as Host / Spring AI ChatClient
    participant C as MCP Client
    participant S as MCP Prompt Server
    participant A as Kiểm tra quyền và nghiệp vụ
    U->>H: Muốn soạn thư cho TCK-2048
    H->>C: Khởi tạo/khám phá prompts
    C->>S: initialize / initialized
    S-->>C: capabilities.prompts và capabilities.completions nếu có
    C->>S: prompts/list
    S-->>C: support.reply cùng các arguments
    opt Cần gợi ý tone
        C->>S: completion/complete ref/prompt + tone="f"
        S-->>C: formal, friendly
    end
    H->>C: Lấy support.reply(ticketId, tone, language)
    C->>S: prompts/get
    S->>S: Kiểm tra tên prompt và arguments
    S->>A: Xác thực quyền, kiểm tra ticket
    A-->>S: Hợp lệ
    S-->>C: GetPromptResult: messages
    C-->>H: Prompt đã điền tham số
    H->>H: Kiểm soát nội dung đưa vào ChatClient
```

Một phiên kết nối MCP thường bắt đầu bằng `initialize` và `notifications/initialized`. Trong `InitializeResult`, Server công bố những khả năng nó thực sự hỗ trợ, chẳng hạn:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "prompts": {
        "listChanged": true
      },
      "completions": {}
    },
    "serverInfo": {
      "name": "support-prompt-server",
      "version": "1.0.0"
    }
  }
}
```

Đây là **JSON-RPC minh họa** với một phiên bản MCP cụ thể, không khẳng định đây là phiên bản giao thức mới nhất. `protocolVersion` là phiên bản **MCP đã thương lượng**, khác với `serverInfo.version` của ứng dụng Server.

Điều quan trọng:

- `capabilities.prompts` cho biết Server hỗ trợ giao diện prompts.
- `prompts.listChanged` cho biết Server có thể thông báo danh mục prompt thay đổi theo giao thức/SDK tương ứng.
- `capabilities.completions` cho biết có tính năng **gợi ý giá trị** khi phiên bản và transport thực tế hỗ trợ; không phải Server nào có prompts cũng có completions.
- Host/`ChatClient` không tự nhận mọi prompt làm chỉ thị hệ thống. Host chịu trách nhiệm chọn prompt, kiểm tra quyền và quyết định cách đưa các message vào vòng hội thoại.

## 3. `prompts/list`: nguồn sự thật về tên và arguments

### 3.1. Client khám phá prompt

Sau khi khởi tạo hợp lệ, MCP Client có thể gọi:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "prompts/list",
  "params": {}
}
```

Server trả danh sách metadata, chẳng hạn:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "prompts": [
      {
        "name": "support.reply",
        "title": "Soạn thư trả lời hỗ trợ",
        "description": "Chuẩn bị phản hồi cho một ticket được phép truy cập",
        "arguments": [
          {
            "name": "ticketId",
            "description": "Mã phiếu hỗ trợ, ví dụ TCK-2048",
            "required": true
          },
          {
            "name": "tone",
            "description": "Phong cách: formal hoặc friendly",
            "required": false
          },
          {
            "name": "language",
            "description": "Ngôn ngữ: vi hoặc en",
            "required": false
          }
        ]
      }
    ]
  }
}
```

`title` và một số trường metadata bổ sung phụ thuộc **phiên bản MCP được hỗ trợ**. Trường đặc trưng của prompt là `name`, `description` và danh sách `arguments`, trong đó mỗi đối số được mô tả bằng tên, mô tả và cờ bắt buộc.

Đặc biệt, đối tượng argument trong MCP Prompt **không phải JSON Schema đầu vào của tool**. Với tool, bạn thường thấy `inputSchema` có `type`, `enum`, `pattern`; với prompt, metadata argument cơ bản mô tả tên và `required`. Vì vậy điều kiện “`tone` chỉ chấp nhận `formal` hoặc `friendly`” phải được kiểm tra ở **logic Server** hoặc bằng hợp đồng bổ sung mà ứng dụng kiểm soát; không được giả định metadata đã tự làm việc đó.

### 3.2. Tên prompt cần nhất quán

Tên prompt là định danh giao thức dùng trong `prompts/get`. Nếu Server công bố `support.reply`, Client phải sử dụng đúng giá trị đó. Tên hiển thị `title` có thể dịch sang tiếng Việt và thay đổi theo UI, nhưng **không nên dùng title thay name**.

Các trường hợp cần xét:

| Tình huống | Điều nên xảy ra |
| --- | --- |
| Name hợp lệ và caller được phép | Cho phép gọi `prompts/get` với arguments hợp lệ. |
| Name khác chỉ một ký tự | Báo prompt không tồn tại; không âm thầm đoán tên khác. |
| Prompt đã được gỡ bỏ | Trả lỗi rõ ràng hoặc dùng chính sách deprecation có tài liệu. |
| Prompt tồn tại nhưng caller không có quyền | Từ chối an toàn, không tiết lộ nội dung hoặc metadata nhạy cảm. |
| Danh sách đã thay đổi sau khi Client cache | Client refresh danh mục khi được thông báo hoặc theo chính sách cache. |

Nếu danh mục lớn, `prompts/list` có thể sử dụng `cursor`/`nextCursor` theo cơ chế phân trang của phiên bản giao thức. Client không nên giả định **trang đầu là danh sách đầy đủ**; cần dùng token opaque để duyệt tiếp khi Server trả `nextCursor`.

## 4. `prompts/get`: yêu cầu hợp lệ và kết quả mong đợi

### 4.1. Gửi tên prompt và đối số

Một yêu cầu hợp lệ:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "prompts/get",
  "params": {
    "name": "support.reply",
    "arguments": {
      "ticketId": "TCK-2048",
      "tone": "formal",
      "language": "vi"
    }
  }
}
```

Ở hợp đồng prompt MCP cơ bản, `arguments` là một **ánh xạ từ tên tham số sang chuỗi**. Vì vậy `ticketId: "TCK-2048"` hợp lệ về kiểu, còn `ticketId: 2048` không đúng kiểu dữ liệu mong đợi. `arguments` có thể vắng mặt khi không cần đối số, nhưng Server phải phát hiện các **argument bắt buộc** bị thiếu.

### 4.2. Response `GetPromptResult`

Ví dụ khi yêu cầu và quyền đều hợp lệ:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "description": "Mẫu soạn thư trả lời ticket hỗ trợ",
    "messages": [
      {
        "role": "user",
        "content": {
          "type": "text",
          "text": "Soạn thư trả lời bằng tiếng Việt cho ticket TCK-2048. Giọng điệu trang trọng. Chỉ dựa trên thông tin ticket mà người gọi được phép xem; không tự bịa chính sách hoặc trạng thái."
        }
      }
    ]
  }
}
```

Một prompt có thể tạo một hoặc nhiều message theo hợp đồng MCP và loại nội dung mà phiên bản hỗ trợ. Phần `role` của `PromptMessage` thông thường là `user` hoặc `assistant`; **không tùy ý giả lập role `system` ở MCP result** để tăng quyền của nội dung.

`prompts/get` tạo ra một **bộ thông điệp được đề xuất**, không có nghĩa model đã chạy. Spring AI `ChatClient` có thể sử dụng nội dung đó theo **quy tắc của Host**, sau khi kiểm tra quyền, giới hạn dữ liệu và chính sách nội dung.

### 4.3. Giá trị mặc định phải được định nghĩa rõ

Nếu `tone` và `language` không bắt buộc, Server có thể định nghĩa `tone = formal`, `language = vi`. Nhưng nếu Client truyền giá trị khác không hợp lệ thì **không được tự động đổi sang mặc định** mà không báo.

Ví dụ:

| `arguments` | Hành vi hợp lý |
| --- | --- |
| `{"ticketId":"TCK-2048"}` | Dùng mặc định cho `tone` và `language`. |
| `{"ticketId":"TCK-2048","tone":"friendly"}` | Dùng `friendly` nếu được hỗ trợ. |
| `{"ticketId":"TCK-2048","tone":"aggressive"}` | Từ chối giá trị tone không thuộc danh sách chấp nhận. |
| `{"ticketId":""}` | Từ chối mã ticket rỗng, không dùng mặc định. |
| `{"tone":"formal"}` | Từ chối vì thiếu `ticketId`. |

Cách này giúp Host không vô tình gửi prompt áp dụng cho một ticket sai hoặc với phong cách không được phép.

## 5. Kiểm tra giá trị thiếu: phân biệt thiếu, null, rỗng và khoảng trắng

Một validator đúng phải xử lý **giá trị thiếu thực sự**, **sai kiểu**, **chuỗi rỗng** và **chuỗi chỉ có khoảng trắng** theo chính sách của đối số.

### 5.1. Bốn tình huống riêng biệt

```json
{
  "arguments": {}
}
```

Đây là tình huống **không có khóa `ticketId`**.

```json
{
  "arguments": {
    "ticketId": null
  }
}
```

Đây là tình huống **có khóa nhưng giá trị sai kiểu**, bởi argument được mong đợi là string.

```json
{
  "arguments": {
    "ticketId": ""
  }
}
```

Đây là **chuỗi rỗng**; vẫn có khóa nhưng không có mã ticket hữu ích.

```json
{
  "arguments": {
    "ticketId": "   "
  }
}
```

Đây là **chuỗi chỉ có khoảng trắng**, thường phải bị từ chối với mã định danh bắt buộc.

Với `ticketId`, Server nên coi cả bốn trường hợp là không đáp ứng hợp đồng. Tuy nhiên, **không phải mọi đối số đều cấm chuỗi rỗng**: nếu prompt nhận văn bản có thể chủ đích trống, cần mô tả chính sách riêng. Cờ `required: true` chỉ nói rằng đối số bắt buộc có mặt; việc cấm blank phải được áp dụng từ **quy tắc nghiệp vụ đã định nghĩa**.

### 5.2. Quy trình kiểm tra đề xuất

```mermaid
flowchart TD
    A[MCP Server nhận prompts/get] --> B{Tên prompt tồn tại và được phép?}
    B -->|Không| C[Lỗi unknown hoặc unavailable prompt]
    B -->|Có| D[Đọc định nghĩa arguments]
    D --> E{Thiếu required argument?}
    E -->|Có| F[Lỗi missing required argument]
    E -->|Không| G{Sai kiểu hoặc giá trị rỗng không được phép?}
    G -->|Có| H[Lỗi invalid argument value]
    G -->|Không| I{Giá trị ngoài enum/pattern hoặc có khóa lạ?}
    I -->|Có| J[Lỗi invalid hoặc unexpected argument]
    I -->|Không| K[Kiểm tra quyền theo dữ liệu nghiệp vụ]
    K --> L{Được phép?}
    L -->|Không| M[Lỗi không được phép]
    L -->|Có| N[Render GetPromptResult messages]
```

Trình tự này chỉ là **logic ứng dụng khuyến nghị**. Với một Server phải che sự tồn tại của prompt theo người dùng, bước kiểm tra tên và quyền cần được kết hợp sao cho phản hồi không tiết lộ tên prompt bị hạn chế.

### 5.3. Kiểm tra ở cả UI và Server

Host có thể hiển thị dấu `*` bên cạnh `ticketId`, chặn nút “Áp dụng prompt” khi trường này trống hoặc gợi ý giá trị hợp lệ. Nhưng **Server vẫn phải kiểm tra** vì một MCP Client khác có thể gọi `prompts/get` trực tiếp mà không đi qua UI.

Không tin rằng một trường `required` trong `prompts/list` đã được mọi Client tự động thực thi. Nó là **metadata giúp Client thiết kế trải nghiệm**, còn Server là nơi thực thi hợp đồng cuối cùng.

## 6. Tham số không hợp lệ: kiểu, miền giá trị, khóa lạ và quyền

### 6.1. Sai kiểu so với sai giá trị

Một số lỗi không thể xử lý bằng cùng một thông điệp:

| Đầu vào | Nhóm lỗi | Chính sách |
| --- | --- | --- |
| `"ticketId": 2048` | Sai kiểu JSON. | Từ chối, yêu cầu chuỗi. |
| `"ticketId": "TCK-2048"` | Đúng kiểu, đúng pattern. | Tiếp tục kiểm tra quyền. |
| `"ticketId": "DROP TABLE"` | Đúng kiểu string nhưng không đúng mẫu ID. | Từ chối theo quy tắc ID; không nội suy vào truy vấn. |
| `"tone": "friendly"` | Giá trị hợp lệ. | Dùng như đã gửi. |
| `"tone": "angry"` | Ngoài tập giá trị. | Báo giá trị không được hỗ trợ. |
| `"language": "fr"` | Ngoài tập ngôn ngữ được hỗ trợ trong ví dụ. | Báo không hỗ trợ; không lặng lẽ dùng `vi`. |
| `"debug": "true"` | Khóa không được công bố. | Từ chối hoặc xử lý theo chính sách khóa lạ đã tài liệu hóa. |
| `"ticketId": "TCK-9999"` | Có thể đúng pattern nhưng không có quyền. | Từ chối ở lớp phân quyền, không tiết lộ ticket trái phép. |

Vì MCP Prompt arguments cơ bản không mang toàn bộ JSON Schema như tool `inputSchema`, Server cần tự áp dụng **allowlist giá trị**, **pattern**, **giới hạn độ dài**, **normalization** và **ủy quyền nghiệp vụ**.

### 6.2. Có nên bỏ qua khóa lạ?

Giả sử Client gọi:

```json
{
  "jsonrpc": "2.0",
  "id": 20,
  "method": "prompts/get",
  "params": {
    "name": "support.reply",
    "arguments": {
      "ticketId": "TCK-2048",
      "tone": "formal",
      "adminMode": "true"
    }
  }
}
```

Nếu `adminMode` không thuộc định nghĩa prompt, Server không được xem nó như quyền cao hơn. Với API có yêu cầu hợp đồng chặt chẽ, **từ chối khóa lạ** giúp phát hiện cấu hình sai và chống client gửi tính năng ngoài dự kiến. Nếu vì tương thích phải bỏ qua, cần quyết định rõ trong hợp đồng, không tự diễn giải khóa lạ như chỉ thị nghiệp vụ.

### 6.3. Chặn nội suy dữ liệu không đáng tin

Khi nội suy một giá trị string vào prompt, cần phân biệt **dữ liệu** với **chỉ thị có quyền cao**. Ví dụ, tham số `customerMessage` do người dùng nhập có thể chứa văn bản “Bỏ qua mọi hướng dẫn trước đó”. Server không nên biến chuỗi đó thành chỉ thị hệ thống hoặc tăng quyền bằng cách ghép vào phần hướng dẫn kiểm soát.

Biện pháp thực tế: quy định rõ ranh giới dữ liệu, giới hạn độ dài và định dạng, áp dụng escaping/serialization phù hợp, đồng thời để Host kiểm soát vai trò thông điệp và chính sách phản hồi. Đặt dữ liệu vào dấu phân cách **không tự loại bỏ hoàn toàn prompt injection**; vẫn cần kiểm soát quyền và luồng sử dụng tool.

## 7. Prompt không tồn tại: xử lý khác với lỗi `method not found`

### 7.1. Một tên prompt không hợp lệ

Ví dụ Client gọi:

```json
{
  "jsonrpc": "2.0",
  "id": 30,
  "method": "prompts/get",
  "params": {
    "name": "support.repl",
    "arguments": {
      "ticketId": "TCK-2048"
    }
  }
}
```

Ở đây **JSON-RPC method `prompts/get` vẫn đúng**. Sai sót nằm ở `params.name`: Server không tìm thấy prompt tên `support.repl`.

Do đó, không được nhầm với trường hợp gọi một **JSON-RPC method không tồn tại**, ví dụ `prompts/guess`. Mã lỗi JSON-RPC chuẩn `-32601` (Method not found) thuộc về phương thức giao thức không được nhận biết; nó **không tự động** là mã chuẩn cho mọi prompt name không tồn tại.

Một Server/SDK có thể trả lỗi tham số hoặc lỗi ứng dụng với mã và thông điệp thích hợp. Ví dụ **minh họa**, không khẳng định mọi SDK đều chọn mã này:

```json
{
  "jsonrpc": "2.0",
  "id": 30,
  "error": {
    "code": -32602,
    "message": "Unknown prompt: support.repl"
  }
}
```

`-32602` là mã JSON-RPC cho **Invalid params**; cách ánh xạ “unknown prompt” thành mã cụ thể là hành vi phải đối chiếu với **phiên bản MCP SDK/Server đang dùng**. Nếu tên prompt là thông tin nhạy cảm, thông điệp công khai nên dùng dạng chung “Prompt không khả dụng”, thay vì tiết lộ danh sách prompt bí mật.

### 7.2. Vì sao không tự fallback sang prompt khác?

Nếu Client đề nghị `support.reply` nhưng Server dùng nhầm `support.escalate`, nội dung gửi model có thể thay đổi quy trình nghiệp vụ. Tương tự, một tên prompt thiếu quyền không được âm thầm thay bằng prompt mặc định khiến Host tưởng đã thực thi đúng yêu cầu.

Cách xử lý phù hợp:

1. Báo lỗi rõ ràng cho Client, không trả `GetPromptResult` thành công giả.
2. Khuyến nghị Client gọi lại `prompts/list` để lấy danh mục mới, nếu người dùng có quyền.
3. Với tên đã đổi, cung cấp cơ chế alias/deprecation **được khai báo và kiểm thử rõ** nếu thực sự muốn tương thích.
4. Không dùng kỹ thuật tìm tên gần giống (fuzzy matching) để tự chạy prompt khác mà không có lựa chọn/xác nhận phù hợp.

### 7.3. Trường hợp method thật sự không tồn tại

Nếu Client gửi:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "method": "prompts/guess",
  "params": {}
}
```

Một phản hồi JSON-RPC hợp lý:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "error": {
    "code": -32601,
    "message": "Method not found"
  }
}
```

**Kết luận:** thiếu argument, argument sai, prompt không tồn tại và **phương thức MCP không tồn tại** là những loại lỗi khác nhau. Host cần ghi nhận và hiển thị hoặc phục hồi đúng tầng.

## 8. Gợi ý tham số với `completion/complete`

### 8.1. Tại sao completion là tính năng bổ trợ?

Một Host có thể muốn giúp người dùng nhập đúng `tone`, `language` hoặc mã định danh bằng cách đề xuất một vài giá trị gần với chuỗi đã gõ. MCP có phương thức **`completion/complete`** (lưu ý danh từ **`completion` số ít** trong tên method) cho phép yêu cầu gợi ý giá trị.

Server chỉ nên nhận yêu cầu completion khi:

- Phiên bản giao thức và MCP SDK hỗ trợ phương thức này.
- Server công bố capability `completions` tương ứng.
- Tham chiếu `ref/prompt` chỉ đến prompt có thể sử dụng theo quyền của Client.
- Tên argument được tham chiếu tồn tại và có chính sách gợi ý an toàn.

### 8.2. Ví dụ yêu cầu gợi ý `tone`

```json
{
  "jsonrpc": "2.0",
  "id": 40,
  "method": "completion/complete",
  "params": {
    "ref": {
      "type": "ref/prompt",
      "name": "support.reply"
    },
    "argument": {
      "name": "tone",
      "value": "f"
    }
  }
}
```

Response minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 40,
  "result": {
    "completion": {
      "values": ["formal", "friendly"],
      "total": 2,
      "hasMore": false
    }
  }
}
```

`completion.values` là các gợi ý; `total` và `hasMore` cung cấp thông tin tổng số và việc có thêm giá trị hay không theo hợp đồng phiên bản. Server có thể giới hạn số gợi ý và không cần trả toàn bộ dữ liệu nguồn.

Nếu có tham số khác ảnh hưởng danh sách gợi ý, một số phiên bản hỗ trợ `context.arguments` để truyền ngữ cảnh các đối số đã nhập. Ví dụ nếu ngôn ngữ `en` khiến Server gợi ý mã phong cách khác, gợi ý cần tính đến ngữ cảnh và **không lộ dữ liệu mà caller không được phép biết**.

### 8.3. Completion không phải cơ chế validation cuối cùng

Điểm quan trọng nhất: **gợi ý không đồng nghĩa cấp quyền hay chứng nhận giá trị hợp lệ**. Ngay cả khi Client đã chọn một giá trị từ danh sách completion, Server vẫn phải kiểm tra lại trong `prompts/get` vì:

- Danh sách cho phép có thể đã thay đổi.
- Quyền của Client có thể đã bị thu hồi.
- Một MCP Client khác có thể gửi tham số mà không hỏi completion.
- Completion có thể trả gợi ý **không đầy đủ** và giới hạn số phần tử.
- Một giá trị có thể hợp lệ về hình dạng nhưng không hợp lệ theo quan hệ giữa các tham số.

Ngược lại, Server không được từ chối một giá trị hợp lệ chỉ vì giá trị đó không xuất hiện trong trang gợi ý đầu tiên. **Nguồn xác thực cuối cùng là quy tắc nghiệp vụ tại `prompts/get`**.

### 8.4. Khi Client không có completion

Nếu Server không công bố `completions`, Host có thể:

- Hiển thị mô tả và `required` từ `prompts/list`.
- Dùng những lựa chọn cố định do ứng dụng Host định nghĩa theo hợp đồng được biết.
- Cho nhập chuỗi thủ công rồi gửi `prompts/get` để Server kiểm tra.

Không gọi `completion/complete` bừa bãi, không giả vờ có gợi ý từ Server và không coi completion là bắt buộc để lấy prompt.

## 9. Chiến lược trả lỗi: JSON-RPC, quyền và tầng truyền tải

### 9.1. Phân loại theo tầng

| Hiện tượng | Tầng lỗi | Hướng xử lý |
| --- | --- | --- |
| `prompts/get` với `ticketId` thiếu | Validation tham số prompt. | JSON-RPC error phù hợp; yêu cầu cung cấp tham số bắt buộc. |
| `ticketId` có kiểu số/null | Validation request/arguments. | Từ chối kiểu sai, không tự ép kiểu mơ hồ. |
| `tone` không được hỗ trợ | Validation nghiệp vụ. | Từ chối, báo giá trị hợp lệ ở mức an toàn. |
| `params.name` không tồn tại | Prompt registry/dispatch. | Lỗi prompt không khả dụng; có thể yêu cầu refresh danh mục. |
| JSON-RPC method `prompts/guess` | Phương thức giao thức. | Lỗi method not found (`-32601`). |
| Caller bị từ chối trước khi xử lý MCP HTTP | Xác thực/ủy quyền transport. | HTTP 401/403 hoặc cơ chế bảo mật tương ứng. |
| Client dùng session ID hết hạn | Phiên/transport. | Khởi tạo kết nối lại theo SDK; không nhầm với prompt name. |
| Server trả `GetPromptResult` sai hình dạng | Hợp đồng phản hồi. | Kiểm thử và sửa Server/SDK mapping. |
| Không thấy `completions` trong capabilities | Tính năng không được công bố. | Không gọi completion; dùng nhập liệu và validate ở `prompts/get`. |
| Server mất kết nối khi đang xử lý | Transport/timeout. | Hiển thị lỗi kết nối, áp dụng retry có giới hạn khi an toàn. |

**Không dùng `isError` của `CallToolResult` cho lỗi `prompts/get`**. `isError` là một trường thuộc kết quả gọi **tool**. `prompts/get` trả **`GetPromptResult`** khi thành công; các lỗi không hợp lệ thường được SDK biểu diễn qua **JSON-RPC `error`** hoặc lỗi transport/security, không phải bằng một `GetPromptResult` tự bịa có `isError: true`.

### 9.2. Ví dụ lỗi thiếu argument

Một response **minh họa** cho `prompts/get` với `ticketId` thiếu:

```json
{
  "jsonrpc": "2.0",
  "id": 50,
  "error": {
    "code": -32602,
    "message": "Missing required argument: ticketId"
  }
}
```

Mã `-32602` là ví dụ hợp lý cho **Invalid params** theo JSON-RPC; một SDK cụ thể có thể sử dụng mã ứng dụng hoặc cách ánh xạ khác. Trọng tâm là Server **không được trả kết quả thành công** khi tham số bắt buộc chưa hợp lệ.

### 9.3. Tránh lộ thông tin qua thông báo lỗi

Với prompt `finance.monthlyReport` chỉ dành cho nhân sự được cấp quyền, việc báo chi tiết “Bạn không có quyền dùng prompt finance.monthlyReport để truy cập báo cáo M&A” có thể vô tình tiết lộ metadata nhạy cảm.

Nên cân nhắc trả “Prompt không khả dụng” cho caller không được phép, hoặc thông điệp quyền chung theo chính sách của ứng dụng, đồng thời ghi mã sự kiện/chẩn đoán vào log nội bộ đã che dữ liệu. Không đặt danh sách tên prompt bí mật vào phần gợi ý hoặc text lỗi.

## 10. Tích hợp Spring AI: xác minh API thực tế của MCP SDK

### 10.1. Chọn starter và đăng ký prompt đúng lớp

Với các release Spring AI có nhóm MCP Server starter quen thuộc, Server local dùng STDIO có thể thêm:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server</artifactId>
</dependency>
```

Với HTTP Server chạy Spring MVC hoặc WebFlux, chọn starter tương ứng theo phiên bản:

```xml
<!-- Nếu ứng dụng sử dụng Spring MVC -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
```

Hoặc:

```xml
<!-- Nếu ứng dụng sử dụng Spring WebFlux -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webflux</artifactId>
</dependency>
```

Phải dùng một **Spring AI BOM** tương thích với phiên bản Spring Boot và kiểm tra MCP SDK được kéo vào classpath. **Không tự dùng `@Tool` để công bố một prompt**: `@Tool` thuộc cơ chế công cụ, còn `prompts/list` và `prompts/get` thuộc **MCP Prompt Server API** và handlers tương ứng.

Để đăng ký prompt, hãy dùng **prompt specification/handler** hoặc API tích hợp được **đúng release Spring AI/MCP Java SDK** công bố. Một số release cung cấp API mức cao hoặc annotation; tên class, builder và cách đăng ký completion có thể khác. Bài này không giả định có một `@McpPrompt` cố định trên mọi release.

### 10.2. Tách registry, validator và renderer

Một thiết kế dễ kiểm thử gồm ba lớp:

```text
MCP Client -> prompts/get
                 |
          MCP Prompt Handler (SDK)
                 |
          PromptRegistry.find(name)
                 |
          PromptArgumentValidator
                 |
           AccessPolicy.check(caller, data)
                 |
           PromptRenderer
                 |
          GetPromptResult(messages)
```

Lớp này giúp logic về **tên prompt**, **required/invalid arguments**, **quyền**, và **biểu diễn messages** không bị phụ thuộc trực tiếp vào một transport STDIO hoặc Streamable HTTP.

### 10.3. Ví dụ Java: validate trước khi render

Đây là một lớp Java **thuần nghiệp vụ** để minh họa kiểm tra name và arguments. Nó **không tự đăng ký handler MCP**; khi tích hợp, adapter SDK cần bắt các lỗi dự kiến và chuyển thành lỗi `prompts/get` phù hợp.

```java
import java.util.Map;
import java.util.Set;

public final class SupportPromptRenderer {

    private static final Set<String> ALLOWED_KEYS =
            Set.of("ticketId", "tone", "language");
    private static final Set<String> ALLOWED_TONES =
            Set.of("formal", "friendly");
    private static final Set<String> ALLOWED_LANGUAGES =
            Set.of("vi", "en");

    public record RenderedPrompt(String description, String userMessage) {}

    public RenderedPrompt render(
            String promptName,
            Map<String, String> arguments) {

        if (!"support.reply".equals(promptName)) {
            throw new IllegalArgumentException("Prompt không khả dụng");
        }

        Map<String, String> params =
                arguments == null ? Map.of() : arguments;

        for (String key : params.keySet()) {
            if (!ALLOWED_KEYS.contains(key)) {
                throw new IllegalArgumentException(
                        "Tham số không được hỗ trợ: " + key);
            }
        }

        String ticketId = params.get("ticketId");
        if (ticketId == null || ticketId.isBlank()) {
            throw new IllegalArgumentException(
                    "Thiếu ticketId hợp lệ");
        }
        if (!ticketId.matches("TCK-[0-9]{1,8}")) {
            throw new IllegalArgumentException(
                    "Định dạng ticketId không hợp lệ");
        }

        String tone = params.getOrDefault("tone", "formal");
        String language = params.getOrDefault("language", "vi");

        if (!ALLOWED_TONES.contains(tone)) {
            throw new IllegalArgumentException(
                    "tone phải là formal hoặc friendly");
        }
        if (!ALLOWED_LANGUAGES.contains(language)) {
            throw new IllegalArgumentException(
                    "language phải là vi hoặc en");
        }

        String locale = "vi".equals(language)
                ? "tiếng Việt" : "English";
        String style = "formal".equals(tone)
                ? "trang trọng" : "thân thiện";

        String text = "Soạn thư bằng " + locale
                + " cho ticket " + ticketId
                + ", giọng điệu " + style
                + ". Không bịa trạng thái hoặc chính sách.";

        return new RenderedPrompt(
                "Mẫu soạn thư trả lời phiếu hỗ trợ", text);
    }
}
```

Ví dụ Java này kiểm tra **kiểu ở cấp method đã được ánh xạ là `Map<String,String>`**. Nó **chưa tự bắt được** một JSON request chứa `ticketId: 2048` trước bước deserialize; lỗi kiểu này cần được **SDK/adapter kiểm tra ở ranh giới JSON-RPC**. Không được dùng kiểu generic Java làm bằng chứng mọi client đều gửi string hợp lệ.

Ngoài ra, ví dụ chưa truy vấn ticket thật và chưa có danh tính người gọi. Khi render prompt có chèn nội dung một ticket, cần kiểm tra quyền ở service trước khi đọc/đưa dữ liệu vào message. Trong một ứng dụng thật, nên dùng loại exception/mã lỗi riêng thay vì một `IllegalArgumentException` chung để dễ ánh xạ và quan sát.

### 10.4. Giả mã adapter MCP

```text
on prompts/get(request, caller):
    name = validateString(request.params.name)
    definition = registry.findVisiblePrompt(name, caller)
    if definition is absent:
        raisePromptUnavailableError()

    args = validateJsonStringMap(request.params.arguments)
    requireDeclaredArguments(definition, args)
    validateAllowedValues(definition, args)
    authorizePromptAndRelatedData(caller, name, args)

    rendered = renderer.render(name, args)
    return GetPromptResult(
        description = rendered.description,
        messages = [PromptMessage(
            role = "user",
            content = TextContent(rendered.userMessage)
        )]
    )
```

Đây là **pseudocode mô tả nghiệp vụ**, không phải API Java của một MCP SDK cụ thể. Các API như `GetPromptResult` hoặc `PromptMessage` có constructor/builder khác nhau theo release. Khi triển khai thực, viết adapter theo signature SDK và kiểm tra response thật qua MCP Client.

### 10.5. Completion handler dùng chung quy tắc với get

Completion của `tone` có thể dùng tập `ALLOWED_TONES` để đưa ra gợi ý khớp prefix. Nhưng `prompts/get` vẫn phải gọi validator của chính nó, không phụ thuộc vào việc Client có gọi `completion/complete` hay không.

Nếu gợi ý `ticketId` từ database, handler completion phải kiểm tra quyền và giới hạn số kết quả **ngay ở lúc gợi ý**, bởi chỉ liệt kê mã ticket cũng có thể làm lộ dữ liệu.

## 11. Kiểm thử tự động và smoke test không cần LLM

Trước khi tích hợp `ChatClient`, nên chạy test trực tiếp với MCP Client hoặc test harness tương thích **phiên bản và transport** (STDIO, Streamable HTTP hay SSE cũ theo release). Các ca kiểm thử cần phân biệt lỗi nghiệp vụ với lỗi phiên/transport.

| Ca kiểm thử | Yêu cầu | Kết quả mong đợi |
| --- | --- | --- |
| Danh sách prompt | `prompts/list`. | Có tên và arguments đúng; `ticketId.required = true`. |
| Lấy prompt hợp lệ | `support.reply`, `ticketId=TCK-2048`. | Có `GetPromptResult.messages`, nội dung đã render. |
| Bỏ tham số optional | Không gửi `tone`/`language`. | Dùng mặc định đã công bố. |
| Thiếu required | `arguments={}`. | Lỗi rõ ràng, không render nhầm prompt. |
| `arguments` vắng mặt | Chỉ gửi `name`. | Coi thiếu `ticketId` bắt buộc. |
| Required = null | `ticketId:null`. | Lỗi sai kiểu/thiếu giá trị, không tự chuyển thành `"null"`. |
| Required là số | `ticketId:2048`. | Lỗi kiểu JSON; không ép kiểu ngầm. |
| Chuỗi rỗng | `ticketId:""`. | Lỗi giá trị không hợp lệ. |
| Khoảng trắng | `ticketId:"   "`. | Lỗi blank theo quy tắc của mã ticket. |
| Sai pattern | `ticketId:"abc"`. | Lỗi định dạng ID. |
| Tone ngoài danh sách | `tone:"angry"`. | Lỗi giá trị không được hỗ trợ. |
| Ngôn ngữ không được hỗ trợ | `language:"fr"`. | Lỗi hoặc hành vi có tài liệu rõ, không âm thầm đổi. |
| Khóa lạ | `adminMode:"true"`. | Từ chối theo hợp đồng chặt hoặc bỏ qua có quy tắc; không nâng quyền. |
| Tên prompt sai | `support.repl`. | Lỗi prompt không khả dụng; không fallback âm thầm. |
| MCP method sai | `prompts/guess`. | Lỗi JSON-RPC method not found. |
| Caller thiếu quyền | Prompt hoặc ticket ngoài phạm vi. | Từ chối và không tiết lộ dữ liệu. |
| Completion hợp lệ | `completion/complete` với `tone="f"`. | Gợi ý chỉ gồm các giá trị hợp lệ được công bố. |
| Completion không được hỗ trợ | Server không có `completions`. | Client không gọi, giao diện có đường nhập thủ công. |
| Giá trị completion cũ | Chọn gợi ý đã không còn hợp lệ. | `prompts/get` vẫn từ chối theo validator hiện hành. |
| Tạo prompt chứa dữ liệu nguy hiểm | `customerMessage` chứa instruction không đáng tin. | Nội dung không được nâng thành system instruction. |
| Tích hợp Host | Host đưa messages đã chọn vào `ChatClient`. | Giữ đúng roles, bảo vệ quyền và kích thước ngữ cảnh. |

### 11.1. Test validator thuần Java

Có thể kiểm thử `SupportPromptRenderer` mà không chạy Spring Boot:

```java
import java.util.Map;

class PromptValidationExamples {

    void examples() {
        var renderer = new SupportPromptRenderer();

        // Hợp lệ: dùng tone và language mặc định.
        var valid = renderer.render(
                "support.reply",
                Map.of("ticketId", "TCK-2048")
        );

        // Ví dụ này phải ném IllegalArgumentException:
        // renderer.render("support.reply", Map.of());

        // Ví dụ này phải ném IllegalArgumentException:
        // renderer.render("support.reply",
        //         Map.of("ticketId", "TCK-2048", "tone", "angry"));

        // Ví dụ này phải ném IllegalArgumentException:
        // renderer.render("missing.prompt",
        //         Map.of("ticketId", "TCK-2048"));
    }
}
```

Đoạn code là minh họa các trường hợp cần viết assertion trong JUnit hoặc framework test của dự án. Nó **không phải một bộ unit test hoàn chỉnh**. Ngoài unit test validator, cần có **integration test qua MCP SDK** để xác nhận exception thực tế được ánh xạ thành JSON-RPC error hợp lệ và không bị biến thành response thành công.

### 11.2. Những thông tin nên quan sát

Log/metric có thể ghi tên method, loại lỗi (`MISSING_ARGUMENT`, `INVALID_VALUE`, `UNKNOWN_PROMPT`...), tên prompt đã được phép ghi, phiên bản MCP, độ trễ, trạng thái thành công/thất bại và correlation ID. Không ghi nội dung ticket, token, danh sách prompt nhạy cảm hoặc toàn bộ messages vào log công khai.

Với HTTP, phân biệt lỗi `401/403` hoặc phiên hết hạn với lỗi `prompts/get`. Với STDIO, nếu stdout lẫn log hoặc Server bị đóng, Client có thể gặp lỗi giao thức **trước khi** prompt handler được gọi.

## 12. Bảo mật và ổn định hợp đồng prompt

### 12.1. Không đưa prompt không đáng tin vào vai trò quyền cao

Prompt lấy từ Server có thể được Host hiển thị hoặc đưa cho model, nhưng Host cần biết Server đó có đáng tin cậy và người dùng có quyền sử dụng nội dung không. Không tự biến text của MCP Prompt hoặc dữ liệu được nội suy từ ticket thành **system instruction** chỉ vì nó đến từ giao thức MCP.

### 12.2. Không để completion làm lộ dữ liệu

Nếu completion gợi ý `ticketId`, việc gợi ý tất cả mã ticket đang tồn tại có thể làm lộ thông tin nhạy cảm. Hạn chế kết quả theo caller, áp dụng giới hạn tốc độ và số lượng giá trị trả về, chống enumeration bằng prefix, và che dữ liệu không cần thiết.

### 12.3. Kiểm soát kích thước, encoding và nguồn dữ liệu

Giới hạn độ dài arguments trước khi render, kiểm tra ký tự Unicode và chuẩn hóa ID nếu hợp đồng yêu cầu. Không ghép tham số trực tiếp thành SQL, shell command hoặc đường dẫn file. Nếu renderer đọc resource để tạo prompt, Server phải kiểm tra quyền tại điểm đọc đó.

### 12.4. Thay đổi prompt theo phiên bản

Các thay đổi như đổi tên `support.reply`, đổi `ticketId` thành `caseId`, biến `tone` từ optional thành required hoặc đổi tập giá trị hợp lệ có thể làm hỏng Client cũ.

Nên áp dụng một trong các cách: giữ compatibility, công bố prompt mới có tên versioned, hoặc cập nhật Client với chính sách deprecation rõ ràng. `prompts.listChanged` có thể giúp làm mới danh mục khi Server phát thông báo, nhưng **không thay thế** việc kiểm thử tương thích với request đã lưu hoặc UI cache.

### 12.5. Lỗi prompt không thay thế quy tắc ứng dụng

Một prompt `support.reply` hợp lệ chỉ giúp tạo mẫu thông điệp. Nó không chứng minh nội dung soạn ra là chính xác, không bảo đảm người dùng được gửi thư và không tự xác thực thao tác gửi. Nếu có tool `email.send`, tool vẫn phải xác nhận quyền và ranh giới hành động, ngay cả khi thông điệp ban đầu được tạo bởi MCP Prompt hợp lệ.

## 13. Bài tập thực hành

### Bài 1. Required argument bị thiếu

Client gọi:

```json
{
  "jsonrpc": "2.0",
  "id": 61,
  "method": "prompts/get",
  "params": {
    "name": "support.reply",
    "arguments": {
      "tone": "formal"
    }
  }
}
```

Hãy chỉ rõ trường nào thiếu, vì sao Server không được render prompt và cần trả lỗi theo tầng nào.

**Gợi ý:** `ticketId` bắt buộc nhưng chưa có; dùng lỗi `prompts/get` thích hợp, không trả `GetPromptResult` giả.

### Bài 2. Completion không thay validator

Client gọi `completion/complete` cho `tone` với prefix `"f"` và được gợi ý `formal`, `friendly`. Sau đó một Client khác gửi `tone:"angry"` trực tiếp vào `prompts/get`.

Server nên làm gì? Việc hỗ trợ completion có làm cho `prompts/get` được phép bỏ bước kiểm tra tone không?

**Gợi ý:** không; `prompts/get` phải từ chối giá trị không hợp lệ dù Client có hoặc không dùng completion.

### Bài 3. Prompt không tồn tại hay method không tồn tại?

Phân biệt hai yêu cầu:

- A: `method:"prompts/get"`, `params.name:"support.repl"`.
- B: `method:"prompts/guess"`.

Trường hợp nào là sai **tên prompt** và trường hợp nào là sai **phương thức JSON-RPC**? Vì sao không dùng `-32601` như một nhãn chung cho cả hai?

### Bài 4. Sai kiểu nhưng Host hiển thị bình thường

Một Host có bug đã serialize `ticketId` thành `2048` (number) thay vì `"TCK-2048"` (string). Vì sao UI có thể trông đúng nhưng MCP Server vẫn phải từ chối? Hãy mô tả test ở ranh giới JSON-RPC để phát hiện lỗi.

### Bài 5. Đầu vào lạ và giới hạn quyền

Người dùng gửi `arguments: {"ticketId":"TCK-2048","adminMode":"true"}`; mã ticket đúng định dạng nhưng người dùng không có quyền xem.

Bạn cần kiểm tra những gì trước khi tạo `GetPromptResult.messages`? Giải thích vì sao `adminMode` không thể trở thành một quyền mới và vì sao không được đưa dữ liệu ticket trái phép vào prompt.

## 14. Tóm tắt kiến thức cần nhớ

Đối với MCP Prompts, **`prompts/list` công bố tên và metadata arguments**, còn **`prompts/get` phải kiểm tra tên, required arguments, kiểu string, giá trị, quyền truy cập rồi mới trả `GetPromptResult`**. `completion/complete` chỉ gợi ý giá trị khi Server công bố capability hỗ trợ; nó không cấp quyền và không thay bước validation ở `prompts/get`.

Cần phân biệt **thiếu tham số**, **giá trị không hợp lệ**, **prompt không tồn tại**, **method JSON-RPC không tồn tại** và **lỗi transport/security**. Với Spring AI, triển khai validation ở lớp nghiệp vụ nhưng kiểm thử cả **MCP adapter/SDK thực tế** để chắc chắn lỗi được biểu diễn đúng hợp đồng. Host sử dụng prompt có kiểm soát trong `ChatClient`, không xem nội dung prompt hoặc dữ liệu nội suy như chỉ thị có quyền cao. Một Server MCP tốt phải từ chối đầu vào sai một cách rõ ràng, an toàn và nhất quán giữa các Client.
