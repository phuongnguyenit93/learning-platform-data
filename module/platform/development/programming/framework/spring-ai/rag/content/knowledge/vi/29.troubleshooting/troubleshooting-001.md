# Tài liệu đã nạp nhưng truy xuất không thấy đoạn cần thiết

Trong ứng dụng **SPRING_AI_RAG**, việc một tài liệu xuất hiện trong màn hình quản lý hoặc log ingestion chưa chứng minh rằng retriever có thể tìm thấy nội dung cần thiết. Tài liệu có thể đã được nhận nhưng parser trích xuất sai, chunker làm mất ngữ cảnh, embedding thất bại, index chưa cập nhật, metadata filter loại nhầm hoặc câu hỏi được biến đổi thành một truy vấn không còn khớp với nội dung. Một trường hợp khác là retriever đã trả về đoạn đúng nhưng context assembler loại đoạn đó trước khi gọi chat model.

Khi gặp sự cố “đã nạp nhưng không tìm thấy”, cần lần theo dữ liệu qua từng ranh giới và xác định chính xác đoạn bị mất ở bước nào. Đừng bắt đầu bằng cách tăng topK hoặc bỏ filter hàng loạt: những thay đổi đó có thể làm tăng nhiễu, chi phí hoặc mở rộng phạm vi dữ liệu ngoài quyền mà không xử lý nguyên nhân gốc.

Bài học này trình bày quy trình chẩn đoán từ ingestion đến retrieval và context assembly, cách kiểm tra parser, chunk, embedding, index, metadata filter, query, similarity threshold, topK và reranker, cùng các ví dụ Spring AI và checklist vận hành. Mục tiêu là biến sự cố thành một chuỗi kiểm chứng có thể tái lập, tìm đúng tầng gây lỗi và khôi phục khả năng truy xuất mà vẫn giữ nguyên các ràng buộc bảo mật.

## 1. Phân biệt “đã nạp”, “đã index” và “đã truy xuất”

Các trạng thái sau không đồng nghĩa:

| Trạng thái | Điều đã được xác nhận | Điều chưa được xác nhận |
|---|---|---|
| File được tải lên | Hệ thống nhận được file hoặc URI | Nội dung đã được đọc đúng |
| Ingestion thành công | Loader/parser đã chạy và không báo lỗi tổng thể | Mọi trang, bảng, đoạn đều được trích xuất |
| Chunk đã tạo | Có các đoạn văn bản sau bước chia nhỏ | Chunk có đủ ngữ cảnh và metadata đúng |
| Embedding đã tạo | Có vector cho một số hoặc tất cả chunk | Vector được ghi vào đúng collection/index |
| Đã index | Store xác nhận thao tác ghi hoặc upsert | Query đang tìm đúng namespace, tenant và index generation |
| Retrieval có kết quả | Retriever trả về candidate | Candidate có chứa bằng chứng cần thiết |
| Evidence vào context | Context assembler giữ đoạn trong prompt | Chat model sử dụng đúng đoạn để trả lời |

Một thông báo “ingestion completed” có thể chỉ cho biết workflow đã kết thúc. Cần xác định nó có nghĩa là tất cả chunk đã được embedding và upsert thành công hay chỉ là job đã chạy xong.

Nên theo dõi trạng thái theo từng tài liệu và từng stage, thay vì chỉ có một cờ thành công ở cấp job.

## 2. Bắt đầu bằng một mẫu sự cố có thể tái lập

Trước khi thay đổi cấu hình, chọn một câu hỏi cụ thể mà người dùng kỳ vọng sẽ tìm được một đoạn xác định. Ghi lại:

- Document ID và phiên bản tài liệu.
- Source ID hoặc URI nguồn.
- Tenant, security scope và principal dùng để kiểm thử.
- Tiêu đề, heading, trang hoặc vị trí của đoạn mong đợi.
- Một câu hỏi nguyên văn có thể tìm đoạn đó.
- Retrieval query sau bước rewrite/normalization.
- Corpus snapshot, collection/index và thời điểm ingestion.
- Cấu hình chunking, embedding, topK, threshold và filter.
- Kết quả retrieval thô trước reranking.
- Kết quả sau reranking và context selection.

Một mẫu tốt phải đủ cụ thể để người khác chạy lại với cùng dữ liệu và cùng quyền. Nếu không biết chính xác đoạn nào cần tìm, rất khó phân biệt retrieval miss với kỳ vọng sai về nội dung tài liệu.

### 2.1. Chọn đoạn chuẩn làm điểm đối chiếu

Tìm đoạn gốc trong file nguồn và xác định các thông tin cần có để hiểu nó: heading, tiêu đề bảng, đơn vị, điều kiện, đoạn trước/sau. Lưu một passage ID hoặc vị trí ổn định để đối chiếu với chunk.

Ví dụ, câu hỏi “Thời hạn lưu nhật ký production là bao lâu?” cần một đoạn có đủ đối tượng “nhật ký”, phạm vi “production” và thời hạn. Một chunk chỉ có “45 ngày” có thể không đủ để làm bằng chứng.

### 2.2. Ghi lại kết quả từng tầng

Một bảng chẩn đoán ban đầu:

| Stage | Câu hỏi kiểm tra | Bằng chứng cần lưu |
|---|---|---|
| Source | Đúng file và phiên bản chưa? | URI, checksum, revision |
| Parse | Nội dung mong đợi có trong text trích xuất không? | Extracted text, page/section |
| Chunk | Đoạn mong đợi nằm trong chunk nào? | Chunk ID, text, metadata |
| Embedding | Chunk có vector hợp lệ không? | Model/version, dimension, trạng thái |
| Index | Vector được ghi vào đúng collection chưa? | Upsert result, index generation |
| Filter | Document có thỏa security/business filter không? | Filter đã render, metadata |
| Retrieval | Candidate có xuất hiện trong raw topK không? | ID, score, rank |
| Rerank | Candidate có bị hạ thứ hạng hoặc loại không? | Input/output reranker |
| Context | Đoạn có nằm trong prompt cuối không? | Selected evidence IDs, token count |

Dừng tại stage đầu tiên mà dữ liệu không còn đúng kỳ vọng. Đây thường là nơi cần điều tra sâu nhất.

## 3. Kiểm tra nguồn và trạng thái ingestion

Trước hết xác nhận hệ thống đã xử lý đúng nguồn tài liệu.

Các lỗi thường gặp:

- Người dùng tải lên một file khác tên nhưng cùng tên hiển thị.
- URI trỏ đến bản cũ hoặc bản nháp.
- Connector dùng service account không có quyền đọc một số thư mục.
- Job chỉ xử lý một phần tài liệu rồi đánh dấu hoàn tất.
- Tài liệu được cập nhật nhưng ingestion không chạy lại.
- Một job cũ hoàn thành sau job mới và ghi đè revision mới.
- File bị mã hóa, hỏng hoặc có định dạng không được loader hỗ trợ.

Kiểm tra source revision, checksum, kích thước, thời gian cập nhật và trạng thái job. Không dựa riêng vào tên file.

### 3.1. Kiểm tra partial failure

Một batch có thể chứa nhiều tài liệu hoặc nhiều trang. Job tổng thể có thể hoàn thành dù một số item thất bại hoặc bị bỏ qua.

Cần có số liệu:

- Số file đầu vào.
- Số file đọc thành công/thất bại.
- Số trang hoặc record được xử lý.
- Số trang bị bỏ qua.
- Số chunk tạo ra.
- Số chunk embedding thành công/thất bại.
- Số vector upsert thành công/thất bại.

Nếu số chunk tạo ra bằng 0, điều tra loader/parser trước khi xem xét vector search. Nếu số chunk thấp bất thường so với kích thước tài liệu, kiểm tra giới hạn trang, giới hạn token, lỗi OCR hoặc bộ lọc nội dung rỗng.

## 4. Kiểm tra parser và nội dung trích xuất

Parser có thể hoàn thành mà vẫn bỏ mất phần quan trọng của tài liệu. Đây là nguyên nhân phổ biến với PDF scan, bảng, sơ đồ, tài liệu nhiều cột, file Office và nội dung HTML động.

### 4.1. So sánh file gốc với extracted text

Mở đúng trang hoặc mục chứa đoạn cần tìm trong file nguồn, sau đó kiểm tra text mà loader trả về. Xác nhận:

- Đoạn có được trích xuất không?
- Dấu tiếng Việt có bị lỗi encoding hoặc mất dấu không?
- Thứ tự cột có bị đảo không?
- Header bảng có còn gắn với các hàng dữ liệu không?
- Chữ trong hình hoặc PDF scan đã được OCR chưa?
- Footnote, chú thích và điều kiện có bị bỏ qua không?
- Nội dung có bị lặp hoặc ghép sai thứ tự không?

Nếu đoạn không tồn tại trong extracted text, retrieval không thể tìm được nó bằng embedding. Cần sửa loader, OCR hoặc chiến lược parsing rồi chạy lại ingestion.

### 4.2. PDF scan và OCR

PDF có thể hiển thị chữ cho con người nhưng thực chất chỉ chứa ảnh. Text extractor thông thường có thể trả về chuỗi rỗng hoặc chỉ lấy được một phần.

Dấu hiệu:

- Số trang lớn nhưng extracted text rất ngắn.
- Nội dung tìm kiếm bằng mắt có trong PDF nhưng không xuất hiện khi trích xuất.
- Một số trang có text, một số trang không.
- Ký tự tiếng Việt bị tách hoặc thay bằng ký tự lạ.

Kiểm tra OCR theo từng trang, ngôn ngữ nhận dạng và thứ tự đọc. Sau OCR, xác minh lại số liệu, mã định danh, dấu âm, dấu phẩy thập phân và ký tự dễ nhầm như O/0 hoặc I/1.

### 4.3. Bảng, header và cấu trúc nhiều cột

Một hàng bảng thường không tự đủ nghĩa nếu thiếu tiêu đề cột và đơn vị. Ví dụ:

| Môi trường | Thời hạn |
|---|---:|
| Staging | 7 ngày |
| Production | 45 ngày |

Nếu parser chỉ trích xuất “Production 45 ngày” hoặc chỉ “45 ngày”, retriever có thể tìm được chunk nhưng model không biết chính sách đang áp dụng cho trường nào.

