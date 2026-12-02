# Điểm số giữ nguyên và vấn đề so sánh khác thang đo

Khi một ứng dụng RAG kết hợp nhiều nguồn truy xuất, mỗi nguồn có thể trả về một loại điểm khác nhau. Vector search có thể trả similarity hoặc distance; tìm kiếm từ khóa có thể trả BM25; reranker có thể trả relevance score do mô hình tính. Các con số này không tự động cùng thang đo. Ví dụ, BM25 bằng `12.4` không có nghĩa tài liệu liên quan hơn một kết quả vector có similarity `0.82`.

Muốn ghép kết quả đúng, ứng dụng cần giữ nguyên điểm gốc cùng nguồn và cách tính, xác định chiều tốt hơn của từng điểm, rồi chọn phương pháp hợp nhất phù hợp. Có thể chuẩn hóa điểm theo từng nguồn hoặc dùng thứ hạng như Reciprocal Rank Fusion (RRF). Điểm sau hợp nhất phải được lưu riêng với điểm gốc để có thể giải thích, kiểm tra và điều chỉnh.

Trong Spring AI, `Document` có trường relevance score tùy chọn. `Document.getScore()` có thể trả `null` nếu chưa được gán; `Document.Builder.score(Double)` dùng để gắn điểm. Javadoc mô tả điểm cao hơn thường biểu thị mức liên quan hoặc tương đồng cao hơn. Tuy nhiên, điểm do từng adapter hoặc custom retriever cung cấp vẫn cần được hiểu theo hợp đồng của nguồn. Không suy ra metric gốc chỉ từ một con số trong `Document`.

## 1. Phân biệt raw score, distance, rank và fused score

Trước khi ghép kết quả, cần phân biệt các khái niệm:

| Giá trị | Ý nghĩa | Ví dụ |
|---|---|---|
| Raw score | Điểm nguyên gốc do nguồn truy xuất trả về | BM25 `12.4`, cosine similarity `0.82` |
| Distance | Khoảng cách giữa vector truy vấn và vector tài liệu; thường thấp hơn là tốt hơn | Cosine distance `0.18`, Euclidean distance `2.7` |
| Rank | Vị trí của tài liệu trong danh sách đã sắp xếp của một nguồn | `1` là kết quả đứng đầu |
| Normalized score | Điểm đã được chuyển đổi theo quy tắc của một nguồn hoặc tập đánh giá | Min-max `0.91` |
| Fused score | Điểm được tính sau khi kết hợp nhiều nguồn | RRF `0.032` hoặc weighted score `0.87` |

Một tài liệu có thể có nhiều điểm gốc cùng lúc: vector similarity, BM25 và điểm reranker. Không nên ghi tất cả vào cùng một trường `score` vì sẽ mất nguồn gốc và không biết giá trị nào đang được dùng để xếp hạng.

Hãy lưu tối thiểu các thông tin sau cho mỗi kết quả:

- `source`: nguồn truy xuất, ví dụ `vector`, `keyword` hoặc `reranker`.
- `metric`: tên metric, ví dụ `cosine_similarity`, `cosine_distance` hoặc `bm25`.
- `raw_score`: điểm nguyên gốc trước khi chuẩn hóa.
- `score_direction`: `HIGHER_IS_BETTER` hoặc `LOWER_IS_BETTER`.
- `rank`: thứ hạng trong danh sách của nguồn.
- `normalized_score` hoặc `fused_score`: chỉ có khi ứng dụng đã tính theo một quy tắc được định nghĩa.

Giữ các giá trị này giúp nhóm vận hành giải thích vì sao một tài liệu được xếp cao, tái hiện phép hợp nhất và thay đổi thuật toán mà không phải truy xuất lại dữ liệu gốc.

## 2. Vì sao không thể so sánh trực tiếp điểm của nhiều nguồn?

Mỗi thuật toán có cách tạo điểm và phân bố khác nhau:

| Nguồn | Loại điểm thường gặp | Chiều tốt hơn | Vấn đề khi ghép |
|---|---|---|---|
| Vector search | Cosine similarity | Cao hơn | Thang điểm phụ thuộc model, metric và adapter |
| Vector search | Cosine/Euclidean distance | Thấp hơn | Chiều ngược với similarity; phạm vi không giống nhau |
| Keyword search | BM25 hoặc biến thể | Cao hơn | Không bị giới hạn trong `[0,1]`; phân bố phụ thuộc corpus và truy vấn |
| Reranker | Relevance logit hoặc probability | Thường cao hơn | Logit có thể không phải xác suất đã hiệu chuẩn |
| Business rule | Điểm ưu tiên tự định nghĩa | Tùy quy tắc | Có thể là điểm phân loại, không phải độ liên quan ngữ nghĩa |

Ví dụ một lượt truy xuất có thể cho kết quả:

| Tài liệu | Cosine similarity | BM25 |
|---|---:|---:|
| A | 0.86 | 3.1 |
| B | 0.78 | 11.7 |
| C | 0.73 | 5.4 |

Nếu sắp xếp chung theo raw score, các giá trị BM25 lớn hơn sẽ lấn át điểm vector. Kết quả đó chỉ phản ánh đơn vị số học, không phản ánh tài liệu nào thực sự phù hợp hơn. Ngược lại, nếu chỉ ưu tiên vector score, tín hiệu khớp chính xác từ khóa, mã lỗi hoặc tên API có thể bị mất.

Ngay cả hai nguồn cùng trả điểm trong `[0,1]` cũng chưa chắc so sánh được. Một nguồn có thể tập trung điểm quanh `0.8–0.9`, nguồn khác quanh `0.2–0.4`; con số `0.8` không nhất thiết có cùng ý nghĩa về xác suất liên quan.

## 3. Xác định chiều điểm trước khi chuẩn hóa

Trước tiên phải biết điểm cao hay thấp là tốt. Nếu đảo chiều sai, tài liệu kém có thể được xếp lên đầu.

Ví dụ:

- Với cosine similarity, giá trị lớn hơn thường biểu thị vector gần nhau hơn.
- Với cosine distance hoặc Euclidean distance, giá trị nhỏ hơn biểu thị khoảng cách ngắn hơn.
- Với BM25, giá trị lớn hơn thường biểu thị mức khớp từ khóa cao hơn.
- Với reranker, cần đọc hợp đồng model để biết score là logit, probability hay một dạng relevance khác.

Không dùng một phép biến đổi chung cho mọi loại distance. Công thức `similarity = 1 - distance` chỉ hợp lệ khi metric và adapter định nghĩa distance có miền phù hợp. Ví dụ, Spring AI có adapter vector store chuẩn hóa một số kết quả thành relevance score; adapter khác có thể giữ thêm distance trong metadata. Hãy kiểm tra tài liệu của implementation cụ thể.

Trong Spring AI 2.1.0, `SearchRequest.similarityThreshold` được định nghĩa trong khoảng `[0,1]` và tài liệu vector store mô tả ngưỡng cao hơn tương ứng similarity cao hơn. Đây là ngưỡng cho truy vấn vector theo abstraction của Spring AI; không áp trực tiếp một giá trị như `0.7` lên raw BM25 hoặc một distance chưa được chuyển đổi.

## 4. Bảo toàn điểm gốc trong Spring AI Document

`Document` cung cấp `getScore()` và `Document.Builder.score(Double)`. Điểm có thể không tồn tại, vì vậy luôn xử lý trường hợp `null`. Khi thêm metadata hoặc chuyển đổi một `Document`, cần giữ score nếu nó vẫn còn ý nghĩa.

Ví dụ tạo một tài liệu có score:

```java
Document result = Document.builder()
    .id("chunk-17")
    .text("Readiness probe phải thành công trước khi nhận traffic.")
    .metadata("source_id", "deployment-guide")
    .metadata("retrieval_source", "vector")
    .score(0.86)
    .build();
```

Ví dụ bổ sung metadata mà vẫn giữ ID, nội dung và score từ tài liệu đã truy xuất:

```java
Document enriched = retrievedDocument.mutate()
    .metadata("retrieval_source", "vector")
    .score(retrievedDocument.getScore())
    .build();
```

`mutate()` tạo builder từ tài liệu hiện tại để cập nhật có chọn lọc. Việc gọi `.score(...)` tường minh giúp người đọc thấy score đang được bảo toàn. Nếu điểm gốc là distance thấp-hơn-tốt-hơn, không nên gắn distance thô vào trường `Document.score` rồi coi nó là relevance score; hãy giữ distance trong cấu trúc riêng hoặc metadata có tên rõ ràng.

### Dùng cấu trúc trung gian để giữ nhiều điểm

Khi một tài liệu đến từ nhiều nguồn, `Document.score` chỉ là một trường điểm. Để không làm mất điểm gốc của từng nguồn, có thể dùng một cấu trúc trung gian:

```java
enum ScoreDirection {
    HIGHER_IS_BETTER,
    LOWER_IS_BETTER
}

record ScoredCandidate(
    Document document,
    String source,
    String metric,
    Double rawScore,
    ScoreDirection direction,
    int rank
) {}
```

Giữ `ScoredCandidate` trong quá trình hợp nhất để mỗi nguồn có score, metric và rank riêng. Sau khi chọn được một fused score, ứng dụng có thể tạo `Document` mới bằng `document.mutate().score(fusedScore).build()` nếu fused score được định nghĩa theo chiều cao-hơn-tốt-hơn. Điểm gốc vẫn nằm trong cấu trúc trung gian hoặc bản ghi audit.

Nếu cần lưu một vài điểm nguồn vào metadata của `Document`, hãy dùng tên phân biệt như `vector_raw_score`, `bm25_raw_score` và `reranker_raw_score`, cùng kiểu số đơn giản mà vector store hỗ trợ. Với nhiều nguồn động hoặc cần giữ đầy đủ provenance, cấu trúc trung gian rõ ràng hơn việc tạo metadata key tùy ý.

## 5. Chuẩn hóa điểm bằng Min-Max

Min-max chuyển điểm của một nguồn về `[0,1]` dựa trên giá trị nhỏ nhất và lớn nhất trong tập ứng viên của chính nguồn đó.

Với điểm mà giá trị cao hơn là tốt hơn:

\[
s_{norm} = \frac{s - s_{min}}{s_{max} - s_{min}}
\]

Với distance mà giá trị thấp hơn là tốt hơn, đảo chiều trước hoặc dùng công thức tương đương:

\[
s_{norm} = \frac{d_{max} - d}{d_{max} - d_{min}}
\]

Ví dụ chuẩn hóa BM25 trong một truy vấn có ba ứng viên `3.1`, `11.7` và `5.4`:

| Tài liệu | BM25 gốc | BM25 min-max |
|---|---:|---:|
| A | 3.1 | 0.00 |
| B | 11.7 | 1.00 |
| C | 5.4 | 0.27 |

Nếu vector similarity lần lượt là `0.86`, `0.78`, `0.73`, điểm vector min-max là:

| Tài liệu | Cosine similarity | Vector min-max |
|---|---:|---:|
| A | 0.86 | 1.00 |
| B | 0.78 | 0.38 |
| C | 0.73 | 0.00 |

Sau chuẩn hóa, có thể kết hợp theo trọng số nếu trọng số đã được đánh giá:

\[
s_{fused} = w_v s_{vector} + w_k s_{keyword},
\quad w_v + w_k = 1
\]

Nếu hai trọng số đều là `0.5`, điểm minh họa sẽ là A `0.50`, B khoảng `0.69`, C khoảng `0.14`; B đứng đầu nhờ tín hiệu từ khóa mạnh, còn A vẫn được giữ nhờ vector similarity. Đây chỉ là ví dụ tính toán, không phải bộ trọng số mặc định cho mọi ứng dụng.

### Giới hạn của Min-Max

