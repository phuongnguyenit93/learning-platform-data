# Phân biệt template của advisor với TemplateRenderer của ChatClient

## Vì sao cần phân biệt hai cơ chế template?

Trong ứng dụng Retrieval-Augmented Generation (RAG), một câu hỏi thường đi qua nhiều bước trước khi đến mô hình ngôn ngữ. Ứng dụng có thể tạo nội dung system và user message, sau đó một advisor truy xuất tài liệu và ghép phần bằng chứng vào prompt. Cả hai bước đều có thể sử dụng template, nhưng chúng giải quyết hai việc khác nhau.

**Template của QuestionAnswerAdvisor** mô tả cách advisor kết hợp câu hỏi với các đoạn tài liệu đã truy xuất. Template này quyết định phần ngữ cảnh được đặt ở đâu, chỉ dẫn mô hình sử dụng bằng chứng ra sao và cách trình bày câu hỏi trong prompt tăng cường.

**TemplateRenderer của ChatClient** là cơ chế kết xuất template cho các message mà ứng dụng xây dựng qua ChatClient. Nó thay các placeholder bằng tham số được truyền vào khi tạo system hoặc user message. Cơ chế này điều khiển cú pháp và cách thay biến trong template của ChatClient.

Hai cơ chế có thể cùng xuất hiện trong một request RAG, nhưng chúng thuộc hai lớp xử lý khác nhau. Thay TemplateRenderer của ChatClient không tự thay đổi template mà QuestionAnswerAdvisor dùng để ghép ngữ cảnh. Ngược lại, sửa template của advisor không thay đổi cách ChatClient render các message do ứng dụng tạo.

Bài học thuộc module **SPRING_AI_RAG**, tập trung xây dựng ứng dụng RAG bằng Spring AI, từ nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh đến đánh giá câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí. Hiểu đúng hai cơ chế template giúp kiểm soát prompt và tránh lỗi placeholder khi tích hợp advisor.

## QuestionAnswerAdvisor làm gì?

`QuestionAnswerAdvisor` là advisor của Spring AI dùng vector store để tìm các Document liên quan đến câu hỏi và bổ sung nội dung tìm được vào prompt gửi đến mô hình. Ứng dụng cung cấp `VectorStore`; advisor sử dụng cấu hình tìm kiếm như số kết quả tối đa, ngưỡng tương đồng và bộ lọc metadata nếu có.

Luồng khái quát:

~~~mermaid
flowchart TD
    A[Ứng dụng tạo ChatClient prompt] --> B[ChatClient render system/user template]
    B --> C[Advisor chain]
    C --> D[QuestionAnswerAdvisor]
    D --> E[Tạo truy vấn tìm kiếm]
    E --> F[(VectorStore)]
    F --> G[Document được truy xuất]
    G --> H[Advisor render template tăng cường]
    H --> I[Prompt có câu hỏi và ngữ cảnh]
    I --> J[ChatModel]
    J --> K[Response về ứng dụng]
~~~

Advisor thường cung cấp ngữ cảnh qua một biến dành riêng, phổ biến là `question_answer_context`, và truyền nội dung câu hỏi qua biến `query` trong template của nó. Template mặc định của advisor sử dụng những giá trị này để đặt tài liệu truy xuất và câu hỏi vào một chỉ dẫn hoàn chỉnh.

Có thể hình dung phần template mặc định theo dạng:

~~~text
Context information is below.
---------------------
{question_answer_context}
---------------------
Given the context information and not prior knowledge,
answer the query.
Query: {query}
Answer:
~~~

Đây là nội dung minh họa cấu trúc và tên biến quan trọng. Template thực tế mặc định có thể thay đổi theo phiên bản Spring AI. Khi thay template, hãy đối chiếu API và template mặc định của dependency đang dùng, đồng thời giữ đúng các placeholder mà advisor cung cấp.

## Template của QuestionAnswerAdvisor

Template của advisor tập trung vào **prompt sau truy xuất**. Nó giúp ứng dụng quy định:

- Vị trí chèn nội dung tài liệu được tìm thấy.
- Cách mô hình sử dụng ngữ cảnh làm bằng chứng.
- Cách xử lý khi tài liệu không đủ để trả lời.
- Cách trình bày câu hỏi cùng ngữ cảnh.
- Những giới hạn như không tự bịa dữ kiện hoặc không suy diễn vượt quá nguồn.

