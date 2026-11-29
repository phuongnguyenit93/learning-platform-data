# Phân vùng theo tổ chức, người dùng và cuộc hội thoại

Một ChatClient trong ứng dụng Spring AI có thể đồng thời phục vụ nhiều tổ chức, nhiều người dùng và nhiều cuộc trò chuyện. Nếu tất cả dùng chung một khóa ChatMemory, người dùng có thể nhìn thấy thông tin của nhau. Nếu ứng dụng lại tạo khóa mới ở mọi request, trợ lý không thể tiếp tục ngữ cảnh của chính hội thoại đó. **Phân vùng bộ nhớ theo tổ chức, người dùng và cuộc hội thoại** là cách xác lập ranh giới dữ liệu để tránh cả hai sai lầm.

Bài học thuộc chương **Định danh hội thoại** của module **SPRING_AI_MEMORY_ADVISORS**. Chúng ta sẽ tìm hiểu cách thiết kế khóa ổn định cho ChatMemory, ánh xạ quyền sở hữu, kết nối MessageChatMemoryAdvisor với ChatClient, lưu trữ qua ChatMemoryRepository và phối hợp bộ nhớ ngữ nghĩa từ Vector Store. Những nguyên tắc này đồng thời ảnh hưởng đến **quyền riêng tư, chi phí và tính nhất quán** của hệ thống.

## 1. Tổ chức, người dùng và cuộc hội thoại là ba phạm vi khác nhau

Hãy hình dung nền tảng hỗ trợ nhiều doanh nghiệp:

~~~text
Tenant Alpha
├── User Lan
│   ├── Thread 101: Học ChatMemory
│   └── Thread 102: Hỏi về Vector Store
└── User Minh
    └── Thread 103: Thiết kế JDBC repository

Tenant Beta
├── User An
│   └── Thread 101: Hướng dẫn Kotlin
└── User Huy
    └── Thread 201: Tư vấn ứng dụng
~~~

Ở đây, **Thread 101** của Alpha và **Thread 101** của Beta có cùng mã hiển thị nhưng là hai hội thoại hoàn toàn khác. Ngay trong Alpha, hai thread của Lan cũng không mặc nhiên được dùng chung lịch sử.

| Phạm vi | Mục đích | Ví dụ dữ liệu |
| --- | --- | --- |
| **Tenant/tổ chức** | Ranh giới quản trị, sở hữu và chính sách dữ liệu | Công ty Alpha |
| **User/người dùng** | Chủ thể đã xác thực, thành viên có các quyền khác nhau | Lan thuộc Alpha |
| **Thread/cuộc hội thoại** | Chuỗi Message có mạch ngữ cảnh và vòng đời riêng | Thread 102 của Lan |
| **Memory key** | Khóa nội bộ mà ChatMemory dùng để tìm lịch sử | UUID duy nhất cho Thread 102 |

Điểm quan trọng: **memory key thường đại diện cho một thread logic**, còn user và tenant giúp xác định ai được phép truy cập thread đó. Không phải lúc nào cũng cần đưa cả ba ID vào một chuỗi.

### Ba lỗi phổ biến

1. Dùng **user ID làm conversation ID** cho mọi thread: hai cuộc trò chuyện của cùng một user bị gộp lịch sử.
2. Dùng **thread ID cục bộ** mà không phân biệt tenant: hai khách hàng có cùng thread ID bị trộn Message.
3. Dùng **conversation ID như mật khẩu truy cập**: ai đoán được ID cũng có thể gọi get hoặc clear nếu tầng ứng dụng không kiểm tra quyền.

Lỗi thứ ba đặc biệt nghiêm trọng: **khóa dữ liệu không phải bằng chứng phân quyền**.

## 2. ChatMemory hiểu conversation ID như thế nào?

Ở tầng Spring AI, ChatMemory quản lý Message theo một khóa hội thoại:

~~~java
chatMemory.add(conversationId, messages);
chatMemory.get(conversationId);
chatMemory.clear(conversationId);
~~~

Trong ứng dụng dùng MessageChatMemoryAdvisor, ta có thể truyền khóa đó cho ChatClient theo từng lời gọi:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;

