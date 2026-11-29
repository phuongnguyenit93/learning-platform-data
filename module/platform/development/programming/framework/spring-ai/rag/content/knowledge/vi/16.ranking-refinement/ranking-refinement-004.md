# Loại đoạn không liên quan và đoạn nội dung lặp

Vector search và các retriever khác thường trả về nhiều đoạn có vẻ phù hợp với câu hỏi. Tuy nhiên, danh sách kết quả ban đầu có thể chứa đoạn chỉ nhắc đến cùng chủ đề nhưng không cung cấp bằng chứng, nhiều bản sao của cùng một nội dung, hoặc các chunk chồng lấn do chiến lược chia tài liệu. Nếu đưa nguyên danh sách đó vào prompt, mô hình phải xử lý nhiều nội dung nhiễu, token bị lãng phí và những bằng chứng quan trọng có thể bị che khuất.

Ranking refinement là bước rà soát và tinh lọc kết quả sau retrieval. Ứng dụng đánh giá mức liên quan, loại bản sao, giảm các đoạn gần trùng, giữ lại những góc nhìn bổ sung và giới hạn context trước khi gửi đến Chat Model. Mục tiêu là tạo một tập bằng chứng nhỏ hơn nhưng hữu ích hơn, đồng thời bảo toàn nguồn, phiên bản và vị trí gốc để có thể kiểm chứng.

Trong Spring AI RAG, bước này có thể được tổ chức sau khi các retriever trả về Document và trước khi nội dung được đưa vào context. Với kiến trúc RAG mô-đun, ứng dụng có thể bọc retriever bằng một thành phần tinh lọc do mình xây dựng, sau đó cung cấp nó cho RetrievalAugmentationAdvisor. Cách tổ chức cụ thể phụ thuộc phiên bản Spring AI và cấu trúc pipeline.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt đoạn có liên quan chủ đề với đoạn thực sự cung cấp bằng chứng cho câu hỏi.
- Lọc kết quả theo mức liên quan và dùng reranker khi cần.
- Nhận diện bản sao chính xác, bản sao gần đúng và chunk chồng lấn.
- Loại nội dung lặp mà vẫn giữ các bằng chứng bổ sung hoặc mâu thuẫn.
- Bảo toàn metadata nguồn, phiên bản và vị trí sau khi hợp nhất kết quả.
- Tổ chức bước post-processing trong pipeline Spring AI.
- Đánh giá tác động của tinh lọc đến recall, precision, token và chất lượng câu trả lời.

## Vì sao cần tinh lọc sau retrieval?

Retriever thường tối ưu cho việc tìm ứng viên có khả năng liên quan. Nó không nhất thiết biết đoạn nào trả lời trực tiếp câu hỏi, đoạn nào chỉ nhắc đến một thuật ngữ, hoặc hai kết quả có nội dung gần như giống nhau.

Ví dụ, câu hỏi là:

~~~text
Trong trường hợp hoàn tiền trên 5 triệu đồng, ai phải phê duyệt?
~~~

Kết quả retrieval ban đầu có thể gồm:

1. Đoạn nêu rõ yêu cầu trên 5 triệu đồng cần giám đốc đơn vị phê duyệt.
2. Đoạn giới thiệu chung về quy trình hoàn tiền.
3. Một chunk khác lặp lại gần như nguyên văn đoạn thứ nhất do overlap.
4. Đoạn mô tả thời hạn xử lý yêu cầu hoàn tiền.
5. Một tài liệu cũ ghi người phê duyệt là trưởng bộ phận.

Các đoạn 1, 2 và 4 có thể bổ sung ngữ cảnh ở mức khác nhau; đoạn 3 là nội dung lặp; đoạn 5 có thể là phiên bản cũ hoặc bằng chứng mâu thuẫn cần được xem xét. Nếu chỉ lấy top-k rồi ghép tất cả vào prompt, mô hình có thể lặp câu trả lời, nhầm phiên bản hoặc chọn sai người phê duyệt.

Tinh lọc cần trả lời ba câu hỏi:

- Đoạn này có hỗ trợ trực tiếp hoặc bổ sung cần thiết cho câu hỏi không?
- Đoạn này có lặp lại thông tin đã có mà không thêm bằng chứng mới không?
- Việc bỏ đoạn này có làm mất điều kiện, ngoại lệ, phiên bản hoặc góc nhìn quan trọng không?

~~~mermaid
flowchart TD
    A["Kết quả từ một hoặc nhiều retriever"] --> B["Kiểm tra quyền và metadata"]
    B --> C["Loại bản sao chính xác"]
    C --> D["Đánh giá mức liên quan"]
    D --> E["Phát hiện đoạn gần trùng"]
    E --> F["Giữ bằng chứng bổ sung và mâu thuẫn"]
    F --> G["Xếp hạng và giới hạn context"]
    G --> H["Document context cho Chat Model"]
