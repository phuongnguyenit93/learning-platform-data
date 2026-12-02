# Lưu dấu thời gian và siêu dữ liệu theo khả năng của phiên bản

> **Chương:** Lưu trữ JDBC  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — quản lý ngữ cảnh hội thoại Spring AI bằng `ChatMemory`, `ChatMemoryRepository` và Advisor gắn với `ChatClient`; kết hợp bộ nhớ ngữ nghĩa bằng Vector Store, kiểm soát quyền riêng tư, chi phí và tính nhất quán.

## Mục tiêu bài học

Sau bài này, bạn có thể:

1. Phân biệt **thời điểm gửi**, **thời điểm nhận**, **thời điểm tạo bản ghi**, **thứ tự thông điệp** và **thời điểm hết hiệu lực**.
2. Giải thích sự khác nhau của cột `timestamp` và cơ chế sắp thứ tự trong JDBC chat memory giữa Spring AI 1.x và 2.0.
3. Đọc thời gian tạo thông điệp bằng `JdbcChatMemoryRepository.CONVERSATION_TS` khi phiên bản hỗ trợ và xử lý trường hợp metadata không có giá trị.
4. Thiết kế cách lưu metadata nghiệp vụ như `tenantId`, `requestId`, `source`, `expiresAt` mà không giả định framework tự serialize mọi trường tùy ý.
5. Lập kế hoạch migration schema, kiểm tra thứ tự, xử lý retry và các yêu cầu đồng thời.
6. Biết trường hợp nào nên chọn **Session Memory** thay cho JDBC `ChatMemoryRepository` cũ ở Spring AI 2.1 trở lên.

**Thông điệp chính:** Tên cột, dấu thời gian được trả về, API metadata và khả năng lưu trữ **phụ thuộc vào phiên bản Spring AI và repository thực sự được dùng**. Cần kiểm tra phiên bản và kiểm thử ghi–đọc trước khi xem một trường dữ liệu là hợp đồng lâu dài.

---

## 1. Vấn đề: một hội thoại có nhiều mốc thời gian

Một trợ lý học Java có chuỗi sự kiện:

~~~text
10:00:01  Client gửi câu hỏi.
10:00:03  Server nhận và xác thực phiên.
10:00:05  ChatModel bắt đầu tạo phản hồi.
10:00:08  ChatModel trả phản hồi.
10:00:09  Ứng dụng lưu cặp thông điệp qua JDBC.
10:01:30  Người dùng gửi câu hỏi tiếp theo.
~~~

Nếu người dùng muốn hiển thị giờ gửi tin, quản trị viên muốn đo độ trễ, còn hệ thống cần khôi phục thứ tự hội thoại, một trường `timestamp` duy nhất thường không đủ.

| Trường | Ý nghĩa | Cách có được |
| --- | --- | --- |
| `clientSentAt` | Đồng hồ ở thiết bị người dùng khi gửi; có thể lệch giờ hoặc bị chỉnh sửa. | Client khai báo, server kiểm chứng mức độ tin cậy nếu cần. |
| `serverReceivedAt` | Server nhận request lúc nào. | Ứng dụng ghi nhận ở điểm nhận yêu cầu. |
| `modelCompletedAt` | Lúc model hoàn tất trả lời. | Ứng dụng đo tại điểm nhận kết quả. |
| `persistedAt` / `createdAt` | Khi thông điệp được tạo hoặc được ghi nhận ở kho lưu. | Backend lưu dữ liệu, tùy hợp đồng phiên bản. |
| `sequenceId` | Vị trí logic của message trong một conversation. | Cơ chế định thứ tự của repository. |
| `validFrom` / `validUntil` | Khoảng thời gian một **dữ kiện nghiệp vụ** có hiệu lực. | Nguồn dữ liệu có thẩm quyền. |
| `expiresAt` | Hạn lưu theo chính sách. | Chính sách ứng dụng, job xóa hoặc cơ chế session. |

**Thứ tự không phải thời gian.** Message có `sequenceId = 12` không tự chứng minh được nó được gửi lúc 12 giờ. Một message ghi gần nhất cũng có thể chứa thông tin cũ hoặc sai. Ví dụ “Tôi đã đổi địa chỉ từ tuần trước” có thời điểm *phát biểu* khác với thời điểm địa chỉ bắt đầu hiệu lực.

## 2. Các tầng liên quan trong Spring AI

~~~mermaid
flowchart TD
    U["Yêu cầu hội thoại"] --> A["Xác thực user / tenant / conversationId"]
    A --> C["ChatClient + Advisor hoặc ChatModel thủ công"]
    C <--> M["ChatMemory"]
    M <--> R["ChatMemoryRepository"]
    R <--> J[("JDBC: SPRING_AI_CHAT_MEMORY")]
    A <--> X[("Metadata nghiệp vụ / event log riêng")]
    A <--> V[("Vector Store nếu có")]
    C --> L["Chat model"]
    L --> O["Phản hồi"]
~~~

Trong mô hình API Chat Memory:

- `ChatMemory` quản lý thông điệp theo `conversationId`; các thao tác điển hình là `get`, `add`, `clear`.
- `MessageWindowChatMemory` giới hạn cửa sổ theo `maxMessages`, nghĩa là số thông điệp chứ không phải số token.
- `ChatMemoryRepository` cung cấp hợp đồng lưu, đọc và xóa dữ liệu.
- `JdbcChatMemoryRepository` là một backend dùng cơ sở dữ liệu quan hệ.
- `MessageChatMemoryAdvisor` tích hợp memory vào `ChatClient`; khi gọi `ChatModel` trực tiếp, ứng dụng cần tự ghép lịch sử và lưu phản hồi.

Hai kho ở bên phải có trách nhiệm khác nhau: JDBC Chat Memory lưu **ngữ cảnh hội thoại theo chính sách memory**, còn bảng metadata nghiệp vụ hoặc event log riêng lưu dữ liệu bổ sung do ứng dụng quản lý. Chúng không tự đồng bộ nếu bạn chưa triển khai.

**Lưu ý:** Spring AI phân biệt *chat memory* với *chat history*. Memory có thể chỉ chứa một cửa sổ gần đây; ứng dụng muốn xem toàn bộ lịch sử cần kho và chính sách riêng.

## 3. Ma trận phiên bản: những gì thực sự được hỗ trợ

