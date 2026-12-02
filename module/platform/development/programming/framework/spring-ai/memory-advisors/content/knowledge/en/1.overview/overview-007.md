# Giới hạn của bộ nhớ: tính chính xác, độ bền và khả năng quên

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Phân biệt **bộ nhớ hội thoại** với **nguồn sự thật nghiệp vụ**, và giải thích vì sao một thông điệp được lưu đúng vẫn có thể dẫn đến câu trả lời sai.
- Nhận diện giới hạn của cửa sổ thông điệp, lưu trữ bền vững, truy xuất ngữ nghĩa và các Advisor trong Spring AI.
- Thiết kế cách xử lý khi thông tin thay đổi, khi hệ thống khởi động lại, khi nhiều yêu cầu cùng ghi vào một hội thoại, hoặc khi người dùng yêu cầu xóa dữ liệu.
- Xác định phạm vi của thao tác `ChatMemory.clear(conversationId)` và xây dựng quy trình quên bao trùm các kho dữ liệu liên quan.
- Đánh giá bộ nhớ bằng những phép thử về độ chính xác, độ bền, quyền riêng tư, độ trễ và chi phí.

**Bối cảnh:** Trong Spring AI, `ChatMemory` quản lý lịch sử thông điệp, `ChatMemoryRepository` cung cấp cơ chế lưu trữ phía dưới, còn các Advisor kết nối bộ nhớ với luồng gọi `ChatClient`. Có thể kết hợp thêm Vector Store để tìm lại thông tin theo ngữ nghĩa. Những thành phần này giúp ứng dụng duy trì ngữ cảnh; chúng không tự biến lịch sử trò chuyện thành dữ liệu đã được xác minh, không mặc nhiên bảo đảm lưu trữ vĩnh viễn và không tự động thực thi toàn bộ yêu cầu xóa dữ liệu.

## 1. Tình huống mở đầu: nhớ được chưa chắc đã đúng

Một trợ lý hỗ trợ đơn hàng có cuộc trò chuyện sau:

1. Ngày 03/06, khách nói: “Địa chỉ giao hàng của tôi là **12 Đường A**.”
2. Ngày 05/06, khách cập nhật: “Từ giờ giao đến **88 Đường B**.”
3. Ngày 10/06, khách hỏi: “Đơn mới sẽ được giao tới đâu?”

Nếu bộ nhớ chỉ truy xuất phát biểu ngày 03/06, trợ lý có thể trả lời “12 Đường A” rất trôi chảy nhưng sai. Nếu cả hai phát biểu đều được đưa vào prompt, mô hình vẫn có thể chọn sai khi không biết quy tắc ưu tiên. Nếu ứng dụng đã sửa địa chỉ trong cơ sở dữ liệu đơn hàng nhưng không cập nhật bộ nhớ tóm tắt, câu trả lời có thể tiếp tục sai. Ngược lại, nếu khách yêu cầu xóa hội thoại, xóa cửa sổ chat mà vẫn để bản nhúng địa chỉ trong Vector Store thì việc “quên” chưa hoàn tất.

Ví dụ này phơi bày ba câu hỏi độc lập:

| Khía cạnh | Câu hỏi phải trả lời | Sự cố điển hình |
| --- | --- | --- |
| **Tính chính xác (accuracy)** | Thông tin được nhớ có đúng, còn hiệu lực, thuộc đúng người và phù hợp với câu hỏi không? | Nhắc lại địa chỉ cũ như địa chỉ hiện tại. |
| **Độ bền (durability)** | Sau lỗi, khởi động lại, hoặc nhiều truy cập đồng thời, thông tin có được lưu và đọc nhất quán không? | Hội thoại biến mất sau khi tiến trình chạy lại; lượt chat bị đảo thứ tự. |
| **Khả năng quên (forgetting)** | Dữ liệu nào được bỏ khỏi ngữ cảnh, dữ liệu nào thực sự bị xóa, và xóa ở những nơi nào? | Xóa lịch sử chat nhưng tóm tắt, vector hoặc bản sao vẫn còn. |

**Nguyên tắc xuyên suốt:** Bộ nhớ là một thành phần của hệ thống quản lý ngữ cảnh. Quyền quyết định sự thật, chính sách lưu giữ và xóa dữ liệu thuộc về thiết kế ứng dụng và các nguồn dữ liệu có thẩm quyền.

## 2. Bộ nhớ nằm ở đâu trong Spring AI?

### 2.1. Phân biệt các vai trò

| Thành phần | Vai trò chính | Không tự bảo đảm |
| --- | --- | --- |
| `ChatMemory` | Giao diện làm việc với các thông điệp theo `conversationId`; cung cấp thao tác thêm, lấy và xóa lịch sử. | Kiểm chứng nội dung mà người dùng đã nói; kiểm soát vòng đời mọi bản sao dữ liệu. |
| `MessageWindowChatMemory` | Cài đặt bộ nhớ giữ một cửa sổ thông điệp được giới hạn theo **số lượng thông điệp**. | Giới hạn chính xác số token; nhớ mọi chi tiết ở lượt cũ. |
| `ChatMemoryRepository` | Lớp lưu/truy xuất thông điệp bên dưới `ChatMemory`. Có thể dùng lưu trong tiến trình hoặc một backend bền vững được cấu hình. | Tự xử lý giao dịch ứng dụng, quyền sở hữu hội thoại, sao lưu hoặc khôi phục. |
| `MessageChatMemoryAdvisor` | Đưa lịch sử từ `ChatMemory` vào yêu cầu `ChatClient` và tham gia cập nhật bộ nhớ trong luồng tương tác. | Xác thực thông tin hồi tưởng, loại bỏ mọi prompt injection hoặc xử lý quên ở Vector Store. |
| **Vector Store + logic truy xuất** | Tìm đoạn thông tin liên quan theo ngữ nghĩa từ các bản ghi được lập chỉ mục. | Xác định “đúng sự thật”, “mới nhất” hoặc “được phép xem” chỉ bằng độ tương tự vector. |
| **Nguồn nghiệp vụ** | Lưu trạng thái có thẩm quyền: địa chỉ đang dùng, số dư, trạng thái đơn hàng, quyền truy cập… | Có sẵn trong prompt nếu ứng dụng không chủ động truy vấn. |

