# Liệt kê mã hội thoại bằng findConversationIds

Một ứng dụng trợ lý AI thường phải xử lý nhiều cuộc hội thoại độc lập. Khi cần kiểm tra kho bộ nhớ đang quản lý những cuộc hội thoại nào, Spring AI cung cấp phương thức **`ChatMemoryRepository.findConversationIds()`**. Phương thức này lấy **danh sách mã hội thoại** đang có trong một repository, nhờ đó ứng dụng có thể kiểm tra dữ liệu lưu trữ, hỗ trợ công việc quản trị hoặc đối chiếu với danh mục hội thoại ở tầng nghiệp vụ.

Bài học thuộc chương **Kho lưu trữ** của module **SPRING_AI_MEMORY_ADVISORS**. Trong toàn bộ module, **ChatMemory** quản lý thông điệp hội thoại, **ChatMemoryRepository** đảm nhiệm lưu và truy xuất, các **Advisor** đưa lịch sử vào **ChatClient**, và **Vector Store** có thể bổ sung khả năng tìm kiếm ngữ nghĩa. Riêng bài này tập trung vào việc *liệt kê định danh hội thoại* từ repository: gọi API, hiểu kết quả, xác minh vòng đời dữ liệu và kiểm soát quyền truy cập khi sử dụng danh sách đó.

> **Nguyên tắc quan trọng:** `findConversationIds()` giúp biết repository có những mã hội thoại nào. Nó không phải API trả toàn bộ nội dung chat, không xác định được chủ sở hữu và không tự phân quyền cho người gọi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định đúng thành phần sở hữu `findConversationIds()`: **ChatMemoryRepository**, thay vì nhầm với **ChatMemory** hay **ChatClient**.
2. Tạo repository trong RAM, ghi thông điệp vào nhiều cuộc hội thoại và liệt kê mã bằng Java.
3. Phân biệt việc liệt kê mã với việc lấy thông điệp theo mã, xóa hội thoại và tìm kiếm ngữ nghĩa.
4. Quan sát danh sách mã thay đổi khi tạo, cập nhật hoặc xóa dữ liệu trong một repository.
5. Hiểu giới hạn của API đối với thứ tự kết quả, phân trang, số lượng lớn và nhất quán đồng thời.
6. Thiết kế thao tác quản trị an toàn, đồng thời xác định vì sao người dùng bình thường cần **danh mục hội thoại có phân quyền** riêng.

Kiến thức cần có: Java, Spring Boot, các loại `Message` và khái niệm `conversationId`.

## 2. Vì sao cần liệt kê mã hội thoại?

Giả sử ứng dụng dạy lập trình quản lý ba phiên trao đổi:

| Conversation ID | Ví dụ nội dung |
|---|---|
| `java-basic-01` | Học cú pháp Java |
| `spring-ai-02` | Tìm hiểu Spring AI |
| `memory-lab-03` | Thử nghiệm ChatMemory |

Khi trợ lý xử lý một yêu cầu cụ thể, nó chỉ cần mã của cuộc hội thoại được phép truy cập. Nhưng bộ phận quản trị hoặc bộ kiểm thử tích hợp có thể cần một cái nhìn tổng thể: **repository hiện có mã nào?** `findConversationIds()` trả lời câu hỏi đó.

Một số mục đích phù hợp:

- **Kiểm tra thiết lập:** xác minh các cuộc hội thoại vừa tạo đã được ghi vào repository mong muốn.
- **Kiểm thử:** so sánh tập mã trước và sau khi thêm hoặc xóa thông điệp.
- **Đối chiếu dữ liệu:** phát hiện sự khác biệt giữa danh mục cuộc hội thoại do ứng dụng quản lý và dữ liệu bộ nhớ hiện còn.
- **Chẩn đoán vận hành có kiểm soát:** quan sát số lượng mã và kiểm tra kết nối đến kho lưu.

Mặc dù hữu ích cho vận hành, danh sách mã vẫn có thể là dữ liệu nhạy cảm. Mã có thể tiết lộ danh tính, cấu trúc hệ thống hoặc sự tồn tại của một cuộc hội thoại; vì vậy **không công khai kết quả toàn cục cho mọi người dùng**.

