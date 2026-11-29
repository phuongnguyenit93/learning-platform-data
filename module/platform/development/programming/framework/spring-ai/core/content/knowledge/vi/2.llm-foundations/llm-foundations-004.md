# Phân biệt huấn luyện mô hình, suy luận và cung cấp ngữ cảnh

Khi tích hợp mô hình ngôn ngữ lớn (LLM) vào ứng dụng Spring Boot, ba khái niệm thường bị dùng lẫn là **huấn luyện mô hình**, **suy luận** và **cung cấp ngữ cảnh**. Chúng có liên quan nhưng giải quyết ba việc khác nhau:

- Huấn luyện tạo ra hoặc điều chỉnh các tham số của mô hình.
- Suy luận dùng một mô hình đã được huấn luyện để tạo kết quả từ đầu vào.
- Cung cấp ngữ cảnh đưa thông tin và chỉ dẫn phù hợp vào một lần suy luận để mô hình trả lời sát với yêu cầu và dữ liệu của ứng dụng.

Trong phạm vi `SPRING_AI_CORE`, ứng dụng thường gọi mô hình đã được nhà cung cấp huấn luyện thông qua Spring AI. Ứng dụng tập trung thiết kế prompt, chọn mô hình, bổ sung dữ liệu, xử lý kết quả và kiểm soát chất lượng. Hiểu đúng ranh giới này giúp chọn đúng giải pháp: không cần huấn luyện lại mô hình chỉ vì dữ liệu nghiệp vụ thay đổi, và cũng không nên kỳ vọng prompt có thể thay đổi kiến thức đã lưu trong trọng số mô hình.

## 1. Huấn luyện mô hình: học các tham số

Huấn luyện (training) là quá trình dùng tập dữ liệu và một mục tiêu tối ưu để điều chỉnh các tham số bên trong mô hình. Với LLM, các tham số này thường được gọi là *trọng số* (weights). Trong huấn luyện, hệ thống đưa các ví dụ qua mô hình, tính sai số theo mục tiêu đã chọn, rồi cập nhật trọng số bằng thuật toán tối ưu.

Có thể hình dung quy trình ở mức khái quát như sau:

1. Thu thập, làm sạch và chuẩn hóa dữ liệu huấn luyện.
2. Biến dữ liệu thành các mẫu mà mô hình có thể xử lý, thường thông qua tokenizer.
3. Cho mô hình dự đoán trên các mẫu và tính hàm mất mát (loss).
4. Tính gradient và cập nhật trọng số để giảm loss.
5. Đánh giá mô hình trên dữ liệu chưa dùng để huấn luyện, sau đó phát hành một phiên bản mô hình.

LLM thường trải qua nhiều giai đoạn. **Pretraining** học các mẫu ngôn ngữ và quan hệ trong dữ liệu quy mô lớn. Các giai đoạn hậu huấn luyện như supervised fine-tuning (SFT) hoặc tối ưu theo phản hồi giúp mô hình làm theo chỉ dẫn và thể hiện hành vi mong muốn tốt hơn. Fine-tuning là một dạng huấn luyện tiếp tục trên dữ liệu được chọn; nó có thể thay đổi trọng số của mô hình.

Huấn luyện thường cần dữ liệu được chuẩn bị cẩn thận, hạ tầng tính toán, quy trình đánh giá và quản lý phiên bản. Đây thường là công việc của nhà cung cấp mô hình hoặc đội ngũ ML chuyên trách. Một ứng dụng Spring Boot tiêu thụ API của nhà cung cấp không tự động huấn luyện mô hình khi gọi `ChatModel` hay `ChatClient`.

**Kết quả của huấn luyện là một phiên bản mô hình với bộ trọng số đã được học hoặc điều chỉnh.** Nếu muốn thay đổi kiến thức hoặc hành vi theo cách tồn tại xuyên suốt nhiều lần gọi, fine-tuning có thể là một lựa chọn, nhưng cần dữ liệu và đánh giá phù hợp. Fine-tuning không phải cách thuận tiện để cập nhật liên tục từng bản ghi trong cơ sở dữ liệu nghiệp vụ.

