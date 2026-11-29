# Multi-query trả nhiều đoạn trùng và tăng nhiễu ngữ cảnh

Multi-query giúp RAG tìm bằng chứng bằng nhiều cách diễn đạt của cùng một câu hỏi. Một câu hỏi gốc có thể được mở rộng thành các truy vấn về từ đồng nghĩa, thuật ngữ chuyên ngành, nguyên nhân, điều kiện hoặc cách diễn đạt khác. Retriever chạy từng truy vấn rồi hợp nhất kết quả. Cách này tăng khả năng tìm thấy tài liệu liên quan, nhưng cũng dễ trả về cùng một đoạn nhiều lần hoặc nhiều chunk gần như giống nhau.

Nếu ứng dụng nối tất cả kết quả thành một context, prompt có thể chứa nhiều bản lặp của cùng một ý. Những đoạn quan trọng khác bị đẩy khỏi giới hạn token, model chú ý quá mức vào một nguồn, chi phí tăng và câu trả lời có thể trở nên thiên lệch. Vấn đề thường xuất hiện khi số query variant tăng, chunking có overlap lớn hoặc bước hợp nhất không nhận diện được danh tính tài liệu ổn định.

Trong module **SPRING_AI_RAG**, cần chẩn đoán vấn đề ở cả ba lớp: chất lượng query expansion, cách retrieval xếp hạng và cách ứng dụng hợp nhất/chọn context. Tăng `topK` hoặc thêm query variant mà không đo độ đa dạng có thể làm nhiễu nặng hơn.

## Nhận diện triệu chứng

Một câu hỏi về chính sách MFA có thể được mở rộng thành:

- “Điều kiện bật MFA cho tài khoản quản trị là gì?”
- “Quản trị viên cần xác thực đa yếu tố khi nào?”
- “MFA requirement for privileged accounts”
- “Trường hợp miễn MFA cho service account”

Các truy vấn có thể cùng trả về chunk `policy-access-v3#4.2`. Nếu ứng dụng ghép kết quả theo thứ tự nhận được, chunk này có thể xuất hiện bốn lần. Một số chunk khác từ cùng tài liệu cũng có thể chỉ khác vài câu do overlap.

Các dấu hiệu thường gặp:

- Prompt context có nhiều đoạn cùng `documentId`, `chunkId` hoặc cùng source/page.
- Số lượng candidate tăng theo số query variant nhưng số tài liệu duy nhất tăng rất ít.
- Nhiều token được dùng để lặp lại một quy tắc hoặc một đoạn văn.
- Một tài liệu chiếm phần lớn context dù câu hỏi cần bằng chứng từ nhiều nguồn.
- Kết quả cuối có nhiều đoạn tương tự, trong khi một khía cạnh của câu hỏi bị thiếu.
- Latency và chi phí tăng sau khi bật multi-query nhưng chất lượng câu trả lời không tăng tương ứng.

### Phân biệt các loại trùng lặp

Không phải mọi kết quả giống nhau đều có thể loại bỏ bằng cùng một quy tắc.

| Loại | Ví dụ | Cách xử lý ban đầu |
|---|---|---|
| Trùng chính xác | Cùng `Document.id` xuất hiện từ nhiều query | Gộp thành một kết quả, giữ thông tin query nào tìm thấy |
| Trùng định danh nguồn | Cùng `sourceId`, version, chunk/page nhưng ID index khác nhau | Dùng khóa nguồn ổn định để nhận diện |
| Trùng nội dung sau chuẩn hóa | Nội dung giống nhau, khác khoảng trắng hoặc định dạng | So sánh fingerprint sau chuẩn hóa |
| Chunk chồng lấn | Hai chunk kề nhau lặp phần lớn câu văn do overlap | Giữ đoạn bổ sung hoặc gom theo parent/source |
| Gần trùng ngữ nghĩa | Hai đoạn diễn đạt lại cùng một ý | Dùng near-duplicate detection có ngưỡng và ràng buộc |
| Bằng chứng độc lập cùng kết luận | Hai tài liệu khác nguồn xác nhận cùng một quy tắc | Thường giữ cả hai nếu độ tin cậy hoặc tính độc lập có giá trị |

Đặc biệt, hai tài liệu cùng nói “MFA bắt buộc” có thể là bằng chứng độc lập từ chính sách và hướng dẫn kiểm toán. Loại một trong hai có thể làm giảm khả năng kiểm chứng. Mục tiêu là giảm lặp vô ích, không xóa mất sự corroboration từ các nguồn có thẩm quyền.

## Đo mức trùng lặp trước khi sửa

Trước tiên, ghi lại kết quả từng query variant thay vì chỉ log danh sách đã hợp nhất. Với mỗi request, lưu các trường không nhạy cảm:

- ID của query gốc và query variant.
- Số candidate mỗi variant trả về.
- `Document.id`, `sourceId`, version, chunk/section và rank.
- Điểm similarity nếu retriever cung cấp.
- Số ID duy nhất sau hợp nhất.
- Số nguồn duy nhất và số chunk duy nhất.
- Số token context trước/sau deduplication.
- Số bằng chứng bắt buộc được bao phủ sau khi chọn context.
- Thời gian expansion, retrieval, fusion, reranking và context assembly.

Không ghi raw query hoặc nội dung tài liệu vào log nếu chúng có thể chứa PII, bí mật hoặc dữ liệu nội bộ. Dùng trace ID, query ID giả lập, document ID đã được phép và số liệu tổng hợp.

### Duplicate ratio và unique evidence ratio

Giả sử có \(M\) query variant, mỗi variant trả một danh sách candidate. Gọi \(C\) là tổng số lượt xuất hiện của candidate và \(U\) là số identity duy nhất:

\[
\text{Duplicate Ratio} = \frac{C-U}{C}
\]

Khi \(C=0\), báo chỉ số là không có dữ liệu thay vì chia cho 0.

\[
\text{Unique Result Ratio} = \frac{U}{C}
\]

Ví dụ 4 query variant trả tổng cộng 32 lượt candidate nhưng chỉ có 12 document identity khác nhau:

- Duplicate ratio = \((32-12)/32 = 0{,}625\), tức 62,5%.
- Unique result ratio = \(12/32 = 0{,}375\), tức 37,5%.

Hai chỉ số này đo sự lặp theo identity. Chúng chưa cho biết 12 tài liệu đó có hữu ích hay không; cần kết hợp relevance, evidence coverage và chất lượng câu trả lời.

### Đo mức tập trung vào một nguồn

Có thể thống kê tỷ lệ candidate hoặc token context đến từ từng `sourceId`. Nếu một nguồn chiếm gần hết context, hãy kiểm tra xem đó là do nguồn này thực sự là tài liệu chuẩn hay do các query variant cùng tìm một đoạn.

Một chỉ số đơn giản:

\[
\text{Source Share}(s)=
\frac{\text{số kết quả được chọn từ nguồn }s}
{\text{tổng số kết quả được chọn}}
\]

Source share cao không tự động là lỗi. Nếu một chính sách chính thức là nguồn duy nhất có thẩm quyền, tỷ lệ cao có thể hợp lý. Cần đối chiếu với yêu cầu bằng chứng của truy vấn.

## Các nguyên nhân thường gặp

### Query expansion tạo các biến thể quá giống nhau

Nếu LLM tạo năm câu chỉ khác cách đảo từ, retriever thực hiện năm lần tìm gần như cùng một không gian. Nên yêu cầu mỗi variant đại diện cho một góc tìm kiếm cụ thể, chẳng hạn điều kiện, ngoại lệ, quy trình hoặc thuật ngữ thay thế. Loại các variant trùng với câu hỏi gốc hoặc trùng lẫn nhau trước khi gọi retriever.

Không cần cố định số lượng query variant lớn. Với câu hỏi đơn giản, một query gốc có thể đủ. Với câu hỏi nhiều khía cạnh, có thể tạo một số ít variant có mục đích rõ ràng. Số lượng nên được điều chỉnh theo lợi ích biên đo được.

### Overlap khi chia chunk quá lớn

Chunking overlap giúp giữ ngữ cảnh ở ranh giới, nhưng nhiều chunk liên tiếp có thể chứa phần văn bản giống nhau. Khi nhiều query tìm thấy các chunk kề nhau, context lặp tăng nhanh. Kiểm tra `chunkSize`, `overlap`, parent ID và cách parser cắt tiêu đề/bảng trước khi thay đổi retrieval.

Không giảm overlap một cách máy móc. Nếu giảm quá nhiều, câu trả lời có thể mất điều kiện hoặc phần giải thích nằm ở chunk liền kề. Đo cả duplicate ratio và evidence coverage sau khi thay chunking.

### Document identity không ổn định

Nếu mỗi lần ingest tạo ID mới, cùng một chunk có thể xuất hiện như hai tài liệu khác nhau. Tương tự, adapter có thể trả ID nội bộ khác nhau cho bản sao từ cùng nguồn. Cần lưu identity ổn định từ source, version và chunk locator.

### Nối danh sách thay vì hợp nhất

Một lỗi phổ biến là:

~~~java
List<Document> contextDocuments = new ArrayList<>();
for (String query : expandedQueries) {
    contextDocuments.addAll(retriever.retrieve(new Query(query)));
}
~~~

Đoạn mã này nối nguyên danh sách. Nó không loại duplicate, không giữ rank provenance và không giới hạn số tài liệu toàn cục. Khi có \(M\) query variant và mỗi truy vấn lấy \(K\) kết quả, candidate pool có thể lên tới \(M \times K\).

### Hợp nhất theo score không phù hợp

