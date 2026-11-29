# Giảm kết quả trùng lặp và tăng đa dạng nguồn tài liệu

Khi một tài liệu dài được chia thành nhiều chunk, các chunk gần nhau thường có embedding tương tự. Một truy vấn vector có thể trả về nhiều chunk liên tiếp từ cùng tài liệu, thậm chí là các đoạn gần như lặp lại. Danh sách topK khi đó có điểm similarity cao nhưng chỉ đại diện cho một vài nguồn. Những tài liệu khác có thể chứa góc nhìn, điều kiện hoặc bằng chứng bổ sung lại bị đẩy xuống dưới.

Để retrieval hữu ích hơn, cần xử lý hai vấn đề riêng: loại bỏ bản sao và chọn tập kết quả đa dạng. Deduplication loại các chunk hoặc tài liệu trùng nội dung. Diversification giữ các kết quả có ích nhưng tránh để một nguồn, một chủ đề hoặc một góc nhìn chiếm toàn bộ danh sách. Mục tiêu là tăng độ bao phủ mà vẫn giữ mức liên quan đủ cao với query.

Trong Spring AI, VectorStore cung cấp candidate retrieval qua SearchRequest. Ứng dụng có thể xây thêm các bước deduplication, reranking, source grouping hoặc Maximal Marginal Relevance (MMR) sau khi lấy candidate pool. Một số backend có grouping search native, nhưng khả năng và giới hạn khác nhau; API VectorStore chung không bảo đảm mọi tính năng này đều được biểu diễn trực tiếp.

Sau bài học, bạn có thể:

- Phân biệt exact duplicate, near duplicate và các chunk khác nhau nhưng cùng nguồn.
- Thiết kế metadata để nhận diện chunk, document, source và phiên bản.
- Loại bản sao ở ingestion và query time.
- Giới hạn số kết quả trên mỗi document hoặc source.
- Dùng MMR để cân bằng relevance và novelty.
- Tận dụng grouping search của Qdrant hoặc Milvus khi phù hợp.
- Kết hợp hybrid retrieval, reranking và source diversity.
- Đánh giá chất lượng bằng relevance, source coverage và duplicate rate.

## 1. Vì sao topK thường bị một vài tài liệu chiếm chỗ?

Một tài liệu dài có thể được chia thành hàng chục hoặc hàng trăm chunk. Các chunk liền kề thường dùng chung tiêu đề, thuật ngữ và ngữ cảnh. Khi query hỏi về một chủ đề xuất hiện xuyên suốt tài liệu, nhiều chunk của cùng document có thể nhận điểm similarity cao.

Ví dụ, top 8 trả về:

| Rank | Document | Chunk | Nội dung |
|---:|---|---|---|
| 1 | policy-access-v3 | 12 | Điều kiện cấp quyền |
| 2 | policy-access-v3 | 13 | Bước phê duyệt quyền |
| 3 | policy-access-v3 | 14 | Thời hạn quyền |
| 4 | policy-access-v3 | 11 | Vai trò phê duyệt |
| 5 | policy-access-v3 | 15 | Thu hồi quyền |
| 6 | runbook-iam-02 | 4 | Thao tác thu hồi |
| 7 | iam-overview | 8 | Khái niệm IAM |
| 8 | policy-access-v3 | 16 | Audit log |

Danh sách có tám chunk nhưng chỉ ba nguồn. Nếu người dùng muốn tìm hiểu tổng quan hoặc so sánh nhiều tài liệu, năm chunk từ một chính sách làm giảm cơ hội nhìn thấy các nguồn khác.

Tuy nhiên, không phải lúc nào nhiều chunk từ cùng document cũng là sai. Nếu câu hỏi cần tổng hợp các bước liên tiếp trong một quy trình, nhiều chunk từ cùng runbook có thể là bằng chứng cần thiết. Chính sách đa dạng phải phụ thuộc intent của query.

### 1.1. Ba vấn đề cần phân biệt

| Vấn đề | Ví dụ | Cách xử lý |
|---|---|---|
| Exact duplicate | Hai chunk có nội dung giống hệt do ingestion lặp | Content hash, stable ID, upsert |
| Near duplicate | Hai bản tài liệu khác định dạng nhưng gần như cùng nội dung | Normalization, MinHash/SimHash hoặc semantic duplicate check |
| Source concentration | Nhiều chunk khác nhau nhưng cùng một document/source | Grouping, source cap, MMR hoặc diversity reranking |

Deduplication và diversity không thay thế nhau. Nếu hai chunk trùng nội dung, nên loại một bản. Nếu hai chunk khác nhau nhưng đều hữu ích, có thể giữ cả hai khi query cần nhiều bằng chứng.

## 2. Xác định metadata trước khi đa dạng hóa

Không thể nhóm theo nguồn nếu ingestion không lưu định danh nguồn nhất quán. Mỗi chunk nên có metadata mô tả quan hệ với tài liệu gốc:

| Metadata key | Ý nghĩa | Ví dụ |
|---|---|---|
| chunk_id | Định danh chunk ổn định | policy-v3-017 |
| document_id | Định danh tài liệu logic | policy-access-v3 |
| source_id | Định danh nguồn hoặc hệ thống phát hành | security-policy-001 |
| parent_id | Tài liệu cha hoặc section cha | access-control |
| chunk_index | Vị trí chunk trong document | 17 |
| content_hash | Hash nội dung đã chuẩn hóa | SHA-256 |
| source_type | Loại nguồn | policy, runbook, ticket |
| publisher_id | Đơn vị phát hành | security-office |
| version | Phiên bản tài liệu | 3 |
| effective_from | Thời điểm bắt đầu hiệu lực | 2026-01-01 |
| effective_to | Thời điểm kết thúc hiệu lực | null |
| tenant_id | Phạm vi tenant | tenant-42 |

Không nên dùng chunk_id làm khóa nhóm nguồn vì mỗi chunk có ID riêng. Grouping thường cần document_id hoặc source_id, tùy mục tiêu.

Phân biệt:

- document_id: các chunk thuộc cùng một tài liệu logic.
- source_id: các bản phát hành hoặc tài liệu có thể cùng xuất phát từ một nguồn nghiệp vụ.
- publisher_id: các tài liệu do cùng một tổ chức phát hành.
- parent_id: các chunk thuộc cùng một chương, section hoặc tài liệu cha.

Ví dụ, một chính sách có bản PDF, trang HTML và bản sao lưu trong kho khác nhau. Ba bản có document ID khác nhau nhưng có thể cùng source ID. Nếu muốn đa dạng theo nguồn độc lập, group theo source ID có ý nghĩa hơn group theo document ID.

### 2.1. Giữ định danh ổn định khi re-ingestion

Nếu mỗi lần nạp lại tài liệu đều tạo document ID ngẫu nhiên, hệ thống không nhận ra các phiên bản của cùng một nguồn. Khi đó source cap hoặc grouping sẽ không hoạt động đúng.

Nên xác định ID từ nguồn nghiệp vụ và phiên bản:

    document_id = source_system + source_key + version
    chunk_id = document_id + chunk_index

Có thể dùng UUID/hash từ các thành phần này để tạo ID gọn. Khi tài liệu thay đổi, giữ source ID ổn định nhưng tạo document version mới; điều này giúp vừa nhóm được cùng nguồn vừa không trộn nội dung cũ và mới.

## 3. Loại bản sao ngay trong ingestion

Loại trùng trước khi lưu giúp giảm số vector, dung lượng index và số candidate nhiễu. Có thể áp dụng nhiều lớp kiểm tra.

### 3.1. Exact deduplication bằng content hash

Quy trình:

1. Chuẩn hóa văn bản theo quy tắc ổn định.
2. Tạo hash từ nội dung đã chuẩn hóa.
3. Kiểm tra hash đã tồn tại trong cùng phạm vi source/tenant chưa.
4. Nếu trùng, cập nhật liên kết nguồn hoặc bỏ qua bản sao theo chính sách.
5. Nếu khác, tạo chunk ID và lưu vector.

Ví dụ chuẩn hóa trước khi hash:

- Chuẩn hóa Unicode về NFC.
- Chuẩn hóa xuống dòng và khoảng trắng lặp.
- Loại bỏ header/footer được xác định chắc chắn là boilerplate.
- Giữ nguyên số, mã, dấu câu và nội dung có ý nghĩa nghiệp vụ.

Không nên lowercase hoặc xóa toàn bộ dấu câu một cách máy móc. Những thay đổi như v1.2 thành V12, A-B thành AB hoặc not allowed thành một chuỗi bị mất dấu có thể làm thay đổi ý nghĩa.

Ví dụ Java:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.text.Normalizer;

public final class ContentFingerprint {

    private ContentFingerprint() {
    }

    public static String sha256(String content) {
        String normalized = normalize(content);
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(normalized.getBytes(StandardCharsets.UTF_8));

            StringBuilder hex = new StringBuilder(digest.length * 2);
            for (byte value : digest) {
                hex.append(String.format("%02x", value));
            }
            return hex.toString();
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 is unavailable", exception);
        }
    }

    private static String normalize(String content) {
        if (content == null) {
            throw new IllegalArgumentException("content is required");
        }

        return Normalizer.normalize(content, Normalizer.Form.NFC)
            .replace("\r\n", "\n")
            .replace('\r', '\n')
            .replaceAll("[\\t ]+", " ")
            .replaceAll("\\n{3,}", "\n\n")
            .strip();
    }
}
~~~

Đây là ví dụ normalization tối giản. Với tài liệu HTML/PDF, nên làm sạch header/footer ở parser hoặc document processor theo template nguồn. Không xóa nội dung chỉ vì nó lặp lại nếu đó là điều khoản, cảnh báo hoặc thông tin pháp lý cần giữ.

### 3.2. Near-duplicate detection

Exact hash không phát hiện được hai văn bản gần giống nhưng khác vài từ, định dạng hoặc thứ tự dòng. Có thể bổ sung:

- SimHash: tạo fingerprint gần nhau cho văn bản tương tự về token; Hamming distance nhỏ gợi ý near duplicate.
- MinHash: ước lượng Jaccard similarity giữa tập shingles; hữu ích với bản sao có chỉnh sửa nhỏ.
- Embedding similarity: so sánh vector để tìm đoạn có ý nghĩa gần nhau.
- Canonical source/version: dùng ID nguồn và version để nhận diện bản sao nghiệp vụ.

