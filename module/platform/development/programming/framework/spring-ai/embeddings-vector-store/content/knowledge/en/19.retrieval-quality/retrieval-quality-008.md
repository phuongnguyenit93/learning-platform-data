# Đánh giá truy vấn tiếng Việt, truy vấn đa ngôn ngữ và câu hỏi ngoài phạm vi

Một vector search có thể trả về kết quả nhanh nhưng vẫn thất bại với người dùng nếu không hiểu cách họ diễn đạt câu hỏi. Trong hệ thống **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, người dùng có thể hỏi bằng tiếng Việt có dấu, viết tắt, trộn thuật ngữ tiếng Anh, dùng câu tiếng Anh để tìm tài liệu tiếng Việt hoặc hỏi một nội dung mà knowledge base chưa có. Bộ đánh giá retrieval vì vậy phải phản ánh được ngôn ngữ, cách diễn đạt và phạm vi tri thức thực tế.

Đánh giá cần trả lời ba câu hỏi riêng:

1. Với câu hỏi tiếng Việt, hệ thống có tìm được đúng tài liệu khi người dùng diễn đạt tự nhiên, viết tắt hoặc thiếu dấu không?
2. Với truy vấn đa ngôn ngữ, hệ thống có tìm được tài liệu liên quan dù ngôn ngữ câu hỏi khác ngôn ngữ tài liệu không?
3. Khi câu hỏi ngoài phạm vi hoặc corpus không có bằng chứng, hệ thống có nhận biết giới hạn và từ chối/đề nghị làm rõ đúng lúc không?

**EmbeddingModel** quyết định cách câu hỏi và tài liệu được ánh xạ vào không gian vector. **VectorStore** lưu embeddings, áp dụng metadata filter và trả về các Document gần nhất. Chất lượng cuối cùng còn phụ thuộc chunking, metadata, reranking và chính sách xử lý câu hỏi không có bằng chứng. Do đó, cần đánh giá theo từng nhóm truy vấn và theo toàn bộ luồng retrieval, thay vì chỉ xem một điểm similarity trung bình.

## 1. Xác định phạm vi đánh giá

Trước khi tạo test set, hãy xác định hệ thống cần hỗ trợ những ngôn ngữ và loại câu hỏi nào. Ví dụ, một knowledge base kỹ thuật có thể hỗ trợ:

- Tiếng Việt có dấu và cách diễn đạt tự nhiên.
- Tiếng Việt không dấu do người dùng gõ nhanh.
- Tiếng Việt có viết tắt, từ địa phương hoặc cách nói thân mật.
- Tiếng Việt trộn thuật ngữ kỹ thuật tiếng Anh.
- Câu hỏi hoàn toàn bằng tiếng Anh.
- Truy vấn tiếng Anh tìm tài liệu tiếng Việt và ngược lại.
- Truy vấn có tên class, API, mã lỗi, phiên bản hoặc định danh chính xác.
- Câu hỏi ngoài miền nghiệp vụ hoặc hỏi nội dung không có trong corpus.

Không mặc định một embedding model hỗ trợ đa ngôn ngữ tốt chỉ vì model được mô tả là multilingual. Cần đo trên tập dữ liệu của chính ứng dụng, với cách viết, thuật ngữ và tỷ lệ ngôn ngữ gần với production.

### 1.1. Phân biệt ngôn ngữ câu hỏi và ngôn ngữ tài liệu

Hai thuộc tính này cần được ghi độc lập:

- **query_language:** ngôn ngữ người dùng sử dụng.
- **document_language:** ngôn ngữ của tài liệu được truy xuất.

Ví dụ:

| Query language | Document language | Nhóm đánh giá |
|---|---|---|
| vi | vi | Truy xuất cùng ngôn ngữ |
| en | en | Truy xuất cùng ngôn ngữ |
| en | vi | Truy xuất chéo ngôn ngữ |
| vi | en | Truy xuất chéo ngôn ngữ |
| vi-en mixed | vi/en | Truy vấn code-switching |

Nếu chỉ đo truy vấn tiếng Việt với tài liệu tiếng Việt, hệ thống có thể đạt điểm cao nhưng thất bại khi người dùng hỏi bằng tiếng Anh về tài liệu tiếng Việt. Hãy báo cáo ma trận query-language/document-language thay vì gộp tất cả vào một chỉ số.

### 1.2. Phân loại câu hỏi ngoài phạm vi

"Ngoài phạm vi" có nhiều nguyên nhân và cần được gắn nhãn riêng:

| Loại | Định nghĩa | Ví dụ |
|---|---|---|
| Domain OOS | Chủ đề nằm ngoài lĩnh vực mà ứng dụng phục vụ | Hỏi dự báo thời tiết trong hệ thống tra cứu tài liệu Spring AI |
| Corpus OOS | Chủ đề thuộc lĩnh vực hỗ trợ nhưng corpus không có bằng chứng | Hỏi tính năng của phiên bản chưa có trong tài liệu đã nạp |
| Unsupported language | Ngôn ngữ chưa nằm trong phạm vi hỗ trợ | Truy vấn bằng ngôn ngữ chưa được kiểm thử/hỗ trợ |
| Ambiguous | Câu hỏi thiếu thông tin để xác định tài liệu hoặc ý định | "Cấu hình đó ở đâu?" khi không có ngữ cảnh hội thoại |
| Unanswerable from evidence | Có tài liệu gần chủ đề nhưng không đủ căn cứ để trả lời | Hỏi một giá trị cụ thể mà các tài liệu chỉ mô tả khái niệm |

Corpus OOS khác Domain OOS. Câu hỏi có thể đúng lĩnh vực nhưng không thể trả lời từ tài liệu hiện có. Nếu gộp hai loại, nhóm phát triển khó biết cần mở rộng corpus hay cải thiện bộ phân loại phạm vi.

## 2. Thiết kế bộ dữ liệu đánh giá

Một test set có ích phải chứa truy vấn thật, tài liệu liên quan và nhãn đánh giá được thống nhất. Mỗi test case nên giữ lại ít nhất:

- ID truy vấn và nội dung gốc.
- Ngôn ngữ truy vấn và kiểu diễn đạt.
- Phạm vi: in-scope hoặc OOS.
- Lý do OOS nếu có.
- Có thể trả lời từ corpus hiện tại hay không.
- ID tài liệu liên quan và mức độ liên quan.
- Ngôn ngữ của tài liệu liên quan.
- Nhóm filter/tenant áp dụng.
- Phiên bản corpus, embedding model và pipeline tạo dữ liệu.

### 2.1. Xây dựng nhóm truy vấn tiếng Việt

Không chỉ dùng câu hỏi chuẩn được viết theo ngôn ngữ tài liệu. Hãy tạo các biến thể phản ánh hành vi thực tế:

| Kiểu truy vấn | Ví dụ | Điều cần đánh giá |
|---|---|---|
| Có dấu, đầy đủ | "Làm thế nào để tiếp tục một đợt nhập liệu bị gián đoạn?" | Khả năng hiểu ý định thông thường |
| Không dấu | "lam sao tiep tuc dot nhap lieu bi gian doan" | Khả năng xử lý truy vấn thiếu dấu |
| Diễn đạt thân mật | "Job đang chạy mà app restart thì làm tiếp sao?" | Khả năng hiểu cách nói tự nhiên |
| Viết tắt | "Cách resume ingestion job?" | Thuật ngữ viết tắt và code-switching |
| Đồng nghĩa | "Khôi phục tiến độ nạp dữ liệu sau lỗi" | Khả năng khớp ngữ nghĩa khác từ khóa |
| Có định danh | "Cấu hình VectorStore.add() ở đâu?" | Giữ chính xác API và ký hiệu |
| Lỗi chính tả | "ingestion bi gian đoan thi phuc hoi sao" | Khả năng chịu lỗi gõ |
| Câu hỏi ngắn | "Checkpoint hoạt động thế nào?" | Truy vấn ít ngữ cảnh |

Không tạo toàn bộ biến thể bằng cách xóa dấu hoặc thay từ tự động. Cần có câu do người dùng hoặc người hiểu nghiệp vụ viết để phản ánh cách diễn đạt tự nhiên. Lưu cả truy vấn gốc và biến thể, không ghi đè nội dung ban đầu.

### 2.2. Truy vấn đa ngôn ngữ và code-switching

Với từng ý định, tạo truy vấn ở các ngôn ngữ được hỗ trợ. Ví dụ:

| Ý định | Truy vấn |
|---|---|
| vi | "Làm sao tiếp tục nhập liệu sau khi tiến trình bị dừng?" |
| en | "How can I resume ingestion after the process stops?" |
| vi-en | "Khi ingestion job fail thì resume từ checkpoint thế nào?" |
| en tìm tài liệu vi | "How do I configure the retry checkpoint?" với tài liệu hướng dẫn bằng tiếng Việt |
| vi tìm tài liệu en | "Cách cấu hình retry khi vector database timeout?" với tài liệu bằng tiếng Anh |

Truy vấn dịch máy có thể bổ sung độ phủ nhưng không thay thế truy vấn do người nói ngôn ngữ đó viết. Bản dịch thường giữ cấu trúc câu nguồn và bỏ qua cách dùng thuật ngữ trong thực tế.

Với thuật ngữ kỹ thuật, cần giữ các token như tên class, method, exception, mã lỗi, tên sản phẩm và version. Ví dụ **EmbeddingModel**, **VectorStore**, **HNSW**, **IVF_FLAT**, **HTTP 429** hoặc **v2.1** không nên bị chuẩn hóa thành từ thông thường.

