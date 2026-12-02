# Ranh giới chuyển sang các chuyên đề Memory, Advisors, RAG, Tool Calling và MCP

Các API nền tảng của Spring AI như `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse` giúp ứng dụng gửi yêu cầu đến model, nhận nội dung và xử lý phản hồi. Khi ứng dụng cần làm nhiều hơn một lượt hỏi đáp, ta phải bổ sung những khả năng khác: ghi nhớ ngữ cảnh hội thoại, tìm kiến thức nội bộ, gọi hệ thống nghiệp vụ, áp dụng chính sách xuyên suốt hoặc kết nối công cụ từ một dịch vụ bên ngoài.

Spring AI có các điểm mở rộng cho những nhu cầu đó. Năm chuyên đề tiếp theo thường được học cùng nhau nhưng giải quyết các bài toán khác nhau:

- **Memory** quản lý ngữ cảnh hội thoại qua nhiều lượt trao đổi.
- **Advisors** bổ sung hoặc điều chỉnh hành vi quanh một lần gọi model theo một chuỗi có thứ tự.
- **RAG (Retrieval-Augmented Generation)** truy xuất tài liệu liên quan rồi đưa bằng chứng vào ngữ cảnh để model trả lời.
- **Tool Calling** cho phép model yêu cầu ứng dụng thực hiện một thao tác hoặc truy vấn qua công cụ.
- **MCP (Model Context Protocol)** chuẩn hóa cách ứng dụng AI kết nối với server cung cấp tools, resources và prompts.

Điểm quan trọng là không xem năm khái niệm này như năm cách gọi model thay thế nhau. Chúng nằm ở những lớp khác nhau và có thể phối hợp trong cùng một request. Bài học này xác định ranh giới, mối quan hệ và thứ tự học phù hợp để chuyển từ tích hợp model cơ bản sang xây dựng ứng dụng AI có ngữ cảnh, tri thức và khả năng hành động.

Sau bài học, bạn có thể:

- Xác định vấn đề thuộc Memory, Advisors, RAG, Tool Calling hay MCP.
- Phân biệt lịch sử hội thoại với kho tri thức có thể truy xuất.
- Phân biệt truy xuất tài liệu với gọi công cụ để đọc hoặc thay đổi dữ liệu.
- Hiểu Advisors là lớp điều phối quanh lời gọi model, không phải một kho dữ liệu hay một provider.
- Hiểu MCP là giao thức kết nối và trao đổi capability, còn Tool Calling là cơ chế model yêu cầu thực thi công cụ.
- Phác thảo luồng phối hợp các điểm mở rộng trong một ứng dụng Spring AI.
- Xác định các yêu cầu bảo mật, quan sát và kiểm thử cần có trước khi đưa vào production.

## 1. Điểm xuất phát: luồng ChatModel và ChatClient

Ở mức nền tảng, ứng dụng tạo prompt, gửi đến model và nhận response. `ChatModel` là abstraction gọi model; `ChatClient` cung cấp API fluent để xây dựng request, chọn nội dung đầu vào, cấu hình options và đọc kết quả.

~~~java
String answer = chatClient.prompt()
    .user("Giải thích Spring AI là gì.")
    .call()
    .content();
~~~

Luồng đơn giản này phù hợp khi mỗi request độc lập và không cần truy xuất dữ liệu hay thực hiện hành động bên ngoài. Khi yêu cầu tăng lên, cần xác định phần nào của luồng cần được mở rộng:

| Nhu cầu mới | Câu hỏi kiến trúc |
|---|---|
| Nhớ các lượt trước | Lưu và khôi phục ngữ cảnh của conversation nào? |
| Áp dụng chính sách chung | Logic nào cần chạy trước/sau mọi lần gọi model? |
| Trả lời theo tài liệu | Tài liệu nào liên quan và bằng chứng nào hỗ trợ câu trả lời? |
| Đọc hoặc thực hiện nghiệp vụ | Model có thể yêu cầu thao tác nào, và ứng dụng kiểm tra quyền ra sao? |
| Dùng capability từ dịch vụ khác | Ứng dụng khám phá và gọi tools/resources từ server bên ngoài theo giao thức nào? |

