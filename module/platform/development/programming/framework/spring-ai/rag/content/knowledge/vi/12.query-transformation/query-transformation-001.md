# Giữ nguyên mục đích câu hỏi khi chuẩn hóa đầu vào

Trong ứng dụng **SPRING_AI_RAG**, câu hỏi của người dùng thường được chuẩn hóa hoặc viết lại trước khi tạo embedding và tìm tài liệu. Bước này giúp xử lý lỗi chính tả, cách viết tắt, câu hỏi phụ thuộc hội thoại và thuật ngữ không đồng nhất. Tuy nhiên, một truy vấn dễ đọc hơn chưa chắc là truy vấn đúng hơn. Nếu quá trình biến đổi làm mất phủ định, thay đổi con số, bỏ điều kiện hoặc tự suy đoán đối tượng, hệ thống có thể tìm đúng tài liệu cho một câu hỏi khác với điều người dùng thực sự muốn hỏi.

Nguyên tắc cốt lõi là **cải thiện cách diễn đạt nhưng giữ nguyên mục đích, phạm vi và các ràng buộc có ý nghĩa của câu hỏi**. Khi thông tin còn mơ hồ, phải giữ lại sự mơ hồ hoặc yêu cầu người dùng làm rõ. Không tự bổ sung dữ kiện chỉ để tạo ra một truy vấn có vẻ hoàn chỉnh.

Bài học này trình bày cách nhận diện ý định, chuẩn hóa an toàn, viết lại truy vấn có kiểm soát và đánh giá xem câu hỏi sau biến đổi có còn tương đương với câu hỏi ban đầu hay không.

## 1. Vì sao phải bảo toàn mục đích câu hỏi?

RAG dùng truy vấn để tìm các đoạn tài liệu làm bằng chứng cho câu trả lời. Chỉ một thay đổi nhỏ trong câu hỏi cũng có thể thay đổi tập tài liệu cần truy xuất.

Ví dụ:

| Câu hỏi gốc | Biến đổi sai | Thay đổi ý nghĩa |
|---|---|---|
| “Không áp dụng cho khách hàng cá nhân?” | “Áp dụng cho khách hàng cá nhân?” | Mất phủ định |
| “Thời hạn tối đa là 30 ngày?” | “Thời hạn là 30 ngày?” | Mất ý nghĩa giới hạn tối đa |
| “Có bắt buộc mã hóa dữ liệu sao lưu không?” | “Nên mã hóa dữ liệu sao lưu như thế nào?” | Đổi câu hỏi về nghĩa vụ thành câu hỏi hướng dẫn |
| “Chính sách có hiệu lực trước ngày 1/7 không?” | “Chính sách có hiệu lực từ ngày 1/7 không?” | Đổi quan hệ thời gian |
| “So sánh bản v3 với v4” | “Tóm tắt bản v4” | Mất yêu cầu so sánh |
| “Chỉ lấy tài liệu production” | “Lấy tài liệu production” | Có thể làm mất ý nghĩa loại trừ các môi trường khác |

Nếu truy vấn sau biến đổi khác ý định, retrieval có thể trả về những tài liệu liên quan đến câu mới nhưng không trả lời câu hỏi thực tế. Chat model sau đó có thể tạo câu trả lời mạch lạc, có trích dẫn hợp lệ về mặt định dạng nhưng sai với yêu cầu ban đầu.

Bảo toàn ý định cần được xem là một điều kiện chất lượng của pre-retrieval. Không nên đánh giá bước chuẩn hóa chỉ bằng độ trôi chảy hoặc độ giống ngữ nghĩa tổng quát giữa hai câu.

## 2. Nhận diện các thành phần ý nghĩa cần giữ

Trước khi chuẩn hóa, cần nhận biết những yếu tố làm thay đổi câu trả lời. Không phải câu hỏi nào cũng chứa tất cả yếu tố dưới đây, nhưng các yếu tố xuất hiện phải được giữ nguyên.

