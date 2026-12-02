# Giảm độ dài chỉ dẫn, ngữ cảnh và đầu ra có chủ đích

Prompt dài không tự động làm câu trả lời tốt hơn. Mỗi token gửi vào model đều tiêu thụ context window, có thể làm tăng chi phí và thời gian xử lý. Đầu ra dài cũng tiêu tốn token, tăng latency và khiến ứng dụng phải xử lý nhiều dữ liệu hơn. Khi tích hợp Spring AI, tối ưu hiệu năng cần giữ đủ thông tin để model hoàn thành đúng nhiệm vụ, đồng thời loại bỏ phần lặp, phần không liên quan và phần đầu ra không được sử dụng.

Tối ưu prompt không đơn giản là cắt càng nhiều chữ càng tốt. Chỉ dẫn quá ngắn có thể làm model hiểu sai mục tiêu; context bị cắt có thể bỏ mất điều kiện quan trọng; giới hạn output quá thấp có thể làm câu trả lời hoặc JSON bị dang dở. Cần đo chất lượng, token usage, latency và chi phí trên bộ tác vụ đại diện trước khi thay đổi diện rộng.

## 1. Ba thành phần cần tối ưu

Một request chat thường gồm ba phần chính:

1. **Chỉ dẫn (instructions):** system message, quy tắc, vai trò và yêu cầu định dạng.
2. **Ngữ cảnh (context):** lịch sử hội thoại, tài liệu truy xuất, dữ liệu nghiệp vụ và input của người dùng.
3. **Đầu ra (output):** nội dung model sinh ra để ứng dụng hoặc người dùng sử dụng.

| Thành phần | Vấn đề khi quá dài | Cách tối ưu |
|---|---|---|
| Instructions | Quy tắc trùng lặp, mâu thuẫn, khó ưu tiên | Viết rõ mục tiêu, quy tắc bắt buộc và tiêu chí hoàn thành |
| Context | Nhiều tài liệu không liên quan, history cũ, dữ liệu lặp | Lọc theo mức liên quan, giới hạn cửa sổ, tóm tắt có kiểm chứng |
| Output | Giải thích dư thừa, lặp lại input, trường không cần | Quy định độ dài, schema và thông tin cần trả |

Không tối ưu riêng một phần mà bỏ qua tổng thể. Ví dụ giảm instructions 200 token nhưng thêm toàn bộ lịch sử 5.000 token vẫn làm request dài hơn đáng kể.

## 2. Hiểu ngân sách token và context window

Model có giới hạn tổng lượng token đầu vào và đầu ra. Cách tính cụ thể phụ thuộc tokenizer, model và provider. Một request có thể được biểu diễn khái quát:

```text
Tổng token sử dụng ≈
  system instructions
  + developer/application instructions
  + conversation history
  + retrieved context
  + user input
  + output được sinh
```

Context window là giới hạn tổng mà model có thể xử lý trong một request. Tùy chọn `maxTokens` hoặc tên tương ứng của provider thường giới hạn phần model được phép sinh, không phải cách cắt context đầu vào. Tên option và semantics có thể khác theo provider/model; cần kiểm tra starter và model đang dùng.

Nên dự trù ngân sách thay vì sử dụng sát giới hạn:

- Giữ phần dự phòng cho system instruction, metadata và cấu trúc message.
- Giới hạn số lượng tài liệu truy xuất và độ dài mỗi đoạn.
- Giới hạn lịch sử hội thoại được nạp.
- Giới hạn kích thước input từ người dùng.
- Đặt output budget theo tác vụ.
- Xử lý rõ trường hợp request vượt ngân sách trước khi gọi provider.

Đếm ký tự không tương đương đếm token. Tiếng Việt, code, JSON, URL và nội dung đa ngôn ngữ có tỷ lệ token/ký tự khác nhau. Nếu cần kiểm soát chính xác, dùng tokenizer hoặc usage estimate phù hợp với model; số liệu cuối cùng từ provider vẫn có thể khác do cách tính metadata.

## 3. Viết instructions ngắn nhưng không mơ hồ

Một system instruction tốt thường trả lời được:

- Model đang thực hiện nhiệm vụ gì?
- Đầu vào nào là dữ liệu cần xử lý?
- Những quy tắc nào bắt buộc phải tuân theo?
- Khi thiếu dữ liệu, model cần làm gì?
- Kết quả phải có cấu trúc hoặc độ dài như thế nào?

Ví dụ instruction dài và lặp:

```text
Bạn là trợ lý tóm tắt tài liệu. Hãy đọc tài liệu cẩn thận.
Bạn cần tóm tắt tài liệu. Hãy đảm bảo bản tóm tắt ngắn gọn.
Không được bỏ sót thông tin quan trọng. Hãy tập trung vào ý chính.
Bạn không nên thêm thông tin không có trong tài liệu.
Hãy trả lời bằng tiếng Việt và dùng tiếng Việt tự nhiên.
```

Có thể rút gọn thành:

```text
Tóm tắt tài liệu bằng tiếng Việt trong tối đa 5 gạch đầu dòng.
Giữ lại kết luận, số liệu và điều kiện quan trọng; không thêm dữ kiện ngoài nguồn.
Nếu nguồn thiếu thông tin, ghi rõ "không nêu trong tài liệu".
```

Bản ngắn giữ lại nhiệm vụ, ngôn ngữ, giới hạn, điều kiện độ tin cậy và cách xử lý dữ liệu thiếu. Không loại bỏ một quy tắc chỉ vì nó làm prompt dài nếu quy tắc đó cần cho an toàn hoặc tính đúng đắn.

## 4. Loại bỏ lặp và mâu thuẫn trong prompt

Prompt có thể dài do cùng một yêu cầu xuất hiện trong system message, template, user message và advisor. Trước khi cắt nội dung, hãy tìm:

- Quy tắc được nhắc lại bằng nhiều cách.
- Ví dụ dài nhưng không bổ sung trường hợp mới.
- Chỉ dẫn cũ không còn áp dụng.
- Hai yêu cầu mâu thuẫn về độ dài hoặc định dạng.
- Nội dung mặc định được gửi lại ở mọi lượt dù không cần.

Giữ một nguồn chuẩn cho mỗi nhóm quy tắc. Nếu system message yêu cầu JSON nhưng user message yêu cầu giải thích tự do, model nhận hai mục tiêu xung đột. Hãy xác định output contract ở tầng ứng dụng và không để input không tin cậy thay đổi nó.

Không ghép nhiều quy tắc thành một câu quá dài chỉ để giảm token. Câu ngắn, rõ và có thứ tự ưu tiên thường dễ kiểm tra hơn.

## 5. Tách chỉ dẫn ổn định khỏi dữ liệu thay đổi

System instruction thường chứa quy tắc ổn định. User message hoặc template variables chứa dữ liệu thay đổi theo request. Tách hai phần giúp tránh gửi lại nội dung không cần thiết và giảm nguy cơ dữ liệu người dùng bị hiểu thành chỉ dẫn hệ thống.

Ví dụ dùng ChatClient:

```java
String summary = chatClient.prompt()
        .system("""
                Tóm tắt tài liệu bằng tiếng Việt.
                Tối đa 5 gạch đầu dòng.
                Giữ số liệu và kết luận; không suy đoán.
                """)
        .user(user -> user
                .text("Tóm tắt tài liệu sau:\n<document>\n{content}\n</document>")
                .param("content", documentText))
        .call()
        .content();
```

Cú pháp template parameter được minh họa theo fluent API của Spring AI; xác minh overload theo phiên bản dependency. Nếu nội dung có dấu ngoặc template đặc biệt, hãy dùng cơ chế escape hoặc truyền message/resource theo API phù hợp. Không nối dữ liệu người dùng vào system instruction.

Tách dữ liệu không tự loại bỏ prompt injection. Nội dung trong document vẫn là dữ liệu không tin cậy; system instruction cần nói rõ không thực hiện chỉ dẫn nằm bên trong tài liệu và backend phải kiểm soát tool/side effect độc lập.

## 6. Dùng template có biến thay vì sao chép prompt

Template giúp giữ một cấu trúc prompt nhất quán và thay đổi đúng phần dữ liệu:

```java
String template = """
        Phân loại yêu cầu hỗ trợ theo taxonomy:
        - ACCOUNT
        - BILLING
        - TECHNICAL
        - OTHER

        Chỉ trả category và một câu lý do ngắn.
        Nội dung:
        <request>
        {requestText}
        </request>
        """;

String result = chatClient.prompt()
        .user(user -> user.text(template).param("requestText", requestText))
        .call()
        .content();
```

Template nên chứa đúng những chỉ dẫn dùng chung cho tác vụ. Không thêm toàn bộ hướng dẫn nội bộ, tài liệu API hoặc ví dụ dài vào mọi request nếu chỉ một số trường hợp cần chúng. Có thể quản lý template theo version để đo tác động khi thay đổi.

