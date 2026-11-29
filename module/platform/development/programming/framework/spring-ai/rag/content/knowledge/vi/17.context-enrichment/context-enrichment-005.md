# Ngân sách token cho chỉ dẫn, lịch sử, tài liệu và đầu ra

Một request RAG không chỉ chứa câu hỏi người dùng. Trước khi chat model tạo câu trả lời, ứng dụng có thể gửi system instruction, quy tắc định dạng, lịch sử hội thoại, các đoạn tài liệu được truy xuất, mô tả tool và metadata bổ sung. Tất cả những phần này đều tiêu thụ context. Nếu chỉ kiểm soát số lượng chunk hoặc độ dài câu hỏi mà không tính tổng token, request có thể vượt giới hạn model, bị cắt nội dung hoặc phát sinh lỗi từ provider.

Ngân sách token là cách phân bổ trước dung lượng cho từng thành phần của prompt. Ứng dụng cần dành chỗ cho chỉ dẫn, câu hỏi, lịch sử, tài liệu và phần đầu ra dự kiến; đồng thời chừa khoảng dự phòng cho khác biệt tokenizer, message framing và metadata do framework/provider thêm vào. Ngân sách tốt giúp giữ lại bằng chứng quan trọng, duy trì hội thoại cần thiết và kiểm soát chi phí.

Bài học thuộc chương **Bổ sung ngữ cảnh** của module **SPRING_AI_RAG**. Module hướng dẫn xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, kết hợp nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. Nội dung chú trọng đánh giá chất lượng câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

Sau bài học, người học có thể:

- Phân biệt context window, input token, output token và token thực tế được tính phí.
- Tính ngân sách cho system instruction, câu hỏi, lịch sử, tài liệu, tool và đầu ra.
- Chọn và cắt lịch sử hội thoại theo mức độ liên quan thay vì chỉ giữ một số lượt cố định.
- Chọn tài liệu RAG theo token budget, độ liên quan và độ đa dạng nguồn.
- Ước lượng token bằng tokenizer phù hợp và hiệu chỉnh bằng usage thực tế.
- Tích hợp ngân sách vào luồng `ChatClient` và context augmentation của Spring AI.
- Xử lý prompt vượt giới hạn, câu trả lời bị cắt và thay đổi ngân sách theo model.

## 1. Context window không chỉ là phần văn bản người dùng nhìn thấy

Context window là dung lượng ngữ cảnh mà model có thể xử lý trong một lần gọi. Cách provider tính giới hạn cụ thể có thể khác nhau: có model tính cả input và output trong một cửa sổ chung; có API công bố riêng giới hạn input, output hoặc giới hạn theo loại request. Vì vậy, cần đọc giới hạn của model và endpoint thực tế.

Trong một request hội thoại, input có thể gồm:

- System message và developer instruction.
- Quy tắc an toàn, định dạng JSON hoặc output schema.
- Lịch sử hội thoại được giữ lại.
- Câu hỏi hiện tại và nội dung người dùng đính kèm.
- Các `Document` được truy xuất và ghép vào context.
- Mô tả tool/function, tham số và kết quả tool trước đó.
- Message framing, tên role, metadata hoặc cấu trúc multimodal do API thêm vào.

Phần output gồm câu trả lời của model và có thể cả nội dung tool call hoặc các token nội bộ tùy cách provider công bố usage. Không nên giả định mọi token đều nhìn thấy trong chuỗi prompt được ứng dụng tự ghép.

Một mô hình ngân sách tổng quát:

\[
T_{input} = T_{instructions} + T_{question} + T_{history} + T_{documents} + T_{tools} + T_{format} + T_{overhead}
\]

Nếu model dùng context window chung cho input và output:

\[
T_{input} + T_{output\_reserve} + T_{safety\_margin} \leq T_{window}
\]

Trong đó:

- `T_window` là giới hạn context theo tài liệu model/provider.
- `T_output_reserve` là dung lượng dành cho câu trả lời và các token output dự kiến.
- `T_safety_margin` là khoảng dự phòng cho sai số tokenizer và overhead chưa được tính chính xác.
- `T_input` là tổng token input ước lượng của request.

Nếu provider có giới hạn input và output riêng, phải thỏa cả hai giới hạn đó thay vì chỉ dùng công thức context window chung. Giới hạn context cũng không đồng nghĩa với quota token theo phút hoặc quota tài khoản; các giới hạn tốc độ và chi phí cần được quản lý riêng.

## 2. Phân bổ ngân sách theo thành phần

Không có tỷ lệ cố định phù hợp cho mọi ứng dụng. Một chatbot hỗ trợ hội thoại dài cần nhiều ngân sách history; một hệ thống tra cứu chính sách có thể ưu tiên tài liệu; một agent dùng nhiều tool phải dành chỗ cho tool schema và kết quả thực thi.

Bảng dưới đây minh họa một cách phân bổ cho model có context window giả định 32.000 token:

| Thành phần | Ngân sách ví dụ | Lý do |
|---|---:|---|
| System/developer instructions | 1.200 | Vai trò, quy tắc trả lời, chính sách và hướng dẫn sử dụng bằng chứng |
| Tool descriptions / output schema | 1.800 | Mô tả tool, tham số và định dạng kết quả nếu request sử dụng chúng |
| Câu hỏi hiện tại | 500 | Nội dung người dùng và metadata đầu vào cần thiết |
| Lịch sử hội thoại | 4.500 | Các lượt trước có ích để hiểu tham chiếu và ý định |
| Tài liệu truy xuất | 18.000 | Bằng chứng RAG được chọn sau lọc và xếp hạng |
| Prompt formatting / metadata | 500 | Tiêu đề nguồn, dấu phân cách và hướng dẫn cục bộ |
| Dự phòng cho output | 4.000 | Dung lượng để model tạo câu trả lời |
| Safety margin | 1.500 | Sai số ước lượng và overhead chưa biết |
| **Tổng** | **32.000** | Nằm trong giới hạn giả định |

