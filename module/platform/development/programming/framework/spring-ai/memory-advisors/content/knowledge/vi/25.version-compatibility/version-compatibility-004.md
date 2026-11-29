# Thay đổi yêu cầu conversationId và vị trí khóa MemoryAdvisor.CONVERSATION_ID

> **Chương:** Tương thích phiên bản  
> **Module:** `SPRING_AI_MEMORY_ADVISORS`  
> **Mục tiêu:** Tìm hiểu việc Spring AI di chuyển hằng số conversation ID qua các phiên bản, thay đổi từ ID mặc định sang ID **bắt buộc**, và di trú từ `ChatMemory` sang `Session Memory` mà không trộn dữ liệu người dùng.  
> **Phạm vi:** `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor`, `VectorStoreChatMemoryAdvisor`, `ChatClient` và các lớp Session Memory mới.  
> **Phiên bản đối chiếu:** Các mốc 1.0.0-RC1, 1.0.8, 2.0.0-M6, nhánh 2.0.x và 2.1.0. Ví dụ Java ghi rõ nhánh API; không trộn import giữa các nhánh.

## 1. Vấn đề: mã hôm qua chạy được, mã hôm nay không compile hoặc không còn nhớ

Bạn duy trì một ứng dụng trợ giảng Java với `ChatClient` và memory Advisor. Khi xem những tutorial viết ở các thời điểm khác nhau, có thể thấy ít nhất ba cách truyền conversation ID:

```java
// Ví dụ từ bản phát hành cũ hơn 1.0.0-RC1:
.advisors(a -> a.param(
        AbstractChatMemoryAdvisor.CHAT_MEMORY_CONVERSATION_ID_KEY, id))

// Ví dụ cho nhánh 1.x mới hơn và 2.0.x:
.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))

// Ví dụ cho Spring AI 2.1.x:
.advisors(a -> a.param(MemoryAdvisor.CONVERSATION_ID, id))
```

Kèm theo đó, mã cũ có thể:

- Dùng `ChatMemory.DEFAULT_CONVERSATION_ID`, một giá trị mặc định từng là `"default"`.
- Đặt `.conversationId("thread-123")` trực tiếp trên builder của memory Advisor.
- Gọi `getConversationId(context, fallback)` trong custom memory Advisor.
- Bắt `IllegalArgumentException` khi dùng memory Advisor truyền thống, nhưng gặp một loại lỗi khác khi chuyển sang Session Memory.
- Biết rõ key cần dùng nhưng dữ liệu conversation cũ không xuất hiện sau khi chuyển repository sang session store.

Đây **không phải cùng một thay đổi**. Có ít nhất ba trục độc lập:

1. **Tên/vị trí hằng số:** từ `AbstractChatMemoryAdvisor.CHAT_MEMORY_CONVERSATION_ID_KEY` → `ChatMemory.CONVERSATION_ID` → `MemoryAdvisor.CONVERSATION_ID`.
2. **Quy tắc cấp ID:** từ fallback ở một số bản cũ sang **bắt buộc đặt ID tường minh cho từng request**.
3. **Kiến trúc lưu trữ:** `ChatMemoryRepository` dùng snapshot, còn `Session Memory` của 2.1 lưu event; thay key không tự di chuyển dữ liệu.

**Mục tiêu học tập:** sau bài này, bạn xác định được đoạn code nào tương thích bản nào, sửa chính xác import/builder/context, thiết kế ID theo từng conversation, viết test hồi quy và lập kế hoạch migration không làm lộ/mất lịch sử.

## 2. Bảng thời gian: một bảng để không nhầm các mốc

| Giai đoạn | Vị trí hằng số nên dùng theo tài liệu | Conversation ID bắt buộc? | Ghi chú quan trọng |
| --- | --- | --- | --- |
| **Trước 1.0.0-RC1** (các milestone cũ) | `AbstractChatMemoryAdvisor.CHAT_MEMORY_CONVERSATION_ID_KEY` | Phụ thuộc bản; từng có fallback | Đừng copy API này sang 1.0-RC1+ |
| **Từ 1.0.0-RC1** | `ChatMemory.CONVERSATION_ID` | Tùy patch cụ thể trong giai đoạn đầu | Đổi **tên và chủ sở hữu hằng số** từ Advisor sang `ChatMemory` |
| **1.0.8** | `ChatMemory.CONVERSATION_ID` | **Có** với memory Advisor dựng sẵn | Upgrade Notes 1.0.8 loại `DEFAULT_CONVERSATION_ID` và builder `conversationId` |
| **Nhánh 1.1.x tương ứng** | `ChatMemory.CONVERSATION_ID` | Kiểm release notes patch đang chạy; các bản duy trì mới yêu cầu explicit | Không suy chỉ từ `major.minor` khi dùng các patch cũ |
| **2.0.0-M6 trở đi / 2.0.x** | `ChatMemory.CONVERSATION_ID` | **Có** | `MessageChatMemoryAdvisor` và `VectorStoreChatMemoryAdvisor` ném `IllegalArgumentException` nếu thiếu/null |
| **2.1.0** | **`MemoryAdvisor.CONVERSATION_ID`** | **Có** | Key được dời lên interface `MemoryAdvisor`, **giá trị chuỗi không đổi**; ChatMemory truyền thống deprecated |
| **3.0.0 (theo kế hoạch loại bỏ)** | Dùng API mục tiêu tại thời điểm phát hành | Phải kiểm tài liệu bản đích | Không dựa vào API 2.1 deprecated mà không có migration plan |

Đây là bảng **mốc thay đổi theo tài liệu chính thức**, không khẳng định mọi bản milestone/patch đều có cùng API. Nếu dùng 1.0.6, 1.0.8 hoặc 2.1 milestone, cần kiểm tra Javadoc **đúng phiên bản jar** thay vì chỉ trang “current”. Spring AI 2.1.0 đã là nhánh stable trong bộ tài liệu được đối chiếu cho bài này.

### 2.1. Ba thông điệp chính

- **Đổi hằng số** không đồng nghĩa đổi giá trị string đã lưu trong Advisor context.
- **Bỏ fallback** là thay đổi **hành vi runtime**: lời gọi thiếu ID từ trước có thể chạy, từ sau có thể ném lỗi.
- **Đổi kiến trúc memory** là thay đổi **persistence và lifecycle**, không phải chỉ thay import.

```mermaid
flowchart LR
    A["Trước 1.0 RC1<br/>AbstractChatMemoryAdvisor.<br/>CHAT_MEMORY_CONVERSATION_ID_KEY"]
    B["1.0 RC1 → 2.0.x<br/>ChatMemory.CONVERSATION_ID"]
    C["2.1.x<br/>MemoryAdvisor.CONVERSATION_ID"]
    A -->|"rename + move"| B
    B -->|"move key owner,<br/>same string"| C
    D["1.0.8 / 2.0 M6:<br/>require explicit ID"] -. "đổi hành vi, không chỉ đổi import" .-> B
    C --> E["SessionAdvisors.session(id)<br/>hoặc param cùng key"]
```

## 3. Vì sao conversation ID là hợp đồng bảo mật, không chỉ một tham số?

Mỗi memory Advisor cần xác định **thread nào** phải được đọc trước khi gửi prompt và ghi sau khi model hoàn tất. Nếu hai user cùng dùng ID `"default"`:

```text
User A: conversationId = "default"  → USER "Tôi học Java"
User B: conversationId = "default"  → USER "Tôi học Kotlin"
User A: "Tôi đang học gì?"           → memory chứa cả Java và Kotlin
```

Trong hệ nhiều tenant, đây có thể thành **lỗi truy cập chéo dữ liệu**. Bởi vậy việc loại bỏ default ID an toàn hơn mặc dù đòi ứng dụng truyền ID rõ ràng.

Một schema ID phù hợp cần:

- **Ổn định** qua mọi lượt của cùng thread; không tạo `UUID.randomUUID()` mới ở mỗi lần hỏi.
- **Phân biệt** giữa các thread; một user có nhiều thread thì không chỉ dùng `userId`.
- **Không trùng** giữa các tenant nếu repository/Vector Store dùng chung namespace.
- **Được cấp bởi backend** sau khi xác thực và kiểm quyền sở hữu thread; ID dạng UUID/opaque vẫn **không phải bằng chứng phân quyền**.
- **Không tiết lộ** raw email/PII trong key, prompt, log hay metric labels.
- **Không nhầm** `conversationId` với `requestId`: một thread có nhiều lượt và một lượt có thể có nhiều retry attempts.

