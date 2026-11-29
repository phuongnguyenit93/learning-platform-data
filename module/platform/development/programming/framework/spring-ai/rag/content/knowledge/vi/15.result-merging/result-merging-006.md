# Giới hạn số đoạn mỗi nguồn để tránh một nguồn lấn át

Trong ứng dụng **SPRING_AI_RAG**, một câu hỏi có thể truy xuất nhiều chunk từ cùng một tài liệu, cùng một kho tri thức hoặc cùng một hệ thống nguồn. Nếu chỉ lấy các kết quả có điểm cao nhất, một nguồn có nhiều chunk gần nghĩa hoặc được chia nhỏ dày đặc có thể chiếm phần lớn context. Mô hình khi đó nhìn thấy nhiều đoạn lặp lại từ một nguồn nhưng thiếu góc nhìn bổ sung từ các nguồn khác.

Giới hạn số đoạn mỗi nguồn (per-source cap) là quy tắc giới hạn số chunk được giữ từ cùng một nguồn trong tập kết quả cuối cùng. Quy tắc này giúp tăng độ đa dạng của bằng chứng, giảm lặp và dành chỗ cho các nguồn độc lập. Tuy nhiên, cap không tự làm cho câu trả lời đúng hơn. Nếu đặt quá thấp, hệ thống có thể loại bỏ các đoạn bổ sung điều kiện, ngoại lệ hoặc chi tiết quan trọng trong chính tài liệu có thẩm quyền.

Để dùng cap đúng cách, cần xác định rõ “nguồn” là gì, áp dụng giới hạn ở giai đoạn nào, cách xếp hạng và bổ sung kết quả, cũng như cách đánh giá chất lượng sau khi ghép. Bài học này trình bày các quyết định đó và cách tổ chức xử lý kết quả trong pipeline Spring AI.

## 1. Vì sao một nguồn có thể lấn át kết quả?

Một vector store thường lưu nhiều chunk được tạo từ cùng tài liệu hoặc cùng nguồn dữ liệu. Khi truy vấn, nhiều chunk gần nhau có thể cùng đạt điểm tương đồng cao và xuất hiện liên tiếp trong top-k.

Ví dụ, một tài liệu hướng dẫn dài 80 trang được chia thành 200 chunk. Một câu hỏi về cấu hình xác thực có thể trả về 7 chunk từ tài liệu đó, trong khi một chính sách bảo mật và một FAQ khác chỉ có một chunk mỗi nguồn. Dù cả ba nguồn đều hữu ích, danh sách kết quả ban đầu đang bị chi phối bởi tài liệu dài.

Các nguyên nhân thường gặp:

- **Số lượng chunk không đồng đều:** tài liệu dài hoặc nguồn được nạp thường xuyên có nhiều cơ hội xuất hiện trong top-k hơn.
- **Chunk overlap lớn:** các chunk kế tiếp lặp lại phần lớn nội dung, tạo nhiều kết quả gần giống nhau.
- **Nội dung lặp giữa các trang:** header, footer, phần giới thiệu hoặc điều khoản chung được lặp lại trong nhiều chunk.
- **Một nguồn bao phủ nhiều thuật ngữ:** tài liệu tổng hợp có thể chứa nhiều từ khóa liên quan đến truy vấn và chiếm nhiều vị trí.
- **Mật độ lập chỉ mục khác nhau:** một nguồn được chia chunk nhỏ hơn có thể tạo nhiều vector ứng viên hơn nguồn có chunk lớn.
- **Truy vấn rộng:** câu hỏi chung có thể khớp với nhiều phần trong một nguồn lớn.

Nếu gửi toàn bộ top-k vào prompt, context có thể chứa nhiều đoạn cùng diễn đạt một ý. Điều này tiêu tốn token và khiến các bằng chứng độc lập ít có cơ hội xuất hiện. Mô hình có thể nhầm việc một ý được lặp lại nhiều lần với việc có nhiều nguồn độc lập xác nhận ý đó.

## 2. Xác định “nguồn” trước khi đặt giới hạn

Per-source cap chỉ có ý nghĩa khi khóa nhóm (source key) được định nghĩa đúng. Trong một hệ thống RAG, “nguồn” có thể chỉ nhiều cấp khác nhau.

