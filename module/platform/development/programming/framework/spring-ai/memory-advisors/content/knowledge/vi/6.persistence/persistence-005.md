# Xóa hội thoại bằng `deleteByConversationId`

## 1. Khi nào cần xóa một cuộc hội thoại khỏi bộ nhớ?

Một ứng dụng trợ lý khách hàng dùng Spring AI có thể cho người dùng mở nhiều cuộc hội thoại. Mỗi cuộc có `conversationId` riêng, được `ChatClient` và Memory Advisor sử dụng để truy xuất các thông điệp cũ. Khi người dùng nhấn **“Xóa bộ nhớ hội thoại này”**, ứng dụng cần ngừng đưa những thông điệp đã lưu của cuộc hội thoại đó vào prompt ở các lượt tiếp theo.

Ví dụ:

- Hội thoại `c-101`: khách hỏi về giao hàng, địa chỉ và thời gian nhận hàng.
- Hội thoại `c-102`: cùng khách hỏi về bảo hành.
- Người dùng chọn xóa bộ nhớ của `c-101`.
- Sau thao tác, bộ nhớ `c-101` phải rỗng; `c-102` vẫn còn nguyên.

Spring AI cung cấp phương thức `ChatMemoryRepository.deleteByConversationId(String conversationId)` để xóa các thông điệp đang được lưu trong repository dưới khóa hội thoại chỉ định. Phương thức này hữu ích khi người dùng bắt đầu lại ngữ cảnh, một phiên kết thúc, hoặc ứng dụng cần dọn dữ liệu theo chính sách lưu giữ.

Tuy nhiên, **xóa thông điệp khỏi `ChatMemoryRepository` không tự động xóa mọi bản sao dữ liệu của cuộc hội thoại**. Một hệ thống có thể còn có transcript riêng, Vector Store, bản tóm tắt, cache, log hoặc kho Session Memory. Bài học này sẽ làm rõ giới hạn đó trước khi triển khai API xóa.

Bài thuộc chương **Kho lưu trữ** của module **SPRING_AI_MEMORY_ADVISORS**. Kiến thức được đặt trong mạch học `ChatMemory`, `ChatMemoryRepository`, các Advisor của `ChatClient`, giới hạn cửa sổ ngữ cảnh, bộ nhớ ngữ nghĩa và những yêu cầu về quyền riêng tư, chi phí, tính nhất quán.

### Mục tiêu

Sau bài học, bạn có thể:

1. Gọi đúng `deleteByConversationId`, hiểu tham số và kết quả của nó.
2. Phân biệt `ChatMemory.clear` ở tầng memory với `ChatMemoryRepository.deleteByConversationId` ở tầng lưu trữ.
3. Xóa đúng hội thoại mà người dùng đã xác thực có quyền quản lý, không ảnh hưởng hội thoại khác.
4. Kiểm chứng kết quả xóa bằng repository, thay vì đoán từ câu trả lời của mô hình.
5. Thiết kế quy trình xóa dữ liệu dẫn xuất và xử lý lỗi/đồng thời.
6. Nhận biết API thay thế trong **Session Memory của Spring AI 2.1**.

## 2. `ChatMemoryRepository` thực sự lưu và xóa gì?

Trong dòng API `ChatMemory`, repository có trách nhiệm lưu và truy xuất danh sách thông điệp theo một `conversationId`. Các thao tác chính gồm:

| Phương thức | Ý nghĩa | Kết quả |
| --- | --- | --- |
| `findConversationIds()` | Liệt kê các conversation ID có trong repository | `List<String>` |
| `findByConversationId(id)` | Lấy thông điệp đang lưu của hội thoại `id` | `List<Message>` |
| `saveAll(id, messages)` | Ghi thay thế danh sách thông điệp của `id` | `void` |
| **`deleteByConversationId(id)`** | Xóa dữ liệu thông điệp thuộc `id` trong repository | **`void`** |

Chữ ký cần nhớ:

```java
void deleteByConversationId(String conversationId);
```

Đây là phương thức của interface `org.springframework.ai.chat.memory.ChatMemoryRepository`. Tên phương thức cho biết phép xóa được định phạm vi bởi **một ID**, không phải lệnh xóa tất cả hội thoại trong repository.

### 2.1. Phạm vi của `conversationId`

`conversationId` là khóa do ứng dụng cung cấp. Không có bảo đảm rằng chuỗi `"123"` thuộc người dùng đang gọi API; một người khác có thể đoán hoặc gửi cùng chuỗi. Vì vậy:

- Tạo ID theo phạm vi người dùng hoặc tenant, ưu tiên ID khó đoán và ánh xạ quyền ở backend.
- Tách danh tính đã xác thực (`principalId`) khỏi tham số `conversationId` do client gửi.
- Trước khi đọc/xóa, kiểm tra **người gọi sở hữu hoặc được cấp quyền quản lý** cuộc hội thoại.
- Đừng đưa thẳng danh sách `findConversationIds()` ra API công khai; kết quả này không tự lọc theo tài khoản người gọi.

Trong ứng dụng đa tenant, một mô hình khóa có thể là `tenant-id:conversation-uuid`, nhưng **ghép tên tenant vào ID không thay thế kiểm tra quyền**. Các bảng lưu chủ sở hữu và các ràng buộc dữ liệu vẫn cần được thực thi tại máy chủ.

