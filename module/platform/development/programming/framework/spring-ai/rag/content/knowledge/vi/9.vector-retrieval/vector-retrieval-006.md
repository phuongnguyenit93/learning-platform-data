# Lọc metadata bằng biểu thức chuỗi hoặc Filter.Expression

Trong ứng dụng Retrieval-Augmented Generation (RAG), tìm kiếm vector giúp tìm các đoạn nội dung gần với câu hỏi về mặt ngữ nghĩa. Tuy nhiên, mức độ gần nhau không quyết định người dùng có được phép đọc tài liệu hay tài liệu còn hiệu lực hay không. Một câu hỏi có thể khớp với tài liệu của tenant khác, tài liệu mật hoặc phiên bản đã bị thay thế. Vì vậy, truy xuất cần kết hợp tìm kiếm vector với điều kiện lọc metadata.

Spring AI cho phép biểu diễn điều kiện lọc bằng chuỗi biểu thức hoặc bằng cấu trúc `Filter.Expression`. Hai cách này mô tả cùng một ý tưởng: chọn các `Document` thỏa điều kiện trên metadata trước khi trả kết quả truy xuất. Biết cách chọn và kết hợp hai hình thức giúp ứng dụng viết filter dễ đọc, giữ kiểu dữ liệu đúng và áp dụng chính sách truy cập nhất quán.

## 1. Metadata filter giải quyết vấn đề gì?

Một vector store thường lưu vector, nội dung hoặc tham chiếu nội dung và metadata của từng `Document`. Metadata là các thuộc tính mô tả chunk hoặc tài liệu, ví dụ:

| Metadata | Ví dụ | Mục đích lọc |
|---|---|---|
| `tenantId` | `tenant-a` | Cách ly dữ liệu giữa các tổ chức |
| `status` | `PUBLISHED` | Chỉ lấy tài liệu đã được công bố |
| `classification` | `INTERNAL` | Giới hạn theo mức phân loại dữ liệu |
| `language` | `vi` | Giới hạn ngôn ngữ nội dung |
| `documentType` | `POLICY` | Chọn loại tài liệu phù hợp |
| `sourceVersion` | `v5` | Chỉ lấy phiên bản có hiệu lực |
| `effectiveAt` | timestamp | Lọc tài liệu theo thời gian hiệu lực |
| `departmentId` | `dept-12` | Giới hạn phạm vi phòng ban |

Ví dụ, kho vector chứa chính sách nhân sự, hướng dẫn kỹ thuật và tài liệu của nhiều tenant. Một câu hỏi “Quy định nghỉ phép thế nào?” có thể gần với nhiều đoạn. Filter có thể giới hạn tìm kiếm trong tenant hiện tại, chỉ lấy tài liệu đã công bố và thuộc phạm vi người dùng được đọc.

Nếu không lọc metadata, vector search có thể trả về đoạn có điểm tương đồng cao nhưng sai tenant, sai trạng thái hoặc sai phạm vi quyền. Lọc sau khi kết quả đã được trả về ứng dụng cũng có thể làm rò rỉ nội dung qua log, cache, trace hoặc bước xử lý trung gian. Với điều kiện bảo mật, filter cần được áp dụng ở tầng truy xuất trước khi nội dung được đưa vào prompt.

## 2. Vị trí của filter trong Spring AI

Trong Spring AI, `SearchRequest` mô tả yêu cầu tìm kiếm như câu hỏi, số lượng kết quả, ngưỡng tương đồng và biểu thức lọc. `VectorStore` nhận yêu cầu đó và thực hiện truy xuất theo khả năng của adapter.

Luồng cơ bản:

```mermaid
flowchart TD
    A[Câu hỏi người dùng] --> B[Xác thực danh tính]
    B --> C[Xác định tenant và phạm vi quyền]
    C --> D[Tạo SearchRequest]
    D --> E[Vector search kèm metadata filter]
    F[(Vector store)] --> E
    E --> G[Document đã lọc]
    G --> H[Chọn ngữ cảnh và gắn citations]
    H --> I[LLM tạo câu trả lời]
```

