# RedisChatMemoryRepository và điều kiện phiên bản hỗ trợ

Khi ứng dụng hội thoại chạy trên nhiều instance, việc giữ lịch sử trong bộ nhớ RAM của từng tiến trình khiến các lần gọi ChatClient có thể không nhìn thấy cùng ngữ cảnh. **RedisChatMemoryRepository** là một triển khai **ChatMemoryRepository** trong Spring AI, lưu thông điệp hội thoại lên **Redis Stack** để các tiến trình có thể cùng truy cập một kho dữ liệu. Tuy nhiên, không thể chỉ thêm một dependency có tên Redis rồi kỳ vọng tính năng hoạt động trên mọi phiên bản Spring AI và mọi máy chủ Redis. Bạn phải kiểm tra **phiên bản Spring AI, tên starter, prefix cấu hình, các module Redis được yêu cầu và hướng phát triển API**.

Bài này thuộc chương **Lưu trữ NoSQL** của module **SPRING_AI_MEMORY_ADVISORS**. Mục tiêu chung của module là quản lý ngữ cảnh qua **ChatMemory**, **ChatMemoryRepository** và các **Advisor** gắn với **ChatClient**, thực hành giới hạn cửa sổ, kết hợp truy xuất ngữ nghĩa với **Vector Store**, đồng thời xem xét quyền riêng tư, chi phí và tính nhất quán. Riêng ở đây, chúng ta tập trung vào RedisChatMemoryRepository, cách cấu hình và cách quyết định sử dụng nó khi Spring AI đang thay đổi API bộ nhớ qua các phiên bản.

> **Điểm cần nhớ trước khi bắt đầu:** tài liệu Spring AI 2.0 có RedisChatMemoryRepository dùng **Redis Stack 7.0+** với **RedisJSON** và **Redis Query Engine**. Từ **2.0.1** prefix cấu hình Redis chat memory thay đổi. Từ **2.1.0**, ChatMemory và các repository liên quan bị đánh dấu deprecated để chuyển sang **Session Memory**, với kế hoạch loại bỏ API cũ ở 3.0.0. Luôn xem tài liệu **đúng phiên bản dự án** trước khi chọn cách triển khai.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **RedisChatMemoryRepository** với **ChatMemory**, **MessageWindowChatMemory**, **MessageChatMemoryAdvisor** và Vector Store.
2. Xác định điều kiện hỗ trợ theo phiên bản Spring AI và giải thích sự khác nhau của prefix cấu hình trước/sau **2.0.1**.
3. Chuẩn bị Redis Stack có các module cần thiết, thay vì chỉ dựa vào một Redis server tối giản.
4. Thêm Redis chat memory repository starter qua Maven với Spring AI BOM tương thích.
5. Cấu hình host, port, ACL, mật khẩu, search index, key prefix, TTL và các giới hạn truy vấn.
6. Dùng repository Redis từ Spring Context để lưu/đọc message theo conversation ID; nối vào ChatClient bằng Advisor.
7. Kiểm chứng dữ liệu, hạn sử dụng, phạm vi conversation ID, tính nhất quán và giới hạn độ bền dữ liệu.
8. Nhận biết thời điểm nên dùng API bộ nhớ cũ để bảo trì và khi nào nên chuẩn bị chuyển sang Session Memory.

Kiến thức nền: Java, Spring Boot, Maven, các loại message trong Spring AI và thao tác cơ bản với Redis.

## 2. Redis nằm ở đâu trong luồng hội thoại?

