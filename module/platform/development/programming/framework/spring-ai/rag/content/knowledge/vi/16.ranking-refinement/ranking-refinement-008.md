# Thứ tự tài liệu và hiện tượng bỏ sót thông tin ở giữa ngữ cảnh

Trong ứng dụng **SPRING_AI_RAG**, retrieval có thể tìm đúng các đoạn tài liệu nhưng câu trả lời vẫn bỏ sót một chi tiết quan trọng. Một nguyên nhân là cách sắp xếp các đoạn trong context gửi cho chat model. Khi ngữ cảnh dài, một số mô hình có xu hướng sử dụng thông tin ở đầu hoặc cuối tốt hơn thông tin nằm sâu ở giữa. Hiện tượng này thường được gọi là **lost in the middle** (bỏ sót thông tin ở giữa ngữ cảnh).

Vì vậy, chất lượng RAG không chỉ phụ thuộc vào việc tìm được bằng chứng nào mà còn phụ thuộc vào việc đặt bằng chứng ở đâu, theo thứ tự nào và trong tổng lượng ngữ cảnh bao nhiêu. Một tập kết quả có relevance cao vẫn có thể tạo câu trả lời thiếu nếu bằng chứng quyết định bị chôn giữa nhiều đoạn khác.

Bài học này phân biệt xếp hạng với sắp thứ tự context, giải thích position bias, trình bày các chiến lược tổ chức bằng chứng và cách đánh giá chúng trong pipeline Spring AI. Mục tiêu là giúp mô hình sử dụng đúng thông tin quan trọng, đồng thời giữ được quan hệ giữa các đoạn và khả năng dẫn nguồn.

## 1. Xếp hạng và thứ tự context là hai quyết định khác nhau

Sau retrieval, hệ thống thường có danh sách chunk được xếp hạng theo similarity, keyword score hoặc reranker score. Thứ hạng cho biết chunk nào được đánh giá phù hợp hơn với câu hỏi. Khi đưa các chunk vào prompt, ứng dụng còn phải quyết định thứ tự xuất hiện của chúng.

Hai quyết định có liên quan nhưng không đồng nhất:

- **Xếp hạng (ranking):** chọn và ưu tiên ứng viên dựa trên mức phù hợp, chất lượng nguồn, phạm vi và bằng chứng.
- **Sắp thứ tự (ordering):** bố trí các chunk đã chọn trong context theo vị trí token mà mô hình sẽ đọc.

Ví dụ, retrieval trả về 5 chunk theo mức relevance giảm dần: A, B, C, D, E. Nếu đưa thẳng vào prompt theo thứ tự này, A nằm đầu và E nằm cuối; C nằm giữa. Nếu bằng chứng quyết định nằm trong C, mô hình có thể không sử dụng nó tốt bằng các đoạn ở đầu hoặc cuối, tùy model và độ dài context.

Không nên mặc định rằng thứ hạng cao nhất luôn phải nằm ở đầu prompt hoặc mọi chunk phải được giữ đúng thứ tự score. Cần chọn chiến lược ordering theo loại câu hỏi, độ dài context, cấu trúc tài liệu và kết quả đánh giá trên mô hình thực tế.

## 2. Hiện tượng lost in the middle

Lost in the middle mô tả xu hướng một số mô hình xử lý ngữ cảnh dài tốt hơn với thông tin được đặt gần đầu hoặc cuối context so với thông tin nằm ở vùng giữa. Hiện tượng này đã được quan sát trong các tác vụ cần tìm và sử dụng thông tin từ nhiều vị trí trong đầu vào.

Có thể hình dung một context gồm nhiều đoạn:

```text
Đầu context       : Bằng chứng A
                   Bằng chứng B
Giữa context      : Bằng chứng C  <-- chi tiết quyết định có thể bị bỏ sót
                   Bằng chứng D
Cuối context      : Bằng chứng E
Câu hỏi/yêu cầu   : ...
```

Nếu câu trả lời phụ thuộc vào Bằng chứng C, mô hình có thể tập trung nhiều hơn vào A hoặc E và bỏ qua C. Kết quả có thể thiếu điều kiện, nhầm phiên bản hoặc chỉ sử dụng một phần bằng chứng.

### 2.1. Vì sao xảy ra?

Có nhiều yếu tố có thể góp phần:

- **Position bias:** vị trí của thông tin trong chuỗi token ảnh hưởng đến khả năng mô hình chú ý và sử dụng thông tin.
- **Context quá dài:** càng nhiều nội dung, mô hình càng phải phân bổ khả năng xử lý giữa nhiều đoạn.
- **Nhiễu và lặp:** các đoạn gần giống nhau có thể cạnh tranh sự chú ý với chi tiết cần thiết.
- **Cấu trúc yếu:** thiếu tiêu đề, nhãn nguồn hoặc ranh giới đoạn khiến mô hình khó xác định đoạn nào trả lời khía cạnh nào.
- **Thông tin phụ thuộc lẫn nhau:** một đoạn chứa quy tắc chung, đoạn khác chứa ngoại lệ; nếu một trong hai bị bỏ qua, kết luận sẽ sai.
- **Câu hỏi và bằng chứng cách xa nhau:** mô hình phải liên kết yêu cầu ở một vị trí với thông tin nằm sâu trong context.

Không phải mọi mô hình hoặc mọi tác vụ đều biểu hiện hiện tượng này giống nhau. Độ dài context, kiến trúc, cách huấn luyện, prompt, định dạng dữ liệu và câu hỏi đều có thể làm thay đổi mức độ position bias. Vì vậy, cần xem đây là rủi ro phải đo trên cấu hình thực tế, không phải quy luật cố định rằng mọi mô hình luôn bỏ qua đoạn giữa.

### 2.2. Khả năng chứa context không đồng nghĩa khả năng sử dụng context

Một chat model có thể hỗ trợ context window rất lớn, nhưng điều đó không bảo đảm nó khai thác mọi vị trí với chất lượng như nhau. Context window là giới hạn đầu vào kỹ thuật; effective context là lượng thông tin mô hình có thể sử dụng hiệu quả cho tác vụ cụ thể.

Gửi càng nhiều chunk không tự động làm câu trả lời tốt hơn. Một context dài có thể:

- Tăng token đầu vào và chi phí.
- Tăng độ trễ.
- Đưa thêm tài liệu trùng lặp hoặc mâu thuẫn.
- Làm bằng chứng quyết định bị đẩy vào vùng giữa.
- Khiến mô hình khó giữ quan hệ giữa các điều kiện.

Cần chọn context đủ để hỗ trợ câu trả lời, thay vì lấp đầy toàn bộ giới hạn token chỉ vì model cho phép.

## 3. Ví dụ: bằng chứng ở giữa bị bỏ sót

Giả sử người dùng hỏi:

“Chính sách lưu nhật ký production quy định thời hạn bao lâu và có ngoại lệ nào với dữ liệu chứa mã giao dịch không?”

Retrieval tìm được các đoạn:

| Chunk | Nội dung | Vai trò |
|---|---|---|
| A | Tổng quan chính sách lưu trữ dữ liệu | Ngữ cảnh chung |
| B | Nhật ký ứng dụng production lưu 45 ngày | Bằng chứng về thời hạn |
| C | Nhật ký chứa mã giao dịch phải loại bỏ trường định danh trước khi lưu | Điều kiện quan trọng |
| D | Quy trình sao lưu và khôi phục | Nội dung liên quan gián tiếp |
| E | Định nghĩa nhật ký ứng dụng | Bối cảnh bổ sung |

Nếu context được sắp theo relevance nhưng C nằm giữa nhiều đoạn dài, mô hình có thể trả lời đúng “45 ngày” nhưng bỏ sót điều kiện xử lý mã giao dịch. Câu trả lời thiếu này vẫn có thể nghe hợp lý.

Đây không nhất thiết là lỗi retrieval: chunk C đã được tìm thấy. Vấn đề có thể nằm ở bước context packing hoặc generation. Cần lưu danh sách retrieval thô, thứ tự context thực tế và câu trả lời để xác định thông tin đã bị bỏ ở đâu.

Một cách tổ chức khác là nhóm B và C thành một cụm bằng chứng cho câu hỏi về thời hạn và ngoại lệ, đặt cụm này ở vị trí dễ được sử dụng, đồng thời giữ nhãn nguồn và vị trí. Tuy nhiên, phải đo xem cách sắp xếp đó có cải thiện kết quả trên model đang dùng hay không.

## 4. Những chiến lược sắp thứ tự context