Có thể chuyển bảng thành các record văn bản có header:

```text
Chính sách lưu nhật ký:
- Môi trường: Production
- Thời hạn lưu: 45 ngày
- Đơn vị: ngày
```

Giữ liên kết tới bảng, trang, tiêu đề và nguồn gốc để citation có thể kiểm tra.

## 5. Kiểm tra chunking và ranh giới đoạn

Sau khi xác nhận extracted text đúng, kiểm tra chunk thực tế đã tạo. Không chỉ nhìn cấu hình splitter; cần xem text và metadata của chunk được ghi vào index.

### 5.1. Đoạn cần tìm có nằm trong chunk nào không?

Tìm chuỗi đặc trưng hoặc passage ID trong tập chunk của document. Nếu không có, xác định:

- Nội dung bị cắt bởi giới hạn ký tự/token?
- Splitter bỏ qua đoạn ngắn hoặc nội dung trùng?
- Có filter loại heading, bảng hoặc code?
- Chunking dừng sớm do giới hạn kích thước file?
- Text bị chuẩn hóa quá mức và mất từ khóa quan trọng?

Nếu nội dung tồn tại trong chunk nhưng bị chia rời, kiểm tra xem mỗi phần có đủ ngữ cảnh hay không. Một điều kiện có thể nằm ở chunk trước, còn con số nằm ở chunk sau.

### 5.2. Chunk quá nhỏ hoặc quá lớn

Chunk quá nhỏ có thể tách chủ thể khỏi thuộc tính, điều kiện khỏi quy tắc hoặc bảng khỏi header. Chunk quá lớn có thể trộn nhiều chủ đề và làm embedding không tập trung.

Cách xử lý:

- Chia theo heading, section, đoạn, câu hoặc cấu trúc nghiệp vụ trước.
- Giới hạn kích thước bằng token thay vì chỉ số ký tự nếu có thể.
- Giữ header và metadata cần thiết trong chunk.
- Dùng overlap vừa đủ để giữ ý nằm gần ranh giới.
- Với tài liệu có cấu trúc, cân nhắc parent-child retrieval hoặc mở rộng chunk lân cận.
- Không tăng overlap quá cao nếu làm nhiều chunk gần trùng nhau.

Sau khi thay chunking, phải tạo lại index cho tài liệu bị ảnh hưởng và kiểm tra mapping document/chunk mới. Không trộn chunk generation cũ và mới mà không có version rõ ràng.

### 5.3. Kiểm tra metadata kế thừa xuống chunk

Mỗi chunk cần có metadata đủ để truy xuất và kiểm soát quyền, ví dụ:

- document_id, source_id và chunk_id.
- document_version hoặc source_revision.
- tenant_id và ACL/security scope.
- heading, page hoặc section.
- language và document_status.
- ingestion_version và chunking_version.

Nếu metadata bị thiếu ở chunk, filter có thể loại kết quả đúng hoặc vô tình mở quyền quá rộng. So sánh metadata của chunk với tài liệu gốc, đặc biệt là tenant, ACL, trạng thái và phiên bản.

## 6. Kiểm tra embedding model và vector consistency

Nếu đoạn đã có trong chunk nhưng không được tìm thấy, xác minh embedding đã được tạo đúng.

Các câu hỏi:

- Chunk có vector không?
- Vector có đúng dimension mà collection yêu cầu không?
- Có chunk nào embedding thất bại hoặc bị retry liên tục?
- Model embedding lúc ingestion có giống model dùng cho query không?
- Có thay model hoặc version mà không re-embed dữ liệu cũ không?
- Có ghi nhầm vector vào field/collection không?
- Vector có chứa giá trị NaN hoặc bất thường không?

### 6.1. Không trộn embedding space

Vector được tạo từ hai embedding model khác nhau thường không thể so sánh trực tiếp, kể cả khi dimension giống nhau. Nếu thay embedding model, cần tạo index generation mới hoặc re-embed toàn bộ corpus theo chiến lược migration được kiểm soát.

Ghi lại provider và model ID, model revision nếu có, dimension, normalization strategy, similarity metric, embedding configuration version và thời điểm index được tạo.

Query embedding phải tương thích với vector đang lưu. Không chỉ kiểm tra dimension; cùng dimension không đảm bảo cùng vector space.

### 6.2. Kiểm tra riêng query embedding

Lưu retrieval query cuối cùng và embedding metadata của request. Xác nhận query được gửi qua đúng model, đúng preprocessing và đúng dimension.

Nếu ingestion dùng model A nhưng query dùng model B, kết quả có thể rất kém dù vector store hoạt động bình thường. Nếu ứng dụng có nhiều embedding bean hoặc nhiều collection, kiểm tra wiring để tránh dùng nhầm bean.

### 6.3. Lỗi batch và retry

Embedding provider có thể giới hạn batch size, rate hoặc token. Một batch lớn có thể bị từ chối hoặc chỉ một số item thành công.

Cần lưu trạng thái theo từng chunk, retry có giới hạn và idempotent upsert. Không đánh dấu tài liệu index hoàn tất nếu còn chunk chưa có vector. Khi retry, dùng chunk ID ổn định để tránh tạo bản sao.