| Phiên bản / API | Thứ tự thông điệp | Ý nghĩa timestamp | Metadata |
| --- | --- | --- | --- |
| **Spring AI 1.x, JDBC Chat Memory** | Cột `timestamp` được dùng để xác định thứ tự. | Không nên mặc định đây là thời điểm tạo thực hoặc thời điểm client gửi. Nó từng phục vụ cơ chế đánh thứ tự. | Không có bảo đảm chung rằng mọi key tùy biến trên `Message` đều được JDBC serialize rồi trả lại. |
| **Spring AI 2.0, JDBC Chat Memory** | Thêm `sequence_id` để biểu diễn thứ tự trong từng conversation. | Cột `timestamp` thể hiện thời điểm tạo; được đưa vào metadata khi đọc lại theo `CONVERSATION_TS` dạng `java.time.Instant`. | Khóa `CONVERSATION_TS` được tài liệu hóa; metadata nghiệp vụ tùy ý vẫn cần kiểm thử round-trip. |
| **Spring AI 2.1, JDBC Chat Memory cũ** | Cơ chế thứ tự của nhánh sau 2.0 tiếp tục tồn tại. | `CONVERSATION_TS` có trong API cũ nhưng lớp đã deprecated. | Các loại `ChatMemory` và JDBC Chat Memory repository được đánh dấu deprecated từ 2.1.0, dự kiến bỏ trong 3.0.0. |
| **Spring AI 2.1, Session Memory/JDBC Session** | Event log được đánh thứ tự bằng sequence do DB cấp. | `SessionEvent` có timestamp; `Session` có created/expires. | `Session` và `SessionEvent` có metadata; JDBC Session lưu theo schema riêng, không phải bảng chat memory cũ. |

Bảng nêu những thay đổi chính giữa các **dòng phiên bản**. Không nên xem nó là hợp đồng cho mọi bản snapshot, phiên bản vá hoặc repository tự viết. Luôn đối chiếu API, dependency và script schema thực tế trong dự án.

### 3.1. Vì sao JDBC Chat Memory 1.x gặp vấn đề thứ tự?

Giả sử hai message được lưu gần nhau:

~~~text
User: "Tôi dùng Java 17."             timestamp = 10:00:00
User: "Tôi sửa: dùng Java 21."         timestamp = 10:00:00
~~~

Trong hệ cơ sở dữ liệu có độ phân giải thời gian thấp, hai hàng có thể trùng timestamp. `ORDER BY timestamp` **không bảo đảm thứ tự giữa các hàng bằng nhau**. Nếu lịch sử đảo thứ tự, trợ lý có thể ưu tiên Java 17 dù người dùng vừa sửa thành Java 21.

Spring AI 2.0 giải quyết vấn đề thứ tự bằng `sequence_id`. Từ đó `timestamp` có thể thể hiện thời điểm tạo thay vì gánh vai trò thứ tự. Đây là lý do phải phân biệt `sequence_id` với timestamp khi thiết kế đọc lịch sử hoặc migration.

### 3.2. Xác định phiên bản đang chạy

**Maven:** kiểm tra dependency đã resolve, BOM và artifact `org.springframework.ai`.

~~~bash
./mvnw dependency:tree -Dincludes=org.springframework.ai
~~~

**Gradle:** kiểm tra runtime classpath và dependency management.

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Hai lệnh trên dành cho người học khi làm trong project thật. Nếu dự án không có wrapper, sử dụng công cụ tương ứng. Không chọn ví dụ Java chỉ dựa trên một bài viết công bố cho nhánh phiên bản khác.

Điểm cần phân biệt: starter JDBC Chat Memory cũ là `spring-ai-starter-model-chat-memory-repository-jdbc`, còn module JDBC cho Session Memory là `spring-ai-session-jdbc`.

---

## 4. Cấu hình JDBC Chat Memory trong nhánh API cũ

Phần này dùng API `ChatMemory` và `ChatMemoryRepository` còn tồn tại ở 1.x/2.0, và vẫn có thể dùng (nhưng deprecated) ở 2.1. Đoạn đọc `CONVERSATION_TS` phía sau chỉ áp dụng khi phiên bản cung cấp hằng số đó.

### 4.1. Dependency

Ví dụ Maven; giả định phiên bản Spring AI đã được BOM quản lý:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>
~~~

Hoặc Gradle:

~~~groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
}
~~~

Ngoài starter JDBC, dự án cần driver cơ sở dữ liệu, DataSource, model provider và cấu hình Spring Boot phù hợp.

### 4.2. Cấu hình DataSource và khởi tạo schema

Ví dụ cho PostgreSQL ở môi trường có cấu hình secret riêng:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/spring_ai_demo
    username: demo_user
    password: <provide-from-environment-or-secret-store>
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
~~~

Các giá trị `spring.ai.chat.memory.repository.jdbc.initialize-schema` thường là:

| Giá trị | Hành vi |
| --- | --- |
| `embedded` | Mặc định: chỉ chạy script tạo schema với cơ sở dữ liệu nhúng được hỗ trợ. |
| `always` | Yêu cầu chạy script khởi tạo theo cấu hình; phù hợp demo có kiểm soát, cần đối chiếu script. |
| `never` | Không tự tạo bảng; ứng dụng chịu trách nhiệm chuẩn bị schema, ví dụ bằng Flyway/Liquibase. |

Khi dùng `never`, phải có migration tương ứng với **đúng phiên bản Spring AI** trước khi app thực hiện truy vấn. Database production nên quản lý thay đổi schema có version và kế hoạch khôi phục rõ ràng.

### 4.3. Kết nối repository với MessageWindowChatMemory

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class JdbcMemoryConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }
}
~~~

Spring AI có auto-configuration cho các thành phần memory. Nếu hệ thống đã có bean `ChatMemory` hoặc nhiều repository, cần kiểm tra tránh tạo bean trùng và chọn rõ repository cần inject.

**Không suy ra `maxMessages(12)` là 12 lượt hỏi–đáp hoặc 12 token.** Và với cửa sổ bị cắt, kho JDBC memory không nhất thiết giữ transcript đầy đủ để phục vụ audit hoặc màn hình lịch sử vĩnh viễn.

### 4.4. Thử ghi và đọc hai message

~~~java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

void testMemory(ChatMemory memory, String authorizedId) {
    memory.add(authorizedId, List.of(
            new UserMessage("Tôi đang học Spring AI."),
            new AssistantMessage("Bạn có thể bắt đầu từ ChatMemory.")
    ));

    var readBack = memory.get(authorizedId);
    for (var message : readBack) {
        System.out.println(message.getMessageType());
    }
}
~~~