~~~

Thứ tự chi tiết có thể thay đổi. Ví dụ, một reranker có thể chạy trước hoặc sau khi gộp bản sao. Điều quan trọng là quyền truy cập được kiểm tra trước khi nội dung được sử dụng, còn mọi bước loại bỏ đều phải bảo toàn khả năng truy vết và không làm mất bằng chứng có ý nghĩa.

## Phân biệt mức liên quan và mức trùng lặp

Hai khái niệm này giải quyết hai vấn đề khác nhau:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Relevance | Đoạn có giúp trả lời câu hỏi không? | Đoạn nêu người phê duyệt có liên quan trực tiếp |
| Exact duplicate | Hai đoạn có cùng nội dung hoặc cùng định danh không? | Cùng chunk được trả về từ hai query |
| Near duplicate | Hai đoạn có nội dung gần như giống nhau không? | Hai bản sao chỉ khác khoảng trắng hoặc câu mở đầu |
| Complementary evidence | Hai đoạn có bổ sung thông tin khác nhau không? | Một đoạn nêu điều kiện, đoạn kia nêu ngoại lệ |
| Conflicting evidence | Hai đoạn có đưa ra kết luận khác nhau không? | Hai phiên bản chính sách quy định người phê duyệt khác nhau |

Không nên dùng một ngưỡng similarity duy nhất để giải quyết tất cả vấn đề. Một đoạn có thể rất giống đoạn khác nhưng vẫn chứa ngoại lệ quan trọng. Một đoạn có điểm tương đồng thấp hơn có thể lại là bằng chứng duy nhất trả lời đúng câu hỏi.

## Lọc đoạn không liên quan

### Điểm từ retriever không phải độ đúng của câu trả lời

Vector store có thể trả về điểm similarity hoặc distance. Điểm này phản ánh mức gần giữa vector query và vector Document theo metric của index. Nó không phải xác suất đoạn văn đúng, cũng không bảo đảm đoạn đó trả lời trực tiếp câu hỏi.

Ví dụ, câu hỏi về người phê duyệt có thể truy xuất một đoạn mô tả toàn bộ quy trình hoàn tiền. Đoạn đó gần về ngữ nghĩa nhưng chưa chắc chứa tên người phê duyệt. Ngược lại, một đoạn có thuật ngữ khác nhưng nêu đúng vai trò và điều kiện có thể là bằng chứng cần thiết.

Khi lọc theo điểm từ retriever:

- Chỉ so sánh điểm trong cùng model, metric và cách triển khai.
- Xác định điểm là similarity hay distance; chiều tốt hơn có thể khác nhau.
- Hiệu chỉnh ngưỡng trên tập truy vấn có nhãn.
- Không dùng điểm của hai nguồn khác thang đo như thể tương đương.
- Giữ lại một số kết quả dự phòng khi ngưỡng có thể làm mất recall.

### Dùng reranker để đánh giá query-document

Reranker đánh giá trực tiếp cặp câu hỏi và đoạn tài liệu, thường cho thứ hạng phù hợp hơn với ý định cụ thể. Có thể dùng cross-encoder hoặc một mô hình xếp hạng được cung cấp qua dịch vụ riêng. Reranker thường tốn thêm thời gian và chi phí, vì vậy chỉ nên chạy trên một tập ứng viên đã được giới hạn.

Một luồng phổ biến:

1. Retriever lấy top-k tương đối rộng để giữ recall.
2. Ứng dụng loại bản sao chính xác.
3. Reranker chấm điểm từng cặp query-document.
4. Ứng dụng sắp xếp lại và loại đoạn dưới ngưỡng đã hiệu chỉnh.
5. Bộ chọn context giữ các đoạn có ích và đa dạng.

Ví dụ, vector search lấy 20 ứng viên; exact dedup còn 16; reranker xếp hạng 16 đoạn theo câu hỏi; ứng dụng chỉ giữ 5 đến 8 đoạn phù hợp nhất tùy ngân sách token. Các con số này là ví dụ, cần kiểm thử với dữ liệu thật.

### Đánh giá mức liên quan theo vai trò của đoạn

Không phải mọi đoạn đều phải chứa câu trả lời cuối cùng. Một số đoạn cung cấp:

- Định nghĩa thuật ngữ cần thiết để hiểu câu hỏi.
- Điều kiện áp dụng của quy định.
- Ngoại lệ hoặc trường hợp không áp dụng.
- Bước trước hoặc sau trong quy trình.
- Bằng chứng đối chiếu với một phiên bản hoặc nguồn khác.

