# Phân biệt thư viện tích hợp, dịch vụ cung cấp và mô hình thực tế

Khi tích hợp AI vào ứng dụng Spring Boot, ba khái niệm thường bị gọi lẫn cho nhau: thư viện tích hợp, nhà cung cấp dịch vụ (provider) và mô hình AI (model). Chúng liên quan với nhau nhưng nằm ở ba lớp khác nhau. Hiểu đúng từng lớp giúp chọn dependency phù hợp, cấu hình endpoint và thông tin xác thực chính xác, đồng thời biết ứng dụng đang gửi yêu cầu đến model nào.

Trong Spring AI, thư viện tích hợp cung cấp API Java và adapter để giao tiếp với provider. Provider vận hành dịch vụ hoặc hạ tầng nhận request. Model là hệ thống AI thực hiện suy luận và tạo kết quả. Một provider có thể cung cấp nhiều model; cùng một họ model cũng có thể được triển khai qua nhiều dịch vụ khác nhau.

Bài học này phân biệt ba lớp đó, theo dõi đường đi của một request, đưa ra ví dụ cấu hình và hướng dẫn cách lựa chọn. Các tên model trong bài chỉ nhằm minh họa khái niệm; hãy xác nhận model ID, tên deployment và tính năng được hỗ trợ với dịch vụ mà dự án thực sự sử dụng.

Sau bài học, bạn có thể:

- Phân biệt thư viện Spring AI, dịch vụ provider và model được gọi ở runtime.
- Giải thích vai trò của starter, adapter, ChatModel và ChatClient.
- Xác định endpoint, credential và model ID cần cấu hình.
- Hiểu vì sao thay provider hoặc thay model là hai thay đổi khác nhau.
- Chọn cách tích hợp phù hợp với yêu cầu kỹ thuật, vận hành và dữ liệu.

## 1. Ba lớp cần phân biệt

| Lớp | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Thư viện tích hợp | Ứng dụng dùng code hoặc dependency nào để gọi AI? | Spring AI Core, provider starter, adapter cho API của một dịch vụ. |
| Provider / dịch vụ cung cấp | Request được gửi đến dịch vụ hoặc hạ tầng nào? | OpenAI API, Azure AI Foundry/Azure OpenAI, Amazon Bedrock, Ollama server tự vận hành. |
| Model thực tế | Thành phần AI nào xử lý prompt và sinh kết quả? | Một model ID hoặc deployment cụ thể được provider cung cấp. |

Có thể hình dung ba lớp qua một ví dụ: ứng dụng Java dùng Spring AI OpenAI integration library để gửi request đến OpenAI API, đồng thời chỉ định một model ID mà tài khoản và endpoint đó được phép sử dụng. Spring AI là lớp tích hợp; OpenAI API là dịch vụ provider; model ID là lựa chọn model ở runtime.

Một ví dụ khác: ứng dụng dùng Spring AI integration cho Ollama, gửi request đến một Ollama server đang chạy trong mạng nội bộ và chọn một model đã được server tải về. Ollama là dịch vụ/runtime cung cấp endpoint; model được tải và chạy trên hạ tầng đó là model thực tế. Việc thêm dependency Spring AI không đồng nghĩa model đã được tải hoặc server đã được khởi động.

## 2. Lớp thư viện tích hợp: code mà ứng dụng sử dụng

Thư viện tích hợp là các artifact được thêm vào build của dự án. Trong Spring AI, chúng cung cấp abstraction chung và adapter để chuyển đổi giữa API Spring AI với giao thức riêng của provider.

Các thành phần thường gặp:

- **Spring AI Core:** cung cấp các abstraction và kiểu dữ liệu chung như ChatModel, Prompt, ChatResponse và các API liên quan.
- **Provider integration:** triển khai khả năng giao tiếp với một provider cụ thể, chuyển đổi request/response và áp dụng các tùy chọn mà provider hỗ trợ.
- **Spring Boot starter:** gom dependency cần thiết và kích hoạt auto-configuration phù hợp để ứng dụng dễ cấu hình hơn.
- **Spring Boot auto-configuration:** tạo bean theo classpath, property và điều kiện; ví dụ bean ChatModel hoặc ChatClient.Builder khi điều kiện tương ứng đạt.

Ví dụ khai báo một starter trong Maven:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
~~~

Ví dụ Gradle:

~~~kotlin
dependencies {
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
~~~

Tên artifact phụ thuộc phiên bản Spring AI. Hãy kiểm tra tài liệu và dependency management của đúng dòng phát hành mà dự án đang dùng. Spring AI BOM thường quản lý version của các module Spring AI để các dependency trong cùng bộ tương thích với nhau.

Thêm starter có nghĩa là thêm code tích hợp vào ứng dụng. Starter không phải là dịch vụ AI và thường không chứa trọng số model. Với provider từ xa, model được vận hành ở phía dịch vụ. Với runtime cục bộ như Ollama, model được tải và quản lý riêng bởi runtime đó.

## 3. Lớp provider: dịch vụ hoặc hạ tầng nhận request

Provider là đơn vị cung cấp endpoint và năng lực suy luận cho ứng dụng. Provider có thể là dịch vụ cloud do một công ty vận hành hoặc một server nội bộ do đội ngũ tự triển khai.

Provider thường quyết định:

- Endpoint hoặc base URL mà ứng dụng kết nối.
- Cách xác thực như API key, IAM role, managed identity hoặc credential của môi trường.
- Danh sách model/deployment có thể gọi.
- Giới hạn request, quota, tốc độ và chính sách tính phí.
- Khu vực xử lý dữ liệu, chính sách lưu giữ và yêu cầu mạng.
- Các tính năng API như streaming, tool calling, structured output hoặc multimodal.

Ví dụ về dịch vụ provider:

| Provider / dịch vụ | Hình thức triển khai | Điều cần cấu hình |
|---|---|---|
| OpenAI API | Dịch vụ API do OpenAI vận hành. | API key, model ID, các tùy chọn được endpoint hỗ trợ. |
| Azure OpenAI / dịch vụ AI trên Azure | Dịch vụ cloud trong tài nguyên Azure. | Endpoint, credential, tên deployment và API version theo cấu hình dịch vụ. |
| Amazon Bedrock | Dịch vụ model qua AWS. | Region, credential/role, model ID hoặc inference profile phù hợp. |
| Ollama | Runtime/server có thể chạy trên máy hoặc hạ tầng riêng. | Base URL, tên model đã có trong runtime và cấu hình tài nguyên. |

Tên provider không phải tên model. Ví dụ, “OpenAI” chỉ dịch vụ cung cấp API; nó không cho biết request đang dùng model nào. Tương tự, “Ollama” là runtime phục vụ model, không phải một model cụ thể.

## 4. Lớp model: hệ thống AI thực hiện suy luận

Model là thành phần xử lý đầu vào và tạo kết quả. Với tác vụ chat, model nhận các message hoặc prompt rồi sinh nội dung. Các loại model khác có thể tạo embedding, xếp hạng kết quả hoặc xử lý hình ảnh và âm thanh.

Một provider có thể cung cấp nhiều model khác nhau với các đặc điểm:

- Chất lượng và năng lực suy luận.
- Độ dài context window và giới hạn output.
- Tốc độ phản hồi và mức độ đồng thời.
- Chi phí theo token, request hoặc tài nguyên triển khai.
- Khả năng hỗ trợ function/tool calling, JSON/structured output, streaming và đa phương thức.
- Ngôn ngữ, dữ liệu chuyên ngành và mức độ phù hợp với tác vụ.

Model ID là định danh mà API dùng để chọn model. Tên này có thể là tên phiên bản công khai, tên model trong runtime hoặc deployment alias do tổ chức đặt. Không nên suy ra model thực tế chỉ từ tên provider.

Một số ví dụ minh họa mối quan hệ:

| Provider/runtime | Định danh model hoặc deployment (minh họa) | Ý nghĩa |
|---|---|---|
| OpenAI API | `gpt-4o-mini` | Model ID được gửi trong request nếu endpoint và tài khoản hỗ trợ. |
| Azure OpenAI | `support-chat-prod` | Có thể là deployment name do tổ chức đặt; cần tra deployment đó đang trỏ tới model/version nào. |
| Amazon Bedrock | Một Bedrock model ID hoặc inference profile ID | Định danh model/profile theo quy ước của dịch vụ. |
| Ollama | `llama3.1:8b` | Tên model/tag đã được runtime cài đặt và phục vụ. |

Các chuỗi trên chỉ là ví dụ nhận diện loại định danh. Tên model có thể thay đổi, bị ngừng cung cấp hoặc không khả dụng ở một khu vực/tài khoản. Hãy kiểm tra catalog và cấu hình endpoint trước khi triển khai.

## 5. Đường đi của một request trong Spring AI

Một request thường đi qua các lớp theo trình tự:

~~~mermaid
flowchart LR
    A["Ứng dụng Spring Boot"] --> B["ChatClient"]
    B --> C["ChatModel abstraction"]
    C --> D["Provider integration / adapter"]
    D --> E["Provider endpoint"]
    E --> F["Model hoặc deployment"]
    F --> E
    E --> D
    D --> C
    C --> B
    B --> A
~~~

Vai trò của từng bước:

1. Service nghiệp vụ tạo lời gọi bằng ChatClient.
2. ChatClient chuẩn bị prompt và các tùy chọn cho request.
3. ChatModel cung cấp abstraction chung cho thao tác chat.
4. Provider integration chuyển đổi request sang API và giao thức của dịch vụ.
5. Provider xác thực request, định tuyến đến model/deployment được chỉ định và trả kết quả.
6. Adapter chuyển response về kiểu dữ liệu Spring AI để ứng dụng xử lý.

Ví dụ dùng API chung của Spring AI:

~~~java
@Service
public class ProductAssistant {

    private final ChatClient chatClient;

    public ProductAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
            .system("Bạn là trợ lý sản phẩm. Trả lời bằng tiếng Việt.")
            .user(question)
            .call()
            .content();
    }
}
~~~