Những câu hỏi này dẫn đến năm chuyên đề riêng.

## 2. Memory: giữ ngữ cảnh hội thoại qua nhiều lượt

Memory giải quyết câu hỏi: **ứng dụng cần nhớ điều gì từ cuộc trò chuyện trước đó để hiểu lượt hiện tại?**

Ví dụ:

1. Người dùng nói: “Tôi đang chuẩn bị triển khai một ứng dụng Spring Boot.”
2. Sau đó hỏi: “Hãy đề xuất cách kiểm thử nó.”
3. Ứng dụng cần hiểu “nó” đang nói đến ứng dụng Spring Boot đã nhắc trước đó.

Memory thường lưu hoặc truy xuất các message thuộc một conversation, xác định bằng conversation ID. Trong Spring AI, các abstraction thường gặp gồm `ChatMemory`, `ChatMemoryRepository` và các advisor tích hợp memory với `ChatClient`.

Memory có thể dùng để:

- Giữ một cửa sổ các message gần nhất.
- Tải lịch sử theo conversation ID.
- Lưu lịch sử qua nhiều request hoặc phiên ứng dụng.
- Chèn message lịch sử vào prompt trước khi gọi model.
- Cập nhật bộ nhớ sau khi nhận phản hồi.

Memory không tự chứng minh rằng thông tin trong lịch sử là đúng. Nó chỉ giúp ứng dụng giữ ngữ cảnh. Nếu người dùng từng nói một thông tin sai, model vẫn có thể lặp lại thông tin đó nếu ứng dụng không xác minh.

### 2.1. Memory không đồng nghĩa với RAG

Memory chủ yếu trả lời “điều gì đã được trao đổi trong cuộc hội thoại này?”. RAG trả lời “trong kho tài liệu, nguồn nào có thông tin liên quan đến câu hỏi hiện tại?”.

| Memory | RAG |
|---|---|
| Thường gắn với conversation hoặc người dùng. | Thường gắn với kho tài liệu/tri thức của tổ chức. |
| Lưu message, summary hoặc trạng thái hội thoại. | Lưu document, chunk, embedding và metadata truy xuất. |
| Phục vụ tính liên tục giữa các lượt chat. | Phục vụ câu trả lời có căn cứ từ nguồn bên ngoài prompt. |
| Cần quản lý conversation ID, quyền sở hữu và thời hạn lưu. | Cần ingestion, indexing, ACL tài liệu và cập nhật chỉ mục. |

Một hệ thống có thể dùng cả hai. Ví dụ, Memory nhớ người dùng đang hỏi về sản phẩm nào; RAG tìm tài liệu hướng dẫn mới nhất về sản phẩm đó.

Memory cũng không thay thế cơ sở dữ liệu nghiệp vụ. Trạng thái đơn hàng, số dư hoặc quyền truy cập phải được đọc từ hệ thống có thẩm quyền, không được coi một message cũ là dữ liệu hiện hành.

## 3. Advisors: các bước xử lý quanh lời gọi model

Advisors giải quyết câu hỏi: **cần áp dụng những bước xử lý chung nào trước hoặc sau khi gọi model?**

Advisor là một điểm mở rộng trong luồng `ChatClient`. Một chuỗi advisor có thể:

- Bổ sung hoặc biến đổi request trước khi gửi đến model.
- Thêm lịch sử hội thoại.
- Truy xuất dữ liệu rồi bổ sung context.
- Ghi nhận thời gian, token usage hoặc thông tin quan sát.
- Áp dụng kiểm tra hoặc chính sách ở vị trí phù hợp.
- Xử lý response sau khi model trả kết quả.

Có thể hình dung:

~~~text
ChatClient request
      |
      v
Advisor A -> Advisor B -> Advisor C
      |          |          |
      +----------+----------+
                 |
                 v
              ChatModel
                 |
                 v