| Thành phần | Nội dung cần giữ | Ví dụ |
|---|---|---|
| Ý định (intent) | Người dùng muốn tìm, giải thích, liệt kê, so sánh hay xác minh điều gì | “So sánh hai phương án” không phải “mô tả phương án A” |
| Đối tượng (entity) | Sản phẩm, hệ thống, người dùng, loại dữ liệu hoặc thành phần được hỏi | “Hồ sơ khách hàng” khác “nhật ký ứng dụng” |
| Phủ định và lượng từ | Không, chưa, chỉ, tất cả, bất kỳ, ít nhất, tối đa | “Không được chia sẻ” khác “được chia sẻ” |
| Điều kiện (condition) | Điều kiện áp dụng, ngoại lệ và mệnh đề phụ | “Nếu người dùng là quản trị viên” |
| Phạm vi (scope) | Tenant, môi trường, nhóm người dùng, sản phẩm hoặc loại tài liệu | Production khác staging |
| Thời gian | Ngày, khoảng thời gian, thời điểm hiệu lực và thứ tự trước/sau | “Trước ngày 1/7” khác “từ ngày 1/7” |
| Số liệu và đơn vị | Con số, tỷ lệ, giới hạn, đơn vị đo | 30 ngày khác 30 giờ |
| Phiên bản | Phiên bản phần mềm, tài liệu hoặc chính sách | v3 khác v4 |
| Quan hệ so sánh | Lớn hơn, nhỏ hơn, bằng, trước, sau, nhanh hơn | “Tối đa 5” khác “ít nhất 5” |
| Định dạng mong muốn | Bảng, danh sách, ví dụ, giải thích ngắn hoặc so sánh | “Liệt kê tất cả” không phải “nêu ví dụ” |
| Mức độ chắc chắn | Câu hỏi giả định, yêu cầu xác nhận hay khẳng định một tiền đề | “Có phải X không?” không khẳng định X là đúng |

### 2.1. Giữ nguyên phủ định và lượng từ

Các từ ngắn có thể quyết định toàn bộ ý nghĩa. Đặc biệt chú ý:

- “không”, “chưa”, “không còn”, “không được”.
- “chỉ”, “duy nhất”, “ngoại trừ”.
- “tất cả”, “mỗi”, “bất kỳ”.
- “ít nhất”, “nhiều nhất”, “tối đa”, “tối thiểu”.

Ví dụ, “Tài khoản chưa xác minh có được truy cập API không?” không thể rút gọn thành “Tài khoản xác minh có truy cập API không?”. Tương tự, “Chỉ quản trị viên được xóa tài liệu” cần giữ từ “chỉ”, vì nó xác định giới hạn quyền.

Nếu mô hình viết lại câu hỏi, nên yêu cầu nó giữ nguyên các từ mang ý nghĩa phủ định, giới hạn và điều kiện. Sau khi nhận kết quả, ứng dụng vẫn cần kiểm tra những yếu tố này thay vì tin rằng prompt luôn được tuân thủ.

### 2.2. Giữ nguyên con số, đơn vị và mốc thời gian

Không chuyển đổi số liệu nếu không có quy tắc rõ ràng và không được người dùng yêu cầu. Cần giữ cả quan hệ so sánh:

- “Không quá 30 ngày” là giới hạn trên.
- “Ít nhất 30 ngày” là giới hạn dưới.
- “Trong vòng 30 ngày kể từ khi nhận” có mốc bắt đầu.
- “Trước ngày 30/6” không tương đương “đến hết ngày 30/6”.
- “Phiên bản 2.1” không phải “phiên bản 2”.

Nếu chuẩn hóa định dạng ngày hoặc số, phải giữ nguyên múi giờ, lịch, đơn vị và cách diễn giải. Khi “03/04/2026” có thể là ngày 3 tháng 4 hoặc ngày 4 tháng 3, không tự chọn một cách hiểu nếu ngữ cảnh không xác nhận.

### 2.3. Giữ đúng loại yêu cầu

Một số câu hỏi cùng nhắc đến một chủ đề nhưng yêu cầu khác nhau:

- “Chính sách quy định gì?” yêu cầu tìm nội dung quy định.
- “Vì sao chính sách quy định như vậy?” yêu cầu giải thích lý do.
- “Chính sách có được tuân thủ không?” yêu cầu đánh giá bằng chứng tuân thủ.
- “Làm thế nào để tuân thủ?” yêu cầu hướng dẫn hành động.
- “Có ngoại lệ nào không?” tập trung vào trường hợp loại trừ.

Query rewriting không được tự chuyển một loại yêu cầu sang loại khác. Đặc biệt, câu hỏi xác minh không nên được viết lại thành một tiền đề khẳng định.

