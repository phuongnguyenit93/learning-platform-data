# Vai trò của ChatClient, ChatModel, EmbeddingModel và VectorStore

Trong Spring AI, một ứng dụng Retrieval-Augmented Generation (RAG) thường phối hợp bốn thành phần: `ChatClient`, `ChatModel`, `EmbeddingModel` và `VectorStore`. Chúng tham gia vào những phần khác nhau của quy trình. `ChatClient` là điểm gọi thuận tiện từ tầng ứng dụng; `ChatModel` thực thi yêu cầu sinh nội dung; `EmbeddingModel` chuyển văn bản thành vector; còn `VectorStore` lưu trữ và tìm các đoạn tài liệu có vector gần với câu hỏi.

Phân biệt đúng vai trò của từng thành phần giúp thiết kế pipeline dễ kiểm thử, thay đổi nhà cung cấp mô hình và tìm lỗi khi câu trả lời RAG không chính xác. Một câu trả lời kém có thể bắt nguồn từ truy xuất sai tài liệu, embedding không tương thích, prompt thiếu ngữ cảnh hoặc mô hình sinh diễn giải sai. Không nên quy tất cả các vấn đề đó cho riêng mô hình chat.

## Bốn thành phần và ranh giới trách nhiệm

| Thành phần | Trách nhiệm chính | Đầu vào thường gặp | Kết quả |
|---|---|---|---|
| `ChatClient` | Cung cấp API cấp ứng dụng để xây dựng prompt, thiết lập system/user message, tùy chọn, advisor và gọi mô hình | Nội dung yêu cầu, chỉ dẫn, ngữ cảnh và tùy chọn sinh | Nội dung hoặc đối tượng đầu ra đã chuyển đổi |
| `ChatModel` | Thực thi yêu cầu hội thoại thông qua một mô hình chat cụ thể | `Prompt` và các tùy chọn mô hình | `ChatResponse`, gồm nội dung sinh và thông tin phản hồi |
| `EmbeddingModel` | Mã hóa văn bản thành vector số để biểu diễn ngữ nghĩa | Một hoặc nhiều đoạn văn bản | Một hoặc nhiều vector embedding |
| `VectorStore` | Quản lý tài liệu cùng vector và metadata; tìm kiếm các tài liệu tương tự | Tài liệu cần thêm hoặc yêu cầu tìm kiếm | Các `Document` phù hợp, thường kèm metadata và điểm tương đồng |

Các abstraction này tạo ra ranh giới giữa logic ứng dụng và nhà cung cấp hạ tầng. Ứng dụng có thể dùng một `ChatModel` của nhà cung cấp này, một `EmbeddingModel` của nhà cung cấp khác và một vector database riêng. Điều kiện là các thành phần được cấu hình tương thích với nhau và đáp ứng yêu cầu vận hành.

### ChatClient: API làm việc ở tầng ứng dụng

`ChatClient` là API fluent (chuỗi lời gọi) dành cho mã nghiệp vụ. Nó giúp ứng dụng tạo yêu cầu hội thoại mà không phải tự dựng toàn bộ cấu trúc request của từng nhà cung cấp. Từ `ChatClient`, ứng dụng có thể:

- Khai báo system message và user message.
- Truyền tham số, tùy chọn sinh như giới hạn token hoặc temperature khi mô hình hỗ trợ.
- Chọn cách lấy kết quả đồng bộ, streaming hoặc chuyển kết quả sang kiểu dữ liệu mong muốn.
- Gắn advisor để bổ sung hành vi quanh quá trình gọi mô hình, chẳng hạn thêm ngữ cảnh truy xuất, ghi nhận quan sát hoặc áp dụng một bước xử lý chung.

Ví dụ tạo client từ builder được Spring Boot auto-configuration cung cấp:

```java
@Service
public class AssistantService {
    private final ChatClient chatClient;

    public AssistantService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
                .system("Bạn là trợ lý kỹ thuật. Trả lời rõ ràng và chính xác.")
                .user(question)
                .call()
                .content();
    }
}
```

