# Giới hạn về phân trang, sắp xếp và tính ổn định của tìm kiếm vector

Tìm kiếm vector thường trả về những tài liệu gần câu hỏi nhất theo một phép đo khoảng cách hoặc độ tương đồng. Trong Spring AI, `SearchRequest` cho phép giới hạn số kết quả bằng `topK`, đặt ngưỡng tương đồng và lọc metadata. Tuy nhiên, tìm kiếm top-k không đồng nghĩa với phân trang như một truy vấn danh sách trong cơ sở dữ liệu quan hệ.

Khi xây dựng ứng dụng `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, cần hiểu giới hạn của abstraction `VectorStore`: kết quả thường được xếp theo độ gần của vector, còn offset, cursor, sort theo nhiều trường và bảo đảm snapshot có thể phụ thuộc vào từng vector database. Nếu thiết kế giao diện nhiều trang mà không xét các giới hạn này, người dùng có thể gặp bản ghi trùng, bản ghi bị bỏ qua hoặc thứ tự thay đổi giữa các lần tải trang.

## 1. topK là giới hạn số kết quả, không phải phân trang

Một truy vấn tương đồng thông thường có ba thành phần chính:

- Vector truy vấn được tạo từ câu hỏi bằng embedding model.
- Phép đo khoảng cách hoặc độ tương đồng dùng để so sánh vector truy vấn với vector đã lưu.
- Số lượng kết quả tối đa cần trả về (`topK`), có thể kèm ngưỡng và điều kiện lọc.

Ví dụ với Spring AI:

```java
SearchRequest request = SearchRequest.builder()
    .query("Làm thế nào để thu hồi quyền truy cập khi nhân viên nghỉ việc?")
    .topK(10)
    .similarityThreshold(0.70)
    .filterExpression("category == 'identity-lifecycle'")
    .build();