## 3. Phương thức thuộc ChatMemoryRepository

Trong các phiên bản Spring AI có giao diện repository với nhóm phương thức dưới đây, hợp đồng khái niệm được mô tả như sau:

~~~java
public interface ChatMemoryRepository {

    List<String> findConversationIds();

    List<Message> findByConversationId(String conversationId);

    void saveAll(String conversationId, List<Message> messages);

    void deleteByConversationId(String conversationId);
}
~~~

Đây là phần trích lược **hình dạng API để học**, không phải hướng dẫn tự định nghĩa lại interface trong dự án. Trong ứng dụng, sử dụng `org.springframework.ai.chat.memory.ChatMemoryRepository` do Spring AI cung cấp và dependency phù hợp với phiên bản đang dùng.

| Phương thức | Dữ liệu vào | Kết quả / hành động | Trường hợp sử dụng |
|---|---|---|---|
| `findConversationIds()` | Không có | `List<String>` chứa mã hội thoại hiện có | Liệt kê mã |
| `findByConversationId(id)` | Một mã hội thoại | Danh sách `Message` của mã đó | Xem lịch sử lưu trong repository |
| `saveAll(id, messages)` | Một mã và danh sách thông điệp | Lưu danh sách theo hợp đồng repository | Tầng lưu trữ dùng khi cập nhật bộ nhớ |
| `deleteByConversationId(id)` | Một mã hội thoại | Xóa dữ liệu liên quan tới mã đó trong repository | Dọn dữ liệu một cuộc hội thoại |

**Không nhầm `findConversationIds()` với `ChatMemory.get(conversationId)`.** Phương thức `get` nhận một ID và trả các message của đúng cuộc hội thoại ấy. Trong khi đó, `findConversationIds()` không nhận ID và trả **các định danh** từ phạm vi kho mà repository đang trỏ tới.

### 3.1. Điều gì có và không có trong kết quả?

Ví dụ:

~~~text
findConversationIds()
    -> ["java-basic-01", "memory-lab-03", "spring-ai-02"]
~~~

Kết quả là các **chuỗi định danh**, không phải `Message`, nội dung prompt hay thông tin người dùng. Chỉ từ danh sách mã, không thể kết luận cuộc hội thoại thuộc về ai, có bao nhiêu lượt, được tạo lúc nào, có còn hoạt động hay đã bị cắt lịch sử.

Về **thứ tự**, không nên viết logic phụ thuộc thứ tự mặc định do repository trả về. Triển khai trong RAM và JDBC có thể duyệt dữ liệu theo cách khác nhau; nếu cần kết quả xác định trong kiểm thử, hãy **sắp xếp ở phía ứng dụng**. Nếu repository hiện chưa có hội thoại nào, danh sách kỳ vọng là rỗng.

Không nên mặc nhiên xem các mã tìm được là mọi cuộc hội thoại từng tồn tại trong ứng dụng: đây chỉ là **những mã có dữ liệu trong repository được truy vấn ở thời điểm đọc**.

## 4. Luồng dữ liệu từ ChatClient tới repository