Điểm similarity từ các query khác nhau không nhất thiết phản ánh cùng một thang đo, đặc biệt khi dùng nhiều retriever, filter hoặc index. Sắp xếp tất cả kết quả chỉ bằng score rồi cắt top K có thể thiên lệch về query tạo score lớn hơn. Dùng rank fusion như Reciprocal Rank Fusion (RRF) là lựa chọn thường hữu ích khi cần kết hợp thứ hạng từ nhiều danh sách.

### Filter và quyền truy cập không nhất quán

Nếu các query variant không áp dụng cùng tenant, ACL, language hoặc time filter, tập kết quả có thể lẫn tài liệu ngoài phạm vi. Deduplication không phải cơ chế phân quyền. Mỗi lần retrieval phải chạy trong cùng security context và filter được xác thực phía máy chủ.

## Quy trình xử lý đề xuất

Pipeline hợp nhất có thể tổ chức như sau:

~~~mermaid
flowchart TD
    Q["Câu hỏi gốc"] --> E["Sinh query variants có mục đích"]
    E --> V["Loại variant trùng"]
    V --> R["Retrieve riêng từng variant"]
    R --> I["Gắn query ID, rank và source identity"]
    I --> D["Gộp duplicate chính xác"]
    D --> F["Rank fusion (RRF)"]
    F --> N["Near-duplicate / sibling chunk handling"]
    N --> X["Rerank tập hợp"]
    X --> S["Diversify và áp dụng context budget"]
    S --> C["Context có provenance"]
    C --> A["Answer generation"]
~~~

Thứ tự chi tiết có thể thay đổi tùy backend. Điểm quan trọng là giữ provenance từng candidate, hợp nhất trước khi tạo context, rồi xếp hạng/chọn tập cuối trong một ngân sách toàn cục.

### Bước 1: Kiểm tra chất lượng query variant

Giữ query gốc làm một nhánh retrieval. Các variant bổ sung phải mở rộng phạm vi tìm kiếm theo mục tiêu cụ thể. Loại các variant rỗng, quá dài, trùng nguyên văn hoặc chỉ khác dấu câu/whitespace.

Nên lưu `variantType` như `synonym`, `procedure`, `exception`, `terminology` hoặc `subquestion`. Khi phân tích, có thể biết loại variant nào tạo ra bằng chứng mới. Không để LLM tự đưa filter ACL hoặc tenant vào query text; filter phải được truyền bằng cấu hình đáng tin cậy.

### Bước 2: Giữ identity và provenance

Mỗi candidate cần giữ:

- Document identity ổn định.
- Query variant đã tìm thấy nó.
- Rank trong danh sách của variant.
- Source, version và chunk locator.
- Điểm retriever nếu có, nhưng không dùng score khác thang như thể tương đương.

Identity nên phản ánh một đơn vị bằng chứng trong một phiên bản nguồn cụ thể. Một khóa có thể là `tenantId + sourceId + version + chunkId`. Nếu `Document.id` đã duy nhất và ổn định trên các lần ingest, có thể dùng ID đó. Không gộp hai phiên bản tài liệu khác nhau chỉ vì chúng cùng `sourceId`.

Nếu không có identity đáng tin cậy, giữ candidate riêng và phát cảnh báo metadata thiếu. Không hash text một cách mù quáng để thay thế ID vì hai nguồn độc lập có thể trích dẫn cùng một câu.

### Bước 3: Gộp duplicate chính xác

Khi cùng một identity xuất hiện từ nhiều query variant, chỉ giữ một bản trong candidate list đã hợp nhất. Lưu tập `matchedQueryIds` và các rank để biết nó được tìm thấy bởi bao nhiêu nhánh.

Không chỉ giữ bản đầu tiên rồi bỏ thông tin còn lại. Một tài liệu được nhiều truy vấn độc lập tìm thấy có thể là tín hiệu relevance hữu ích. Có thể dùng số lần xuất hiện làm tín hiệu phụ, nhưng cần giới hạn để một tài liệu không thắng chỉ vì có nhiều query paraphrase giống nhau.

### Bước 4: Rank fusion

RRF kết hợp thứ hạng từ nhiều danh sách mà không cần so sánh trực tiếp điểm similarity. Với document \(d\):

\[
\operatorname{RRF}(d)=
\sum_{q \in Q_d}\frac{w_q}{k+\operatorname{rank}_q(d)}
\]

Trong đó:

- \(Q_d\) là các query variant đã tìm thấy \(d\).
- \(\operatorname{rank}_q(d)\) là thứ hạng của \(d\) trong danh sách truy xuất cho query \(q\), bắt đầu từ 1.
- \(w_q\) là trọng số của query; có thể cho query gốc trọng số cao hơn nếu cần.
- \(k\) là hằng số làm giảm chênh lệch giữa các rank đầu.

RRF không đảm bảo kết quả tốt nếu query variants kém chất lượng. Nó chỉ giúp kết hợp rank ổn định hơn khi score không cùng thang đo. Cần đánh giá nhiều giá trị \(k\), trọng số query gốc và candidate depth trên tập test.

### Bước 5: Xử lý chunk gần trùng

