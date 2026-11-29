# Phân nhóm kết quả theo ngôn ngữ, loại câu hỏi và độ mới tài liệu

Một điểm Recall@K hoặc nDCG trung bình không cho biết hệ thống Retrieval-Augmented Generation (RAG) hoạt động tốt với mọi người dùng và mọi loại câu hỏi. Retriever có thể tìm tốt câu hỏi tiếng Việt phổ thông nhưng kém với câu hỏi pha tiếng Anh và tiếng Việt; xử lý tốt tra cứu một dữ kiện nhưng bỏ sót bằng chứng trong câu hỏi nhiều bước; hoặc ưu tiên tài liệu mới dù người dùng đang hỏi về chính sách của năm trước.

Vì vậy, đánh giá retrieval cần phân nhóm kết quả theo những thuộc tính làm thay đổi cách tìm kiếm và tiêu chí liên quan. Bài này tập trung ba chiều: **ngôn ngữ**, **loại câu hỏi** và **độ mới tài liệu**. Phân nhóm giúp tìm ra nơi hệ thống suy giảm, xác định nguyên nhân và chọn thay đổi phù hợp cho embedding, query transformation, filter, ranking hoặc chính sách cập nhật index.

Trong module `SPRING_AI_RAG`, retrieval là bước lấy bằng chứng từ vector store hoặc các nguồn kết hợp trước khi bổ sung context cho mô hình ngôn ngữ. Đánh giá theo nhóm cần xem cả chất lượng tài liệu được tìm thấy, mức độ bao phủ bằng chứng, tính hiệu lực theo thời điểm và chi phí vận hành. Chỉ số tổng thể vẫn cần thiết, nhưng không thể thay thế phân tích theo từng nhóm.

## Vì sao cần phân nhóm kết quả?

Một hệ thống có thể đạt Recall@10 cao trên toàn bộ tập kiểm thử nhưng vẫn thất bại với một nhóm câu hỏi quan trọng. Ví dụ, phần lớn dữ liệu kiểm thử là câu hỏi tiếng Việt ngắn, trong khi chỉ có ít câu hỏi đa ngôn ngữ. Điểm trung bình sẽ bị nhóm đông lấn át và không phản ánh trải nghiệm của nhóm ít mẫu.

Phân nhóm giúp trả lời các câu hỏi cụ thể:

- Retriever có xử lý tốt tiếng Việt có dấu, không dấu và câu hỏi trộn thuật ngữ tiếng Anh không?
- Loại câu hỏi nào thường thiếu bằng chứng: tra cứu trực tiếp, so sánh, nhiều bước, quy trình hay câu hỏi theo thời gian?
- Khi câu hỏi yêu cầu trạng thái hiện hành, hệ thống có trả về tài liệu đã hết hiệu lực không?
- Khi người dùng hỏi về một mốc lịch sử, hệ thống có giữ lại đúng phiên bản cũ thay vì chỉ lấy tài liệu mới nhất không?
- Một thay đổi làm điểm tổng thể tăng có khiến một nhóm quan trọng giảm mạnh không?

Phân nhóm cũng giúp phân biệt lỗi dữ liệu với lỗi thuật toán. Nếu câu hỏi tiếng Việt không có tài liệu tiếng Việt trong corpus, thay embedding model có thể không giải quyết được vấn đề coverage. Nếu tài liệu hiện hành chưa được ingest, tăng `topK` có thể chỉ đưa thêm tài liệu cũ vào context.

## Thiết kế bộ dữ liệu đánh giá có nhãn

Muốn so sánh các nhóm có ý nghĩa, mỗi câu hỏi kiểm thử cần có metadata và nhãn liên quan nhất quán. Nên lưu một bản ghi cho mỗi truy vấn, cùng tập tài liệu hoặc chunk được đánh giá là có thể hỗ trợ truy vấn.

Một bản ghi đánh giá có thể gồm:

| Trường | Mô tả |
|---|---|
| `queryId` | ID ổn định của câu hỏi |
| `queryText` | Nội dung truy vấn gốc |
| `queryLanguage` | Ngôn ngữ chính của truy vấn |
| `languageMix` | Ngôn ngữ phụ hoặc thuật ngữ trộn trong truy vấn |
| `questionTypes` | Một hoặc nhiều loại câu hỏi |
| `asOfTime` | Thời điểm mà câu trả lời cần phản ánh |
| `freshnessRequirement` | Yêu cầu tài liệu hiện hành, lịch sử hoặc không giới hạn thời gian |
| `answerable` | Corpus có đủ bằng chứng để trả lời hay không |
| `relevantDocuments` | ID tài liệu/chunk liên quan và mức độ liên quan |
| `requiredEvidence` | Các ý hoặc nguồn bắt buộc cần tìm thấy |
| `corpusSnapshot` | Phiên bản corpus/index dùng trong lần đánh giá |