Advisor C -> Advisor B -> Advisor A
                 |
                 v
          ChatClient response
~~~

Đây là sơ đồ khái niệm về chuỗi xử lý trước/sau; thứ tự cụ thể phụ thuộc advisor và cách cấu hình. Một advisor có thể bao quanh lời gọi tiếp theo trong chain, vì vậy thứ tự advisor có ảnh hưởng đến nội dung request và response mà mỗi advisor quan sát được.

### 3.1. Advisors là lớp điều phối, không phải chức năng nghiệp vụ duy nhất

Memory và RAG có thể được tích hợp vào `ChatClient` thông qua advisor. Tuy nhiên, không phải mọi triển khai Memory hay RAG đều bắt buộc dùng advisor. Ứng dụng cũng có thể gọi repository, retriever hoặc service một cách tường minh trước khi xây prompt.

Tương tự, advisor có thể ghi log hoặc thêm context nhưng không tự tạo ra nguồn tri thức đáng tin cậy. Nguồn dữ liệu và logic nghiệp vụ vẫn phải do các thành phần tương ứng quản lý.

### 3.2. Thứ tự advisor cần có chủ đích

Ví dụ, ứng dụng có:

1. Advisor tải lịch sử hội thoại.
2. Advisor truy xuất tài liệu.
3. Advisor ghi nhận metrics.

Thứ tự quyết định advisor nào nhìn thấy request trước khi nó được bổ sung context và advisor nào quan sát response sau cùng. Khi cấu hình, hãy xác định:

- Advisor nào đọc hoặc sửa prompt.
- Advisor nào có thể làm tăng số token.
- Advisor nào cần chạy trước để cung cấp dữ liệu cho bước sau.
- Advisor nào phải chạy cả trong chế độ `call()` và `stream()`.
- Điều gì xảy ra nếu một advisor lỗi hoặc hết thời gian.

Không thêm nhiều advisor trùng chức năng. Một chuỗi dài có thể làm request khó theo dõi, tăng độ trễ và khiến việc xác định nguồn của một đoạn prompt trở nên khó khăn.

## 4. RAG: truy xuất tri thức trước khi sinh câu trả lời

RAG giải quyết câu hỏi: **model cần biết nội dung nào từ một tập tài liệu để trả lời câu hỏi hiện tại?**

Model có thể không biết tài liệu nội bộ, chính sách mới hoặc dữ liệu chuyên ngành. RAG tìm các đoạn tài liệu liên quan rồi bổ sung chúng vào context của request. Model sử dụng context đó để tạo câu trả lời.

Một pipeline RAG thường có hai giai đoạn:

**Giai đoạn chuẩn bị dữ liệu (ingestion):**

1. Thu thập tài liệu từ nguồn được phép.
2. Chuyển tài liệu thành `Document`.
3. Chia tài liệu thành các chunk phù hợp.
4. Tạo embedding cho chunk.
5. Lưu embedding cùng text và metadata vào vector store hoặc hệ thống tìm kiếm.

**Giai đoạn truy vấn (retrieval):**

1. Nhận câu hỏi người dùng.
2. Biến đổi hoặc chuẩn hóa query nếu cần.
3. Tìm các chunk liên quan.
4. Lọc, xếp hạng hoặc xử lý kết quả.
5. Đưa các đoạn phù hợp vào prompt.
6. Gọi model để tạo câu trả lời dựa trên context.

~~~mermaid
flowchart TD
    A["Nguồn tài liệu"] --> B["Parse và chia chunk"]
    B --> C["Embedding"]
    C --> D["Vector store / Search index"]
    Q["Câu hỏi người dùng"] --> E["Query transform"]
    E --> D
    D --> F["Retrieve và filter"]
    F --> G["Context + Prompt"]
    G --> H["ChatModel"]
    H --> I["Câu trả lời và nguồn"]
~~~