List<Document> documents = vectorStore.similaritySearch(request);
```

`topK(10)` yêu cầu tối đa 10 kết quả phù hợp nhất. Nếu chỉ có 6 tài liệu vượt ngưỡng hoặc đáp ứng bộ lọc, kết quả có thể ít hơn 10. `similarityThreshold` cũng có thể loại các kết quả nằm dưới ngưỡng; vì thế `topK` là giới hạn trên, không phải cam kết luôn trả đủ số lượng.

Trong API trừu tượng `SearchRequest`/`VectorStoreRetriever` của Spring AI, các tham số truy vấn phổ biến gồm query, topK, similarity threshold và metadata filter. API chung không định nghĩa một hợp đồng phân trang phổ quát với `page`, `offset`, `pageSize`, `Sort` hoặc continuation token. Một vector database cụ thể có thể hỗ trợ các tính năng đó qua API riêng, nhưng khả năng đó không tự động có ở mọi `VectorStore` implementation.

## 2. Vì sao phân trang vector khó hơn phân trang danh sách thông thường?

Với danh sách quan hệ, ứng dụng thường sắp xếp theo một cột ổn định rồi lấy một đoạn bằng `LIMIT` và `OFFSET`. Với tìm kiếm vector, thứ tự phụ thuộc vào khoảng cách giữa vector truy vấn và từng vector dữ liệu. Mỗi câu hỏi có thể tạo ra một thứ tự hoàn toàn khác.

Ngoài ra, nhiều vector database dùng approximate nearest neighbor (ANN) để giảm độ trễ. ANN tìm một tập ứng viên gần nhất theo cấu trúc chỉ mục, chẳng hạn HNSW hoặc IVF, rồi xếp hạng các ứng viên tìm được. Kết quả thường rất hữu ích cho truy xuất nhưng không nhất thiết là top-k chính xác tuyệt đối trên toàn bộ dữ liệu.

Các yếu tố khiến phân trang khó bảo đảm gồm:

- **Không có offset chung:** interface Spring AI chuẩn không cung cấp offset hoặc page token cho mọi backend.
- **Tập ứng viên ANN:** truy vấn sâu ở trang sau có thể cần nhiều ứng viên hơn; chỉ tăng offset không bảo đảm tìm được đúng các láng giềng tiếp theo.
- **Thay đổi dữ liệu:** thêm, cập nhật hoặc xóa vector có thể làm thay đổi thứ hạng giữa hai lần tải trang.
- **Thay đổi chỉ mục:** xây dựng lại index, thay tham số tìm kiếm ANN hoặc bảo trì backend có thể làm thay đổi tập ứng viên.
- **Điều kiện lọc:** metadata filter có thể được áp dụng trước hoặc sau bước ANN tùy backend, ảnh hưởng số kết quả và chất lượng truy xuất.
- **Điểm bằng nhau:** hai tài liệu có cùng khoảng cách hoặc cùng điểm tương đồng cần một khóa phụ để tạo thứ tự xác định.

Vì vậy, không nên giả định rằng gọi lại cùng câu hỏi với `topK` tăng dần sẽ luôn tạo ra các trang nối tiếp hoàn hảo.

## 3. Thứ tự mặc định của tìm kiếm tương đồng

Vector search thường ưu tiên tài liệu gần vector truy vấn nhất. Tuy nhiên, cách biểu diễn kết quả có thể là *distance* hoặc *similarity score*:

| Đại lượng | Ý nghĩa | Hướng sắp xếp phổ biến |
|---|---|---|
| Cosine distance | Khoảng cách góc giữa hai vector | Tăng dần; giá trị nhỏ hơn gần hơn |
| Euclidean/L2 distance | Khoảng cách hình học giữa hai vector | Tăng dần; giá trị nhỏ hơn gần hơn |
| Similarity score | Điểm tương đồng được backend tính hoặc chuẩn hóa | Thường giảm dần; giá trị lớn hơn phù hợp hơn |

Không nên lấy một điểm số từ backend rồi mặc định rằng giá trị lớn luôn tốt hơn. Hãy kiểm tra tài liệu của vector store và phép đo đã cấu hình. Cùng một con số có thể có ý nghĩa khác nhau giữa cosine similarity, cosine distance, inner product hoặc một score đã chuẩn hóa.

Trong Spring AI, `similarityThreshold` là điều kiện lọc kết quả theo ngưỡng tương đồng được abstraction định nghĩa. Ngưỡng này không phải cách chỉ định thứ tự tùy ý, cũng không phải một tiêu chuẩn chất lượng có thể chuyển nguyên vẹn giữa các backend. Cần đánh giá threshold trên tập dữ liệu và truy vấn của hệ thống.

## 4. Tại sao kết quả có thể thay đổi giữa các lần truy vấn?

Ngay cả khi người dùng gửi cùng một câu hỏi, danh sách kết quả vẫn có thể thay đổi nếu một trong các yếu tố đầu vào hoặc môi trường tìm kiếm thay đổi.

### Dữ liệu và embedding thay đổi

- Có tài liệu mới được thêm vào và có vector gần câu hỏi hơn.
- Tài liệu cũ bị cập nhật, chia chunk lại hoặc xóa.
- Embedding model, model version, số chiều hoặc quy tắc tiền xử lý văn bản thay đổi.
- Vector truy vấn được tạo bởi model hoặc cấu hình khác với model dùng khi lập chỉ mục.

Khi thay embedding model, cùng một chuỗi câu hỏi có thể tạo ra vector khác. Nếu chỉ mục vẫn chứa vector được tạo bởi model cũ, kết quả tìm kiếm có thể mất tính nhất quán hoặc không còn có ý nghĩa.

### Chỉ mục và tham số ANN thay đổi

Các backend hỗ trợ HNSW, IVF hoặc một thuật toán ANN khác có thể cung cấp tham số kiểm soát số lượng ứng viên, mức độ tìm kiếm hoặc ngân sách tính toán. Thay đổi tham số này có thể đổi recall, latency và thứ hạng kết quả. Xây dựng lại index cũng có thể làm thay đổi cấu trúc tìm kiếm.

Với một truy vấn ANN, top-k là những kết quả tốt nhất trong tập ứng viên mà backend tìm được theo cấu hình hiện tại. Nếu yêu cầu kết quả chính xác tuyệt đối, hãy kiểm tra chế độ exact search của backend hoặc thực hiện đánh giá recall so với một truy vấn exact trên tập dữ liệu kiểm thử.

### Tie và thứ tự không xác định

Hai vector có thể có cùng khoảng cách sau khi làm tròn hoặc do nội dung trùng nhau. Nếu backend không áp dụng một khóa phụ, thứ tự giữa các kết quả đồng hạng có thể thay đổi. Giao diện nhiều trang nên có một quy tắc tie-breaker ổn định, thường là ID tài liệu duy nhất.

## 5. Vì sao tăng topK rồi cắt trang không phải giải pháp phân trang tốt?

Một cách làm đơn giản là gọi lần đầu với `topK(10)`, lần tiếp theo với `topK(20)` rồi bỏ 10 kết quả đầu để hiển thị trang thứ hai. Cách này có thể dùng cho tập nhỏ và cố định, nhưng có một số nhược điểm:

1. Backend phải tìm và trả lại toàn bộ kết quả của các trang trước trong mỗi lần gọi.
2. Nếu dữ liệu hoặc index thay đổi, 10 kết quả đầu của lần gọi sau có thể khác lần trước; cắt 10 phần tử có thể gây trùng hoặc bỏ sót.
3. Một số backend giới hạn số kết quả tối đa hoặc không bảo đảm ANN trả đủ các láng giềng sâu.
4. Tăng `topK` làm tăng chi phí truy vấn, truyền dữ liệu và xử lý ở ứng dụng.
5. Ứng dụng phải giữ lại toàn bộ danh sách lớn chỉ để hiển thị một trang nhỏ.

Vì vậy, cách tăng `topK` rồi cắt danh sách chỉ nên là giải pháp tạm thời khi tập dữ liệu nhỏ, không thay đổi trong suốt phiên tìm kiếm và backend trả kết quả ổn định. Không nên dùng nó làm hợp đồng phân trang tổng quát.

## 6. Sắp xếp theo trường nghiệp vụ khác với độ tương đồng

Người dùng có thể muốn tìm tài liệu liên quan đến câu hỏi rồi sắp xếp theo ngày cập nhật, mức ưu tiên, nguồn hoặc tên tài liệu. Đây là hai mục tiêu khác nhau:

- **Vector ranking:** chọn tài liệu gần câu hỏi về mặt ngữ nghĩa.
- **Business sorting:** sắp xếp kết quả theo quy tắc nghiệp vụ, ví dụ mới nhất trước hoặc mức ưu tiên cao nhất trước.

Nếu lấy top 20 theo độ tương đồng rồi sắp xếp 20 tài liệu đó theo `updatedAt`, ứng dụng chỉ có thể sắp xếp lại 20 ứng viên đã nhận. Nó không thể khẳng định rằng 20 tài liệu mới nhất trong toàn bộ tập tài liệu phù hợp đều đã xuất hiện trong top 20 tương đồng.

Các lựa chọn thường gặp:

| Nhu cầu | Cách xử lý phù hợp |
|---|---|
| Ưu tiên độ liên quan ngữ nghĩa | Dùng thứ tự mặc định của similarity search |
| Chỉ tìm trong một nhóm tài liệu | Dùng metadata filter trước hoặc trong truy vấn nếu backend hỗ trợ |
| Muốn mới nhất trong các tài liệu liên quan | Lấy tập ứng viên đủ rộng rồi sắp xếp theo thời gian; ghi rõ đây là sort trong tập ứng viên |
| Muốn thứ hạng kết hợp relevance và freshness | Dùng reranker hoặc công thức xếp hạng kết hợp được đánh giá trên dữ liệu thực tế |
| Muốn sắp xếp toàn bộ bản ghi theo một cột | Dùng truy vấn database/search backend hỗ trợ filter và sort chính xác thay vì chỉ dựa vào topK của vector API |

Nếu cần xếp hạng kết hợp, có thể lấy nhiều ứng viên hơn `topK` hiển thị, sau đó dùng reranker hoặc điểm tổng hợp. Ví dụ về mặt khái niệm:

\[
S(d,q) = \alpha \cdot R(d,q) + \beta \cdot F(d) + \gamma \cdot P(d)
\]

Trong đó `R(d,q)` là điểm liên quan với truy vấn, `F(d)` là điểm freshness và `P(d)` là điểm ưu tiên nghiệp vụ. Các điểm phải được chuẩn hóa về thang đo phù hợp; trọng số cần được chọn bằng đánh giá, không đặt tùy ý rồi coi là tối ưu.

## 7. Chiến lược phân trang phù hợp

Không có một chiến lược duy nhất cho mọi quy mô và backend. Hãy chọn dựa trên yêu cầu về tính ổn định, số lượng kết quả và độ trễ.

### 7.1. Giới hạn kết quả cho một lần truy vấn

Nếu giao diện chỉ cần hiển thị một danh sách ngắn các tài liệu liên quan nhất, hãy dùng `topK` làm giới hạn số kết quả. Đây là cách phù hợp nhất với API vector store trừu tượng và tránh tạo ra một cơ chế phân trang không được backend bảo đảm.

```java
List<Document> results = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(8)
        .similarityThreshold(0.68)
        .build()
);
```

Đặt `topK` theo số đoạn mà ứng dụng có thể sử dụng trong context, thay vì lấy hàng trăm kết quả rồi bỏ hầu hết.

### 7.2. Over-fetch rồi sắp xếp trong tập ứng viên

Nếu cần hiển thị vài trang nhỏ theo ngày hoặc ưu tiên nhưng vẫn muốn bắt đầu bằng vector search, có thể lấy một tập ứng viên lớn hơn, áp dụng sort nghiệp vụ trong tập đó rồi phân trang ở tầng ứng dụng.

```java
import java.util.Comparator;
import java.util.List;