Vì vậy, lọc relevance cần xét cả bằng chứng trực tiếp và ngữ cảnh bổ trợ. Nếu chỉ giữ các đoạn có câu trả lời giống hệt câu hỏi, hệ thống có thể bỏ mất điều kiện hoặc ngoại lệ làm thay đổi kết luận.

### Xử lý kết quả dưới ngưỡng

Khi tất cả đoạn đều dưới ngưỡng, ứng dụng không nên cố chọn một đoạn chỉ để có context. Có thể:

- Trả về trạng thái không tìm thấy bằng chứng phù hợp.
- Chạy một truy vấn bổ sung nếu còn ngân sách.
- Viết lại câu hỏi hoặc chuyển sang tìm kiếm từ khóa.
- Yêu cầu người dùng làm rõ thuật ngữ hoặc phạm vi.

Ngưỡng phải được hiệu chỉnh cho từng loại truy vấn hoặc nguồn nếu phân bố điểm khác nhau. Một ngưỡng chung cho mọi embedding model, ngôn ngữ và retriever thường khó duy trì chất lượng.

## Loại bản sao chính xác

### Ưu tiên định danh ổn định

Nếu Document có ID ổn định, source ID và chunk ID, nên dùng chúng để nhận diện bản sao trước khi so sánh nội dung. Ví dụ, cùng một chunk có thể xuất hiện nhiều lần do:

- Nhiều query trong MultiQueryExpander trả về cùng một Document.
- Hai retriever cùng đọc một kho dữ liệu.
- Một nguồn đồng bộ bản sao của tài liệu từ nguồn khác.
- Retry hoặc hợp nhất kết quả lặp lại cùng bản ghi.

Metadata gợi ý:

| Trường | Ý nghĩa |
| --- | --- |
| sourceId | Định danh tài liệu tại nguồn gốc |
| documentVersion | Phiên bản nội dung |
| chunkId | Định danh chunk trong tài liệu |
| sectionPath | Đường dẫn mục |
| page | Trang hoặc vị trí |
| contentHash | Hash nội dung chuẩn hóa |

Khóa nhận diện có thể kết hợp sourceId, documentVersion và chunkId. Cùng một chunk ở hai phiên bản khác nhau không nên bị gộp nếu phiên bản ảnh hưởng hiệu lực hoặc ý nghĩa.

### Hash nội dung chuẩn hóa

Khi nguồn không cung cấp ID đáng tin cậy, có thể tạo hash từ nội dung đã chuẩn hóa. Chuẩn hóa có thể gồm:

- Chuẩn hóa Unicode về dạng NFC.
- Loại khoảng trắng thừa và chuẩn hóa xuống dòng.
- Loại định dạng trình bày không mang ý nghĩa nếu đã xác định được quy tắc.
- Giữ lại dấu câu, số liệu, phủ định và mã định danh.

Không nên xóa dấu câu hoặc chuyển mọi ký tự thành chữ thường một cách tùy tiện. Với mã nguồn, tên class và ID có thể phân biệt chữ hoa/chữ thường. Hash chỉ giúp phát hiện nội dung giống nhau sau một số phép chuẩn hóa đã định nghĩa; nó không phát hiện được hai đoạn diễn đạt khác nhau nhưng cùng ý nghĩa.

Ví dụ helper Java:

~~~java
static String canonicalText(String text) {
    String unicode = Normalizer.normalize(
        text == null ? "" : text,
        Normalizer.Form.NFC
    );

    return unicode
        .replaceAll("\\s+", " ")
        .trim();
}

static String sha256(String text) {
    try {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(text.getBytes(StandardCharsets.UTF_8));

        return HexFormat.of().formatHex(digest);
    }
    catch (NoSuchAlgorithmException exception) {
        throw new IllegalStateException("SHA-256 is unavailable", exception);
    }
}
~~~

Đoạn mã cần các import java.text.Normalizer, java.security.MessageDigest, java.security.NoSuchAlgorithmException, java.nio.charset.StandardCharsets và java.util.HexFormat. HexFormat có từ Java 17. Nếu dự án dùng Java cũ hơn, có thể dùng cách mã hóa hex tương ứng.

### Giữ provenance khi gộp bản sao

Khi hai nguồn trả cùng nội dung, chỉ giữ một bản Document trong context có thể tiết kiệm token. Tuy nhiên, không nên vứt bỏ nguồn còn lại. Hãy giữ danh sách source reference, URI hoặc ID gốc trong metadata hoặc một wrapper kết quả để có thể tạo dẫn nguồn đầy đủ và điều tra khi cần.

