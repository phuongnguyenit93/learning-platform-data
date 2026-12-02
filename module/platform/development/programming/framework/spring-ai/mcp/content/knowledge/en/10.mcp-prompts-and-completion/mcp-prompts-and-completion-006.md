# Sử dụng @McpComplete cho tham số prompt và resource template

> **Chương:** Cung cấp MCP Prompts và gợi ý tham số  
> **Module:** SPRING_AI_MCP  
> **Bối cảnh:** Spring AI triển khai Model Context Protocol (MCP) để ứng dụng AI truy cập công cụ, tài nguyên và prompt theo hợp đồng thống nhất. Khi xây dựng MCP Server, annotation `@McpComplete` giúp đề xuất giá trị cho **tham số prompt** và **biến trong resource URI template**, để người sử dụng MCP Client nhập nhanh và chính xác hơn trước khi ứng dụng gửi dữ liệu tới `ChatClient` hoặc đọc resource.

## Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Giải thích MCP completion là **gợi ý giá trị tham số**, không phải sinh câu trả lời bằng mô hình ngôn ngữ.
2. Đọc và xây dựng thông điệp `completion/complete` cho tham số của prompt hoặc URI template.
3. Dùng `@McpComplete(prompt = "...")` để gợi ý một hay nhiều tham số đã khai báo bởi `@McpPrompt`.
4. Dùng `@McpComplete(uri = "...")` để gợi ý giá trị biến trong `@McpResource` URI template.
5. Phân biệt `List<String>`, `CompleteRequest.CompleteArgument` và `CompleteResult`, đồng thời kiểm tra compatibility API theo phiên bản Spring AI/MCP SDK.
6. Xử lý danh sách gợi ý có giới hạn, lọc theo quyền, trường hợp không có kết quả, thay đổi dữ liệu và client không hỗ trợ completion.
7. Kiểm thử từ discovery/capability đến `completion/complete`, `prompts/get`, `resources/read` và tích hợp vào trải nghiệm ứng dụng.

## 1. Vì sao cần completion cho prompt và resource?

Giả sử ứng dụng hỗ trợ nhân viên chọn một tài liệu để phân tích. MCP Server công bố prompt `review-document` với hai tham số:

- `docId`: mã tài liệu, ví dụ `guide-mcp`.
- `language`: ngôn ngữ kết quả, ví dụ `vi` hoặc `en`.

Nếu giao diện bắt người dùng nhớ toàn bộ mã tài liệu, họ dễ nhập nhầm `guied-mcp` hoặc truyền một mã không tồn tại. Khi người dùng mới gõ `gui`, server có thể đề xuất:

~~~text
guide-mcp
guide-spring-ai
guide-security
~~~

Tương tự, MCP Server công bố resource template:

~~~text
kb://documents/{docId}
~~~

Khi người dùng hoặc ứng dụng đang điền giá trị cho `{docId}`, completion có thể gợi ý những mã tài liệu tương ứng.

**Completion không thực hiện prompt và không đọc resource.** Đây chỉ là hoạt động đề xuất các giá trị khả dụng. Sau khi người dùng/chương trình chọn một giá trị:

- Với prompt, client còn phải gọi `prompts/get` để lấy các message được server tạo ra.
- Với resource, client còn phải điền URI hoàn chỉnh và gọi `resources/read` để lấy nội dung.
- Nếu ứng dụng muốn mô hình trả lời, nó vẫn phải chuyển dữ liệu hoặc prompt tới `ChatClient` theo luồng riêng.

| Chức năng MCP | Mục đích | Dữ liệu điển hình |
| --- | --- | --- |
| `prompts/list` | Khám phá những prompt được server công bố | Tên, mô tả, tham số |
| `completion/complete` với prompt | Gợi ý giá trị của một tham số prompt | Các chuỗi gợi ý |
| `prompts/get` | Sinh message cho prompt với tham số đã chọn | Danh sách prompt messages |
| `resources/templates/list` | Khám phá mẫu URI resource | `kb://documents/{docId}` |
| `completion/complete` với resource | Gợi ý giá trị cho biến URI template | Các chuỗi `docId` |
| `resources/read` | Đọc resource từ URI hoàn chỉnh | Nội dung văn bản hoặc binary |

Completion cải thiện UX và khả năng khám phá, nhưng **không thay thế kiểm tra input**. Client vẫn có thể gửi giá trị ngoài danh sách và server vẫn phải xác minh quyền/trạng thái dữ liệu khi xử lý yêu cầu thật.

## 2. Cơ chế giao thức: `completion/complete`

Trong các phiên bản MCP sử dụng hình dạng request legacy phổ biến, client gửi JSON-RPC method `completion/complete`, bên trong có `ref` xác định prompt hoặc resource template, `argument` xác định tham số đang nhập, và `context` tùy chọn chứa các tham số đã được điền trước đó.

~~~mermaid
sequenceDiagram
    participant U as Người dùng / giao diện
    participant C as MCP Client
    participant S as Spring AI MCP Server
    U->>C: Gõ "gui" vào docId
    C->>S: completion/complete(ref, argument)
    S-->>C: completion.values = [guide-mcp, ...]
    C-->>U: Hiển thị gợi ý
    U->>C: Chọn "guide-mcp"
    C->>S: prompts/get hoặc resources/read
    S-->>C: Prompt messages / Resource contents
~~~

### 2.1. Request gợi ý tham số prompt