import org.springframework.ai.document.Document;

List<Document> candidates = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(100)
        .similarityThreshold(0.65)
        .build()
);

List<Document> orderedCandidates = candidates.stream()
    .sorted(Comparator
        .comparing((Document document) ->
            document.getMetadata().get("updatedAt").toString())
        .reversed()
        .thenComparing(Document::getId))
    .toList();
```

Ví dụ này minh họa thứ tự theo `updatedAt` giảm dần rồi theo ID. Trong ứng dụng thực tế, cần kiểm tra kiểu dữ liệu metadata, xử lý trường null và parse timestamp thành `Instant` hoặc kiểu thời gian phù hợp thay vì so sánh chuỗi tùy tiện.

Sau đó ứng dụng có thể cắt một trang từ `orderedCandidates`. Tuy nhiên, kết quả chỉ được phân trang trong 100 ứng viên đã lấy, không phải toàn bộ kho. Nếu cần trang sâu hơn, cần tăng tập ứng viên hoặc dùng cơ chế phân trang của backend.

### 7.3. Cursor/keyset pagination ở backend

Nếu backend hỗ trợ truy vấn theo cursor hoặc keyset, nên dùng cursor chứa khóa sắp xếp cuối cùng của trang trước. Với thứ tự khoảng cách tăng dần và ID tăng dần, cursor có thể gồm `(distance, id)`.

Với PostgreSQL/PGvector, một truy vấn SQL minh họa cho exact distance search có thể dùng:

```sql
SELECT id, content, metadata,
       embedding <=> CAST(:query_embedding AS vector) AS distance