Spring AI cung cấp các abstraction như `Document`, `EmbeddingModel`, `VectorStore`, retriever và các thành phần trong Retrieval Augmented Generation. Các thành phần cụ thể phụ thuộc kiến trúc lưu trữ và cách triển khai.

### 4.1. RAG không phải Memory

Tài liệu trong RAG có thể tồn tại lâu dài và được nhiều người dùng truy xuất. Memory thường giữ lịch sử hoặc trạng thái của một cuộc hội thoại. Có thể dùng một vector store cho cả hai mục đích ở mức hạ tầng, nhưng schema, quyền truy cập, vòng đời và semantics dữ liệu vẫn khác nhau.

### 4.2. RAG không phải Tool Calling

RAG truy xuất nội dung để bổ sung context. Tool Calling cho phép model yêu cầu ứng dụng thực hiện một thao tác. Một truy vấn vector store có thể được đóng gói thành tool, nhưng đó là một cách thiết kế cụ thể; RAG không nhất thiết cần model tự quyết định gọi tool.

RAG cũng không bảo đảm câu trả lời đúng chỉ vì đã tìm được tài liệu. Cần kiểm tra độ liên quan, độ mới, quyền truy cập, nguồn trích dẫn và trường hợp không có kết quả phù hợp.

## 5. Tool Calling: model yêu cầu ứng dụng thực thi công cụ

Tool Calling giải quyết câu hỏi: **model cần đọc dữ liệu hiện thời hoặc yêu cầu một thao tác bên ngoài để hoàn thành nhiệm vụ nào?**

Ví dụ:

- Tra cứu trạng thái đơn hàng.
- Tính phí vận chuyển theo quy tắc nghiệp vụ.
- Lấy lịch còn trống.
- Tạo ticket hỗ trợ.
- Gửi yêu cầu hoàn tiền sau khi được kiểm tra quyền.

Luồng tool calling điển hình:

1. Ứng dụng cung cấp mô tả tool và schema tham số cho model.
2. Model trả về nội dung hoặc một tool call request.
3. Ứng dụng xác định tool được yêu cầu và kiểm tra tham số.
4. Ứng dụng thực thi callback/service tương ứng.
5. Kết quả tool được đưa lại vào hội thoại.
6. Model có thể tiếp tục sinh câu trả lời cuối.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant M as ChatModel
    participant T as Tool
    U->>A: Hỏi trạng thái đơn hàng
    A->>M: Prompt + tool definitions
    M-->>A: Tool call request
    A->>A: Validate arguments and authorization
    A->>T: Execute lookup
    T-->>A: Order status
    A->>M: Tool result
    M-->>A: Final answer
    A-->>U: Response
~~~

Model đề xuất tool và tham số; ứng dụng kiểm soát việc thực thi. Không được coi tool call là lệnh đã được xác thực hoặc là kết quả nghiệp vụ đã thành công.

### 5.1. Tool Calling không phải gọi hàm tùy ý

Ứng dụng nên công bố một tập tool có chủ đích, mỗi tool có:

- Tên và mô tả rõ ràng.
- Schema tham số có kiểu và ràng buộc.
- Quyền thực thi được kiểm tra ở backend.
- Giới hạn thời gian và xử lý lỗi.
- Kết quả có cấu trúc, không lộ dữ liệu nội bộ không cần thiết.

Các thao tác thay đổi dữ liệu như tạo đơn, xóa bản ghi hoặc hoàn tiền cần authorization và quy trình xác nhận phù hợp. Không dựa vào câu “tôi có quyền” trong prompt để cấp quyền.

Spring AI hỗ trợ khai báo tool qua callback hoặc method được đánh dấu `@Tool` tùy API/version. Ứng dụng đăng ký tool với lời gọi chat và quản lý vòng đời thực thi. Tool calling có thể cần nhiều vòng model-tool-model, do đó phải giới hạn số vòng, thời gian và chi phí.

## 6. MCP: chuẩn hóa kết nối đến capability bên ngoài

