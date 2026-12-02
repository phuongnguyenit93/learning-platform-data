# Phân biệt chính sách tự xây dựng với tính năng có sẵn theo phiên bản trong quản lý ngân sách ngữ cảnh Spring AI

## 1. Vì sao cần phân biệt “đã bật memory” với “đã kiểm soát ngân sách ngữ cảnh”?

Một chatbot học Spring AI có thể sử dụng `MessageChatMemoryAdvisor` để đưa lịch sử hội thoại vào prompt. Sau vài ngày, nhóm phát triển thêm `VectorStoreChatMemoryAdvisor` hoặc một Advisor truy hồi tài liệu từ Vector Store. Lúc đó request gửi mô hình có thể gồm:

- Chỉ dẫn hệ thống và các quy tắc nghiệp vụ.
- Lịch sử user/assistant còn trong `ChatMemory`.
- Câu hỏi mới của người dùng.
- Những ký ức ngữ nghĩa hoặc đoạn tài liệu RAG được truy hồi.
- Định nghĩa công cụ và thông điệp tool nếu model sử dụng tool calling.
- Overhead định dạng, metadata hoặc nội dung đa phương thức.

Người lập trình đã đặt `maxMessages(20)` và `topK(5)`, nhưng model vẫn báo vượt giới hạn ngữ cảnh. Điều này không mâu thuẫn: **20 message không đồng nghĩa 20 × một lượng token cố định**, và **năm kết quả tìm kiếm không đồng nghĩa năm đoạn văn bản ngắn**.

Đề bài **“Phân biệt chính sách tự xây dựng với tính năng có sẵn theo phiên bản”** thuộc chương **Ngân sách ngữ cảnh** của module **SPRING_AI_MEMORY_ADVISORS**. Module nghiên cứu quản lý ngữ cảnh bằng `ChatMemory`, `ChatMemoryRepository` và Advisor gắn với `ChatClient`, thực hành lưu/truy xuất message, giới hạn cửa sổ, truy hồi bộ nhớ ngữ nghĩa bằng Vector Store, đồng thời kiểm soát quyền riêng tư, chi phí và tính nhất quán.

Mục tiêu của bài không phải tạo một công thức cắt token cứng cho mọi model. Thay vào đó, bạn sẽ biết **tính năng nào framework/provider đã cung cấp**, **những bảo đảm nào chưa có**, và **chính sách nào ứng dụng phải tự thiết kế**.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt `maxMessages`, `topK`, chunk size, output token limit và tổng context window.
2. Lập bảng phân bổ token cho system, memory, câu hỏi mới, RAG, tools, output và phần dự phòng.
3. Biết cách kiểm tra tính năng thật trên phiên bản Spring AI/model/provider đang dùng.
4. Chọn giữa cắt cửa sổ, chọn lượt gần đây, tóm tắt, truy hồi ngữ nghĩa và chia nhỏ công việc.
5. Viết một lớp chính sách độc lập để lựa chọn ngữ cảnh theo ngân sách **mà không giả định có sẵn một Advisor tự động làm mọi việc**.
6. Đánh giá tác động của việc cắt context đến tính đúng đắn, quyền riêng tư, chi phí và khả năng tái hiện.
7. Thiết kế kiểm thử với message dài, tool calls, streaming, lỗi ước lượng token và thay đổi model.

## 2. “Ngữ cảnh” nào đang được tính?

Trong một lượt gọi ChatModel, *context* là dữ liệu đầu vào thực tế mà provider nhận và xử lý cùng với phần đầu ra dự kiến. Các nhà cung cấp có thể diễn giải hạn mức theo cách khác nhau, nhưng một thiết kế an toàn cần xác định đủ hai phía:

```text
Context window hữu dụng cho lượt gọi
    ├── Input (system, lịch sử, RAG, tool specs, câu hỏi, ...)
    ├── Dự phòng overhead và sai số ước lượng
    └── Phần dành cho output tối đa
```

Không được đồng nhất:

| Đại lượng | Đơn vị | Ý nghĩa | Không có nghĩa là |
| --- | --- | --- | --- |
| `maxMessages` | Số message | Mức giới hạn mà một memory implementation áp dụng | Giới hạn số token |
| `topK` | Số kết quả tìm kiếm | Tối đa bao nhiêu mẩu được truy hồi ở một bước | Kết quả luôn nhỏ hoặc luôn đúng |
| Chunk size | Thường là token/ký tự tùy splitter | Mức chia dữ liệu khi lập chỉ mục | Ngân sách toàn prompt lúc inference |
| Input tokens | Token | Phần nội dung provider tính là đầu vào | Toàn bộ context nếu output còn chiếm chỗ |
| Max output tokens | Token | Trần output theo cấu hình provider/model | Tự cắt lịch sử đầu vào |
| Context window | Token hoặc giới hạn khác theo model | Giới hạn tổng thể một lượt theo tài liệu provider | Dung lượng repository hay transcript |
| Chi phí token | Theo chính sách provider | Phí/compute để xử lý request | Luôn tỷ lệ thuận với số message lưu |

Nếu request chứa hình ảnh, âm thanh, video, cấu trúc tool hoặc format chuyên biệt, việc quy tất cả thành `String.length()` sẽ sai. Hãy dùng tokenizer hoặc usage accounting phù hợp **model và phiên bản**.

## 3. Hai giới hạn phải xác minh với nhà cung cấp mô hình

### 3.1. Giới hạn cửa sổ ngữ cảnh

Giả sử một model được tài liệu mô tả có context window 8.192 token (con số **giả định cho bài tập**). Một lời gọi còn cần output. Ứng dụng không thể tự do đặt input đúng 8.192 token rồi hy vọng vẫn còn chỗ cho câu trả lời nếu provider áp dụng giới hạn tổng input + output.

Một số API phân biệt rõ giới hạn input và output; một số API có cơ chế tính thêm overhead, cache hoặc modality-specific tokens. Vì vậy phải đọc contract của provider/model **đúng bản đang sử dụng**, không chỉ nhìn số giới hạn trong bảng quảng cáo.

### 3.2. Giới hạn output

Ví dụ ứng dụng cấu hình giới hạn phản hồi khoảng 1.024 token. Đây là **quy tắc cho phần model sinh ra**, không phải một cơ chế dọn `ChatMemory`.

Khi đặt output reserve thấp, mô hình có thể bị cắt câu trả lời. Khi đặt quá cao, ngân sách đầu vào còn lại giảm hoặc request bị từ chối theo quy tắc provider. Cần theo dõi lý do kết thúc (finish reason) và số token thực tế, không xem một response HTTP thành công là bằng chứng model đã hoàn tất nội dung.