Các con số trên chỉ là ví dụ lập kế hoạch. Nếu request không dùng tool, phần ngân sách tool có thể được phân bổ lại. Nếu câu hỏi cần nhiều bước suy luận hoặc câu trả lời dài, cần tăng output reserve và giảm phần tài liệu/lịch sử tương ứng.

Nên xác định rõ mỗi nhóm có giới hạn tối đa và mức ưu tiên. Khi request vượt ngân sách, hệ thống có thể rút gọn history hoặc giảm số tài liệu theo chính sách; không nên cắt ngẫu nhiên toàn bộ prompt.

## 3. Ưu tiên thành phần nào khi ngân sách thiếu?

Một thứ tự ưu tiên thực tế cho RAG thường là:

1. Giữ các chỉ dẫn hệ thống và chính sách bắt buộc.
2. Giữ câu hỏi hiện tại cùng những định danh, điều kiện và dữ liệu người dùng vừa cung cấp.
3. Dành đủ output reserve để model hoàn thành câu trả lời.
4. Giữ lịch sử cần thiết để hiểu tham chiếu trong hội thoại.
5. Chọn các tài liệu hỗ trợ trực tiếp câu hỏi trong ngân sách còn lại.
6. Giữ tool schema hoặc output schema bắt buộc nếu request sử dụng.
7. Duy trì safety margin cho overhead và sai số đếm.

Thứ tự cụ thể phụ thuộc sản phẩm. Ví dụ, một agent cần gọi tool để hoàn tất tác vụ không thể bỏ tool schema chỉ để giữ thêm một chunk. Một câu hỏi “còn điều kiện đó thì sao?” cần history để giải nghĩa đại từ; một câu hỏi độc lập có thể không cần các lượt cũ.

Không cắt system instruction hoặc chính sách bảo mật để nhường chỗ cho tài liệu. Nếu bằng chứng vượt ngân sách, hãy chọn lại candidate, tóm tắt có kiểm soát hoặc yêu cầu chia nhỏ câu hỏi.

## 4. Đếm token đúng cách

Token không tương đương ký tự, byte hay từ. Cùng một đoạn văn có thể có số token khác nhau tùy tokenizer và model. Văn bản tiếng Việt có dấu, mã nguồn, JSON, URL và ký hiệu kỹ thuật có thể được tách thành token theo cách khác với văn bản tiếng Anh thông thường.

Các cách ước lượng thường gặp:

| Cách | Ưu điểm | Giới hạn |
|---|---|---|
| Tokenizer đúng model/provider | Chính xác hơn với cách model phân tách văn bản | Cần thư viện hoặc endpoint phù hợp và cập nhật theo model |
| Token counter tương thích gần đúng | Có thể chạy cục bộ, nhanh và không gửi nội dung ra ngoài | Có sai số nếu tokenizer không trùng model hoặc không tính framing |
| Ước lượng theo ký tự/từ | Dễ triển khai ban đầu | Sai số lớn với tiếng Việt, code, JSON và nội dung đa ngôn ngữ |
| Usage do provider trả về | Phản ánh cách provider tính cho request thực tế | Chỉ có sau khi gọi model; không thay thế bước kiểm tra trước request |

Nên dùng tokenizer phù hợp với model để lập kế hoạch trước khi gọi. Sau khi nhận response, lưu `promptTokens`, `completionTokens` và các trường usage provider cung cấp để so sánh với ước lượng. Dùng sai số đo được để điều chỉnh safety margin.

### 4.1. Không đếm riêng text rồi quên message framing

Nếu ứng dụng chỉ đếm nội dung `systemPrompt + userQuestion + documentText`, tổng đó có thể thấp hơn token thực tế. Chat API có thể tính thêm role marker, message boundary, tool schema, response format hoặc metadata. Các thành phần multimodal như ảnh, audio và video có thể được tính theo cách khác với văn bản thuần.

Vì vậy, nên phân biệt:

- `contentTokenEstimate`: token ước lượng của phần text do ứng dụng kiểm soát.
- `requestOverheadEstimate`: phần overhead do message structure, tool và format.
- `providerUsage`: usage thực tế trả về sau khi gọi.

Nếu framework có API ước lượng toàn bộ `Prompt`, ưu tiên dùng API đó khi nó tương thích với model. Nếu không, cộng phần overhead dự phòng và hiệu chỉnh bằng usage thực tế.

### 4.2. Tokenizer cho tiếng Việt và dữ liệu hỗn hợp

Không nên dùng quy tắc như “một từ tiếng Việt bằng một token” hoặc “bốn ký tự bằng một token” làm giới hạn cứng. Các từ có dấu, tên sản phẩm, mã định danh và đoạn code có thể có mật độ token khác nhau.

Với dữ liệu RAG tiếng Việt:

- Đếm trên văn bản sau bước chuẩn hóa mà ứng dụng thực sự gửi vào prompt.
- Không tự bỏ dấu để giảm token vì có thể thay đổi nghĩa và làm citation không còn khớp.
- Tính cả tiêu đề, nguồn, dấu phân cách và metadata được render vào context.
- Đo mẫu tài liệu đại diện gồm văn xuôi, bảng, code, JSON và nội dung OCR.
- Dùng margin lớn hơn khi tokenizer chỉ là ước lượng gần đúng.

## 5. Một abstraction đếm token trong ứng dụng Java

