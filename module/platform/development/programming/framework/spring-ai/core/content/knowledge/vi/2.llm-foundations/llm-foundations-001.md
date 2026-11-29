# Mô hình ngôn ngữ lớn và cơ chế dự đoán token ở mức khái niệm

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích mô hình ngôn ngữ lớn (Large Language Model — LLM) làm gì khi nhận và sinh văn bản.
- Phân biệt token với từ, đồng thời hiểu vai trò của tokenizer và cửa sổ ngữ cảnh.
- Mô tả vòng lặp dự đoán token tiếp theo và những yếu tố làm đầu ra thay đổi.
- Liên hệ cơ chế đó với `Prompt`, `ChatModel`, `ChatClient` và `ChatResponse` trong Spring AI Core.

## 1. Mô hình ngôn ngữ lớn là gì?

Mô hình ngôn ngữ lớn là một mạng nơ-ron được huấn luyện trên lượng dữ liệu lớn để học các mẫu trong ngôn ngữ và dự đoán phần tiếp theo của một chuỗi đầu vào. Mô hình có thể nhận văn bản, mã nguồn hoặc những dạng dữ liệu khác tùy kiến trúc và cách nhà cung cấp triển khai. Trong bài này, ta tập trung vào cách một LLM xử lý và sinh văn bản.

Từ “lớn” thường nói đến quy mô của mô hình, chẳng hạn số lượng tham số, dữ liệu và tài nguyên tính toán dùng trong huấn luyện. Tham số là các giá trị số được điều chỉnh trong quá trình học. Chúng giúp mô hình biểu diễn những quan hệ và mẫu đã học; mô hình không đơn giản là một kho lưu trữ để tra lại nguyên văn mọi tài liệu từng thấy.

Có thể chia hoạt động thành hai giai đoạn:

- **Huấn luyện (training):** mô hình xử lý các ví dụ, dự đoán token tiếp theo và điều chỉnh tham số dựa trên sai lệch giữa dự đoán với dữ liệu huấn luyện. Sau giai đoạn tiền huấn luyện, nhiều mô hình còn được tinh chỉnh để làm theo chỉ dẫn, hội thoại hoặc tuân thủ định dạng mong muốn.
- **Suy luận (inference):** ứng dụng gửi đầu vào đến mô hình đã huấn luyện. Mô hình dùng tham số hiện có để tạo đầu ra cho yêu cầu đó; thông thường nó không tự cập nhật tham số sau mỗi câu hỏi.

Vì vậy, khi ứng dụng Spring Boot gọi một LLM, ứng dụng đang yêu cầu mô hình suy luận trên ngữ cảnh được gửi kèm. Nó không mặc nhiên thực hiện một truy vấn cơ sở dữ liệu, tìm kiếm Internet hay xác minh sự thật.

## 2. Văn bản được chuyển thành token

LLM không trực tiếp xử lý câu chữ như con người đọc trên màn hình. Trước khi đưa văn bản vào mô hình, một thành phần gọi là **tokenizer** chia văn bản thành các đơn vị gọi là **token**, rồi ánh xạ mỗi token thành một mã số (token ID).

Token không đồng nghĩa với một từ hoàn chỉnh. Tùy tokenizer và ngôn ngữ, một token có thể đại diện cho một từ, một phần của từ, dấu câu, khoảng trắng đi kèm, ký tự hoặc một đoạn mã. Vì thế, một câu có mười từ không nhất thiết có mười token. Các mô hình hoặc nhà cung cấp khác nhau cũng có thể dùng tokenizer khác nhau, nên số token của cùng một văn bản có thể khác nhau.

Ví dụ, câu `Spring AI giúp ứng dụng Java gọi mô hình AI.` được chuyển thành một dãy token ID. Cách chia cụ thể không cố định giữa mọi mô hình; không nên suy ra token ID hay số token chính xác chỉ bằng cách đếm từ trong câu.

Quá trình khái quát:

1. Ứng dụng tạo nội dung đầu vào, chẳng hạn chỉ dẫn và câu hỏi của người dùng.
2. Tokenizer chuyển nội dung thành các token ID.
3. Mô hình biến các ID thành biểu diễn số (embedding) để các lớp mạng nơ-ron xử lý.
4. Ở chiều sinh, mô hình tạo điểm số cho những token có thể xuất hiện tiếp theo. Bộ giải mã chọn token theo chiến lược sinh đã cấu hình.

Token có ý nghĩa thực tế đối với ứng dụng: nó ảnh hưởng đến giới hạn ngữ cảnh, độ dài đầu vào và đầu ra, thời gian xử lý cũng như chi phí ở những dịch vụ tính phí theo token.

## 3. Cơ chế dự đoán token tiếp theo