Sau exact deduplication, kiểm tra các chunk gần trùng:

- Cùng parent document, cùng version và locator liền kề: cân nhắc gộp hoặc chọn đoạn bổ sung.
- Nội dung giống nhau sau chuẩn hóa: cân nhắc fingerprint để nhận diện bản sao.
- Gần trùng ngữ nghĩa: dùng similarity của nội dung hoặc MinHash/SimHash, nhưng chỉ gộp khi cùng ngữ cảnh nguồn và không mất điều kiện quan trọng.
- Khác nguồn hoặc khác phiên bản: giữ riêng nếu chúng có giá trị đối chiếu.

Một ngưỡng cosine similarity cao không đủ để gộp mọi đoạn. Hai đoạn có thể giống chủ đề nhưng một đoạn nêu quy tắc chung, đoạn kia nêu ngoại lệ. Trước khi loại, cần xem mức overlap và phần thông tin bổ sung.

### Bước 6: Rerank và đa dạng hóa

Sau khi hợp nhất, reranker có thể đánh giá candidate trong tương quan với câu hỏi gốc. Tiếp theo, chọn context có cân bằng giữa relevance, diversity và source authority.

Cách chọn có thể gồm:

- Giới hạn số chunk tối đa từ một source hoặc parent.
- Giữ ít nhất một đoạn cho mỗi subquestion/evidence requirement quan trọng.
- Dùng Maximum Marginal Relevance (MMR) để cân bằng relevance và novelty.
- Giữ các nguồn độc lập khi chúng xác nhận một kết luận quan trọng.
- Áp dụng token budget toàn cục sau khi đã hợp nhất.

Không đặt giới hạn một chunk trên mỗi tài liệu trong mọi trường hợp. Câu hỏi quy trình hoặc multi-hop có thể cần nhiều đoạn từ cùng một tài liệu. Giới hạn phải dựa trên mức độ bao phủ bằng chứng.

## Ví dụ Java với Spring AI

Các ví dụ sau dùng `Document`, `Query` và `DocumentRetriever` của Spring AI. Các lớp điều phối, query variant, identity và fusion là logic ứng dụng, có thể đặt quanh retriever hiện có. Cách cấu hình query expander cụ thể phụ thuộc phiên bản Spring AI và thành phần expansion mà dự án sử dụng.

### Mô hình query variant và candidate

~~~java
import java.util.List;

public record QueryVariant(
        String id,
        String text,
        String type,
        double weight
) {}

public record RankedHit(
        String variantId,
        int rank,
        org.springframework.ai.document.Document document
) {}

public record QueryRetrievalResult(
        QueryVariant variant,
        List<RankedHit> hits
) {}
~~~

`id` cần ổn định trong phạm vi một request. `type` giúp phân tích nhánh query nào mang lại bằng chứng mới. `weight` có thể đặt cao hơn cho câu hỏi gốc; không lấy trọng số từ nội dung do model sinh ra nếu chưa qua policy của ứng dụng.

### Retrieve riêng từng variant và giữ rank

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.DocumentRetriever;
import org.springframework.ai.document.Document;

public class MultiQueryExecutor {

    private final DocumentRetriever retriever;

    public MultiQueryExecutor(DocumentRetriever retriever) {
        this.retriever = retriever;
    }

    public List<QueryRetrievalResult> retrieve(
            List<QueryVariant> variants,
            int topKPerVariant) {

        List<QueryRetrievalResult> results = new ArrayList<>();

        for (QueryVariant variant : variants) {
            List<Document> documents =
                    retriever.retrieve(new Query(variant.text()));
            List<RankedHit> hits = new ArrayList<>();

            int rank = 1;
            for (Document document : documents.stream()
                    .limit(topKPerVariant)
                    .toList()) {
                hits.add(new RankedHit(variant.id(), rank++, document));
            }

            results.add(new QueryRetrievalResult(variant, hits));
        }

        return results;
    }
}
~~~

Đoạn mã giả định mỗi lần `retrieve` dùng cùng security context và filter đã cấu hình trong retriever. Nếu tenant hoặc ACL filter được truyền theo request, hãy dùng một abstraction nhận filter đã xác thực và bảo đảm filter giống nhau cho mọi variant. Không để query expansion thay đổi quyền truy cập.

### Tạo document identity

Metadata cần được chuẩn hóa khi ingest. Ví dụ một document có `tenantId`, `sourceId`, `version` và `chunkId`:

~~~java
import java.util.Map;
import org.springframework.ai.document.Document;

public final class DocumentIdentity {

    private DocumentIdentity() {}

    public static String of(Document document) {
        Map<String, Object> metadata = document.getMetadata();

        String tenantId = value(metadata, "tenantId");
        String sourceId = value(metadata, "sourceId");
        String version = value(metadata, "version");
        String chunkId = value(metadata, "chunkId");

        if (sourceId != null && version != null && chunkId != null) {
            return String.join("|",
                    tenantId == null ? "" : tenantId,
                    sourceId,
                    version,
                    chunkId);
        }

        String documentId = document.getId();
        if (documentId != null && !documentId.isBlank()) {
            return String.join("|",
                    tenantId == null ? "" : tenantId,
                    documentId);
        }

        return null;
    }