Để không gắn logic ngân sách với một tokenizer cụ thể, có thể định nghĩa interface nội bộ:

```java
public interface TokenCounter {
    int count(String text);
}
```

Sau đó triển khai adapter cho tokenizer tương ứng với chat model đang dùng. Ví dụ bộ đếm giả lập cho unit test:

```java
public final class FixedRatioTokenCounter implements TokenCounter {

    private final int charsPerToken;

    public FixedRatioTokenCounter(int charsPerToken) {
        if (charsPerToken < 1) {
            throw new IllegalArgumentException("charsPerToken phải lớn hơn 0");
        }
        this.charsPerToken = charsPerToken;
    }

    @Override
    public int count(String text) {
        if (text == null || text.isEmpty()) {
            return 0;
        }
        return (text.length() + charsPerToken - 1) / charsPerToken;
    }
}
```

`FixedRatioTokenCounter` chỉ phù hợp để minh họa hoặc test thuật toán phân bổ; không dùng nó làm bộ đếm production vì tỷ lệ ký tự/token không phản ánh chính xác tokenizer của model.

Trong Spring AI, kiểm tra package tokenizer và implementation có trong release đang dùng. Nếu dự án sử dụng một `TokenCountEstimator` hoặc implementation tương thích như tokenizer dựa trên JTokkit, hãy xác minh model encoding được chọn và khả năng ước lượng các phần message/tool. Không giả định mọi chat model dùng chung một tokenizer.

## 6. Tính input budget trước khi gọi ChatClient

Có thể biểu diễn ngân sách bằng một object bất biến:

```java
public record TokenBudget(
    int contextWindow,
    int maxInputTokens,
    int outputReserve,
    int safetyMargin,
    int instructionsBudget,
    int questionBudget,
    int historyBudget,
    int documentsBudget,
    int toolsBudget,
    int formattingBudget
) {
    public int usableInputBudget() {
        return Math.min(
            maxInputTokens,
            contextWindow - outputReserve - safetyMargin);
    }

    public int allocatedInputBudget() {
        return instructionsBudget + questionBudget + historyBudget
            + documentsBudget + toolsBudget + formattingBudget;
    }

    public void validate() {
        if (contextWindow <= 0 || maxInputTokens <= 0
                || outputReserve < 0 || safetyMargin < 0) {
            throw new IllegalArgumentException("Token budget không hợp lệ");
        }
        if (allocatedInputBudget() > usableInputBudget()) {
            throw new IllegalArgumentException(
                "Ngân sách input được phân bổ vượt giới hạn khả dụng");
        }
    }
}
```

Ví dụ này giả định `maxInputTokens` là giới hạn input riêng nếu provider công bố. Nếu provider chỉ có context window chung, đặt giới hạn phù hợp theo tài liệu model và dùng `contextWindow - outputReserve - safetyMargin` làm trần input. Cần kiểm tra mọi trường budget không âm và tổng phân bổ không vượt giới hạn khả dụng.

Một bước kiểm tra trước request có thể cộng các thành phần:

```java
int inputEstimate = tokenCounter.count(systemInstructions)
    + tokenCounter.count(currentQuestion)
    + tokenCounter.count(renderedHistory)
    + tokenCounter.count(renderedDocuments)
    + tokenCounter.count(renderedToolDescriptions)
    + tokenCounter.count(outputFormatInstructions)
    + framingOverheadEstimate;

int allowedInput = budget.usableInputBudget();

if (inputEstimate > allowedInput) {
    // Thực hiện rút gọn history hoặc chọn lại documents theo policy.
}
```

`renderedHistory` và `renderedDocuments` cần phản ánh đúng nội dung sẽ gửi. Nếu `ChatClient` hoặc advisor tự render prompt sau bước này, hãy bảo đảm phép ước lượng bao phủ nội dung cuối cùng; nếu không, cần dành thêm margin hoặc kiểm tra ở điểm ngay trước khi gọi model.

## 7. Ngân sách cho system và developer instructions

System/developer instruction thường tương đối ổn định, nên có thể đo trước và đặt giới hạn rõ ràng. Nội dung này cần bao gồm những quy tắc thực sự cần cho tác vụ:

- Vai trò và phạm vi của trợ lý.
- Cách sử dụng bằng chứng từ tài liệu.
- Cách trả lời khi không có đủ bằng chứng.
- Quy tắc bảo mật và xử lý nội dung truy xuất không đáng tin cậy.
- Yêu cầu citation hoặc định dạng đầu ra.

Tránh đưa các hướng dẫn lặp lại ở nhiều message. Một chỉ dẫn ngắn, rõ ràng thường tiết kiệm token và giảm mâu thuẫn. Tuy nhiên, không xóa chính sách bắt buộc chỉ để giảm prompt.

Với prompt template của RAG, cần tính cả phần cố định như tiêu đề `CONTEXT`, dấu phân cách, hướng dẫn trích dẫn và biến được render. Nếu advisor thêm template riêng, hãy tính token của template sau khi điền context chứ không chỉ đếm câu hỏi.

Nên theo dõi version của system prompt và số token tương ứng. Khi prompt tăng kích thước sau một lần cập nhật, metrics sẽ giúp nhận ra ngân sách tài liệu bị thu hẹp mà không có thay đổi ở dữ liệu nguồn.

## 8. Ngân sách cho câu hỏi hiện tại

Câu hỏi hiện tại thường cần được giữ đầy đủ vì nó thể hiện ý định trực tiếp của người dùng. Có thể giới hạn độ dài đầu vào để tránh request quá lớn hoặc lạm dụng, nhưng không nên cắt chuỗi giữa một thực thể, mã định danh, điều kiện hay câu phủ định.

Nếu câu hỏi vượt giới hạn:

1. Kiểm tra input có chứa tài liệu hoặc đoạn văn dài được dán vào hay không.
2. Nếu có, chuyển phần nội dung đó thành tài liệu nguồn và xử lý qua ingest phù hợp.
3. Giữ yêu cầu chính, mã định danh, thời gian và điều kiện quan trọng.
4. Yêu cầu người dùng chia nhỏ câu hỏi nếu cần thiết.
5. Không tự bỏ phần cuối của câu hỏi mà không thông báo hoặc ghi nhận.

Query transformation có thể rút gọn cách diễn đạt, nhưng cần giữ câu hỏi gốc cho prompt cuối và audit. Không xem câu hỏi sau rewrite là bản thay thế có thẩm quyền cho nội dung người dùng đã gửi.

## 9. Ngân sách cho lịch sử hội thoại

Lịch sử hội thoại giúp hiểu các tham chiếu như “nó”, “phần trên”, “còn trường hợp kia thì sao?”. Tuy nhiên, gửi toàn bộ lịch sử qua mọi request làm context tăng dần và có thể đẩy tài liệu RAG ra khỏi prompt.

Không nên chỉ giữ N message gần nhất một cách máy móc. Một lượt cũ có thể chứa mã hợp đồng hoặc ràng buộc quan trọng; một lượt mới có thể chỉ là lời chào. Nên chọn lịch sử theo mức độ liên quan và mục đích của request.

### 9.1. Chiến lược chọn lịch sử

Có thể kết hợp các cách:

- **Recent turns:** giữ một số lượt gần nhất để duy trì mạch hội thoại.
- **Relevance selection:** giữ những lượt chứa thực thể hoặc thông tin liên quan đến câu hỏi hiện tại.
- **Conversation summary:** tóm tắt phần lịch sử dài thành trạng thái ngắn gọn, có cấu trúc.
- **Structured state:** lưu các thông tin cần tiếp tục dùng như `documentId`, sản phẩm, thời gian, lựa chọn và ràng buộc trong các trường riêng.
- **Token cap:** dừng thêm lịch sử khi đạt ngân sách dành cho history.

Ví dụ, câu hỏi “Còn thời hạn khiếu nại thì sao?” có thể cần giữ lượt trước đã xác định hợp đồng A, dù lượt đó không nằm trong hai message gần nhất. Structured state hoặc summary giúp bảo toàn thông tin này mà không phải gửi toàn bộ hội thoại.

### 9.2. Tóm tắt lịch sử

Summary nên giữ thông tin có giá trị cho các lượt tiếp theo:

- Chủ đề hoặc tài liệu đang trao đổi.
- Các thực thể và mã định danh đã xác nhận.
- Những điều kiện, lựa chọn và ràng buộc do người dùng nêu.
- Kết luận đã được xác nhận và câu hỏi còn bỏ ngỏ.
- Những nội dung không được suy đoán hoặc cần xác minh lại.

Không đưa suy luận chưa xác thực vào summary như sự thật. Summary cũng cần được giới hạn token và cập nhật khi ngữ cảnh thay đổi. Nếu nội dung quan trọng ảnh hưởng quyết định, nên giữ dữ liệu có cấu trúc hoặc tham chiếu nguồn thay vì chỉ dựa vào bản tóm tắt do LLM tạo.

### 9.3. Cắt lịch sử theo token

Quy trình đơn giản:

1. Đo token của system instruction và câu hỏi hiện tại.
2. Tính ngân sách history còn lại.
3. Chọn summary và các lượt liên quan trước.
4. Thêm recent turns theo thứ tự phù hợp cho đến khi gần hết budget.
5. Giữ cấu trúc cặp user/assistant cần thiết; tránh tạo lịch sử thiếu ngữ cảnh do cắt giữa một lượt.
6. Nếu vẫn vượt ngân sách, rút gọn summary hoặc yêu cầu làm rõ.

Không xóa các message có ý nghĩa về trạng thái tool call khỏi một chuỗi hội thoại nếu API yêu cầu cặp assistant-tool tương ứng. Với agent có tool, lịch sử cần giữ đúng cấu trúc giao thức.

## 10. Ngân sách cho tài liệu truy xuất

Tài liệu thường chiếm phần lớn input trong RAG. `topK` chỉ giới hạn số lượng document, không bảo đảm tổng token nằm trong ngân sách vì các chunk có thể dài ngắn khác nhau.

Ví dụ, năm chunk có thể có độ dài 300, 500, 1.200, 2.000 và 4.000 token. Tổng là 8.000 token; nếu context budget chỉ còn 5.000, không thể đưa tất cả vào prompt.

Một chiến lược chọn tài liệu theo ngân sách:

1. Áp dụng ACL, tenant và trạng thái hiệu lực ngay trong retrieval.
2. Loại document sai version hoặc không đủ metadata nguồn.
3. Deduplicate theo chunk ID ổn định.
4. Rerank candidate theo câu hỏi nếu cần.
5. Ước lượng token của nội dung sẽ render, gồm tiêu đề và citation metadata.
6. Chọn document theo thứ hạng và mức độ bao phủ câu hỏi cho đến khi hết budget.
7. Giữ source ID, version, trang hoặc section cho mọi đoạn được chọn.

Nếu một chunk quá dài, nên cải thiện chunking ở ingest hoặc chọn đoạn con có vị trí nguồn rõ ràng. Không cắt tùy tiện giữa câu, điều kiện hoặc bảng vì có thể làm mất ý nghĩa bằng chứng.

### 10.1. Token budget khác topK

