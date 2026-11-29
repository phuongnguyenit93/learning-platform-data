# Xác định thế nào là tài liệu liên quan với từng loại truy vấn nghiệp vụ

Một tài liệu có vector gần query vector chưa chắc là tài liệu giúp trả lời câu hỏi. Similarity search đo mức gần nhau trong không gian embedding; relevance đo mức hữu ích của tài liệu đối với ý định và yêu cầu cụ thể của truy vấn. Hai khái niệm có liên quan nhưng không đồng nhất.

Ví dụ, câu hỏi “Làm thế nào thu hồi quyền truy cập của nhân viên nghỉ việc?” có thể tìm được tài liệu nói nhiều về “quản lý danh tính”, nhưng tài liệu đó chỉ giải thích khái niệm IAM và không có quy trình thu hồi quyền. Vector similarity có thể cao vì từ vựng và ngữ cảnh gần nhau; về nghiệp vụ, tài liệu không đủ liên quan để làm bằng chứng trả lời.

Vì vậy, hệ thống embeddings và VectorStore cần định nghĩa relevance theo từng loại truy vấn. Một tài liệu được xem là liên quan khi nó đáp ứng mục đích tìm kiếm, phạm vi, điều kiện, mức chi tiết và yêu cầu thời gian của truy vấn. Định nghĩa này phải được viết thành tiêu chí có thể gán nhãn và đo lường, thay vì chỉ dựa vào cảm nhận rằng kết quả “có vẻ giống câu hỏi”.

Sau bài học, bạn có thể:

- Phân biệt semantic similarity với relevance theo nghiệp vụ.
- Phân loại query theo ý định và xác định tiêu chí relevance tương ứng.
- Xây dựng rubric gán nhãn tài liệu theo nhiều mức liên quan.
- Phân biệt relevance ở cấp chunk, document và source.
- Tạo query set có câu trả lời, câu hỏi nhiều phần và câu hỏi không có bằng chứng.
- Đánh giá retrieval bằng Recall@K, Precision@K, MRR, nDCG và các chỉ số coverage.
- Dùng kết quả đánh giá để cải thiện chunking, embedding, filter và retrieval pipeline trong Spring AI.

## 1. Similarity không đồng nghĩa với relevance

EmbeddingModel ánh xạ văn bản thành vector. VectorStore so sánh query vector với vector của các Document đã lưu theo metric như cosine, dot product hoặc Euclidean distance. Kết quả là danh sách các ứng viên được xếp hạng theo độ gần của vector.

Relevance trả lời một câu hỏi khác: “Tài liệu này có giúp giải quyết yêu cầu nghiệp vụ trong query hay không?”. Một tài liệu có thể gần về chủ đề nhưng không có bằng chứng cần thiết. Ngược lại, một tài liệu có cách diễn đạt khác nhưng chứa chính xác quy trình, điều kiện hoặc dữ kiện cần tìm.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Semantic similarity | Văn bản có gần nhau về ngữ nghĩa không? | Query về thu hồi quyền có vector gần tài liệu IAM |
| Relevance | Tài liệu có giúp trả lời đúng yêu cầu không? | Runbook thu hồi quyền có đúng các bước và vai trò |
| Authority | Nguồn có đủ thẩm quyền cho mục đích này không? | Chính sách đã được phê duyệt có giá trị hơn bản nháp |
| Freshness | Tài liệu có còn hiệu lực ở thời điểm truy vấn không? | Quy trình hiện hành được ưu tiên hơn bản đã thay thế |
| Authorization | Người dùng có quyền xem tài liệu không? | Tài liệu tenant khác bị loại dù nội dung rất phù hợp |

Các chiều authority, freshness và authorization cần được xem xét cùng relevance nhưng không nên gộp thành một điểm similarity. Ví dụ, tài liệu đúng chủ đề nhưng đã hết hiệu lực có thể không phù hợp với truy vấn yêu cầu quy trình hiện hành. Tài liệu đúng và mới nhưng người dùng không có quyền truy cập vẫn phải bị loại khỏi kết quả.

### Một ví dụ về kết quả gần nhưng không liên quan

Query: “Nhân viên nghỉ việc thì đội vận hành phải khóa tài khoản và thu hồi token trong bao lâu?”

| Tài liệu ứng viên | Mức gần chủ đề | Relevance nghiệp vụ |
|---|---|---|
| Tổng quan kiến trúc IAM | Cao | Thấp: chỉ giải thích khái niệm |
| Chính sách offboarding quy định SLA thu hồi quyền | Cao | Rất cao: có thời hạn và trách nhiệm |
| Hướng dẫn cấp tài khoản cho nhân viên mới | Cao | Thấp: cùng chủ đề vòng đời tài khoản nhưng ngược nghiệp vụ |
| Runbook thu hồi token và session | Khá cao | Cao: có thao tác kỹ thuật, có thể bổ sung cho chính sách |

Nếu chỉ dùng vector similarity, hệ thống có thể xếp tài liệu cấp tài khoản lên cao vì nội dung có nhiều thuật ngữ giống nhau. Rubric relevance phải nhận ra hướng hành động khác nhau.

## 2. Bắt đầu bằng ý định của truy vấn

Không nên dùng một định nghĩa “tài liệu liên quan” cho tất cả query. Mỗi loại truy vấn cần một tiêu chí thành công khác nhau.