Near-duplicate detection cần threshold được hiệu chỉnh theo loại dữ liệu. Hai điều khoản pháp lý có thể giống nhau nhưng khác một con số hoặc từ phủ định; không được tự động gộp chỉ vì embedding similarity cao.

### 3.3. Dedup ở chunk-level và document-level

Một tài liệu có thể xuất hiện trong nhiều bản sao. Có thể thực hiện dedup ở hai cấp:

- Chunk-level: gộp hoặc bỏ các chunk có nội dung trùng.
- Document-level: nhận diện các tài liệu cùng nguồn hoặc các bản phát hành trùng nhau.

Nếu hai bản tài liệu có version khác nhau, hãy giữ metadata version và effective date. Query hiện hành có thể filter bản đang hiệu lực; query lịch sử vẫn cần bản cũ.

## 4. Query-time deduplication

Ngay cả khi ingestion đã loại trùng, candidate pool vẫn có thể chứa bản sao từ các nguồn khác nhau hoặc chunk gần nhau. Query-time deduplication xử lý tập kết quả cụ thể cho từng query.

Một pipeline thường có dạng:

~~~mermaid
flowchart TD
    A[Query + quyền truy cập] --> B[VectorStore candidate search]
    B --> C[Candidate pool K']
    C --> D[Exact ID / content dedup]
    D --> E[Near-duplicate check]
    E --> F[Relevance reranking]
    F --> G[Source grouping / MMR]
    G --> H[Context token budget]
    H --> I[Evidence cuối cùng]
~~~

Lấy candidate pool lớn hơn final K giúp có đủ lựa chọn sau dedup và diversification. Một điểm bắt đầu có thể là candidateK gấp 3–5 lần finalK, nhưng đây chỉ là heuristic. Nếu corpus nhỏ, filter chọn lọc mạnh hoặc chi phí search cao, cần điều chỉnh theo benchmark.

Ví dụ:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(candidateK)
    .filterExpression(authorizedFilter)
    .build();

List<Document> candidates = vectorStore.similaritySearch(request);
~~~

Sau khi nhận candidates, ứng dụng có thể:

1. Bỏ các chunk có ID đã xuất hiện.
2. Bỏ exact duplicate theo content hash.
3. Gộp các candidate có cùng source/document theo chính sách.
4. Rerank các candidate còn lại.
5. Chọn finalK theo source cap hoặc MMR.

Nếu loại trùng sau khi chỉ lấy đúng finalK, danh sách có thể ngắn hơn mong muốn. Hãy oversample có giới hạn và ghi nhận candidate count, unique count và final count.

### 4.1. Không gộp mọi chunk cùng document thành một

Hai chunk cùng document có thể chứa bằng chứng khác nhau. Ví dụ một chunk nêu SLA, chunk khác nêu người chịu trách nhiệm. Query nhiều phần có thể cần cả hai.

Thay vì luôn chỉ giữ một chunk/document, hãy chọn một trong các chính sách:

- maxChunksPerDocument = 1 cho tìm kiếm khám phá hoặc danh sách tài liệu.
- maxChunksPerDocument = 2 hoặc 3 cho RAG cần nhiều bằng chứng.
- Không áp cap cứng khi query chỉ định rõ một tài liệu.
- Dùng cap theo source nhưng giữ nhiều chunk trong cùng document khi chúng bao phủ các sub-question khác nhau.

## 5. Giới hạn kết quả theo source

Source cap là quy tắc giới hạn số kết quả được chọn từ cùng một source/document. Đây là cách đơn giản và dễ giải thích để tăng độ đa dạng.

Ví dụ với finalK = 8:

| Chính sách | Kết quả |
|---|---|
| Không cap | Có thể 7 chunk từ một tài liệu |
| Tối đa 1 chunk/document | Tối đa 8 document khác nhau |
| Tối đa 2 chunk/document | Cho phép giữ hai đoạn bổ sung từ cùng nguồn |
| Tối đa 2 chunk/source | Các document thuộc cùng source cũng dùng chung quota |

Source cap phù hợp khi mục tiêu là giới thiệu nhiều tài liệu. Nó không xét mức độ tương tự giữa các nội dung; hai nguồn khác nhau nhưng sao chép cùng văn bản vẫn có thể lọt qua.

### 5.1. Cap cố định và cap thích ứng

Cap cố định dễ kiểm soát nhưng có thể làm giảm recall cho query cần nhiều đoạn từ một tài liệu. Cap thích ứng có thể dựa trên intent:

| Intent | Chính sách gợi ý |
|---|---|
| Khám phá chủ đề | Ưu tiên một chunk/document hoặc source |
| Tìm tài liệu gốc | Một đại diện/document, trả link đến toàn tài liệu |
| Hỏi đáp một dữ kiện | Một hoặc hai chunk/source |
| Quy trình nhiều bước | Cho phép nhiều chunk cùng runbook |
| So sánh | Bảo đảm mỗi đối tượng/nguồn có bằng chứng |
| Query chỉ định một source | Nới cap trong source được yêu cầu |

Cap phải được áp dụng sau authorization filter. Không được nới cap bằng cách lấy thêm tài liệu ngoài tenant hoặc phạm vi quyền.

## 6. Maximal Marginal Relevance (MMR)

MMR chọn kết quả tuần tự dựa trên hai yếu tố: relevance với query và novelty so với các kết quả đã chọn. Thay vì lấy K kết quả có điểm query similarity cao nhất, thuật toán cân nhắc xem một candidate có thêm thông tin mới hay chỉ lặp lại những gì đã có.

Công thức thường dùng:

    MMR(d) = λ × Rel(q, d)
             - (1 - λ) × max Sim(d, s), với s thuộc tập S đã chọn

Trong đó:

- d: candidate đang xét.
- q: query.
- S: các candidate đã được chọn.
- Rel(q, d): mức liên quan của candidate với query.
- Sim(d, s): mức tương tự giữa candidate và kết quả đã chọn.
- λ: hệ số cân bằng relevance và diversity, từ 0 đến 1.

Khi λ gần 1, thuật toán ưu tiên relevance. Khi λ thấp hơn, novelty có ảnh hưởng lớn hơn. Không có một giá trị λ tối ưu cho mọi query; cần tune bằng tập đánh giá.

### 6.1. Ví dụ MMR

Giả sử query hỏi về thu hồi quyền. Candidate:

| Candidate | Relevance với query | Tương tự với kết quả đã chọn |
|---|---:|---:|
| Chunk A1 – chính sách SLA | 0,95 | — |
| Chunk A2 – đoạn khác trong cùng chính sách | 0,91 | 0,96 |
| Chunk B1 – runbook thu hồi token | 0,88 | 0,45 |
| Chunk C1 – audit evidence | 0,80 | 0,30 |

Nếu chỉ sort theo relevance, A1 và A2 đứng đầu. MMR có thể chọn A1 trước, sau đó chọn B1 vì B1 vẫn liên quan nhưng ít trùng với A1 hơn. C1 có thể được chọn tiếp nếu cần thêm góc nhìn về audit.

MMR không có nghĩa là luôn chọn tài liệu từ nguồn khác. Nếu A2 chứa bằng chứng bắt buộc và các nguồn khác không hỗ trợ query, relevance vẫn có thể khiến A2 được chọn.

### 6.2. Chuẩn hóa score trước khi tính MMR

Relevance score và pairwise similarity phải ở thang đo có thể so sánh. Một backend có thể trả cosine similarity, backend khác trả distance càng nhỏ càng tốt. Không đưa raw distance vào công thức như thể giá trị lớn hơn luôn tốt hơn.

Có thể:

- Chuyển score về khoảng [0, 1] bằng calibration trên development set.
- Dùng cross-encoder/reranker tạo relevance score thống nhất.
- Chuyển cosine similarity từ [-1, 1] sang [0, 1] bằng (cos + 1) / 2.
- Giữ riêng raw score để debug, nhưng dùng normalized score cho selection.

Nếu vector được normalize, cosine similarity có thể tính bằng dot product. Cần dùng cùng embedding model/profile cho query-document và document-document similarity.

### 6.3. MMR không thay thế hard constraints

MMR là thuật toán xếp hạng, không phải cơ chế phân quyền. Trước khi tính MMR, phải loại tài liệu ngoài tenant, sai version hoặc không được phép truy cập. Nếu một candidate không đạt điều kiện bắt buộc, điểm MMR cao cũng không làm nó hợp lệ.

## 7. Ví dụ triển khai MMR ở tầng ứng dụng

Spring AI VectorStore cung cấp candidate Document. Để tính MMR, ứng dụng cần relevance score và vector của từng candidate. Một số native backend API có thể trả vector cùng kết quả; nếu phải tạo lại embedding, dùng đúng model và version đã dùng lúc ingestion. Việc re-embed có chi phí và latency, vì vậy nên cân nhắc lấy vector từ backend hoặc cache candidate vectors.

Ví dụ dưới đây dùng DTO của ứng dụng để không giả định mọi VectorStore trả về cùng score/vector fields:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.ai.document.Document;

public final class DiversityReranker {

    public record Candidate(
            Document document,
            double relevance,
            float[] embedding) {
    }

    public List<Document> select(
            List<Candidate> candidates,
            int finalK,
            int maxPerSource,
            double lambda) {

        if (finalK <= 0 || candidates.isEmpty()) {
            return List.of();
        }
        if (maxPerSource <= 0) {
            throw new IllegalArgumentException("maxPerSource must be positive");
        }
        if (lambda < 0.0 || lambda > 1.0) {
            throw new IllegalArgumentException("lambda must be between 0 and 1");
        }

        List<Candidate> remaining = new ArrayList<>(candidates);
        List<Candidate> selected = new ArrayList<>();
        Map<String, Integer> sourceCounts = new HashMap<>();
        Set<String> selectedChunkIds = new HashSet<>();

        while (!remaining.isEmpty() && selected.size() < finalK) {
            Candidate best = null;
            double bestScore = Double.NEGATIVE_INFINITY;

            for (Candidate candidate : remaining) {
                validate(candidate);

                String chunkId = candidate.document().getId();
                if (chunkId != null && selectedChunkIds.contains(chunkId)) {
                    continue;
                }

                String sourceId = sourceId(candidate.document());
                if (sourceCounts.getOrDefault(sourceId, 0) >= maxPerSource) {
                    continue;
                }

                double redundancy = 0.0;
                for (Candidate chosen : selected) {
                    redundancy = Math.max(
                        redundancy,
                        cosine01(candidate.embedding(), chosen.embedding())
                    );
                }

                double mmr = lambda * candidate.relevance()
                    - (1.0 - lambda) * redundancy;

                if (mmr > bestScore) {
                    bestScore = mmr;
                    best = candidate;
                }
            }

            if (best == null) {
                break;
            }

            selected.add(best);
            String sourceId = sourceId(best.document());
            sourceCounts.merge(sourceId, 1, Integer::sum);
            if (best.document().getId() != null) {
                selectedChunkIds.add(best.document().getId());
            }
            remaining.remove(best);
        }

        return selected.stream()
            .map(Candidate::document)
            .toList();
    }

    private static String sourceId(Document document) {
        Object source = document.getMetadata().get("source_id");
        if (source != null) {
            return source.toString();
        }

        Object documentId = document.getMetadata().get("document_id");
        if (documentId != null) {
            return documentId.toString();
        }

        String documentId = document.getId();
        if (documentId == null || documentId.isBlank()) {
            throw new IllegalArgumentException(
                "source_id, document_id or a stable Document ID is required"
            );
        }
        return documentId;
    }

    private static void validate(Candidate candidate) {
        if (candidate == null
                || candidate.document() == null
                || candidate.embedding() == null
                || candidate.embedding().length == 0) {
            throw new IllegalArgumentException("Candidate is incomplete");
        }
        if (!Double.isFinite(candidate.relevance())
                || candidate.relevance() < 0.0
                || candidate.relevance() > 1.0) {
            throw new IllegalArgumentException(
                "Relevance must be normalized to [0, 1]"
            );
        }
    }

    private static double cosine01(float[] left, float[] right) {
        if (left.length != right.length) {
            throw new IllegalArgumentException("Embedding dimensions differ");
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
            throw new IllegalArgumentException("Zero-length embedding");
        }

        double cosine = dot / (Math.sqrt(leftNorm) * Math.sqrt(rightNorm));
        return (Math.max(-1.0, Math.min(1.0, cosine)) + 1.0) / 2.0;
    }
}
~~~

Đây là implementation minh họa cho candidate pool nhỏ đến vừa. Với tập candidate lớn, có thể tối ưu bằng cách cache pairwise similarity, dùng vectorized operations hoặc để backend thực hiện grouping. source_id nên luôn có trong metadata; nếu thiếu, code dùng document ID làm khóa fallback nên không tạo được diversity giữa các chunk cùng nguồn.

Trước khi gọi select, cần tạo Candidate từ kết quả VectorStore:

~~~java
List<Document> candidates = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(candidateK)
        .filterExpression(authorizedFilter)
        .build()
);

