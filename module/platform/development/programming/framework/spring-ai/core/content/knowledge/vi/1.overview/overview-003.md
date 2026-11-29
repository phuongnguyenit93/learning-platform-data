# Phân biệt mô hình, nhà cung cấp, điểm truy cập API và ứng dụng AI

Khi tích hợp AI vào Spring Boot, bốn khái niệm thường bị dùng lẫn với nhau: **mô hình AI (model)**, **nhà cung cấp hoặc nền tảng phục vụ mô hình (provider)**, **điểm truy cập API (API endpoint)** và **ứng dụng AI**. Chúng nằm ở những lớp khác nhau của hệ thống. Hiểu đúng từng lớp giúp chọn đúng thư viện Spring AI, cấu hình kết nối chính xác và xác định lỗi đang phát sinh ở đâu.

Ví dụ, một ứng dụng hỗ trợ khách hàng có thể dùng mô hình ngôn ngữ của một hãng, gọi mô hình đó qua dịch vụ đám mây hoặc một máy chủ nội bộ, gửi yêu cầu tới một URL API cụ thể, rồi dùng câu trả lời để tạo phản hồi cho khách hàng. Mô hình tạo nội dung; provider phục vụ mô hình; endpoint là địa chỉ và hợp đồng kết nối; ứng dụng quyết định cách dùng kết quả trong nghiệp vụ.

## 1. Bốn khái niệm ở bốn lớp khác nhau

### 1.1. Mô hình AI (model): thành phần tạo ra dự đoán hoặc nội dung

Mô hình AI là hệ thống đã được huấn luyện để thực hiện một hoặc nhiều nhiệm vụ, chẳng hạn sinh văn bản, phân loại, embedding, nhận diện hình ảnh hoặc xử lý âm thanh. Với ứng dụng hội thoại, mô hình ngôn ngữ nhận một chuỗi thông điệp cùng các tùy chọn và sinh ra phần tiếp theo phù hợp.

Khi nói đến một model, cần phân biệt:

- **Họ mô hình**: tên dòng sản phẩm hoặc kiến trúc, chẳng hạn GPT, Claude, Gemini hay Llama.
- **Phiên bản hoặc biến thể**: một bản cụ thể trong họ mô hình; các biến thể có thể khác nhau về chất lượng, tốc độ, kích thước, cửa sổ ngữ cảnh và chi phí.
- **Nhiệm vụ và phương thức**: mô hình có thể hỗ trợ chat, embedding, hình ảnh, âm thanh hoặc đầu vào đa phương thức. Không phải mọi model đều hỗ trợ mọi nhiệm vụ.
- **Tên model được gọi khi chạy**: mã định danh mà nền tảng yêu cầu trong cấu hình hoặc request. Với một số dịch vụ, tên này có thể là tên deployment do người vận hành đặt.

Model quyết định phần lớn năng lực và đặc điểm đầu ra, nhưng bản thân model không quyết định quy trình nghiệp vụ, quyền truy cập dữ liệu hay cách ứng dụng trình bày kết quả. Cùng một câu hỏi gửi đến cùng một model vẫn có thể cho câu trả lời khác nhau do sampling, prompt, ngữ cảnh hoặc trạng thái hệ thống.

### 1.2. Nhà cung cấp (provider): nơi cung cấp khả năng suy luận

Provider là tổ chức hoặc nền tảng vận hành dịch vụ để ứng dụng có thể gửi yêu cầu suy luận và nhận kết quả. Provider có thể do nhà phát triển model vận hành, do một nhà cung cấp cloud lưu trữ, hoặc do đội ngũ của tổ chức tự triển khai.

Provider thường chịu trách nhiệm cho một phần hoặc toàn bộ các việc sau:

- Xác thực ứng dụng và cấp quyền truy cập.
- Tiếp nhận request, định tuyến tới model hoặc deployment phù hợp.
- Quản lý quota, giới hạn tốc độ, thanh toán và mức độ sẵn sàng.
- Cung cấp vùng triển khai, chính sách lưu trữ dữ liệu và các tính năng vận hành.
- Trả lỗi, thông tin usage và metadata theo hợp đồng API của họ.