Service nghiệp vụ không cần tự tạo HTTP request theo giao thức riêng của provider. Provider integration xử lý phần giao tiếp đó. Tuy nhiên, model được chọn và các tùy chọn gửi đi vẫn phụ thuộc cấu hình của provider.

## 6. Cấu hình provider và model là hai việc khác nhau

Khi cấu hình một integration, cần xác định ít nhất ba nhóm thông tin:

| Nhóm | Ví dụ | Mục đích |
|---|---|---|
| Kết nối provider | Base URL, region, endpoint | Xác định nơi gửi request. |
| Xác thực | API key, IAM role, managed identity | Cho phép ứng dụng sử dụng dịch vụ. |
| Lựa chọn model | Model ID, deployment name, model tag | Chỉ định model xử lý request. |

Ví dụ minh họa cấu hình OpenAI API trong Spring Boot:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
~~~

Trong đó, `OPENAI_API_KEY` xác thực với dịch vụ; `OPENAI_CHAT_MODEL` chọn model mà dịch vụ cung cấp. Tên property và khả năng cấu hình endpoint có thể khác giữa các phiên bản Spring AI, vì vậy hãy đối chiếu reference của phiên bản đang dùng.

Với một runtime tự host như Ollama, cấu hình thường cần base URL và tên model mà runtime đã tải:

~~~yaml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL}
~~~

Các property trên là ví dụ minh họa. Xác nhận prefix và tên trường với phiên bản Spring AI tương ứng. Với runtime cục bộ, ngoài cấu hình Spring Boot, cần bảo đảm server đang chạy, model đã được tải và tài nguyên CPU/GPU đáp ứng yêu cầu.

Không đưa credential thật vào repository. Có thể dùng biến môi trường trong môi trường phát triển và secret manager hoặc cơ chế identity của nền tảng khi triển khai.

## 7. Thay provider và thay model khác nhau như thế nào?

Hai thay đổi này tác động đến các lớp khác nhau:

| Thay đổi | Phần thường phải điều chỉnh | Những yếu tố cần kiểm tra |
|---|---|---|
| Thay model trong cùng provider | Model ID hoặc deployment name, có thể cả model options. | Context limit, output limit, khả năng API, chi phí và chất lượng. |
| Thay provider | Starter/integration, endpoint, credential, region và có thể cả model ID. | Giao thức, authentication, tính năng tương thích, timeout, quota và chính sách dữ liệu. |

Ví dụ, đổi từ model A sang model B trong cùng một API có thể chỉ cần đổi model ID nếu cả hai hỗ trợ cùng request format. Nhưng chuyển từ OpenAI API sang Amazon Bedrock thường đòi hỏi provider integration khác, cơ chế xác thực khác và định danh model khác.

Spring AI cung cấp abstraction chung giúp phần lớn code nghiệp vụ có thể giữ cách gọi tương tự. Điều đó không có nghĩa mọi model/provider hoàn toàn thay thế được cho nhau. Một số khác biệt có thể ảnh hưởng trực tiếp đến ứng dụng:

- Cấu trúc request và response có trường riêng của provider.
- Tool calling, JSON mode hoặc structured output có cách hỗ trợ khác nhau.
- Streaming có thể khác về chunk, metadata và lý do kết thúc.
- Tokenization, context limit và cách tính usage có thể khác.
- Model có thể diễn giải prompt, tuân thủ chỉ dẫn và tạo kết quả khác nhau.
- Một số model hỗ trợ hình ảnh hoặc âm thanh, trong khi model khác chỉ nhận văn bản.