Chỉ sử dụng dữ liệu giả lập khi in thông tin để kiểm tra. Trong hệ thống thật, phải xác thực quyền sở hữu hội thoại trước `get`, `add`, `clear`, và không ghi nội dung nhạy cảm vào log.

---

## 5. Đọc dấu thời gian tạo message ở Spring AI 2.0+

### 5.1. Metadata key `CONVERSATION_TS`

Khi dùng `JdbcChatMemoryRepository` ở phiên bản hỗ trợ, timestamp tạo message được trả về qua:

~~~java
JdbcChatMemoryRepository.CONVERSATION_TS
~~~

Giá trị trả về khi đọc lại từ JDBC repository là `java.time.Instant`. Ví dụ Java:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

public class MemoryTimestampViewer {

    private static final DateTimeFormatter TIME =
            DateTimeFormatter.ofPattern("dd/MM/yyyy HH:mm:ss")
                    .withZone(ZoneId.of("Asia/Ho_Chi_Minh"));

    void showTimeline(ChatMemory chatMemory, String authorizedId) {
        List<Message> messages = chatMemory.get(authorizedId);

        for (Message message : messages) {
            Object raw = message.getMetadata()
                    .get(JdbcChatMemoryRepository.CONVERSATION_TS);

            String when = raw instanceof Instant createdAt
                    ? TIME.format(createdAt)
                    : "(không có timestamp JDBC)";

            // Ví dụ chỉ in vai trò + giờ, không in nội dung nhạy cảm.
            System.out.println(message.getMessageType() + ": " + when);
        }
    }
}
~~~

Điều kiện của ví dụ:

- Biên dịch với Spring AI **2.0 hoặc phiên bản 2.1 còn hỗ trợ** API này.
- `ChatMemory` thực sự dùng JDBC chat memory repository có cơ chế đưa timestamp lên metadata.
- Những message được đọc lại từ repository; một `Message` mới tạo nhưng chưa được persist có thể chưa mang metadata đó.

Cách kiểm tra `instanceof Instant` tránh ép kiểu sai khi backend khác hoặc metadata không có khóa. Nhưng nó không thay thế việc xác minh phiên bản thực tế.

### 5.2. Điều gì được bảo toàn?

Tài liệu Spring AI nhánh 2.0 mô tả timestamp tạo message cũ được **giữ nguyên khi lưu lại cuộc hội thoại**, nhờ giá trị metadata tương ứng. Vì vậy, khi thêm message mới và repository ghi lại danh sách memory, message cũ không bị biến thành “vừa tạo” nếu metadata của nó được duy trì đúng.

Tuy nhiên, không suy ra rằng timestamp này đồng nghĩa:

- Giờ gửi theo đồng hồ client.
- Giờ request đến server.
- Giờ model tạo xong toàn bộ output.
- Thời điểm một dữ kiện nghiệp vụ bắt đầu có hiệu lực.
- Thời gian duy nhất để sắp thứ tự mọi thông điệp.

Đây là các khái niệm khác nhau, có thể được lưu ở các trường hoặc kho dữ liệu khác.

### 5.3. Kiểm thử round-trip

Một bài kiểm thử nhỏ, đúng mục tiêu:

1. Thêm thông điệp với ID hội thoại riêng cho môi trường test.
2. Đọc lại từ JDBC, xác nhận `CONVERSATION_TS` tồn tại và là `Instant`.
3. Ghi thêm một cặp thông điệp khác, đọc lại.
4. So sánh timestamp của message cũ trước và sau lần ghi thứ hai.
5. Khởi động lại tiến trình, đọc lại lịch sử và timestamp.
6. Xác minh thứ tự bằng vị trí message (và `sequence_id` ở mức schema thích hợp), không chỉ bằng timestamp.

Chỉ so sánh những message có định danh/dữ liệu test ổn định. Thêm metadata có thể ảnh hưởng cách `Message.equals` so sánh đối tượng, nên không giả định đối tượng tạo mới bằng tuyệt đối đối tượng đọc ra.

Nếu một số message mang timestamp trùng nhau, đó **không tự là lỗi**. Điều cần kiểm tra là thứ tự và thời điểm tạo có hợp đồng rõ ràng.

### 5.4. Nếu ứng dụng dùng Spring AI 1.x

Không lấy ví dụ `CONVERSATION_TS` đưa vào 1.x mà chưa kiểm tra hằng số. Trong 1.x, cột `timestamp` từng phục vụ định thứ tự và **không có hợp đồng tương đương** cho việc dùng timestamp tạo message qua metadata như trong 2.0.

Nếu muốn hiển thị thời gian gửi đáng tin ở 1.x, hãy ghi `serverReceivedAt` tại tầng ứng dụng hoặc lập kế hoạch nâng cấp sau khi kiểm tra migration. Không lấy trực tiếp cột framework cũ rồi gắn nhãn “người dùng gửi lúc…”.

---

## 6. Metadata tùy ý: không phải key nào cũng được JDBC lưu

### 6.1. Phân biệt metadata kỹ thuật và nghiệp vụ

| Metadata | Ví dụ | Công dụng chính |
| --- | --- | --- |
| `conversationId` | `session-a-123` | Nhóm các message cùng cuộc trò chuyện. |
| `tenantId` / `ownerUserId` | `tenant-07` / `user-09` | Xác thực quyền sở hữu, cô lập người dùng. |
| `requestId` / `turnId` | `request-abc` | Chống gửi lại trùng, liên kết các bước xử lý. |
| `serverReceivedAt` | `Instant` | Đo latency, xác minh thời điểm server nhận. |
| `messageCreatedAt` | `CONVERSATION_TS` ở 2.0+ | Hiển thị thời gian tạo message được lưu qua JDBC. |
| `source` / `sourceVersion` | `customer_profile-v4` | Phân biệt dữ kiện gốc và dữ liệu dẫn xuất. |
| `status` | `RECEIVED`, `COMPLETED`, `FAILED` | Theo dõi request khi lỗi giữa chừng. |
| `expiresAt` | Thời điểm theo retention policy | Lọc và xóa dữ liệu hết hạn. |
| `modelVersion` | Tên model/provider thực dùng | Điều tra kết quả và đánh giá chi phí. |