| Cấp nguồn | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Chunk | Một đoạn văn được embedding | Có cần loại chunk trùng lặp không? |
| Tài liệu | Một PDF, trang wiki hoặc bản ghi hướng dẫn | Một tài liệu được phép đóng góp tối đa bao nhiêu chunk? |
| Nhóm tài liệu | Bộ chính sách, bộ hướng dẫn sản phẩm hoặc một bộ FAQ | Một nhóm tài liệu có đang chiếm phần lớn kết quả không? |
| Hệ thống nguồn | SharePoint, wiki nội bộ, cơ sở dữ liệu nghiệp vụ | Một hệ thống nguồn có đang lấn át các hệ thống khác không? |
| Nhà xuất bản/chủ thể | Cơ quan ban hành, nhóm sản phẩm hoặc đơn vị sở hữu nội dung | Có cần đa dạng hóa giữa các chủ thể độc lập không? |
| Kênh truy xuất | Vector search, keyword search, database lookup | Một retriever có đang đóng góp quá nhiều kết quả vào danh sách hợp nhất không? |

Cần phân biệt **nguồn nội dung** với **kênh truy xuất**. Một chunk từ tài liệu chính sách có thể được tìm thấy bởi cả vector search và keyword search. Nguồn nội dung vẫn là tài liệu chính sách đó, dù nó xuất hiện qua hai kênh. Ngược lại, một vector store có thể chứa tài liệu đến từ nhiều hệ thống nguồn khác nhau.

Tùy vấn đề cần giải quyết, cap có thể áp dụng theo:

- `document_id` để giới hạn số chunk từ cùng một tài liệu.
- `source_id` hoặc `source_uri` đã chuẩn hóa để giới hạn theo nguồn nội dung.
- `collection_id` để giới hạn theo nhóm hoặc kho tài liệu.
- `retriever_id` để giới hạn đóng góp từ từng kênh truy xuất.

Một hệ thống có thể dùng nhiều cấp cùng lúc, ví dụ tối đa 2 chunk mỗi tài liệu và tối đa 5 chunk mỗi collection. Không nên dùng một trường metadata có tên chung chung như `source` mà không quy định rõ nó đại diện cho cấp nào.

### 2.1. Thiết kế source key ổn định

Metadata của mỗi chunk nên có định danh nguồn nhất quán:

```text
document_id: policy-retention-v4
source_id: internal-policy-library
collection_id: compliance
source_uri: https://knowledge.example/policies/retention
retriever_id: vector-main
chunk_id: policy-retention-v4-section-3-02
```

Nếu cap theo tài liệu, dùng `document_id`. Nếu cap theo hệ thống nguồn, dùng `source_id`. Đừng dùng URL thô nếu URL có thể chứa query parameter, anchor hoặc các biến thể đường dẫn trỏ đến cùng một tài liệu. Nên chuẩn hóa URL hoặc gán source ID ổn định từ pipeline ingestion.

Không nên gom tất cả chunk thiếu metadata vào một nhóm có khóa `unknown`. Làm vậy có thể khiến một chunk thiếu nguồn làm cap loại bỏ toàn bộ chunk thiếu nguồn còn lại. Cũng không nên âm thầm coi mỗi chunk thiếu source key là một nguồn riêng, vì điều đó làm cap mất tác dụng. Hãy xác định chính sách dữ liệu thiếu nguồn: từ chối công bố chunk, đưa vào hàng chờ sửa metadata hoặc xử lý trong một nhóm riêng có giám sát.

## 3. Per-source cap hoạt động như thế nào?

Giả sử retrieval trả về các ứng viên đã được xếp hạng:

| Thứ hạng | Chunk | Nguồn | Điểm minh họa |
|---:|---|---|---:|
| 1 | A-01 | Tài liệu A | 0,94 |
| 2 | A-02 | Tài liệu A | 0,92 |
| 3 | A-03 | Tài liệu A | 0,90 |
| 4 | B-01 | Tài liệu B | 0,89 |
| 5 | C-01 | Tài liệu C | 0,88 |
| 6 | B-02 | Tài liệu B | 0,86 |
| 7 | D-01 | Tài liệu D | 0,84 |