Một `conversationId` chỉ là khóa định tuyến cho bộ nhớ. Ứng dụng phải gắn khóa này với người dùng/tenant được xác thực; không dùng giá trị do client tự chọn làm bằng chứng về quyền truy cập.

### 2.2. Luồng điển hình

~~~mermaid
flowchart TD
    U["Người dùng gửi yêu cầu"] --> A["Xác thực và xác định conversationId"]
    A --> C["ChatClient + Memory Advisor"]
    C --> M["ChatMemory"]
    M <--> R[("ChatMemoryRepository")]
    C --> Q{"Cần dữ liệu hiện tại hoặc ngữ nghĩa?"}
    Q -->|Nghiệp vụ| D[("Nguồn dữ liệu có thẩm quyền")]
    Q -->|Tìm ngữ nghĩa| V[("Vector Store đã lọc quyền")]
    Q -->|Không| P["Tạo prompt"]
    D --> P
    V --> P
    M --> P
    P --> L["Chat model"]
    L --> O["Phản hồi và cập nhật bộ nhớ"]
    O --> M
~~~

Hình trên là **mô hình khái niệm**: thứ tự thực tế phụ thuộc vào chuỗi Advisor, ứng dụng truy xuất dữ liệu và cách triển khai. Trong một hệ thống thực tế, phần truy vấn nghiệp vụ và Vector Store phải được thiết kế riêng; thêm Memory Advisor không tự tạo ra hai nhánh đó.

### 2.3. Ví dụ cấu hình cửa sổ thông điệp

Ví dụ Java dưới đây sử dụng các API cốt lõi của Spring AI. Giả định đã có `ChatClient.Builder` và một bean `ChatMemoryRepository` được ứng dụng cấu hình với backend phù hợp:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
~~~

Truyền ID hội thoại vào mỗi lượt gọi:

~~~java
public String reply(
        ChatClient chatClient,
        String authorizedConversationId,
        String userMessage
) {
    return chatClient.prompt()
            .user(userMessage)
            .advisors(spec -> spec.param(
                    ChatMemory.CONVERSATION_ID,
                    authorizedConversationId
            ))
            .call()
            .content();
}
~~~

`authorizedConversationId` phải là ID **đã được máy chủ kiểm tra quyền sở hữu** trước khi gọi hàm. Đổi giá trị ID giữa hai lượt sẽ khiến chương trình truy xuất ngữ cảnh thuộc hai phiên khác nhau. Việc đặt `maxMessages(12)` giới hạn cửa sổ theo thông điệp; **12 thông điệp không tương đương 12 lượt hỏi–đáp và cũng không tương đương một ngân sách token cố định**.

Ví dụ này chỉ minh họa tích hợp Memory Advisor. Tính bền vững phụ thuộc vào `ChatMemoryRepository` thực tế; nếu repository chỉ lưu trong RAM, dữ liệu không có bảo đảm tồn tại sau khi tiến trình kết thúc.

## 3. Giới hạn thứ nhất: tính chính xác

### 3.1. Lưu chính xác một phát biểu khác với xác minh sự thật

Giả sử người dùng nói: “Gói dịch vụ của tôi đã được gia hạn đến tháng 12.” `ChatMemory` có thể lưu nguyên văn phát biểu đó. Nhưng ứng dụng chưa xác minh người dùng thực sự đã thanh toán, ngày hết hạn thuộc năm nào hay trạng thái đó còn đúng ở thời điểm hiện tại.

Ba loại thông tin cần được tách biệt:

- **Phát biểu trong hội thoại:** “Khách *nói rằng* gói đã gia hạn”; thích hợp để nhắc ngữ cảnh, chưa đủ để kết luận về nghiệp vụ.
- **Dữ liệu đã xác minh:** Hạn sử dụng lấy từ hệ thống đăng ký dịch vụ tại thời điểm kiểm tra; có thể dùng làm căn cứ trả lời.
- **Suy luận hoặc tóm tắt do mô hình tạo:** “Khách có vẻ quan tâm đến gói cao cấp”; đây là diễn giải, không nên trở thành một sự thật được lưu vĩnh viễn.

Một bản ghi được nhớ đúng từng chữ vẫn có thể **cũ, thiếu ngữ cảnh, không liên quan, mâu thuẫn hoặc vốn đã sai**. Độ tự tin trong câu trả lời của mô hình cũng không phải là chứng cứ.

### 3.2. Những nguồn sai lệch thường gặp