| Loại truy vấn | Người dùng muốn gì? | Tài liệu liên quan cần có |
|---|---|---|
| Tra cứu sự kiện hoặc thuộc tính | Tìm một giá trị cụ thể | Đúng thực thể, thuộc tính, phiên bản và phạm vi |
| Hỏi đáp sự kiện | Nhận một câu trả lời trực tiếp | Bằng chứng nêu rõ dữ kiện được hỏi |
| Hướng dẫn quy trình | Biết phải thực hiện việc gì | Các bước đúng thứ tự, vai trò, điều kiện và ngoại lệ |
| Khắc phục sự cố | Chẩn đoán và xử lý lỗi | Triệu chứng, môi trường, nguyên nhân hoặc bước kiểm tra phù hợp |
| So sánh | Đối chiếu nhiều phương án | Có bằng chứng cho từng đối tượng theo cùng tiêu chí |
| Tổng hợp nhiều phần | Trả lời câu hỏi có nhiều ý | Tập bằng chứng bao phủ các phần cần trả lời |
| Khám phá chủ đề | Tìm hiểu một lĩnh vực rộng | Tài liệu đại diện, đa dạng góc nhìn và nguồn |
| Tra cứu theo thời điểm | Tìm trạng thái tại một thời điểm | Dữ liệu đúng mốc thời gian, còn hiệu lực hoặc đúng lịch sử |
| Truy vấn không có đáp án | Xác định kho có bằng chứng không | Không tạo cảm giác có câu trả lời khi corpus không hỗ trợ |

Trước khi đánh giá kết quả, hãy xác định query đang thuộc loại nào. Có thể một query chứa nhiều ý định; khi đó cần tách thành các subquery hoặc ghi rõ các tiêu chí relevance đồng thời.

## 3. Tiêu chí relevance theo từng loại truy vấn

### 3.1. Tra cứu chính xác một thực thể hoặc thuộc tính

Ví dụ:

- “Mã chính sách truy cập từ xa là gì?”
- “Dịch vụ nào sở hữu endpoint /api/v2/token?”
- “Phiên bản PostgreSQL tối thiểu được hỗ trợ là bao nhiêu?”

Tài liệu liên quan phải khớp đúng thực thể, thuộc tính và phạm vi. Một tài liệu mô tả cùng chủ đề nhưng nhắc đến dịch vụ khác không phải bằng chứng liên quan. Nếu query có version, môi trường hoặc tenant, các điều kiện đó phải khớp.

Tiêu chí kiểm tra:

- Đúng tên, ID, mã hoặc đối tượng được hỏi.
- Đúng thuộc tính cần tra cứu.
- Đúng phiên bản hoặc môi trường.
- Giá trị được nêu rõ, có nguồn để xác minh.

### 3.2. Hỏi đáp sự kiện

Ví dụ: “Ai phê duyệt yêu cầu cấp quyền production?”

Tài liệu tốt phải nêu vai trò hoặc nhóm chịu trách nhiệm. Tài liệu chỉ giải thích quy trình phê duyệt nói chung có thể hữu ích ở mức nền, nhưng không trực tiếp trả lời “ai”.

Một tài liệu có thể được chấm cao nếu chứa câu trả lời hoặc bằng chứng trực tiếp. Tài liệu chỉ tạo ngữ cảnh có thể được chấm mức thấp hơn.

### 3.3. Hướng dẫn quy trình

Ví dụ: “Các bước thu hồi quyền truy cập khi nhân viên nghỉ việc là gì?”

Relevance của quy trình phụ thuộc:

- Đúng tác vụ: thu hồi quyền, không phải cấp quyền.
- Đúng đối tượng và vai trò thực hiện.
- Có thứ tự bước hoặc điều kiện thực hiện.
- Có các hệ thống, tài khoản hoặc credential liên quan.
- Có SLA, điểm kiểm soát và ngoại lệ nếu query yêu cầu.
- Tài liệu còn hiệu lực với môi trường đang hỏi.

Một trang khái niệm về IAM có thể là tài liệu nền, nhưng runbook offboarding và chính sách SLA thường là bằng chứng trực tiếp hơn.

### 3.4. Khắc phục sự cố

Ví dụ: “Ứng dụng nhận lỗi connection timeout sau khi nâng cấp driver JDBC, cần kiểm tra gì?”

Tài liệu liên quan nên khớp một hoặc nhiều yếu tố:

- Triệu chứng hoặc mã lỗi.
- Phiên bản driver, framework, database hoặc môi trường.
- Nguyên nhân đã xác nhận hoặc giả thuyết chẩn đoán.
- Các bước kiểm tra có thể phân biệt nguyên nhân.
- Cách khắc phục và điều kiện áp dụng.

Một bài viết chỉ chứa từ “timeout” nhưng nói về timeout HTTP ở một tầng khác có thể gần từ vựng nhưng không liên quan về chẩn đoán. Cần chấm thấp nếu khác stack, version hoặc triệu chứng.

### 3.5. So sánh

Ví dụ: “So sánh Qdrant và Milvus về metadata filtering và cách phân vùng dữ liệu.”

Một tài liệu chỉ nói về Qdrant không đủ để trả lời toàn bộ câu hỏi. Tập kết quả cần có bằng chứng cho cả hai hệ thống và cho từng tiêu chí so sánh.

Có thể đánh giá:

- Mỗi đối tượng có được đề cập không?
- Các đối tượng có được so sánh theo cùng một chiều không?
- Thông tin có cùng phiên bản hoặc mốc thời gian không?
- Có tài liệu tổng hợp hoặc nhiều nguồn bổ sung cho nhau không?

### 3.6. Truy vấn nhiều phần hoặc nhiều bước

Ví dụ: “Nếu chính sách yêu cầu thu hồi quyền trong 4 giờ, đội vận hành cần làm gì và bằng chứng audit nào phải lưu?”