String response = chatClient.prompt()
        .user("Hãy tiếp tục ví dụ Java ở lượt trước.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
~~~

Khi xử lý lời gọi, Memory Advisor sử dụng conversation ID để lấy các Message được ChatMemory quản lý rồi đưa lịch sử phù hợp vào Prompt. ChatMemoryRepository có thể lưu dữ liệu ở RAM hoặc JDBC, nhưng **bản thân ChatMemory không tự hiểu cấu trúc tenant–user–thread của sản phẩm** nếu ứng dụng không thiết kế và kiểm tra những ranh giới đó.

Một ID truyền vào sai sẽ dẫn tới các tình huống khác nhau:

| Lỗi ID | Hậu quả |
| --- | --- |
| Dùng ID khác giữa lượt đầu và lượt sau | Trợ lý không lấy được lịch sử cũ |
| Dùng một ID cho hai thread khác nhau | Lịch sử bị trộn |
| Dùng ID của thread không được cấp quyền | Rò rỉ hoặc sửa/xóa bộ nhớ nếu ứng dụng bỏ qua phân quyền |
| Dùng một ID riêng cho mỗi thành viên của thread chung | Thành viên không nhìn thấy cùng ngữ cảnh |
| Dùng ID cũ sau khi thread đã chuyển vòng đời | Có thể lấy nhầm dữ liệu từ phiên hội thoại không còn hiệu lực |

**Yêu cầu cốt lõi:** ID cần ổn định trong đúng một mạch hội thoại, duy nhất giữa những mạch không được chia sẻ và chỉ được sử dụng sau khi đã xác minh quyền.

## 3. Hai chiến lược đặt khóa bộ nhớ

### 3.1. Tạo key có namespace

Ứng dụng có thể xây khóa từ tenant và thread:

~~~text
tenant=alpha;thread=101
tenant=beta;thread=101
~~~

Hai giá trị khác nhau sẽ trỏ đến hai vùng ChatMemory khác nhau. Đây là cách dễ hiểu, nhưng phải bảo đảm:

- Tenant được lấy từ danh tính đã **xác thực**, không tin tenantId tự khai từ client.
- Thread phải thuộc tenant đang xử lý và người gửi phải có quyền.
- Quy tắc định dạng và chuẩn hóa khóa được áp dụng ở mọi phương thức add/get/clear.
- Dấu phân cách được mã hóa hoặc thiết kế để các bộ ID khác nhau không cho cùng một chuỗi.
- Không nhét email, số điện thoại hoặc thông tin cá nhân khác vào key nếu không cần.

Chẳng hạn, ghép tùy tiện bằng dấu hai chấm có thể tạo xung đột giữa (tenant = "a:b", thread = "c") và (tenant = "a", thread = "b:c"). Một scheme có đặc tả chặt chẽ tránh được lỗi này.

### 3.2. Sử dụng khóa opaque duy nhất toàn cục

Một thiết kế phổ biến khác là cấp **UUID nội bộ** khi tạo thread:

~~~text
(tenant=Alpha, thread=101) -> memoryKey=X
(tenant=Beta,  thread=101) -> memoryKey=Y
(tenant=Alpha, thread=102) -> memoryKey=Z
~~~

Trong đó:

- Bộ **tenantId + threadId** xác định một hội thoại ở tầng nghiệp vụ.
- **memoryKey** là định danh nội bộ, không cần lộ cho người dùng.
- **userId** là danh tính sử dụng để kiểm tra quyền, không nhất thiết là một phần của memoryKey.
- Cơ sở dữ liệu áp dụng ràng buộc **UNIQUE** cho memoryKey.

Ưu điểm là đổi tên thread hoặc thay đổi thành viên không buộc phải đổi key; khi dùng UUID opaque, khóa cũng ít để lộ ý nghĩa nghiệp vụ hơn. Nhưng **UUID khó đoán vẫn không phải cơ chế xác thực/ủy quyền**.

| Tiêu chí | Namespace gồm tenant/thread | UUID opaque trong bảng ánh xạ |
| --- | --- | --- |
| Trực quan khi debug | Dễ hiểu hơn | Cần đọc bảng ánh xạ |
| Nguy cơ xung đột định dạng | Phải xử lý delimiters và canonicalization | Giảm khi UUID có ràng buộc UNIQUE |
| Có thể lộ ID nghiệp vụ | Có | Thường không |
| Đổi tên/di chuyển thread | Cần xem lại phụ thuộc định dạng | Có thể giữ khóa nếu vẫn cùng thread logic |
| Hội thoại nhóm | Các thành viên cần tạo cùng key | Một thread dùng chung một memoryKey |
| Kiểm tra ACL | Luôn cần | Luôn cần |

Trong bài này, các ví dụ ưu tiên memoryKey opaque do server quản lý.

## 4. Phân quyền phải diễn ra trước khi đọc lịch sử

Giả sử URL API có dạng:

~~~text
POST /api/threads/{threadId}/messages
~~~

Người dùng có thể thay threadId trong URL. Vì vậy, việc có threadId **không chứng minh** người dùng là chủ sở hữu. Ứng dụng phải:

1. Xác thực người gửi, xác định tenant và user từ phiên đăng nhập/token hợp lệ.
2. Tìm thread **trong đúng tenant**.
3. Kiểm tra quyền của user với thread và hành động đang thực hiện.
4. Chỉ sau đó tra memoryKey nội bộ và gọi ChatClient/ChatMemory.

~~~mermaid
flowchart TD
    Q["Request với threadId"] --> AUTH["Xác thực tenant/user"]
    AUTH --> ACL["Kiểm tra quyền user với thread"]
    ACL --> D{"Được phép?"}
    D -- "Không" --> ERR["Từ chối, chưa đọc bộ nhớ"]
    D -- "Có" --> DIR["Lấy memoryKey đã lưu"]
    DIR --> CC["ChatClient + Advisor param"]
    CC --> MEM["ChatMemory.get(memoryKey)"]
    MEM <--> REP[("ChatMemoryRepository")]
    CC --> MODEL["ChatModel"]
    MODEL --> OUT["Trả câu trả lời"]
~~~

Đừng truy xuất Message trước rồi mới kiểm tra quyền lúc trả kết quả. Lúc đó dữ liệu đã có thể được đưa vào Prompt và gửi sang nhà cung cấp mô hình.

### Các quyền không nhất thiết giống nhau

| Hành động | Điều cần kiểm tra |
| --- | --- |
| Xem transcript | Được đọc lịch sử của thread |
| Hỏi đáp/gửi Message | Được tham gia và ghi vào thread |
| Thêm thành viên | Có quyền quản lý quyền truy cập |
| ChatMemory.clear | Có quyền làm mới/xóa bộ nhớ thread |
| Xóa toàn bộ dữ liệu | Có quyền tương ứng với quy trình xóa và chính sách lưu giữ |
| Truy xuất Vector Store | Có quyền trên **các tài liệu hoặc ký ức riêng lẻ** được truy xuất |

Một người có quyền gửi tin nhắn không nhất thiết được quyền xóa ngữ cảnh của cả phòng thảo luận.

## 5. Thread cá nhân và thread nhóm

### Hội thoại cá nhân

~~~text
Alpha / Lan / Thread A -> memoryKey A
Alpha / Lan / Thread B -> memoryKey B
Alpha / Minh / Thread C -> memoryKey C
~~~

Dù Lan sở hữu cả A và B, hai thread vẫn có lịch sử độc lập. Chỉ khi sản phẩm chủ động cho phép dùng chung sở thích cá nhân hoặc dữ kiện dài hạn mới có thêm nguồn ngữ cảnh liên thread.

### Hội thoại được chia sẻ

~~~text
Alpha / Project Thread P
├── Lan (thành viên có quyền)
├── Minh (thành viên có quyền)
└── memoryKey P
~~~

Nếu sản phẩm muốn hai thành viên tiếp tục cùng một mạch trò chuyện, cả Lan và Minh phải được ánh xạ tới **memoryKey P**, sau khi kiểm tra quyền. Nếu memoryKey được tạo từ (tenant, user, thread), hai thành viên sẽ có **hai lịch sử khác nhau**, trái với mục tiêu chia sẻ.

Dữ kiện **cá nhân** của Lan là một nguồn khác với lịch sử chung của Project Thread P. Không nên tự động đưa ký ức riêng của Lan vào Prompt mà Minh có thể xem hoặc tiếp tục.

**Nguyên tắc:** conversation ID tương ứng với **đơn vị hội thoại logic**, còn ACL điều khiển những user nào được phép sử dụng nó.

## 6. Bảng ánh xạ tenant, thread và quyền thành viên

Có thể tạo một lớp dữ liệu nghiệp vụ quản lý thread, tách khỏi schema nội bộ của Spring AI. DDL dưới đây là **ví dụ PostgreSQL cho ứng dụng**, không phải cấu trúc mặc định của JdbcChatMemoryRepository:

~~~sql
CREATE TABLE chat_thread (
    tenant_id       UUID NOT NULL,
    thread_id       UUID NOT NULL,
    memory_key      UUID NOT NULL UNIQUE,
    owner_user_id   UUID NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, thread_id)
);