### 3.1. Phân biệt những vùng dữ liệu mang chữ “param”

| API | Dữ liệu nằm ở đâu? | Memory Advisor có tự đọc không? |
| --- | --- | --- |
| `.advisors(a -> a.param(MemoryAdvisor.CONVERSATION_ID, id))` (2.1) | Advisor context của request | **Có** |
| `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` (2.0) | Advisor context của request | **Có** |
| `.system(s -> s.param("conversationId", id))` | Biến system prompt template | **Không** |
| `.user(u -> u.param("conversationId", id))` | Biến user prompt template | **Không** |
| `.options(...)` | Model options | **Không** |
| `chatMemory.add(id, messages)` | Memory repository của một ID | Không tự truyền ID vào `ChatClient.prompt()` kế tiếp |
| `VectorStoreChatMemoryAdvisor.TOP_K` | Kích thước truy hồi ngữ nghĩa | Không thay cho conversation ID |

Đưa ID vào câu system prompt như `"thread={conversationId}"` không làm Advisor nhận ID. Ngược lại, đưa ID vào Advisor context **không bắt model phải đọc chuỗi đó**; nó dành cho pipeline chọn memory.

## 4. Di chuyển khóa lần thứ nhất: trước RC1 → ChatMemory.CONVERSATION_ID

Spring AI Upgrade Notes “Upgrading to 1.0.0-RC1” nêu rõ:

```text
Tên cũ:
  AbstractChatMemoryAdvisor.CHAT_MEMORY_CONVERSATION_ID_KEY

Tên mới:
  ChatMemory.CONVERSATION_ID

Package mới:
  org.springframework.ai.chat.memory.ChatMemory
```

### 4.1. Ví dụ trước và sau

**Trước 1.0.0-RC1 — chỉ để đọc/migrate code cũ:**

```java
// Lịch sử API: không copy vào dự án 1.0-RC1+.
chatClient.prompt()
        .user("Bạn nhớ tên bài hôm trước không?")
        .advisors(a -> a.param(
                AbstractChatMemoryAdvisor.CHAT_MEMORY_CONVERSATION_ID_KEY,
                conversationId))
        .call()
        .content();
```

**1.0.0-RC1+ / nhánh 2.0.x:**

```java
import org.springframework.ai.chat.memory.ChatMemory;

chatClient.prompt()
        .user("Bạn nhớ tên bài hôm trước không?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

**Không nhập nhằng:** đổi tên hằng số không có nghĩa mọi phiên bản từ RC1 đã bỏ fallback. Việc **bắt buộc cấp ID** được ghi thành một thay đổi riêng ở những phiên bản sau.

### 4.2. TOP_K cũng thay đổi tên ở mốc RC1, nhưng không cùng nhiệm vụ

Upgrade Notes 1.0.0-RC1 còn đổi:

```text
VectorStoreChatMemoryAdvisor.CHAT_MEMORY_RETRIEVE_SIZE_KEY
    → VectorStoreChatMemoryAdvisor.TOP_K

VectorStoreChatMemoryAdvisor.DEFAULT_CHAT_MEMORY_RESPONSE_SIZE
    → VectorStoreChatMemoryAdvisor.DEFAULT_TOP_K
       (giá trị mặc định đổi từ 100 sang 20)
```

`TOP_K` là **số kết quả semantic search**, không phải ID conversation. Việc thấy hai hằng số cùng nằm trong ví dụ `.advisors(...param(...))` không làm chúng có thể thay thế nhau.

## 5. Thay đổi hành vi: conversation ID bắt buộc, không có default

Đây là thay đổi quan trọng nhất đối với chương trình nhiều người dùng. Official Upgrade Notes ghi:

- **Nhánh 1.0:** ở bước nâng lên **1.0.8**, các memory Advisor có sẵn yêu cầu conversation ID rõ ràng; `DEFAULT_CONVERSATION_ID` bị bỏ.
- **Nhánh 2.0:** ở bước nâng lên **2.0.0-M6**, `MessageChatMemoryAdvisor` và `VectorStoreChatMemoryAdvisor` yêu cầu `ChatMemory.CONVERSATION_ID` trên từng lời gọi.

Trên các nhánh đó, **thiếu hoặc null** sẽ gây `IllegalArgumentException` tại Advisor, thường trước khi model hoàn tất. Không có một ID dùng chung mà framework âm thầm cấp.

### 5.1. Dấu hiệu và nguyên nhân

```java
// Có Memory Advisor trong ChatClient, nhưng thiếu conversation ID.
String answer = chatClient.prompt()
        .user("Tôi đang học gì?")
        .call()
        .content();
```

**Cách sửa 2.0.x:**

```java
import org.springframework.ai.chat.memory.ChatMemory;

String answer = chatClient.prompt()
        .user("Tôi đang học gì?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, canonicalConversationId))
        .call()
        .content();
```

**Cách sửa 2.1.x:**

```java
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

String answer = chatClient.prompt()
        .user("Tôi đang học gì?")
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, canonicalConversationId))
        .call()
        .content();
```

`canonicalConversationId` ở cả hai ví dụ phải là `String` ổn định và đã được service xác minh quyền.

### 5.2. Những cách “sửa lỗi” sai

- Dùng `.advisors(a -> a.param("conversationId", id))`: đây **không phải** key của Memory Advisor.
- Đưa `id` vào system/user prompt template: **không** cấp context cho Advisor.
- Tự đặt fallback `"default"` cho toàn bộ ứng dụng: có thể trộn ký ức giữa các user.
- Sinh một UUID mới **cho từng request**: Advisor hết lỗi nhưng không nhớ các lượt trước.
- Bỏ memory Advisor để tránh exception: ứng dụng mất chức năng lưu/truy xuất ngữ cảnh.
- Chỉ đặt ID ở `ChatClient.Builder` theo API cũ: builder `conversationId(...)` đã bị loại ở các bản đổi hành vi.

### 5.3. Kiểm tra kiểu và phạm vi trước model call

```java
String requireCanonicalId(String id) {
    if (id == null || id.isBlank()) {
        throw new IllegalArgumentException(
                "Conversation ID must be a nonblank String");
    }
    return id;
}
```

Helper này chỉ kiểm tra **cú pháp**. Authorization phải dựa trên identity và ownership DB trước khi gọi `requireCanonicalId`. ID trông hợp lệ không có nghĩa request được phép đọc hội thoại.

## 6. Các API bị loại bỏ khi yêu cầu ID trở thành bắt buộc

### 6.1. Không còn ChatMemory.DEFAULT_CONVERSATION_ID

```java
// CŨ: không compile ở các nhánh đã loại constant.
String conversationId = ChatMemory.DEFAULT_CONVERSATION_ID;
```

Sửa thành ID được lấy từ thread:

```java
// Ví dụ: service đã xác minh user có quyền với threadId.
String conversationId =
        conversationAccess.requireOwnedConversationId(identity, threadId);
```

Đừng thay một hằng default bằng chuỗi `"default"` tự viết. Nó che lỗi compile nhưng giữ lại chính rủi ro trộn hội thoại mà thay đổi API muốn giải quyết.

### 6.2. Không còn conversationId(String) trong builder memory Advisor

**Code cũ — minh họa, không compile trên 2.0.0-M6+:**

```java
var advisor = MessageChatMemoryAdvisor.builder(chatMemory)
        .conversationId("thread-123")
        .build();
```

**Code mới — lắp Advisor một lần, cấp ID khi gọi:**

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String answer = client.prompt()
        .user("Giải thích Spring AI.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, canonicalConversationId))
        .call()
        .content();
```

Với `VectorStoreChatMemoryAdvisor` cũng không đặt `conversationId` trong builder trên nhánh đã thay đổi; dùng cùng key request.

### 6.3. getConversationId(context, fallback) bị bỏ

Trong API Memory Advisor 2.0:

```java
// CŨ — dạng helper dùng fallback:
String id = getConversationId(context, defaultConversationId);

// MỚI — yêu cầu context có ID:
String id = getConversationId(context);
```

Nếu đã tự viết subclass/custom Advisor, hãy cập nhật call site và bỏ field `defaultConversationId`. **Không** bắt exception rồi trả `"default"`: vừa phá ngữ nghĩa API mới vừa tạo rủi ro bảo mật.

## 7. Di chuyển khóa lần thứ hai: ChatMemory → MemoryAdvisor trong 2.1

Đây là trọng tâm của tiêu đề bài. Spring AI 2.1 giới thiệu Session Memory và cần một tên context key **chung cho cả memory truyền thống lẫn session memory**. Vì vậy hằng số được đưa lên:

```java
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

String advisorContextKey = MemoryAdvisor.CONVERSATION_ID;
```

`MemoryAdvisor` là interface ở package `org.springframework.ai.chat.client.advisor.api`. Nó vừa là **marker interface** cho các Advisor sở hữu vòng đời memory, vừa định nghĩa khóa chung. `BaseChatMemoryAdvisor` kế thừa interface này. `DefaultChatClient` dùng marker để nhận biết memory advisor, tránh tự thêm bản quản lý memory trùng khi đã có một Advisor phụ trách.

### 7.1. Điểm quan trọng nhất: **vị trí thay đổi, giá trị không đổi**

Theo Spring AI 2.1 Upgrade Notes:

```text
ChatMemory.CONVERSATION_ID
        |
        | cùng giá trị context String
        v
MemoryAdvisor.CONVERSATION_ID

Giá trị string: "chat_memory_conversation_id"
```

Nghĩa là trong môi trường **2.1 có cả API legacy**, request cũ đã truyền `ChatMemory.CONVERSATION_ID` vẫn dùng **cùng key** để chạm tới session advisor mới. Đây là **tương thích về runtime context**, không phải lời khuyên tiếp tục phụ thuộc vào một API deprecated khi viết code mới.

### 7.2. Code so sánh hai nhánh

**Spring AI 2.0.x — compile với dependency 2.0.x:**

```java
import org.springframework.ai.chat.memory.ChatMemory;

String answer = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call().content();
```

**Spring AI 2.1.x — import được ưu tiên cho code mới:**

```java
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

String answer = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, conversationId))
        .call().content();
```

**Cảnh báo source compatibility:** nếu dự án **đang biên dịch bằng 2.0.x** mà IDE không tìm thấy `MemoryAdvisor.CONVERSATION_ID`, đừng ép sử dụng import 2.1. Hãy tiếp tục dùng `ChatMemory.CONVERSATION_ID` trên nhánh 2.0.x. Sự bằng nhau của **giá trị chuỗi** không có nghĩa mọi bản jar đều khai báo hằng số tại **cùng class/interface**.

### 7.3. Vì sao không hard-code chuỗi?

```java
// Có thể đúng về giá trị trong những bản đang học:
.advisors(a -> a.param("chat_memory_conversation_id", conversationId))

// Nhưng tốt hơn là dùng hằng được công bố bởi đúng API đích:
.advisors(a -> a.param(MemoryAdvisor.CONVERSATION_ID, conversationId))
```

Hard-code literal làm giảm lỗi compile khi chuyển phiên bản nhưng dễ che sai dependency và mất kiểm soát khi framework đổi hợp đồng trong tương lai. **Giữ tên constant theo BOM đang dùng**, thêm test tương thích và áp dụng migration có chủ đích.

## 8. getConversationId(context) được chuyển lên MemoryAdvisor

Spring AI 2.1 không chỉ di chuyển hằng số. Theo Upgrade Notes:

```text
Spring AI 2.0.x:
BaseChatMemoryAdvisor.getConversationId(context)

Spring AI 2.1.x:
MemoryAdvisor.getConversationId(context)
    BaseChatMemoryAdvisor inherits
```

Điều này có hai tác động:

1. Custom Advisor dựa trên `BaseChatMemoryAdvisor` **không cần đổi lời gọi** `getConversationId(context)` chỉ vì method moved; method được kế thừa từ `MemoryAdvisor`.
2. Custom memory Advisor khác có thể dùng hợp đồng chung từ `MemoryAdvisor` để đọc ID theo context key chuẩn, thay vì mỗi nhóm tự phát minh key `"conversationId"`.

### 8.1. Không nhầm ba chữ ký từng tồn tại

| Giai đoạn | Phương thức | Ý nghĩa |
| --- | --- | --- |
| Bản cũ cho phép fallback | `getConversationId(context, defaultConversationId)` | Nếu thiếu ID, có thể dùng fallback |
| Nhánh yêu cầu explicit ID, trước 2.1 | `BaseChatMemoryAdvisor.getConversationId(context)` | Bắt buộc có ID |
| Nhánh 2.1 | `MemoryAdvisor.getConversationId(context)` | Cùng khái niệm, owner chuyển lên interface chung |

Đừng gộp thay đổi `(Map, String) → (Map)` với thay đổi owner method `BaseChatMemoryAdvisor → MemoryAdvisor`: **hai mốc lịch sử khác nhau**.

### 8.2. Kiểm tra trong custom Advisor 2.1

```java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

// Mã trong một custom advisor đã implement MemoryAdvisor
// (và interface xử lý call/stream phù hợp).
String conversationId = getConversationId(request.context());
```

Nếu chỉ muốn validate context trong một generic `CallAdvisor` (không phải `MemoryAdvisor`), có thể đọc và kiểm tra thủ công:

```java
Object raw = request.context().get(MemoryAdvisor.CONVERSATION_ID);
if (!(raw instanceof String id) || id.isBlank()) {
    throw new IllegalArgumentException(
            "Missing or invalid conversation ID");
}
return chain.nextCall(request);
```

Đoạn trên là **phần thân method trong custom CallAdvisor**. Nó kiểm tra **đúng tên/kiểu key**, **không tự kiểm tra quyền sở hữu** của thread. Đừng cho một custom Advisor trace ghi đè key này để nhét `requestId` hoặc `tenantId`.

## 9. Session Memory 2.1: cùng key nhưng khác vòng đời

Spring AI 2.1 đánh dấu các API legacy sau là **deprecated**, định hướng loại bỏ trong 3.0:

- `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository` và `InMemoryChatMemoryRepository`.
- `MessageChatMemoryAdvisor`.
- Các repository chat memory JDBC, Cassandra, Neo4j, MongoDB và Redis cùng phần auto-configuration liên quan.

Theo Upgrade Notes 2.1, **`VectorStoreChatMemoryAdvisor` không bị deprecated** trong nhóm thay đổi này. API legacy vẫn **hoạt động** ở 2.1; deprecated không có nghĩa được xóa ngay khi ứng dụng nâng lên 2.1.

**Session Memory** lưu sự kiện hội thoại theo dạng **append-only event log**, sau đó tạo view phù hợp để gửi model. Vì vậy compaction/window không làm mất history gốc như snapshot `MessageWindowChatMemory`.

### 9.1. Bảng dịch thuật ngữ và API

| Chat Memory truyền thống | Session Memory 2.1 |
| --- | --- |
| `MessageChatMemoryAdvisor.builder(chatMemory)` | `SessionAdvisors.builder(sessionService)` |
| `ChatMemory.CONVERSATION_ID` | `MemoryAdvisor.CONVERSATION_ID` hoặc `SessionAdvisors.session(id)` |
| `MessageWindowChatMemory.maxMessages(n)` | Window/filter và compaction trên session advisor |
| `chatMemory.get(id)` | `sessionService.getActiveMessages(id)` |
| `chatMemory.add(id, messages)` | `sessionService.appendMessage(id, message)` / event append phù hợp |
| `chatMemory.clear(id)` | `sessionService.delete(id)` |
| `ChatMemoryRepository` | `SessionRepository` |
| `InMemoryChatMemoryRepository` | `InMemorySessionRepository` |
| `JdbcChatMemoryRepository` | `JdbcSessionRepository` |

**Không lấy bảng này làm “search-replace source code” một cách máy móc.** Session là mô hình dữ liệu/event khác, có logic tạo session, tool events, retention và persistence riêng. Các contract tests về ordering/role/compaction phải được điều chỉnh.

