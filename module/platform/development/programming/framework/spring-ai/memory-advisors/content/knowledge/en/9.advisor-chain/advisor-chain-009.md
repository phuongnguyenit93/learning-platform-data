# Dừng chuỗi, trả phản hồi sớm và tác động tới bộ nhớ trong Spring AI

## 1. Tại sao dừng một Advisor có thể làm thay đổi trí nhớ của chatbot?

Hãy tưởng tượng chatbot tư vấn học tập dùng `ChatClient` với ba bước xử lý: xác minh quyền truy cập, nạp lịch sử qua `MessageChatMemoryAdvisor` rồi gọi mô hình. Khi người dùng hết hạn mức, ứng dụng muốn trả ngay thông báo “Bạn đã vượt giới hạn lượt hỏi hôm nay” mà **không gọi mô hình**.

Nghe có vẻ đơn giản: một Advisor kiểm tra hạn mức và trả lời sớm. Nhưng còn các câu hỏi khác:

- Câu hỏi bị chặn có được ghi vào `ChatMemory` không?
- Nếu cache trả lại câu trả lời cũ, lượt trao đổi mới có được thêm vào lịch sử không?
- Nếu Advisor kiểm tra quyền chạy **sau** Memory Advisor, liệu lịch sử có bị đọc trước khi quyền được xác minh?
- Nếu đã đi qua một Advisor đo lường, bộ đếm và log có được kết thúc khi chuỗi bị chặn?
- Với streaming, phản hồi sớm có thể làm rò rỉ một phần dữ liệu hoặc lưu một câu trả lời dở dang không?

Những câu hỏi này dẫn đến chủ đề **dừng chuỗi, trả phản hồi sớm (short-circuit) và tác động tới bộ nhớ**.

Đây là bài thuộc chương **Chuỗi Advisor** của module **SPRING_AI_MEMORY_ADVISORS**, nơi học cách quản lý ngữ cảnh hội thoại Spring AI bằng `ChatMemory`, `ChatMemoryRepository` và các Advisor gắn với `ChatClient`; thực hành lưu/truy xuất thông điệp, giới hạn cửa sổ, kết hợp bộ nhớ ngữ nghĩa từ Vector Store và kiểm soát quyền riêng tư, chi phí, tính nhất quán.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích ý nghĩa của `nextCall(...)` và `nextStream(...)` trong chuỗi Advisor.
2. Phân biệt **dừng chuỗi** với **trả lời nhanh nhưng vẫn gọi các Advisor khác**.
3. Dự đoán Advisor nào đã chạy, Advisor nào không chạy và hậu xử lý nào còn có thể thực hiện.
4. Phân tích các kịch bản `MessageChatMemoryAdvisor` nằm trước hoặc sau một Advisor trả lời sớm.
5. Định nghĩa chính sách lưu hay không lưu các lượt bị chặn, trả từ cache hoặc lỗi.
6. Kiểm thử logging, metrics, bảo mật, RAG, concurrency và streaming trong trường hợp short-circuit.

## 2. Advisor chain là gì?

Trong `ChatClient`, Advisor là thành phần mở rộng luồng xử lý request/response. Một Advisor có thể bổ sung prompt, đọc bộ nhớ, truy hồi tài liệu, áp dụng guardrail, đo thời gian hoặc điều chỉnh kết quả. Các Advisor được tổ chức thành chuỗi và có thứ tự.

Ở API Spring AI 1.x thường gặp:

- `CallAdvisor` xử lý lời gọi đồng bộ với phương thức `adviseCall(...)` và `CallAdvisorChain`.
- `StreamAdvisor` xử lý lời gọi streaming với `adviseStream(...)` và `StreamAdvisorChain`.
- `ChatClientRequest` chứa request và context phục vụ Advisor.
- `ChatClientResponse` chứa dữ liệu response và context để các Advisor phối hợp.
- `getOrder()` xác định thứ tự ưu tiên trong chuỗi; `getName()` cung cấp tên Advisor.
- Các Advisor tự chọn gọi tiếp hay không bằng cách gọi `chain.nextCall(request)` hoặc `chain.nextStream(request)`.

Tùy phiên bản Spring AI, tên kiểu và cách tạo `ChatClientResponse` có thể thay đổi; ví dụ code trong bài theo mô hình API Advisor của dòng 1.x. Khi dự án sử dụng dòng API mới, cần kiểm tra Javadoc và dependency tương ứng.

### Khác biệt với controller/service thông thường

Một controller có thể tự từ chối request **trước khi tạo** lời gọi `ChatClient`. Advisor lại xử lý **bên trong** chuỗi của client, nơi những bước như truy xuất bộ nhớ và RAG có thể đã xảy ra hoặc chưa xảy ra tùy thứ tự. Vì vậy việc đặt một kiểm tra ở tầng controller hay Advisor có tác động khác nhau đến chi phí và quyền truy cập dữ liệu.

## 3. Một chuỗi bình thường chạy như thế nào?

Giả sử theo thứ tự từ ngoài vào trong:

```text
A: AuthorizationAdvisor
B: MessageChatMemoryAdvisor
C: RetrievalAdvisor
D: ChatModel
```

Ở luồng đồng bộ, có thể hình dung:

```mermaid
sequenceDiagram
    autonumber
    participant C as ChatClient
    participant A as AuthorizationAdvisor
    participant M as MemoryAdvisor
    participant R as RetrievalAdvisor
    participant L as ChatModel
    C->>A: request
    A->>M: nextCall(request)
    M->>R: nextCall(request có history)
    R->>L: nextCall(request có context)
    L-->>R: model response
    R-->>M: response
    M-->>A: response và cập nhật memory nếu thích hợp
    A-->>C: response
```

Điểm quan trọng: khi một Advisor gọi `nextCall(...)`, **quyền điều khiển đi tới bước tiếp theo**, sau đó trở về Advisor trước để thực hiện logic sau lời gọi. Đây là dạng xử lý “bao quanh” (around invocation).

Ví dụ dạng khái niệm:

```java
ChatClientResponse adviseCall(
        ChatClientRequest request,
        CallAdvisorChain chain) {

    before(request); // Trước các bước phía sau

    ChatClientResponse response = chain.nextCall(request);

    after(response); // Sau khi bước phía sau trả về

    return response;
}
```

Đây là **pseudocode** minh họa hình dạng xử lý. `before` và `after` là hàm ví dụ, không phải API có sẵn.

### Thứ tự vào và thứ tự ra

Nếu A bao B bao C:

```text
A.before
  B.before
    C.before
      ChatModel
    C.after
  B.after
A.after
```

Các Advisor có thể có logic khác với mẫu `before / next / after`. Tuy vậy, sơ đồ cho thấy vì sao việc “bỏ qua bước tiếp theo” không đồng nghĩa mọi bước đã thực hiện trước đó tự được hoàn tác.

## 4. Short-circuit: không gọi next nghĩa là gì?

Một Advisor có quyền **không gọi `nextCall(...)`** mà trực tiếp trả một `ChatClientResponse` phù hợp. Đó là short-circuit. Khi đó:

- Các Advisor **phía sau** điểm dừng không được gọi trong lượt này.
- `ChatModel` ở cuối chuỗi không được gọi, nếu mô hình chưa được gọi bởi bước nào trước đó.
- Các Advisor **phía trước** đã vào luồng vẫn có thể nhận response và thực hiện logic sau `nextCall(...)`.
- Các tác động đã xảy ra (đọc repository, gọi công cụ, ghi log, ghi message, truy hồi vector) **không tự bị rollback**.

Mô tả:

```mermaid
flowchart TD
    A[ChatClient gọi AuthorizationAdvisor] --> B{Được phép?}
    B -->|Có| C[MemoryAdvisor: đọc lịch sử]
    C --> D[RetrievalAdvisor]
    D --> E[ChatModel]
    E --> F[Trả response bình thường]
    B -->|Không| G[Tạo response từ chối ngay]
    G --> H[Trả trực tiếp về ChatClient]
```

Nếu `AuthorizationAdvisor` ở đầu chuỗi trả ngay khi không được phép, `MemoryAdvisor` và `RetrievalAdvisor` không được vào, và mô hình cũng không nhận câu hỏi bị chặn.

### Trả sớm không có nghĩa “thành công”

Phản hồi sớm có thể là thông báo giới hạn lượt dùng, cảnh báo yêu cầu không được phép, hướng dẫn nhập thêm dữ liệu hoặc kết quả lấy từ cache. Việc response được trả từ Advisor **không chứng minh** đã gọi model, đã ghi memory hoặc đã thực hiện nghiệp vụ thành công. Ứng dụng nên có metadata riêng để phân biệt nguồn response.

### Phản hồi sớm không được tự tạo dữ liệu giả

Ví dụ user hỏi trạng thái đơn hàng. Nếu thiếu quyền, response nên từ chối hoặc yêu cầu xác thực, không tự trả “đơn đã giao” để làm người dùng yên tâm. Short-circuit chỉ thay đường thực thi, không tăng độ tin cậy của thông tin.

## 5. Ví dụ CallAdvisor với nhánh xử lý bình thường và nhánh dừng sớm

Hình thức một `CallAdvisor` có thể được minh họa:

```java
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

class QuotaAdvisor implements CallAdvisor {

    private final QuotaPolicy quotaPolicy;
    private final EarlyResponseFactory responseFactory;

    QuotaAdvisor(QuotaPolicy quotaPolicy,
                 EarlyResponseFactory responseFactory) {
        this.quotaPolicy = quotaPolicy;
        this.responseFactory = responseFactory;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        if (!quotaPolicy.isAllowed(request)) {
            // Không gọi chain.nextCall(...): dừng chuỗi tại đây.
            return responseFactory.quotaExceeded(request);
        }

        // Chỉ request hợp lệ mới đi vào các Advisor kế tiếp.
        return chain.nextCall(request);
    }

    @Override
    public String getName() {
        return "quotaAdvisor";
    }

    @Override
    public int getOrder() {
        return 5;
    }
}
```