CREATE TABLE chat_thread_member (
    tenant_id        UUID NOT NULL,
    thread_id        UUID NOT NULL,
    user_id          UUID NOT NULL,
    can_write        BOOLEAN NOT NULL DEFAULT FALSE,
    can_clear_memory BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (tenant_id, thread_id, user_id),
    FOREIGN KEY (tenant_id, thread_id)
        REFERENCES chat_thread (tenant_id, thread_id)
);
~~~

Khi người dùng gửi câu hỏi, ứng dụng có thể tra memoryKey theo cả tenant, thread, user và quyền ghi:

~~~sql
SELECT t.memory_key
FROM chat_thread AS t
JOIN chat_thread_member AS m
  ON m.tenant_id = t.tenant_id
 AND m.thread_id = t.thread_id
WHERE t.tenant_id = :verifiedTenantId
  AND t.thread_id = :threadId
  AND m.user_id = :authenticatedUserId
  AND m.can_write = TRUE;
~~~

Không có hàng khớp thì **không được gọi ChatMemory**. Muốn xóa bộ nhớ, thay điều kiện quyền bằng quyền xóa phù hợp.

Cấu trúc này là mẫu tối giản: hệ thống thực tế còn có thể cần xác nhận user đang hoạt động, vai trò của user trong tenant, trạng thái thread, nhóm thành viên, quyền được thừa kế, cache và row-level security. Quyền truy cập phải được thực thi ở tầng nghiệp vụ và cơ sở dữ liệu theo mức độ bảo vệ cần thiết.