### 9.2. Lắp SessionAdvisors cho 2.1

Với `sessionService` đã được khởi tạo:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String answer = client.prompt()
        .user("Tôi đang học nội dung nào?")
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

`SessionAdvisors` nằm ở `org.springframework.ai.session.advisor.SessionAdvisors`, thuộc module `spring-ai-session-advisor`; `sessionService` là service do cấu hình Session Memory cung cấp. Ví dụ tập trung vào **vị trí khóa**.

**Cú pháp ngắn gọn được Spring AI khuyến nghị:**

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String answer = client.prompt()
        .user("Tôi học gì ở lượt trước?")
        .advisors(SessionAdvisors.session(conversationId))
        .call()
        .content();
```

`SessionAdvisors.session(conversationId)` đặt **cùng context key** mà `MemoryAdvisor.CONVERSATION_ID` đại diện. Đây là phương thức tiện ích, **không** phải một session mặc định dùng chung.

### 9.3. SessionMemoryAdvisor có key SESSION_ID_CONTEXT_KEY

Tài liệu Session ChatClient integration ghi:

```text
SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY
     == "chat_memory_conversation_id"
     == MemoryAdvisor.CONVERSATION_ID
```

Vì thế ba cách chọn session ở 2.1 thể hiện cùng một **giá trị ID**:

```java
// Cách 1: key chung, ưu tiên khi cần dùng với generic MemoryAdvisor
.advisors(a -> a.param(MemoryAdvisor.CONVERSATION_ID, conversationId))

// Cách 2: hằng của SessionMemoryAdvisor
.advisors(a -> a.param(
        SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY, conversationId))

// Cách 3: shortcut của SessionAdvisors
.advisors(SessionAdvisors.session(conversationId))
```

Không nên **đồng thời truyền cả ba với các ID khác nhau** trong cùng request. Nếu hai component sử dụng cùng key nhưng service gán hai giá trị, lần ghi cuối có thể thắng hoặc cấu hình có thể gây xung đột khó đoán.

### 9.4. Loại exception: đừng dựa vào một catch duy nhất

Trên tài liệu Spring AI 2.1:

- `MessageChatMemoryAdvisor`/`VectorStoreChatMemoryAdvisor` legacy yêu cầu conversation ID, thiếu/null thường ném `IllegalArgumentException`.
- `SessionMemoryAdvisor` khi thiếu session ID có thể ném `IllegalStateException` theo contract Session API.

Vì vậy không nên viết test chung `assertThrows(IllegalArgumentException.class, ...)` rồi cho rằng nó áp dụng cho **mọi** loại memory Advisor trong mọi phiên bản. Test theo đúng framework component/version đang dùng.

## 10. Cùng key không làm dữ liệu cũ xuất hiện trong SessionRepository

Đây là lỗi migration dễ bỏ sót: khi chuyển từ `MessageChatMemoryAdvisor` sang `SessionAdvisors`, ứng dụng vẫn truyền **đúng** `"chat_memory_conversation_id"` và dùng cùng ID, nhưng lịch sử cũ có thể biến mất.

Vì sao? Spring AI Session Migration guide khẳng định **hai kho không dùng chung bảng lưu**. Ví dụ `JdbcChatMemoryRepository` có thể lưu chat memory tại `SPRING_AI_CHAT_MEMORY`, trong khi `JdbcSessionRepository` đọc schema/session tables của riêng nó.

```mermaid
flowchart TD
    ID["Cùng conversationId<br/>cùng context key"] --> OLD["MessageChatMemoryAdvisor"]
    ID --> NEW["SessionAdvisors"]
    OLD --> REPO[("ChatMemoryRepository<br/>snapshot / window")]
    NEW --> SESSION[("SessionRepository<br/>append-only events")]
    REPO -. "KHÔNG tự đồng bộ hoặc tự copy" .-> SESSION
```

### 10.1. Kế hoạch migration dữ liệu tối thiểu

1. **Chụp inventory:** những conversation ID nào có history trong repository cũ, tenant/owner là ai; repository có lưu tool/media/metadata đầy đủ hay không.
2. **Chọn nguồn dữ liệu chuẩn:** chat history/event log đầy đủ nếu có; `MessageWindowChatMemory` thường chỉ giữ một cửa sổ và có thể đã eviction lượt cũ.
3. **Map sang events/session:** giữ role, thứ tự, tool call ID/response, timestamps và security scope theo schema Session.
4. **Import/verify:** tạo session đúng ownership, nạp events theo thứ tự, kiểm số lượng và dữ liệu mẫu/role, không vô tình duplicate.
5. **Cutover có kiểm soát:** đảm bảo người dùng không đồng thời ghi hai hệ thống sai thứ tự, hoặc có dual-write/outbox idempotent nếu thật sự cần.
6. **Rollout/rollback:** trước khi chuyển traffic, có kế hoạch rollback và giữ nguyên lệnh xóa dữ liệu/retention.
7. **Xóa và quyền riêng tư:** việc `sessionService.delete(id)` không tự xóa `VectorStoreChatMemoryAdvisor`, history DB, cache hoặc backup.

**Không dùng cùng ID để giả định dữ liệu hai kho đã thống nhất.** Chỉ khi đã import và kiểm chứng dữ liệu mới có thể tuyên bố “cùng conversation được tiếp nối” sau migration.

### 10.2. Khả năng backend cũng khác

Theo tài liệu Session Memory hiện hành, JDBC Session Repository hỗ trợ nhóm SQL gồm PostgreSQL, MySQL, MariaDB, SQL Server và H2. Các backend Cassandra, Neo4j, MongoDB, Redis đã có repository **chat memory** truyền thống nhưng không nhất thiết có sẵn **SessionRepository** tương ứng tại cùng thời điểm. Nếu ứng dụng cần tiếp tục dùng backend đó, phải xác minh support matrix của bản đã pin, có thể cần tự triển khai `SessionRepository` cùng contract tests.

Không chọn version chỉ dựa trên việc `MemoryAdvisor.CONVERSATION_ID` compile; còn phải kiểm module storage, starter, Spring Boot/Java, codec, tool events và thao tác xóa.

## 11. Viết service thống nhất cấp ID đúng cho mọi API

Hằng số nên được chọn theo phiên bản; **cách cấp conversation ID cho user** nên ổn định dù phiên bản nào. Đưa logic này vào tầng service, thay vì dựa vào controller tự ghép chuỗi.

Ví dụ cho **Spring AI 2.1.x**:

```java
package com.example.learning.chat;

import java.util.Objects;
import java.util.UUID;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.stereotype.Service;

// Kiểu nghiệp vụ của ứng dụng, không phải Spring AI API.
record VerifiedPrincipal(String tenantId, String userId) {}

interface ConversationAccess {
    // Kiểm ownership tại DB và trả về ID chuẩn tắc của thread.
    String requireOwnedConversation(
            VerifiedPrincipal principal, UUID threadId);
}

@Service
public final class VersionAwareChatService {

    private final ChatClient chatClient;
    private final ConversationAccess access;

    public VersionAwareChatService(
            ChatClient chatClient, ConversationAccess access) {
        this.chatClient = Objects.requireNonNull(chatClient);
        this.access = Objects.requireNonNull(access);
    }

    public String ask(
            VerifiedPrincipal principal,
            UUID threadId, String question) {

        if (principal == null || threadId == null
                || question == null || question.isBlank()) {
            throw new IllegalArgumentException("Invalid chat request");
        }

        String id = access.requireOwnedConversation(principal, threadId);
        if (id == null || id.isBlank()) {
            throw new IllegalStateException(
                    "Authorized conversation ID unavailable");
        }

        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        MemoryAdvisor.CONVERSATION_ID, id))
                .call()
                .content();
    }
}
```

### 11.1. Cách dùng service trên 2.0.x

Chỉ thay **import và key** tại một chỗ trong source:

```java
import org.springframework.ai.chat.memory.ChatMemory;

// Trong method ask() của phiên bản 2.0.x:
return chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
        .call()
        .content();