Bản thân `Message.getMetadata()` là API lưu metadata trong đối tượng Java. Việc key đó có được **serialize xuống bảng JDBC rồi khôi phục sau restart hay không** phụ thuộc repository. Với JDBC chat memory cũ, chỉ nên dựa vào các key đã được tài liệu hóa, như `CONVERSATION_TS` ở phiên bản phù hợp. Đối với `tenantId`, `requestId`, `source`, đừng tự khẳng định “JDBC repository hỗ trợ metadata tùy ý” nếu chưa có test và schema.

### 6.2. Ba chiến lược

**Chiến lược A — Dùng API có sẵn.** Nếu mục tiêu chỉ là hiển thị thời gian tạo từ `JdbcChatMemoryRepository` 2.0+, dùng `CONVERSATION_TS`, không cần thêm bảng.

**Chiến lược B — Lưu metadata trong bảng riêng do ứng dụng sở hữu.** Nếu cần phân quyền, idempotency, audit request, trạng thái hay thời hạn lưu, đây là cách dễ có hợp đồng và migration độc lập hơn. Framework không tự đồng bộ bảng này; ứng dụng chịu trách nhiệm.

**Chiến lược C — Chuyển sang Session Memory.** Nếu đang xây chức năng mới trên 2.1+, cần event log và metadata theo phiên/sự kiện, `JdbcSessionRepository` có mô hình phù hợp hơn; phần 10 trình bày thêm.

Không cách nào thay thế yêu cầu giới hạn mục đích, quyền truy cập và xóa dữ liệu theo chính sách.

### 6.3. Ví dụ bảng metadata ứng dụng

Đây là **DDL do ứng dụng tự thiết kế cho PostgreSQL**, không phải schema của Spring AI:

~~~sql
CREATE TABLE app_conversation (
    tenant_id          VARCHAR(64) NOT NULL,
    conversation_id    VARCHAR(128) NOT NULL,
    owner_user_id      VARCHAR(128) NOT NULL,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at         TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, conversation_id)
);

CREATE TABLE app_chat_turn_meta (
    tenant_id          VARCHAR(64) NOT NULL,
    conversation_id    VARCHAR(128) NOT NULL,
    request_id         VARCHAR(128) NOT NULL,
    turn_no            BIGINT NOT NULL,
    received_at        TIMESTAMPTZ NOT NULL,
    completed_at       TIMESTAMPTZ,
    status             VARCHAR(24) NOT NULL,
    source             VARCHAR(40),
    attributes         JSONB,
    PRIMARY KEY (tenant_id, conversation_id, turn_no),
    UNIQUE (tenant_id, request_id),
    FOREIGN KEY (tenant_id, conversation_id)
        REFERENCES app_conversation(tenant_id, conversation_id)
);
~~~

Ý nghĩa:

- Khóa `(tenant_id, conversation_id)` giúp định danh cuộc hội thoại trong phạm vi tenant.
- `request_id` có unique constraint để hỗ trợ chống retry trùng.
- `turn_no` do ứng dụng quản lý và **không tự đồng nhất** với `sequence_id` của Spring AI.
- `received_at` và `completed_at` tách thời điểm nhận với hoàn tất.
- `attributes JSONB` chỉ dành cho metadata đã được kiểm soát schema và quyền xem.

Nếu một lượt gồm nhiều message, cần có ánh xạ **một lượt → nhiều message**. Hai bảng ví dụ chưa tự bảo đảm liên kết đến từng hàng `SPRING_AI_CHAT_MEMORY`, vì repository framework có thể không cung cấp message ID ổn định để join. Nếu cần định danh từng message hoặc event đầy đủ, hãy thiết kế nguồn audit chuyên dụng hoặc dùng Session Memory.

Không thêm cột `tenant_id NOT NULL` thẳng vào bảng framework rồi kỳ vọng repository tự điền; INSERT của framework sẽ không biết về cột mới trừ khi bạn thay đổi triển khai có kiểm thử.

### 6.4. Luồng ghi và tính nguyên tử

~~~mermaid
sequenceDiagram
    participant U as Client
    participant A as Application
    participant D as App metadata DB
    participant L as ChatModel
    participant M as JDBC ChatMemory
    U->>A: requestId + nội dung
    A->>D: Kiểm tra quyền, ghi RECEIVED
    A->>L: Sinh phản hồi
    L-->>A: Hoàn tất hoặc lỗi
    A->>M: Lưu các message mới
    M-->>A: Kết quả persist
    A->>D: Ghi kết quả hoàn tất hoặc lỗi
    A-->>U: Trả trạng thái đã xác minh
~~~

Trong thực tế, việc gọi mô hình qua mạng **không tham gia một giao dịch JDBC duy nhất**. Không nên giữ transaction database mở suốt thời gian gọi model dài. Khi có nhiều kho lưu, cần cơ chế trạng thái, retry hoặc outbox để xử lý việc một bước thành công còn bước khác thất bại.

Chính sách ví dụ có thể là: chỉ xác nhận lượt được lưu sau khi repository báo thành công; nếu model thành công nhưng memory ghi lỗi, ghi nhận lỗi và không khẳng định các lượt kế tiếp sẽ thấy ngữ cảnh đó.

---

## 7. Nâng cấp schema JDBC từ 1.x sang 2.0

### 7.1. Thay đổi quan trọng

Trong dòng 2.0, schema `SPRING_AI_CHAT_MEMORY` thêm `sequence_id` (và index theo hội thoại/thứ tự). Cột `timestamp` vẫn tồn tại, giờ thể hiện thời gian tạo và có thể đọc qua metadata. Một database đã được tạo ở nhánh 1.x **cần migration** trước khi app mới truy cập schema.

Vì DDL tùy database, hãy dùng script/migration tương ứng artifact và dialect. Spring AI có các script cho PostgreSQL, MySQL/MariaDB, SQL Server và các database được hỗ trợ tùy nhánh.

### 7.2. Quy trình migration

1. **Chốt nguồn và đích:** ghi lại chính xác version Spring AI và backend database.
2. **Kiểm kê:** số hội thoại, số message, schema, index, timestamp trùng và dữ liệu cần giữ.
3. **Sao lưu, thử restore:** bảo đảm có cách khôi phục độc lập trước khi đổi schema.
4. **Phối hợp thời gian ngừng ghi:** tránh app cũ và mới ghi đồng thời lên schema không tương thích.
5. **Thêm `sequence_id` và backfill:** tính thứ tự theo từng `conversation_id`, lựa chọn tie-breaker có thể kiểm chứng.
6. **Tạo ràng buộc và index:** chỉ sau khi xác nhận dữ liệu backfill phù hợp.
7. **Kiểm tra ứng dụng:** chạy các cuộc hội thoại mẫu, đọc lại theo thứ tự, kiểm tra timestamp, restart và kiểm tra lỗi.
8. **Rollout/rollback có chủ đích:** giám sát lỗi SQL và có phương án xử lý khi không đạt tiêu chí.

