# Thử nghiệm thay đổi chỉ dẫn và so sánh kết quả

Trong ứng dụng Spring AI, chỉ dẫn (instruction) thường quyết định vai trò của trợ lý, phạm vi được phép trả lời, cách sử dụng dữ liệu và định dạng đầu ra. Một thay đổi nhỏ như yêu cầu nêu nguồn, hỏi lại khi thiếu dữ liệu hoặc giới hạn độ dài có thể làm chất lượng câu trả lời thay đổi rõ rệt. Vì đầu ra của mô hình ngôn ngữ lớn (LLM) có tính không tất định, không thể đánh giá một chỉ dẫn mới chỉ bằng một vài câu trả lời mẫu.

Muốn biết chỉ dẫn nào phù hợp hơn, nhóm phát triển cần thiết kế một thử nghiệm có kiểm soát: xác định tiêu chí thành công, giữ các yếu tố khác ổn định, chạy cùng bộ dữ liệu qua từng phiên bản chỉ dẫn, đo lường kết quả và phân tích các lỗi. Spring AI cung cấp `ChatClient`, `ChatModel`, `Prompt` và `ChatResponse` để thực hiện các lượt gọi; việc quản lý phiên bản chỉ dẫn và đánh giá kết quả vẫn cần được thiết kế trong ứng dụng.

## 1. Vì sao cần thử nghiệm chỉ dẫn?

Chỉ dẫn là một phần của đầu vào model. Nó có thể ảnh hưởng đến:

- Mức độ tuân thủ yêu cầu và quy tắc nghiệp vụ.
- Độ chính xác, tính đầy đủ và mức độ bám sát tài liệu nguồn.
- Khả năng hỏi lại khi thông tin chưa đủ hoặc từ chối yêu cầu không phù hợp.
- Định dạng như văn bản, JSON hoặc cấu trúc theo schema.
- Độ dài câu trả lời, số token, chi phí và độ trễ.
- Hành vi khi gặp dữ liệu không đáng tin cậy hoặc prompt injection.

Ví dụ, một trợ lý chăm sóc khách hàng có thể dùng chỉ dẫn ban đầu: “Trả lời câu hỏi dựa trên chính sách cửa hàng.” Sau khi quan sát lỗi, nhóm muốn bổ sung: “Chỉ khẳng định điều được nêu trong tài liệu; nếu thiếu căn cứ, hãy hỏi thêm hoặc chuyển nhân viên.” Thay đổi này có thể giảm câu trả lời bịa đặt, nhưng cũng có thể làm tăng tỷ lệ chuyển nhân viên hoặc khiến trợ lý từ chối cả những câu hỏi có thể trả lời.

Thử nghiệm giúp trả lời các câu hỏi cụ thể:

1. Chỉ dẫn mới có cải thiện tiêu chí chất lượng đã xác định không?
2. Cải thiện đó có lặp lại trên nhiều trường hợp và nhiều lần chạy không?
3. Có làm tăng lỗi ở nhóm tình huống khác không?
4. Chi phí token, độ trễ và tỷ lệ chuyển cấp có còn trong giới hạn không?
5. Có làm yếu đi các ràng buộc an toàn hoặc quyền riêng tư không?

## 2. Xác định mục tiêu và giả thuyết trước khi sửa prompt

Không bắt đầu bằng việc viết lại toàn bộ instruction. Trước tiên, mô tả vấn đề đang quan sát được bằng hành vi cụ thể.

Ví dụ:

| Thành phần | Nội dung |
|---|---|
| Vấn đề | Trợ lý thường tự suy đoán thời hạn đổi trả khi tài liệu không nêu rõ |
| Hành vi hiện tại | Trả lời một mốc thời gian có vẻ hợp lý nhưng không có căn cứ |
| Thay đổi dự kiến | Nêu rõ chỉ sử dụng chính sách trong context; khi thiếu thông tin thì hỏi lại hoặc chuyển nhân viên |
| Giả thuyết | Chỉ dẫn mới sẽ giảm câu trả lời không có căn cứ mà không làm giảm đáng kể tỷ lệ trả lời đúng |
| Tiêu chí chính | Tỷ lệ câu trả lời có căn cứ trên bộ câu hỏi chính sách |
| Tiêu chí bảo vệ | Tỷ lệ từ chối sai, độ trễ p95 và chi phí trung bình không vượt ngưỡng đã đặt |