Query gồm ít nhất hai nhu cầu:

1. Quy trình và SLA thu hồi quyền.
2. Bằng chứng audit cần lưu.

Một tài liệu chỉ trả lời một phần có thể có relevance cao cho subquery đó nhưng không đủ cho toàn query. Cần đánh giá cả mức hỗ trợ từng phần và độ bao phủ của tập kết quả.

### 3.7. Khám phá chủ đề

Ví dụ: “Tôi muốn tìm hiểu cách tổ chức chương trình security assurance liên tục.”

Query khám phá thường cần độ bao phủ và đa dạng, không chỉ một tài liệu có điểm similarity cao nhất. Các tài liệu liên quan có thể đại diện cho mục tiêu, vai trò, risk assessment, control, kiểm thử, audit và remediation.

Khi đánh giá, xem xét:

- Có bao phủ các chủ đề cốt lõi không?
- Có nhiều nguồn hoặc góc nhìn cần thiết không?
- Có bị lặp lại nhiều chunk từ cùng một tài liệu không?
- Tài liệu có phù hợp với mức độ hiểu biết của người hỏi không?

### 3.8. Truy vấn theo thời gian hoặc trạng thái

Ví dụ:

- “Chính sách nào đang có hiệu lực?”
- “Trước đợt nâng cấp tháng 6, cấu hình cũ là gì?”
- “Trạng thái incident tại thời điểm 10:00 hôm qua?”

Query phải được đánh giá theo mốc thời gian. Tài liệu mới nhất không phải lúc nào cũng đúng: nếu người dùng hỏi trạng thái lịch sử, phiên bản cũ đúng thời điểm mới là bằng chứng phù hợp. Metadata như effective_from, effective_to, version, updated_at hoặc valid_at cần được chuẩn hóa và filter đúng.

### 3.9. Query không có đáp án trong corpus

Ví dụ: “Quy trình nội bộ quy định mức bồi thường cho sự cố này là bao nhiêu?” trong khi kho tri thức không có chính sách bồi thường.

Đây là nhóm query bắt buộc phải có trong evaluation. Nếu chỉ đánh giá các câu hỏi có đáp án, hệ thống có thể học cách luôn trả một số Document dù không có bằng chứng.

Với query không có đáp án:

- Không có tài liệu nào đủ để hỗ trợ câu trả lời.
- Tài liệu cùng chủ đề nhưng không chứa thông tin được hỏi không được chấm là relevant trực tiếp.
- Hệ thống nên nhận diện thiếu bằng chứng và cho phép abstain hoặc hỏi thêm thông tin.
- Đánh giá cả khả năng tránh trả lời sai, không chỉ số lượng kết quả được trả về.

## 4. Rubric gán nhãn relevance

Để nhiều người đánh giá nhất quán, cần một thang điểm rõ ràng. Có thể bắt đầu bằng thang bốn mức từ 0 đến 3:

| Điểm | Nhãn | Định nghĩa | Ví dụ |
|---:|---|---|---|
| 0 | Không liên quan | Sai chủ đề, sai thực thể, sai hướng nghiệp vụ hoặc không giúp trả lời | Hướng dẫn cấp quyền khi query hỏi thu hồi quyền |
| 1 | Liên quan nền | Cùng chủ đề hoặc cung cấp ngữ cảnh, nhưng không có bằng chứng trả lời trực tiếp | Tài liệu tổng quan IAM cho câu hỏi về offboarding |
| 2 | Hỗ trợ một phần | Có một phần bằng chứng, điều kiện, bước hoặc sub-answer cần thiết | Runbook thu hồi token nhưng không nêu SLA |
| 3 | Liên quan trực tiếp | Có bằng chứng rõ, đúng phạm vi và đủ cụ thể cho yêu cầu | Chính sách offboarding nêu người chịu trách nhiệm và thời hạn thu hồi |

Thang điểm này là rubric khởi đầu, không phải tiêu chuẩn chung cho mọi miền nghiệp vụ. Nhóm cần viết ví dụ và điều chỉnh định nghĩa theo dữ liệu thực tế.

### 4.1. Phân biệt “cùng chủ đề” và “có thể trả lời”

Khi phân vân giữa điểm 1 và 2, hãy hỏi: “Nếu chỉ dùng tài liệu này, người đọc có thể trả lời đúng ít nhất một phần cụ thể của query không?” Nếu tài liệu chỉ giúp hiểu thuật ngữ hoặc bối cảnh, thường là mức 1. Nếu nó cung cấp một bước, một giá trị hoặc một bằng chứng cho một phần của câu hỏi, có thể là mức 2.

Khi phân vân giữa điểm 2 và 3, hãy xem tài liệu có trực tiếp đáp ứng toàn bộ tiêu chí liên quan của query không. Nếu thiếu SLA, vai trò, version hoặc điều kiện mà query yêu cầu, không nên chấm 3.

### 4.2. Tách relevance khỏi các điều kiện bắt buộc

Một số điều kiện không nên được xử lý bằng cách trừ vài điểm relevance:

- Authorization: tài liệu ngoài quyền truy cập phải bị loại.
- Tenant scope: dữ liệu của tenant khác không được hiển thị.
- Legal/compliance restriction: phải tuân thủ chính sách truy cập.
- Version constraint: nếu query yêu cầu một phiên bản cụ thể, tài liệu sai phiên bản không thể thay thế.

Trong bộ đánh giá, ghi rõ các hard constraint và kiểm tra chúng riêng. Một kết quả bị cấm truy cập không trở thành chấp nhận được chỉ vì có relevance cao.