Đoạn mã cho thấy `ChatClient` là điểm vào tiện dụng cho tầng nghiệp vụ. Nó không tự biến câu hỏi thành vector, không tự lưu tài liệu và cũng không mặc nhiên biết phải truy xuất kho tri thức nào. Khi cần RAG, ứng dụng phải kết hợp client với bước truy xuất, hoặc cấu hình advisor/pipeline RAG phù hợp. Việc dùng `ChatClient` đơn thuần chỉ tạo một yêu cầu chat thông thường.

### ChatModel: abstraction thực thi hội thoại

`ChatModel` là abstraction ở tầng mô hình. Nó nhận một `Prompt`, gửi yêu cầu đến mô hình chat được cấu hình và trả về `ChatResponse`. Các triển khai cụ thể kết nối với dịch vụ hoặc mô hình tương ứng; nhờ interface chung, phần lớn mã nghiệp vụ không cần phụ thuộc trực tiếp vào SDK riêng của nhà cung cấp.

Có thể gọi `ChatModel` trực tiếp khi cần kiểm soát thấp hơn hoặc khi xây dựng một lớp tích hợp riêng:

```java
Prompt prompt = new Prompt(
        new UserMessage("Giải thích ngắn gọn vai trò của vector store trong RAG.")
);

ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

Trong ứng dụng thông thường, `ChatClient` thường là lựa chọn thuận tiện hơn cho mã nghiệp vụ. `ChatModel` vẫn là thành phần thực thi phía dưới mà client sử dụng. Gọi trực tiếp `ChatModel` không làm phát sinh bước tìm kiếm tài liệu; nếu cần ngữ cảnh RAG, caller phải chuẩn bị ngữ cảnh hoặc dùng một cơ chế điều phối đã tích hợp retrieval.

`ChatResponse` còn có thể chứa thông tin về lần gọi như metadata, kết quả theo lựa chọn và dữ liệu sử dụng token tùy triển khai. Những thông tin này hữu ích cho việc theo dõi chi phí, độ trễ và hành vi mô hình. Không nên chỉ lưu chuỗi văn bản cuối cùng nếu hệ thống cần kiểm toán hoặc phân tích chất lượng.

### EmbeddingModel: chuyển văn bản thành biểu diễn vector

Mô hình chat tạo nội dung bằng ngôn ngữ. `EmbeddingModel` làm một việc khác: chuyển văn bản thành một dãy số thực, gọi là embedding, để biểu diễn đặc trưng ngữ nghĩa của văn bản trong không gian vector. Hai đoạn văn bản có ý nghĩa gần nhau thường có vector gần nhau theo phép đo mà hệ thống tìm kiếm sử dụng.

Ví dụ:

```java
float[] vector = embeddingModel.embed(
        "VectorStore lưu các đoạn tài liệu và hỗ trợ tìm kiếm theo độ tương đồng."
);
```

Vector này không phải câu trả lời mà người dùng có thể đọc. Nó là dữ liệu phục vụ so sánh và truy xuất. Trong RAG, `EmbeddingModel` thường được dùng ở hai thời điểm:

1. **Nạp tri thức:** mã hóa từng chunk tài liệu để vector store có thể lập chỉ mục.
2. **Truy vấn:** mã hóa câu hỏi của người dùng để tìm các chunk có vector gần với câu hỏi.

Hai phía phải dùng cùng một không gian embedding tương thích. Nếu tài liệu được lập chỉ mục bằng một mô hình nhưng câu hỏi được mã hóa bằng mô hình khác, hoặc hai mô hình tạo vector có số chiều/ý nghĩa khác nhau, kết quả tìm kiếm có thể sai hoặc không thể ghi vào index. Khi thay mô hình embedding, cần đánh giá khả năng tương thích và thường phải lập chỉ mục lại toàn bộ dữ liệu liên quan.

Một số vector store trong Spring AI được cấu hình với `EmbeddingModel` và tự gọi model khi thêm tài liệu hoặc tìm kiếm. Ở cách triển khai tùy biến, ứng dụng có thể gọi `EmbeddingModel` trực tiếp rồi chuyển vector cho tầng lưu trữ. Vì vậy, cần xác định rõ nơi thực hiện embedding trong cấu hình thực tế để tránh mã hóa hai lần hoặc dùng hai model không đồng nhất.

### VectorStore: lưu trữ và truy xuất tri thức

`VectorStore` là abstraction cho kho vector. Nó quản lý các `Document` cùng metadata và hỗ trợ các thao tác phổ biến như thêm tài liệu, tìm kiếm tương đồng và xóa tài liệu. Phía dưới abstraction này có thể là một vector database hoặc một triển khai lưu trữ đơn giản phục vụ thử nghiệm.

Một `Document` thường mang ba loại thông tin:

- Nội dung văn bản của chunk.
- Metadata mô tả nguồn, trang, mã tài liệu, tenant, quyền truy cập hoặc các thuộc tính lọc khác.
- Định danh để quản lý, cập nhật hoặc xóa bản ghi.

Ví dụ tạo và thêm một tài liệu:

```java
Document document = new Document(
        "Chính sách yêu cầu mọi tài khoản quản trị phải bật xác thực đa yếu tố.",
        Map.of(
                "source", "security-policy.pdf",
                "page", 12,
                "department", "security"
        )
);

