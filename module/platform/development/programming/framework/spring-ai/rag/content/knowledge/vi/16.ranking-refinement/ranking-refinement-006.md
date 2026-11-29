# Cân bằng mức liên quan với sự đa dạng thông tin

Trong ứng dụng Retrieval-Augmented Generation (RAG), một bộ truy xuất có thể trả về nhiều đoạn rất gần với câu hỏi nhưng gần như lặp lại cùng một ý. Nếu đưa tất cả các đoạn đó vào context, mô hình nhận được nhiều bản sao của một loại bằng chứng trong khi những khía cạnh khác của câu hỏi bị bỏ sót. Ngược lại, nếu cố lấy tài liệu từ thật nhiều chủ đề hoặc nguồn khác nhau mà không giữ mức liên quan, context có thể chứa nhiều thông tin nhiễu.

Vì vậy, bước xếp hạng và tinh lọc cần cân bằng hai mục tiêu:

- **Mức liên quan (relevance):** tài liệu có trả lời hoặc hỗ trợ câu hỏi hay không?
- **Mức đa dạng (diversity):** các tài liệu được chọn có bổ sung những góc nhìn, khía cạnh hoặc bằng chứng khác nhau hay chỉ lặp lại nội dung đã có?

Trong Spring AI, có thể đặt logic này sau bước retrieval và reranking bằng một hậu xử lý tài liệu (document post-processing) trước khi dựng context. Một kỹ thuật thường dùng là Maximal Marginal Relevance (MMR). Ngoài MMR, ứng dụng có thể kết hợp giới hạn theo nguồn, phân bổ theo khía cạnh câu hỏi và ngân sách token. Mục tiêu không phải chọn tập tài liệu khác nhau bằng mọi giá, mà là chọn tập bằng chứng vừa liên quan vừa bao phủ đủ thông tin cần thiết.

## Vì sao top K kết quả có thể thiếu đa dạng?

Vector search thường tìm các chunk gần truy vấn theo một phép đo embedding. Nếu một tài liệu chứa nhiều đoạn diễn đạt cùng một chủ đề, các chunk đó có thể chiếm phần lớn top K. Đây không nhất thiết là lỗi của vector store: các đoạn thực sự có thể gần truy vấn nhất theo metric đã chọn. Vấn đề nằm ở chỗ danh sách top K chỉ phản ánh mức phù hợp riêng lẻ của từng đoạn, chưa xét mức đóng góp mới của đoạn đó so với các đoạn đã chọn.

Ví dụ, người dùng hỏi:

> Hãy giải thích cách triển khai xác thực đa yếu tố, các ngoại lệ được phép và cách kiểm tra tuân thủ.

Kết quả retrieval có thể gồm:

| Thứ hạng | Nội dung chunk | Khía cạnh được hỗ trợ |
|---|---|---|
| 1 | Mô tả bật MFA cho tài khoản quản trị | Triển khai |
| 2 | Lặp lại yêu cầu bật MFA cho tài khoản quản trị | Triển khai |
| 3 | Ví dụ cấu hình MFA cho tài khoản quản trị | Triển khai |
| 4 | Ngoại lệ cho tài khoản dịch vụ | Ngoại lệ |
| 5 | Bằng chứng audit và kiểm tra tuân thủ | Kiểm tra |

Nếu chỉ lấy ba kết quả đầu, context chứa nhiều chi tiết triển khai nhưng không có ngoại lệ hay bằng chứng kiểm tra. Mỗi chunk có thể liên quan đến câu hỏi, nhưng tập hợp chưa bao phủ câu hỏi.

Một tình huống khác là nhiều nguồn sao chép cùng một nội dung. Chọn ba URL khác nhau không bảo đảm có ba góc nhìn khác nhau. Ngược lại, hai chunk từ cùng một tài liệu có thể bổ sung cho nhau, chẳng hạn một đoạn nêu quy tắc và đoạn khác nêu ngoại lệ. Vì vậy, đa dạng cần được đánh giá ở mức nội dung và khía cạnh, không chỉ đếm số nguồn.

## Hai mục tiêu cần được xem xét cùng nhau

