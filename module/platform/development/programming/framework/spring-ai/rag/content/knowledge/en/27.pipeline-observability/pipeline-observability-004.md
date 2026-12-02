# Theo dõi điểm truy xuất và tỷ lệ dẫn nguồn hợp lệ theo tập kiểm chứng

Một hệ thống RAG có thể trả lời trôi chảy nhưng vẫn suy giảm chất lượng mà dashboard latency không phát hiện được. Vector store vẫn phản hồi nhanh, chat model vẫn sinh đủ token, nhưng các chunk được truy xuất ngày càng ít liên quan; hoặc câu trả lời vẫn có citation nhưng một phần citation không trỏ đến bằng chứng đã dùng, sai phiên bản hay không hỗ trợ claim tương ứng. Vì vậy, observability của RAG cần theo dõi cả tín hiệu vận hành lẫn chất lượng retrieval và citation.

Bài học này tập trung vào hai nhóm tín hiệu: **điểm truy xuất** và **tỷ lệ dẫn nguồn hợp lệ**. Điểm truy xuất giúp quan sát mức liên quan mà retriever hoặc reranker gán cho candidate. Tỷ lệ dẫn nguồn hợp lệ cho biết citation có ánh xạ đúng về bằng chứng và đáp ứng các điều kiện kiểm chứng hay không. Cả hai cần được đo trên một tập câu hỏi có nhãn, sau đó đối chiếu với dữ liệu production được lấy mẫu có kiểm soát.

Bài học thuộc chương **Quan sát pipeline** của module **SPRING_AI_RAG**. Module hướng dẫn xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, kết hợp nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. Nội dung chú trọng đánh giá chất lượng câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

Sau bài học, người học có thể:

- Phân biệt similarity score, distance score và reranker score.
- Chuẩn hóa cách diễn giải điểm truy xuất mà không coi score là xác suất đúng.
- Xây dựng tập kiểm chứng có nhãn cho query, evidence và citation.
- Theo dõi phân phối score, tỷ lệ kết quả rỗng và các chỉ số Recall@k, Precision@k, MRR, nDCG.
- Định nghĩa tỷ lệ citation hợp lệ theo các lớp kiểm tra có mẫu số rõ ràng.
- Phân biệt citation tồn tại, citation thuộc request, citation đúng nguồn và citation hỗ trợ claim.
- Instrument metrics bằng Micrometer và liên kết request bằng tracing.
- Phát hiện score drift, retrieval regression và citation failure.
- Đánh giá thay đổi retriever, embedding, threshold hoặc prompt trên cùng tập kiểm chứng.

## 1. Vì sao phải theo dõi cả điểm truy xuất và citation?

Retrieval là bước chọn bằng chứng đầu vào cho generation. Nếu retriever trả về các đoạn không liên quan, model có thể trả lời sai dù prompt được viết tốt. Nếu retriever tìm đúng đoạn nhưng metadata citation bị mất hoặc ánh xạ nhầm, người đọc không thể xác minh câu trả lời.

Hai nhóm tín hiệu bổ sung cho nhau:

| Nhóm tín hiệu | Câu hỏi cần trả lời | Ví dụ lỗi |
|---|---|---|
| Retrieval score | Candidate được xếp hạng có mức liên quan như kỳ vọng không? | Score giảm, top-k không còn chứa đoạn chuẩn |
| Retrieval quality | Bằng chứng đúng có xuất hiện và đứng ở vị trí phù hợp không? | Recall@k giảm sau khi đổi embedding model |
| Citation validity | Citation có trỏ đến evidence hợp lệ trong request không? | Model sinh citation ID không tồn tại |
| Citation support | Evidence được dẫn có thực sự hỗ trợ claim không? | Citation mở đúng tài liệu nhưng trỏ sai điều khoản |
| Source validity | Nguồn, version và vị trí có phù hợp câu hỏi không? | Citation dùng bản chính sách đã hết hiệu lực |

Chỉ theo dõi score không đủ để biết câu trả lời đúng. Chỉ theo dõi citation có định dạng hợp lệ cũng không chứng minh claim được hỗ trợ. Cần một tập kiểm chứng có ground truth để nối retrieval, citation và chất lượng câu trả lời.

## 2. Phân biệt các loại điểm truy xuất

Không phải mọi backend đều dùng cùng một ý nghĩa hoặc thang điểm. Một số trả về similarity score, một số trả về distance, một số adapter chuyển đổi distance thành relevance score. Reranker có thể dùng một mô hình và thang điểm hoàn toàn khác.

| Loại điểm | Ý nghĩa thường gặp | Hướng tốt hơn |
|---|---|---|
| Cosine similarity | Mức gần nhau về hướng giữa hai vector | Thường cao hơn tốt hơn |
| Dot product | Tích vô hướng giữa hai vector | Thường cao hơn tốt hơn, phụ thuộc chuẩn hóa vector |
| Euclidean distance | Khoảng cách hình học giữa hai vector | Thường thấp hơn tốt hơn |
| Backend relevance score | Điểm đã được adapter chuyển đổi hoặc chuẩn hóa | Phụ thuộc hợp đồng của backend/adapter |
| Reranker score | Mức liên quan do mô hình reranker đánh giá query-document | Phụ thuộc model; không nhất thiết cùng thang với vector score |

Không nên giả định score nằm trong khoảng 0–1 hoặc có thể diễn giải như xác suất. Một score `0.82` không có nghĩa tài liệu đúng với xác suất 82%. Điểm còn phụ thuộc embedding model, cách chuẩn hóa vector, metric distance, index, dữ liệu và adapter.

### 2.1. Chuẩn hóa cách diễn giải trước khi ghi metric

Trong ứng dụng, nên lưu cả giá trị gốc và mô tả score:

- `rawScore`: giá trị backend trả về.
- `scoreType`: `COSINE_SIMILARITY`, `COSINE_DISTANCE`, `EUCLIDEAN_DISTANCE`, `RERANKER` hoặc loại đã định nghĩa.
- `normalizedRelevance`: giá trị đã chuyển sang hướng thống nhất nếu có phép biến đổi hợp lệ.
- `scoreModelVersion`: embedding/reranker model và cấu hình liên quan.

