# Quản lý thay đổi hợp đồng để client cũ tiếp tục hoạt động

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Xác định **hợp đồng giao thức MCP** và **hợp đồng nghiệp vụ của tool/resource/prompt** là hai lớp thay đổi khác nhau.
- Giải thích cách MCP Client và MCP Server trao đổi `protocolVersion`, `capabilities` trong giai đoạn khởi tạo và vì sao thương lượng thành công chưa bảo đảm mọi lời gọi tool tương thích.
- Phân loại thay đổi **tương thích ngược**, **có điều kiện** và **phá vỡ tương thích**, kể cả khi hình thức JSON vẫn hợp lệ.
- Thiết kế chiến lược nâng cấp Spring AI MCP Server theo hướng **giữ tool cũ, bổ sung tool mới, chuyển đổi dần và ngừng hỗ trợ có kế hoạch**.
- Viết ví dụ MCP tools có adapter cho client cũ và lập ma trận kiểm thử giữa các phiên bản client/server.

Bài học thuộc chương **Hợp đồng giao thức và tương thích phiên bản** của **SPRING_AI_MCP**. Trong module này, Spring AI giúp ứng dụng AI dùng MCP để truy cập tools, resources và prompts, tích hợp với `ChatClient`, lựa chọn transport, kiểm soát quyền truy cập và xử lý lỗi. Nội dung tập trung vào nguyên tắc duy trì khả năng hoạt động của **client đã triển khai** khi server thay đổi; các ví dụ tên lớp Spring AI có thể cần điều chỉnh theo phiên bản thư viện được sử dụng.

## 1. “Hợp đồng” của MCP gồm những lớp nào?

Một MCP Client có thể kết nối thành công tới MCP Server nhưng vẫn lỗi khi gọi tool vì tool đã đổi tên hoặc đầu ra đổi ý nghĩa. Do đó, không nên gộp mọi thay đổi thành “nâng phiên bản MCP”.

| Lớp hợp đồng | Ví dụ | Phần cần giữ ổn định |
| --- | --- | --- |
| **Giao thức MCP** | Khởi tạo phiên, phiên bản giao thức, phương thức JSON-RPC, capabilities, hành vi thông báo và vòng đời kết nối. | Hai phía cùng hỗ trợ một cách trao đổi hợp lệ; tính năng mới có điều kiện sử dụng rõ ràng. |
| **Transport** | `stdio`, `Streamable HTTP`, triển khai HTTP + SSE đời cũ. | Client cũ còn có điểm kết nối và transport được hỗ trợ. |
| **Danh mục khả năng** | Tên tools, resources, prompts; thông tin được trả qua `tools/list`, `resources/list` và `prompts/list`. | Tên/URI và khả năng cần dùng vẫn được công bố với caller phù hợp. |
| **Đầu vào tool** | JSON Schema của `inputSchema`: tên tham số, kiểu, trường bắt buộc, giới hạn dữ liệu. | Payload mà client cũ gửi vẫn được chấp nhận với cùng ý nghĩa. |
| **Đầu ra tool** | Nội dung phản hồi, trường dữ liệu, kiểu dữ liệu, trạng thái lỗi và cấu trúc kết quả. | Client cũ vẫn diễn giải đúng dữ liệu và lỗi; không tự suy diễn thành công. |
| **Resources và prompts** | URI, MIME type, nội dung tài liệu, tên prompt, arguments và thông điệp mẫu. | Các định danh, tham số và kỳ vọng về nội dung không bị thay đổi âm thầm. |
| **Ngữ nghĩa và chính sách** | “Tổng tiền” là tiền gốc hay đã trừ khuyến mãi; quyền truy cập; hành động có tác dụng phụ hay không. | Ý nghĩa nghiệp vụ và các bảo đảm an toàn của lời gọi cũ. |

Điểm quan trọng: **tương thích cú pháp không đồng nghĩa với tương thích ngữ nghĩa**. Nếu trước đây `get_invoice` trả tổng tiền đã bao gồm thuế, sau nâng cấp lại trả tiền chưa thuế nhưng giữ nguyên tên trường `total`, ứng dụng cũ vẫn đọc được JSON và vẫn có thể hiển thị sai số tiền.

### Có ít nhất ba “phiên bản” không nên nhầm lẫn