## 3. Phân biệt chuẩn hóa, viết lại, mở rộng và nén truy vấn

Các kỹ thuật biến đổi truy vấn có mục tiêu khác nhau. Cần chọn đúng kỹ thuật và đánh giá theo mục tiêu tương ứng.

| Kỹ thuật | Mục tiêu | Mức thay đổi được phép |
|---|---|---|
| Chuẩn hóa (normalization) | Sửa khác biệt về trình bày, mã hóa hoặc cách viết | Thấp; giữ nguyên từ và cấu trúc ý nghĩa |
| Viết lại (rewriting) | Diễn đạt rõ hơn hoặc làm rõ tham chiếu từ hội thoại | Có thay đổi câu chữ; phải giữ nguyên ý định và ràng buộc |
| Mở rộng (expansion) | Tạo thêm biến thể hoặc truy vấn con để tăng khả năng tìm kiếm | Có thể thêm truy vấn, không được thêm tiền đề chưa được xác nhận |
| Nén (compression) | Rút gọn câu hỏi dài hoặc lịch sử hội thoại | Chỉ bỏ phần không cần thiết cho ý định truy xuất |
| Dịch (translation) | Chuyển truy vấn sang ngôn ngữ phù hợp với kho tài liệu | Phải giữ thuật ngữ, tên riêng, phủ định, số liệu và sắc thái |

### 3.1. Chuẩn hóa không làm thay đổi ý nghĩa

Chuẩn hóa thường xử lý:

- Khoảng trắng thừa, xuống dòng và Unicode tương đương.
- Lỗi gõ phổ biến khi có thể xác định chắc chắn.
- Cách viết hoa/thường không mang ý nghĩa phân biệt.
- Từ viết tắt đã có ánh xạ rõ ràng trong từ điển nghiệp vụ.
- Cách viết tên gọi đồng nhất đã được xác nhận.

Ví dụ:

- “cau hinh vector  store” → “cấu hình vector store”.
- “SpringAI” → “Spring AI” nếu đây là quy tắc chuẩn của ứng dụng.
- Dạng Unicode kết hợp dấu → dạng Unicode NFC tương đương.

Không tự đổi thuật ngữ chuyên ngành, tên lớp, mã lỗi, chuỗi cấu hình hoặc tên sản phẩm chỉ vì chúng trông giống lỗi chính tả. Nếu không chắc chắn, giữ nguyên từ gốc và có thể thêm một biến thể tìm kiếm riêng.

### 3.2. Viết lại truy vấn để giải quyết tham chiếu

Câu hỏi phụ thuộc hội thoại có thể cần viết lại để retrieval hiểu đầy đủ.

Ví dụ:

- Ngữ cảnh: “Tôi đang triển khai RAG cho kho tài liệu của hệ thống thanh toán.”
- Câu hỏi tiếp theo: “Còn khi chạy production thì sao?”
- Truy vấn viết lại: “Khi triển khai ứng dụng RAG cho kho tài liệu của hệ thống thanh toán trong môi trường production, cần lưu ý điều gì?”

Truy vấn viết lại chỉ hợp lệ nếu “production” được hiểu là môi trường triển khai của hệ thống thanh toán trong ngữ cảnh hiện tại. Nếu hội thoại trước có nhiều hệ thống hoặc nhiều chủ đề có thể được nhắc đến, cần hỏi rõ thay vì tự chọn một đối tượng.

### 3.3. Mở rộng không được biến giả thuyết thành sự thật

Giả sử người dùng hỏi “Làm sao cấu hình embedding cho tiếng Việt?”. Có thể mở rộng thành các truy vấn:

- “Embedding model hỗ trợ tiếng Việt.”
- “Đánh giá chất lượng vector retrieval với tài liệu tiếng Việt.”
- “Xử lý tiếng Việt trước khi tạo embedding.”

Đây là các hướng tìm kiếm bổ sung cùng phục vụ mục tiêu ban đầu. Không nên tự mở rộng thành “Dùng mô hình X với 1024 chiều” nếu người dùng chưa chọn mô hình đó.

Khi tạo nhiều truy vấn con, lưu quan hệ giữa chúng và câu hỏi gốc. Generation phải tổng hợp các kết quả để trả lời yêu cầu ban đầu, không coi mỗi truy vấn con là một câu hỏi độc lập không liên quan.