Chỉ tạo `normalizedRelevance` khi biết chính xác phép biến đổi. Không dùng một công thức chung để đổi mọi distance thành similarity. Nếu không có cách chuẩn hóa đáng tin cậy, hãy theo dõi score gốc theo từng backend và score type, không gộp chúng vào một histogram.

### 2.2. Không so sánh score giữa các model một cách trực tiếp

Khi thay embedding model, dimension hoặc distance metric, phân phối score có thể thay đổi ngay cả khi retrieval quality không đổi hoặc tốt hơn. Tương tự, reranker mới có thể tạo score ở thang khác. Vì vậy:

- Gắn model/version và backend vào trace hoặc nhóm metric có cardinality thấp.
- So sánh score trong cùng cấu hình trước/sau.
- Dùng ground truth metrics để so sánh chất lượng giữa các cấu hình.
- Hiệu chỉnh lại threshold khi thay model, corpus hoặc index.

## 3. Tập kiểm chứng là nền tảng của quan sát chất lượng

Tập kiểm chứng (evaluation/validation dataset) là tập câu hỏi có nhãn và bằng chứng mong đợi, được quản lý độc lập với dữ liệu request production. Nó cho phép chạy lại cùng một câu hỏi qua các cấu hình retrieval khác nhau và so sánh kết quả.

Một test case nên có tối thiểu:

| Trường | Mục đích |
|---|---|
| `caseId` | Định danh test case ổn định |
| `question` | Câu hỏi dùng để truy xuất |
| `scope` | Tenant giả lập, loại tài liệu, thời điểm hoặc filter cần áp dụng |
| `expectedEvidenceIds` | Chunk hoặc evidence chuẩn có thể trả lời câu hỏi |
| `relevantEvidenceGrades` | Nhãn liên quan theo mức, ví dụ 0–3 |
| `expectedSources` | Source ID, version, trang/section mong đợi |
| `expectedClaims` | Các claim cần được hỗ trợ trong câu trả lời |
| `expectedStatus` | `ANSWERED`, `PARTIAL`, `INSUFFICIENT` hoặc `CONFLICTING` |
| `notes` | Hướng dẫn chấm và trường hợp biên |

Ví dụ test case minh họa:

```json
{
  "caseId": "leave-notice-001",
  "question": "Nhân viên cần đăng ký nghỉ phép trước bao lâu?",
  "scope": {
    "policyDate": "2026-11-15",
    "employeeType": "FULL_TIME"
  },
  "expectedEvidenceIds": [
    "HR-LEAVE:v4:chunk:0017",
    "HR-LEAVE:v4:chunk:0018"
  ],
  "relevantEvidenceGrades": {
    "HR-LEAVE:v4:chunk:0017": 3,
    "HR-LEAVE:v4:chunk:0018": 2
  },
  "expectedSources": [
    {"sourceDocumentId": "HR-LEAVE", "sourceVersion": "v4", "page": 12}
  ],
  "expectedStatus": "ANSWERED"
}
```

Ví dụ chỉ mô tả cấu trúc dữ liệu. ID, version và ngày phải trỏ đến snapshot được quản lý trong bộ đánh giá. Không dùng dữ liệu giả lập có vẻ giống nguồn thật làm ground truth production.

### 3.1. Đóng băng corpus và cấu hình đánh giá

Một bộ câu hỏi cố định vẫn có thể cho kết quả khác nhau nếu corpus hoặc index đã thay đổi. Mỗi lần chạy đánh giá nên ghi:

- Dataset version.
- Corpus snapshot hoặc source versions.
- Parser và chunker version.
- Embedding model/version và dimension.
- Vector store/backend, distance metric và index configuration.
- Metadata filter và thời điểm hiệu lực.
- `topK`, threshold, reranker và context budget.
- Prompt/evaluator version nếu đo citation hoặc answer quality.

Không so sánh hai lần chạy như một thí nghiệm có kiểm soát nếu đồng thời thay dataset, corpus và model mà không ghi lại cấu hình.

## 4. Theo dõi score theo thứ hạng

Score của candidate đầu tiên và candidate ở vị trí thứ mười có thể có ý nghĩa khác nhau. Hãy lưu score theo rank trong các lần replay tập kiểm chứng:

| Rank | Score | Nhãn ground truth | Diễn giải |
|---:|---:|---:|---|
| 1 | 0,91 | 3 | Bằng chứng trực tiếp, rất liên quan |
| 2 | 0,84 | 2 | Bằng chứng hỗ trợ một phần |
| 3 | 0,72 | 0 | Không liên quan dù score vẫn tương đối cao |
| 4 | 0,68 | 1 | Có liên quan gián tiếp |

Các score trong bảng chỉ minh họa. Trường hợp rank 3 có score cao nhưng nhãn 0 cho thấy score không thể thay thế đánh giá relevance. Nếu hiện tượng này tăng lên, có thể embedding model hoặc corpus đã thay đổi theo hướng làm mất khả năng phân biệt.

Nên phân tích:

- Score trung vị và các phân vị theo rank.
- Tỷ lệ query có score top-1 thấp hơn ngưỡng tham chiếu.
- Khoảng cách giữa score top-1 và top-2 (score margin), nếu score cùng thang.
- Tỷ lệ candidate có score cao nhưng nhãn không liên quan.
- Tỷ lệ evidence chuẩn xuất hiện trong top-k.
- Phân phối score theo loại câu hỏi, backend và model version.

Score margin chỉ là tín hiệu phụ. Một top-1 cách xa top-2 vẫn có thể sai nếu cả hai candidate đều không liên quan.

## 5. Chỉ số retrieval trên tập kiểm chứng

Score distribution mô tả tín hiệu nội bộ của retriever. Các chỉ số retrieval đánh giá trực tiếp kết quả so với nhãn chuẩn.

### 5.1. Hit Rate@k và Recall@k

`Hit Rate@k` đo tỷ lệ query có ít nhất một evidence liên quan trong top-k. `Recall@k` đo tỷ lệ evidence liên quan chuẩn được tìm thấy trong top-k.

\[
HitRate@k = \frac{\text{Số query có ít nhất một kết quả liên quan trong top-k}}{\text{Tổng số query}}
\]