Filter là điều kiện cho tập dữ liệu được tìm kiếm. Nó thường được thực thi tại vector store hoặc backend tìm kiếm mà adapter kết nối. Cách thực thi, kiểu dữ liệu được hỗ trợ, toán tử và khả năng kết hợp filter với vector search phụ thuộc vào vector store cụ thể.

## 3. Biểu thức lọc dạng chuỗi

Biểu thức chuỗi (string filter expression) mô tả điều kiện bằng cú pháp ngắn gọn. Ví dụ:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .filterExpression("tenantId == 'tenant-a' && status == 'PUBLISHED'")
    .build();

List<Document> matches = vectorStore.similaritySearch(request);
```

Biểu thức trên yêu cầu kết quả thuộc `tenant-a` và có trạng thái `PUBLISHED`. Các toán tử thường gặp trong cú pháp filter của Spring AI gồm:

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| `==` | Bằng | `status == 'PUBLISHED'` |
| `!=` | Khác | `status != 'ARCHIVED'` |
| `>` | Lớn hơn | `priority > 2` |
| `>=` | Lớn hơn hoặc bằng | `revision >= 3` |
| `<` | Nhỏ hơn | `score < 0.8` |
| `<=` | Nhỏ hơn hoặc bằng | `year <= 2026` |
| `&&` | AND, cả hai điều kiện đúng | `status == 'PUBLISHED' && language == 'vi'` |
| `||` | OR, ít nhất một điều kiện đúng | `language == 'vi' || language == 'en'` |
| `!` | NOT, phủ định điều kiện | `!(status == 'ARCHIVED')` |

Có thể dùng dấu ngoặc để thể hiện nhóm điều kiện. Ví dụ:

```text
tenantId == 'tenant-a' && status == 'PUBLISHED' &&
(language == 'vi' || language == 'en')
```

Đọc biểu thức theo thứ tự: tài liệu phải thuộc tenant hiện tại, đã công bố và có ngôn ngữ tiếng Việt hoặc tiếng Anh. Dấu ngoặc giúp tránh hiểu sai khi kết hợp `&&` và `||`.

### Khi nào chuỗi biểu thức phù hợp?

Chuỗi phù hợp khi điều kiện cố định, ngắn và được định nghĩa trong cấu hình hoặc mã nguồn. Nó dễ đọc trong ví dụ, cấu hình thử nghiệm và các truy vấn đơn giản. Tuy nhiên, khi giá trị đến từ người dùng hoặc được ghép động từ nhiều chính sách, nối chuỗi trực tiếp dễ tạo lỗi cú pháp và có thể mở ra nguy cơ filter injection.

Không ghép dữ liệu không tin cậy trực tiếp vào biểu thức:

```java
// Không nên: userInput có thể làm thay đổi cấu trúc biểu thức.
String filter = "tenantId == '" + userInput + "'";
```

Nếu bắt buộc tạo chuỗi động, cần dùng cơ chế escape literal được hỗ trợ và xác thực kiểu/giá trị theo schema. Khi filter phụ thuộc vào tenant, role hoặc quyền người dùng, nên ưu tiên cấu trúc biểu thức được xây dựng từ giá trị đã xác minh ở phía server.

## 4. Dùng Filter.Expression

`Filter.Expression` biểu diễn điều kiện dưới dạng cấu trúc thay vì một đoạn text. `FilterExpressionBuilder` của Spring AI giúp tạo biểu thức bằng các phương thức có kiểu dữ liệu rõ ràng.

Ví dụ dùng tenant và trạng thái tài liệu lấy từ ngữ cảnh đã xác thực:

```java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