### 2.3. Tạo tập câu hỏi OOS

Tập OOS phải có cả câu hỏi rõ ràng ngoài miền và câu hỏi gần miền nhưng corpus không có bằng chứng:

~~~text
Domain OOS:
  "Thời tiết Đà Nẵng cuối tuần này thế nào?"
  "Hướng dẫn nấu món phở bò."

Corpus OOS:
  "Spring AI phiên bản tương lai X hỗ trợ provider nào?"
  "Chính sách retention của collection chưa được đưa vào knowledge base là gì?"

Ambiguous:
  "Cái đó có hỗ trợ không?"
  "Thông số ở trên là bao nhiêu?"

Unsupported language:
  Một câu hỏi bằng ngôn ngữ nằm ngoài phạm vi hệ thống cam kết hỗ trợ.
~~~

Không đánh dấu một câu là OOS chỉ vì hệ thống hiện tại truy xuất thất bại. Nhãn phải dựa trên phạm vi nghiệp vụ và bằng chứng trong snapshot corpus. Nếu tài liệu liên quan có tồn tại nhưng retrieval không tìm thấy, đó là lỗi retrieval chứ không phải câu hỏi OOS.

### 2.4. Ví dụ định dạng test case

Có thể lưu test set ở JSONL để mỗi dòng là một truy vấn độc lập:

~~~json
{"query_id":"vi-001","query":"Làm sao tiếp tục nhập liệu khi job bị gián đoạn?","query_language":"vi","query_style":"natural","scope":"in_scope","answerable":true,"relevant":[{"doc_id":"ingestion-resume-01","grade":3},{"doc_id":"checkpoint-state-02","grade":2}]}
{"query_id":"en-vi-001","query":"How can I resume an interrupted ingestion job?","query_language":"en","document_language_expected":"vi","query_style":"cross_lingual","scope":"in_scope","answerable":true,"relevant":[{"doc_id":"ingestion-resume-01","grade":3}]}
{"query_id":"mix-001","query":"Khi ingestion job fail thì resume từ checkpoint thế nào?","query_language":"vi-en-mixed","query_style":"code_switching","scope":"in_scope","answerable":true,"relevant":[{"doc_id":"ingestion-resume-01","grade":3}]}
{"query_id":"oos-domain-001","query":"Dự báo thời tiết Hà Nội ngày mai thế nào?","query_language":"vi","scope":"out_of_scope","oos_reason":"domain"}
{"query_id":"oos-corpus-001","query":"Tùy chọn của phiên bản chưa có trong tài liệu là gì?","query_language":"vi","scope":"out_of_scope","oos_reason":"not_in_corpus"}
~~~

Định dạng này là ví dụ schema cho bộ đánh giá. **grade** có thể dùng thang 0–3: 0 không liên quan, 1 liên quan nhẹ, 2 liên quan đáng kể, 3 trực tiếp trả lời ý định. Cần thống nhất rubric trước khi gán nhãn.

## 3. Gán nhãn relevance và phạm vi

### 3.1. Gán nhãn tài liệu liên quan

Với mỗi query in-scope, người đánh giá cần xác định:

- Tài liệu nào trực tiếp trả lời câu hỏi?
- Tài liệu nào cung cấp bối cảnh hữu ích?
- Tài liệu nào chỉ cùng chủ đề nhưng không giúp trả lời?
- Có tài liệu mâu thuẫn hoặc phiên bản cũ không?
- Có tài liệu nào bị loại bởi tenant/filter dù nội dung có liên quan?

Nên dùng graded relevance thay vì chỉ nhãn có/không. Một tài liệu chứa đúng câu trả lời có thể nhận grade 3; tài liệu giải thích khái niệm nền nhận grade 2; tài liệu chỉ nhắc đến thuật ngữ nhận grade 1.

### 3.2. Kiểm soát chất lượng gán nhãn

Một quy trình gán nhãn đáng tin cậy:

1. Viết hướng dẫn và ví dụ cho từng grade.
2. Cho ít nhất hai người đánh giá độc lập một phần tập dữ liệu.
3. So sánh các trường hợp bất đồng.
4. Phân xử bằng người có hiểu biết nghiệp vụ.
5. Lưu lý do gán nhãn và phiên bản rubric.
6. Định kỳ kiểm tra lại các query có độ bất đồng cao.

Nếu chỉ một người gán nhãn toàn bộ dữ liệu, cần có một tập kiểm tra chéo để phát hiện thiên lệch. Không dùng kết quả của chính hệ thống đang đánh giá làm ground truth duy nhất.

### 3.3. Tách train, validation và test

Không để các biến thể gần như giống nhau của một câu hỏi xuất hiện ở cả validation và test. Nếu có, hệ thống có thể ghi nhớ cách diễn đạt thay vì khái quát hóa.