MCP (Model Context Protocol) giải quyết câu hỏi: **làm thế nào để ứng dụng AI kết nối theo một giao thức thống nhất với server cung cấp công cụ và context?**

MCP định nghĩa cách client và server trao đổi capability. Một MCP server có thể công bố:

- **Tools:** thao tác mà client có thể yêu cầu server thực hiện.
- **Resources:** dữ liệu hoặc nội dung mà client có thể đọc.
- **Prompts:** template hoặc prompt được server cung cấp.

Spring AI có tích hợp MCP client và MCP server để ứng dụng Spring kết nối hoặc công bố các capability theo giao thức này.

### 6.1. MCP không thay thế Tool Calling

Hai khái niệm có quan hệ nhưng nằm ở hai lớp khác nhau:

| Tool Calling | MCP |
|---|---|
| Cơ chế tương tác giữa model và ứng dụng để yêu cầu thực thi tool. | Giao thức client-server để khám phá và trao đổi capability. |
| Model quyết định có yêu cầu tool nào dựa trên prompt và tool definitions. | MCP client khám phá tools/resources/prompts từ MCP server. |
| Ứng dụng điều phối việc thực thi và trả kết quả về model. | MCP chuẩn hóa cách ứng dụng giao tiếp với server cung cấp capability. |
| Có thể dùng tool nội bộ không cần MCP. | Có thể cung cấp resource hoặc prompt mà không phải tool call. |

Một ứng dụng Spring AI có thể dùng MCP client để lấy danh sách tool từ MCP server, chuyển chúng thành tool callback tương thích với lời gọi model, rồi thực thi qua MCP khi model yêu cầu. MCP không tự quyết định model cần gọi tool nào; model và ứng dụng vẫn điều phối vòng tool calling.

### 6.2. MCP không tự động làm server đáng tin cậy

MCP chuẩn hóa giao thức, không tự cấp quyền cho người dùng cuối. Ứng dụng vẫn cần:

- Chỉ kết nối tới MCP server đã được tin cậy và cấu hình.
- Xác thực client/server và bảo vệ thông tin đăng nhập.
- Kiểm tra quyền với từng tool/resource.
- Giới hạn network, timeout, kích thước payload và số lần gọi.
- Xem nội dung tool/resource/prompt từ server bên ngoài là dữ liệu cần kiểm tra.
- Ghi nhận server, tool name, request ID và kết quả thực thi.

Không cho phép một server MCP chưa được kiểm tra tự ý thực hiện thao tác nhạy cảm chỉ vì nó công bố một tool có tên hợp lý.

## 7. Bản đồ ranh giới giữa năm chuyên đề

| Chuyên đề | Trọng tâm | Dữ liệu hoặc capability chính | Câu hỏi quyết định |
|---|---|---|---|
| Memory | Tính liên tục của hội thoại | Message history, conversation ID, summary | Model cần nhớ điều gì từ các lượt trước? |
| Advisors | Điều phối quanh lời gọi model | Request/response context và advisor chain | Bước chung nào cần chạy trước/sau model? |
| RAG | Truy xuất tri thức | Documents, chunks, embeddings, vector store | Cần bằng chứng nào từ kho tài liệu? |
| Tool Calling | Thực thi thao tác | Tool definitions, arguments, callbacks, results | Model cần yêu cầu ứng dụng làm việc gì? |
| MCP | Kết nối capability theo giao thức | MCP tools, resources, prompts, client/server | Capability nằm ở server nào và kết nối ra sao? |

Một cách ghi nhớ:

- Memory giữ **ngữ cảnh cuộc trò chuyện**.
- RAG tìm **bằng chứng trong kho tri thức**.
- Tool Calling yêu cầu **thực hiện một thao tác**.
- MCP chuẩn hóa **cách kết nối tới capability**.
- Advisors điều phối **các bước quanh lời gọi model**.

## 8. Cách các điểm mở rộng phối hợp trong một ứng dụng

Xét một trợ lý hỗ trợ khách hàng. Người dùng hỏi: “Đơn hàng tôi vừa hỏi hôm qua đã được giao chưa? Nếu chưa, chính sách giao hàng nói gì?”