\[
Recall@k = \frac{|Retrieved_k \cap Relevant|}{|Relevant|}
\]

Với mỗi query, có thể tính Recall@k rồi lấy trung bình trên dataset. Nếu mỗi query có số evidence chuẩn khác nhau, macro average giúp mỗi query có trọng số như nhau; micro average gộp toàn bộ evidence. Hãy nêu rõ cách tính trong báo cáo.

### 5.2. Precision@k

\[
Precision@k = \frac{|Retrieved_k \cap Relevant|}{k}
\]

Nếu retriever trả ít hơn k kết quả, cần quy định mẫu số dùng k hay số kết quả thực tế và giữ cùng quy ước trong mọi lần đánh giá. Precision thấp có thể làm context bị nhiễu; Recall thấp cho thấy bằng chứng cần thiết bị bỏ sót.

### 5.3. MRR và nDCG

Mean Reciprocal Rank (MRR) ưu tiên vị trí của kết quả liên quan đầu tiên:

\[
MRR = \frac{1}{N}\sum_{i=1}^{N}\frac{1}{rank_i}
\]

Normalized Discounted Cumulative Gain (nDCG@k) phù hợp khi dataset có nhãn relevance theo nhiều mức, ví dụ 0–3. Nó đánh giá cả thứ hạng và mức độ liên quan của từng candidate. Khi dùng nDCG, cần cố định cách tính gain và discount trong harness đánh giá.

### 5.4. Không dùng score trung bình làm đại diện duy nhất

Hai retriever có thể có score trung bình giống nhau nhưng chất lượng top-k khác nhau. Một retriever có score cao hơn không nhất thiết có Recall@k hoặc nDCG tốt hơn. Theo dõi score distribution cùng các chỉ số có ground truth.

## 6. Hiệu chỉnh threshold từ dữ liệu

Threshold có thể loại candidate có mức liên quan thấp, nhưng chọn threshold tùy ý dễ tạo hai lỗi:

- Threshold quá cao: loại mất bằng chứng đúng, làm Recall giảm.
- Threshold quá thấp: giữ nhiều candidate nhiễu, làm Precision và context quality giảm.

Quy trình hiệu chỉnh:

1. Chạy retrieval trên tập kiểm chứng với cấu hình cố định.
2. Gắn nhãn candidate theo mức relevance.
3. Vẽ hoặc tổng hợp precision/recall theo các threshold thử nghiệm.
4. Chọn threshold theo mục tiêu sản phẩm, ví dụ giữ Recall@k tối thiểu rồi tối ưu precision.
5. Kiểm tra riêng theo nhóm câu hỏi và tenant/scope phù hợp.
6. Đánh giá lại trên holdout set chưa dùng để chọn threshold.
7. Triển khai có theo dõi và khả năng rollback.

Không chọn threshold trên chính tập dùng để báo cáo kết quả cuối cùng mà không có holdout, vì có thể overfit vào benchmark. Khi đổi embedding model, index, corpus hoặc filter, cần hiệu chỉnh lại.

Nếu backend trả distance thấp hơn là tốt hơn, threshold phải được diễn giải theo chiều đó. Không sao chép cùng một con số giữa cosine similarity và Euclidean distance.

## 7. Phân biệt retrieval score với reranker score

Trong pipeline có reranking, có ít nhất hai thứ hạng:

1. Thứ hạng ban đầu từ vector search hoặc hybrid retrieval.
2. Thứ hạng sau khi reranker đánh giá lại cặp query-document.

Nên lưu riêng `retrievalRank`, `retrievalScore`, `rerankRank`, `rerankScore` và model version tương ứng. Không ghi đè score ban đầu bằng score reranker, vì khi đó khó phân tích bước nào cải thiện hoặc làm giảm chất lượng.

Đánh giá cả hai điểm:

- Recall@candidate trước rerank để biết bằng chứng có được tìm thấy không.
- MRR/nDCG sau rerank để biết bằng chứng được đưa lên vị trí tốt hơn không.
- Tỷ lệ evidence chuẩn bị loại bởi candidate threshold trước rerank.
- Tỷ lệ citation support sau context selection và generation.

Reranker không thể khôi phục evidence không nằm trong candidate set. Nếu Recall@candidate thấp, hãy điều tra query embedding, filter, topK hoặc corpus trước khi tăng kích thước reranker.

## 8. Định nghĩa tỷ lệ dẫn nguồn hợp lệ

“Citation hợp lệ” có thể mang nhiều ý nghĩa. Nếu chỉ kiểm tra citation ID tồn tại, metric sẽ không phát hiện citation trỏ sai trang hoặc không hỗ trợ claim. Nên tách thành các lớp:

| Lớp kiểm tra | Điều kiện hợp lệ | Câu hỏi |
|---|---|---|
| Syntax | Citation có cấu trúc parse được | Marker/JSON có đúng định dạng không? |
| Membership | Citation ID thuộc evidence registry của request | Model có tự tạo ID ngoài tập bằng chứng không? |
| Source integrity | Source ID và version ánh xạ đến snapshot thật | Nguồn có tồn tại và đúng version không? |
| Location integrity | Page/section/offset tồn tại trong snapshot | Vị trí có mở đúng đoạn không? |
| Authorization | User được phép dùng và mở nguồn | Citation có vượt tenant/ACL không? |
| Claim support | Evidence thực sự hỗ trợ claim được dẫn | Nguồn có chứng minh nhận định không? |

Nên báo cáo riêng tỷ lệ qua từng lớp thay vì gộp thành một con số duy nhất. Với các lớp kiểm tra bắt buộc, một citation chỉ được coi là hợp lệ hoàn toàn khi tất cả điều kiện cần thiết đều đạt.

## 9. Công thức citation validity rate

Một định nghĩa cơ bản cho citation hợp lệ ở cấp citation:

\[
CitationValidityRate = \frac{\text{Số citation vượt qua toàn bộ kiểm tra bắt buộc}}{\text{Tổng citation được sinh ra}}
\]