FROM vector_store
WHERE metadata ->> 'category' = :category
  AND (embedding <=> CAST(:query_embedding AS vector), id)
      > (CAST(:last_distance AS double precision), :last_id)
ORDER BY embedding <=> CAST(:query_embedding AS vector) ASC, id ASC
LIMIT :page_size;
```

`<=>` là toán tử cosine distance trong pgvector; khoảng cách nhỏ hơn được xếp trước. `id` là tie-breaker để hai kết quả có cùng distance vẫn có thứ tự xác định. Câu lệnh trên minh họa truy vấn cho trang tiếp theo; trang đầu tiên chạy cùng điều kiện filter và `ORDER BY` nhưng bỏ điều kiện so sánh với cursor. Cursor của trang tiếp theo lưu `distance` và `id` cuối cùng của trang trước cùng với query vector, filter và phiên bản truy vấn.

Đây là ví dụ SQL minh họa ý tưởng keyset, không phải câu lệnh thay thế trực tiếp cho mọi cấu hình Spring AI. Tên bảng/cột, kiểu metadata, cách bind vector và cú pháp cursor cần khớp schema thực tế. Với ANN index, điều kiện cursor và thứ tự truy vấn có thể ảnh hưởng kế hoạch thực thi hoặc không bảo đảm phân trang chính xác; cần kiểm tra execution plan và tài liệu PGvector/backend đang dùng. Exact search có thể phù hợp khi cần thứ tự chính xác nhưng có chi phí cao hơn trên tập dữ liệu lớn.

### 7.4. Snapshot hoặc search session cho giao diện nhiều trang

Nếu người dùng cần duyệt nhiều trang với thứ tự ổn định, có thể tạo một search session:

1. Nhận câu hỏi, filter và cấu hình model.
2. Truy xuất một tập kết quả giới hạn theo ngân sách.
3. Lưu danh sách ID cùng thứ hạng hoặc cursor trong cache/session có TTL.
4. Trả từng trang bằng cách đọc tiếp từ snapshot đó.
5. Khi session hết hạn, yêu cầu tìm kiếm lại và tạo thứ hạng mới.

Chiến lược này giữ thứ tự nhất quán trong một phiên duyệt ngay cả khi kho dữ liệu tiếp tục thay đổi. Đổi lại, cần quản lý bộ nhớ, TTL, quyền truy cập và giới hạn số kết quả được lưu.

## 8. Bảo đảm thứ tự ổn định khi có điểm bằng nhau

Nếu backend cho phép tùy chỉnh truy vấn, hãy bổ sung một trường duy nhất làm tie-breaker. Quy tắc thường dùng:

1. Sắp xếp theo distance tăng dần hoặc similarity score giảm dần.
2. Nếu hai kết quả có cùng giá trị relevance, sắp xếp theo ID tăng dần.

Không nên chỉ sắp xếp theo timestamp nếu nhiều tài liệu có cùng thời điểm cập nhật. Hãy thêm một khóa duy nhất để tạo thứ tự toàn phần.

Với API Spring AI trừu tượng, không có tham số sort phụ phổ quát để buộc mọi backend áp dụng tie-breaker. Nếu ứng dụng cần bảo đảm này, hãy dùng tính năng backend cụ thể hoặc truy vấn SQL/search API riêng. Việc sort danh sách trả về trong Java chỉ sắp xếp các kết quả đã nhận và không sửa thứ tự toàn cục mà backend đã dùng để chọn topK.

## 9. Giữ nguyên điều kiện truy vấn giữa các trang

Một cursor chỉ có ý nghĩa khi các trang tiếp theo dùng cùng ngữ cảnh tìm kiếm. Nên ràng buộc cursor với các thông tin:

- Nội dung câu hỏi hoặc hash của vector truy vấn.
- Provider, embedding model và phiên bản cấu hình embedding.
- Metadata filter và phạm vi quyền truy cập.
- Phép đo khoảng cách, ngưỡng similarity và số lượng ứng viên.
- Phiên bản index hoặc snapshot dữ liệu nếu backend hỗ trợ.
- Khóa sắp xếp và giá trị cuối trang trước.

Không cho phép client sửa tùy ý cursor để bỏ qua filter tenant hoặc quyền truy cập. Có thể ký token cursor bằng HMAC hoặc lưu cursor ở server rồi chỉ trả về một mã tham chiếu khó đoán. Mỗi request trang tiếp theo vẫn phải xác thực người dùng và áp dụng lại phạm vi quyền phù hợp.

Nếu người dùng thay câu hỏi, filter, embedding model hoặc sort, cần bắt đầu một search session mới. Dùng cursor cũ với điều kiện mới có thể dẫn đến kết quả trùng, thiếu hoặc sai thứ tự.

## 10. Kiểm thử tính ổn định và chất lượng phân trang

Để đánh giá, hãy xây dựng tập kiểm thử gồm các câu hỏi cố định và dữ liệu được kiểm soát. Chạy nhiều lần với cùng query, filter, model và index, sau đó so sánh:

- ID của kết quả và thứ tự từng vị trí.
- Số kết quả trả về khi threshold được áp dụng.
- Số ID trùng giữa các trang.
- Số ID bị bỏ sót khi ghép tất cả trang so với tập kết quả tham chiếu.
- Recall@k, MRR hoặc nDCG của các kết quả liên quan.
- Latency, số ứng viên backend phải xử lý và chi phí truy vấn.

Nên thử thêm các tình huống:

- Hai hoặc nhiều tài liệu có nội dung giống nhau hoặc điểm tương đồng bằng nhau.
- Thêm hoặc xóa một vector giữa hai lần tải trang.
- Cập nhật metadata khiến tài liệu vào hoặc ra khỏi filter.
- Rebuild ANN index hoặc thay đổi tham số tìm kiếm.
- Truy vấn không có kết quả vượt threshold.
- Một trang cuối có ít kết quả hơn page size.

Nếu ứng dụng không cần trang sâu, hãy giới hạn số kết quả và đo chất lượng topK. Nếu cần phân trang thật sự, hãy kiểm thử trên backend production-like và xác định rõ bảo đảm nào đến từ API, bảo đảm nào do ứng dụng tự xây dựng.

## 11. Những nhầm lẫn thường gặp

**“topK chính là page size.”** `topK` giới hạn số kết quả tối đa cho một truy vấn. Nó không cung cấp offset, cursor hoặc snapshot cho trang tiếp theo.

**“Gọi topK lớn hơn rồi bỏ kết quả đầu là phân trang ổn định.”** Cách này lặp lại công việc, bị giới hạn bởi backend và có thể thay đổi khi dữ liệu hoặc ANN index thay đổi.

**“Similarity score luôn lớn hơn là tốt hơn.”** Một backend có thể trả distance, trong đó giá trị nhỏ hơn mới gần hơn. Phải xác định rõ metric và semantics của kết quả.

**“Sort theo ngày sau khi similarity search cho kết quả mới nhất toàn kho.”** Sort phía ứng dụng chỉ áp dụng cho tập ứng viên đã truy xuất. Muốn bảo đảm sort toàn cục cần backend thực hiện kết hợp filter, ranking và sort phù hợp.

**“VectorStoreRetriever tự bảo đảm thứ tự ổn định.”** Interface cung cấp thao tác truy xuất; tính ổn định phụ thuộc backend, index, dữ liệu và tie-breaker.

**“ANN topK luôn là topK chính xác tuyệt đối.”** ANN đánh đổi một phần độ chính xác để tăng tốc. Hãy đo recall hoặc dùng exact search nếu yêu cầu nghiệp vụ cần thứ hạng chính xác.

## 12. Quy trình lựa chọn thiết kế

1. Xác định giao diện chỉ cần danh sách top-k hay thực sự cần nhiều trang.
2. Nếu chỉ cần một tập nhỏ tài liệu liên quan, dùng `SearchRequest.topK` và threshold.
3. Nếu cần sort theo nghiệp vụ, xác định sort chỉ trong tập ứng viên hay trên toàn bộ dữ liệu.
4. Nếu cần phân trang sâu, kiểm tra cursor/offset API và semantics của backend; không giả định Spring AI abstraction cung cấp sẵn.
5. Thiết kế tie-breaker duy nhất, cursor gắn với query/filter/model và chính sách snapshot hoặc TTL.
6. Kiểm thử dữ liệu thay đổi, điểm bằng nhau, ANN recall, kết quả trùng/bỏ sót và chi phí.
7. Ghi rõ giới hạn của kết quả trong API ứng dụng để client hiểu đây là top-k, candidate page hay snapshot page.

Tìm kiếm vector tối ưu cho việc tìm nội dung liên quan theo ngữ nghĩa. Phân trang, sắp xếp nghiệp vụ và bảo đảm tính ổn định là các yêu cầu bổ sung cần được thiết kế theo khả năng của backend. Khi tách rõ ba lớp này, ứng dụng Spring AI có thể cung cấp trải nghiệm tìm kiếm nhất quán mà không hứa hẹn những bảo đảm mà API vector store không cung cấp.

## Tài liệu tham khảo

- [Spring AI – Vector Store API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – SearchRequest API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.html)
- [pgvector – Querying and approximate indexes](https://github.com/pgvector/pgvector)