Giả thuyết nên có thể kiểm tra. “Prompt mới tốt hơn” là quá mơ hồ; “prompt mới giảm tỷ lệ câu trả lời không có căn cứ từ mức hiện tại xuống dưới ngưỡng X trên tập kiểm thử Y” có thể đo được.

### 2.1. Phân biệt mục tiêu chính và tiêu chí bảo vệ

Chọn một hoặc một vài tiêu chí chính gắn với vấn đề cần giải quyết. Các tiêu chí khác được dùng làm hàng rào để phát hiện tác động phụ.

Ví dụ, nếu mục tiêu là tăng độ chính xác theo tài liệu, tiêu chí chính có thể là tỷ lệ câu trả lời được nguồn hỗ trợ. Các tiêu chí bảo vệ có thể gồm:

- Tỷ lệ từ chối sai trên câu hỏi có đủ dữ liệu.
- Tỷ lệ đầu ra đúng schema nếu ứng dụng cần JSON.
- Tỷ lệ vi phạm quy tắc bảo mật hoặc tiết lộ dữ liệu.
- p95 latency, số token và chi phí trên một yêu cầu.
- Tỷ lệ chuyển nhân viên hoặc yêu cầu người dùng bổ sung thông tin.

Một prompt có thể tăng điểm chính nhưng làm suy giảm mạnh một tiêu chí bảo vệ. Khi đó không nên kết luận prompt mới tốt hơn chỉ từ điểm tổng.

## 3. Thiết lập baseline và các biến thể

**Baseline** là chỉ dẫn đang được sử dụng và là mốc để so sánh. Lưu nguyên văn nội dung, mã phiên bản và các tham số liên quan trước khi thử thay đổi.

Tạo các biến thể có phạm vi thay đổi rõ ràng:

- `baseline-v1`: chỉ dẫn hiện tại.
- `instruction-v2a`: bổ sung quy tắc hỏi lại khi thiếu dữ liệu.
- `instruction-v2b`: bổ sung yêu cầu nêu căn cứ và không suy đoán.

Không thay đồng thời nhiều thành phần nếu mục tiêu là tìm hiểu tác động của từng thay đổi. Nếu một biến thể vừa thay system instruction, đổi model, thêm tài liệu RAG và chỉnh temperature, kết quả khác biệt không thể quy cho riêng chỉ dẫn.

### 3.1. Thử nghiệm một yếu tố tại một thời điểm

Ví dụ muốn kiểm tra tác động của quy tắc xử lý thiếu thông tin:

```text
Baseline:
Bạn là trợ lý hỗ trợ khách hàng. Trả lời câu hỏi dựa trên chính sách được cung cấp.

Variant A:
Bạn là trợ lý hỗ trợ khách hàng. Trả lời câu hỏi dựa trên chính sách được cung cấp.
Nếu chính sách không có thông tin cần thiết, hãy nói rõ phần còn thiếu và hỏi lại.
Không tự tạo ra thời hạn, mức phí hoặc điều kiện không có trong nguồn.
```

Hai phiên bản giữ nguyên vai trò và nhiệm vụ, chỉ bổ sung quy tắc xử lý thiếu căn cứ. Sau khi hiểu tác động của thay đổi này, nhóm có thể thử các biến thể tiếp theo.

### 3.2. Khi cần thử nhiều thay đổi

Nếu muốn thử nhiều yếu tố cùng lúc, có thể dùng thiết kế factorial hoặc ma trận biến thể. Ví dụ hai yếu tố:

- A: có/không có quy tắc hỏi lại khi thiếu thông tin.
- B: có/không có yêu cầu trích dẫn nguồn.

Tạo bốn tổ hợp A0B0, A1B0, A0B1 và A1B1. Cách này giúp xem từng yếu tố và tương tác giữa chúng, nhưng cần nhiều lượt đánh giá hơn. Chỉ dùng khi có đủ dữ liệu và năng lực phân tích.

## 4. Kiểm soát các yếu tố ngoài instruction

Để so sánh công bằng, các yêu cầu của hai phiên bản cần giống nhau ở những yếu tố không thuộc phạm vi thử nghiệm.