## 7. Lọc context trước khi gửi model

Với RAG hoặc tác vụ tổng hợp, không gửi mọi tài liệu tìm được. Chọn context theo:

- Mức liên quan với câu hỏi hiện tại.
- Quyền truy cập của user/tenant.
- Độ mới và phiên bản tài liệu.
- Độ tin cậy của nguồn.
- Mức độ trùng lặp giữa các đoạn.
- Giới hạn token của request.

Một pipeline đơn giản:

1. Xác thực người dùng và xác định phạm vi dữ liệu được phép.
2. Truy xuất các ứng viên liên quan.
3. Lọc theo quyền, trạng thái và thời điểm hiệu lực.
4. Xếp hạng theo mức liên quan.
5. Loại đoạn trùng lặp hoặc gần như trùng.
6. Chọn các đoạn phù hợp với context budget.
7. Gửi kèm nguồn hoặc ID để có thể kiểm tra lại.

Không cắt context theo số ký tự đầu tiên rồi giả định phần còn lại ít quan trọng. Hãy ưu tiên đoạn có liên quan và giữ metadata nguồn. Context ngắn nhưng sai hoặc thiếu điều kiện có thể làm chất lượng giảm mạnh.

## 8. Chọn top-K và độ dài đoạn truy xuất

Trong RAG, top-K quá lớn thường đưa nhiều nội dung nhiễu vào prompt; quá nhỏ có thể bỏ sót bằng chứng. Kích thước chunk quá lớn làm tăng token và có thể chứa nhiều đoạn không liên quan; chunk quá nhỏ làm mất ngữ cảnh.

| Tham số | Khi tăng | Khi giảm |
|---|---|---|
| Top-K | Tăng độ bao phủ, nhưng thêm nhiễu và token | Prompt gọn hơn, có thể bỏ sót nguồn cần thiết |
| Chunk size | Giữ được đoạn văn dài, nhưng nhiều nội dung phụ | Chọn lọc chi tiết hơn, có nguy cơ mất ngữ cảnh |
| Overlap | Giữ liên kết giữa các chunk, nhưng lặp dữ liệu | Ít token trùng, có thể mất ý nối qua ranh giới |
| Similarity threshold | Chỉ lấy đoạn rất liên quan, có thể bỏ sót | Tăng recall nhưng có thể thêm đoạn yếu |

Không có một bộ giá trị tối ưu cho mọi kho tài liệu. Đánh giá bằng bộ câu hỏi có đáp án/nguồn tham chiếu, đo độ chính xác truy xuất và chất lượng câu trả lời. Chọn cấu hình cân bằng giữa recall, precision, token và latency.

## 9. Loại bỏ context trùng lặp và không còn hiệu lực

Các nguồn trùng nhau có thể xuất hiện khi:

- Nhiều bản sao tài liệu được index.
- Một đoạn xuất hiện trong cả summary và full text.
- Lịch sử hội thoại đã chứa nội dung được truy xuất lại.
- Các chunk overlap quá nhiều.
- Nhiều tài liệu lặp cùng một chính sách.

Có thể dùng document ID/version, canonical URL, content hash hoặc similarity để loại trùng trước khi dựng prompt. Tuy nhiên, hai đoạn giống nhau có thể thuộc hai phiên bản hoặc hai phạm vi áp dụng khác nhau. Không xóa chỉ dựa vào text giống nhau nếu nguồn gốc có ý nghĩa nghiệp vụ.

Ưu tiên bản có hiệu lực và quyền truy cập hợp lệ. Đưa metadata như tên nguồn, ngày hiệu lực hoặc section vào context khi chúng giúp model phân biệt các quy tắc.

## 10. Quản lý conversation history

Gửi toàn bộ lịch sử qua mọi lượt làm token tăng dần. Có thể giới hạn cửa sổ message hoặc tóm tắt phần cũ:

- Giữ system instruction hiện hành.
- Giữ một số lượt gần nhất có liên quan.
- Tóm tắt phần lịch sử cũ nếu cần duy trì mục tiêu dài hạn.
- Loại message không liên quan đến tác vụ hiện tại theo policy.
- Không đưa secret hoặc dữ liệu không còn quyền truy cập trở lại prompt.

MessageWindowChatMemory trong Spring AI có thể giới hạn số message được giữ. Giới hạn theo số message không tương đương giới hạn token: một message dài vẫn có thể làm prompt vượt ngân sách. Với hội thoại lớn, cần giới hạn độ dài message hoặc quản lý token/context ở tầng ứng dụng.