Nếu giới hạn tối đa 2 chunk mỗi tài liệu, thuật toán duyệt theo thứ hạng và giữ chunk tốt nhất cho đến khi nguồn đạt cap. Kết quả có thể gồm A-01, A-02, B-01, C-01, B-02 và D-01. A-03 bị loại vì tài liệu A đã đạt giới hạn.

Điểm quan trọng là cap được áp dụng trên danh sách ứng viên đã xếp hạng, còn thứ tự tương đối của các kết quả được giữ lại vẫn phải có ý nghĩa. Nếu nhiều retriever đóng góp điểm số khác thang đo, cần hợp nhất hoặc chuẩn hóa thứ hạng trước khi áp dụng một cap toàn cục.

### 3.1. Cap cứng và cap mềm

**Cap cứng (hard cap)** quy định số lượng tối đa tuyệt đối. Khi nguồn đã đạt cap, mọi chunk tiếp theo từ nguồn đó đều bị loại khỏi tập kết quả hiện tại.

Ví dụ: tối đa 2 chunk mỗi tài liệu. Cách này đơn giản, dễ kiểm tra và hữu ích khi cần giới hạn token hoặc giảm lặp.

**Cap mềm (soft cap)** đặt mục tiêu hoặc ngưỡng ưu tiên. Hệ thống ưu tiên nguồn chưa đạt quota, nhưng vẫn có thể nhận thêm chunk từ một nguồn nếu các nguồn khác không có bằng chứng đủ tốt hoặc chunk bổ sung có giá trị đặc biệt.

Ví dụ: ưu tiên tối đa 2 chunk mỗi nguồn; nếu kết quả thứ ba từ một nguồn chứa ngoại lệ cần thiết và không có nguồn khác hỗ trợ, cho phép thêm theo chính sách.

Cap mềm cần tiêu chí rõ ràng để tránh biến ngoại lệ thành đường vòng mặc định. Cần ghi nhận lý do vượt cap và đánh giá tỷ lệ vượt cap trong vận hành.

### 3.2. Cap theo tài liệu và cap theo nguồn

Hai cách này giải quyết hai dạng tập trung khác nhau:

- Cap theo tài liệu ngăn một file dài chiếm nhiều vị trí.
- Cap theo hệ thống nguồn ngăn một kho tài liệu lớn chiếm phần lớn context dù có nhiều file khác nhau.

Ví dụ, một knowledge base có 30 tài liệu về cùng sản phẩm. Cap 2 chunk mỗi tài liệu vẫn có thể đưa 20 chunk từ knowledge base đó vào kết quả. Nếu mục tiêu là đa dạng giữa các hệ thống nguồn, cần thêm cap ở cấp collection hoặc source system.

Ngược lại, nếu câu hỏi yêu cầu phân tích sâu một chính sách duy nhất, cap theo hệ thống nguồn quá thấp có thể làm mất các điều khoản cần tổng hợp. Chọn cấp cap theo mục tiêu câu hỏi và cấu trúc bằng chứng.

## 4. Chọn cap ở giai đoạn nào?

Có thể áp dụng giới hạn tại nhiều vị trí. Mỗi vị trí có ảnh hưởng khác nhau đến recall, độ đa dạng và chi phí.

### 4.1. Trước khi hợp nhất kết quả

Mỗi retriever có thể giới hạn số chunk đóng góp trước khi gửi kết quả cho bộ hợp nhất. Cách này giúp kiểm soát một retriever có lượng kết quả lớn ngay từ đầu.

Tuy nhiên, cap theo retriever không bảo đảm đa dạng nguồn nội dung. Một retriever duy nhất có thể trả nhiều chunk từ cùng một tài liệu. Nếu vấn đề là tài liệu A lấn át, cần cap theo `document_id` hoặc `source_id` bên trong nhánh đó.

### 4.2. Sau khi hợp nhất và xếp hạng

Đây là vị trí thường phù hợp để áp dụng cap toàn cục:

1. Lấy ứng viên từ các retriever.
2. Hợp nhất kết quả theo một thứ hạng chung.
3. Loại bản sao cùng chunk hoặc cùng nội dung.
4. Áp dụng cap theo tài liệu/nguồn.
5. Chọn tối đa số chunk cần đưa vào context.