### Vì sao không sửa trực tiếp bảng của Spring AI?

Một ChatMemoryRepository dùng JDBC trong Spring AI có schema và hợp đồng lưu Message riêng tùy phiên bản. Ví dụ chat_thread nói trên dùng để **ánh xạ và phân quyền**, không yêu cầu thay đổi bảng nội bộ do framework quản lý.

Một ứng dụng cần kiểm soát tenant ở repository có thể thiết kế triển khai riêng phù hợp hợp đồng ChatMemoryRepository, nhưng phải kiểm tra đầy đủ cách lưu Message, thứ tự, clear và các kiểu Message đặc biệt. Không nên giả định repository mặc định tự hiểu tenantId chỉ vì ứng dụng có trường này trong bảng khác.

## 7. Ví dụ cấu hình Spring AI với ChatClient

Một ChatClient dùng chung có thể được cấu hình với MessageChatMemoryAdvisor và MessageWindowChatMemory. Đoạn code sử dụng phong cách API phổ biến của Spring AI 1.x; cần đồng bộ dependency với phiên bản dự án.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultiTenantChatConfig {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory chatMemory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
~~~

Repository in-memory phù hợp demo, không bền vững qua restart và không tự chia sẻ dữ liệu giữa các instance. Trong môi trường nhiều instance, có thể dùng repository JDBC thích hợp; **đổi backend lưu trữ không thay thế việc xác thực hoặc phân quyền user/tenant**.

### Service dùng memoryKey được server xác minh

Một service có thể chỉ nhận memoryKey từ dịch vụ quản lý thread sau khi kiểm tra quyền:

~~~java
import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

// Actor phải được tạo từ danh tính đã xác thực của server.
record Actor(UUID tenantId, UUID userId) {}

interface ThreadDirectory {
    // Ném lỗi nếu actor không có quyền gửi Message.
    String requireWritableMemoryKey(Actor actor, UUID threadId);

    // Ném lỗi nếu actor không có quyền xóa bộ nhớ.
    String requireClearableMemoryKey(Actor actor, UUID threadId);
}

@Service
public class ConversationService {

    private final ChatClient chatClient;
    private final ChatMemory chatMemory;
    private final ThreadDirectory threadDirectory;

    public ConversationService(
            ChatClient chatClient,
            ChatMemory chatMemory,
            ThreadDirectory threadDirectory
    ) {
        this.chatClient = chatClient;
        this.chatMemory = chatMemory;
        this.threadDirectory = threadDirectory;
    }

    public String ask(Actor actor, UUID threadId, String question) {
        String memoryKey = threadDirectory
                .requireWritableMemoryKey(actor, threadId);

        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        memoryKey
                ))
                .call()
                .content();
    }

    public void clearMemory(Actor actor, UUID threadId) {
        String memoryKey = threadDirectory
                .requireClearableMemoryKey(actor, threadId);
        chatMemory.clear(memoryKey);
    }
}
~~~

**Actor không được tạo từ userId hoặc tenantId do request body tự khai.** Lớp xác thực phải tạo nó từ phiên đăng nhập/token đã được xác minh. ThreadDirectory cũng không được trả memoryKey chỉ dựa trên việc thread ID tồn tại; nó phải kiểm tra đúng quyền.

Hỏi đáp và xóa dùng **cùng một key nội bộ**, nên khi người dùng có quyền xóa, ứng dụng xóa đúng hội thoại đang được Advisor dùng. Việc clear không tự xóa transcript, Vector Store, backup hoặc những bản sao khác.

### Bốn trường hợp cụ thể

~~~text
A = (Alpha, Lan, Thread 101)  -> key X
B = (Alpha, Lan, Thread 102)  -> key Y
C = (Alpha, Minh, Thread 101) -> key X, nếu Minh được cấp quyền
D = (Beta, Huy, Thread 101)   -> key Z
~~~

A và B thuộc cùng user nhưng phải khác bộ nhớ. A và C có thể chia sẻ bộ nhớ đúng theo sản phẩm khi cùng tham gia Thread 101. D phải tách hoàn toàn vì thuộc tenant khác.

## 8. Vòng đời conversation ID và mapping bền vững

Nếu mỗi HTTP request tạo memoryKey mới, chatbot không tiếp tục được lịch sử:

~~~text
Request 1: Thread 101 -> Key X
Request 2: Thread 101 -> Key Y   (sai nếu vẫn cùng thread)
Request 3: Thread 101 -> Key Z   (sai nếu vẫn cùng thread)
~~~