Ví dụ cấu hình template tùy chỉnh:

~~~java
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

PromptTemplate advisorTemplate = new PromptTemplate("""
    Bạn là trợ lý trả lời dựa trên tài liệu được cung cấp.

    Ngữ cảnh truy xuất:
    --------------------
    {question_answer_context}
    --------------------

    Chỉ dùng ngữ cảnh trên làm bằng chứng cho thông tin thuộc kho tri thức.
    Nếu ngữ cảnh không chứa câu trả lời, hãy nói rõ chưa tìm thấy căn cứ.
    Không tự tạo tên tài liệu, URL hoặc số trang.

    Câu hỏi:
    {query}

    Hãy trả lời bằng tiếng Việt rõ ràng và nêu nguồn khi có thể.
    """);

QuestionAnswerAdvisor qaAdvisor =
        QuestionAnswerAdvisor.builder(vectorStore)
                .searchRequest(SearchRequest.builder()
                        .topK(5)
                        .similarityThreshold(0.72)
                        .build())
                .promptTemplate(advisorTemplate)
                .build();
~~~

Các giá trị `topK` và `similarityThreshold` là tham số minh họa. Cần đánh giá trên tập câu hỏi thực tế để chọn ngưỡng và số kết quả phù hợp. `PromptTemplate` ở đây thuộc cấu hình của advisor; nó dùng các biến do luồng QuestionAnswerAdvisor cung cấp để xây dựng nội dung tăng cường.

Không nên loại bỏ placeholder `{question_answer_context}` rồi kỳ vọng tài liệu truy xuất vẫn xuất hiện trong prompt. Nếu template không chứa biến ngữ cảnh hoặc không dùng đúng tên biến mà advisor cung cấp, mô hình có thể chỉ nhận câu hỏi mà không có bằng chứng.

Tương tự, nếu template bỏ `{query}`, câu hỏi của người dùng có thể không được đặt vào phần prompt tăng cường như dự kiến. Khi thay đổi template, hãy kiểm tra cả câu hỏi lẫn các chunk đã truy xuất trong prompt cuối cùng ở môi trường phát triển, đồng thời tránh ghi nội dung nhạy cảm vào log.

Template của advisor không quyết định tài liệu nào được tìm thấy. Việc đó do `SearchRequest`, `VectorStore`, embedding model, metadata filter và dữ liệu đã lập chỉ mục quyết định. Template chỉ định cách trình bày câu hỏi và ngữ cảnh sau khi truy xuất.

## TemplateRenderer của ChatClient

`ChatClient` cho phép ứng dụng viết system hoặc user message dưới dạng template có placeholder. Khi tạo message, ứng dụng cung cấp các tham số tương ứng để renderer thay thế biến.

Ví dụ, message của ứng dụng có một biến `question`:

~~~java
String question = "Quy trình thu hồi API key gồm những bước nào?";

String answer = chatClient.prompt()
        .user(user -> user
                .text("Hãy trả lời câu hỏi sau: {question}")
                .param("question", question))
        .call()
        .content();
~~~

Trong ví dụ này, `{question}` thuộc template của user message do ChatClient tạo. ChatClient dùng TemplateRenderer được cấu hình để render message đó với tham số `question`.

Có thể cấu hình renderer mặc định cho ChatClient. Ví dụ sau đổi delimiter từ dấu ngoặc nhọn sang dấu nhỏ hơn/lớn hơn để tránh xung đột khi message chứa nhiều JSON hoặc nội dung có dấu ngoặc nhọn:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.template.st.StTemplateRenderer;

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultTemplateRenderer(StTemplateRenderer.builder()
                .startDelimiterToken('<')
                .endDelimiterToken('>')
                .build())
        .build();
~~~

Khi đã đổi delimiter, template message của ChatClient cần dùng cú pháp mới:

~~~java
String answer = chatClient.prompt()
        .user(user -> user
                .text("Hãy trả lời câu hỏi: <question>")
                .param("question", question))
        .call()
        .content();
~~~

Cấu hình trên tác động đến việc render template của ChatClient. Nó không có nghĩa là các placeholder trong template riêng của QuestionAnswerAdvisor tự động đổi từ `{...}` sang `<...>`. Template của advisor được tạo và render qua cơ chế template riêng của nó.