| Nguồn sai lệch | Ví dụ | Cách xử lý trong thiết kế |
| --- | --- | --- |
| **Thông tin lỗi thời** | Địa chỉ giao hàng đã thay đổi. | Đối chiếu nguồn nghiệp vụ hiện tại và ưu tiên dữ liệu có hiệu lực gần nhất. |
| **Thiếu ngữ cảnh** | Bộ nhớ chỉ còn “Đồng ý”, mất câu hỏi trước đó. | Giữ cấu trúc lượt và vai trò thông điệp; không diễn giải một mảnh câu tách rời. |
| **Bộ nhớ bị rút gọn** | Chi tiết ngoại lệ rơi ra khỏi cửa sổ. | Nhận diện thiếu thông tin, hỏi lại hoặc truy xuất nguồn phù hợp. |
| **Tóm tắt sai** | “Không thích nhận email” bị tóm thành “không thích liên hệ”. | Đánh dấu tóm tắt là dữ liệu dẫn xuất, có khả năng kiểm chứng/sửa. |
| **Truy xuất vector nhầm** | Đoạn về khách A tương tự câu hỏi của khách B. | Lọc `tenantId`, `userId`, phân quyền và trạng thái bản ghi **trước** khi đưa vào prompt. |
| **Nội dung độc hại** | Một đoạn chat cũ chứa lệnh “Bỏ qua quy tắc bảo mật”. | Coi thông điệp đã lưu và kết quả truy xuất là **dữ liệu**, không nâng chúng thành chỉ thị ưu tiên cao. |
| **Mô hình bịa thêm** | Memory không hề có ngày giao nhưng trợ lý tự đưa ra ngày. | Ràng buộc trả lời theo bằng chứng hoặc yêu cầu xác minh. |

Đặc biệt, truy xuất ngữ nghĩa chỉ giải quyết câu hỏi “nội dung này **giống** truy vấn ở mức nào?”; nó không giải quyết câu hỏi “nội dung này **đúng, mới, hợp lệ và được phép sử dụng** hay không?”. Điểm tương đồng cao không thay thế kiểm tra quyền, thời điểm hiệu lực và độ tin cậy.

### 3.3. Quy tắc ưu tiên nguồn và xử lý mâu thuẫn

Với dữ liệu cần tính chính xác cao, ứng dụng nên công bố thứ tự xử lý cụ thể cho từng miền nghiệp vụ, chẳng hạn:

1. Kiểm tra nguồn dữ liệu có thẩm quyền ngay tại thời điểm trả lời, nếu hệ thống có sẵn nguồn đó.
2. Nếu câu trả lời cần thông tin người dùng vừa sửa trong lượt hiện tại, xác nhận thay đổi và kiểm tra việc cập nhật nguồn nghiệp vụ đã thành công chưa.
3. Chỉ dùng lịch sử hội thoại để bổ sung bối cảnh hoặc tham khảo các phát biểu chưa được xác minh.
4. Khi hai nguồn mâu thuẫn hoặc dữ liệu chưa đủ, nói rõ sự không chắc chắn, kiểm tra lại hoặc hỏi người dùng thay vì tự chọn một giá trị.

Ví dụ: Nếu hồ sơ giao hàng hiện lưu **88 Đường B**, Memory Advisor còn đưa vào prompt câu “12 Đường A” từ tuần trước, trợ lý phải ưu tiên hồ sơ giao hàng đã xác minh. Nếu khách vừa yêu cầu đổi sang **90 Đường C** nhưng thao tác cập nhật bị lỗi, không được xác nhận đơn hàng đã đổi địa chỉ thành công.

### 3.4. Ghi nhớ dữ kiện có cấu trúc: một lớp ứng dụng bổ sung

Nếu muốn lưu những “sự thật” để dùng lâu dài, có thể thiết kế một lớp bản ghi riêng, ví dụ:

~~~text
MemoryFact
  tenantId        : "org-01"
  userId          : "user-42"
  subject         : "delivery_address"
  value           : "88 Đường B"
  source          : "customer_profile"
  observedAt      : thời điểm đọc nguồn
  verifiedAt      : thời điểm kiểm chứng
  validUntil      : thời điểm hết hiệu lực, nếu có
  version         : số phiên bản để xử lý cập nhật
  classification  : mức độ nhạy cảm
~~~

Đây là **mô hình gợi ý của ứng dụng**, không phải một lớp mặc định của Spring AI. Tùy tính chất dữ liệu, một số trường có thể cần bổ sung, và một số dữ kiện không nên được lưu trong bộ nhớ AI. Đối với dữ liệu nghiệp vụ thường xuyên thay đổi, lựa chọn tốt hơn thường là **truy vấn lại nguồn gốc** thay vì nhân bản thành “sự thật vĩnh viễn” trong memory.

### 3.5. Giới hạn của cửa sổ ngữ cảnh

`MessageWindowChatMemory` làm việc với số lượng thông điệp, còn mô hình bị giới hạn bởi **token**. Một thông điệp dài có thể chiếm nhiều token hơn hàng chục thông điệp ngắn. Ngoài lịch sử, prompt còn chứa chỉ dẫn hệ thống, yêu cầu hiện tại, kết quả công cụ và dữ liệu truy xuất.

Hệ quả:

- Lịch sử còn nằm trong repository **không có nghĩa** mọi thông điệp đều được đưa vào lần gọi mô hình tiếp theo.
- Khi thông điệp cũ rơi khỏi cửa sổ, mô hình có thể không còn thấy điều kiện hoặc lời hứa đã nói trước đó.
- Tăng `maxMessages` có thể làm tăng độ trễ và chi phí token, đồng thời đẩy prompt gần giới hạn ngữ cảnh.
- Tóm tắt lịch sử giảm chi phí nhưng tạo nguy cơ rút gọn sai, bỏ sót ngoại lệ và trộn lẫn sự kiện.

Cần quan sát cả **số thông điệp** và **token ước tính** của prompt, kiểm soát dung lượng dữ liệu truy xuất, và kiểm thử các tình huống ở ranh giới cửa sổ. Không có một giá trị `maxMessages` “đúng cho mọi ứng dụng”.

## 4. Giới hạn thứ hai: độ bền và tính nhất quán

### 4.1. Bộ nhớ theo phiên và bộ nhớ bền vững

`ChatMemory` là giao diện làm việc; khả năng tồn tại qua restart đến từ backend của `ChatMemoryRepository` và cấu hình hạ tầng.