~~~mermaid
flowchart TD
    U["Người dùng gửi message + conversationId"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A <-->|"get / add / clear"| M["ChatMemory<br/>MessageWindowChatMemory"]
    M <-->|"read / save / delete"| R["RedisChatMemoryRepository"]
    R <-->|"RedisJSON + Redis Query Engine"| S[("Redis Stack")]
    A --> L["ChatModel"]
    L --> A
    A --> C
    C --> U
    Q["Tác vụ truy vấn nâng cao có quyền"] -->|"AdvancedRedisChatMemoryRepository"| R
~~~

| Thành phần | Nhiệm vụ | Điều cần tránh hiểu nhầm |
|---|---|---|
| **ChatModel** | Gọi mô hình AI và nhận phản hồi | Không tự tạo bộ nhớ hội thoại |
| **ChatClient** | Xây dựng prompt và áp dụng Advisor | Không tự quyết định kho Redis |
| **MessageChatMemoryAdvisor** | Lấy và ghi lịch sử cho mỗi lần gọi ChatClient | Hành vi lưu tool call tùy vị trí Advisor và phiên bản |
| **ChatMemory** | Interface quản lý message theo conversation ID | Không phải một Redis client |
| **MessageWindowChatMemory** | Giữ một cửa sổ thông điệp gần nhất | Không phải giới hạn token hay kho transcript đầy đủ |
| **RedisChatMemoryRepository** | Đọc, ghi, xóa các message vào Redis Stack | Không tự xác thực chủ sở hữu conversation ID |
| **AdvancedRedisChatMemoryRepository** | Cung cấp các truy vấn mở rộng theo nội dung, loại, thời gian và metadata | Không thay thế cơ chế kiểm soát quyền |
| **Vector Store** | Tìm dữ liệu theo độ tương đồng embedding | Không đồng nghĩa với lưu lịch sử message theo thứ tự |

RedisChatMemoryRepository lưu thông điệp dưới dạng **JSON document** và dùng **search index** để phục vụ các thao tác tìm kiếm. Nó phù hợp khi cần độ trễ thấp và truy cập chung tới bộ nhớ. Redis có thể đóng vai trò cache hoặc kho lưu bền vững tùy cấu hình vận hành, nhưng **lưu trong Redis không tự bảo đảm tồn tại sau mọi lần khởi động lại hoặc sự cố**.

## 3. Điều kiện hỗ trợ theo phiên bản Spring AI

Tên class được nhắc đến trong tài liệu chưa đủ để kết luận class đó có mặt ở version dự án. Việc quyết định dùng RedisChatMemoryRepository phải bắt đầu bằng **xác định chính xác Spring AI BOM và các dependency đang sử dụng**.

| Dòng phiên bản | Trạng thái cần biết | Hướng xử lý |
|---|---|---|
| **Spring AI 1.0.x** | Tài liệu Chat Memory 1.0 không liệt kê RedisChatMemoryRepository như một repository tích hợp | Không sao chép ví dụ Redis từ tài liệu 2.0 và mặc định class/starter sẽ tồn tại; kiểm tra artifact thực tế |
| **Spring AI 2.0.0** | Tài liệu 2.0 trình bày RedisChatMemoryRepository và starter Redis; prefix cấu hình theo tài liệu 2.0.0 là `spring.ai.chat.memory.redis.*` | Dùng đúng cấu hình ứng với bản 2.0.0 |
| **Spring AI 2.0.1+ thuộc dòng 2.0** | Upgrade notes 2.0.1 đổi tên module auto-configuration và prefix sang `spring.ai.chat.memory.repository.redis.*` | Dùng prefix mới; không nhầm với tên module cũ |
| **Spring AI 2.1.0+** | ChatMemory, MessageChatMemoryAdvisor và các repository bộ nhớ cũ, bao gồm Redis, được đánh dấu **deprecated** | Với dự án mới, xem **Session Memory** và lộ trình thay thế; với dự án đang dùng, có kế hoạch migration |
| **Spring AI 3.0.0 dự kiến** | Tài liệu thông báo kế hoạch **loại bỏ** API ChatMemory/repository cũ ở 3.0.0 | Không thiết kế một hệ thống mới phụ thuộc lâu dài vào API đã có kế hoạch bị loại bỏ |

**Cẩn trọng với mốc phiên bản:** bảng phản ánh tài liệu chính thức được đối chiếu tại thời điểm soạn bài. Đây **không phải cam kết** về mọi bản snapshot, milestone hoặc bản phát hành tương lai. Nếu ứng dụng đang dùng 1.x, một plugin cộng đồng có thể cung cấp cơ chế Redis riêng; điều đó không làm cho nó trở thành starter Redis chính thức được mô tả cho Spring AI 2.0.

### 3.1. Thay đổi cụ thể trong 2.0.1

Upgrade notes nêu việc đổi tên **auto-configuration module**:

~~~text
Trước 2.0.1:
  spring-ai-autoconfigure-model-chat-memory-redis
  spring.ai.chat.memory.redis.*

Từ 2.0.1:
  spring-ai-autoconfigure-model-chat-memory-repository-redis
  spring.ai.chat.memory.repository.redis.*
~~~

Tên **starter** dùng trong tài liệu Redis là:

~~~text
org.springframework.ai:spring-ai-starter-model-chat-memory-repository-redis
~~~

**Không nhầm tên starter với tên auto-configuration module.** Starter là dependency thường được ứng dụng Spring Boot chọn; module auto-configuration là một phần của cấu trúc nội bộ/phụ thuộc của tính năng. Đối với 2.0.1, tài liệu nêu cơ chế tương thích tạm thời cho tên/prefix cũ, nhưng cũng thông báo sẽ loại bỏ những lớp tương thích trong phiên bản tương lai.

### 3.2. Deprecated có nghĩa là gì?

`deprecated` nghĩa là API cũ vẫn có thể hiện diện để hỗ trợ chuyển tiếp nhưng **không nên xem nó là đích kiến trúc lâu dài**. Spring AI 2.1 giới thiệu hướng **Session Memory**, trong đó session lưu log các sự kiện và tạo một view để đưa vào prompt. Tại thời điểm tài liệu 2.1 mô tả sự chuyển đổi, **Redis session store chưa có sẵn như một thành phần thay thế ngang hàng hoàn chỉnh** và đang được lên kế hoạch.

Vì vậy có hai quyết định khác nhau:

- **Bảo trì ứng dụng hiện có:** có thể tiếp tục dùng RedisChatMemoryRepository ở phiên bản còn hỗ trợ, đồng thời quản lý deprecation và kiểm thử trước nâng cấp.
- **Thiết kế mới hoặc nâng cấp lớn:** ưu tiên xem cơ chế Session Memory được hỗ trợ ở phiên bản đích; chỉ chọn Redis repository cũ khi chấp nhận chi phí chuyển đổi trong tương lai và đã kiểm tra tình trạng của Redis session store.

Không tự đổi từ RedisChatMemoryRepository sang một class tên gần giống ở Session Memory khi chưa xác minh nó thực sự tồn tại trong dependency cụ thể.

## 4. Điều kiện máy chủ: Redis Stack, RedisJSON và Query Engine

RedisChatMemoryRepository **không chỉ yêu cầu một Redis server cung cấp các lệnh chuỗi và hash cơ bản**. Theo tài liệu, triển khai này dùng JSON document và Redis search index, nên cần:

1. **Redis Stack 7.0 trở lên** hoặc dịch vụ Redis tương thích cung cấp đủ tính năng tương đương.
2. **RedisJSON** để lưu/truy vấn cấu trúc JSON.
3. **Redis Query Engine / RediSearch** để tạo chỉ mục và tìm kiếm.
4. Khả năng mạng và tài khoản cho phép kết nối, đọc/ghi dữ liệu và tạo index nếu bật tự khởi tạo.
5. Client **Jedis** thích hợp; starter chính thức mang theo dependency tương ứng.

Vì vậy, chạy image `redis:7` mặc định **không đủ bằng chứng** rằng đầy đủ RedisJSON và search index đã được bật. Với dịch vụ Redis được quản lý trên cloud, hãy xác nhận phiên bản và các tính năng thực tế thay vì suy ra chỉ từ tên dịch vụ.

### 4.1. Môi trường thực hành bằng Docker

Một ví dụ local đơn giản:

~~~bash
docker run --name spring-ai-memory-redis \
  -p 127.0.0.1:6379:6379 \
  -d redis/redis-stack-server:latest
~~~

Image `latest` ở trên dùng để học thử; trong hệ thống có yêu cầu tái lập, nên **pin version hoặc digest** đã được kiểm chứng, và cấu hình volume/Redis persistence nếu cần dữ liệu tồn tại khi container bị thay thế.

Kiểm tra server và module (khi container có `redis-cli`):

~~~bash
docker exec spring-ai-memory-redis redis-cli PING
docker exec spring-ai-memory-redis redis-cli MODULE LIST
~~~

Bạn cần thấy kết quả `PONG` và xác nhận server có các tính năng **JSON** và **Search**. Tên hiển thị module có thể khác nhau giữa các bản phân phối. Nếu module thiếu, hãy thay image/dịch vụ hoặc bật tính năng tương ứng.

**Bảo mật:** lệnh Docker local chỉ mở cổng tại loopback của máy và chưa cấu hình password. Không dùng nguyên ví dụ này để mở Redis ra Internet hoặc chứa dữ liệu thật; hệ thống cần mạng kín, ACL, secret và TLS phù hợp.

## 5. Thêm starter với Spring AI BOM

Với một dự án Spring Boot và Spring AI 2.0.x tương thích, thêm BOM và starter Redis. Ví dụ Maven:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-chat-memory-repository-redis</artifactId>
    </dependency>

    <!-- Chỉ cần nếu ứng dụng gọi model OpenAI -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
~~~

`spring-ai.version` là property của dự án, cần chọn phiên bản thật đã phát hành và tương thích với Spring Boot đang dùng. Nếu bạn chỉ thử nghiệm **ChatMemoryRepository** và Redis thì **không cần gọi mô hình hoặc có khóa API**, dù ứng dụng đầy đủ vẫn cần model starter phù hợp.

Không gắn một version ngẫu nhiên lên starter Redis trong khi BOM quản lý các thành phần khác bằng version khác. Nếu Maven báo **Could not find artifact**, hãy kiểm tra chính xác version, nơi phát hành dependency (release/milestone) và tài liệu của bản đó. Đây thường là vấn đề **version/artifact**, không phải lỗi kết nối tới Redis.

### 5.1. Xác minh dependency trước khi viết code

Với một dự án Maven đã có cấu hình chạy được, có thể kiểm tra dependency:

~~~bash
./mvnw dependency:tree -Dincludes=org.springframework.ai
~~~

Trong kết quả, xác nhận starter Redis và các thư viện liên quan đã được giải quyết ở cùng hệ phiên bản. Nếu đang theo tài liệu 2.0.1+, hãy lưu ý tên module auto-configuration mới có phần **repository**. Khi nâng cấp, đối chiếu **Upgrade Notes** cho chính phiên bản đó; không đọc tên class từ trang docs phiên bản mới nhất rồi mặc định dự án cũ đã có.

## 6. Cấu hình Redis repository theo phiên bản

### 6.1. Spring AI 2.0.1+ thuộc dòng 2.0

Ví dụ **application.yml** với prefix mới:

~~~yaml
spring:
  ai:
    chat:
      memory:
        repository:
          redis:
            host: ${CHAT_REDIS_HOST:localhost}
            port: ${CHAT_REDIS_PORT:6379}
            username: ${CHAT_REDIS_USERNAME:}
            password: ${CHAT_REDIS_PASSWORD:}
            index-name: spring-ai-memory-idx
            key-prefix: spring-ai-memory:
            time-to-live: 24h
            initialize-schema: true
            max-conversation-ids: 1000
            max-messages-per-conversation: 1000
~~~

Các giá trị ví dụ được đặt cho môi trường thực hành. **CHAT_REDIS_PASSWORD** không nên lưu bằng văn bản rõ trong Git. Ở production, dùng secret manager; kiểm tra cấu hình ACL và cơ chế TLS của dịch vụ Redis. Nếu môi trường local không bật xác thực, có thể bỏ username/password khỏi file thay vì cấu hình mật khẩu rỗng.

| Property dưới `spring.ai.chat.memory.repository.redis` | Công dụng | Giá trị mặc định theo tài liệu |
|---|---|---|
| `host` | Tên host Redis | `localhost` |
| `port` | Cổng Redis | `6379` |
| `username` | Tài khoản Redis ACL | Không đặt |
| `password` | Mật khẩu Redis | Không đặt |
| `index-name` | Tên search index chứa dữ liệu memory | `chat-memory-idx` |
| `key-prefix` | Prefix cho các key của kho message | `chat-memory:` |
| `time-to-live` | TTL cho các mục bộ nhớ, chẳng hạn `24h` hoặc `30d` | Không tự hết hạn |
| `initialize-schema` | Tạo index khi ứng dụng khởi động nếu chưa có | `true` |
| `max-conversation-ids` | Giới hạn số mã trả về khi liệt kê | `1000` |
| `max-messages-per-conversation` | Giới hạn số message trả về khi truy xuất một conversation | `1000` |

**Chú ý:** `max-messages-per-conversation` là cấu hình giới hạn kết quả truy vấn ở Redis repository; `MessageWindowChatMemory.maxMessages(...)` là chính sách cửa sổ do ChatMemory áp dụng. Cùng liên quan tới số message, nhưng **không phải cùng một property và không nhất thiết có cùng ý nghĩa**.

### 6.2. Với Spring AI 2.0.0: prefix cũ

Tài liệu 2.0.0 mô tả các property dưới:

~~~yaml
spring:
  ai:
    chat:
      memory:
        redis:
          host: localhost
          port: 6379
          index-name: spring-ai-memory-idx
          key-prefix: spring-ai-memory:
          time-to-live: 24h
          initialize-schema: true
~~~

Đây là ví dụ **riêng cho nhánh cấu hình cũ**. Với 2.0.1+, sử dụng prefix mới trong mục 6.1. Không giữ cả hai nhóm cấu hình song song mà không hiểu rõ cơ chế ưu tiên; bạn có thể vô tình kết nối sai server hoặc dùng nhầm TTL.

### 6.3. Index name và key prefix

`index-name` định danh search index được Redis repository tạo hoặc sử dụng; `key-prefix` giúp giới hạn nhóm key của ứng dụng. Khi nhiều môi trường cùng một Redis instance, nên tách index/prefix cho **dev**, **staging** và **production**, đồng thời tách quyền nếu nghiệp vụ yêu cầu.

Việc đặt prefix **không tạo ra cơ chế phân quyền người dùng**. Không cho rằng mỗi người dùng được cô lập chỉ vì conversation ID có prefix khác; điều kiện bảo vệ thật sự là kiểm tra quyền ở API/tầng dịch vụ và, khi cần, phân lập kho/ACL ở Redis.

### 6.4. Initialize-schema trong Redis có nghĩa gì?

`initialize-schema=true` trong ngữ cảnh này không phải tạo bảng SQL. Nó cho phép auto-configuration **tạo Redis search index** nếu index chưa tồn tại. Với production, nếu quá trình quản lý index được kiểm soát riêng, cân nhắc `false` và bảo đảm index đã được tạo đúng schema.

Lỗi khi tạo index có thể xuất phát từ **thiếu Redis Query Engine**, thiếu quyền hoặc index cũ không tương thích; không nên sửa bằng cách tắt khởi tạo rồi bỏ qua việc kiểm chứng khả năng truy vấn.

## 7. Tạo ChatMemory dùng repository Redis

Khi starter và các property hợp lệ, Spring Boot cung cấp bean **ChatMemoryRepository** phù hợp. Ứng dụng có thể xây dựng ChatMemory qua interface, giúp code sử dụng bộ nhớ độc lập với backend.

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }
}
~~~