Vì vậy, sau khi đổi model hoặc provider, hãy chạy lại bộ đánh giá nghiệp vụ và integration test. Đặc biệt kiểm tra những tính năng ứng dụng đang dựa vào, thay vì chỉ xác nhận một lời gọi chat cơ bản thành công.

## 8. Chọn provider và model theo yêu cầu

Không có provider hoặc model tốt nhất cho mọi ứng dụng. Hãy xác định yêu cầu trước khi chọn:

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Chất lượng | Model có xử lý tốt ngôn ngữ, miền kiến thức và độ phức tạp của tác vụ không? |
| Tính năng | Có hỗ trợ streaming, structured output, tool calling hoặc multimodal cần thiết không? |
| Độ trễ | Thời gian phản hồi có đáp ứng trải nghiệm người dùng không? |
| Chi phí | Chi phí token, request, lưu trữ và hạ tầng có nằm trong ngân sách không? |
| Quyền riêng tư | Dữ liệu được xử lý ở đâu, lưu bao lâu và có được dùng cho mục đích khác không? |
| Khả dụng | Có quota, SLA, vùng triển khai và phương án dự phòng phù hợp không? |
| Vận hành | Đội ngũ có thể quản lý credential, network, scaling, cập nhật và quan sát dịch vụ không? |
| Tính di động | Ứng dụng có cần đổi provider hoặc chạy local trong một số môi trường không? |

Một quy trình lựa chọn có thể thực hiện như sau:

1. Xác định tác vụ: hỏi đáp, tóm tắt, phân loại, trích xuất, sinh nội dung hay xử lý đa phương thức.
2. Xác định dữ liệu: độ nhạy cảm, khu vực xử lý, yêu cầu lưu giữ và quyền truy cập.
3. Lập danh sách provider có endpoint và model đáp ứng điều kiện bắt buộc.
4. Chọn một số model ứng viên và chạy cùng bộ dữ liệu kiểm thử.
5. Đo chất lượng, độ trễ, tỷ lệ lỗi và chi phí trong điều kiện gần với production.
6. Kiểm tra các tính năng cụ thể mà ứng dụng cần, không chỉ đánh giá câu trả lời văn bản.
7. Chốt model ID/deployment, provider, phiên bản và cấu hình; ghi nhận cách thay đổi hoặc rollback.

Đối với tác vụ rủi ro cao, nên dùng quy tắc xác định và kiểm tra của ứng dụng cho các quyết định quan trọng. Không giao toàn bộ quyền quyết định cho model chỉ vì model trả lời có vẻ thuyết phục.

## 9. Phân biệt model chat với các loại model khác

Trong hệ thống AI, không phải mọi model đều có cùng đầu vào và đầu ra:

| Loại model | Đầu vào | Đầu ra | Tác vụ thường dùng |
|---|---|---|---|
| Chat / generative model | Message, prompt, có thể kèm hình ảnh hoặc âm thanh nếu hỗ trợ. | Văn bản, tool call hoặc nội dung đa phương thức. | Hỏi đáp, tóm tắt, sinh nội dung. |
| Embedding model | Văn bản hoặc dữ liệu mà model hỗ trợ. | Vector số biểu diễn ngữ nghĩa. | Semantic search, RAG và so sánh độ tương đồng. |
| Reranking model | Query và danh sách tài liệu/đoạn văn. | Điểm hoặc thứ tự xếp hạng. | Sắp xếp lại kết quả truy xuất. |
| Image generation model | Prompt và tùy chọn hình ảnh. | Hình ảnh. | Tạo hoặc chỉnh sửa hình ảnh. |

Một provider có thể cung cấp nhiều loại model hoặc chỉ hỗ trợ một số loại. Trong Spring AI, mỗi nhóm khả năng có thể có abstraction, integration và starter tương ứng. Không nên dùng chat model như thể nó tự động cung cấp embedding hay reranking.