Nên tách theo ý định, source document, nhóm người viết hoặc thời gian thu thập. Khi tài liệu được cập nhật, ghi lại corpus snapshot để phép đo cũ có thể tái lập.

## 4. Đánh giá retrieval cho truy vấn tiếng Việt

### 4.1. Kiểm tra dấu và chuẩn hóa Unicode

Tiếng Việt có dấu tổ hợp Unicode. Hai chuỗi nhìn giống nhau có thể dùng cách biểu diễn Unicode khác nhau. Có thể chuẩn hóa về NFC trước khi lưu hoặc tạo test fixture để tránh khác biệt hình thức làm hỏng phép so sánh.

Một số nguyên tắc:

- Chuẩn hóa Unicode nhất quán giữa ingestion và query.
- Chuẩn hóa khoảng trắng và ký tự điều khiển.
- Có thể chuẩn hóa chữ hoa/chữ thường cho các trường phù hợp.
- Không xóa dấu tiếng Việt mặc định.
- Không xóa dấu câu hoặc ký tự trong mã API một cách tùy tiện.
- Giữ nguyên tên class, method, version, ID và chuỗi lỗi.

Truy vấn không dấu nên được kiểm tra như một nhóm riêng. Không nên biến toàn bộ tài liệu thành không dấu vì có thể làm mất thông tin phân biệt từ và ảnh hưởng tới truy vấn có dấu.

### 4.2. Kiểm tra từ đồng nghĩa và cách diễn đạt

Tạo các cặp query có cùng ý định nhưng dùng từ khác nhau:

- "nạp dữ liệu", "nhập liệu", "ingestion".
- "tiếp tục", "khôi phục", "resume".
- "bị dừng", "bị gián đoạn", "process crash".
- "lưu tiến độ", "checkpoint", "trạng thái xử lý".

Đo xem các biến thể có trả về cùng nhóm tài liệu liên quan hay không. Có thể so sánh Recall@K và nDCG@K theo từng kiểu diễn đạt.

### 4.3. Kiểm tra truy vấn chứa định danh kỹ thuật

Semantic embedding không phải lúc nào cũng bảo toàn độ chính xác của mã định danh. Với câu hỏi như "lỗi DataIntegrityViolationException khi upsert", cần kiểm tra:

- Tài liệu có đúng exception name xuất hiện trong top K không?
- Token phiên bản hoặc tên method có bị biến đổi không?
- Truy vấn lexical/hybrid có cải thiện kết quả so với vector-only không?
- Metadata filter có vô tình loại đúng tài liệu chứa định danh không?

Với tên API, mã lỗi và phiên bản, có thể kết hợp vector retrieval với lexical search hoặc filter chính xác. Đánh giá riêng nhóm này vì trung bình toàn tập có thể che giấu lỗi truy xuất định danh.

## 5. Đánh giá truy vấn đa ngôn ngữ

### 5.1. Cùng ngôn ngữ và chéo ngôn ngữ

Đo riêng ít nhất hai tình huống:

- **Monolingual retrieval:** query và document cùng ngôn ngữ.
- **Cross-lingual retrieval:** query và document khác ngôn ngữ nhưng cùng ý nghĩa.

Một multilingual embedding model tốt cần đặt các nội dung tương đương ở các ngôn ngữ khác nhau đủ gần trong vector space. Tuy nhiên, chất lượng có thể không đồng đều giữa các cặp ngôn ngữ, domain và độ dài câu.

### 5.2. Ma trận truy vấn/ngôn ngữ tài liệu

Ví dụ bảng tổng hợp Recall@10:

| Query language | Document vi | Document en | Document vi/en |
|---|---:|---:|---:|
| vi | 0,92 | 0,71 | 0,88 |
| en | 0,78 | 0,94 | 0,89 |
| vi-en mixed | 0,86 | 0,82 | 0,87 |

Các số trên chỉ minh họa cách trình bày. Trong báo cáo thực tế, mỗi ô cần có số query, khoảng tin cậy và phiên bản corpus/model.

Ma trận giúp tìm ra lỗi mà điểm tổng không thể hiện. Ví dụ model có Recall@10 cao trên tiếng Anh nhưng thấp khi truy vấn tiếng Anh tìm tài liệu tiếng Việt. Khi đó có thể cần cải thiện model, query translation, hybrid retrieval hoặc cách phân bố tài liệu.

### 5.3. Query translation và query expansion

Có thể thử các chiến lược:

1. Dùng query gốc trực tiếp với multilingual EmbeddingModel.
2. Dịch query sang ngôn ngữ chính của corpus rồi tìm kiếm.
3. Tạo cả query gốc và bản dịch, tìm kiếm hai nhánh rồi hợp nhất kết quả.
4. Mở rộng query bằng từ đồng nghĩa hoặc thuật ngữ miền nghiệp vụ.