Trong cách sinh văn bản tự hồi quy (autoregressive) phổ biến, mô hình dự đoán token kế tiếp dựa trên chuỗi token đã có. Có thể biểu diễn ý tưởng này như sau:

\[
P(x_{t+1} \mid x_1, x_2, \ldots, x_t)
\]

Trong đó, `x₁ ... xₜ` là các token hiện có và `xₜ₊₁` là token cần dự đoán. Mô hình tính một phân phối xác suất trên tập token mà nó có thể phát ra. Nó không nhất thiết chọn từ có vẻ hợp lý nhất theo trực giác của con người; bộ giải mã áp dụng quy tắc lựa chọn để quyết định token kế tiếp.

Giả sử phần văn bản đang có là “Trời hôm nay”. Bảng dưới đây chỉ minh họa một phân phối giả định, không phải kết quả đo từ một mô hình cụ thể:

| Token ứng viên | Xác suất minh họa |
| --- | ---: |
| `mưa` | 0,52 |
| `nắng` | 0,21 |
| `đẹp` | 0,08 |
| Các token khác | 0,19 |

Sau khi chọn một token, mô hình nối token đó vào chuỗi hiện tại và dự đoán token tiếp theo dựa trên toàn bộ ngữ cảnh được phép sử dụng. Quá trình lặp lại cho đến khi mô hình phát ra token kết thúc, đạt giới hạn số token đầu ra hoặc gặp điều kiện dừng do hệ thống đặt ra.

```text
Ngữ cảnh hiện tại
       |
       v
Mô hình tính điểm cho token tiếp theo
       |
       v
Bộ giải mã chọn một token
       |
       v
Nối token vào chuỗi đầu ra
       |
       +------> còn được phép sinh? ------ Có ------> dự đoán tiếp
                         |
                        Không
                         |
                         v
                    Trả kết quả
```

Điểm cốt lõi là mô hình tạo câu trả lời theo từng bước. Một token vừa sinh trở thành một phần của ngữ cảnh cho bước kế tiếp. Do đó, lựa chọn ở đầu câu có thể ảnh hưởng đến cách phần còn lại được hình thành.

## 4. Transformer, attention và cửa sổ ngữ cảnh

Nhiều LLM hiện đại dựa trên kiến trúc **Transformer**. Một thành phần quan trọng của kiến trúc này là **self-attention**: khi xử lý một vị trí trong chuỗi, mô hình có thể tính mức liên quan giữa vị trí đó với những vị trí khác trong ngữ cảnh. Nhờ vậy, mô hình có thể sử dụng thông tin ở nhiều phần khác nhau của đầu vào để dự đoán token tiếp theo.

Self-attention không có nghĩa mọi token trước đó đều được xem trọng như nhau. Mức ảnh hưởng phụ thuộc vào nội dung, vị trí, cách mô hình được huấn luyện và các phép tính bên trong mạng. Các kiến trúc LLM cũng không hoàn toàn giống nhau; mô hình sinh hội thoại thường dùng biến thể Transformer phù hợp với tác vụ sinh chuỗi.

**Cửa sổ ngữ cảnh (context window)** là lượng ngữ cảnh mà một lần suy luận có thể xử lý, thường được giới hạn và đo bằng token. Ngữ cảnh gửi đến mô hình có thể gồm chỉ dẫn hệ thống, lịch sử hội thoại, câu hỏi hiện tại, dữ liệu truy xuất hoặc kết quả công cụ. Phần token dành cho câu trả lời cũng cần nằm trong giới hạn mà mô hình và dịch vụ cho phép. Cách tính cụ thể, giới hạn đầu vào và giới hạn đầu ra tùy mô hình, nhà cung cấp và cấu hình.

Nếu ứng dụng gửi một lịch sử hội thoại quá dài, nó có thể vượt giới hạn hoặc buộc ứng dụng phải rút gọn, loại bớt hay chọn lọc nội dung trước khi gọi mô hình. Một LLM cũng không tự động có ký ức lâu dài giữa các yêu cầu: muốn giữ thông tin qua nhiều phiên, ứng dụng thường phải lưu trữ và chủ động đưa phần liên quan trở lại ngữ cảnh.

## 5. Prompt là ngữ cảnh đầu vào của mô hình

**Prompt** là nội dung ứng dụng gửi để định hướng lần suy luận. Trong một cuộc hội thoại, prompt có thể gồm nhiều thông điệp với vai trò khác nhau, chẳng hạn:

- `system`: định hướng hành vi chung của trợ lý.
- `user`: câu hỏi hoặc dữ liệu do người dùng cung cấp.
- `assistant`: những lượt trả lời trước đó được giữ trong lịch sử.