    private static String value(
            Map<String, Object> metadata,
            String key) {
        Object value = metadata.get(key);
        return value == null ? null : value.toString();
    }
}
~~~

Nếu `sourceId` có thể thay đổi khi di chuyển tài liệu, cần dùng ID nguồn bất biến do ingestion quản lý. Nếu một source chứa nhiều phiên bản, phải giữ `version` trong identity để truy vấn lịch sử không bị gộp nhầm với bản hiện hành. Với dữ liệu thiếu identity, không gộp tự động.

### Gộp kết quả trùng chính xác

Ví dụ dưới đây gộp cùng identity và lưu query variant đã tìm thấy tài liệu:

~~~java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.ai.document.Document;

public record MergedHit(
        String identity,
        Document document,
        int bestRank,
        int appearances,
        Set<String> matchedQueryIds
) {}

public final class ExactDeduplicator {

    private ExactDeduplicator() {}

    public static List<MergedHit> merge(
            List<QueryRetrievalResult> results) {

        Map<String, MutableHit> merged = new LinkedHashMap<>();
        int unkeyedSequence = 0;

        for (QueryRetrievalResult result : results) {
            for (RankedHit hit : result.hits()) {
                String identity = DocumentIdentity.of(hit.document());

                // Không có khóa ổn định thì giữ candidate riêng.
                if (identity == null) {
                    identity = "unkeyed:" + result.variant().id()
                            + ":" + (++unkeyedSequence);
                }

                MutableHit current = merged.get(identity);
                if (current == null) {
                    current = new MutableHit(
                            identity, hit.document(), hit.rank());
                    merged.put(identity, current);
                }

                current.add(hit.variantId(), hit.rank());
            }
        }

        List<MergedHit> output = new ArrayList<>();
        for (MutableHit hit : merged.values()) {
            output.add(hit.toRecord());
        }
        return output;
    }

    private static final class MutableHit {
        private final String identity;
        private final Document document;
        private int bestRank;
        private int appearances;
        private final Set<String> queryIds = new LinkedHashSet<>();

        private MutableHit(
                String identity,
                Document document,
                int firstRank) {
            this.identity = identity;
            this.document = document;
            this.bestRank = firstRank;
        }

        private void add(String queryId, int rank) {
            appearances++;
            bestRank = Math.min(bestRank, rank);
            queryIds.add(queryId);
        }

        private MergedHit toRecord() {
            return new MergedHit(
                    identity,
                    document,
                    bestRank,
                    appearances,
                    Set.copyOf(queryIds));
        }
    }
}
~~~

Đây là exact deduplication theo identity. `appearances` là số lần document xuất hiện trong các danh sách; `matchedQueryIds` là số nhánh query duy nhất đã tìm thấy nó. Hai số này khác nhau nếu một variant trả duplicate nội bộ. Trong production, nên loại duplicate nội bộ của từng danh sách trước hoặc giữ cả hai thống kê để phát hiện lỗi adapter.

### Hợp nhất thứ hạng bằng RRF

RRF dùng rank thay vì cộng trực tiếp similarity score:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.ai.document.Document;

public record FusedHit(
        String identity,
        Document document,
        double rrfScore,
        Set<String> matchedQueryIds
) {}

public final class ReciprocalRankFusion {

    private ReciprocalRankFusion() {}

    public static List<FusedHit> fuse(
            List<QueryRetrievalResult> results,
            int rrfConstant) {

        if (rrfConstant <= 0) {
            throw new IllegalArgumentException(
                    "RRF constant must be greater than zero");
        }

        Map<String, FusionAccumulator> accumulators = new HashMap<>();
        int unkeyedSequence = 0;

        for (QueryRetrievalResult result : results) {
            Set<String> seenInVariant = new LinkedHashSet<>();

            for (RankedHit hit : result.hits()) {
                String identity = DocumentIdentity.of(hit.document());
                if (identity == null) {
                    identity = "unkeyed:" + result.variant().id()
                            + ":" + (++unkeyedSequence);
                }

                // Một document chỉ đóng góp một rank trong mỗi variant.
                if (!seenInVariant.add(identity)) {
                    continue;
                }

                FusionAccumulator accumulator = accumulators.computeIfAbsent(
                        identity,
                        key -> new FusionAccumulator(hit.document()));

                double contribution = result.variant().weight()
                        / (rrfConstant + hit.rank());
                accumulator.add(
                        contribution,
                        result.variant().id());
            }
        }

        List<FusedHit> output = new ArrayList<>();
        accumulators.forEach((identity, value) ->
                output.add(new FusedHit(
                        identity,
                        value.document,
                        value.score,
                        Set.copyOf(value.queryIds))));

        output.sort(Comparator.comparingDouble(FusedHit::rrfScore)
                .reversed());
        return output;
    }