Nếu hai bản sao có mức thẩm quyền khác nhau, có thể chọn bản chính làm nội dung hiển thị nhưng vẫn ghi nhận nguồn phụ. Nếu hai bản sao khác ngày cập nhật hoặc hiệu lực, phải xem xét phiên bản trước khi gộp.

## Nhận diện đoạn gần trùng

Exact hash không phát hiện được các đoạn khác một vài từ nhưng lặp lại phần lớn nội dung. Near-duplicate detection giúp giảm những bản sao như vậy.

Các kỹ thuật thường dùng:

| Kỹ thuật | Cách hoạt động | Điểm cần lưu ý |
| --- | --- | --- |
| Token/ngram overlap | So sánh tỷ lệ từ hoặc cụm từ chung | Dễ triển khai, nhạy với cách diễn đạt |
| Jaccard similarity | So sánh giao và hợp của tập token/shingle | Bỏ qua thứ tự nếu dùng tập đơn giản |
| MinHash/SimHash | Tạo dấu vân tay gần đúng để tìm ứng viên tương tự | Phù hợp tập lớn, cần chọn cấu hình |
| Embedding similarity | So sánh vector của hai Document | Có thể gộp nhầm đoạn cùng chủ đề nhưng khác bằng chứng |
| Cross-encoder reranker | Đánh giá cặp đoạn hoặc mức bổ sung theo câu hỏi | Tốn chi phí hơn, cần giới hạn ứng viên |

### So sánh theo nhóm phù hợp

Không nên so sánh mọi Document với mọi Document nếu tập kết quả lớn. Có thể chỉ so sánh trong cùng sourceId, documentVersion, sectionPath hoặc nhóm nội dung tương đồng. Điều này giảm số phép so sánh và tránh gộp các tài liệu khác phạm vi.

Với tập n kết quả, so sánh mọi cặp có thể cần đến n(n-1)/2 phép so sánh. Khi n tăng, chi phí tăng theo bình phương. Có thể giảm chi phí bằng exact dedup trước, chia nhóm theo metadata, hoặc dùng cấu trúc tìm kiếm gần đúng để tìm cặp ứng viên.

### Ngưỡng near-duplicate

Một ngưỡng như Jaccard 0.9 hoặc embedding cosine 0.95 chỉ nên xem là ví dụ thử nghiệm. Không có ngưỡng phổ quát cho mọi ngôn ngữ và loại tài liệu. Hai đoạn cùng chủ đề có thể có embedding rất gần nhưng chứa hai điều kiện khác nhau.

Khi quyết định gộp, cần xem:

- Có cùng nguồn và phiên bản không?
- Hai đoạn có cùng kết luận, điều kiện và ngoại lệ không?
- Đoạn nào chứa thông tin bổ sung?
- Việc bỏ một đoạn có làm mất dẫn chứng hoặc vị trí nguồn không?
- Hai đoạn có thể mâu thuẫn do khác thời điểm hiệu lực không?

Nếu chưa chắc chắn, nên giữ cả hai hoặc đưa chúng vào bước reranking thay vì loại bỏ ngay.

## Xử lý chunk chồng lấn

Chunk overlap được tạo có chủ đích để giữ ngữ cảnh ở ranh giới. Ví dụ, chunk A chứa câu 1 đến 5, chunk B chứa câu 4 đến 8. Hai chunk có hai câu chung, nhưng mỗi chunk vẫn có phần nội dung riêng.

Nếu loại chunk B chỉ vì similarity cao với chunk A, ứng dụng có thể mất câu 6 đến 8. Cách xử lý tốt hơn:

- Dùng sourceId, chunkIndex, startOffset và endOffset để nhận biết các chunk liền kề.
- Nếu cần, ghép các phần chồng lấn theo vị trí nguồn thay vì loại nguyên chunk.
- Giữ đoạn có phần nội dung độc nhất hoặc điều kiện bổ sung.
- Không gộp qua ranh giới tiêu đề, bảng, mã hoặc phiên bản nếu quan hệ không rõ.
- Giữ vị trí nguồn để dẫn chứng sau khi ghép.

Ví dụ metadata:

~~~text
sourceId        = "refund-policy"
documentVersion = "2026-03"
chunkIndex      = 12
startOffset     = 8400
endOffset       = 10200
sectionPath     = "Hoàn tiền > Điều kiện áp dụng"
~~~

Khi hai chunk có khoảng offset giao nhau, coordinator có thể xác định phần lặp và tạo một đoạn hợp nhất. Đây là xử lý do ứng dụng xây dựng; VectorStore không mặc định hiểu ranh giới nội dung gốc của mọi parser.