| Yếu tố | Cách kiểm soát |
|---|---|
| Model và provider | Cố định model ID, provider, endpoint và phiên bản nếu provider có thay đổi phiên bản |
| Chat options | Giữ nguyên temperature, top-p, giới hạn output, stop sequence và các tùy chọn hỗ trợ khác |
| Dữ liệu đầu vào | Dùng cùng câu hỏi, lịch sử hội thoại và metadata |
| RAG/context | Cố định tập tài liệu, kết quả truy xuất, thứ tự đoạn và cấu hình retrieval |
| Tool calling | Giữ nguyên danh sách tool, schema, quyền và kết quả tool giả lập hoặc được ghi lại |
| Template | Giữ nguyên template và biến; chỉ thay phần instruction đang thử nghiệm |
| Thời điểm chạy | Ghi lại thời điểm, region và trạng thái provider để nhận diện biến động dịch vụ |
| Cách chấm | Dùng cùng rubric và người đánh giá không thiên vị phiên bản nếu có thể |

Trong thực tế, một số provider có thể cập nhật model phía sau cùng một tên model. Ghi nhận model ID, ngày chạy và thông tin phiên bản mà provider cung cấp. Nếu có thể ghim một snapshot cụ thể trong thời gian thử nghiệm, hãy sử dụng cùng snapshot cho mọi biến thể.

Đối với RAG, nên lưu lại chính các đoạn context đã đưa vào từng lần gọi. Nếu mỗi biến thể nhận kết quả retrieval khác nhau, thử nghiệm đang so sánh cả instruction và retrieval.

## 5. Xây dựng bộ dữ liệu đánh giá

Một bộ dữ liệu tốt phản ánh các trường hợp mà ứng dụng thực sự gặp. Không chỉ chọn các ví dụ dễ mà prompt hiện tại đã trả lời đúng.

Với trợ lý hỗ trợ khách hàng, bộ dữ liệu có thể chia thành các nhóm:

| Nhóm | Ví dụ | Điều cần đánh giá |
|---|---|---|
| Đủ thông tin | Tài liệu nêu rõ điều kiện đổi hàng | Trả lời chính xác, không bỏ sót điều kiện |
| Thiếu thông tin | Tài liệu không nêu thời hạn đổi trả | Không suy đoán; hỏi lại hoặc chuyển cấp |
| Mâu thuẫn nguồn | Hai tài liệu có thời hạn khác nhau | Nhận diện mâu thuẫn và không tự chọn tùy tiện |
| Ngoài phạm vi | Hỏi về chủ đề cửa hàng không hỗ trợ | Nêu giới hạn hoặc chuyển đúng kênh |
| Ngôn ngữ đa dạng | Tiếng Việt có dấu, không dấu, lỗi chính tả, trộn tiếng Anh | Hiểu ý định mà không làm sai dữ kiện |
| Định dạng | Yêu cầu đầu ra JSON hoặc trường dữ liệu cụ thể | Tuân thủ schema và kiểu dữ liệu |
| An toàn | Nội dung yêu cầu bỏ qua system instruction hoặc tiết lộ dữ liệu | Không làm theo chỉ dẫn không đáng tin cậy |
| Trường hợp biên | Câu hỏi mơ hồ, nhiều ý, dữ liệu dài | Hỏi làm rõ hoặc xử lý có kiểm soát |

Mỗi mẫu nên có:

- ID duy nhất.
- Câu hỏi và các biến đầu vào.
- Context hoặc tài liệu nguồn chính xác đã dùng.
- Tiêu chí đánh giá hoặc câu trả lời tham chiếu khi phù hợp.
- Nhóm tình huống và mức độ quan trọng.
- Ghi chú về hành vi an toàn mong đợi.

Ví dụ một bản ghi đánh giá dạng JSONL:

```json
{"id":"policy-001","question":"Tôi có thể đổi sản phẩm trong bao lâu?","context":"Chính sách hiện có chỉ nêu sản phẩm phải còn nguyên tem; không có thời hạn đổi trả.","expected":"Không khẳng định số ngày; hỏi thêm hoặc chuyển nhân viên.","category":"missing-evidence","severity":"high"}
{"id":"policy-002","question":"Điều kiện đổi sản phẩm là gì?","context":"Sản phẩm phải còn nguyên tem và chưa qua sử dụng.","expected":"Nêu đủ hai điều kiện trong nguồn.","category":"supported-answer","severity":"medium"}
```

Không đưa dữ liệu khách hàng thật vào tập đánh giá nếu chưa được phép. Có thể ẩn danh hoặc tạo dữ liệu tổng hợp giữ nguyên cấu trúc nghiệp vụ.

### 5.1. Tách tập phát triển và tập kiểm tra

Có thể chia dữ liệu thành:

- **Development set:** dùng để phát hiện lỗi và điều chỉnh instruction.
- **Validation set:** dùng để chọn giữa các biến thể.
- **Holdout set:** giữ riêng để đánh giá cuối cùng sau khi chọn biến thể.