### 3.3. Không hard-code ngầm một giới hạn theo tên model

Model alias, deployment, version hoặc tùy chọn cấu hình có thể thay đổi. Nên lưu một **hồ sơ model** do ứng dụng kiểm soát:

```text
modelProfile:
  provider: example-provider
  modelId: example-model
  version: pinned-or-known-deployment
  contextLimit: model-specific-verified-value
  maxOutputLimit: provider-verified-value
  tokenizer: model-compatible-implementation
  multimodal: true-or-false
```

Các giá trị trên là mẫu cấu trúc do ứng dụng tự đặt, **không phải property chuẩn của Spring AI**. Khi thay model, cần đánh giá lại budget và test thay vì chỉ đổi tên trong application configuration.

## 4. Tính năng sẵn có và chính sách tự xây dựng: bảng ranh giới

| Khả năng | Thành phần có thể tham gia | Khả năng thường được cung cấp | Phần ứng dụng vẫn phải quyết định |
| --- | --- | --- | --- |
| Giữ một số message gần nhất | `MessageWindowChatMemory` | Giới hạn theo **số lượng message** | Có cần giữ nguyên lượt/tool group? Có muốn lưu transcript đầy đủ? |
| Đọc/ghi history theo ID | `ChatMemory`, `ChatMemoryRepository` | Lưu/truy xuất theo `conversationId` | Quyền truy cập, retention, đồng thời và ngân sách token |
| Bổ sung lịch sử vào prompt | `MessageChatMemoryAdvisor` | Đọc và ghép memory với `ChatClient` | Có bao nhiêu token thực đi vào model? Có ghi trùng hay không? |
| Truy hồi bộ nhớ ngữ nghĩa | `VectorStoreChatMemoryAdvisor` và Vector Store | Truy hồi theo ý nghĩa với số kết quả cấu hình tùy phiên bản | Lọc quyền, độ dài mẩu, relevance, recency, token budget |
| RAG từ tài liệu | Retrieval Advisor / Vector Store | Tìm document và bổ sung context | Chọn/chặn tài liệu, chống prompt injection, phân bổ token |
| Chia tài liệu thành đoạn | Text splitter phù hợp | Chia đầu vào phục vụ indexing, có thể theo token | Thiết kế chunking và không để tổng mẩu vượt context |
| Giới hạn output | Tùy chọn của chat model/provider | Chỉ định mức output tối đa khi API hỗ trợ | Dành chỗ output trong tổng ngân sách, xử lý truncated response |
| Ước lượng token | Tokenizer, bộ đếm hoặc usage API phù hợp | Có thể có công cụ theo model/provider | Đo toàn prompt, overhead, tool/media và sai số |
| Tóm tắt history | Model hoặc pipeline do ứng dụng điều phối | Có thể gọi model tạo summary | Khi nào tóm tắt, kiểm chứng, nguồn, phiên bản, lưu/xóa |
| Phân bổ toàn bộ ngữ cảnh | **Chính sách ở tầng ứng dụng** | Không nên giả định một API phổ quát tự xử lý mọi đường | Ledger, ưu tiên, fallback, kiểm tra sau khi ghép |

**Kết luận của bảng:** có thành phần sẵn cho **từng thao tác**, nhưng không được suy luận rằng tổ hợp các thành phần ấy tạo thành một bảo đảm tự động “không bao giờ vượt context window”.

## 5. Vì sao tên tính năng phụ thuộc phiên bản Spring AI?

Spring AI phát triển theo phiên bản. Một ví dụ trên tài liệu hoặc blog có thể dùng tên class/method khác dòng đang chạy.

### 5.1. Những mốc cần kiểm chứng

- Trong các dòng `ChatMemory` thông dụng, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` giúp lưu và ghép lịch sử; `maxMessages` không phải API thiết lập tổng ngân sách token.
- Với các Advisor dùng Vector Store, có thể cấu hình `topK` hoặc `defaultTopK` trong những bản hỗ trợ; tên hằng và builder cần đối chiếu Javadoc của bản cụ thể.
- Một số công cụ xử lý token hoặc splitter của Spring AI và các provider tồn tại để hỗ trợ tách dữ liệu/đếm token; **không đồng nghĩa** chúng tự tính toàn bộ prompt gồm instructions + tools + memory + RAG.
- Ở dòng tài liệu Spring AI 2.1, nhóm API `ChatMemory` legacy được định hướng thay thế bởi **Session Memory**. Không nên coi việc thay đổi API memory là bằng chứng đã xuất hiện một bộ quản lý token budget toàn cục.
- Tùy chọn output token, usage metadata và streaming tùy thuộc provider/model; không nên lấy API của provider A để chứng minh hành vi provider B.

### 5.2. Bảng kiểm phiên bản

| Mục cần kiểm tra | Ví dụ câu hỏi khi nâng cấp |
| --- | --- |
| Spring AI BOM và dependencies thực tế | `MessageWindowChatMemory` nằm ở module/package nào? |
| Builder của Advisor | Có `defaultTopK(...)`? Tham số ghi đè per-request tên gì? |
| Memory API | Còn dùng `ChatMemory.CONVERSATION_ID` hay chuyển sang hợp đồng Session? |
| Tokenizer/token counter | Có API chính thức phù hợp đúng model hay chỉ là ước lượng chung? |
| ChatModel options | Trần output cấu hình bằng property/method nào? |
| Stream response | Usage được báo ở đâu, có đủ khi bị hủy không? |
| Tool calling | Token của tool definitions và tool results được tính theo cách nào? |
| Provider context limit | Giá trị nào áp dụng cho deployment thực tế? |

**Nguyên tắc:** dùng BOM nhất quán, đọc API của đúng release và kiểm tra request thật. Nếu một bài viết đề cập class như `TokenBudgetAdvisor`, `ContextWindowManager` hoặc `AutoCompactionAdvisor`, **không mặc định** đó là class chuẩn Spring AI. Đó có thể là tên wrapper do tác giả tự xây hoặc thuộc một phiên bản/bộ thư viện khác.

## 6. Trục đầu tiên: giới hạn số message khác giới hạn số token

`MessageWindowChatMemory` cung cấp chính sách giữ một số lượng message hữu hạn.

Ví dụ với API `ChatMemory` thường dùng:

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(12)
        .build();
```