### Relevance

Relevance cho biết một tài liệu có hữu ích cho truy vấn hiện tại hay không. Nó có thể được ước lượng bằng:

- Similarity score từ vector search.
- Điểm của lexical search hoặc hybrid retrieval.
- Điểm của cross-encoder reranker.
- Nhãn liên quan do con người gán trong tập đánh giá.
- Quy tắc nghiệp vụ như trạng thái phê duyệt, ngày hiệu lực hoặc độ tin cậy của nguồn.

Những điểm này không nhất thiết cùng thang đo. Similarity score không phải xác suất đúng; điểm từ hai retriever khác nhau cũng không nên cộng trực tiếp nếu chưa hiệu chuẩn. Một đoạn có điểm cao vẫn có thể cũ, thiếu điều kiện hoặc chỉ nói về chủ đề gần giống.

### Diversity

Diversity đo mức độ các tài liệu được chọn bổ sung thông tin khác nhau. Có thể xem xét:

- **Đa dạng ngữ nghĩa:** các đoạn nói về những nội dung hoặc ý khác nhau.
- **Độ bao phủ khía cạnh:** mỗi phần quan trọng của câu hỏi có bằng chứng hỗ trợ.
- **Đa dạng nguồn:** kết quả không bị một nguồn chiếm hết khi có nhiều nguồn đáng tin cậy.
- **Đa dạng thời gian/phiên bản:** có thể cần so sánh diễn biến hoặc phiên bản, nhưng phải phân biệt rõ tài liệu còn hiệu lực và tài liệu lịch sử.
- **Đa dạng loại bằng chứng:** quy định, ví dụ triển khai, số liệu, kết quả kiểm thử hoặc hướng dẫn vận hành.

Không nên tối đa hóa tất cả các loại diversity cùng lúc. Nếu người dùng hỏi một câu hỏi hẹp về một API cụ thể, nhiều tài liệu từ cùng một bộ tài liệu kỹ thuật có thể là bằng chứng phù hợp nhất. Nếu người dùng yêu cầu so sánh hoặc phân tích nhiều khía cạnh, độ bao phủ và đa dạng sẽ có giá trị cao hơn.

## Maximal Marginal Relevance (MMR)

MMR chọn lần lượt các tài liệu sao cho mỗi tài liệu vừa liên quan đến truy vấn, vừa ít trùng lặp với những tài liệu đã chọn. Thuật toán không chỉ hỏi “đoạn này có liên quan không?” mà còn hỏi “đoạn này đóng góp thêm điều gì so với tập hiện tại?”.

Một dạng công thức thường dùng:

```math
\operatorname{MMR}(d) =
\lambda \cdot \operatorname{Rel}(d,q)
- (1-\lambda) \cdot
\max_{s \in S}\operatorname{Sim}(d,s)
```

Trong đó:

- \(d\) là tài liệu ứng viên đang xét.
- \(q\) là truy vấn.
- \(S\) là tập tài liệu đã được chọn.
- \(\operatorname{Rel}(d,q)\) là mức liên quan giữa tài liệu và truy vấn.
- \(\operatorname{Sim}(d,s)\) là mức tương đồng giữa tài liệu ứng viên và một tài liệu đã chọn.
- \(\lambda\) là hệ số cân bằng giữa liên quan và đa dạng, thường nằm trong khoảng từ 0 đến 1.

Ở lượt chọn đầu tiên, \(S\) rỗng nên thuật toán thường chọn tài liệu có relevance cao nhất. Ở các lượt tiếp theo, tài liệu bị giảm điểm nếu quá giống với một tài liệu đã có trong tập.

### Hiểu hệ số lambda

| Giá trị lambda | Hành vi | Khi phù hợp |
|---|---|---|
| Gần 1 | Ưu tiên relevance, phạt trùng lặp nhẹ | Câu hỏi hẹp, cần câu trả lời chính xác cho một chủ đề |
| Ở giữa | Cân bằng relevance và mức bổ sung thông tin | Câu hỏi nhiều khía cạnh, cần context bao phủ |
| Gần 0 | Ưu tiên giảm tương đồng giữa các tài liệu | Khám phá nhiều góc nhìn, nhưng phải có ngưỡng relevance tối thiểu |