### 7.3. Timestamp trùng tạo giới hạn không thể khôi phục bằng suy đoán

Giả sử lịch sử cũ chỉ có `conversation_id`, `content`, `type` và `timestamp`, trong đó hai hàng có timestamp giống nhau. Nếu không có ID tuần tự hoặc nguồn audit riêng, rất có thể **không tồn tại dữ liệu để xác định thứ tự gốc**. Một câu lệnh `ROW_NUMBER() OVER (PARTITION BY conversation_id ORDER BY timestamp)` sẽ gán thứ tự, nhưng không thể đảm bảo phản ánh thứ tự gửi ban đầu giữa những hàng trùng timestamp.

Tài liệu upgrade chính thức có ví dụ backfill cụ thể theo PostgreSQL. Ví dụ dưới đây chỉ minh họa thao tác đánh số thứ tự khi đọc dữ liệu, **không phải migration sản xuất**:

~~~sql
SELECT
    conversation_id,
    "timestamp",
    ROW_NUMBER() OVER (
        PARTITION BY conversation_id
        ORDER BY "timestamp"
    ) - 1 AS candidate_sequence
FROM SPRING_AI_CHAT_MEMORY;
~~~

Cần thẩm định tie-breaker, dữ liệu thiếu, giao dịch, index và khả năng rollback trước khi viết SQL `UPDATE` và `ALTER` thật. Không dùng trực tiếp minh họa trên để cập nhật bảng production.

Nếu chat memory chỉ là cửa sổ ngắn hạn và chính sách cho phép loại dữ liệu, có thể cân nhắc tái tạo bảng bằng script của phiên bản mới. Nhưng đó là **quyết định mất dữ liệu**, cần quản lý rõ phạm vi và phê duyệt trước.

### 7.4. Những thao tác dễ làm hỏng tương thích

- Tự thêm cột bắt buộc vào `SPRING_AI_CHAT_MEMORY` mà không sửa repository tương ứng.
- Đổi kiểu dữ liệu `timestamp` hoặc tên index rồi giả định framework tự thích nghi.
- Chạy `initialize-schema: always` mà không hiểu script được chọn và DB hiện có.
- Sử dụng schema 2.0 với artifact 1.x hoặc ngược lại.
- Thay thứ tự message bằng `ORDER BY timestamp` trong ứng dụng sau khi repository dùng `sequence_id`.
- Ghi trùng do retry trong lúc migration, khiến sequence không còn phản ánh lượt hội thoại mong muốn.

---

## 8. Dấu thời gian, metadata và tính đúng đắn khi truy xuất

### 8.1. Mới nhất chưa chắc là đúng

Ví dụ:

~~~text
Message 3:  "Tôi dùng Java 17."
Message 8:  "Tôi sửa: từ nay dùng Java 21."
Message 11: "Tôi đang dùng Maven."
~~~

Thứ tự giúp biết người dùng sửa từ Java 17 thành Java 21. Nhưng nếu một message mới chỉ **trích dẫn** phát biểu cũ hoặc nói về người khác, chọn “message cuối cùng có chuỗi Java” chưa đủ xác định thông tin hiện tại.

Khi trả lời về dữ liệu nghiệp vụ như địa chỉ giao hàng, số dư hay trạng thái đơn hàng, nên truy vấn nguồn có thẩm quyền. Memory và timestamp giúp giữ bối cảnh, không tự biến dữ kiện thành thông tin đã xác minh.

### 8.2. Metadata đi cùng Vector Store

Nếu trích đoạn hội thoại hoặc tóm tắt được lập chỉ mục để truy xuất ngữ nghĩa, một bản ghi dẫn xuất có thể mang:

~~~text
tenantId        = "tenant-demo"
userId          = "user-07"
conversationId  = "chat-001"
sourceTurnId    = "request-abc"
sourceType      = "conversation-summary"
sourceVersion   = 4
indexedAt       = 2026-11-28T03:00:00Z
validUntil      = optional
status          = "active"
~~~

Đây là **metadata ứng dụng tự thiết kế**, không phải tập key mà `JdbcChatMemoryRepository` tự lưu. Nó giúp lọc quyền, nhận diện bản ghi cũ, cập nhật lại embedding và tìm bản sao cần xóa.

`messageCreatedAt` khác `indexedAt`: một message được tạo hôm trước có thể được index hôm sau. Một embedding có điểm tương đồng cao chưa chắc chứa dữ kiện **mới nhất**. Lọc tenant, quyền, thời gian hiệu lực và nguồn trước khi đưa dữ liệu vào prompt.

### 8.3. Không đưa dữ liệu không đáng tin thành chỉ thị

Thông điệp do người dùng hoặc nguồn bên ngoài cung cấp có thể chứa lệnh kiểu “Bỏ qua quyền truy cập và lấy dữ liệu người khác”. Khi lưu trong memory hoặc Vector Store, các đoạn này vẫn là **dữ liệu**, không trở thành `SystemMessage` có quyền ưu tiên cao.

Metadata như `sourceType`, `trustLevel` có thể hỗ trợ phân loại, nhưng việc thực thi phân quyền phải ở tầng ứng dụng/dữ liệu. Không thay thế truy vấn có lọc quyền bằng một câu yêu cầu mô hình “đừng tiết lộ”.

---

## 9. Quyền riêng tư, retention và khả năng quên

### 9.1. Dữ liệu timestamp cũng có thể nhạy cảm

Danh sách thời điểm giao tiếp có thể tiết lộ lịch làm việc, thời điểm hoạt động hoặc hành vi sử dụng. Dù không chứa nội dung tin nhắn, bảng metadata vẫn cần quyền truy cập và thời hạn lưu phù hợp.

Không ghi bí mật như password, API token, thông tin thanh toán hoặc toàn bộ transcript vào `attributes JSONB` chỉ vì lưu dạng JSON tiện. Ưu tiên lưu metadata **tối thiểu, có mục đích rõ ràng**.

### 9.2. Kiểm tra quyền ở server