Nếu một câu trả lời không sinh citation nào, không nên tự động tính tỷ lệ bằng 1. Hãy ghi `NO_CITATIONS` hoặc `NOT_APPLICABLE`, rồi đánh giá riêng xem loại câu hỏi đó có yêu cầu citation hay không.

Có thể theo dõi các tỷ lệ thành phần:

\[
MembershipRate = \frac{\text{Citation ID thuộc evidence registry}}{\text{Tổng citation}}
\]

\[
SourceResolutionRate = \frac{\text{Citation resolve đúng source/version}}{\text{Citation cần resolve}}
\]

\[
LocationValidityRate = \frac{\text{Citation có page/section hợp lệ}}{\text{Citation có khai báo vị trí}}
\]

\[
ClaimSupportRate = \frac{\text{Citation được đánh giá hỗ trợ claim}}{\text{Citation được đánh giá ngữ nghĩa}}
\]

`ClaimSupportRate` cần rubric hoặc nhãn đánh giá ngữ nghĩa. Không thể suy ra chỉ từ việc URL mở thành công.

### 9.1. Citation validity khác citation coverage

Hai metric trả lời hai câu hỏi khác nhau:

- **Validity:** citation đã được tạo có đúng và dùng được không?
- **Coverage:** các claim cần dẫn nguồn có được gắn citation phù hợp không?

Một câu trả lời chỉ dẫn một claim dễ kiểm chứng có thể có validity 100% nhưng bỏ sót bốn claim quan trọng. Coverage thấp sẽ phát hiện thiếu sót này. Nên theo dõi cả citation validity, citation precision và citation coverage.

Với tập claim đã được gán nhãn, có thể định nghĩa:

\[
CitationCoverage = \frac{\text{Số claim cần dẫn có ít nhất một citation hợp lệ}}{\text{Tổng claim cần dẫn nguồn}}
\]

\[
CitationPrecision = \frac{\text{Số citation thực sự hỗ trợ claim được gắn}}{\text{Tổng citation được đánh giá ngữ nghĩa}}
\]

Coverage đo các claim bị bỏ sót; precision đo citation sai hoặc không liên quan. Nếu một claim cần nhiều nguồn cùng lúc để được hỗ trợ đầy đủ, tiêu chí “ít nhất một citation” cần được thay bằng điều kiện evidence set đầy đủ và được ghi rõ trong rubric. Khi mẫu số bằng 0, metric phải là `NOT_APPLICABLE`, không gán giá trị 1.

## 10. Xây dựng citation registry theo request

Backend nên tạo registry từ các `Document` đã qua retrieval, authorization, version filtering và context selection. Mỗi evidence có một ID ổn định trong phạm vi request:

```java
public record EvidenceReference(
    String evidenceId,
    String sourceDocumentId,
    String sourceVersion,
    String sourceSnapshotId,
    String chunkId,
    String title,
    Integer pageNumber,
    String sectionPath
) {}
```

Đây là DTO do ứng dụng định nghĩa. `evidenceId` có thể là `E1`, `E2`; backend giữ mapping đến source/version/chunk thật. Model chỉ được phép tham chiếu các ID đã cấp.

Khi nhận câu trả lời, validator kiểm tra citation ID thuộc registry của đúng request. Không tìm source bằng title do model tạo và không mở URL trực tiếp do model trả về. Resolver phải lấy URL hoặc nội dung từ backend sau khi kiểm tra quyền.

Ví dụ validator membership:

```java
public record ClaimResult(
    String text,
    List<String> evidenceIds
) {}

public record AnswerResult(
    String status,
    List<ClaimResult> claims
) {}

public List<String> findUnknownEvidenceIds(
        AnswerResult answer,
        Map<String, EvidenceReference> registry) {

    return answer.claims().stream()
        .flatMap(claim -> claim.evidenceIds().stream())
        .filter(evidenceId -> !registry.containsKey(evidenceId))
        .distinct()
        .toList();
}
```

Nếu danh sách trả về không rỗng, response có citation không hợp lệ về membership. Có thể từ chối render citation, đánh dấu answer cần kiểm tra hoặc yêu cầu model sửa output trong giới hạn retry. Không tự ánh xạ ID lạ sang nguồn “gần giống”.

## 11. Kiểm tra source, version và vị trí

Sau membership, kiểm tra metadata nguồn:

- `sourceDocumentId` có tồn tại trong registry tài liệu không?
- `sourceVersion` có đúng snapshot đã ingest không?
- Version có hiệu lực tại thời điểm câu hỏi không?
- `chunkId` có thuộc source/version đó không?
- `pageNumber`, `sectionPath` hoặc offset có nằm trong snapshot không?
- Nguồn có bị thu hồi hoặc đánh dấu không còn được sử dụng không?

Một citation trỏ đến tài liệu có thật nhưng version sai vẫn là citation không hợp lệ cho câu hỏi hiện tại. Ví dụ câu hỏi về chính sách có hiệu lực ngày 15/11 không thể dùng bản v5 chỉ được áp dụng từ ngày 01/12.

Nếu parser/chunker thay đổi, vị trí chunk có thể thay đổi dù source version giữ nguyên. Nên lưu `parserVersion`, `chunkerVersion` hoặc source snapshot để điều tra citation drift.

## 12. Kiểm tra authorization trong citation

Citation validity phải bao gồm quyền truy cập. Một citation có thể resolve đúng source nhưng user hiện tại không có quyền xem tài liệu đó.

Các quy tắc:

- Registry chỉ chứa evidence được phép dùng trong request.
- Citation ID được kiểm tra theo registry của đúng request, không dùng registry toàn cục.
- Khi resolve citation, kiểm tra ACL và tenant lại ở backend.
- Không tiết lộ title hoặc sự tồn tại của nguồn ngoài quyền.
- Nếu quyền thay đổi sau khi câu trả lời được tạo, link mở nguồn phải tuân theo quyền hiện tại.
- Không dùng citation URL do model tạo làm căn cứ authorization.

Theo dõi riêng `AUTHORIZATION_DENIED` và `SOURCE_NOT_FOUND`; không gộp hai trường hợp thành một lỗi kỹ thuật vì chúng có ý nghĩa bảo mật khác nhau. Metric tổng hợp không nên chứa user ID hoặc tenant ID làm label.