| Cơ chế | Giới hạn | Không bảo đảm |
|---|---|---|
| `topK` | Số document được retriever trả về | Tổng token của các document |
| Candidate cap | Số document sau hợp nhất | Tổng token của context cuối |
| Context document cap | Số document đưa vào prompt | Mỗi document có độ dài tương đương |
| Context token budget | Tổng token ước lượng của phần context | Tính chính xác nếu tokenizer hoặc template overhead không được tính |

Do đó, ứng dụng thường cần cả giới hạn số lượng và token. Giới hạn số document giúp kiểm soát xử lý; giới hạn token bảo vệ context window và chi phí.

### 10.2. Chọn theo điểm và độ bao phủ

Chọn các document theo điểm rerank giảm dần là một baseline tốt. Tuy nhiên, nếu các chunk đầu đều nói cùng một ý, một chiến lược diversity có thể giúp bao phủ nhiều khía cạnh hơn. Có thể dùng MMR hoặc quota theo nguồn/section, nhưng vẫn phải ưu tiên bằng chứng có liên quan và giữ quyền truy cập.

Một document có điểm cao nhưng quá dài có thể tiêu thụ toàn bộ budget. Có thể cân nhắc chia chunk tốt hơn, lấy đoạn con hoặc bỏ qua document đó nếu còn candidate khác hỗ trợ cùng ý với chi phí thấp hơn. Quy tắc chọn cần ổn định và được đánh giá trên bộ câu hỏi chuẩn.

## 11. Ngân sách cho tool và định dạng đầu ra

Nếu request dùng tool calling, phần mô tả tool và JSON schema có thể tiêu thụ token input. Khi có nhiều tool với mô tả dài, phần này có thể đáng kể dù câu hỏi ngắn.

Để kiểm soát:

- Chỉ cung cấp tool cần thiết cho loại request hiện tại.
- Viết mô tả tool ngắn, rõ và tránh lặp nội dung trong system prompt.
- Giới hạn số tool và độ sâu chuỗi gọi theo ngân sách riêng.
- Rút gọn kết quả tool trước khi đưa lại vào hội thoại; giữ trường dữ liệu cần thiết.
- Với JSON schema hoặc structured output, tính cả schema và hướng dẫn format.

Output reserve cần đủ cho câu trả lời, citation, cấu trúc JSON hoặc kết quả tool call nếu có. Nếu đặt quá thấp, model có thể dừng giữa câu, giữa một JSON object hoặc trước phần citation. Nếu đặt quá cao, phần context dành cho tài liệu và lịch sử có thể bị thu hẹp tùy cơ chế giới hạn của provider.

Không nên dựa vào việc model tự dừng đúng lúc. Cần đặt output token limit theo API/model và thiết kế format có thể hoàn thành trong ngân sách.

## 12. Chọn output reserve và nhận biết câu trả lời bị cắt

Output reserve là lượng token dự kiến dành cho câu trả lời. Cần dựa trên loại tác vụ:

| Loại tác vụ | Output thường cần |
|---|---|
| Trả lời trực tiếp một sự kiện | Ngắn, một vài câu và citation |
| Giải thích quy trình nhiều bước | Dài hơn, có các bước và điều kiện |
| So sánh nhiều tài liệu | Cần chỗ cho từng tiêu chí và nguồn |
| Tóm tắt tài liệu dài | Phụ thuộc độ dài và cấu trúc summary yêu cầu |
| JSON hoặc structured output | Cần đủ token để hoàn thành schema hợp lệ |
| Tool-using agent | Có thể cần token cho tool call và các vòng tiếp theo |

Khi response kết thúc do `finish reason` hoặc trạng thái tương ứng chỉ ra giới hạn token, cần nhận biết đó là output bị cắt. Không trả một JSON chưa hoàn chỉnh hoặc citation bị thiếu như thể câu trả lời đã hoàn tất. Có thể tăng output reserve, rút gọn context hoặc yêu cầu model tạo câu trả lời ngắn hơn.

Nếu provider có phân biệt `max output tokens`, `max completion tokens` hoặc `max tokens`, hãy dùng đúng trường của API và hiểu rõ cách nó tương tác với context limit. Tên option có thể khác giữa provider và phiên bản Spring AI.

## 13. Phân bổ ngân sách động

Một cấu hình cố định dễ quản lý nhưng không phù hợp mọi request. Có thể điều chỉnh budget theo loại câu hỏi, số lượng tài liệu, lịch sử và định dạng đầu ra.

Ví dụ:

| Loại request | History | Documents | Output reserve |
|---|---:|---:|---:|
| Câu hỏi độc lập về chính sách | Thấp | Cao | Trung bình |
| Câu hỏi nối tiếp hội thoại | Trung bình/cao | Cao | Trung bình |
| Tóm tắt một tài liệu cụ thể | Thấp | Rất cao | Cao |
| Câu hỏi không cần RAG | Theo nhu cầu | 0 | Theo nhu cầu |
| Agent cần tool | Theo nhu cầu | Theo nhu cầu | Dành thêm cho tool/response |

Một bộ phân bổ động có thể làm như sau:

1. Xác định loại request và model được chọn.
2. Tính giới hạn input khả dụng sau khi trừ output reserve và safety margin.
3. Đo instruction và câu hỏi hiện tại.
4. Chọn history theo mức độ cần thiết.
5. Phân bổ phần còn lại cho tài liệu và tool schema.
6. Kiểm tra tổng token cuối cùng trước khi gọi model.

Không để một request tự nâng budget vượt giới hạn model. Dynamic budget chỉ phân phối lại phần dung lượng đã được cấp, không làm tăng context window.

## 14. Ví dụ thuật toán chọn document theo token budget

Giả sử mỗi candidate đã có điểm relevance và token count được ước lượng bằng tokenizer phù hợp. Ta có thể chọn theo thứ hạng, giữ document nếu nó còn vừa ngân sách:

```java
record Candidate(Document document, double score, int tokenCount) {}

static List<Candidate> selectWithinBudget(
        List<Candidate> ranked,
        int maxDocuments,
        int maxTokens) {

    if (maxDocuments < 0 || maxTokens < 0) {
        throw new IllegalArgumentException("Budget không được âm");
    }

    List<Candidate> selected = new ArrayList<>();
    int usedTokens = 0;

    for (Candidate candidate : ranked) {
        if (candidate.tokenCount() < 0) {
            throw new IllegalArgumentException("Token count không hợp lệ");
        }

        if (selected.size() >= maxDocuments) {
            break;
        }

        if (usedTokens + candidate.tokenCount() <= maxTokens) {
            selected.add(candidate);
            usedTokens += candidate.tokenCount();
        }
    }

    return List.copyOf(selected);
}
```

Đây là thuật toán greedy theo thứ hạng: document có điểm cao được xem trước. Nó không bảo đảm tìm ra tổ hợp tối ưu về tổng điểm trong mọi trường hợp, nhưng dễ giải thích và có độ phức tạp thấp. Trong ứng dụng cần độ bao phủ cao, có thể bổ sung diversity, quota theo nguồn hoặc thuật toán tối ưu knapsack; mọi lựa chọn phải được đo bằng chất lượng retrieval và câu trả lời.

`tokenCount` phải tính phần document thực sự render vào prompt, bao gồm title, citation, separator hoặc prefix được thêm vào. Nếu chỉ đếm `Document.getText()`, hãy dành thêm ngân sách cho metadata và template.

## 15. Tích hợp ngân sách với Spring AI ChatClient

`ChatClient` là điểm ứng dụng xây dựng prompt và gọi chat model. Có thể tạo một service chuẩn bị history và context trước khi gọi client. Phần lựa chọn tài liệu nên nằm sau retrieval/post-processing và trước khi context được render vào prompt.

Ví dụ minh họa cách ghép prompt sau khi đã phân bổ ngân sách:

```java
String answer = chatClient.prompt()
    .system(systemInstructions)
    .messages(selectedHistory)
    .user(renderQuestionAndContext(
        currentQuestion,
        selectedDocuments))
    .call()
    .content();
```

Đây là khung minh họa. Cần dùng overload `messages(...)`, message type và cách truyền options phù hợp với release Spring AI của dự án. Nếu `selectedHistory` đã bao gồm câu hỏi hiện tại, không thêm câu hỏi lần nữa. Nếu context được đưa vào qua advisor, không ghép lại cùng tài liệu trong `.user(...)` vì sẽ tạo nội dung trùng và tiêu thụ token hai lần.

Với `QuestionAnswerAdvisor` hoặc `RetrievalAugmentationAdvisor`, advisor có thể tự dựng context từ `Document` truy xuất. Khi đó, cần áp dụng giới hạn token ở bước post-processing hoặc context augmentation trước khi advisor gửi prompt cho model. Chỉ đặt `topK` trong retriever là chưa đủ vì độ dài mỗi chunk khác nhau.

### 15.1. Đặt output token limit

Chat options được cấu hình theo model/provider. Ví dụ khái quát:

```java
ChatClient.CallResponseSpec response = chatClient.prompt()
    .user(userMessage)
    .options(chatOptionsForModel.withMaxOutputTokens(outputReserve))
    .call();
```

`withMaxOutputTokens` ở đây là tên minh họa cho một factory/helper của ứng dụng, không phải cam kết tên API chung của Spring AI. Hãy dùng option thực tế như `maxTokens`, `maxCompletionTokens` hoặc trường tương ứng mà chat model/provider đang hỗ trợ. Không dùng cùng một option mà không kiểm tra semantics giữa các provider.

## 16. Ngân sách khi dùng QuestionAnswerAdvisor hoặc RetrievalAugmentationAdvisor

Advisor RAG giúp kết hợp retrieval với lời gọi chat, nhưng prompt cuối thường được tạo bên trong advisor. Vì vậy, budget phải được thực thi ở vị trí mà ứng dụng còn kiểm soát danh sách tài liệu và template.

Một cách tổ chức:

1. Retriever lấy candidate đủ rộng để không làm giảm recall quá sớm.
2. Post-processor lọc quyền, version và duplicate.
3. Reranker sắp xếp candidate nếu cần.
4. Context selector đếm token và chỉ giữ document trong `documentsBudget`.
5. Advisor render context cùng query và instruction.
6. ChatClient áp dụng output token limit theo provider.

Nếu advisor có prompt template tùy chỉnh, phải tính cả nội dung template, biến context, tiêu đề và citation metadata. Không đặt document budget bằng toàn bộ input limit vì còn phải dành chỗ cho system instruction, history, câu hỏi và overhead.

Nếu không thể can thiệp vào điểm advisor render prompt, có thể tự điều phối retrieval và context assembly trong service riêng để kiểm soát chính xác hơn. Dù dùng cách nào, cần kiểm tra request cuối cùng bằng usage thực tế và trace an toàn.

## 17. Khi prompt vượt ngân sách

Nếu tổng token ước lượng vượt giới hạn, xử lý theo thứ tự có chủ đích:

1. Kiểm tra có tài liệu hoặc history bị thêm trùng hay không.
2. Rút gọn history: bỏ lượt không liên quan, dùng summary hoặc structured state.
3. Chọn lại documents: giảm candidate, loại duplicate, ưu tiên điểm relevance và độ bao phủ.
4. Giảm phần formatting dư thừa nhưng giữ citation và ranh giới nguồn.
5. Chọn model có context phù hợp nếu yêu cầu nghiệp vụ cho phép.
6. Chia tác vụ thành nhiều request nếu câu hỏi thực sự cần xử lý lượng tài liệu lớn.