Ví dụ về nền tảng có thể cung cấp khả năng suy luận gồm OpenAI API, Azure OpenAI, Anthropic API, Google Vertex AI, Amazon Bedrock và runtime Ollama chạy trong môi trường do đội ngũ quản lý. Các lựa chọn này không hoàn toàn tương đương: model khả dụng, định dạng request, cơ chế xác thực, vùng dữ liệu và tính năng hỗ trợ có thể khác nhau.

Một provider thường cung cấp nhiều model. Ngược lại, một model, đặc biệt là model có trọng số mở, có thể được phục vụ bởi nhiều nền tảng hoặc nhiều môi trường triển khai. Vì vậy, tên provider không đủ để xác định chính xác model đang chạy.

### 1.3. Điểm truy cập API (API endpoint): địa chỉ và hợp đồng giao tiếp

API endpoint là điểm mạng mà client gửi request đến. Trong trường hợp HTTP, endpoint thường được xác định bởi host, đường dẫn, phiên bản API và phương thức HTTP. Request còn phải tuân theo schema của provider, cách truyền thông tin xác thực và các quy tắc riêng của dịch vụ.

Ví dụ minh họa về một endpoint hội thoại:

```text
https://api.example.com/v1/chat/completions
```

URL trên chỉ minh họa cấu trúc, không phải địa chỉ để cấu hình cho mọi provider. Một dịch vụ có thể dùng endpoint riêng theo tài khoản, vùng địa lý, deployment hoặc gateway nội bộ. Một endpoint cũng có thể phục vụ nhiều model; request có thể chọn model qua một trường trong payload. Với một số nền tảng, client gọi deployment name thay cho tên model gốc.

Cần phân biệt hai ý nghĩa thường cùng được gọi là “API”:

- **API mạng của provider**: endpoint HTTP, giao thức, schema request/response và quy tắc xác thực mà ứng dụng cần tuân theo.
- **API lập trình của Spring AI**: các lớp và interface Java mà mã Spring Boot gọi, ví dụ `ChatClient`, `ChatModel`, `Prompt` và `ChatResponse`.

`ChatModel` không phải URL endpoint. `ChatClient` cũng không phải dịch vụ AI từ xa. Đây là API Java phía ứng dụng; phần tích hợp provider của Spring AI chuyển lời gọi Java thành request phù hợp với API mạng của provider.

### 1.4. Ứng dụng AI: hệ thống nghiệp vụ sử dụng mô hình

Ứng dụng AI là phần mềm hoàn chỉnh giải quyết một nhu cầu cụ thể bằng cách phối hợp model với dữ liệu, quy tắc và các dịch vụ khác. Trong Spring Boot, ứng dụng thường gồm controller, service nghiệp vụ, lớp truy cập dữ liệu, cấu hình bảo mật và các thành phần Spring AI.

Ứng dụng chịu trách nhiệm quyết định:

- Ai được phép gửi yêu cầu và được phép xem dữ liệu nào.
- Câu hỏi nào cần gửi tới model, cùng system prompt và ngữ cảnh nào cần đính kèm.
- Có cần truy xuất tài liệu, bộ nhớ hội thoại, gọi công cụ hoặc kết hợp nhiều model hay không.
- Đầu ra phải được kiểm tra, chuyển đổi, lưu trữ hoặc yêu cầu người dùng xác nhận như thế nào.
- Khi provider chậm, hết quota hoặc trả kết quả không hợp lệ thì nghiệp vụ sẽ xử lý ra sao.

Model có thể sinh câu trả lời, nhưng ứng dụng mới là nơi áp dụng quy tắc nghiệp vụ và quyết định có được sử dụng câu trả lời đó hay không. Không nên giao quyền quyết định nhạy cảm cho một đoạn văn bản do model sinh ra mà không có bước kiểm tra phù hợp.

### 1.5. Bảng đối chiếu nhanh