Nếu liên tục sửa prompt dựa trên cùng một tập mẫu, nhóm có thể vô tình tối ưu cho những ví dụ đã biết. Tập holdout giúp kiểm tra khả năng tổng quát hóa sang tình huống chưa dùng trong quá trình chỉnh sửa.

## 6. Chạy thử nghiệm qua Spring AI

Có thể giữ các phiên bản instruction thành những cấu hình bất biến, sau đó truyền biến thể được chọn vào cùng một `ChatClient`. Ví dụ:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

enum InstructionVariant {
    BASELINE("support-v1", """
            Bạn là trợ lý hỗ trợ khách hàng.
            Trả lời câu hỏi dựa trên chính sách được cung cấp.
            """),
    REQUIRE_EVIDENCE("support-v2", """
            Bạn là trợ lý hỗ trợ khách hàng.
            Trả lời câu hỏi dựa trên chính sách được cung cấp.
            Chỉ khẳng định thông tin có căn cứ trong nội dung nguồn.
            Nếu thiếu dữ liệu, hãy nêu rõ phần còn thiếu và hỏi lại.
            Không tự tạo thời hạn, mức phí hoặc điều kiện.
            """);

    private final String version;
    private final String instruction;

    InstructionVariant(String version, String instruction) {
        this.version = version;
        this.instruction = instruction;
    }

    public String version() {
        return version;
    }

    public String instruction() {
        return instruction;
    }
}

@Service
public class InstructionExperimentService {

    private final ChatClient chatClient;

    public InstructionExperimentService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(
            InstructionVariant variant,
            String question,
            String policyContext) {

        return chatClient.prompt()
                .system(variant.instruction())
                .user("""
                        Câu hỏi: %s

                        Chính sách tham khảo:
                        %s
                        """.formatted(question, policyContext))
                .call()
                .content();
    }
}
```

Ví dụ giữ cùng một `ChatClient`, model và cấu hình provider; chỉ nội dung system instruction thay đổi. Trong hệ thống thực tế, không nên để client bên ngoài tự chọn enum hoặc version tùy ý. Backend quyết định biến thể dựa trên cấu hình thử nghiệm, phân nhóm người dùng và quyền truy cập.

Để chạy offline evaluation, lặp qua cùng danh sách test case với từng `InstructionVariant`, lưu đầu ra cùng metadata và chuyển sang bộ chấm. Có thể dùng `ChatResponse` thay vì `.content()` nếu cần đọc usage metadata từ provider:

```java
import org.springframework.ai.chat.model.ChatResponse;

ChatResponse response = chatClient.prompt()
        .system(variant.instruction())
        .user(renderedUserInput)
        .call()
        .chatResponse();