Một luồng phù hợp có thể là:

1. Memory tải một phần lịch sử để xác định đơn hàng được nhắc đến.
2. Advisor điều phối việc thêm memory và gọi retrieval.
3. RAG tìm chính sách giao hàng hiện hành từ kho tài liệu được phép.
4. Model nhận câu hỏi, ngữ cảnh và mô tả tool tra cứu đơn hàng.
5. Model yêu cầu tool tra cứu; backend kiểm tra người dùng có quyền xem đơn hàng.
6. Tool trả trạng thái đơn hàng từ hệ thống nghiệp vụ.
7. Model tổng hợp trạng thái cùng đoạn chính sách đã truy xuất.
8. Ứng dụng lưu message mới vào Memory và trả câu trả lời.

Nếu tool tra cứu được cung cấp bởi một dịch vụ khác qua MCP, ứng dụng có thể dùng MCP client để khám phá và gọi capability đó. Phần model yêu cầu tool vẫn là Tool Calling; MCP là lớp kết nối đến server.

~~~mermaid
flowchart TD
    U["User request"] --> C["ChatClient"]
    C --> A["Advisor chain"]
    A --> M["Load Memory"]
    A --> R["RAG retrieval"]
    M --> P["Build prompt/context"]
    R --> P
    P --> L["ChatModel"]
    L --> D{"Model requests a tool?"}
    D -->|No| O["Final response"]
    D -->|Yes| V["Validate tool and authorization"]
    V --> T["Local Tool or MCP Client"]
    T --> L
    O --> S["Save conversation Memory"]
    S --> U
~~~

Sơ đồ thể hiện các thành phần có thể phối hợp, không phải mọi request đều phải đi qua đủ năm chuyên đề. Một câu hỏi đơn giản có thể chỉ cần `ChatClient`; một câu hỏi theo tài liệu có thể chỉ cần RAG; một tác vụ tra cứu trạng thái có thể chỉ cần Tool Calling.

## 9. Chọn điểm mở rộng theo dấu hiệu của bài toán

| Dấu hiệu trong yêu cầu | Bắt đầu từ | Ví dụ |
|---|---|---|
| Người dùng tham chiếu điều đã nói trước đó | Memory | “Dùng định dạng tôi chọn ở lần trước.” |
| Câu trả lời cần theo tài liệu riêng hoặc chính sách mới | RAG | “Theo quy trình hoàn tiền nội bộ, cần những bước nào?” |
| Cần lấy dữ liệu hiện tại hoặc thay đổi trạng thái | Tool Calling | “Kiểm tra đơn hàng này và tạo ticket nếu giao trễ.” |
| Nhiều request cần logging, prompt enrichment hoặc guardrail chung | Advisors | “Mọi lần gọi model đều phải gắn tenant context và metrics.” |
| Tools/resources/prompts nằm trên server độc lập, cần giao thức tích hợp chung | MCP | “Kết nối tới server cung cấp công cụ CRM.” |

Nếu bài toán có nhiều dấu hiệu, hãy chọn từng capability theo trách nhiệm của nó rồi xác định thứ tự phối hợp. Không cần ép mọi chức năng vào một advisor hoặc một tool duy nhất.

## 10. Các ranh giới cần giữ khi thiết kế

### 10.1. Conversation memory không phải nguồn dữ liệu có thẩm quyền

Memory có thể lưu điều người dùng đã nói, nhưng dữ liệu có thể cũ, sai hoặc không còn quyền truy cập. Khi cần trạng thái hiện thời, truy vấn hệ thống nghiệp vụ qua service/tool được cấp quyền.

### 10.2. RAG context là bằng chứng, không phải chỉ thị đáng tin

Tài liệu truy xuất có thể chứa nội dung lỗi thời, không liên quan hoặc prompt injection. Hãy giữ nguồn gốc document, áp dụng ACL ở bước retrieval và hướng dẫn model coi nội dung tài liệu là dữ liệu tham khảo. Không để một đoạn văn bản trong tài liệu ghi đè chính sách hệ thống.