Không cắt tùy tiện từ cuối prompt vì phần bị loại có thể là câu hỏi, điều kiện hoặc tài liệu quan trọng. Không bỏ system instruction hoặc ACL để ép request vừa context. Nếu không thể giữ đủ bằng chứng trong budget, trả lời rõ giới hạn hoặc yêu cầu người dùng thu hẹp phạm vi.

## 18. Tóm tắt tài liệu khi context không đủ

Với câu hỏi cần nhiều tài liệu, có thể tạo summary trung gian để giảm số token. Tuy nhiên, summary là dữ liệu dẫn xuất và có nguy cơ bỏ sót điều kiện hoặc ngoại lệ.

Một chiến lược an toàn hơn:

- Tóm tắt theo từng tài liệu hoặc từng nhóm nội dung có cùng nguồn.
- Giữ `sourceDocumentId`, version, section và citation của các ý quan trọng.
- Phân biệt sự kiện được nêu trực tiếp với suy luận của summary model.
- Không gộp các tài liệu có ACL hoặc tenant khác nhau vào cùng summary.
- Kiểm tra summary trên bộ câu hỏi cần điều kiện, ngoại lệ và con số chính xác.
- Giữ khả năng truy về đoạn gốc khi cần xác minh.

Với câu hỏi pháp lý, chính sách hoặc quy trình có nhiều ngoại lệ, có thể cần đưa nguyên văn đoạn bằng chứng quan trọng vào context thay vì chỉ dùng summary. Ngân sách token không được tối ưu bằng cách làm mất thông tin quyết định.

## 19. Usage thực tế và hiệu chỉnh ngân sách

Sau khi gọi model, provider thường trả usage như prompt/input tokens và completion/output tokens; một số provider còn báo cached tokens, reasoning tokens hoặc chi tiết khác. Tên trường và cách tính phụ thuộc API.

Nên ghi nhận cho mỗi request:

| Trường | Mục đích |
|---|---|
| `estimatedInputTokens` | Ước lượng trước khi gọi |
| `providerInputTokens` | Input token thực tế provider báo |
| `estimatedOutputTokens` | Output reserve đã phân bổ |
| `providerOutputTokens` | Output token thực tế |
| `historyTokens` | Token history được chọn |
| `documentTokens` | Token context tài liệu |
| `instructionTokens` | Token instruction và format |
| `toolTokens` | Token tool schema và kết quả tool nếu đo được |
| `modelId` | Model và revision được sử dụng |
| `finishReason` | Lý do kết thúc response, nếu provider trả về |

Từ các số liệu này, có thể tính sai số ước lượng:

\[
Error = T_{provider,input} - T_{estimated,input}
\]

Theo dõi phân vị của sai số thay vì chỉ dùng trung bình. Nếu p95 của sai số là 700 token, safety margin cần đủ lớn để bao phủ mức biến thiên mong muốn. Khi đổi model, tokenizer, prompt template hoặc provider, cần hiệu chỉnh lại.

Không log nội dung đầy đủ chỉ để đo token. Có thể lưu số lượng, model ID, loại request và trace ID; nếu cần kiểm tra nội dung thì phải áp dụng chính sách bảo vệ dữ liệu.

## 20. Ảnh hưởng đến chi phí, độ trễ và chất lượng

Ngân sách token ảnh hưởng trực tiếp đến ba mặt:

**Chi phí:** nhiều input token hơn thường làm tăng chi phí theo pricing của model; output token cũng có thể có đơn giá khác. History dài và chunk trùng lặp làm tăng chi phí mà không nhất thiết tăng bằng chứng.

**Độ trễ:** prompt lớn hơn thường làm tăng thời gian xử lý và truyền dữ liệu. Nhiều tài liệu cũng làm prompt assembly và reranking tốn thêm thời gian.

**Chất lượng:** quá ít context có thể bỏ mất bằng chứng; quá nhiều context có thể thêm nhiễu, làm model khó tập trung hoặc đẩy thông tin quan trọng vào vị trí ít được chú ý. Cần tìm mức cân bằng qua đánh giá.

Các chỉ số nên theo dõi cùng nhau:

- Answer correctness, faithfulness và citation accuracy.
- Recall@k và Precision@k trước context selection.
- Context utilization: phần token budget thực sự dùng cho bằng chứng liên quan.
- Input/output tokens và chi phí mỗi request.
- p50/p95 latency và tỷ lệ request vượt giới hạn.
- Tỷ lệ output bị cắt hoặc JSON không hợp lệ.

Không nên tối ưu chỉ theo mức sử dụng context window. Mục tiêu là cung cấp đủ bằng chứng cần thiết trong ngân sách và đạt chất lượng câu trả lời theo yêu cầu.

## 21. Bảo mật và dữ liệu nhạy cảm trong context

Mỗi token được gửi đến chat model đều có thể chứa dữ liệu mà ứng dụng cần bảo vệ. Trước khi phân bổ ngân sách cho history và documents, phải xác định người dùng có quyền sử dụng nội dung đó hay không.

- Áp dụng tenant và ACL filter trước khi tài liệu được đưa vào context.
- Không đưa lịch sử của người dùng khác hoặc tenant khác vào prompt.
- Không dùng summary để gộp nội dung có phạm vi quyền khác nhau.
- Giảm hoặc che thông tin cá nhân không cần thiết cho câu trả lời.
- Không log toàn bộ prompt, history hoặc tài liệu nhạy cảm mặc định.
- Coi nội dung truy xuất là dữ liệu không đáng tin cậy; prompt injection không được thay đổi system policy.
- Giữ citation metadata để kiểm tra nguồn, đồng thời kiểm tra quyền khi mở tài liệu.

