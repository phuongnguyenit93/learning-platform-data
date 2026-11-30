# Embedding, mô hình suy luận và tính tương thích của vector

## 1. Bối cảnh và mục tiêu

Tìm kiếm từ khóa hoạt động tốt khi người dùng nhập những từ gần với nội dung được lưu. Nhưng trong thực tế, cùng một ý định có thể được diễn đạt bằng nhiều cách: “máy pha cà phê nhỏ gọn”, “máy pha espresso mini” hoặc “thiết bị pha cà phê cho căn bếp nhỏ”. Tìm kiếm lexical có thể bỏ lỡ kết quả nếu các từ khác nhau; semantic search dùng embedding để biểu diễn nội dung thành vector, sau đó tìm những vector gần nhau trong không gian số.

Embedding chỉ hữu ích khi vector được tạo và so sánh theo một hợp đồng tương thích. Một vector 768 chiều từ mô hình A không thể tự động so sánh có ý nghĩa với vector 768 chiều từ mô hình B chỉ vì cùng số chiều. Mô hình, phiên bản, tokenizer, cách tiền xử lý, vai trò input, cách chunk và metric similarity đều có thể ảnh hưởng kết quả.

Bài học tập trung vào ba phần liên kết:

- **Embedding:** văn bản hoặc nội dung được biến thành dãy số như thế nào, dense vector và sparse vector khác nhau ra sao.
- **Mô hình suy luận (inference):** mô hình được triển khai ở đâu, endpoint nhận input và trả embedding thế nào, inference chạy ở ingest hay search time.
- **Tính tương thích:** điều kiện để vector tài liệu và vector truy vấn nằm trong cùng không gian biểu diễn, cách quản lý phiên bản và di trú khi đổi mô hình.

Bài thuộc chương **Vector và ngữ nghĩa** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Giải thích embedding, vector space, dimensions và similarity.
2. Phân biệt dense embedding, sparse embedding và embedding đa phương thức.
3. Mô tả các bước tokenizer, encoder, pooling và normalization ở mức khái niệm.
4. Phân biệt mô hình, model deployment và inference endpoint.
5. Chọn vị trí chạy inference ở ứng dụng, ingest pipeline hoặc query time.
6. Xác định hợp đồng tương thích giữa document embedding và query embedding.
7. Cấu hình dense_vector, semantic_text hoặc semantic theo khả năng của Elasticsearch và model.
8. Lập kế hoạch nâng phiên bản model mà không trộn vector từ các không gian khác nhau.
9. Đánh giá chất lượng semantic retrieval bằng tập truy vấn và metric phù hợp.

> **Phạm vi:** Các ví dụ dùng Elasticsearch REST API và Kibana Dev Tools Console. Endpoint và model cụ thể phụ thuộc phiên bản Elastic Stack, license, deployment và provider. Phần lab dùng một endpoint minh họa có điều kiện phiên bản; nếu môi trường không hỗ trợ model đó, thay bằng inference endpoint tương thích đã được quản trị viên cấu hình.

## 2. Embedding là gì?

### 2.1. Từ nội dung thành vector

Embedding model nhận đầu vào như câu, đoạn văn, hình ảnh hoặc nội dung đa phương thức và chuyển nó thành một vector số có số chiều cố định. Ví dụ minh họa:

~~~json
{
  "text": "Máy pha cà phê nhỏ gọn cho căn bếp",
  "embedding": [0.12, -0.08, 0.31, 0.44, -0.17]
}
~~~

Vector 5 chiều trong ví dụ chỉ để minh họa cấu trúc. Mô hình thật thường tạo vector có hàng trăm hoặc hàng nghìn chiều. Mỗi chiều không phải một nhãn có thể đọc trực tiếp như “cà phê”, “kích thước” hay “giá”; ý nghĩa được phân bố trong toàn bộ vector đã học.

Hai nội dung gần nhau về ngữ nghĩa có xu hướng tạo vector gần nhau theo metric mà mô hình được huấn luyện để hỗ trợ. Ví dụ, câu hỏi “thiết bị pha espresso cỡ nhỏ” có thể gần với mô tả “máy pha cà phê mini” dù hai câu không dùng chính xác cùng từ.

Embedding không phải phép dịch văn bản thành một mã định danh duy nhất. Nó là biểu diễn số phục vụ tác vụ cụ thể, chịu ảnh hưởng của dữ liệu huấn luyện, kiến trúc, tokenizer, hướng dẫn đầu vào và cách sử dụng model.

### 2.2. Vector space và dimensions

Một vector có dims = 5 là một điểm trong không gian 5 chiều. Mỗi document được biểu diễn bằng một điểm; query cũng được chuyển thành một điểm. Vector search xếp hạng document theo độ tương tự hoặc khoảng cách giữa hai điểm.

Một số nguyên tắc:

- Tất cả vector trong cùng field dense_vector phải có cùng số chiều.
- Query vector phải có số chiều phù hợp với field đang tìm.
- Thứ tự tọa độ có ý nghĩa; không được hoán đổi hoặc cắt vector tùy tiện.
- Không gian vector được xác định bởi model và cách model nhận input, không chỉ bởi số chiều.
- Hai vector cùng chiều vẫn có thể thuộc hai không gian khác nhau và không thể so sánh ngữ nghĩa trực tiếp.

Số chiều lớn hơn không tự động có nghĩa chất lượng tốt hơn. Nó có thể tăng dung lượng lưu trữ, chi phí inference, RAM, chi phí xây chỉ mục và độ trễ. Chọn model/dimension theo chất lượng retrieval đo được trên dữ liệu thật.

### 2.3. Dense embedding và sparse embedding

| Đặc điểm | Dense embedding | Sparse embedding |
|---|---|---|
| Biểu diễn | Mảng số có độ dài cố định | Tập cặp token/feature và trọng số, thường phần lớn vị trí bằng 0 |
| Trọng tâm | Quan hệ ngữ nghĩa phân bố trong vector | Trọng số trên các token hoặc feature được kích hoạt |
| Truy vấn | kNN, vector similarity | Sparse retrieval hoặc inverted-index style scoring |
| Field thường gặp | dense_vector | sparse_vector hoặc field semantic tự quản lý |
| Ví dụ model | Text embedding model dense | Learned sparse model như ELSER |

Dense vector thường dùng nearest-neighbor search để lấy các điểm gần query. Sparse embedding tạo trọng số cho các token/feature, có thể khớp những biểu đạt liên quan ngay cả khi token khác nhau nhờ model đã học mở rộng ngữ nghĩa.

Không nên giả định mọi semantic model đều tạo dense vector. Endpoint inference quyết định loại biểu diễn và field phù hợp. Với semantic_text, Elasticsearch có thể chọn lưu trữ dense hoặc sparse vector tùy endpoint và cấu hình.

### 2.4. Embedding văn bản và embedding đa phương thức

Text embedding biểu diễn văn bản. Multimodal embedding có thể đưa văn bản, hình ảnh, âm thanh, video hoặc tài liệu vào một không gian biểu diễn chung nếu model được huấn luyện hỗ trợ các modality đó.

Ví dụ:

- Người dùng nhập mô tả “chiếc ghế màu xanh có chân gỗ”; hệ thống tìm ảnh sản phẩm tương ứng.
- Người dùng đưa một hình ảnh; hệ thống tìm những hình ảnh hoặc đoạn mô tả tương tự.
- Người dùng tìm trong tài liệu PDF đã được chuyển thành input mà model hỗ trợ.

Một model chỉ hỗ trợ text không tự động hiểu ảnh hoặc audio. Cần xác nhận input modality được endpoint hỗ trợ và cách đóng gói dữ liệu trước khi gửi inference.

## 3. Mô hình tạo embedding và đường đi của input

### 3.1. Các bước ở mức khái niệm

Một text embedding model thường xử lý nội dung qua các bước:

1. **Chuẩn bị input:** làm sạch hoặc chuẩn hóa nội dung theo quy tắc đã chọn.
2. **Tokenization:** chuyển chuỗi thành token ID mà model hiểu.
3. **Encoder:** mạng neural, thường dựa trên Transformer, tạo hidden representation cho token.
4. **Pooling hoặc projection:** kết hợp representation thành vector cấp câu/đoạn; cách làm phụ thuộc model.
5. **Normalization hoặc quantization:** chuẩn hóa độ dài vector hoặc chuyển sang kiểu biểu diễn khác nếu model/pipeline yêu cầu.
6. **Trả kết quả:** endpoint trả embedding cùng metadata hoặc lỗi inference.

Đây là mô tả tổng quát. Không phải model nào cũng dùng cùng pooling, normalization hoặc định dạng đầu ra. Ứng dụng không nên tự áp dụng một bước xử lý bổ sung nếu model đã quy định cách đó.

### 3.2. Tokenizer, giới hạn input và truncation

Mô hình thường giới hạn input theo token, không theo số ký tự. Hai đoạn có cùng số ký tự nhưng số token khác nhau, đặc biệt với mã nguồn, URL, tiếng Việt có dấu, từ ghép, ký hiệu hoặc nội dung đa ngôn ngữ.

Khi input dài hơn giới hạn:

- Provider có thể từ chối request.
- Model hoặc endpoint có thể cắt phần vượt giới hạn (truncation).
- Hệ thống có thể chia nội dung thành nhiều chunk rồi tạo embedding cho từng phần.

Truncation âm thầm có thể làm mất phần cuối tài liệu, nơi chứa kết luận hoặc thông tin quan trọng. Hãy kiểm tra giới hạn token, phản hồi của endpoint và chính sách truncation. Đối với tài liệu dài, thiết kế chunking có chủ đích và giữ liên kết về document gốc.

### 3.3. Pooling và một vector đại diện cho đoạn văn

Encoder có thể trả representation cho từng token. Pooling biến chuỗi representation đó thành một vector đại diện cho câu hoặc đoạn. Một số model dùng token đặc biệt, một số dùng mean pooling hoặc projection head riêng.

Vì vậy, không lấy hidden states tùy ý từ một language model rồi coi chúng tương đương với embedding chuyên cho retrieval. Hãy dùng đúng embedding model và cách tạo vector được model/provider công bố.

### 3.4. Normalization và metric

Một số model xuất vector đã được chuẩn hóa về độ dài 1; một số không. Cách tính similarity phải phù hợp với cách model tạo vector:

- **Cosine similarity:** so sánh góc giữa hai vector; ít phụ thuộc độ lớn vector. Elasticsearch chuẩn hóa vector khi index field dense vector với similarity cosine.
- **Dot product:** nhân vô hướng. Với dense vector kiểu float, cấu hình này yêu cầu cả document vector và query vector đã được chuẩn hóa thành unit length.
- **L2 norm:** dựa trên khoảng cách Euclidean; điểm gần nhau hơn có khoảng cách nhỏ hơn.
- **Max inner product:** giữ ảnh hưởng của độ lớn vector; phù hợp khi model được thiết kế để dùng inner product.

Không tự chuẩn hóa vector hoặc đổi similarity chỉ vì thấy ví dụ trên mạng. Hãy theo hướng dẫn của model và mapping. Đặc biệt, vector zero không có cosine similarity xác định.

### 3.5. Asymmetric retrieval: query và document có thể khác vai trò

Một số embedding model được huấn luyện cho truy hồi bất đối xứng: document và query có vai trò khác nhau. Model có thể hỗ trợ task-specific adapter, prefix hoặc input type riêng cho mỗi vai trò.

Ví dụ endpoint text embedding có thể nhận:

~~~http
POST /_inference/text_embedding/my-text-embedding-endpoint
{
  "input": "Máy pha cà phê nhỏ gọn cho gia đình",
  "input_type": "INGEST"
}
~~~

Khi tạo vector cho câu tìm kiếm, model có thể yêu cầu input_type SEARCH:

~~~http
POST /_inference/text_embedding/my-text-embedding-endpoint
{
  "input": "Thiết bị espresso mini cho căn bếp nhỏ",
  "input_type": "SEARCH"
}
~~~

Hai input type này vẫn dùng cùng endpoint/model nhưng thể hiện hai vai trò được model hỗ trợ. Không phải service nào cũng hỗ trợ mọi input type; hãy xem tài liệu provider. Nếu model yêu cầu prefix như query: và passage:, phải áp dụng đúng, nhất quán với hướng dẫn của model.

### 3.6. Tiếng Việt và dữ liệu đa ngôn ngữ

Model đa ngôn ngữ không có nghĩa chất lượng ngang nhau ở mọi ngôn ngữ hoặc mọi miền nghiệp vụ. Cần kiểm thử trên truy vấn tiếng Việt có dấu, không dấu, viết tắt, tên riêng, mã sản phẩm và câu pha trộn tiếng Anh.

Một bộ test tốt nên có các biến thể:

- Cùng ý nghĩa nhưng khác từ: “máy pha cà phê” và “máy pha espresso”.
- Có/không dấu: “ca phe” và “cà phê”.
- Câu hỏi ngắn và câu diễn đạt dài.
- Tên sản phẩm, model number, mã SKU.
- Từ phủ định hoặc ràng buộc: “không dùng viên nén”, “dưới 2 triệu”.

Embedding có thể mạnh về ngữ nghĩa nhưng kém với mã định danh chính xác. Thường nên kết hợp lexical search cho mã, tên riêng hoặc exact phrase với semantic retrieval cho ý định và diễn đạt tự nhiên.

## 4. Mô hình suy luận và inference endpoint

### 4.1. Phân biệt model, deployment và endpoint

Ba khái niệm này liên quan nhưng không đồng nhất:

- **Model:** artifact và cấu hình đã được huấn luyện, gồm kiến trúc, weights, tokenizer, dimension, task và giới hạn input.
- **Deployment/runtime:** tài nguyên tính toán đang chạy model, ví dụ ML node của Elasticsearch, GPU service của provider hoặc server tự vận hành.
- **Inference endpoint:** giao diện có ID và task type để ứng dụng/Elasticsearch gửi input, nhận embedding hoặc kết quả suy luận.

Endpoint không phải model weights. Nó định tuyến request đến model/runtime cụ thể và mang theo cấu hình như service, model ID, task settings và thông tin xác thực provider.

### 4.2. Các cách vận hành inference