- Một outlier có thể kéo giãn khoảng điểm và làm các ứng viên còn lại tụ lại gần nhau.
- Nếu tất cả điểm bằng nhau, mẫu số bằng 0; cần quy định một giá trị trung tính giống nhau cho cả nhóm hoặc bỏ tín hiệu đó khỏi lượt hợp nhất.
- Điểm chuẩn hóa phụ thuộc tập ứng viên của từng truy vấn; `0.8` trong truy vấn này không nhất thiết tương đương `0.8` trong truy vấn khác.
- Khi candidate pool thay đổi, min/max thay đổi và thứ hạng có thể đổi dù điểm của một tài liệu không đổi.
- Nếu tài liệu không xuất hiện trong một nguồn, đừng giả định raw score của nó bằng `0` rồi chuẩn hóa như một kết quả thật. Quy định rõ nguồn đó không đóng góp, hoặc cách phân bổ lại trọng số trên các nguồn có kết quả.

Vì vậy, Min-Max phù hợp để kết hợp các danh sách ứng viên trong cùng một truy vấn khi đã kiểm soát candidate pool. Nó không tự tạo ra xác suất liên quan có thể so sánh giữa các truy vấn.

## 6. Các cách chuẩn hóa và hiệu chuẩn khác

Min-Max không phải lựa chọn duy nhất. Tùy đặc tính dữ liệu, có thể cân nhắc:

| Phương pháp | Cách làm | Điểm cần lưu ý |
|---|---|---|
| Z-score | Trừ trung bình và chia độ lệch chuẩn của nguồn | Có thể âm; nhạy với phân bố và số lượng ứng viên nhỏ |
| Percentile | Chuyển điểm thành phân vị trong danh sách của nguồn | Giữ vị trí tương đối, không thể hiện khoảng cách điểm |
| Rank normalization | Chuyển thứ hạng thành điểm, ví dụ `1/rank` | Bỏ qua độ lớn chênh lệch giữa các score |
| Logistic/sigmoid | Ánh xạ điểm qua hàm đã chọn hoặc đã học | Tham số phải được hiệu chỉnh; sigmoid tùy ý không tạo calibration |
| Learned calibration | Học ánh xạ score thành xác suất/độ liên quan trên dữ liệu gán nhãn | Cần dữ liệu đánh giá đại diện và theo dõi drift |

Nếu mục tiêu chỉ là ghép thứ hạng, dùng rank fusion thường đơn giản hơn việc cố biến mọi raw score thành cùng một thang. Nếu cần một ngưỡng có ý nghĩa như “xác suất tài liệu liên quan ít nhất 0.8”, phải có calibration trên dữ liệu gán nhãn; không thể suy ra điều đó chỉ từ min-max hoặc sigmoid tùy ý.

## 7. Hợp nhất theo thứ hạng với Reciprocal Rank Fusion

Reciprocal Rank Fusion (RRF) không so sánh raw score. Nó cộng đóng góp dựa trên thứ hạng của tài liệu trong từng danh sách:

\[
RRF(d) = \sum_{i=1}^{m} \frac{1}{k + rank_i(d)}
\]

Trong đó:

- `d` là tài liệu cần xếp hạng.
- `m` là số nguồn truy xuất.
- `rank_i(d)` là thứ hạng của tài liệu trong nguồn `i`, bắt đầu từ 1.
- `k` là hằng số làm giảm chênh lệch giữa các vị trí đầu và cuối; cần chọn qua đánh giá.

Nếu tài liệu không xuất hiện trong một danh sách, nguồn đó không đóng góp điểm cho tài liệu trong danh sách ấy. Tài liệu được xếp cao ở nhiều nguồn sẽ tích lũy nhiều đóng góp.

Ví dụ:

| Tài liệu | Rank vector | Rank keyword |
|---|---:|---:|
| A | 1 | 3 |
| B | 2 | 1 |
| C | 3 | 4 |
| D | 4 | 2 |

Với `k = 60`, RRF cho kết quả xấp xỉ:

| Tài liệu | RRF |
|---|---:|
| B | 0.03252 |
| A | 0.03227 |
| D | 0.03175 |
| C | 0.03150 |