Không có một giá trị lambda tối ưu cho mọi kho tri thức. Nếu lambda quá thấp, MMR có thể chọn một tài liệu khác biệt nhưng không liên quan. Nếu lambda quá cao, kết quả gần như quay lại xếp hạng thuần relevance và vẫn có thể lặp ý. Cần hiệu chỉnh bằng bộ truy vấn đại diện và xem xét riêng theo loại câu hỏi.

## Chuẩn bị dữ liệu cho MMR

MMR cần hai loại tín hiệu: relevance của ứng viên đối với truy vấn và similarity giữa các ứng viên. Một pipeline thường có thể lấy chúng như sau:

1. Retriever lấy một tập ứng viên rộng hơn số tài liệu cuối cùng cần đưa vào context.
2. Reranker hoặc cơ chế relevance đã hiệu chuẩn xếp hạng ứng viên theo truy vấn.
3. Embedding của ứng viên được dùng để đo độ tương đồng giữa các tài liệu.
4. MMR chọn lần lượt tài liệu theo điểm marginal relevance.
5. Context builder đóng gói nội dung theo ngân sách token và giữ metadata citation.

Sơ đồ:

```mermaid
flowchart TD
    Q["Câu hỏi"] --> R["Retrieve candidate pool"]
    R --> F["Filter ACL, phiên bản và điều kiện hợp lệ"]
    F --> K["Re-rank theo relevance"]
    K --> V["Lấy embedding ứng viên"]
    V --> M["MMR selection"]
    M --> B["Context packing theo token budget"]
    B --> C["Giữ provenance và citation"]
    C --> G["ChatModel"]
```

### Vì sao cần candidate pool rộng hơn?

Nếu retrieval chỉ trả về đúng số lượng tài liệu cuối cùng, bước diversity không có lựa chọn để thay thế các đoạn trùng lặp. Ví dụ cần 5 chunk cuối, có thể lấy 20 hoặc 30 ứng viên ban đầu rồi chọn 5. Các con số chỉ là ví dụ; candidate pool phải được hiệu chỉnh theo quy mô kho, chi phí, độ trễ và recall.

Tăng candidate pool có thể cải thiện khả năng tìm thấy các khía cạnh khác nhau, nhưng cũng làm tăng số tài liệu phải rerank và so sánh. Nên đo xem ứng viên bổ sung từ vị trí sâu hơn có thực sự chứa bằng chứng mới hay chỉ làm tăng nhiễu.

### Chuẩn hóa relevance trước khi kết hợp

MMR cộng relevance với similarity penalty, nên hai tín hiệu cần nằm trên thang đo có ý nghĩa tương thích. Không nên đưa thẳng raw score từ một vector store vào công thức nếu điểm đó có miền giá trị hoặc chiều tốt/xấu khác với similarity giữa embedding.

Một số lựa chọn:

- Dùng điểm reranker đã được chuẩn hóa hoặc hiệu chuẩn.
- Chuyển thứ hạng thành điểm đơn điệu như reciprocal rank để giảm phụ thuộc thang score.
- Chuẩn hóa theo một quy tắc cố định được xác định trên tập đánh giá.
- Dùng relevance gate: loại ứng viên dưới ngưỡng chấp nhận trước khi chạy MMR.

Min-max normalization trên một batch có thể hữu ích nhưng nhạy với outlier và làm điểm thay đổi theo thành phần batch. Nếu dùng, cần ghi rõ cách tính và kiểm thử khi candidate pool thay đổi. Không diễn giải điểm đã chuẩn hóa thành xác suất đúng.

## Triển khai lựa chọn MMR

Spring AI có thể đưa hậu xử lý vào pipeline retrieval thông qua abstraction `DocumentPostProcessor` trong kiến trúc Modular RAG. Logic lựa chọn MMR có thể được cài đặt trong một service riêng rồi gọi từ post-processor. Cách này giữ thuật toán độc lập với vector store và giúp kiểm thử bằng dữ liệu giả lập.