## 5. Xác định đơn vị relevance: chunk, document hay source

VectorStore thường tìm kiếm các chunk, nhưng người dùng hỏi về tài liệu, chính sách hoặc một nguồn thông tin. Vì vậy cần xác định đơn vị được gán nhãn.

| Đơn vị | Câu hỏi đánh giá | Khi phù hợp |
|---|---|---|
| Chunk | Đoạn văn có chứa bằng chứng cần thiết không? | Đánh giá retrieval trực tiếp trong RAG |
| Document | Tài liệu tổng thể có trả lời query không? | Tìm kiếm tài liệu, knowledge portal |
| Source | Nguồn có thẩm quyền và đúng phiên bản không? | Chính sách, runbook, tài liệu pháp lý |
| Evidence set | Tập các đoạn có đủ để trả lời mọi phần không? | Multi-hop, comparison, tổng hợp |

Một chunk riêng lẻ có thể thiếu ngữ cảnh nhưng tài liệu gốc lại đầy đủ. Ngược lại, tài liệu tổng thể liên quan nhưng chunk được truy xuất không chứa đoạn cần thiết. Nếu chỉ gán nhãn document-level, có thể đánh giá quá cao một retrieval trả về chunk sai.

Nên lưu quan hệ giữa chunk_id, document_id và source_id. Khi đánh giá RAG, có thể chấm chunk-level relevance cho retrieval và source-level authority/freshness cho quyết định chọn bằng chứng.

### Ví dụ

Query: “Thời hạn thu hồi token là bao lâu?”

- Document A là chính sách offboarding dài 30 trang.
- Chunk A-01 giới thiệu mục tiêu chính sách.
- Chunk A-17 nêu SLA thu hồi token trong 4 giờ.

Ở document-level, Document A có thể là relevant. Ở chunk-level, A-17 là direct evidence; A-01 chỉ là context. Hệ thống trả A-01 nhưng không trả A-17 chưa thực sự truy xuất đúng bằng chứng.

## 6. Xây dựng query set để đánh giá

Query set là tập truy vấn đại diện cho cách người dùng thật sử dụng hệ thống. Nếu chỉ chọn các câu hỏi dễ hoặc viết lại tiêu đề tài liệu thành câu hỏi, benchmark có thể đánh giá quá lạc quan.

### 6.1. Lấy query từ nhiều nguồn

Có thể xây query set từ:

- Search logs đã được xử lý để loại dữ liệu cá nhân hoặc bí mật không cần thiết.
- Câu hỏi thường gặp từ bộ phận hỗ trợ hoặc vận hành.
- Ticket, incident và yêu cầu nghiệp vụ đã đóng.
- Kịch bản do chuyên gia nghiệp vụ viết.
- Query khó do nhóm đánh giá chủ động tạo.
- Câu hỏi không có đáp án để kiểm tra khả năng từ chối.

Không đưa nguyên văn thông tin nhạy cảm hoặc dữ liệu cá nhân vào bộ test nếu không có căn cứ và quy trình xử lý phù hợp. Có thể ẩn danh, tổng quát hóa hoặc thay thế thực thể.

### 6.2. Phân tầng query

Tạo nhóm theo intent, độ khó và rủi ro:

| Nhóm | Ví dụ | Mục đích |
|---|---|---|
| Exact lookup | Tìm mã, tên, phiên bản | Kiểm tra entity/keyword match |
| Natural language | Câu hỏi diễn đạt tự nhiên | Kiểm tra semantic retrieval |
| Procedural | Các bước xử lý | Kiểm tra bằng chứng theo trình tự |
| Troubleshooting | Lỗi, triệu chứng, môi trường | Kiểm tra sự khớp ngữ cảnh kỹ thuật |
| Multi-part | Nhiều tiêu chí trong một query | Kiểm tra coverage |
| Exploratory | Tìm hiểu chủ đề rộng | Kiểm tra độ bao phủ và đa dạng |
| Temporal | Theo thời điểm hoặc version | Kiểm tra freshness và hiệu lực |
| No-answer | Kho không có bằng chứng | Kiểm tra abstention |
| Adversarial/ambiguous | Thiếu version, tên gần giống | Kiểm tra khả năng hỏi lại hoặc giới hạn kết luận |

Query set nên phản ánh tỷ lệ query thực tế, nhưng cũng cần tăng tỷ trọng cho những trường hợp rủi ro cao như truy vấn quyền truy cập, quy trình vận hành hoặc chính sách hiệu lực.

### 6.3. Lưu query cùng expected answer và constraint

Mỗi query nên có metadata đánh giá:

- Query ID và câu hỏi.
- Intent/query type.
- Answerability: có hoặc không có đáp án trong corpus snapshot.
- Expected answer hoặc các sub-question.
- Hard constraints như tenant, version, thời điểm và loại nguồn.
- Gold evidence: các chunk/document/source hỗ trợ.
- Lý do relevance và mức điểm.

Ví dụ một bản ghi:

~~~json
{
  "query_id": "rq-001",
  "query": "Nhân viên nghỉ việc thì token phải được thu hồi trong bao lâu?",
  "intent": "procedural_fact",
  "answerable": true,
  "constraints": {
    "document_type": "policy",
    "status": "published"
  },
  "gold_evidence": [
    {
      "chunk_id": "policy-offboarding-v3-017",
      "document_id": "policy-offboarding-v3",
      "relevance": 3,
      "reason": "Nêu trực tiếp SLA thu hồi token là 4 giờ"
    },
    {
      "chunk_id": "iam-overview-004",
      "document_id": "iam-overview",
      "relevance": 1,
      "reason": "Chỉ cung cấp ngữ cảnh về quản lý danh tính"
    }
  ]
}
~~~