Đúng ra mapping được tạo **khi tạo thread**, sau đó lưu bền vững và sử dụng lại:

~~~text
Request 1: Thread 101 -> Key X
Request 2: Thread 101 -> Key X
Request 3: Thread 101 -> Key X
~~~

Các sự kiện vòng đời cần xác định rõ:

| Sự kiện | Xử lý hợp lý |
| --- | --- |
| Tạo thread | Sinh threadId và memoryKey duy nhất, lưu transaction và quyền ban đầu |
| Đổi tên thread | Giữ memoryKey nếu vẫn cùng cuộc trò chuyện |
| Thêm thành viên | Cấp quyền; cùng thread có thể dùng chung memoryKey |
| Thu hồi thành viên | Chặn các lần đọc/ghi tiếp theo, làm mới cache quyền |
| Chuyển thread sang tenant khác | Quy trình chuyển dữ liệu/quyền có kiểm soát, không chỉ sửa ID hiển thị |
| Bắt đầu thread mới | Sinh memoryKey mới |
| Làm mới ngữ cảnh | Clear đúng memoryKey theo quyền |
| Xóa toàn bộ dữ liệu | Xử lý các kho liên quan theo chính sách, không chỉ ChatMemory |
| Restart ứng dụng | Mapping bền vững phải vẫn chỉ tới cùng key |

Nếu muốn áp dụng version/epoch để ngăn những lời gọi cũ ghi lại dữ liệu sau clear, cần thiết kế key hoặc cơ chế kiểm tra phiên bản rõ ràng, nhất là khi có nhiều instance.

## 9. Phân vùng không chỉ dành cho JDBC

### Repository in-memory

Một InMemoryChatMemoryRepository chỉ quản lý dữ liệu trong tiến trình. Nếu nhiều instance độc lập dùng chung memoryKey nhưng mỗi instance có repository RAM riêng, lịch sử có thể khác nhau giữa các instance. Key giống nhau **không tự đồng bộ dữ liệu**.

### Repository JDBC

Kho JDBC chia sẻ có thể duy trì bộ nhớ qua restart và giữa instance. Nhưng nó không tự tách tenant khi nhận cùng một conversation ID. Nếu tầng ứng dụng để Alpha và Beta cùng sử dụng key X, dữ liệu có thể bị trộn dù backend bền vững.

### Kho transcript riêng

Ứng dụng có thể lưu lịch sử đầy đủ cho giao diện hoặc kiểm toán, bên cạnh ChatMemory có giới hạn cửa sổ. Kho transcript cần bộ lọc tenant, thread, quyền và thứ tự rõ ràng. **ChatMemoryRepository không mặc nhiên là transcript đầy đủ bất biến**, đặc biệt khi dùng MessageWindowChatMemory.

### Bộ nhớ Vector Store

Vector Store thường lưu dữ kiện ngữ nghĩa, không phải toàn bộ Message theo thứ tự. Cần xác định phạm vi truy xuất độc lập với memoryKey ChatMemory; phần tiếp theo phân tích kỹ hơn.

## 10. Phân vùng Vector Store theo tổ chức, user và thread

Một hệ thống có thể lưu ký ức dài hạn:

- **Phạm vi tenant:** tài liệu nội bộ được chia sẻ với nhóm có quyền.
- **Phạm vi user:** sở thích riêng của một người dùng.
- **Phạm vi thread:** quyết định và dữ kiện chỉ thuộc một hội thoại hoặc dự án.
- **Phạm vi dữ liệu công khai:** tài liệu dùng chung, không phụ thuộc tenant, nếu chính sách cho phép.

Ví dụ, Lan từng nói “Tôi muốn ví dụ Java” ở một thread riêng. Nếu lưu thành sở thích **cá nhân**, ứng dụng phải cân nhắc liệu có được đưa sở thích này vào Prompt của phòng chat nhóm hay không; các thành viên khác có thể thấy nội dung được sử dụng trong câu trả lời.

~~~mermaid
flowchart TD
    REQ["Câu hỏi của user trong thread T"] --> AUTH["Xác thực tenant/user/thread"]
    AUTH --> M["ChatMemory theo memoryKey T"]
    AUTH --> V["Vector Store với ACL theo nguồn"]
    V --> F["Lọc tenant, scope, user/thread và quyền"]
    M --> P["Ghép lịch sử Message gần nhất"]
    F --> P
    P --> MODEL["ChatModel"]
    MODEL --> OUT["Câu trả lời"]
~~~

Một tài liệu ký ức có thể chứa metadata minh họa:

~~~json
{
  "tenant_id": "alpha",
  "scope": "user",
  "owner_user_id": "lan",
  "thread_id": null,
  "source": "user-confirmed-preference",
  "updated_at": "2026-11-28T00:00:00Z"
}
~~~