Không có một thứ tự duy nhất tốt cho mọi câu hỏi. Các chiến lược phổ biến có thể được thử nghiệm như sau.

### 4.1. Theo relevance giảm dần

Đưa chunk có thứ hạng cao nhất lên đầu, sau đó giảm dần.

```text
C1 (relevance cao nhất)
C2
C3
C4
C5 (relevance thấp hơn)
```

Ưu điểm:

- Bằng chứng được đánh giá phù hợp nhất xuất hiện sớm.
- Dễ triển khai và dễ giải thích.
- Phù hợp khi context ngắn và kết quả đầu thường hỗ trợ trực tiếp câu hỏi.

Hạn chế:

- Các chunk quan trọng nhưng có thứ hạng thấp hơn có thể nằm giữa.
- Nếu context dài, vị trí cuối có thể chứa kết quả yếu hơn.
- Không giải quyết được việc nhiều chunk cùng nguồn chiếm đầu danh sách.

Đây là baseline tốt để so sánh, không phải chiến lược mặc định luôn tối ưu.

### 4.2. Theo relevance tăng dần

Đưa chunk ít phù hợp hơn lên trước và chunk có thứ hạng cao nhất về cuối.

```text
C5 (relevance thấp hơn)
C4
C3
C2
C1 (relevance cao nhất)
```

Cách này có thể tận dụng lợi thế vị trí cuối ở một số model, nhưng có thể làm bằng chứng yếu xuất hiện trước và gây nhiễu. Nếu prompt đặt câu hỏi ngay sau context, chunk cuối có thể có lợi thế gần câu hỏi; điều này cần được kiểm tra thay vì giả định.

Không nên đảo thứ tự chỉ vì cho rằng “đoạn cuối luôn được chú ý nhất”. Kết quả phụ thuộc model, template và cách hệ thống bố trí chỉ dẫn.

### 4.3. Đặt bằng chứng trọng yếu ở đầu và cuối

Có thể bố trí một số bằng chứng quan trọng ở các vị trí dễ được sử dụng hơn, trong khi nhóm bằng chứng bổ sung ở giữa. Ví dụ:

```text
Đầu:  Bằng chứng trực tiếp quan trọng nhất
Giữa: Điều kiện, giải thích và nguồn bổ sung
Cuối: Bằng chứng xác nhận hoặc ngoại lệ quyết định
```

Cách này có thể hữu ích khi câu trả lời cần tổng hợp nhiều khía cạnh. Tuy nhiên, không nên sao chép cùng một đoạn vào cả đầu và cuối chỉ để tạo cảm giác nhấn mạnh. Việc lặp có thể tăng token, gây nhầm citation và khiến mô hình coi một bằng chứng là nhiều nguồn độc lập.

Nếu cần đưa bằng chứng trọng yếu ở cuối, hãy dùng một chunk khác thực sự bổ sung hoặc một bản tóm tắt trung thực có trỏ về các nguồn gốc.

### 4.4. Nhóm theo khía cạnh câu hỏi

Với câu hỏi nhiều phần, chia bằng chứng thành các nhóm theo khía cạnh:

- Quy tắc chung.
- Điều kiện áp dụng.
- Ngoại lệ.
- Thời hạn hoặc số liệu.
- Phiên bản và phạm vi.
- Bằng chứng xác nhận.

Trong mỗi nhóm, giữ thứ tự có ý nghĩa và đặt nhãn rõ ràng. Cách này giúp mô hình nhận biết mối quan hệ giữa các đoạn và giảm nguy cơ bỏ sót một khía cạnh.

Không chia nhóm chỉ theo tên nguồn nếu câu hỏi yêu cầu tổng hợp theo chủ đề. Một tài liệu có thể chứa nhiều khía cạnh khác nhau, và một khía cạnh có thể được hỗ trợ bởi nhiều nguồn.

### 4.5. Giữ thứ tự gốc của tài liệu khi ngữ cảnh phụ thuộc cấu trúc

Một số nội dung cần giữ trình tự:

- Các bước trong quy trình.
- Điều khoản và ngoại lệ đi kèm.
- Định nghĩa trước khi dùng thuật ngữ.
- Bảng có chú thích và đơn vị.
- Sự kiện theo trình tự thời gian.
- Các chunk liên tiếp của cùng một đoạn văn.