Một số luồng làm việc còn đưa kết quả từ công cụ hoặc tài liệu được truy xuất vào ngữ cảnh. Sau khi được biểu diễn theo định dạng mà mô hình hiểu, các thông điệp này đều trở thành đầu vào cho quá trình suy luận.

Prompt giúp mô hình biết nhiệm vụ, phạm vi và cách trình bày mong muốn, nhưng không bảo đảm mô hình luôn làm đúng. Chỉ dẫn mơ hồ, dữ liệu thiếu, thông tin mâu thuẫn hoặc ngữ cảnh quá dài đều có thể làm chất lượng đầu ra giảm. Khi dùng tài liệu truy xuất (retrieval), mô hình có thêm thông tin làm căn cứ, nhưng ứng dụng vẫn cần kiểm tra trích dẫn và tính chính xác của câu trả lời.

Trong ứng dụng Spring AI, `Prompt` biểu diễn đầu vào cho mô hình, bao gồm thông điệp và các thông tin liên quan đến yêu cầu. Việc tạo prompt có cấu trúc giúp ứng dụng phân biệt chỉ dẫn với dữ liệu người dùng, quản lý lịch sử và kiểm soát lượng ngữ cảnh được gửi đi.

## 6. Vì sao cùng một prompt có thể cho câu trả lời khác nhau?

Mô hình thường tạo một phân phối xác suất thay vì luôn cố định một token duy nhất. **Chiến lược giải mã (decoding strategy)** quyết định cách chọn token từ phân phối đó.

- **Greedy decoding** chọn token có điểm cao nhất ở mỗi bước. Cách này thường ít biến thiên hơn, nhưng lựa chọn tốt nhất ở từng bước chưa chắc tạo ra câu trả lời tốt nhất trên toàn bộ chuỗi.
- **Temperature** điều chỉnh mức độ tập trung của phân phối trước khi chọn token. Giá trị thấp thường làm lựa chọn tập trung hơn; giá trị cao thường tạo nhiều biến thể hơn. Temperature không phải thước đo độ đúng.
- **Top-p** giới hạn tập token ứng viên vào nhóm có tổng xác suất tích lũy đạt ngưỡng được cấu hình, rồi chọn trong nhóm đó. Đây là một cách kiểm soát độ đa dạng khi sinh.

Các tùy chọn được hỗ trợ và cách diễn giải chi tiết có thể khác nhau giữa nhà cung cấp. Ngay cả khi cấu hình temperature rất thấp, không nên mặc định rằng mọi lần gọi đều cho kết quả giống hệt nhau: phiên bản mô hình, hạ tầng phục vụ, xử lý song song và thiết lập phía nhà cung cấp cũng có thể ảnh hưởng.

Vì vậy, đầu ra LLM có tính không tất định. Với tác vụ cần kết quả ổn định, ứng dụng nên giới hạn phạm vi prompt, yêu cầu định dạng rõ ràng, kiểm tra đầu ra bằng mã và thiết kế quy trình thử nghiệm dựa trên nhiều mẫu đầu vào. Không nên dùng riêng temperature thấp như một bảo đảm về tính đúng đắn.

## 7. Liên hệ với Spring AI Core

Spring AI cung cấp lớp trừu tượng để ứng dụng Spring Boot làm việc với các mô hình hội thoại thông qua API nhất quán. Lớp trừu tượng giúp mã ứng dụng tổ chức yêu cầu và nhận kết quả; hành vi sinh vẫn phụ thuộc vào mô hình, nhà cung cấp, prompt và các tùy chọn của lần gọi.

Các khái niệm chính:

| Thành phần | Vai trò |
| --- | --- |
| `Prompt` | Biểu diễn đầu vào, thường gồm một hoặc nhiều thông điệp. |
| `ChatModel` | API mức thấp để gửi `Prompt` đến mô hình và nhận `ChatResponse`. |
| `ChatClient` | API fluent mức cao hơn để xây dựng prompt, gọi mô hình và lấy nội dung hoặc luồng kết quả. |
| `ChatResponse` | Đóng gói kết quả sinh cùng thông tin liên quan do API và provider cung cấp. |