Cách này cho phép cap xét tất cả ứng viên thay vì chỉ nhìn từng nhánh riêng. Nhưng nó đòi hỏi thứ hạng chung có ý nghĩa. Nếu điểm similarity từ hai vector store khác nhau không cùng thang đo, không nên sắp xếp trực tiếp bằng score thô.

### 4.3. Khi xây dựng context cho chat model

Một ứng dụng có thể giữ danh sách retrieval thô để phục vụ đánh giá, sau đó áp dụng cap khi chọn context cuối cùng. Cách này giúp so sánh nhiều chính sách cap mà không phải truy vấn lại vector store.

Tuy nhiên, nếu danh sách retrieval đã bị cắt top-k quá nhỏ, post-processing không thể khôi phục các nguồn đã không được lấy vào. Cần over-fetch một tập ứng viên đủ rộng trước khi cap, đồng thời kiểm soát giới hạn truy xuất và chi phí.

## 5. Hợp nhất thứ hạng từ nhiều retriever trước khi áp dụng cap

Một pipeline có thể kết hợp vector search, keyword search và các nguồn dữ liệu nghiệp vụ. Điểm của các retriever có thể không cùng thang đo. Ví dụ, cosine similarity 0,82 không thể mặc nhiên so sánh với BM25 score 12,4.

Một lựa chọn là hợp nhất theo thứ hạng thay vì cộng trực tiếp score thô. Reciprocal Rank Fusion (RRF) là một phương pháp phổ biến:

```text
RRF(d) = Σ [ 1 / (k + rank_i(d)) ]
```

Trong đó `rank_i(d)` là thứ hạng của tài liệu hoặc chunk trong retriever thứ i; `k` là hằng số làm giảm ảnh hưởng của vị trí. Cần thống nhất đơn vị hợp nhất là chunk, tài liệu hay nguồn.

Sau khi hợp nhất:

- Dùng ID ổn định để nhận diện cùng một chunk được trả từ nhiều retriever.
- Không gộp hai chunk khác nội dung chỉ vì cùng URL hoặc cùng tài liệu.
- Lưu lại retriever nào tìm thấy kết quả để phục vụ phân tích.
- Áp dụng cap theo nguồn nội dung và, nếu cần, cap riêng theo kênh truy xuất.

Một chunk xuất hiện ở nhiều retriever có thể là tín hiệu hỗ trợ cho thứ hạng, nhưng không phải nhiều bằng chứng độc lập. Khi đánh giá số nguồn xác nhận một nhận định, phải đếm nguồn nội dung độc lập chứ không đếm số retriever trả cùng chunk.

## 6. Xử lý trùng lặp trước và sau cap

Trùng lặp có thể xuất hiện theo nhiều dạng:

- Cùng một chunk được trả về bởi vector search và keyword search.
- Hai chunk overlap lớn từ cùng tài liệu.
- Cùng một đoạn được sao chép sang hai tài liệu.
- Một trang FAQ lặp lại nội dung của chính sách gốc.
- Các phiên bản khác nhau có nội dung gần như giống nhau.

Nên thực hiện deduplication trước cap ở mức định danh chunk để tránh cùng một chunk tiêu tốn quota nhiều lần. Sau đó có thể kiểm tra trùng lặp ngữ nghĩa trong cùng nguồn hoặc giữa các nguồn.

Không nên xóa mọi đoạn tương tự nhau. Hai đoạn có thể giống câu chữ nhưng một đoạn chứa điều kiện bổ sung hoặc ngoại lệ. Nếu loại bỏ nhầm, câu trả lời có thể mất chi tiết quan trọng.

Với tài liệu có phiên bản, deduplication phải xét phiên bản và trạng thái hiệu lực. Không gộp chunk hiện hành với chunk cũ rồi vô tình giữ lại nội dung đã hết hiệu lực.

## 7. Chọn quota theo số lượng và chất lượng bằng chứng

Không có một cap cố định phù hợp với mọi câu hỏi. Cap cần phụ thuộc vào kích thước context, số nguồn có sẵn, độ phức tạp câu hỏi và yêu cầu bằng chứng.

Một số nguyên tắc:

- Câu hỏi thực tế đơn giản có thể chỉ cần 1–2 chunk từ một nguồn đáng tin cậy.
- Câu hỏi cần so sánh nên dành chỗ cho mỗi đối tượng hoặc mỗi nguồn liên quan.
- Câu hỏi cần tổng hợp nhiều điều khoản có thể cần nhiều chunk từ cùng tài liệu.
- Câu hỏi yêu cầu kiểm chứng độc lập cần ưu tiên nguồn độc lập, không phải nhiều chunk từ cùng một nguồn.
- Câu hỏi không có đủ nguồn độc lập không nên tạo ra sự đa dạng giả bằng cách hạ chất lượng kết quả.

Có thể dùng quota theo loại câu hỏi hoặc theo ngân sách context. Ví dụ:

| Loại yêu cầu | Chính sách cap có thể thử |
|---|---|
| Hỏi một quy định cụ thể | Cap theo tài liệu ở mức thấp, giữ đoạn có bằng chứng trực tiếp |
| So sánh nhiều sản phẩm | Phân bổ quota theo từng sản phẩm hoặc nhóm nguồn |
| Tổng hợp nhiều điều khoản | Cho phép nhiều chunk từ cùng tài liệu nếu cần để giữ điều kiện |
| Kiểm chứng chéo | Giới hạn chunk mỗi nguồn và yêu cầu nhiều nguồn nội dung độc lập |
| Tra cứu mã lỗi/API | Ưu tiên kết quả khớp chính xác; cap chỉ dùng để loại lặp |

Đây là hướng thiết kế để thử nghiệm, không phải con số mặc định. Cần đo trên tập câu hỏi thực tế và ghi nhận loại yêu cầu khi chọn quota.

### 7.1. Phân bổ quota có trọng số

Một số nguồn có thẩm quyền cao hơn hoặc phù hợp hơn với miền câu hỏi. Có thể gán quota khác nhau theo chính sách:

- Tài liệu chính sách đã phê duyệt: tối đa 3 chunk.
- Tài liệu hướng dẫn: tối đa 2 chunk.
- Bài viết tham khảo: tối đa 1 chunk.

Nhưng quota cao hơn không có nghĩa nguồn đó luôn được ưu tiên hơn mọi bằng chứng khác. Xếp hạng vẫn cần dựa trên relevance, phạm vi và hiệu lực. Không dùng độ tin cậy nguồn để bỏ qua điều kiện hoặc mâu thuẫn.

Nếu cần một nguồn có thẩm quyền trả lời câu hỏi pháp lý/nghiệp vụ, nên định nghĩa rõ nguồn chuẩn và cách xử lý khi nguồn đó thiếu nội dung. Đừng cố tạo cân bằng số lượng giữa nguồn chuẩn và nguồn tham khảo khi hai loại nguồn có vai trò khác nhau.

## 8. Ví dụ thuật toán cap theo nguồn bằng Java

Spring AI biểu diễn kết quả truy xuất bằng `Document`, trong đó metadata có thể chứa `document_id`, `source_id` và các trường phục vụ dẫn nguồn. Có thể triển khai cap ở lớp hậu xử lý sau khi có danh sách ứng viên đã xếp hạng.

Ví dụ sau giả định danh sách đầu vào đã được sắp theo thứ hạng tốt nhất trước. Điểm và thứ hạng được bọc trong kiểu dữ liệu do ứng dụng định nghĩa:

```java
public record RankedChunk(
        Document document,
        double score,
        int rank) {
}

public List<RankedChunk> limitPerSource(
        List<RankedChunk> rankedChunks,
        int maxPerSource,
        int maxResults) {

    if (maxPerSource < 1 || maxResults < 1) {
        throw new IllegalArgumentException("Limits must be positive");
    }

    Map<String, Integer> sourceCounts = new HashMap<>();
    List<RankedChunk> selected = new ArrayList<>();

    for (RankedChunk candidate : rankedChunks) {
        Object rawSourceId =
                candidate.document().getMetadata().get("source_id");

        if (rawSourceId == null || rawSourceId.toString().isBlank()) {
            throw new IllegalStateException(
                    "Missing source_id for document "
                    + candidate.document().getId());
        }

        String sourceId = rawSourceId.toString();
        int count = sourceCounts.getOrDefault(sourceId, 0);

        if (count >= maxPerSource) {
            continue;
        }

        selected.add(candidate);
        sourceCounts.put(sourceId, count + 1);

        if (selected.size() >= maxResults) {
            break;
        }
    }

    return List.copyOf(selected);
}
```