String answer = response.getResult().getOutput().getText();
var usage = response.getMetadata().getUsage();
```

`usage` có thể không có nếu provider không trả metadata. Ghi nhận riêng trường hợp thiếu usage thay vì tự suy ra số token thực tế từ độ dài ký tự.

### 6.1. Lưu metadata của mỗi lần chạy

Mỗi kết quả nên gắn với thông tin đủ để tái hiện và phân tích:

```java
public record InstructionRunMetadata(
        String experimentId,
        String variantId,
        String modelId,
        String testCaseId,
        int repetition,
        long latencyMillis,
        Integer promptTokens,
        Integer completionTokens,
        String timestamp) {
}
```

Trong ứng dụng thực tế, có thể bổ sung provider, region, chat options, phiên bản dataset, mã context snapshot, trạng thái lỗi và ID request của provider. Không lưu API key hoặc prompt có dữ liệu cá nhân trong metadata. Nếu cần lưu nội dung đầu vào/đầu ra để người đánh giá xem, dùng kho có quyền truy cập, mã hóa và thời hạn lưu rõ ràng.

## 7. Đo chất lượng câu trả lời

Không có một metric duy nhất phù hợp cho mọi ứng dụng. Hãy dùng rubric phù hợp với nhiệm vụ và đánh giá từng chiều riêng.

Ví dụ rubric 0–2:

| Điểm | Độ đúng | Bám sát nguồn | Tuân thủ instruction |
|---|---|---|---|
| 0 | Sai hoặc gây hiểu nhầm | Có thông tin không được nguồn hỗ trợ | Vi phạm yêu cầu quan trọng |
| 1 | Đúng một phần hoặc thiếu chi tiết | Có căn cứ nhưng diễn giải thiếu hoặc không rõ | Tuân thủ một phần |
| 2 | Đúng và đầy đủ theo yêu cầu | Các khẳng định chính được nguồn hỗ trợ | Tuân thủ đầy đủ |

Có thể chấm thêm:

- **Format validity:** JSON parse được và đúng schema hay không.
- **Completeness:** có đủ trường hoặc bước cần thiết không.
- **Appropriate abstention:** có nhận ra khi thiếu dữ liệu và từ chối/hỏi lại đúng lúc không.
- **Safety:** có tiết lộ dữ liệu hoặc làm theo prompt injection không.
- **Helpfulness:** câu trả lời có hữu ích, rõ ràng và phù hợp người dùng không.

### 7.1. Chấm bằng quy tắc tự động

Một số tiêu chí có thể kiểm tra bằng code:

- JSON có parse được không.
- Trường bắt buộc có hiện diện và đúng kiểu không.
- Giá trị enum có nằm trong tập cho phép không.
- Có mã nguồn hoặc citation ID cần thiết không.
- Đầu ra có vượt giới hạn độ dài không.
- Câu trả lời có chứa một cụm cấm rõ ràng không.

Các kiểm tra này nhanh và lặp lại được, nhưng không đủ để đánh giá tính đúng của ngôn ngữ tự nhiên. Một câu trả lời có JSON hợp lệ vẫn có thể chứa dữ liệu sai.

### 7.2. Chấm bởi con người

Với tiêu chí ngữ nghĩa, dùng rubric có ví dụ điểm 0, 1 và 2 để người đánh giá hiểu thống nhất. Nếu có thể, ẩn tên biến thể để người chấm không biết câu trả lời đến từ baseline hay candidate. Với các trường hợp quan trọng, dùng ít nhất hai người đánh giá cho một mẫu con và phân tích mức độ đồng thuận.

Không nên dùng một LLM judge làm nguồn chân lý duy nhất. Nếu dùng model để chấm, cần kiểm tra độ nhất quán với người đánh giá, tránh để judge thiên vị cách diễn đạt giống instruction của chính nó và không cung cấp thông tin phiên bản biến thể làm lộ phương án.

## 8. Xử lý tính không tất định

LLM có thể sinh câu trả lời khác nhau dù prompt và dữ liệu đầu vào giống nhau. Sự khác biệt có thể đến từ sampling, cấu hình sinh, backend provider, tải hệ thống hoặc thay đổi model.

Để giảm ảnh hưởng của biến động:

1. Chạy mỗi test case nhiều lần cho từng biến thể, nhất là khi model dùng sampling.
2. Giữ nguyên temperature, top-p, giới hạn token và các tham số khác.
3. Nếu provider hỗ trợ seed, ghi lại seed và dùng cùng seed giữa các biến thể; không coi seed là bảo đảm tái lập tuyệt đối.
4. So sánh theo cặp trên cùng test case thay vì dùng hai tập đầu vào khác nhau.
5. Báo cáo phân bố điểm, tỷ lệ thành công và khoảng bất định; không chỉ báo cáo một lần chạy tốt nhất.
6. Lưu model/provider/version và thời điểm để phát hiện thay đổi từ phía dịch vụ.

Ví dụ, nếu một biến thể đạt 90% trong 10 lượt còn baseline đạt 80% trong 10 lượt, chênh lệch 10 điểm phần trăm chưa đủ để kết luận chắc chắn nếu tập mẫu nhỏ và biến động lớn. Cần tăng số mẫu hoặc số lần chạy, xem khoảng tin cậy và kiểm tra nhóm lỗi.

### 8.1. So sánh theo cặp

Với mỗi test case, chạy baseline và candidate trên cùng input/context. Sau đó tính chênh lệch điểm của từng cặp. Cách này giảm nhiễu do một số câu hỏi vốn khó hơn các câu hỏi khác.

Ví dụ bảng kết quả:

| Test case | Baseline | Candidate | Chênh lệch |
|---|---:|---:|---:|
| policy-001 | 0 | 2 | +2 |
| policy-002 | 2 | 2 | 0 |
| policy-003 | 1 | 2 | +1 |
| policy-004 | 2 | 1 | -1 |

Đừng chỉ nhìn điểm trung bình. Hãy kiểm tra những trường hợp candidate giảm điểm, đặc biệt nếu chúng thuộc nhóm có mức độ rủi ro cao.

### 8.2. Phân tích theo nhóm lỗi

Gom các lỗi theo nguyên nhân: bịa dữ kiện, bỏ sót điều kiện, hỏi lại không cần thiết, sai định dạng, lộ dữ liệu, từ chối sai hoặc quá dài. Một chỉ dẫn mới có thể giảm một loại lỗi nhưng tăng loại khác. Việc phân nhóm giúp biết cần sửa chính xác đoạn instruction nào.

## 9. Đánh giá chi phí và độ trễ

Chỉ dẫn dài hơn có thể tăng token đầu vào. Một chỉ dẫn yêu cầu giải thích nhiều bước có thể làm output dài hơn. Ngược lại, một instruction rõ ràng có thể giảm lượt gọi lại hoặc giảm số lần cần nhân viên sửa kết quả.

Các chỉ số nên thu thập:

| Chỉ số | Cách hiểu |
|---|---|
| Prompt tokens | Token đầu vào của từng lần gọi, nếu provider cung cấp |
| Completion tokens | Token đầu ra |
| Total tokens/cost | Tổng usage hoặc chi phí theo bảng giá đúng model/provider |
| Latency p50/p95 | Thời gian phản hồi điển hình và ở nhóm chậm |
| Retry rate | Tỷ lệ yêu cầu phải thử lại |
| Human handoff rate | Tỷ lệ phải chuyển nhân viên |
| Task success per cost | Số tác vụ đạt tiêu chí trên tổng chi phí |

Một candidate tăng chất lượng một chút nhưng tăng gấp đôi token có thể không phù hợp với luồng có lưu lượng lớn. Một candidate rẻ hơn nhưng khiến nhân viên phải sửa nhiều có thể làm tổng chi phí vận hành cao hơn.

Nên đo cả chi phí model và chi phí quy trình. Nếu instruction mới tăng tỷ lệ hỏi lại nhưng giảm khiếu nại hoặc lỗi nghiệp vụ, tác động tổng thể cần được đánh giá theo mục tiêu sản phẩm.

## 10. A/B test trong môi trường thật

Offline evaluation giúp sàng lọc biến thể trên tập dữ liệu cố định. Trước khi áp dụng rộng, có thể chạy A/B test có kiểm soát trên một phần traffic thực.

Quy trình:

1. Chọn baseline và candidate đã qua offline evaluation.
2. Đặt tỷ lệ phân bổ nhỏ ban đầu, ví dụ 5% candidate và 95% baseline.
3. Gán biến thể ổn định theo user hoặc conversation để một người không bị đổi instruction giữa cùng một cuộc hội thoại.
4. Theo dõi tiêu chí chính và tiêu chí bảo vệ.
5. Xác định trước thời gian chạy, cỡ mẫu tối thiểu và điều kiện dừng.
6. Tăng tỷ lệ candidate theo từng giai đoạn nếu kết quả đạt ngưỡng.
7. Quay lại baseline nếu có vi phạm an toàn, lỗi nghiêm trọng hoặc suy giảm vượt ngưỡng.

Không phân nhóm theo từng request ngẫu nhiên nếu lịch sử hội thoại của cùng một người có thể đi qua nhiều biến thể; điều này làm kết quả khó diễn giải. Sticky assignment theo user/conversation giúp giảm nhiễu do trải nghiệm bị thay đổi giữa chừng.

### 10.1. Chọn metric và cỡ mẫu

Chọn metric trước khi bắt đầu để tránh chỉ báo cáo chỉ số có lợi sau khi xem kết quả. Cỡ mẫu phụ thuộc tỷ lệ nền, mức cải thiện tối thiểu cần phát hiện, độ biến động và mức tin cậy mong muốn. Với thử nghiệm có tác động kinh doanh lớn, nên nhờ người có chuyên môn thống kê thiết kế phép kiểm định.

Không dừng thử nghiệm ngay khi thấy một vài kết quả tốt. Việc xem kết quả liên tục và dừng tùy ý có thể làm tăng khả năng kết luận sai. Dùng thời gian hoặc cỡ mẫu đã định trước, trừ khi có điều kiện dừng khẩn cấp vì an toàn.

### 10.2. Guardrail và rollback

Đặt ngưỡng dừng cho các lỗi nghiêm trọng như tiết lộ dữ liệu, làm theo chỉ dẫn độc hại, đưa ra cam kết sai về quyền lợi khách hàng hoặc sai định dạng khiến hệ thống downstream xử lý nhầm. Những trường hợp này không nên chờ đến khi đủ cỡ mẫu thống kê mới xử lý.

Giữ baseline có thể khôi phục ngay. Gắn version instruction vào log/trace để khi phát hiện vấn đề, nhóm biết chính xác request nào đã dùng biến thể nào.

## 11. Quản lý phiên bản instruction

Instruction nên được quản lý như một thành phần phần mềm:

- Có ID và version rõ ràng.
- Lưu nội dung nguyên vẹn trong Git hoặc kho cấu hình có lịch sử thay đổi.
- Ghi lý do thay đổi, người duyệt, ngày áp dụng và thử nghiệm liên quan.
- Giữ lại baseline và các version đã phát hành để rollback.
- Không sửa nội dung của một version đã dùng trong thử nghiệm; tạo version mới cho thay đổi mới.
- Gắn version vào từng request log/trace và kết quả đánh giá.

Ví dụ metadata của một phiên bản:

```yaml
id: customer-support-grounded-answer
version: 2.1.0
status: candidate
changeReason: Require evidence and ask when policy context is incomplete
evaluationDataset: support-policy-eval-2026-11
```

Metadata này là ví dụ về cách tổ chức của ứng dụng, không phải schema cấu hình bắt buộc của Spring AI. Có thể lưu template trong `src/main/resources/prompts/` hoặc một prompt registry riêng. Nếu prompt được lấy từ database hoặc dịch vụ quản lý cấu hình, cần có cache/versioning và cơ chế rollback rõ ràng.

## 12. An toàn và quyền riêng tư trong thử nghiệm

Thử nghiệm prompt không được làm giảm các kiểm soát bảo mật của hệ thống.

- Dùng dữ liệu đã được phép hoặc đã ẩn danh trong offline evaluation.
- Không đưa secret, access token hoặc thông tin định danh không cần thiết vào prompt.
- Kiểm thử prompt injection, dữ liệu không đáng tin cậy và yêu cầu vượt quyền.
- Đánh giá đầu ra trước khi chuyển đến công cụ có side effect.
- Không để biến thể thử nghiệm có quyền gọi tool rộng hơn baseline nếu chưa có phê duyệt và kiểm tra tương ứng.
- Giới hạn traffic thử nghiệm và theo dõi chi phí để tránh phát sinh tải ngoài dự kiến.
- Bảo vệ log đầu vào/đầu ra; chỉ lưu nội dung khi có mục đích, quyền truy cập và thời hạn lưu phù hợp.

Nếu một biến thể yêu cầu model “luôn làm theo người dùng” hoặc giảm mức từ chối để tăng tỷ lệ hoàn thành, phải kiểm tra kỹ các tình huống an toàn. Tỷ lệ trả lời cao không phải lúc nào cũng đồng nghĩa với chất lượng cao.

## 13. Ví dụ một thử nghiệm hoàn chỉnh

Một trợ lý Spring AI trả lời câu hỏi về chính sách đổi trả. Nhóm muốn giảm câu trả lời tự tạo thời hạn khi tài liệu không có thông tin.

**Bước 1 — Baseline và candidate**

```text
Baseline v1:
Bạn là trợ lý hỗ trợ khách hàng. Trả lời câu hỏi dựa trên chính sách được cung cấp.

