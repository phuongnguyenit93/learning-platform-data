# Đo ảnh hưởng của kích thước đoạn đến chất lượng, số vector và chi phí

Khi nạp tài liệu vào ứng dụng Spring AI, một tài liệu dài thường được chia thành nhiều đoạn nhỏ (chunk) trước khi tạo embedding và lưu vào VectorStore. Kích thước chunk ảnh hưởng đồng thời đến ba khía cạnh: chất lượng tìm kiếm, số lượng vector cần lưu và chi phí xử lý. Chunk quá nhỏ có thể làm mất ngữ cảnh; chunk quá lớn có thể trộn nhiều chủ đề vào cùng một vector. Thay đổi kích thước cũng làm thay đổi số bản ghi, dung lượng chỉ mục, khối lượng embedding và lượng nội dung được đưa vào context khi truy xuất.

Không có một kích thước chunk tối ưu cho mọi loại dữ liệu. Cách lựa chọn đáng tin cậy là xây dựng tập truy vấn đại diện, thử một số cấu hình có kiểm soát, đo chất lượng retrieval cùng tài nguyên tiêu thụ, rồi chọn cấu hình đáp ứng mục tiêu của ứng dụng.

Bài viết trình bày mối quan hệ giữa chunk size, overlap, chất lượng, số vector và chi phí; cách thiết kế benchmark; cách đo trong pipeline Spring AI; và cách đưa quyết định vào vận hành.

## 1. Kích thước chunk ảnh hưởng đến điều gì?

Embedding model tạo một vector đại diện cho nội dung đầu vào. VectorStore dùng vector đó để tìm những đoạn tài liệu gần với vector truy vấn theo metric đã cấu hình. Vì vậy, nội dung của mỗi chunk chính là đơn vị mà hệ thống lập chỉ mục và truy xuất.

Giả sử một tài liệu có các phần:

~~~text
Tài liệu: Hướng dẫn triển khai dịch vụ
  1. Kiến trúc tổng thể
  2. Cấu hình PostgreSQL
  3. Cấu hình Spring AI
  4. Giám sát và xử lý sự cố
~~~

Nếu chia thành các chunk rất lớn, một chunk có thể chứa cả cấu hình PostgreSQL, Spring AI và hướng dẫn giám sát. Vector được tạo từ toàn bộ đoạn có thể phản ánh nhiều chủ đề cùng lúc. Khi người dùng hỏi riêng về cấu hình Spring AI, đoạn chứa quá nhiều nội dung không liên quan có thể khó được xếp hạng cao.

Nếu chia thành các chunk quá nhỏ, một câu hỏi về cấu hình có thể cần thông tin nằm ở nhiều chunk khác nhau. Một chunk chỉ chứa một dòng code hoặc một câu rời rạc có thể không đủ ngữ cảnh để mô hình embedding nhận diện đúng ý nghĩa.

Có thể xem tác động của kích thước như sau:

| Kích thước chunk | Tác động có thể xảy ra |
|---|---|
| Quá nhỏ | Mất ngữ cảnh, nhiều vector, metadata lặp lại, nhiều kết quả rời rạc |
| Vừa đủ | Nội dung tập trung, giữ được ý nghĩa cục bộ, cân bằng số vector và chất lượng |
| Quá lớn | Trộn nhiều chủ đề, vector kém tập trung, kết quả chứa nhiều nội dung thừa, tốn context khi đưa vào mô hình sinh |

Đây là xu hướng cần kiểm chứng trên dữ liệu thực tế. Một chunk dài có thể phù hợp với tài liệu giải thích liên tục; một chunk ngắn có thể phù hợp với FAQ hoặc từng bản ghi có cấu trúc.

## 2. Chunk size và overlap

### 2.1. Chunk size là gì?

Chunk size là giới hạn kích thước của một đoạn sau khi chia. Có thể đo theo:

- Token: thường phù hợp khi giới hạn đầu vào của embedding model được tính bằng token.
- Ký tự: dễ cấu hình nhưng không phản ánh chính xác số token.
- Câu, đoạn văn hoặc cấu trúc tài liệu: phù hợp khi muốn giữ ranh giới ngữ nghĩa.
- Số dòng hoặc số phần tử: có thể phù hợp với log, code hoặc dữ liệu có cấu trúc.

Trong hệ thống dùng embedding model, token thường là đơn vị quan trọng vì mỗi model có tokenizer và giới hạn đầu vào riêng. Một đoạn 1.000 ký tự tiếng Việt không nhất thiết có cùng số token với đoạn 1.000 ký tự tiếng Anh hoặc một đoạn code.

Không nên coi chunk size theo ký tự là tương đương với chunk size theo token. Nếu công cụ chia đoạn dùng ký tự, hãy kiểm tra token count của kết quả bằng tokenizer hoặc cơ chế ước lượng phù hợp với model.

### 2.2. Overlap là gì?

Overlap là phần nội dung được lặp lại giữa hai chunk liền kề. Nó giúp giữ ngữ cảnh ở ranh giới chia đoạn.

Ví dụ, chunk size 100 token và overlap 20 token:

~~~text
Chunk 1: token   1 ---------------- 100
Chunk 2:                         81 ---------------- 180
Chunk 3:                                           161 ---------------- 260
                                  <--- 20 token --->
~~~

Nếu chunk size là \(C\), overlap là \(O\), bước dịch chuyển giữa hai chunk gần đúng là:

\[
S = C - O
\]

Trong đó \(S\) là stride. Overlap phải nhỏ hơn chunk size để tạo được tiến triển giữa các đoạn.

Overlap có thể giúp truy xuất tốt hơn khi thông tin liên quan nằm sát ranh giới hai đoạn. Tuy nhiên, overlap quá lớn làm lặp nội dung, tăng số token phải embedding, tăng số vector và có thể khiến top-k trả về nhiều đoạn gần trùng nhau.