Với bảng hoặc mã nguồn, việc ghép cần tôn trọng cấu trúc. Hai chunk có thể chứa cùng tiêu đề cột hoặc chữ ký phương thức nhưng mỗi chunk có hàng hoặc block lệnh khác nhau. Phần tiêu đề lặp không phải lý do để bỏ dữ liệu hàng hoặc mã duy nhất.

## Giữ bằng chứng bổ sung và mâu thuẫn

### Đoạn bổ sung không phải đoạn trùng

Hai đoạn có thể dùng từ ngữ gần nhau nhưng trả lời hai phần khác nhau của câu hỏi. Ví dụ:

- Đoạn A nêu điều kiện được hoàn tiền.
- Đoạn B nêu thời hạn gửi yêu cầu.
- Đoạn C nêu người có quyền phê duyệt.

Không nên loại B và C chỉ vì chúng cùng nhắc đến hoàn tiền. Một bộ tinh lọc tốt giữ các khía cạnh cần thiết để trả lời đầy đủ.

### Không gộp các phiên bản mâu thuẫn

Nếu tài liệu năm trước quy định trưởng bộ phận phê duyệt, còn tài liệu hiện hành quy định giám đốc đơn vị phê duyệt, đây không phải bản sao cần gộp. Cần giữ metadata version, effectiveAt, status và source authority để xác định tài liệu có hiệu lực.

Khi câu hỏi không chỉ rõ thời điểm, ứng dụng có thể ưu tiên phiên bản hiện hành theo chính sách. Nếu có xung đột mà không xác định được nguồn có thẩm quyền, câu trả lời nên nêu rõ mâu thuẫn hoặc yêu cầu làm rõ thay vì tự chọn một kết luận.

### Giữ nguồn gốc của nhận định

Mỗi đoạn giữ lại cần mang theo source, document ID, version và vị trí. Khi gộp bản sao, có thể lưu nhiều source reference. Khi rerank hoặc sắp xếp lại, không được làm mất liên hệ giữa điểm xếp hạng và Document tương ứng.

## Pipeline tinh lọc đề xuất

Một pipeline thực tế có thể chia thành các bước:

1. **Kiểm tra quyền:** loại dữ liệu người dùng không được phép truy cập trước khi dùng nội dung.
2. **Chuẩn hóa metadata:** bổ sung source ID, version, chunk ID và loại nội dung nếu có.
3. **Exact dedup:** gộp các bản sao theo định danh ổn định hoặc hash nội dung.
4. **Relevance scoring:** dùng điểm retriever đã hiệu chỉnh hoặc reranker chung.
5. **Near-duplicate reduction:** phát hiện các đoạn gần trùng trong nhóm phù hợp.
6. **Evidence preservation:** giữ các đoạn bổ sung, ngoại lệ và mâu thuẫn cần thiết.
7. **Diversification:** tránh chọn quá nhiều chunk từ cùng một mục nếu các mục khác có bằng chứng hữu ích.
8. **Context budgeting:** giới hạn tổng số Document và token trước khi tạo prompt.

~~~mermaid
flowchart TD
    A["Candidate Documents"] --> B["Authorization và validation"]
    B --> C["Exact dedup theo ID/hash"]
    C --> D["Rerank hoặc relevance filter"]
    D --> E["Near-duplicate detection"]
    E --> F["Giữ complementary/conflicting evidence"]
    F --> G["Diversify theo nguồn và mục"]
    G --> H["Giới hạn số Document và token"]
    H --> I["Context có provenance"]
~~~

Thứ tự có thể thay đổi theo chi phí. Ví dụ, nếu reranker rất đắt, exact dedup trước giúp giảm số ứng viên phải chấm điểm. Nếu điểm relevance từ các nguồn không thể so sánh, cần chuẩn hóa hoặc dùng reranker chung trước khi xếp hạng toàn bộ.

## Ví dụ post-processing trong Java

Ví dụ sau minh họa một lớp tinh lọc do ứng dụng xây dựng. RankedDocument giữ điểm relevance do retriever hoặc reranker cung cấp và danh sách nguồn tham chiếu. Nó không phải kiểu dữ liệu chuẩn của Spring AI.

~~~java
public record RankedDocument(
        Document document,
        double relevance,
        List<String> sourceRefs) {
}
~~~

### Lọc theo relevance và gộp exact duplicate