Ví dụ client muốn điền `docId` của prompt `review-document`:

~~~json
{
  "jsonrpc": "2.0",
  "id": 41,
  "method": "completion/complete",
  "params": {
    "ref": {
      "type": "ref/prompt",
      "name": "review-document"
    },
    "argument": {
      "name": "docId",
      "value": "gui"
    }
  }
}
~~~

Ở đây:

- `ref.type: "ref/prompt"` chọn loại tham chiếu **prompt**.
- `ref.name` phải trùng tên prompt đã công bố.
- `argument.name` phải là tên tham số mà prompt thực sự chấp nhận.
- `argument.value` là **giá trị đang nhập dở**, không nhất thiết là từ khóa cuối cùng.

Response minh họa:

~~~json
{
  "jsonrpc": "2.0",
  "id": 41,
  "result": {
    "completion": {
      "values": [
        "guide-mcp",
        "guide-security",
        "guide-spring-ai"
      ],
      "total": 3,
      "hasMore": false
    }
  }
}
~~~

`values` chứa **giá trị hoàn chỉnh để thay thế/điền vào tham số**, không chỉ phần ký tự còn thiếu. `total` là tổng gợi ý có thể có; `hasMore` báo còn kết quả ngoài trang hiện tại nếu server có phân trang/giới hạn. Hai trường này có thể là tùy chọn theo phiên bản MCP tương ứng.

### 2.2. Request gợi ý resource URI template

Ví dụ template `kb://documents/{docId}`:

~~~json
{
  "jsonrpc": "2.0",
  "id": 42,
  "method": "completion/complete",
  "params": {
    "ref": {
      "type": "ref/resource",
      "uri": "kb://documents/{docId}"
    },
    "argument": {
      "name": "docId",
      "value": "guide-s"
    }
  }
}
~~~

Response:

~~~json
{
  "jsonrpc": "2.0",
  "id": 42,
  "result": {
    "completion": {
      "values": [
        "guide-security",
        "guide-spring-ai"
      ],
      "total": 2,
      "hasMore": false
    }
  }
}
~~~

**Lưu ý:** `ref.uri` là **mẫu URI đã đăng ký** (có `{docId}`), không phải URI hoàn chỉnh `kb://documents/guide-mcp`. `argument.name` là tên biến nằm trong template.

### 2.3. Kết quả nhiều hơn giới hạn

Theo hình dạng `CompleteResult` của MCP 2025-06-18, `completion.values` không vượt quá **100 chuỗi**. Handler nên tự giới hạn danh sách cho phù hợp UX, thường thấp hơn 100; không cố trả toàn bộ danh mục hàng chục nghìn giá trị.

~~~json
{
  "completion": {
    "values": ["guide-mcp", "guide-security"],
    "total": 126,
    "hasMore": true
  }
}
~~~

Đây chỉ là **phần `result`** của JSON-RPC. `total` có thể lớn hơn số phần tử trong `values`; `hasMore: true` cho biết kết quả bị giới hạn. Client không nên tự suy rằng `values.length == total` trong mọi trường hợp.

## 3. Capability negotiation và khác biệt phiên bản MCP

Trong các phiên bản MCP có handshake `initialize`, MCP Server có thể công bố capability:

~~~json
{
  "capabilities": {
    "prompts": { "listChanged": true },
    "resources": { "listChanged": true },
    "completions": {}
  }
}
~~~

Ba capability có ý nghĩa khác nhau:

- `prompts` cho biết server cung cấp prompt.
- `resources` cho biết server cung cấp resource.
- `completions` cho biết server có khả năng đáp ứng completion request theo phiên bản giao thức được thương lượng.

MCP Client nên kiểm tra `completions` trước khi hiển thị tính năng autocomplete từ server. Sự có mặt của `prompts` hoặc `resources` **không tự bảo đảm** server hỗ trợ `completion/complete`.

**Lưu ý quan trọng về phiên bản:** Dòng MCP **2026-07-28 (modern)** được Spring AI hiện đại hỗ trợ có cơ chế discovery `server/discover`, không dùng handshake `initialize` và session theo mô hình legacy. Khi chọn `spring.ai.mcp.server.protocol=MODERN`, phải tuân theo discovery/capability và schema của phiên bản modern. Những JSON `initialize` ở trên chỉ minh họa cho các phiên bản giao thức sử dụng handshake; không đưa nguyên quy trình này sang modern.

Spring AI BOM version, MCP Java SDK version và MCP protocol version là **ba khái niệm khác nhau**. Một dự án chỉ có thể khẳng định hỗ trợ annotation/capability cụ thể sau khi kiểm tra dependency thực tế và đường transport đang chạy.

## 4. `@McpComplete` là gì?

Trong Spring AI MCP annotations, `@McpComplete` đánh dấu một phương thức Java sẽ cung cấp gợi ý khi client gửi completion request.

Cú pháp hai hình thức:

~~~java
@McpComplete(prompt = "review-document")
public List<String> completePromptArgument(String prefix) {
    // Tìm những gợi ý cho tham số của prompt.
    return List.of();
}
~~~

~~~java
@McpComplete(uri = "kb://documents/{docId}")
public List<String> completeResourceVariable(String prefix) {
    // Tìm những giá trị cho biến URI template.
    return List.of();
}
~~~

**Chỉ dùng một trong hai thuộc tính** `prompt` hoặc `uri` trên cùng một annotation; không đặt cả hai. Một completion handler phục vụ prompt tham chiếu theo **tên prompt**, còn handler resource tham chiếu theo **chuỗi URI template**.