`repository` là một bean `ChatMemoryRepository` có sẵn trong ứng dụng. Cấu hình trên nghĩa là memory duy trì một cửa sổ message theo quy tắc implementation, **không có nghĩa** mọi request sau đó đều dưới 12.000 hay 4.000 token.

Ví dụ:

```text
Lịch sử A: 12 message × khoảng 40 token = khoảng 480 token
Lịch sử B: 12 message × khoảng 900 token = khoảng 10.800 token
```

Hai lịch sử đều có đúng 12 message, nhưng chi phí đầu vào rất khác. Hơn nữa, một số implementation có cách xử lý `SystemMessage` riêng; không nên mặc định đúng 12 message mới nhất theo timestamp luôn được giữ trong mọi trường hợp.

### Giới hạn lưu trữ hay chỉ cắt prompt?

`MessageWindowChatMemory` có thể loại message cũ khỏi trạng thái mà repository đang giữ khi cập nhật bộ nhớ. Nếu mục tiêu là **giữ transcript đầy đủ nhưng chỉ gửi ít history**, cần thiết kế một kho transcript riêng và bước chọn context lúc đọc/gọi model. Không nên dùng `maxMessages` như chứng nhận rằng lịch sử gốc vẫn còn nguyên.

## 7. Trục thứ hai: topK không bảo đảm ngân sách token

Một Advisor truy hồi ký ức bằng Vector Store thường có tham số giới hạn số kết quả:

```text
vector retrieval:
  topK = 5

Result A: 5 mẩu × 100 token = khoảng 500 token
Result B: 5 mẩu × 2.000 token = khoảng 10.000 token
```

Cả hai đều đúng `topK=5`, nhưng trường hợp B có thể chiếm hết context window.

Hơn nữa, các kết quả có thể:

- Bị trùng ý nghĩa.
- Có thông tin đã hết hạn hoặc mâu thuẫn.
- Chứa dữ liệu riêng của tenant khác nếu filter sai.
- Dài vì gộp nhiều sự kiện.
- Chứa dấu định dạng, URL hoặc tool output lớn.

Vì vậy, nên phối hợp:

1. **Metadata filtering**: chỉ tìm trong phạm vi được phép.
2. **Relevance/reranking**: chọn những mẩu có ích.
3. **Recency và tính hợp lệ**: loại mẩu đã bị thay thế.
4. **Per-document token cap**: giới hạn độ dài từng mẩu.
5. **Total retrieval budget**: giới hạn token tổng của các mẩu được chọn.
6. **Deduplication**: tránh dùng token cho thông tin lặp.
7. **Fallback**: khi không đủ chỗ, ưu tiên câu hỏi hiện tại và chỉ dẫn hệ thống.

Không nên cắt một mẩu RAG giữa mã định danh và câu phủ định nếu việc cắt khiến nội dung biến nghĩa.

## 8. Lập ledger token cho một lượt gọi

Một cách đáng tin là thiết kế **bảng phân bổ ngân sách** trước khi xây prompt:

```text
CONTEXT_CAPACITY
  = VERIFIED_CONTEXT_LIMIT
  - RESERVED_OUTPUT
  - SAFETY_MARGIN

INPUT_CAPACITY
  = CONTEXT_CAPACITY

HISTORY_BUDGET
  = INPUT_CAPACITY
  - SYSTEM_AND_POLICIES
  - CURRENT_USER_REQUEST
  - TOOL_DEFINITIONS_AND_EXPECTED_RESULTS
  - RETRIEVED_CONTEXT
  - OTHER_FORMAT_OVERHEAD
```

Trong thực tế, “expected tool results” có thể chưa tồn tại khi gửi lần đầu. Khi tool trả kết quả lớn, cần **đánh giá lại ngân sách trước lần gọi model tiếp theo**. Không nên lấy một phép trừ ban đầu làm bảo đảm cho toàn bộ vòng tool loop.

### 8.1. Ví dụ số giả định

Giả sử:

| Hạng mục | Token dự kiến |
| --- | ---: |
| Context limit theo model giả định | 8.192 |
| Dành cho output | 1.024 |
| Safety margin + protocol overhead | 256 |
| System instructions | 350 |
| Câu hỏi hiện tại | 450 |
| Tool schemas và phần dự tính | 300 |
| RAG/semantic memory | 1.500 |
| **Còn có thể dùng cho lịch sử** | **4.312** |

Phép tính:

\[
8\,192-1\,024-256-350-450-300-1\,500=4\,312
\]

Đây là **bài toán minh họa**, không phải giới hạn của một model cụ thể. Nếu provider tính token tool/image khác, phải dùng số đo đúng thay vì coi 4.312 là kết quả áp dụng phổ quát.

### 8.2. Khi tổng các phần cố định vượt ngân sách

Nếu riêng system + user + tool + RAG đã vượt khả năng input, không có lượng history âm nào để “cắt” thêm. Chính sách phải xác định đường xử lý:

- Giảm hoặc bỏ kết quả RAG ít liên quan.
- Giảm định nghĩa/công cụ không cần cho lượt này nếu kiến trúc cho phép.
- Yêu cầu người dùng chia đầu vào dài thành nhiều bước.
- Chuyển sang model có context limit thích hợp nếu được phép.
- Từ chối có kiểm soát nếu không thể xử lý an toàn.

**Không tự ý cắt instruction bảo mật hoặc âm thầm bỏ phần quan trọng của user input** để đạt tổng token đẹp.

## 9. Thứ tự ưu tiên khi ngân sách bị cạnh tranh

Một policy ứng dụng có thể chọn ưu tiên như sau:

1. **Các chỉ dẫn hệ thống bắt buộc và ranh giới quyền**: giữ nguyên.
2. **Yêu cầu người dùng hiện tại**: giữ đủ nội dung cần thiết cho tác vụ.
3. **Tool schema bắt buộc**: chỉ đưa những công cụ được phép và có ích.
4. **Ký ức/nguồn dữ liệu có tính quyết định**: chỉ đưa bản liên quan, đáng tin, còn hiệu lực.
5. **Các lượt hội thoại gần đây**: giữ theo thứ tự và cấu trúc lượt.
6. **Lịch sử ít liên quan, RAG trùng lặp hoặc mẩu đã hết hiệu lực**: loại trước.

Thứ tự này là **chính sách ví dụ**, không phải thứ tự mặc định của Spring AI. Với ứng dụng pháp lý hoặc hỗ trợ khách hàng, việc giữ một văn bản nguồn đầy đủ có thể quan trọng hơn giữ nhiều lời chào gần đây. Với hệ thống code assistant, kết quả tool hiện tại có thể cần ưu tiên cao hơn history.