Đây là cấu trúc dữ liệu minh họa. Trong bộ test, cần giữ phiên bản corpus và ID evidence ổn định để kết quả đánh giá có thể lặp lại.

## 7. Quy trình gán nhãn relevance

Một quy trình annotation có thể triển khai như sau:

1. Chốt corpus snapshot: ghi lại phiên bản tài liệu, metadata và chunking.
2. Viết query cùng intent, expected answer, thời điểm và hard constraints.
3. Tạo candidate pool từ nhiều cách retrieval, chẳng hạn lexical search, vector search, hybrid search và các query mở rộng.
4. Gán nhãn chunk/document độc lập theo rubric.
5. Ghi lý do cho các nhãn 2 và 3, đặc biệt với query nhiều phần.
6. Cho chuyên gia phân xử các trường hợp bất đồng.
7. Lưu gold set và version của rubric.
8. Chia tập development và test; giữ test set ổn định khi tune.

### 7.1. Vì sao cần candidate pool đa dạng?

Nếu chỉ lấy top 10 từ chính hệ thống đang đánh giá rồi nhờ người gán nhãn, tài liệu đúng có thể chưa bao giờ xuất hiện để được gán nhãn. Khi đó, Recall@K có thể bị đánh giá thấp hoặc không thể tính chính xác vì thiếu danh sách tài liệu relevant đầy đủ.

Candidate pool nên hợp nhất kết quả từ:

- Vector search với nhiều cấu hình.
- BM25 hoặc full-text search.
- Hybrid search.
- Các query rewrite hoặc synonym expansion có kiểm soát.
- Tìm kiếm thủ công bởi chuyên gia.

Sau khi hợp nhất và loại trùng, người đánh giá có thể tìm được nhiều tài liệu liên quan hơn. Với corpus lớn, có thể dùng pooling theo nhiều hệ thống và lấy mẫu các phần ngoài top ranks để giảm thiên lệch.

### 7.2. Nhiều người đánh giá và phân xử

Với query quan trọng, nên có ít nhất hai người đánh giá độc lập. So sánh mức đồng thuận, xem các trường hợp bất đồng và cập nhật hướng dẫn. Có thể dùng Cohen's kappa hoặc Krippendorff's alpha tùy số người đánh giá và kiểu nhãn.

Không nên ép mọi bất đồng thành một điểm trung bình. Chuyên gia cần xác định nguyên nhân: query mơ hồ, corpus thiếu thông tin, rubric chưa rõ hay người đánh giá hiểu khác nhau về nghiệp vụ.

## 8. Các chỉ số đánh giá retrieval

Không có một metric đơn lẻ phản ánh toàn bộ chất lượng. Hãy chọn metric theo query type và mục tiêu nghiệp vụ.

### 8.1. Recall@K

Recall@K đo tỷ lệ tài liệu relevant đã biết được tìm thấy trong K kết quả đầu:

    Recall@K = số tài liệu relevant được tìm thấy trong topK
               --------------------------------------------
               tổng số tài liệu relevant trong gold set

Recall phù hợp khi bỏ sót bằng chứng là rủi ro chính, ví dụ câu hỏi cần tổng hợp nhiều chính sách hoặc nhiều nguồn.

### 8.2. Precision@K

Precision@K đo tỷ lệ kết quả trong topK được gán nhãn relevant:

    Precision@K = số tài liệu relevant trong topK
                  --------------------------------
                  K

Với cách tính cố định này, nếu hệ thống trả ít hơn K kết quả thì phần vị trí còn thiếu được xem như không có kết quả relevant. Cần báo thêm returned_count để phân biệt danh sách ngắn do filter/threshold với danh sách đủ K nhưng có nhiều tài liệu nhiễu.

Precision quan trọng khi context budget nhỏ hoặc đưa kết quả trực tiếp cho người dùng. Một danh sách dài nhưng nhiều tài liệu không liên quan có thể làm giảm chất lượng câu trả lời.

### 8.3. HitRate@K

HitRate@K cho biết tỷ lệ query có ít nhất một tài liệu relevant trong topK. Metric này hữu ích với câu hỏi cần một bằng chứng chính, nhưng không đo được độ đầy đủ khi query cần nhiều tài liệu.

### 8.4. Mean Reciprocal Rank (MRR)

MRR đánh giá vị trí của kết quả relevant đầu tiên:

    RR(query) = 1 / rank của kết quả relevant đầu tiên
    MRR = trung bình RR trên toàn bộ query

Nếu kết quả relevant đầu tiên đứng thứ nhất, RR = 1. Nếu đứng thứ tư, RR = 0,25. MRR phù hợp khi người dùng thường chỉ cần một kết quả tốt xuất hiện sớm.

### 8.5. nDCG@K

nDCG phù hợp khi relevance có nhiều mức như 0, 1, 2, 3. Metric thưởng cho kết quả liên quan trực tiếp ở vị trí cao hơn và tính đến thứ hạng của toàn bộ danh sách.

Một cách định nghĩa gain thường dùng là:

    gain(rel) = 2^rel - 1
    DCG@K = tổng [gain(rel_i) / log2(i + 1)] với i từ 1 đến K
    nDCG@K = DCG@K / IDCG@K

IDCG là DCG của thứ tự lý tưởng. nDCG nằm trong khoảng 0 đến 1; càng gần 1 thì thứ hạng càng gần lý tưởng. Cần thống nhất công thức gain và quy tắc xử lý query không có tài liệu relevant trong toàn bộ benchmark.