### 2.2. Ví dụ tối giản

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.UserMessage;

ChatMemoryRepository repository = new InMemoryChatMemoryRepository();

repository.saveAll("user-17:chat-a",
    List.of(new UserMessage("Tôi muốn học Spring AI.")));
repository.saveAll("user-17:chat-b",
    List.of(new UserMessage("Giải thích Vector Store.")));

// Xóa đúng một hội thoại.
repository.deleteByConversationId("user-17:chat-a");

// Bản ghi của chat-a đã được xóa khỏi repository.
List<?> deletedConversation =
    repository.findByConversationId("user-17:chat-a");

// Bản ghi chat-b vẫn được giữ lại.
List<?> otherConversation =
    repository.findByConversationId("user-17:chat-b");
```

Kết quả mong đợi: `deletedConversation.isEmpty()` là `true`, còn `otherConversation.size()` là `1`. Ví dụ dùng repository in-memory để minh họa hành vi; trong ứng dụng thật, **đoạn xóa chỉ được gọi sau khi kiểm tra quyền**. Các repository tùy biến phải tuân thủ hợp đồng interface nhưng cách xử lý lỗi, giao dịch và trường hợp ID không tồn tại có thể khác nhau.

### 2.3. Phương thức trả `void` — hiểu đúng ý nghĩa

`deleteByConversationId(...)` không trả số hàng đã xóa, danh sách thông điệp hay cờ `true/false`. Vì vậy không thể suy ra:

- Có bao nhiêu thông điệp đã tồn tại trước lúc xóa;
- Một cuộc hội thoại từng tồn tại hay chưa;
- Có bản sao nào còn trong cơ sở dữ liệu, cache hoặc hệ thống khác hay không.

Muốn kiểm tra kết quả tại repository, hãy đọc lại bằng `findByConversationId(id)` trong điều kiện không có thao tác ghi đồng thời. Với yêu cầu xóa dữ liệu toàn hệ thống, phải theo dõi từng bước của quy trình dọn dữ liệu dẫn xuất.

## 3. Khác nhau giữa `ChatMemory.clear` và `deleteByConversationId`

Spring AI đưa ra hai tầng API:

```mermaid
flowchart TD
    A["ChatClient + MessageChatMemoryAdvisor"] --> B["ChatMemory"]
    B --> C["MessageWindowChatMemory"]
    C --> D["ChatMemoryRepository"]
    D --> E[("In-memory / JDBC / Redis / ...")]
    F["chatMemory.clear(conversationId)"] --> B
    G["repository.deleteByConversationId(conversationId)"] --> D
```

**`ChatMemory.clear(conversationId)`** là thao tác xóa ngữ cảnh ở cấp abstraction `ChatMemory`. Với `MessageWindowChatMemory` được hỗ trợ bởi repository, thao tác clear làm sạch các thông điệp của ID đó trong storage mà memory sử dụng.

**`ChatMemoryRepository.deleteByConversationId(conversationId)`** đi trực tiếp vào tầng persistence. Sử dụng khi service sở hữu repository cần chủ động xóa theo ID hoặc muốn kiểm tra chính xác các thao tác lưu/truy xuất.

Ví dụ thao tác qua memory:

```java
import org.springframework.ai.chat.memory.ChatMemory;

public class ChatMemoryResetService {
    private final ChatMemory chatMemory;

    public ChatMemoryResetService(ChatMemory chatMemory) {
        this.chatMemory = chatMemory;
    }

    public void resetContext(String verifiedConversationId) {
        chatMemory.clear(verifiedConversationId);
    }
}
```

Ví dụ thao tác trực tiếp trên repository:

```java
import org.springframework.ai.chat.memory.ChatMemoryRepository;

public class RepositoryDeletionService {
    private final ChatMemoryRepository repository;

    public RepositoryDeletionService(ChatMemoryRepository repository) {
        this.repository = repository;
    }