    private static final class FusionAccumulator {
        private final Document document;
        private double score;
        private final Set<String> queryIds = new LinkedHashSet<>();

        private FusionAccumulator(Document document) {
            this.document = document;
        }

        private void add(double contribution, String queryId) {
            score += contribution;
            queryIds.add(queryId);
        }
    }
}
~~~

Để dùng trọng số query gốc cao hơn, đặt `weight` của variant gốc lớn hơn 1 và giữ các variant khác ở trọng số đã chọn. Hãy kiểm tra thứ hạng trên tập evaluation. RRF score là điểm fusion nội bộ, không phải xác suất relevance và không nên so sánh trực tiếp giữa các lần chạy có cấu hình khác nhau.

## Near-duplicate và chunk overlap

Exact deduplication không loại được hai chunk khác ID nhưng lặp phần lớn nội dung. Có thể triển khai theo nhiều mức:

### Fingerprint nội dung sau chuẩn hóa

Chuẩn hóa khoảng trắng, ký tự xuống dòng và định dạng không mang ý nghĩa rồi tính hash để nhận diện bản sao gần như y hệt. Không xóa dấu tiếng Việt, số, ngày tháng hoặc ký hiệu kỹ thuật một cách tùy tiện; những thay đổi đó có thể làm hai đoạn khác nghĩa trở thành giống nhau.

Fingerprint nên được tính trong ingestion và lưu cùng version. Khi hai chunk có cùng fingerprint, có thể xem xét giữ một bản và lưu liên kết tới các source attribution nếu chúng thực sự là bản sao.

### Đo overlap của chunk

Với hai chunk từ cùng parent document và cùng version, có thể so sánh token shingles hoặc câu chung để ước lượng phần trùng. Nếu phần lớn nội dung giống nhau và một chunk chỉ thêm vài câu ở cuối, chọn chunk bao phủ phần thông tin cần thiết hơn hoặc ghép đoạn theo parent với giới hạn token.

Không gộp qua ranh giới version. Một chính sách sửa một từ “phải” thành “có thể” là thay đổi quan trọng dù phần lớn nội dung còn lại giống hệt.

### Near-duplicate theo ngữ nghĩa

Embedding similarity có thể phát hiện các đoạn diễn đạt khác nhau nhưng cùng ý. Tuy nhiên, ngưỡng quá thấp sẽ gộp nhầm điều kiện, ngoại lệ hoặc kết luận trái ngược. Chỉ dùng như tín hiệu kết hợp:

- Cùng tenant, nguồn hoặc nhóm tài liệu có quan hệ rõ.
- Cùng phiên bản hoặc khoảng hiệu lực tương thích.
- Similarity vượt ngưỡng được đánh giá trên dữ liệu thực.
- Có kiểm tra phần thông tin bổ sung trước khi loại.

Nếu hai nguồn độc lập xác nhận cùng một yêu cầu, giữ provenance của cả hai hoặc biểu diễn chúng thành một evidence item có nhiều citation. Không âm thầm xóa nguồn thứ hai.

## Chọn context có đa dạng và nằm trong token budget

Sau khi deduplicate và fusion, ứng dụng vẫn cần chọn một tập context phù hợp. Candidate pool có thể còn nhiều đoạn liên quan nhưng vượt giới hạn token. Chọn top K đơn thuần theo score dễ khiến nhiều đoạn cùng nguồn chiếm hết ngân sách.

Một chiến lược thực tế:

1. Bảo đảm các evidence requirement quan trọng có ít nhất một candidate.
2. Chọn tài liệu có relevance cao.
3. Phạt candidate quá giống nội dung đã chọn.
4. Giới hạn số chunk từ cùng parent/source nếu không làm mất bằng chứng.
5. Tính token budget trên nội dung thực tế sau sanitize và thêm citation metadata.
6. Dừng khi hết ngân sách hoặc không còn candidate có giá trị biên đủ lớn.

MMR là một cách xếp hạng tham khảo:

\[
\operatorname{MMR}(d)=
\lambda\,\operatorname{Rel}(d,q)
-(1-\lambda)\max_{s \in S}\operatorname{Sim}(d,s)
\]

Trong đó \(S\) là tập đã chọn, \(\operatorname{Rel}\) đo mức liên quan với câu hỏi, \(\operatorname{Sim}\) đo độ giống với các đoạn đã chọn và \(\lambda\) điều chỉnh giữa relevance và diversity. MMR không thay thế ACL, freshness filter hoặc evidence coverage.

### Ví dụ chọn giới hạn theo nguồn

Giả sử context budget cho phép 6 chunk. Candidate sau fusion có:

| Candidate | Nguồn | Relevance | Vai trò |
|---|---|---:|---|
| A | Policy v3 | 0,96 | Quy tắc chính |
| B | Policy v3 | 0,94 | Lặp phần lớn A |
| C | Policy v3 | 0,91 | Ngoại lệ |
| D | Audit guide v2 | 0,88 | Cách kiểm tra tuân thủ |
| E | Runbook v1 | 0,84 | Quy trình xử lý |
| F | Policy v3 | 0,82 | Lặp B |
| G | FAQ | 0,79 | Ví dụ diễn giải |

Nếu chỉ lấy top 6, Policy v3 chiếm 4/6 vị trí. Nếu B và F lặp A, context có thể giữ A, C, D, E và G; chỗ còn lại dùng cho bằng chứng bổ sung tốt nhất. Quyết định này cần xét câu hỏi: nếu chỉ hỏi quy tắc và ngoại lệ, C có giá trị; nếu hỏi quy trình audit, D và E cũng bắt buộc.

## Kiểm thử để tránh tái phát

Tạo fixture có cùng document được trả về từ nhiều query variant, chunk overlap, hai phiên bản cùng source và hai nguồn độc lập có nội dung tương tự.

| Test case | Đầu vào | Kết quả cần xác nhận |
|---|---|---|
| Cùng ID qua nhiều variant | Một document xuất hiện trong 3 danh sách | Context cuối chỉ có một bản; query provenance gồm cả 3 variant |
| Duplicate nội bộ một variant | Cùng ID lặp trong một danh sách | Chỉ đóng góp một rank cho variant đó |
| Khác version | Cùng source/chunk nhưng version khác | Không bị gộp thành một evidence |
| Không có stable ID | Document thiếu ID và source metadata | Giữ candidate riêng, không gộp nhầm |
| Chunk overlap | Hai chunk cùng parent, overlap lớn | Quy tắc near-duplicate giữ phần thông tin bổ sung |
| Nguồn độc lập | Hai nguồn xác nhận cùng kết luận | Citation/provenance của cả hai vẫn còn |
| ACL/tenant | Variant truy vấn với cùng filter đã xác thực | Không có document ngoài tenant trong candidate hoặc context |
| Query variant rỗng/trùng | Expansion trả query lặp | Loại trước retrieval, giảm số lần gọi |
| Candidate vượt budget | Nhiều đoạn có token count lớn | Context không vượt ngân sách và giữ evidence bắt buộc |
| Không có kết quả | Tất cả retriever trả danh sách rỗng | Trả trạng thái thiếu bằng chứng, không tạo context giả |

### Ví dụ kiểm thử exact deduplication

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;

class ExactDeduplicatorTest {

    @Test
    void shouldMergeSameDocumentFoundByDifferentVariants() {
        Document policy = new Document(
                "doc-42",
                "MFA bắt buộc cho tài khoản quản trị.",
                Map.of(
                        "tenantId", "tenant-a",
                        "sourceId", "access-policy",
                        "version", "v3",
                        "chunkId", "4.2"));

        QueryVariant original =
                new QueryVariant("q0", "MFA cho admin", "original", 1.5);
        QueryVariant synonym =
                new QueryVariant("q1", "Xác thực đa yếu tố", "synonym", 1.0);

        List<QueryRetrievalResult> input = List.of(
                new QueryRetrievalResult(original,
                        List.of(new RankedHit("q0", 1, policy))),
                new QueryRetrievalResult(synonym,
                        List.of(new RankedHit("q1", 2, policy))));

        List<MergedHit> actual = ExactDeduplicator.merge(input);

        assertThat(actual).hasSize(1);
        assertThat(actual.get(0).appearances()).isEqualTo(2);
        assertThat(actual.get(0).matchedQueryIds())
                .containsExactlyInAnyOrder("q0", "q1");
        assertThat(actual.get(0).bestRank()).isEqualTo(1);
    }
}
~~~

Test này chứng minh cùng một identity chỉ tạo một `MergedHit`, nhưng vẫn giữ số lần xuất hiện và query provenance. Cần thêm test xác nhận hai version khác nhau tạo hai identity khác nhau.

### Theo dõi regression

Trên tập evaluation, theo dõi trước và sau khi sửa:

- Recall@K, MRR và nDCG.
- Evidence coverage cho câu hỏi nhiều khía cạnh.
- Duplicate ratio và unique result ratio.
- Source diversity và tỷ lệ context từ một source.
- Context token count và tỷ lệ token lặp.
- Answer correctness, groundedness và citation accuracy.
- Latency, số model call và chi phí.

Không chỉ tối ưu duplicate ratio. Nếu loại quá mạnh, số chunk giảm nhưng Recall và evidence coverage cũng giảm. Chọn cấu hình dựa trên chất lượng câu trả lời cùng độ đa dạng và chi phí.

## Cách chẩn đoán theo dấu hiệu