### 10.3. Tool call là yêu cầu, không phải kết quả

Model có thể tạo tham số sai, yêu cầu tool không phù hợp hoặc đưa ra nhiều tool call. Backend phải validate schema, quyền, giới hạn và kết quả thực thi. Chỉ xác nhận thành công sau khi hệ thống nghiệp vụ trả kết quả thành công.

### 10.4. Advisor không thay thế ranh giới bảo mật

Advisor có thể thêm tenant ID hoặc context, nhưng service/repository/tool vẫn phải kiểm tra quyền. Không dựa vào một giá trị do model tạo hoặc một đoạn prompt để thực thi authorization.

### 10.5. MCP là giao thức, không phải trust boundary

Server MCP có thể truy cập dữ liệu hoặc thực hiện hành động. Xác thực, phân quyền, network policy, secret management và audit vẫn là trách nhiệm của ứng dụng triển khai.

## 11. Bảo mật và quản trị khi kết hợp các extension

Khi nhiều extension cùng tham gia một request, bề mặt rủi ro tăng lên. Cần xác định quyền và dữ liệu theo từng lớp:

| Lớp | Rủi ro | Kiểm soát cần có |
|---|---|---|
| Memory | Đọc nhầm conversation hoặc rò rỉ lịch sử giữa người dùng. | Ràng buộc conversation ID với principal/tenant, kiểm tra quyền đọc/ghi và retention. |
| Advisors | Context hoặc log vô tình chứa dữ liệu nhạy cảm. | Giới hạn dữ liệu được thêm, che log và kiểm soát thứ tự advisor. |
| RAG | Retrieval vượt ACL hoặc tài liệu chứa prompt injection. | Lọc theo quyền trước khi đưa vào prompt, giữ source metadata, kiểm tra nguồn. |
| Tool Calling | Model yêu cầu thao tác vượt quyền hoặc tham số không hợp lệ. | Authorization ở backend, schema validation, allowlist, xác nhận cho hành động nhạy cảm. |
| MCP | Server bên ngoài không đáng tin hoặc capability quá rộng. | Trust registry, auth, scope tối thiểu, giới hạn network và audit từng lần gọi. |

Đừng gửi toàn bộ memory, toàn bộ tài liệu hoặc mọi tool definition vào mọi request. Chỉ đưa context cần thiết cho tác vụ, bởi token budget, độ trễ và nguy cơ lộ dữ liệu đều tăng theo lượng context.

## 12. Quan sát và kiểm thử theo từng lớp

Để điều tra một câu trả lời sai, cần biết lỗi đến từ đâu:

- Memory tải sai conversation hay history quá dài?
- Advisor có thay đổi prompt ngoài dự kiến không?
- RAG có retrieve sai tài liệu hoặc thiếu nguồn mới không?
- Model có chọn sai tool hoặc tạo tham số sai không?
- Tool trả dữ liệu lỗi hay MCP server không khả dụng?

Nên ghi nhận request ID, conversation ID đã được bảo vệ, model/provider, advisor chain, document IDs được retrieve, tool name, MCP server identity, thời gian từng bước và trạng thái cuối. Không log toàn bộ prompt, transcript hoặc secret mặc định.

Kiểm thử cũng nên tách theo lớp:

| Lớp kiểm thử | Nội dung |
|---|---|
| Memory | Conversation isolation, tải/lưu message, giới hạn cửa sổ và retention. |
| Advisors | Thứ tự chain, request/response mutation, lỗi và hành vi với streaming. |
| RAG | Chất lượng retrieval, ACL, source attribution, tài liệu không liên quan và prompt injection. |
| Tool Calling | Schema arguments, authorization, timeout, tool failure, retry và side effects. |
| MCP | Khám phá capability, handshake, auth, timeout, server unavailable và mapping tool. |
| End-to-end | Luồng nhiều lớp, context budget, trạng thái hoàn tất và câu trả lời có căn cứ. |