List<DiversityReranker.Candidate> scored =
    candidateFactory.enrich(question, candidates);

List<Document> finalDocuments =
    diversityReranker.select(scored, finalK, 2, 0.72);
~~~

candidateFactory là adapter do ứng dụng triển khai để lấy relevance score đã chuẩn hóa và vector cho mỗi Document. Các giá trị candidateK, finalK, source cap và λ ở đây chỉ là ví dụ; phải tune theo query type, context budget và benchmark.

## 8. Grouping search trong Qdrant

Qdrant có API query grouping để nhóm các point theo payload field. Tính năng này phù hợp khi một document được lưu thành nhiều point và ứng dụng muốn mỗi document chiếm một số slot giới hạn trong kết quả.

Ví dụ request:

~~~json
{
  "query": [0.12, -0.31, 0.08, 0.44],
  "group_by": "document_id",
  "limit": 8,
  "group_size": 2,
  "with_payload": ["document_id", "source_id", "chunk_index", "content"],
  "with_vector": false
}
~~~

Ý nghĩa:

- group_by: payload field dùng làm khóa nhóm.
- limit: số group tối đa.
- group_size: số point tối đa trong mỗi group.
- with_payload: metadata cần trả về.

Qdrant grouping query API được giới thiệu từ v1.11.0. Field group_by cần là keyword/string hoặc integer payload; nên tạo payload index riêng cho field nhóm để tăng hiệu năng. API grouping hiện không hỗ trợ offset pagination. Nếu point có payload field chứa mảng giá trị, một point có thể xuất hiện trong nhiều group.