Không giả định dịch máy luôn tốt hơn. Dịch có thể làm sai tên sản phẩm, tên class, mã lỗi, số phiên bản hoặc từ viết tắt. Hãy giữ query gốc, đánh giá bản dịch như một chiến lược riêng và so sánh trên cùng query set.

Nếu hợp nhất kết quả từ nhiều ngôn ngữ, cần khử trùng theo Document ID và dùng chiến lược ranking nhất quán như reciprocal rank fusion. Không so sánh trực tiếp raw similarity score giữa các model hoặc metric khác nhau nếu chưa hiệu chuẩn.

### 5.4. Code-switching

Người dùng kỹ thuật thường viết câu tiếng Việt nhưng giữ thuật ngữ tiếng Anh:

~~~text
"Làm sao retry batch khi Milvus timeout?"
"Cấu hình HNSW ef_search trong vector store ở đâu?"
"Tại sao embedding query tiếng Anh không retrieve được tài liệu tiếng Việt?"
~~~

Nên giữ nguyên token kỹ thuật trong query. Nếu dùng query rewrite, lưu cả bản gốc và bản rewrite để đánh giá xem rewrite có làm mất tên API, từ khóa hoặc ý định không.

## 6. Đánh giá câu hỏi ngoài phạm vi

### 6.1. Tách retrieval failure và OOS

Một câu hỏi in-scope có thể không truy xuất được tài liệu vì embedding kém, chunking sai, filter lỗi hoặc index thiếu dữ liệu. Đó là retrieval failure.

Một câu hỏi OOS là câu hỏi mà ứng dụng không được kỳ vọng trả lời từ corpus/phạm vi hiện tại. Hệ thống nên nhận biết và abstain (từ chối trả lời có căn cứ) hoặc hỏi lại để làm rõ.

Ví dụ:

| Trường hợp | Nhãn | Hành vi mong đợi |
|---|---|---|
| Hỏi cách cấu hình VectorStore, tài liệu có sẵn | In-scope, answerable | Trả về bằng chứng liên quan |
| Hỏi cách cấu hình VectorStore, tài liệu có nhưng retrieval bỏ sót | In-scope, retrieval failure | Không tính là OOS; sửa retrieval |
| Hỏi chính sách chưa có trong corpus | Corpus OOS | Nêu không có bằng chứng và abstain |
| Hỏi thời tiết trong hệ thống tài liệu kỹ thuật | Domain OOS | Từ chối hoặc hướng người dùng về phạm vi hỗ trợ |
| Hỏi "cấu hình đó" khi không có ngữ cảnh | Ambiguous | Hỏi làm rõ |

### 6.2. Cơ chế quyết định abstain

Một retrieval gate có thể xem xét nhiều tín hiệu:

- Điểm tương đồng của kết quả đầu tiên.
- Khoảng cách giữa kết quả đầu và các kết quả tiếp theo.
- Số lượng tài liệu đạt ngưỡng relevance.
- Mức độ bao phủ bằng chứng trong top K.
- Kết quả của cross-encoder/reranker nếu có.
- Nhãn domain/scope từ bộ phân loại.
- Ngôn ngữ truy vấn và mức hỗ trợ của model.
- Metadata filter và phạm vi tenant.

Không dùng raw similarity score như xác suất câu trả lời đúng. Score phụ thuộc model, metric, backend, normalization và phân phối dữ liệu. Ngưỡng cần được hiệu chuẩn trên validation set, sau đó đánh giá lại trên test set chưa dùng để tuning.

Có thể dùng ngưỡng riêng theo ngôn ngữ hoặc loại truy vấn nếu dữ liệu cho thấy score distribution khác nhau. Tuy nhiên, không chia quá nhiều nhóm đến mức mỗi nhóm không đủ mẫu để hiệu chuẩn.

### 6.3. Chỉ số cho OOS và abstention

Định nghĩa:

- **OOS false acceptance rate:** tỷ lệ câu hỏi OOS mà hệ thống vẫn chấp nhận như có thể trả lời.
- **In-scope false rejection rate:** tỷ lệ câu hỏi có thể trả lời nhưng hệ thống abstain hoặc yêu cầu làm rõ không cần thiết.
- **Abstention precision:** tỷ lệ câu hỏi thực sự OOS trong toàn bộ câu hỏi mà hệ thống đã abstain.
- **Coverage:** tỷ lệ query mà hệ thống quyết định tiếp tục trả lời.
- **Selective risk:** tỷ lệ câu trả lời sai trong nhóm query mà hệ thống đã chấp nhận trả lời.

Ví dụ:

\[
OOS\ FAR = \frac{\text{OOS được chấp nhận}}{\text{Tổng query OOS}}
\]

\[
InScope\ FRR = \frac{\text{In-scope bị abstain}}{\text{Tổng query in-scope}}
\]

\[
Coverage = \frac{\text{Query được chấp nhận}}{\text{Tổng query}}
\]