B đứng đầu vì có thứ hạng tốt ở cả vector và keyword. RRF score là điểm hợp nhất phục vụ sắp xếp; nó không phải xác suất tài liệu trả lời đúng câu hỏi.

Có thể dùng RRF có trọng số khi một nguồn đáng tin hơn trong miền cụ thể:

\[
WRRF(d) = \sum_{i=1}^{m} \frac{w_i}{k + rank_i(d)}
\]

Trọng số phải được chọn dựa trên tập đánh giá, không chỉ theo cảm giác. Nếu một nguồn thường xuyên có lỗi hoặc dữ liệu kém cập nhật, cần giải quyết chất lượng nguồn trước khi tăng trọng số.

## 8. Giữ thứ hạng và score qua bước hợp nhất

Một pipeline hợp nhất nên giữ cả danh sách gốc lẫn kết quả cuối:

```mermaid
flowchart TD
    A[Query] --> B[Vector retriever]
    A --> C[Keyword retriever]
    B --> D[Giữ raw score, metric, direction, rank]
    C --> E[Giữ raw score, metric, direction, rank]
    D --> F[Chuẩn hóa hoặc rank fusion]
    E --> F
    F --> G[Khử trùng lặp và tie-break]
    G --> H[Đặt fused score]
    H --> I[Danh sách Document đã hợp nhất]
```

Không nên ghi đè raw score ngay khi nhận kết quả. Hãy tạo bản ghi ứng viên chứa score gốc, rồi tính `normalizedScore` hoặc `fusedScore` thành trường riêng. Sau khi xếp hạng, có thể chuyển fused score vào `Document.score` để các bước sau dùng một giá trị thống nhất.

Ví dụ skeleton Java:

```java
record RankedHit(
    Document document,
    String source,
    String metric,
    Double rawScore,
    ScoreDirection direction,
    int rank
) {}

record FusedHit(
    Document document,
    double fusedScore,
    Map<String, Double> sourceScores
) {}

List<FusedHit> fused = rankFusion.merge(vectorHits, keywordHits);

List<Document> results = fused.stream()
    .map(hit -> hit.document().mutate()
        .score(hit.fusedScore())
        .metadata("fusion_method", "rrf")
        .build())
    .toList();
```

`rankFusion.merge` là logic của ứng dụng. `sourceScores` có thể được lưu trong log/trace hoặc kho đánh giá riêng; không bắt buộc nhét toàn bộ map vào metadata của vector store. Nếu cần giữ metadata trên `Document`, chỉ lưu những trường đơn giản và có quy ước rõ. Điểm gốc vẫn phải được giữ ở `RankedHit` hoặc bản ghi audit trước khi tạo danh sách cuối.

Khi hợp nhất cùng một chunk từ nhiều nguồn, khóa khử trùng lặp nên dựa trên ID ổn định cùng source version. Không gộp hai tài liệu có cùng nội dung nhưng thuộc tenant, quyền hoặc phiên bản khác nhau. Nếu hai nguồn trả cùng một chunk nhưng một nguồn có metadata provenance đầy đủ hơn, chọn bản đầy đủ hơn hoặc hợp nhất metadata theo quy tắc đã kiểm thử.

## 9. Tie-break và trường hợp thiếu score

Không phải mọi nguồn đều trả score. Một nguồn có thể chỉ trả danh sách theo thứ tự, hoặc adapter có thể trả `Document.getScore() == null`. Cần quy định cách xử lý thay vì gán `0.0` một cách tùy tiện.

- Nếu nguồn chỉ có thứ hạng, dùng rank fusion; không tự tạo raw score giả.
- Nếu một kết quả thiếu score nhưng có thứ hạng đáng tin cậy, vẫn có thể dùng rank của nó.
- Nếu không có cả score lẫn rank, cần xác định một thứ tự mặc định hoặc loại kết quả theo hợp đồng của nguồn.
- Không coi `null` tương đương score thấp nhất nếu chưa có chính sách rõ ràng.
- Khi fused score bằng nhau, dùng tie-break ổn định như rank tốt nhất, độ ưu tiên nguồn đã định nghĩa, rồi `Document.id`.