**Giới hạn của ví dụ:** `QuotaPolicy` và `EarlyResponseFactory` là **abstraction do ứng dụng tự định nghĩa**, không phải class của Spring AI. Phần tạo `ChatClientResponse` từ một kết quả nghiệp vụ phải dựa trên constructor/builder phù hợp phiên bản đang sử dụng. Đoạn mã là *khung thiết kế* chứ chưa phải lớp có thể biên dịch nếu thiếu hai thành phần này.

Việc tách `responseFactory` là có chủ đích:

- Không tự giả định một constructor cho `ChatClientResponse` tồn tại ở mọi phiên bản.
- Có một nơi chuẩn hóa response bị chặn (nội dung, metadata, trạng thái nghiệp vụ).
- Tạo đầu ra đủ hợp lệ để những Advisor phía trước xử lý được, nếu có.
- Không đưa khóa bí mật hoặc thông tin quota của tenant khác vào response.

### Phiên bản đơn giản hơn khi không cần trả ChatClientResponse

Nếu ứng dụng chỉ cần trả HTTP `429 Too Many Requests`, tầng API/controller có thể kiểm tra quota **trước** khi gọi `ChatClient`. Khi đó không cần tự tạo synthetic `ChatClientResponse` và không phát sinh một lượt chat memory nào qua Advisor. Đặt chính sách ở đâu là quyết định kiến trúc, không bắt buộc mọi từ chối phải ở trong Advisor.

## 6. Thứ tự Advisor quyết định tác động tới bộ nhớ

Đây là trọng tâm thực hành.

### 6.1. Trường hợp A: kiểm tra trước Memory Advisor

```text
QuotaAdvisor
    |
    +-- Không hợp lệ --> Trả sớm
    |
    +-- Hợp lệ ------> MessageChatMemoryAdvisor
                           |
                           +--> ChatMemory
                           +--> ChatModel
```

Trong trường hợp bị chặn:

- Memory Advisor **không được gọi**.
- Các hoạt động đọc/ghi do Memory Advisor thực hiện **không xảy ra trong lượt bị chặn**.
- ChatModel không được gọi qua chuỗi đó.
- Không thể kết luận “không có dữ liệu nào được lưu ở toàn hệ thống”: QuotaAdvisor hoặc controller vẫn có thể ghi audit/quota log riêng.

Đây thường là thứ tự phù hợp cho **authorization, hạn mức và các bước không cần lịch sử**.

### 6.2. Trường hợp B: kiểm tra sau Memory Advisor

```text
MessageChatMemoryAdvisor
    |
    +--> QuotaAdvisor
            |
            +-- Không hợp lệ --> Trả sớm
            |
            +-- Hợp lệ ------> ChatModel
```

Trong trường hợp bị chặn:

- Memory Advisor **đã đi vào chuỗi**; nó có thể đã đọc lịch sử và bổ sung prompt trước khi gọi QuotaAdvisor.
- QuotaAdvisor trả response ngay, không gọi model.
- Khi response đi ngược ra, **logic sau lời gọi của Memory Advisor vẫn có thể chạy**.
- Các message bị chặn có được lưu hay không phụ thuộc implementation, phiên bản và trạng thái response được trả; **không được kết luận tự động là “không lưu” hoặc “luôn lưu”**.

Như vậy, chỉ việc không gọi model **không bảo đảm** `ChatMemoryRepository` không thay đổi.

### Ma trận so sánh

| Thứ tự | Advisor dừng | Có đọc lịch sử qua Memory Advisor? | Có thể ghi memory? | Có gọi model qua chuỗi? |
| --- | --- | --- | --- | --- |
| Guard → Memory → Model | Guard | Không, nếu Guard chưa gọi Memory | Không qua Memory Advisor ở phía sau | Không |
| Memory → Guard → Model | Guard | Có thể đã đọc | Có thể, tùy hậu xử lý Memory Advisor | Không |
| Memory → Cache → Model | Cache hit | Có thể đã đọc | Có thể, tùy chính sách và implementation | Không |
| Cache → Memory → Model | Cache hit | Không qua Memory Advisor phía sau | Không qua Memory Advisor phía sau | Không |
| Guard → Memory → Model | Không dừng | Có | Thường có với lượt thành công theo chính sách | Có |
| Memory → Model | Model lỗi | Có thể | Tùy thời điểm ghi và xử lý lỗi | Đã thử gọi |

**Quan sát bắt buộc:** các ô “có thể” phải được xác định bằng test thực tế đối với `MessageChatMemoryAdvisor` và phiên bản Spring AI đang dùng.

## 7. Quy tắc trước/sau: hậu xử lý có thể vẫn chạy

Giả sử có một `AuditAdvisor` bên ngoài `QuotaAdvisor`:

```text
AuditAdvisor.before
  QuotaAdvisor.before
  QuotaAdvisor trả response từ chối
AuditAdvisor.after
```