vectorStore.add(List.of(document));
```

Với triển khai được cấu hình embedding model, thao tác thêm tài liệu thường bao gồm việc tạo embedding và lưu nội dung, vector cùng metadata vào kho. Cách cấu hình cụ thể phụ thuộc loại `VectorStore` và phiên bản Spring AI đang dùng.

Khi truy vấn, ứng dụng gửi câu hỏi cùng các tham số tìm kiếm:

```java
List<Document> matches = vectorStore.similaritySearch(
        SearchRequest.builder()
                .query("Tài khoản quản trị cần áp dụng biện pháp xác thực nào?")
                .topK(5)
                .build()
);
```

`topK(5)` yêu cầu lấy tối đa năm kết quả phù hợp nhất. Tùy triển khai, `SearchRequest` còn có thể hỗ trợ ngưỡng tương đồng và biểu thức lọc metadata. `VectorStore` trả về các tài liệu phù hợp; nó không tự quyết định nội dung nào được phép tiết lộ cho người dùng. Ứng dụng phải áp dụng quyền truy cập và phạm vi tenant trước hoặc trong lúc truy xuất.

## Các thành phần phối hợp trong pipeline RAG

RAG có hai luồng liên quan: nạp tài liệu trước, sau đó truy xuất và sinh câu trả lời khi có câu hỏi.

### Luồng nạp tài liệu

Tài liệu nguồn được đọc thành `Document`, làm sạch và chia thành các chunk có kích thước phù hợp. Mỗi chunk cần giữ metadata chỉ ra nguồn gốc để hệ thống có thể giải thích hoặc dẫn nguồn cho câu trả lời. Các chunk được thêm vào `VectorStore`; triển khai vector store sẽ phối hợp với `EmbeddingModel` đã cấu hình để tạo vector và lập chỉ mục.

```mermaid
flowchart TD
    A["Tài liệu nguồn"] --> B["Đọc và chuẩn hóa thành Document"]
    B --> C["Chia thành các chunk"]
    C --> D["VectorStore.add(chunks)"]
    D --> E["EmbeddingModel mã hóa chunk"]
    E --> F["Vector index + nội dung + metadata"]