~~~java
List<RankedDocument> refineExact(
        List<RankedDocument> candidates,
        double minimumRelevance,
        int maxDocuments) {

    Map<String, RankedDocument> unique = new LinkedHashMap<>();

    for (RankedDocument candidate : candidates) {
        if (candidate.relevance() < minimumRelevance) {
            continue;
        }

        String key = duplicateKey(candidate.document());
        RankedDocument current = unique.get(key);

        if (current == null) {
            unique.put(key, candidate);
            continue;
        }

        RankedDocument preferred =
            candidate.relevance() > current.relevance()
                ? candidate
                : current;

        List<String> mergedSources = Stream.concat(
                current.sourceRefs().stream(),
                candidate.sourceRefs().stream())
            .distinct()
            .toList();

        unique.put(key, new RankedDocument(
            preferred.document(),
            Math.max(current.relevance(), candidate.relevance()),
            mergedSources
        ));
    }

    return unique.values().stream()
        .sorted(Comparator.comparingDouble(
            RankedDocument::relevance).reversed())
        .limit(maxDocuments)
        .toList();
}
~~~

Các hàm duplicateKey và cách tạo sourceRefs cần được triển khai theo metadata của ứng dụng. Đoạn mã minh họa lọc theo ngưỡng và giữ nguồn của các bản sao. minimumRelevance chỉ có ý nghĩa khi điểm đầu vào được chuẩn hóa hoặc đến từ cùng một reranker; không áp dụng một threshold chung lên score khác thang đo.

Ví dụ tạo khóa:

~~~java
String duplicateKey(Document document) {
    Map<String, Object> metadata = document.getMetadata();

    String sourceId = value(metadata, "sourceId");
    String version = value(metadata, "documentVersion");
    String chunkId = value(metadata, "chunkId");

    if (sourceId != null && chunkId != null) {
        return "chunk:" + sourceId + ":" + version + ":" + chunkId;
    }

    return "text:" + sha256(canonicalText(document.getText()));
}
~~~

value là helper chuyển metadata thành chuỗi không rỗng. Trong hệ thống có bản sao giữa nhiều nguồn, có thể bổ sung chế độ exact content hash xuyên nguồn; chỉ bật khi chính sách cho phép gộp và vẫn giữ toàn bộ provenance. Không nên dùng một khóa đơn giản làm mất khác biệt phiên bản.

### Near-duplicate reduction

Sau exact dedup, có thể dùng một thuật toán so sánh gần trùng trên tập nhỏ hơn. Ví dụ, với nội dung văn xuôi cùng nguồn và cùng phiên bản, ứng dụng có thể tính Jaccard trên token shingles rồi chỉ gộp khi vượt ngưỡng đã hiệu chỉnh và không phát hiện điều kiện khác biệt.

Pseudocode:

~~~text
for each candidate in rankedCandidates:
    compare with retained candidates in same source/version group
    if nearDuplicate(candidate, retained):
        merge source references
        preserve the candidate if it contains unique evidence
    else:
        retain candidate
~~~

Đây là thuật toán ứng dụng, không phải một API Spring AI cụ thể. Với tập lớn, dùng LSH hoặc MinHash để giảm số cặp phải so sánh. Với bằng chứng quan trọng, nên giữ cả hai khi thuật toán không đủ chắc chắn.

## Tích hợp trong Spring AI RAG

Trong Spring AI, retriever trả về danh sách Document; advisor điều phối retrieval và bổ sung các Document vào context. Có thể đặt bước tinh lọc trong một adapter DocumentRetriever do ứng dụng xây dựng:

~~~java
public final class RefiningDocumentRetriever
        implements DocumentRetriever {

    private final DocumentRetriever delegate;
    private final DocumentRefiner refiner;

    public RefiningDocumentRetriever(
            DocumentRetriever delegate,
            DocumentRefiner refiner) {
        this.delegate = delegate;
        this.refiner = refiner;
    }

    @Override
    public List<Document> retrieve(Query query) {
        List<Document> candidates = delegate.retrieve(query);
        return refiner.refine(query, candidates);
    }
}
~~~

DocumentRefiner là interface do ứng dụng định nghĩa. Adapter gọi retriever gốc, sau đó áp dụng relevance filter, exact/near dedup và giới hạn context. Cần đối chiếu package và chữ ký DocumentRetriever với phiên bản Spring AI đang sử dụng.

Khi đã có retriever tinh lọc, có thể cung cấp nó cho RetrievalAugmentationAdvisor:

~~~java
DocumentRetriever refinedRetriever =
    new RefiningDocumentRetriever(baseRetriever, documentRefiner);

RetrievalAugmentationAdvisor ragAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .documentRetriever(refinedRetriever)
        .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user("Ai phê duyệt yêu cầu hoàn tiền trên 5 triệu đồng?")
    .call()
    .content();
~~~

Các lớp RefiningDocumentRetriever và DocumentRefiner là thành phần ứng dụng, không phải class dựng sẵn của Spring AI. Cách này giữ phần tinh lọc có thể kiểm thử độc lập và cho phép thay đổi thuật toán mà không phải viết lại logic gọi Chat Model.