    public void deleteStoredMessages(String verifiedConversationId) {
        repository.deleteByConversationId(verifiedConversationId);
    }
}
```

Hai ví dụ giả định `verifiedConversationId` đã được xác thực quyền và là ID thật sự dùng bởi Advisor. **Không cần gọi cả `clear` lẫn `deleteByConversationId` để “xóa hai lần”** nếu chúng cùng thao tác trên một repository. Chọn một đường đi nhất quán và có kiểm soát quyền; nếu ứng dụng có nhiều kho dữ liệu độc lập, mỗi kho phải có bước xóa riêng.

### 3.1. Xóa và eviction của cửa sổ bộ nhớ là hai việc khác nhau

`MessageWindowChatMemory` thường chỉ giữ một số thông điệp mới nhất, mặc định 20. Khi vượt ngưỡng `maxMessages`, những thông điệp cũ có thể bị loại khỏi repository đang dùng để dựng prompt. Đây là **eviction theo chính sách ngữ cảnh**, không phải hành động “người dùng yêu cầu xóa hội thoại”.

Ngược lại, `deleteByConversationId` xóa **toàn bộ những thông điệp hiện còn lưu cho ID đó trong repository**, bất kể chúng mới hay cũ, là message hệ thống hay người dùng. Nếu hệ thống cần giữ transcript đầy đủ độc lập với prompt memory, nó phải có kho archive riêng; cả eviction lẫn xóa repository đều không được tự động thao tác lên archive đó, trừ khi một quy trình xóa dữ liệu được phép yêu cầu.

### 3.2. Không nhầm với `saveAll(id, List.of())`

Mục đích chính của `saveAll` là **ghi thay thế danh sách** thông điệp. Dù một số implementation có thể coi danh sách rỗng là xóa, cách biểu đạt rõ hợp đồng khi cần xóa hội thoại vẫn là:

```java
repository.deleteByConversationId(conversationId);
```

Không sử dụng thao tác ghi đè mơ hồ thay cho API xóa chuyên dụng khi code sẽ được bảo trì bởi nhóm.

## 4. Trên JDBC, xóa dữ liệu ở đâu?

Trong ứng dụng cần lưu qua lần khởi động, bạn có thể dùng `JdbcChatMemoryRepository` thông qua starter của Spring AI. Ví dụ Maven (Spring AI BOM đã quản lý version):

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>
```

Ví dụ Gradle Kotlin DSL:

```kotlin
implementation("org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc")
```

Với `DataSource` hợp lệ và auto-configuration phù hợp, Spring AI có thể tạo bean `ChatMemoryRepository` dùng JDBC. Bảng được sử dụng trong triển khai JDBC mặc định là `SPRING_AI_CHAT_MEMORY`. `conversation_id` định danh nhóm thông điệp, và bản Spring AI mới còn có `sequence_id` để giữ thứ tự.

Ví dụ cấu hình khởi tạo schema:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
```

`never` phù hợp khi đội vận hành quản lý schema bằng migration như Flyway/Liquibase. Mặc định là `embedded`: Spring AI tự khởi tạo cho database nhúng đủ điều kiện; với PostgreSQL/MySQL trong môi trường thử nghiệm có thể dùng `always` khi phù hợp. Trong production, phải chuẩn bị schema và migration trước khi triển khai; các thuộc tính kết nối database được cấu hình bằng Spring Boot và secrets ngoài mã nguồn.

Khi repository JDBC thực thi:

```java
repository.deleteByConversationId(verifiedConversationId);
```

thao tác được định phạm vi tới những bản ghi memory ứng với ID đó trong repository. Nó **không có nghĩa**:

- Database đã xóa bảng của hội thoại khác;
- Các bảng transcript riêng của ứng dụng bị xóa;
- Dữ liệu đã được xóa khỏi mọi bản backup hoặc log;
- Ký ức đã ghi vào Vector Store cũng bị xóa;
- Nội dung từng gửi sang nhà cung cấp LLM được “thu hồi” từ phía nhà cung cấp.

Thứ tự, atomicity và cơ chế giao dịch ở JDBC cần được kiểm chứng bằng đúng repository/dialect đang chạy; không suy diễn một giao dịch bao trùm mọi kho dữ liệu chỉ vì cùng dùng `conversationId`.

> **Giới hạn liên quan:** `JdbcChatMemoryRepository` của dòng Chat Memory cũ không lưu đầy đủ các thông điệp tool-call/tool-response. Nếu ứng dụng cần toàn bộ sự kiện gọi công cụ, phải thiết kế lưu trữ bổ sung hoặc cân nhắc Session Memory. Vì vậy, kể cả trước khi xóa, bảng JDBC Chat Memory không nhất thiết là transcript nghiệp vụ hoàn chỉnh.

## 5. Thiết kế API xóa đúng quyền trong ứng dụng nhiều người dùng

Một endpoint thường thấy là:

```http
DELETE /api/conversations/{conversationId}/memory
Authorization: Bearer <access-token>
```

Server cần biết **ai đang đăng nhập**, **conversation ID nào đang được yêu cầu xóa**, và **người đó có quyền xóa hay không**. Thiết kế service nên tập trung kiểm tra quyền trước khi chạm đến repository.

### 5.1. Service có bước kiểm tra quyền

Ví dụ dưới đây là code tổ chức ứng dụng. Interface `ConversationAuthorization` **do ứng dụng định nghĩa**, không phải một API Spring AI có sẵn. Implementation cần đọc quyền từ cơ sở dữ liệu/cơ chế cấp quyền của sản phẩm:

```java
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.stereotype.Service;

interface ConversationAuthorization {
    // Từ chối nếu người gọi không có quyền xóa conversationId.
    void requireDeleteAccess(String principalId, String conversationId);
}

@Service
public class ConversationMemoryDeletionService {
    private final ChatMemoryRepository repository;
    private final ConversationAuthorization authorization;

    public ConversationMemoryDeletionService(
            ChatMemoryRepository repository,
            ConversationAuthorization authorization) {
        this.repository = repository;
        this.authorization = authorization;
    }