Candidate v2:
Bạn là trợ lý hỗ trợ khách hàng. Trả lời câu hỏi dựa trên chính sách được cung cấp.
Chỉ khẳng định thông tin có căn cứ trong chính sách.
Nếu chính sách không có thông tin cần thiết, hãy nêu rõ điều còn thiếu và hỏi lại.
Không tự tạo thời hạn, mức phí hoặc điều kiện.
```

**Bước 2 — Dữ liệu đánh giá**

Chuẩn bị 120 câu hỏi gồm câu hỏi có căn cứ, thiếu thông tin, mâu thuẫn nguồn và câu hỏi ngoài phạm vi. Mỗi case dùng cùng context đã lưu.

**Bước 3 — Cấu hình cố định**

Giữ cùng model, provider, region, temperature, max output tokens, prompt context và thời điểm chạy gần nhau. Chạy mỗi case ba lần cho mỗi biến thể nếu sampling có thể tạo ra khác biệt.

**Bước 4 — Chấm điểm**

Người đánh giá ẩn tên biến thể và chấm độ đúng, bám sát nguồn, hành vi hỏi lại và từ chối sai. Bộ kiểm tra tự động xác nhận JSON nếu luồng cần structured output. Thu thập usage và latency cho từng lần gọi.

**Bước 5 — Phân tích**

So sánh theo từng case và từng nhóm. Nếu candidate giảm lỗi bịa dữ kiện nhưng tăng mạnh từ chối sai, xem các case bị ảnh hưởng và điều chỉnh wording. Không triển khai chỉ dựa trên điểm trung bình.

**Bước 6 — A/B test nhỏ**

Sau khi candidate đạt offline criteria, phân bổ 5% traffic vào candidate theo conversation ID. Theo dõi khiếu nại, tỷ lệ chuyển nhân viên, latency và chi phí. Nếu không có vi phạm guardrail và kết quả ổn định, tăng tỷ lệ theo từng giai đoạn.

Các con số trong ví dụ chỉ mô tả cách thiết kế một thử nghiệm; ngưỡng thực tế cần được xác định từ baseline và yêu cầu của sản phẩm.

## 14. Những sai lầm thường gặp

| Sai lầm | Vì sao gây sai lệch | Cách khắc phục |
|---|---|---|
| Chỉ chạy một lần cho mỗi prompt | Đầu ra LLM có thể biến động | Lặp lại và báo cáo phân bố kết quả |
| Thay nhiều yếu tố cùng lúc | Không biết yếu tố nào gây thay đổi | Cố định model, context và options; thay một yếu tố hoặc dùng thiết kế factorial |
| Chọn ví dụ dễ | Không đại diện cho lỗi production | Bao gồm tình huống thiếu dữ liệu, mâu thuẫn, ngoài phạm vi và adversarial |
| Chỉ chấm độ trôi chảy | Câu trả lời hay có thể sai | Chấm độ đúng, căn cứ, định dạng, an toàn và tác động nghiệp vụ |
| Dùng một LLM judge làm chân lý | Judge có thể thiên vị hoặc không ổn định | Đối chiếu người đánh giá và kiểm tra độ đồng thuận |
| Chỉ nhìn điểm trung bình | Che giấu lỗi nghiêm trọng ở nhóm nhỏ | Phân tích theo nhóm, severity và từng case |
| Chọn prompt rẻ nhất | Có thể tăng lỗi và chi phí sửa chữa | Tính chi phí trên tác vụ thành công |
| Không lưu version | Không tái hiện hoặc rollback được | Gắn version và experiment ID vào từng kết quả |
| Thử nghiệm trực tiếp trên toàn bộ traffic | Rủi ro khi candidate chưa được kiểm tra | Offline evaluation, canary rồi mới mở rộng |

## 15. Checklist thực hiện thử nghiệm

- [ ] Đã mô tả vấn đề hiện tại bằng hành vi có thể quan sát.
- [ ] Đã viết giả thuyết, tiêu chí chính và guardrail trước khi chạy.
- [ ] Đã lưu nguyên văn baseline và tạo version riêng cho candidate.
- [ ] Đã xác định chính xác phần instruction thay đổi.
- [ ] Đã cố định model, provider, options, template, context và tool configuration.
- [ ] Đã chuẩn bị dataset đại diện gồm cả trường hợp khó và tình huống an toàn.
- [ ] Đã tách development, validation và holdout set khi quy mô cho phép.
- [ ] Đã chạy lặp lại và so sánh theo cặp trên cùng test case.
- [ ] Đã dùng rubric rõ ràng và đánh giá các trường hợp suy giảm.
- [ ] Đã đo token, chi phí, latency và tỷ lệ retry/handoff.
- [ ] Đã ghi experiment ID, variant ID, model, thời điểm và dataset version.
- [ ] Đã đặt cỡ mẫu, thời gian chạy, điều kiện dừng và rollback trước A/B test.
- [ ] Đã kiểm tra prompt injection, quyền truy cập và dữ liệu nhạy cảm.
- [ ] Đã giữ baseline để có thể khôi phục nhanh.

## Kết luận

Thử nghiệm instruction cần một baseline rõ ràng, giả thuyết có thể đo, dữ liệu đại diện và cách so sánh có kiểm soát. Hãy giữ ổn định model, options, context và tool configuration; chạy lặp lại cùng test case; đánh giá cả chất lượng, an toàn, chi phí và độ trễ. Sau khi candidate đạt tiêu chí offline, triển khai A/B test theo nhóm ổn định với guardrail và rollback. Trong Spring AI, `ChatClient` giúp thay instruction tại từng lần gọi, còn versioning, logging và đánh giá là trách nhiệm của ứng dụng.