| Thành phần | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| Model | Năng lực AI nào tạo ra kết quả? | Một biến thể GPT, Claude, Gemini hoặc Llama |
| Provider | Ai vận hành và cung cấp khả năng suy luận? | OpenAI API, Azure OpenAI, Vertex AI, Bedrock, Ollama |
| API endpoint | Request được gửi đến đâu và theo hợp đồng nào? | Host, route, API version, schema và cơ chế xác thực |
| Ứng dụng AI | Năng lực đó được dùng để giải quyết nghiệp vụ nào? | Dịch vụ Spring Boot trả lời câu hỏi về đơn hàng |

Có thể ghi nhớ bằng bốn câu hỏi: **dùng model nào**, **qua provider nào**, **gọi endpoint nào**, và **ứng dụng dùng kết quả để làm gì**.

## 2. Các lớp này kết nối với nhau như thế nào trong Spring AI?

Spring AI cung cấp abstraction để mã ứng dụng làm việc với model qua API Java tương đối thống nhất. Provider-specific starter và phần cấu hình tương ứng đảm nhiệm việc kết nối tới dịch vụ cụ thể.

```mermaid
flowchart TD
    U[Người dùng hoặc hệ thống gọi ứng dụng] --> C[REST Controller]
    C --> S[Service nghiệp vụ của Spring Boot]
    S --> CC[Spring AI ChatClient]
    CC --> CM[ChatModel abstraction]
    CM --> AD[Provider-specific ChatModel implementation]
    AD --> EP[Provider API endpoint]
    EP --> M[Model hoặc deployment được chọn]
    M --> EP
    EP --> AD
    AD --> CC
    CC --> S
    S --> C
    C --> U
```

Luồng này có thể diễn giải như sau:

1. Controller nhận yêu cầu từ client và chuyển dữ liệu đã kiểm tra sang service nghiệp vụ.
2. Service xác định prompt, ngữ cảnh và các quy tắc cần áp dụng, sau đó gọi `ChatClient` hoặc `ChatModel`.
3. `ChatClient` cung cấp cách xây dựng lời gọi theo kiểu fluent; nó sử dụng `ChatModel` ở phía dưới.
4. Implementation `ChatModel` tương ứng với provider chuyển prompt và tùy chọn thành request theo API của provider.
5. Provider định tuyến request tới model hoặc deployment đã chọn, rồi trả response về.
6. Spring AI chuyển response thành kiểu dữ liệu Java; service kiểm tra và xử lý kết quả trước khi trả về client.

Các lớp `Prompt` và `ChatResponse` mô tả dữ liệu đi vào và đi ra ở phía Java:

- **`Prompt`** biểu diễn đầu vào cho model. Nó có thể chứa nhiều message với vai trò khác nhau như system, user hoặc assistant, cùng các tùy chọn sinh nội dung.
- **`ChatResponse`** biểu diễn phản hồi từ model. Tùy provider và phiên bản, response có thể chứa một hoặc nhiều generation, metadata, thông tin kết thúc và usage.
- **`ChatModel`** là abstraction cấp thấp cho thao tác chat. Nó phù hợp khi cần làm việc trực tiếp với `Prompt`, `ChatResponse` hoặc các tùy chọn của model.
- **`ChatClient`** là API cấp cao, dễ đọc trong mã ứng dụng. Nó giúp ghép system prompt, user prompt, tùy chọn và cách lấy kết quả trong một chuỗi lời gọi.

Các abstraction chuẩn hóa phần giao tiếp chung. Tuy nhiên, không nên giả định mọi provider đều hỗ trợ cùng một tính năng hoặc có hành vi hoàn toàn giống nhau. Những khác biệt về tool calling, structured output, đa phương thức, giới hạn token và metadata vẫn cần được kiểm tra theo provider và model thực tế.

## 3. Ví dụ: gọi model từ một ứng dụng Spring Boot

Giả sử ứng dụng cần giải thích trạng thái đơn hàng bằng ngôn ngữ dễ hiểu. Ứng dụng nhận câu hỏi, tạo lời gọi qua `ChatClient`, rồi trả nội dung cho người dùng. Ví dụ dưới đây minh họa cách tổ chức mã; cần dùng phiên bản Spring AI và provider starter tương thích với dự án.