Để minh họa, giả sử mỗi ứng viên đã có:

- `Document` chứa nội dung và metadata nguồn.
- `relevance` nằm trong khoảng chuẩn hóa đã xác định.
- `embedding` của nội dung ứng viên.

Định nghĩa mô hình trung gian:

```java
import org.springframework.ai.document.Document;

public record RankedCandidate(
        Document document,
        double relevance,
        float[] embedding
) {}
```

Hàm cosine similarity:

```java
public final class VectorSimilarity {

    private VectorSimilarity() {}

    public static double cosine(float[] left, float[] right) {
        if (left.length != right.length) {
            throw new IllegalArgumentException("Vector dimensions differ");
        }

        double dot = 0.0;
        double leftNorm = 0.0;
        double rightNorm = 0.0;

        for (int i = 0; i < left.length; i++) {
            dot += left[i] * right[i];
            leftNorm += left[i] * left[i];
            rightNorm += right[i] * right[i];
        }

        if (leftNorm == 0.0 || rightNorm == 0.0) {
            return 0.0;
        }

        return dot / (Math.sqrt(leftNorm) * Math.sqrt(rightNorm));
    }
}
```

Greedy MMR selector:

```java
import java.util.ArrayList;
import java.util.List;

public final class MmrSelector {

    private MmrSelector() {}

    public static List<RankedCandidate> select(
            List<RankedCandidate> candidates,
            int limit,
            double lambda) {

        if (limit <= 0 || candidates.isEmpty()) {
            return List.of();
        }
        if (lambda < 0.0 || lambda > 1.0) {
            throw new IllegalArgumentException("lambda must be in [0, 1]");
        }

        List<RankedCandidate> remaining = new ArrayList<>(candidates);
        List<RankedCandidate> selected = new ArrayList<>();

        while (!remaining.isEmpty() && selected.size() < limit) {
            RankedCandidate best = null;
            double bestScore = Double.NEGATIVE_INFINITY;

            for (RankedCandidate candidate : remaining) {
                double redundancy = 0.0;
                for (RankedCandidate chosen : selected) {
                    double cosine = VectorSimilarity.cosine(
                            candidate.embedding(),
                            chosen.embedding());
                    // Đưa cosine [-1, 1] về [0, 1] để cùng thang với relevance.
                    double normalizedSimilarity = (cosine + 1.0) / 2.0;
                    redundancy = Math.max(redundancy, normalizedSimilarity);
                }

                double mmrScore = lambda * candidate.relevance()
                        - (1.0 - lambda) * redundancy;

                if (mmrScore > bestScore) {
                    bestScore = mmrScore;
                    best = candidate;
                }
            }

            selected.add(best);
            remaining.remove(best);
        }

        return List.copyOf(selected);
    }
}
```

Đây là triển khai greedy tối giản để minh họa công thức. Trong hệ thống thực tế, cần kiểm tra:

- Relevance đã được chuẩn hóa và nằm trong miền phù hợp.
- Embedding của tất cả ứng viên thuộc cùng một không gian và cùng cấu hình.
- Vector không rỗng, cùng số chiều và đã được xử lý trường hợp zero norm.
- Danh sách đầu vào đã loại tài liệu ngoài quyền truy cập hoặc không còn hiệu lực.
- ID và metadata nguồn được giữ nguyên khi trả về `Document`.

Cosine similarity thô có miền từ -1 đến 1. Trong selector minh họa, giá trị này được ánh xạ về [0, 1] trước khi dùng làm mức trùng lặp để cùng thang với relevance đã chuẩn hóa. Đây là một lựa chọn triển khai; nếu dùng cách biến đổi hoặc clipping khác, cần hiệu chỉnh lambda và đánh giá lại.

Đoạn mã cũng tính độ tương đồng giữa ứng viên và từng tài liệu đã chọn ở mỗi vòng. Với candidate pool lớn, có thể cache ma trận similarity hoặc dùng cấu trúc tối ưu để giảm chi phí. Chi phí tính toán greedy cơ bản tăng theo số ứng viên, số tài liệu được chọn và chi phí so sánh vector.