## 2. Suy luận: dùng mô hình để tạo kết quả

Suy luận (inference) là quá trình đưa đầu vào vào một mô hình đã có trọng số và nhận đầu ra. Với LLM dạng sinh, mô hình thường tạo câu trả lời từng token dựa trên các token đã nhận và những token vừa sinh ra. Trong một lần suy luận thông thường, trọng số mô hình không được cập nhật.

Một yêu cầu suy luận có thể gồm:

- Chỉ dẫn hệ thống xác định vai trò, mục tiêu và giới hạn của trợ lý.
- Câu hỏi hoặc yêu cầu của người dùng.
- Lịch sử hội thoại được ứng dụng gửi kèm.
- Tài liệu được truy xuất từ hệ thống dữ liệu.
- Các tùy chọn như model, giới hạn token đầu ra và tham số sinh.

Nhà cung cấp nhận yêu cầu, chạy mô hình và trả kết quả. Kết quả có thể là văn bản, dữ liệu có cấu trúc hoặc nội dung đa phương thức tùy mô hình và API. Cùng một prompt không nhất thiết luôn cho kết quả giống hệt nhau: tham số lấy mẫu, phiên bản mô hình, hạ tầng phục vụ và các yếu tố của nhà cung cấp đều có thể ảnh hưởng đến đầu ra. Đặt temperature thấp có thể làm kết quả ổn định hơn trong nhiều trường hợp, nhưng không phải cam kết về tính xác định tuyệt đối.

Trong Spring AI, `ChatModel` là abstraction cấp thấp để gọi một mô hình hội thoại. `Prompt` biểu diễn đầu vào gửi đến mô hình; `ChatResponse` chứa kết quả và metadata phản hồi. `ChatClient` cung cấp API fluent thuận tiện hơn để ghép chỉ dẫn, nội dung người dùng và xử lý kết quả.

Ví dụ dưới đây minh họa lời gọi cấp thấp theo API phổ biến của Spring AI 1.x. Tên package hoặc một số chữ ký có thể thay đổi giữa các phiên bản Spring AI, vì vậy cần đối chiếu với phiên bản dependency của ứng dụng.