Filter.Expression accessFilter = new FilterExpressionBuilder()
    .eq("tenantId", authenticatedUser.tenantId())
    .and()
    .eq("status", "PUBLISHED")
    .build();

SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .filterExpression(accessFilter)
    .build();

List<Document> matches = vectorStore.similaritySearch(request);
```

Trong ví dụ, `authenticatedUser.tenantId()` phải được lấy từ danh tính đã xác minh hoặc từ một policy service đáng tin cậy. Không lấy tenant ID tùy ý trong request rồi dùng nó làm điều kiện phân quyền. Filter được tạo từ các trường và giá trị đã được kiểm soát trước khi gửi tới `VectorStore`.

### Kết hợp nhiều điều kiện

Có thể nối các điều kiện để thể hiện quy tắc truy xuất rõ ràng. Ví dụ, chỉ lấy tài liệu đã công bố, thuộc tenant hiện tại và có ngôn ngữ được hỗ trợ:

```java
Filter.Expression expression = new FilterExpressionBuilder()
    .eq("tenantId", userContext.tenantId())
    .and()
    .eq("status", "PUBLISHED")
    .and()
    .eq("isActive", true)
    .build();
```

Đoạn mã minh họa DSL thường dùng trong Spring AI 1.x. Kiểm tra chữ ký builder và khả năng của adapter trong phiên bản dự án, vì API và mức hỗ trợ filter có thể thay đổi theo release train. Nếu một toán tử hoặc kiểu giá trị không được vector store hỗ trợ, adapter có thể từ chối truy vấn hoặc chuyển đổi theo quy tắc riêng.

### Điều kiện OR có nhóm

Giả sử người dùng được phép đọc tài liệu của phòng ban mình hoặc tài liệu được chia sẻ công khai trong nội bộ. Điều kiện logic là:

```text
tenantId == 'tenant-a' &&
(departmentId == 'dept-12' || visibility == 'INTERNAL_SHARED')
```

Với `Filter.Expression`, có thể xây dựng các nhánh AND/OR theo API builder của phiên bản đang dùng. Khi cần minh họa logic trước khi chuyển sang DSL, biểu thức chuỗi phía trên thể hiện rõ nhóm điều kiện. Điều quan trọng là điều kiện tenant phải nằm ngoài nhóm OR. Nếu đặt `tenantId` trong một nhánh OR sai cách, nhánh còn lại có thể vô tình cho phép truy cập tài liệu thuộc tenant khác. Hãy viết integration test cho biểu thức đã tạo thay vì chỉ dựa vào việc nó parse thành công.

## 5. So sánh hai cách biểu diễn

| Tiêu chí | Chuỗi biểu thức | `Filter.Expression` |
|---|---|---|
| Cách viết | Một chuỗi theo grammar | Cây biểu thức được xây bằng API |
| Dễ đọc | Gọn với điều kiện ngắn | Rõ cấu trúc khi điều kiện phức tạp |
| Giá trị động | Cần escape và validate cẩn thận | Truyền giá trị trực tiếp với kiểu dữ liệu |
| Kiểm soát cú pháp | Lỗi thường phát hiện khi parse lúc chạy | Builder giúp tránh một số lỗi ghép chuỗi |
| Tái sử dụng | Có thể lưu template, nhưng dễ nối chuỗi | Có thể tạo helper và compose biểu thức |
| Phù hợp | Filter tĩnh, đơn giản | Filter theo tenant, role, quyền và nghiệp vụ |

Hai cách không làm thay đổi nguyên tắc thực thi. Cả hai cuối cùng đều mô tả điều kiện filter để `VectorStore` áp dụng. `Filter.Expression` không tự xác thực người dùng và không thay thế authorization service; nó chỉ biểu diễn điều kiện đã được ứng dụng quyết định.

## 6. Kết hợp filter với chính sách truy cập

Trong RAG đa tenant, filter bảo mật phải do server tạo. Một request có thể mang các lựa chọn tìm kiếm do người dùng yêu cầu, chẳng hạn ngôn ngữ hoặc loại tài liệu. Các lựa chọn đó cần được kết hợp với điều kiện bắt buộc của hệ thống.

Ví dụ, người dùng chọn tìm trong tài liệu tiếng Việt và loại `POLICY`. Server vẫn phải áp dụng tenant, trạng thái công bố và phạm vi quyền:

```java
Filter.Expression combinedFilter = new FilterExpressionBuilder()
    .eq("tenantId", userContext.tenantId())
    .and()
    .eq("status", "PUBLISHED")
    .and()
    .eq("accessScope", "EMPLOYEE")
    .and()
    .eq("language", validatedLanguage)
    .and()
    .eq("documentType", validatedDocumentType)
    .build();

SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(10)
    .filterExpression(combinedFilter)
    .build();
```

Đây là ví dụ về cách ghép điều kiện bắt buộc và lựa chọn đã được validate. Trong hệ thống có role hoặc quyền theo từng tài liệu, `accessScope == 'EMPLOYEE'` có thể chưa đủ; cần chuyển quyền thực tế thành điều kiện filter phù hợp với schema và khả năng của backend. Nếu quyền quá phức tạp để biểu diễn trong metadata filter, cần một lớp truy xuất có kiểm soát và kiểm tra quyền trước khi nội dung đi vào prompt.

### Quy tắc fail closed

Nếu không xác định được tenant, role hoặc phạm vi quyền, truy vấn phải bị từ chối hoặc trả về tập rỗng theo chính sách. Không bỏ filter rồi chạy tìm kiếm rộng để “cố trả lời”. Tương tự, nếu tài liệu thiếu metadata quyền bắt buộc, không nên mặc định rằng tài liệu đó được phép truy cập.

Không cho phép client gửi một biểu thức filter hoàn chỉnh rồi chuyển nguyên văn tới vector store. Người dùng có thể thử xóa điều kiện tenant, dùng `OR` để mở rộng phạm vi hoặc truy cập trường metadata nội bộ. Hãy nhận các lựa chọn ở mức nghiệp vụ, validate chúng, rồi server tự xây biểu thức cuối cùng.

## 7. Kiểu dữ liệu và quy tắc metadata

Filter chỉ đáng tin cậy khi kiểu dữ liệu trong metadata được lưu nhất quán. Ví dụ:

- `tenantId`, `status`, `language` thường là chuỗi.
- `isActive` nên là boolean, không trộn `true`, `"true"` và `1`.
- `priority`, `revision`, `pageNumber` nên là số nếu cần so sánh lớn/nhỏ.
- Thời điểm hiệu lực nên lưu theo một quy ước thống nhất, chẳng hạn epoch milliseconds dạng số hoặc ISO-8601 chuẩn hóa nếu backend hỗ trợ so sánh chuỗi theo đúng mong muốn.
- Các thuộc tính nhiều giá trị như danh sách nhóm được phép cần được lưu theo định dạng mà adapter hỗ trợ lọc.

Không so sánh ngày ở dạng chuỗi tùy ý như `dd/MM/yyyy`, vì thứ tự từ điển không phản ánh thứ tự thời gian. Nếu dùng timestamp số, phải thống nhất đơn vị giữa lúc nạp và lúc truy vấn.

Tên metadata là một phần của hợp đồng dữ liệu. `tenantId` và `tenant_id` là hai key khác nhau; khác biệt chữ hoa/thường cũng có thể ảnh hưởng. Hãy định nghĩa schema metadata dùng chung giữa ingestion và retrieval, kiểm tra trường bắt buộc trước khi ghi vector và có kế hoạch backfill khi đổi tên hoặc đổi kiểu trường.

## 8. Filter theo thời gian và phiên bản tài liệu

Một tài liệu có thể đã được thay thế nhưng vector cũ vẫn tồn tại. Nếu chỉ lọc theo `sourceId`, truy xuất có thể lấy nhiều phiên bản cùng lúc. Có thể lưu trạng thái và thời điểm hiệu lực để chỉ lấy phiên bản hiện hành.

Nếu cần lọc theo thời gian, có thể lưu `effectiveAt` và `expiresAt` dưới dạng epoch milliseconds rồi dùng các phép so sánh số như `effectiveAt <= now` và `expiresAt > now`, nếu adapter hỗ trợ kiểu và toán tử đó. Khi dữ liệu có giá trị hết hạn tùy chọn, cần kiểm tra cách backend xử lý trường null. Trong nhiều hệ thống, cách đơn giản hơn là cập nhật `status` hoặc `isCurrent` trong quá trình publish và chỉ lọc theo trạng thái đó. Không giả định mọi vector store hỗ trợ phép so sánh null giống nhau.

Khi một phiên bản mới được công bố, cần vô hiệu hóa hoặc xóa vector phiên bản cũ theo chính sách. Filter theo phiên bản là lớp bảo vệ bổ sung, không thay thế quy trình cập nhật và xóa dữ liệu nguồn.

## 9. Khả năng hỗ trợ của vector store adapter

Spring AI cung cấp abstraction chung, nhưng không bảo đảm mọi vector store hỗ trợ mọi biểu thức với cùng ngữ nghĩa. Adapter có thể khác nhau về:

- Danh sách toán tử được hỗ trợ.
- Kiểu metadata được phép lọc.
- Cách xử lý mảng, null, timestamp và giá trị lồng nhau.
- Quy tắc escape chuỗi và phân biệt hoa/thường.
- Cách kết hợp metadata filter với approximate nearest neighbor search.
- Khả năng sử dụng index phụ cho metadata và hiệu năng khi filter có độ chọn lọc thấp.

Vì vậy, cần kiểm tra tài liệu của adapter và chạy integration test trên đúng vector store đang triển khai. Một biểu thức có thể hợp lệ theo abstraction nhưng không được backend hỗ trợ hoặc được chuyển đổi với giới hạn nhất định.

Đặc biệt, cần đo hiệu năng khi filter có độ chọn lọc khác nhau. Filter tenant có thể loại phần lớn dữ liệu và giúp tìm kiếm hiệu quả; filter `status == 'PUBLISHED'` có thể khớp với hầu hết bản ghi nên lợi ích về hiệu năng ít hơn. Index metadata, partition hoặc collection theo tenant có thể cần thiết khi quy mô lớn, tùy backend.

## 10. Kiểm thử filter

Nên kiểm thử logic biểu thức và hành vi thực tế của adapter. Một bộ dữ liệu mẫu có thể gồm:

| Document | tenantId | status | language | classification |
|---|---|---|---|---|
| D1 | `tenant-a` | `PUBLISHED` | `vi` | `INTERNAL` |
| D2 | `tenant-a` | `DRAFT` | `vi` | `INTERNAL` |
| D3 | `tenant-b` | `PUBLISHED` | `vi` | `INTERNAL` |
| D4 | `tenant-a` | `PUBLISHED` | `en` | `PUBLIC` |

Với truy vấn của người dùng thuộc `tenant-a`, filter tenant và trạng thái công bố không được trả D2 hoặc D3. Nếu có thêm điều kiện ngôn ngữ `vi`, D4 cũng không được xuất hiện.

Các trường hợp cần kiểm thử:

1. AND và OR có ngoặc tạo ra đúng tập kết quả.
2. Chuỗi chứa dấu nháy hoặc ký tự đặc biệt không thể thay đổi cấu trúc filter.
3. Giá trị số được so sánh như số, không phải chuỗi.
4. Metadata thiếu hoặc null được xử lý theo chính sách đã định.
5. Người dùng không có tenant hoặc role hợp lệ bị từ chối.
6. Filter không cho phép truy cập chéo tenant dù người dùng thay đổi query parameters.
7. Adapter xử lý đúng toán tử và kiểu metadata được ứng dụng sử dụng.
8. Filter kết hợp với `topK` và similarity threshold cho kết quả, độ trễ đúng mong đợi.
9. Cập nhật trạng thái hoặc phiên bản tài liệu khiến kết quả cũ không còn được truy xuất.

Không chỉ kiểm tra rằng câu lệnh không ném exception. Hãy xác minh danh sách `Document.id` và metadata trả về đúng tập mong đợi, đặc biệt với các test bảo mật.

## 11. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Không có kết quả dù vector search không filter có kết quả | Key metadata sai, kiểu dữ liệu không khớp hoặc điều kiện quá chặt | Kiểm tra metadata thực tế và nới điều kiện nghiệp vụ có kiểm soát |
| Filter string parse thất bại | Sai toán tử, dấu nháy hoặc dấu ngoặc | Kiểm tra grammar và dùng `Filter.Expression` cho điều kiện động |
| Kết quả có tài liệu tenant khác | Filter quyền bị thiếu hoặc ghép OR sai nhóm | Tạo mandatory access filter phía server và kiểm thử isolation |
| So sánh số cho kết quả sai | Metadata lưu số dưới dạng chuỗi | Chuẩn hóa kiểu khi ingestion và backfill dữ liệu cũ |
| Adapter từ chối một toán tử | Backend không hỗ trợ toán tử/kiểu đó | Đối chiếu khả năng adapter và thay cách biểu diễn phù hợp |
| Filter chậm khi dữ liệu lớn | Metadata không có index hoặc điều kiện chọn lọc thấp | Đo query plan/backend metrics, tối ưu index hoặc partition |
| Dữ liệu cũ vẫn xuất hiện | Chunk cũ chưa xóa hoặc metadata trạng thái chưa cập nhật | Sửa vòng đời index và cập nhật/xóa vector theo version |
| Người dùng tự mở rộng phạm vi tìm kiếm | Client được phép gửi filter tự do | Nhận lựa chọn nghiệp vụ, server xây biểu thức cuối cùng |

## 12. Quy trình áp dụng trong ứng dụng Spring AI

1. Xác định metadata schema trong ingestion: key, kiểu dữ liệu, giá trị hợp lệ và trường bắt buộc.
2. Phân loại trường nào phục vụ tìm kiếm, trường nào phục vụ quyền truy cập và trường nào dùng để dẫn nguồn.
3. Lấy tenant, role và quyền từ danh tính đã xác thực hoặc policy service.
4. Chuyển lựa chọn tìm kiếm của người dùng thành giá trị đã validate.
5. Tạo mandatory access filter ở server, sau đó kết hợp với các điều kiện nghiệp vụ.
6. Dùng string expression cho điều kiện tĩnh, đơn giản; dùng `Filter.Expression` khi cần tạo biểu thức động, có kiểu và có nhóm logic.
7. Đưa filter vào `SearchRequest` và gọi `VectorStore.similaritySearch`.
8. Kiểm tra kết quả, giữ metadata nguồn để tạo citations và không đưa tài liệu ngoài phạm vi vào prompt.
9. Chạy integration test trên vector store thực tế, bao gồm test quyền chéo tenant và test kiểu dữ liệu.
10. Theo dõi độ trễ, số kết quả sau filter, lỗi parse và các truy vấn bị từ chối.

Biểu thức chuỗi giúp viết nhanh những điều kiện cố định. `Filter.Expression` giúp xây dựng filter động từ dữ liệu có kiểu và kết hợp các nhánh logic rõ ràng hơn. Dù dùng cách nào, ứng dụng vẫn phải tạo điều kiện phân quyền từ nguồn đáng tin cậy, kiểm tra khả năng của vector store adapter và xác minh rằng chỉ những `Document` hợp lệ mới được đưa vào ngữ cảnh RAG.