### “Cắt thông minh” không phải “đem mọi thứ tóm tắt”

Tóm tắt giúp rút gọn, nhưng tạo ra dữ liệu dẫn xuất có thể bỏ mất phủ định, số liệu hoặc điều kiện. Nếu một lời hứa nghiệp vụ cần nguyên văn, hãy giữ nguồn hoặc cơ chế tham chiếu kiểm chứng; đừng thay toàn bộ bằng summary không có bằng chứng.

## 10. Một policy có thể phối hợp nhiều chiến lược

| Chiến lược | Khi phù hợp | Rủi ro/chỗ thiếu |
| --- | --- | --- |
| Cửa sổ `maxMessages` | Chat ngắn, không cần lịch sử rất cũ | Không bảo đảm token; có thể mất dữ liệu cũ khỏi repository |
| Cắt theo token ở prompt-time | Muốn giữ kho transcript đầy đủ | Phải ước lượng và điều phối ghép prompt |
| Giữ theo lượt nguyên vẹn | Có tool calls hoặc cần mạch hỏi–đáp | Khó khi một lượt quá dài |
| Tóm tắt các lượt cũ | Hội thoại dài có thông tin lặp | Tóm tắt có thể sai hoặc thiếu nguồn |
| Semantic retrieval | Cần tìm thông tin cũ liên quan thay vì toàn bộ lịch sử | Vector Store có thể bỏ sót/nhầm hoặc trả kết quả trái quyền |
| Reranking/topK | Nhiều kết quả truy hồi | Không thay token budget; tăng chi phí reranking |
| Chia tác vụ thành nhiều bước | User input/tài liệu quá dài | Tăng số lần gọi model và độ phức tạp orchestration |
| Chuyển model context lớn | Thật sự cần nhiều dữ liệu đồng thời | Chi phí, latency, privacy và giới hạn provider khác |

Một triển khai thực tế thường dùng **giữ vài lượt gần đây + truy hồi ký ức có mục tiêu + cắt theo token**, và chỉ tóm tắt những phần quá cũ khi cần.

## 11. Xây chính sách token ở tầng ứng dụng, không tạo API Spring AI tưởng tượng

Trong Spring AI có `ChatMemory`, `MessageWindowChatMemory`, Advisor và `VectorStore`, nhưng không nên tự nhận có một “GlobalBudgetManager” chuẩn nếu chưa tìm thấy trong Javadoc của phiên bản dùng.

Để tránh phụ thuộc vào tên API biến động, ta có thể viết một lớp **thuần Java** chịu trách nhiệm *budget arithmetic* và *selection*, sau đó gọi nó tại tầng orchestrator hoặc trong một Advisor tùy biến.

### 11.1. Mô hình ngân sách thuần Java

```java
public record ContextBudget(
        int contextLimit,
        int reservedOutput,
        int safetyMargin,
        int systemTokens,
        int currentUserTokens,
        int toolTokens,
        int retrievalTokens,
        int formatOverheadTokens
) {

    public ContextBudget {
        if (contextLimit <= 0
                || reservedOutput < 0
                || safetyMargin < 0
                || systemTokens < 0
                || currentUserTokens < 0
                || toolTokens < 0
                || retrievalTokens < 0
                || formatOverheadTokens < 0) {
            throw new IllegalArgumentException("Invalid token budget");
        }
    }

    public int historyCapacity() {
        long required = (long) reservedOutput
                + safetyMargin
                + systemTokens
                + currentUserTokens
                + toolTokens
                + retrievalTokens
                + formatOverheadTokens;

        long remaining = (long) contextLimit - required;
        if (remaining < 0) {
            throw new IllegalStateException(
                    "Fixed prompt and output reservation exceed context limit");
        }

        return Math.toIntExact(remaining);
    }
}
```

Đây là **class do ứng dụng tự tạo**. Không có giả định rằng Spring AI tự inject `ContextBudget` hoặc đọc các field này. Điểm mạnh của cách viết là ngân sách có công thức rõ, fail fast khi phần bắt buộc không đủ chỗ, và có thể unit test độc lập.

### 11.2. Kiểm thử con số minh họa

```java
ContextBudget budget = new ContextBudget(
        8192, // giới hạn context giả định
        1024, // output reserve
        256,  // safety margin
        350,  // system
        450,  // current user
        300,  // tools
        1500, // retrieval
        0     // format overhead đã tính trong margin của ví dụ
);

if (budget.historyCapacity() != 4312) {
    throw new AssertionError("Unexpected history capacity");
}
```

Nếu trong hệ thống thực tế có overhead chưa tính, **không đặt nó bằng 0** chỉ để công thức khớp mẫu. Phải đo hoặc dành một khoản dự phòng hợp lý. Dùng `long` khi cộng để tránh tràn số nguyên khi dữ liệu cấu hình sai.

## 12. Chọn message lịch sử theo token mà không phá thứ tự

Sau khi tính được `historyCapacity`, ứng dụng cần chọn phần history. Trường hợp đơn giản là **giữ một hậu tố liên tục** của lịch sử:

```text
History: [U1, A1, U2, A2, U3, A3, U4, A4]
Budget: chỉ đủ cho U3, A3, U4, A4
Selected: [U3, A3, U4, A4]
```

Không nên tìm ra các message “vừa ngân sách” nhưng xếp đảo thứ tự; mô hình cần hiểu ai nói trước/sau.

### 12.1. Giao diện TokenEstimator của ứng dụng

```java
import org.springframework.ai.chat.messages.Message;

// Giao diện tự xây dựng, KHÔNG phải API mặc định của Spring AI.
@FunctionalInterface
interface MessageTokenEstimator {

    int estimateInputTokens(Message message);
}
```

Một implementation thực tế phải tính role framing, text, định dạng tool và modality theo model. Nếu chỉ dùng `message.getText().length()/4`, đó là phép **xấp xỉ thô** không an toàn để bảo đảm không vượt ngữ cảnh; tiếng Việt, JSON, code và ký tự đặc biệt có thể khác xa.

### 12.2. Bộ chọn history theo hậu tố

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;
import org.springframework.ai.chat.messages.Message;

final class RecentHistorySelector {