```java
import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
public class BasicInferenceService {

    private final ChatModel chatModel;

    public BasicInferenceService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String answer(String question) {
        Prompt prompt = new Prompt(List.of(
            new SystemMessage("Bạn là trợ lý kỹ thuật. Trả lời rõ ràng bằng tiếng Việt."),
            new UserMessage(question)
        ));

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

Đoạn mã trên gửi hai message đến mô hình đã cấu hình. Nó thực hiện **suy luận**; nó không huấn luyện lại mô hình và cũng không tự truy vấn dữ liệu nội bộ của ứng dụng. Nếu câu hỏi cần kiến thức riêng của doanh nghiệp, ứng dụng phải đưa dữ liệu liên quan vào prompt hoặc cung cấp một cơ chế truy xuất phù hợp.

## 3. Cung cấp ngữ cảnh: đưa thông tin liên quan vào lần gọi

Ngữ cảnh (context) là thông tin mà mô hình được cung cấp để hiểu yêu cầu và tạo câu trả lời trong một lần suy luận. Ngữ cảnh có thể chứa chỉ dẫn, dữ liệu, lịch sử hội thoại và kết quả từ các bước xử lý trước đó. Cung cấp ngữ cảnh không đồng nghĩa với huấn luyện: nội dung được gửi trong prompt không tự động trở thành trọng số mới của mô hình.

Ví dụ, mô hình có thể đã biết khái niệm chung về chính sách đổi trả, nhưng không biết chính sách hiện hành của một cửa hàng cụ thể. Ứng dụng có thể lấy chính sách từ cơ sở dữ liệu rồi gửi phần liên quan cùng câu hỏi. Mô hình dùng nội dung đó để trả lời trong lần gọi hiện tại.

Ngữ cảnh thường được tạo từ một hoặc nhiều nguồn:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| System message | Đặt vai trò và nguyên tắc chung cho lượt gọi | “Trả lời bằng tiếng Việt; nêu rõ khi thiếu dữ liệu.” |
| User message | Truyền yêu cầu cụ thể | “Đơn hàng này có được đổi không?” |
| Conversation history | Giữ mạch hội thoại khi ứng dụng gửi các lượt trước | Câu hỏi làm rõ và câu trả lời trước đó |
| Retrieved documents | Bổ sung kiến thức riêng hoặc mới cập nhật | Chính sách đổi trả, hướng dẫn sản phẩm |
| Tool result | Đưa kết quả từ một thao tác có kiểm soát vào hội thoại | Trạng thái đơn hàng do backend truy vấn |

Ngữ cảnh có giới hạn. Mô hình chỉ có thể xử lý lượng token nằm trong cửa sổ ngữ cảnh (context window) mà phiên bản và cấu hình đang dùng hỗ trợ. Chỉ dẫn, lịch sử, tài liệu truy xuất và phần đầu ra đều tiêu thụ ngân sách token theo cách phụ thuộc vào API và mô hình. Vì vậy, gửi toàn bộ dữ liệu có sẵn thường vừa tốn chi phí vừa làm tăng nhiễu. Ứng dụng nên chọn phần liên quan, loại bỏ nội dung trùng lặp và dành đủ chỗ cho câu trả lời.

### 3.1. Prompting và RAG

Với dữ liệu nhỏ hoặc đã có sẵn trong luồng xử lý, ứng dụng có thể truyền trực tiếp nội dung vào prompt. Khi dữ liệu lớn, thay đổi thường xuyên hoặc cần tìm theo câu hỏi, một kiến trúc phổ biến là Retrieval-Augmented Generation (RAG):

1. Chia tài liệu thành các đoạn (chunks) có kích thước phù hợp và lưu nội dung cùng metadata.
2. Tạo embedding cho các đoạn và lưu vector vào vector store. Việc gọi embedding model để tạo vector là một lần suy luận của embedding model; thao tác này tự nó không phải huấn luyện LLM sinh văn bản.
3. Khi có câu hỏi, tạo embedding cho truy vấn rồi tìm các đoạn liên quan.
4. Đưa các đoạn được chọn vào prompt cùng câu hỏi.
5. Gọi LLM để sinh câu trả lời dựa trên ngữ cảnh vừa truy xuất.

Sơ đồ dưới đây phân biệt đường chuẩn bị dữ liệu với đường xử lý câu hỏi trực tuyến:

```mermaid
flowchart TD
    A[Tài liệu nghiệp vụ] --> B[Chia đoạn và tạo embedding]
    B --> C[(Vector store)]
    Q[Câu hỏi người dùng] --> R[Tạo embedding truy vấn]
    R --> S[Truy xuất đoạn liên quan]
    C --> S
    S --> P[Ghép prompt và ngữ cảnh]
    Q --> P
    P --> I[Suy luận qua ChatModel]
    I --> O[Câu trả lời]
    T[Huấn luyện hoặc fine-tuning] -.-> M[Phiên bản mô hình]
    M --> I