`AuditAdvisor.after` **có thể vẫn chạy** vì nó đang đợi `chain.nextCall(...)` trả về. Ngược lại, `MessageChatMemoryAdvisor` nằm sau `QuotaAdvisor` sẽ không được gọi.

Nếu audit được thiết kế để ghi “request đã bị từ chối”, đây là hành vi hữu ích. Nếu một Advisor phía trước mặc định response nào cũng đến từ model rồi ghi nó như `AssistantMessage` bình thường, điều đó có thể gây lỗi.

### Phân biệt bốn trạng thái sau một request

| Trạng thái | Ý nghĩa | Có nên đồng nhất với response success? |
| --- | --- | --- |
| `MODEL_COMPLETED` | Mô hình đã trả kết quả phù hợp | Không nếu persistence cũng là điều kiện bắt buộc |
| `EARLY_REJECTED` | Request bị chặn trước model | Không |
| `CACHE_HIT` | Response lấy từ cache | Không đồng nghĩa model đã chạy lần này |
| `FAILED` | Exception, timeout hoặc không hoàn tất | Không |

Đây là **tên trạng thái minh họa do ứng dụng tự thiết kế**, không phải enum mặc định của Spring AI. Dùng những trạng thái này trong metric/event giúp thống kê chính xác chi phí mô hình và chính sách lưu memory.

## 8. getOrder() và rủi ro đặt Advisor sai vị trí

Spring AI sắp xếp Advisor theo `getOrder()`. Giá trị thứ tự nhỏ hơn thường được ưu tiên trước khi gọi tiếp chuỗi; một Advisor có thể dùng order để chạy trước phần retrieval, memory hoặc model.

Tuy nhiên:

- **Đừng dựa duy nhất vào thứ tự liệt kê trong `.defaultAdvisors(...)`** khi các Advisor có order riêng.
- Không nên đặt nhiều Advisor cùng order nếu logic phụ thuộc chặt vào thứ tự giữa chúng, trừ khi bạn xác định rõ quy tắc tie-breaking trong phiên bản dùng.
- Order quyết định trình tự vào chuỗi; với mẫu around, phần hậu xử lý có thể chạy theo trình tự ngược.
- Nếu thay một Advisor hoặc nâng Spring AI version, hãy test lại thứ tự thực tế thay vì suy luận từ tên.

Ví dụ cấu hình client:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

class ClientFactory {