## 7. Xác minh vector đã được ghi vào đúng index

Một chunk có vector trong bộ nhớ chưa có nghĩa vector đã được lưu ở nơi retriever đang tìm.

Kiểm tra tên vector store, collection, namespace hoặc partition; tenant/database/project; index generation hoặc alias đang active; số lượng vector trước và sau ingestion; upsert acknowledgement; document/chunk ID; metadata và job cleanup.

### 7.1. Collection và môi trường

Lỗi cấu hình dễ xảy ra khi ingestion ghi vào collection staging nhưng API truy vấn dùng collection production, hoặc ngược lại.

Ghi rõ collection/index ở cả hai pipeline và kiểm tra chúng có trùng với cấu hình dự kiến. Không chỉ dựa vào tên hiển thị trong dashboard; kiểm tra connection profile, namespace và environment.

### 7.2. Eventual consistency và index refresh

Một số hệ thống cần thời gian để dữ liệu vừa upsert có thể tìm kiếm được. Nếu truy vấn ngay sau ingestion, kết quả có thể chưa thấy vector mới.

Phân biệt write acknowledgement, visibility và replica consistency. Dùng trạng thái indexing hoặc cơ chế refresh/wait mà store hỗ trợ. Đặt timeout hợp lý và theo dõi indexing lag. Không thêm sleep cố định dài nếu store có API xác nhận readiness.

### 7.3. Xóa và cập nhật theo revision

Nếu tài liệu được nạp lại, phải có chiến lược xử lý chunk cũ. Upsert ID mới mà không xóa chunk cũ có thể để lại hai phiên bản nội dung. Ngược lại, cleanup theo document ID sai có thể xóa nhầm phiên bản mới.

Dùng document revision và index generation. Khi publish phiên bản mới, bảo đảm truy vấn chỉ thấy revision hợp lệ theo policy.

## 8. Kiểm tra metadata filter trước khi thay topK

Một đoạn đúng có thể tồn tại và có vector hợp lệ nhưng bị loại bởi filter. Đây là nguyên nhân cần kiểm tra sớm vì tăng topK thường không giúp gì nếu filter loại toàn bộ tài liệu.

Các trường hợp thường gặp:

- tenant_id sai hoặc thiếu.
- ACL/group membership không được đồng bộ.
- document_status đang là draft hoặc archived.
- document_version bị lọc sai.
- Ngày hiệu lực dùng sai kiểu dữ liệu hoặc timezone.
- Filter dùng AND thay vì OR hoặc ngược lại.
- Tên metadata không khớp schema.
- Giá trị là số nhưng filter so sánh chuỗi.
- Adapter không hỗ trợ phép toán hoặc mảng như mong đợi.
- Null/missing metadata được xử lý khác nhau giữa các store.

### 8.1. So sánh filter với metadata thực tế

Với một chunk cụ thể, ghi lại metadata thực tế và đánh giá từng điều kiện filter:

| Điều kiện | Metadata chunk | Kết quả |
|---|---|---|
| tenant_id = tenant-42 | tenant-42 | PASS |
| document_status = published | published | PASS |
| document_version = 4 | 3 | FAIL |
| group thuộc allowed_groups | hr-operations | PASS |

Trong ví dụ này, version filter giải thích vì sao chunk không xuất hiện. Cần xác định version 3 có thực sự bị thay thế hay filter đang dùng nhầm version mong muốn.

### 8.2. Phân biệt business filter và security filter

Business filter có thể là loại tài liệu, ngày hoặc chủ đề. Security filter gồm tenant, ACL, classification và quyền hiện hành. Không bỏ hoặc nới lỏng security filter để kiểm tra retrieval.

Có thể dùng một tài liệu kiểm thử tổng hợp, có ACL được kiểm soát, để kiểm tra từng điều kiện. Nếu cần điều tra filter, so sánh các biểu thức trên dữ liệu giả lập trong cùng security boundary.

Không chạy truy vấn bỏ tenant/ACL filter trên dữ liệu production chỉ để xem đoạn có xuất hiện hay không. Nếu cần kiểm tra bằng tài khoản có quyền rộng, phải dùng môi trường và dữ liệu được phép, có audit.

### 8.3. Kiểm tra filter serialization

Filter expression trong Spring AI được chuyển đổi sang cú pháp riêng của vector store adapter. Một expression hợp lệ ở abstraction có thể được serialize khác hoặc không được hỗ trợ ở backend.

Kiểm tra filter cuối cùng mà adapter gửi tới store, lỗi parse, field mapping và kiểu dữ liệu. Nếu một phép toán không được hỗ trợ, thay bằng cách biểu diễn tương đương đã kiểm thử; không âm thầm bỏ điều kiện.

## 9. Kiểm tra query trước khi truy xuất

Nếu chunk, embedding, index và filter đều đúng, xem câu hỏi thực tế được biến đổi thế nào trước khi retrieval.

Các lỗi có thể gặp:

- Query rewriting bỏ mất tên sản phẩm hoặc mã định danh.
- Query expansion thêm nhiều chủ đề không liên quan.
- Stop-word removal xóa từ phủ định hoặc điều kiện quan trọng.
- Chuẩn hóa dấu tiếng Việt làm hỏng từ hoặc mã.
- Tách từ không phù hợp với thuật ngữ chuyên ngành.
- Câu hỏi follow-up chưa được resolve đúng tham chiếu.
- Query được dịch sang ngôn ngữ khác nhưng corpus không tương ứng.
- Embedding query được tạo từ toàn bộ lịch sử thay vì câu hỏi đã làm rõ.

Ghi song song raw user question, conversation context đã chọn nếu có, rewritten/normalized retrieval query, query embedding model/version, metadata filter và retrieval configuration.

So sánh query cuối với đoạn chuẩn. Nếu truy vấn mất thực thể, phiên bản, môi trường hoặc điều kiện, sửa query preprocessing trước khi tăng topK.

### 9.1. Từ đồng nghĩa, viết tắt và mã định danh

Tài liệu có thể ghi “transaction log” trong khi người dùng hỏi “nhật ký giao dịch”. Với thuật ngữ quan trọng, cân nhắc synonym dictionary được quản lý, query expansion có giới hạn, metadata filter cho mã định danh và version, hybrid search kết hợp semantic và lexical, hoặc alias của tên sản phẩm/hệ thống.

Không mở rộng mọi truy vấn bằng danh sách từ đồng nghĩa dài. Query expansion quá rộng có thể làm giảm precision.

### 9.2. Ngôn ngữ và dấu tiếng Việt

Kiểm tra normalization có giữ nguyên dấu và ký tự đặc biệt. Không mặc định bỏ dấu luôn cải thiện retrieval. Với tên riêng, mã lỗi và thuật ngữ kỹ thuật, cần giữ phiên bản nguyên bản và có thể tạo thêm biến thể tìm kiếm.

Nếu corpus đa ngôn ngữ, kiểm tra embedding model có hỗ trợ các ngôn ngữ liên quan và query language có tương thích với document language không.

## 10. Kiểm tra similarity metric, threshold và topK

Khi query và vector tương thích, xem cách store xếp hạng kết quả.

### 10.1. Similarity metric

Vector store có thể dùng cosine similarity, dot product hoặc Euclidean distance. Ý nghĩa và chiều tốt/xấu của score phụ thuộc metric và adapter.

Không so sánh score giữa hai collection dùng metric khác nhau như thể chúng cùng thang. Kiểm tra cấu hình index và cách adapter trả score.

### 10.2. Similarity threshold quá cao

Threshold có thể loại kết quả dù passage đúng nằm gần đầu danh sách. Nếu topK lớn nhưng kết quả trả về vẫn rỗng, threshold hoặc filter có thể là nguyên nhân.

Thử nghiệm threshold chỉ nên thực hiện trên benchmark và dữ liệu được phép. Đo precision/recall theo nhiều threshold; chọn ngưỡng phù hợp với chất lượng và hành vi abstention.

Không hạ threshold trên production mà không đánh giá tác động đến nhiễu, dữ liệu ngoài phạm vi và chi phí.

### 10.3. topK quá thấp

Nếu passage chuẩn có rank 12 nhưng topK là 5, retriever sẽ không trả nó về. Dùng benchmark gold passage để đo Recall@k theo nhiều giá trị k.

Tăng topK có thể hữu ích khi câu hỏi có nhiều facet, bằng chứng nằm ở nhiều tài liệu, chunk nhỏ làm nội dung bị phân mảnh hoặc reranker cần candidate pool rộng hơn. Nhưng cần kiểm tra duplicate rate và chi phí reranking. topK không sửa được parser sai, vector thiếu hoặc filter loại nhầm.

## 11. Khi nào cần hybrid search?

Vector search tốt với truy vấn ngữ nghĩa nhưng có thể yếu với mã định danh chính xác, tên phiên bản, số hiệu điều khoản, mã lỗi và chuỗi ít xuất hiện.

Hybrid retrieval kết hợp semantic/vector search để tìm đoạn diễn đạt khác nhưng cùng ý, keyword/BM25/full-text search để tìm từ khóa và mã chính xác, cùng metadata filtering để giới hạn tenant, version, trạng thái và phạm vi.

Ví dụ, câu hỏi về “ERR-2047” có thể cần lexical match chính xác; câu hỏi “vì sao request bị từ chối sau khi token hết hạn?” có thể hưởng lợi từ semantic search.

Nếu dùng nhiều retriever, mọi nhánh phải áp dụng cùng security scope và filter. Không để keyword branch bỏ qua ACL hoặc tenant filter.

## 12. Kiểm tra reranker và context selection

Có trường hợp retriever đã tìm thấy đoạn cần thiết nhưng pipeline vẫn không trả lời được.

### 12.1. Reranker loại hoặc hạ đoạn đúng

Ghi candidate list trước và sau reranking, bao gồm document ID, chunk ID, rank và score. Kiểm tra reranker có nhận đúng query đã rewrite, candidate text có bị truncate, model có hỗ trợ ngôn ngữ/domain và có rule loại kết quả theo score hoặc source không.

Nếu passage chuẩn có trong raw retrieval nhưng biến mất sau rerank, lỗi nằm ở reranking hoặc post-filter.

### 12.2. Context assembler cắt mất evidence