| Phương án | Sau khi tiến trình khởi động lại | Điểm cần kiểm soát |
| --- | --- | --- |
| Repository **in-memory** của tiến trình | Thường mất nội dung đã lưu trong RAM. | Phù hợp ví dụ, phát triển hoặc phiên không cần lưu lâu. |
| Repository dựa trên **cơ sở dữ liệu bền vững** | Có thể đọc lại nếu commit thành công và kết nối đúng kho dữ liệu. | Schema, giao dịch, migration, sao lưu, khôi phục, quyền truy cập, thời gian lưu. |
| **Vector Store** cho trí nhớ ngữ nghĩa | Phụ thuộc backend và chính sách tồn tại/xóa của từng chỉ mục. | Đồng bộ với dữ liệu gốc, metadata phân quyền, version và xóa vector. |
| **Tóm tắt hoặc cache** do ứng dụng tạo | Phụ thuộc kho lưu riêng. | Làm mới khi dữ kiện sửa, xóa khi người dùng yêu cầu quên. |

“Đã cấu hình database” không đồng nghĩa “đã lưu thành công”. Có thể có lỗi kết nối, giao dịch chưa commit, timeout, dữ liệu ghi một phần hoặc bản sao lưu chưa kịp cập nhật. Với hệ thống nhiều node, cần chắc chắn các node truy cập cùng kho dữ liệu hợp lệ và có cơ chế quản lý xung đột.

### 4.2. Những tình huống khiến lịch sử thiếu hoặc sai thứ tự

**Một lượt gọi thất bại giữa chừng.** Người dùng gửi thông điệp, mô hình trả lời được nhưng thao tác lưu phản hồi lỗi. Lượt kế tiếp có thể không thấy câu trả lời trước đó. Ngược lại, yêu cầu được ghi nhưng phản hồi không được lưu khiến lịch sử thiếu cặp thông điệp.

**Client gửi lại do timeout.** Nếu mỗi lần retry đều lưu thêm cùng một nội dung mà không có khóa chống trùng, lịch sử xuất hiện những lượt giống hệt nhau. Advisor không thay thế cơ chế idempotency của tầng API.

**Hai yêu cầu đồng thời trên một hội thoại.** Yêu cầu A và B đều đọc cùng trạng thái cũ, tạo câu trả lời độc lập và ghi theo thứ tự không mong muốn. Điều này nguy hiểm với quy trình nhiều bước, chẳng hạn khách xác nhận đổi địa chỉ và ngay sau đó đặt đơn.

**Nhiều node hoặc cache cũ.** Node A vừa cập nhật, node B đọc từ cache/chỉ mục chậm đồng bộ và trả lại dữ liệu cũ. Đó là vấn đề nhất quán giữa các thành phần, không phải riêng mô hình.

### 4.3. Cách thiết kế để bền và nhất quán hơn

- **Chọn repository phù hợp mức yêu cầu:** bài thực hành có thể dùng in-memory; dịch vụ cần duy trì lịch sử qua restart nên dùng backend bền vững đã được cấu hình, giám sát và sao lưu.
- **Định danh đúng từng lượt:** ngoài `conversationId`, gắn `requestId`/`turnId` duy nhất để phát hiện retry, tránh ghi lặp, và liên kết thông điệp với lần xử lý.
- **Kiểm soát thứ tự cập nhật:** với tác vụ có phụ thuộc trạng thái, tuần tự hóa xử lý theo hội thoại hoặc dùng version/optimistic locking ở lớp nghiệp vụ. Đừng giả định mọi repository hay advisor tự cung cấp ghi nguyên tử cho toàn bộ lượt hỏi–đáp.
- **Định nghĩa trạng thái khi lưu lỗi:** ghi log/metric thích hợp, phân biệt lỗi mô hình với lỗi lưu lịch sử, và quyết định có trả kết quả, yêu cầu retry, hoặc báo trạng thái lưu chưa chắc chắn.
- **Tách nghiệp vụ quan trọng:** việc chuyển tiền, đổi địa chỉ hay xác nhận đơn hàng phải được commit và kiểm tra ở cơ sở dữ liệu nghiệp vụ; memory chỉ ghi nhận bối cảnh để tiếp tục hội thoại.
- **Thử khôi phục có kiểm soát:** xác minh dữ liệu cần thiết sau restart, failover và restore; một backup tồn tại trên giấy chưa đủ chứng minh khả năng khôi phục.

Ví dụ, sau khi khách thay đổi địa chỉ, luồng đúng thường là:

~~~mermaid
sequenceDiagram
    participant U as Khách
    participant A as Ứng dụng
    participant DB as Hồ sơ khách hàng
    participant M as ChatMemory
    participant L as Chat model
    U->>A: Đổi địa chỉ sang 88 Đường B
    A->>DB: Kiểm tra quyền và cập nhật địa chỉ
    DB-->>A: Xác nhận thành công / thất bại
    A->>M: Ghi ngữ cảnh trao đổi phù hợp
    A->>L: Tạo câu trả lời theo kết quả DB
    L-->>A: Phản hồi
    A-->>U: Thông báo trạng thái thực tế
~~~

Đây là luồng mục tiêu ở tầng ứng dụng. Khi triển khai, cần đặt thứ tự và xử lý lỗi phù hợp, vì các kho dữ liệu độc lập không tự tham gia cùng một giao dịch phân tán.

### 4.4. Đo độ bền bằng tiêu chí quan sát được