| Cách chạy | Nơi tạo embedding | Ưu điểm | Điều cần quản lý |
|---|---|---|---|
| Ứng dụng gọi model trực tiếp | Backend hoặc worker ứng dụng | Kiểm soát toàn bộ pipeline, dễ tích hợp nhiều hệ thống | SDK, batching, retry, version và đồng bộ model |
| Elasticsearch Inference API với model trên ML node | ML deployment của cluster | Quản lý gần index, không cần tự gọi provider từ ứng dụng | ML node, model deployment, tài nguyên và quyền |
| Elastic Inference Service hoặc endpoint managed | Hạ tầng inference được quản lý | Giảm công việc vận hành model | License, phiên bản, quota, chi phí và network |
| External inference endpoint | Provider bên ngoài hoặc server riêng | Linh hoạt chọn model và hạ tầng | API key, latency mạng, dữ liệu gửi ra ngoài và SLA |

Elasticsearch Inference API cung cấp endpoint thống nhất cho nhiều task như text_embedding, sparse_embedding, embedding, rerank hoặc completion tùy phiên bản và service. Endpoint task type phải khớp với field/query đang sử dụng.

### 4.3. Ingest-time inference

Ở ingest-time, hệ thống tạo embedding khi tài liệu được đưa vào index:

1. Backend gửi document hoặc pipeline nhận document.
2. Inference endpoint tạo embedding.
3. Elasticsearch lưu văn bản cùng vector hoặc lưu qua field semantic.
4. Search time chỉ cần tạo embedding cho query rồi tìm vector gần nhất.

Ưu điểm là document chỉ cần embed khi tạo hoặc cập nhật, phù hợp với kho dữ liệu ít thay đổi và truy vấn nhiều. Chi phí inference chuyển sang ingestion, nên bulk indexing có thể chậm hơn và cần kiểm soát batch, concurrency, retry.

### 4.4. Search-time inference

Ở search-time, query được chuyển thành embedding ngay khi người dùng tìm kiếm. Vector này phải tương thích với vector document đã lưu. Nếu dùng semantic_text hoặc semantic field, semantic query có thể gọi inference endpoint được khai báo trong mapping.

Search-time inference giúp ứng dụng không cần tự tạo vector query, nhưng làm tăng latency và phụ thuộc endpoint. Nếu endpoint unavailable, semantic query có thể thất bại dù vector document đã được index.

### 4.5. Dùng cùng endpoint hay tách endpoint ingest/search?

Mặc định, một inference endpoint có thể được dùng cho cả ingest và search. Một số mô hình hoặc triển khai cần endpoint riêng cho hai vai trò, ví dụ để cấu hình input_type hoặc tài nguyên inference khác nhau.

Nếu tách endpoint, hai endpoint phải tạo embedding tương thích với nhau. Chỉ giống số chiều là chưa đủ; cần cùng underlying model hoặc cặp model/task được nhà cung cấp thiết kế tương thích, cùng metric, normalization, element type và quy tắc tiền xử lý.

### 4.6. Quyền truy cập và dữ liệu gửi tới inference provider

Inference endpoint có thể chạy trong cluster hoặc gửi nội dung tới dịch vụ bên ngoài. Trước khi chọn provider, xác nhận nơi xử lý dữ liệu, data residency, retention, mã hóa, SLA và điều khoản sử dụng. Không gửi trường chứa thông tin cá nhân hoặc bí mật nếu chưa có cơ sở và biện pháp bảo vệ phù hợp.

- Giữ API key trong secure settings/secret manager hoặc cơ chế credential được Elasticsearch hỗ trợ.
- Cấp quyền tạo/quản lý endpoint và gọi inference theo nguyên tắc least privilege.
- Không đưa API key vào mapping, document, Git hoặc log.
- Giới hạn field được gửi tới model; loại bỏ dữ liệu không cần cho retrieval.
- Ghi log model ID, endpoint ID, latency và lỗi; tránh log raw text nhạy cảm.
- Áp dụng tenant/ACL filter ở search layer. Embedding không thay thế authorization.


## 5. Hợp đồng tương thích của vector

### 5.1. Cùng số chiều chưa đủ

Giả sử model A và model B đều xuất vector 768 chiều. Điều đó chỉ chứng minh hai output có cùng độ dài. Nó không chứng minh:

- Cùng tọa độ mang cùng ý nghĩa.
- Cùng cách tokenization và pooling.
- Cùng dữ liệu huấn luyện hoặc objective retrieval.
- Cùng normalization hoặc scale.
- Cùng cách xử lý query và document.
- Cùng modality hoặc cách chunk nội dung.

Một vector query từ model B so với vector document từ model A có thể tạo ra điểm số hợp lệ về mặt toán học nhưng thứ hạng không có ý nghĩa ngữ nghĩa. Elasticsearch không thể tự suy ra model đã tạo một mảng số được index thủ công.

### 5.2. Các thành phần của compatibility contract

| Thành phần | Điều cần khớp hoặc tương thích | Hậu quả nếu lệch |
|---|---|---|
| Underlying model | Cùng model hoặc cặp model được nhà cung cấp xác nhận tương thích | Vector thuộc các không gian khác nhau |
| Model revision | Cùng phiên bản weights/tokenizer hoặc phiên bản có bảo đảm tương thích | Ranking thay đổi sau khi cập nhật |
| Dimensions | Cùng số chiều | Query có thể bị từ chối hoặc không thể gán vào field |
| Task/input type | Cùng quy tắc ingest/search mà model yêu cầu | Query và document được mã hóa theo mục tiêu khác nhau |
| Tokenizer và preprocessing | Quy tắc chuẩn hóa, ngôn ngữ, prefix và ký tự nhất quán | Cùng nội dung có thể tạo biểu diễn khác |
| Pooling và normalization | Theo cùng đặc tả model | Similarity score và ranking sai lệch |
| Similarity metric | Metric phù hợp với model và vector encoding | Thứ hạng không phản ánh mục tiêu huấn luyện |
| Element type/quantization | Cấu hình lưu trữ được hỗ trợ và có đánh giá chất lượng | Mất độ chính xác hoặc sai kiểu dữ liệu |
| Chunking | Chiến lược, kích thước và overlap tương thích | Vector đại diện cho những đoạn nội dung khác nhau |
| Modality | Cùng modality hoặc không gian đa phương thức được model thiết kế chung | Không thể so sánh text/image/audio tùy tiện |

Hãy lưu contract này trong cấu hình triển khai hoặc tài liệu model registry. Tối thiểu cần biết model ID, revision, inference endpoint ID, task type, dimensions, similarity, element type, preprocessing/chunking version và thời điểm áp dụng.

### 5.3. Cùng model nhưng khác input role có thể vẫn tương thích

Một số model retrieval được thiết kế để mã hóa query và passage theo hai nhánh hoặc task adapter khác nhau. Khi đó vector query và document không nhất thiết được tạo từ cùng một request setting; chúng tương thích vì model được huấn luyện để so sánh hai vai trò này.

Không tự đổi SEARCH thành INGEST hoặc bỏ prefix chỉ để request chạy được. Hãy làm đúng quy ước của model. Nếu model yêu cầu một endpoint riêng cho query và document, cấu hình cả hai endpoint trong cùng một contract và kiểm tra chúng thuộc cùng bộ model tương thích.