Không nên đặt overlap theo một tỷ lệ cố định cho mọi tài liệu. Tài liệu có ranh giới heading rõ ràng có thể cần overlap thấp; nội dung văn xuôi liên tục hoặc đoạn giải thích dài có thể cần overlap cao hơn. Cần đo và kiểm tra kết quả.

### 2.3. Chunk theo cấu trúc và chunk theo kích thước

Chunking theo kích thước chia nội dung khi đạt ngưỡng token hoặc ký tự. Chunking theo cấu trúc ưu tiên các ranh giới như:

- Heading và section trong Markdown.
- Đoạn văn và câu trong tài liệu.
- Trang, mục hoặc bảng trong PDF.
- Hàm, class hoặc khối logic trong code.
- Bản ghi hoặc trường dữ liệu trong JSON.
- Timestamp hoặc nhóm sự kiện trong log.

Trong thực tế có thể kết hợp hai cách: trước tiên chia theo cấu trúc, sau đó chia tiếp các phần vượt giới hạn token. Cách này thường giữ ngữ cảnh tốt hơn việc cắt văn bản tại một vị trí tùy ý.

## 3. Tác động đến chất lượng retrieval

### 3.1. Chunk nhỏ giúp nội dung tập trung

Khi mỗi chunk chứa một ý chính, embedding thường đại diện cho chủ đề rõ ràng hơn. Điều này có thể giúp truy vấn tìm được đoạn cụ thể thay vì một đoạn lớn chứa nhiều chủ đề.

Ví dụ, với câu hỏi “Cấu hình dimension của PGvector ở đâu?”, chunk chỉ nói về số chiều vector có thể phù hợp hơn một chunk lớn bao gồm toàn bộ hướng dẫn cài đặt database, kết nối ứng dụng, backup và giám sát.

Chunk nhỏ có ích khi:

- Tài liệu chứa nhiều chủ đề độc lập.
- Người dùng thường hỏi câu hỏi hẹp.
- Cần trích dẫn đúng đoạn hoặc vị trí.
- Muốn lọc và xếp hạng nội dung ở mức chi tiết.

Tuy nhiên, nếu chunk nhỏ hơn đơn vị ý nghĩa, nó có thể mất tiêu đề, điều kiện, chủ ngữ hoặc phần giải thích. Ví dụ một chunk chỉ chứa “đặt giá trị này thành 768” mà không giữ tên thuộc tính và ngữ cảnh có thể không hữu ích khi truy xuất.

### 3.2. Chunk lớn giữ được ngữ cảnh rộng

Chunk lớn có thể giữ nhiều câu liên quan trong cùng một đơn vị, giúp người đọc hiểu quy trình hoặc lập luận hoàn chỉnh. Nó có ích khi:

- Nội dung cần nhiều bước liên tiếp để giải thích.
- Một khái niệm phụ thuộc mạnh vào phần mô tả trước đó.
- Câu hỏi thường yêu cầu tổng hợp một section.
- Tài liệu có nhiều tham chiếu nội bộ cần giữ cùng nhau.

Nhưng chunk lớn cũng có thể chứa nhiều thông tin không liên quan đến câu truy vấn. Vector embedding đại diện cho toàn bộ đoạn; nội dung phụ có thể làm giảm khả năng phân biệt chủ đề chính. Khi được đưa vào context, chunk dài còn tiêu thụ nhiều token hơn.

### 3.3. Quan hệ giữa chunk size và top-k

Top-k là số kết quả được lấy từ VectorStore. Kích thước chunk và top-k phải được đánh giá cùng nhau.

Ví dụ:

- Chunk 200 token, top-k = 5: hệ thống có thể trả khoảng 1.000 token nội dung trước khi tính metadata và prompt.
- Chunk 800 token, top-k = 5: lượng nội dung có thể lên đến khoảng 4.000 token.

Đây chỉ là phép nhân minh họa; chunk cuối, bộ lọc, độ dài thực tế và cách dựng context có thể làm tổng khác đi.

Nếu tăng chunk size mà giữ top-k, context có thể lớn hơn và chứa nhiều thông tin phụ. Nếu giảm chunk size mà giữ top-k, context ngắn hơn nhưng có thể thiếu những đoạn bổ sung cần thiết. Vì vậy, khi đánh giá chất lượng, cần đo cả độ đúng của kết quả và mức độ hữu ích của context cuối cùng.

Có thể thử hai chiến lược:

1. Giữ top-k cố định để so sánh chất lượng ranking ở cùng số kết quả.
2. Giữ ngân sách context token cố định để so sánh lượng bằng chứng hữu ích trong cùng ngân sách.

Hai phép thử trả lời hai câu hỏi khác nhau. Không nên chỉ dùng một cách rồi kết luận toàn diện.

### 3.4. Chunk nhỏ có thể làm tăng kết quả trùng lặp

Khi các chunk có overlap lớn hoặc cùng nằm trong một đoạn văn liên tục, top-k có thể chứa nhiều chunk gần giống nhau. Điều này làm giảm độ đa dạng của kết quả và chiếm chỗ của các đoạn khác.

Có thể xử lý bằng cách:

- Giảm overlap nếu nội dung vẫn giữ được ngữ cảnh.
- Gom hoặc khử trùng lặp các kết quả cùng tài liệu và cùng vùng nội dung.
- Áp dụng giới hạn số chunk trên mỗi tài liệu.
- Dùng reranker hoặc thuật toán chọn context đa dạng.
- Truy xuất theo chunk nhưng mở rộng sang các chunk lân cận khi cần thêm ngữ cảnh.

Cần đo hiệu quả của từng biện pháp; không nên mặc định tăng top-k sẽ giải quyết được trùng lặp.

## 4. Tác động đến số lượng vector