Không nên suy ra toàn bộ nhãn từ kết quả của chính retriever đang được đánh giá. Nếu chỉ gán nhãn các tài liệu mà hệ thống hiện tại tìm thấy, bộ đánh giá sẽ bỏ sót những tài liệu đúng mà hệ thống chưa tìm được. Có thể kết hợp chuyên gia gán nhãn, tìm kiếm thủ công trên corpus, nguồn có thẩm quyền và pooling kết quả từ nhiều hệ thống độc lập.

### Xây dựng nhãn liên quan

Không phải tài liệu nào cũng chỉ có hai trạng thái liên quan/không liên quan. Với câu hỏi cần nhiều mức bằng chứng, có thể dùng thang điểm:

| Nhãn | Ý nghĩa | Ví dụ |
|---:|---|---|
| 3 | Hỗ trợ trực tiếp, đầy đủ và đúng phạm vi | Chính sách hiện hành nêu đúng điều kiện được hỏi |
| 2 | Hỗ trợ phần lớn nhưng cần thêm nguồn hoặc ngữ cảnh | Tài liệu giải thích quy trình nhưng thiếu một ngoại lệ |
| 1 | Có liên quan nền, chỉ cung cấp ngữ cảnh | Tài liệu định nghĩa thuật ngữ liên quan |
| 0 | Không liên quan hoặc sai phạm vi | Tài liệu cùng chủ đề nhưng áp dụng cho hệ thống khác |

Với truy vấn theo thời gian, cùng một tài liệu có thể nhận nhãn khác nhau tùy `asOfTime`. Tài liệu chính sách đã hết hiệu lực có thể không liên quan cho câu hỏi “hiện nay áp dụng quy định nào?”, nhưng lại là bằng chứng có mức liên quan cao cho câu hỏi “quy định năm 2022 là gì?”. Vì vậy, nhãn phải gắn với câu hỏi và mốc thời gian, không chỉ với cặp query-document.

### Chia tập và tránh rò rỉ dữ liệu

Tách tập phát triển và tập kiểm thử theo truy vấn, nhóm người dùng hoặc nguồn dữ liệu phù hợp. Nếu nhiều câu hỏi được tạo từ cùng một tài liệu hoặc cùng một mẫu, cần tránh để các bản gần trùng xuất hiện ở cả hai tập và làm kết quả lạc quan giả.

Khi so sánh cấu hình retrieval:

- Dùng cùng corpus snapshot, nhãn liên quan và thời điểm đánh giá.
- Giữ cố định chunking, filter, `topK` và candidate pool nếu đang đánh giá riêng một thành phần.
- Ghi lại phiên bản embedding model, query transformation, reranker và index.
- Không thay nhãn sau khi xem kết quả của một cấu hình mà không có quy trình adjudication.
- Giữ tập kiểm thử cuối cùng riêng để không liên tục điều chỉnh theo kết quả của nó.

## Phân nhóm theo ngôn ngữ

Ngôn ngữ ảnh hưởng đến tokenizer, embedding, cách viết, thuật ngữ và cấu trúc câu. Với kho tri thức đa ngôn ngữ, cần phân biệt ngôn ngữ của truy vấn với ngôn ngữ của tài liệu được kỳ vọng hoặc thực tế được truy xuất.

### Các thuộc tính ngôn ngữ nên ghi nhận

| Thuộc tính | Ví dụ | Vì sao cần tách |
|---|---|---|
| Ngôn ngữ truy vấn | `vi`, `en`, `ja` | Phản ánh ngôn ngữ người dùng đặt câu hỏi |
| Ngôn ngữ tài liệu liên quan | `vi`, `en`, `vi+en` | Cho biết bằng chứng tốt nhất nằm trong kho ngôn ngữ nào |
| Ngôn ngữ tài liệu được truy xuất | Phân bố `vi`, `en` trong top K | Phát hiện retriever thiên lệch về một ngôn ngữ |
| Ngôn ngữ đầu ra mong muốn | `vi` hoặc `en` | Tách chất lượng retrieval khỏi chất lượng diễn đạt câu trả lời |
| Kiểu trộn ngôn ngữ | Tiếng Việt kèm API/class name tiếng Anh | Kiểm tra khả năng xử lý thuật ngữ kỹ thuật |