```

RAG không làm cho LLM học các tài liệu như một đợt huấn luyện. Nó tìm tài liệu vào thời điểm xử lý câu hỏi và đưa các đoạn được chọn vào ngữ cảnh. Khi tài liệu nguồn thay đổi, hệ thống có thể cập nhật chỉ mục và vector store mà không phải fine-tune LLM, miễn là mô hình embedding và cấu trúc chỉ mục vẫn tương thích.

### 3.2. Đưa ngữ cảnh vào prompt bằng Spring AI

`ChatClient` giúp xây dựng prompt theo cách dễ đọc. Ví dụ sau giả định một thành phần khác đã truy xuất tài liệu và truyền `retrievedContext` vào service:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class PolicyAssistant {

    private final ChatClient chatClient;

    public PolicyAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question, String retrievedContext) {
        return chatClient.prompt()
            .system("""
                Bạn là trợ lý hỗ trợ chính sách cửa hàng.
                Dùng ngữ cảnh được cung cấp để trả lời câu hỏi.
                Nếu ngữ cảnh không đủ để kết luận, hãy nói rõ điều còn thiếu.
                Không tự tạo ra điều khoản, thời hạn hoặc con số.
                """)
            .user(user -> user.text("""
                NGỮ CẢNH THAM KHẢO:
                <context>
                {context}
                </context>

                CÂU HỎI:
                {question}
                """)
                .param("context", retrievedContext)
                .param("question", question))
            .call()
            .content();
    }
}
```

Trong ví dụ này, `ChatClient` tạo yêu cầu suy luận; phần `retrievedContext` chỉ là dữ liệu bổ sung của yêu cầu. Service chưa thực hiện truy xuất tài liệu, chưa huấn luyện mô hình và cũng chưa xác minh rằng nội dung trả lời là đúng. Trong ứng dụng thực tế, cần kiểm tra trường hợp không tìm thấy tài liệu, giới hạn số đoạn được đưa vào prompt và giữ lại định danh nguồn để có thể hiển thị hoặc kiểm tra căn cứ của câu trả lời.

Nếu cần kiểm soát chi tiết hơn, có thể xây dựng `Prompt` trực tiếp rồi gọi `ChatModel`. Nếu cần luồng phản hồi, structured output hoặc đa phương thức, vẫn phải xác định rõ dữ liệu nào là chỉ dẫn, dữ liệu nào là ngữ cảnh và dữ liệu nào là đầu ra cần kiểm tra. Cách truyền dữ liệu thay đổi theo API, nhưng ranh giới giữa training, inference và context vẫn giữ nguyên.

## 4. Phân biệt ba khái niệm trong tình huống thực tế

Giả sử một cửa hàng thay đổi chính sách đổi trả từ 30 ngày thành 14 ngày. Có ba cách can thiệp khác nhau:

- **Huấn luyện hoặc fine-tuning:** đưa ví dụ và dữ liệu chính sách vào một quy trình huấn luyện có kiểm soát để tạo phiên bản mô hình mới. Cách này tác động đến trọng số và cần đánh giá, phát hành phiên bản.
- **Suy luận:** gửi câu hỏi “Chính sách đổi trả là bao lâu?” đến mô hình. Nếu không có dữ liệu chính sách trong đầu vào, mô hình có thể chỉ trả lời theo kiến thức đã học hoặc phỏng đoán.
- **Cung cấp ngữ cảnh:** truy vấn chính sách đang có hiệu lực từ nguồn dữ liệu của cửa hàng, sau đó đưa đoạn “khách hàng có thể đổi trả trong vòng 14 ngày...” vào prompt. Mô hình có căn cứ cập nhật cho lần trả lời đó.

Trong phần lớn ứng dụng hỏi đáp về dữ liệu nghiệp vụ thay đổi thường xuyên, cung cấp ngữ cảnh qua truy xuất thường phù hợp hơn việc fine-tune mỗi khi dữ liệu thay đổi. Fine-tuning phù hợp hơn khi cần điều chỉnh hành vi, định dạng hoặc năng lực theo các ví dụ ổn định và có chất lượng. Hai cách có thể kết hợp: fine-tune để định hình hành vi chung, RAG để cung cấp thông tin hiện hành.