Context assembler có thể chọn top-ranked chunks đến khi hết token budget. Đoạn cần thiết có thể bị loại vì chunk quá dài, các chunk trước chiếm hết ngân sách, một facet không được ưu tiên, deduplication nhận nhầm hai đoạn khác nhau là trùng, hoặc metadata/citation overhead được tính thiếu.

Ghi danh sách evidence ID trước và sau context selection, token ước lượng và token thực tế. Nếu đoạn đúng có ở reranker output nhưng không có trong prompt cuối, điều tra context assembly.

### 12.3. Mở rộng đoạn lân cận

Nếu chunk đúng bị tách khỏi heading, định nghĩa hoặc ngoại lệ, có thể lấy thêm chunk liền kề từ cùng tài liệu. Mở rộng phải theo document ID, revision và ACL; không lấy đoạn kế tiếp từ một revision khác hoặc security scope khác.

## 13. Ví dụ kiểm tra retrieval bằng Spring AI

Spring AI cung cấp abstraction `VectorStore`, `Document` và `SearchRequest` để làm việc với vector store. Có thể chạy một truy vấn chẩn đoán bằng cùng collection, model và security filter như request thật.

Ví dụ tối giản:

```java
SearchRequest request = SearchRequest.builder()
        .query("thời hạn lưu nhật ký production")
        .topK(20)
        .build();

List<Document> results =
        vectorStore.similaritySearch(request);

for (int i = 0; i < results.size(); i++) {
    Document document = results.get(i);

    log.info(
            "rank={}, documentId={}, metadataKeys={}",
            i + 1,
            document.getId(),
            document.getMetadata().keySet());
}
```

Đây là ví dụ minh họa. Tên package, builder và cách lấy metadata phụ thuộc phiên bản Spring AI. Trong ứng dụng thật, không log raw content hoặc metadata ACL nhạy cảm; chỉ ghi ID và các trường đã được phép.

### 13.1. Chạy kiểm tra với cùng filter bảo mật

Khi chẩn đoán request thực, phải dùng cùng principal và mandatory security filter. Không bỏ tenant/ACL filter trên dữ liệu production để làm cho kết quả xuất hiện.

Một request chẩn đoán cần ghi query cuối, collection/index, topK và threshold, filter version/hash, principal scope hash, số candidate trả về, ID/rank/score và stage latency.

Nếu kết quả rỗng, kiểm tra lần lượt collection, filter, query embedding và threshold. Nếu kết quả có nhưng sai, kiểm tra chunk, query formulation, ranking và corpus quality.

### 13.2. Kiểm tra metadata của Document

Khi index, có thể gắn metadata nguồn và vị trí:

```java
Document chunk = new Document(
        chunkText,
        Map.of(
                "document_id", documentId,
                "document_version", documentVersion,
                "source_id", sourceId,
                "section", sectionPath,
                "tenant_id", tenantId,
                "chunking_version", chunkingVersion
        )
);
```

Ví dụ chỉ minh họa cách tổ chức metadata. Metadata bảo mật phải được lấy từ nguồn có thẩm quyền và được kế thừa đúng xuống mọi chunk. Không lấy tenant hoặc ACL từ request body do client tự khai báo.

## 14. Quy trình chẩn đoán theo dấu hiệu

Bảng dưới đây giúp chọn tầng cần kiểm tra tiếp:

| Dấu hiệu | Tầng nghi ngờ | Kiểm tra đầu tiên |
|---|---|---|
| Extracted text không có đoạn | Loader/parser/OCR | So sánh file gốc và text trích xuất |
| Text có nhưng chunk không có | Chunking/filter nội dung | Kiểm tra splitter, giới hạn và skip rule |
| Chunk có nhưng không có vector | Embedding | Batch error, model, dimension |
| Vector có nhưng query rỗng | Index/filter/query/threshold | Collection, filter, embedding compatibility |
| Query rỗng chỉ với một user | ACL/tenant/security context | Principal và policy filter |
| Query trả kết quả sai chủ đề | Query/chunk/embedding | Raw query, chunk boundary và similarity |
| Raw retrieval có passage nhưng rerank mất | Reranker | Rank/score trước và sau rerank |
| Reranker có passage nhưng prompt không có | Context assembler | Token budget, dedup và facet selection |
| Chỉ tài liệu mới không tìm thấy | Index freshness/revision | Upsert, alias, refresh và snapshot |
| Mã lỗi không tìm thấy nhưng câu ngữ nghĩa có | Lexical retrieval | Hybrid search và exact term |
| Tìm thấy bản cũ thay vì bản mới | Revision/filter/cleanup | Version metadata và stale chunk |
| Một số trang PDF mất nội dung | Parser/OCR | Page-level extraction |

Không chuyển ngay sang tuning model nếu đoạn đã biến mất ở một stage trước đó.

## 15. Dùng diagnostic ladder để khoanh vùng

Có thể thực hiện theo thứ tự sau, mỗi bước chỉ thay đổi một yếu tố trong môi trường kiểm thử:

1. Xác nhận đúng source revision và document ID.
2. Tìm passage trong extracted text.
3. Tìm passage trong chunk output trước embedding.
4. Kiểm tra metadata và ACL của chunk.
5. Xác nhận embedding tồn tại và tương thích.
6. Xác nhận vector upsert vào đúng collection/index.
7. Xác nhận index đã searchable.
8. Chạy truy vấn với raw question và query đã rewrite, giữ nguyên filter.
9. Kiểm tra filter từng điều kiện bằng metadata test fixture được phép.
10. Đo Recall@k và threshold trên benchmark.
11. So sánh raw retrieval với reranker output.
12. So sánh reranker output với final context.
13. Chạy answer evaluation để xác nhận model sử dụng evidence đúng.

Khi một bước thất bại, ghi nguyên nhân, sửa đúng tầng đó và chạy lại cùng mẫu. Không thay chunk size, embedding model, topK và threshold cùng lúc vì sẽ không biết yếu tố nào đã cải thiện hoặc làm xấu kết quả.

## 16. Tạo diagnostic endpoint hoặc công cụ nội bộ

Một endpoint chẩn đoán nội bộ có thể trả metadata của từng stage thay vì chỉ trả câu trả lời cuối. Endpoint này cần được phân quyền và không được trở thành cách đọc tài liệu ngoài quyền.

Thông tin có thể trả về:

- Request ID và principal scope hash.
- Source/document revision.
- Ingestion state và chunk count.
- Query raw và rewritten theo chính sách log.
- Collection/index generation.
- Filter version/hash.
- Candidate IDs, rank, score.
- Reranker result IDs.
- Selected context IDs và token count.
- Reason code cho từng candidate bị loại.

Không trả raw chunk text hoặc ACL đầy đủ cho người gọi không có quyền. Với tài liệu nhạy cảm, chỉ cho phép debug trong môi trường nội bộ có audit.

### 16.1. Reason code cho candidate bị loại

Một số mã lý do có thể dùng:

| Reason code | Ý nghĩa |
|---|---|
| FILTER_TENANT | Không cùng tenant |
| FILTER_ACL | Không được phép đọc |
| FILTER_STATUS | Tài liệu không ở trạng thái được phép |
| FILTER_VERSION | Không đúng phiên bản |
| BELOW_THRESHOLD | Score thấp hơn ngưỡng |
| DUPLICATE | Trùng với candidate đã giữ |
| RERANK_CUTOFF | Bị loại sau reranking |
| TOKEN_BUDGET | Không còn ngân sách context |
| INVALID_METADATA | Metadata thiếu hoặc sai kiểu |
| INDEX_NOT_READY | Index chưa searchable |

Không tiết lộ lý do cụ thể về tài liệu ngoài quyền cho end user. Reason code chi tiết chỉ dành cho telemetry có kiểm soát.

## 17. Sửa lỗi và reindex có kiểm soát

Khi xác định nguyên nhân, chọn thao tác sửa tương ứng:

| Nguyên nhân | Hành động |
|---|---|
| Loader không đọc file | Sửa loader/connector hoặc quyền đọc nguồn |
| OCR thiếu trang | Chạy OCR và xác minh lại extracted text |
| Parser làm hỏng bảng | Điều chỉnh parser hoặc chuyển bảng thành record có header |
| Chunk boundary sai | Tạo chunk mới với version rõ ràng |
| Embedding thất bại | Retry item lỗi, xác minh model và dimension |
| Model embedding thay đổi | Re-embed toàn bộ phạm vi theo index generation mới |
| Upsert sai collection | Sửa cấu hình và publish đúng index |
| Metadata sai | Sửa nguồn metadata, cập nhật toàn bộ chunk liên quan |
| ACL stale | Đồng bộ revision và invalidate cache |
| Query rewrite sai | Sửa query preprocessor và regression tests |
| Threshold/topK không phù hợp | Tuning bằng benchmark có nhãn |
| Reranker loại evidence | Điều chỉnh reranker hoặc candidate strategy |
| Context budget cắt evidence | Điều chỉnh selection theo facet và token budget |

Reindex cần idempotent và có thể rollback. Dùng generation hoặc alias để build index mới, xác minh count và retrieval trên smoke test rồi mới chuyển traffic. Tránh xóa index đang phục vụ trước khi index mới được kiểm tra.

### 17.1. Tránh tạo bản sao khi retry

Dùng ID ổn định theo document revision và chunk position/content identity. Retry cùng một chunk nên upsert vào cùng ID thay vì tạo vector mới. Khi revision thay đổi, có chiến lược retire/xóa chunk cũ để tránh stale results.

### 17.2. Reindex theo phạm vi nhỏ trước

Nếu lỗi chỉ xảy ra ở một tài liệu hoặc một nguồn, ưu tiên reprocess phạm vi đó. Sau khi xác nhận cách sửa có hiệu quả, mới mở rộng. Nếu lỗi đến từ embedding model hoặc metadata schema dùng chung, có thể cần reindex rộng hơn; cần có kế hoạch cutover và theo dõi.

## 18. Kiểm thử hồi quy sau khi sửa

Mỗi sự cố đã giải quyết nên trở thành regression case. Lưu:

- Câu hỏi nguyên văn.
- Query sau rewrite.
- Passage chuẩn và source/version.
- Principal/tenant test fixture.
- Filter expectation.
- Expected retrieval hit trong topK.
- Expected facet coverage.
- Expected final context inclusion.
- Cấu hình index và pipeline version.