## 10. Những lỗi nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách hiểu đúng |
|---|---|---|
| Cài starter là đã cài model | Starter là dependency Java; model có thể nằm trên dịch vụ từ xa hoặc runtime riêng. | Cần kiểm tra endpoint, model/deployment và hạ tầng thực tế. |
| Tên provider chính là tên model | Provider thường có nhiều model. | Cấu hình provider và model ID riêng. |
| Đổi model thì phải đổi toàn bộ code tích hợp | Nếu cùng provider và API tương thích, có thể chỉ cần đổi model ID/options. | Xác định thay đổi ở lớp model hay provider trước. |
| Đổi provider chỉ cần đổi model name | Provider có thể dùng giao thức, endpoint và xác thực khác. | Thay integration và cấu hình provider, rồi kiểm thử lại. |
| Hai model có tên gần giống sẽ có năng lực giống nhau | Phiên bản, cách huấn luyện và tính năng có thể khác. | Đánh giá bằng bộ dữ liệu và tiêu chí của ứng dụng. |
| Dùng abstraction chung nghĩa là mọi tính năng đều giống nhau | Abstraction không thể loại bỏ khác biệt năng lực và giao thức. | Kiểm tra feature support theo model/provider cụ thể. |
| Local model luôn miễn phí | Có thể không trả phí API nhưng vẫn tốn máy chủ, GPU, điện, lưu trữ và vận hành. | Tính tổng chi phí sở hữu và bảo trì. |

## 11. Quan sát cấu hình thực tế

Để biết ứng dụng đang dùng lớp nào, hãy ghi nhận cấu hình theo cách có thể truy vết:

- Tên integration/starter và phiên bản dependency đã phân giải.
- Provider, endpoint hoặc region đã chọn (không ghi credential).
- Model ID hoặc deployment name được gửi trong request.
- Các tùy chọn sinh quan trọng như temperature và giới hạn output nếu có.
- Thời gian phản hồi, trạng thái lỗi và usage metadata khi provider trả về.
- Kết quả kiểm thử chất lượng sau khi thay đổi model hoặc provider.

Không log API key, access token hoặc dữ liệu cá nhân không cần thiết. Nếu endpoint chứa thông tin nội bộ, chỉ ghi phần định danh an toàn hoặc dùng nhãn môi trường thay cho URL đầy đủ.

Khi điều tra ứng dụng gọi nhầm model, hãy kiểm tra theo thứ tự:

1. Dependency graph có đúng integration/starter không?
2. Property source nào đang thắng: file cấu hình, profile, biến môi trường hay command-line?
3. Bean ChatModel nào được inject vào ChatClient?
4. Model ID/deployment name thực tế trong request là gì?
5. Provider có ánh xạ deployment alias đó tới model/version nào?

Tên bean hoặc tên biến trong code không đủ chứng minh model thực tế đang chạy. Khi provider dùng alias hoặc deployment, cần xem cấu hình triển khai phía provider để xác định model/version đích.

## 12. Bài tập thực hành

Xây dựng một service hỏi đáp nhỏ và mô tả rõ ba lớp tích hợp:

1. Chọn một provider có môi trường thử nghiệm phù hợp.
2. Thêm Spring AI starter/integration tương ứng và để BOM quản lý phiên bản.
3. Cấu hình endpoint và credential bằng biến môi trường hoặc secret.
4. Cấu hình một model ID hoặc deployment name mà provider cung cấp.
5. Dùng ChatClient gửi một câu hỏi và ghi nhận metadata phù hợp.
6. Thay model trong cùng provider, sau đó so sánh chất lượng và độ trễ.
7. Nếu có điều kiện, thử provider khác và xác định dependency, credential, endpoint cùng model identifier nào phải đổi.
8. Viết một bảng ghi rõ thư viện, provider, model/deployment và phiên bản/cấu hình thực tế.

Kết quả cần có là một lời gọi Spring AI chạy được, cấu hình không chứa secret trong source code và tài liệu chỉ rõ ứng dụng đang dùng integration nào, dịch vụ nào và model nào.

## 13. Những điểm cần nhớ

- Thư viện tích hợp là dependency và adapter mà ứng dụng Java sử dụng.
- Provider là dịch vụ hoặc hạ tầng nhận request, xử lý xác thực, quota và định tuyến.
- Model là thành phần AI thực hiện suy luận; model được chọn bằng ID, tag hoặc deployment name tùy provider.
- Thêm starter không có nghĩa model đã được tải hoặc dịch vụ đã sẵn sàng.
- Một provider có thể cung cấp nhiều model; cùng một họ model có thể được triển khai qua các provider khác nhau.
- Spring AI abstraction giúp thống nhất cách gọi, nhưng không làm các provider/model có tính năng và chất lượng giống nhau.
- Khi thay model hoặc provider, cần xác minh cấu hình thực tế và chạy lại kiểm thử phù hợp.
