# Top-p và lấy mẫu theo phân bố xác suất

Top-p là tham số điều khiển cách mô hình ngôn ngữ chọn token tiếp theo trong quá trình sinh văn bản. Phương pháp này thường được gọi là nucleus sampling. Thay vì luôn chọn trong một số lượng token cố định, model sắp xếp các token theo xác suất, lấy tập nhỏ nhất có tổng xác suất tích lũy đạt ngưỡng p, rồi lấy mẫu từ tập đó.

Trong Spring AI, top-p là một trong các tùy chọn chat portable được biểu diễn bởi ChatOptions. Ứng dụng có thể cấu hình qua builder hoặc thuộc tính của provider. Tuy nhiên, provider và model đích quyết định tham số có được hỗ trợ hay không và cách nó tương tác với temperature, top-k hoặc các tùy chọn riêng khác.

## 1. Vì sao cần top-p?

Khi tạo câu trả lời, mô hình dự đoán phân bố xác suất cho token tiếp theo dựa trên prompt và những token đã sinh. Ví dụ, sau cụm từ “Mặt trời mọc ở phía”, model có thể gán xác suất cao cho “đông”, nhưng vẫn có xác suất nhỏ cho những từ khác.

Nếu luôn chọn token có xác suất cao nhất, đầu ra có thể ổn định hơn nhưng ít đa dạng. Nếu lấy mẫu từ toàn bộ từ vựng, những token rất ít khả năng cũng có thể được chọn, làm tăng nguy cơ câu trả lời lạc hướng. Top-p giới hạn tập ứng viên theo tổng khối lượng xác suất để cân bằng tính tập trung và sự đa dạng.

Top-p được áp dụng ở mỗi bước chọn token. Sau khi một token được chọn và thêm vào ngữ cảnh, model tính phân bố mới cho bước kế tiếp; tập nucleus vì vậy có thể thay đổi liên tục trong cùng một câu trả lời.

## 2. Cách hoạt động của nucleus sampling

Quy trình khái quát gồm bốn bước:

1. Model tính xác suất cho các token có thể xuất hiện tiếp theo.
2. Sắp xếp token theo xác suất giảm dần.
3. Cộng xác suất từ cao xuống thấp cho đến khi tổng tích lũy đạt hoặc vượt ngưỡng top-p.
4. Loại token nằm ngoài tập đã chọn, chuẩn hóa lại xác suất trong tập còn lại và lấy mẫu một token.

Ví dụ, giả sử phân bố xác suất ở một bước như sau:

| Token ứng viên | Xác suất | Xác suất tích lũy |
| --- | ---: | ---: |
| token A | 0,42 | 0,42 |
| token B | 0,25 | 0,67 |
| token C | 0,18 | 0,85 |
| token D | 0,10 | 0,95 |
| token E | 0,05 | 1,00 |

Nếu top-p = 0,80, model cần ít nhất ba token đầu tiên vì hai token đầu chỉ đạt 0,67, còn ba token đầu đạt 0,85. Tập nucleus là A, B và C. Xác suất sau khi chuẩn hóa lại xấp xỉ:

| Token | Xác suất ban đầu | Xác suất trong tập nucleus |
| --- | ---: | ---: |
| token A | 0,42 | 0,42 / 0,85 ≈ 0,494 |
| token B | 0,25 | 0,25 / 0,85 ≈ 0,294 |
| token C | 0,18 | 0,18 / 0,85 ≈ 0,212 |

Model lấy mẫu từ ba token này theo xác suất mới. Token A có cơ hội cao nhất, nhưng token B hoặc C vẫn có thể được chọn.

~~~mermaid
flowchart TD
    A[Phân bố xác suất token tiếp theo] --> B[Sắp xếp giảm dần]
    B --> C[Cộng xác suất tích lũy]
    C --> D{Đạt ngưỡng top-p?}
    D -->|Chưa| C
    D -->|Rồi| E[Giữ tập nucleus]
    E --> F[Chuẩn hóa xác suất]
    F --> G[Lấy mẫu token tiếp theo]
~~~