~~~mermaid
flowchart TD
    U["Người dùng gửi câu hỏi + conversationId"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A <-->|"get/add"| M["ChatMemory<br/>ví dụ MessageWindowChatMemory"]
    M <-->|"saveAll / findByConversationId"| R["ChatMemoryRepository"]
    O["Thao tác quản trị được phân quyền"] -->|"findConversationIds()"| R
    R -->|"Danh sách ID"| O
    A --> L["ChatModel"]
    L --> A
    A --> C
~~~

Trong quy trình hội thoại, Advisor dùng ChatMemory để lấy các thông điệp cần đưa vào prompt và lưu cập nhật tương ứng. **Việc gọi `findConversationIds()` là thao tác đọc ở tầng repository**, không phải một lần gọi mô hình. Vì vậy, nếu chỉ liệt kê mã, bạn không cần tiêu thụ token hay gọi API của nhà cung cấp AI.

Repository có thể lưu trong RAM hoặc cơ sở dữ liệu. Với JDBC, nhiều instance ứng dụng có thể dùng chung một kho; với RAM, mỗi tiến trình giữ dữ liệu riêng. Cùng một phương thức `findConversationIds()` có thể cho kết quả khác nhau giữa hai cấu hình vì phạm vi dữ liệu và vòng đời khác nhau.

## 5. Thực hành với InMemoryChatMemoryRepository

Ví dụ nhỏ sau **không cần ChatModel hoặc API key**. Mục tiêu là quan sát rõ mã được tạo thông qua việc ghi thông điệp, sau đó lấy danh sách mã từ repository.

### 5.1. Tạo bộ nhớ và thêm hai cuộc hội thoại

Đoạn code minh họa theo API Spring AI 1.x:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

public class ConversationIdsDemo {

    public static void main(String[] args) {
        ChatMemoryRepository repository =
                new InMemoryChatMemoryRepository();

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();

        memory.add("java-basic-01", List.of(
                new UserMessage("Interface trong Java là gì?"),
                new AssistantMessage(
                        "Interface mô tả một hợp đồng cho các lớp triển khai.")
        ));

        memory.add("spring-ai-02", List.of(
                new UserMessage("ChatMemory lưu những gì?"),
                new AssistantMessage(
                        "ChatMemory quản lý các thông điệp theo conversation ID.")
        ));

        List<String> ids = repository.findConversationIds();
        ids.stream().sorted().forEach(System.out::println);
    }
}
~~~

Kết quả kỳ vọng sau khi **sắp xếp**:

~~~text
java-basic-01
spring-ai-02
~~~

Để hiểu đúng bài:

1. `InMemoryChatMemoryRepository` thực sự giữ dữ liệu của các mã trong bộ nhớ tiến trình Java.
2. `MessageWindowChatMemory` nhận cùng repository và thực hiện chính sách cửa sổ.
3. `memory.add(...)` cung cấp thông điệp cho từng conversation ID. Repository được cập nhật thông qua cơ chế của ChatMemory.
4. `repository.findConversationIds()` đọc các mã đã có trong chính repository đó.
5. `sorted()` chỉ phục vụ hiển thị ổn định; **không làm thay đổi** thứ tự lưu của repository.

Nếu bạn vô tình tạo hai đối tượng `InMemoryChatMemoryRepository` khác nhau, rồi ghi vào đối tượng thứ nhất nhưng gọi `findConversationIds()` trên đối tượng thứ hai, kết quả không thể hiện dữ liệu đã ghi. Đây là nguyên nhân phổ biến của hiện tượng “đã chat nhưng danh sách ID rỗng” khi ứng dụng tự khởi tạo repository ở nhiều chỗ.

### 5.2. Thêm lượt mới vào conversation đã có

~~~java
memory.add("java-basic-01", List.of(
        new UserMessage("Hãy cho một ví dụ về interface."),
        new AssistantMessage("Ví dụ: interface Runnable { void run(); }")
));

List<String> ids = repository.findConversationIds();
ids.stream().sorted().forEach(System.out::println);
~~~

Số **message** trong `java-basic-01` tăng lên, nhưng ứng dụng vẫn đang thao tác với **cùng một mã hội thoại**. `findConversationIds()` phục vụ việc lấy danh mục ID; nó không tạo một mã mới cho từng lượt hỏi–đáp.

Để xem nội dung thực tế của cuộc hội thoại đó, dùng một phương thức khác:

~~~java
int messageCount =
        repository.findByConversationId("java-basic-01").size();

System.out.println("So message: " + messageCount);
~~~

Không nên dùng `findConversationIds()` rồi tải toàn bộ nội dung từng mã chỉ để xây dựng một trang “Cuộc hội thoại của tôi”. Cách đó có thể tốn nhiều truy vấn và dễ tạo lỗi phân quyền nếu không kiểm soát quyền sở hữu từng ID.

### 5.3. Xóa cuộc hội thoại và đọc danh sách lại

~~~java
memory.clear("spring-ai-02");

repository.findConversationIds()
        .stream()
        .sorted()
        .forEach(System.out::println);
~~~

Với repository trong RAM của ví dụ, kết quả mong đợi sau khi xóa là:

~~~text
java-basic-01
~~~

`ChatMemory.clear(conversationId)` xóa lịch sử mà ChatMemory đang quản lý cho ID đó; thao tác tương ứng ở repository là xóa các thông điệp của conversation. Điều này **không đồng nghĩa** mọi dữ liệu khác về conversation trong hệ thống đều biến mất: bản ghi metadata, bản sao lưu, log, dữ liệu audit hoặc chỉ mục Vector Store (nếu có) cần quy trình xóa riêng.

**Thứ tự quan sát:** nếu dữ liệu được cập nhật đồng thời, danh sách đọc ngay sau thao tác có thể thay đổi vì một request khác đã ghi thêm message. Với bài demo một luồng, kết quả dễ dự đoán hơn.

## 6. Phân biệt liệt kê mã với các thao tác gần nhau

| Nhu cầu | API/cơ chế phù hợp | Điểm cần nhớ |
|---|---|---|
| Liệt kê mã hiện có trong một kho memory | `ChatMemoryRepository.findConversationIds()` | Danh sách toàn cục của repository, không tự lọc theo user |
| Lấy các message của một ID | `ChatMemory.get(id)` hoặc `repository.findByConversationId(id)` | Phải kiểm tra quyền với ID trước khi đọc |
| Ghi thêm message trong logic hội thoại | `ChatMemory.add(id, messages)` | Tuân theo chính sách bộ nhớ của triển khai đã chọn |
| Xóa lịch sử hoạt động của một ID | `ChatMemory.clear(id)` | Chỉ xóa dữ liệu thuộc kho memory tương ứng |
| Hiển thị các cuộc hội thoại của một người dùng | Danh mục conversation ở tầng nghiệp vụ có lọc tenant/user | Cần metadata, sắp xếp, phân trang và quyền sở hữu |
| Tìm lại tài liệu hoặc ghi chú liên quan theo ngữ nghĩa | Vector Store + bộ lọc dữ liệu | Truy xuất theo độ tương đồng, không thay thế danh mục ID |
| Lưu toàn bộ transcript và lịch sử thao tác lâu dài | Kho transcript/audit được thiết kế riêng | Không phụ thuộc vào cửa sổ ngữ cảnh hiện tại |

Đặc biệt, khi dùng **MessageWindowChatMemory**, repository có thể chỉ lưu những message còn lại trong cửa sổ hữu hạn. Nếu message cũ đã bị loại, gọi `findConversationIds()` cũng không đưa chúng trở lại. Với mục đích lưu toàn bộ lịch sử để người dùng tải về, ứng dụng cần một kho transcript có chính sách retention riêng.

## 7. Đưa findConversationIds vào ứng dụng Spring Boot

Một cách tổ chức hợp lý là khai báo các thành phần memory qua Spring Bean, sau đó tiêm đúng repository vào dịch vụ nội bộ. Ví dụ:

### 7.1. Cấu hình repository và memory

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatMemoryConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }
}
~~~