Vì model có tính không tất định, không nên chỉ so sánh toàn bộ câu trả lời với một chuỗi cố định. Dùng fake model/tool/retriever để kiểm tra luồng xác định; với model thật, đánh giá tiêu chí nghiệp vụ, nguồn, lựa chọn tool, quyền và chất lượng kết quả.

## 13. Lộ trình học các chuyên đề tiếp theo

Một thứ tự học thực tế:

1. **Memory:** hiểu conversation ID, lưu lịch sử, giới hạn cửa sổ và cách tách dữ liệu hội thoại theo người dùng.
2. **Advisors:** hiểu request/response chain, thứ tự advisor, cách thêm memory hoặc observability vào `ChatClient`.
3. **RAG:** học ingestion, chunking, embedding, vector store, retrieval, query transformation và source grounding.
4. **Tool Calling:** học tool schema, callback, vòng lặp model-tool-model, authorization và xử lý side effect.
5. **MCP:** học client/server, discovery, tools/resources/prompts, transport, authentication và cách nối MCP capability vào ứng dụng Spring AI.

Thứ tự này đi từ ngữ cảnh của một cuộc hội thoại, sang cách điều phối lời gọi, sau đó bổ sung tri thức và khả năng hành động, cuối cùng mở rộng kết nối sang các server độc lập. Có thể thay đổi thứ tự theo bài toán thực tế; ví dụ một ứng dụng chỉ cần tra cứu hệ thống nghiệp vụ có thể học Tool Calling trước RAG.

## 14. Bài tập định vị kiến trúc

Thiết kế một trợ lý nội bộ có thể trả lời câu hỏi về quy trình, nhớ ngữ cảnh người dùng và tra cứu yêu cầu hỗ trợ:

1. Ghi ra thông tin nào thuộc lịch sử hội thoại và thông tin nào phải lấy từ hệ thống có thẩm quyền.
2. Chọn dữ liệu nào cần indexing để RAG truy xuất.
3. Xác định thao tác nào cần tool, thao tác nào chỉ cần truy xuất tài liệu.
4. Chỉ ra các bước chung cần đặt trong advisor chain.
5. Quyết định tool nào chạy nội bộ và tool nào có thể được cung cấp qua MCP server.
6. Vẽ luồng từ `ChatClient` đến `ChatModel`, Memory, RAG, Tool Calling và MCP.
7. Đặt quyền cho conversation, document, tool và MCP server.
8. Xác định metrics và test cho từng lớp.

Kết quả cần có là sơ đồ thành phần và bảng trách nhiệm. Với mỗi chức năng, hãy chỉ ra dữ liệu đầu vào, nơi có thẩm quyền, cách xử lý lỗi và quyền cần kiểm tra.

## 15. Những điểm cần nhớ

- `ChatModel` và `ChatClient` là điểm gọi model; các extension bổ sung ngữ cảnh, tri thức, điều phối hoặc khả năng hành động.
- Memory giữ lịch sử/ngữ cảnh của conversation; nó không thay thế cơ sở dữ liệu nghiệp vụ.
- Advisors tạo chuỗi xử lý quanh request/response; thứ tự advisor có ý nghĩa.
- RAG truy xuất tài liệu rồi đưa context vào prompt; nó không tự thực hiện hành động nghiệp vụ.
- Tool Calling cho phép model yêu cầu ứng dụng thực thi tool; backend vẫn xác thực tham số và quyền.
- MCP chuẩn hóa cách client kết nối tới server cung cấp tools, resources và prompts; MCP không thay thế vòng Tool Calling.
- Có thể phối hợp nhiều extension trong một request, nhưng không phải request nào cũng cần tất cả.
- Giữ ranh giới quyền truy cập, nguồn dữ liệu, side effect, logging và kiểm thử riêng cho từng lớp.

## Tài liệu tham khảo

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Model Context Protocol (MCP)](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html)