### 3.1. Cấu hình provider và model

Ví dụ cấu hình cho integration OpenAI:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${AI_MODEL}
          temperature: 0.2
```

Trong cấu hình này:

- `spring.ai.openai` chọn integration/provider mà Spring AI sẽ sử dụng.
- `api-key` là thông tin xác thực để gọi dịch vụ. Giá trị được lấy từ biến môi trường, không ghi khóa thật vào source code hoặc Git.
- `chat.options.model` xác định model hoặc deployment mà provider sẽ nhận. Ý nghĩa chính xác của tên này phụ thuộc nền tảng đang dùng.
- `temperature` là một tùy chọn sinh nội dung được provider/model hỗ trợ; thay đổi nó có thể ảnh hưởng độ đa dạng của đầu ra.

Nếu dùng gateway tương thích API hoặc endpoint riêng, cấu hình base URL theo tài liệu của integration tương ứng. Không tự thay URL của provider này bằng URL của provider khác chỉ vì chúng có vẻ cùng định dạng. Với Azure hoặc nền tảng quản lý deployment, cần cấu hình endpoint, deployment và phiên bản API theo đúng yêu cầu của nền tảng đó.

### 3.2. Tạo ChatClient

Khi provider starter phù hợp đã được thêm và auto-configuration hoạt động, có thể tạo `ChatClient` từ builder do Spring AI cung cấp:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AiConfiguration {

    @Bean
    ChatClient supportChatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("Bạn là trợ lý hỗ trợ khách hàng. Trả lời rõ ràng và không tự suy đoán trạng thái đơn hàng.")
            .build();
    }
}
```

Builder giúp cấu hình mặc định dùng chung cho các lời gọi. Prompt cụ thể của từng nghiệp vụ vẫn nên được tạo trong service tương ứng.

### 3.3. Gọi model từ service nghiệp vụ

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
class OrderExplanationService {

    private final ChatClient chatClient;

    OrderExplanationService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String explain(String verifiedOrderContext, String question) {
        return chatClient.prompt()
            .user(user -> user.text("""
                Thông tin đơn hàng đã được hệ thống xác minh:
                {orderContext}

                Câu hỏi của khách hàng:
                {question}
                """)
                .param("orderContext", verifiedOrderContext)
                .param("question", question))
            .call()
            .content();
    }
}
```

Đoạn mã thể hiện ranh giới trách nhiệm: ứng dụng lấy ngữ cảnh đơn hàng từ nguồn dữ liệu đáng tin cậy, đưa ngữ cảnh đó vào prompt, rồi yêu cầu model diễn đạt. Model không được tự truy cập cơ sở dữ liệu chỉ vì prompt nhắc đến đơn hàng. Việc xác thực người dùng, kiểm tra quyền xem đơn hàng và lấy `verifiedOrderContext` thuộc trách nhiệm của ứng dụng.

Text block và cách khai báo tham số trong ví dụ yêu cầu phiên bản Java hỗ trợ text block và phiên bản Spring AI có API tương ứng. Nếu dự án dùng phiên bản khác, điều chỉnh cú pháp theo tài liệu của phiên bản đang cài.

### 3.4. Khi cần làm việc trực tiếp với ChatModel

Trong trường hợp cần điều khiển `Prompt` và đọc metadata từ response, có thể dùng `ChatModel` trực tiếp:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

class DirectChatService {

    private final ChatModel chatModel;

    DirectChatService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    String ask(String question) {
        ChatResponse response = chatModel.call(new Prompt(question));
        return response.getResult().getOutput().getText();
    }
}
```

Đây là lời gọi trực tiếp ở mức abstraction `ChatModel`. Mã không cần biết HTTP path hoặc tự tạo JSON theo hợp đồng của provider. Những chi tiết kết nối vẫn do implementation và cấu hình provider xử lý. Tên package hoặc accessor có thể thay đổi giữa các phiên bản Spring AI; hãy đối chiếu với dependency thực tế của dự án.