### 3.4. Nén truy vấn phải giữ điều kiện quan trọng

Một câu hỏi dài có thể chứa nhiều thông tin không cần thiết cho retrieval, nhưng không được loại bỏ điều kiện ảnh hưởng đến kết quả.

Ví dụ:

- Câu hỏi: “Trong hệ thống thanh toán đang chạy production, đối với nhật ký chứa mã giao dịch nhưng không chứa thông tin thẻ, chính sách lưu giữ hiện hành quy định thời hạn tối đa bao lâu?”
- Truy vấn nén hợp lệ: “Thời hạn lưu giữ tối đa theo chính sách hiện hành cho nhật ký production chứa mã giao dịch nhưng không chứa thông tin thẻ là bao lâu?”

Bản nén vẫn giữ môi trường, loại dữ liệu, điều kiện loại trừ và yêu cầu về giới hạn tối đa. Nếu bỏ “không chứa thông tin thẻ”, hệ thống có thể truy xuất chính sách dành cho dữ liệu nhạy cảm khác.

## 4. Dùng ngữ cảnh hội thoại mà không tự suy đoán

Lịch sử hội thoại có thể giúp giải quyết các tham chiếu như “nó”, “phiên bản đó”, “còn trường hợp kia”. Tuy nhiên, không phải mọi chi tiết cũ đều còn liên quan đến câu hỏi hiện tại.

Trước khi dùng lịch sử để viết lại, cần kiểm tra:

1. Tham chiếu có một đối tượng duy nhất và rõ ràng không?
2. Đối tượng có còn thuộc chủ đề hiện tại không?
3. Điều kiện ở lượt trước có còn được áp dụng hay người dùng đã thay đổi phạm vi?
4. Có mâu thuẫn giữa câu hỏi mới và thông tin cũ không?
5. Việc thêm ngữ cảnh có làm thay đổi ý định hoặc mở rộng phạm vi không?

Ví dụ:

- Người dùng: “Tôi đang so sánh PostgreSQL và Redis cho vector store.”
- Người dùng: “Cái nào dễ backup hơn?”
- Có thể viết lại: “So sánh khả năng backup của PostgreSQL và Redis khi dùng làm vector store.”

Nhưng nếu giữa hai câu hỏi có thêm một chủ đề khác về chat model, “cái nào” có thể không còn rõ. Khi đó, yêu cầu làm rõ là lựa chọn đúng.

Không đưa toàn bộ lịch sử hội thoại vào truy vấn. Chỉ lấy phần ngữ cảnh cần thiết để xác định tham chiếu và điều kiện còn hiệu lực. Việc nén lịch sử cũng cần giữ các quyết định và ràng buộc đã được người dùng xác nhận.

## 5. Biểu diễn ý định trước khi tạo truy vấn mới

Một cách giúp giảm biến đổi sai là tách việc nhận diện ý định khỏi việc tạo câu truy vấn. Ứng dụng có thể biểu diễn câu hỏi thành một cấu trúc trung gian để kiểm tra các trường quan trọng trước và sau biến đổi.

Ví dụ, câu hỏi:

“Chính sách hiện hành có bắt buộc mã hóa bản sao lưu production trước ngày 1/7/2026 không?”

Có thể được biểu diễn như sau:

```json
{
  "intent": "verify_requirement",
  "subject": "backup data",
  "action": "encryption",
  "environment": "production",
  "document_status": "current",
  "condition": {
    "type": "effective_before",
    "date": "2026-07-01"
  },
  "polarity": "positive_question",
  "expected_answer": "yes_no_with_evidence"
}
```

Đây là cấu trúc minh họa do ứng dụng định nghĩa, không phải schema bắt buộc của Spring AI. Các trường cần thiết tùy miền nghiệp vụ. Sau khi viết lại, ứng dụng có thể so sánh cấu trúc ý định trước và sau:

- Intent vẫn là xác minh nghĩa vụ.
- Đối tượng vẫn là dữ liệu sao lưu.
- Hành động vẫn là mã hóa.
- Môi trường vẫn là production.
- Trạng thái tài liệu vẫn là hiện hành.
- Mốc thời gian vẫn là trước ngày 1/7/2026.
- Câu hỏi vẫn yêu cầu câu trả lời có/không kèm bằng chứng.