Không dùng `@McpComplete` để tự động hoàn tất **tham số bất kỳ của một `@McpTool`**. Phạm vi tiêu chuẩn của tính năng này là prompt arguments và resource template variables.

### 4.1. Những dạng signature phổ biến

| Dạng method | Khi nào dùng | Điểm cần chú ý |
| --- | --- | --- |
| `List<String> complete(String prefix)` | Chỉ cần giá trị đang nhập dở | Lọc, sắp xếp và giới hạn kết quả |
| `List<String> complete(CompleteRequest.CompleteArgument argument)` | Cần biết cả `name` lẫn `value` | Có thể phân nhánh theo tên tham số |
| `CompleteResult complete(String prefix)` | Cần trả `total` và `hasMore` rõ ràng | Phải tuân theo cấu trúc kết quả SDK |
| API request/context cấp thấp của SDK | Cần `context.arguments` hoặc ngữ cảnh nâng cao | Chỉ dùng signature được phiên bản thực tế hỗ trợ |

Hai ví dụ `List<String>` và `CompleteRequest.CompleteArgument` là những signature có trong tài liệu Spring AI annotations. Với reactive server, kiểu `Mono<...>` và quy tắc scanner/async có thể được hỗ trợ theo phiên bản. Không đoán rằng mọi biến thể có mặt trong mọi bản Spring AI.

### 4.2. Khai báo prompt và resource tương ứng

Trong dòng Spring AI hỗ trợ `@McpPrompt` và `@McpResource`, completion cần gắn với đối tượng thực sự tồn tại.

Với server **modern**, Spring AI kiểm tra chặt rằng:

- `@McpComplete(prompt = "review-document")` phải tham chiếu một phương thức `@McpPrompt` tên `review-document` đã đăng ký.
- `@McpComplete(uri = "kb://documents/{docId}")` phải tham chiếu một URI template từ `@McpResource` đã đăng ký.
- Tên argument được yêu cầu hoàn tất phải thuộc danh sách tham số/biến của đối tượng đó.
- Nếu đối tượng nguồn không được đăng ký hợp lệ, ứng dụng có thể không khởi động; nếu phương thức nguồn bị bỏ qua, completion liên quan cũng có thể bị bỏ qua kèm cảnh báo.

Ở các server/SDK đời trước, cách phát hiện lỗi có thể khác, nhưng vẫn cần kiểm tra **mục tiêu tồn tại và tên khớp**.

## 5. Ví dụ thực hành Java: hoàn tất tham số prompt

Giả sử `@McpPrompt` công bố `review-document` với hai tham số `docId` và `language`. Provider đưa ra gợi ý từ danh mục đã đăng ký.

Đoạn Java sau minh họa một bean trên dòng Spring AI annotations dùng package `org.springframework.ai.mcp.annotation`. Các import cho `GetPromptResult`, `PromptMessage`, `Role`, `TextContent` và `CompleteRequest` thuộc MCP Java SDK tương ứng:

~~~java
import java.util.List;
import java.util.Locale;
import java.util.Map;

import org.springframework.stereotype.Component;
import org.springframework.ai.mcp.annotation.McpArg;
import org.springframework.ai.mcp.annotation.McpComplete;
import org.springframework.ai.mcp.annotation.McpPrompt;

import io.modelcontextprotocol.spec.McpSchema.*;

@Component
public class DocumentPromptProvider {

    private static final Map<String, String> DOCUMENTS = Map.of(
            "guide-mcp", "Cách sử dụng Model Context Protocol.",
            "guide-spring-ai", "Hướng dẫn tích hợp Spring AI.",
            "guide-security", "Quy định kiểm soát quyền truy cập."
    );

    private static final List<String> LANGUAGES =
            List.of("en", "vi");

    @McpPrompt(
        name = "review-document",
        description = "Tạo yêu cầu nhận xét một tài liệu.")
    public GetPromptResult reviewDocument(
            @McpArg(name = "docId", required = true)
            String docId,
            @McpArg(name = "language", required = true)
            String language) {

        String document = DOCUMENTS.get(docId);
        if (document == null) {
            throw new IllegalArgumentException("UNKNOWN_DOCUMENT");
        }
        if (!LANGUAGES.contains(language)) {
            throw new IllegalArgumentException("UNSUPPORTED_LANGUAGE");
        }

        String instruction = "Hãy nhận xét tài liệu bằng "
                + language + ":\n" + document;

        return GetPromptResult.builder(
                List.of(new PromptMessage(
                    Role.USER,
                    TextContent.builder(instruction).build()
                ))
        ).description("Nhận xét tài liệu").build();
    }

    @McpComplete(prompt = "review-document")
    public List<String> suggestPromptArgument(
            CompleteRequest.CompleteArgument argument) {

        String field = argument.name();
        String prefix = normalize(argument.value());

        if ("docId".equals(field)) {
            return DOCUMENTS.keySet().stream()
                    .sorted()
                    .filter(id -> id.startsWith(prefix))
                    .limit(10)
                    .toList();
        }

        if ("language".equals(field)) {
            return LANGUAGES.stream()
                    .filter(lang -> lang.startsWith(prefix))
                    .limit(10)
                    .toList();
        }

        return List.of();
    }

    private static String normalize(String raw) {
        return raw == null
                ? ""
                : raw.strip().toLowerCase(Locale.ROOT);
    }
}
~~~