## 13. Kiểm tra citation có hỗ trợ claim không

Một citation có thể thuộc registry, đúng source/version và mở đúng trang nhưng vẫn không hỗ trợ claim. Ví dụ claim nói “được hoàn phí sau hai ngày”, trong khi trang được dẫn chỉ nói “đơn hàng giao trễ được ưu tiên xử lý”.

Đánh giá hỗ trợ claim cần:

1. Tách câu trả lời thành claim có thể kiểm chứng.
2. Ánh xạ từng claim đến một hoặc nhiều evidence ID.
3. Đọc nội dung evidence cùng ngữ cảnh cần thiết.
4. Gán nhãn `SUPPORTED`, `CONTRADICTED`, `INSUFFICIENT` hoặc `IRRELEVANT`.
5. Kiểm tra bằng rule xác định, LLM-as-a-judge đã hiệu chỉnh hoặc human review.

Không để evaluator chỉ nhìn title và metadata. Nó cần nội dung đoạn nguồn hoặc reference có thể đọc được, trong phạm vi quyền phù hợp.

LLM-as-a-judge có thể sai hoặc thiên lệch theo văn phong. Hãy kiểm tra độ đồng thuận với nhãn chuyên gia trên tập mẫu và không dùng judge làm lớp duy nhất cho quyết định rủi ro cao.

## 14. Instrument score bằng Micrometer

Micrometer `DistributionSummary` phù hợp để ghi phân phối các giá trị số như retrieval score. Có thể tạo metric theo backend, score type và stage; các tag cần có số lượng giá trị giới hạn.

Ví dụ service ghi score đã được adapter chuẩn hóa:

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class RetrievalScoreMetrics {

    private final MeterRegistry registry;

    public RetrievalScoreMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(
            String backend,
            String scoreType,
            double score) {

        if (!Double.isFinite(score)) {
            registry.counter(
                "rag.retrieval.score.invalid",
                "backend", backend,
                "score_type", scoreType
            ).increment();
            return;
        }

        DistributionSummary.builder("rag.retrieval.score")
            .description("Distribution of retrieval scores")
            .tag("backend", backend)
            .tag("score_type", scoreType)
            .publishPercentileHistogram()
            .register(registry)
            .record(score);
    }
}
```

`backend` và `scoreType` phải đến từ cấu hình có kiểm soát, không lấy chuỗi tùy ý từ query hoặc document. Với metric histogram, backend monitoring có thể tính phân vị trên cửa sổ thời gian; percentile client-side của `DistributionSummary` có semantics riêng và cần cấu hình rõ nếu sử dụng.

Không gắn `query`, `documentId`, `chunkId`, `userId` hoặc `tenantId` vào metric tag. Những giá trị này có cardinality cao và có thể nhạy cảm. Dùng trace ID hoặc log có kiểm soát để điều tra một request cụ thể.

### 14.1. Ghi score theo rank

Nếu cần phân tích score theo vị trí, có thể thêm `rank_bucket` với số mức hữu hạn như `1`, `2-5`, `6-10`, `11+`. Không tạo tag cho mọi rank nếu topK lớn và biến động.

Ví dụ:

```java
static String rankBucket(int rank) {
    if (rank == 1) return "1";
    if (rank <= 5) return "2-5";
    if (rank <= 10) return "6-10";
    return "11+";
}
```

Nếu cần phân tích chi tiết trên tập kiểm chứng, lưu từng candidate vào artifact đánh giá hoặc dataset kết quả offline thay vì tạo hàng nghìn metric series.

## 15. Instrument retrieval quality metrics

Metric online có thể ghi các tín hiệu vận hành và proxy:

- Số candidate được trả về.
- Tỷ lệ kết quả rỗng.
- Số candidate dưới threshold.
- Số candidate có score không hợp lệ.
- Top score hoặc score bucket.
- Thời gian retrieval và số lần retry.

Các metric như Recall@k, Precision@k, MRR và nDCG cần ground truth. Không thể tính chúng chính xác cho mọi request production nếu không biết evidence chuẩn. Hãy tính trên tập kiểm chứng định kỳ và trên mẫu production đã được gán nhãn.

Ví dụ counter kết quả rỗng:

```java
public void recordResultCount(
        MeterRegistry registry,
        String backend,
        int resultCount) {

    registry.summary(
        "rag.retrieval.result.count",
        "backend", backend
    ).record(resultCount);

    if (resultCount == 0) {
        registry.counter(
            "rag.retrieval.empty",
            "backend", backend
        ).increment();
    }
}
```

Để tính empty-result rate, lấy số request retrieval rỗng chia cho tổng request retrieval trong cùng cửa sổ và cùng phạm vi backend. Không chia số candidate rỗng cho tổng số candidate.

## 16. Instrument tỷ lệ citation hợp lệ

Sau khi validator phân loại citation, ghi counter theo kết quả có tập giá trị hữu hạn:

```java
public enum CitationValidationResult {
    VALID,
    UNKNOWN_EVIDENCE,
    SOURCE_MISMATCH,
    VERSION_INVALID,
    LOCATION_INVALID,
    AUTHORIZATION_DENIED,
    CLAIM_UNSUPPORTED,
    MALFORMED
}