### 5.4. Không trộn model khác nhau trong một field hoặc alias

Giả sử index cũ dùng model A, index mới dùng model B nhưng cả hai cùng 768 dimensions. Nếu alias trỏ đến cả hai index và query được embedding bằng model B, Elasticsearch có thể so sánh query vector với document vector A và B. Kết quả có thể bị lệch dù request không báo lỗi.

Vấn đề còn có thể xuất hiện khi:

- Data stream rollover tạo backing index mới sau một lần nâng version.
- Alias trỏ đến index được tạo ở các thời điểm khác nhau.
- Search nhiều index hoặc cross-cluster search.
- Inference endpoint mặc định thay đổi theo phiên bản/deployment.
- Endpoint query-time khác endpoint ingest-time mà không có bảo đảm tương thích.

Cách phòng tránh là khai báo inference endpoint tường minh, theo dõi model settings của từng index và tránh gộp kết quả từ các embedding space không tương thích. Không coi tên field hoặc số dimensions là bằng chứng đủ.

### 5.5. Thay model phải tạo lại document embedding

Khi đổi model, thông thường cần tạo lại embedding cho toàn bộ tài liệu theo model mới. Không thể biến vector A thành vector B bằng cách đổi mapping hoặc thay tên endpoint.

Quy trình an toàn:

1. Tạo endpoint/model revision mới và ghi nhận contract.
2. Tạo field hoặc index đích dành cho vector mới.
3. Re-embed toàn bộ tài liệu bằng model mới, giữ source ID và metadata.
4. Tạo query embedding bằng endpoint mới.
5. Đánh giá retrieval trên tập test cố định và so sánh với model cũ.
6. Chạy shadow query hoặc dual-read để kiểm tra kết quả thực tế.
7. Chuyển alias hoặc traffic sang index mới khi đạt tiêu chí.
8. Giữ phương án rollback trong thời gian quan sát; chỉ dọn index cũ theo quy trình vận hành.

Nếu model mới chỉ thay đổi cách lượng tử hóa hoặc kiểu lưu trữ nhưng underlying embedding vẫn tương thích, có thể có lựa chọn cập nhật mapping/đọc lại dữ liệu tùy field type và phiên bản. Tuy nhiên phải kiểm tra tài liệu chính thức, thử trên index staging và benchmark; đừng suy ra tương thích chỉ từ dimensions.


### 5.6. Chunking và lưu trữ embedding

### 5.6.1. Vì sao cần chunking?

Embedding model có giới hạn input và một vector duy nhất cho tài liệu quá dài có thể làm mất những chi tiết cục bộ. Ví dụ một tài liệu sản phẩm chứa thông số, hướng dẫn bảo trì, bảo hành và điều kiện sử dụng. Một vector đại diện duy nhất có thể làm mờ phần thông tin mà query đang hỏi.

Chunking chia tài liệu thành các đoạn nhỏ hơn, tạo embedding cho từng đoạn và giữ liên kết về document gốc. Khi tìm kiếm, hệ thống tìm các chunk phù hợp rồi hiển thị đoạn hoặc document cha.

### 5.6.2. Kích thước chunk và overlap

Chunk quá lớn có thể chứa nhiều chủ đề không liên quan; chunk quá nhỏ có thể mất ngữ cảnh. Overlap giúp giữ câu hoặc ý nối giữa hai chunk nhưng làm tăng số vector, storage và inference cost.

| Quyết định | Nếu quá thấp/nhỏ | Nếu quá cao/lớn |
|---|---|---|
| Chunk size | Thiếu ngữ cảnh, nhiều mảnh rời | Trộn nhiều chủ đề, tăng latency |
| Overlap | Có thể cắt mất quan hệ giữa hai đoạn | Lặp nội dung và tăng số vector |
| Số chunk/document | Không bao phủ đủ tài liệu | Tăng chi phí index và search |
| Giới hạn token | Cắt mất phần nội dung quan trọng | Tốn tài nguyên và thời gian inference |

Đừng chọn chunk size chỉ theo số ký tự. Tokenization khác nhau giữa model; hãy kiểm tra giới hạn token và hướng dẫn chunking của endpoint. Với semantic_text, Elasticsearch có thể tự chunk theo cấu hình endpoint hoặc chunking_settings. Với dense_vector tự quản lý, ứng dụng phải tự chia chunk và lưu metadata.

### 5.6.3. Metadata cần giữ cùng chunk

Mỗi chunk nên truy ngược được về tài liệu nguồn. Thường cần giữ:

- ID document cha và ID chunk.
- Thứ tự chunk hoặc offset bắt đầu/kết thúc.
- Tenant, quyền truy cập, nguồn và thời điểm cập nhật.
- Phiên bản nội dung/preprocessing/chunking.
- Inference model contract đã dùng để tạo embedding.

Khi document cha thay đổi, cần xác định chunk nào được tạo lại và xóa chunk cũ. Nếu chỉ index chunk mới mà không dọn chunk đã lỗi thời, kết quả search có thể chứa nội dung cũ.

### 5.6.4. Chunking là một phần của model contract

Hai pipeline dùng cùng model nhưng chia nội dung khác nhau có thể tạo tập vector khác nhau. Một bên embed toàn bộ tài liệu; bên kia embed các đoạn 200 token với overlap 30 token. Kết quả search không còn tương đương.

Vì vậy hãy version hóa chunking strategy cùng model, tokenizer và preprocessing. Khi thay đổi chunking, nên đánh giá lại retrieval và có kế hoạch re-index tương tự khi đổi model.

### 5.7. Quản lý phiên bản và di trú model

### 5.7.1. Vì sao model version là một phần của dữ liệu?

Vector là dữ liệu dẫn xuất từ source document. Khi model hoặc preprocessing thay đổi, vector cũ không tự cập nhật. Index có thể tiếp tục tìm kiếm bình thường nhưng ranking bị thay đổi khi query vector được tạo bằng model mới.

Các thay đổi cần xem là migration:

- Đổi model ID hoặc revision.
- Đổi tokenizer, pooling hoặc task adapter.
- Đổi input_type/prefix cho query hoặc document.
- Đổi normalization hoặc similarity metric.
- Đổi dimensions hoặc element type.
- Đổi chunking/preprocessing.
- Đổi endpoint mặc định sau khi nâng Elastic Stack.

Đặc biệt, endpoint mặc định của semantic_text có thể thay đổi theo phiên bản hoặc deployment. Khai báo inference_id tường minh giúp tránh việc index mới âm thầm dùng model khác index cũ.

### 5.7.2. Blue-green re-embedding

Một chiến lược an toàn là tạo index mới cho model mới:

~~~text
products-v1  -- model A --> alias products-search
       |
       | re-embed source documents
       v
products-v2  -- model B --> validation
       |
       | switch alias after evaluation
       v
alias products-search --> products-v2
~~~

Các bước:

1. Ghi nhận model contract hiện tại và snapshot dữ liệu nguồn.
2. Tạo inference endpoint mới với model revision đã chọn.
3. Tạo index mới với mapping và field semantic tương ứng.
4. Re-index/re-embed toàn bộ source documents sang index mới.
5. So sánh document count, số vector, missing rate và lỗi inference.
6. Chạy tập query chuẩn trên cả hai index, đánh giá relevance và latency.
7. Chuyển alias khi đạt tiêu chí; theo dõi lỗi và ranking sau chuyển đổi.
8. Giữ index cũ để rollback trong khoảng thời gian đã định.

Nếu dùng semantic_text, tạo index mới với inference_id tường minh để model mới được cố định. Nếu dùng dense_vector, đảm bảo ứng dụng tạo cả document và query vector bằng cùng contract.

### 5.7.3. Không thay inference_id khi chưa kiểm tra compatibility

Một số field semantic cho phép thay inference endpoint trong mapping khi field chưa có dữ liệu hoặc endpoint mới tạo output tương thích. Điều kiện tương thích thường gồm cùng underlying model, dimensions, similarity và element type. Với semantic_text, quy tắc update có thể phụ thuộc Stack version và field state.

Nếu endpoint mới không tương thích, tạo index/field mới và re-embed. Không cố ghi vector mới vào field cũ chỉ vì mapping vẫn chấp nhận số chiều.

### 5.7.4. Nhiều index trong một alias

Khi alias trỏ đến nhiều index, mọi index được query cùng lúc cần dùng embedding space tương thích cho semantic field đang search. Nếu index cũ và mới dùng model khác nhau:

- Query có thể được inference nhiều lần theo từng endpoint.
- Latency và chi phí inference tăng.
- Ranking có thể không nhất quán giữa index.
- Ngưỡng score hoặc alert dựa trên raw _score có thể không còn phù hợp.

Nếu cần giữ hai model song song để so sánh, hãy query riêng từng index/field, đánh giá độc lập hoặc dùng một lớp kết hợp kết quả có calibration rõ ràng. Không trộn raw score từ hai model rồi giả định chúng cùng thang đo.

### 5.8. Đánh giá chất lượng embedding và semantic retrieval

### 5.8.1. Tạo bộ query có ground truth

Chọn một tập query đại diện cho người dùng thực tế. Với mỗi query, ghi lại document hoặc chunk được đánh giá là liên quan, có thể chia mức độ liên quan:

- 0: không liên quan.
- 1: có liên quan một phần.
- 2: phù hợp.
- 3: rất phù hợp, trả lời đúng ý định.

Bộ test nên bao gồm tiếng Việt có dấu/không dấu, từ đồng nghĩa, cách diễn đạt dài/ngắn, typo, tên riêng, SKU, query có phủ định và query đa ngôn ngữ nếu sản phẩm hỗ trợ.

Không đánh giá model chỉ bằng vài ví dụ “trông có vẻ đúng”. Hãy giữ tập test cố định để so sánh model, chunking và preprocessing.

### 5.8.2. Metric retrieval

| Metric | Câu hỏi | Diễn giải |
|---|---|---|
| Recall@k | Trong top k có bao nhiêu tài liệu liên quan? | Đo khả năng không bỏ sót |
| Precision@k | Trong top k có bao nhiêu tài liệu liên quan? | Đo độ sạch của kết quả đầu |
| MRR | Kết quả liên quan đầu tiên đứng ở vị trí nào? | Ưu tiên tìm thấy kết quả tốt sớm |
| nDCG@k | Các kết quả liên quan được xếp đúng thứ tự mức độ không? | Đánh giá ranking có graded relevance |
| Latency p50/p95 | Người dùng chờ bao lâu? | Đánh giá trải nghiệm và tail latency |

Recall@k và precision@k dùng nhãn liên quan phù hợp. MRR quan tâm thứ hạng của kết quả liên quan đầu tiên. nDCG hữu ích khi relevance có nhiều mức thay vì chỉ relevant/not relevant.

### 5.8.3. So sánh model công bằng

Khi benchmark model A và B:

- Dùng cùng source snapshot và cùng tập query.
- Áp dụng cùng ACL/filter và quy tắc loại document.
- Dùng chunking tương đương hoặc ghi rõ khác biệt.
- Đảm bảo query vector được tạo bởi model tương ứng với document vector.
- Đo cả quality, indexing throughput, inference latency, search latency, storage và memory.
- Chạy đủ query để giảm ảnh hưởng của một vài trường hợp ngẫu nhiên.

Nếu đổi đồng thời model, chunk size, similarity và query template, bạn sẽ khó biết yếu tố nào tạo ra thay đổi.

### 5.8.4. Semantic và lexical search có thể bổ trợ nhau

Semantic search mạnh về ý nghĩa và diễn đạt; lexical search hữu ích với exact phrase, mã SKU, tên riêng, số model và từ hiếm. Một hệ thống thực tế thường kết hợp hai nhánh:

1. Chạy lexical retrieval để lấy kết quả khớp term.
2. Chạy semantic retrieval để lấy kết quả gần về ngữ nghĩa.
3. Hợp nhất candidate bằng chiến lược phù hợp, ví dụ reciprocal rank fusion hoặc một ranking model đã hiệu chỉnh.
4. Đánh giá top results bằng Recall@k, nDCG và đánh giá người dùng.

Không cộng trực tiếp BM25 score với cosine similarity nếu chưa chuẩn hóa/calibrate. Hai score có thang đo và semantics khác nhau.

### 5.9. Lưu metadata của model

Metadata giúp truy vết vì sao hai index có thể xếp hạng khác nhau. Có thể lưu trong index settings, mapping _meta, catalog triển khai hoặc model registry:

~~~json
{
  "embedding_contract": {
    "model_id": "jina-embeddings-v5-text-small",
    "model_revision": "deployment-approved-revision",
    "inference_id": "products-text-v1",
    "task_type": "text_embedding",
    "document_input_type": "INGEST",
    "query_input_type": "SEARCH",
    "dimensions": 1024,
    "similarity": "cosine",
    "element_type": "float",
    "chunking": "sentence-v1",
    "preprocessing": "product-text-v2"
  }
}
~~~

Các giá trị trong ví dụ là metadata minh họa. Model revision và preprocessing version cần lấy từ deployment thực tế. Không lưu API key hoặc secret trong mapping metadata.

## 6. Các field và API liên quan trong Elasticsearch

### 6.1. dense_vector: tự quản lý embedding

Field dense_vector lưu mảng số và có thể được lập chỉ mục cho kNN search:

~~~http
PUT /products_dense_demo
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "embedding": {
        "type": "dense_vector",
        "dims": 3,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}
~~~

Ví dụ này dùng 3 chiều để minh họa mapping; embedding thật phải có đúng dimensions của model. Khi index:

~~~http
POST /products_dense_demo/_doc/1
{
  "title": "Máy pha cà phê mini",
  "embedding": [0.12, 0.31, -0.08]
}
~~~

Ứng dụng hoặc inference pipeline phải tạo vector trước khi ghi document. Khi query, ứng dụng cũng phải tạo query vector từ model tương thích rồi gửi vào kNN request.

### 6.2. semantic_text: Elasticsearch quản lý text embedding

Với text semantic search, semantic_text có thể tự tạo embedding khi index và khi query. Field này tự cấu hình loại vector, dimensions, similarity và chunking dựa trên inference endpoint:

~~~http
PUT /products_semantic_demo
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "content": {
        "type": "semantic_text",
        "inference_id": "products-text-v1",
        "search_inference_id": "products-text-v1"
      }
    }
  }
}
~~~

Khai báo inference_id tường minh giúp các index dùng cùng model endpoint theo chủ đích. search_inference_id cho phép chỉ định endpoint query-time riêng; endpoint đó phải tạo vector tương thích với vector đã index. Nếu không cần tách vai trò, có thể dùng cùng endpoint cho cả hai.

semantic_text chấp nhận text và có thể tự chunk nội dung dài. Nó giúp giảm phần code phải tự quản lý vector, nhưng vẫn cần endpoint hợp lệ, license phù hợp và contract model rõ ràng.

### 6.3. semantic: field suy luận cho nội dung đa phương thức

Field semantic dành cho inference task embedding và có thể nhận những modality mà endpoint hỗ trợ. Khác với semantic_text, semantic yêu cầu inference_id rõ ràng và lưu dense vector:

~~~http
PUT /catalog_multimodal_demo
{
  "mappings": {
    "properties": {
      "content": {
        "type": "semantic",
        "inference_id": "catalog-multimodal-v1"
      }
    }
  }
}
~~~

Chỉ dùng input modality mà endpoint/model hỗ trợ. Không gửi image, audio hoặc PDF đến endpoint text-only rồi kỳ vọng Elasticsearch tự chuyển đổi. Cấu hình multimodal và hỗ trợ từng modality phụ thuộc Elastic Stack version, task type và provider.

### 6.4. Inference API: kiểm tra embedding trước khi index

Text embedding inference endpoint có thể nhận một input hoặc mảng input. Ví dụ:

~~~http
POST /_inference/text_embedding/products-text-v1
{
  "input": [
    "Máy pha cà phê nhỏ gọn cho gia đình",
    "Thiết bị espresso mini cho căn bếp"
  ],
  "input_type": "INGEST"
}
~~~

Response có thể chứa mảng text_embedding, mỗi phần tử có trường embedding. Hãy kiểm tra số chiều thực tế, kiểu phần tử và metadata model settings trước khi ánh xạ vào dense_vector. Cấu trúc response cụ thể phụ thuộc task type và service.

### 6.5. semantic query và kNN query

Với semantic_text hoặc semantic field, semantic query nhận văn bản và gọi inference theo mapping:

~~~http
GET /products_semantic_demo/_search
{
  "size": 10,
  "query": {
    "semantic": {
      "field": "content",
      "query": "Máy pha espresso nhỏ cho căn hộ"
    }
  }
}
~~~

Với dense_vector tự quản lý, kNN query cần query vector đã được tạo bằng model tương thích:

~~~http
GET /products_dense_demo/_search
{
  "size": 10,
  "knn": {
    "field": "embedding",
    "query_vector": [0.10, 0.29, -0.11],
    "k": 10,
    "num_candidates": 100
  }
}
~~~

Vector ba chiều ở ví dụ chỉ minh họa cấu trúc, không phải embedding thật của câu tiếng Việt phía trên. Trong ứng dụng thực tế, lấy vector từ inference endpoint tương thích, không tự điền các số ngẫu nhiên.

### 6.6. Chọn cách triển khai

| Nhu cầu | Cách phù hợp để bắt đầu |
|---|---|
| Muốn kiểm soát hoàn toàn vector và pipeline | dense_vector + inference ở ứng dụng/pipeline |
| Tìm kiếm semantic trên văn bản, muốn Elasticsearch tự chunk và embed | semantic_text |
| Dùng input text/image/audio/video/PDF với model đa phương thức | semantic field và endpoint embedding hỗ trợ modality |
| Dùng learned sparse retrieval | semantic_text với sparse embedding endpoint hoặc cách tích hợp sparse_vector tương ứng |
| Đang có vector do hệ thống khác tạo | dense_vector; ghi nhận đầy đủ model contract và tạo query vector từ cùng không gian |

Không có một field duy nhất phù hợp cho mọi hệ thống. Chọn theo loại model, mức độ tự động hóa mong muốn, khả năng của phiên bản Elasticsearch và quyền vận hành inference.


## 7. Lab REST API: tạo endpoint, index semantic_text và tìm kiếm

Lab dùng một endpoint text embedding của Elastic Inference Service (EIS) và field semantic_text. Model cụ thể trong ví dụ là Jina Embeddings v5 Text Small; tài liệu Elastic hiện ghi model này ở trạng thái Preview cho Elastic Stack 9.4+ và Serverless. Nếu deployment của bạn không hỗ trợ, hãy dùng model/provider endpoint text embedding đang được hỗ trợ và thay inference ID nhất quán trong các bước. Không giả định mọi phiên bản có cùng default endpoint.

### 7.1. Bước 1 — Tạo inference endpoint (nếu deployment hỗ trợ)

~~~http
PUT /_inference/text_embedding/eis-jina-embeddings-v5-text-small
{
  "service": "elastic",
  "service_settings": {
    "model_id": "jina-embeddings-v5-text-small"
  }
}
~~~

Endpoint có task type text_embedding. Tên inference ID là do người triển khai chọn. Với external provider, service settings sẽ khác và cần cấu hình thông tin xác thực theo tài liệu provider. Không đưa API key trực tiếp vào file bài học, source control hoặc mapping.

Nếu endpoint đã được quản trị viên tạo sẵn, dùng inference ID được cấp và bỏ qua bước tạo mới. Model/endpoint có thể yêu cầu subscription hoặc license phù hợp.

### 7.2. Bước 2 — Gọi inference để xác nhận endpoint

~~~http
POST /_inference/text_embedding/eis-jina-embeddings-v5-text-small
{
  "input": [
    "Máy pha cà phê nhỏ gọn cho gia đình",
    "Thiết bị espresso mini cho căn bếp"
  ],
  "input_type": "INGEST"
}
~~~

Response thành công có trường text_embedding chứa một embedding cho mỗi input. Kiểm tra:

- Request trả về thành công và số kết quả bằng số input.
- Mỗi embedding có cùng số chiều.
- Kiểm tra cấu hình endpoint để xác nhận đúng model/service; response inference phải trả đủ embedding.
- Input type được service chấp nhận.
- Không ghi log hoặc chia sẻ vector nếu nội dung nguồn chứa dữ liệu nhạy cảm.

Model Jina v5 Text Small trong ví dụ tạo vector 1024 chiều. Model khác có thể trả dimension khác; hãy lấy giá trị từ metadata/response thực tế, không hard-code dimensions dựa trên ví dụ này.

### 7.3. Bước 3 — Tạo index với semantic_text

~~~http
PUT /products_semantic_lab
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "content": {
        "type": "semantic_text",
        "inference_id": "eis-jina-embeddings-v5-text-small",
        "search_inference_id": "eis-jina-embeddings-v5-text-small"
      }
    }
  }
}
~~~

Mapping khai báo endpoint rõ ràng cho cả ingest và search. Nếu môi trường của bạn chưa hỗ trợ semantic_text hoặc endpoint tương ứng, dùng dense_vector và tự tạo vector ở ứng dụng theo contract đã mô tả.

### 7.4. Bước 4 — Index document nguồn