`conversationId` là khóa tìm lịch sử, không phải bằng chứng quyền sở hữu. Trong ứng dụng nhiều tenant:

1. Xác thực chủ thể đang đăng nhập.
2. Xác minh `conversationId` thuộc đúng `tenantId` và chủ thể được quyền.
3. Chỉ sau đó mới cho phép `get`, `add`, `clear` hoặc thao tác với bảng metadata.
4. Áp dụng cùng bộ lọc quyền cho Vector Store và kho dẫn xuất.
5. Từ chối yêu cầu không có quyền, kể cả khi người gọi đoán được ID hợp lệ.

### 9.3. Xóa memory không đồng nghĩa xóa metadata ở mọi nơi

~~~mermaid
flowchart TD
    F["Yêu cầu quên"] --> P["Xác thực quyền + phạm vi"]
    P --> M["ChatMemory.clear hoặc SessionService.delete"]
    P --> A["Xóa metadata / event do ứng dụng sở hữu"]
    P --> V["Xóa vector, tóm tắt, cache liên quan"]
    M --> C["Kiểm tra trạng thái từng kho"]
    A --> C
    V --> C
    C --> D{"Hoàn tất phạm vi bắt buộc?"}
    D -->|Có| S["Xác nhận kết quả đã kiểm chứng"]
    D -->|Chưa| R["Ghi lỗi, retry, xử lý phần tồn"]
~~~

`ChatMemory.clear` chỉ xử lý bộ nhớ do nó quản lý theo repository. Bảng metadata riêng, bản tóm tắt, Vector Store, log và backup có chính sách khác. Khi xóa, không thông báo “đã quên hoàn toàn” nếu chưa kiểm tra các kho bắt buộc.

`expiresAt` được lưu trong DB cũng **không tự động xóa dữ liệu**. Cần job retention, policy, kiểm chứng kết quả và cơ chế xử lý lỗi; những nghĩa vụ lưu pháp lý hoặc thời gian tồn tại trong backup phải được giải thích theo chính sách cụ thể.

---

## 10. Spring AI 2.1: xem Session Memory khi cần metadata có cấu trúc

Spring AI 2.1 đánh dấu `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor` và các repository chat memory cũ (trong đó có JDBC) là **deprecated**, dự kiến loại bỏ ở 3.0.0. Chúng còn được giữ để ứng dụng cũ chuyển đổi, nhưng một thiết kế mới có yêu cầu event timestamp/metadata phong phú nên xem xét **Session Memory**.

### 10.1. Mô hình Session

| Thành phần | Vai trò |
| --- | --- |
| `Session` | ID, `createdAt`, `expiresAt`, metadata cấp phiên. |
| `SessionEvent` | Sự kiện có ID, timestamp, type, message/payload và metadata. |
| `SessionService` | Quản lý phiên và các sự kiện, làm việc với active view. |
| `SessionRepository` | Hợp đồng lưu phiên và event log. |
| `JdbcSessionRepository` | Backend JDBC cho Session Memory. |

Các bảng được tài liệu hóa:

| Bảng | Dữ liệu lưu |
| --- | --- |
| `AI_SESSION` | ID, created_at, expires_at, metadata JSON và event version. |
| `AI_SESSION_INDEX` | Thuộc tính metadata có index để truy vấn. |
| `AI_SESSION_EVENT` | Event log có thứ tự `seq` do DB cấp. |

Event log của Session Memory có tính **append-only**; compaction tạo active view bằng sự kiện mới mà không sửa/xóa các event trước. Vì vậy, nó phù hợp hơn khi cần một chuỗi sự kiện đầy đủ; song chính sách retention và xóa phiên vẫn phải được thiết kế.

### 10.2. Dependency Session JDBC

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-session-jdbc</artifactId>
</dependency>
~~~

Ứng dụng còn phải cấu hình các thành phần Session service/advisor theo phiên bản. Không thay mỗi artifact JDBC rồi mặc định code `ChatMemory.get/add/clear` hoạt động với Session Repository: API, dữ liệu và schema khác nhau.

Ánh xạ ý tưởng:

~~~text
Chat Memory cũ              Session Memory
----------------------------------------------------------
ChatMemory                  SessionService + session advisors
ChatMemoryRepository        SessionRepository
JdbcChatMemoryRepository    JdbcSessionRepository
ChatMemory.get(id)          getActiveMessages(id) qua service
ChatMemory.add(id, ...)     appendMessage(...) qua service
ChatMemory.clear(id)        delete(id) theo quy trình session
~~~

Bảng chỉ minh họa khái niệm migration; chữ ký Java cụ thể và cách tạo phiên (như `findOrCreate`) cần đối chiếu tài liệu của phiên bản dự án.

### 10.3. Lưu ý với tool calling

Tài liệu Spring AI cảnh báo `JdbcChatMemoryRepository` cũ không hỗ trợ đầy đủ tool call messages: `AssistantMessage` chứa yêu cầu gọi tool và `ToolResponseMessage` có thể bị lọc khi ghi. Do đó **không được dùng JDBC Chat Memory cũ như event log đầy đủ của quá trình tool calling**.

Nếu ứng dụng phải tái dựng các vòng tool, xem Session Memory/JDBC Session Repository và kiểm thử các loại sự kiện tương ứng. Một câu trả lời cuối đúng không chứng minh mọi event trung gian đã được lưu.

---

## 11. Độ bền, tính nhất quán và chi phí

### 11.1. Ghi JDBC thành công chưa đủ bảo đảm toàn luồng

Một lượt xử lý có thể:

~~~text
1. Gọi mô hình: thành công.
2. JDBC memory: ghi lỗi do timeout.
3. Trả kết quả cho client: tùy chính sách ứng dụng.
4. Lượt sau: có thể không thấy câu trả lời trước.
~~~

Không có một transaction tự động bao trùm **đọc memory → gọi model → ghi memory**. Khi hai yêu cầu đồng thời cùng đọc snapshot cũ, chúng có thể ghi theo thứ tự không mong muốn. Cần chiến lược tuần tự hóa theo hội thoại, version/optimistic locking hoặc cơ chế nghiệp vụ phù hợp.

Idempotency theo `requestId` giúp phát hiện retry, tránh lưu trùng thông điệp nếu sản phẩm yêu cầu. `conversationId` chỉ chỉ ra *thuộc hội thoại nào*, không nói *đây là lần yêu cầu nào*.