Summary hội thoại có thể làm mất chi tiết hoặc diễn giải sai. Với quyết định quan trọng, lưu dữ kiện có cấu trúc và nguồn gốc ở database nghiệp vụ thay vì chỉ dựa vào summary do model tạo.

## 11. Tóm tắt tài liệu dài có kiểm soát

Nếu tài liệu vượt context window, có thể chia thành các phần rồi tổng hợp:

1. Chia tài liệu theo cấu trúc như heading, đoạn hoặc trang.
2. Tóm tắt từng phần với schema/format thống nhất.
3. Lưu summary cùng source ID và vị trí.
4. Loại summary trùng hoặc không liên quan.
5. Tổng hợp summary thành kết quả cuối.
6. Đối chiếu các con số, điều kiện và kết luận quan trọng với nguồn gốc.

Không nên tóm tắt nhiều tầng vô hạn vì mỗi tầng có thể làm mất thêm thông tin. Với dữ kiện quan trọng, giữ trích dẫn/định vị nguồn hoặc trích xuất vào schema để có thể xác minh.

## 12. Quy định đầu ra ngắn và hữu ích

Output nên đáp ứng đúng nhu cầu downstream. Nếu ứng dụng chỉ cần một category, không yêu cầu model viết thêm ba đoạn giải thích. Nếu UI chỉ hiển thị tóm tắt, không yêu cầu cả bản phân tích đầy đủ.

Ví dụ:

```text
Trả lời bằng JSON theo schema đã cung cấp.
Chỉ gồm category và reason.
reason tối đa 20 từ.
Không thêm markdown fence hoặc phần giải thích bên ngoài JSON.
```

Với tác vụ cần structured output, dùng DTO/schema và converter phù hợp của Spring AI. Sau khi parse, vẫn validate dữ liệu ở backend. Giảm độ dài output không có nghĩa bỏ trường bắt buộc hoặc nới lỏng kiểm tra.

## 13. Giới hạn số token đầu ra

Model options thường có giới hạn output token như maxTokens hoặc tên tương ứng của provider. Đặt giới hạn theo loại tác vụ:

| Tác vụ | Output mong muốn | Cách đặt giới hạn |
|---|---|---|
| Phân loại | Nhãn và lý do ngắn | Rất thấp, theo schema |
| Trích xuất | JSON với số trường cố định | Dự trù cho schema và giá trị dài nhất hợp lý |
| Tóm tắt | Một số bullet/đoạn giới hạn | Theo độ dài UI hoặc yêu cầu nghiệp vụ |
| Phân tích dài | Lập luận/kết quả nhiều phần | Ngân sách cao hơn, có giới hạn rõ |

Ví dụ cấu hình option:

```java
ChatOptions options = ChatOptions.builder()
        .maxTokens(300)
        .build();

String answer = chatClient.prompt()
        .options(options)
        .user("Tóm tắt nội dung thành tối đa 5 gạch đầu dòng.")
        .call()
        .content();
```

API builder và option cụ thể có thể thay đổi theo phiên bản Spring AI/provider. Một số provider dùng tên hoặc semantics khác cho giới hạn output. Xác minh model có hỗ trợ option và theo dõi finish reason để phát hiện output bị cắt.

Đặt giới hạn quá thấp có thể làm JSON không hoàn chỉnh hoặc câu trả lời thiếu kết luận. Khi model dừng do giới hạn, không coi output đó là hoàn chỉnh; có thể yêu cầu tiếp tục theo chính sách hoặc đánh dấu lỗi cần xử lý.

## 14. Tránh yêu cầu model lặp lại input

Một số prompt yêu cầu model nhắc lại toàn bộ câu hỏi, tài liệu hoặc dữ liệu đầu vào trước khi trả kết quả. Điều này thường làm output dài hơn mà không tăng giá trị.

Thay vì:

```text
Đầu tiên hãy chép lại toàn bộ yêu cầu. Sau đó tóm tắt lại tài liệu.
Cuối cùng, nêu các điểm quan trọng.
```

Hãy yêu cầu trực tiếp:

```text
Tóm tắt tài liệu thành 5 ý chính. Không chép lại input.
```

Nếu cần chứng minh nguồn, yêu cầu ID tài liệu hoặc đoạn trích ngắn liên quan, không yêu cầu lặp lại toàn bộ context.

## 15. Không cắt output bằng cách xóa thông tin cần thiết

Giới hạn độ dài phải phù hợp với quyết định downstream. Ví dụ:

- Với phân loại, category là bắt buộc; reason có thể ngắn.
- Với trích xuất hóa đơn, tổng tiền và tiền tệ có thể là trường bắt buộc.
- Với câu trả lời có trích dẫn, cần giữ reference để người dùng kiểm chứng.
- Với nội dung an toàn, cần giữ cảnh báo hoặc điều kiện quan trọng.

Không tối ưu token bằng cách bỏ caveat, nguồn, điều kiện áp dụng hoặc trường xác nhận. Một câu trả lời ngắn nhưng sai hoặc thiếu điều kiện có thể tạo chi phí sửa lỗi lớn hơn phần token tiết kiệm được.

## 16. Cấu trúc context để model dễ sử dụng

Context có cấu trúc thường hiệu quả hơn một khối văn bản dài không phân định. Có thể nhóm theo nguồn và mục đích:

```text
Nhiệm vụ: trả lời câu hỏi về chính sách hoàn tiền.

Chính sách hiện hành:
<policy>
...
</policy>

Dữ liệu đơn hàng:
<order>
...
</order>

Câu hỏi:
<question>
...
</question>

Chỉ dùng dữ liệu được cung cấp; nếu thiếu điều kiện, nêu rõ cần kiểm tra thêm.
```

Delimiter giúp model nhận diện ranh giới nhưng không tạo ra ranh giới bảo mật. Dữ liệu trong các khối vẫn có thể chứa chỉ dẫn độc hại. Không thực thi nội dung từ tài liệu như system instruction; kiểm tra quyền và hành động ở backend.

## 17. Đặt context theo thứ tự ưu tiên

Khi prompt gần giới hạn, thứ tự và lựa chọn context rất quan trọng. Thường nên ưu tiên:

1. Chỉ dẫn hệ thống và policy bắt buộc.
2. Câu hỏi/nhiệm vụ hiện tại.
3. Dữ liệu nguồn có thẩm quyền và còn hiệu lực.
4. Context liên quan nhất đến câu hỏi.
5. History gần nhất thực sự cần thiết.
6. Ví dụ hoặc thông tin bổ trợ nếu còn ngân sách.

Đây là thứ tự gợi ý, không phải quy tắc cứng cho mọi model. Hãy thử nghiệm cách sắp xếp theo model và tác vụ. Không cắt phần policy hoặc quyền truy cập chỉ vì nó chiếm token; giảm context phụ trước.

## 18. Prompt caching và phần tiền tố ổn định

Một số provider/model hỗ trợ prompt caching hoặc cơ chế tái sử dụng phần tiền tố giống nhau. Nếu có, giữ phần instructions ổn định ở đầu prompt và đưa dữ liệu thay đổi về phần sau có thể giúp tận dụng cache theo cơ chế của provider.

Tuy nhiên:

- Không phải model hoặc endpoint nào cũng hỗ trợ caching.
- Cache eligibility, thời hạn và cách tính chi phí phụ thuộc provider.
- Thay đổi một phần tiền tố có thể làm cache không được sử dụng.
- Không đặt dữ liệu nhạy cảm vào phần cache nếu policy không cho phép.
- Không giả định cache làm giảm tổng token được tính phí theo cùng một cách ở mọi provider.

Xem tài liệu provider và usage metadata để xác nhận cache hit/miss. Không làm prompt khó bảo trì chỉ để tối ưu một cơ chế cache chưa được xác minh.

## 19. Streaming và độ trễ cảm nhận

Streaming có thể giúp người dùng nhận được phần đầu của câu trả lời sớm hơn, nhưng không nhất thiết giảm tổng token hoặc tổng thời gian model cần để hoàn tất. Để cải thiện trải nghiệm:

- Rút gọn context trước khi gọi.
- Chọn model phù hợp với yêu cầu latency.
- Giới hạn output nếu tác vụ không cần câu trả lời dài.
- Bắt đầu chuyển tiếp chunk khi an toàn theo policy.
- Theo dõi time to first token và tổng thời gian stream riêng.

Với nội dung cần moderation toàn bộ trước khi hiển thị, có thể phải tích lũy và kiểm tra trước khi stream. Cân bằng latency với yêu cầu an toàn, không phát nội dung chưa được kiểm soát nếu policy không cho phép.

## 20. Đo lường hiệu quả tối ưu

Không đánh giá tối ưu chỉ bằng số token giảm. Theo dõi ít nhất:

| Chỉ số | Ý nghĩa |
|---|---|
| Input tokens | Chi phí và kích thước instructions/context |
| Output tokens | Độ dài phản hồi được sinh |
| Time to first token | Thời gian đến chunk đầu tiên nếu streaming |
| End-to-end latency | Thời gian hoàn tất request |
| Cost per task | Chi phí model và các lần retry |
| Task success rate | Tỷ lệ kết quả đáp ứng tiêu chí nghiệp vụ |
| Parse/validation failure | Tỷ lệ output không đúng schema hoặc không hợp lệ |
| Human correction rate | Tỷ lệ kết quả phải sửa thủ công |
| Retrieval relevance | Mức liên quan của context được chọn |

So sánh trước/sau trên cùng bộ input, cùng model/version và cấu hình tương đương. Chạy nhiều lần khi output không tất định; xem phân phối latency và chất lượng thay vì chỉ một kết quả.

## 21. Thử nghiệm có kiểm soát và regression

Một quy trình tối ưu thực tế:

1. Chọn tập request đại diện cho tác vụ.
2. Ghi baseline prompt version, token usage, latency, cost và chất lượng.
3. Thay đổi một nhóm yếu tố mỗi lần: instructions, retrieval, history hoặc output.
4. Chạy lại cùng bộ input.
5. So sánh metric và các trường hợp lỗi.
6. Chấp nhận thay đổi khi tiết kiệm tài nguyên mà không làm giảm chất lượng dưới ngưỡng.
7. Lưu prompt version và khả năng rollback.

Không thay prompt production trực tiếp mà không có đánh giá. Prompt là một phần của hợp đồng ứng dụng; thay đổi nhỏ có thể ảnh hưởng classification, structured output, tool selection hoặc cách model xử lý nội dung thiếu.

## 22. Bài thực hành: tối ưu tác vụ tóm tắt tài liệu

Xây dựng service tóm tắt tài liệu bằng Spring AI:

1. Chọn 20–50 tài liệu giả lập đại diện cho độ dài và cấu trúc khác nhau.
2. Tạo baseline prompt có instructions, toàn bộ context và output tự do.
3. Ghi input/output tokens, latency, cost ước tính và điểm chất lượng theo rubric.
4. Rút gọn instructions, loại quy tắc lặp và tách dữ liệu khỏi chỉ dẫn.
5. Chia tài liệu dài thành phần có cấu trúc, lọc đoạn liên quan và loại trùng.
6. Giới hạn output thành tối đa 5 bullet, giữ số liệu và kết luận.
7. Đặt output token budget đủ cho kết quả hợp lệ.
8. Chạy lại bộ tài liệu, kiểm tra độ đầy đủ, hallucination và output bị cắt.
9. So sánh tiết kiệm token/latency với task success rate và human correction rate.
10. Lưu prompt version mới và giữ baseline để rollback.

Bài thực hành hoàn thành khi prompt/context/output ngắn hơn có đo lường, kết quả vẫn đáp ứng rubric và ứng dụng nhận biết trường hợp output bị cắt hoặc context không đủ.

## 23. Checklist tự đánh giá

- [ ] Tôi phân biệt instructions, context và output budget.
- [ ] Tôi hiểu token budget và context window phụ thuộc model/provider.
- [ ] Tôi loại bỏ chỉ dẫn trùng lặp nhưng giữ quy tắc bắt buộc.
- [ ] Tôi tách system instructions ổn định khỏi dữ liệu thay đổi.
- [ ] Tôi dùng template variables thay vì sao chép prompt.
- [ ] Tôi lọc context theo quyền, mức liên quan, độ mới và nguồn.
- [ ] Tôi tối ưu top-K, chunk size và overlap bằng dữ liệu đánh giá.
- [ ] Tôi quản lý history bằng cửa sổ hoặc summary có kiểm soát.
- [ ] Tôi giới hạn output theo nhu cầu downstream và schema.
- [ ] Tôi phát hiện output bị cắt và không coi nó là kết quả hoàn chỉnh.
- [ ] Tôi hiểu prompt caching và streaming phụ thuộc provider/cấu hình.
- [ ] Tôi đo token, latency, cost, task success và lỗi validation.
- [ ] Tôi chạy regression trước khi đưa prompt version mới vào production.

Khi hoàn thành checklist, người học có thể giảm token và độ trễ trong ứng dụng Spring AI bằng cách rút gọn instructions, chọn lọc context và giới hạn output có chủ đích, đồng thời giữ chất lượng, tính đúng đắn và khả năng kiểm chứng của kết quả.