1. **Phiên bản giao thức MCP**: định danh phiên bản được thương lượng khi kết nối, chẳng hạn chuỗi theo ngày như `2025-06-18` trong ví dụ lịch sử. Đây không phải phiên bản Maven của Spring AI.
2. **Phiên bản phần mềm**: phiên bản của ứng dụng host, thư viện Spring AI, MCP SDK, MCP Server hay bản phát hành dịch vụ.
3. **Phiên bản hợp đồng nghiệp vụ**: tên và hành vi của một tool/resource/prompt, ví dụ `get_invoice` và `get_invoice_v2`.

Nâng cấp Spring AI không tự động buộc bạn đổi tên mọi tool; giữ nguyên phiên bản giao thức MCP cũng không bảo đảm tool schema chưa đổi.

## 2. MCP Client và Server thương lượng được điều gì?

MCP trao đổi thông điệp theo JSON-RPC. Khi thiết lập kết nối, client gửi yêu cầu `initialize` với `protocolVersion`, `capabilities` và thông tin về client; server trả phiên bản giao thức và các khả năng được hỗ trợ. Sau đó client hoàn tất khởi tạo theo vòng đời của phiên bản MCP đang sử dụng.

Ví dụ **minh họa hình dạng thông điệp** ở một phiên bản giao thức đã chọn, không khẳng định đó là phiên bản mới nhất:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "invoice-support-host",
      "version": "1.4.0"
    }
  }
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": { "listChanged": true }
    },
    "serverInfo": {
      "name": "invoice-mcp-server",
      "version": "2.0.0"
    }
  }
}
```

Trong ví dụ, `1.4.0` và `2.0.0` là **phiên bản ứng dụng**, còn `2025-06-18` là **phiên bản giao thức**. `listChanged` cho biết server có khả năng gửi thông báo thay đổi danh sách tools theo cơ chế tương ứng; nó không nói rằng việc đổi schema của tool hiện có tự động tương thích ngược.

Nguyên tắc khi thương lượng:

- Client và server phải thống nhất một phiên bản mà **cả hai thực sự hỗ trợ**. Nếu server trả phiên bản client không hỗ trợ, client phải xử lý bất tương thích theo quy tắc của SDK/giao thức; không tiếp tục gửi lời gọi chỉ vì kết nối mạng còn mở.
- `capabilities` là cơ chế công bố khả năng. Một tính năng tùy chọn chỉ nên được dùng khi hai phía hỗ trợ và điều kiện phiên bản đáp ứng.
- Không suy ra “phiên bản mới hơn chắc chắn tương thích với mọi phiên bản cũ” từ chuỗi định danh giao thức. Muốn hỗ trợ client cũ, server/SDK phải duy trì đường xử lý tương ứng và kiểm thử thực tế.
- Sau khởi tạo, việc gọi `tools/list` hoặc `tools/call` còn phụ thuộc **schema và ngữ nghĩa cụ thể của tool**. Thương lượng giao thức không thương lượng tự động phiên bản của từng tool.

### Sơ đồ hai tầng tương thích

```mermaid
flowchart TD
    A["MCP Client cũ"] --> B{"Protocol / transport<br/>có điểm chung?"}
    B -->|Không| X["Không thể thiết lập phiên hợp lệ<br/>Cần adapter, cấu hình hoặc phiên bản hỗ trợ"]
    B -->|Có| C["Initialize và capabilities"]
    C --> D{"Tool / resource / prompt<br/>có còn hợp đồng cũ?"}
    D -->|Không| Y["Kết nối thành công nhưng chức năng cũ lỗi<br/>Cần adapter hoặc hợp đồng v1"]
    D -->|Có| E["Kiểm thử quyền, dữ liệu, lỗi,<br/>ý nghĩa và tác động thực tế"]
    E --> F["Client cũ tiếp tục hoạt động"]