Không nên chỉ gán một nhãn ngôn ngữ cho câu hỏi khi nội dung có nhiều ngôn ngữ. Ví dụ “Làm sao xử lý `Connection refused` trong Spring Boot?” chủ yếu là tiếng Việt nhưng có cụm lỗi và tên công nghệ tiếng Anh. Có thể lưu `queryLanguage=vi` và `languageMix=[en-technical]`.

### Các nhóm kiểm thử hữu ích

- Tiếng Việt có dấu.
- Tiếng Việt không dấu hoặc lỗi gõ phổ biến.
- Tiếng Việt trộn thuật ngữ tiếng Anh.
- Truy vấn hoàn toàn bằng tiếng Anh.
- Truy vấn đa ngôn ngữ hoặc có đoạn dịch.
- Truy vấn chứa tên API, class, mã lỗi hoặc identifier không nên dịch.

Với tiếng Việt, nên có ví dụ khác nhau về dấu thanh, từ viết tắt, cách gọi đồng nghĩa và thuật ngữ Anh-Việt. Không được xem việc bỏ dấu là một phép chuẩn hóa luôn an toàn; mã định danh, tên riêng hoặc từ có thể đổi nghĩa khi bỏ dấu.

### Chỉ số theo ngôn ngữ

Đo Recall@K, Precision@K, MRR và nDCG riêng cho từng ngôn ngữ truy vấn. Đồng thời kiểm tra tỷ lệ tài liệu được truy xuất có ngôn ngữ phù hợp với chính sách. Nếu người dùng hỏi tiếng Việt, hệ thống có thể trả tài liệu tiếng Anh khi đó là nguồn chính thức duy nhất; không nên coi đây là lỗi nếu sản phẩm cho phép truy xuất đa ngôn ngữ và câu trả lời vẫn được diễn đạt bằng tiếng Việt.

Các câu hỏi cần kiểm tra:

- Recall của truy vấn tiếng Việt có thấp hơn tiếng Anh không?
- Truy vấn có dấu và không dấu có tìm được cùng tập bằng chứng không?
- Identifier tiếng Anh có bị rewrite hoặc dịch sai không?
- Truy vấn tiếng Việt có chỉ tìm tài liệu tiếng Việt dù nguồn tiếng Anh mới là tài liệu chính thức không?
- Model có tìm được tài liệu liên quan xuyên ngôn ngữ khi chính sách cho phép không?

Nếu Recall tiếng Việt thấp nhưng corpus không có tài liệu liên quan tiếng Việt, cần xem xét bổ sung nội dung, bản dịch hoặc chiến lược cross-lingual retrieval. Thay embedding model chỉ là một giả thuyết cần thử nghiệm, không phải kết luận mặc định.

## Phân nhóm theo loại câu hỏi

Loại câu hỏi quyết định cấu trúc bằng chứng cần tìm. Một truy vấn factual lookup có thể được hỗ trợ bởi một đoạn; câu hỏi so sánh hoặc nhiều bước thường cần nhiều tài liệu, nhiều điều kiện hoặc nhiều nguồn.

### Bộ nhãn loại câu hỏi

Có thể dùng các nhóm sau; một câu hỏi có thể mang nhiều nhãn:

| Loại | Đặc điểm | Yêu cầu retrieval |
|---|---|---|
| Tra cứu dữ kiện (lookup) | Hỏi một giá trị, định nghĩa hoặc quy tắc cụ thể | Tìm đúng nguồn và đoạn có câu trả lời trực tiếp |
| Giải thích khái niệm | Hỏi “là gì”, “vì sao” hoặc cơ chế hoạt động | Tìm định nghĩa cùng giải thích hoặc ví dụ cần thiết |
| Quy trình (procedural) | Hỏi cách thực hiện theo bước | Bao phủ đủ thứ tự, điều kiện và ngoại lệ |
| So sánh (comparative) | So sánh hai hay nhiều lựa chọn | Có bằng chứng cho từng đối tượng trên tiêu chí tương ứng |
| Nhiều bước (multi-hop) | Cần kết hợp dữ kiện từ nhiều đoạn hoặc nguồn | Tìm đủ các thành phần bằng chứng, không chỉ một đoạn gần truy vấn |
| Chẩn đoán (diagnostic) | Hỏi nguyên nhân hoặc cách xử lý sự cố | Tìm triệu chứng, điều kiện, nguyên nhân đã xác nhận và cách khắc phục |
| Theo thời gian (temporal) | Hỏi hiện trạng, lịch sử hoặc thay đổi giữa các mốc | Chọn đúng phiên bản và thời điểm hiệu lực |
| Không đủ dữ liệu (unanswerable) | Corpus không có bằng chứng đủ để trả lời | Tránh trả về tập tài liệu gây tự tin sai; hỗ trợ abstention |