### 5.1. Phân tích điểm quan trọng

- `@McpPrompt(name = "review-document")` công bố prompt có hai tham số.
- `@McpArg(name = "docId")` và `@McpArg(name = "language")` công bố **tên tham số**, client phải dùng đúng những tên đó.
- `@McpComplete(prompt = "review-document")` gắn completion với prompt đã công bố.
- `CompleteRequest.CompleteArgument` giúp đọc `argument.name()` và `argument.value()`, từ đó **một handler** có thể gợi ý cho nhiều trường của prompt.
- `DOCUMENTS.keySet()` là tập dữ liệu minh họa trong bộ nhớ; hệ thống thật sẽ truy vấn repository và lọc theo quyền.
- Dù handler chỉ gợi ý mã tài liệu, `reviewDocument(...)` vẫn kiểm tra tài liệu tồn tại và ngôn ngữ hợp lệ trước khi dùng.

Không xem code này là sản phẩm đầy đủ về bảo mật: ví dụ cố tình dùng danh mục công khai, không có identity/tenant. Nếu tài liệu là dữ liệu nội bộ, phải lấy caller đã xác thực và lọc danh mục tương ứng cả khi **gợi ý** lẫn khi **lấy prompt**.

### 5.2. Đoạn code phụ thuộc phiên bản

Từ Spring AI 2.0, các MCP annotation được cung cấp dưới package `org.springframework.ai.mcp.annotation.*`. Một số phiên bản cũ sử dụng thư viện community với package `org.springaicommunity.mcp.annotation.*`. Không trộn hai hệ package hoặc tự đoán một bản `spring-ai-mcp-annotations` sẽ tự có trong mọi dòng Spring AI.

Các class `McpSchema` và đường import chính xác cũng phụ thuộc MCP Java SDK mà Spring AI BOM đã chọn. Ví dụ dùng cấu trúc từ tài liệu server annotations; nếu IDE báo khác signature, hãy tra Javadoc đúng phiên bản dependency thực tế trước khi sửa.

## 6. Ví dụ Java: hoàn tất biến URI trong resource template

Giả sử server công bố một resource template:

~~~text
kb://documents/{docId}
~~~

Một bean tương ứng:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.stereotype.Component;
import org.springframework.ai.mcp.annotation.McpComplete;
import org.springframework.ai.mcp.annotation.McpResource;

@Component
public class DocumentResourceProvider {

    private static final Map<String, String> DOCS = Map.of(
            "guide-mcp", "Giới thiệu MCP",
            "guide-spring-ai", "Tổng quan Spring AI",
            "guide-security", "Quy tắc bảo mật"
    );

    @McpResource(
        uri = "kb://documents/{docId}",
        name = "Knowledge document",
        description = "Đọc nội dung tài liệu theo mã.")
    public String readDocument(String docId) {
        String content = DOCS.get(docId);

        if (content == null) {
            throw new IllegalArgumentException("RESOURCE_NOT_FOUND");
        }

        return content;
    }

    @McpComplete(uri = "kb://documents/{docId}")
    public List<String> suggestDocumentId(String prefix) {
        String safePrefix = prefix == null ? "" : prefix.strip();

        return DOCS.keySet().stream()
                .sorted()
                .filter(id -> id.startsWith(safePrefix))
                .limit(10)
                .toList();
    }
}
~~~

**Kết nối hai method:** `@McpResource` đăng ký template để đọc tài liệu; `@McpComplete(uri = "...")` đăng ký nguồn gợi ý cho biến trong **cùng template**. Khi người dùng chọn `guide-mcp`, client thay `{docId}` để tạo URI `kb://documents/guide-mcp` và gọi `resources/read`.

Lưu ý:

- Giá trị `uri` của `@McpComplete` phải khớp **template đã đăng ký**, không phải một URI cụ thể đã điền giá trị.
- Một URI template có thể có nhiều biến. Nếu cần gợi ý khác nhau cho mỗi biến, handler có thể dùng tham số `CompleteRequest.CompleteArgument` và phân nhánh theo `argument.name()`.
- Lấy danh sách ID thực tế có thể phụ thuộc tenant, role, workspace hoặc quyền đọc. Không trả tên resource mà người gọi không được phép biết.
- Method đọc resource phải kiểm tra lại quyền/trạng thái, ngay cả khi giá trị đã được gợi ý trước đó.

### 6.1. Không nhầm resource template với resource tĩnh

| Resource | Completion có ý nghĩa ra sao? |
| --- | --- |
| `kb://documents/{docId}` | Có biến `docId` để gợi ý |
| `settings://config/{key}` | Có biến `key` để gợi ý |
| `kb://catalog` | URI tĩnh; không có biến để hoàn tất |
| `kb://tenant/{tenant}/doc/{docId}` | Có hai biến; cần phân biệt tên trường và kiểm quyền |

Một handler kiểu `@McpComplete(uri = "kb://catalog")` không có biến template để giải quyết, nên không phải ví dụ đúng trọng tâm completion cho resource template. Không lạm dụng completion như một API tìm kiếm tổng quát không gắn với prompt hoặc resource nào.

## 7. Gợi ý dựa vào nhiều tham số và `context.arguments`

Đối với prompt có `project` và `branch`, danh sách nhánh phụ thuộc dự án đang chọn. Hoặc một template:

~~~text
repo://{owner}/{repo}/readme
~~~