Đây là **cấu trúc do ứng dụng đề xuất**, không phải schema bắt buộc của Spring AI. Các bộ lọc phải được hệ thống truy xuất **thực thi thật sự**, không chỉ truyền một chuỗi tenantId qua tham số mà giả định kho vector tự giới hạn kết quả.

Nếu chỉ filter theo tenant, dữ kiện riêng của Lan có thể lọt vào Prompt của Minh trong cùng tổ chức. Nếu chỉ filter theo user, một người tham gia nhiều tenant có thể trộn ký ức công việc giữa các nơi. **Cần xét đồng thời tenant, scope và quyền theo tài liệu**.

Kết quả Vector Store thường được sắp theo mức liên quan ngữ nghĩa, không phải thời gian hội thoại. Không được coi chúng là các Message theo trình tự hoặc tự nâng nội dung retrieval lên vai trò SystemMessage.

## 11. Cửa sổ thông điệp và chi phí ngữ cảnh

**MessageWindowChatMemory** giới hạn số Message còn được quản lý trong từng conversation ID. Phân vùng đúng giúp cửa sổ chỉ chứa Message của thread tương ứng, nhưng không bảo đảm mọi dữ kiện quan trọng tồn tại mãi.

Giả sử Thread A chứa hai Message đầu:

~~~text
User: Tôi ưu tiên ví dụ Java.
Assistant: Tôi sẽ dùng Java.
~~~

Sau nhiều lượt và vượt maxMessages, những Message trên có thể bị loại. Trợ lý có thể không còn biết sở thích Java **dù key chính xác và backend JDBC còn hoạt động**. Đây là giới hạn của chính sách cửa sổ, không phải lỗi phân vùng.

Bên cạnh đó, **số Message không bằng số token**. Một Message chứa tài liệu dài có thể tốn nhiều token hơn hàng chục Message ngắn. Cần đo Prompt thực tế sau khi Memory Advisor, Retrieval Advisor và SystemMessage được ghép lại.

Phân vùng đúng hạn chế thông tin không liên quan được đưa vào Prompt, giúp tránh lãng phí token và nguy cơ lộ dữ liệu; nhưng vẫn cần chính sách giới hạn cửa sổ, retrieval có chọn lọc và đo lường chi phí.

## 12. Clear, xóa dữ liệu và quyền của thread dùng chung

Nếu user có quyền làm mới ngữ cảnh, service có thể gọi:

~~~java
chatMemory.clear(memoryKey);
~~~

Phạm vi thao tác này là **Message do ChatMemory quản lý theo key**, không tự xóa transcript, embedding trong Vector Store, log, backup hoặc dữ liệu đã gửi tới mô hình.

Đối với **thread nhóm**, clear(memoryKey) làm rỗng lịch sử chung, không chỉ xóa “bộ nhớ cá nhân” của người nhấn nút. Vì vậy, quyền clear nên được kiểm tra riêng với quyền hỏi đáp.

Nút **“Bắt đầu cuộc trò chuyện mới”** có thể tạo một thread/memoryKey mới mà vẫn giữ thread cũ theo chính sách. Nút **“Xóa toàn bộ dữ liệu hội thoại”** yêu cầu một quy trình rộng hơn, xác định phạm vi và vị trí dữ liệu cần xóa. Không nên ánh xạ cả hai nút vào một lệnh clear rồi cam kết mọi dữ liệu đã biến mất.

### Lỗi khi có request đang xử lý

Nếu một yêu cầu cũ đã đọc lịch sử rồi ChatMemory.clear được gọi, yêu cầu cũ có thể hoàn thành **sau khi clear** và ghi Message trở lại. Muốn cam kết “xóa có hiệu lực ngay”, cần cơ chế điều phối hoặc version/epoch và chặn ghi của thế hệ cũ. Đúng memoryKey không tự giải quyết race condition.

## 13. Đồng thời và thay đổi quyền giữa lúc xử lý

Hai request cùng thread có thể cùng đọc một lịch sử, xử lý song song và ghi Message theo thứ tự hoàn tất:

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Request A
    participant B as Request B
    participant D as ThreadDirectory
    participant M as ChatMemory
    participant L as ChatModel
    A->>D: requireWritableMemoryKey(actorA, threadT)
    D-->>A: Key X
    B->>D: requireWritableMemoryKey(actorB, threadT)
    D-->>B: Key X
    A->>M: get(X)
    B->>M: get(X)
    A->>L: Prompt A
    B->>L: Prompt B
    L-->>B: Response B
    B->>M: add(X, Message B)
    L-->>A: Response A
    A->>M: add(X, Message A)
    Note over M: Thứ tự ghi có thể khác thứ tự nhận
~~~

Nếu ứng dụng cần hội thoại tuyến tính, hãy điều phối từng thread, kiểm soát phiên bản hoặc dùng cơ chế đồng bộ phù hợp với nhiều instance. **Cùng conversation ID chỉ xác định cùng bộ nhớ, không làm request chạy tuần tự.**