```

## 3. Thay đổi nào thường tương thích với client cũ?

Một thay đổi chỉ được xem là tương thích ngược **với một tập client xác định**, vì client có thể ánh xạ tên tool cố định, kiểm tra JSON chặt, cache schema hoặc phụ thuộc vào câu mô tả tool trong prompt.

| Thay đổi trên MCP Server | Đánh giá ban đầu | Điều kiện hoặc lý do |
| --- | --- | --- |
| **Thêm tool** `get_invoice_v2`, giữ `get_invoice` cũ. | Thường tương thích. | Client cũ vẫn thấy và gọi được tool cũ; host không vô tình cấp tool mới cho đối tượng không phù hợp. |
| Thêm **tham số tùy chọn** có giá trị mặc định tương đương hành vi cũ. | Thường tương thích. | Request cũ thiếu tham số vẫn hợp lệ; default giữ đúng ngữ nghĩa cũ. |
| Thêm trường đầu ra không bắt buộc. | Có điều kiện. | Client cũ phải chấp nhận trường không biết; các bộ giải mã strict có thể từ chối. |
| Thêm capability hoặc phương thức MCP tùy chọn. | Có điều kiện. | Client cũ có thể bỏ qua và không bị buộc phải sử dụng tính năng mới. |
| Đổi tên tool hoặc resource URI đã công bố. | Phá vỡ. | Client gọi tên/URI cũ sẽ không tìm thấy. |
| Đổi tên/thay kiểu dữ liệu của tham số hiện có. | Phá vỡ. | Payload cũ có thể sai schema hoặc được xử lý sai. |
| Đổi tham số từ tùy chọn sang **bắt buộc**. | Phá vỡ. | Client cũ không gửi trường mới. |
| Xóa hoặc đổi kiểu trường đầu ra mà client đang sử dụng. | Phá vỡ. | Client không giải mã hoặc xử lý đúng phản hồi. |
| Giữ nguyên JSON nhưng đổi **đơn vị tiền, múi giờ, cách phân trang, ý nghĩa trạng thái**. | Phá vỡ về ngữ nghĩa. | Client có thể im lặng xử lý sai; đây thường là kiểu lỗi nguy hiểm. |
| Đổi từ đọc sang hành động ghi, thay idempotency hoặc cách retry. | Phá vỡ và có rủi ro cao. | Client cũ có thể thực hiện tác động ngoài ý muốn hoặc lặp hành động. |
| Thay nội dung `description` của tool để mô hình chọn tool khác. | Có điều kiện, cần kiểm thử hành vi. | AI host dựa vào mô tả để quyết định gọi tool; hành vi thay đổi dù schema không đổi. |
| Xóa prompt, đổi argument bắt buộc hoặc chuyển resource sang MIME type không còn được hỗ trợ. | Thường phá vỡ. | Client cũ có thể còn gọi theo tên/URI hoặc giả định cách đọc cũ. |

**Tránh đánh đồng “thêm trường là an toàn” với một cam kết tuyệt đối.** Trường mới có thể làm tăng kích thước phản hồi, lộ dữ liệu hoặc làm parser cũ thất bại. Các thay đổi cần được chứng minh bằng test với client đang được hỗ trợ.

### Ví dụ nhỏ về đầu vào

Hợp đồng v1 của tool `get_invoice`:

```json
{
  "type": "object",
  "properties": {
    "invoiceId": {
      "type": "string",
      "description": "Mã hóa đơn"
    }
  },
  "required": ["invoiceId"],
  "additionalProperties": false
}
```

Nếu bổ sung `locale` làm **trường bắt buộc**, client cũ tiếp tục gọi `{"invoiceId":"INV-1001"}` sẽ thất bại. Nếu `locale` là tùy chọn và server mặc định xử lý giống trước đây, payload v1 vẫn có thể hợp lệ; tuy nhiên vẫn phải kiểm thử đầu ra (ví dụ định dạng ngày giờ/số tiền) có giữ nguyên hay không.

Một nguyên tắc dễ áp dụng: **đừng tái sử dụng tên trường cũ cho ý nghĩa mới**. Khi khác biệt nghiệp vụ lớn, chọn hợp đồng mới có tên rõ ràng.

## 4. Chiến lược giữ v1 hoạt động khi phát hành v2

Tình huống: MCP Server dùng cho hỗ trợ hóa đơn. Client cũ gọi `get_invoice` và hiểu dữ liệu tiền là `totalVnd`. Server mới cần hỗ trợ nhiều loại tiền tệ với `amountMinor` và `currency`. Không thể đổi trường `totalVnd` thành giá trị ở một đơn vị tiền tệ bất kỳ.

Giải pháp thực tế là **duy trì hợp đồng v1 trong thời gian chuyển đổi và xuất bản một tool mới cho v2**.

```mermaid
flowchart LR
    C1["Host / Client v1"] -->|get_invoice| V1["Tool v1<br/>adapter ổn định"]
    C2["Host / Client v2"] -->|get_invoice_v2| V2["Tool v2<br/>hợp đồng đa tiền tệ"]
    V1 --> S["InvoiceService<br/>phân quyền theo caller"]
    V2 --> S
    S --> DB[("Hệ thống hóa đơn")]