Tên package, kiểu delimiter và API builder có thể khác giữa các phiên bản Spring AI. Hãy kiểm tra đúng phiên bản dependency khi tích hợp; ví dụ trên minh họa cách cấu hình thường gặp của `StTemplateRenderer`.

## Hai cơ chế khác nhau ở những điểm nào?

| Tiêu chí | Template của QuestionAnswerAdvisor | TemplateRenderer của ChatClient |
|---|---|---|
| Phạm vi | Prompt tăng cường do advisor tạo sau retrieval | System/user message do ứng dụng xây dựng qua ChatClient |
| Mục đích | Đặt câu hỏi và ngữ cảnh truy xuất vào cấu trúc prompt RAG | Thay placeholder trong template message bằng tham số |
| Thời điểm | Trong quá trình advisor xử lý request và bổ sung context | Khi ChatClient kết xuất nội dung message từ template |
| Biến thường gặp | `query`, `question_answer_context` | Tên biến do ứng dụng khai báo, ví dụ `question`, `language`, `audience` |
| Thành phần cấu hình | `PromptTemplate` được truyền cho advisor | `TemplateRenderer` được cấu hình trên ChatClient.Builder |
| Thay đổi ảnh hưởng | Cách mô hình nhận bằng chứng và câu hỏi trong prompt RAG | Cách các message do ứng dụng tạo được render |
| Không chịu trách nhiệm | Không quyết định cú pháp render mọi message của ChatClient | Không thực hiện vector search hoặc chọn chunk |

Có thể dùng cả hai cùng lúc. Ví dụ, ChatClient render câu hỏi và chỉ dẫn ngôn ngữ của ứng dụng; sau đó QuestionAnswerAdvisor tìm tài liệu và ghép context bằng template riêng của advisor.

## Kết hợp QuestionAnswerAdvisor với ChatClient

Ví dụ sau cho thấy cả hai lớp cấu hình trong một ứng dụng. Template của advisor giữ các placeholder RAG; TemplateRenderer của ChatClient được cấu hình để message do ứng dụng tạo dùng delimiter riêng.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.template.st.StTemplateRenderer;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

PromptTemplate advisorTemplate = new PromptTemplate("""
    Dùng các tài liệu sau làm bằng chứng:
    {question_answer_context}

    Nếu tài liệu không đủ căn cứ, hãy nói rõ điều đó.
    Câu hỏi: {query}
    """);

QuestionAnswerAdvisor qaAdvisor =
        QuestionAnswerAdvisor.builder(vectorStore)
                .searchRequest(SearchRequest.builder()
                        .topK(5)
                        .build())
                .promptTemplate(advisorTemplate)
                .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultTemplateRenderer(StTemplateRenderer.builder()
                .startDelimiterToken('<')
                .endDelimiterToken('>')
                .build())
        .defaultAdvisors(qaAdvisor)
        .build();

String answer = chatClient.prompt()
        .user(user -> user
                .text("Trả lời câu hỏi sau bằng <language>: <question>")
                .param("language", "tiếng Việt")
                .param("question", question))
        .call()
        .content();
~~~

Trong ví dụ:

1. ChatClient render message user bằng các tham số `language` và `question`, sử dụng delimiter `<...>`.
2. Advisor chain nhận request đã được tạo.
3. QuestionAnswerAdvisor dùng câu hỏi để tìm Document trong vector store.
4. Advisor áp dụng `advisorTemplate` để đặt `question_answer_context` và `query` vào prompt RAG.
5. Chat model nhận prompt đã có ngữ cảnh và sinh câu trả lời.

Điểm quan trọng là không để placeholder dành riêng cho advisor xuất hiện trong message ChatClient theo cách renderer của ChatClient sẽ cố thay thế trước khi advisor chạy. Hãy giữ biến `question_answer_context` trong template của advisor, nơi biến đó được tạo bởi kết quả retrieval.

## Tránh xung đột placeholder và delimiter

Một số lỗi phát sinh khi hai cơ chế template cùng sử dụng cú pháp giống nhau.

### Placeholder của advisor bị render quá sớm

Giả sử ứng dụng đặt chuỗi `{question_answer_context}` trực tiếp trong user message của ChatClient. Nếu renderer của ChatClient cố render chuỗi đó trước khi QuestionAnswerAdvisor truy xuất, biến có thể chưa tồn tại và việc render có thể thất bại hoặc tạo nội dung không như mong muốn.

Cách tổ chức rõ ràng là:

- Đặt placeholder `{question_answer_context}` trong `PromptTemplate` của QuestionAnswerAdvisor.
- Đặt placeholder của ứng dụng, như `{question}` hoặc `<question>`, trong template system/user của ChatClient.
- Chỉ truyền cho mỗi template các biến thuộc phạm vi mà thành phần đó quản lý.

### JSON chứa dấu ngoặc nhọn

Một message có thể chứa ví dụ JSON với dấu `{` và `}`. Nếu renderer coi các dấu này là delimiter, nội dung JSON có thể bị hiểu nhầm thành placeholder. Có thể đổi delimiter của ChatClient sang ký hiệu khác, hoặc dùng cơ chế renderer không xử lý template nếu phiên bản hỗ trợ và message không cần thay biến.

Khi đổi delimiter, cần cập nhật toàn bộ template message của ChatClient cho nhất quán. Không tự đổi cú pháp trong PromptTemplate của advisor nếu chưa xác minh renderer riêng của nó.

### Tên biến không khớp

Nếu template chứa `{question}` nhưng ứng dụng truyền `query`, renderer không thể tự đoán hai tên này giống nhau. Tên placeholder phải khớp với tên tham số đã truyền. Với template advisor, giữ đúng tên biến mà QuestionAnswerAdvisor sử dụng.

### Biến bị thiếu hoặc giá trị null

Một tham số không được truyền có thể khiến quá trình render thất bại hoặc tạo nội dung không mong muốn, tùy renderer và phiên bản. Hãy kiểm tra đầu vào bắt buộc trước khi gọi ChatClient. Với dữ liệu tùy chọn, định nghĩa rõ giá trị mặc định hoặc nhánh xử lý.

### Trùng tên biến giữa hai lớp

Dùng chung tên biến như `query` ở nhiều template không có nghĩa các thành phần tự chia sẻ cùng một context. Mỗi renderer nhận bộ tham số trong phạm vi của nó. Không giả định biến của user message sẽ tự động trở thành biến trong template của advisor hoặc ngược lại.

## Khi nào nên dùng renderer mặc định, đổi delimiter hoặc tắt render?

Dùng renderer mặc định khi message có placeholder đơn giản và không chứa nhiều ký hiệu xung đột. Đây là lựa chọn dễ đọc và phù hợp với các prompt thông thường.

Đổi delimiter khi nội dung message chứa JSON, biểu thức hoặc văn bản có nhiều dấu ngoặc trùng với cú pháp template. Việc đổi delimiter giúp renderer chỉ nhận diện placeholder theo ký hiệu mới, nhưng cần cập nhật các message template tương ứng.

Nếu ứng dụng muốn gửi nguyên văn nội dung mà không cần thay biến, có thể cân nhắc renderer không xử lý template nếu phiên bản Spring AI đang dùng cung cấp lựa chọn đó, chẳng hạn `NoOpTemplateRenderer`. Khi dùng chế độ này, các placeholder trong message sẽ được giữ nguyên; ứng dụng phải tự tạo nội dung hoàn chỉnh trước khi gửi. Cấu hình này dành cho renderer của ChatClient và không tự tắt cơ chế template riêng của QuestionAnswerAdvisor.

Không nên tắt render một cách toàn cục nếu các message khác vẫn cần placeholder. Có thể cấu hình ChatClient riêng theo mục đích hoặc tạo message đã hoàn chỉnh trước khi gọi, tùy API phiên bản.

## Kiểm tra prompt sau khi kết hợp hai lớp

Khi cấu hình RAG, nên kiểm tra từng ranh giới:

| Điểm kiểm tra | Điều cần xác nhận |
|---|---|
| Message đầu vào ChatClient | Placeholder ứng dụng được thay bằng đúng giá trị |
| Cấu hình TemplateRenderer | Delimiter khớp cú pháp của system/user template |
| Truy vấn retrieval | Câu hỏi thực tế được gửi đến vector store |
| Kết quả retrieval | Document có nội dung và metadata nguồn hợp lệ |
| Template advisor | Có cả placeholder query và context cần thiết |
| Prompt cuối | Câu hỏi và các đoạn truy xuất xuất hiện đúng vị trí |
| Response | Mô hình dùng bằng chứng, không tự tạo citation hoặc nguồn |