Quyền thành viên cũng có thể đổi khi request đang chạy. Nếu Minh bị thu hồi quyền giữa lúc một lời gọi mô hình chưa hoàn thành, ứng dụng phải xác định chính sách: hủy request, ngăn trả kết quả, kiểm tra lại quyền trước khi ghi/đưa dữ liệu ra ngoài hay cho phép request đã được chấp thuận hoàn tất. Với dữ liệu nhạy cảm, nên cân nhắc kiểm tra quyền tại nhiều điểm và tránh cache quyền quá cũ.

Không thể thu hồi Prompt đã gửi tới nhà cung cấp chỉ bằng cách đổi ACL hoặc gọi clear; chính sách xử lý dữ liệu và hủy request của nhà cung cấp cũng là một phạm vi cần quản lý.

## 14. Kiểm thử tách bộ nhớ giữa các thread

Một unit test trực tiếp với ChatMemory có thể chứng minh hai memoryKey khác nhau không trộn Message:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.UserMessage;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ConversationPartitionTest {

    @Test
    void independentThreadsHaveSeparateMemory() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(10)
                .build();

        String alphaThreadKey =
                "23831cdb-7c3f-466d-a0bd-6e591e272b0e";
        String betaThreadKey =
                "cb3ad33b-7a93-4743-a063-708b64a2a3d0";

        memory.add(alphaThreadKey, List.of(
                new UserMessage("Alpha dùng Java.")
        ));
        memory.add(betaThreadKey, List.of(
                new UserMessage("Beta dùng Kotlin.")
        ));

        assertEquals(1, memory.get(alphaThreadKey).size());
        assertEquals(1, memory.get(betaThreadKey).size());
        assertTrue(memory.get(alphaThreadKey).get(0)
                .getText().contains("Java"));
        assertTrue(memory.get(betaThreadKey).get(0)
                .getText().contains("Kotlin"));

        memory.clear(alphaThreadKey);

        assertTrue(memory.get(alphaThreadKey).isEmpty());
        assertEquals(1, memory.get(betaThreadKey).size());
    }
}
~~~

Test này xác minh **cơ chế phân chia ChatMemory bằng key**, chưa kiểm chứng người dùng có được phép dùng từng key không. Để kiểm chứng bảo mật, phải thử qua ThreadDirectory, service và endpoint đã xác thực.

### Ma trận test cho một ứng dụng nhiều tenant

| Trường hợp | Kết quả yêu cầu |
| --- | --- |
| Cùng user có hai thread riêng | Hai memoryKey khác nhau, không trộn Message |
| Hai tenant có cùng thread ID hiển thị | Hai memoryKey khác nhau |
| Hai user được phép vào cùng thread nhóm | Có thể dùng cùng memoryKey theo chính sách |
| User không là thành viên của thread | Từ chối trước khi ChatMemory.get |
| User có quyền hỏi nhưng không được clear | Từ chối xóa bộ nhớ |
| Người dùng bị thu hồi quyền | Không được tiếp tục truy xuất theo chính sách |
| Đổi tên thread | Mapping memoryKey không bị đổi không cần thiết |
| Restart và dùng JDBC chung | Ánh xạ và các Message còn được quản lý vẫn đúng thread |
| Clear một thread | Thread khác không bị mất Message |
| Hai request cùng thread đồng thời | Thứ tự ghi tuân thủ chính sách và không lẫn version |
| Vector Store có ký ức cá nhân | Không xuất hiện trong Prompt user khác trái quyền |
| Dữ kiện bị loại khỏi cửa sổ | Phân biệt giới hạn bộ nhớ với lỗi mapping |

### Kiểm thử tích hợp ChatClient

Khi kiểm tra Advisor, có thể dùng **ChatModel stub** để thu danh sách Message mà mô hình nhận. Với request của Alpha, xác minh Prompt **không chứa Message của Beta**, ngay cả khi hai thread có cùng mã hiển thị.

Cũng cần thử dịch vụ ánh xạ sau khi restart, vì key được tạo lại tùy tiện sẽ khiến hội thoại mất lịch sử dù đã lưu bằng JDBC.

## 15. Quyền riêng tư, chi phí và vận hành

Phân vùng dữ liệu phải nhất quán ở mọi lớp, không chỉ trong một hàm tạo conversation ID:

| Chủ đề | Nguyên tắc |
| --- | --- |
| **Định danh** | Dùng ID ổn định do server quản lý; tránh dựa trên tên người dùng hoặc nhãn thread |
| **Phân quyền** | Xác thực tenant/user, kiểm tra quyền trước khi đọc/ghi/xóa |
| **Lưu trữ** | Repository có thể chung DB nhưng không được dùng chung key sai phạm vi |
| **Vector Store** | Filter theo tenant, scope, user/thread và ACL nguồn |
| **Quyền riêng tư** | Không ghi nguyên văn Prompt, Message nhạy cảm hoặc token bí mật vào log tùy tiện |
| **Lưu giữ dữ liệu** | Có chính sách thời hạn lưu và xóa cho ChatMemory, transcript, Vector Store, backup |
| **Chi phí** | Đo token, số Message, kích thước retrieval và độ trễ theo thread/tenant |
| **Tính nhất quán** | Một mapping bền vững dùng chung cho REST, websocket, streaming, batch và clear |