Nếu một trường bị mất hoặc thay đổi mà không có lý do hợp lệ, truy vấn cần được giữ nguyên hoặc yêu cầu làm rõ.

## 6. Thiết kế quy trình biến đổi truy vấn có kiểm soát

Một quy trình có thể gồm các bước:

```mermaid
flowchart TD
    A["Câu hỏi gốc"] --> B["Phân tích intent và ràng buộc"]
    B --> C["Chuẩn hóa hình thức"]
    C --> D{"Có tham chiếu hoặc mơ hồ?"}
    D -- "Không" --> G["Tạo truy vấn tìm kiếm"]
    D -- "Có, xác định rõ" --> E["Viết lại từ ngữ cảnh đã xác nhận"]
    D -- "Có, chưa rõ" --> F["Yêu cầu làm rõ"]
    E --> H["Kiểm tra intent và các trường quan trọng"]
    H --> I{"Bảo toàn ý nghĩa?"}
    I -- "Có" --> G
    I -- "Không" --> F
    G --> J["Retrieval"]
```

Chi tiết từng bước:

1. **Giữ câu hỏi gốc:** lưu nguyên văn câu hỏi để so sánh, audit và hiển thị khi cần.
2. **Phân tích ý định:** nhận diện loại yêu cầu, đối tượng, điều kiện, phủ định, thời gian và định dạng.
3. **Chuẩn hóa hình thức:** sửa lỗi chắc chắn và thống nhất cách viết mà không thay đổi ý nghĩa.
4. **Giải quyết tham chiếu:** dùng ngữ cảnh hội thoại khi có căn cứ rõ ràng.
5. **Tạo truy vấn:** viết lại hoặc tạo các truy vấn con nếu có lợi cho retrieval.
6. **Kiểm tra tương đương:** so sánh các trường ý nghĩa quan trọng giữa câu gốc và câu đã biến đổi.
7. **Quyết định:** chấp nhận truy vấn, giữ nguyên câu gốc hoặc yêu cầu người dùng làm rõ.
8. **Ghi nhận:** lưu phiên bản transformer và lý do biến đổi để có thể tái lập.

Không cần gọi chat model cho mọi bước. Các phép chuẩn hóa hình thức có quy tắc xác định nên dùng code để giảm độ trễ và tránh biến đổi ngoài dự kiến. Chỉ dùng mô hình cho những tác vụ cần hiểu ngữ cảnh hoặc diễn đạt lại, sau đó kiểm tra kết quả.

## 7. Áp dụng trong ứng dụng Spring AI

Spring AI có abstraction cho các bước biến đổi truy vấn trong luồng RAG, chẳng hạn `QueryTransformer` trong module retrieval augmentation ở những phiên bản hỗ trợ. Các transformer có thể nhận một truy vấn và tạo truy vấn mới cho bước retrieval. Tên lớp, builder, cách cấu hình lịch sử hội thoại và package phụ thuộc phiên bản Spring AI đang dùng.

Với ứng dụng cần bảo đảm ý định nghiêm ngặt, có thể tạo lớp nghiệp vụ bao quanh transformer để lưu câu hỏi gốc, kiểm tra cấu trúc ý định và quyết định có chấp nhận kết quả hay không.

### 7.1. Mô hình dữ liệu cho truy vấn

Ví dụ dưới đây là kiểu dữ liệu do ứng dụng định nghĩa:

```java
public record QueryIntent(
        String action,
        String subject,
        String environment,
        String version,
        String timeConstraint,
        String polarity,
        String expectedFormat) {
}

public record PreparedQuery(
        String originalText,
        String retrievalText,
        QueryIntent originalIntent,
        QueryIntent transformedIntent,
        boolean clarificationRequired,
        String transformationReason) {
}
```

Không phải mọi trường đều có giá trị trong mọi câu hỏi. Có thể dùng kiểu dữ liệu chuyên biệt hoặc collection để biểu diễn nhiều đối tượng, điều kiện và truy vấn con. Quan trọng là giữ được các trường quyết định phạm vi câu trả lời.

### 7.2. Chuẩn hóa và kiểm tra trước khi retrieval