Nhãn nên mô tả yêu cầu bằng chứng, không chỉ dựa vào từ mở đầu câu hỏi. Một câu bắt đầu bằng “vì sao” có thể là giải thích khái niệm hoặc chẩn đoán sự cố; một câu có chữ “so sánh” có thể đồng thời là temporal nếu hỏi hai phiên bản ở hai mốc thời gian.

### Đánh giá riêng từng loại

Với lookup, Recall@K và MRR cho biết nguồn trực tiếp có xuất hiện sớm không. Với procedural, cần kiểm tra đủ các bước và điều kiện; chỉ tìm được một bước không có nghĩa là thành công. Với comparative, cần đo coverage theo từng đối tượng. Với multi-hop, dùng `requiredEvidence` để kiểm tra tất cả thành phần cần thiết đã được truy xuất chưa.

Có thể định nghĩa Evidence Coverage@K:

\[
\operatorname{EvidenceCoverage@K}(q)=
\frac{\text{số bằng chứng bắt buộc được tìm thấy trong top K}}
{\text{tổng số bằng chứng bắt buộc của }q}
\]

Chỉ số này bổ sung cho Recall@K khi một câu hỏi cần nhiều mảnh bằng chứng. Ví dụ câu hỏi so sánh PostgreSQL và MongoDB có ba tiêu chí, bộ nhãn có sáu nhóm bằng chứng (mỗi hệ quản trị cần bằng chứng cho ba tiêu chí). Nếu retrieval chỉ tìm được ba trong sáu nhóm, Evidence Coverage@K là 0,5 dù top K có thể chứa nhiều đoạn liên quan chung.

Với câu hỏi không thể trả lời từ corpus, không nên tính Recall như một truy vấn có tập gold rỗng theo cách gây chia cho 0. Hãy đánh giá riêng khả năng nhận diện không đủ bằng chứng: tỷ lệ hệ thống vẫn trả về tài liệu không liên quan, tỷ lệ abstention phù hợp và tỷ lệ từ chối nhầm câu hỏi có thể trả lời.

## Phân nhóm theo độ mới và hiệu lực tài liệu

“Tài liệu mới” và “tài liệu còn hiệu lực” không phải cùng một khái niệm. Một tài liệu mới được crawl có thể là bản sao của nội dung cũ; một chính sách được ban hành từ năm trước có thể vẫn còn hiệu lực. Ngược lại, một trang vừa cập nhật có thể chứa thông tin chưa được phê duyệt.

### Tách các mốc thời gian

Nên lưu các trường thời gian riêng biệt:

| Trường | Ý nghĩa |
|---|---|
| `publishedAt` | Ngày nguồn công bố |
| `updatedAt` | Ngày nguồn cập nhật nội dung |
| `fetchedAt` | Ngày ứng dụng lấy dữ liệu |
| `effectiveFrom` | Ngày nội dung bắt đầu có hiệu lực |
| `effectiveTo` / `expiresAt` | Ngày nội dung hết hiệu lực |
| `asOfTime` | Thời điểm mà câu hỏi yêu cầu câu trả lời phản ánh |

Không dùng `fetchedAt` thay cho `publishedAt` hoặc `updatedAt`. Một crawler chạy hôm nay không làm tài liệu cũ trở thành tài liệu mới. Nếu nguồn không cung cấp ngày cập nhật, ghi nhận là unknown và tránh tự suy diễn từ thời điểm nạp.

### Nhóm theo yêu cầu thời gian của câu hỏi

| Nhóm | Ví dụ câu hỏi | Quy tắc đánh giá |
|---|---|---|
| Hiện hành (current) | “Quy định hiện nay là gì?” | Ưu tiên tài liệu có hiệu lực tại `asOfTime`; phạt tài liệu hết hiệu lực nếu được trình bày như hiện hành |
| Lịch sử (historical) | “Quy trình áp dụng năm 2022 là gì?” | Tài liệu có hiệu lực trong giai đoạn được hỏi là bằng chứng phù hợp |
| So sánh phiên bản | “Điểm nào thay đổi giữa v2 và v3?” | Cần tìm đúng cả hai phiên bản và các phần khác biệt |
| Không ràng buộc thời gian | “Khái niệm vector index là gì?” | Độ mới có thể ít quan trọng hơn tính chính xác và thẩm quyền |
| Tin tức/sự kiện gần đây | “Có thay đổi gì trong tuần này?” | Cần corpus snapshot và thời điểm cập nhật rõ ràng |