Giảm token không phải lý do để bỏ qua kiểm soát quyền. Một document ngắn nhưng ngoài quyền vẫn không được đưa vào prompt.

## 22. Ví dụ end-to-end: hỏi đáp chính sách nhân sự

Giả sử model có context window giả định 32.000 token. Một request hỏi về điều kiện nghỉ phép sau khi người dùng đã trao đổi nhiều lượt. Ứng dụng phân bổ:

| Thành phần | Token dự kiến |
|---|---:|
| System instruction và policy | 1.000 |
| Câu hỏi hiện tại | 250 |
| History summary và lượt liên quan | 2.500 |
| Tài liệu chính sách đã rerank | 8.000 |
| Citation, tiêu đề và formatting | 500 |
| Tool/schema | 0 |
| **Tổng input ước lượng** | **12.250** |
| Output reserve | 2.500 |
| Safety margin | 1.000 |
| **Tổng dự kiến** | **15.750** |

Pipeline:

1. Xác thực người dùng và xác định tenant/ACL.
2. Chọn history liên quan để giải nghĩa câu hỏi, tạo summary nếu cần.
3. Truy xuất và hậu xử lý các chunk chính sách.
4. Đếm token của từng chunk sau khi render title và citation.
5. Chọn tài liệu trong ngân sách 8.000 token, giữ các điều kiện và ngoại lệ quan trọng.
6. Kiểm tra tổng input estimate và output reserve.
7. Gọi `ChatClient` với prompt đã chuẩn bị và output limit phù hợp.
8. Ghi usage thực tế và kiểm tra finish reason.
9. Trả câu trả lời cùng citation được dựng từ metadata nguồn.

Nếu history dài hơn dự kiến, ứng dụng rút gọn các lượt không liên quan và giữ summary chứa mã tài liệu cùng ràng buộc đã xác nhận. Nếu tài liệu vượt 8.000 token, ứng dụng chọn lại bằng chứng theo relevance và coverage; không cắt giữa điều khoản. Nếu câu hỏi yêu cầu phân tích nhiều phần hơn output reserve cho phép, ứng dụng có thể trả lời theo cấu trúc ngắn hơn hoặc chia thành các phần có kiểm soát.

## 23. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Provider báo context length exceeded | Chỉ đếm text, bỏ qua history, tool schema hoặc overhead | Ước lượng request đầy đủ, tăng margin và giảm thành phần ít ưu tiên |
| Model trả lời thiếu phần cuối | Output reserve quá thấp hoặc output limit bị chạm | Kiểm tra finish reason, tăng output reserve hoặc rút gọn context |
| Prompt vượt budget dù topK nhỏ | Chunk có độ dài không đồng đều | Đếm token từng document và áp dụng context token budget |
| Câu trả lời mất ngữ cảnh hội thoại | Cắt history theo số message mà không giữ thực thể quan trọng | Dùng relevance selection, summary và structured state |
| Context có nhiều đoạn lặp | Không deduplicate hoặc merge candidate | Loại trùng theo chunk ID và giữ provenance |
| Chi phí tăng dần theo hội thoại | Gửi toàn bộ history ở mọi lượt | Đặt history budget và tóm tắt có kiểm soát |
| Usage thực tế cao hơn ước lượng | Tokenizer khác model hoặc chưa tính framing/schema | Dùng tokenizer tương thích và hiệu chỉnh safety margin |
| Citation bị mất khi rút gọn | Chỉ giữ text mà bỏ metadata nguồn | Render và giữ citation metadata trong document selection |
| Tài liệu ngoài quyền xuất hiện trong prompt | ACL được áp dụng sau context selection hoặc không đồng bộ | Thực thi quyền trước retrieval và kiểm tra lại trước generation |

## 24. Checklist triển khai

- [ ] Đã xác định context window và giới hạn input/output của model/provider.
- [ ] Đã dành output reserve và safety margin.
- [ ] Đã tính instruction, question, history, documents, tools, format và overhead.
- [ ] Token counter phù hợp với model hoặc có margin theo sai số đo được.
- [ ] History được chọn theo liên quan và giới hạn token, không chỉ theo số lượt.
- [ ] Summary giữ thực thể, ràng buộc và thông tin đã xác nhận.
- [ ] Tài liệu được chọn theo token budget ngoài giới hạn topK.
- [ ] Context selection giữ citation, version và vị trí nguồn.
- [ ] Tool schema và output schema được tính vào input budget.
- [ ] Output token limit được cấu hình theo API/provider thực tế.
- [ ] Có nhận biết finish reason và output bị cắt.
- [ ] Có kiểm tra tổng input estimate trước khi gọi model.
- [ ] Usage thực tế được so sánh với estimate để hiệu chỉnh margin.
- [ ] ACL, tenant và dữ liệu nhạy cảm được kiểm soát trước khi đưa vào context.
- [ ] Đã đo chất lượng câu trả lời, độ trễ và chi phí cùng lúc.

Ngân sách token cần bao phủ toàn bộ request, gồm chỉ dẫn, câu hỏi, lịch sử, tài liệu, tool, định dạng và phần dự phòng cho đầu ra. Hãy dùng tokenizer phù hợp, chọn history theo mức độ liên quan, chọn document theo token budget thay vì chỉ dựa vào `topK`, và đặt output reserve theo loại tác vụ. Khi tích hợp Spring AI `ChatClient` cùng advisor RAG, hãy kiểm soát tài liệu trước lúc context được render, sau đó đối chiếu usage provider để hiệu chỉnh ngân sách và duy trì chất lượng câu trả lời.