~~~http
POST /products_semantic_lab/_bulk?refresh=wait_for
{ "index": { "_id": "P-201" } }
{ "product_id": "P-201", "title": "Máy pha cà phê mini", "category": "coffee-machine", "content": "Máy pha cà phê nhỏ gọn dành cho căn hộ. Bình chứa nước tháo rời, phù hợp một đến hai người." }
{ "index": { "_id": "P-202" } }
{ "product_id": "P-202", "title": "Máy espresso bán tự động", "category": "coffee-machine", "content": "Máy pha espresso có vòi đánh sữa, áp suất ổn định, phù hợp người muốn tự điều chỉnh quá trình pha." }
{ "index": { "_id": "P-203" } }
{ "product_id": "P-203", "title": "Máy xay cà phê cầm tay", "category": "coffee-grinder", "content": "Dụng cụ xay hạt cà phê thủ công, kích thước nhỏ, dễ mang theo khi đi du lịch." }
{ "index": { "_id": "P-204" } }
{ "product_id": "P-204", "title": "Ấm đun nước điện", "category": "kitchen-appliance", "content": "Ấm đun nước dung tích 1.5 lít, tự ngắt khi nước sôi, dùng cho căn bếp gia đình." }
{ "index": { "_id": "P-205" } }
{ "product_id": "P-205", "title": "Máy pha cà phê viên nén", "category": "coffee-machine", "content": "Máy pha đồ uống bằng viên nén, thao tác nhanh, thiết kế nhỏ gọn cho gia đình." }
~~~

Với semantic_text, Elasticsearch gọi inference endpoint để tạo embedding khi index và lưu representation cần thiết. Bulk indexing có thể chậm hơn vì có thêm bước inference. Trong môi trường production, kiểm soát batch size, concurrency, retry và lỗi từng item trong Bulk response.

### 7.5. Bước 5 — Kiểm tra mapping và model settings

~~~http
GET /products_semantic_lab/_mapping
~~~

Kiểm tra field content là semantic_text và inference_id trỏ đến endpoint mong muốn. Nếu response có model_settings, đối chiếu service, task type, dimensions, similarity và element type. Nếu field được tạo bởi default endpoint, xác minh endpoint thực tế thay vì giả định theo tên field.

Có thể kiểm tra endpoint đang tồn tại bằng API inference tương ứng hoặc giao diện Inference endpoints của Kibana. Không xóa endpoint đang được index tham chiếu.

### 7.6. Bước 6 — Chạy semantic query

~~~http
GET /products_semantic_lab/_search
{
  "size": 5,
  "_source": [
    "product_id",
    "title",
    "category",
    "content"
  ],
  "query": {
    "semantic": {
      "field": "content",
      "query": "Tôi cần một thiết bị pha espresso nhỏ để sử dụng trong căn hộ"
    }
  }
}
~~~

Quan sát các trường:

- hits.hits: document được xếp hạng.
- _score: điểm relevance do semantic retrieval tạo ra.
- _source: nội dung nguồn được trả về.

Không kỳ vọng một thứ tự cố định giữa các model hoặc version. Kiểm tra xem P-201, P-202 hoặc P-205 có được truy hồi theo ý định phù hợp không, sau đó thử các query khác nhau và ghi kết quả vào bộ test.

### 7.7. Bước 7 — So sánh với lexical query

~~~http
GET /products_semantic_lab/_search
{
  "size": 5,
  "query": {
    "match": {
      "title": "thiết bị pha espresso nhỏ căn hộ"
    }
  }
}
~~~

So sánh kết quả lexical và semantic. Lexical có thể ưu tiên document chứa đúng từ trong title; semantic có thể tìm nội dung gần ý định dù cách diễn đạt khác. Một truy vấn thực tế có thể kết hợp hai nhánh và hợp nhất ranking sau khi đánh giá.

### 7.8. Bước 8 — Kiểm tra tính nhất quán giữa ingest và search

Tạo một input có cùng ý nghĩa rồi gọi inference endpoint với input_type SEARCH:

~~~http
POST /_inference/text_embedding/eis-jina-embeddings-v5-text-small
{
  "input": "Tôi cần thiết bị pha espresso nhỏ cho căn hộ",
  "input_type": "SEARCH"
}
~~~

So sánh endpoint ID, model settings, dimensions và task input với endpoint/setting dùng ở ingest. Với model bất đối xứng, SEARCH và INGEST có thể dùng adapter khác nhau nhưng phải là cặp được model hỗ trợ. Với semantic_text, semantic query tự xử lý việc gọi inference theo mapping; bước gọi API trực tiếp giúp hiểu và chẩn đoán pipeline.

### 7.9. Bước 9 — Thử mapping dense_vector tự quản lý

Nếu muốn ứng dụng tự gọi inference và ghi vector, tạo một index thử nghiệm với dimension đúng theo model:

~~~http
PUT /products_dense_lab
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "content": {
        "type": "text"
      },
      "embedding": {
        "type": "dense_vector",
        "dims": 1024,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}
~~~

1024 chỉ đúng với model Jina v5 Text Small đang dùng trong ví dụ. Nếu inference endpoint trả số chiều khác, thay dims bằng giá trị thực tế trước khi tạo index. Khi ghi document, ứng dụng phải truyền mảng embedding đầy đủ từ response inference; không dùng vector ba chiều minh họa ở phần trước.

### 7.10. Bước 10 — Ghi nhận kết quả lab

Sau khi chạy lab, ghi lại:

- Stack version và loại deployment.
- Inference ID, model ID, revision và task type.
- Dimensions, similarity, element type và chunking.
- Số document index thành công và số lỗi inference.
- Query test, thứ hạng top results và thời gian phản hồi.
- Các trường hợp query tiếng Việt có dấu, không dấu và mã sản phẩm.

Nếu endpoint không khả dụng hoặc model không nằm trong license/deployment, lab dừng ở bước chuẩn bị endpoint; dùng endpoint đã được cấp để tiếp tục, không tự thay model mà không cập nhật contract.


## 8. Lỗi thường gặp và cách chẩn đoán

### 8.1. Lỗi dimension mismatch

**Biểu hiện:** request index hoặc kNN query bị từ chối vì số chiều vector không khớp field mapping.

**Nguyên nhân có thể:**

- Model mới trả dimension khác model cũ.
- Query vector được tạo từ endpoint khác với endpoint tạo document vector.
- Ứng dụng cắt bớt hoặc thêm phần tử vào vector.
- Mapping dims được hard-code theo ví dụ thay vì lấy từ model settings.

**Cách xử lý:** đọc mapping và inference metadata; kiểm tra độ dài vector document và query. Nếu dimensions đã thay đổi, tạo field/index mới và re-embed thay vì cố ghi vào field cũ.

### 8.2. Search trả kết quả nhưng ranking không hợp lý

**Nguyên nhân có thể:**

- Query vector và document vector thuộc hai model hoặc revision khác nhau.
- Dùng sai input_type, prefix hoặc task adapter.
- Model không phù hợp ngôn ngữ hoặc domain.
- Chunking làm tách rời ý nghĩa hoặc gộp nhiều chủ đề.
- Similarity metric không khớp yêu cầu model.
- Query cần exact code/SKU nhưng chỉ dùng semantic retrieval.