Thứ tự đầu vào của collection không phải tie-break đáng tin cậy nếu provider không bảo đảm thứ tự. Sắp xếp ổn định giúp kết quả dễ tái hiện, giảm dao động giữa các lần chạy và thuận tiện khi debug.

## 10. Threshold phải áp dụng đúng thang đo

Ngưỡng lọc thường được dùng để bỏ kết quả yếu trước khi hợp nhất. Tuy nhiên, mỗi nguồn cần ngưỡng riêng nếu raw score khác metric hoặc khác phân bố.

Ví dụ:

- Vector adapter có similarity score trong `[0,1]` và dùng `SearchRequest.similarityThreshold` theo hợp đồng Spring AI.
- Keyword retriever dùng BM25; ngưỡng BM25 cần được đánh giá theo corpus và thuật toán search.
- Reranker có logit; không coi logit `0.7` là xác suất 70% nếu chưa hiệu chuẩn.
- Distance thấp-hơn-tốt-hơn cần ngưỡng theo distance và đúng metric, không dùng ngưỡng similarity trực tiếp.

Nếu lọc quá sớm, tài liệu có thể bị loại khỏi một nguồn trước khi nguồn khác có cơ hội bổ sung tín hiệu. Có thể lấy candidate pool đủ rộng, hợp nhất rồi mới áp dụng ngưỡng fused score đã được đánh giá. Với yêu cầu bảo mật hoặc trạng thái tài liệu, filter metadata bắt buộc vẫn cần thực hiện ngay trong truy vấn; không trì hoãn kiểm soát quyền đến sau hợp nhất.

## 11. Đánh giá chiến lược hợp nhất

Không có một phương pháp luôn tốt nhất. Hãy so sánh các cách ghép trên cùng một bộ câu hỏi có bằng chứng chuẩn.

| Phương pháp | Khi nên thử | Rủi ro cần theo dõi |
|---|---|---|
| Chọn một nguồn làm chính | Nguồn đó đã đủ tốt và ổn định | Bỏ lỡ tín hiệu bổ sung từ nguồn khác |
| Min-Max + weighted sum | Điểm có phân bố đủ ổn định và có thể chuẩn hóa | Nhạy outlier và candidate pool |
| Z-score/percentile | Muốn so sánh vị trí tương đối trong từng nguồn | Mẫu nhỏ hoặc phân bố thay đổi làm điểm dao động |
| RRF | Nguồn có score không cùng thang nhưng rank đáng tin | Bỏ qua khoảng cách giữa các score và có thể coi nguồn ngang trọng số |
| Learned calibration/fusion | Có đủ dữ liệu relevance đã gán nhãn | Cần duy trì dữ liệu, kiểm tra overfit và drift |

Các metric nên theo dõi gồm Recall@k, Precision@k, MRR và nDCG@k. Với câu hỏi cần nhiều đoạn bằng chứng, thêm Evidence Recall@k. Đo riêng chất lượng của từng nguồn, kết quả sau fusion và câu trả lời cuối cùng để biết phần cải thiện đến từ đâu.

Nên đánh giá theo nhóm truy vấn: câu hỏi ngữ nghĩa, mã lỗi hoặc identifier chính xác, câu hỏi đa ngôn ngữ, câu hỏi nhiều bước và câu hỏi không có đáp án. Một phương pháp có thể cải thiện trung bình nhưng làm giảm đáng kể chất lượng ở nhóm quan trọng.

## 12. Quan sát và lưu dấu vết score

Để giải thích một kết quả, trace nên cho biết:

- Query ID và phiên bản cấu hình retrieval.
- Nguồn nào đã chạy và nguồn nào lỗi hoặc timeout.
- Candidate ID, raw score, metric, chiều điểm và rank của từng nguồn.
- Quy tắc chuẩn hóa hoặc fusion, trọng số và phiên bản tham số.
- Fused score, thứ hạng cuối và lý do tie-break nếu có.
- Tài liệu nào thực sự được đưa vào context sau giới hạn token.