public void recordCitationResult(
        MeterRegistry registry,
        CitationValidationResult result) {

    registry.counter(
        "rag.citation.validation",
        "result", result.name().toLowerCase(Locale.ROOT)
    ).increment();
}
```

Từ counter, dashboard có thể tính:

\[
CitationValidityRate = \frac{VALID}{VALID + INVALID}
\]

Trong đó `INVALID` là tổng các kết quả thất bại thuộc cùng cohort và cùng định nghĩa. Nếu một citation có thể có nhiều lỗi, cần chọn một primary failure reason hoặc ghi các dimension độc lập để tránh đếm một citation nhiều lần trong mẫu số.

Nên ghi thêm số câu trả lời có yêu cầu citation nhưng không tạo citation nào. Nếu chỉ đếm các citation được sinh, hệ thống có thể che giấu trường hợp model bỏ qua hoàn toàn việc dẫn nguồn.

### 16.1. Tách validity theo lớp

Một citation có thể qua membership nhưng thất bại ở claim support. Nên có metric riêng:

- `rag.citation.membership.valid`.
- `rag.citation.source.valid`.
- `rag.citation.location.valid`.
- `rag.citation.authorization.valid`.
- `rag.citation.claim_support`.
- `rag.answer.citation_required_but_missing`.

Đặt định nghĩa và mẫu số cho từng metric trong dashboard. Không so sánh tỷ lệ giữa hai release nếu cách phân loại hoặc denominator đã thay đổi mà chưa ghi chú.

## 17. Kết hợp Spring AI Document metadata và citation registry

Spring AI `Document` mang nội dung cùng metadata. Khi ingest, nên giữ các trường provenance ổn định để citation validator có thể xác minh:

```java
Map<String, Object> metadata = Map.of(
    "sourceDocumentId", "HR-LEAVE",
    "sourceVersion", "v4",
    "sourceSnapshotId", "hr-leave-v4-snapshot",
    "chunkId", "HR-LEAVE:v4:chunk:0017",
    "title", "Chính sách nghỉ phép",
    "pageNumber", 12,
    "sectionPath", "Nghỉ phép > Thời hạn đăng ký"
);

Document document = Document.builder()
    .id("HR-LEAVE:v4:chunk:0017")
    .text("Yêu cầu nghỉ phép cần được gửi trước ...")
    .metadata(metadata)
    .build();
```

Đoạn code minh họa metadata do ứng dụng quản lý; builder và cách lưu metadata phải tương thích với Spring AI version và vector store. Một số backend chỉ hỗ trợ metadata scalar hoặc có giới hạn kiểu dữ liệu. Có thể giữ cấu trúc citation đầy đủ trong kho metadata riêng, còn vector store lưu các khóa lọc và định danh cần thiết.

Sau retrieval, adapter của ứng dụng có thể tạo một `RetrievalHit` chứa `Document`, score gốc, score type và rank. Cách này giúp không phụ thuộc vào việc mọi vector store trả score theo cùng một API hoặc semantics.

```java
public record RetrievalHit(
    Document document,
    double rawScore,
    String scoreType,
    int rank
) {}
```

Không tự gán `rawScore` từ metadata do người upload cung cấp. Score phải đến từ kết quả retrieval/reranker đã được adapter xác nhận.

## 18. Replay tập kiểm chứng và lưu kết quả

Một evaluation runner nên chạy cùng một tập query qua retriever và ghi lại toàn bộ candidate có thứ hạng:

```java
public record CandidateEvaluation(
    String caseId,
    String evidenceId,
    int rank,
    double score,
    int relevanceGrade
) {}