Thuật toán duyệt từ kết quả tốt nhất đến thấp hơn. Khi một nguồn đạt giới hạn, các chunk tiếp theo từ nguồn đó bị bỏ qua; chunk từ nguồn khác vẫn có thể được giữ nếu còn trong ngân sách kết quả.

Đây là mã hậu xử lý do ứng dụng định nghĩa, không phải API cap có sẵn của Spring AI. Nếu đầu vào chưa được xếp hạng, cần sắp xếp bằng score có cùng quy ước hoặc dùng rank fusion trước. Không dùng score thô của nhiều retriever khác nhau để sắp xếp chung.

### 8.1. Cap theo nhiều cấp

Nếu cần giới hạn đồng thời theo tài liệu và collection, theo dõi hai bộ đếm:

```java
Map<String, Integer> documentCounts = new HashMap<>();
Map<String, Integer> collectionCounts = new HashMap<>();

// Mỗi candidate được chấp nhận khi:
// documentCounts[documentId] < maxPerDocument
// và collectionCounts[collectionId] < maxPerCollection.
```

Trong triển khai, phải kiểm tra metadata bắt buộc trước khi tăng bộ đếm. Cần xác định rõ hành vi khi thiếu `document_id` hoặc `collection_id`; không tự suy ra một khóa có thể gộp nhầm các nguồn khác nhau.

### 8.2. Giữ lại thông tin nguồn cho citation

Cap chỉ thay đổi tập chunk được chọn. Mỗi chunk còn lại cần giữ metadata nguồn, vị trí, phiên bản và ID để tạo citation. Không chỉ giữ văn bản sau khi cap rồi bỏ mất ánh xạ nguồn.

Khi chat model tạo câu trả lời, ứng dụng nên tạo citation ID từ danh sách đã chọn, sau đó kiểm tra rằng mỗi citation trỏ đến đúng chunk và nguồn. Chunk bị loại do cap không được xuất hiện trong citation của câu trả lời.

## 9. Kết hợp cap với QuestionAnswerAdvisor và Retrieval Augmentation

Các advisor của Spring AI có thể hỗ trợ kết nối retrieval với chat model, nhưng chính sách cap theo nguồn có thể cần một bước hậu xử lý riêng.

Có ba cách tổ chức thường gặp:

1. **Hậu xử lý trước advisor/context:** ứng dụng tự gọi retriever hoặc vector store, áp dụng cap, rồi đưa các tài liệu đã chọn vào context.
2. **Retriever tùy chỉnh:** thực hiện truy xuất, hợp nhất, deduplicate và cap bên trong thành phần retriever để advisor nhận kết quả đã kiểm soát.
3. **Pipeline Retrieval Augmentation:** tổ chức retriever và các bước post-processing thành các thành phần riêng, sau đó cung cấp tập tài liệu cuối cùng cho bước augmentation.

Không nên giả định `QuestionAnswerAdvisor` tự hỗ trợ per-source cap nếu API của phiên bản đang dùng không có tùy chọn đó. Nếu advisor mặc định truy xuất và đưa toàn bộ kết quả vào prompt trước khi ứng dụng có thể xử lý, cap ở phía sau không còn tác dụng giảm context. Cần đặt cap ở đúng ranh giới trước khi tài liệu được gửi cho chat model.

Một luồng tổng quát:

```mermaid
flowchart TD
    A["Câu hỏi"] --> B["Các retriever"]
    B --> C["Tập ứng viên theo từng kênh"]
    C --> D["Hợp nhất thứ hạng"]
    D --> E["Deduplicate"]
    E --> F["Cap theo tài liệu/nguồn"]
    F --> G["Kiểm tra phạm vi và bằng chứng"]
    G --> H["Chọn context và giữ citation"]
    H --> I["Chat model"]
    I --> J["Câu trả lời đã kiểm tra"]
```

Nếu dùng retriever tùy chỉnh, cần bảo đảm filter bảo mật và tenant được áp dụng trước khi nội dung đi vào bước hợp nhất. Per-source cap là quy tắc chất lượng và đa dạng; nó không thay thế authorization filter.

## 10. Không để cap làm mất bằng chứng cần thiết