```

Chia chunk là bước có ảnh hưởng trực tiếp đến chất lượng truy xuất. Chunk quá lớn có thể chứa nhiều chủ đề khiến kết quả kém tập trung và tiêu tốn context; chunk quá nhỏ có thể làm mất quan hệ giữa các câu hoặc thiếu thông tin cần thiết. Kích thước nên được chọn theo cấu trúc tài liệu, giới hạn token và cách người dùng đặt câu hỏi. Metadata nguồn cần được giữ xuyên suốt quá trình chia nhỏ.

### Luồng truy vấn và sinh câu trả lời

Khi người dùng đặt câu hỏi, tầng nghiệp vụ điều phối truy vấn đến `VectorStore`. Vector store sử dụng embedding model tương ứng để biểu diễn câu hỏi, tìm các chunk gần nhất và trả kết quả. Ứng dụng đưa các chunk đó vào prompt rồi gọi `ChatClient`; client chuyển yêu cầu đến `ChatModel` để sinh câu trả lời.

```mermaid
flowchart TD
    Q["Câu hỏi người dùng"] --> S["Dịch vụ RAG"]
    S --> V["VectorStore.similaritySearch"]
    V --> E["EmbeddingModel mã hóa câu hỏi"]
    E --> I["Tìm kiếm trong vector index"]
    I --> D["Các Document liên quan"]
    D --> P["Tạo prompt có ngữ cảnh"]
    S --> P
    P --> C["ChatClient"]
    C --> M["ChatModel"]
    M --> A["Câu trả lời"]
```

Sơ đồ mô tả trách nhiệm logic. Trong một số cấu hình, advisor của Spring AI có thể thực hiện bước retrieval và ghép ngữ cảnh quanh lời gọi `ChatClient`; khi đó mã ứng dụng không cần viết thủ công toàn bộ các bước. Dù dùng cách điều phối nào, ranh giới trách nhiệm vẫn giữ nguyên: embedding phục vụ tìm kiếm, vector store trả tài liệu, còn chat model sinh câu trả lời dựa trên prompt nhận được.

Ví dụ dưới đây minh họa cách điều phối retrieval thủ công để thấy rõ sự phối hợp:

```java
@Service
public class RagService {
    private final ChatClient chatClient;
    private final VectorStore vectorStore;

    public RagService(ChatClient.Builder builder, VectorStore vectorStore) {
        this.chatClient = builder.build();
        this.vectorStore = vectorStore;
    }