```

Phần `ConversationAccess`, kiểm tra `principal`/`threadId` và quy tắc ID **không đổi**. Tập trung phần khác biệt framework ở một wrapper giúp việc di trú dễ kiểm soát. Có thể tạo một adapter/strategy theo module version, nhưng tránh auto-detect API bằng reflection nếu application đã pin một BOM cụ thể: lỗi compile có chủ đích hữu ích hơn silent fallback.

### 11.2. Một thread có nhiều lượt, ID phải giữ nguyên

```text
tenant-A, user-1, thread-Java  → conversation C-J
  request R1: "Học Java class"          → C-J
  request R2: "Học Java interface"      → C-J

tenant-A, user-1, thread-Spring → conversation C-S
  request R3: "Học Spring AI"           → C-S

tenant-B, user-2, thread-Java  → conversation C-B
  request R4: "Học Java class"          → C-B
```

C-J, C-S và C-B phải khác nhau khi cùng kho memory/VectorStore. Service không nên tạo UUID mới cho **mỗi lần hỏi**; nếu người dùng cố ý tạo thread mới, lúc đó cấp một ID mới và lưu mapping.

### 11.3. Call và stream phải cùng chính sách ID

```java
import reactor.core.publisher.Flux;

// Đoạn nằm trong service có chatClient và access.
public Flux<String> streamAnswer(
        VerifiedPrincipal principal, UUID threadId, String question) {

    String id = access.requireOwnedConversation(principal, threadId);
    if (id == null || id.isBlank()) {
        return Flux.error(new IllegalStateException(
                "Conversation is not accessible"));
    }
    return chatClient.prompt()
            .user(question)
            .advisors(a -> a.param(
                    MemoryAdvisor.CONVERSATION_ID, id))
            .stream()
            .content();
}
```

**Chú ý reactive:** một `Flux` có thể subscribe sau khi method trả về. Nếu thread chuyển `DELETING` trong khoảng chờ, service/storage vẫn cần write gate hoặc fencing để ngăn request cũ ghi memory muộn. Đừng giữ `conversationId` trong mutable singleton field hay `ThreadLocal` và trông chờ nó có cùng giá trị ở mọi scheduler.

## 12. Những lỗi compile và runtime trong quá trình nâng cấp

| Triệu chứng | Nguyên nhân thường gặp | Hành động có chủ đích |
| --- | --- | --- |
| `cannot find symbol: CHAT_MEMORY_CONVERSATION_ID_KEY` | Code tiền RC1 chạy trên RC1+ | Chuyển sang `ChatMemory.CONVERSATION_ID` |
| `cannot find symbol: DEFAULT_CONVERSATION_ID` | Hằng default bị loại trên patch/bản mới | Cấp ID per-thread, không dùng `"default"` chung |
| `cannot find symbol: conversationId(String)` trong builder | Builder không còn nhận default ID | Truyền param vào từng `ChatClient.prompt()` |
| `getConversationId(Map,String)` không compile | Helper fallback đổi chữ ký | Chuyển sang `getConversationId(context)` |
| `MemoryAdvisor.CONVERSATION_ID` không tìm thấy khi build 2.0 | Dùng source của 2.1 với 2.0 jar | Dùng `ChatMemory.CONVERSATION_ID` trong 2.0 |
| `ChatMemory.CONVERSATION_ID` deprecated trên 2.1 | Key owner đã chuyển sang MemoryAdvisor | Dùng `MemoryAdvisor.CONVERSATION_ID` cho code mới |
| `IllegalArgumentException` trước model | Memory Advisor legacy thiếu/null ID | Kiểm `.advisors(a -> a.param(...))` |
| `IllegalStateException` khi dùng Session Memory | Session ID chưa được cấp | Dùng `SessionAdvisors.session(id)` hoặc key tương ứng |
| Chạy nhưng không nhớ sau mỗi request | ID bị đổi, RAM khác node, Advisor chưa gắn | Kiểm ID stability, repository/Advisor |
| Nâng 2.1 thì không thấy history cũ | SessionRepository khác ChatMemoryRepository | Lập kế hoạch import/dual-read có kiểm soát |
| Model thấy ký ức của user khác | ID chung, thiếu ownership, custom Advisor ghi đè | Ngừng phục vụ đường rò dữ liệu, sửa scope/ACL |
| Memory đúng nhưng semantic retrieval sai | Index/metadata/TOP_K khác hoặc migration vector thiếu | Kiểm VectorStore scoped theo conversation |

### 12.1. Lỗi cú pháp hay lỗi kiến trúc?

**Lỗi cú pháp:** import `MemoryAdvisor` không tồn tại trong 2.0 jar. Sửa đúng constant theo phiên bản.

**Lỗi hành vi:** bỏ ID thì Advisor ném exception trên phiên bản yêu cầu explicit ID. Sửa request.

**Lỗi dữ liệu:** vẫn cùng key, model lại quên sau khi chuyển sang session store. Cần di chuyển history giữa **hai kho**.

**Lỗi bảo mật:** cả A và B đều dùng `"default"` hoặc controller tin ID do B cung cấp. Không giải quyết bằng chỉ đổi constant; phải sửa authorization và key partitioning.

## 13. JUnit: test tương thích khóa trên Spring AI 2.1

Một bộ test hồi quy nhỏ có thể chứng minh **hằng số mới và cũ trỏ cùng context string**, đồng thời xác minh không chấp nhận những tên khóa tự đặt sai.

```java
package com.example.learning.compatibility;

import static org.junit.jupiter.api.Assertions.*;
import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

class MemoryAdvisorConversationKeyTest {

    @Test
    @SuppressWarnings("deprecation") // Chỉ dùng để kiểm migration.
    void legacyAndNewConstantsShareTheSameKey() {
        assertEquals(
                "chat_memory_conversation_id",
                MemoryAdvisor.CONVERSATION_ID);

        assertEquals(
                ChatMemory.CONVERSATION_ID,
                MemoryAdvisor.CONVERSATION_ID);
    }

    @Test
    void onlyTheDocumentedKeySelectsConversation() {
        Map<String, Object> context = new HashMap<>();
        context.put("conversationId", "wrong-alias");

        assertNull(context.get(MemoryAdvisor.CONVERSATION_ID));

        context.put(MemoryAdvisor.CONVERSATION_ID, "conv-A");
        assertEquals(
                "conv-A",
                context.get(MemoryAdvisor.CONVERSATION_ID));
    }
}
```

**Giới hạn:** test này chạy khi dependency **2.1.x** khai báo cả `MemoryAdvisor.CONVERSATION_ID` và legacy `ChatMemory.CONVERSATION_ID`. Nếu project **2.0.x**, nó sẽ không compile do constant mới không tồn tại; đó là một giới hạn phiên bản có chủ đích, không phải lý do để hard-code hằng.

### 13.1. Test quy tắc cùng khóa trên Session Memory

Với **2.1 Session Advisor** trên classpath, có thể kiểm tra:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

import org.springframework.ai.session.advisor.SessionMemoryAdvisor;
@Test
void sessionContextKeyMatchesSharedMemoryKey() {
    assertEquals(
            MemoryAdvisor.CONVERSATION_ID,
            SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY);
}
```

`SessionMemoryAdvisor` thuộc module tích hợp session advisor. Ví dụ chỉ kiểm tra contract **key equality**; việc session có tồn tại hay chưa, tự tạo, event append và loại exception cần integration test với `SessionService`.

### 13.2. Test hai phiên bản không nhất thiết cùng một source file

Không nên viết một Java source import cả API chưa có ở nhánh 2.0, rồi yêu cầu nó compile dưới 2.0 và 2.1. Có thể dùng:

```text
common application tests:
  canonical conversation ID, scope, access policy

build with Spring AI 2.0.x:
  ChatMemory.CONVERSATION_ID / MessageChatMemoryAdvisor
  tests of ChatMemoryRepository and window

build with Spring AI 2.1.x:
  MemoryAdvisor.CONVERSATION_ID / SessionAdvisors
  tests of SessionRepository and event view
```

Chạy **ma trận build theo BOM đã pin** trong CI hoặc ở một branch migration; tách fixture/schema nếu API source-level không tương thích. Dùng dependency lock/BOM để tránh test chạy trên Javadoc 2.1 nhưng classpath thật lại ở 2.0.