Điểm quan trọng: top-p không chọn một tỷ lệ phần trăm token trong từ vựng. Nó giữ các token có tổng xác suất đạt ngưỡng p. Một bước có thể giữ hai token, bước khác có thể giữ hàng chục token, tùy độ tập trung của phân bố.

## 3. Ý nghĩa của giá trị top-p

Top-p thường được cấu hình trong khoảng từ 0 đến 1, nhưng miền giá trị hợp lệ và cách xử lý biên phải theo provider/model đang dùng.

| Giá trị minh họa | Ảnh hưởng thường gặp |
| --- | --- |
| 0,50 | Chỉ giữ phần đầu của phân bố có tổng xác suất khoảng 50%; tập ứng viên thường hẹp hơn |
| 0,80 | Giữ một vùng xác suất tương đối tập trung, thường giảm các lựa chọn ít khả năng |
| 0,90 | Giữ nhiều khả năng hơn, tạo không gian đa dạng hơn |
| 0,95 | Cho phép thêm nhiều token ở phần đuôi của phân bố |
| 1,00 | Không cắt bớt theo khối lượng xác suất; vẫn có thể lấy mẫu ngẫu nhiên trên toàn phân bố |

Các giá trị này là điểm bắt đầu để thử nghiệm, không phải thang đo chất lượng. Top-p thấp không bảo đảm câu trả lời đúng hoặc ngắn hơn. Top-p cao cũng không tự động làm câu trả lời sáng tạo hay hữu ích hơn.

Khi p giảm, tập ứng viên thường nhỏ hơn và model có xu hướng chọn các token có xác suất cao. Khi p tăng, nhiều token ít phổ biến hơn có thể tham gia. Tuy nhiên, xác suất gốc thay đổi theo từng ngữ cảnh nên không có số lượng token cố định tương ứng với một giá trị p.

## 4. Phân biệt top-p, top-k và temperature

Ba tham số này tác động đến quá trình lấy mẫu theo các cách khác nhau:

| Tham số | Cơ chế | Câu hỏi mà tham số trả lời |
| --- | --- | --- |
| top-p | Giữ tập token nhỏ nhất có tổng xác suất tích lũy đạt p | Bao nhiêu khối lượng xác suất được phép tham gia? |
| top-k | Chỉ giữ k token có xác suất cao nhất | Tối đa bao nhiêu token được làm ứng viên? |
| temperature | Điều chỉnh độ sắc hoặc phẳng của phân bố xác suất trước khi lấy mẫu | Phân bố nên tập trung hay phân tán đến mức nào? |

### 4.1. Top-p so với top-k

Top-k dùng số lượng ứng viên cố định. Nếu k = 20, tối đa 20 token có xác suất cao nhất được giữ lại ở mỗi bước, bất kể phân bố xác suất tập trung hay phân tán.

Top-p dùng ngưỡng xác suất tích lũy. Khi phân bố rất tập trung, chỉ một vài token có thể đủ đạt p. Khi phân bố phẳng hơn, có thể cần nhiều token mới đạt cùng ngưỡng.

Ví dụ:

- Top-k = 5 luôn giới hạn tập ứng viên tối đa ở năm token.
- Top-p = 0,90 có thể giữ ba token trong một ngữ cảnh nhưng giữ hai mươi token trong ngữ cảnh khác.

Một số runtime cho phép bật cả top-k và top-p. Khi đó hai bộ lọc có thể cùng thu hẹp tập ứng viên, nhưng thứ tự áp dụng và semantics phụ thuộc implementation. Không giả định mọi provider hỗ trợ kết hợp hai tham số.

### 4.2. Top-p so với temperature

Temperature điều chỉnh logits trước khi chuyển thành xác suất. Temperature thấp làm phân bố sắc hơn, tăng chênh lệch giữa token có xác suất cao và token còn lại. Temperature cao làm phân bố phẳng hơn, khiến nhiều token có cơ hội hơn.

Top-p sau đó chọn tập ứng viên theo khối lượng xác suất tích lũy. Vì temperature làm thay đổi chính phân bố đó, nên thay đổi temperature cũng có thể làm số lượng token trong tập nucleus thay đổi dù top-p không đổi.

Về mặt khái niệm:

- Temperature tác động đến hình dạng phân bố.
- Top-p cắt phần đuôi của phân bố theo ngưỡng tích lũy.