Có thể nhóm theo document_id để giữ tối đa hai chunk/document, hoặc theo source_id nếu cần đa dạng nguồn. Chọn field phù hợp với mục tiêu; grouping theo document ID không ngăn hai bản sao của cùng một nguồn xuất hiện nếu chúng có document ID khác nhau.

Spring AI VectorStore abstraction không bảo đảm expose toàn bộ grouping request của Qdrant. Khi cần grouping native, dùng Qdrant client sau một adapter riêng và kiểm tra phiên bản server/client.

## 9. Grouping search trong Milvus

Milvus hỗ trợ grouping search theo scalar field. Thay vì trả nhiều entity từ cùng document, search có thể nhóm theo document_id và lấy một số entity đại diện từ mỗi nhóm.

Các tham số chính:

| Tham số | Ý nghĩa |
|---|---|
| group_by_field | Scalar field dùng để nhóm, ví dụ document_id |
| limit | Số group cần trả về, không phải tổng số entity |
| group_size | Số entity mong muốn trong mỗi group |
| strict_group_size | Có cố gắng đáp ứng đúng group size hay ưu tiên đủ số group |

Ví dụ cấu hình logic:

~~~text
group_by_field = "document_id"
limit = 8
group_size = 2
strict_group_size = false
~~~

Khi limit = 8 và group_size = 2, kết quả có thể chứa tối đa 16 entity. Nếu dữ liệu trong một group không đủ, số entity thực tế có thể thấp hơn. strict_group_size = true cố gắng đáp ứng group size cho từng group nhưng có thể làm truy vấn tốn thời gian hơn.