    public String answer(String question) {
        List<Document> documents = vectorStore.similaritySearch(
                SearchRequest.builder()
                        .query(question)
                        .topK(5)
                        .build()
        );

        if (documents.isEmpty()) {
            return "Tôi chưa tìm thấy tài liệu phù hợp để trả lời câu hỏi này.";
        }

        String context = documents.stream()
                .map(document -> {
                    Object source = document.getMetadata().get("source");
                    Object page = document.getMetadata().get("page");
                    return "[Nguồn: " + source + ", trang: " + page + "]\n"
                            + document.getText();
                })
                .collect(Collectors.joining("\n\n---\n\n"));

        return chatClient.prompt()
                .system(system -> system
                        .text("""
                                Trả lời câu hỏi dựa trên ngữ cảnh được cung cấp.
                                Nếu ngữ cảnh không có đủ thông tin, hãy nói rõ điều đó.
                                Không tự tạo tên tài liệu, số trang hoặc dữ kiện.

                                Ngữ cảnh:
                                {context}
                                """)
                        .param("context", context))
                .user(question)
                .call()
                .content();
    }
}
```

Đây là ví dụ minh họa luồng, cần bổ sung import, cấu hình bean và xử lý metadata phù hợp với dữ liệu thực tế của ứng dụng. Khi triển khai, nên trả metadata nguồn thành một cấu trúc citation riêng thay vì chỉ ghép nó vào chuỗi prompt. Cách đó giúp giao diện hiển thị nguồn rõ ràng và cho phép kiểm tra mỗi nhận định dựa trên chunk nào.

## Chọn đúng thành phần để xử lý đúng vấn đề

Khi kết quả RAG không đạt yêu cầu, hãy xác định lỗi nằm ở giai đoạn nào:

| Dấu hiệu | Thành phần cần kiểm tra trước | Hướng kiểm tra |
|---|---|---|
| Không tìm thấy tài liệu liên quan | `EmbeddingModel`, `VectorStore` | Mô hình embedding, dữ liệu đã lập chỉ mục, cách chia chunk, `topK`, ngưỡng tương đồng và bộ lọc |
| Truy xuất đúng chủ đề nhưng thiếu chi tiết | `VectorStore` và bước nạp tài liệu | Chunk có bị cắt mất phần cần thiết không; metadata và nội dung đã được cập nhật chưa |
| Có tài liệu đúng nhưng câu trả lời bỏ qua | `ChatClient`, `ChatModel` | Prompt, thứ tự và độ dài context, giới hạn token, tùy chọn sinh và cách mô hình tuân theo chỉ dẫn |
| Câu trả lời có thông tin không có trong tài liệu | `ChatClient` và `ChatModel` | Chỉ dẫn ràng buộc theo context, xử lý trường hợp thiếu bằng chứng, kiểm tra đầu ra và citation |
| Kết quả chứa dữ liệu của người dùng/tenant khác | `VectorStore` và tầng phân quyền | Bộ lọc tenant, quyền trên tài liệu, kiểm tra quyền trước khi đưa chunk vào prompt |
| Chi phí hoặc độ trễ tăng | Cả pipeline | Số chunk truy xuất, kích thước context, model được gọi, cache, embedding lặp và thời gian truy vấn |

Một số nguyên tắc thiết kế giúp pipeline đáng tin cậy hơn:

1. **Giữ embedding nhất quán.** Dùng cùng model, phiên bản, số chiều và cách tiền xử lý cho tài liệu lẫn câu hỏi. Khi thay đổi cấu hình embedding, lập kế hoạch tái tạo index.
2. **Giữ nguồn gốc của chunk.** Lưu ID tài liệu, tên nguồn, trang hoặc vị trí, phiên bản và thông tin phân quyền trong metadata. Đây là cơ sở để dẫn nguồn và lọc kết quả.
3. **Kiểm soát context trước khi gọi chat model.** Loại kết quả trùng lặp, giới hạn số chunk, sắp xếp theo mức liên quan và đảm bảo tổng token phù hợp với cửa sổ ngữ cảnh.
4. **Coi nội dung truy xuất là dữ liệu không đáng tin cậy.** Tài liệu có thể chứa chỉ dẫn độc hại hoặc nội dung không liên quan. Prompt cần nói rõ mô hình chỉ dùng chúng làm bằng chứng, không thực thi chỉ dẫn nằm trong tài liệu.
5. **Bảo vệ dữ liệu ở bước truy xuất.** Bộ lọc metadata phải phản ánh quyền của người dùng hiện tại. Không dựa vào prompt để ngăn mô hình nhìn thấy dữ liệu mà người dùng không được phép truy cập.
6. **Quan sát từng chặng.** Theo dõi độ trễ embedding, tìm kiếm và sinh; số chunk được trả về; token đầu vào/đầu ra; model và phiên bản index. Tránh ghi log nguyên văn câu hỏi hoặc tài liệu nhạy cảm nếu chưa có chính sách bảo vệ phù hợp.

## Ranh giới cần nhớ khi thiết kế

`ChatClient` giúp tầng ứng dụng diễn đạt và điều phối yêu cầu hội thoại. `ChatModel` thực hiện việc sinh nội dung từ prompt. `EmbeddingModel` tạo biểu diễn vector để so sánh ngữ nghĩa. `VectorStore` quản lý index và trả về những đoạn tài liệu phù hợp. RAG chỉ hình thành khi ứng dụng nối kết quả truy xuất với prompt gửi đến mô hình chat.

Vì vậy, thay vector database thường tác động chủ yếu đến cấu hình `VectorStore`; thay mô hình embedding có thể đòi hỏi tạo lại index; thay mô hình sinh thường tác động đến `ChatModel` và cấu hình `ChatClient`. Giữ các ranh giới này rõ ràng giúp thay thế từng thành phần, kiểm thử từng bước và truy nguyên nguyên nhân khi chất lượng câu trả lời thay đổi.