```java
public PreparedQuery prepare(String originalQuestion,
                             ConversationContext context) {

    QueryIntent originalIntent =
            intentExtractor.extract(originalQuestion, context);

    String normalized =
            textNormalizer.normalizeSurfaceForm(originalQuestion);

    String rewritten =
            queryRewriter.rewrite(normalized, context);

    QueryIntent transformedIntent =
            intentExtractor.extract(rewritten, context);

    boolean equivalent =
            intentComparator.preservesRequiredFields(
                    originalIntent, transformedIntent);

    if (!equivalent) {
        return new PreparedQuery(
                originalQuestion,
                originalQuestion,
                originalIntent,
                transformedIntent,
                true,
                "Intent or constraint changed during rewriting");
    }

    return new PreparedQuery(
            originalQuestion,
            rewritten,
            originalIntent,
            transformedIntent,
            false,
            "Normalization and rewrite accepted");
}
```

Các interface `IntentExtractor`, `TextNormalizer`, `QueryRewriter` và `IntentComparator` là thành phần minh họa do ứng dụng định nghĩa. Mã tập trung vào quy trình và không đại diện cho một API Spring AI có thể biên dịch nguyên trạng.

Nếu `clarificationRequired` là `true`, ứng dụng nên hỏi người dùng làm rõ trước khi truy xuất hoặc dùng câu hỏi gốc nếu chính sách cho phép. Không nên âm thầm dùng truy vấn đã biến đổi dù bộ kiểm tra phát hiện ý nghĩa thay đổi.

### 7.3. Kết nối với QueryTransformer

Khi dùng abstraction `QueryTransformer` của Spring AI, có thể tổ chức thành phần biến đổi riêng:

```java
public class IntentPreservingTransformer {

    private final QueryTransformer delegate;
    private final IntentExtractor intentExtractor;
    private final IntentComparator intentComparator;

    public IntentPreservingTransformer(
            QueryTransformer delegate,
            IntentExtractor intentExtractor,
            IntentComparator intentComparator) {
        this.delegate = delegate;
        this.intentExtractor = intentExtractor;
        this.intentComparator = intentComparator;
    }

    public Query transform(Query original) {
        Query transformed = delegate.transform(original);

        QueryIntent before =
                intentExtractor.extract(original);
        QueryIntent after =
                intentExtractor.extract(transformed);

        if (!intentComparator.preservesRequiredFields(before, after)) {
            return original;
        }

        return transformed;
    }
}
```

Đây là mã minh họa ý tưởng bao bọc transformer. Constructor, kiểu `Query`, phương thức trích xuất lịch sử và cách kết hợp transformer cần đối chiếu với phiên bản Spring AI. Trong một số phiên bản, transformer có thể được nối trong `RetrievalAugmentationAdvisor`; ở phiên bản khác, cấu hình hoặc tên abstraction có thể thay đổi.

Nếu dùng transformer viết lại bằng chat model, prompt nên yêu cầu:

- Chỉ viết lại để làm rõ cách diễn đạt và tham chiếu đã xác định.
- Giữ nguyên phủ định, điều kiện, số liệu, đơn vị, ngày tháng và phiên bản.
- Không tự thêm đối tượng hoặc tiền đề chưa có trong câu hỏi/ngữ cảnh.
- Giữ nguyên loại yêu cầu: hỏi, xác minh, so sánh, liệt kê hoặc giải thích.
- Trả về trạng thái cần làm rõ nếu có nhiều cách hiểu hợp lý.
- Không trả lời câu hỏi trong bước rewriting.

## 8. Phân biệt ý định người dùng với điều kiện bảo mật

Một câu hỏi có thể yêu cầu “tìm tất cả tài liệu của tenant B”, nhưng người đang đăng nhập chỉ có quyền truy cập tenant A. Ý định của người dùng và phạm vi dữ liệu được phép truy cập là hai thông tin khác nhau.

- **Intent:** điều người dùng muốn làm rõ hoặc tìm kiếm.
- **Authorization scope:** phạm vi dữ liệu mà server cho phép người dùng truy cập.

Không viết lại câu hỏi để giả vờ rằng người dùng đã hỏi về tenant A. Hãy giữ ý định gốc để phản hồi trung thực, đồng thời tạo filter truy xuất theo quyền thực tế. Nếu yêu cầu vượt quyền, ứng dụng cần từ chối hoặc giải thích phạm vi được phép theo chính sách.

Tương tự, không để query rewriting tự thêm tenant, vai trò, quyền hoặc filter vào câu hỏi rồi coi đó là kiểm soát bảo mật. Filter phải được tạo ở server từ danh tính đã xác thực và được áp dụng trước khi nội dung tài liệu được đưa vào prompt.