Grouping search chỉ hỗ trợ một số loại index được Milvus tài liệu hóa, gồm FLAT, IVF_FLAT, IVF_SQ8, HNSW và một số biến thể HNSW/DISKANN/Sparse tùy phiên bản. Hãy kiểm tra index type và phiên bản Milvus trước khi bật.

Milvus grouping search có thể giúp mỗi document chiếm một group. Tuy nhiên, grouping không tự đánh giá hai nguồn có độc lập hay không; nếu cùng một nội dung được sao chép vào hai document ID khác nhau, cần dedup hoặc group theo source ID.

Giống Qdrant, tính năng native grouping không nhất thiết được expose đầy đủ qua Spring AI VectorStore. Dùng native Milvus client qua adapter khi cần điều khiển group_by_field, group_size và strict_group_size.

## 10. Kết hợp grouping, MMR và reranking

Ba cơ chế giải quyết ba vấn đề khác nhau:

| Cơ chế | Mục tiêu | Loại kiểm soát |
|---|---|---|
| Deduplication | Bỏ bản sao cùng nội dung/ID | Loại cứng |
| Grouping/source cap | Giới hạn số kết quả từ cùng nhóm | Quota cứng |
| MMR | Cân bằng relevance và novelty | Xếp hạng mềm |
| Cross-encoder reranking | Đánh giá mức liên quan query-document kỹ hơn | Xếp hạng relevance |

Một pipeline thường dùng:

1. Áp dụng authorization và metadata filter.
2. Lấy candidate pool từ vector hoặc hybrid retrieval.
3. Dedup exact và near duplicate.
4. Dùng reranker để cải thiện relevance nếu cần.
5. Áp source cap hoặc grouping để kiểm soát tập trung nguồn.
6. Dùng MMR để chọn kết quả vừa liên quan vừa mới.
7. Cắt theo context token budget.

Không phải pipeline nào cũng cần cả bốn bước sau candidate retrieval. Với query đơn giản, dedup và source cap có thể đủ. Với query khám phá, MMR hoặc grouping giúp tăng coverage. Với query cần nhiều bước từ cùng runbook, cap cần được nới.

### 10.1. Hybrid retrieval và Reciprocal Rank Fusion

Hybrid retrieval có thể kết hợp dense vector search và lexical search để giữ cả ngữ nghĩa lẫn thuật ngữ chính xác. Reciprocal Rank Fusion (RRF) hợp nhất thứ hạng từ nhiều danh sách:

    RRF(d) = tổng 1 / (k + rank_i(d))

RRF giúp kết hợp các retriever mà không cần đưa raw score khác thang đo về cùng một scale. Tuy nhiên, RRF không tự đảm bảo đa dạng nguồn. Nếu nhiều retriever đều trả cùng một document, tài liệu đó vẫn có thể đứng đầu sau fusion.

Sau RRF, vẫn cần exact/near dedup và source diversity nếu use case yêu cầu. Cũng cần giữ thông tin retriever nào tìm thấy document để phân tích lỗi.

### 10.2. Query decomposition

Với query nhiều phần, có thể tách thành các subquery và lấy candidate pool riêng cho từng phần. Sau đó hợp nhất, dedup và chọn tập bằng chứng có coverage.

Ví dụ:

- Subquery 1: SLA thu hồi quyền.
- Subquery 2: vai trò thực hiện.
- Subquery 3: audit evidence.

Nếu chỉ dùng MMR trên query gốc, một chủ đề có similarity cao có thể chiếm nhiều kết quả. Candidate pool riêng cho từng subquery giúp giữ bằng chứng của các phần khác nhau trước khi diversification.

## 11. Đa dạng nguồn không có nghĩa mọi nguồn đều có giá trị như nhau

Một nguồn chính thức có thể có thẩm quyền cao hơn nhiều bài viết sao chép. Mục tiêu không phải phân phối kết quả đồng đều cho mọi nguồn, mà là tránh lặp lại không cần thiết trong khi vẫn ưu tiên bằng chứng tốt.

Có thể dùng metadata để đánh giá:

- authority_level: nguồn chính thức, nội bộ, cộng đồng hoặc chưa xác minh.
- source_type: policy, runbook, ticket, FAQ, release note.
- effective_from/effective_to: thời gian hiệu lực.
- version: phiên bản tài liệu.
- publisher_id: đơn vị phát hành.

Các điều kiện bắt buộc như tenant, quyền truy cập và version được query chỉ định nên là hard filter. Authority và freshness có thể tham gia reranking hoặc tie-breaker theo chính sách nghiệp vụ.