Không nên xem hai tham số là hai nút điều chỉnh hoàn toàn độc lập. Tài liệu OpenAI khuyến nghị thay đổi temperature hoặc top_p cho một request thay vì đồng thời chỉnh cả hai, vì tương tác của chúng khó dự đoán. Hãy kiểm tra khuyến nghị của provider đích.

## 5. Cấu hình top-p trong Spring AI

Spring AI đưa top-p vào ChatOptions để cung cấp một cách cấu hình chung. Ví dụ sử dụng ChatClient:

~~~java
ChatOptions samplingOptions = ChatOptions.builder()
    .topP(0.90)
    .build();

String answer = chatClient.prompt()
    .user("Giải thích dependency injection bằng một ví dụ dễ hiểu.")
    .options(samplingOptions)
    .call()
    .content();
~~~

Ở ví dụ này, request đặt top-p là 0,90. Model vẫn tự chọn token trong tập nucleus theo phân bố đã chuẩn hóa; giá trị này không bắt buộc model dùng token có xác suất cao nhất.

Có thể cấu hình top-p mặc định qua application properties của provider. Ví dụ với Spring AI 2.1.0 và OpenAI:

~~~yaml
spring:
  ai:
    openai:
      chat:
        top-p: 0.9
~~~

Tên thuộc tính trên là cấu trúc của Spring AI 2.1.0. Các phiên bản 1.x dùng cấu trúc properties khác, chẳng hạn nhóm options bên dưới chat; hãy kiểm tra tài liệu đúng phiên bản trước khi sao chép cấu hình.

### 5.1. Gọi trực tiếp ChatModel

Khi tạo Prompt trực tiếp cho ChatModel, có thể truyền ChatOptions chứa top-p:

~~~java
ChatOptions options = ChatOptions.builder()
    .topP(0.85)
    .build();

Prompt prompt = new Prompt(
    List.of(new UserMessage("Viết ba tiêu đề cho bài giới thiệu Spring AI.")),
    options
);

ChatResponse response = chatModel.call(prompt);
~~~

Trong Spring AI, options gắn vào Prompt khi gọi trực tiếp ChatModel có thể thay thế toàn bộ options mặc định của model. Nếu chỉ đặt top-p mà bỏ qua model, maxTokens hoặc những mặc định khác, không nên giả định chúng tự động được giữ lại. Có thể dùng options mặc định của model rồi tạo bản mutate phù hợp với implementation, hoặc dùng ChatClient khi muốn ghi đè từng phần.

Với ChatClient, options mặc định của model được kết hợp với các tùy chọn trên client/request theo cơ chế delta. Những giá trị được chỉ định sẽ ghi đè tương ứng; các giá trị không chỉ định giữ mặc định. Hãy kiểm tra hành vi theo phiên bản đang dùng.

## 6. Hỗ trợ top-p phụ thuộc provider và model

ChatOptions có phương thức topP(), nhưng sự hiện diện của phương thức này không bảo đảm mọi provider hoặc model đều hỗ trợ tham số.

Ví dụ:

- OpenAI Chat API hỗ trợ top-p trên các model/endpoint tương thích và mô tả đây là nucleus sampling.
- Ollama có tham số top_p trong runtime của nó; một số cấu hình còn kết hợp top-k, min-p hoặc sampler khác.
- Một model reasoning hoặc một endpoint tương thích OpenAI có thể không hỗ trợ top-p, bỏ qua tham số hoặc từ chối request.
- Một số provider có thể dùng options riêng hoặc quy tắc khác cho sampling.

Khi chọn provider/model, kiểm tra:

1. Tham số top-p có được model hỗ trợ không?
2. Giá trị hợp lệ nằm trong khoảng nào?
3. top-p có được dùng cùng temperature hay provider khuyến nghị chọn một trong hai?
4. top-p có thể kết hợp với top-k không và thứ tự lọc ra sao?
5. Cấu hình đặt qua application properties có bị runtime options ghi đè không?
6. Provider có trả lỗi khi tham số không hợp lệ hay âm thầm bỏ qua?