### Nhóm theo tuổi tài liệu

Trong các bài toán mà độ tuổi là tín hiệu hữu ích, có thể tạo bucket như:

- 0–30 ngày.
- 31–180 ngày.
- Trên 180 ngày.
- Không xác định thời điểm.

Các ngưỡng trên chỉ là ví dụ. Tài liệu vận hành có thể cần độ mới tính theo giờ hoặc ngày; tài liệu tiêu chuẩn có thể ổn định trong nhiều năm. Cần chọn bucket theo tốc độ thay đổi của miền dữ liệu và không dùng tuổi thay thế trạng thái hiệu lực.

### Chỉ số temporal retrieval

Ngoài Recall@K và nDCG, có thể đo:

- **Current Evidence Recall@K:** tỷ lệ tài liệu có hiệu lực tại `asOfTime` và được gán là bằng chứng liên quan xuất hiện trong top K.
- **Valid Document Rate@K:** tỷ lệ kết quả có trạng thái hiệu lực hợp lệ tại thời điểm truy vấn.
- **Stale Exposure@K:** tỷ lệ kết quả đã hết hiệu lực nhưng vẫn xuất hiện trong top K.
- **Historical Version Accuracy:** tỷ lệ truy vấn lịch sử tìm đúng phiên bản hoặc giai đoạn được hỏi.
- **Temporal Evidence Coverage@K:** mức bao phủ các bằng chứng bắt buộc theo mốc thời gian.

Các chỉ số này cần định nghĩa rõ mẫu số. Ví dụ `Stale Exposure@K` chỉ tính trên các tài liệu có metadata hiệu lực xác định; tài liệu thiếu ngày nên được báo cáo riêng là unknown, không âm thầm coi là mới hoặc cũ.

## Phân tích giao nhau giữa các nhóm

Ba chiều ngôn ngữ, loại câu hỏi và độ mới có thể tương tác. Ví dụ, câu hỏi tiếng Việt dạng procedural về chính sách hiện hành có thể gặp vấn đề khác với câu hỏi tiếng Anh dạng lookup về một phiên bản API cũ.

Nên bắt đầu với các lát cắt biên:

- Theo ngôn ngữ truy vấn.
- Theo loại câu hỏi.
- Theo yêu cầu thời gian và tuổi tài liệu.

Sau đó chọn một số giao điểm có ý nghĩa nghiệp vụ, chẳng hạn:

- `vi` + `multi-hop`.
- `vi` + `current`.
- `en` + `historical`.
- `vi+en-technical` + `diagnostic`.
- `procedural` + `current`.

Không nên tạo mọi tổ hợp nếu số mẫu mỗi ô quá nhỏ. Nhóm có 3–5 truy vấn có thể dao động rất mạnh và không đủ để kết luận. Có thể gộp nhóm gần nhau, thu thập thêm mẫu hoặc báo rõ khoảng tin cậy và số lượng mẫu.

### Macro và micro average

Micro average gộp tất cả truy vấn rồi tính chỉ số; nhóm có nhiều mẫu sẽ đóng góp nhiều hơn. Macro average tính chỉ số từng nhóm rồi lấy trung bình, giúp mỗi nhóm có trọng số ngang nhau.

| Cách tổng hợp | Ưu điểm | Giới hạn |
|---|---|---|
| Micro average | Phản ánh hiệu quả theo phân bố lưu lượng thực tế | Nhóm lớn có thể che khuất nhóm nhỏ |
| Macro average | Thể hiện mức cân bằng giữa các nhóm | Nhóm ít mẫu có thể làm kết quả biến động mạnh |
| Weighted macro | Gán trọng số theo mức quan trọng nghiệp vụ hoặc tỷ trọng lưu lượng | Trọng số cần được giải thích và thống nhất trước |

Nên báo cáo cả micro và macro cùng bảng số mẫu. Nếu một nhóm có rủi ro cao như câu hỏi về chính sách hiện hành, có thể đặt ngưỡng tối thiểu riêng thay vì để điểm trung bình toàn bộ quyết định.

## Ví dụ phân nhóm và tính chỉ số

Một cấu trúc dữ liệu kiểm thử do ứng dụng định nghĩa:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Set;

public record RetrievalEvalCase(
        String queryId,
        String queryLanguage,
        Set<String> languageMix,
        Set<String> questionTypes,
        String freshnessRequirement,
        Instant asOfTime,
        Set<String> relevantDocumentIds,
        boolean answerable
) {}

public record RetrievedItem(
        String documentId,
        String documentLanguage,
        Instant effectiveFrom,
        Instant effectiveTo,
        Instant updatedAt,
        double score
) {}