Nếu pipeline dùng nhiều retriever, có thể hợp nhất kết quả trước rồi tinh lọc một lần. Khi đó cần giữ source label và điểm gốc của từng retriever. Nếu mỗi nguồn có chính sách quyền khác nhau, phải áp dụng quyền trong adapter trước khi hợp nhất; bước tinh lọc chung không được dùng để thay thế authorization.

## Đa dạng hóa context

Sau khi loại bản sao và lọc relevance, danh sách vẫn có thể chứa quá nhiều đoạn từ cùng một tài liệu hoặc mục. Diversification giúp context có nhiều khía cạnh cần thiết.

Một số cách chọn:

- Giới hạn số chunk tối đa từ một tài liệu hoặc section.
- Ưu tiên các section khác nhau khi chúng trả lời các phần khác nhau của câu hỏi.
- Dùng MMR (Maximal Marginal Relevance) để cân bằng relevance với độ khác biệt giữa các kết quả.
- Giữ nguồn có thẩm quyền và phiên bản có hiệu lực.
- Giữ một đoạn định nghĩa hoặc điều kiện nền khi nó cần thiết để hiểu các đoạn chi tiết.

MMR có thể được biểu diễn khái quát:

\[
MMR(d) = \lambda \, Rel(d,q)
- (1-\lambda)\max_{s \in S} Sim(d,s)
\]

Trong đó:

- Rel(d,q) là mức liên quan của Document d với query q.
- Sim(d,s) là độ giống giữa ứng viên d và các Document đã chọn S.
- \(\lambda\) điều chỉnh cân bằng giữa liên quan và đa dạng.

Giá trị \(\lambda\) cao ưu tiên relevance; giá trị thấp ưu tiên đa dạng. Đây là nguyên tắc xếp hạng, không phải bảo đảm rằng các đoạn được chọn luôn bổ sung đầy đủ bằng chứng. Cần đánh giá trên bộ câu hỏi thực tế.

## Giới hạn context theo token

Sau tinh lọc, vẫn cần kiểm soát tổng token. Một danh sách có 5 Document ngắn có thể rẻ hơn 3 Document rất dài. Do đó, giới hạn số lượng nên kết hợp với ngân sách token.

Quy trình chọn context:

1. Xếp hạng ứng viên theo relevance đã chuẩn hóa.
2. Chọn lần lượt theo thứ tự ưu tiên và chính sách đa dạng.
3. Ước lượng token bằng tokenizer của Chat Model.
4. Chỉ thêm Document nếu tổng token còn trong ngân sách.
5. Giữ lại nguồn, phiên bản và vị trí cho mọi Document được chọn.
6. Nếu một Document quá dài, cân nhắc cắt theo ranh giới cấu trúc hoặc lấy đoạn con có bằng chứng; không cắt giữa điều kiện và ngoại lệ.

Không nên chọn context chỉ dựa trên số Document. Ngân sách còn phải dành cho system prompt, câu hỏi, lịch sử hội thoại và phần trả lời. Giữ một khoảng dự phòng để tránh vượt context window.

## Đánh giá hiệu quả tinh lọc

Tinh lọc có thể làm precision tăng nhưng recall giảm nếu loại nhầm bằng chứng. Vì vậy, không đánh giá thành công chỉ bằng việc số Document giảm.

| Chỉ số | Câu hỏi đánh giá |
| --- | --- |
| Recall@k | Bằng chứng cần thiết còn xuất hiện sau tinh lọc không? |
| Precision@k | Tỷ lệ Document liên quan có tăng không? |
| Duplicate rate | Bao nhiêu kết quả là bản sao hoặc gần trùng? |
| Unique evidence coverage | Có giữ đủ các điều kiện, ngoại lệ và góc nhìn khác nhau không? |
| Context token count | Số token có giảm mà không mất bằng chứng không? |
| Faithfulness | Câu trả lời có được các Document còn lại hỗ trợ không? |
| Latency | Bước rerank và dedup có làm tăng độ trễ đáng kể không? |

Tập đánh giá nên bao gồm:

- Truy vấn có nhiều chunk overlap.
- Truy vấn trả cùng Document từ nhiều query.
- Truy vấn có bản sao ở nhiều nguồn.
- Truy vấn cần cả điều kiện và ngoại lệ.
- Truy vấn có hai phiên bản tài liệu mâu thuẫn.
- Truy vấn cần mã định danh hoặc con số chính xác.
- Truy vấn không có bằng chứng.

So sánh kết quả trước và sau refinement trên cùng tập truy vấn. Ghi nhận cả các trường hợp false removal: đoạn bị loại nhưng thực tế chứa bằng chứng duy nhất. Những trường hợp này quan trọng hơn việc chỉ đếm số bản sao đã loại.