Khi gợi ý `repo`, server cần biết giá trị `owner` mà client đã chọn. MCP có thể mang các tham số đã được điền trong `context.arguments`:

~~~json
{
  "jsonrpc": "2.0",
  "id": 56,
  "method": "completion/complete",
  "params": {
    "ref": {
      "type": "ref/resource",
      "uri": "repo://{owner}/{repo}/readme"
    },
    "argument": {
      "name": "repo",
      "value": "sp"
    },
    "context": {
      "arguments": {
        "owner": "team-a"
      }
    }
  }
}
~~~

Trong ví dụ, server chỉ nên gợi ý repository của `team-a` **nếu người gọi đã được xác thực và được phép xem chúng**. Trường `context.arguments.owner` là dữ liệu do client cung cấp, **không phải bằng chứng người đó thuộc team-a**.

### 7.1. Khi nào cần API thấp hơn?

Signature `CompleteRequest.CompleteArgument` cung cấp `name` và `value`, nhưng không đồng nghĩa mọi phiên bản Spring AI đều truyền toàn bộ `context.arguments` vào phương thức đó. Để dùng thông tin đã điền trước, hãy:

1. Xác minh callback signature hoặc dạng request/context được **phiên bản MCP Java SDK đang dùng** cung cấp.
2. Xác minh nó có chứa `CompleteRequest` đầy đủ và `context.arguments` hay không.
3. Nếu `@McpComplete` dạng annotation chưa đáp ứng, cân nhắc API completion specification/callback cấp SDK có hỗ trợ request đầy đủ.
4. Tuyệt đối không giả định có getter không tồn tại hoặc tự lưu `lastOwner` trong biến singleton dùng chung cho nhiều request.
5. Kiểm thử các yêu cầu đồng thời từ hai client, hai tenant và khi `context` bị thiếu.

Không nên viết code dùng `argument.name()` như thể đó là toàn bộ context. Tên tham số và tiền tố khác với tập các tham số đã được điền.

## 8. Trả `CompleteResult` khi cần `total` và `hasMore`

Với danh mục nhỏ, `List<String>` tiện và rõ. Nhưng khi server có hàng nghìn lựa chọn, nên giới hạn và cho client biết còn kết quả.

Ví dụ ý tưởng dùng kiểu kết quả của MCP Java SDK:

~~~java
@McpComplete(prompt = "review-document")
public CompleteResult suggestWithCount(String prefix) {
    List<String> allMatches = lookupVisibleDocuments(prefix);

    List<String> page = allMatches.stream()
            .limit(20)
            .toList();

    return new CompleteResult(
        new CompleteResult.CompleteCompletion(
            page,
            allMatches.size(),
            allMatches.size() > page.size()
        )
    );
}
~~~

Trong ví dụ, `lookupVisibleDocuments` là method ứng dụng phải tự triển khai và **lọc kết quả theo quyền**. Constructor của `CompleteResult`/`CompleteCompletion` phải được kiểm tra theo MCP Java SDK đang chạy; code này minh họa kết cấu mà tài liệu Spring AI cung cấp, không cam kết nhất quán ở mọi phiên bản.

Một điểm quan trọng khi dữ liệu rất lớn: không nhất thiết phải tải hàng triệu mục chỉ để tính `total`. Vì `total` thường không bắt buộc, server có thể dùng API tìm kiếm có giới hạn, trả `hasMore` nếu phát hiện kết quả vượt giới hạn và bỏ `total` khi không tính được chính xác theo schema/SDK cho phép.

Không được trả một giá trị `total` giả như bằng `page.size()` nếu phía sau còn kết quả. Và không được trả hơn giới hạn của giao thức chỉ để tránh triển khai giới hạn ở server.

## 9. Bảo mật: completion cũng là một API đọc dữ liệu

Một endpoint gợi ý tên có thể vô tình tiết lộ nhiều hơn tưởng tượng. Ví dụ:

- `tenant`, `userId` hoặc tên dự án bí mật có thể bị suy đoán từ các tiền tố.
- Danh sách thư mục/tệp có thể tiết lộ cấu trúc hệ thống.
- Một client không có quyền `resources/read` vẫn có thể nhìn thấy mã resource nếu completion không lọc.
- Gửi liên tục các prefix `a`, `b`, `c`... có thể dùng để liệt kê danh sách đầy đủ.

### 9.1. Quy tắc bắt buộc phía server

- **Xác thực và phân quyền** ở điểm completion, không chỉ tại `prompts/get` hoặc `resources/read`.
- Chỉ truy vấn danh sách mà principal hiện tại được phép biết.
- Dùng tenant từ ngữ cảnh xác thực; không tin `tenantId` do client gửi trong `context.arguments`.
- Giới hạn số gợi ý, độ dài prefix, số request/giây và thời gian truy vấn.
- Không lộ toàn bộ repository, danh sách người dùng hoặc mã nội bộ khi prefix rỗng nếu chính sách không cho phép.
- Lọc, kiểm tra và escape dữ liệu khi ghi log, tránh log injection; không ghi token hay tài liệu nhạy cảm.
- Với nguồn dữ liệu có thay đổi, xác minh quyền lại ở thao tác `prompts/get` hoặc `resources/read`. Gợi ý trước đó không phải giấy phép truy cập vĩnh viễn.