**Cách xử lý:** xác nhận compatibility contract; chạy inference trực tiếp cho một cặp query/document; kiểm tra bộ test tiếng Việt; thêm lexical retrieval cho mã và cụm từ chính xác; đánh giá Recall@k, MRR hoặc nDCG.

### 8.3. Endpoint inference không khả dụng

**Nguyên nhân có thể:** endpoint chưa được tạo, model deployment chưa sẵn sàng, provider rate limit, credential hết hạn, network lỗi hoặc license không đủ.

**Cách xử lý:** kiểm tra endpoint status, quyền cluster/Kibana, deployment và provider quota. Với semantic field, endpoint được mapping tham chiếu phải tồn tại khi index và query. Thiết kế retry có giới hạn, timeout, dead-letter hoặc hàng đợi để xử lý ingestion lỗi.

### 8.4. semantic_text không index được document

**Nguyên nhân có thể:** inference endpoint không hợp lệ, license không đủ, model không hỗ trợ input, input quá dài hoặc service lỗi.

**Cách xử lý:** kiểm tra Bulk response từng item; gọi inference endpoint trực tiếp với một input ngắn; xác minh task type và model settings; thử trên một document nhỏ trước khi chạy bulk lớn. Không chỉ nhìn HTTP status của Bulk request vì từng item có thể có lỗi riêng.

### 8.5. Index cũ và index mới trả ranking không nhất quán

**Nguyên nhân:** hai index được tạo bằng default inference endpoint khác nhau theo Stack version hoặc deployment, hoặc một index chưa được re-embed sau khi đổi model.

**Cách xử lý:** kiểm tra inference_id và model settings ở từng index; tránh search cùng lúc trên embedding space không tương thích; re-embed vào index mới và chuyển alias sau khi đánh giá.

### 8.6. Vector search tốn nhiều tài nguyên

**Nguyên nhân:** dimensions lớn, số vector/chunk cao, batch inference quá lớn, concurrency quá cao hoặc index_options/quantization chưa phù hợp.

**Cách xử lý:** benchmark dimension/model nhỏ hơn, chunking hợp lý, batch size và concurrency; đo ingest throughput, heap, native memory, storage, p95 latency và recall. Quantization có thể giảm bộ nhớ nhưng cần đánh giá ảnh hưởng ranking trên tập test.

### 8.7. Query tiếng Việt trả kết quả kém

**Nguyên nhân:** model không đủ chất lượng tiếng Việt/domain, preprocessing làm mất dấu hoặc mã, task adapter không đúng, hoặc dữ liệu index có nhiều nội dung nhiễu.

**Cách xử lý:** tạo tập query tiếng Việt đại diện; thử biến thể có dấu/không dấu; kiểm tra tokenizer và text normalization; so sánh model đa ngôn ngữ; kết hợp BM25 và semantic retrieval; chỉ thay model sau khi đo trên tập test.

### 8.8. Không thể đổi mapping hoặc endpoint như mong muốn

**Nguyên nhân:** field đã có indexed values, dimensions hoặc vector type không tương thích, hay Stack version không hỗ trợ thao tác mapping đó.

**Cách xử lý:** đọc API/mapping reference của đúng phiên bản. Khi thay đổi làm đổi vector space, tạo field/index mới, re-embed và chuyển alias. Không xóa field hoặc endpoint đang được ứng dụng/index sử dụng khi chưa có kế hoạch migration.

## 9. Checklist triển khai embedding và inference

- [ ] Đã xác định mục tiêu retrieval và loại input (text, image, audio, video hoặc PDF).
- [ ] Model hỗ trợ ngôn ngữ, domain và modality cần dùng.
- [ ] Đã ghi model ID, revision, provider và inference endpoint ID.
- [ ] Đã xác định task type và input_type cho document/query.
- [ ] Query embedding và document embedding thuộc cùng compatibility contract.
- [ ] Dimensions lấy từ model metadata, không suy ra từ ví dụ.
- [ ] Similarity metric phù hợp với model và normalization.
- [ ] Element type/quantization được benchmark về chất lượng và tài nguyên.
- [ ] Token limit, truncation và chunking strategy đã được kiểm thử.
- [ ] Chunk metadata liên kết được về document cha và tenant/ACL.
- [ ] Inference endpoint có license, quyền, quota và network phù hợp.
- [ ] Inference errors được theo dõi riêng trong Bulk response.
- [ ] Không trộn vector từ model không tương thích trong cùng field hoặc alias.
- [ ] Có quy trình re-embed, backfill, shadow evaluation và rollback khi đổi model.
- [ ] Bộ test có query tiếng Việt, có/không dấu, đồng nghĩa, SKU và exact phrase.
- [ ] Đo Recall@k, Precision@k, MRR/nDCG cùng indexing throughput và latency.
- [ ] Hybrid search được cân nhắc khi lexical và semantic bổ trợ nhau.
- [ ] Secret/provider API key được quản lý an toàn, không lưu trong mapping hoặc source control.

## 10. Ghi nhớ trọng tâm

Embedding là biểu diễn số do một model và một quy trình inference tạo ra. Vector chỉ so sánh có ý nghĩa khi query và document nằm trong cùng embedding space hoặc dùng cặp model/task được thiết kế tương thích. Số dimensions bằng nhau không chứng minh hai vector tương thích.

Inference endpoint nối ứng dụng hoặc Elasticsearch với model runtime. Embedding có thể được tạo ở ứng dụng, ingest-time hoặc search-time. Dense_vector cho phép tự quản lý vector; semantic_text tự động hóa text embedding và chunking; semantic field phục vụ các endpoint embedding đa phương thức khi phiên bản và model hỗ trợ.

Model revision, input_type, preprocessing, normalization, similarity, element type và chunking đều thuộc compatibility contract. Khi thay đổi không tương thích, hãy re-embed vào index mới, đánh giá trên tập query cố định rồi chuyển alias. Đánh giá semantic retrieval bằng relevance ground truth, đo cả chất lượng lẫn chi phí vận hành, và kết hợp lexical search khi cần exact matching.

## Tài liệu tham khảo chính thức

- [Elasticsearch — Text embedding inference API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-inference-text-embedding): gửi input và nhận text embedding; input_type và response.
- [Elasticsearch — Dense vector field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector): dimensions, element_type, similarity và kNN indexing.
- [Elasticsearch — Semantic text field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/semantic-text): semantic_text, inference, vector type và chunking.
- [Elasticsearch — Set up and configure semantic_text](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/semantic-text-setup-configuration): inference endpoints, model configuration và dedicated ingest/search endpoints.
- [Elasticsearch — Semantic field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/semantic-field): multimodal semantic field và inference_id.
- [Elasticsearch — Semantic query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-semantic-query): truy vấn semantic_text hoặc semantic field bằng văn bản.
- [Elastic — Jina models](https://www.elastic.co/docs/explore-analyze/machine-learning/nlp/ml-nlp-jina): text/multimodal embedding models, dimensions và deployment options.
- [Elastic — Resolve missing or unexpected kNN search results](https://www.elastic.co/docs/solutions/search/vector/knn/troubleshoot-knn-search): kiểm tra mapping, model settings và vector compatibility.