Cả thao tác chat và thao tác liệt kê mã cần dùng **cùng repository bean**, nếu mục tiêu là quan sát cùng một tập dữ liệu. Không tạo repository mới trong mỗi request.

Trong ứng dụng triển khai thực tế có nhiều instance hoặc cần tồn tại dữ liệu sau khi khởi động lại, bạn có thể thay repository trong RAM bằng triển khai bền vững như JDBC phù hợp với Spring AI version và cơ sở dữ liệu. Khi đó, cần thiết lập datasource, schema, quyền truy cập DB và vòng đời migration. Không khai báo bean RAM trùng với bean JDBC được auto-configuration tạo ra.

### 7.2. Dịch vụ liệt kê cho mục đích quản trị

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.stereotype.Service;

@Service
public class MemoryInventoryService {

    private final ChatMemoryRepository repository;

    public MemoryInventoryService(ChatMemoryRepository repository) {
        this.repository = repository;
    }

    // Chỉ gọi từ luồng quản trị nội bộ đã được phân quyền.
    public List<String> findAllConversationIds() {
        return repository.findConversationIds()
                .stream()
                .sorted()
                .toList();
    }
}
~~~

Ở đây, `findAllConversationIds()` chỉ là **lớp bao cho thao tác quản trị nội bộ**. Nó không tự thực hiện xác thực/phân quyền. Muốn cung cấp một endpoint quản trị, cần thêm kiểm tra quyền trên phía máy chủ, nhật ký truy cập có kiểm soát và giới hạn tải. Không lấy việc đặt tên lớp là “Inventory” hay “Admin” làm biện pháp bảo vệ.