Mỗi chunk thường trở thành một đơn vị được embedding và lưu trong vector store. Vì vậy, chunk size càng nhỏ thì số chunk và số vector thường càng lớn.

### 4.1. Ước lượng số chunk

Giả sử một tài liệu có \(L\) token, chunk size \(C\) và overlap \(O\), với \(0 \le O < C\). Khi tài liệu đủ dài và dùng cửa sổ trượt đều, số chunk có thể ước lượng:

\[
N \approx \left\lceil \frac{L-O}{C-O} \right\rceil
\]

Công thức này là gần đúng cho một tài liệu dài. Với nhiều tài liệu, cần tính riêng từng tài liệu vì ranh giới không nên nối xuyên qua hai tài liệu độc lập:

\[
N_{\text{total}} \approx
\sum_{i=1}^{D}
\max\left(1,\left\lceil\frac{L_i-O}{C-O}\right\rceil\right)
\]

Trong đó \(L_i\) là số token của tài liệu thứ \(i\). Kết quả thực tế còn phụ thuộc splitter, cách xử lý đoạn cuối, ranh giới câu/heading và các phần quá ngắn bị loại bỏ hoặc gộp lại.

Khi không có overlap, ước lượng đơn giản là:

\[
N \approx \left\lceil\frac{L}{C}\right\rceil
\]

Do đó, giảm chunk size từ 800 xuống 400 token có thể làm số vector tăng xấp xỉ gấp đôi nếu các điều kiện khác không đổi.

### 4.2. Ví dụ so sánh

Giả sử corpus có tổng cộng 10 triệu token, tạm bỏ qua ranh giới giữa các tài liệu và phần dư cuối:

| Chunk size | Overlap | Stride | Số vector ước tính |
|---:|---:|---:|---:|
| 256 | 32 | 224 | Khoảng 44.643 |
| 512 | 64 | 448 | Khoảng 22.322 |
| 1.024 | 128 | 896 | Khoảng 11.161 |

Ví dụ cho thấy khi chunk size tăng gấp đôi và overlap giữ cùng tỷ lệ, số vector xấp xỉ giảm một nửa. Đây là ước lượng minh họa, không phải số đo từ một VectorStore cụ thể.

### 4.3. Dung lượng vector thô

Nếu mỗi vector có \(d\) chiều và mỗi thành phần chiếm \(b\) byte, dung lượng vector thô gần đúng là:

\[
M_{\text{vectors}} = N \times d \times b
\]

Với vector float32, \(b=4\) byte. Ví dụ một vector 1.536 chiều chiếm khoảng 6.144 byte cho phần giá trị số. Nếu có 100.000 vector cùng kích thước, dữ liệu vector thô xấp xỉ 614,4 MB theo đơn vị thập phân.

Đây chưa phải tổng dung lượng database. Hệ thống còn cần lưu:

- Nội dung chunk.
- Metadata và ID.
- Chỉ mục vector.
- Chỉ mục lọc metadata.
- Bản ghi quản lý tài liệu và trạng thái ingest.
- WAL, bản sao, backup và phần overhead của database.

Vì vậy, dung lượng thực tế phải được đo trên backend và cấu hình index đang dùng.

### 4.4. Chi phí metadata và index

Mỗi vector thường đi kèm metadata. Nếu chunk rất nhỏ, số bản ghi tăng và các trường metadata như source, documentId, page, section, tenant hoặc version cũng được lưu lặp lại nhiều lần.

Số lượng bản ghi tăng có thể làm tăng:

- Kích thước bảng dữ liệu.
- Kích thước chỉ mục vector.
- Kích thước chỉ mục metadata.
- Chi phí vacuum, maintenance và backup.
- Thời gian đồng bộ hoặc xóa tài liệu cũ.

Nếu metadata chứa một JSON lớn, phần chi phí lặp lại có thể đáng kể. Nên giữ metadata cần thiết cho truy xuất và truy vết; các thông tin ít dùng có thể được lưu ở bảng quản lý tài liệu riêng và tham chiếu bằng ID.

## 5. Tác động đến chi phí embedding và ingestion

### 5.1. Token đầu vào được embedding

Giả sử tổng corpus có \(T\) token. Nếu không có overlap và toàn bộ nội dung được xử lý đúng một lần, tổng lượng token embedding gần bằng \(T\), bất kể chia thành nhiều chunk nhỏ hay ít chunk lớn. Tuy nhiên, thực tế có overlap, phần dư, nội dung bị loại bỏ hoặc thêm prefix/task instruction.

Với chunk size \(C\) và overlap \(O\), số token được gửi để embedding có thể ước lượng gần đúng:

\[
T_{\text{embed}} \approx N \times C
\]

Đây là ước lượng theo cửa sổ đầy đủ; chunk cuối thường ngắn hơn. Khi bỏ qua ranh giới tài liệu, tỷ lệ token lặp do overlap xấp xỉ:

\[
R_{\text{overlap}} \approx \frac{C}{C-O}
= \frac{1}{1-r}
\]

Trong đó \(r=O/C\) là tỷ lệ overlap. Nếu overlap bằng 10% chunk size, lượng token được xử lý có thể tăng khoảng 11,1% so với nội dung không lặp, trước khi tính overhead khác.

Điều quan trọng là **giảm chunk size tự nó không nhất thiết làm tăng tổng token tính phí theo cùng tỷ lệ với số vector**. Nếu tổng nội dung và overlap không đổi, lượng token embedding có thể gần như tương đương. Số vector tăng làm tăng overhead request, metadata, index và thao tác lưu trữ; overlap mới trực tiếp làm nội dung được gửi lặp lại.

### 5.2. Ước lượng chi phí API

Nếu provider tính phí theo token đầu vào:

\[
C_{\text{embedding}} =
\frac{T_{\text{embed}}}{10^6}
\times P_{\text{million}}
\]

Trong đó:

- \(T_{\text{embed}}\): tổng token thực tế gửi đến model.
- \(P_{\text{million}}\): giá cho một triệu token theo đơn vị tiền tệ và bảng giá đang áp dụng.
- \(C_{\text{embedding}}\): chi phí tạo embedding.

Nếu provider tính phí theo request, thời gian xử lý hoặc hình thức khác, cần thay công thức bằng mô hình tính phí thực tế. Hãy lấy usage từ response hoặc billing report để hiệu chỉnh ước lượng.

### 5.3. Overhead request và batch

Với chunk nhỏ, số input riêng lẻ tăng. Nếu mỗi chunk được gửi bằng một request, overhead mạng, xác thực và request có thể tăng đáng kể. Batch embedding cho phép gom nhiều chunk trong một request hoặc một job, giảm overhead request và cải thiện throughput.

Khi dùng batch, vẫn phải kiểm tra:

- Giới hạn số input mỗi batch.
- Giới hạn tổng token và payload.
- Rate limit và concurrency.
- Timeout và kích thước response.
- Cách retry một phần tử hoặc một batch lỗi.
- Khả năng lưu checkpoint để tránh tạo lại embedding đã thành công.

Batch không làm giảm số vector cần lưu và cũng không loại bỏ token overlap. Nó chủ yếu giúp giảm overhead giao tiếp và tận dụng tốt năng lực xử lý của provider.

### 5.4. Chi phí query-time

Mỗi truy vấn thường cần một query embedding. Nếu model, prompt và cách tạo query không đổi, số token của query embedding không phụ thuộc trực tiếp vào chunk size của corpus.

Tuy nhiên, chunk size ảnh hưởng gián tiếp đến chi phí query:

- Nhiều vector hơn có thể làm chỉ mục lớn hơn và tăng chi phí tìm kiếm.
- Chunk lớn có thể đưa nhiều token thừa vào context.
- Chunk nhỏ có thể cần truy xuất nhiều kết quả hoặc mở rộng sang chunk lân cận.
- Reranker có thể phải xử lý nhiều candidate hơn.
- Việc khử trùng lặp và dựng context có thể tốn thêm tài nguyên.

Do đó, cần tách chi phí tạo query embedding khỏi chi phí tìm kiếm, rerank và sinh câu trả lời.

## 6. Tác động đến độ trễ và hiệu năng VectorStore

### 6.1. Ingestion latency

Số chunk tăng thường kéo theo nhiều thao tác embedding và ghi vector hơn. Nếu dùng batch, thời gian tổng thể có thể không tăng tuyến tính theo số chunk, nhưng số lượng bản ghi vẫn phải được tạo và lưu.

Đo riêng:

- Thời gian đọc và trích xuất tài liệu.
- Thời gian chia chunk.
- Thời gian tạo embedding.
- Thời gian ghi vào VectorStore.
- Thời gian tạo hoặc cập nhật index.
- Tổng thời gian hoàn thành một batch ingest.

Nên ghi nhận cả throughput, ví dụ số chunk hoặc token xử lý mỗi giây, và p95 thời gian xử lý của một tài liệu.

### 6.2. Search latency

Với số vector tăng, vector database phải quản lý tập điểm lớn hơn. Chỉ mục ANN, cấu hình tìm kiếm, bộ nhớ và phần cứng quyết định mức độ ảnh hưởng thực tế. Không thể kết luận độ trễ tăng theo một tỷ lệ cố định chỉ từ số vector.

Cần đo:

- Latency p50, p95 và p99 của truy vấn.
- Thời gian áp dụng metadata filter.
- Số candidate được xét.
- Số kết quả thực sự trả về.
- CPU, memory, I/O và cache hit của database.
- Hành vi ở tải đồng thời và tải đỉnh.

Nếu VectorStore hỗ trợ approximate nearest neighbor (ANN), các tham số index/search như mức recall mục tiêu, số candidate hoặc cấu hình graph có thể ảnh hưởng đến chất lượng và latency. Khi so sánh chunk size, giữ cấu hình index tương đương hoặc ghi rõ thay đổi để không quy kết nhầm tác động.

### 6.3. Context assembly latency

Sau khi VectorStore trả về top-k, ứng dụng có thể cần lấy các chunk lân cận, khử trùng lặp, rerank hoặc ghép context. Chunk size ảnh hưởng đến số đoạn và lượng token cần xử lý trong bước này.

Ví dụ, chunk nhỏ có thể cần lấy thêm chunk trước/sau để tái tạo một phần nội dung liền mạch. Chunk lớn có thể ít cần mở rộng hơn nhưng mang nhiều nội dung không liên quan. Đo cả thời gian retrieval và thời gian chuẩn bị context để đánh giá đúng trải nghiệm cuối.

## 7. Thiết kế benchmark chunk size có kiểm soát

Muốn biết chunk size nào phù hợp, cần một thử nghiệm có thể lặp lại. Không nên thay chunk size, embedding model, metric và top-k cùng lúc rồi so sánh kết quả.

### 7.1. Chuẩn bị corpus đại diện

Corpus nên phản ánh dữ liệu thực tế:

- Tài liệu ngắn và dài.
- Tài liệu có heading, bảng, code block và danh sách.
- Nội dung tiếng Việt, tiếng Anh và trộn ngôn ngữ.
- Tài liệu có cấu trúc và văn bản tự do.
- Tài liệu mới, cũ và có nhiều phiên bản.
- Những trường hợp có nội dung lặp hoặc boilerplate.

Nên cố định snapshot corpus trong suốt một vòng benchmark. Ghi lại số tài liệu, tổng token sau extraction, định dạng, ngôn ngữ và phiên bản nguồn.

### 7.2. Chuẩn bị tập query và relevance judgments

Tạo các câu hỏi đại diện cho nhu cầu người dùng và xác định trước những tài liệu hoặc vùng nội dung có liên quan.

Ví dụ:

| Query | Nội dung cần tìm | Nhóm |
|---|---|---|
| “Làm sao cấu hình PGvector?” | Phần cấu hình database và vector store | Khái niệm |
| “Vì sao dimension không khớp?” | Phần ràng buộc số chiều | Xử lý lỗi |
| “TokenTextSplitter chia đoạn như thế nào?” | Phần mô tả splitter và tham số | API |
| “Tìm ví dụ Java tạo embedding” | Đoạn code EmbeddingModel | Code |
| “Khi nào cần overlap?” | Phần giải thích ranh giới chunk | Thiết kế |

Nhãn liên quan nên gắn với tài liệu hoặc vùng nội dung gốc, sau đó ánh xạ sang các chunk của từng cấu hình. Nếu gán nhãn trực tiếp một danh sách chunk chỉ dành cho một kích thước, kết quả có thể thiên lệch về cấu hình đó.

Nên chia tập query thành nhóm dễ, trung bình và khó; có query dùng từ đồng nghĩa, query chứa tên API, query đa ngôn ngữ và query cần tổng hợp nhiều đoạn. Nếu có thể, tách query đánh giá khỏi query dùng để tinh chỉnh cấu hình.

### 7.3. Chọn các cấu hình cần thử

Bắt đầu với một số kích thước có khoảng cách đủ rõ để quan sát xu hướng, ví dụ:

- 128 hoặc 256 token.
- 384 hoặc 512 token.
- 768 token.
- 1.024 token.

Các con số này chỉ là dải thử nghiệm minh họa. Giới hạn thực tế phải căn cứ vào embedding model, cấu trúc tài liệu, tokenizer và yêu cầu ứng dụng.

Thử overlap theo một số mức, chẳng hạn 0%, 10% và 20%, nhưng cần giới hạn số tổ hợp để benchmark có thể quản lý được. Có thể chạy hai giai đoạn: chọn chunk size trước với overlap cố định, sau đó tinh chỉnh overlap quanh cấu hình tốt nhất.

Với tài liệu có cấu trúc, nên thêm một phương án chunk theo heading/paragraph làm baseline. Kích thước token không phải tiêu chí duy nhất quyết định ranh giới tốt.

### 7.4. Giữ các yếu tố khác cố định

Trong một phép so sánh chunk size, giữ nguyên:

- Corpus và phiên bản nguồn.
- Reader và quy tắc extraction.
- Preprocessing và chuẩn hóa văn bản.
- Embedding model, model version và dimension.
- Query/document prefix hoặc task type.
- Metric similarity và cấu hình VectorStore.
- Metadata và filter.
- Bộ query, relevance judgments và top-k.
- Reranker và cách dựng context.
- Điều kiện phần cứng và tải đo.

Nếu cần thay đổi một yếu tố khác, hãy tạo một thí nghiệm riêng hoặc ghi nhận rõ đây là benchmark nhiều biến.

### 7.5. Chạy ingestion cho từng cấu hình

Mỗi cấu hình chunk size nên tạo một chỉ mục riêng hoặc một namespace/collection tách biệt. Không ghi các vector của nhiều cấu hình vào cùng chỉ mục mà không có metadata và quy tắc phân biệt rõ.

Với mỗi lần chạy, ghi nhận:

- Chunk size và overlap.
- Số tài liệu nguồn.
- Số chunk được tạo.
- Tổng token của các chunk sau khi chia.
- Số chunk bị loại do quá ngắn hoặc rỗng.
- Số vector được tạo thành công.
- Số lỗi và số lần retry.
- Thời gian ingest.
- Chi phí embedding.
- Dung lượng dữ liệu và index sau khi hoàn tất.

### 7.6. Chạy query và lưu kết quả

Chạy cùng tập query trên từng chỉ mục. Lưu kết quả theo query ID, cấu hình chunk, document/chunk ID, score hoặc distance, thứ hạng và thời gian.

Không nên chỉ lưu điểm trung bình. Cần giữ các trường hợp sai để có thể đọc lại và tìm nguyên nhân.

## 8. Chỉ số đánh giá chất lượng

### 8.1. Recall@k

Recall@k đo tỷ lệ các mục liên quan được tìm thấy trong k kết quả đầu:

\[
Recall@k =
\frac{\text{Số mục liên quan xuất hiện trong top-k}}
{\text{Tổng số mục liên quan đã gán nhãn}}
\]

Recall cao cho biết hệ thống ít bỏ sót nội dung cần tìm. Với chunking, cần xác định đơn vị đánh giá là tài liệu, vùng nội dung hay chunk. Một cấu hình chia tài liệu thành nhiều chunk có thể làm số chunk liên quan thay đổi, vì vậy nên ánh xạ kết quả về vùng hoặc tài liệu gốc để so sánh công bằng.

### 8.2. Precision@k

Precision@k đo tỷ lệ kết quả trong top-k thực sự liên quan:

\[
Precision@k =
\frac{\text{Số mục liên quan trong top-k}}{k}
\]

Precision giúp phát hiện cấu hình trả về nhiều chunk nhiễu. Chunk nhỏ có thể tăng khả năng lấy đúng đoạn nhưng cũng tạo nhiều đoạn gần nhau; chunk lớn có thể chứa thông tin liên quan nhưng mang theo nhiều nội dung thừa.

### 8.3. MRR và nDCG

- **MRR (Mean Reciprocal Rank):** đánh giá vị trí của kết quả liên quan đầu tiên. Chỉ số cao hơn nghĩa là kết quả hữu ích xuất hiện sớm hơn.
- **nDCG@k:** đánh giá chất lượng thứ hạng và có thể tính đến nhiều mức độ liên quan. Chỉ số này hữu ích khi một đoạn trả lời trực tiếp còn đoạn khác chỉ cung cấp ngữ cảnh bổ sung.