Không cố tình chọn một nguồn kém chất lượng chỉ để đạt số lượng source khác nhau. Nếu chỉ có một tài liệu đáng tin cậy trả lời query, hệ thống nên giữ tài liệu đó và có thể trả ít kết quả hơn.

### 11.1. Đa dạng theo nguồn, chủ đề và thời gian

| Chiều | Cách nhóm | Mục tiêu |
|---|---|---|
| Document | document_id | Tránh nhiều chunk từ cùng tài liệu |
| Source | source_id | Tránh nhiều bản sao cùng nguồn |
| Publisher | publisher_id | Tăng góc nhìn từ nhiều đơn vị phát hành |
| Topic | topic_id hoặc subquery | Bao phủ nhiều chủ đề cần thiết |
| Time/version | effective_from, version | Tránh chỉ trả một giai đoạn khi cần lịch sử |
| Evidence role | policy, procedure, audit, troubleshooting | Có đủ loại bằng chứng cho câu hỏi |

Không nên áp dụng mọi chiều cùng lúc. Chọn chiều phù hợp với intent và tiêu chí thành công.

## 12. Chọn kết quả theo context budget

Sau khi dedup và diversification, vẫn cần giới hạn context. Nhiều chunk ngắn từ nhiều nguồn có thể tốn ít token hơn vài chunk dài từ một nguồn.

Một cách chọn:

1. Giữ thứ hạng MMR/relevance.
2. Ước lượng token cho từng chunk.
3. Chọn tuần tự trong ngân sách.
4. Bảo đảm các subquery quan trọng có bằng chứng.
5. Giữ chỗ cho system prompt, câu hỏi và câu trả lời.

Không chỉ giới hạn số Document. Cần giới hạn tổng token và tránh cắt giữa một bằng chứng quan trọng. Nếu chunk dài, có thể lấy đoạn con quanh câu chứa bằng chứng hoặc dùng parent-child retrieval để giữ đủ ngữ cảnh.

## 13. Đánh giá deduplication và source diversity

Nếu chỉ đo Recall@K hoặc nDCG@K, một thay đổi làm kết quả đa dạng hơn nhưng bỏ sót bằng chứng có thể bị đánh giá sai. Cần theo dõi đồng thời relevance và diversity.

### 13.1. Relevance metrics

- Recall@K: có tìm được các bằng chứng liên quan không?
- Precision@K: trong topK có bao nhiêu kết quả liên quan?
- MRR: bằng chứng đầu tiên xuất hiện ở vị trí nào?
- nDCG@K: các kết quả graded relevance được xếp hạng ra sao?

### 13.2. Diversity metrics

| Metric | Cách tính/ý nghĩa |
|---|---|
| Unique source count@K | Số source_id khác nhau trong topK |
| Source ratio@K | Số source khác nhau chia cho số kết quả trả về |
| Duplicate rate@K | Tỷ lệ kết quả bị xác định là duplicate/near duplicate |
| Mean pairwise similarity | Trung bình similarity giữa các cặp kết quả; càng thấp thường càng ít lặp |
| Max source share | Tỷ lệ kết quả lớn nhất đến từ một source |
| Subtopic coverage | Số khía cạnh query được hỗ trợ trên tổng khía cạnh cần có |
| α-nDCG | Đánh giá ranking có thưởng cho việc bao phủ nhiều subtopic |

Mean pairwise similarity thấp không luôn tốt. Một query chỉ hỏi một dữ kiện có thể cần các chunk cùng nội dung. Diversity metrics phải được đọc cùng relevance và intent.

### 13.3. Ví dụ báo cáo

| Cấu hình | nDCG@10 | Recall@10 | Unique source@10 | Duplicate rate | p95 |
|---|---:|---:|---:|---:|---:|
| Vector topK | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |
| Dedup + source cap | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |
| MMR | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |
| Grouping native | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |

Điền số liệu từ cùng một corpus snapshot và query set. Không kết luận MMR tốt hơn chỉ vì unique source count tăng; phải kiểm tra relevance, coverage và latency.

## 14. Kiểm thử các tình huống đa dạng

Tạo bộ test có các trường hợp:

1. Nhiều chunk trùng hash từ cùng một nguồn.
2. Near duplicate từ PDF và HTML của cùng tài liệu.
3. Nhiều chunk khác nhau nhưng cùng document, query cần một bằng chứng.
4. Query quy trình cần nhiều chunk liên tiếp trong cùng runbook.
5. Query so sánh cần bằng chứng từ hai hoặc nhiều nguồn.
6. Query khám phá cần đa dạng topic.
7. Query yêu cầu một source/version cụ thể.
8. Query không có đủ nguồn độc lập để đạt source quota.
9. Hai nguồn khác ID nhưng nội dung sao chép.
10. Metadata source_id bị thiếu hoặc không nhất quán.

Kiểm tra:

- Không trả cùng chunk ID hai lần.
- Exact duplicate được loại.
- Source cap được tôn trọng.
- Query cần nhiều chunk cùng tài liệu vẫn có thể lấy đủ bằng chứng.
- Không bỏ tài liệu có thẩm quyền chỉ để tăng source count.
- Không vượt tenant filter hoặc quyền truy cập.
- Kết quả không vượt context budget.

## 15. Quan sát trong production