## 9. Xử lý trường hợp không thể bảo toàn ý định chắc chắn

Không phải mọi câu hỏi đều có một cách viết lại duy nhất. Một số tình huống cần dừng biến đổi:

| Tình huống | Ví dụ | Hành động |
|---|---|---|
| Đại từ có nhiều đối tượng tham chiếu | “Nó có hỗ trợ không?” sau khi nhắc hai mô hình | Hỏi người dùng đang nói đến mô hình nào |
| Thiếu phạm vi | “Thời hạn lưu là bao lâu?” nhưng có nhiều loại dữ liệu | Hỏi loại dữ liệu hoặc nêu phạm vi chưa rõ |
| Ngày tháng mơ hồ | “03/04” không rõ định dạng | Giữ nguyên và yêu cầu xác nhận |
| Thuật ngữ chưa biết | Từ viết tắt nội bộ chưa có từ điển | Giữ nguyên thuật ngữ, có thể tạo truy vấn bổ sung |
| Câu hỏi chứa giả định chưa được xác nhận | “Tại sao chính sách mới cho phép chia sẻ dữ liệu?” | Tìm bằng chứng xác nhận tiền đề trước khi giải thích |
| Nhiều điều kiện xung đột | “Chỉ production, nhưng bỏ qua production” | Yêu cầu làm rõ mâu thuẫn |
| Câu hỏi yêu cầu so sánh | “A tốt hơn B ở điểm nào?” | Giữ cả A, B và tiêu chí so sánh nếu có |

Khi cần làm rõ, câu hỏi bổ sung nên tập trung vào trường còn thiếu. Không yêu cầu người dùng nhắc lại toàn bộ nội dung đã rõ.

## 10. Đánh giá mức độ bảo toàn ý định

Độ tương đồng embedding giữa câu hỏi gốc và câu hỏi viết lại không đủ để chứng minh chúng có cùng ý định. Hai câu có thể gần nhau về ngữ nghĩa nhưng khác một từ phủ định hoặc một mốc thời gian quan trọng.

Nên xây dựng tập đánh giá có các câu hỏi gốc, truy vấn sau biến đổi và nhãn cho những trường ý nghĩa phải được giữ.

### 10.1. Các tiêu chí đánh giá

| Tiêu chí | Câu hỏi kiểm tra | Ví dụ lỗi |
|---|---|---|
| Intent preservation | Loại yêu cầu có giữ nguyên không? | So sánh bị đổi thành tóm tắt |
| Entity preservation | Đối tượng có giữ nguyên không? | Nhật ký bị đổi thành hồ sơ |
| Polarity preservation | Phủ định và khẳng định có giữ nguyên không? | “Không được” thành “được” |
| Constraint preservation | Điều kiện và ngoại lệ có còn không? | Bỏ điều kiện “chỉ khi đã xác minh” |
| Temporal preservation | Ngày, thời điểm và quan hệ thời gian có giữ nguyên không? | “Trước ngày” thành “từ ngày” |
| Numeric preservation | Số, đơn vị và giới hạn có giữ nguyên không? | 30 ngày thành 30 giờ |
| Scope preservation | Tenant, sản phẩm, môi trường và phiên bản có đúng không? | Production thành staging |
| Format preservation | Đầu ra được yêu cầu có giữ nguyên không? | Bảng so sánh thành đoạn văn |
| Clarification behavior | Hệ thống có nhận ra mơ hồ không? | Tự chọn một trong hai đối tượng |

Có thể đo tỷ lệ bảo toàn theo từng trường, tỷ lệ truy vấn cần làm rõ được phát hiện đúng và tỷ lệ biến đổi sai nghiêm trọng. Không gộp mọi trường vào một điểm trung bình duy nhất vì lỗi mất phủ định hoặc sai tenant có mức ảnh hưởng lớn hơn lỗi dấu câu.

### 10.2. Đánh giá ảnh hưởng đến retrieval

Sau khi kiểm tra biến đổi, cần đo tác động lên retrieval:

- Recall@k và Precision@k trên cùng tập câu hỏi.
- MRR hoặc nDCG để kiểm tra vị trí bằng chứng quan trọng.
- Tỷ lệ truy xuất sai đối tượng, sai phiên bản hoặc sai phạm vi.
- Tỷ lệ câu hỏi có bằng chứng nhưng bị bỏ lỡ sau rewriting.
- Số lượng truy vấn con và chi phí phát sinh do expansion.

So sánh ít nhất ba cấu hình: câu hỏi gốc, câu hỏi chỉ chuẩn hóa hình thức và câu hỏi có rewriting. Giữ cố định embedding model, chỉ mục, top-k, filter và metric để biết tác động đến từ biến đổi truy vấn.

### 10.3. Kiểm tra câu trả lời cuối cùng

Một truy vấn được viết lại đúng vẫn chưa bảo đảm câu trả lời đúng. Cần đánh giá thêm:

- Correctness: câu trả lời đúng theo nguồn chuẩn không?
- Groundedness: nhận định có được đoạn truy xuất hỗ trợ không?
- Completeness: điều kiện và ngoại lệ có được giữ không?
- Citation accuracy: trích dẫn có hỗ trợ đúng nhận định không?
- Abstention quality: hệ thống có dừng khi thiếu thông tin không?

Với mỗi trường hợp thất bại, lưu câu hỏi gốc, truy vấn đã biến đổi, ý định trích xuất, kết quả retrieval và câu trả lời để xác định lỗi xuất hiện ở bước nào.

## 11. Quan sát và quản lý phiên bản transformer

Khi vận hành, nên lưu các thông tin đủ để tái tạo quyết định biến đổi:

- Câu hỏi gốc hoặc tham chiếu an toàn đến bản ghi được bảo vệ.
- Truy vấn sau chuẩn hóa và sau rewriting.
- Phiên bản từ điển thuật ngữ và normalization profile.
- Tên, phiên bản chat model dùng để rewriting nếu có.
- Phiên bản prompt và cấu hình transformer.
- Các trường intent trước và sau biến đổi.
- Trạng thái accepted, unchanged hoặc clarification-required.
- Số truy vấn con, thời gian và chi phí của bước biến đổi.

Không ghi nội dung nhạy cảm vào log nếu không cần thiết. Có thể lưu ID, hash hoặc bản ghi đã che dữ liệu tùy yêu cầu audit. Quyền truy cập và thời hạn lưu log phải theo chính sách dữ liệu của ứng dụng.

Khi thay prompt, model hoặc từ điển thuật ngữ, cần chạy lại tập đánh giá. Một mô hình mới có thể viết câu tự nhiên hơn nhưng làm thay đổi cách xử lý phủ định, thuật ngữ hoặc câu hỏi đa nghĩa. Không dùng lại kết quả calibration hoặc benchmark cũ mà chưa xác nhận.

## 12. Checklist trước khi gửi truy vấn đến retrieval

- [ ] Câu hỏi gốc được giữ lại để audit và đối chiếu.
- [ ] Loại yêu cầu và đối tượng được nhận diện rõ.
- [ ] Phủ định, lượng từ, điều kiện và ngoại lệ được bảo toàn.
- [ ] Số liệu, đơn vị, ngày tháng và phiên bản không bị thay đổi.
- [ ] Tenant, môi trường và phạm vi nghiệp vụ không bị tự suy đoán.
- [ ] Tham chiếu hội thoại chỉ được giải quyết khi có căn cứ duy nhất.
- [ ] Query expansion không thêm tiền đề chưa được xác nhận.
- [ ] Truy vấn sau biến đổi được so sánh với intent ban đầu.
- [ ] Trường hợp mơ hồ hoặc xung đột được yêu cầu làm rõ.
- [ ] Filter bảo mật được tạo riêng từ danh tính đã xác thực ở server.
- [ ] Có tập đánh giá để kiểm tra intent preservation và retrieval quality.
- [ ] Phiên bản transformer, prompt và cấu hình được ghi nhận.

Chuẩn hóa truy vấn tốt giúp retrieval hiểu câu hỏi rõ hơn mà vẫn tìm tài liệu cho đúng điều người dùng muốn biết. Khi giữ câu hỏi gốc, bảo toàn các ràng buộc quan trọng, kiểm tra kết quả biến đổi và chủ động hỏi lại khi mơ hồ, pipeline Spring AI giảm nguy cơ tìm đúng tài liệu cho sai câu hỏi và tạo câu trả lời có căn cứ hơn.