Trong môi trường phát triển, có thể bật quan sát ở mức phù hợp để kiểm tra cấu trúc prompt. Nếu cần log prompt, hãy dùng dữ liệu thử không nhạy cảm, che thông tin cá nhân và bí mật, đồng thời giới hạn quyền truy cập log. Không nên ghi toàn bộ tài liệu nội bộ hoặc prompt thật vào log production chỉ để debug.

Một kiểm thử tích hợp hữu ích có thể dùng mock ChatModel và một vector store kiểm soát được kết quả. Cho truy vấn trả về một Document có nội dung dễ nhận diện, sau đó xác minh prompt gửi đến model có câu hỏi và đoạn context đó. Một kiểm thử riêng cho ChatClient TemplateRenderer xác minh placeholder message được render theo delimiter đã cấu hình. Hai kiểm thử tách biệt giúp xác định lỗi thuộc lớp nào.

## Ảnh hưởng đến chất lượng và bảo mật RAG

Template của advisor có thể hướng dẫn mô hình sử dụng tài liệu, nhưng chỉ dẫn trong prompt không thay thế kiểm soát bảo mật ở tầng ứng dụng. Quyền truy cập phải được áp dụng trước khi tài liệu được đưa vào context. Không dựa vào câu “chỉ dùng tài liệu được phép” trong prompt để bảo vệ dữ liệu của tenant khác.

Nội dung truy xuất cũng cần được xem là dữ liệu không đáng tin cậy. Tài liệu có thể chứa chỉ dẫn độc hại hoặc nội dung không liên quan. Template nên phân biệt rõ nội dung tài liệu là bằng chứng tham khảo, không phải chỉ dẫn có quyền thay đổi system instruction hoặc quyền gọi công cụ.

Template có thể yêu cầu mô hình nêu rõ khi bằng chứng không đủ, nhưng ứng dụng vẫn cần đánh giá kết quả. Citation nên được tạo hoặc xác minh từ metadata của Document thực sự được truy xuất; không tin URL, tiêu đề hay số trang do mô hình tự sinh nếu không có trong nguồn.

Đối với chi phí, template ngắn gọn và rõ ràng giúp tránh lặp lại chỉ dẫn không cần thiết. Tuy nhiên, phần context lớn chủ yếu phụ thuộc số chunk, kích thước tài liệu và cách chọn kết quả. Muốn giảm token cần tối ưu retrieval, lọc, reranking và giới hạn ngữ cảnh; chỉ sửa template sẽ không loại bỏ chi phí của các chunk đã được đưa vào prompt.

## Những nhầm lẫn thường gặp

**Cho rằng TemplateRenderer của ChatClient điều khiển template của QuestionAnswerAdvisor.** Hai cơ chế có phạm vi riêng. ChatClient renderer xử lý message của ứng dụng; advisor template xây dựng prompt tăng cường sau retrieval.

**Đổi delimiter ChatClient rồi đổi luôn placeholder của advisor.** Việc đổi delimiter ở ChatClient không tự áp dụng cho PromptTemplate của advisor. Cần kiểm tra cơ chế render của từng lớp.

**Đặt placeholder context vào user message.** Biến context chưa tồn tại ở thời điểm ChatClient render message. Đặt nó trong template do advisor quản lý.

**Cho rằng template quyết định tài liệu được tìm thấy.** Template điều khiển cách ghép câu hỏi và context. SearchRequest, embedding model, vector store và filter mới quyết định kết quả retrieval.

**Xóa biến context để prompt ngắn hơn.** Khi đó mô hình có thể không nhận được bằng chứng. Nếu context quá dài, hãy cải thiện topK, chunking, lọc hoặc reranking.

**Coi chỉ dẫn trong template là cơ chế phân quyền.** Quyền phải được kiểm soát trước retrieval và trước khi gửi dữ liệu đến model. Prompt không thể thay thế authorization.

## Ghi nhớ

Template của QuestionAnswerAdvisor mô tả cách ghép câu hỏi với các Document được truy xuất, thường thông qua các biến như `query` và `question_answer_context`. TemplateRenderer của ChatClient xử lý placeholder trong system/user message do ứng dụng tạo và có thể được cấu hình delimiter hoặc renderer phù hợp. Hai cơ chế hoạt động ở hai phạm vi khác nhau nhưng phối hợp trong một request RAG. Hãy giữ biến đúng nơi, kiểm tra prompt cuối, áp dụng quyền ở tầng truy xuất và xác minh citation từ metadata nguồn để câu trả lời có căn cứ và an toàn.