Ví dụ `@McpComplete` trả `List.of("secret-client-a")` có thể là lỗ hổng ngay cả khi `@McpResource` từ chối đọc URI đó. **Gợi ý sai đối tượng cũng có thể là rò rỉ thông tin.**

### 9.2. Completion không phải validation

Một mã tài liệu không xuất hiện trong gợi ý vẫn có thể là input hợp lệ theo hợp đồng. Ngược lại, mã xuất hiện trong gợi ý có thể bị xóa hoặc quyền bị thu hồi trước lúc sử dụng.

Vì vậy:

- Completion cho **UX**.
- Validation kiểm **kiểu, ràng buộc và tồn tại**.
- Authorization kiểm **được phép hay không**.
- Business logic kiểm **trạng thái tại thời điểm thực hiện**.

Không sử dụng `@McpComplete` thay cho JSON Schema, kiểm quyền hoặc xử lý lỗi của prompt/resource.

## 10. Đăng ký annotation và cấu hình server

Với các dòng Spring AI MCP annotation có hỗ trợ, việc dùng starter MCP Server sẽ tự quét các phương thức đánh dấu `@McpPrompt`, `@McpResource` và `@McpComplete` nếu scanner được bật và bean được Spring quản lý.

Cấu hình minh họa của phiên bản có thuộc tính annotation scanner:

~~~yaml
spring:
  ai:
    mcp:
      server:
        annotation-scanner:
          enabled: true
~~~

Một vài lưu ý:

1. Class chứa phương thức completion nên được tạo thành Spring bean, chẳng hạn qua `@Component`, và nằm trong phạm vi component scan.
2. Khi cần completion cho prompt, phải đăng ký `@McpPrompt` tên chính xác; với resource, đăng ký `@McpResource` template chính xác.
3. Kiểm tra log startup để phát hiện bean/method không được hỗ trợ, callback trùng, reference sai hoặc method bị bỏ qua.
4. Kiểm tra server capability thực tế sau khi khởi động; không mặc định chỉ thêm annotation là mọi transport đều quảng bá `completions`.
5. Nếu cấu hình `spring.ai.mcp.server.type=ASYNC`, đối chiếu yêu cầu kiểu trả về/callback reactive của bản đang dùng.
6. STDIO và Streamable HTTP có đường vận chuyển khác nhau, nhưng nội dung request/response completion phải giữ đúng hợp đồng phiên bản giao thức.

Ở một số dòng Spring AI cũ, annotation `@McpComplete` chưa được cung cấp trực tiếp qua dependency đang dùng hoặc cần thư viện annotation riêng. Không chép một ví dụ dùng package mới vào dự án Spring AI cũ rồi tự thêm dependency không tương thích. Nên kiểm tra BOM, dependency tree và tài liệu của đúng bản trước khi triển khai.

## 11. Ứng dụng MCP Client và `ChatClient` sử dụng completion thế nào?

MCP Client có thể đưa kết quả completion lên UI như một danh sách lựa chọn. Nhưng `ChatClient` không tự động gọi `completion/complete` mỗi khi nhận câu hỏi bằng tiếng Việt.

~~~mermaid
flowchart TD
    A["Người dùng gõ tham số"] --> B["MCP Client hỏi completion/complete"]
    B --> C["Server trả values"]
    C --> D["UI chọn hoặc sửa giá trị"]
    D --> E{"Loại tham chiếu?"}
    E -- "Prompt" --> F["prompts/get với arguments"]
    E -- "Resource" --> G["resources/read với URI hoàn chỉnh"]
    F --> H["Ứng dụng đưa messages vào ChatClient"]
    G --> I["Ứng dụng đưa resource content vào context"]
    H --> J["Model phản hồi"]
    I --> J
~~~

Các bước ở phía client:

1. Khám phá prompt/template và capability completion.
2. Khi người dùng thay đổi ô nhập, gửi request với `argument.name` và `argument.value` phù hợp.
3. Hiển thị `completion.values` (giới hạn số lần gọi, dùng debounce nếu cần).
4. Sau khi người dùng chọn, **thực thi thao tác thật** bằng `prompts/get` hoặc `resources/read`.
5. Chỉ đưa nội dung đã được kiểm tra quyền và chuẩn hóa vào lời gọi model nếu bài toán cần.
6. Khi completion không hỗ trợ hoặc trả rỗng, vẫn cung cấp đường nhập thủ công và xử lý lỗi hợp lý.

**Phân biệt hai chữ “completion”:**

- **MCP completion**: gợi ý giá trị tham số hoặc biến URI.
- **LLM completion/generation**: model tạo nội dung câu trả lời qua `ChatClient` và model provider.

Chúng có cùng từ “completion” nhưng hoạt động ở hai tầng hoàn toàn khác nhau.

## 12. Kiểm thử từ wire protocol đến ứng dụng

Một bộ test nên dùng **MCP Client thật** để đi từ discovery đến việc lấy nội dung prompt/resource.