### Tích hợp với DocumentPostProcessor

`DocumentPostProcessor` nhận truy vấn và danh sách `Document`, rồi trả về danh sách đã xử lý. Có thể bọc MMR selector trong một implementation riêng. Vì `Document` thường không mang sẵn embedding vector để mọi backend sử dụng thống nhất, ứng dụng cần có bước tạo hoặc lấy embedding ứng viên. Không nên giả định `Document` trả về từ mọi `VectorStore` đều chứa vector gốc.

Ví dụ khung tích hợp:

```java
DocumentPostProcessor diversityProcessor = (query, documents) -> {
    // 1. Áp dụng kiểm tra quyền và điều kiện hợp lệ trước đó.
    // 2. Tạo relevance score đã chuẩn hóa cho từng Document.
    // 3. Tạo embedding cho nội dung ứng viên bằng đúng embedding space.
    // 4. Tạo RankedCandidate và gọi MmrSelector.select(...).
    // 5. Trả lại Document theo thứ tự đã chọn, giữ nguyên metadata.
    return diversityService.select(query, documents, 8, 0.72);
};
```

`diversityService` là service do ứng dụng định nghĩa; đoạn mã thể hiện điểm tích hợp, không phải bean có sẵn của Spring AI. Trong một pipeline dùng `RetrievalAugmentationAdvisor`, có thể cấu hình post-processor ở bước sau retrieval/joining. Cần kiểm tra chữ ký và builder của đúng phiên bản Spring AI trong dự án.

## Kết hợp MMR với các quy tắc đa dạng khác

MMR tối ưu sự khác biệt nội dung theo embedding. Trong một số bài toán, chỉ số ngữ nghĩa chưa đủ. Có thể kết hợp với quy tắc nghiệp vụ để đảm bảo tập context có độ bao phủ mong muốn.

### Giới hạn số chunk từ một tài liệu

Nếu một tài liệu có nhiều chunk gần như giống nhau, đặt giới hạn số chunk được chọn từ cùng một `sourceId` hoặc `documentId`. Giới hạn này cần linh hoạt: câu hỏi cần đọc một quy trình nhiều bước có thể cần nhiều chunk liền nhau từ cùng tài liệu.

### Phân bổ theo khía cạnh câu hỏi

Với câu hỏi nhiều phần, có thể xác định các facet như triển khai, bảo mật, vận hành, chi phí hoặc đánh giá. Sau đó chọn ít nhất một bằng chứng cho mỗi facet quan trọng, nếu có ứng viên đủ liên quan.

Facet có thể được khai báo từ cấu trúc câu hỏi, rule hoặc một bước phân tích bằng LLM. Nếu dùng LLM, kết quả facet phải được kiểm tra để không bỏ sót điều kiện hoặc tự tạo thêm yêu cầu không có trong câu hỏi.

### Đa dạng theo nguồn

Có thể đặt source cap để tránh một provider chiếm toàn bộ context. Tuy nhiên, không nên ép số lượng nguồn bằng nhau khi chất lượng và độ tin cậy khác nhau. Một nguồn chính thức có thể đáng tin hơn nhiều trang thứ cấp. Hãy áp dụng thứ tự ưu tiên nguồn, trạng thái phê duyệt và ngày hiệu lực trước khi cân bằng số lượng.

### Đa dạng theo thời gian

Với câu hỏi về thay đổi hoặc xu hướng, có thể chọn tài liệu từ nhiều mốc thời gian. Với câu hỏi về chính sách hiện hành, tài liệu hết hiệu lực cần bị loại hoặc đánh dấu lịch sử trước khi đa dạng hóa. Đa dạng thời gian không được làm cho bằng chứng cũ cạnh tranh ngang với quy định hiện hành nếu câu hỏi yêu cầu trạng thái hiện tại.

Một chính sách kết hợp có thể gồm: lọc quyền và hiệu lực, rerank theo relevance, chọn MMR, áp dụng source/facet cap, rồi đóng gói context. Thứ tự và mức ưu tiên cần được kiểm thử trên bộ truy vấn đại diện.