    ChatClient build(ChatClient.Builder builder,
                     QuotaAdvisor quotaAdvisor,
                     ChatMemory memory) {

        return builder
                .defaultSystem("Bạn là trợ lý học Java; trả lời tiếng Việt.")
                .defaultAdvisors(
                        quotaAdvisor,
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
```

**Không coi ví dụ này là bằng chứng quota chạy đầu tiên.** Nếu order của hai Advisor không như mong muốn, việc liệt kê quota trước có thể chưa đủ. Hãy đo order trên client thực tế hoặc cấu hình rõ bằng API cho phép của phiên bản; kiểm thử nhánh quota bị chặn để bảo đảm Memory Advisor không được gọi trước.

## 9. Phản hồi sớm từ cache có nên được ghi vào memory?

Cache là trường hợp dễ tạo lỗi tính nhất quán nhất.

### 9.1. Cache chạy trước Memory Advisor

```text
CacheAdvisor -> MemoryAdvisor -> Model
    |
    +-- hit: trả cached response, bỏ qua MemoryAdvisor
```

**Ưu điểm:** lượt cache hit giảm chi phí model và có thể giảm cả chi phí đọc/ghi memory.

**Rủi ro:** người dùng nhìn thấy câu trả lời, nhưng trong memory không có cặp message tương ứng. Lượt sau hỏi “Ý trên nghĩa là gì?” thì mô hình không biết câu trả lời cache từng được hiển thị, nếu ứng dụng không lưu bằng cơ chế khác.

### 9.2. Cache chạy sau Memory Advisor

```text
MemoryAdvisor -> CacheAdvisor -> Model
                      |
                      +-- hit: trả cached response, không gọi Model
```

Memory Advisor có thể đọc lịch sử và hậu xử lý response cache. Nếu implementation lưu response như AssistantMessage, lượt cache hit có thể đi vào memory. Điều đó tốt cho tính liên tục hội thoại **nếu** response cache thực sự hợp lệ cho hội thoại này.

**Rủi ro bảo mật nghiêm trọng:** cache key chỉ gồm câu hỏi văn bản, ví dụ `"Số dư tài khoản của tôi?"`, có thể trả kết quả thuộc người dùng khác. Chỉ dùng cache khi key bao quát các yếu tố ảnh hưởng kết quả (tenant/user, quyền, conversation scope, prompt/model configuration, phiên bản dữ liệu). Với dữ liệu cá nhân, mặc định không nên cache dùng chung nếu chưa có thiết kế cách ly an toàn.

### 9.3. Quyết định chính sách cache hit

Không tồn tại một chính sách đúng cho mọi sản phẩm:

| Mục tiêu nghiệp vụ | Cách xử lý memory đề xuất |
| --- | --- |
| Cache các câu FAQ chung, không nối bối cảnh | Có thể không lưu lượt cache vào ChatMemory, nếu UX chấp nhận |
| Người dùng có thể hỏi tiếp dựa trên câu trả lời cache | Nên có cách ghi nhận cặp user/assistant đã hiển thị |
| Cache theo conversation và lịch sử | Key phải phản ánh trạng thái lịch sử, tránh response cũ sai bối cảnh |
| Hệ thống có audit đầy đủ | Lưu event nguồn `CACHE_HIT` vào audit log riêng |
| Cần bảo vệ thông tin nhạy cảm | Tránh cache xuyên tenant; kiểm tra authorization trước truy vấn cache |

Nếu muốn **ghi rõ ràng** response cache mà Memory Advisor đã bị bỏ qua, ứng dụng có thể ghi vào transcript store hoặc memory theo chính sách được thiết kế. Tránh vừa tự `chatMemory.add(...)` vừa để Advisor khác tự ghi cùng lượt, dẫn đến dữ liệu trùng.

## 10. Lượt bị chặn có nên đưa vào ChatMemory không?

Có ba chiến lược thường gặp:

### A. Không lưu vào memory

Phù hợp khi request bị chặn vì chưa xác thực, thiếu quyền hoặc chứa nội dung không được phép xử lý. Các yêu cầu này không nên làm ngữ cảnh cho lần gọi model sau. Vẫn có thể cần **audit log tối thiểu** với lý do từ chối và mã request, nhưng không cần lưu toàn bộ nội dung nhạy cảm.

### B. Lưu một sự kiện nghiệp vụ, không phải message hội thoại

Ví dụ “người dùng vượt quota” được lưu dưới dạng `QUOTA_REJECTED` trong audit/event store nhưng không biến thành `AssistantMessage`. Phù hợp khi cần thống kê, pháp lý hoặc điều tra lỗi mà không muốn model nhìn lại lời từ chối.

### C. Lưu cặp message user/assistant được hiển thị

Phù hợp nếu kết quả trả sớm là phần có ý nghĩa trong mạch hội thoại, ví dụ hệ thống hỏi người dùng bổ sung dữ liệu trước khi tiếp tục. Tuy nhiên, cần:

1. Xác định chính xác response nào hiển thị cho user.
2. Lưu đúng cặp message và thứ tự.
3. Chỉ thực hiện khi user/tenant đã được xác thực và có quyền.
4. Phân biệt nguồn `EARLY_RESPONSE` với `MODEL_COMPLETED` ở audit.
5. Không dựa vào một hành vi lưu mặc định chưa được xác minh.

**Không ghi lịch sử chỉ để “cho đủ số lượt”.** Nếu memory chứa nhiều thông báo từ chối, những nội dung ấy có thể chiếm chỗ của kiến thức hữu ích trong `MessageWindowChatMemory`.

## 11. Short-circuit và tham số ngữ cảnh của Advisor

Một lời gọi dùng Memory Advisor thường truyền `ChatMemory.CONVERSATION_ID`:

```java
String answer = chatClient.prompt()
        .user("Giải thích lại phần cửa sổ thông điệp.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
```

`conversationId` dùng để định tuyến lịch sử chứ không phải một quyền truy cập. Một GuardAdvisor chạy trước Memory Advisor nên:

- Dựa trên danh tính và quyền đã được xác thực ở backend.
- Kiểm tra rằng caller được dùng `conversationId` trước khi bất kỳ bước nào đọc lịch sử.
- Không lấy quyền từ một chuỗi `"admin=true"` do người dùng viết trong `UserMessage`.
- Không công khai ID hoặc nội dung lịch sử của cuộc hội thoại khác trong response sớm.

### Tham số ngữ cảnh không tự chạy Advisor

Nếu bạn đặt `ChatMemory.CONVERSATION_ID` nhưng một Advisor trước đó short-circuit, Memory Advisor phía sau không thực hiện đọc/ghi. Tham số vẫn có thể nằm trong request, nhưng **sự tồn tại của tham số không kích hoạt một Advisor đã bị bỏ qua**.

Ngược lại, nếu Memory Advisor đã được gọi, short-circuit ở phía sau không tự hủy những hoạt động memory đã xảy ra.

## 12. Ảnh hưởng đến RAG và Vector Store

Giả sử chuỗi là:

```text
AuthorizationAdvisor
  -> MemoryAdvisor
      -> QuestionAnswerAdvisor (Vector Store)
          -> ChatModel
```

Nếu authorization dừng đầu tiên, không cần truy hồi tài liệu và không gọi mô hình. Điều này giúp:

- Giảm truy cập dữ liệu không cần thiết.
- Tránh trả lời dựa trên tài liệu thuộc tenant khác.
- Giảm chi phí query vector/embedding và token.
- Dễ quan sát request bị chặn mà không sinh ra phản hồi mô hình.

Nếu authorization đặt **sau** retrieval, truy vấn Vector Store có thể đã chạy trước khi quyền được kiểm tra. Ngay cả khi response cuối bị chặn, thao tác đọc dữ liệu không được phép hoặc ghi log thông tin nhạy cảm có thể đã xảy ra.

### Trả sớm bằng kết quả RAG

Một Advisor có thể trả ngay câu trả lời đã chuẩn bị sẵn từ dữ liệu nội bộ mà không gọi model, ví dụ FAQ exact match. Khi đó cần kiểm tra:

- Nguồn dữ liệu có được truy cập bởi user/tenant hay không?
- Nội dung còn hiệu lực không?
- Có phân biệt kết quả truy hồi với instruction hệ thống không?
- Có cần ghi cặp user/assistant vào `ChatMemory`?
- Có gắn nguồn và trạng thái `EARLY_RESPONSE` để giám sát không?

Vector Store không tự thay `ChatMemoryRepository`. Việc bỏ qua Memory Advisor không có nghĩa dữ liệu không còn trong vector index; và xóa một message khỏi memory không tự xóa summary/embedding đã được tạo.

## 13. Xử lý ngoại lệ và short-circuit là hai đường khác nhau

**Trả response sớm** nghĩa là Advisor tạo response hợp lệ và trả về cho caller. **Ném exception** làm luồng xử lý lỗi của framework/ứng dụng được kích hoạt. Hai hành vi không giống nhau.

| Tình huống | Cách xử lý thường phù hợp | Hệ quả cần kiểm tra |
| --- | --- | --- |
| Người dùng chưa xác thực | Từ chối tại API/gateway | Không truy xuất bộ nhớ trái phép |
| Vượt quota có thông báo trong chat | Short-circuit có metadata hoặc HTTP 429 ở tầng API | Có lưu thông báo này không? |
| Input thiếu trường bắt buộc | Validation error hoặc response yêu cầu bổ sung | Tránh đưa input lỗi vào memory nếu không chủ đích |
| MongoDB không đọc được lịch sử | Trả lỗi có kiểm soát hoặc chính sách degrade rõ | Không âm thầm lấy lịch sử tenant khác hoặc dùng ID mặc định |
| Model timeout | Error/timeout handling | User input đã được lưu chưa? Response có partial không? |
| Cache hit hợp lệ | Trả response sớm | Có ghi nhận lượt hiển thị trong memory không? |

**Không nên chuyển mọi exception thành câu trả lời “thành công” của Assistant.** Điều đó có thể che lỗi hệ thống, làm sai thống kê và khiến memory chứa một phản hồi giả.

### Hậu xử lý khi exception

Nếu một Advisor phía trước dùng `try/finally`, phần `finally` có thể vẫn chạy khi nhánh sau ném exception. Nhưng code chỉ viết:

```java
ChatClientResponse response = chain.nextCall(request);
after(response);
return response;
```

thì `after(response)` có thể **không chạy** nếu `nextCall(...)` ném exception trước khi có response. Vì vậy cần test cả success, early response và error path, không suy rằng tất cả đều đến được logic after.

## 14. Streaming: dừng chuỗi nhưng vẫn phải đúng ngữ nghĩa reactive

Với gọi streaming, Advisor sử dụng `StreamAdvisor` và `StreamAdvisorChain`. Quyết định bỏ qua bước tiếp theo tương tự call sync: **không gọi `nextStream(...)`** nếu cần trả response sớm.

Pseudocode:

```java
Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {

    if (shouldReject(request)) {
        // Tạo publisher có response hợp lệ và kết thúc.
        return earlyResponseStream(request);
    }

    return chain.nextStream(request);
}
```

`earlyResponseStream(...)` là hàm ứng dụng, không phải API mặc định. Với Reactor, publisher cần tuân theo quy tắc hoàn tất, lỗi và hủy subscription. Đừng tự gọi `subscribe()` trong Advisor để kích hoạt nhánh tiếp theo rồi lại trả một stream khác; cách đó dễ gây gọi model hai lần hoặc bỏ sót cancel/error handling.

### Bốn điểm cần kiểm tra với stream

1. **Không gọi model:** một response sớm không được làm luồng downstream bị subscribe ngầm.
2. **Không ghi memory hai lần:** nếu memory Advisor ở trước, nó có thể xử lý luồng khi complete/cancel; cần đo hành vi của implementation thật.
3. **Không lưu partial thành câu trả lời hoàn chỉnh:** khi client hủy sau vài token, quyết định rõ phần nào được lưu.
4. **Trả trạng thái đúng:** endpoint có thể dùng HTTP status để biểu diễn từ chối trước khi mở SSE; sau khi stream đã bắt đầu, cách truyền lỗi và trạng thái khác với lời gọi đồng bộ.

Một Advisor chỉ triển khai `CallAdvisor` không mặc nhiên có cùng hành vi cho `.stream()`. Nếu ứng dụng dùng cả call và stream, chính sách chặn phải được kiểm thử ở **cả hai đường** và được triển khai tại vị trí phù hợp.

## 15. Tính nhất quán khi nhiều request cùng conversationId

Short-circuit không giải quyết được race condition trong memory.

Giả sử request A hợp lệ đi qua Memory Advisor, còn request B bị từ chối. B có thể đến trước hoặc sau A:

```text
A: memory.get(thread-1) -> lịch sử H
B: quota check -> early response
A: model -> answer A
A: memory.add(thread-1, new messages)
```

Nếu B bị chặn trước Memory Advisor, memory không có B. Nếu B đi qua Memory Advisor trước khi bị chặn, trạng thái có thể khác. Ngoài ra, retry hoặc hai request hợp lệ đồng thời vẫn có nguy cơ đọc cùng snapshot lịch sử rồi ghi chồng lên nhau.

Các kiểm soát cần cân nhắc:

- Xác định chính sách **một conversationId tại một thời điểm** nếu nghiệp vụ cần thứ tự hội thoại nghiêm ngặt.
- Dùng request ID hoặc idempotency key để phát hiện retry của cùng một lượt.
- Không coi `conversationId` là khóa chống duplicate; nó định danh **cuộc hội thoại**, không định danh **request**.
- Theo dõi các phản hồi sớm riêng với các lượt gọi model để không cộng trùng chi phí.
- Nếu có transcript archive độc lập, quyết định event nào cần append và xử lý lỗi ghi mỗi kho.

Trường hợp quota bị tính theo số lượt cũng cần định nghĩa “lượt” là **request nhận được, request hợp lệ, lượt gọi model, hay phản hồi thành công**. Nếu không, một cache hit hoặc early rejection có thể làm số liệu không nhất quán.

## 16. Quan sát và kiểm thử thứ tự Advisor

Không thể chỉ nhìn kết quả text của chatbot để kết luận chuỗi chạy đúng. Cần quan sát **Advisor nào được gọi** và **dữ liệu nào được ghi**.

### 16.1. Ví dụ Advisor đo thời gian ở nhánh thành công

```java
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

class TimingAdvisor implements CallAdvisor {

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        long started = System.nanoTime();
        try {
            return chain.nextCall(request);
        }
        finally {
            long durationNanos = System.nanoTime() - started;
            recordLatency(durationNanos);
        }
    }

    private void recordLatency(long nanos) {
        // Ứng dụng ghi metric, không log toàn văn prompt.
    }

    @Override
    public String getName() {
        return "timingAdvisor";
    }

    @Override
    public int getOrder() {
        return 1;
    }
}
```

Khi đặt bên ngoài GuardAdvisor, `finally` vẫn chạy nếu GuardAdvisor trả sớm hoặc ném exception. Điều đó **không** chứng minh model đã chạy, nên nên tách metric `model_invocation` khỏi `chat_request` và `early_response`.

### 16.2. Kịch bản test tối thiểu

| Kịch bản | Kỳ vọng về chuỗi | Kỳ vọng về memory |
| --- | --- | --- |
| Request hợp lệ | Guard → Memory → Model | Theo chính sách bộ nhớ với một lượt thành công |
| Bị từ chối bởi Guard đầu chuỗi | Guard trả sớm, không gọi Memory/Model | Không có ghi qua Memory Advisor bị bỏ qua |
| Guard ở sau Memory | Memory đã vào, Guard trả sớm | Phải test read/write thực tế; có thể có hậu xử lý |
| Cache hit trước Memory | Cache trả ngay | Không có ghi tự động qua Memory Advisor phía sau |
| Cache hit sau Memory | Memory vào, Cache trả sớm | Phải xác minh phản hồi cache có được lưu không |
| Lỗi từ model | Chuỗi đã đến model rồi lỗi | Có thể có message đã ghi, tùy implementation |
| Hai request cùng ID | Có thể đan xen | Kiểm tra thứ tự và trùng dữ liệu |
| Streaming bị hủy | Có cancel, không complete toàn bộ | Không coi partial response là complete nếu không có chủ đích |

### 16.3. Cách instrument không xâm phạm dữ liệu cá nhân

Log/metric có thể gồm:

- `requestId` đã được xử lý an toàn và `conversationId` được mask nếu cần.
- Tên Advisor và thời điểm enter/exit.
- `outcome`: `MODEL_COMPLETED`, `EARLY_REJECTED`, `CACHE_HIT`, `FAILED`.
- Số lượng message nạp từ memory và số message thực sự đưa vào prompt.
- Số lượt đọc/ghi `ChatMemoryRepository`, thời gian và lỗi.
- Số lần gọi model và token input/output thực tế nếu có.

**Không log nguyên văn nội dung hội thoại nhạy cảm** chỉ để quan sát thứ tự chain.

## 17. Bài thực hành: điều khiển một chuỗi có Memory Advisor

Hãy dùng `ChatClient` với `MessageChatMemoryAdvisor` và repository test, tạo một `QuotaAdvisor` như mục 5. Các thành phần giả lập quota và early response do ứng dụng định nghĩa; với phép thử đơn vị có thể mock `CallAdvisorChain` và các repository để đếm call.

### Bước 1: Đặt quota trước memory

Thiết lập order sao cho Guard chạy trước Memory Advisor. Gửi một request bị chặn với `conversationId = "test-A"` và xác nhận:

- `chain.nextCall(...)` không được gọi từ Guard.
- Không có truy vấn lịch sử qua Memory Advisor phía sau.
- Không có model invocation.
- Response sớm có nội dung và trạng thái mong đợi.

### Bước 2: Đặt quota sau memory

Thay đổi thứ tự có kiểm soát, gửi cùng loại request bị chặn. Quan sát:

- Memory Advisor có đọc `ChatMemory.get("test-A")` không?
- Có message nào được ghi sau khi Guard trả response sớm không?
- Nếu có, message đó thuộc vai trò gì và có phù hợp với chính sách lưu không?

Đừng suy luận kết quả bước này từ lý thuyết; **đọc trạng thái repository trước và sau** và kiểm tra version đang chạy.

### Bước 3: Thử cache hit

Đặt cache trước Memory Advisor, rồi sau Memory Advisor; mỗi lần gửi một câu FAQ đã có cache. Kiểm tra request có thực sự bỏ qua model không và lịch sử có nhận cặp hỏi–đáp cache hay không. Sau đó hỏi tiếp “Ý vừa nói là sao?” để đánh giá tính liên tục ngữ cảnh.

### Bước 4: Thử streaming và lỗi

- Gọi `.stream()` trên một yêu cầu bị chặn và xác nhận nhánh xử lý mong đợi.
- Thử model timeout và client hủy stream giữa chừng.
- Kiểm tra các thông điệp đã lưu, trạng thái lượt và metric.
- Xác nhận không ghi phản hồi dở dang thành AssistantMessage hoàn chỉnh nếu chính sách không cho phép.

### Bước 5: Phân quyền và ranh giới tenant

Giả lập request có conversation ID của người dùng khác. Backend phải từ chối **trước khi** bất kỳ Advisor nào truy xuất bộ nhớ hoặc truy hồi dữ liệu vector của tenant đó. Kiểm tra cache key không dùng chung thông tin riêng của các người dùng.

### Bước 6: Retry và concurrency

Gửi hai request hợp lệ đồng thời cùng hội thoại và một request bị chặn. Xác định thứ tự được lưu có phù hợp với UX và chính sách quota hay không. Retry một request bằng cùng idempotency key, quan sát có bị đếm quota/ghi message nhiều lần không.

### Câu hỏi tự kiểm tra

1. Nếu `CallAdvisor` không gọi `nextCall(request)`, điều gì xảy ra với các Advisor phía sau?
2. Vì sao Advisor phía trước vẫn có thể thực hiện `after` hoặc `finally` khi một Advisor phía sau trả sớm?
3. Khi Memory Advisor ở trước quota guard, có thể khẳng định memory không thay đổi vì model chưa được gọi không?
4. Vì sao việc liệt kê Advisor trước trong `defaultAdvisors(...)` không luôn đủ để đảm bảo thứ tự?
5. Cache hit trước Memory Advisor có thể làm hỏng tính liên tục hội thoại như thế nào?
6. Cache hit sau Memory Advisor có nguy cơ gì nếu cache key không có tenant/conversation scope?
7. `ChatMemory.CONVERSATION_ID` có tự xác thực quyền truy cập không?
8. Tại sao stream bị cancel cần cách xử lý khác với một response hoàn tất?
9. Việc log một lần `chat_request` có chứng minh đã có một `model_invocation` không?
10. Khi người dùng yêu cầu xóa bộ nhớ, các bản copy như cache, transcript và vector index có tự xóa khi short-circuit không?

## 18. Kết luận

**Short-circuit là quyết định điều khiển luồng:** Advisor trả response mà không gọi bước tiếp theo, nên các Advisor ở phía sau và mô hình có thể bị bỏ qua. Tuy nhiên các Advisor ở phía trước đã hoạt động vẫn có thể hậu xử lý; những tác động đã phát sinh như đọc repository, ghi audit hoặc cập nhật memory **không tự bị hoàn tác**.

Đối với module **SPRING_AI_MEMORY_ADVISORS**, điều này đặc biệt quan trọng khi kết hợp `MessageChatMemoryAdvisor`, `ChatMemory`, `ChatMemoryRepository`, `ChatClient` và Vector Store. Muốn bảo đảm lượt bị chặn không đọc hoặc ghi memory, hãy đặt kiểm tra quyền/hạn mức ở vị trí thích hợp và **kiểm chứng bằng test**. Muốn cache hit vẫn là một phần của hội thoại, hãy thiết kế đường ghi nhận rõ ràng và tránh trùng message. Với streaming, retry và nhiều request cùng ID, cần chính sách nhất quán riêng.

Quy tắc thực hành quan trọng nhất là: **luôn trả lời ba câu hỏi cho mỗi nhánh trả sớm — ai đã chạy, ai chưa chạy, và dữ liệu gì đã thay đổi?** Chỉ khi biết rõ điều đó, hệ thống mới có thể kiểm soát quyền riêng tư, chi phí và độ tin cậy của trí nhớ hội thoại.