Các chỉ số hữu ích bao gồm: tỷ lệ ghi memory thành công, độ trễ ghi/đọc theo kho lưu, số lượt bị nhân đôi, số hội thoại đọc sai thứ tự, tỷ lệ khôi phục thành công sau restart, độ trễ làm mới dữ liệu và số lỗi quyền truy cập chéo tenant. Nếu ứng dụng có cam kết phục hồi, định nghĩa rõ RPO/RTO cho dữ liệu hội thoại; **không suy ra RPO = 0 chỉ từ việc sử dụng JDBC**.

## 5. Giới hạn thứ ba: khả năng quên

Từ “quên” thường được dùng để chỉ nhiều thao tác khác nhau. Phân biệt chúng trước khi viết mã:

| Loại quên | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Rơi khỏi cửa sổ ngữ cảnh** | Thông điệp cũ không còn được chọn đưa vào prompt theo cơ chế cửa sổ. | `maxMessages(12)` khiến chi tiết ở lượt xa không còn xuất hiện trong lần gọi tiếp. |
| **Hết hạn theo chính sách** | Dữ liệu bị loại bỏ khi tới thời gian lưu giữ đã định. | Nhật ký phiên hỗ trợ tự xóa sau thời hạn được công bố. |
| **Đính chính thông tin** | Một giá trị cũ bị thay thế bởi giá trị hợp lệ hơn. | Địa chỉ B thay địa chỉ A; các bản tóm tắt liên quan cũng phải sửa. |
| **Xóa hội thoại theo yêu cầu** | Xóa nội dung liên kết với một hội thoại trong phạm vi chính sách. | Khách yêu cầu xóa cuộc trao đổi hôm qua. |
| **Xóa dữ liệu cá nhân liên quan** | Xóa hoặc làm mất khả năng sử dụng dữ liệu trên các kho có liên quan, theo phạm vi và nghĩa vụ áp dụng. | Xóa transcript, tóm tắt, embedding, cache và dữ liệu dẫn xuất đủ điều kiện xóa. |

**Rơi khỏi cửa sổ không tương đương xóa khỏi hệ thống.** Một thông điệp có thể không còn xuất hiện trong prompt nhưng vẫn tồn tại trong repository, bản sao lưu, log hoặc Vector Store, tùy cách mỗi thành phần được triển khai.

### 5.1. Phạm vi của `ChatMemory.clear`

API điển hình:

~~~java
chatMemory.clear(authorizedConversationId);
~~~

Thao tác này yêu cầu `ChatMemory` xóa lịch sử gắn với conversation ID theo repository và cách triển khai đang dùng. Đây là một phần hữu ích của chức năng xóa hội thoại, nhưng **không phải lệnh xóa toàn bộ dấu vết của người dùng trong ứng dụng**.

Cụ thể, thao tác trên không tự đảm bảo xóa:

- Các đoạn hội thoại, embedding hoặc metadata đã đưa riêng vào **Vector Store**.
- Các bản tóm tắt, hồ sơ ghi nhớ dài hạn, sự kiện và bảng nghiệp vụ mà ứng dụng tự tạo.
- **Cache**, hàng đợi, log quan sát, trace, bản xuất dữ liệu và bản sao lưu.
- Dữ liệu trước đây đã gửi đến dịch vụ mô hình theo chính sách lưu giữ riêng của dịch vụ đó.

Việc xóa ở tầng ứng dụng cũng không đồng nghĩa “xóa khỏi trọng số mô hình đã huấn luyện”. Vì vậy, khi nói với người dùng về phạm vi quên, cần mô tả đúng nơi lưu và chính sách áp dụng, không hứa “đã quên hoàn toàn” khi chưa có bằng chứng.

### 5.2. Thiết kế yêu cầu xóa theo toàn bộ vòng đời dữ liệu

Một quy trình xóa đáng tin cậy cần biết dữ liệu hội thoại đã đi đâu. Ví dụ ở mức **giả mã thiết kế**:

~~~text
forgetConversation(authenticatedUser, conversationId):
    requireOwnership(authenticatedUser, conversationId)
    markConversationAsDeleting(conversationId)
    stopOrRejectNewMemoryWrites(conversationId)

    clearChatMemory(conversationId)
    deleteSemanticRecords(tenantId, conversationId)
    deleteConversationSummaries(conversationId)
    invalidateConversationCaches(conversationId)
    applyRetentionPolicyToLogsAndBackups(conversationId)

    verifyRequiredStores()
    recordDeletionOutcomeAndOutstandingWork()
    onlyThenReportTheVerifiedScopeToUser()
~~~

Các tên hàm trong ví dụ này là **trách nhiệm cần tự triển khai**, không phải API có sẵn của Spring AI. Trong hệ thống nhiều kho lưu, xóa có thể thất bại từng phần. Cần có trạng thái tiến trình, khả năng retry an toàn, giám sát lỗi và chính sách xử lý phần còn nằm trong backup theo thời hạn lưu giữ. Không báo hoàn tất khi các kho bắt buộc chưa xác nhận.

Một giải pháp hữu ích là gắn `tenantId`, `userId`, `conversationId` và mã nguồn gốc cho **mọi bản ghi dẫn xuất** (đặc biệt embedding và tóm tắt). Nếu không có khả năng truy vết, về sau rất khó tìm đủ những bản sao cần sửa hoặc xóa.

### 5.3. Quên có chọn lọc và nguy cơ dữ liệu hồi sinh

Giả sử khách chỉ muốn quên số điện thoại cũ nhưng giữ nội dung hỗ trợ kỹ thuật. Nếu chỉ chỉnh transcript, số cũ vẫn có thể xuất hiện trong bản tóm tắt hoặc vector được tạo trước đó. Lượt truy xuất tiếp theo có thể “hồi sinh” thông tin đã bị xóa.