| Câu hỏi cần giải quyết | Hướng tiếp cận thường phù hợp |
|---|---|
| Muốn mô hình học một hành vi hoặc mẫu đầu ra ổn định từ nhiều ví dụ | Fine-tuning hoặc một quy trình huấn luyện phù hợp |
| Muốn trả lời dựa trên dữ liệu riêng, mới cập nhật hoặc cần dẫn nguồn | Truy xuất dữ liệu và cung cấp ngữ cảnh (thường là RAG) |
| Muốn tạo câu trả lời cho một yêu cầu đã có đủ thông tin đầu vào | Suy luận qua `ChatModel` hoặc `ChatClient` |
| Muốn giữ mạch hội thoại qua nhiều lượt | Ứng dụng lưu và gửi lịch sử phù hợp, hoặc dùng cơ chế memory được cấu hình rõ ràng |

Không có lựa chọn nào tự động giải quyết mọi vấn đề. Prompt tốt không thay thế xác thực quyền truy cập dữ liệu; RAG không đảm bảo tài liệu được truy xuất là đúng; fine-tuning không đảm bảo mô hình luôn nhớ chính xác mọi dữ kiện; và suy luận không đảm bảo câu trả lời luôn đúng.

## 5. Những điểm cần kiểm soát khi cung cấp ngữ cảnh

**Chất lượng và độ mới của dữ liệu.** Chỉ đưa vào các nguồn có thẩm quyền, còn hiệu lực và phù hợp với câu hỏi. Nếu tài liệu có ngày hiệu lực hoặc phiên bản, nên lưu metadata đó và dùng nó khi truy xuất. Khi không có kết quả đủ tốt, ứng dụng nên cho phép mô hình nói rằng chưa đủ thông tin.

**Ngân sách token.** Chọn số lượng và độ dài đoạn truy xuất dựa trên giới hạn của mô hình, độ dài lịch sử và yêu cầu đầu ra. Đoạn quá ngắn có thể mất điều kiện quan trọng; đoạn quá dài có thể chứa nhiều thông tin không liên quan. Cần thử nghiệm chiến lược chia đoạn và xếp hạng với tập câu hỏi đại diện.

**Ranh giới tin cậy.** Tài liệu truy xuất và nội dung người dùng đều có thể chứa chỉ dẫn độc hại hoặc prompt injection. Hãy xem chúng là dữ liệu tham khảo, đánh dấu ranh giới rõ ràng trong prompt và không cho phép văn bản trong tài liệu tự cấp quyền gọi công cụ hay truy cập hệ thống. Quyền truy cập phải được backend xác thực trước khi truy xuất và trước mọi thao tác có tác động.

**Dữ liệu nhạy cảm.** Chỉ truy xuất những gì người dùng được phép xem và mô hình thực sự cần. Tránh đưa mật khẩu, khóa API, thông tin cá nhân không cần thiết hoặc dữ liệu bí mật vào prompt. Kiểm tra chính sách lưu trữ và sử dụng dữ liệu của nhà cung cấp mô hình; không giả định mọi provider có cùng cách xử lý dữ liệu gửi lên.

**Khả năng kiểm tra.** Lưu phiên bản prompt, model/provider, tham số suy luận, định danh tài liệu đã truy xuất, thời gian xử lý và metadata sử dụng token khi phù hợp. Cần che hoặc loại bỏ dữ liệu nhạy cảm khỏi log. Các thông tin này giúp tái hiện luồng xử lý và phân biệt lỗi truy xuất với lỗi sinh câu trả lời.

## 6. Kiểm thử và đánh giá

Vì đầu ra LLM có thể không tất định, kiểm thử không nên chỉ so sánh một câu trả lời dài với một chuỗi cố định. Nên chia kiểm thử thành các phần có thể kiểm soát:

1. **Kiểm thử chuẩn bị ngữ cảnh:** với câu hỏi mẫu, xác minh backend truy xuất đúng tài liệu, tôn trọng quyền truy cập, loại bỏ tài liệu hết hiệu lực và giới hạn số đoạn.
2. **Kiểm thử ghép prompt:** xác minh system instruction, câu hỏi và dữ liệu tham khảo được đặt đúng vị trí; nội dung người dùng không thể ghi đè các quy tắc bảo mật của backend.
3. **Kiểm thử tích hợp mô hình:** dùng mock hoặc stub cho các kiểm thử service thông thường; dành kiểm thử tích hợp riêng cho provider thật để kiểm tra cấu hình, kết nối, timeout và cấu trúc phản hồi.
4. **Đánh giá chất lượng:** chuẩn bị bộ câu hỏi có đáp án hoặc tiêu chí chấm; đánh giá độ đúng, mức độ bám nguồn, khả năng nêu thiếu thông tin và hành vi khi không tìm thấy tài liệu.
5. **Kiểm thử lỗi:** bao gồm provider không khả dụng, giới hạn tốc độ, timeout, phản hồi rỗng, tài liệu không liên quan và prompt vượt giới hạn token.

Với Spring AI, có thể tách lớp truy xuất khỏi lớp gọi `ChatClient` để kiểm thử mỗi trách nhiệm độc lập. Khi cần kiểm tra hành vi thực tế của provider, ghi nhận model và cấu hình đã dùng vì thay đổi phiên bản mô hình có thể làm kết quả thay đổi dù mã ứng dụng không đổi.

## 7. Các hiểu nhầm thường gặp

- **“Gửi tài liệu trong prompt là huấn luyện mô hình.”** Không đúng. Đó là cung cấp ngữ cảnh cho lần suy luận hiện tại; trọng số không được cập nhật bởi thao tác này.
- **“Tạo embedding là fine-tuning LLM.”** Không đúng. Tạo embedding là dùng một mô hình embedding để biến văn bản thành vector; việc lập chỉ mục vector là bước chuẩn bị cho truy xuất.
- **“Đã lưu lịch sử hội thoại thì mô hình tự nhớ.”** Không đúng trong một tích hợp stateless thông thường. Ứng dụng cần gửi lại lịch sử phù hợp hoặc cấu hình một cơ chế lưu trữ và nạp memory.
- **“RAG bảo đảm câu trả lời đúng.”** Không đúng. RAG chỉ cung cấp các đoạn được truy xuất; chất lượng còn phụ thuộc vào dữ liệu nguồn, chia đoạn, tìm kiếm, prompt và khả năng sử dụng bằng chứng của mô hình.
- **“Temperature bằng 0 khiến kết quả luôn giống hệt.”** Không thể bảo đảm điều đó trong mọi provider và mọi phiên bản. Cần đánh giá độ ổn định bằng các lần chạy thực tế.

## 8. Quy trình lựa chọn cho ứng dụng Spring AI

Khi thiết kế một chức năng AI, hãy bắt đầu từ câu hỏi ứng dụng cần giải quyết:

1. Nếu ứng dụng chỉ cần tạo nội dung từ đầu vào đã có, gọi `ChatModel` hoặc `ChatClient` để thực hiện suy luận.
2. Nếu mô hình cần biết dữ liệu riêng hoặc dữ liệu thường xuyên thay đổi, lấy dữ liệu từ nguồn có thẩm quyền rồi đưa phần liên quan vào `Prompt`; khi dữ liệu lớn, cân nhắc RAG.
3. Nếu cần thay đổi hành vi ổn định của mô hình qua nhiều yêu cầu, đánh giá fine-tuning bằng bộ dữ liệu đại diện và quy trình quản lý phiên bản.
4. Trong mọi trường hợp, kiểm tra quyền truy cập, giới hạn token, dữ liệu nhạy cảm, lỗi provider và chất lượng đầu ra.

Hãy nhớ ba câu hỏi tương ứng: **Mô hình đã học những gì?** thuộc về huấn luyện; **mô hình đang xử lý yêu cầu nào?** thuộc về suy luận; **mô hình đang được cung cấp những thông tin nào cho yêu cầu này?** thuộc về ngữ cảnh. Khi phân biệt được ba câu hỏi đó, ta có thể thiết kế ứng dụng Spring AI rõ trách nhiệm, dễ kiểm thử và cập nhật dữ liệu nghiệp vụ mà không nhầm lẫn giữa thay đổi dữ liệu với thay đổi mô hình.