```

### Mẫu code phía Spring AI MCP Server

Ví dụ sử dụng `@Tool` và `MethodToolCallbackProvider` của Spring AI. Các kiểu `InvoiceService`, `InvoiceRecord` và chính sách xác thực là thành phần nghiệp vụ giả định. Code tập trung vào cách giữ hai hợp đồng, không thay cho cấu hình xác thực, starter MCP hoặc kiểm tra lỗi ở ứng dụng thực tế.

```java
// Hợp đồng đầu ra v1 mà client cũ đã sử dụng.
public record InvoiceV1(
        String invoiceId,
        String status,
        long totalVnd
) {}

// Hợp đồng đầu ra v2 có thông tin tiền tệ tường minh.
public record InvoiceV2(
        String invoiceId,
        String status,
        long amountMinor,
        String currency
) {}

@Service
public class InvoiceMcpTools {
    private final InvoiceService invoices;

    public InvoiceMcpTools(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @Tool(
        name = "get_invoice",
        description = "Lấy hóa đơn theo hợp đồng cũ; số tiền tính bằng VND"
    )
    public InvoiceV1 getInvoice(
            @ToolParam(description = "Mã hóa đơn") String invoiceId) {

        // findVisibleToCaller phải kiểm tra xác thực và quyền sở hữu
        // ngay trong lớp nghiệp vụ, không tin userId do mô hình cung cấp.
        InvoiceRecord invoice = invoices.findVisibleToCaller(invoiceId);

        if (!"VND".equals(invoice.currency())) {
            // Không đổi số tiền loại khác thành totalVnd một cách âm thầm.
            throw new UnsupportedOperationException(
                    "Hóa đơn này yêu cầu get_invoice_v2");
        }

        return new InvoiceV1(
                invoice.id(),
                invoice.status(),
                invoice.amountMinor()
        );
    }

    @Tool(
        name = "get_invoice_v2",
        description = "Lấy hóa đơn kèm số tiền và mã tiền tệ"
    )
    public InvoiceV2 getInvoiceV2(
            @ToolParam(description = "Mã hóa đơn") String invoiceId) {

        InvoiceRecord invoice = invoices.findVisibleToCaller(invoiceId);

        return new InvoiceV2(
                invoice.id(),
                invoice.status(),
                invoice.amountMinor(),
                invoice.currency()
        );
    }
}

@Configuration
public class McpToolConfiguration {
    @Bean
    ToolCallbackProvider invoiceToolCallbacks(InvoiceMcpTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

Ở đây `amountMinor` là số nguyên theo **đơn vị nhỏ nhất của từng loại tiền**; với VND, giá trị tương ứng số đồng. Với hóa đơn VND, adapter v1 giữ cách tính cũ. Nếu có hóa đơn loại tiền khác, adapter **báo không hỗ trợ** thay vì trả một con số sai đơn vị. Điều này bảo vệ ý nghĩa v1 cho trường hợp được hỗ trợ; nó cũng cho thấy giới hạn: muốn client cũ truy cập **mọi hóa đơn đa tiền tệ**, cần quyết định nghiệp vụ bổ sung (ví dụ hiển thị không hỗ trợ, chuyển sang v2, hoặc xây một chuyển đổi được xác nhận), không thể giải quyết bằng đổi tên JSON.

Trong ứng dụng thật, cần kiểm tra quyền tại `InvoiceService`, chuẩn hóa lỗi công khai và giới hạn dữ liệu trả về. Quyền gọi tool v1/v2 có thể khác nhau; việc giữ tương thích không được mở rộng quyền của client cũ.

### Host sử dụng tool nào?

Ứng dụng host dùng `ChatClient` có thể nhận các tool callbacks do MCP Client cung cấp. Khi chuyển đổi, nên chọn tool theo cấu hình phiên bản host hoặc chính sách của từng nhóm người dùng:

- **Host v1** tiếp tục sử dụng `get_invoice` và cách đọc `InvoiceV1`.
- **Host v2** được cấu hình sử dụng `get_invoice_v2` và cách đọc `InvoiceV2`.
- **MCP Server** duy trì cả hai đường gọi khi nhóm v1 vẫn được hỗ trợ; không dựa vào việc mô hình tự đoán nên chọn phiên bản nào.
- **Allowlist/kiểm quyền** vẫn được áp dụng tại host lẫn MCP Server. Phát hiện tool mới qua `tools/list` không đồng nghĩa tự động cấp quyền sử dụng.

Lưu ý: tên tool là định danh công khai trong hợp đồng MCP; tên phương thức Java và cấu hình Spring AI có thể thay đổi độc lập nếu server vẫn công bố cùng hợp đồng. Ngược lại, đổi annotation `name` sẽ làm đổi tên công bố và có thể phá vỡ client.

## 5. Resources và prompts cũng cần chiến lược phiên bản

Dù ví dụ tập trung vào tools, MCP Server còn có thể công bố resources và prompts. Client cũ có thể gọi chúng trực tiếp hoặc để ứng dụng host tải nội dung đưa vào ngữ cảnh của `ChatClient`.

### Resources

Giả sử một resource có URI `policy://refund/current`, nội dung ban đầu là văn bản Markdown. Những thay đổi sau có thể phá vỡ client cũ: đổi URI, đổi MIME type sang định dạng chưa hỗ trợ, xóa các mục được máy xử lý, thay đơn vị/ngôn ngữ mặc định hoặc chuyển quyền truy cập sang danh tính mới mà client chưa có.

Cách nâng cấp:

1. Duy trì URI cũ cho nội dung có hợp đồng cũ khi vẫn còn client sử dụng.
2. Công bố URI mới, ví dụ `policy://refund/v2`, nếu định dạng hoặc ngữ nghĩa thay đổi đáng kể.
3. Đối với nội dung có thể đổi theo thời gian, nêu rõ đó là tài liệu “current”, có thể biến động; không để client dùng nó như một cấu trúc dữ liệu bất biến.
4. Kiểm thử `resources/list` và `resources/read` với client cũ, kiểm tra MIME type, encoding, quyền truy cập, dữ liệu lớn và giới hạn nội dung.

### Prompts

Giả sử prompt `summarize_invoice` có argument `invoiceId`. Thay tên argument thành `id` hay thêm trường `format` bắt buộc sẽ làm caller cũ lỗi. Có thể bổ sung một argument tùy chọn với mặc định giữ hành vi cũ, hoặc tạo `summarize_invoice_v2` nếu cần thay đổi luồng/đầu ra đáng kể.

Một prompt không chỉ là tên và arguments. Nếu sửa nội dung để yêu cầu mô hình tự gọi một tool ghi dữ liệu, **ngữ nghĩa bảo mật thay đổi** dù cấu trúc `prompts/get` chưa đổi. Host phải tiếp tục kiểm soát tool và thứ tự ưu tiên của nội dung prompt do bên ngoài cung cấp.

## 6. Xử lý khác biệt giữa các phiên bản giao thức và transport

Chiến lược tool v1/v2 chỉ có tác dụng **sau khi kết nối MCP có thể khởi tạo hợp lệ**. Khi nâng server từ transport/phiên bản cũ sang mới, cần lập kế hoạch riêng cho lớp kết nối.

| Trường hợp | Triệu chứng | Hướng xử lý |
| --- | --- | --- |
| Server mới không hỗ trợ phiên bản giao thức client cũ chấp nhận. | `initialize` không thể hoàn tất theo phiên bản dùng chung. | Giữ server/SDK hỗ trợ phiên bản cũ, cấp endpoint/instance tương thích, hoặc cập nhật client theo kế hoạch. |
| Chuyển từ HTTP + SSE đời cũ sang Streamable HTTP. | Client cũ không dùng được endpoint transport mới. | Cung cấp đường tương thích trong thời gian chuyển đổi nếu stack cho phép; nâng cấu hình client; kiểm tra transport thực tế từng bên. |
| Chuyển `stdio` cục bộ sang MCP Server qua HTTP. | Client cũ vẫn cố khởi chạy tiến trình hoặc thiếu địa chỉ/token. | Cập nhật thông số kết nối, xác thực, TLS và thời gian chờ; cân nhắc hỗ trợ cả hai theo nhu cầu. |
| Server thêm capability mới nhưng client không hỗ trợ. | Client không nhận biết hoặc không sử dụng tính năng mới. | Bật tính năng theo capabilities đã thương lượng; giữ đường chức năng cũ. |
| Server thay đổi danh mục tools khi đang chạy. | Host dùng danh sách tools đã cache nên không thấy tool mới hoặc gọi tool đã bị xóa. | Khi hỗ trợ, xử lý thông báo `notifications/tools/list_changed` và làm mới danh sách; vẫn giữ công bố tool cũ trong thời gian tương thích. |
| Đổi thư viện Spring AI/MCP SDK nhưng không đổi giao thức dự kiến. | Serializer, schema sinh ra, default, cách xử lý lỗi hoặc cấu hình tự động khác đi. | Kiểm thử hợp đồng qua cặp client/server thực tế; không kết luận từ việc build thành công. |

Transport, giao thức, thư viện và tool contract có thể thay đổi **độc lập**. Đừng kỳ vọng có cơ chế tự động dịch mọi bản giao thức hoặc chuyển đổi mọi transport. Việc hỗ trợ chuyển tiếp phải tồn tại rõ ràng trong phần mềm và cấu hình đang triển khai.

## 7. Quy trình phát hành thay đổi an toàn

Một lần phát hành mới nên xác định rõ **ai là client cũ cần hỗ trợ**, **hợp đồng nào đang được sử dụng**, và **đến khi nào sẽ duy trì**.

### Bước 1: Chụp lại hợp đồng đang chạy

Lưu phiên bản giao thức/transport dự kiến, danh sách `tools/list`, schema input/output, resource URI/MIME, tên và arguments của prompts, ví dụ kết quả, cách báo lỗi và ý nghĩa nghiệp vụ. Đồng thời ghi nhận nhóm host, quyền và tính năng đang phụ thuộc vào từng tool.

Không dùng riêng `description` làm nguồn hợp đồng: nó hữu ích cho mô hình nhưng không thể thay thế schema, ví dụ dữ liệu và quy tắc nghiệp vụ.

### Bước 2: Phân loại và chọn cách nâng cấp

- **Thêm mới không ảnh hưởng hành vi cũ:** có thể giữ tên và mở rộng thận trọng, nhưng phải kiểm thử với client thực tế.
- **Thay đổi schema/ngữ nghĩa:** tạo tên tool/resource/prompt mới hoặc một adapter rõ ràng cho v1.
- **Thay đổi giao thức/transport:** giữ đường kết nối cũ hoặc lên lịch chuyển client; không che giấu bất tương thích bằng cách đổi metadata.
- **Thay đổi bảo mật bắt buộc:** thực thi chính sách mới nhất, đồng thời thông báo và thiết kế lỗi/đường nâng cấp phù hợp; không giữ lỗ hổng vì lý do tương thích.

### Bước 3: Phát hành theo mô hình mở rộng rồi thu gọn

```mermaid
flowchart LR
    A["1. Giữ v1 ổn định"] --> B["2. Bổ sung v2"]
    B --> C["3. Cho host mới dùng v2"]
    C --> D["4. Theo dõi client còn gọi v1"]
    D --> E{"Đủ điều kiện ngừng v1?"}
    E -->|Chưa| D
    E -->|Rồi| F["5. Thông báo, khóa phạm vi,<br/>rồi bỏ v1 theo lịch"]
```

Trong giai đoạn cùng tồn tại, server cung cấp v1 và v2, với kiểm quyền thống nhất cho cùng hành động. Không đổi hành vi v1 để thử nghiệm v2. Nếu cần rollback server, bảo đảm host mới không đột ngột chỉ còn tool v2 mà server cũ chưa có; nên dùng feature flag hoặc kiểm tra khả năng theo tên/schema trước khi kích hoạt luồng mới.

### Bước 4: Quan sát và công bố vòng đời hỗ trợ

Theo dõi các chỉ số tối thiểu: số lần gọi theo **tên tool và phiên bản**, tỷ lệ thành công/lỗi, lỗi parse/schema, lỗi bất tương thích transport/protocol, nhóm client còn gọi v1, thời gian phản hồi và số trường hợp retry. Không ghi raw token, thông tin đăng nhập hoặc dữ liệu nhạy cảm vào log.

Công bố chính sách ngừng v1 gồm phiên bản bị ảnh hưởng, cách thay thế, giới hạn tác động, mốc thông báo, thời điểm dự kiến ngừng hỗ trợ và kế hoạch rollback. Chỉ xóa v1 khi xác nhận các client trong phạm vi hỗ trợ đã chuyển hoặc chấp nhận kết thúc hỗ trợ.

## 8. Ma trận kiểm thử tương thích

Giả sử phát hành có **client C1** (chỉ biết tool v1), **client C2** (biết v2 và có thể fallback), **server S1** (chỉ có v1), **server S2** (giữ cả v1/v2). Ma trận này áp dụng khi hai phía đã hỗ trợ chung phiên bản giao thức và transport.

| Cặp | Hành vi mong đợi | Cần kiểm tra |
| --- | --- | --- |
| **C1 + S1** | Chạy như trước. | Làm đường chuẩn so sánh đầu vào/đầu ra/lỗi. |
| **C1 + S2** | Vẫn dùng `get_invoice` như trước. | Server giữ tên, schema, đơn vị VND, lỗi và quyền cho dữ liệu v1. |
| **C2 + S2** | Sử dụng `get_invoice_v2`. | Đọc đúng `currency` và `amountMinor`, cấp đúng quyền. |
| **C2 + S1** | Fallback sang v1 **nếu client được thiết kế hỗ trợ**; nếu không phải báo thiếu tính năng rõ ràng. | Không giả định tool v2 tồn tại; tránh gọi vô hạn. |

Mở rộng ma trận theo transport và giao thức riêng. Ví dụ client cũ chỉ hỗ trợ HTTP + SSE không thể vượt qua bài test `initialize` với một server chỉ có Streamable HTTP bằng cách chọn tool v1.

### Các ca bắt buộc nên có

| Ca kiểm thử | Kích hoạt | Kết quả mong đợi |
| --- | --- | --- |
| Danh mục v1 | C1 gọi `tools/list` trên S2. | Tool `get_invoice` vẫn tồn tại với schema cũ. |
| Payload cũ | C1 gọi `tools/call` với chỉ `invoiceId`. | Server chấp nhận đúng đầu vào và trả kết quả giữ ý nghĩa cũ. |
| Kiểu đầu ra | S2 trả dữ liệu cho C1 có parser strict. | Không tạo trường hoặc định dạng khiến parser cũ thất bại ngoài hợp đồng đã cam kết. |
| Đơn vị tiền | C1 đọc hóa đơn VND. | `totalVnd` là số đồng đúng như v1; không tự đổi sang đơn vị mới. |
| Loại tiền mới | C1 yêu cầu hóa đơn không thể biểu diễn trong v1. | Lỗi được kiểm soát hoặc đường nâng cấp rõ ràng; không trả dữ liệu sai ý nghĩa. |
| Danh tính/tenant | C1 gọi hóa đơn của tenant khác. | S2 từ chối; giữ nguyên phân quyền dù dùng adapter v1. |
| Bảo vệ tool ghi | Server bổ sung `refund_invoice_v2`. | C1 không được gọi ngoài quyền; tool mới không mở rộng quyền không chủ ý. |
| Thay danh mục động | Server công bố tool mới và phát thông báo khi có hỗ trợ. | Client xử lý theo capabilities; không phụ thuộc vào thông báo nếu chưa hỗ trợ. |
| Mất kết nối | Timeout giữa `tools/call` và phản hồi. | Trạng thái được báo chính xác; thao tác có tác động không retry mù. |
| Protocol không giao nhau | Client/server hỗ trợ các phiên bản khác nhau không có điểm chung. | Từ chối rõ ràng hoặc dùng đường tương thích được cấu hình; không xem kết nối là thành công. |
| Resource/prompt cũ | Client gọi URI/tên prompt v1. | Còn nội dung theo định dạng và args cũ trong thời gian cam kết. |

### Ví dụ kiểm thử hợp đồng ở mức ý tưởng

```text
Given: client C1 chỉ biết tool "get_invoice"
And:   server S2 quảng bá "get_invoice" và "get_invoice_v2"

When:  C1 gọi tools/list
Then:  tìm thấy "get_invoice"
And:   inputSchema yêu cầu "invoiceId", không phát sinh required mới

When:  C1 gọi get_invoice(invoiceId = "INV-1001")
Then:  kết quả giữ các trường invoiceId, status, totalVnd
And:   totalVnd có cùng ý nghĩa và kiểu như phiên bản v1

When:  client C1 gọi mã hóa đơn của người khác
Then:  bị từ chối theo principal đã xác thực
And:   không lộ hóa đơn, token hoặc stack trace
```

Đây là kịch bản kiểm thử, không phải cú pháp của một framework test cụ thể. Để có kết luận chắc chắn, nên chạy ít nhất một test tích hợp thật giữa MCP Client/Host phiên bản cũ và MCP Server mới qua transport đã triển khai, ngoài unit test của phương thức Java.

## 9. Lỗi và tương thích: không để “thành công giả”

MCP có thể báo lỗi ở nhiều tầng:

1. **Kết nối/transport**: timeout, mất phiên, không kết nối được endpoint.
2. **Giao thức**: phiên bản không được hỗ trợ, yêu cầu JSON-RPC không hợp lệ, phương thức không tồn tại.
3. **Thực thi tool**: tham số không hợp lệ, từ chối quyền, đối tượng không tồn tại, lỗi hệ thống nghiệp vụ; một số lỗi thực thi có thể xuất hiện trong kết quả tool như `isError` theo hợp đồng được hỗ trợ.
4. **Đọc kết quả tại host**: parser cũ không hiểu kiểu/định dạng mới, thiếu trường, nội dung vượt giới hạn.

Một client cũ không nên đánh đồng các trạng thái trên. Với tool **chỉ đọc**, có thể thiết kế retry có giới hạn khi phù hợp. Với tool **ghi** như `issue_refund`, timeout **không chứng minh thao tác chưa diễn ra**; cần idempotency key và truy vấn trạng thái trước khi thử lại.

Khi chuyển từ v1 sang v2, đừng đổi lỗi “không có quyền” thành kết quả rỗng hoặc biến một lỗi nghiệp vụ thành thông báo “đã hoàn tất”. Đây là thay đổi ngữ nghĩa mà client hoặc mô hình có thể xử lý sai.

## 10. Tình huống thực hành

Một ứng dụng chăm sóc khách hàng dùng `ChatClient` và MCP Client đang gọi hai tools của Spring AI MCP Server:

- `find_order` trả `{"orderId":"O-103","status":"SHIPPED","totalVnd":250000}`.
- `cancel_order` hủy đơn hàng, chỉ cho phép nhân viên đã được phân quyền và ghi log mỗi lần hủy.

Đội phát triển muốn thêm hỗ trợ đa tiền tệ, trạng thái giao hàng chi tiết và quy tắc chống hủy lặp. Họ dự định đổi `totalVnd` thành `totalAmount`, đổi `status` từ chuỗi thành object, bắt buộc tham số `currency` và tự retry `cancel_order` sau timeout.

**Yêu cầu thiết kế:** xác định thay đổi nào phá vỡ client cũ; đề xuất hợp đồng `find_order_v2` hoặc adapter v1; mô tả phân quyền và idempotency cho `cancel_order`; lập ít nhất bốn ca kiểm thử C1/S2; cho biết khi nào có thể dừng công bố `find_order`.

Gợi ý đánh giá:

- Giữ `find_order` và schema/đơn vị cũ cho dữ liệu biểu diễn được theo v1; dùng `find_order_v2` cho cấu trúc mới và mã tiền tệ rõ ràng.
- Không bắt buộc client v1 gửi `currency` nếu hợp đồng v1 trước đây không có trường này.
- Không đổi ý nghĩa của `status` trong tool v1; chuyển cấu trúc chi tiết sang v2.
- Vẫn xác thực và kiểm quyền trực tiếp tại server/service cho cả v1/v2; retry hủy đơn phải an toàn với idempotency.
- Ngừng v1 chỉ sau khi đã thông báo, đo lường mức sử dụng, kiểm thử chuyển đổi và xác nhận phạm vi hỗ trợ cho phép.

## Ghi nhớ

Để **client cũ tiếp tục hoạt động** trong hệ thống Spring AI MCP, phải duy trì **cả khả năng kết nối MCP lẫn hợp đồng mà client đã sử dụng**. Phiên bản giao thức và `capabilities` giải quyết phần thương lượng kỹ thuật; tên tool, JSON Schema, kết quả, resource URI, prompt arguments và quy tắc nghiệp vụ quyết định phần tương thích thực tế. Cách nâng cấp có kiểm soát là **giữ hợp đồng v1, bổ sung hợp đồng v2, kiểm thử cặp client/server thực, chuyển đổi có quan sát và ngừng v1 theo lịch công bố**.