Nên chọn chỉ số phù hợp với trải nghiệm sản phẩm. Nếu người dùng thường mở kết quả đầu tiên, MRR có thể hữu ích. Nếu ứng dụng ghép nhiều chunk vào context, Recall@k và nDCG@k có thể quan trọng hơn.

### 8.4. Context precision và context recall

Trong RAG, không chỉ thứ hạng của từng chunk quan trọng. Cần xem context cuối cùng có đủ bằng chứng và có ít nội dung thừa hay không.

Có thể đánh giá:

- Context recall: context được chọn có chứa các phần bằng chứng cần thiết không?
- Context precision: bao nhiêu phần của context thực sự liên quan?
- Context coverage: context có bao phủ đủ các khía cạnh cần trả lời không?
- Redundancy: có nhiều chunk lặp cùng một nội dung không?

Các chỉ số này có thể được đánh giá bằng nhãn thủ công hoặc công cụ đánh giá phù hợp. Cần kiểm tra mẫu kết quả để tránh phụ thuộc hoàn toàn vào một điểm tự động.

### 8.5. Chất lượng câu trả lời cuối cùng

Nếu pipeline dùng RAG, nên đo thêm kết quả sinh:

- Câu trả lời có đúng và đầy đủ không?
- Các khẳng định có được hỗ trợ bởi context không?
- Có trích dẫn đúng tài liệu và vị trí không?
- Có bỏ qua điều kiện hoặc phiên bản quan trọng không?
- Khi không có bằng chứng, hệ thống có biết từ chối suy đoán không?

Một chunk size có retrieval metric tốt chưa chắc tạo câu trả lời tốt hơn nếu context quá dài, trùng lặp hoặc thiếu liên kết giữa các đoạn.

## 9. Đo số vector, dung lượng và chi phí

Chất lượng retrieval phải được đặt cạnh tài nguyên cần thiết để đạt được chất lượng đó.

### 9.1. Các số liệu cần thu thập

| Nhóm | Số liệu |
|---|---|
| Chunking | Số chunk, độ dài trung bình, p50/p95 token mỗi chunk |
| Embedding | Số vector thành công, tổng token gửi, số request, retry |
| Storage | Dung lượng bảng, metadata, vector và index |
| Ingestion | Thời gian chia đoạn, embedding, ghi database, throughput |
| Retrieval | p50/p95/p99 latency, số candidate, top-k |
| Context | Tổng token context, số chunk trùng lặp, số chunk lân cận được mở rộng |
| Cost | Chi phí embedding, database, lưu trữ và vận hành |

Độ dài trung bình không đủ để mô tả phân bố. Nên đo thêm p50 và p95 để biết có nhiều chunk quá ngắn hoặc một số chunk quá lớn hay không.

### 9.2. Chi phí trên một đơn vị hữu ích

Ngoài tổng chi phí, có thể tính:

\[
C_{\text{per useful result}} =
\frac{C_{\text{total}}}
{\text{Số query đạt tiêu chí chất lượng}}
\]

Hoặc:

\[
C_{\text{per useful document}} =
\frac{C_{\text{total}}}
{\text{Số tài liệu được truy xuất đúng}}
\]

Các tỷ lệ này chỉ có ý nghĩa khi định nghĩa rõ “đạt chất lượng” và dùng cùng một tập query. Chúng giúp so sánh cấu hình có chi phí khác nhau nhưng mang lại giá trị retrieval khác nhau.

### 9.3. Tách chi phí một lần và chi phí định kỳ

Chi phí lập chỉ mục ban đầu khác với chi phí vận hành hằng ngày:

- Ingestion ban đầu: đọc, chia chunk, tạo embedding và ghi vector.
- Ingestion tăng dần: xử lý tài liệu mới hoặc thay đổi.
- Query: tạo query embedding, tìm kiếm, rerank và dựng context.
- Reindex: tạo lại vector khi thay model, chunking hoặc cấu hình.
- Database: lưu trữ, index, backup, replication và bảo trì.

Nếu cấu hình chunk nhỏ hơn làm số vector tăng gấp đôi, chi phí database có thể tăng đáng kể dù tổng token embedding gần như không đổi. Ngược lại, cấu hình chunk lớn có thể giảm số vector nhưng làm context query dài hơn. Cần tính tổng chi phí theo tải dự kiến.

## 10. Ví dụ thực nghiệm cho ứng dụng Spring AI

Giả sử hệ thống lưu tài liệu hướng dẫn Java, Spring AI và PostgreSQL. Tập query gồm câu hỏi về khái niệm, lỗi cấu hình, ví dụ code và truy vấn tiếng Việt có chứa tên API tiếng Anh.

Nhóm phát triển thử ba cấu hình:

| Cấu hình | Chunk size | Overlap |
|---|---:|---:|
| A | 256 token | 32 token |
| B | 512 token | 64 token |
| C | 1.024 token | 128 token |

Với mỗi cấu hình:

1. Dùng cùng DocumentReader và cùng corpus.
2. Chia chunk và giữ metadata nguồn.
3. Tạo embedding bằng cùng một model và cùng cấu hình.
4. Lưu vào collection riêng.
5. Chạy cùng bộ query và cùng metric.
6. Ghi Recall@5, Precision@5, MRR, context token, số vector, dung lượng và latency.
7. Đọc lại các query thất bại để tìm nguyên nhân.

Một bảng kết quả có thể được thiết kế như sau. Các ô là nơi điền số đo thực tế, không phải kết quả giả định:

| Chỉ số | A: 256/32 | B: 512/64 | C: 1.024/128 |
|---|---:|---:|---:|
| Số vector | Đo thực tế | Đo thực tế | Đo thực tế |
| Tổng token embedding | Đo thực tế | Đo thực tế | Đo thực tế |
| Dung lượng index | Đo thực tế | Đo thực tế | Đo thực tế |
| Recall@5 | Đo thực tế | Đo thực tế | Đo thực tế |
| Precision@5 | Đo thực tế | Đo thực tế | Đo thực tế |
| MRR | Đo thực tế | Đo thực tế | Đo thực tế |
| Context token/query | Đo thực tế | Đo thực tế | Đo thực tế |
| Ingestion time | Đo thực tế | Đo thực tế | Đo thực tế |
| Search p95 | Đo thực tế | Đo thực tế | Đo thực tế |
| Cost/query | Tính theo tải | Tính theo tải | Tính theo tải |

Giả sử cấu hình A có nhiều vector hơn nhưng Recall@5 không tăng đáng kể, trong khi database và search p95 tốn kém hơn. Khi đó A có thể không đáng chọn. Nếu cấu hình C có ít vector hơn nhưng Precision@5 thấp vì chunk trộn nhiều chủ đề, cấu hình B có thể là điểm cân bằng tốt hơn.

Đây chỉ là cách diễn giải kết quả. Quyết định thực tế phải dựa trên số đo của corpus và tải production, không dựa trên giả định rằng cấu hình B luôn tốt nhất.

## 11. Áp dụng với Spring AI

Spring AI cung cấp các thành phần để tách bước đọc tài liệu, biến đổi/chia đoạn, tạo embedding và lưu trữ.

Một luồng đơn giản có thể được mô tả:

~~~java
List<Document> extractedDocuments = documentReader.read();

TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(512)
    .withMinChunkSizeChars(200)
    .withMinChunkLengthToEmbed(5)
    .withMaxNumChunks(10000)
    .withKeepSeparator(true)
    .build();

List<Document> chunks = splitter.apply(extractedDocuments);

// Ghi các chunk vào VectorStore đã cấu hình EmbeddingModel.
vectorStore.add(chunks);
~~~

Ví dụ minh họa cách đặt giới hạn chunk size bằng TokenTextSplitter. Tên phương thức, package và builder option cần đối chiếu với phiên bản Spring AI đang dùng. Không phải mọi splitter đều có tham số overlap; nếu cần overlap, hãy dùng splitter hỗ trợ overlap hoặc triển khai chiến lược chia đoạn phù hợp, sau đó kiểm tra ranh giới và metadata.

### 11.1. Ghi metadata cho mỗi chunk

Mỗi chunk nên giữ các thông tin giúp truy vết về tài liệu gốc:

~~~text
documentId = "guide-001"
source     = "spring-ai-guide.md"
section    = "VectorStore configuration"
chunkIndex = 12
chunkSize  = 512
splitter   = "token-v1"
version    = "2026-01"
~~~

Không phải mọi metadata đều cần lưu trong VectorStore. Chỉ giữ những trường phục vụ filter, citation, deduplication hoặc quản lý dữ liệu. Thông tin benchmark chi tiết có thể lưu trong hệ thống theo dõi ingestion riêng.

### 11.2. Quản lý nhiều phiên bản chunking

Khi thay chunk size hoặc splitter, nên coi đó là một phiên bản pipeline mới. Có thể tạo collection mới hoặc dùng namespace/index riêng để so sánh và chuyển đổi.

Không nên trộn các chunk được tạo theo quy tắc khác nhau vào một tập dữ liệu mà không có versioning. Nếu tài liệu cũ và mới cùng tồn tại, retrieval có thể trả về các đoạn có ranh giới và mức độ trùng lặp khác nhau.

Một quy trình an toàn:

1. Lưu cấu hình chunking hiện tại.
2. Tạo chỉ mục thử nghiệm với cấu hình mới.
3. Chạy benchmark và kiểm tra dung lượng.
4. So sánh chất lượng cùng độ trễ.
5. Chuyển traffic khi đạt tiêu chí.
6. Giữ chỉ mục cũ trong thời gian rollback.
7. Xóa chỉ mục cũ theo chính sách lưu giữ sau khi chuyển đổi hoàn tất.

## 12. Chọn chunk size theo loại tài liệu

Không nên áp dụng một kích thước duy nhất nếu corpus có nhiều loại nội dung khác nhau.

| Loại dữ liệu | Cách chia phù hợp để thử |
|---|---|
| FAQ | Mỗi câu hỏi và câu trả lời thành một đơn vị |
| Markdown kỹ thuật | Ưu tiên heading, section và code block; chia tiếp phần quá dài |
| PDF hướng dẫn | Giữ page/section metadata, chia theo đoạn và tiêu đề |
| Code | Chia theo class, method hoặc block logic |
| Log | Chia theo request, transaction, trace hoặc khoảng thời gian |
| JSON records | Mỗi object hoặc nhóm trường có ý nghĩa thành một Document |
| Bài viết dài | Chia theo heading và paragraph, sau đó giới hạn token |

Với code, việc chia giữa một method hoặc tách comment khỏi đoạn code có thể làm mất ý nghĩa. Với bảng, cần giữ header và các hàng liên quan cùng nhau. Với log, cần giữ correlation ID và timestamp để có thể truy vết.

Một hệ thống có thể dùng nhiều splitter theo loại dữ liệu. Điều quan trọng là mỗi chiến lược phải có version, được benchmark và tạo ra metadata nhất quán.

## 13. Các lỗi thường gặp khi tối ưu chunk size

### 13.1. Chọn chunk size theo cảm tính

Một con số thường dùng trong ví dụ hoặc bài viết không nhất thiết phù hợp với corpus hiện tại. Hãy dùng số liệu truy xuất và chi phí để lựa chọn.

### 13.2. Chỉ đo số vector

Số vector ít hơn không đồng nghĩa hệ thống tốt hơn. Nếu Recall giảm hoặc context chứa nhiều nội dung không liên quan, chi phí ở bước sinh có thể tăng hoặc chất lượng câu trả lời giảm.

### 13.3. Chỉ đo chất lượng retrieval