public record RetrievalEvalResult(
        RetrievalEvalCase testCase,
        List<RetrievedItem> rankedItems
) {}
~~~

Các kiểu trên là mô hình dữ liệu đánh giá của ứng dụng, không phải API bắt buộc của Spring AI. Kết quả retriever cần được chuyển sang cấu trúc này, giữ thứ tự xếp hạng và metadata của tài liệu.

Ví dụ tính Recall@K cho một truy vấn:

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class RetrievalMetrics {

    private RetrievalMetrics() {}

    public static double recallAtK(
            Set<String> relevantIds,
            List<RetrievedItem> rankedItems,
            int k) {

        if (relevantIds.isEmpty()) {
            throw new IllegalArgumentException(
                    "Recall is undefined when there are no relevant documents");
        }

        Set<String> retrievedIds = new HashSet<>();
        rankedItems.stream()
                .limit(k)
                .map(RetrievedItem::documentId)
                .forEach(retrievedIds::add);

        long found = relevantIds.stream()
                .filter(retrievedIds::contains)
                .count();

        return (double) found / relevantIds.size();
    }
}
~~~

Đối với `answerable=false`, đánh giá nhánh không đủ bằng chứng riêng, không gọi `recallAtK` với tập liên quan rỗng.

### Tạo lát cắt theo từng chiều

Ví dụ nhóm kết quả theo ngôn ngữ truy vấn và loại câu hỏi:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

Map<String, List<RetrievalEvalResult>> slices = new HashMap<>();

for (RetrievalEvalResult result : results) {
    RetrievalEvalCase testCase = result.testCase();

    String languageKey = "language=" + testCase.queryLanguage();
    slices.computeIfAbsent(languageKey, key -> new ArrayList<>())
            .add(result);

    for (String questionType : testCase.questionTypes()) {
        String typeKey = "questionType=" + questionType;
        slices.computeIfAbsent(typeKey, key -> new ArrayList<>())
                .add(result);
    }

    String freshnessKey =
            "freshness=" + testCase.freshnessRequirement();
    slices.computeIfAbsent(freshnessKey, key -> new ArrayList<>())
            .add(result);
}
~~~

Một truy vấn có nhiều `questionTypes` sẽ xuất hiện trong nhiều lát cắt. Khi tổng hợp macro theo loại câu hỏi, cần ghi rõ đây là multi-label slicing; không cộng số truy vấn của các nhóm như thể chúng loại trừ lẫn nhau. Với báo cáo giao điểm, dùng key kết hợp và chỉ tạo các nhóm đã xác định trước.

### Đánh giá tài liệu còn hiệu lực tại thời điểm truy vấn

Có thể kiểm tra khoảng hiệu lực theo thời điểm `asOfTime`:

~~~java
import java.time.Instant;

public final class FreshnessRules {

    private FreshnessRules() {}

    public static boolean isEffectiveAt(
            RetrievedItem item,
            Instant asOfTime) {

        boolean started = item.effectiveFrom() == null
                || !item.effectiveFrom().isAfter(asOfTime);
        boolean notExpired = item.effectiveTo() == null
                || item.effectiveTo().isAfter(asOfTime);

        return started && notExpired;
    }
}
~~~

Ví dụ dùng khoảng nửa mở [effectiveFrom, effectiveTo): tài liệu bắt đầu có hiệu lực tại `effectiveFrom` và hết hiệu lực ngay tại `effectiveTo`. Quy tắc biên cần thống nhất với hệ thống nguồn. Nếu thiếu cả hai mốc, hàm trên coi tài liệu không bị giới hạn thời gian; trong báo cáo thực tế vẫn nên tách nhóm `unknown` để không nhầm thiếu metadata với hiệu lực đã được xác nhận.

## Quy trình đánh giá theo nhóm

Một vòng đánh giá có thể thực hiện theo thứ tự:

1. **Chốt mục tiêu:** xác định nhóm người dùng, ngôn ngữ, loại câu hỏi và yêu cầu thời gian cần bảo đảm.
2. **Chuẩn hóa nhãn:** thống nhất taxonomy ngôn ngữ, loại câu hỏi, freshness requirement và thang relevance.
3. **Đóng băng corpus:** ghi snapshot tài liệu, index, parser, chunking và metadata thời gian.
4. **Tạo tập truy vấn đại diện:** lấy mẫu theo từng nhóm và bổ sung các trường hợp hiếm nhưng quan trọng.
5. **Chạy retrieval:** lưu top K, score, filter, model revision và trace cho từng truy vấn.
6. **Tính chỉ số:** Recall@K, Precision@K, MRR, nDCG, evidence coverage và chỉ số freshness theo từng nhóm.
7. **Phân tích sai lệch:** xem query, tài liệu gold, tài liệu truy xuất, ngôn ngữ, phiên bản và lý do không tìm thấy.
8. **So sánh cấu hình:** dùng paired comparison trên cùng query IDs; thay một thành phần mỗi lần khi cần cô lập nguyên nhân.
9. **Ước lượng độ bất định:** báo số mẫu, khoảng tin cậy và mức biến động theo truy vấn.
10. **Quyết định:** cải thiện dữ liệu, embedding, rewrite, filter, ranking hoặc freshness policy dựa trên nhóm bị lỗi.