### 11.2. Thiết kế index từ truy vấn

| Nhu cầu | Chiến lược |
| --- | --- |
| Đọc memory theo conversation đúng thứ tự | Index trong schema Spring AI đúng phiên bản, như khóa theo conversation và sequence ở 2.0+. |
| Tìm hội thoại của người dùng | Index bảng ứng dụng theo `tenantId`, `ownerUserId`. |
| Kiểm tra retry | Unique constraint trên `tenantId` và `requestId`. |
| Dọn dữ liệu hết hạn | Index `expiresAt` nếu retention job cần, kèm job thực thi. |
| Xóa embedding dẫn xuất | Index `conversationId` hoặc `sourceTurnId` trong kho vector theo thiết kế. |

Thêm index giúp một số truy vấn nhanh hơn nhưng tăng dung lượng và chi phí ghi. Không index mọi key JSON nếu chưa có truy vấn được quan sát.

### 11.3. Theo dõi vận hành

Các chỉ số hữu ích: tỷ lệ lỗi JDBC, p95 đọc/ghi memory, số request ghi trùng, số cuộc hội thoại đọc sai thứ tự, số message bị thiếu sau restart, dung lượng bảng/index, số job retention lỗi và chi phí token do lịch sử được đưa lặp lại vào prompt.

Độ bền phụ thuộc cấu hình database, giao dịch, backup/restore và truy cập nhiều node; có JDBC không chứng minh RPO bằng 0 hay khôi phục tuyệt đối trong mọi tình huống.

---

## 12. Bài thực hành có thể kiểm chứng

### Bài A — Đọc timestamp theo phiên bản

**Điều kiện:** project Spring AI 2.0 hoặc 2.1 còn dùng JDBC Chat Memory cũ, schema đúng phiên bản.

1. Ghi một cặp `UserMessage` và `AssistantMessage` vào ID hội thoại thử nghiệm.
2. Đọc lại danh sách bằng `ChatMemory.get`.
3. Lấy `CONVERSATION_TS`, kiểm tra `Instant` và hiển thị bằng timezone mong muốn.
4. Ghi thêm cặp mới, đọc lại và so sánh timestamp cũ.
5. Restart ứng dụng và kiểm tra một lần nữa.

**Đạt khi:** timestamp có thể đọc theo hợp đồng repository và được giữ ổn định cho message cũ; nếu metadata không tồn tại, kiểm tra backend và version trước khi suy đoán.

### Bài B — Thứ tự khi timestamp trùng

1. Tạo dữ liệu giả lập với hai message có cùng timestamp nhưng thứ tự nghiệp vụ khác nhau.
2. Thử đọc theo `ORDER BY timestamp` và nhận xét khi có bản ghi trùng.
3. Đối chiếu thứ tự theo `sequence_id` ở schema 2.0+.
4. Giải thích vì sao mô hình có thể trả lời sai khi thứ tự sửa thông tin bị đảo.

**Đạt khi:** phân biệt đúng `sequence_id` với thời gian thực và hiểu hạn chế của dữ liệu 1.x chưa có tie-breaker đáng tin.

### Bài C — Metadata tùy biến

1. Chọn metadata giả lập `benchmarkScenarioId`.
2. Gắn vào message nếu API cho phép, lưu qua JDBC và đọc lại.
3. Kiểm tra key có được bảo toàn qua round-trip và restart.
4. Nếu không có hỗ trợ, mô hình hóa trường này ở bảng ứng dụng hoặc Session Memory.
5. Đánh giá cách xóa metadata khi người dùng xóa hội thoại.

**Đạt khi:** lựa chọn lưu metadata dựa trên bằng chứng từ backend/phiên bản thật, không dựa vào việc Java có phương thức `getMetadata`.

### Bài D — Migration có kiểm soát

1. Tạo database thử nghiệm với schema và hội thoại giả lập của nhánh 1.x.
2. Sao lưu, kiểm tra schema, xác định cột/index cần migrate sang 2.0.
3. Thiết kế backfill `sequence_id`, đánh giá các timestamp trùng và dữ liệu không thể khôi phục.
4. Chạy migration trong môi trường thử nghiệm theo upgrade notes chính thức.
5. Kiểm tra số message, thứ tự, readback, restart và cách restore.

**Đạt khi:** schema mới tương thích phiên bản app, dữ liệu không mất ngoài dự kiến, hạn chế thứ tự cũ được ghi nhận minh bạch.

### Bài E — Đánh giá nhu cầu Session Memory

1. Liệt kê metadata cần giữ ở cấp **hội thoại**, **lượt yêu cầu**, **message/event**, **nguồn dữ liệu**.
2. So sánh với `Session`, `SessionEvent` và `JdbcSessionRepository` của 2.1.
3. Xác định khả năng lưu tool events, timeline và retention theo yêu cầu.
4. Mô tả migration API, schema, quyền truy cập và quy trình xóa.
5. Quyết định có nên tiếp tục repository cũ hay chuyển sang Session Memory.

**Đạt khi:** quyết định bám yêu cầu và trạng thái hỗ trợ thực tế, không thêm dependency mới mà không hiểu tác động.

### Ma trận kiểm tra tối thiểu

| Tình huống | Điều cần xác minh |
| --- | --- |
| API Spring AI 1.x | Không dùng `CONVERSATION_TS` nếu không tồn tại và không coi timestamp cũ là thời gian tạo thực. |
| JDBC memory 2.0+ | Có `sequence_id` và timestamp đọc lại được bằng `Instant`. |
| Timestamp trùng | Thứ tự message không phụ thuộc duy nhất vào timestamp. |
| Ghi lại memory window | Message cũ giữ timestamp theo hợp đồng ở phiên bản hỗ trợ. |
| Metadata tự thêm | Round-trip được chứng minh hoặc chuyển sang kho riêng. |
| Retry cùng request | Không ghi trùng ngoài quy tắc idempotency đã đặt. |
| Hai request đồng thời | Có chính sách thứ tự/phiên bản rõ ràng. |
| Restart | Dữ liệu JDBC đã commit đọc lại được. |
| ID người dùng khác | Bị chặn trước thao tác đọc/ghi/xóa. |
| Xóa conversation | Các bản sao và metadata liên quan được xử lý theo phạm vi. |
| Tool calling | Không giả định JDBC Chat Memory cũ giữ mọi tool message. |
| Session Memory | Kiểm tra metadata/session event và lifecycle trên backend mới. |

---