## 4. Đổi provider có làm đổi model hoặc ứng dụng không?

Không nhất thiết. Cần xác định phần nào đang thay đổi:

- **Đổi model trong cùng provider**: thường thay model/deployment option và có thể phải điều chỉnh prompt, giới hạn token hoặc tính năng được sử dụng.
- **Đổi provider**: thay integration/starter, thông tin xác thực, endpoint và một số tùy chọn. Nếu provider mới cung cấp `ChatModel` tương thích, phần lớn luồng gọi qua `ChatClient` có thể giữ nguyên, nhưng cần kiểm tra khác biệt về tính năng và hành vi.
- **Đổi endpoint**: có thể chỉ là chuyển sang vùng khác hoặc gateway khác, nhưng cũng có thể làm thay đổi schema, xác thực, routing hay chính sách dữ liệu. Không nên coi việc đổi URL là luôn đủ.
- **Đổi ứng dụng hoặc nghiệp vụ**: có thể vẫn dùng cùng provider và model, nhưng prompt, dữ liệu, quyền truy cập, quy trình xác minh và cách trả kết quả sẽ thay đổi.

Ví dụ, một ứng dụng Spring Boot có thể chuyển từ dịch vụ suy luận cloud sang runtime nội bộ để đáp ứng yêu cầu vận hành. Khi đó, model khả dụng, endpoint, cách xác thực và cấu hình có thể đổi. Controller và quy tắc nghiệp vụ có thể vẫn giữ nguyên nếu lớp tích hợp cung cấp cùng hợp đồng mà service đang sử dụng.

Để việc thay provider dễ kiểm soát, nên đặt lời gọi AI sau một service hoặc interface nghiệp vụ của ứng dụng. Tránh để controller hoặc nhiều module nghiệp vụ phụ thuộc trực tiếp vào các lớp provider-specific.

## 5. Chọn model, provider và endpoint theo tiêu chí nào?

Không có một model hoặc provider tốt nhất cho mọi bài toán. Nên đánh giá theo yêu cầu thực tế của ứng dụng:

| Tiêu chí | Cần kiểm tra |
|---|---|
| Chất lượng | Độ chính xác trên bộ câu hỏi nghiệp vụ, khả năng làm theo chỉ dẫn và xử lý ngôn ngữ cần hỗ trợ |
| Tính năng | Chat, streaming, structured output, tool calling, hình ảnh, âm thanh hoặc embedding |
| Chi phí | Giá input/output, cách tính token, chi phí hạ tầng và mức sử dụng dự kiến |
| Độ trễ và tải | Thời gian phản hồi, throughput, giới hạn request đồng thời và rate limit |
| Dữ liệu và tuân thủ | Vùng xử lý, thời gian lưu dữ liệu, chính sách huấn luyện, yêu cầu nội bộ và pháp lý |
| Độ tin cậy | SLA, khả năng phục hồi, thông báo sự cố và phương án dự phòng |
| Khả năng tích hợp | Spring AI hỗ trợ integration nào, mức độ tương thích API và công sức vận hành |

Một quy trình chọn lựa thực tế có thể gồm:

1. Viết một tập prompt và dữ liệu đại diện cho nghiệp vụ.
2. Chạy cùng tập đó trên các model/provider ứng viên.
3. Đánh giá chất lượng bằng tiêu chí cụ thể, đồng thời đo latency, token usage và tỷ lệ lỗi.
4. Kiểm tra tính năng bắt buộc như structured output, tool calling hoặc đa phương thức trên đúng model và endpoint dự kiến.
5. Xác nhận chính sách dữ liệu, quota, chi phí và phương án xử lý khi dịch vụ không sẵn sàng.
6. Chốt model/provider/endpoint bằng cấu hình môi trường để có thể thay đổi có kiểm soát.

Đừng chỉ dựa vào tên model hoặc một lần thử thủ công. Một model có thể hoạt động tốt trên câu hỏi mẫu nhưng không đáp ứng dữ liệu thực tế, tải đồng thời hoặc ràng buộc bảo mật của hệ thống.