## Quan sát và bảo vệ dữ liệu

Nên ghi nhận số ứng viên trước/sau mỗi bước, số bản sao exact, số near-duplicate bị gộp, số đoạn dưới ngưỡng, số Document cuối cùng và tổng token context. Theo dõi latency riêng cho reranker, hashing và semantic dedup.

Không dùng nội dung query, toàn văn Document hoặc tenant ID nhạy cảm làm metric label. Dùng trace ID, nguồn đã chuẩn hóa, loại thao tác và số lượng. Khi cần điều tra, có thể ghi ID tài liệu hoặc hash theo chính sách truy cập.

Quyền truy cập phải được kiểm tra trước khi đưa Document vào context. Nếu hai bản sao đến từ hai nguồn nhưng một nguồn không được phép truy cập, không được giữ nội dung chỉ vì bản sao khác hợp lệ nếu provenance và quyền của nội dung chưa được xác định. Nội dung truy xuất cũng cần được xem là dữ liệu không đáng tin cậy để tránh prompt injection.

## Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi similarity score là độ đúng | Giữ đoạn gần chủ đề nhưng không có bằng chứng | Dùng relevance evaluation hoặc reranker |
| Chỉ lọc theo một threshold | Bỏ mất điều kiện hoặc ngoại lệ | Hiệu chỉnh threshold và giữ evidence coverage |
| Chỉ dedup bằng text hash | Không nhận diện bản sao gần trùng | Kết hợp ID, hash, n-gram hoặc semantic similarity |
| Dùng embedding similarity để gộp mọi đoạn gần nhau | Gộp nhầm bằng chứng bổ sung | So sánh cùng nguồn/version và kiểm tra nội dung duy nhất |
| Xóa chunk overlap nguyên khối | Mất phần nội dung không chồng lấn | Dùng offset để ghép phần giao và giữ phần riêng |
| Gộp các phiên bản khác nhau | Mất lịch sử hoặc hiệu lực | Đưa version và effective date vào khóa |
| Chọn bản sao nhưng bỏ nguồn khác | Mất provenance và khả năng kiểm chứng | Gộp source references cùng nội dung |
| So sánh score khác nguồn | Xếp hạng sai | Chuẩn hóa hoặc dùng reranker/rank fusion |
| Chỉ giới hạn số Document | Context vẫn vượt token budget | Đo token và giới hạn tổng context |
| Tối ưu precision mà bỏ qua recall | Mất bằng chứng duy nhất | Đánh giá false removal và Recall@k |

## Checklist triển khai

- [ ] Quyền truy cập và phạm vi dữ liệu được kiểm tra trước tinh lọc.
- [ ] Có định danh source, document, version và chunk khi nguồn cung cấp.
- [ ] Exact dedup ưu tiên ID ổn định hoặc hash nội dung chuẩn hóa.
- [ ] Không gộp các phiên bản có hiệu lực khác nhau.
- [ ] Relevance filter được hiệu chỉnh trên tập query có nhãn.
- [ ] Score từ nhiều nguồn được chuẩn hóa hoặc xếp hạng bằng phương pháp chung.
- [ ] Near-duplicate detection không loại mất điều kiện, ngoại lệ hoặc bằng chứng bổ sung.
- [ ] Chunk overlap được xử lý bằng metadata vị trí nếu có.
- [ ] Provenance được giữ khi gộp bản sao.
- [ ] Có giới hạn tổng số Document và tổng token context.
- [ ] Có đánh giá Recall@k, Precision@k, duplicate rate và false removal.
- [ ] Có metric số lượng và latency cho từng bước refinement.
- [ ] Nội dung nhạy cảm và prompt injection được xử lý theo chính sách.

## Ghi nhớ

Ranking refinement giúp biến danh sách ứng viên retrieval thành tập bằng chứng gọn và hữu ích hơn. Lọc relevance loại đoạn không hỗ trợ câu hỏi; exact dedup gộp bản sao có cùng định danh hoặc nội dung; near-duplicate reduction xử lý các đoạn gần trùng; diversification giữ các góc nhìn bổ sung. Những bước này cần bảo toàn điều kiện, ngoại lệ, phiên bản và provenance.

Trong Spring AI RAG, có thể đặt refinement trong một adapter DocumentRetriever do ứng dụng xây dựng trước khi cung cấp cho RetrievalAugmentationAdvisor. Hãy đánh giá đồng thời recall, precision, duplicate rate, token và latency. Mục tiêu là giảm nhiễu và chi phí trong khi giữ đủ bằng chứng để Chat Model trả lời đúng và có thể kiểm chứng.