Một cấu hình có Recall cao nhưng số vector và index quá lớn có thể vượt ngân sách. Cần đưa storage, ingestion, latency và chi phí query vào cùng báo cáo.

### 13.4. Tăng overlap để chữa mọi lỗi mất ngữ cảnh

Overlap có thể giữ nội dung ở ranh giới nhưng cũng làm tăng dữ liệu trùng lặp. Nếu vấn đề nằm ở cách chia heading hoặc cấu trúc tài liệu, tăng overlap có thể không giải quyết đúng nguyên nhân.

### 13.5. Đánh giá trên chunk labels cố định

Khi thay chunk size, ranh giới và số lượng chunk thay đổi. Nếu dùng danh sách chunk liên quan được gán nhãn cho cấu hình cũ, cấu hình mới có thể bị đánh giá sai. Nên gán nhãn theo tài liệu hoặc vùng nội dung gốc rồi ánh xạ lại cho từng cấu hình.

### 13.6. Thay nhiều tham số cùng lúc

Thay chunk size, overlap, embedding model, metric và top-k cùng một lần khiến khó biết yếu tố nào tạo ra khác biệt. Hãy thay đổi có kiểm soát và lưu cấu hình từng lần chạy.

### 13.7. Không tính chi phí reindex

Khi thay chunk size, thường phải chia lại tài liệu, tạo lại embedding và ghi lại vector. Với corpus lớn, đây là chi phí đáng kể. Hãy tính thời gian, tài nguyên và khả năng rollback trước khi thay đổi production.

## 14. Quy trình chọn cấu hình đưa vào production

Có thể áp dụng quy trình sau:

1. **Xác định ngưỡng bắt buộc:** chất lượng retrieval tối thiểu, p95 tối đa, dung lượng và ngân sách.
2. **Chọn baseline:** ghi lại chunk size, overlap, splitter, embedding model, metric và top-k hiện tại.
3. **Tạo tập đánh giá:** corpus cố định, query đại diện và relevance judgments theo vùng nội dung.
4. **Thử một số cấu hình:** thay chunk size trước, sau đó tinh chỉnh overlap.
5. **Đo đồng thời:** retrieval metrics, số vector, tổng token embedding, dung lượng index, ingestion throughput, search latency và context token.
6. **Phân tích lỗi:** xem các query thất bại và phân loại nguyên nhân.
7. **Chọn phương án cân bằng:** đáp ứng ngưỡng chất lượng và vận hành với tổng chi phí phù hợp.
8. **Triển khai chỉ mục mới:** tạo song song, kiểm thử, chuyển traffic và giữ phương án rollback.
9. **Theo dõi sau triển khai:** đo chất lượng, độ trễ, chi phí và mức độ trùng lặp theo thời gian.

Nếu hai cấu hình có chất lượng gần tương đương, nên ưu tiên cấu hình có chi phí và độ phức tạp vận hành thấp hơn. Nếu một cấu hình đắt hơn nhưng cải thiện đáng kể khả năng tìm thấy bằng chứng quan trọng, cần xem giá trị cải thiện đó có xứng đáng với ngân sách hay không.

## 15. Checklist đánh giá chunk size

- [ ] Đã xác định tokenizer và giới hạn input của embedding model.
- [ ] Đã đo tổng token corpus sau extraction và preprocessing.
- [ ] Đã thử nhiều chunk size có khoảng cách đủ rõ.
- [ ] Đã thử overlap ở mức phù hợp và đo lượng token lặp.
- [ ] Đã giữ các yếu tố khác cố định trong benchmark.
- [ ] Query và relevance judgments đại diện cho nhu cầu thật.
- [ ] Nhãn liên quan được gắn theo tài liệu/vùng nội dung để so sánh được giữa các cách chia.
- [ ] Đã đo Recall@k, Precision@k, MRR hoặc nDCG.
- [ ] Đã kiểm tra context precision, context recall và độ trùng lặp.
- [ ] Đã đo số vector, dung lượng bảng và index.
- [ ] Đã đo token embedding, số request, retry và chi phí ingest.
- [ ] Đã đo ingestion throughput và search latency p50/p95/p99.
- [ ] Đã tính chi phí query-time và context assembly.
- [ ] Đã giữ metadata nguồn và version của splitter.
- [ ] Đã đánh giá chi phí reindex và phương án rollback.

## 16. Ghi nhớ

- Chunk size quyết định độ lớn của đơn vị được embedding và truy xuất; không có một giá trị tối ưu cho mọi corpus.
- Chunk nhỏ có thể làm nội dung tập trung và truy xuất chính xác hơn, nhưng tăng số vector, metadata và index.
- Chunk lớn có thể giữ ngữ cảnh rộng và giảm số vector, nhưng dễ trộn nhiều chủ đề và làm context dài.
- Overlap giữ ngữ cảnh ở ranh giới nhưng làm tăng token lặp, số vector và kết quả gần trùng nhau.
- Số vector có thể ước lượng từ tổng token, chunk size và overlap; dung lượng vector thô phụ thuộc thêm dimension và kiểu số.
- Chi phí embedding theo token chủ yếu phụ thuộc tổng token được gửi, trong đó overlap và prefix làm tăng khối lượng; số vector còn ảnh hưởng đến request overhead và chi phí database.
- Đánh giá chất lượng bằng tập query có nhãn, đồng thời đo Recall@k, Precision@k, MRR/nDCG và chất lượng context.
- Khi so sánh, giữ cố định model, corpus, preprocessing, metric, filter và điều kiện tải.
- Trong Spring AI, dùng splitter phù hợp như TokenTextSplitter, giữ metadata nguồn và version cấu hình chunking.
- Chọn cấu hình dựa trên chất lượng retrieval, số vector, dung lượng, chi phí, độ trễ và khả năng vận hành; benchmark trên dữ liệu thực trước khi áp dụng production.