### 8.6. Coverage và completeness

Với query nhiều phần, một danh sách có nhiều tài liệu liên quan vẫn có thể bỏ sót một sub-question. Có thể định nghĩa coverage là tỷ lệ các khía cạnh hoặc sub-question cần thiết được hỗ trợ bởi topK.

Ví dụ query có ba yêu cầu: SLA, vai trò chịu trách nhiệm và bằng chứng audit. Nếu topK chỉ có bằng chứng cho SLA và vai trò, coverage theo khía cạnh là 2/3.

Coverage cần được gán nhãn theo query; không thể suy ra đầy đủ chỉ từ Recall@K nếu gold set chưa biểu diễn các khía cạnh.

### 8.7. No-answer và khả năng abstain

Với query không có đáp án, theo dõi:

- False answer rate: tỷ lệ hệ thống vẫn đưa ra câu trả lời như thể có bằng chứng.
- Abstention rate trên query không thể trả lời.
- False abstention rate trên query thực sự có bằng chứng.
- Tỷ lệ kết quả có mức relevance 2 hoặc 3 trong topK.

Không tính Recall@K thông thường cho query có zero relevant items vì mẫu số bằng 0. Báo cáo nhóm no-answer riêng.

## 9. Chọn metric theo loại query

| Query type | Metric chính | Metric bổ sung |
|---|---|---|
| Exact lookup | MRR, HitRate@K | Precision@K, exact match |
| Hỏi đáp một bằng chứng | MRR, nDCG@K | Precision@K |
| Quy trình nhiều bước | Recall@K, coverage | nDCG@K, source coverage |
| Troubleshooting | Recall@K, nDCG@K | Version match, diagnostic coverage |
| So sánh nhiều đối tượng | Coverage theo đối tượng/tiêu chí | Recall@K, nDCG@K |
| Khám phá chủ đề | Recall@K, diversity/coverage | Precision@K |
| Query theo thời điểm | Temporal correctness | Recall@K, version match |
| No-answer | False answer rate, abstention quality | False abstention rate |

Nên báo cáo metric theo từng query type thay vì chỉ đưa ra một điểm trung bình toàn hệ thống. Một cải tiến có thể tăng MRR cho exact lookup nhưng làm giảm coverage của query nhiều phần.

## 10. Đánh giá bằng Spring AI VectorStore

Spring AI cung cấp VectorStore và SearchRequest để chạy retrieval. Bộ đánh giá có thể gọi cùng một API cho nhiều backend, lưu ID kết quả và so sánh với gold judgments đã chuẩn bị.

Ví dụ:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class RetrievalEvaluationRunner {

    private final VectorStore vectorStore;

    public RetrievalEvaluationRunner(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<String> retrieve(String query, int topK) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(topK)
            .build();

        return vectorStore.similaritySearch(request)
            .stream()
            .map(Document::getId)
            .toList();
    }
}
~~~

Runner chỉ lấy ID để minh họa cách nối kết quả retrieval với gold judgments. Trong bộ đánh giá thật, cần ghi cả query ID, backend/index configuration, filter, threshold, returned count, latency và corpus snapshot.

Nếu query có filter tenant hoặc quyền truy cập, evaluation phải dùng cùng điều kiện bảo mật với production. Dùng tập dữ liệu test được cô lập để tránh vô tình đánh giá trên dữ liệu người dùng không có quyền.

### 10.1. Ví dụ tính Recall@K và MRR

~~~java
import java.util.List;
import java.util.Set;

public final class RetrievalMetrics {

    private RetrievalMetrics() {
    }

    public static double recallAtK(
            List<String> retrieved,
            Set<String> relevant,
            int k) {

        if (relevant.isEmpty() || k <= 0) {
            return Double.NaN;
        }

        long hits = retrieved.stream()
            .limit(k)
            .filter(relevant::contains)
            .distinct()
            .count();

        return (double) hits / relevant.size();
    }

    public static double reciprocalRank(
            List<String> retrieved,
            Set<String> relevant,
            int k) {

        for (int i = 0; i < Math.min(k, retrieved.size()); i++) {
            if (relevant.contains(retrieved.get(i))) {
                return 1.0 / (i + 1);
            }
        }
        return 0.0;
    }
}
~~~

Đây là ví dụ tối giản với nhãn relevant nhị phân. Nếu dùng rubric 0–3, cần giữ grade cho từng chunk và tính nDCG thay vì chuyển mọi mức thành relevant/not relevant. Khi tính Recall, gold set phải bao phủ đủ các tài liệu relevant đã biết; nếu gold set thiếu, kết quả Recall có thể sai lệch.

### 10.2. Không dùng similarity score làm nhãn relevance

Không nên đặt quy tắc kiểu “score trên 0,8 là relevant” rồi dùng chính score đó làm gold label. Score phụ thuộc metric, model, backend, normalization và cách implementation chuyển distance thành similarity. Nó không thay thế đánh giá nghiệp vụ.

Similarity threshold có thể là một thành phần của retrieval pipeline, nhưng phải được hiệu chỉnh trên tập development có nhãn relevance. Sau đó kiểm tra lại trên test set độc lập.

## 11. Phân tích lỗi theo từng loại truy vấn

Sau khi tính metric, cần đọc các ví dụ lỗi để biết nguyên nhân thuộc tầng nào.