### Dùng khoảng tin cậy và paired comparison

Điểm trung bình trên một tập nhỏ có thể thay đổi đáng kể khi thêm hoặc bỏ vài truy vấn. Có thể dùng bootstrap theo đơn vị truy vấn để ước lượng khoảng tin cậy cho Recall@K, MRR hoặc nDCG. Khi so sánh hai cấu hình, nên bootstrap chênh lệch trên cùng query IDs thay vì coi hai tập kết quả độc lập.

Không chỉ báo “Recall tăng 2%”. Hãy ghi số truy vấn, giá trị baseline, giá trị mới, chênh lệch, khoảng tin cậy và các nhóm có suy giảm. Với các nhóm nhỏ, nên xem kết quả là tín hiệu cần thêm dữ liệu thay vì kết luận chắc chắn.

## Đọc kết quả và tìm nguyên nhân

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Recall thấp riêng ở tiếng Việt | Embedding kém phù hợp, thiếu tài liệu Việt, query rewrite làm sai thuật ngữ | Kiểm tra corpus coverage, truy vấn có dấu/không dấu và biến thể rewrite |
| Truy vấn Việt trả chủ yếu tài liệu Anh | Cross-lingual retrieval hoặc metadata language filter chưa đúng | Kiểm tra chính sách ngôn ngữ và chất lượng bằng chứng Anh-Việt |
| Lookup tốt nhưng multi-hop thấp | Candidate pool hẹp, thiếu query decomposition hoặc thiếu một nguồn | Kiểm tra `requiredEvidence` và recall của từng bước |
| Procedural thiếu bước cuối | Chunking cắt quy trình, ranking chỉ ưu tiên đoạn đầu | Kiểm tra cấu trúc parent-child và evidence coverage |
| Temporal query trả tài liệu hết hạn | Metadata hiệu lực thiếu hoặc filter thời gian sai | Kiểm tra `effectiveFrom`, `effectiveTo`, `asOfTime` và index snapshot |
| Câu hỏi lịch sử chỉ trả bản mới nhất | Ranking ưu tiên cập nhật gần đây mà không xét thời điểm được hỏi | Đánh giá version retrieval và lọc theo khoảng hiệu lực |
| Điểm micro tốt nhưng macro thấp | Nhóm ít mẫu hoặc nhóm đặc thù có chất lượng kém | Xem từng slice, tăng mẫu và đặt ngưỡng cho nhóm quan trọng |
| Recall cao nhưng Precision thấp | Candidate pool rộng hoặc filter chưa đủ | Kiểm tra metadata filter, reranker và top K |

Một bảng điểm chỉ ra nơi suy giảm, còn trace và ví dụ lỗi giúp giải thích vì sao. Nên lưu một số truy vấn đại diện cho mỗi nhóm: truy vấn thành công, truy vấn thất bại, truy vấn sát ranh giới và truy vấn không có đáp án.

## Báo cáo kết quả

Một báo cáo tối thiểu nên có:

- Corpus/index snapshot và ngày đánh giá.
- Phiên bản embedding, retriever, rewrite model, reranker và cấu hình filter.
- Số lượng truy vấn theo ngôn ngữ, loại câu hỏi và freshness requirement.
- Recall@K, Precision@K, MRR, nDCG và evidence coverage theo từng nhóm.
- Valid Document Rate@K, Stale Exposure@K và Historical Version Accuracy cho nhóm temporal.
- Micro, macro và weighted macro cùng cách đặt trọng số.
- Khoảng tin cậy hoặc mức bất định, đặc biệt với nhóm ít mẫu.
- Ví dụ lỗi và nguyên nhân được xác nhận.
- Độ trễ p50/p95, số lần gọi model, token và chi phí theo nhóm.
- Hành động tiếp theo, người phụ trách và tiêu chí kiểm tra lại.

Ví dụ bảng tổng hợp:

| Slice | Số truy vấn | Recall@5 | MRR | nDCG@5 | Ghi chú |
|---|---:|---:|---:|---:|---|
| `vi` | 120 | 0,82 | 0,71 | 0,78 | Có cả truy vấn kỹ thuật |
| `en` | 90 | 0,88 | 0,79 | 0,84 | Baseline tốt hơn |
| `vi+en-technical` | 45 | 0,74 | 0,63 | 0,69 | Cần xem identifier và rewrite |
| `multi-hop` | 60 | 0,61 | 0,52 | 0,58 | Thiếu một số bằng chứng bắt buộc |
| `current` | 80 | 0,86 | 0,77 | 0,82 | Cần xem thêm stale exposure |
| `historical` | 35 | 0,68 | 0,59 | 0,64 | Khó tìm đúng phiên bản cũ |

Các con số trên chỉ minh họa cách trình bày, không phải kết quả đo của một hệ thống thực tế. Khi báo cáo thật, cần điền số liệu từ tập đánh giá và ghi rõ `K`, cách tính metric, số mẫu hợp lệ và khoảng tin cậy.

## Các lỗi phân nhóm thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ báo một điểm trung bình | Che khuất nhóm suy giảm | Báo metric theo từng slice và macro |
| Gán ngôn ngữ từ một trường duy nhất | Bỏ qua truy vấn trộn ngôn ngữ và tài liệu khác ngôn ngữ | Lưu riêng query language, document language và language mix |
| Chỉ dùng một loại câu hỏi cho mỗi truy vấn | Mất thông tin về câu hỏi đa mục tiêu | Cho phép multi-label và ghi rõ cách tổng hợp |
| Coi tài liệu mới crawl là tài liệu mới | Đánh giá sai freshness | Phân biệt published, updated, fetched và effective time |
| Coi tài liệu cũ là không liên quan | Làm hỏng truy vấn lịch sử | Gắn `asOfTime` và nhãn temporal cho từng truy vấn |
| Dùng gold set chỉ từ kết quả retriever hiện tại | Bỏ sót tài liệu đúng chưa được tìm thấy | Pool nhiều nguồn và review độc lập |
| So sánh hai cấu hình trên corpus khác nhau | Không biết thay đổi đến từ retriever hay dữ liệu | Cố định snapshot và nhãn |
| Kết luận từ nhóm quá ít mẫu | Dễ tối ưu theo nhiễu | Báo số mẫu, khoảng tin cậy và thu thập thêm |
| Dùng micro average làm tiêu chí duy nhất | Nhóm ít người dùng bị bỏ qua | Kết hợp macro và ngưỡng theo mức độ quan trọng |
| Không lưu trace truy xuất | Không thể tìm nguyên nhân lỗi | Lưu ranked IDs, score, filter và model revision |

## Checklist triển khai

- Gắn `queryLanguage`, `languageMix`, `questionTypes`, `freshnessRequirement` và `asOfTime` cho từng query case.
- Lưu ngôn ngữ, phiên bản, ngày cập nhật và khoảng hiệu lực của tài liệu.
- Xây dựng nhãn relevance và `requiredEvidence` độc lập với retriever đang đánh giá.
- Bao gồm truy vấn có dấu/không dấu, đa ngôn ngữ, identifier và câu hỏi kỹ thuật.
- Bao gồm lookup, procedural, comparative, multi-hop, diagnostic, temporal và unanswerable.
- Đánh giá truy vấn hiện hành và lịch sử theo đúng thời điểm được hỏi.
- Tính Recall@K, Precision@K, MRR, nDCG và evidence coverage theo từng nhóm.
- Theo dõi Valid Document Rate@K, Stale Exposure@K và Historical Version Accuracy.
- Báo micro, macro, weighted macro, số mẫu và khoảng tin cậy.
- Giữ corpus snapshot, index, model, filter và top K nhất quán khi so sánh.
- Lưu trace và ví dụ lỗi để tìm nguyên nhân theo từng slice.
- Theo dõi latency, token và cost theo nhóm để biết đánh đổi chất lượng-vận hành.

Phân nhóm theo ngôn ngữ, loại câu hỏi và độ mới giúp đánh giá retrieval sát với cách người dùng thực sự đặt câu hỏi và thời điểm họ cần câu trả lời. Khi nhãn được thiết kế đúng, metadata thời gian được phân biệt rõ và kết quả được báo cáo cả theo từng nhóm lẫn toàn hệ thống, nhóm phát triển có thể nhìn thấy điểm yếu bị che khuất bởi số trung bình, ưu tiên đúng nguyên nhân và cải thiện chất lượng bằng chứng cho Spring AI RAG.