Để biết diversification có hiệu quả hay không, ghi nhận các số liệu theo request:

- candidate_count: số kết quả từ VectorStore.
- unique_chunk_count: số chunk sau exact dedup.
- unique_document_count: số document khác nhau.
- unique_source_count: số source khác nhau.
- duplicate_removed_count: số candidate bị loại.
- source_cap_removed_count: số candidate bị loại do quota.
- final_result_count: số Document cuối cùng.
- context_token_count: tổng token context.
- mmr_lambda: tham số đang dùng.
- mean_pairwise_similarity: mức lặp giữa các kết quả.
- retrieval_latency, dedup_latency, rerank_latency.

Không log toàn bộ nội dung tài liệu hoặc metadata nhạy cảm chỉ để đo diversity. Có thể log ID giả danh, số lượng, hash và thống kê tổng hợp.

Nếu unique source count giảm đột ngột, kiểm tra ingestion metadata và source ID. Nếu duplicate rate tăng, kiểm tra pipeline re-ingestion, parser và version. Nếu diversity tăng nhưng nDCG giảm, MMR lambda hoặc source cap có thể đang quá mạnh.

## 16. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ lấy đúng finalK rồi mới dedup | Danh sách cuối bị thiếu kết quả | Oversample candidateK có giới hạn |
| Dùng chunk_id để group | Mỗi chunk là một nhóm riêng | Group theo document_id hoặc source_id |
| Group theo document nhưng bỏ qua source | Bản sao cùng nguồn vẫn xuất hiện | Dùng source_id hoặc canonical source key |
| Gộp mọi chunk cùng document | Mất bằng chứng cho query nhiều phần | Dùng source cap thích ứng |
| MMR lambda quá thấp | Chọn kết quả mới lạ nhưng ít liên quan | Tune trên development set và giữ relevance floor |
| Dùng raw distance như relevance score | Xếp hạng sai do chiều score ngược | Chuẩn hóa score về cùng thang |
| Re-embed candidate bằng model khác | Pairwise similarity không cùng vector space | Dùng cùng model/version hoặc lấy vector gốc |
| Hash sau normalization quá mạnh | Gộp hai nội dung có ý nghĩa khác | Giữ số, phủ định, mã và version |
| Xóa tài liệu cũ vì near duplicate | Mất lịch sử hoặc bản có hiệu lực khác | Giữ source/version/effective date |
| Chọn nguồn ngẫu nhiên để đủ diversity | Giảm authority và relevance | Ưu tiên nguồn có thẩm quyền |
| Nghĩ RRF tự tăng diversity | Một source vẫn có thể chiếm top ranks | Thêm dedup/grouping/MMR sau fusion |
| Không đo relevance sau diversification | Tăng source count nhưng giảm chất lượng | Đo nDCG, Recall, coverage và diversity cùng nhau |
| Bỏ qua giới hạn native grouping | API lỗi hoặc query không đúng | Kiểm tra version, field type, index và pagination |

## Ghi nhớ

- Deduplication loại bản sao; diversification giảm sự tập trung vào một nguồn hoặc một góc nhìn.
- Cần metadata ổn định như chunk_id, document_id, source_id, publisher_id và version.
- Exact dedup có thể dùng content hash; near duplicate cần SimHash, MinHash hoặc embedding similarity với threshold được kiểm chứng.
- Lấy candidateK lớn hơn finalK để có đủ lựa chọn sau dedup và reranking.
- Source cap là quota cứng; MMR là xếp hạng mềm cân bằng relevance và novelty.
- Qdrant grouping dùng payload field group_by, limit và group_size; cần field kiểu phù hợp, payload index và lưu ý giới hạn pagination.
- Milvus grouping dùng group_by_field, group_size và strict_group_size; limit là số group.
- RRF hợp nhất thứ hạng nhưng không tự bảo đảm source diversity.
- Không hy sinh bằng chứng cần thiết chỉ để đạt số lượng nguồn khác nhau.
- Đánh giá cả relevance, source coverage, duplicate rate, pairwise similarity, latency và context tokens.
- Spring AI VectorStore hỗ trợ candidate retrieval; grouping native và MMR thường cần adapter hoặc bước hậu xử lý của ứng dụng.

## Tài liệu tham khảo

- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): VectorStore, Document, SearchRequest và similarity search.
- [Qdrant – Search with Grouping](https://qdrant.tech/documentation/search/): nhóm point theo payload field, group size và giới hạn grouping.
- [Qdrant – Hybrid Queries](https://qdrant.tech/documentation/hybrid-queries/): grouping trong pipeline truy vấn nhiều bước.
- [Qdrant – Payload Indexing](https://qdrant.tech/documentation/manage-data/indexing/): payload index hỗ trợ filter và query planning.
- [Milvus – Grouping Search](https://milvus.io/docs/grouping-search.md): group_by_field, group_size, strict_group_size và giới hạn index.
- [Carbonell và Goldstein – The Use of MMR, Diversity-Based Reranking for Reordering Documents and Producing Summaries](https://www.cs.cmu.edu/afs/cs/Web/People/jgc/publication/MMR_DiversityBased_Reranking_SIGIR_1998.pdf): thuật toán Maximal Marginal Relevance.
- [Ragas – Metrics](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/): đánh giá retrieval và RAG.