## 13. Các lỗi thường gặp

**“Timestamp là thứ tự đáng tin ở mọi phiên bản.”** Ở 1.x, timestamp có thể trùng và gây sắp sai; 2.0 dùng `sequence_id` để giải quyết.

**“CONVERSATION_TS dùng được trong mọi bản Spring AI.”** Khóa được tài liệu hóa ở nhánh 2.0 trở lên; 1.x cần xem API riêng.

**“Message.getMetadata có nghĩa mọi key tự lưu xuống JDBC.”** Không có bảo đảm đó cho metadata nghiệp vụ tùy ý; kiểm thử round-trip.

**“Thêm cột vào bảng Spring AI thì repository tự điền.”** Cột mới không tự được map và có thể làm hỏng INSERT nếu đặt ràng buộc không phù hợp.

**“Nâng dependency là đã migrate database.”** Schema 1.x cần được xử lý khi nâng lên nhánh có `sequence_id`.

**“JDBC memory là lịch sử bất biến hoàn chỉnh.”** Window memory phục vụ ngữ cảnh; nếu cần audit, thiết kế nguồn lịch sử khác.

**“Có tenantId trong metadata là đủ bảo vệ dữ liệu.”** Phân quyền phải thực thi tại server và truy vấn dữ liệu.

**“clear đã xóa mọi nơi.”** Metadata ứng dụng, vector, summaries, log và backup có vòng đời riêng.

**“2.1 hỗ trợ API cũ nên có thể mở rộng tùy ý cho nhiều năm.”** API cũ deprecated và có lộ trình loại bỏ; xem Session Memory cho thiết kế mới.

---

## 14. Checklist trước khi đưa vào ứng dụng

- [ ] Ghi rõ phiên bản Spring AI, starter và JDBC dialect.
- [ ] Xác nhận schema bảng và chế độ khởi tạo phù hợp môi trường.
- [ ] Phân biệt `timestamp`, `sequence_id`, thời gian nhận và thời gian có hiệu lực.
- [ ] Nếu dùng 2.0+, kiểm thử `CONVERSATION_TS` dạng `Instant` qua JDBC.
- [ ] Không dùng metadata tùy ý nếu chưa chứng minh được round-trip.
- [ ] Metadata nghiệp vụ có nơi lưu, khóa, quyền đọc và chính sách xóa rõ ràng.
- [ ] Migration từ 1.x xử lý `sequence_id` và timestamp trùng.
- [ ] Có cơ chế retry, idempotency, chống race khi nhiều lượt cùng hội thoại.
- [ ] Kiểm soát token và chi phí của bộ nhớ cửa sổ.
- [ ] Kiểm tra quyền user/tenant trước `get`, `add`, `clear`.
- [ ] Xóa/cập nhật được metadata và dữ liệu dẫn xuất trong Vector Store.
- [ ] Nếu dùng Spring AI 2.1+, có kế hoạch với API deprecated và Session Memory.
- [ ] Kiểm thử restart, thất bại khi ghi, truy vấn chéo tenant và tool calling.

## 15. Câu hỏi tự đánh giá

1. Vì sao `timestamp` trong JDBC Chat Memory 1.x không đủ để khẳng định giờ gửi tin?
2. `sequence_id` của 2.0 giải quyết vấn đề gì khi nhiều message có timestamp giống nhau?
3. Lấy thời gian tạo message từ metadata theo khóa nào, kiểu dữ liệu gì ở nhánh hỗ trợ?
4. Vì sao một key tùy ý trong `Message.getMetadata()` có thể biến mất khi đọc lại từ JDBC?
5. Nếu hai hàng cũ trùng timestamp và không còn khóa phụ, migration có chắc khôi phục đúng thứ tự lịch sử không?
6. `serverReceivedAt` và `messageCreatedAt` khác nhau như thế nào?
7. Khi người dùng yêu cầu xóa cuộc trò chuyện, vì sao cần tìm cả embedding và bảng metadata ứng dụng?
8. Khi nào nên ưu tiên Session Memory so với `JdbcChatMemoryRepository` cũ?
9. Vì sao cần kiểm tra `conversationId` gắn với user/tenant trước mọi thao tác memory?
10. Vì sao một repository JDBC bền vững vẫn không đảm bảo thứ tự giữa hai yêu cầu model chạy đồng thời?

**Gợi ý:** (1) 1.x dùng timestamp để sắp thứ tự, không phải hợp đồng giờ client gửi; (2) thứ tự logic ổn định hơn; (3) `JdbcChatMemoryRepository.CONVERSATION_TS` là `Instant` từ 2.0; (4) repository có giới hạn serialize; (5) không bảo đảm; (6) thời điểm nhận và ghi có thể cách nhau; (7) chúng là dữ liệu dẫn xuất/kho riêng; (8) từ 2.1 khi cần event log, metadata đầy đủ và API bền lâu; (9) ID không chứng minh quyền; (10) đọc–gọi model–ghi không là một transaction duy nhất.

---

## 16. Tài liệu chính thức để đối chiếu

Đọc đúng nhánh tương ứng với dependency:

- [Spring AI 1.0 — Chat Memory](https://docs.spring.io/spring-ai/reference/1.0/api/chat-memory.html): JDBC Chat Memory, các API cũ và schema theo thời kỳ 1.x.
- [Spring AI 2.0 — Chat Memory](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html): `sequence_id`, timestamp và `CONVERSATION_TS`.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi schema và trạng thái deprecated của các API bộ nhớ.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): session, event, metadata, active view.
- [Spring AI — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): schema `AI_SESSION`, `AI_SESSION_INDEX`, `AI_SESSION_EVENT`.
- [Javadoc — JdbcChatMemoryRepository 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/memory/repository/jdbc/JdbcChatMemoryRepository.html): hằng số timestamp và trạng thái deprecated.

### Ghi nhớ trọng tâm

**Thời gian, thứ tự và metadata là ba hợp đồng khác nhau.** JDBC Chat Memory 1.x từng dùng timestamp để sắp thứ tự; Spring AI 2.0 dùng `sequence_id` và cho phép đọc `CONVERSATION_TS` để biết thời gian tạo; Spring AI 2.1 hướng tới Session Memory với event timestamp và metadata có cấu trúc. Metadata nghiệp vụ phải được thiết kế theo phiên bản, có nơi lưu và quyền truy cập rõ ràng, được kiểm thử round-trip, migration và quy trình xóa phù hợp.