    public void deleteMemory(String principalId, String conversationId) {
        authorization.requireDeleteAccess(principalId, conversationId);
        repository.deleteByConversationId(conversationId);
    }
}
```

Đoạn mã này cố ý chỉ xóa **memory repository**. Với một endpoint xóa cả hội thoại, service điều phối còn phải xử lý transcript, summary, vector, session log và các nguồn dữ liệu khác theo yêu cầu nghiệp vụ.

### 5.2. Controller sử dụng danh tính được xác thực

```java
import java.security.Principal;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/conversations")
public class ConversationMemoryController {
    private final ConversationMemoryDeletionService deletionService;

    public ConversationMemoryController(
            ConversationMemoryDeletionService deletionService) {
        this.deletionService = deletionService;
    }

    @DeleteMapping("/{conversationId}/memory")
    public ResponseEntity<Void> deleteMemory(
            @PathVariable String conversationId,
            Principal principal) {

        if (principal == null) {
            return ResponseEntity
                .status(HttpStatus.UNAUTHORIZED)
                .build();
        }

        deletionService.deleteMemory(
            principal.getName(), conversationId);

        return ResponseEntity.noContent().build();
    }
}
```

`204 No Content` thể hiện service đã xử lý thành công yêu cầu xóa memory trong phạm vi được thiết kế. Nó **không chứng minh** các bản backup, kết quả mô hình đã sinh hay mọi nguồn dữ liệu dẫn xuất đã được làm sạch.

Ở lớp security thực tế, cần bật xác thực và kiểm tra quyền endpoint; `Principal` có thể được cung cấp từ cơ chế xác thực đã cấu hình. Không cho phép khách chưa đăng nhập xóa tùy ý. `ConversationAuthorization` phải từ chối truy cập trái quyền, có thể dùng phản hồi `404` để không tiết lộ sự tồn tại của hội thoại khác theo chính sách bảo mật của ứng dụng.

### 5.3. Ai được quyền thực hiện “quên thông tin”?

Phân biệt hai loại yêu cầu:

| Yêu cầu | Quyền cần xác minh | Phạm vi xóa |
| --- | --- | --- |
| “Đừng dùng các tin nhắn cũ ở lần trả lời sau.” | Quyền chỉnh memory của hội thoại | `ChatMemoryRepository` / active prompt view |
| “Xóa toàn bộ lịch sử chat này.” | Quyền xóa hội thoại và chính sách lưu giữ | Transcript, memory, index, summary và các bản sao trong phạm vi |
| “Xóa dữ liệu cá nhân của tôi.” | Xác thực chủ thể dữ liệu và nghĩa vụ pháp lý | Nhiều hội thoại và kho dữ liệu cần nhận diện theo chủ thể |
| “Xóa cache/tóm tắt nhưng giữ bản gốc.” | Quyền bảo trì hoặc quyết định sản phẩm | Kho dẫn xuất được chọn |

Trong UI, tên nút phải phản ánh đúng hành vi. Gọi `deleteByConversationId` rồi thông báo **“Đã xóa vĩnh viễn mọi dữ liệu của bạn”** là khẳng định quá phạm vi phương thức.

## 6. Dòng đời một lần xóa và những cuộc đua dữ liệu

Thao tác xóa đơn giản nhất có dạng:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant API as API/Service
    participant ACL as Kiểm tra quyền
    participant Repo as ChatMemoryRepository
    U->>API: DELETE conversationId
    API->>ACL: Kiểm tra principal + conversationId
    alt Không đủ quyền
        ACL-->>API: Từ chối
        API-->>U: 401 / 403 / 404 theo chính sách
    else Có quyền
        ACL-->>API: Cho phép
        API->>Repo: deleteByConversationId(conversationId)
        Repo-->>API: void (hoàn thành)
        API-->>U: 204 No Content
    end
```

Nhưng trong hệ thống thực, có thể tồn tại một yêu cầu `ChatClient` đang chạy **cùng lúc**:

1. Lượt hỏi A bắt đầu, `MessageChatMemoryAdvisor` đọc bộ nhớ `c-101`.
2. Người dùng nhấn xóa và server thực hiện `deleteByConversationId("c-101")`.
3. Lượt hỏi A kết thúc sau đó; Advisor ghi lại user/assistant message vào repository.
4. Bộ nhớ `c-101` **xuất hiện trở lại** dù API xóa đã trả kết quả.

Đây là lỗi kiểu *delete–write race*: thành công của câu lệnh xóa không bảo đảm dữ liệu tiếp tục rỗng nếu có tiến trình khác đang ghi vào cùng ID.

### 6.1. Cách hạn chế tái tạo ngoài ý muốn

Khi yêu cầu là **kết thúc/xóa hội thoại**, có thể thiết kế trạng thái ở tầng ứng dụng:

```text
ACTIVE
  |
  | Người sở hữu yêu cầu xóa
  v
DELETING -- khóa lượt mới/đợi lượt đang chạy --> DELETED
                                               |
                                               v
                                     Không cho dùng lại ID này
```

Một quy trình vận hành có thể:

1. Chuyển hội thoại sang `DELETING` trong kho metadata được bảo vệ bằng giao dịch/khóa phù hợp.
2. Chặn yêu cầu mới và điều phối/đợi hoặc hủy các lượt model đang chạy cho hội thoại.
3. Xóa `ChatMemoryRepository`; tiếp tục dọn transcript, summary, vector và cache nếu phạm vi yêu cầu bao gồm chúng.
4. Ghi nhận trạng thái `DELETED` hoặc tombstone tối thiểu để chống tạo lại ID, theo chính sách dữ liệu.
5. Có cơ chế retry/đối soát nếu một bước xóa thất bại.