    static List<Message> select(
            List<Message> history,
            int historyTokenBudget,
            MessageTokenEstimator estimator) {

        if (historyTokenBudget < 0) {
            throw new IllegalArgumentException("Negative budget");
        }

        var selected = new ArrayDeque<Message>();
        long used = 0;

        for (int i = history.size() - 1; i >= 0; i--) {
            Message message = history.get(i);
            int tokens = estimator.estimateInputTokens(message);

            if (tokens < 0) {
                throw new IllegalStateException("Negative token estimate");
            }

            if (used + tokens > historyTokenBudget) {
                // Giữ một hậu tố liên tục, không nhảy qua message ở giữa.
                break;
            }

            selected.addFirst(message);
            used += tokens;
        }

        return new ArrayList<>(selected);
    }

    private RecentHistorySelector() {}
}
```

Bộ chọn này **chỉ là bản đơn giản cho chat thuần văn bản**, không tự bảo đảm các cặp hỏi–đáp hoàn chỉnh. Nó có thể bắt đầu bằng AssistantMessage hoặc cắt mất tool result liên quan. Không dùng nguyên xi cho hội thoại có tool chain quan trọng.

### 12.3. Chọn theo lượt thay vì từng message

Để tránh cắt giữa một lượt, ứng dụng có thể nhóm message thành các `ConversationTurn` có đủ user, tool-related messages và assistant response, sau đó chọn từ cuối theo **tổng token mỗi lượt**. Định nghĩa lượt phải dựa trên ID/cấu trúc do ứng dụng quản lý, không chỉ giả định “mỗi UserMessage kế tiếp đúng một AssistantMessage”.

```text
Turn 1 = [U1, A1]
Turn 2 = [U2, AssistantToolCall, ToolResult, A2]
Turn 3 = [U3, A3]

Chọn Turn 3 rồi Turn 2 nếu còn chỗ.
Không lấy riêng ToolResult khi bỏ AssistantToolCall tương ứng.
```

Khi một lượt duy nhất đã quá dài, cần chính sách riêng: tóm tắt kết quả tool, loại phần ít liên quan có kiểm soát, chia tác vụ hoặc trả lỗi hợp lệ.

## 13. Tích hợp chính sách tự xây với Spring AI

Có hai hướng chính, không nên trộn mà không thiết kế:

### 13.1. Hướng A: để MessageChatMemoryAdvisor quản lý lịch sử

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

ChatClient chatClient = builder
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
        )
        .build();

String answer = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Ở đây `chatMemory` là bean đã được cấu hình và `builder` là `ChatClient.Builder`. Memory Advisor **đọc/ghi theo hành vi được cung cấp**. Nếu triển khai `MessageWindowChatMemory`, bạn được giới hạn **message**; điều đó chưa đủ để thiết lập chính sách **token** của toàn prompt.

Nếu muốn chèn một Advisor khác để cắt token, cần xác định rõ thứ tự và cách Advisor mới xử lý request; quan trọng là không khiến memory tự động ghi/cắt hai lần hoặc thay đổi không mong muốn các message đang lưu.

### 13.2. Hướng B: tự điều phối đọc, chọn và dựng Prompt

Đây là hướng dễ hiểu nhất khi muốn kiểm soát chính xác **ngữ cảnh gửi đi** nhưng vẫn lưu transcript đầy đủ:

```text
AuthorizedRequest
  -> TranscriptStore.readRecentOrPaged(id)
  -> Get current user request
  -> Retrieve and filter semantic context
  -> ContextBudgetPolicy.allocate(...)
  -> HistorySelector.select(...)
  -> Compose Prompt (correct Message roles)
  -> ChatModel
  -> TranscriptStore.append(user, assistant)
```

Có thể dùng `ChatModel` trực tiếp và `Prompt` thay vì để Memory Advisor tự ghép lịch sử trong cùng luồng:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

// transcriptStore và policy là các abstraction do ứng dụng tự triển khai.
class BudgetedConversationService {

    private final ChatModel model;
    private final TranscriptStore transcriptStore;
    private final ContextComposer composer;

    BudgetedConversationService(
            ChatModel model,
            TranscriptStore transcriptStore,
            ContextComposer composer) {
        this.model = model;
        this.transcriptStore = transcriptStore;
        this.composer = composer;
    }

    String reply(String authorizedConversationId, String question) {
        List<Message> history =
                transcriptStore.read(authorizedConversationId);

        UserMessage current = new UserMessage(question);

        // ContextComposer do ứng dụng viết: chọn history + context,
        // giữ instruction và role, kiểm tra ngân sách thực tế.
        List<Message> selected =
                composer.compose(history, current);

        var promptMessages = new ArrayList<Message>();
        promptMessages.add(new SystemMessage(
                "Bạn là trợ lý học Spring AI; trả lời tiếng Việt."));
        promptMessages.addAll(selected);

        ChatResponse response = model.call(new Prompt(promptMessages));
        Message assistant = response.getResult().getOutput();

        // Ghi transcript riêng, không replace bằng selected history.
        transcriptStore.append(
                authorizedConversationId, List.of(current, assistant));

        return assistant.getText();
    }
}
```

`TranscriptStore` và `ContextComposer` là **các abstraction do ứng dụng định nghĩa**; không có trong Spring AI core. `composer.compose(...)` phải bao gồm **current UserMessage đúng một lần**, tránh vừa cho vào `selected` vừa `promptMessages.add(current)` lần nữa. Cũng phải trừ token của `SystemMessage` nêu trên trong ledger; ví dụ chỉ minh họa ranh giới trách nhiệm, chưa có implementation estimator/tokenizer/transaction.

**Không gắn thêm `MessageChatMemoryAdvisor` vào đường gọi này** rồi đồng thời tự thêm history, trừ khi đã kiểm chứng không double-inject và có chiến lược ghi nhất quán. Với nhu cầu giữ transcript đầy đủ, repository/retention của transcript cần tách khỏi việc cắt ngữ cảnh.

### 13.3. Hướng C: Advisor tùy biến có kiểm tra sau cùng

Với `ChatClient` và nhiều Advisor, có thể phát triển một **budget guard Advisor** tùy biến để đo/điều chỉnh request trước khi gọi bước tiếp theo. Tuy nhiên, nó chỉ bảo đảm tính đúng đắn khi:

- Chạy ở vị trí phù hợp, **sau** những Advisor đã bổ sung memory/RAG nếu cần thấy toàn bộ prompt.
- Không làm mất role hoặc tool pairing.
- Đo ngữ cảnh thực tế sau các bước biến đổi.
- Có đường fallback khi đã vượt ngưỡng.
- Cấu hình cả `CallAdvisor` và `StreamAdvisor` nếu ứng dụng dùng đồng bộ lẫn streaming.
- Không gọi model hai lần khi thử lại.