| Hiện tượng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Tài liệu cùng chủ đề nhưng không trả lời query | Relevance rubric chưa phân biệt topical và answer-bearing | Xem lại intent và nhãn |
| Query có ID/mã chính xác nhưng kết quả sai | Semantic retrieval không giữ tốt token chính xác | Bổ sung lexical/hybrid retrieval |
| Tài liệu đúng có trong corpus nhưng không có trong topK | Embedding, chunking, metric hoặc ANN index | Kiểm tra exact baseline và chunk boundary |
| Chunk đúng có rank thấp | Chunk quá dài, chứa nhiều chủ đề hoặc ranking yếu | Thử chunking, reranker và metadata |
| Query nhiều phần chỉ có một phần kết quả | Query chưa được tách hoặc candidate pool thiếu nguồn | Subquery decomposition và coverage labels |
| Tài liệu cũ xếp cao hơn bản mới | Thiếu version/effective-date filter hoặc metadata sai | Kiểm tra freshness và source metadata |
| Query không có đáp án vẫn trả tài liệu có vẻ thuyết phục | Thiếu no-answer examples hoặc threshold chưa hiệu chỉnh | Kiểm tra abstention và false answer rate |
| Kết quả tốt nhưng câu trả lời sai | Context thiếu bằng chứng, bị cắt hoặc LLM suy diễn | Đánh giá answer grounding riêng |
| Kết quả ngoài tenant | Filter/authentication sai | Kiểm thử authorization độc lập, xử lý như lỗi nghiêm trọng |

Đừng tăng topK ngay khi Recall thấp. Nếu tài liệu đúng không xuất hiện trong candidate set, tăng K không giúp. Hãy so sánh exact search, ANN search, filter và embedding để xác định tầng gây mất kết quả.

## 12. Từ relevance labels đến cải tiến retrieval

Mỗi loại lỗi gợi ý một nhóm thay đổi:

| Nguyên nhân | Biện pháp có thể thử |
|---|---|
| Chunk không chứa đủ ngữ cảnh | Điều chỉnh chunk size, overlap hoặc cấu trúc theo heading |
| Một chunk chứa nhiều chủ đề | Chia chunk theo đoạn/section có ý nghĩa |
| Exact term không được tìm thấy | Hybrid search hoặc lexical retrieval |
| Query diễn đạt khác tài liệu | Query rewriting hoặc expansion có kiểm soát |
| Filter thiếu hoặc sai | Chuẩn hóa metadata và filter expression |
| ANN bỏ sót ứng viên | Tune index/search breadth hoặc candidate count |
| Nhiều chunk trùng từ một source | Deduplication, source cap hoặc diversity reranking |
| Kết quả topical nhưng không có bằng chứng | Reranker được huấn luyện/đánh giá theo relevance labels |
| Tài liệu hết hiệu lực | Versioning, effective-date filter và source lifecycle |
| Query nhiều phần | Decompose query và hợp nhất evidence |

Thay đổi từng thành phần một hoặc dùng thí nghiệm có thiết kế. Nếu đồng thời đổi embedding model, chunking, topK, filter và reranker, sẽ khó biết yếu tố nào tạo ra cải thiện.

## 13. Đánh giá ở cấp RAG, không chỉ retrieval

Retrieval quality là điều kiện quan trọng nhưng chưa đủ để đảm bảo câu trả lời tốt. RAG có thể truy xuất đúng bằng chứng nhưng LLM vẫn:

- Bỏ qua một đoạn quan trọng.
- Ghép hai nguồn mâu thuẫn.
- Dùng phiên bản cũ.
- Trích dẫn sai nguồn.
- Suy diễn vượt quá nội dung được cung cấp.

Vì vậy nên tách hai tầng đánh giá:

**Retrieval evaluation**

- Tài liệu/chunk relevant có được tìm thấy không?
- Chúng đứng ở vị trí nào?
- Tập kết quả có đủ coverage không?
- Có vi phạm filter hoặc quyền truy cập không?

**Answer evaluation**

- Câu trả lời có đúng với bằng chứng không?
- Có trả lời đủ các phần của query không?
- Có trích dẫn đúng nguồn và đúng đoạn không?
- Có từ chối khi corpus không có bằng chứng không?

Các metric answer như groundedness, faithfulness, answer correctness và citation accuracy nên được báo cáo riêng với Recall@K hoặc nDCG@K. Không gộp thành một điểm retrieval duy nhất.

## 14. Duy trì chất lượng theo thời gian

Relevance không cố định nếu corpus, chính sách, model embedding hoặc cách người dùng đặt câu hỏi thay đổi.

Một quy trình duy trì:

1. Lưu query set và gold judgments có version.
2. Chạy regression evaluation khi thay model, chunking, filter, index hoặc reranker.
3. Theo dõi query type, returned count, latency và no-result rate trong production.
4. Lấy mẫu query mới để chuyên gia gán nhãn.
5. Bổ sung query khó, query không có đáp án và trường hợp có tài liệu cũ/mới.
6. Theo dõi metric theo nhóm nghiệp vụ, tenant và thời gian.
7. Chỉ phát hành thay đổi khi chất lượng trên test set và các nhóm rủi ro đạt yêu cầu.

Không dùng production feedback chưa kiểm chứng làm gold label tự động. Click hoặc chọn tài liệu có thể phản ánh vị trí, giao diện hoặc thói quen người dùng chứ không luôn chứng minh tài liệu đúng.

### 14.1. Tránh rò rỉ dữ liệu giữa development và test

Nếu query test được dùng để tune threshold hoặc prompt nhiều lần, test set không còn độc lập. Giữ một tập test cố định, hạn chế truy cập và tạo một tập challenge mới định kỳ. Với các query gần giống nhau, nên nhóm theo chủ đề hoặc nguồn để tránh cùng một câu hỏi xuất hiện ở cả train/dev/test.