Đoạn ví dụ không tự tạo `InMemoryChatMemoryRepository`. Nếu mã cũ đã khai báo một bean repository RAM và starter Redis cũng tạo bean, cần xử lý trường hợp nhiều bean hoặc loại bỏ bean không cần thiết. Xác nhận repository đang được tiêm là **RedisChatMemoryRepository** nếu mục tiêu là lưu vào Redis.

Trong một số cấu hình Spring AI, ChatMemory có thể được auto-configure khi có repository phù hợp. Ví dụ trên minh họa cách **chủ động đặt kích thước cửa sổ**. Không khai báo trùng ChatMemory bean không cần thiết trong cấu hình của dự án.

### 7.1. Nối ChatClient qua Advisor

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientConfiguration {

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
~~~

Với một request đã được xác thực, truyền `conversationId` vào Advisor:

~~~java
String answer = chatClient.prompt()
        .user("Giải thích RedisChatMemoryRepository.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
~~~

Mọi lời gọi dùng memory advisor phải gắn conversation ID hợp lệ. Ví dụ đang sử dụng API ChatMemory cũ; ở phiên bản đã chuyển sang Session Memory, tên API và cách cấu hình Advisor cần thay theo hướng dẫn migration.

**Một nguyên tắc khi tích hợp:** nếu Advisor đã ghi lịch sử của lượt hiện tại, không đồng thời gọi `memory.add(...)` để lưu lặp lại cùng thông điệp mà không có cơ chế chống trùng. Ngoài ra, không mặc định rằng tool request/tool response ở giữa một lượt luôn được ghi: hành vi phụ thuộc phiên bản Spring AI và vị trí Advisor so với chu trình gọi công cụ.

## 8. Kiểm chứng RedisChatMemoryRepository độc lập với ChatModel

Để xác định Redis đã lưu được message, bạn **không cần gửi yêu cầu tới một mô hình thật**. Dùng đúng bean ChatMemory và repository, sau đó thực hiện các phép ghi/đọc. Với Spring Boot, có thể định nghĩa một service nội bộ:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.stereotype.Service;

@Service
public class RedisMemoryProbe {

    private final ChatMemory memory;
    private final ChatMemoryRepository repository;

    public RedisMemoryProbe(
            ChatMemory memory,
            ChatMemoryRepository repository) {
        this.memory = memory;
        this.repository = repository;
    }

    public void writeSample() {
        memory.add("redis-lab-01", List.of(
                new UserMessage("Tôi đang học Spring AI."),
                new AssistantMessage(
                        "Bạn có thể dùng ChatMemory để lưu ngữ cảnh.")
        ));
    }

    public List<String> conversationIds() {
        return repository.findConversationIds();
    }

    public int messageCount() {
        return memory.get("redis-lab-01").size();
    }

    public void removeSample() {
        memory.clear("redis-lab-01");
    }
}
~~~

Để kiểm chứng, hãy **gọi writeSample() đúng một lần trong môi trường test**, rồi gọi `messageCount()` và `conversationIds()`. Với một Redis repository đang hoạt động và chưa hết TTL, lịch sử của `redis-lab-01` sẽ có hai message; danh sách ID phải chứa `redis-lab-01`, với điều kiện số lượng kết quả chưa bị giới hạn khiến ID đó nằm ngoài tập trả về.

Không đưa `writeSample()` vào một startup hook chạy lặp lại trong phép thử tồn tại qua restart. Nếu tự ghi mẫu sau mỗi lần khởi động, bạn không thể biết dữ liệu đang đọc là dữ liệu cũ hay vừa tạo.

### 8.1. Kịch bản kiểm tra qua hai tiến trình

1. Khởi động Redis Stack cùng index, prefix và thông tin truy cập đã chọn.
2. Khởi động instance **A** của ứng dụng, gọi `writeSample()`, rồi xác nhận `messageCount() == 2`.
3. Dừng **A**; giữ nguyên Redis server và dữ liệu.
4. Khởi động instance **B** với cùng Redis host, index, prefix và cấu hình; **chỉ gọi `messageCount()`**, không ghi mẫu.
5. Xác nhận lịch sử còn hai message trong khoảng thời gian chưa hết TTL.
6. Gọi `removeSample()` rồi kiểm tra ID/message của cuộc hội thoại đã được xóa khỏi kho đang dùng.

Kịch bản trên chứng minh **dữ liệu dùng chung giữa các tiến trình ứng dụng** khi Redis vẫn đang chạy. Muốn kiểm chứng **bền vững qua restart chính Redis**, phải kiểm tra thêm cơ chế snapshot/AOF, volume hoặc cấu hình durability thực tế của Redis.

### 8.2. Phép thử TTL

Tại môi trường test, cấu hình TTL ngắn (ví dụ `30s` nếu backend hỗ trợ giá trị Duration đó), lưu một cuộc hội thoại mới, xác nhận đọc được ngay rồi thử đọc lại sau khi quá thời hạn. Tùy thời điểm lưu và quy tắc hết hạn theo key, một phần message có thể hết hạn trước phần khác. Không nên dùng phép thử này để đảm bảo một cuộc hội thoại được xóa nguyên tử như một đơn vị.

**TTL không thay thế chính sách xóa dữ liệu có kiểm soát.** Nếu có yêu cầu xóa toàn bộ dữ liệu của người dùng, cần xem xét cả bản sao lưu, log, transcript và dữ liệu Vector Store ngoài Redis.

## 9. Truy vấn nâng cao bằng AdvancedRedisChatMemoryRepository

Ngoài các thao tác cơ bản của ChatMemoryRepository, Spring AI 2.0 mô tả **AdvancedRedisChatMemoryRepository**. Interface này phục vụ tìm kiếm theo loại message, nội dung, thời gian và metadata dựa trên search index của Redis.

Ví dụ API ở mức ý tưởng (phải có đúng kiểu import từ phiên bản đang dùng):

~~~java
AdvancedRedisChatMemoryRepository advancedRepo =
        (AdvancedRedisChatMemoryRepository) repository;

// Tìm thông điệp có nội dung liên quan đến Spring AI.
List<MessageWithConversation> results =
        advancedRepo.findByContent("Spring AI", 50);

// Tìm thông điệp của người dùng trong phạm vi mà repository quản lý.
List<MessageWithConversation> userMessages =
        advancedRepo.findByType(MessageType.USER, 100);
~~~

**Không ép kiểu một ChatMemoryRepository bất kỳ sang AdvancedRedisChatMemoryRepository**: nếu bean thực tế là JDBC hoặc RAM, phép ép kiểu sẽ thất bại. Chỉ dùng tính năng nâng cao khi đã xác nhận implementation thực tế hỗ trợ interface này. Kết quả của các phương thức trên có thể đi qua **nhiều conversation**, nên việc cung cấp ra API cần lọc theo quyền sở hữu/tenant trước khi trả dữ liệu.

### 9.1. Index metadata

Một cấu hình theo prefix 2.0.1+:

~~~yaml
spring:
  ai:
    chat:
      memory:
        repository:
          redis:
            metadata-fields:
              - name: category
                type: tag
              - name: priority
                type: tag
              - name: score
                type: numeric
~~~

Các kiểu index metadata được tài liệu mô tả gồm **tag**, **text** và **numeric**. Đây là cấu hình index của Redis repository; không phải tự động tạo ra cơ chế xác thực hoặc một hệ thống Vector Store.

**Tìm kiếm theo nội dung với Redis Query Engine khác truy xuất embedding bằng Vector Store.** Một truy vấn full-text chủ yếu dựa trên từ và index; tìm kiếm ngữ nghĩa thường đòi hỏi embedding và cơ chế similarity search. Không coi `findByContent` là tương đương một vector similarity search.

## 10. TTL, message window và giới hạn truy vấn là ba khái niệm khác nhau

| Cơ chế | Nơi áp dụng | Ví dụ | Tác động |
|---|---|---|---|
| **TTL** | Redis repository / các entry lưu trữ | `time-to-live: 24h` | Entry có thể bị Redis loại khi hết hạn |
| **Message window** | `MessageWindowChatMemory` | `maxMessages(12)` | Giữ lịch sử hội thoại gần theo số message |
| **Giới hạn đọc** | Redis repository | `max-messages-per-conversation: 1000` | Giới hạn số message có thể trả về qua truy vấn |
| **Giới hạn liệt kê ID** | Redis repository | `max-conversation-ids: 1000` | Giới hạn số mã có thể trả về khi liệt kê |
| **Giới hạn token** | Chính sách prompt/model ngoài repo | Đo token input trước khi gửi | Kiểm soát khả năng phù hợp context window và chi phí suy luận |

Giả sử `maxMessages=12` và `time-to-live=24h`, bạn có thể mất message vì **cửa sổ loại thông điệp cũ** hoặc vì **Redis hết TTL**. Hai cơ chế độc lập; một thông điệp vẫn thuộc 12 message gần nhất nhưng đã hết TTL thì không thể kỳ vọng được phục hồi từ Redis. Ngược lại, TTL dài không có nghĩa lịch sử vượt `maxMessages` vẫn còn trong bộ nhớ hoạt động.

Nếu ứng dụng cần **transcript đầy đủ, lâu dài và có thể xuất cho người dùng**, hãy tạo kho lịch sử nghiệp vụ/audit riêng. RedisChatMemoryRepository vốn hướng đến **ngữ cảnh cho mô hình**, không phải cam kết lưu mọi thông điệp vĩnh viễn.

## 11. Quyền riêng tư, tính nhất quán và vận hành

### 11.1. Phân quyền theo conversation ID

`conversationId` chỉ là khóa truy xuất. Khi nhận ID từ một HTTP request, ứng dụng phải xác thực và kiểm tra cuộc hội thoại thuộc user/tenant hiện tại **trước khi** gọi `memory.get(id)`, `memory.add(id,...)` hoặc `memory.clear(id)`.

Không cung cấp trực tiếp `findConversationIds()` hoặc các phép `findByContent` toàn cục cho người dùng thông thường. Chúng có thể trả dữ liệu thuộc nhiều người. Nếu cần màn hình “Hội thoại của tôi”, hãy dùng danh mục conversation có `owner_user_id`, `tenant_id`, `updated_at`, sắp xếp và phân trang tại tầng ứng dụng.

### 11.2. Bảo vệ Redis và dữ liệu hội thoại

Các biện pháp vận hành cần xem xét gồm:

- Đặt Redis trong mạng riêng, cấu hình ACL với quyền tối thiểu và TLS khi phù hợp.
- Đọc password từ secret manager; không lưu trong Git, không in vào log và không trả qua exception response.
- Dùng prefix/index rõ ràng theo môi trường; giới hạn quyền tạo/xóa index.
- Có chính sách TTL, retention, backup, khôi phục và xóa dữ liệu theo yêu cầu.
- Kiểm soát nội dung nhạy cảm trong message và truy vấn nâng cao, nhất là log và kết quả tìm kiếm.
- Giám sát memory usage, eviction, kết nối, index, độ trễ và số message để dự báo chi phí hạ tầng.

### 11.3. Redis dùng chung không tự giải quyết race condition

Hai request đồng thời cùng conversation ID có thể cùng đọc lịch sử cũ rồi cùng ghi cập nhật. Nếu luồng thêm message là chuỗi **đọc → ghép → ghi**, có thể xuất hiện mất cập nhật hoặc đảo thứ tự tùy implementation. Ứng dụng có yêu cầu mạnh về tính nhất quán cần kiểm thử thực tế với cùng repository/version và cân nhắc điều phối tuần tự theo conversation ID, idempotency cho retry hoặc chiến lược đồng bộ thích hợp.

Nếu dùng tool call, streaming hoặc tương tác nhiều bước, cần kiểm tra xem repository lưu loại message nào và Advisor thực sự quan sát những message nào. Trong các phiên bản mới hơn, **vị trí Memory Advisor so với ToolCallingAdvisor** có thể quyết định chỉ lưu cặp USER–ASSISTANT cuối hay lưu thêm các message trung gian.

## 12. Lỗi thường gặp và cách phân biệt nguyên nhân

| Dấu hiệu | Nguyên nhân khả dĩ | Cách kiểm tra |
|---|---|---|
| Maven không tìm thấy starter Redis | Spring AI version không có artifact hoặc repository phụ thuộc không phù hợp | Kiểm tra BOM/version và docs đúng bản |
| Không tìm được `RedisChatMemoryRepository` khi compile | API chưa có trong dependency thực tế, package/version không tương thích | Xem dependency tree thay vì sao chép import từ docs phiên bản khác |
| Đã khai báo property nhưng không có tác dụng | Dùng prefix 2.0.0 trong 2.0.1+ hoặc ngược lại | Xác nhận bản chính xác và prefix được hỗ trợ |
| `unknown command JSON.SET` hoặc không tạo được index | Redis không có RedisJSON hoặc Redis Query Engine | Kiểm tra Redis Stack 7+, MODULE LIST, quyền tạo index |
| Kết nối bị từ chối | Sai host/port, server chưa chạy, mạng/container sai địa chỉ | Kiểm tra Redis từ nơi ứng dụng chạy |
| Authentication/ACL error | Sai username/password hoặc thiếu quyền | Kiểm tra secret và ACL, không in mật khẩu |
| Bộ nhớ vẫn biến mất giữa các request | Đang dùng InMemoryChatMemoryRepository hoặc nhiều bean khác nhau | Kiểm tra bean được tiêm và starter |
| Dữ liệu biến mất sau một thời gian | TTL hết hạn, window eviction, key bị xóa hoặc chính sách Redis eviction | Kiểm tra TTL, maxMessages, server metrics |
| Dữ liệu mất khi Redis restart | Chưa bật persistence, dùng container không có volume hoặc dữ liệu chưa kịp ghi bền | Kiểm tra RDB/AOF/volume và chính sách durability |
| `findConversationIds` thiếu ID | Giới hạn `max-conversation-ids`, TTL hoặc index không phù hợp | Kiểm tra giới hạn kết quả và index |
| Hội thoại lẫn giữa người dùng | Tái sử dụng ID hoặc thiếu kiểm tra owner/tenant | Ràng buộc ID với danh tính trên server |
| Có cảnh báo deprecated ở 2.1 | API đang đi vào giai đoạn chuyển đổi sang Session Memory | Lập kế hoạch migration theo Upgrade Notes |

**Thứ tự chẩn đoán đề xuất:** phiên bản Spring AI → starter/classpath → prefix cấu hình → Redis Stack/module → xác thực và mạng → bean thực tế → index/key prefix → TTL và cửa sổ → phân quyền conversation ID.

## 13. Bài thực hành

### Bài 1 — Xác định phiên bản

Cho ba dự án: **Spring AI 1.0.x**, **2.0.0** và **2.0.1**. Hãy quyết định dự án nào có thể dựa vào tài liệu tích hợp Redis chính thức; liệt kê tên starter và prefix cấu hình phải kiểm tra.

**Tiêu chí đạt:** không áp dụng cứng ví dụ 2.0 cho dự án 1.0; phân biệt prefix **spring.ai.chat.memory.redis** với **spring.ai.chat.memory.repository.redis**.

### Bài 2 — Khởi động Redis Stack

Chạy Redis Stack local trong môi trường học, dùng `redis-cli PING` và `MODULE LIST` để xác nhận các module JSON và Search. Thử giải thích vì sao chỉ chạy một Redis server thiếu các module này là chưa đủ.

**Tiêu chí đạt:** nêu được yêu cầu Redis Stack 7.0+, RedisJSON và Redis Query Engine.

### Bài 3 — Thử nghiệm repository

Thêm starter Redis phù hợp, cấu hình index/prefix/TTL, tạo MessageWindowChatMemory từ ChatMemoryRepository. Ghi hai cặp USER–ASSISTANT vào `lab-redis-a`, một cặp vào `lab-redis-b`; đọc lại và liệt kê ID.

**Tiêu chí đạt:** các ID độc lập, message được lưu ở đúng repository; `maxMessages` chỉ giới hạn cửa sổ của từng hội thoại.

### Bài 4 — Phân biệt TTL và window

Chọn `maxMessages=4`, `time-to-live=24h`. Thêm lần lượt sáu message USER/ASSISTANT vào cùng ID và dự đoán các message nào ra khỏi cửa sổ. Sau đó thử cấu hình TTL ngắn trong database test để quan sát mục lưu trữ hết hạn.

**Tiêu chí đạt:** giải thích được hai cơ chế độc lập và không nhầm với giới hạn token.

### Bài 5 — Xử lý tính nhất quán

Mô phỏng hai request vào cùng conversation ID cùng lúc. Xác định điểm có nguy cơ đọc cùng lịch sử cũ, ghi trùng hoặc mất cập nhật. Đề xuất một cách điều phối, đo độ trễ và mô tả phương án retry.

**Tiêu chí đạt:** nêu được ít nhất một bất biến về thứ tự message và một biện pháp chống ghi trùng.

### Bài 6 — Lập kế hoạch nâng cấp

Một hệ thống hiện dùng RedisChatMemoryRepository trên Spring AI 2.0.x cần chuyển sang dòng 2.1 và dự kiến 3.0. Hãy lập danh sách API deprecated, xác định trạng thái Redis Session Store trong tài liệu phiên bản đích, và xây kế hoạch bảo toàn dữ liệu khi đổi kiến trúc.

**Tiêu chí đạt:** phân biệt API đang được bảo trì với API dự kiến bị loại, không mặc định có sẵn Redis Session Store khi chưa xác minh.

## 14. Câu hỏi tự kiểm tra

1. RedisChatMemoryRepository thực hiện trách nhiệm gì khác ChatMemory?
2. Vì sao `redis:7` không chắc đáp ứng yêu cầu của repository này?
3. Spring AI 2.0.1 thay đổi tên module auto-configuration và prefix như thế nào?
4. Tên starter Redis khác tên module auto-configuration ở điểm nào?
5. Deprecated từ 2.1 có ý nghĩa gì với dự án mới?
6. Redis Session Store có thể được mặc định coi là đã có trong mọi bản 2.1 không?
7. `time-to-live`, `maxMessages` và `max-messages-per-conversation` điều khiển những việc gì khác nhau?
8. `initialize-schema` ở Redis tạo ra loại cấu trúc dữ liệu nào?
9. Vì sao `findByContent` không đồng nghĩa với semantic search qua Vector Store?
10. Dùng chung Redis giữa nhiều instance đã đủ để bảo đảm thứ tự và không mất cập nhật chưa?
11. Khi một người dùng đoán được conversation ID của người khác, ứng dụng phải chặn ở đâu?
12. Muốn giữ toàn bộ transcript, vì sao không nên chỉ dựa vào RedisChatMemoryRepository với TTL?

## 15. Ghi nhớ

**RedisChatMemoryRepository** là backend lưu message hội thoại vào **Redis Stack**, dùng cùng **ChatMemory** và **Advisor** khi ứng dụng gọi ChatClient. Để thiết lập đúng, cần đồng thời thỏa mãn **Spring AI version có hỗ trợ class/starter**, **Redis Stack 7.0+ với RedisJSON và Redis Query Engine**, **prefix cấu hình đúng bản**, bean repository chính xác, index/key prefix và chính sách TTL phù hợp.

Khi học và bảo trì dự án, hãy nhớ mốc **2.0.1 đổi prefix** và mốc **2.1.0 đánh dấu deprecated** đối với API ChatMemory/Redis repository. Chọn chiến lược dựa trên phiên bản đích và kế hoạch chuyển sang Session Memory. Redis có thể giảm độ trễ và chia sẻ bộ nhớ giữa nhiều instance, nhưng không tự giải quyết phân quyền theo user/tenant, bảo toàn toàn bộ transcript, độ bền qua mọi sự cố, chi phí token hay race condition của một lượt hội thoại.

### Tài liệu tham khảo

- [Spring AI 2.0 Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html): RedisChatMemoryRepository, starter, Redis Stack và prefix cấu hình ở 2.0.0.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): các tùy chọn Redis repository, TTL, index, API truy vấn và cảnh báo deprecation ở tài liệu hiện hành.
- [Spring AI Reference — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi module/prefix trong 2.0.1 và chuyển đổi từ ChatMemory sang Session Memory.
- [Spring AI Reference — Chat Client / Memory](https://docs.spring.io/spring-ai/reference/api/chatclient.html): cách đưa bộ nhớ vào ChatClient và lưu ý khi dùng Advisor.