| Dấu hiệu trong trace | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Variant nào cũng trả cùng top documents | Query variants quá giống hoặc retriever ít phân biệt | Cải thiện variant theo khía cạnh và đo marginal gain |
| Một document lặp với cùng ID | Chưa exact-deduplicate | Gộp theo identity và giữ query provenance |
| Cùng nội dung nhưng ID khác | Ingestion sinh ID không ổn định hoặc có bản sao | Chuẩn hóa source/version/chunk identity |
| Các chunk liền kề lặp nhiều câu | Overlap lớn hoặc chunk boundary không phù hợp | Kiểm tra chunk size/overlap và xử lý sibling chunks |
| Top results thiên về một query | Nối danh sách hoặc score fusion lệch | Dùng RRF hoặc fusion đã đánh giá |
| Một source chiếm gần hết context | Chưa có diversity/source cap hoặc source thực sự là chuẩn | Kiểm tra relevance, authority và evidence requirement |
| Context giảm nhưng answer quality cũng giảm | Deduplication quá mạnh | Giữ ngoại lệ, version và nguồn độc lập |
| Candidate chứa tài liệu tenant khác | Filter không nhất quán hoặc identity chỉ dùng ID cục bộ | Sửa ACL/filter trước retrieval và kiểm tra backend |
| Token budget vượt sau khi merge | Chỉ giới hạn K cho từng variant | Áp dụng giới hạn toàn cục sau fusion |
| Latency tăng theo số variant | Retrieval chạy nhiều lần hoặc gọi tuần tự | Giới hạn variants, chạy song song có bounded concurrency |

Nếu chạy retrieval song song, đặt giới hạn concurrency và timeout cho từng nhánh. Không tạo số lượng task không giới hạn từ đầu ra LLM. Khi một nhánh thất bại, ghi nhận partial failure và quyết định có thể tiếp tục với các nhánh còn lại theo SLA hay phải báo lỗi.

## Các lỗi khắc phục thường gặp

| Cách sửa sai | Vì sao gây hại | Cách làm phù hợp |
|---|---|---|
| Giảm topK của mọi query ngay lập tức | Có thể mất bằng chứng cần thiết cho từng khía cạnh | Đo per-query recall rồi giới hạn candidate pool toàn cục |
| Chỉ giữ document xuất hiện nhiều lần nhất | Có thể thiên lệch do variant paraphrase | Dùng rank fusion và trọng số variant có kiểm soát |
| Gộp mọi đoạn có cosine similarity cao | Có thể xóa ngoại lệ hoặc điều kiện quan trọng | Kết hợp similarity với source/version và phần thông tin bổ sung |
| Gộp theo sourceId mà bỏ version | Làm mất khả năng truy vấn lịch sử | Dùng identity có version và locator |
| Loại nguồn thứ hai vì cùng kết luận | Mất bằng chứng độc lập và citation | Giữ nhiều provenance khi nguồn có giá trị |
| Dùng score từ nhiều query như cùng thang | Thứ hạng bị chi phối bởi scale khác nhau | Dùng rank fusion hoặc chuẩn hóa có kiểm chứng |
| Chỉ dedupe ở bước dựng prompt | Candidate metrics và reranking vẫn bị nhiễu | Hợp nhất trước rerank, sau đó chọn context |
| Bỏ metadata để giảm context | Mất ACL, citation và truy nguyên | Tách metadata nội bộ khỏi phần text gửi model |
| Chạy variant song song không giới hạn | Queue, rate limit và chi phí tăng đột biến | Bounded concurrency và ngân sách query |

## Checklist vận hành

- Giữ câu hỏi gốc và chỉ tạo variant có mục tiêu tìm kiếm rõ.
- Loại query variant rỗng hoặc trùng trước khi retrieval.
- Ghi riêng candidate list, rank và query provenance của từng variant.
- Dùng document identity ổn định có tenant, source, version và chunk locator phù hợp.
- Exact-deduplicate trước khi fusion và giữ `matchedQueryIds`.
- Dùng RRF hoặc phương pháp rank fusion được đánh giá khi score không cùng thang.
- Xử lý chunk overlap và near-duplicate có xét source/version và thông tin bổ sung.
- Giữ các nguồn độc lập khi chúng cung cấp bằng chứng xác nhận có giá trị.
- Rerank, diversify và áp dụng token budget toàn cục sau hợp nhất.
- Duy trì ACL, tenant, freshness và language filter nhất quán ở mọi query branch.
- Theo dõi duplicate ratio, unique evidence ratio, source share, context tokens và answer quality.
- Kiểm thử duplicate, version, identity thiếu, ACL, empty results và context budget.
- Giới hạn concurrency và số query variant để kiểm soát latency, quota và chi phí.

Multi-query chỉ có ích khi các nhánh truy vấn bổ sung được bằng chứng mới. Khi ứng dụng lưu rank và provenance, gộp theo identity ổn định, fusion thứ hạng, xử lý chunk gần trùng có kiểm soát và chọn context theo relevance cùng evidence coverage, hệ thống Spring AI RAG có thể giảm đoạn lặp mà vẫn giữ được nguồn độc lập, điều kiện quan trọng và chất lượng câu trả lời.