### 7.3. Kết hợp với ChatClient mà không làm lẫn trách nhiệm

Trong luồng chat, bạn có thể nối `ChatMemory` với ChatClient bằng `MessageChatMemoryAdvisor`:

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

Lúc này, **Advisor** sử dụng ChatMemory khi xử lý yêu cầu hội thoại. **MemoryInventoryService** dùng ChatMemoryRepository để liệt kê mã. Hai luồng có thể dùng chung kho dữ liệu, nhưng một luồng phục vụ hội thoại và luồng kia phục vụ việc kiểm kê; không cần gọi mô hình để kiểm kê.

Nếu ứng dụng có nhiều ChatModel hoặc nhiều ChatMemoryRepository bean, hãy cấu hình chính xác bean được tiêm vào từng thành phần. Việc có nhiều nhà cung cấp mô hình không tự động đồng nghĩa với việc cần nhiều kho memory; đó là lựa chọn kiến trúc theo phạm vi dữ liệu và quyền truy cập.

## 8. Vì sao không dùng danh sách ID thô cho màn hình “Hội thoại của tôi”?

Giả sử một dịch vụ chứa hội thoại của hàng nghìn người dùng. Nếu API của ứng dụng đơn giản trả `repository.findConversationIds()`, bất kỳ người gọi nào được phép truy cập endpoint có thể nhìn thấy mã của nhiều người khác. **ID không phải token cấp quyền** và đôi khi chính ID chứa thông tin có thể suy đoán.

Thay vì đó, ứng dụng thường cần một thực thể nghiệp vụ như:

~~~text
Conversation
------------
conversation_id
tenant_id
owner_user_id
title
created_at
updated_at
state
~~~

Đây là **schema gợi ý của ứng dụng**, không phải bảng do `ChatMemoryRepository` tự bảo đảm có sẵn.

### 8.1. Lọc theo tenant và chủ sở hữu ở tầng dữ liệu

Ví dụ một truy vấn dành cho màn hình danh sách của người dùng:

~~~sql
SELECT conversation_id, title, updated_at
FROM conversation
WHERE tenant_id = :tenantId
  AND owner_user_id = :userId
ORDER BY updated_at DESC, conversation_id DESC
LIMIT :pageSize;
~~~

`tenantId` và `userId` phải lấy từ **ngữ cảnh xác thực đáng tin cậy trên máy chủ**. Không cho client tùy ý truyền một `userId` khác rồi truy vấn toàn bộ lịch sử của người đó.

Truy vấn ví dụ chỉ minh họa một trang đầu; sản phẩm có nhiều dữ liệu cần bổ sung cơ chế phân trang có thể tiếp tục được, chẳng hạn cursor dựa trên cặp `(updated_at, conversation_id)`, và chỉ mục tương ứng. Danh mục này có thể lưu cả tiêu đề, mốc thời gian, trạng thái mà `findConversationIds()` không trả về.

**Trước khi đọc nội dung bằng `memory.get(id)` hoặc `repository.findByConversationId(id)`, phải kiểm tra ID đó thuộc người dùng/tenant hiện tại**. Việc lọc danh sách thôi chưa đủ để bảo vệ một endpoint đọc nội dung theo ID.

### 8.2. Nếu cần đối chiếu dữ liệu thì sao?