## 6. Phân loại lỗi theo lớp

Khi một lời gọi AI thất bại, hãy xác định lỗi thuộc lớp nào trước khi thay model hoặc sửa prompt.

| Dấu hiệu | Lớp cần kiểm tra trước | Hướng kiểm tra |
|---|---|---|
| Không tìm thấy model hoặc deployment | Model / cấu hình provider | Kiểm tra tên model, deployment, quyền truy cập và model có được bật cho tài khoản hay không |
| DNS, TLS, connection refused hoặc timeout | Endpoint / mạng | Kiểm tra host, port, chứng chỉ, proxy, firewall, vùng dịch vụ và timeout |
| HTTP 401 hoặc 403 | Provider / xác thực | Kiểm tra API key, token, scope, role và secret được nạp vào đúng môi trường |
| HTTP 404 | Endpoint / route / deployment | Kiểm tra base URL, path, API version và tên deployment |
| HTTP 429 | Quota / giới hạn provider | Kiểm tra rate limit, quota, concurrency và chính sách retry |
| Request bị từ chối do tham số | Model / hợp đồng API | Kiểm tra model hỗ trợ tham số nào, giới hạn token và schema request |
| Response thành công nhưng kết quả không dùng được | Prompt / ứng dụng | Kiểm tra ngữ cảnh, định dạng đầu ra, bước parse, validation và quy tắc nghiệp vụ |

Một số nguyên tắc xử lý lỗi:

- Chỉ retry lỗi tạm thời như timeout hoặc rate limit theo chính sách có giới hạn, có backoff và jitter.
- Không retry vô hạn hoặc retry lỗi cấu hình, xác thực và request không hợp lệ mà không sửa nguyên nhân.
- Chỉ chuyển sang model/provider dự phòng khi phương án đó đã được đánh giá về chất lượng, dữ liệu, chi phí và quyền truy cập.
- Ghi nhận mã lỗi, provider, model, thời gian xử lý và correlation ID nếu có; không ghi API key hoặc dữ liệu nhạy cảm vào log.
- Nếu kết quả không qua validation, ứng dụng cần có cách phản hồi an toàn như yêu cầu làm rõ, dùng luồng nghiệp vụ dự phòng hoặc chuyển cho nhân viên.

## 7. Bảo mật và trách nhiệm của ứng dụng

Việc dùng abstraction của Spring AI không tự động giải quyết mọi vấn đề bảo mật. Ứng dụng vẫn cần quản lý danh tính, dữ liệu và hành động mà model có thể đề xuất.

- Lưu API key trong secret manager hoặc biến môi trường được quản lý; không đưa secret vào mã nguồn, prompt hay log.
- Xác thực và phân quyền trước khi lấy dữ liệu đưa vào prompt. Chỉ gửi phần ngữ cảnh mà người dùng hiện tại được phép xem.
- Xem nội dung người dùng và tài liệu truy xuất là dữ liệu đầu vào không đáng tin cậy. Không để chỉ dẫn trong dữ liệu đó vượt qua chính sách hệ thống.
- Kiểm tra structured output theo schema và quy tắc nghiệp vụ trước khi lưu hoặc thực thi.
- Yêu cầu xác nhận hoặc kiểm soát bổ sung trước các hành động có tác động như hoàn tiền, hủy đơn hay thay đổi tài khoản.
- Áp dụng giới hạn kích thước đầu vào, timeout, rate limit và kiểm soát chi phí ở tầng ứng dụng.

## 8. Kiểm thử và quan sát đầu ra không tất định

Đầu ra của model có thể thay đổi giữa các lần gọi, kể cả khi prompt giống nhau. Vì vậy, kiểm thử ứng dụng AI cần đánh giá hành vi và ràng buộc của kết quả thay vì chỉ so sánh một chuỗi văn bản cố định.

Nên kiểm thử theo nhiều lớp:

- **Unit test nghiệp vụ**: thay `ChatModel` hoặc lớp gọi AI bằng mock/fake để kiểm tra ứng dụng xây dựng yêu cầu, xử lý lỗi và áp dụng quy tắc nghiệp vụ đúng.
- **Integration test**: kiểm tra cấu hình provider, endpoint, xác thực và chuyển đổi request/response trong môi trường kiểm thử được kiểm soát.
- **Evaluation test**: chạy bộ prompt đại diện và đánh giá các tiêu chí như đúng dữ kiện, tuân thủ định dạng, không tiết lộ dữ liệu và không tạo hành động ngoài phạm vi.
- **Resilience test**: mô phỏng timeout, 429, response rỗng, JSON sai định dạng và provider không khả dụng để xác minh fallback.

Khi quan sát hệ thống, nên ghi nhận các chỉ số như provider/model đang dùng, số request, latency, token usage, tỷ lệ lỗi, finish reason và kết quả validation. Chỉ lưu prompt hoặc response khi chính sách dữ liệu cho phép; cần che hoặc loại bỏ thông tin cá nhân, secret và nội dung nhạy cảm.

Một test không nên yêu cầu model luôn trả về đúng từng từ, trừ khi đang kiểm thử một thành phần giả lập có kết quả cố định. Thay vào đó, kiểm tra các thuộc tính cần thiết: kết quả có cấu trúc hợp lệ, có chứa dữ kiện bắt buộc, không vượt quyền, và ứng dụng xử lý được trường hợp model trả lời không chắc chắn.

## 9. Những nhầm lẫn thường gặp

- **“Dùng Spring AI nghĩa là đã chọn model.”** Spring AI cung cấp abstraction và integration; model cụ thể vẫn được xác định bởi cấu hình hoặc tùy chọn của provider.
- **“Tên provider chính là tên model.”** Một provider có thể cung cấp nhiều model, còn một model có thể được phục vụ qua nhiều nền tảng.
- **“Endpoint là model.”** Endpoint là địa chỉ và hợp đồng giao tiếp; model hoặc deployment thường được chỉ định riêng trong cấu hình hay request.
- **“ChatClient là endpoint của provider.”** `ChatClient` là API Java trong ứng dụng. Provider endpoint là điểm mạng mà implementation phía dưới gọi tới.
- **“Model trả lời rồi thì ứng dụng có thể tin ngay.”** Ứng dụng phải kiểm tra quyền, dữ kiện, định dạng và tác động nghiệp vụ trước khi sử dụng kết quả.
- **“Đổi URL là đã chuyển provider.”** Provider mới có thể yêu cầu integration, xác thực, schema, API version và tùy chọn khác.

## 10. Tự kiểm tra kiến thức

1. Một ứng dụng Spring Boot dùng `ChatClient`, cấu hình `spring.ai.openai.chat.options.model` và gửi request tới dịch vụ OpenAI. Trong ví dụ này, đâu là API Java, đâu là provider và đâu là model?
2. Một tổ chức chuyển sang phục vụ model trên hạ tầng nội bộ. Những thành phần nào có thể thay đổi: model, provider/runtime, endpoint hay logic nghiệp vụ? Giải thích theo từng trường hợp.
3. Ứng dụng nhận HTTP 401 khi gọi model. Vì sao chưa nên sửa prompt hoặc đổi model ngay?
4. Vì sao cần kiểm tra structured output ở tầng ứng dụng dù model đã được yêu cầu trả JSON?
5. Nếu muốn thay provider trong tương lai, nên đặt ranh giới gọi AI ở đâu để giảm ảnh hưởng tới controller và nghiệp vụ?

## Kết luận

Model cung cấp năng lực AI; provider vận hành khả năng suy luận; endpoint xác định cách ứng dụng kết nối tới provider; ứng dụng Spring Boot tổ chức việc sử dụng kết quả cho một nghiệp vụ cụ thể. Trong Spring AI, `ChatClient` và `ChatModel` là API Java ở phía ứng dụng, `Prompt` mô tả đầu vào và `ChatResponse` mô tả đầu ra. Phân biệt rõ các lớp này giúp cấu hình đúng, thay đổi có kiểm soát, xử lý lỗi theo nguyên nhân và xây dựng ứng dụng an toàn hơn.