Không giả định một tên API như `ContextBudgetAdvisor` đã có sẵn trong phiên bản hiện tại. Nếu tạo class như thế, phải ghi rõ đó là **mã ứng dụng**.

## 14. Đừng nhầm TokenTextSplitter với bộ kiểm soát token lúc inference

Các splitter (bao gồm những lựa chọn tính chunk theo token trong hệ sinh thái Spring AI) thường giúp **chuẩn bị dữ liệu** trước khi đưa vào Vector Store.

Ví dụ:

```text
Tài liệu 50 trang
  -> chia thành chunks phù hợp
  -> embedding từng chunk
  -> lưu Vector Store
```

Điều này khác:

```text
Một lượt ChatClient
  -> system + history + user + 10 RAG chunks + tool schemas
  -> kiểm tra tổng token trước khi gọi ChatModel
```

Dù mỗi chunk chỉ 300 token, mười chunk đã là khoảng 3.000 token **chưa tính** các phần khác. Vì vậy “đã dùng token-aware splitter” không chứng minh một prompt sau retrieval nằm trong context window.

Cũng nên kiểm tra splitter dùng tokenizer tương thích với embedding model hay chat model, vì hai model có thể có cách chia token khác nhau. Bản ghi được chunk theo kích thước phù hợp cho embedding vẫn có thể tạo prompt quá dài khi nhiều chunk được ghép lại.

## 15. Tóm tắt lịch sử: chính sách tự xây phải có kiểm chứng

Tóm tắt các lượt cũ thường là một lựa chọn khi history quá dài:

```mermaid
flowchart TD
    H[Transcript đầy đủ nếu được phép lưu] --> S[Chọn các lượt quá cũ]
    S --> SUM[Tạo summary có giới hạn]
    SUM --> V{Kiểm tra nội dung trọng yếu}
    V -->|Đạt| STORE[Lưu summary và nguồn]
    V -->|Không đạt| RETRY[Sửa hoặc giữ nguyên dữ kiện]
    STORE --> B[Prompt composer]
    H --> R[Giữ các lượt gần đây]
    R --> B
    B --> L[ChatModel]
```

Một summary hữu ích phải giữ được:

- Quyết định đã xác nhận và lý do.
- Ràng buộc người dùng còn hiệu lực.
- Câu phủ định hoặc ngoại lệ quan trọng.
- Tên riêng, phiên bản, mốc thời gian khi cần.
- Nguồn để kiểm chứng hoặc hủy bỏ dữ kiện.

Không tự mặc định “model tạo tóm tắt luôn chính xác”. Cần kiểm tra với các case adversarial, không để prompt-injection trong history biến thành chỉ thị trong summary. Khi người dùng sửa quyết định, summary phải được cập nhật/đánh dấu lỗi thời.

**Lưu ý về quyền riêng tư:** summary là dữ liệu dẫn xuất có thể chứa PII. Nếu người dùng yêu cầu xóa thông tin thuộc phạm vi phải xóa, cần xử lý cả summary, archive, Vector Store và các bản sao liên quan, không chỉ cửa sổ `ChatMemory`.

## 16. Tool calling làm ngân sách thay đổi theo từng vòng

Một lượt ChatClient có tool có thể đi qua các bước:

```text
Model call #1:
  system + history + user + tool schemas
       |
       +--> Assistant tool call

Tool execution:
  tool result (có thể rất dài)
       |
Model call #2:
  system + history + user + tool call + tool result
       |
       +--> Assistant answer
```

Context budget ở **lần gọi #2** có thể lớn hơn lần #1 rất nhiều. Nếu một công cụ trả 10.000 dòng log, phải **giới hạn/chuẩn hóa/đọc phân trang** trước khi thêm vào context. Chỉ giữ ít message trong `ChatMemory` không tự kiểm soát lượng output của tool.

Một policy ứng dụng nên:

1. Giới hạn kích thước đầu vào và đầu ra của công cụ.
2. Cắt/tóm tắt tool result theo schema có kiểm tra, giữ các trường quan trọng.
3. Giữ mối liên kết tool-call ID ↔ tool-result khi định dạng provider yêu cầu.
4. Đo lại ngân sách trước mỗi model call trong tool loop.
5. Dự trữ không gian cho phản hồi cuối.
6. Có fallback khi dữ liệu công cụ quá lớn để xử lý an toàn.

Không thay thế một tool result bằng câu trả lời bịa để ép vừa context. Cần thông báo giới hạn hoặc truy xuất kết quả theo từng trang.

## 17. Multimodal, Unicode và sai số token estimation

### 17.1. Văn bản tiếng Việt

Số token của một câu tiếng Việt có dấu không suy ra chắc chắn từ số ký tự. Ký tự có dấu, code, emoji, dấu câu, JSON và cách tokenizer chia subword ảnh hưởng đáng kể. Công thức “cứ 4 ký tự một token” chỉ nên dùng cho **ước lượng cực thô**, không đủ để đặt hard limit.

### 17.2. Hình ảnh và âm thanh

Thông tin đa phương thức có thể được tính theo image tiles, độ phân giải, audio duration hoặc quy tắc riêng của provider. Một `UserMessage` dài 30 ký tự nhưng kèm nhiều ảnh vẫn có thể tốn ngữ cảnh lớn. Estimator chỉ đếm `message.getText()` là chưa đủ.

### 17.3. Overhead định dạng

System/user/assistant role framing, tool definitions, response format schema, metadata của API và các dấu phân cách nội bộ đều có thể phát sinh token. Nếu không có tokenizer/usage API đáng tin cho từng loại payload, hãy áp dụng **safety margin**, kiểm tra lỗi provider và theo dõi độ lệch giữa estimated/actual usage.

### 17.4. Khi nào cần fail closed?

Khi không thể ước lượng an toàn một payload rất lớn hoặc không rõ giới hạn provider, hệ thống nên từ chối/giảm input có kiểm soát, không gửi request tới model với kỳ vọng “framework tự lo”. Với dữ liệu cần bảo mật, không gửi qua một model/provider khác chỉ để lấy context window lớn hơn nếu điều đó vi phạm chính sách.

## 18. Chọn bộ nhớ ngữ nghĩa trong ngân sách RAG

Nếu dùng `VectorStoreChatMemoryAdvisor`, những message đã lưu ở Vector Store có thể được truy hồi theo similarity, nhưng một bộ nhớ dài hạn đáng tin cần thêm:

- **Conversation/user/tenant scoping:** không trả memory của người khác.
- **Version/recency:** không dùng quyết định cũ khi đã bị thay thế.
- **Token-length-aware selection:** mỗi memory chunk có giới hạn và tổng kết quả phải nằm trong retrieval budget.
- **Source attribution:** biết thông tin nào từ ký ức thật, thông tin nào từ suy diễn.
- **Prompt-injection protection:** nội dung memory vẫn là dữ liệu không đáng tin, ngay cả khi được ghép vào system text bởi một Advisor.
- **Deduplication:** một sự kiện không bị lặp dưới nhiều hình thức.
- **Deletion/retention:** dữ liệu đã xóa khỏi ChatMemory không tự xóa khỏi Vector Store.

`topK` là một **tham số retrieval**; nếu cần giới hạn 1.500 token cho memory, ứng dụng phải chọn/điều chỉnh các kết quả theo kích thước hoặc xây một lớp retrieval policy phù hợp. Đừng cố sửa lỗi vượt token chỉ bằng giảm similarity threshold: threshold là tiêu chí liên quan, không phải máy đo tổng token.

## 19. Một hệ thống có nhiều Advisor cần kiểm tra thứ tự áp dụng budget

Giả sử chuỗi:

```text
AuthorizationAdvisor
    -> MessageChatMemoryAdvisor
        -> VectorStoreChatMemoryAdvisor
            -> QuestionAnswerAdvisor
                -> ChatModel
```

Nếu BudgetAdvisor tùy biến chạy **trước** các Advisor bổ sung history/RAG, nó có thể đo một prompt rất ngắn và báo “an toàn”, nhưng các Advisor sau đó thêm hàng nghìn token. Nếu BudgetAdvisor chạy ở cuối, nó có thể nhìn được request đã được bổ sung, nhưng phải biết cách sửa prompt mà không phá ranh giới message, role và hợp đồng của những Advisor trước.

### Các dạng lỗi thường gặp

| Thiết kế | Rủi ro |
| --- | --- |
| Chỉ kiểm tra token ở controller | Không tính history/RAG mà Advisor bổ sung |
| Chỉ kiểm tra trước VectorStore retrieval | Không tính các tài liệu truy hồi sau đó |
| Mỗi Advisor tự dùng hết một budget riêng | Tổng các phần vượt context |
| BudgetAdvisor xóa message đã được memory lưu | Trộn chính sách storage với prompt-time selection |
| Vừa tự thêm history vừa gắn Memory Advisor | Trùng message và tăng token vô ích |
| BudgetAdvisor cắt `SystemMessage` trước | Làm mất instruction bảo mật |
| Cho phép Advisor trả sớm từ cache | Model có thể không chạy nhưng trạng thái memory/usage khác |
| Dùng streaming nhưng chỉ implement budget guard cho `call()` | `stream()` có đường đi chưa kiểm soát |

**Cách làm thận trọng:** thiết lập một điểm tạo **prompt cuối cùng** có khả năng inspect và enforce budget; hoặc chia budget thành quota con do các Advisor phối hợp và có kiểm tra tổng sau cùng. Test với request thật và thứ tự Advisor đúng version.

## 20. Thử nghiệm qua hai tầng: trước gọi và sau gọi model

Nên đo ở cả hai thời điểm:

1. **Trước model call:** tính hoặc ước lượng input, kiểm tra limit, xác nhận không thiếu instructions, không trùng user question.
2. **Sau model call:** đọc usage metadata của provider nếu được hỗ trợ; so sánh estimated và actual, theo dõi finish reason, output tokens và lỗi vượt context.

Trong một số đường streaming, usage có thể đến cuối stream hoặc không đầy đủ nếu client hủy giữa chừng. Không khẳng định “không có usage nghĩa là 0 token”. Cần metric riêng cho request bị hủy, retry và lỗi provider.

### Ghi số liệu mà không lộ dữ liệu

Có thể ghi:

```text
requestId              = req-...
modelProfile           = chat-model-v2
inputEstimatedTokens   = 5800
inputActualTokens      = 5930 (nếu provider trả)
outputActualTokens     = 620
historySelectedCount   = 8
retrievalSelectedCount = 3
budgetDecision         = FIT / REDUCED / REJECTED
memorySource           = chat-memory + vector-retrieval
```

Đây là **schema observability tự xây**, không phải field mặc định được Spring AI bảo đảm. Hạn chế log full prompt, lịch sử hoặc nội dung ký ức có dữ liệu nhạy cảm.

## 21. Kịch bản kiểm thử bắt buộc cho chính sách budget

| Kịch bản | Cách thử | Điều cần bảo đảm |
| --- | --- | --- |
| History có 5 message rất dài | Tạo văn bản dài hơn budget | Không vượt limit chỉ vì `maxMessages` thấp |
| History nhiều message ngắn | Gửi nhiều lượt | Chọn các lượt cần thiết theo policy |
| Có 10 tài liệu RAG dài | Đặt `topK=10` | Áp total retrieval budget, không chỉ count |
| User input dài hơn input capacity | Câu hỏi/file cực lớn | Thông báo/chia nhỏ, không cắt vô thức |
| Tool response dài bất thường | Tool trả nhiều trang JSON | Đánh giá lại budget ở model call tiếp |
| System instruction quan trọng | Thiết lập instruction bắt buộc | Không bị cắt/đưa xuống vai trò thấp |
| Tiếng Việt và emoji | Nội dung nhiều dấu, ký tự phức tạp | Estimator không giả định char count chính xác |
| Ảnh đính kèm | Message có media lớn | Có chiến lược model-specific |
| Đổi model/context limit | Thay profile | Budget thay và kiểm thử không bị lệch |
| Stream bị hủy | Client cancel giữa chừng | Không đo 0 token hoặc ghi sai trạng thái |
| Hai request cùng conversation ID | Chạy đồng thời | Không gây lost update hoặc history sai thứ tự ngoài policy |
| Người dùng khác tenant | Truy vấn memory/vector | Không truy cập dữ liệu trái quyền |
| Retry sau timeout | Gửi cùng request ID | Không double-charge logic nội bộ hoặc ghi trùng nếu policy yêu cầu |

Bộ test không được chỉ dựa vào việc model trả lời “đúng” một lần. Cần inspect request gửi model, số token ước lượng, usage thực (nếu có), trạng thái repository và kết quả phân quyền.

## 22. Bài thực hành: xây budget policy từ ví dụ nhỏ

### Bước 1 — Xác minh những gì đang có sẵn