Đặc biệt, dữ kiện vừa được thêm lại vào Prompt có thể được chuyển cho nhà cung cấp ChatModel. Việc ứng dụng lưu được dữ liệu không đồng nghĩa nó được phép dùng lại dữ liệu ấy cho bất cứ người dùng hoặc mục đích nào.

Không nên dùng cùng một HashMap mutable ở service singleton để đặt conversation ID cho mọi request; hãy truyền key bằng tham số **theo từng lời gọi ChatClient** để tránh request này ghi đè ngữ cảnh request khác.

## 16. Bài thực hành tổng hợp

Hãy xây dựng chatbot Spring AI có nhiều tenant, ChatClient dùng chung và Memory Advisor.

**Giai đoạn A — Thiết kế định danh**

1. Tạo tenant Alpha, Beta; mỗi tenant có hai người dùng và hai thread.
2. Chọn chiến lược key: namespace chuẩn hóa hoặc opaque UUID duy nhất.
3. Thiết kế mapping tenant/thread → memoryKey lưu trong database.
4. Tạo quyền đọc, ghi, xóa cho mỗi user; thêm ít nhất một thread nhóm.

**Giai đoạn B — Kết nối ChatClient**

1. Cấu hình MessageChatMemoryAdvisor với ChatMemory và repository.
2. Viết ThreadDirectory kiểm tra quyền trước khi trả memoryKey.
3. Gửi hai lượt cùng thread và xác minh lịch sử được tiếp tục.
4. Chuyển sang thread khác cùng user, xác minh không trộn dữ liệu.
5. Gửi request từ thành viên thứ hai của thread nhóm, xác minh cùng ngữ cảnh khi được cấp quyền.

**Giai đoạn C — Kiểm tra bảo mật**

1. Gửi request của tenant Alpha tới thread của Beta và xác minh bị từ chối.
2. Thử dùng user có quyền hỏi để xóa bộ nhớ khi không có quyền clear.
3. Kiểm tra tài liệu Vector Store chỉ truy xuất trong phạm vi phù hợp.
4. Thử một sở thích cá nhân và xác minh nó không bị tiết lộ cho thành viên khác trong thread nhóm.
5. Xóa bộ nhớ một thread và kiểm tra thread khác vẫn giữ dữ liệu.

**Giai đoạn D — Tính nhất quán và chi phí**

1. Chuyển sang JDBC repository, restart ứng dụng và so sánh mapping memoryKey.
2. Mô phỏng hai request cùng thread đồng thời, xác định quy tắc xử lý thứ tự.
3. Mô phỏng thu hồi quyền hoặc clear khi request cũ vẫn chạy.
4. Đo token Prompt, số Message lịch sử và độ trễ với nhiều mức cửa sổ khác nhau.

### Câu hỏi tự đánh giá

1. Vì sao user ID không nên là conversation ID dùng chung cho mọi thread của người đó?
2. Vì sao hai tenant có cùng thread ID vẫn phải có hai memoryKey khác nhau?
3. UUID khó đoán có thay thế được phân quyền không?
4. Trong thread nhóm, key có chứa user ID có thể gây vấn đề gì?
5. Cần kiểm tra những quyền nào trước khi gọi ChatMemory.get, add và clear?
6. Vì sao memoryKey phải được lưu bền vững giữa các request và lần restart?
7. Vì sao JDBC repository không tự bảo đảm cách ly tenant nếu key bị dùng sai?
8. Làm thế nào phân biệt ký ức cá nhân với lịch sử thread nhóm khi dùng Vector Store?
9. Tại sao cùng memoryKey không đồng nghĩa các request được xử lý tuần tự?
10. ChatMemory.clear có xóa luôn transcript, Vector Store và backup không?

**Ghi nhớ:** hãy coi conversation ID là **địa chỉ bộ nhớ của một hội thoại logic**, còn tenant và user là **thông tin để quyết định quyền sử dụng địa chỉ ấy**. Trong Spring AI, ứng dụng nên ánh xạ tenant/thread sang memoryKey ổn định, duy nhất, do server quản lý; kiểm tra quyền trước khi cho Memory Advisor đọc hoặc ghi; và phân biệt lịch sử chung của thread, sở thích cá nhân và ký ức ngữ nghĩa trong Vector Store. Đó là nền tảng để chatbot nhớ đúng người, đúng hội thoại và đúng phạm vi dữ liệu được phép sử dụng.