Một tác vụ quản trị có quyền phù hợp có thể:

1. Lấy mã đang tồn tại trong `ChatMemoryRepository`.
2. So sánh với các ID hợp lệ trong danh mục nghiệp vụ.
3. Ghi nhận các mã bị lệch để điều tra, thay vì tự động xóa khi chưa hiểu nguyên nhân.
4. Xác minh các request đồng thời, lịch trình dọn dữ liệu hoặc lỗi kết nối trước khi kết luận có dữ liệu mồ côi.

Lưu ý sự khác biệt về **vòng đời dữ liệu**: danh mục nghiệp vụ có thể giữ metadata của hội thoại đã đóng, trong khi repository chỉ duy trì lịch sử ngữ cảnh hiện còn. Không phải mọi khác biệt giữa hai tập ID đều là lỗi.

## 9. Hiệu năng, độ lớn danh sách và tính nhất quán

`findConversationIds()` là giao diện **trả danh sách mã**, không cung cấp trực tiếp tham số `page`, `limit`, `userId` hoặc bộ lọc ngày. Với kho lớn, gọi toàn bộ danh sách có thể làm tăng thời gian đọc, lưu lượng DB, bộ nhớ JVM và khả năng tải dữ liệu nhiều hơn mức cần thiết.

| Tình huống | Tác động | Khuyến nghị |
|---|---|---|
| Chỉ vài ID trong RAM | Dễ kiểm tra, chi phí nhỏ | Dùng trong demo và test |
| Nhiều ID trên DB chung | Có thể phải đọc nhiều bản ghi, tốn tài nguyên | Không gọi thường xuyên trên đường xử lý HTTP chính |
| Màn hình danh sách người dùng | Cần sắp xếp theo thời gian, phân trang, quyền sở hữu | Dùng truy vấn danh mục nghiệp vụ đã lọc |
| Nhiều instance ứng dụng | RAM của từng instance có tập ID khác nhau | Chọn repository dùng chung nếu cần lịch sử chung |
| Ghi/xóa đồng thời trong lúc liệt kê | Danh sách có thể thay đổi giữa các lần đọc | Xem kết quả như ảnh chụp tại thời điểm truy vấn, tùy ngữ nghĩa nhất quán của backend |
| Tác vụ kiểm kê định kỳ | Có thể tải kho quá nhiều nếu quét liên tục | Hạn chế tần suất, ghi metric tổng hợp và theo dõi hiệu năng |

Nếu một thao tác cần **độ nhất quán tuyệt đối giữa liệt kê ID và đọc thông điệp**, hai lệnh liên tiếp không tự động có chung snapshot. Có thể một ID đã bị xóa sau khi liệt kê nhưng trước khi bạn đọc nó. Trường hợp này cần xử lý như trạng thái dữ liệu có thể thay đổi, hoặc thiết kế giao dịch/phiên bản theo khả năng của storage.

### 9.1. Cửa sổ message ảnh hưởng thế nào?

**MessageWindowChatMemory** chỉ giữ số lượng message gần theo cấu hình, ví dụ 20. Khi có nhiều lượt, nội dung cũ có thể bị loại khỏi repository mà ChatMemory quản lý. Dù vậy, nếu conversation vẫn còn thông điệp, mã của nó thường tiếp tục hiện diện trong danh sách repository.

Sau khi `clear(id)` hoặc `deleteByConversationId(id)`, triển khai repository cần xóa lịch sử tương ứng. Đối với một kho dữ liệu có cache, transaction hoặc sao chép, hãy kiểm tra hợp đồng nhất quán thực tế thay vì dựa vào việc danh sách phải thay đổi tức thì trên mọi instance.

### 9.2. Đếm ID có phải là số cuộc hội thoại của sản phẩm?

Không hoàn toàn. `findConversationIds().size()` phản ánh số mã repository hiện liệt kê, không nhất thiết bằng:

- số cuộc hội thoại đã từng tạo;
- số cuộc hội thoại còn hiển thị cho một người dùng;
- số cuộc hội thoại có hoạt động hôm nay;
- số cuộc hội thoại còn đầy đủ transcript;
- số cuộc hội thoại đã được phép truy cập theo danh tính hiện tại.

Để đo hoạt động sản phẩm, cần bảng nghiệp vụ hoặc hệ thống thống kê chuyên dụng.

## 10. Kiểm thử hành vi liệt kê

Vì hoạt động liệt kê không phụ thuộc vào kết quả sinh văn bản của mô hình, bạn có thể viết một bài kiểm thử đơn vị/integration nhỏ **không cần gọi ChatModel**.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.UserMessage;

class ConversationIdListingTest {

    @Test
    void listsConversationsAfterWritingAndDeletingMessages() {
        ChatMemoryRepository repository =
                new InMemoryChatMemoryRepository();
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(5)
                .build();

        assertThat(repository.findConversationIds()).isEmpty();

        memory.add("conv-a", List.of(new UserMessage("Xin chào A")));
        memory.add("conv-b", List.of(new UserMessage("Xin chào B")));
        memory.add("conv-a", List.of(new UserMessage("Câu tiếp theo của A")));

        assertThat(repository.findConversationIds())
                .containsExactlyInAnyOrder("conv-a", "conv-b");

        memory.clear("conv-b");

        assertThat(repository.findConversationIds())
                .containsExactly("conv-a");
    }
}
~~~

Giá trị giáo dục của test nằm ở các điểm:

- Ban đầu repository rỗng.
- Thêm message cho hai ID tạo hai conversation riêng.
- Thêm message cho một ID đã có không tạo thêm mã mới.
- Xóa một conversation không xóa conversation còn lại.
- Phép so sánh đầu tiên **không phụ thuộc thứ tự**, vì thứ tự không phải điều nên giả định từ API.

Nếu chạy test với repository JDBC, cần khởi tạo cơ sở dữ liệu, schema và cô lập dữ liệu test, đồng thời xác định chính sách dọn dẹp sau test. Không cho test sửa hoặc xóa các hội thoại thực.

## 11. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `findConversationIds()` trả danh sách rỗng | Chưa ghi message; đang đọc nhầm repository; dùng RAM vừa restart | Xác nhận bean được chia sẻ và kho đang truy cập |
| Danh sách hiển thị thứ tự khác nhau | Không có hợp đồng sắp xếp mặc định | Sắp xếp ở tầng ứng dụng hoặc truy vấn metadata có `ORDER BY` |
| Có ID nhưng không đọc được lịch sử như mong đợi | Cửa sổ cắt message cũ; dữ liệu thay đổi; thiếu quyền | Kiểm tra `findByConversationId`, chính sách cửa sổ và quyền sở hữu |
| Một ID không còn trong danh sách sau khi xóa | `clear` / `deleteByConversationId` đã dọn dữ liệu | Phân biệt xóa memory với xóa metadata/transcript |
| Hai instance liệt kê hai tập khác nhau | Mỗi instance dùng repository RAM | Dùng backend chung nếu nghiệp vụ cần |
| Endpoint làm lộ danh sách ID người khác | Trả trực tiếp danh sách toàn cục | Chặn quyền quản trị, dùng danh mục theo tenant/user |
| Gọi API chậm khi số hội thoại lớn | Phải gom toàn bộ ID vào một danh sách | Dùng truy vấn có phân trang ở tầng nghiệp vụ |
| Dữ liệu liệt kê thay đổi giữa hai lần đọc | Có ghi/xóa đồng thời | Thiết kế xử lý snapshot và race condition |
| Dùng ID để suy ra số lượt hoặc chi phí AI | ID không chứa message count/token usage | Thu thập metric chuyên biệt |

## 12. Bài thực hành

### Bài 1 — Quan sát các thao tác CRUD

Khởi tạo `InMemoryChatMemoryRepository` cùng `MessageWindowChatMemory`. Tạo ba cuộc hội thoại **conv-java**, **conv-spring** và **conv-ai** bằng `memory.add(...)`. In danh sách mã đã sắp xếp; thêm lượt thứ hai cho **conv-java**; sau đó xóa **conv-spring** rồi in lại.