Khi corpus cập nhật, lưu snapshot hoặc phiên bản tài liệu. Nếu gold evidence bị xóa hoặc thay thế, cần cập nhật judgment có kiểm soát thay vì âm thầm thay kết quả kỳ vọng.

## 15. Ví dụ kế hoạch đánh giá cho knowledge base

Giả sử hệ thống lưu chính sách, runbook và tài liệu kỹ thuật. Có thể bắt đầu với 100–300 query được phân tầng:

| Nhóm | Số lượng khởi điểm | Tiêu chí chính |
|---|---:|---|
| Exact lookup | 20 | Đúng ID, giá trị và version |
| Hỏi đáp sự kiện | 30 | Bằng chứng trực tiếp |
| Quy trình | 30 | Đúng bước, vai trò và điều kiện |
| Troubleshooting | 25 | Khớp lỗi, stack và môi trường |
| Multi-part/comparison | 20 | Coverage các phần |
| Exploratory | 15 | Độ bao phủ và đa dạng |
| Temporal | 15 | Đúng mốc và hiệu lực |
| No-answer/ambiguous | 25 | Abstention và hỏi lại |

Số lượng trên chỉ là gợi ý khởi đầu. Quy mô cuối cùng cần dựa trên tần suất query, rủi ro nghiệp vụ, độ đa dạng corpus và khả năng gán nhãn của chuyên gia.

Mỗi query nên có gold evidence, mức relevance và lý do. Chạy ít nhất hai cấu hình retrieval:

- Baseline: embedding hiện tại, chunking hiện tại, topK cố định.
- Candidate: thay một yếu tố như hybrid retrieval, chunk size hoặc reranker.

Báo cáo Recall@5/10, Precision@5/10, MRR, nDCG@10, coverage, no-answer false answer rate, latency p95 và cost/query theo từng nhóm. Sau đó đọc các lỗi có mức rủi ro cao trước khi quyết định cấu hình mới.

## 16. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Đồng nhất similarity với relevance | Top results gần chủ đề nhưng không trả lời | Dùng rubric theo intent |
| Chỉ dùng một query type để benchmark | Tối ưu cho một kiểu câu hỏi, giảm chất lượng nhóm khác | Phân tầng query set |
| Chỉ gán nhãn topK hiện tại | Không tìm được relevant documents bị bỏ sót | Tạo candidate pool từ nhiều hệ thống |
| Không có query không đáp án | Hệ thống luôn cố trả lời dù thiếu bằng chứng | Bổ sung no-answer và đo abstention |
| Gán nhãn chỉ ở document-level | Không biết chunk có chứa bằng chứng không | Gán nhãn chunk và source khi cần |
| Dùng score threshold làm gold label | Tự đánh giá theo chính tín hiệu của hệ thống | Gán nhãn độc lập bởi chuyên gia |
| Chỉ dùng Precision hoặc Recall | Bỏ qua thứ hạng hoặc độ bao phủ | Kết hợp MRR, nDCG và coverage |
| Gộp mọi query thành một điểm trung bình | Che giấu nhóm nghiệp vụ chất lượng thấp | Báo cáo metric theo intent |
| Không version corpus và rubric | Không tái lập được benchmark | Lưu snapshot, query set và judgment version |
| Không tách retrieval và answer evaluation | Không biết lỗi do search hay LLM | Đo riêng evidence retrieval và answer grounding |
| Đưa tài liệu ngoài quyền vào gold set | Benchmark bỏ qua ranh giới bảo mật | Kiểm tra authorization độc lập |

## Ghi nhớ

- Similarity đo độ gần vector; relevance đo khả năng tài liệu hỗ trợ đúng yêu cầu nghiệp vụ.
- Relevance phải được xác định theo intent: lookup, hỏi đáp, quy trình, troubleshooting, so sánh, khám phá, temporal hoặc no-answer.
- Rubric 0–3 giúp phân biệt không liên quan, ngữ cảnh nền, hỗ trợ một phần và bằng chứng trực tiếp.
- Đánh giá chunk-level, document-level, source-level và evidence-set trả lời các câu hỏi khác nhau.
- Query set cần đại diện workload thật, có hard constraints, gold evidence, câu hỏi nhiều phần và câu hỏi không có đáp án.
- Recall@K đo khả năng tìm đủ bằng chứng; Precision@K đo độ chính xác trong topK; MRR đo vị trí bằng chứng đầu tiên; nDCG đo thứ hạng theo graded relevance.
- Query nhiều phần cần coverage; no-answer cần đo false answer và abstention riêng.
- Spring AI VectorStore giúp chạy retrieval; gold judgments và evaluation harness phải được quản lý độc lập với similarity score.
- Retrieval quality và answer quality là hai tầng đánh giá riêng.
- Mọi thay đổi embedding, chunking, filter, index hoặc reranker cần được regression test trên query set có version.

## Tài liệu tham khảo

- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): VectorStore, Document, SearchRequest và similarity search.
- [BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of Information Retrieval Models](https://arxiv.org/abs/2104.08663): đánh giá retrieval trên nhiều loại tác vụ và miền dữ liệu.
- [NIST](https://www.nist.gov/): tài liệu nền về nghiên cứu và đánh giá hệ thống thông tin.
- [TREC – Text REtrieval Conference](https://trec.nist.gov/): benchmark retrieval, relevance judgments và pooling.
- [Ragas – Metrics](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/): các metric đánh giá retrieval và RAG.
- [Sentence Transformers – Information Retrieval Evaluation](https://www.sbert.net/docs/sentence_transformer/evaluation/overview.html): đánh giá retrieval bằng ranking metrics.