Trong các trường hợp này, sắp theo score độc lập có thể phá vỡ quan hệ. Nên nhóm các chunk liên quan và giữ thứ tự tài liệu bên trong nhóm, đồng thời đặt nhóm ở vị trí phù hợp trong context.

### 4.6. Xen kẽ các nguồn có liên quan

Nếu nhiều nguồn độc lập cùng hỗ trợ câu trả lời, có thể xen kẽ kết quả thay vì đặt toàn bộ chunk từ một nguồn liền nhau. Điều này giúp tránh một nguồn chiếm một vùng dài trong context.

Tuy nhiên, đa dạng nguồn không phải mục tiêu tự thân. Nếu câu hỏi yêu cầu phân tích sâu một tài liệu chuẩn, việc xen kẽ nguồn tham khảo ít thẩm quyền có thể làm giảm độ chính xác. Cần giữ ưu tiên nguồn có thẩm quyền và chỉ xen kẽ khi các nguồn thực sự bổ sung bằng chứng.

## 5. Xếp hạng bằng chứng trước, sau đó mới sắp thứ tự context

Một pipeline nên tách các bước:

1. **Retrieval:** tìm tập ứng viên đủ rộng.
2. **Reranking:** đánh giá lại mức phù hợp của từng chunk.
3. **Evidence validation:** kiểm tra quyền, nguồn, phiên bản và khả năng hỗ trợ.
4. **Deduplication/diversification:** loại lặp và giới hạn sự lấn át của một nguồn khi cần.
5. **Context packing:** chọn và sắp thứ tự chunk theo chiến lược phù hợp.
6. **Generation:** gửi context đã tổ chức cho chat model.

Điểm reranker có thể giúp quyết định chunk nào được chọn, nhưng không nên được xem như một chỉ số về vị trí tối ưu trong context. Một chunk có relevance cao có thể cần nằm cạnh đoạn chứa ngoại lệ hoặc định nghĩa để giữ đúng ý nghĩa.

### 5.1. Không xếp hạng chỉ dựa vào similarity

Similarity score phản ánh độ gần của embedding theo metric, không phải độ đúng, độ đầy đủ hay độ thẩm quyền. Khi chọn bằng chứng, cần xét thêm:

- Đúng đối tượng, sản phẩm và môi trường.
- Phiên bản còn hiệu lực.
- Nguồn có thẩm quyền.
- Đoạn có hỗ trợ trực tiếp nhận định không.
- Có điều kiện hoặc ngoại lệ liên quan không.
- Có chunk lân cận cần thiết để hiểu đầy đủ không.

Nếu nhiều retriever có score khác thang đo, hãy hợp nhất thứ hạng bằng phương pháp phù hợp như rank fusion trước khi quyết định vị trí. Không so sánh trực tiếp score cosine với BM25 hoặc reranker score nếu chưa có phép chuẩn hóa được kiểm chứng.

### 5.2. Giữ cụm bằng chứng (evidence bundle)

Một câu trả lời thường cần nhiều chunk liên quan với nhau. Thay vì xem mỗi chunk là một đơn vị độc lập, có thể tạo nhóm bằng chứng:

- Chunk chứa quy tắc.
- Chunk chứa ngoại lệ.
- Chunk chứa định nghĩa hoặc điều kiện.
- Chunk chứa nguồn xác nhận.

Giữ các chunk trong cùng nhóm gần nhau trong context để mô hình dễ liên kết. Nhóm cũng nên mang danh sách citation ID riêng để mỗi nhận định có thể trỏ về đúng nguồn.

Nếu hai chunk mâu thuẫn, không đặt cạnh nhau rồi để mô hình tự chọn mà không có quy tắc. Cần kiểm tra thời hạn, thẩm quyền và phạm vi; nếu không phân giải được, biểu đạt rõ mâu thuẫn.

## 6. Context packing theo ngân sách token

Sau khi chọn bằng chứng, ứng dụng phải quyết định có thể đưa bao nhiêu nội dung vào prompt. Ngân sách context cần dành chỗ cho system instruction, câu hỏi, lịch sử hội thoại, metadata nguồn và phần trả lời.

Một cách tính khái quát:

```text
context_budget =
    model_context_limit
    - system_and_developer_tokens
    - conversation_tokens
    - question_tokens
    - reserved_output_tokens
    - safety_margin
```