Nếu mục đích chỉ là **reset ngữ cảnh rồi tiếp tục chat**, việc tạo các message mới sau xóa là **hành vi mong đợi**. Khi đó có thể bắt đầu một `conversationId` mới để tránh nhầm giữa trạng thái trước và sau reset.

### 6.2. Xóa lặp, lỗi và tính idempotent

API `DELETE` nên được thiết kế để yêu cầu lặp không gây mất dữ liệu của hội thoại khác. Về trạng thái, nếu dữ liệu của ID đã rỗng thì các lần xóa lại nên vẫn để nó rỗng. Tuy nhiên:

- Interface `ChatMemoryRepository` không định nghĩa mã HTTP hay số hàng đã xóa; controller quyết định trả `204`/`404` theo chính sách và quyền sở hữu.
- Một repository tùy biến có thể ném ngoại lệ khi kết nối lỗi hoặc ID không hợp lệ; đừng tự động coi mọi ngoại lệ là thành công.
- Không để một truy vấn xóa theo ID trống/null hoặc ID mặc định chung làm ảnh hưởng phạm vi nhiều người dùng.
- Đối với nhiều kho lưu trữ, mỗi bước phải có trạng thái, retry phù hợp và đủ thông tin đối soát.

Không có giao dịch ACID duy nhất bao phủ một cơ sở dữ liệu JDBC, Vector Store ở dịch vụ khác, cache, hệ thống log và các lời gọi LLM qua mạng. Quy trình xóa dữ liệu toàn diện cần xử lý **thành công một phần**.

## 7. Xóa đúng mọi lớp dữ liệu: memory, transcript, vector và summary

Một Memory Advisor có thể lưu hoặc truy xuất từ nhiều nơi. `deleteByConversationId` chỉ biết `ChatMemoryRepository` mà nó được gọi trên:

```mermaid
flowchart TD
    A["Yêu cầu xóa được xác thực"] --> B["Bộ điều phối xóa của ứng dụng"]
    B --> C["ChatMemoryRepository: deleteByConversationId"]
    B --> D["Transcript/archive độc lập: xóa theo quyền và retention"]
    B --> E["Vector Store: xóa document/embedding liên quan"]
    B --> F["Summary/cache: xóa hoặc vô hiệu hóa"]
    B --> G["Backup/log: thực thi vòng đời theo chính sách"]
    C --> H["Xác minh, đối soát, ghi trạng thái"]
    D --> H
    E --> H
    F --> H
    G --> H
```

| Dữ liệu | Phương thức xóa cần xem xét | `deleteByConversationId` có tự xử lý không? |
| --- | --- | --- |
| Cửa sổ `ChatMemory` trong repository chỉ định | `ChatMemoryRepository.deleteByConversationId(id)` hoặc `ChatMemory.clear(id)` | **Có**, cho đúng repository đó |
| Transcript đầy đủ của ứng dụng | Xóa theo `conversationId` và quyền ở DAO/repository riêng | **Không** |
| Embedding và document trong Vector Store | Truy tìm document ID / metadata đã gắn hội thoại và xóa bằng API Vector Store phù hợp | **Không** |
| Bản tóm tắt lịch sử | Xóa các bản summary trong storage riêng hoặc đánh dấu hết hiệu lực | **Không** |
| Session Memory 2.1 | `SessionService.delete(sessionId)` | **Không**, khác API và kho lưu |
| Cache/CDN/log/backup | Cơ chế retention, invalidation, redaction và xóa theo chính sách | **Không** |
| Nội dung từng gửi cho LLM provider | Phụ thuộc quyền và chính sách dữ liệu của nhà cung cấp | **Không** |

### 7.1. Nếu đã dùng `VectorStoreChatMemoryAdvisor`

`VectorStoreChatMemoryAdvisor` làm việc với `VectorStore` và có thể lưu ký ức ngữ nghĩa theo cách riêng. Xóa một conversation ID khỏi JDBC chat memory không tự tìm và xóa các embedding trong Vector Store.

Ngay từ lúc ghi vector, hãy lưu metadata thích hợp, ví dụ:

```json
{
  "tenantId": "tenant-7",
  "conversationId": "c-101",
  "sourceMessageId": "msg-00018",
  "sourceType": "chat-memory",
  "createdAt": "2026-11-28T09:00:00Z"
}
```

Đây là **metadata ứng dụng tự thiết kế**, không phải các field mặc định bắt buộc của Spring AI. Đối với yêu cầu xóa, ứng dụng phải tìm đúng các document ID liên quan bằng chỉ mục/metadata đã lưu, rồi gọi API xóa của Vector Store phù hợp với backend. Không giả định mọi Vector Store hỗ trợ bộ lọc xóa theo metadata theo cùng một cách.

Nếu sử dụng chiến lược truy xuất theo `topK` hoặc giới hạn token, việc một đoạn ký ức không còn xuất hiện trong prompt **không chứng minh** nó đã bị xóa khỏi kho vector.