Một cap quá thấp có thể gây ra các lỗi:

- Chỉ giữ một đoạn tổng quan mà bỏ đoạn chứa ngoại lệ.
- Loại bỏ phần giải thích điều kiện ở chunk liền kề.
- Không đủ chunk để so sánh hai phiên bản hoặc hai sản phẩm.
- Chỉ giữ một nguồn dù câu hỏi yêu cầu xác minh độc lập.
- Giữ nhiều nguồn khác nhau nhưng các nguồn đó đều là bản sao của cùng nội dung.

Vì vậy, không nên áp dụng cap máy móc cho mọi loại câu hỏi. Có thể dùng chính sách có điều kiện:

- Với câu hỏi cần một sự kiện đơn lẻ, cap thấp giúp giảm lặp.
- Với câu hỏi tổng hợp nhiều mục của cùng tài liệu, cho phép tăng cap theo tài liệu.
- Với câu hỏi so sánh, phân bổ quota theo từng đối tượng cần so sánh.
- Với câu hỏi kiểm chứng, cần nguồn nội dung độc lập và kiểm tra nguồn có thực sự độc lập không.
- Khi bằng chứng còn thiếu, truy xuất bổ sung hoặc nêu giới hạn thay vì âm thầm nới cap không kiểm soát.

Một cách hữu ích là giữ cả danh sách retrieval thô và danh sách context sau cap. Nếu câu trả lời sai, có thể xác định chunk cần thiết đã không được truy xuất hay đã bị cap loại bỏ.

## 11. Đánh giá hiệu quả của per-source cap

Không thể kết luận cap tốt chỉ vì số nguồn trong context tăng. Cần đánh giá đồng thời mức đa dạng, độ phủ bằng chứng và chất lượng câu trả lời.

### 11.1. Các chỉ số nên theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Max source share | Tỷ lệ chunk lớn nhất đến từ một nguồn |
| Distinct source count | Số nguồn nội dung khác nhau trong tập kết quả |
| Source concentration (HHI) | Mức tập trung phân bố chunk giữa các nguồn |
| Effective source count | Số nguồn hiệu dụng suy ra từ mức tập trung |
| Duplicate rate | Tỷ lệ chunk trùng hoặc gần trùng |
| Evidence coverage | Tỷ lệ khía cạnh cần thiết được hỗ trợ |
| Recall@k / nDCG | Khả năng tìm thấy và xếp hạng bằng chứng |
| Citation diversity | Mức đa dạng nguồn được trích dẫn trong câu trả lời |
| Answer correctness | Độ đúng của câu trả lời cuối cùng |
| Context token count | Số token được đưa vào prompt |
| Latency and cost | Độ trễ và chi phí của retrieval/post-processing/generation |

Có thể tính tỷ trọng nguồn i:

```text
share_i = số chunk của nguồn i / tổng số chunk được chọn
```

Chỉ số Herfindahl–Hirschman Index (HHI) trên phân bố chunk:

```text
HHI = Σ share_i²
Effective source count = 1 / HHI
```

HHI cao biểu thị kết quả tập trung vào ít nguồn. Effective source count là cách diễn giải mức đa dạng hiệu dụng, không phải số nguồn độc lập đã được xác minh. Hai tài liệu sao chép cùng một chính sách vẫn có thể là một nguồn bằng chứng về mặt nội dung.

### 11.2. So sánh các cấu hình cap

Tạo benchmark với cùng tập câu hỏi và các cấu hình:

- Không cap.
- Cap 1 chunk mỗi tài liệu.
- Cap 2 chunk mỗi tài liệu.
- Cap 3 chunk mỗi tài liệu.
- Cap theo tài liệu kết hợp cap theo collection.
- Cap mềm có ngoại lệ cho bằng chứng bổ sung.

Giữ cố định corpus, embedding, retriever, top-k ứng viên, reranker và prompt. Đánh giá theo từng nhóm câu hỏi, đặc biệt là câu hỏi cần nhiều đoạn từ cùng một tài liệu.

Không chỉ so sánh số nguồn. Nếu cap tăng diversity nhưng làm giảm evidence coverage hoặc answer correctness, cấu hình đó không phù hợp. Mục tiêu là giảm sự lặp không cần thiết mà vẫn giữ đủ bằng chứng.