## 14. JUnit: kiểm thử thiếu ID và cách ly hội thoại

Mục tiêu không phải “mô hình trả lời đúng” mà là **không cho một request thiếu ID đi vào model, và các ID khác nhau không trộn memory**.

Ví dụ dưới dùng **Spring AI 2.0.x** và model giả:

```java
package com.example.learning.compatibility;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;
import java.util.List;
import org.junit.jupiter.api.Test;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

class ExplicitConversationIdTest {

    @Test
    void missingIdFailsBeforeCallingTheModel() {
        ChatModel model = mock(ChatModel.class);
        ChatMemory memory = MessageWindowChatMemory.builder().build();
        ChatClient client = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();

        assertThrows(IllegalArgumentException.class,
                () -> client.prompt().user("U1").call().content());
        verify(model, never()).call(any(Prompt.class));
    }

    @Test
    void distinctConversationsDoNotShareStoredMessages() {
        ChatModel model = mock(ChatModel.class);
        when(model.call(any(Prompt.class)))
                .thenReturn(new ChatResponse(List.of(
                        new Generation(new AssistantMessage("A")))));

        ChatMemory memory = MessageWindowChatMemory.builder()
                .maxMessages(10)
                .build();
        ChatClient client = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();

        client.prompt().user("U1-C1")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "C1"))
                .call().content();
        client.prompt().user("U2-C1")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "C1"))
                .call().content();
        client.prompt().user("U1-C2")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "C2"))
                .call().content();

        assertEquals(
                List.of("U1-C1", "A", "U2-C1", "A"),
                memory.get("C1").stream().map(Message::getText).toList());
        assertEquals(
                List.of("U1-C2", "A"),
                memory.get("C2").stream().map(Message::getText).toList());

        verify(model, times(3)).call(any(Prompt.class));
    }
}
```

Trong **2.1 legacy ChatMemory**, có thể làm bài test tương tự với `MemoryAdvisor.CONVERSATION_ID` (vẫn dùng key bằng nhau). Nếu chuyển hẳn sang Session Memory, hãy kiểm sự kiện/session views thay vì assert trên `ChatMemory.get(...)`.

### 14.1. Kiểm thử cross-tenant ở service

Các test với string `"C1"` và `"C2"` chứng minh repository **chia theo khóa**, nhưng chưa chứng minh người A không thể yêu cầu ID C2. Cần thêm:

```text
Given: tenant-A owns thread-A
       tenant-B owns thread-B

When:  authenticated A tries to ask(thread-B, question)
Then:  ConversationAccess.requireOwnedConversation denies
       ChatClient is NOT invoked
       repository and VectorStore for B remain unchanged
```

Đây là test **quyền truy cập nghiệp vụ**, không có trong Spring AI built-in memory advisor. Không dùng test “ID là UUID nên khó đoán” thay cho authorization.

## 15. Tương thích dependency: không chỉ xem một import

Trong Spring AI, BOM và Spring Boot version ảnh hưởng đến những class thực sự có trên classpath. Tài liệu “Upgrading to 2.1.0” ghi **Spring AI 2.1 xây trên Spring Boot 4.2**, còn **Spring AI 2.0 trên Spring Boot 4.1**. Khi nâng hai nhánh này, kiểm tra đồng bộ dependency, không chỉ sửa dòng `import MemoryAdvisor`.

### 15.1. Bảng kiểm tra trước khi build

| Thành phần | Nhánh 2.0.x | Nhánh 2.1.x |
| --- | --- | --- |
| Spring Boot nền | Theo compatibility matrix 2.0 (4.1) | Theo Upgrade Notes 2.1 (4.2) |
| Key chính | `ChatMemory.CONVERSATION_ID` | `MemoryAdvisor.CONVERSATION_ID` |
| Short-term memory | `MessageWindowChatMemory` + `MessageChatMemoryAdvisor` | Legacy vẫn chạy nhưng deprecated; nên đánh giá Session |
| Repository | `ChatMemoryRepository` | `SessionRepository` nếu chuyển kiến trúc |
| JDBC starter | `spring-ai-starter-model-chat-memory-repository-jdbc` | `spring-ai-starter-model-session-jdbc` cho session |
| Stream support | `.stream()` + param theo request | `.stream()` + param hoặc `SessionAdvisors.session(...)` |
| Storage migration | ChatMemory snapshot | Session event log; cần import nếu muốn giữ dữ liệu |

**Không chọn bừa các version chính xác trong bảng**: dùng một BOM phát hành **đồng bộ** cùng Spring Boot được Spring AI công bố và dependency management chính thức của project. Các tên artifact trong tài liệu là ví dụ theo nhánh; kiểm tra repository/starter thật trước khi đổi.

### 15.2. Lỗi dependency giả dạng lỗi key

Một dự án có thể khai báo `spring-ai-bom` 2.1 nhưng còn một starter hoặc jar `spring-ai-model` 2.0 do override. Biên dịch có thể thấy `MemoryAdvisor` nhưng không thấy field/method mong đợi hoặc bị lỗi `NoSuchFieldError`/`NoSuchMethodError` lúc chạy.

Giải pháp:

1. Kiểm `dependency:tree` (Maven) hoặc `dependencies` / `dependencyInsight` (Gradle) trong project của người học.
2. Xác định **version resolved** thực tế của `spring-ai-model`, `spring-ai-client-chat`, `spring-ai-session-advisor`, repository và starters.
3. Gỡ các version override/hard-coded sai, áp dụng BOM tương thích.
4. Rebuild từ môi trường sạch, chạy unit/integration tests với **đúng jars** được deploy.
5. Nếu tài liệu tham khảo là SNAPSHOT, không suy mọi signature có sẵn ở stable/patch cũ; tra Javadoc của artifact đang dùng.

Bài học này không chạy build trên repository của bạn; các lệnh trên là thao tác kiểm tra **khi thực hành trong dự án**.

## 16. Runbook di trú ứng dụng đang chạy production

Giả sử ứng dụng dùng `JdbcChatMemoryRepository`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor` và `VectorStoreChatMemoryAdvisor`, có nhiều tenant và hàng nghìn thread.

### 16.1. Pha A — Kiểm kê thay đổi source và dữ liệu

- Ghi chính xác `Spring AI BOM`, Spring Boot, Java và những module memory/repository đang dùng.
- Tìm các dấu hiệu API cũ **trong mã ứng dụng**: `CHAT_MEMORY_CONVERSATION_ID_KEY`, `DEFAULT_CONVERSATION_ID`, builder `.conversationId(...)`, `getConversationId(context, fallback)`.
- Lập danh sách **mọi đường gọi**: `call()`, `stream()`, background jobs, scheduled work, tool loops, tests và retry paths.
- Ghi nhận nguồn cấp conversation ID: HTTP session, backend thread table, conversation mapping, tenant scope.
- Kiểm kê dữ liệu ở `ChatMemoryRepository`, full history, `VectorStore`, cache, logs và backup.

Đừng dùng một regex đổi key rồi coi toàn bộ ứng dụng đã tương thích: một stream path hoặc controller đặc biệt bỏ sót ID vẫn gây lỗi.

### 16.2. Pha B — Sửa nguồn cấp conversation ID trước

Trong service, sau authentication:

```text
authenticated principal + requested threadId
        ↓
ConversationAccess.requireOwnedConversationId(...)
        ↓
canonical String conversationId
        ↓