### 7.2. Kho transcript có thể chứa nhiều thông tin hơn memory

`ChatMemoryRepository` không mặc nhiên là lịch sử đầy đủ của ứng dụng:

- `MessageWindowChatMemory` có thể loại thông điệp cũ theo cửa sổ.
- JDBC Chat Memory cũ không lưu một số loại tool-call/tool-result.
- Ứng dụng có thể ghi thêm phản hồi streaming, file đính kèm, sự kiện gọi tool, metadata và trạng thái nghiệp vụ vào transcript riêng.

Khi người dùng yêu cầu **xóa toàn bộ lịch sử**, hãy xác định rõ dữ liệu cần xóa từ transcript theo chính sách retention. Việc chỉ chạy `deleteByConversationId` trên prompt memory là chưa đủ cho yêu cầu đó.

### 7.3. Quyền riêng tư và bảo vệ dữ liệu

Một quy trình xóa cần xem xét:

- **Phạm vi chủ thể:** xóa đúng hội thoại thuộc người dùng/tenant đã xác thực; tránh dùng câu lệnh xóa rộng toàn bảng.
- **Tính tối thiểu:** không ghi nguyên văn nội dung nhạy cảm vào access log hoặc error log của thao tác xóa.
- **Bảo mật khóa:** API key, token xác thực và chuỗi kết nối database không xuất hiện trong phản hồi/xử lý lỗi.
- **Retention và backup:** quy định thời hạn giữ bản sao, quy trình khôi phục và cách ngăn dữ liệu đã xóa tái xuất hiện khi restore.
- **Bằng chứng vận hành:** nếu cần audit, ghi sự kiện “ai yêu cầu xóa cái gì, khi nào, kết quả nào” với metadata tối thiểu; không giữ nội dung chat chỉ để chứng minh đã xóa.
- **Quy định pháp lý:** có thể tồn tại ngoại lệ lưu giữ bắt buộc; ứng dụng cần công bố phạm vi và thời hạn thay vì cam kết xóa ngay mọi bản sao trong mọi trường hợp.

## 8. Spring AI 2.1: tương ứng với `SessionService.delete`

**Lưu ý về phiên bản:** Từ Spring AI **2.1.0**, dòng `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` được đánh dấu **deprecated**, dự kiến bỏ ở 3.0. Bài học này vẫn cần thiết để đọc hiểu và bảo trì API cũ, nhưng ứng dụng mới nên tìm hiểu **Session Memory**.

Session Memory thay thế kiểu lưu “danh sách message của một conversation ID” bằng **session có event log**, hỗ trợ duy trì bản ghi và chọn active view cho prompt. Nó dùng API:

```java
import org.springframework.ai.session.SessionService;

public class SessionDeletionService {
    private final SessionService sessionService;

    public SessionDeletionService(SessionService sessionService) {
        this.sessionService = sessionService;
    }

    public void deleteSession(String verifiedSessionId) {
        sessionService.delete(verifiedSessionId);
    }
}
```

`SessionService.delete(sessionId)` xóa **session và các event của session** trong Session Repository, theo hợp đồng API mới. `SessionService.deleteExpiredSessions(Instant before)` hỗ trợ xóa session hết hạn theo mốc thời gian, nhưng lịch chạy dọn dữ liệu cần được ứng dụng tự cấu hình; không mặc nhiên có scheduler chạy tự động.

So sánh nhanh:

| API cũ: Chat Memory | API mới: Session Memory |
| --- | --- |
| `ChatMemory.clear(conversationId)` | `SessionService.delete(sessionId)` |
| `ChatMemoryRepository.deleteByConversationId(conversationId)` | `SessionRepository.delete(sessionId)` hoặc gọi qua `SessionService` |
| Repository chứa danh sách thông điệp có thể bị eviction | Event log của session; compaction chỉ thay active view |
| Memory window phục vụ dựng prompt | Session active view phục vụ dựng prompt |
| Không tự xóa transcript/vector độc lập | Cũng không tự xóa transcript/vector độc lập |

**Không gọi `deleteByConversationId` và kỳ vọng nó sẽ xóa `SessionService`.** Hai cơ chế sử dụng repository khác nhau, và bảng JDBC cũ `SPRING_AI_CHAT_MEMORY` không được tự động đọc/chuyển sang Session Memory. Khi di chuyển ứng dụng, phải tính đến dữ liệu cũ và các yêu cầu xóa theo đúng nguồn lưu trữ hiện có.

Đặc biệt, **Session compaction không đồng nghĩa xóa dữ liệu**: compaction thêm một event ranh giới để giảm active view, vẫn giữ các event cũ trong log cho đến khi session bị xóa/retention tác động.

## 9. Kiểm tra thao tác xóa có hiệu lực

### 9.1. Kiểm tra ở cấp repository

Ví dụ kiểm thử minh họa bằng `InMemoryChatMemoryRepository`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.UserMessage;

class ConversationDeletionTest {