Ví dụ dưới đây minh họa cách một dịch vụ sử dụng `ChatClient` để gửi chỉ dẫn và câu hỏi đến mô hình. Đoạn mã giả định ứng dụng đã cấu hình một Spring AI chat model và có thể inject `ChatClient.Builder`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class SupportAssistant {

    private final ChatClient chatClient;

    public SupportAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
                .system("Bạn là trợ lý hỗ trợ khách hàng. Trả lời rõ ràng và trung thực.")
                .user(question)
                .call()
                .content();
    }
}
```

Ở thời điểm gọi `.call()`, Spring AI chuyển yêu cầu đến chat model đã cấu hình. Ở phía mô hình, văn bản và thông điệp được chuyển thành ngữ cảnh token, sau đó mô hình sinh đầu ra theo cơ chế đã mô tả. `.content()` lấy nội dung văn bản từ kết quả của `ChatClient`; khi cần làm việc với metadata, usage hoặc các lựa chọn sinh, ứng dụng có thể sử dụng API trả về `ChatResponse` ở mức phù hợp.

Điều này cũng giải thích vì sao đổi provider có thể làm thay đổi kết quả dù mã gọi `ChatClient` gần như giữ nguyên. Mỗi provider có thể dùng mô hình, tokenizer, giới hạn ngữ cảnh, tham số và cách tính usage khác nhau. Tính nhất quán của API không đồng nghĩa với tính đồng nhất của mô hình.

## 8. Theo dấu một yêu cầu từ ứng dụng đến câu trả lời

Giả sử người dùng hỏi: “Giải thích ngắn gọn Spring AI dùng để làm gì”. Một lần gọi điển hình có thể được hình dung như sau:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Ứng dụng Spring Boot
    participant S as Spring AI Core
    participant M as Chat model / Provider
    U->>A: Gửi câu hỏi
    A->>S: Tạo Prompt hoặc ChatClient request
    S->>M: Gửi thông điệp và tùy chọn
    Note over M: Tokenize ngữ cảnh, dự đoán và chọn token lặp lại
    M-->>S: Nội dung sinh và metadata khả dụng
    S-->>A: ChatResponse / nội dung
    A-->>U: Hiển thị câu trả lời
```

Spring AI quản lý phần tích hợp giữa ứng dụng và provider. Provider vận hành mô hình và thực hiện suy luận. Ứng dụng chịu trách nhiệm chuẩn bị dữ liệu phù hợp, chọn tùy chọn, xử lý lỗi và quyết định cách sử dụng hoặc kiểm tra kết quả.

## 9. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu chính xác |
| --- | --- |
| Một token luôn là một từ. | Token có thể là từ, phần của từ, dấu câu hoặc đơn vị văn bản khác. |
| Mô hình tìm câu trả lời có sẵn trong kho dữ liệu. | Trong lúc sinh, mô hình dự đoán token tiếp theo dựa trên ngữ cảnh và tham số đã học. |
| Câu trả lời trôi chảy đồng nghĩa với câu trả lời đúng. | Mô hình có thể tạo thông tin sai hoặc không có căn cứ; cần xác minh khi tác vụ đòi hỏi độ chính xác. |
| Context window là bộ nhớ lâu dài của trợ lý. | Đây là giới hạn ngữ cảnh cho lần suy luận; lưu nhớ qua phiên cần cơ chế của ứng dụng hoặc dịch vụ riêng. |
| Temperature thấp bảo đảm kết quả đúng và luôn giống nhau. | Temperature chủ yếu ảnh hưởng cách chọn token; nó không xác minh sự thật và không bảo đảm tính lặp lại tuyệt đối. |
| Dùng cùng API Spring AI thì các provider cho kết quả như nhau. | API có thể nhất quán trong khi mô hình, giới hạn và hành vi sinh khác nhau. |

## 10. Ghi nhớ

LLM nhận một chuỗi token làm ngữ cảnh, tính phân phối cho token tiếp theo rồi sinh văn bản qua nhiều bước. Tokenizer quyết định cách văn bản được chia; cửa sổ ngữ cảnh giới hạn lượng thông tin mô hình có thể sử dụng trong một lần gọi; chiến lược giải mã ảnh hưởng mức độ đa dạng của đầu ra.

Trong Spring AI Core, `Prompt` mô tả đầu vào, `ChatModel` và `ChatClient` cung cấp cách gọi mô hình, còn `ChatResponse` biểu diễn kết quả. Nắm được cơ chế dự đoán token giúp thiết kế prompt, quản lý token và đánh giá đầu ra thực tế hơn, đặc biệt khi ứng dụng cần chuyển đổi provider hoặc xử lý các kết quả không tất định.

## Câu hỏi tự kiểm tra

1. Vì sao số token của một câu không nhất thiết bằng số từ trong câu đó?
2. Sau khi mô hình chọn một token, bước tiếp theo trong quá trình sinh là gì?
3. Context window ảnh hưởng thế nào đến lịch sử hội thoại mà ứng dụng gửi lên?
4. Vì sao temperature thấp không thể được xem là bảo đảm rằng câu trả lời luôn đúng?
5. Trong Spring AI Core, `ChatClient` và `ChatResponse` đảm nhiệm những vai trò nào?