| Mã | Tình huống | Kỳ vọng |
| --- | --- | --- |
| C1 | Server quảng bá `completions` | Client nhận biết tính năng |
| C2 | Không có capability `completions` | Client không phụ thuộc completion và cho phép nhập thủ công |
| C3 | `ref/prompt` là `review-document`, `docId=gui` | Trả danh sách ID bắt đầu bằng `gui` |
| C4 | `argument.name=language` | Gợi ý `vi`/`en` theo prefix |
| C5 | `argument.name` không thuộc prompt | Trả rỗng hoặc lỗi phù hợp phiên bản, không gợi ý sai trường |
| C6 | `ref/resource` dùng URI template `kb://documents/{docId}` | Gợi ý `docId`, không nhầm với URI đã điền |
| C7 | Resource URI sai template | Từ chối request hoặc trả lỗi có cấu trúc phù hợp SDK |
| C8 | Prefix không có khớp | Trả `completion.values: []`, không crash |
| C9 | Prefix rỗng | Kết quả trong giới hạn và đúng phạm vi quyền |
| C10 | Có hơn 100 kết quả | Trả tối đa 100; `hasMore`/`total` đúng ngữ nghĩa nếu sử dụng |
| C11 | Caller thuộc tenant khác | Không thấy tài liệu/ID trái quyền trong suggestions |
| C12 | Chọn ID từ gợi ý rồi gọi `prompts/get` | Server trả messages đúng, vẫn validate |
| C13 | Chọn ID từ gợi ý rồi gọi `resources/read` | Server trả resource phù hợp, vẫn kiểm quyền |
| C14 | Tài liệu bị xóa giữa completion và read | Read xử lý không tồn tại, không dùng dữ liệu cũ |
| C15 | Hai client nhập prefix đồng thời | Không trộn context hoặc làm lộ dữ liệu |
| C16 | Nâng Spring AI/MCP Java SDK | Annotation được scanner nhận, schema và hành vi giữ đúng |
| C17 | Modern protocol | Client dùng discovery/metadata của bản modern, không cố dùng initialize legacy |

### 12.1. Kiểm tra thông điệp có thể xác định kết quả

Với `completion/complete`, test cần ghi lại:

- `id` JSON-RPC của request/response (ở phiên bản có tương quan theo kiểu này).
- `ref.type`, `ref.name` hoặc `ref.uri`.
- `argument.name` và `argument.value`.
- `completion.values`, `total`, `hasMore`.
- HTTP status/transport và thời gian đáp ứng nếu chạy Streamable HTTP.

Nếu gọi completion trực tiếp thành công nhưng UI không hiện, cần kiểm tra lớp tích hợp client và state UI. Nếu UI hiện gợi ý nhưng `prompts/get` thất bại, cần kiểm tra validation/authorization của prompt thay vì coi `@McpComplete` là nguyên nhân duy nhất.

### 12.2. Chẩn đoán các lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `completion/complete` bị “Method not found” | Server không hỗ trợ hoặc không đăng ký capability/handler | Kiểm tra bản MCP, Spring AI starter và scanner |
| Method gắn `@McpComplete` không được gọi | Bean không được scan, method unsupported hoặc ref sai | Kiểm tra `@Component`, config và startup log |
| Prompt có nhưng completion không trả giá trị | Prefix không khớp, tên trường khác hoặc handler bỏ qua | In/test `argument.name/value` có kiểm soát |
| Resource template completion không tìm thấy | `uri` không khớp template `@McpResource` | So sánh chuỗi URI template |
| Server modern không khởi động | Completion tham chiếu prompt/template chưa đăng ký hợp lệ | Đăng ký đúng nguồn trước khi chạy |
| Trả một danh sách khổng lồ | Thiếu limit và phân trang | Giới hạn, sắp xếp, `hasMore` nếu có |
| Gợi ý hiện tên tài liệu của tenant khác | Không lọc theo quyền | Kiểm quyền ngay trong completion handler |
| Client cũ vẫn gửi request không hỗ trợ | Không kiểm tra capability/protocol version | Thêm fallback, kiểm chứng client/server matrix |
| Sau khi chọn gợi ý, prompt trả lỗi | Gợi ý cũ, input thay đổi hoặc không có quyền | Validate tại `prompts/get` |
| `ChatClient` không tự dùng gợi ý | Completion không phải cơ chế tool calling tự động | Tích hợp vào UI/app flow, gọi prompt/resource riêng |

## 13. Nâng cấp phiên bản và kiểm soát tương thích

Trong hệ sinh thái Spring AI, nên lưu ý hai sự thay đổi:

- Cơ chế annotation từng tồn tại ở thư viện community, còn trong các dòng Spring AI mới hơn nằm ở package `org.springframework.ai.mcp.annotation`.
- Các phiên bản MCP giao thức (legacy/modern) có thể khác nhau về discovery, context và ràng buộc tham chiếu giữa completion với prompt/resource.

Quy trình nâng cấp đề xuất:

1. Ghi lại Spring Boot, Spring AI BOM, MCP Java SDK, transport và protocol version đang hoạt động.
2. Chọn phiên bản mới từ ma trận hỗ trợ, đọc migration notes và tránh trộn package annotation giữa hai dòng.
3. Xác minh `@McpPrompt`, `@McpResource` và `@McpComplete` vẫn được scanner phát hiện.
4. So sánh danh sách prompt/template đã công bố trước và sau.
5. Gọi `completion/complete` cho mỗi `ref` và `argument.name` đã cam kết.
6. Kiểm thử tiếp `prompts/get` và `resources/read` với giá trị nhận được.
7. Kiểm tra quyền truy cập và giới hạn gợi ý trong hệ thống nhiều tenant.
8. Chạy trường hợp client cũ/server mới và client mới/server cũ nếu sản phẩm hỗ trợ nhiều dòng.

**Đặc biệt:** thay đổi `@McpComplete` không nên âm thầm làm tên tham số prompt hoặc biến URI template thay đổi. Ví dụ đổi `docId` thành `documentId` là thay đổi hợp đồng, có thể phá vỡ client đang gọi `completion/complete` với `argument.name=docId`.