ChatClient.prompt().advisors(...CONVERSATION_ID...)
```

Nếu ID chưa tồn tại, API phải có chính sách tạo **thread mới** hợp lệ; không dùng một `"default"` toàn cục. Dùng cùng conversation ID cho mọi lượt của **cùng thread**, nhưng không trộn các thread của cùng user.

### 16.3. Pha C — Đổi key theo nhánh mục tiêu

| Nguồn | Đích | Việc cần làm |
| --- | --- | --- |
| Trước RC1 | 1.0 RC1+ | Đổi tên/import sang `ChatMemory.CONVERSATION_ID` |
| 1.x cũ có fallback | 1.0.8+ | Bỏ default, bỏ builder `.conversationId(...)`, cấp ID per-request |
| 2.0.x | 2.1.x giữ ChatMemory cũ | Thay `ChatMemory.CONVERSATION_ID` bằng `MemoryAdvisor.CONVERSATION_ID` cho code mới; **không bắt buộc đổi key string** |
| 2.0.x | 2.1.x Session Memory | Đổi Advisor/repository, cấp ID qua `MemoryAdvisor.CONVERSATION_ID` hoặc `SessionAdvisors.session(id)` và thực hiện **data migration** |

### 16.4. Pha D — Data migration và readback

Nếu chuyển repository:

1. Chọn nguồn có đầy đủ history — ưu tiên canonical event store nếu có, vì memory window cũ có thể đã cắt lượt.
2. Ánh xạ ID theo owner và tenant, tạo session đúng thread.
3. Chuyển message thành events có role, thứ tự, tool/attachments theo API session.
4. Kiểm sample và tổng số events, không gộp dữ liệu của các tenant.
5. Nếu dùng outbox/dual-write, đảm bảo idempotency và replay ordering.
6. Sau cutover, kiểm một lượt cũ có thể được tiếp nối với **đúng dữ liệu được chuyển**, chứ không chỉ thấy cùng ID.
7. Kiểm phương thức xóa và retention ở cả kho cũ lẫn kho mới trước khi tuyên bố migration hoàn tất.

### 16.5. Pha E — Triển khai theo canary

```mermaid
flowchart TD
    A["Pin BOM/Boot và kiểm dependency"] --> B["Sửa source + key theo phiên bản"]
    B --> C["Unit tests: key, missing ID, isolation"]
    C --> D["Data migration + repository tests"]
    D --> E["Canary tenant/thread giả lập"]
    E --> F{"Readback & privacy PASS?"}
    F -->|Không| G["Dừng rollout, kiểm scope/schema/codec"]
    F -->|Có| H["Tăng traffic và theo dõi lỗi"]
    H --> I["Xác minh cleanup, rollback và retention"]
```

Điều kiện rollback không chỉ là ứng dụng compile: cần bảo đảm **hai kho không tạo ra hai lịch sử khác nhau** nếu traffic đã ghi vào session mới. Có thể phải dừng ghi/đóng băng tạm thời hoặc xây kế hoạch đồng bộ ngược; không rollback dependency một cách cơ học sau khi dữ liệu mới đã được ghi theo schema mới.

## 17. Tính nhất quán, bảo mật và chi phí khi ID bị sai

### 17.1. Thiếu ID có thể tốt hơn một ID mặc định chung

Một `IllegalArgumentException` từ Memory Advisor khi thiếu ID là lỗi **fail fast** hữu ích: nó phát hiện integration chưa cấp conversation scope. Một fallback `"default"` có thể tránh exception, nhưng tạo **data leak âm thầm** giữa những học viên.

Do đó xử lý lỗi nên:

- Từ chối request khi không xác định được canonical ID hợp lệ hoặc owner.
- Không tự chuyển ID thiếu thành `"default"` hay UUID mới mà không đăng ký thread.
- Chỉ retry khi dữ liệu/permission được sửa đúng; không nuốt exception để gửi prompt **không memory** một cách âm thầm.
- Dùng trace metadata tối thiểu để xác định nơi thiếu ID, không log raw conversation hay nội dung prompt.

### 17.2. Context key có đúng vẫn có thể bị ghi đè

```java
// Sai: custom TraceAdvisor dùng cùng key cho một requestId.
ChatClientRequest changed = request.mutate()
        .context(MemoryAdvisor.CONVERSATION_ID, requestId)
        .build();