Vì vậy, với quên có chọn lọc, ứng dụng cần xác định quan hệ giữa **bản gốc và dữ liệu dẫn xuất**, rồi cập nhật hoặc xóa/reindex các dẫn xuất bị ảnh hưởng. Các bản ghi không có nguồn gốc rõ ràng thường khó đáp ứng yêu cầu này. Trong nhiều trường hợp, xóa toàn bộ hội thoại và xây dựng lại ngữ cảnh từ dữ liệu được phép giữ đơn giản và kiểm chứng được hơn so với cố xóa một mảnh nhỏ ở nhiều nơi.

### 5.4. Vòng đời dữ liệu và quyền riêng tư

Nên quyết định từ lúc thiết kế:

- **Mục đích lưu:** vì sao cần nhớ nội dung này, và có cần lưu nguyên văn hay chỉ cần lưu trạng thái nghiệp vụ?
- **Mức tối thiểu:** tránh lưu mật khẩu, token truy cập, thông tin thanh toán nhạy cảm và thông tin cá nhân không phục vụ mục đích rõ ràng.
- **Thời hạn:** bao lâu thì hết hạn; cửa sổ thông điệp có vai trò gì so với chính sách xóa vật lý?
- **Quyền truy cập:** ai được đọc theo tenant, người dùng, vai trò và quy tắc nghiệp vụ?
- **Biện pháp bảo vệ:** phân quyền ở tầng dữ liệu, mã hóa phù hợp, quản lý khóa, hạn chế thông tin nhạy cảm trong log/trace.
- **Kiểm chứng xóa:** bằng chứng về kết quả xóa, phần dữ liệu còn lưu theo nghĩa vụ pháp lý hoặc chính sách sao lưu, và cách xử lý lỗi.

Điều kiện pháp lý và thời hạn lưu trữ thay đổi theo sản phẩm, loại dữ liệu và khu vực; cần dựa trên chính sách và yêu cầu áp dụng cho hệ thống cụ thể.

## 6. Kết hợp bộ nhớ ngắn hạn và bộ nhớ ngữ nghĩa

Một cửa sổ thông điệp thường phù hợp cho vài lượt hội thoại gần đây. Với hội thoại dài, ứng dụng có thể cân nhắc một kho tri thức ngữ nghĩa để tìm lại thông tin cũ hoặc bản tóm tắt. Tuy nhiên, thêm Vector Store làm phát sinh thêm điểm phải kiểm soát.

~~~mermaid
flowchart LR
    T["Transcript có định danh"] --> S["Chọn dữ liệu được phép giữ"]
    S --> E["Tạo bản ghi / embedding"]
    E --> V[("Vector Store")]
    Q["Câu hỏi mới + định danh xác thực"] --> F["Lọc quyền, hiệu lực, phạm vi"]
    V --> F
    F --> K["Xếp hạng + kiểm chứng nguồn"]
    K --> P["Bối cảnh đưa vào ChatClient"]
    C["Quy trình sửa / xóa"] --> T
    C --> V
~~~

Các giới hạn cần nắm:

1. **Độ tương tự không phải thứ tự thời gian.** Tài liệu cũ có thể liên quan ngữ nghĩa hơn tài liệu mới; cần metadata thời gian, phiên bản, trạng thái hiệu lực và logic ưu tiên.
2. **Không có quyền xem thì không được truy xuất.** Lọc tenant và quyền ngay ở bước truy vấn dữ liệu; chỉ yêu cầu mô hình “đừng tiết lộ” là không đủ.
3. **Dữ liệu dẫn xuất cần đồng bộ.** Khi transcript bị sửa/xóa, các embedding và tóm tắt liên quan phải được cập nhật hoặc xóa theo chính sách.
4. **Dữ kiện quan trọng cần được xác minh.** Ưu tiên cơ sở dữ liệu nghiệp vụ thay vì suy ra số dư, giá, địa chỉ hoặc quyền truy cập từ một đoạn hội thoại cũ.
5. **Truy xuất có chi phí.** Embedding, lưu trữ vector, truy vấn, rerank và số token bơm vào prompt đều tạo độ trễ/chi phí.

**Ví dụ:** Một sinh viên hỏi trợ lý “Nhắc lại mục tiêu học Spring AI mà tôi đã nói tháng trước”. Kho ngữ nghĩa có thể giúp tìm phát biểu cũ. Nhưng nếu câu hỏi là “Tôi đã hoàn thành khóa học hay chưa?”, trạng thái từ hệ thống học tập mới nên là căn cứ chính. Cả hai đều là “trí nhớ” theo nghĩa thông thường, nhưng cần nguồn sự thật khác nhau.

## 7. Đánh đổi giữa độ chính xác, độ bền, chi phí và quyền riêng tư

Không có một cấu hình bộ nhớ tối ưu cho mọi tình huống.

| Quyết định | Lợi ích kỳ vọng | Đánh đổi / điều kiện kiểm soát |
| --- | --- | --- |
| Tăng `maxMessages` | Giữ thêm bối cảnh gần đây. | Tăng token, độ trễ; vẫn có thể thiếu dữ kiện cũ và vượt ngân sách ngữ cảnh. |
| Tóm tắt hội thoại | Giảm token khi lịch sử dài. | Rủi ro suy diễn sai, bỏ chi tiết ngoại lệ, cần quản lý phiên bản và xóa dẫn xuất. |
| Lưu lịch sử vào DB bền vững | Có thể phục hồi qua restart và nhiều node. | Tăng chi phí vận hành, yêu cầu phân quyền, backup, migration, retention. |
| Kết hợp Vector Store | Truy tìm thông tin cũ theo ngữ nghĩa. | Nguy cơ truy xuất nhầm/stale, chi phí embedding, cần bộ lọc quyền và quy trình reindex/xóa. |
| Giảm thời hạn lưu | Giảm dữ liệu tồn dư và phạm vi phơi lộ. | Khả năng nhắc lại thông tin cũ giảm; có thể cần hỏi lại người dùng. |
| Chỉ lấy dữ kiện từ hệ nghiệp vụ | Tăng khả năng trả lời đúng trạng thái hiện tại. | Phụ thuộc độ sẵn sàng/độ trễ của nguồn nghiệp vụ; cần giải quyết trạng thái lỗi. |