Không nên đặt top-p toàn cục rồi cho rằng mọi model trong hệ thống sẽ áp dụng giống nhau. Nếu một tính năng cần khả năng lấy mẫu cụ thể, hãy kiểm tra capability của model tại thời điểm cấu hình và có test hợp đồng tương ứng.

## 7. Chọn top-p theo loại tác vụ

Top-p nên được chọn bằng thử nghiệm trên dữ liệu thực tế của ứng dụng. Một số điểm bắt đầu để đánh giá:

| Tác vụ | Điểm bắt đầu để thử | Tiêu chí đánh giá |
| --- | ---: | --- |
| Phân loại nhãn cố định | 0,70–0,90 | Tỷ lệ phân loại đúng, độ ổn định |
| Trích xuất dữ liệu | 0,70–0,90 | Schema hợp lệ, trường chính xác, ít nội dung thừa |
| Hỏi đáp tài liệu | 0,85–0,95 | Đúng nguồn, đầy đủ, không suy đoán |
| Viết nội dung đa dạng | 0,90–0,98 | Đa dạng, phù hợp yêu cầu, không lạc đề |
| Brainstorm ý tưởng | 0,90–1,00 | Số ý tưởng hữu ích và độ khác biệt |

Các khoảng trên chỉ là giá trị thử nghiệm. Một số model không hỗ trợ mọi giá trị hoặc có cấu hình mặc định riêng. Với tác vụ cần JSON hay DTO, schema, parser và validation thường quan trọng hơn việc chỉ hạ top-p.

## 8. Quy trình tuning có kiểm soát

Để đánh giá tác động của top-p, hãy giữ các yếu tố khác ổn định:

1. Chọn một model và phiên bản cố định.
2. Dùng cùng bộ prompt, dữ liệu và system message.
3. Giữ nguyên temperature, max token, tool và các options khác.
4. Chạy một baseline với cấu hình mặc định hoặc top-p = 1 nếu model hỗ trợ.
5. Thử một số mức top-p, ví dụ 0,80, 0,90 và 0,95.
6. Lặp lại mỗi trường hợp nhiều lần vì lấy mẫu có tính ngẫu nhiên.
7. Chấm kết quả theo rubric về độ chính xác, mức tuân thủ, độ đa dạng và tỷ lệ cần sửa.
8. Chọn cấu hình đạt ngưỡng chất lượng và chi phí của ứng dụng.

Không kết luận từ một câu trả lời đơn lẻ. Với đầu ra không tất định, hãy so sánh phân bố kết quả qua nhiều lần chạy. Nếu cần kiểm soát biến động, có thể xem xét seed khi provider/model hỗ trợ; seed cũng không bảo đảm kết quả bất biến giữa các phiên bản model hoặc backend.

## 9. Theo dõi chất lượng và chi phí

Top-p tác động đến việc chọn token, không phải giới hạn trực tiếp độ dài câu trả lời. Dùng maxTokens hoặc giới hạn tương ứng của provider để kiểm soát số token đầu ra.

Khi đánh giá cấu hình, nên theo dõi:

- Tỷ lệ câu trả lời đúng theo rubric.
- Tỷ lệ đầu ra hợp lệ với schema hoặc format yêu cầu.
- Mức độ đa dạng giữa các lần chạy.
- Tỷ lệ lặp, lạc đề hoặc cần con người chỉnh sửa.
- Thời gian phản hồi và thời gian đến token đầu tiên.
- Token đầu vào/đầu ra và chi phí theo request.
- Lỗi do provider không hỗ trợ hoặc từ chối tham số.

Top-p không trực tiếp đặt ngân sách token. Đầu ra có thể dài/ngắn khác nhau giữa các lần chạy, vì vậy chi phí thực tế vẫn cần được quan sát cùng maxTokens và nội dung prompt.

Không ghi prompt hoặc response nhạy cảm chỉ để phân tích sampling. Có thể lưu model id, phiên bản, top-p, temperature, prompt version, token usage, latency và kết quả đánh giá đã loại bỏ dữ liệu riêng tư.

## 10. Kiểm thử top-p trong ứng dụng

Unit test không nên khẳng định một prompt với top-p cụ thể phải tạo ra một câu văn chính xác. Giá trị top-p là cấu hình gửi đến model; nó không quyết định trước token nào được chọn.