Các thành phần này cần được ước lượng bằng tokenizer hoặc cơ chế phù hợp với model. Không dùng số ký tự làm đại diện chính xác cho số token.

### 6.1. Chọn theo giá trị trên mỗi token

Nếu một chunk dài nhưng chỉ hỗ trợ một chi tiết nhỏ, có thể ưu tiên đoạn ngắn hơn có cùng bằng chứng. Tuy nhiên, nén hoặc cắt đoạn phải giữ nguyên điều kiện và ngoại lệ.

Có thể đánh giá một chunk theo các yếu tố:

- Relevance với câu hỏi.
- Mức độ hỗ trợ trực tiếp.
- Tính độc lập hoặc bổ sung so với chunk đã chọn.
- Thẩm quyền và hiệu lực nguồn.
- Số token cần dùng.
- Vai trò trong một evidence bundle.

Không nên dùng một công thức điểm tùy ý làm quyết định cuối cùng khi chưa có đánh giá. Mục tiêu là tối đa hóa độ phủ bằng chứng trong ngân sách, không chỉ tối đa hóa số chunk hoặc score.

### 6.2. Tránh cắt chunk ở vị trí làm mất nghĩa

Nếu một chunk vượt ngân sách, không cắt tùy ý giữa câu, bảng hoặc điều kiện. Có thể:

- Chọn đoạn con theo ranh giới câu hoặc mục.
- Giữ tiêu đề và nhãn bảng.
- Giữ câu có điều kiện cùng với mệnh đề mà nó giới hạn.
- Lưu nguồn và vị trí gốc cho đoạn đã rút gọn.
- Bỏ phần không liên quan nhưng ghi nhận nội dung bị lược nếu cần audit.

Một bản tóm tắt do mô hình tạo cũng phải được kiểm tra vì có thể bỏ mất phủ định hoặc ngoại lệ. Với bằng chứng quyết định, giữ trích đoạn gốc thường dễ kiểm chứng hơn.

## 7. Bảo toàn quan hệ và citation khi đổi thứ tự

Sắp xếp lại context không được làm mất nguồn gốc hoặc thay đổi quan hệ ngữ nghĩa.

Mỗi đoạn nên mang một citation ID ổn định, ví dụ `[E1]`, cùng metadata:

- `document_id` và `chunk_id`.
- Tên nguồn, phiên bản và trạng thái hiệu lực.
- Trang, mục hoặc vị trí gốc.
- ID nhóm bằng chứng nếu nhiều đoạn liên quan.
- Thứ hạng retrieval và vị trí context sau khi pack.

Ví dụ context:

```text
[E1] Nhóm: Thời hạn
Nguồn: Chính sách lưu trữ, phiên bản 4, mục 3.2
Nội dung: Nhật ký ứng dụng production được lưu 45 ngày.

[E2] Nhóm: Ngoại lệ
Nguồn: Chính sách lưu trữ, phiên bản 4, mục 3.3
Nội dung: Nhật ký có mã giao dịch phải loại bỏ trường định danh trước khi lưu.

[E3] Nhóm: Phạm vi
Nguồn: Hướng dẫn triển khai, phiên bản 2, mục 5
Nội dung: Quy định áp dụng cho cụm production được quản lý tập trung.
```

Mô hình có thể dẫn `[E1]` cho thời hạn, `[E2]` cho ngoại lệ và `[E3]` cho phạm vi. Ứng dụng cần ánh xạ các ID này về tài liệu gốc sau generation.

Không để model tự tạo số trang, URL hoặc tên nguồn. Citation ID chỉ hợp lệ nếu nó thuộc tập bằng chứng thực sự được đưa vào prompt. Nếu context compression tạo đoạn mới, cần lưu ánh xạ từ đoạn nén về các chunk gốc.

## 8. Áp dụng ordering trong pipeline Spring AI

Spring AI cung cấp `Document` để biểu diễn nội dung và metadata, `VectorStore` để truy xuất, cùng `ChatClient` để gọi chat model. Ứng dụng có thể tổ chức bước context packing riêng sau retrieval hoặc dùng các thành phần retrieval augmentation phù hợp với phiên bản.

Ví dụ dưới đây minh họa một kiểu dữ liệu kết quả đã xếp hạng và một hàm sắp thứ tự trước khi tạo prompt. Các record và thuật toán packing là logic do ứng dụng định nghĩa:

```java
public record RankedEvidence(
        Document document,
        double relevance,
        String evidenceGroup,
        int originalRank,
        int tokenEstimate) {
}

public List<RankedEvidence> orderEvidence(
        List<RankedEvidence> ranked,
        int maxTokens) {

    List<RankedEvidence> ordered = new ArrayList<>(ranked);

    // Ví dụ baseline: nhóm bằng chứng theo khía cạnh,
    // sau đó giữ thứ hạng ban đầu trong mỗi nhóm.
    ordered.sort(
            Comparator.comparing(RankedEvidence::evidenceGroup)
                    .thenComparingInt(RankedEvidence::originalRank));

    List<RankedEvidence> selected = new ArrayList<>();
    int usedTokens = 0;

    for (RankedEvidence evidence : ordered) {
        if (usedTokens + evidence.tokenEstimate() > maxTokens) {
            continue;
        }

        selected.add(evidence);
        usedTokens += evidence.tokenEstimate();
    }

    return List.copyOf(selected);
}
```

Ví dụ chỉ minh họa việc nhóm và giới hạn ngân sách. Trong ứng dụng thực tế, không nên sắp theo tên nhóm theo thứ tự chữ cái như một chính sách chất lượng cuối cùng. Cần xác định thứ tự nhóm theo câu hỏi, giữ các đoạn phụ thuộc gần nhau và tránh bỏ chunk điều kiện chỉ vì vượt ngân sách. Có thể dùng chiến lược greedy có nhận biết evidence bundle hoặc chọn theo độ phủ khía cạnh.

Sau khi tạo danh sách cuối, dựng prompt với nhãn nguồn:

```java
String evidenceContext = selected.stream()
        .map(item -> formatWithCitation(item.document()))
        .collect(Collectors.joining("\n\n"));

String answer = chatClient.prompt()
        .system("""
            Trả lời dựa trên bằng chứng được cung cấp.
            Dẫn citation ID cho từng nhận định quan trọng.
            Nêu rõ khi thiếu bằng chứng hoặc có mâu thuẫn.
            """)
        .user("""
            Câu hỏi:
            %s

            Tài liệu tham khảo:
            %s
            """.formatted(question, evidenceContext))
        .call()
        .content();
```

Hàm `formatWithCitation` là thành phần của ứng dụng. Cần bảo đảm metadata citation được giữ nguyên khi tạo context. Cách gọi `ChatClient` và các API retrieval cụ thể cần đối chiếu với phiên bản Spring AI đang sử dụng.

Với `QuestionAnswerAdvisor` mặc định, advisor có thể tự truy xuất và ghép tài liệu vào prompt. Nếu cần kiểm soát chính xác ordering, cap theo nguồn, evidence grouping hoặc token packing, hãy đặt logic tại retriever tùy chỉnh hoặc pipeline post-retrieval trước khi context được gửi đến model. Không áp dụng ordering sau khi advisor đã tạo prompt vì khi đó thứ tự đầu vào đã được quyết định.

## 9. Đánh giá position bias bằng thí nghiệm

Không nên chọn ordering chỉ theo trực giác. Hãy tạo benchmark để kiểm tra cùng một tập bằng chứng ở nhiều vị trí khác nhau.

### 9.1. Thí nghiệm hoán đổi vị trí

Với mỗi câu hỏi, cố định tập chunk được chọn và chỉ thay đổi thứ tự. Có thể so sánh:

- A: relevance giảm dần.
- B: relevance tăng dần.
- C: bằng chứng trọng yếu ở đầu và phần xác nhận ở cuối.
- D: nhóm theo khía cạnh câu hỏi.
- E: giữ thứ tự tài liệu hoặc thứ tự thời gian.
- F: ordering được chọn bởi bộ context packer.

Không thay đổi chat model, prompt, token budget, nội dung chunk hoặc tham số generation giữa các nhánh. Nếu dùng model có tính ngẫu nhiên, chạy lặp đủ số lần và ghi nhận cấu hình.

### 9.2. Đo hiệu quả theo vị trí

Có thể tạo các bản thử nghiệm trong đó cùng một bằng chứng được đặt ở đầu, giữa và cuối context, sau đó đo:

- **Evidence utilization:** mô hình có sử dụng bằng chứng để trả lời không?
- **Answer correctness:** câu trả lời có đúng theo đáp án chuẩn không?
- **Citation coverage:** nhận định cần thiết có trích dẫn không?
- **Citation accuracy:** trích dẫn có thực sự hỗ trợ nhận định không?
- **Facet coverage:** các khía cạnh của câu hỏi có được trả lời đầy đủ không?
- **Position sensitivity:** kết quả thay đổi bao nhiêu khi chỉ đổi vị trí bằng chứng?
- **Latency/cost:** ordering có làm thay đổi số token hoặc chi phí không?

Một cách đo position sensitivity là lấy chênh lệch giữa điểm tốt nhất và kém nhất khi cùng một bằng chứng được đặt ở các vị trí thử nghiệm. Có thể đo riêng theo model, độ dài context và loại câu hỏi. Không gộp kết quả của các model khác nhau thành một kết luận chung nếu phân bố vị trí và context khác nhau.

### 9.3. Chia context thành các vùng

Để phân tích, có thể chia vị trí chunk thành ba vùng tương đối:

| Vùng | Cách xác định | Điều cần kiểm tra |
|---|---|---|
| Đầu | Phần đầu của chuỗi bằng chứng | Model có ưu tiên thông tin xuất hiện sớm không? |
| Giữa | Vùng trung tâm theo số token | Bằng chứng có bị sử dụng ít hơn không? |
| Cuối | Phần cuối trước câu hỏi hoặc chỉ dẫn tiếp theo | Model có tận dụng thông tin gần cuối không? |

Dùng số token thực tế để xác định vị trí, không chỉ đếm số chunk. Một chunk dài 1.000 token và một chunk dài 100 token có ảnh hưởng rất khác đến vị trí của bằng chứng kế tiếp.

### 9.4. Đánh giá theo loại câu hỏi

Cần có các nhóm:

- Câu hỏi tìm một sự kiện.
- Câu hỏi cần tổng hợp nhiều đoạn.
- Câu hỏi có điều kiện và ngoại lệ.
- Câu hỏi so sánh nhiều nguồn.
- Câu hỏi theo trình tự thời gian.
- Câu hỏi có bằng chứng mâu thuẫn.
- Câu hỏi không có đủ bằng chứng.

Ordering theo relevance có thể tốt với câu hỏi đơn giản nhưng không tốt với câu hỏi cần giữ thứ tự quy trình. Kết quả benchmark cần được phân tích theo nhóm thay vì chỉ dùng điểm trung bình.

## 10. Những lỗi cần tránh

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Cho rằng chunk điểm cao nhất luôn phải đứng đầu | Có thể đẩy bằng chứng điều kiện vào giữa hoặc cuối | Đánh giá ordering theo tác vụ và model |
| Đảo thứ tự mọi kết quả mà không đo | Có thể đưa nội dung yếu lên trước | So sánh nhiều chiến lược trên cùng benchmark |
| Lặp nguyên văn bằng chứng ở đầu và cuối | Tăng token, gây nhầm lẫn về nguồn độc lập | Dùng nhóm bằng chứng và citation rõ ràng, không nhân bản tùy tiện |
| Xếp chunk độc lập làm mất quan hệ | Điều kiện hoặc ngoại lệ bị tách khỏi quy tắc | Giữ evidence bundle và thứ tự cấu trúc |
| Dùng toàn bộ context window | Nhiễu, chi phí và position bias tăng | Chọn context theo bằng chứng và token budget |
| Nén quá mạnh | Mất phủ định, con số hoặc ngoại lệ | Kiểm tra bản nén và giữ nguồn gốc |
| Đếm nhiều chunk cùng tài liệu là nhiều xác nhận độc lập | Đánh giá quá cao mức độ đồng thuận | Đếm nguồn nội dung độc lập |
| Sắp xếp lại nhưng bỏ citation mapping | Không thể kiểm chứng câu trả lời | Giữ citation ID và metadata xuyên suốt |
| Chỉ đo retrieval score | Không phát hiện mô hình bỏ sót bằng chứng giữa context | Đánh giá answer và citation end-to-end |

## 11. Quan sát context trong vận hành

Để điều tra câu trả lời bỏ sót chi tiết, cần ghi lại cấu trúc context đã thực sự gửi cho model. Chỉ lưu top-k retrieval là chưa đủ vì bước packing có thể thay đổi thứ tự hoặc loại chunk.