Chạy lại các trường hợp: đoạn cần tìm có trong corpus; tài liệu sai version không được ưu tiên; câu hỏi có dấu tiếng Việt và từ đồng nghĩa; mã lỗi hoặc ID chính xác; câu hỏi nhiều facet; tài liệu có bảng hoặc PDF scan; user cùng tenant nhưng khác ACL; user khác tenant; ACL vừa bị thu hồi; index vừa cập nhật và có eventual consistency.

Đánh giá retrieval và answer quality riêng. Retrieval hit không bảo đảm model trả lời đúng; ngược lại, một câu trả lời tình cờ đúng không chứng minh retriever đã tìm được nguồn chuẩn.

## 19. Observability cần có cho ingestion và retrieval

Các chỉ số theo stage giúp phát hiện lỗi trước khi người dùng báo.

**Ingestion**

- File/page/record count.
- Parse success/failure rate.
- OCR coverage.
- Chunk count và chunk size distribution.
- Empty chunk rate.
- Embedding success/failure.
- Upsert success/failure.
- Index visibility lag.
- Stale revision count.

**Retrieval**

- Candidate count.
- Empty retrieval rate.
- Similarity score distribution.
- Recall@k trên benchmark.
- Filter rejection counts theo reason code.
- Duplicate rate.
- Reranker drop rate.
- Final context evidence coverage.
- Context token usage.
- Latency p50/p95 theo stage.

Không đưa raw document text, token, secret hoặc metadata ACL nhạy cảm vào metric label. Dùng ID đã pseudonymize và trace có kiểm soát. Theo dõi riêng theo document type, language, source và query type để nhận ra nhóm dữ liệu thường lỗi.

## 20. Những sai lầm thường gặp khi xử lý sự cố

| Sai lầm | Vì sao không hiệu quả | Cách làm phù hợp |
|---|---|---|
| Tăng topK ngay lập tức | Không sửa parser, embedding hoặc filter | Tìm stage đầu tiên mất passage |
| Bỏ toàn bộ metadata filter | Có thể mở quyền ngoài phạm vi | Kiểm tra từng điều kiện trong test fixture |
| Reindex toàn corpus khi chưa rõ lỗi | Tốn chi phí và có thể gây downtime | Tái lập một document/query trước |
| Chỉ xem dashboard ingestion | Có thể bỏ sót partial failure | Kiểm tra extracted text và chunk thực tế |
| Chỉ xem score similarity | Không biết candidate có đủ evidence không | Đối chiếu gold passage và facet |
| Thay embedding model mà không re-embed | Trộn vector space | Tạo index generation mới |
| Giảm chunk size mà không đánh giá | Tăng phân mảnh và số candidate | Benchmark chunk boundary |
| Bỏ reranker để thử trên production | Có thể làm tăng nhiễu và thay đổi chất lượng | So sánh raw/reranked trong test |
| Log toàn bộ chunk và prompt | Tạo thêm đường rò rỉ dữ liệu | Log ID, score và reason code |
| Chỉ kiểm tra response cuối | Không biết dữ liệu đã lọt vào prompt chưa | Trace qua mọi stage |

## 21. Checklist xử lý sự cố

- [ ] Có một câu hỏi cụ thể và passage chuẩn để tái lập.
- [ ] Đã xác nhận đúng document ID, source revision và corpus snapshot.
- [ ] Passage xuất hiện trong extracted text.
- [ ] OCR và cấu trúc bảng/cột đã được kiểm tra khi cần.
- [ ] Passage nằm trong chunk output.
- [ ] Chunk giữ đủ heading, điều kiện, đơn vị và metadata.
- [ ] Chunk có embedding hợp lệ từ đúng model/version.
- [ ] Vector đã được upsert vào đúng collection/index.
- [ ] Index đã searchable và không bị stale revision ghi đè.
- [ ] Tenant/ACL/status/version filter được kiểm tra từng điều kiện.
- [ ] Query cuối giữ nguyên entity, phủ định, version và phạm vi.
- [ ] Similarity metric, threshold và topK đã được đo trên benchmark.
- [ ] Raw retrieval được so sánh với reranker output.
- [ ] Reranker output được so sánh với final context.
- [ ] Token budget không loại mất evidence bắt buộc.
- [ ] Không bỏ security filter để debug trên dữ liệu production.
- [ ] Sau sửa lỗi có regression case và reindex được kiểm soát.
- [ ] Có metric, trace và reason code để phát hiện tái diễn.

Khi tài liệu đã nạp nhưng đoạn cần thiết không xuất hiện, hãy theo dấu một passage cụ thể từ nguồn đến prompt cuối. Xác nhận parser có trích xuất được nội dung, chunk có giữ đủ ngữ cảnh, embedding và index có đúng phiên bản, filter có cho phép, query có giữ đúng ý, retriever có xếp đoạn vào topK và context assembler có giữ đoạn đó hay không. Quy trình theo từng tầng giúp xác định nguyên nhân trước khi thay đổi cấu hình, tránh tăng chi phí hoặc làm suy yếu phân quyền trong ứng dụng Spring AI RAG.