Không cần ghi toàn bộ nội dung tài liệu hoặc câu hỏi nhạy cảm vào log. Có thể dùng ID, metadata đã che và điểm số để chẩn đoán. Nếu cần lưu dữ liệu phục vụ đánh giá offline, dùng kho có kiểm soát truy cập và thời hạn lưu giữ rõ ràng.

Không dùng tên metadata chung như `score` để lưu lẫn distance nghiệp vụ, điểm BM25 và điểm vector. Với PgVector trong các phiên bản Spring AI hiện hành, `distance` có thể là metadata kỹ thuật do adapter sử dụng; nếu tài liệu nguồn đã có field trùng tên, hãy tránh xung đột và dùng `Document.getScore()` cho relevance score theo API được cung cấp.

## 13. Lỗi thường gặp

| Biểu hiện | Nguyên nhân | Cách xử lý |
|---|---|---|
| Kết quả BM25 luôn đứng trên vector | Sắp xếp trực tiếp raw score khác thang | Chuẩn hóa theo nguồn hoặc dùng RRF |
| Tài liệu xa nhất đứng đầu | Đã nhầm chiều distance với similarity | Khai báo `score_direction` và đảo chiều đúng |
| Điểm thay đổi mạnh giữa các truy vấn | Dùng min-max theo candidate pool rồi so sánh xuyên truy vấn | Không coi normalized score theo truy vấn là xác suất toàn cục |
| Nhiều kết quả bằng điểm | Làm tròn score quá sớm hoặc nguồn không phân biệt được | Giữ độ chính xác gốc và dùng tie-break ổn định |
| Score bị mất sau khi thêm metadata | Tạo `Document` mới mà không sao chép score | Dùng `mutate()` hoặc truyền score tường minh |
| `null` score bị coi là 0 | Không xử lý score thiếu | Dùng rank nếu có hoặc quy định fallback riêng |
| RRF ưu tiên nguồn nhiễu | Trọng số và candidate depth không phù hợp | Đánh giá theo nhóm truy vấn, điều chỉnh trọng số và giới hạn ứng viên |
| Threshold loại mất tài liệu tốt | Dùng chung ngưỡng cho metric khác nhau | Đặt threshold riêng hoặc áp dụng sau fusion đã hiệu chuẩn |
| Fused score bị hiểu như xác suất | Không phân biệt score hợp nhất với calibration | Đặt tên rõ và chỉ diễn giải là thứ hạng/điểm hợp nhất |

## 14. Quy trình triển khai

Khi xây dựng result merging, hãy bắt đầu bằng việc ghi rõ hợp đồng điểm của từng retriever: nguồn, metric, chiều tốt hơn, phạm vi và cách xử lý score thiếu. Giữ raw score và rank ngay khi nhận kết quả. Sau đó chọn một phương pháp phù hợp: RRF nếu chỉ tin thứ hạng; chuẩn hóa và weighted sum nếu phân bố điểm có thể được kiểm soát; learned fusion nếu có đủ dữ liệu relevance đã gán nhãn.

Tiếp theo, khử trùng lặp theo ID và phiên bản, áp dụng tie-break ổn định, rồi gắn fused score vào kết quả cuối nếu các bước sau cần dùng. Đánh giá retrieval bằng bộ câu hỏi chuẩn và kiểm tra cả context cuối cùng sau khi giới hạn token. Lưu lại tham số fusion để có thể tái hiện một kết quả cụ thể.

Giữ nguyên score gốc giúp bảo toàn bằng chứng về cách từng nguồn đánh giá tài liệu. Chuẩn hóa hoặc fusion chỉ nên tạo thêm một góc nhìn phục vụ xếp hạng; nó không được làm mất metric ban đầu hoặc biến một con số chưa hiệu chuẩn thành xác suất đáng tin cậy.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — Vector Databases và SearchRequest](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.1.0 — Document API](https://docs.spring.io/spring-ai/docs/2.1.0-SNAPSHOT/api/org/springframework/ai/document/Document.html)
- [Spring AI 2.1.0 — Document.Builder API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/document/Document.Builder.html)
- [Spring AI — Vector Store Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