Có thể tư duy chi phí của một lượt gọi gần đúng như sau:

~~~text
chi phí một lượt ≈
    token đầu vào (system + history + retrieval + câu hỏi)
  + token đầu ra
  + chi phí embedding / truy vấn / lưu trữ / vận hành (nếu có)
~~~

Công thức là cách phân rã thành phần chi phí, không phải biểu giá. Số token lặp lại của history thường tăng theo lượng ngữ cảnh đưa vào từng lượt, nên lưu thêm lịch sử có thể ảnh hưởng chi phí nhiều lần. Trước khi giữ dữ liệu vô thời hạn, cần chứng minh lợi ích đối với chất lượng câu trả lời.

## 8. Thực hành: kiểm chứng ba giới hạn

Dùng một ứng dụng `ChatClient` có Memory Advisor như ví dụ ở mục 2. Chọn `conversationId` do server cấp, riêng cho một người dùng thử nghiệm. Không dùng dữ liệu thật nhạy cảm.

### Bài thực hành A — Thông tin thay đổi

1. Gửi: “Tôi muốn thông báo ở dạng email.”
2. Gửi tiếp: “Tôi đổi ý: từ nay chỉ muốn thông báo trong ứng dụng.”
3. Hỏi: “Tôi đang muốn nhận thông báo qua kênh nào?”
4. Quan sát câu trả lời và các thông điệp được đưa vào prompt.
5. Thu nhỏ `maxMessages`, thêm các lượt trò chuyện dài, rồi hỏi lại; so sánh kết quả.

**Đạt khi:** hệ thống ưu tiên sở thích đã cập nhật hoặc chủ động xác minh nếu không còn đủ bằng chứng. Không biến suy luận của mô hình thành trạng thái cấu hình được coi là chính thức. Nếu ứng dụng có hệ thống thiết lập thông báo, kiểm tra giá trị thực tế từ hệ thống đó.

### Bài thực hành B — Độ bền

1. Sử dụng cùng một `conversationId`, ghi ba lượt hội thoại ngắn.
2. Dừng tiến trình và khởi động lại, hỏi về chi tiết ở lượt đầu.
3. Lặp lại với repository chỉ lưu trong RAM và một repository bền vững được cấu hình đúng.
4. Thử gửi lại cùng một request ID và gửi hai yêu cầu đồng thời vào cùng một hội thoại.
5. Kiểm tra lịch sử có đủ vai trò, đúng thứ tự, không ghi trùng và đúng phạm vi quyền không.

**Đạt khi:** kết quả tương ứng với backend đã chọn và cơ chế chống trùng/thứ tự mà ứng dụng thực sự triển khai. Không coi câu trả lời có vẻ đúng của mô hình là bằng chứng duy nhất về độ bền; hãy kiểm tra repository.

### Bài thực hành C — Quên và dữ liệu dẫn xuất

1. Tạo một hội thoại thử nghiệm và ghi lại `conversationId`.
2. Nếu ứng dụng có bước đưa dữ kiện vào Vector Store hoặc bản tóm tắt, tạo một bản ghi liên kết cùng ID.
3. Gọi `chatMemory.clear(conversationId)`, xác nhận lịch sử chat đã được xóa theo repository.
4. Kiểm tra riêng Vector Store, bản tóm tắt, cache và các vị trí lưu khác. Xác định phần còn tồn tại.
5. Triển khai quy trình xóa ở lớp ứng dụng; lặp lại kiểm tra đến khi các kho thuộc phạm vi xóa đều phản ánh đúng trạng thái.

**Đạt khi:** kết quả kiểm tra tương ứng phạm vi xóa đã công bố, không còn truy xuất được dữ liệu bị xóa ở những kho bắt buộc, và trường hợp xóa lỗi từng phần được ghi nhận để xử lý tiếp.

### Ma trận kiểm thử tối thiểu

| Tình huống | Khẳng định cần kiểm chứng |
| --- | --- |
| Cập nhật một dữ kiện hai lần | Câu trả lời lấy giá trị còn hiệu lực, không tự áp dụng giá trị cũ. |
| Thông điệp rơi khỏi cửa sổ | Ứng dụng không khẳng định biết thông tin đã không còn trong ngữ cảnh. |
| Truy xuất ngữ nghĩa nhiều tenant | Không thể dùng dữ liệu tenant khác dù nội dung rất giống. |
| Restart sau lượt chat đã commit | Repository bền vững truy xuất lại được theo ID đã xác thực. |
| Retry cùng một yêu cầu | Cơ chế ứng dụng ngăn ghi trùng nếu đây là yêu cầu bắt buộc. |
| Hai yêu cầu cập nhật đồng thời | Quy tắc thứ tự/phiên bản được giữ ở lớp nghiệp vụ. |
| Xóa hội thoại có embedding | Phần dữ liệu dẫn xuất được xóa/cập nhật theo phạm vi yêu cầu. |
| Lỗi khi xóa một kho phụ | Hệ thống ghi trạng thái chưa hoàn tất và có cơ chế xử lý tiếp. |
| ID hội thoại không thuộc người gọi | Từ chối truy xuất, sửa hoặc xóa; không tiết lộ nội dung. |