### 11.3. Kiểm tra các trường hợp thất bại

Mỗi trường hợp câu trả lời sai cần xác định:

1. Chunk cần thiết có xuất hiện trong danh sách retrieval thô không?
2. Chunk đó có bị deduplicate nhầm không?
3. Chunk có bị loại vì nguồn đã đạt cap không?
4. Cap áp dụng theo cấp nguồn nào?
5. Có nguồn thay thế nào chứa cùng bằng chứng không?
6. Context sau cap còn đủ điều kiện, ngoại lệ và phạm vi không?
7. Chat model có sử dụng đúng các chunk còn lại không?

Nếu chunk cần thiết bị cap loại, có thể tăng cap cho loại câu hỏi tương ứng, đổi cấp nhóm nguồn hoặc thêm bước truy xuất bổ sung có mục tiêu. Không nên tăng cap toàn cục ngay khi chưa xác định nguyên nhân.

## 12. Quan sát và vận hành

Trong mỗi request, nên ghi nhận metadata đủ để tái hiện quyết định chọn kết quả:

- Số ứng viên trước merge và sau merge.
- Số chunk trùng lặp bị loại.
- Số chunk bị loại theo từng cấp cap.
- Source key và số chunk được giữ của mỗi nguồn.
- Thứ hạng/score trước và sau hợp nhất.
- Số chunk cuối cùng và số token context.
- Lý do vượt cap nếu dùng cap mềm.
- Citation ID và nguồn được đưa vào generation.

Không ghi toàn bộ nội dung tài liệu hoặc dữ liệu nhạy cảm vào log nếu không cần thiết. Có thể dùng ID tài liệu, ID chunk, source key đã bảo vệ và số liệu tổng hợp; giới hạn quyền truy cập và thời gian lưu log theo chính sách của ứng dụng.

Cần theo dõi các xu hướng:

- Một nguồn liên tục chiếm tỷ trọng lớn trong nhiều loại câu hỏi.
- Cap loại bỏ nhiều chunk có relevance cao.
- Tỷ lệ kết quả cuối cùng thấp hơn ngân sách context vì thiếu nguồn khác.
- Tỷ lệ câu trả lời thiếu điều kiện tăng sau khi bật cap.
- Một retriever đóng góp quá nhiều kết quả trong pipeline đa nguồn.
- Chi phí giảm nhưng citation accuracy hoặc evidence coverage cũng giảm.

Khi thay đổi chunk size, overlap, nguồn dữ liệu, top-k hoặc reranker, phân bố nguồn có thể thay đổi. Cần đánh giá lại cap thay vì giữ nguyên một giới hạn được chọn từ corpus cũ.

## 13. Quy trình triển khai

Có thể triển khai theo thứ tự:

1. Xác định cấp nguồn cần giới hạn: tài liệu, collection, hệ thống nguồn hay retriever.
2. Bổ sung source key ổn định vào metadata của từng chunk.
3. Đo phân bố nguồn trong kết quả retrieval hiện tại để xác định vấn đề tập trung.
4. Chọn top-k ứng viên đủ rộng và xác định cách hợp nhất thứ hạng.
5. Deduplicate theo ID và nội dung trước khi áp dụng cap.
6. Áp dụng cap sau bước xếp hạng chung hoặc tại từng nhánh theo mục tiêu.
7. Giữ lại metadata citation và ghi nhận lý do loại chunk.
8. Kiểm tra evidence coverage, recall, source concentration và answer correctness.
9. Điều chỉnh cap theo loại câu hỏi và ngân sách context.
10. Theo dõi tỷ lệ vượt cap, lỗi thiếu bằng chứng và chi phí sau triển khai.

Với pipeline Spring AI, `Document` metadata là nơi thích hợp để lưu định danh tài liệu và nguồn; việc giới hạn số chunk thường được triển khai như một bước hậu xử lý hoặc một phần của retriever tùy chỉnh. Cần đặt bước này sau khi đã có thứ hạng có thể so sánh và trước khi tài liệu được ghép vào prompt. Cap giúp context đa dạng hơn, nhưng chỉ có giá trị khi nguồn được định danh chính xác, bằng chứng được giữ đầy đủ và tác động được kiểm chứng bằng dữ liệu.