## 14. Bài thực hành

**Bối cảnh:** Xây dựng Spring AI MCP Server phục vụ tài liệu hỗ trợ. Server công bố:

- Prompt `review-document` với `docId` và `language`.
- Resource template `kb://documents/{docId}`.
- Hai completion handler `@McpComplete(prompt = "review-document")` và `@McpComplete(uri = "kb://documents/{docId}")`.

**Yêu cầu thực hiện:**

1. Tạo bean `@Component` đăng ký `@McpPrompt` và `@McpResource` với tên/template nhất quán.
2. Tạo handler `@McpComplete` cho prompt; phân nhánh theo `argument.name()` để gợi ý `docId` và `language`.
3. Tạo handler `@McpComplete` cho biến resource URI template `docId`.
4. Lọc các mã tài liệu theo prefix, sắp xếp ổn định, giới hạn tối đa 10 gợi ý.
5. Kiểm tra capability completion theo giao thức đã chọn. Nếu chạy modern, dùng đúng discovery/contract của phiên bản đó.
6. Dùng MCP Client gửi `completion/complete` cho prompt và template, thử prefix `gui`, prefix rỗng, tên argument sai và URI sai.
7. Chọn gợi ý rồi gọi `prompts/get`, `resources/read`, xác nhận hai thao tác vẫn xác thực/validate giá trị.
8. Thêm tài liệu chỉ dành cho một tenant, đảm bảo caller khác không nhìn thấy ID trong completion và không đọc được nội dung.
9. Kiểm tra fallback cho client/server không hỗ trợ completion và thử sau khi nâng dependency.

**Tiêu chí hoàn thành:** server công bố completion theo capability đúng; mọi handler liên kết với prompt/template đã đăng ký; gợi ý giới hạn và không lộ tài liệu trái quyền; client có đường nhập thủ công khi không hỗ trợ; prompt/resource thật vẫn kiểm tra input và quyền độc lập.

## 15. Câu hỏi tự kiểm tra

**1. `@McpComplete` có sinh câu trả lời từ LLM không?**  
Không. Nó gợi ý giá trị đầu vào cho tham số prompt hoặc biến resource URI template, không thay thế `ChatClient` hay model provider.

**2. Khi dùng `@McpComplete(prompt = "review-document")`, tên `review-document` phải khớp gì?**  
Phải khớp tên prompt mà server đã công bố, thường qua `@McpPrompt(name = "review-document")`.

**3. Với template `kb://documents/{docId}`, `ref.uri` trong completion request nên là gì?**  
Là `kb://documents/{docId}` — chuỗi template, không phải URI đã thay biến bằng giá trị cụ thể.

**4. Muốn gợi ý hai trường `docId` và `language`, làm thế nào phân biệt?**  
Dùng `CompleteRequest.CompleteArgument` để đọc `argument.name()`, rồi áp dụng danh sách/lọc phù hợp từng trường.

**5. `completion.values` có thể thay `resources/read` không?**  
Không. Gợi ý chỉ trả các chuỗi giá trị, client phải tạo URI hoàn chỉnh rồi gọi `resources/read` để lấy nội dung.

**6. Vì sao completion cần kiểm tra quyền?**  
Vì danh sách gợi ý có thể tiết lộ tên tài liệu, repository, tenant hoặc mã nội bộ ngay cả khi thao tác đọc resource thực tế bị từ chối.

**7. Có thể coi `context.arguments` là chứng cứ danh tính không?**  
Không. Nó do client gửi; phải lấy danh tính/quyền từ ngữ cảnh xác thực tin cậy.

**8. Vì sao cần kiểm tra API theo phiên bản?**  
Vì package annotation, callback signature, cách đăng ký, cách discovery và quy tắc liên kết với prompt/template có thể khác giữa Spring AI/MCP SDK và các phiên bản protocol.

## Tài liệu đối chiếu

- Spring AI Reference — MCP Server Annotations: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-server.html
- Spring AI Reference — MCP Annotations Overview: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-overview.html
- Spring AI Reference — Upgrade Notes: https://docs.spring.io/spring-ai/reference/upgrade-notes.html
- MCP Specification 2025-06-18 — Schema và `completion/complete`: https://modelcontextprotocol.io/specification/2025-06-18/server/utilities/completion

Những tài liệu này phục vụ đối chiếu theo dòng phát hành; API và đặc tả có thể thay đổi. Luôn kiểm tra phiên bản thư viện và protocol thực tế trước khi dùng mã nguồn minh họa.

## Ghi nhớ

`@McpComplete` trong Spring AI cung cấp **gợi ý tham số prompt** bằng thuộc tính `prompt` hoặc **gợi ý biến resource URI template** bằng thuộc tính `uri`; **không đặt cả hai trên cùng một handler**. Khi client gửi `completion/complete`, server trả danh sách `completion.values` phù hợp tiền tố và tham số được yêu cầu. Sau khi chọn giá trị, client vẫn phải gọi `prompts/get` hoặc `resources/read`, và ứng dụng chỉ đưa nội dung đã kiểm tra vào `ChatClient` khi cần. Kiểm tra capability, tên prompt/template, giới hạn kết quả, phân quyền và API của phiên bản Spring AI/MCP SDK là điều kiện để completion hoạt động đúng và an toàn.