**Tiêu chí đạt:** số mã lần lượt là 3, 3 và 2; hội thoại còn lại vẫn truy xuất được các message của mình.

### Bài 2 — Phân biệt hai API

Với một ID có ba message, gọi `repository.findConversationIds()` và `repository.findByConversationId(id)`. Ghi lại kiểu dữ liệu trả về, số phần tử và ý nghĩa của từng phần tử.

**Tiêu chí đạt:** giải thích được vì sao `List<String>` của mã không thể thay thế `List<Message>` của nội dung.

### Bài 3 — Thiết kế màn hình danh sách có phân quyền

Giả sử hệ thống có hai tenant A và B. Tạo lược đồ metadata chứa `conversation_id`, `tenant_id`, `owner_user_id`, `updated_at`. Viết ý tưởng truy vấn chỉ lấy hội thoại của người đang đăng nhập, có giới hạn một trang.

**Tiêu chí đạt:** tenant/user lấy từ phiên xác thực trên server, danh sách có sắp xếp và phân trang, API đọc nội dung kiểm tra lại quyền với ID.

### Bài 4 — Đối chiếu sau khi chuyển repository

Trong môi trường test, so sánh hành vi `findConversationIds()` khi dùng RAM và repository JDBC. Ghi nhận trước/sau restart và khi hai instance cùng ghi vào kho chung.

**Tiêu chí đạt:** phân biệt được dữ liệu theo vòng đời tiến trình với dữ liệu bền vững, và không nhầm kho memory với toàn bộ transcript.

## 13. Câu hỏi tự kiểm tra

1. `findConversationIds()` thuộc `ChatMemory` hay `ChatMemoryRepository`?
2. Giá trị trả về `List<String>` thể hiện thông tin gì và thiếu thông tin gì?
3. Vì sao không thể dùng `findConversationIds()` thay cho `findByConversationId(id)`?
4. Nếu repository trong RAM vừa khởi động lại, điều gì có thể xảy ra với danh sách ID?
5. Nếu thêm một lượt mới cho cùng ID, danh sách mã có thêm một phần tử không?
6. Vì sao cần sắp xếp rõ ràng trong test thay vì giả định thứ tự mặc định?
7. Vì sao một endpoint `GET /conversations` không nên trả trực tiếp tất cả ID từ repository?
8. Danh mục conversation nghiệp vụ cần lưu thêm trường nào để hỗ trợ “Hội thoại của tôi”?
9. Vì sao số ID trong repository không nhất thiết bằng tổng số cuộc hội thoại từng có?
10. Những rủi ro nào xuất hiện khi quét danh sách ID trên một kho rất lớn hoặc đang có nhiều thao tác đồng thời?

## 14. Tổng kết

**`ChatMemoryRepository.findConversationIds()`** là thao tác đọc danh sách mã hội thoại đang có trong **một kho bộ nhớ Spring AI**. Nó có ích để quan sát, kiểm thử và đối chiếu trạng thái repository; kết quả chỉ gồm ID, không gồm tin nhắn, metadata người dùng hay quyền sở hữu. Để lấy nội dung, dùng phương thức theo một ID; để cập nhật/xóa lịch sử, dùng thao tác phù hợp của ChatMemory hoặc repository.

Trong hệ thống thực tế, cần phân biệt danh sách ID phục vụ **quản trị nội bộ** với danh sách hội thoại phục vụ **người dùng đã xác thực**. Tầng nghiệp vụ phải cung cấp quyền sở hữu, tenant, tiêu đề, thời gian, phân trang và kiểm tra quyền trước khi đọc lịch sử. Với dữ liệu lớn hoặc nhiều instance, cũng cần xem xét hiệu năng truy vấn, vòng đời repository, tính nhất quán và chính sách lưu/xóa. Những nguyên tắc đó giúp việc truy xuất ngữ cảnh bằng ChatMemory, Advisor và các nguồn ngữ nghĩa như Vector Store diễn ra có kiểm soát.