## Ví dụ chọn tập tài liệu cho câu hỏi nhiều khía cạnh

Giả sử candidate pool gồm sáu đoạn:

| Candidate | Relevance chuẩn hóa | Nội dung |
|---|---:|---|
| A | 0.96 | Cách bật MFA cho tài khoản quản trị |
| B | 0.94 | Ví dụ cấu hình MFA tương tự A |
| C | 0.91 | Điều kiện ngoại lệ cho tài khoản dịch vụ |
| D | 0.89 | Quy trình audit xác minh MFA |
| E | 0.87 | Hướng dẫn xử lý khi thiết bị MFA bị mất |
| F | 0.84 | Một đoạn khác lặp lại nội dung A |

Nếu lấy top 3 theo relevance, kết quả là A, B, C. Hai vị trí đầu gần nhau về nội dung. MMR có thể chọn A đầu tiên, sau đó ưu tiên C hoặc D tùy similarity giữa chúng với A. Kết quả cuối có thể bao gồm triển khai, ngoại lệ và audit, phù hợp hơn với câu hỏi ba khía cạnh.

Điều này chỉ xảy ra khi C và D vẫn có relevance đủ cao. Nếu D nói về audit nói chung nhưng không liên quan MFA, một relevance gate cần loại D trước khi MMR. Diversity không được dùng để bù cho relevance thấp.

## Context packing sau khi chọn

Danh sách đã chọn vẫn cần được chuyển thành context trong giới hạn token của mô hình. Số chunk cố định không đảm bảo context vừa ngân sách vì các chunk có độ dài khác nhau.

Một context builder nên:

1. Giữ thứ tự ưu tiên sau rerank/MMR hoặc dùng chính sách sắp xếp có chủ đích.
2. Ước lượng token theo tokenizer phù hợp với model sinh.
3. Dừng hoặc rút gọn khi chạm ngân sách dành cho context.
4. Giữ tiêu đề, nguồn, trang, phiên bản và ID citation.
5. Không cắt mất câu phủ định, điều kiện, đơn vị hoặc phần ngoại lệ.
6. Không làm mất dấu ranh giới giữa các tài liệu khi ghép văn bản.

Nếu một chunk không vừa ngân sách, có thể rút gọn bằng cách chọn đoạn hỗ trợ trực tiếp câu hỏi, nhưng phải giữ nguyên ý nghĩa và nguồn. Khi nén bằng LLM, cần xem nội dung nén là một dẫn xuất của tài liệu gốc và giữ liên kết tới ID nguồn; không coi bản tóm tắt là nguồn độc lập.

## Đánh giá relevance và diversity

Một cấu hình đa dạng hơn chưa chắc tạo câu trả lời tốt hơn. Cần đo cả chất lượng từng tài liệu và chất lượng tập hợp.

| Nhóm đánh giá | Chỉ số/kiểm tra | Điều cần biết |
|---|---|---|
| Relevance | Precision@K, Recall@K | Tập được chọn còn giữ các bằng chứng liên quan không? |
| Ranking | MRR, nDCG | Tài liệu quan trọng có được ưu tiên đúng không? |
| Redundancy | Intra-list similarity, tỷ lệ chunk gần trùng | Tập kết quả có lặp ý quá nhiều không? |
| Coverage | Facet coverage, evidence coverage | Các phần quan trọng của câu hỏi có bằng chứng không? |
| Source diversity | Số nguồn duy nhất, phân bố theo provider | Tập có bị một nguồn chi phối không? |
| Answer quality | Groundedness, citation accuracy, completeness | Câu trả lời có đủ, đúng và truy nguyên được không? |
| Vận hành | Token, latency p50/p95, chi phí | Độ đa dạng có làm tăng chi phí vượt lợi ích không? |

Intra-list similarity thường được tính từ mức tương đồng trung bình hoặc cực đại giữa các cặp tài liệu đã chọn. Giá trị thấp hơn thường biểu thị ít trùng lặp ngữ nghĩa hơn, nhưng không tự chứng minh tập tài liệu có ích. Facet coverage đo số khía cạnh quan trọng có ít nhất một bằng chứng hỗ trợ. Cần có nhãn hoặc tiêu chí đánh giá rõ ràng để xác định facet và relevance.