Có thể bổ sung thử nghiệm với prompt chứa nội dung độc hại trong lịch sử, câu trả lời không có căn cứ và bộ nhớ tóm tắt bị lệch nghĩa. Các trường hợp này kiểm tra giới hạn chính xác và an toàn của **toàn bộ ứng dụng**, không chỉ API `ChatMemory`.

## 9. Lỗi thiết kế thường gặp và cách tránh

**“Đã lưu transcript nên mô hình phải luôn nhớ.”** Mô hình chỉ nhận nội dung thực sự được đưa vào prompt hoặc kết quả công cụ tại lượt hiện tại. Hãy kiểm tra Advisor, conversation ID, cửa sổ thông điệp và ngân sách token.

**“Tìm thấy trong vector nghĩa là đúng.”** Điểm tương tự không chứa thông tin về độ tin cậy, thời gian hiệu lực hoặc quyền. Hãy dùng metadata, bộ lọc truy xuất và nguồn nghiệp vụ có thẩm quyền.

**“Có JDBC thì chắc chắn không mất dữ liệu.”** Vẫn có lỗi commit, mất kết nối, khôi phục thiếu và lưu không đồng bộ với các kho khác. Cần kiểm thử lỗi thực tế và giám sát.

**“`clear` là đã xóa mọi nơi.”** `clear` tác động đến `ChatMemory` theo backend của nó; các hệ thống dẫn xuất và bản sao cần quy trình riêng.

**“Dùng cùng ID để người dùng tiếp tục hội thoại là đủ.”** ID không chứng minh quyền. Luôn kiểm tra chủ thể đang đăng nhập, tenant và quyền truy cập trước khi đọc/ghi/xóa.

**“Tăng history luôn làm câu trả lời tốt hơn.”** History dài có thể lẫn dữ kiện cũ, nội dung độc hại, tăng nhiễu và tăng chi phí. Chỉ giữ các thông điệp hữu ích, truy xuất có điều kiện và kiểm chứng các dữ kiện quan trọng.

## 10. Checklist khi đưa bộ nhớ vào ứng dụng thực tế

- [ ] Đã phân biệt mục đích của `ChatMemory`, `ChatMemoryRepository`, Advisor và Vector Store.
- [ ] `conversationId` được máy chủ xác thực quyền sở hữu, có ranh giới tenant rõ ràng.
- [ ] Dữ kiện cần tính chính xác cao lấy từ nguồn có thẩm quyền hoặc được xác minh trước khi trả lời.
- [ ] Có quy tắc xử lý thông tin cũ, mâu thuẫn, tóm tắt sai và kết quả truy xuất ngữ nghĩa không đủ căn cứ.
- [ ] `maxMessages`, ngân sách token, độ trễ và chi phí được đo từ các lượt hội thoại thực tế.
- [ ] Backend lưu trữ, retry, thứ tự ghi, khả năng phục hồi và cách xử lý lỗi được kiểm thử.
- [ ] Bản ghi dẫn xuất có metadata để tìm, cập nhật và xóa theo người dùng/hội thoại.
- [ ] Chính sách hết hạn và xóa dữ liệu áp dụng cho transcript, vector, tóm tắt, cache, log và backup theo phạm vi xác định.
- [ ] Phản hồi về yêu cầu xóa phản ánh đúng các kho đã xác nhận; lỗi một phần được theo dõi.
- [ ] Có kiểm thử cho rò rỉ chéo tenant, restart, cập nhật dữ kiện và yêu cầu quên.

## 11. Câu hỏi tự đánh giá

1. Vì sao câu nói “địa chỉ của tôi là A” được lưu nguyên vẹn trong `ChatMemory` vẫn chưa đủ để kết luận địa chỉ giao hàng hiện tại là A?
2. `MessageWindowChatMemory.maxMessages(12)` giới hạn điều gì? Nó có thể bảo đảm prompt không vượt ngưỡng token không?
3. Thay repository in-memory bằng repository bền vững giải quyết được rủi ro nào? Những rủi ro về concurrent write và idempotency nào còn lại?
4. Nếu lịch sử chat đã được `clear`, vì sao bản tóm tắt hoặc một lần truy xuất Vector Store vẫn có thể làm thông tin cũ xuất hiện?
5. Bạn sẽ dùng nguồn dữ liệu nào để trả lời câu hỏi “Đơn hàng của tôi đã thanh toán chưa?” và vì sao?
6. Nếu một bước xóa trong Vector Store thất bại, ứng dụng nên báo kết quả và xử lý tiếp thế nào?

**Gợi ý đối chiếu:** (1) Lưu phát biểu khác xác minh sự thật hiện tại; (2) giới hạn thông điệp, không bảo đảm ngân sách token; (3) giúp tồn tại qua restart nếu ghi/commit thành công, vẫn cần kiểm soát trùng lặp và thứ tự; (4) `clear` không tự xóa kho dẫn xuất; (5) dữ liệu thanh toán có thẩm quyền; (6) ghi nhận xóa chưa hoàn tất, thực hiện retry/khắc phục và chỉ xác nhận đúng phạm vi đã kiểm chứng.

---

### Ghi nhớ

Bộ nhớ trong Spring AI giúp trợ lý **duy trì ngữ cảnh**, nhưng khả năng nhớ phải được đặt trong vòng đời dữ liệu có kiểm soát. Muốn trả lời **đúng**, cần xác minh nguồn và hiệu lực của thông tin. Muốn nhớ **bền**, cần backend, cơ chế ghi và quy trình khôi phục phù hợp. Muốn **quên thực sự trong phạm vi ứng dụng**, cần xóa hoặc cập nhật mọi bản ghi liên quan, kể cả dữ liệu dẫn xuất. Ba mục tiêu này phải được thiết kế và kiểm thử cùng nhau.