return chain.nextCall(changed);
```

Nếu `requestId` cũng là `String`, code có thể không ném lỗi, nhưng đọc memory theo một conversation ID sai. **Quy ước:** một key chỉ có một owner và một kiểu, không cho Advisor logging/retrieval sửa khóa `MemoryAdvisor.CONVERSATION_ID`.

### 17.3. Memory, semantic memory và history không phải một nguồn

- `ChatMemoryRepository` snapshot chỉ giữ những message đã được window xử lý.
- `VectorStoreChatMemoryAdvisor` tìm ký ức theo độ tương đồng qua embedding/document metadata, có thể giữ dữ liệu lâu hơn memory window.
- `SessionRepository` lưu event log ở kiến trúc mới; không mặc nhiên nhìn thấy snapshot cũ.
- Full history, cache và backup là những kho khác cần inventory.

Nếu muốn xóa một conversation, đổi từ `chatMemory.clear(id)` sang `sessionService.delete(id)` **chưa tự xóa** các document VectorStore, history hay bản sao ngoài. Quy trình xóa phải áp dụng lên mọi nguồn thực tế và chặn in-flight writers.

### 17.4. Chi phí từ những cách workaround sai

| Workaround sai | Tác động |
| --- | --- |
| Tạo UUID mới mỗi lượt | Memory không nhớ, tăng retrieval/token cho việc giải thích lại |
| Retry cùng request sau lỗi mà không có `requestId` | USER/ASSISTANT có thể bị ghi trùng; model/tool được gọi thêm |
| Giữ default conversation ID chung | Lẫn lịch sử, prompt dài và rủi ro lộ thông tin |
| Tăng `maxMessages` để chữa memory rỗng | Không giải quyết ID sai, làm tăng token |
| Bỏ vector metadata scope | Search lẫn người dùng, tăng chi phí và rủi ro |
| Chuyển Session Memory mà không import events | Người học mất lịch sử dù key đúng |

Theo dõi số model attempts, token usage, số message trong view và lỗi read/write theo backend — **không** dùng raw conversation ID hoặc user ID làm metric label có cardinality cao.

## 18. Chẩn đoán theo tình huống và bài tập

### 18.1. Runbook theo triệu chứng

| Tình huống | Kiểm tra | Kết luận/sửa |
| --- | --- | --- |
| `MemoryAdvisor.CONVERSATION_ID` không compile | Resolved Spring AI version | Có thể đang ở 2.0; dùng `ChatMemory.CONVERSATION_ID` |
| `ChatMemory.DEFAULT_CONVERSATION_ID` không compile | Release notes 1.0.8/2.0 M6 | Loại fallback, cấp ID rõ |
| `getConversationId(Map,String)` không compile | Custom Advisor API | Dùng `getConversationId(Map)` |
| `call()` báo thiếu ID nhưng `stream()` không | Context wiring của từng đường gọi, thời điểm subscribe | Kiểm per-request param ở cả hai |
| Không báo lỗi nhưng quên lượt trước | ID ổn định, same repository, memory Advisor enabled | Không tạo UUID mỗi lần |
| User A thấy history của B | Ownership, tenant partition, ID collision | Chặn API và sửa ACL/ID scheme |
| Chuyển Session thì empty | ChatMemory repo vs Session repo | Import dữ liệu/kiểm store mapping |
| Vector Store còn nhớ sau `clear` | Vector index không chung ChatMemory | Xóa/index chính xác, theo privacy policy |
| `NoSuchMethodError` sau deployment | Jar version conflict | Rebuild với BOM/starter đồng bộ |
| Tool events biến mất qua migration | Serializer cũ không lưu đầy đủ | Lấy nguồn lịch sử chuẩn; test event replay |

### 18.2. Bài tập thực hành

Bạn có ba ứng dụng:

**Ứng dụng A:** Spring AI 1.0 milestone cũ, sử dụng `AbstractChatMemoryAdvisor.CHAT_MEMORY_CONVERSATION_ID_KEY` và `.conversationId("default")` trên advisor builder.

**Ứng dụng B:** Spring AI 2.0.x, có `MessageChatMemoryAdvisor` + `VectorStoreChatMemoryAdvisor`, dùng một `ChatClient` chung cho mọi học viên.

**Ứng dụng C:** Nâng từ B lên Spring AI 2.1.x và chọn `SessionAdvisors` với `JdbcSessionRepository`.

Hãy giải quyết:

1. Ở lần đổi lên RC1, constant nào phải được đổi tên/chuyển package?
2. Ở bước nâng 1.0.8/2.0 M6, vì sao `"default"` không còn an toàn và loại exception nào xuất hiện nếu thiếu ID?
3. Viết mã 2.0.x truyền `ChatMemory.CONVERSATION_ID` tại thời điểm gọi.
4. Viết mã 2.1.x dùng `MemoryAdvisor.CONVERSATION_ID`; nêu đúng package import.
5. Trong 2.1, `ChatMemory.CONVERSATION_ID` và `MemoryAdvisor.CONVERSATION_ID` có cùng string value không? Có cần migrate chỉ vì đổi key không?
6. Phân biệt việc chuyển `getConversationId(context, defaultId)` sang `getConversationId(context)` với việc method đó chuyển từ `BaseChatMemoryAdvisor` lên `MemoryAdvisor`.
7. Thay `MessageChatMemoryAdvisor` bằng `SessionAdvisors`; viết một request bằng `SessionAdvisors.session(id)`.
8. Vì sao C vẫn không thấy history của B dù dùng cùng conversation ID?
9. Nếu C đang dùng Redis chat memory repository, cần kiểm điều gì trước khi thay bằng SessionRepository?
10. Nêu cách ngăn tenant A dùng ID của tenant B khi cả hai dùng chung `ChatClient`.
11. Viết JUnit kiểm hai constant cùng string (chỉ trên nhánh 2.1), thiếu ID bị từ chối và hai ID không trộn memory.
12. Mô tả hai kịch bản stream cancel/retry khiến conversation có USER nhưng chưa có ASSISTANT, và vì sao đổi tên key không giải quyết được.
13. Nêu ba phép kiểm readback sau migration: ownership, role/order và dữ liệu vector/history.
14. Lập kế hoạch rollback nếu traffic đã ghi vào SessionRepository nhưng chưa ghi vào kho legacy.

### 18.3. Đáp án tóm tắt

| Câu | Ý cần có |
| --- | --- |
| 1 | `AbstractChatMemoryAdvisor.CHAT_MEMORY_CONVERSATION_ID_KEY` → `ChatMemory.CONVERSATION_ID` |
| 2 | Không dùng fallback chung; memory Advisor legacy thiếu/null ID → `IllegalArgumentException` |
| 3 | `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` |
| 4 | `org.springframework.ai.chat.client.advisor.api.MemoryAdvisor` |
| 5 | **Có**, key string bằng nhau; đổi owner key **không** phải migration DB |
| 6 | Bỏ fallback là thay đổi behavior; chuyển owner helper là refactor interface 2.1 |
| 7 | `.defaultAdvisors(SessionAdvisors.builder(sessionService).build())` + `.advisors(SessionAdvisors.session(id))` |
| 8 | ChatMemoryRepository và SessionRepository dùng schema khác, phải import events |
| 9 | Kiểm support matrix/implementation SessionRepository cho Redis và test dữ liệu |
| 10 | Canonical ID từ backend ownership, không tin ID client trực tiếp |
| 11 | Unit/integration tests theo **đúng jars và memory implementation** |
| 12 | Stream/Advisor lifecycle và idempotency cần xử lý riêng |
| 13 | So scope, event role/order/tool và projections có quyền |
| 14 | Không rollback tự động sau khi đã ghi dữ liệu mới; lên kế hoạch đồng bộ/đóng băng |

## 19. Checklist trước khi nâng phiên bản

- [ ] Biết phiên bản Spring AI **thực sự resolved** và Spring Boot tương thích.
- [ ] Phân biệt ba giai đoạn đổi constant và từng tên đầy đủ.
- [ ] Với 2.0.x dùng `ChatMemory.CONVERSATION_ID`, không nhập nhằng với interface mới 2.1.
- [ ] Với 2.1.x, code mới ưu tiên `MemoryAdvisor.CONVERSATION_ID`.
- [ ] Biết hai constant trên 2.1 dùng **cùng string key**.
- [ ] Không dùng `DEFAULT_CONVERSATION_ID` hoặc default ID chung do ứng dụng tạo.
- [ ] Không dùng builder `.conversationId(...)` của memory Advisor đã bị loại.
- [ ] Custom Advisor đã chuyển sang `getConversationId(context)` đúng chữ ký.
- [ ] Cả `call()` và `stream()` đều đặt ID trong **Advisor context**, không phải prompt template.
- [ ] Conversation ID được cấp từ thread đã kiểm owner, ổn định qua các lượt.
- [ ] Không dùng `requestId`/`tenantId` như conversation ID.
- [ ] Không có custom Advisor ghi đè `CONVERSATION_ID` key.
- [ ] Khi dùng `VectorStoreChatMemoryAdvisor`, `TOP_K` được kiểm soát riêng và search scoped đúng ID.
- [ ] Nếu chuyển Session, có kế hoạch import dữ liệu cũ, tool events, replay và xóa.
- [ ] Kiểm compatibility matrix của repository/dialect khi chuyển session.
- [ ] Có unit tests về key, thiếu ID, hai thread, hai tenant.
- [ ] Có integration tests với repository persistent và fake model.
- [ ] Có kiểm thử stream error/cancel và retry không nhân đôi lượt.
- [ ] Có rollout/rollback plan không làm mất session events đã ghi.
- [ ] Logs, traces và metrics không chứa raw prompt, history hoặc PII.

## 20. Tài liệu tham khảo và lưu ý khi đọc bản khác nhau

### 20.1. Tài liệu Spring AI chính thức

- [Spring AI — Upgrade Notes 1.0.x: mục 1.0.8 yêu cầu conversation ID](https://docs.spring.io/spring-ai/reference/1.0/upgrade-notes.html)
- [Spring AI — Upgrade Notes 2.0: 1.0.0-RC1 đổi tên/move hằng số; 2.0.0-M6 yêu cầu ID](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html)
- [Spring AI — Chat Memory 2.0 và ví dụ ChatMemory.CONVERSATION_ID](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI — Upgrading to 2.1.0: MemoryAdvisor.CONVERSATION_ID cùng giá trị với ChatMemory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html)
- [Spring AI — Javadoc MemoryAdvisor: package, CONVERSATION_ID và getConversationId](https://docs.spring.io/spring-ai/docs/current-SNAPSHOT/api/org/springframework/ai/chat/client/advisor/api/MemoryAdvisor.html)
- [Spring AI — Migrating to Session Memory: mapping API và hai kho lưu khác nhau](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html)
- [Spring AI — ChatClient API 2.1: MemoryAdvisor và advisor params](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Session ChatClient integration và SESSION_ID_CONTEXT_KEY](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI — Session Concepts, SessionService/SessionRepository](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/memory/session/concepts.html)

### 20.2. Cách đọc tài liệu phiên bản cho đúng

**Trang “current” có thể thay đổi sau khi bài viết được hoàn thành**. Khi xác minh một class/method, ưu tiên:

1. Đọc **Release/Upgrade Notes của phiên bản đích**.
2. Đọc **Javadoc của đúng artifact đã resolve**, không chỉ Javadoc của current-SNAPSHOT.
3. Xác nhận `package`, tên hằng, kiểu tham số và module thực sự có trên classpath.
4. Chạy test mã nguồn ở **môi trường build đã pin BOM**, không sửa code chỉ để khớp blog cũ.
5. Nếu tài liệu khác nhau giữa 1.0/2.0/2.1, **đối chiếu mốc release** trước khi kết luận một API đã “bị xóa” hay chưa.

**Kết luận:** Đối với `SPRING_AI_MEMORY_ADVISORS`, conversation ID vừa là **khóa truy xuất memory** vừa là **ranh giới cách ly dữ liệu**. Spring AI đã chuyển cách gọi từ `AbstractChatMemoryAdvisor.CHAT_MEMORY_CONVERSATION_ID_KEY` sang `ChatMemory.CONVERSATION_ID`, rồi chuẩn hóa vị trí tại **`MemoryAdvisor.CONVERSATION_ID` trong 2.1**, trong khi giá trị string vẫn được giữ để tương thích. Riêng quy tắc **bắt buộc cấp ID rõ ràng** và sự chuyển từ **snapshot ChatMemoryRepository sang event-based SessionRepository** là những thay đổi **độc lập**. Migration đúng phải xử lý cả source/API, identity và dữ liệu thực tế, rồi kiểm bằng test — không dừng ở thao tác đổi tên hằng số.