Nên chạy ablation với các cấu hình:

- Top K theo relevance thuần.
- Relevance reranking rồi giới hạn số lượng.
- MMR với một vài giá trị lambda.
- MMR kết hợp source cap hoặc facet coverage.

Giữ cùng candidate pool, cùng index, cùng retriever và cùng ngân sách context khi so sánh. Nếu thay đổi nhiều yếu tố cùng lúc, khó xác định cải thiện đến từ MMR hay từ cấu hình khác. Phân tích kết quả theo loại câu hỏi: câu hỏi hẹp, câu hỏi nhiều khía cạnh, câu hỏi so sánh, câu hỏi yêu cầu diễn biến thời gian và câu hỏi cần một nguồn có thẩm quyền.

## Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chọn diversity mà không có relevance gate | Context chứa tài liệu khác biệt nhưng không trả lời câu hỏi | Lọc ứng viên không liên quan trước MMR |
| Lambda quá thấp | Mất bằng chứng trực tiếp để đổi lấy khác biệt | Hiệu chỉnh lambda theo loại truy vấn |
| Candidate pool quá hẹp | Không có lựa chọn để thay chunk trùng | Over-fetch có giới hạn và đo recall |
| Dùng raw score không cùng thang | MMR ưu tiên sai do hai tín hiệu lệch miền | Chuẩn hóa hoặc dùng relevance rank đã hiệu chuẩn |
| Dùng embedding khác không gian | Similarity giữa ứng viên không có ý nghĩa | Dùng cùng embedding space đã xác nhận |
| Coi mỗi URL là một góc nhìn khác | Các nguồn sao chép lẫn nhau vẫn lặp nội dung | Đánh giá đa dạng ngữ nghĩa và nguồn gốc |
| Ép mỗi nguồn số chunk bằng nhau | Nguồn kém chất lượng vẫn được đưa vào context | Dùng trust tier và source cap linh hoạt |
| Loại mọi chunk cùng tài liệu | Mất các đoạn bổ sung như quy tắc và ngoại lệ | Giới hạn theo source, không cấm tuyệt đối |
| Không giữ metadata khi chọn lại | Citation và provenance bị mất | Trả lại Document gốc hoặc giữ metadata đầy đủ |
| Chỉ đánh giá độ đa dạng | Tập có thể ít trùng nhưng answer quality giảm | Đo đồng thời relevance, coverage và groundedness |

## Checklist triển khai

- Xác định câu hỏi có cần nhiều khía cạnh hay không trước khi bật diversity selection.
- Lấy candidate pool đủ rộng nhưng có giới hạn về độ trễ và chi phí.
- Áp dụng ACL, trạng thái, phiên bản và điều kiện hợp lệ trước khi chọn.
- Có relevance score đã chuẩn hóa hoặc reranker đáng tin cậy.
- Tính similarity giữa ứng viên trong cùng embedding space.
- Chọn lambda bằng đánh giá thực nghiệm, không dùng một giá trị cho mọi loại câu hỏi.
- Dùng source cap hoặc facet coverage khi bài toán cần, nhưng giữ ngoại lệ cho các đoạn bổ sung từ cùng nguồn.
- Giữ ID, metadata, attribution và citation trong suốt quá trình lựa chọn.
- Đóng gói context theo token budget mà không cắt mất điều kiện quan trọng.
- Đo relevance, redundancy, coverage, answer quality, latency và cost.

Cân bằng mức liên quan với sự đa dạng giúp context chứa nhiều bằng chứng bổ sung thay vì nhiều bản sao của cùng một ý. MMR cung cấp cách chọn tham lam dựa trên relevance và mức trùng lặp, còn source cap và facet coverage bổ sung các quy tắc theo nghiệp vụ. Khi relevance được bảo đảm trước, diversity được hiệu chỉnh bằng dữ liệu và provenance được giữ nguyên, pipeline Spring AI RAG có thể tạo context đầy đủ hơn mà vẫn kiểm soát độ chính xác, citation và chi phí.