public record RetrievalEvaluationRun(
    String datasetVersion,
    String corpusSnapshot,
    String retrieverVersion,
    List<CandidateEvaluation> candidates
) {}
```

Đây là DTO minh họa. Với mỗi query, runner:

1. Áp dụng cùng scope/filter như test case.
2. Gọi retriever với topK cố định.
3. Ánh xạ candidate về evidence ID chuẩn.
4. Gắn relevance grade từ ground truth.
5. Lưu rank và score gốc cùng score type.
6. Tính Hit Rate@k, Recall@k, Precision@k, MRR và nDCG.
7. Lưu cấu hình model, index, corpus và thời điểm chạy.

Kết quả nên là artifact có thể so sánh theo version, không phải metric tag cho từng case. Nhờ đó có thể xem query cụ thể nào regression mà không làm phình cardinality của metrics production.

## 19. Đánh giá citation trên cùng tập kiểm chứng

Sau khi retrieval và generation chạy trên test case, đánh giá citation theo các bước:

1. Parse citation ID trong output.
2. Kiểm tra membership với evidence registry.
3. Resolve source/version/page từ metadata.
4. Kiểm tra source và version đúng với expected sources.
5. Kiểm tra quyền truy cập trong test scope.
6. Đánh giá claim support bằng nhãn chuẩn hoặc evaluator.
7. Đo citation validity, citation precision và citation coverage.
8. Ghi trạng thái `ANSWERED`, `PARTIAL`, `INSUFFICIENT` hoặc `CONFLICTING`.

Tập kiểm chứng nên có các nhóm:

- Câu hỏi đủ bằng chứng với một nguồn.
- Câu hỏi cần nhiều nguồn.
- Câu hỏi thiếu dữ liệu và cần abstain.
- Câu hỏi có tài liệu trùng hoặc nhiều version.
- Câu hỏi có nguồn mâu thuẫn.
- Câu hỏi có nguồn ngoài quyền để kiểm tra tenant isolation.
- Câu hỏi có citation location hoặc version bị cố tình làm sai trong test fixture.

Không chỉ dùng câu hỏi dễ có một đoạn trả lời duy nhất. Các trường hợp thiếu dữ liệu, conflict và version history là nơi citation validator có giá trị lớn.

## 20. Theo dõi score drift

Score drift là thay đổi phân phối score theo thời gian hoặc giữa các cấu hình. Nguyên nhân có thể gồm:

- Embedding model hoặc version mới.
- Corpus thay đổi, thêm nhiều tài liệu mới hoặc xóa nguồn cũ.
- Parser/chunker thay đổi làm nội dung chunk khác.
- Index được rebuild hoặc tham số index thay đổi.
- Filter metadata hoặc topK thay đổi.
- Query distribution của người dùng thay đổi.
- Reranker model hoặc preprocessing thay đổi.

Một số tín hiệu:

- Trung vị và p10/p90 score top-1 thay đổi.
- Tỷ lệ query có top score dưới threshold tăng.
- Tỷ lệ empty retrieval tăng.
- Score gap top-1/top-2 thay đổi.
- Score tăng nhưng Recall@k hoặc nDCG giảm trên benchmark.
- Tỷ lệ candidate score cao nhưng không liên quan tăng.

Score drift không tự động đồng nghĩa quality drift. Hãy chạy lại tập kiểm chứng để xác định thay đổi có ảnh hưởng thực tế đến retrieval quality không.

## 21. Theo dõi citation validity drift

Citation validity có thể suy giảm khi:

- Prompt hoặc output schema thay đổi khiến model tạo ID sai.
- Context selection loại evidence nhưng prompt vẫn chứa citation reference cũ.
- Metadata bị mất qua vector store hoặc document transformation.
- Version mới được ingest nhưng citation resolver vẫn trỏ snapshot cũ.
- Parser/chunker thay đổi page/section offset.
- Model tạo URL hoặc page number tự do thay vì evidence ID.
- Authorization policy thay đổi nhưng citation registry không được cập nhật.

Hãy phân rã failure reason. Ví dụ `UNKNOWN_EVIDENCE` tăng thường gợi ý lỗi output mapping; `VERSION_INVALID` tăng có thể liên quan ingestion hoặc version filter; `CLAIM_UNSUPPORTED` tăng có thể do prompt, context hoặc generation.

Không gộp tất cả lỗi thành một `citation_invalid=true` nếu cần điều tra nguyên nhân. Có thể có một metric tổng hợp cho SLO và các counter chi tiết cho phân tích.

## 22. Kết hợp metrics, traces và evaluation artifacts

Ba loại dữ liệu phục vụ ba câu hỏi:

| Loại dữ liệu | Phạm vi | Dùng để |
|---|---|---|
| Metrics | Tổng hợp nhiều request theo cửa sổ thời gian | Theo dõi trend, SLO và cảnh báo |
| Traces | Một request cụ thể qua các stage | Tìm bottleneck và nguyên nhân của một lỗi |
| Evaluation artifacts | Một lần chạy trên tập câu hỏi có nhãn | So sánh chất lượng giữa model/config/corpus versions |

Metrics không nên chứa query hoặc document ID làm tag. Trace có thể mang `requestId`, stage và một số thuộc tính an toàn. Evaluation artifact có thể lưu case ID và evidence ID trong kho kiểm thử được kiểm soát truy cập.

Spring AI tích hợp observability qua Micrometer cho một số thành phần như chat model, embedding model và vector store tùy phiên bản/integration. Ứng dụng có thể bổ sung custom timers/counters cho score, evidence registry và citation validation. Hãy kiểm tra span thực tế của phiên bản đang dùng và tránh tạo metric trùng với observation có sẵn.

## 23. Cảnh báo và ngưỡng theo mục tiêu chất lượng

Không nên đặt ngưỡng cảnh báo chỉ từ một lần chạy hoặc một con số tùy ý. Hãy xác định SLO theo loại câu hỏi và rủi ro nghiệp vụ.

Ví dụ các điều kiện cảnh báo:

- Retrieval empty rate tăng đột ngột so với baseline.
- Recall@k hoặc nDCG trên benchmark giảm vượt mức cho phép sau release.
- Tỷ lệ top score dưới threshold tăng liên tục.
- Citation membership failure lớn hơn 0 trong luồng bắt buộc phải dẫn nguồn.
- Citation source/version/location failure tăng vượt ngưỡng.
- Claim support rate giảm trên tập kiểm chứng.
- Tỷ lệ answer không có citation tăng ở loại câu hỏi yêu cầu nguồn.
- Một tenant hoặc nhóm tài liệu có regression rõ rệt trong benchmark riêng.

Với kiểm soát bảo mật, citation trỏ đến nguồn ngoài quyền cần được coi là sự cố nghiêm trọng dù tỷ lệ tổng rất thấp. Với các metric chất lượng khác, nên dùng cửa sổ đủ lớn và kiểm tra sample count để tránh cảnh báo từ vài request.

## 24. Ví dụ đọc dashboard

Giả sử sau khi đổi embedding model, dashboard cho thấy:

| Chỉ số | Trước | Sau |
|---|---:|---:|
| Median top-1 score | 0,81 | 0,76 |
| Empty retrieval rate | 2,0% | 2,2% |
| Recall@5 trên benchmark | 94% | 87% |
| MRR@10 | 0,88 | 0,79 |
| Citation membership rate | 99,8% | 99,8% |
| Claim support rate | 96% | 89% |

Diễn giải:

1. Score top-1 giảm là tín hiệu cần điều tra, nhưng chưa đủ kết luận model mới kém.
2. Empty retrieval gần như không đổi, nghĩa là hệ thống vẫn tìm được kết quả cho phần lớn query.
3. Recall@5 và MRR giảm rõ trên tập kiểm chứng, cho thấy evidence chuẩn ít xuất hiện hoặc đứng thấp hơn.
4. Citation membership không đổi vì model vẫn tham chiếu ID hợp lệ.
5. Claim support giảm, cho thấy citation hợp lệ về membership không đồng nghĩa nội dung được dẫn hỗ trợ claim.

Hướng điều tra là embedding quality, preprocessing, dimension, query/document normalization và index configuration. Không nên chỉ hạ threshold để tăng số candidate nếu điều đó làm context nhiễu hơn.

Các số liệu trong bảng là ví dụ minh họa, không phải benchmark của Spring AI hoặc một provider cụ thể.

## 25. Bảo vệ dữ liệu khi quan sát

Observability có thể vô tình thu thập dữ liệu người dùng hoặc nội dung tài liệu. Cần phân biệt metric tổng hợp với dữ liệu chẩn đoán chi tiết.

- Không dùng raw query, user ID, tenant ID, source ID hoặc chunk ID làm metric tag.
- Không ghi toàn bộ document excerpt, prompt hoặc câu trả lời nhạy cảm vào trace mặc định.
- Dùng ID nội bộ hoặc trace correlation có thời hạn và quyền truy cập phù hợp.
- Lưu evaluation dataset trong vùng được quản lý, có kiểm soát quyền và retention.
- Không trộn dữ liệu của tenant khác nhau trong cùng một benchmark nếu policy không cho phép.
- Với LLM-as-a-judge, kiểm tra dữ liệu nào được gửi đến provider và áp dụng chính sách tương ứng.
- Không tiết lộ tên nguồn ngoài quyền trong dashboard hoặc cảnh báo.

Score có thể không chứa nội dung văn bản nhưng vẫn tiết lộ đặc điểm truy vấn hoặc nguồn nếu được liên kết với định danh nhạy cảm. Chỉ thu thập thuộc tính cần thiết cho mục đích vận hành và đánh giá.

## 26. Kiểm thử instrumentation và metric definitions

Metric cần có unit test để tránh sai mẫu số hoặc đếm trùng. Các trường hợp nên kiểm tra:

1. Score hữu hạn được ghi đúng backend và score type.
2. Score NaN hoặc vô hạn được đếm là invalid, không đưa vào histogram.
3. Một query có kết quả rỗng làm tăng empty counter đúng một lần.
4. Citation ID lạ làm tăng `UNKNOWN_EVIDENCE`.
5. Citation đúng ID nhưng sai version được phân loại `VERSION_INVALID`.
6. Citation đúng nguồn nhưng không hỗ trợ claim được phân loại riêng.
7. Câu trả lời không yêu cầu citation không bị tính là citation validity 100%.
8. Câu trả lời yêu cầu citation nhưng không tạo citation được tính vào missing-citation metric.
9. Một citation có nhiều lỗi không làm mẫu số bị đếm nhiều lần ngoài quy ước.
10. Metric tags chỉ chứa tập giá trị hữu hạn và không có dữ liệu nhạy cảm.

Nên có test tính metric trên một dataset nhỏ với kết quả mong đợi được tính thủ công. Ví dụ 8 citation, 7 citation hợp lệ theo toàn bộ rule thì validity rate phải là 87,5%; nếu một citation có hai failure reason, cần xác định cách đếm primary failure trước khi tính tổng.

## 27. Quy trình vận hành sau mỗi thay đổi

Khi thay embedding model, vector store, chunker, reranker, threshold hoặc prompt:

1. Chạy smoke test để xác nhận pipeline hoạt động.
2. Replay cùng dataset version và corpus snapshot.
3. So sánh score distribution trong cùng score type.
4. So sánh Recall@k, Precision@k, MRR/nDCG.
5. Chạy generation và đánh giá citation validity, coverage, claim support.
6. Kiểm tra nhóm câu hỏi thiếu dữ liệu và conflict.
7. So sánh latency, token, throughput và cost.
8. Chỉ triển khai khi đạt quality gate đã định nghĩa.
9. Theo dõi canary/production metrics và rollback nếu có regression.

Không thay nhiều thành phần cùng lúc nếu mục tiêu là tìm nguyên nhân. Nếu bắt buộc thay đồng thời, cần giữ experiment record và có cách tách tác động bằng các lần replay bổ sung.

## 28. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Score 0,9 nghĩa là 90% đúng | Score là tín hiệu theo metric/backend, không mặc định là xác suất |
| Score càng cao luôn càng tốt | Phải biết score type và chiều tốt hơn; distance có thể thấp mới tốt |
| Có thể so sánh score giữa hai embedding model | Thang điểm có thể thay đổi; so sánh bằng benchmark metrics |
| Retrieval score tốt chứng minh câu trả lời đúng | Cần kiểm tra relevance, evidence support và generation |
| Citation ID tồn tại nghĩa là citation hợp lệ | Còn phải kiểm tra source, version, location, authorization và claim support |
| Citation validity bằng citation coverage | Validity kiểm tra citation đã tạo; coverage kiểm tra claim cần dẫn có được dẫn không |
| Có thể tính Recall@k từ production không nhãn | Cần ground truth hoặc sample được gán nhãn |
| Một metric tổng hợp đủ giải thích lỗi | Cần failure reason và trace để tìm nguyên nhân |
| Metric tag có thể chứa document ID | Cardinality cao và rủi ro lộ dữ liệu; dùng trace/evaluation artifact |
| Score drift luôn là quality regression | Phải kiểm tra lại Recall@k, MRR/nDCG và citation trên tập kiểm chứng |
| LLM judge có thể tự xác nhận citation | Judge cần rubric, calibration và đối chiếu human labels |

## 29. Checklist triển khai

- [ ] Đã ghi rõ score type và chiều tốt hơn cho từng backend.
- [ ] Đã tách retrieval score khỏi reranker score.
- [ ] Đã lưu model/version, corpus snapshot và index configuration của mỗi evaluation run.
- [ ] Tập kiểm chứng có query, scope, expected evidence, source/version và nhãn relevance.
- [ ] Đã đo score distribution theo rank và score type.
- [ ] Đã đo Hit Rate@k, Recall@k, Precision@k, MRR hoặc nDCG.
- [ ] Threshold được hiệu chỉnh trên tập calibration và kiểm tra trên holdout.
- [ ] Citation registry được tạo từ evidence đã qua authorization và context selection.
- [ ] Citation ID được kiểm tra membership theo đúng request.
- [ ] Source, version, location và authorization được xác minh.
- [ ] Claim support được đánh giá riêng với citation syntax/membership.
- [ ] Đã định nghĩa citation validity, citation precision và citation coverage với mẫu số rõ ràng.
- [ ] Đã theo dõi missing citation và `NO_CITATIONS` riêng.
- [ ] Micrometer metrics dùng tag cardinality thấp, không chứa dữ liệu nhạy cảm.
- [ ] Traces liên kết stage; evaluation artifacts lưu chi tiết theo case.
- [ ] Có cảnh báo cho retrieval regression và citation failure theo mức độ rủi ro.
- [ ] Đã kiểm thử metric definitions, failure classification và denominator.
- [ ] Mỗi thay đổi model/index/prompt được replay trên cùng tập kiểm chứng.

Theo dõi điểm truy xuất và tỷ lệ dẫn nguồn hợp lệ cần một tập kiểm chứng có nhãn, định nghĩa metric rõ ràng và khả năng nối kết quả retrieval với evidence/citation của từng request. Hãy giữ score theo đúng loại và backend, đánh giá retrieval bằng Recall@k, Precision@k, MRR hoặc nDCG, rồi kiểm tra citation qua membership, source/version, vị trí, quyền truy cập và mức hỗ trợ claim. Micrometer giúp tổng hợp xu hướng; tracing giúp điều tra request; evaluation artifacts giúp so sánh cấu hình trên cùng dữ liệu. Khi cả ba lớp được quản lý nhất quán, nhóm phát triển có thể phát hiện suy giảm chất lượng sớm mà không đánh đổi quyền riêng tư hoặc độ tin cậy của câu trả lời.