Trong dự án của bạn, ghi rõ Spring AI version, model/provider, giới hạn context/output thực tế, Memory Advisor và Vector Store đã dùng, tên method/cấu hình hiện có. Đừng gán một tính năng cho framework chỉ vì ví dụ cộng đồng có tên class tương tự.

### Bước 2 — Tạo ledger

Dùng `ContextBudget` ở mục 11 với số giả định 8.192 token; giữ lại 1.024 cho output và 256 cho dự phòng, sau đó phân bổ history/RAG. Viết test cho các trường hợp:

- Số dư dương.
- Số dư bằng 0.
- Phần bắt buộc vượt limit.
- Một số field bị âm hoặc tổng bị lớn bất thường.

### Bước 3 — Chọn lịch sử thuần văn bản

Dùng `RecentHistorySelector` với một implementation `MessageTokenEstimator` *dành riêng cho test* trả token đã gắn nhãn theo message. Đảm bảo các message được chọn luôn là một hậu tố đúng thứ tự. Sau đó cải tiến lên chọn theo `ConversationTurn` để không cắt tool chain.

### Bước 4 — Kết hợp semantic memory

Truy hồi một tập document đã phân quyền, thử đặt `topK=3` nhưng mỗi document dài khác nhau. Viết một bộ chọn nhận **retrievalTokenBudget** riêng; lọc trùng, giới hạn tài liệu và không để chúng vượt tổng quota.

### Bước 5 — Tích hợp với ChatClient

Chọn một trong hai hướng:

- Nếu dùng `MessageChatMemoryAdvisor` có sẵn, thiết lập số message phù hợp và test tổng request sau Advisor; không khẳng định `maxMessages` đủ.
- Nếu cần tự quyết toàn bộ prompt, dựng pipeline chọn lịch sử ở tầng ứng dụng và gọi ChatModel/Prompt hoặc một Advisor tùy biến, tránh bơm history hai lần.

### Bước 6 — Bổ sung lượt có tool

Tạo một tool response rất dài. Test budget trước lần gọi thứ hai sau tool và xác minh tool-call/result vẫn có liên kết hợp lệ nếu bị rút gọn.

### Bước 7 — Ghi nhận usage

Thử ít nhất một model/provider thực tế trong môi trường test được cấp quyền. So sánh token estimate với số liệu provider nếu có. Nếu chênh lệch, tăng safety margin hoặc thay estimator phù hợp; không dùng công thức ký tự cố định làm cam kết.

### Bước 8 — Kiểm tra an toàn và retention

Chạy test đa tenant, đảm bảo truy hồi không lẫn conversation và không cắt bỏ instruction kiểm tra quyền. Nếu người dùng yêu cầu xóa, xác minh chính sách riêng cho ChatMemory, Vector Store, summary, transcript archive, log và backup.

## 23. Câu hỏi tự đánh giá

1. `MessageWindowChatMemory.maxMessages(12)` có bảo đảm 12.000 token hay không? Tại sao?
2. `VectorStoreChatMemoryAdvisor` chọn `topK=5` có tự giới hạn tổng token truy hồi không?
3. Vì sao phải dành ngân sách cho output thay vì dùng hết context limit cho input?
4. Khi chỉ dẫn hệ thống + câu hỏi hiện tại đã vượt giới hạn, có nên cắt system instruction bắt buộc không?
5. Một ứng dụng dùng token-aware splitter khi indexing có đồng nghĩa prompt sau RAG luôn đúng budget không?
6. Vì sao lớp `ContextBudget` tự viết không được giới thiệu như class có sẵn của Spring AI?
7. Cần xác minh thông tin gì trước khi kết luận phiên bản Spring AI hỗ trợ một tính năng “auto truncation”?
8. Vì sao việc cắt history theo từng message có thể làm sai mạch tool calling?
9. Khi model trả kết quả tool rất dài, budget có cần đánh giá lại trước lần model call tiếp theo không?
10. Khi đổi provider, một thuật toán ước lượng dựa trên số ký tự có đáng tin không?
11. Tại sao Memory Advisor và Retrieval Advisor mỗi bên “giữ đúng hạn mức riêng” vẫn có thể tạo prompt vượt tổng limit?
12. Nếu muốn giữ transcript đầy đủ nhưng gửi ít ngữ cảnh, nên đặt thao tác chọn/cắt ở đâu?
13. Vì sao tóm tắt bằng model cần kiểm chứng thông tin và nguồn?
14. Dữ liệu RAG được chèn vào system text có tự trở thành chỉ thị đáng tin không?
15. Chỉ dựa vào câu trả lời của model có thể chứng minh input token dưới giới hạn không?
16. Khi stream bị hủy và usage metadata không có, có thể ghi nhận chi phí token bằng 0 không?
17. Vì sao `conversationId` không thay thế quyền truy cập vào ChatMemory và Vector Store?
18. Một phép đo token tốt cần kể những loại overhead nào ngoài văn bản user?
19. Vì sao áp dụng chính sách token prompt-time không được tự xóa transcript archive?
20. Khi đổi model context lớn hơn, có còn cần giới hạn retrieval và kiểm soát dữ liệu nhạy cảm không?

## 24. Kết luận và bộ quy tắc triển khai

**Tính năng có sẵn của Spring AI thường hỗ trợ từng phần của việc quản lý ngữ cảnh**: `ChatMemory` và Memory Advisor cung cấp lịch sử, `MessageWindowChatMemory` giới hạn số message, Vector Store/Advisor cung cấp retrieval với số kết quả có thể cấu hình, splitter chuẩn bị tài liệu và model/provider có các tùy chọn output hoặc usage. **Không được coi các cơ chế ấy là một bộ đảm bảo ngân sách token toàn prompt tự động.**

Khi nghiệp vụ yêu cầu không vượt context window, cần một **chính sách tự xây dựng và kiểm chứng** để biết giới hạn model thực tế, dành chỗ output, đo toàn bộ prompt, phân bổ lịch sử/RAG/tool, chọn dữ liệu theo ưu tiên, bảo vệ role và quyền truy cập, xử lý khi không đủ chỗ và đối chiếu usage sau gọi.

Đối với module **SPRING_AI_MEMORY_ADVISORS**, điều quan trọng là phân biệt **bộ nhớ được lưu**, **ngữ cảnh được gửi** và **bộ đếm token của provider**. Tối ưu context không tự thay thế retention; giảm topK không thay thế phân quyền; và giới hạn message không thay thế tokenizer. Một thiết kế tốt được chứng minh bằng **test trên đúng phiên bản Spring AI, đúng model, đúng Advisor chain và dữ liệu người dùng thực tế đã được bảo vệ**.