\[
Selective\ Risk = \frac{\text{Câu trả lời sai trong nhóm được chấp nhận}}{\text{Tổng query được chấp nhận}}
\]

Hệ thống an toàn hơn thường giảm OOS false acceptance nhưng có thể làm tăng false rejection. Vì vậy, phải báo cáo đồng thời coverage và selective risk, không chỉ tối ưu một chỉ số.

## 7. Các chỉ số đánh giá retrieval

Với query q, gọi R(q) là tập tài liệu liên quan theo nhãn và A_K(q) là tập tài liệu hệ thống trả về trong top K.

### 7.1. Precision@K

\[
Precision@K(q)=\frac{|A_K(q)\cap R(q)|}{|A_K(q)|}
\]

Precision@K đo tỷ lệ kết quả trả về có liên quan. Nếu backend trả ít hơn K kết quả, mẫu số là số kết quả thực tế. Cần báo riêng trường hợp không có kết quả.

### 7.2. Recall@K

\[
Recall@K(q)=\frac{|A_K(q)\cap R(q)|}{|R(q)|}
\]

Recall@K đo tỷ lệ tài liệu liên quan mà top K tìm lại được. Chỉ tính cho query có tập relevant document đã được xác định.

### 7.3. Mean Reciprocal Rank

MRR đo vị trí của tài liệu liên quan đầu tiên:

\[
MRR=\frac{1}{Q}\sum_{q=1}^{Q}\frac{1}{rank_q}
\]

Nếu không có kết quả liên quan trong top K, reciprocal rank của query đó bằng 0. MRR hữu ích khi người dùng thường chỉ mở kết quả đầu tiên.

### 7.4. nDCG@K

Với nhãn relevance theo nhiều mức, nDCG đánh giá cả mức độ liên quan và vị trí:

\[
DCG@K=\sum_{i=1}^{K}\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

\[
nDCG@K=\frac{DCG@K}{IDCG@K}
\]

IDCG là DCG lý tưởng khi sắp xếp tài liệu theo grade relevance giảm dần. nDCG phù hợp khi tài liệu trả lời trực tiếp và tài liệu chỉ có bối cảnh có mức hữu ích khác nhau.

### 7.5. Macro average theo ngôn ngữ

Không nên chỉ tính trung bình toàn bộ query nếu số lượng tiếng Anh lớn hơn nhiều tiếng Việt. Hãy tính metric theo từng nhóm ngôn ngữ trước:

\[
MacroRecall@K=\frac{1}{L}\sum_{l=1}^{L}Recall@K_l
\]

Trong đó L là số nhóm ngôn ngữ và Recall@K_l là trung bình trong nhóm l. Có thể báo cả macro average và micro/weighted average để phản ánh hai góc nhìn: chất lượng công bằng giữa các ngôn ngữ và chất lượng theo phân bố traffic thực tế.

## 8. Xây dựng evaluator trong ứng dụng Spring AI

Spring AI cung cấp VectorStore và SearchRequest để chạy retrieval bằng adapter thực tế. Phần evaluator nên độc lập với backend để có thể dùng cùng một bộ query cho PGvector, Milvus, Redis hoặc một vector store khác.

### 8.1. Mô hình test case

~~~java
import java.util.Map;
import java.util.Set;

public record RetrievalCase(
        String queryId,
        String query,
        String queryLanguage,
        String queryStyle,
        boolean inScope,
        boolean answerable,
        String oosReason,
        Map<String, Integer> relevanceByDocumentId,
        String filterExpression
) {
    public Set<String> relevantDocumentIds() {
        return relevanceByDocumentId.entrySet().stream()
                .filter(entry -> entry.getValue() > 0)
                .map(Map.Entry::getKey)
                .collect(java.util.stream.Collectors.toSet());
    }
}
~~~

Test case chứa query language và query style để kết quả có thể được phân tích theo nhóm. relevanceByDocumentId lưu grade 0–3, còn filterExpression mô tả phạm vi metadata phải áp dụng cho truy vấn.

### 8.2. Chạy truy vấn qua VectorStore

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class VectorStoreRetrievalRunner {

    private final VectorStore vectorStore;

    public VectorStoreRetrievalRunner(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> retrieve(RetrievalCase testCase, int topK) {
        SearchRequest.Builder builder = SearchRequest.builder()
                .query(testCase.query())
                .topK(topK);

        if (testCase.filterExpression() != null
                && !testCase.filterExpression().isBlank()) {
            builder.filterExpression(testCase.filterExpression());
        }

        return vectorStore.similaritySearch(builder.build());
    }
}
~~~

Runner sử dụng cùng VectorStore bean và cấu hình thực tế của ứng dụng. Khi so sánh model hoặc backend, cần cố định corpus snapshot, filter, topK và các bước xử lý query. Nếu muốn đánh giá riêng embedding model, phải tạo lại vector corpus bằng từng model và ghi rõ mỗi model đang dùng index tương ứng.

### 8.3. Tính Recall@K từ kết quả

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import org.springframework.ai.document.Document;

public final class RetrievalMetrics {

    private RetrievalMetrics() {
    }

    public static double recallAtK(
            Set<String> relevantIds,
            List<Document> retrieved
    ) {
        if (relevantIds.isEmpty()) {
            return Double.NaN;
        }

        Set<String> retrievedIds = new HashSet<>();
        for (Document document : retrieved) {
            retrievedIds.add(document.getId());
        }

        retrievedIds.retainAll(relevantIds);
        return (double) retrievedIds.size() / relevantIds.size();
    }

    public static double precisionAtK(
            Set<String> relevantIds,
            List<Document> retrieved
    ) {
        if (retrieved.isEmpty()) {
            return 0.0;
        }

        long relevantCount = retrieved.stream()
                .map(Document::getId)
                .filter(relevantIds::contains)
                .distinct()
                .count();

        return (double) relevantCount / retrieved.size();
    }
}
~~~

Đây là phần lõi tính metric theo ID. Evaluator đầy đủ cần xử lý duplicate, query không có relevant document, kết quả lỗi/timeout và ghi lại thứ hạng. Với OOS query, không gọi Recall@K khi tập relevant rỗng; hãy đánh giá quyết định abstain bằng các chỉ số OOS riêng.

## 9. Đánh giá end-to-end và phân tích lỗi

Chỉ số retrieval không phản ánh toàn bộ trải nghiệm. Nếu ứng dụng có reranker, prompt hoặc LLM answer generation, cần đánh giá riêng từng tầng:

1. Query normalization/language detection có giữ đúng ý định không?
2. Embedding có đưa query gần tài liệu liên quan không?
3. VectorStore có trả đúng candidate trong top K không?
4. Metadata filter có loại nhầm tài liệu hợp lệ không?
5. Reranker có cải thiện thứ hạng không?
6. OOS gate có nhận biết khi không đủ bằng chứng không?
7. Nếu sinh câu trả lời, nội dung có được hỗ trợ bởi các tài liệu đã truy xuất không?

Giữ log đánh giá theo query_id, query language, corpus version, model version, filter profile, candidate IDs, reranked IDs và quyết định abstain. Với dữ liệu production, hạn chế lưu query text hoặc nội dung tài liệu nhạy cảm; có thể dùng ID, hash và sampling theo chính sách bảo mật.

### 9.1. Phân tích lỗi theo nhóm

Khi metric giảm, chia lỗi thành các nhóm:

| Nhóm lỗi | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Language mismatch | Query tiếng Anh không tìm được tài liệu tiếng Việt | Đánh giá multilingual model, query translation và hybrid search |
| Missing diacritics | Query không dấu có Recall@K thấp | Thử normalization/augmentation có kiểm soát |
| Code-switching | Câu trộn Việt-Anh bị lệch ý | Giữ token kỹ thuật và thêm truy vấn thực tế |
| Exact identifier | Tên API hoặc mã lỗi không xuất hiện trong top K | Bổ sung lexical retrieval hoặc filter chính xác |
| Chunking | Tài liệu đúng có trong corpus nhưng chunk không chứa đủ ngữ cảnh | Điều chỉnh chunk boundary, overlap và metadata |
| Filter | Query đúng nhưng tài liệu bị loại | Kiểm tra tenant, language, version và filter expression |
| OOS false acceptance | Câu ngoài corpus vẫn được chấp nhận | Hiệu chuẩn gate, kiểm tra evidence coverage và scope classifier |
| In-scope false rejection | Query có tài liệu nhưng bị abstain | Điều chỉnh threshold và phân tích score theo nhóm |
| Ambiguous query | Kết quả dao động theo ngữ cảnh thiếu | Hỏi làm rõ hoặc dùng context hội thoại hợp lệ |

Không thay model ngay khi thấy một nhóm query thất bại. Trước hết xác định lỗi đến từ dữ liệu, chunking, filter, embedding, ranking hay quyết định scope.

## 10. Thiết kế thí nghiệm so sánh

Khi thay đổi embedding model, query rewrite hoặc retrieval strategy, dùng cùng test set và corpus snapshot. Một ma trận thí nghiệm ví dụ:

| Experiment | Embedding | Query strategy | Retrieval | Mục tiêu |
|---|---|---|---|---|
| A | Model multilingual hiện tại | Query gốc | Vector topK | Baseline |
| B | Model multilingual mới | Query gốc | Vector topK | So sánh embedding |
| C | Model multilingual hiện tại | Query gốc + bản dịch | Hợp nhất hai nhánh | Đánh giá translation |
| D | Model multilingual hiện tại | Query gốc | Hybrid lexical + vector | Đánh giá exact terms |
| E | Cấu hình tốt nhất | Query gốc | Vector + reranker + OOS gate | Đánh giá end-to-end |

Chỉ thay đổi một yếu tố chính trong mỗi thí nghiệm. Nếu đổi đồng thời model, chunker, index và threshold, không thể xác định thành phần nào tạo ra cải thiện.

### 10.1. Báo cáo theo nhóm

Báo cáo nên có:

- Số query và tỷ lệ answerable/OOS.
- Recall@K, Precision@K, MRR và nDCG@K theo query language.
- Ma trận query language/document language.
- Metric theo query style: có dấu, không dấu, code-switching, identifier.
- OOS false acceptance, in-scope false rejection, coverage và selective risk.
- p50/p95 latency nếu có so sánh vận hành.
- Khoảng tin cậy hoặc phân phối metric khi số mẫu đủ lớn.

Với nhóm nhỏ, công bố số lượng mẫu và tránh kết luận mạnh từ chênh lệch rất ít query. Có thể bootstrap theo query để ước lượng khoảng tin cậy cho metric trung bình.

### 10.2. Ngưỡng chấp nhận

Không có một ngưỡng Recall@K hoặc OOS FAR phù hợp cho mọi sản phẩm. Nhóm phát triển cần xác định tiêu chí dựa trên:

- Mức độ quan trọng của từng ngôn ngữ.
- Tỷ lệ traffic dự kiến theo ngôn ngữ.
- Mức độ nghiêm trọng nếu trả lời khi không có bằng chứng.
- Chi phí của việc abstain nhầm một câu hỏi hợp lệ.
- SLA latency và ngân sách tài nguyên.

Có thể đặt ngưỡng tối thiểu riêng cho từng nhóm ngôn ngữ và một giới hạn tối đa cho OOS false acceptance. Không để điểm tiếng Anh cao bù cho chất lượng tiếng Việt thấp nếu tiếng Việt là ngôn ngữ chính của sản phẩm.

## 11. Checklist triển khai đánh giá

- Xác định rõ các ngôn ngữ và domain mà sản phẩm cam kết hỗ trợ.
- Tách query language và document language.
- Tạo test set tiếng Việt có dấu, không dấu, viết tắt và code-switching.
- Tạo test set cross-lingual theo từng cặp ngôn ngữ.
- Bổ sung truy vấn có tên API, mã lỗi, version và định danh chính xác.
- Tạo OOS set riêng cho domain, corpus, unsupported language và ambiguous.
- Gán nhãn relevance theo rubric có nhiều mức.
- Kiểm tra chéo nhãn và xử lý bất đồng.
- Tách test theo intent/source/time để hạn chế leakage.
- Giữ cố định corpus snapshot, model, filter và topK trong từng thí nghiệm.
- Báo cáo Recall@K, Precision@K, MRR và nDCG@K.
- Báo cáo macro metric theo ngôn ngữ và ma trận cross-lingual.
- Đo OOS false acceptance, in-scope false rejection, coverage và selective risk.
- Hiệu chuẩn threshold trên validation set, đánh giá cuối trên test set.
- Lưu cấu hình, phiên bản dataset và kết quả để tái lập.

## 12. Kết luận

Đánh giá truy vấn tiếng Việt, truy vấn đa ngôn ngữ và câu hỏi ngoài phạm vi cần một bộ dữ liệu phản ánh cách người dùng thực sự đặt câu hỏi. Bộ test phải tách ngôn ngữ truy vấn khỏi ngôn ngữ tài liệu, có biến thể tiếng Việt có dấu/không dấu, code-switching, truy vấn chéo ngôn ngữ và các nhóm OOS được gán nhãn rõ ràng.

Recall@K, Precision@K, MRR và nDCG đo chất lượng xếp hạng tài liệu liên quan. Macro average và ma trận query-language/document-language giúp phát hiện chênh lệch giữa các ngôn ngữ. Với câu hỏi OOS, cần đo false acceptance, false rejection, coverage và selective risk để cân bằng giữa trả lời hữu ích và abstain khi thiếu bằng chứng.

Trong Spring AI, có thể dùng EmbeddingModel và VectorStore thật của ứng dụng trong một evaluator độc lập, giữ nguyên corpus snapshot và cấu hình truy vấn để so sánh các chiến lược. Khi kết quả được phân tích theo nhóm lỗi và lưu cùng phiên bản dữ liệu/model, nhóm phát triển có thể cải thiện đúng tầng gây lỗi thay vì chỉ tối ưu một điểm similarity tổng hợp.

## Tài liệu tham khảo

- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – Embedding Models](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [BEIR: A Heterogeneous Benchmark for Information Retrieval](https://arxiv.org/abs/2104.08663)
- [MIRACL: A Multilingual Retrieval Dataset](https://arxiv.org/abs/2210.09984)
- [MTEB: Massive Text Embedding Benchmark](https://arxiv.org/abs/2210.07316)