Có thể kiểm thử việc cấu hình và truyền options:

~~~java
ChatOptions options = ChatOptions.builder()
    .topP(0.90)
    .build();

assertThat(options.getTopP()).isEqualTo(0.90);
~~~

Ở tầng adapter hoặc integration test, xác minh provider nhận đúng tham số top-p và không bị ghi đè ngoài dự kiến. Với provider thật, kiểm thử các trường hợp:

- Giá trị mặc định và giá trị runtime.
- Giá trị biên được provider chấp nhận.
- Giá trị ngoài miền hợp lệ.
- Model không hỗ trợ top-p.
- Tương tác với temperature và top-k.
- Thay đổi model nhưng giữ nguyên cấu hình.

Evaluation test nên chạy nhiều lần trên tập prompt đại diện. So sánh chất lượng, độ đa dạng, schema và tỷ lệ lỗi thay vì dùng assert bằng nhau từng ký tự.

## 11. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy khác biệt khi đổi top-p | Model ít nhạy với tham số, prompt quá ràng buộc hoặc provider bỏ qua option | Kiểm tra model/endpoint và request thực tế |
| Request báo tham số không hợp lệ | Model hoặc API không hỗ trợ top-p hay giá trị nằm ngoài miền cho phép | Đọc tài liệu provider và kiểm tra capability |
| Kết quả vẫn thay đổi khi top-p thấp | Top-p vẫn lấy mẫu trong tập nucleus; nó không ép chọn token đứng đầu | Đánh giá nhiều lần, không coi top-p là chế độ deterministic |
| Cấu hình temperature và top-p khó dự đoán | Hai tham số cùng làm thay đổi phân bố | Giữ một tham số cố định khi tuning |
| Cấu hình runtime làm mất các mặc định khác | Prompt options thay thế toàn bộ model options khi gọi trực tiếp ChatModel | Truyền đủ options hoặc dùng ChatClient delta |
| Kết quả JSON vẫn không hợp lệ | Top-p không phải bộ xác thực schema | Dùng structured output, parse và validate |
| Câu trả lời dài hơn mong đợi | Top-p không giới hạn độ dài | Đặt maxTokens hoặc giới hạn tương ứng |

## 12. Gợi ý cấu hình theo mục tiêu

| Mục tiêu | Hướng điều chỉnh |
| --- | --- |
| Muốn đầu ra tập trung hơn | Thử giảm top-p từng bước, giữ nguyên các tham số khác |
| Muốn thêm lựa chọn từ vựng | Thử tăng top-p nếu model hỗ trợ |
| Muốn kết quả ngắn hơn | Điều chỉnh maxTokens và prompt, không dùng top-p để giới hạn độ dài |
| Muốn đầu ra ổn định | Giảm sampling có kiểm soát, đánh giá nhiều lần và xác thực kết quả |
| Muốn kiểm soát schema | Dùng structured output hoặc JSON Schema native nếu model hỗ trợ |
| Muốn chuyển provider | Xác minh top-p và semantics trên từng model đích |

Top-p là một công cụ kiểm soát sự đa dạng của quá trình sinh token. Nó hữu ích khi cần điều chỉnh phạm vi lựa chọn theo phân bố xác suất của model, nhưng không thay thế prompt rõ ràng, giới hạn token, schema validation hay đánh giá chất lượng.

## 13. Tài liệu tham khảo

- [Spring AI Reference — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): ChatOptions, topP, topK và cách áp dụng options ở runtime.
- [Spring AI Reference — Prompt Engineering Patterns](https://docs.spring.io/spring-ai/reference/api/chat/prompt-engineering-patterns.html): giải thích Top-K, Top-P và ví dụ cấu hình qua ChatOptions.
- [Spring AI Reference — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): thuộc tính spring.ai.openai.chat.top-p và khuyến nghị điều chỉnh top-p hoặc temperature.
- [Spring AI Reference — Ollama Chat](https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html): top-p, top-k và các sampling options của Ollama.

Ví dụ ChatOptions và cấu hình OpenAI trong bài dựa trên Spring AI 2.1.0. Với phiên bản khác hoặc provider khác, hãy đối chiếu tài liệu tương ứng trước khi áp dụng.