Các trường nên quan sát:

- ID câu hỏi và correlation ID.
- ID chunk, nguồn và thứ hạng retrieval ban đầu.
- Điểm retrieval/reranker cùng tên metric.
- Vị trí bắt đầu/kết thúc theo token sau context packing.
- Nhóm bằng chứng và lý do sắp xếp.
- Chunk bị loại do token budget hoặc cap.
- Tổng token context và độ dài lịch sử hội thoại.
- Phiên bản model, prompt và ordering strategy.
- Citation được tạo và kết quả validation.

Có thể theo dõi các chỉ số:

- Tỷ lệ câu trả lời bỏ sót một facet dù chunk đã có trong context.
- Citation coverage theo vị trí chunk.
- Tỷ lệ bằng chứng quan trọng nằm ở vùng giữa.
- Context utilization theo số chunk được trích dẫn hoặc được xác nhận là đã sử dụng.
- Answer correctness theo context length và ordering strategy.
- Độ trễ và chi phí token theo từng chiến lược.

Không ghi toàn bộ nội dung nhạy cảm vào log nếu không cần thiết. Dùng ID chunk, vị trí token, metadata tối thiểu hoặc bản ghi đã che dữ liệu; giới hạn quyền truy cập và thời gian lưu log theo chính sách của ứng dụng.

## 12. Quy trình triển khai ordering có kiểm soát

Có thể tổ chức việc tinh chỉnh thứ tự theo các bước:

1. Giữ danh sách retrieval thô và thứ hạng gốc.
2. Rerank và kiểm tra nguồn, phạm vi, phiên bản, quyền truy cập.
3. Xác định các khía cạnh câu hỏi và bằng chứng cần cho từng khía cạnh.
4. Nhóm chunk phụ thuộc thành evidence bundle.
5. Loại trùng lặp nhưng giữ điều kiện và ngoại lệ.
6. Chọn tập bằng chứng theo token budget.
7. Sắp thứ tự theo chiến lược đã được benchmark.
8. Tạo context có tiêu đề, citation ID và ranh giới rõ.
9. Gọi chat model và xác thực citation/answer.
10. Ghi lại vị trí token và kết quả để cải thiện chiến lược.

Với câu hỏi đơn giản, có thể dùng ordering relevance giảm dần làm baseline. Với câu hỏi tổng hợp, nên nhóm bằng chứng theo khía cạnh và giữ các đoạn bổ trợ gần nhau. Với tài liệu quy trình hoặc sự kiện, giữ thứ tự cấu trúc hoặc thời gian. Với context dài, kiểm tra position sensitivity và tránh đưa vào các đoạn không đóng góp cho câu trả lời.

## 13. Checklist trước khi gửi context cho chat model

- [ ] Đã phân biệt ranking với ordering.
- [ ] Các chunk được kiểm tra nguồn, phiên bản, phạm vi và quyền truy cập.
- [ ] Bằng chứng trực tiếp, điều kiện và ngoại lệ được nhận diện.
- [ ] Các chunk phụ thuộc được giữ gần nhau hoặc theo đúng thứ tự cấu trúc.
- [ ] Không có nguồn lặp hoặc chunk trùng chiếm ngân sách không cần thiết.
- [ ] Context nằm trong ngân sách token có tính đến prompt và output.
- [ ] Ordering strategy đã được đánh giá trên model và tác vụ thực tế.
- [ ] Citation ID và metadata nguồn được giữ sau khi sắp xếp.
- [ ] Có thể tái hiện thứ tự và vị trí token đã gửi cho model.
- [ ] Câu trả lời được đánh giá về correctness, completeness và citation accuracy.

Thứ tự tài liệu là một phần của chất lượng RAG. Retrieval có thể tìm đúng bằng chứng nhưng context packing vẫn khiến mô hình bỏ sót thông tin ở giữa, đặc biệt khi ngữ cảnh dài và có nhiều đoạn lặp. Khi tách riêng ranking, evidence grouping và ordering, giữ quan hệ giữa các chunk, kiểm soát token budget và đo position sensitivity, ứng dụng Spring AI có thể cung cấp context dễ sử dụng hơn và giảm nguy cơ câu trả lời thiếu điều kiện hoặc ngoại lệ quan trọng.