    @Test
    void deleteOnlySelectedConversation() {
        ChatMemoryRepository repository =
            new InMemoryChatMemoryRepository();

        repository.saveAll("user-a:chat-1",
            List.of(new UserMessage("Nội dung cần xóa")));
        repository.saveAll("user-a:chat-2",
            List.of(new UserMessage("Nội dung cần giữ")));

        repository.deleteByConversationId("user-a:chat-1");

        assertTrue(repository
            .findByConversationId("user-a:chat-1").isEmpty());
        assertEquals(1, repository
            .findByConversationId("user-a:chat-2").size());
    }
}
```

Test này kiểm tra **đúng phạm vi repository**, không kiểm tra quyền hay các kho dữ liệu dẫn xuất. Với `JdbcChatMemoryRepository`, bổ sung integration test dùng đúng database/dialect đang triển khai. Nếu test phụ thuộc nhiều container/dịch vụ lưu trữ, hãy kiểm tra kết quả ở từng nơi và quy tắc retry lỗi.

### 9.2. Kiểm tra qua `ChatClient`

Để kiểm tra hiệu lực ở mức hành vi:

1. Dùng conversation ID A, gửi tin nhắn chứa một sở thích dễ xác nhận.
2. Chạy một lượt hỏi lại để xác nhận Memory Advisor đã truy xuất đúng ngữ cảnh.
3. Xóa repository của A bằng API có kiểm tra quyền.
4. Đọc repository của A, xác nhận danh sách rỗng khi không có request ghi đồng thời.
5. Gửi lượt mới với cùng ID A. Kiểm tra prompt được dựng từ memory trống trước lượt mới, sau đó memory có thể được tạo lại từ các tin nhắn mới.
6. Lặp lại với hội thoại B để bảo đảm xóa A không ảnh hưởng B.

Không chỉ dựa vào câu trả lời ngôn ngữ tự nhiên của mô hình. Mô hình đôi khi đoán đúng thông tin cũ dù không có memory. Kết quả mạnh nhất ở lớp repository là trạng thái thực tế và cấu trúc prompt quan sát được trong môi trường test, với dữ liệu nhạy cảm đã được che.

### 9.3. Ma trận tình huống cần kiểm tra

| Tình huống | Cách kiểm tra | Kỳ vọng |
| --- | --- | --- |
| Xóa hội thoại đang có message | Gọi `deleteByConversationId(A)` rồi đọc A | A rỗng nếu không có ghi đồng thời |
| Không ảnh hưởng hội thoại khác | Lưu A và B, chỉ xóa A | B giữ nguyên |
| Xóa lặp | Gọi xóa A thêm lần nữa | Không xóa nhầm B, ứng dụng xử lý ổn định |
| ID không tồn tại | Gọi với ID hợp lệ nhưng chưa có memory | Ứng dụng xử lý theo hợp đồng repo và API |
| ID thuộc người khác | Gọi endpoint bằng tài khoản khác | Từ chối trước khi repository được gọi |
| Có request đang chạy | Gây race giữa xóa và lượt ChatClient | Cơ chế chặn/điều phối không để dữ liệu tái xuất hiện ngoài ý muốn |
| Có vector/summary | Lưu bản sao dẫn xuất trước khi xóa | Xóa/invalidate đúng phạm vi nếu yêu cầu là xóa dữ liệu toàn diện |
| JDBC lỗi kết nối | Giả lập lỗi DB | API không trả “thành công” giả; có retry/giám sát |
| Restart ứng dụng | Dùng JDBC repository sau xóa rồi restart | Dữ liệu đã xóa không phục hồi từ bảng active |
| Phục hồi backup | Khôi phục bản sao cũ trong môi trường kiểm soát | Có quy trình áp dụng lại yêu cầu xóa/tombstone đúng chính sách |

## 10. Lỗi thường gặp

### Lỗi 1 — Xóa đúng tên phương thức nhưng sai repository

Ứng dụng có hai `ChatMemoryRepository` hoặc môi trường database khác nhau. Service xóa trên bean A nhưng `ChatClient` đọc trên bean B.

**Xử lý:** kiểm tra wiring/bean, cấu hình `DataSource` và Advisor. Chắc chắn thao tác xóa hướng đến chính repository mà memory đang dùng.

### Lỗi 2 — Dùng conversation ID chung

Ví dụ mọi request đều dùng `"default"`. Khi xóa ID này, nhiều người dùng có thể mất chung ngữ cảnh hoặc đã bị trộn thông tin ngay từ trước.

**Xử lý:** sinh ID theo hội thoại và chủ sở hữu ở máy chủ, kiểm tra phân quyền, không dùng mặc định toàn hệ thống.

### Lỗi 3 — Xóa trong repository nhưng UI vẫn thấy lịch sử

UI có thể đọc từ bảng transcript riêng. Đây có thể là hành vi đúng nếu API được mô tả là “xóa bộ nhớ gợi nhớ” chứ không phải “xóa tất cả lịch sử”.

**Xử lý:** phân biệt rõ hai mục đích sản phẩm. Nếu yêu cầu là xóa toàn bộ dữ liệu, điều phối xóa các kho phù hợp theo chính sách.

### Lỗi 4 — Xóa rồi tin nhắn cũ tái xuất hiện

Một lượt ChatClient đang chạy hoặc job đồng bộ muộn ghi lại message sau khi xóa.

**Xử lý:** quản lý trạng thái `DELETING/DELETED`, chặn lượt mới, điều phối lượt đang chạy, kiểm tra idempotency.

### Lỗi 5 — Xóa memory nhưng Vector Store vẫn trả ký ức cũ

Embedding đã được lưu độc lập, không nằm trong `ChatMemoryRepository`.

**Xử lý:** thiết kế metadata `conversationId`/`tenantId`, lưu ánh xạ document ID và xóa/invalidate đúng các vector liên quan.

### Lỗi 6 — Dựa vào `void` để tuyên bố dữ liệu đã được xóa vĩnh viễn

`void` chỉ là kiểu trả về; không có thống kê bản sao dữ liệu đã xóa. Hoàn thành một phương thức không chứng minh toàn bộ pipeline dữ liệu đã được làm sạch.

**Xử lý:** tách kết quả theo kho, đối soát và dùng ngôn ngữ thông báo chính xác phạm vi.

### Lỗi 7 — Nhầm API của Chat Memory và Session Memory

Project đang dùng Spring AI 2.1 Session Advisors nhưng code xóa vẫn chỉ gọi `ChatMemoryRepository.deleteByConversationId`.

**Xử lý:** kiểm tra loại memory và repository thực sự được cấu hình. Với Session Memory, dùng `SessionService.delete(sessionId)` sau khi kiểm tra quyền.

## 11. Bài thực hành

### Bài tập A — Xóa một hội thoại, giữ các hội thoại còn lại

Tạo `InMemoryChatMemoryRepository` và lưu ba hội thoại:

```text
tenant-1:user-A:conversation-1 → ["Xin chào", "Tôi đang học Java"]
tenant-1:user-A:conversation-2 → ["Cho ví dụ Spring AI"]
tenant-1:user-B:conversation-3 → ["Giải thích JDBC"]
```

Gọi `deleteByConversationId("tenant-1:user-A:conversation-1")`. Viết kiểm thử chứng minh hội thoại 1 rỗng, hội thoại 2 và 3 không đổi. Sau đó thử xóa hội thoại 3 bằng tài khoản A ở cấp service: thao tác phải bị từ chối **trước khi gọi repository**.

### Bài tập B — Reset ngữ cảnh trong `ChatClient`

Tạo `MessageWindowChatMemory` với `maxMessages(6)` và một `MessageChatMemoryAdvisor`. Gửi hai lượt, xác nhận memory đã ghi thông điệp, gọi `chatMemory.clear(conversationId)`, đọc lại memory và bắt đầu câu hỏi mới. Giải thích vì sao lượt mới có thể tạo nội dung memory trở lại và điều đó khác với quy trình xóa vĩnh viễn toàn bộ conversation.

### Bài tập C — Xóa có nhiều kho

Thiết kế sơ đồ service có ba kho: `ChatMemoryRepository` (prompt memory), PostgreSQL transcript (lịch sử đầy đủ), Vector Store (ký ức dài hạn). Người dùng gửi yêu cầu “Xóa mọi dữ liệu của cuộc trò chuyện này”. Hãy định nghĩa:

- Bước xác thực chủ sở hữu và trạng thái hội thoại để ngăn ghi mới;
- Các bản ghi phải xóa/invalidate ở từng kho;
- Cách ghi nhận tiến độ khi xóa PostgreSQL thành công nhưng Vector Store lỗi;
- Cách kiểm tra lại và retry mà không xóa nhầm hội thoại khác;
- Thông báo cho người dùng phản ánh đúng trạng thái hoàn tất.

### Câu hỏi tự kiểm tra

**1. `deleteByConversationId` nhận tham số nào?** Một `String conversationId`.

**2. Nó có trả số thông điệp bị xóa không?** Không, kiểu trả về là `void`.

**3. `chatMemory.clear(id)` có phải một cách xóa ở tầng `ChatMemory` không?** Có; với `MessageWindowChatMemory` dùng repository, nó dọn memory của ID đó.

**4. Xóa JDBC chat memory có xóa vector embedding và transcript khác không?** Không.

**5. Nếu một lượt đang chạy ghi message sau khi xóa, repository có thể lại có nội dung không?** Có. Cần điều phối đồng thời hoặc dùng ID mới/tombstone theo mục tiêu sản phẩm.

**6. Session Memory 2.1 dùng API nào để xóa session và event?** `SessionService.delete(sessionId)`.

**7. Chỉ cần ID khó đoán là đủ quyền xóa không?** Không. Luôn xác minh quyền của người gọi.

## 12. Tài liệu tham khảo

- [Spring AI Reference — Chat Memory, Conversation IDs và Storage](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI Reference — ChatClient và Memory Advisors](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI API — ChatMemoryRepository](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html)
- [Spring AI Reference — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI API — SessionService](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/session/SessionService.html)
- [Spring AI Reference — Vector Store API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)

> **Ghi nhớ:** `deleteByConversationId(conversationId)` xóa **thông điệp đang được lưu cho một ID trong `ChatMemoryRepository` cụ thể**. Một thao tác xóa an toàn phải kiểm tra quyền và xử lý ghi đồng thời; một yêu cầu xóa dữ liệu toàn diện còn phải xem xét transcript, Session Memory, Vector Store, summary, cache và chính sách lưu giữ.
