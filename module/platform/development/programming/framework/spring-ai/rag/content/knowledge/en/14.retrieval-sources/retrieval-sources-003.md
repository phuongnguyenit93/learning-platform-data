# Bộ lọc của retriever so với bộ lọc truyền theo từng yêu cầu

Trong ứng dụng **SPRING_AI_RAG**, retriever tìm các đoạn tài liệu phù hợp với câu hỏi từ vector store hoặc nguồn tìm kiếm khác. Ngoài nội dung truy vấn, hệ thống thường cần giới hạn tập tài liệu theo trạng thái xuất bản, loại tài liệu, tenant, sản phẩm, phiên bản hoặc quyền của người dùng. Những điều kiện này được biểu diễn bằng metadata filter.

Spring AI cho phép cấu hình filter ở thành phần retriever hoặc cung cấp filter theo từng lời gọi advisor, tùy API được sử dụng. Hai cách có vòng đời và mục đích khác nhau. Filter cấu hình tại retriever phù hợp với điều kiện ổn định của một pipeline. Filter truyền theo request phù hợp với phạm vi thay đổi theo người dùng hoặc yêu cầu hiện tại.

Điểm quan trọng là phải biết filter nào là điều kiện bắt buộc, filter nào là lựa chọn nghiệp vụ, cách chúng được kết hợp và thời điểm chúng được áp dụng. Nếu nhầm lẫn, ứng dụng có thể truy xuất thiếu dữ liệu, trộn dữ liệu giữa tenant hoặc vô tình bỏ điều kiện bảo mật khi một request cung cấp filter mới.

## 1. Filter trong retrieval giải quyết vấn đề gì?

Vector search xếp hạng các đoạn theo mức tương đồng giữa embedding của câu hỏi và embedding của tài liệu. Tuy nhiên, độ tương đồng không thể xác định một tài liệu có thuộc phạm vi được phép sử dụng hay không.

Ví dụ, hai tổ chức có thể có tài liệu cùng tên “Hướng dẫn tích hợp thanh toán”. Nội dung gần như giống nhau, nhưng người dùng của tổ chức A chỉ được đọc tài liệu của A. Tương tự, một chính sách cũ có thể gần với câu hỏi hơn chính sách hiện hành, hoặc một tài liệu nội bộ có thể liên quan nhưng không được phép hiển thị cho vai trò hiện tại.

Metadata filter bổ sung các điều kiện có cấu trúc vào truy vấn:

- Chỉ lấy tài liệu có trạng thái `published` hoặc `active`.
- Chỉ lấy dữ liệu thuộc tenant của danh tính đã xác thực.
- Giới hạn theo loại tài liệu, sản phẩm, môi trường hoặc ngôn ngữ.
- Chỉ lấy phiên bản và khoảng hiệu lực phù hợp.
- Giới hạn theo nhóm quyền hoặc phân loại dữ liệu.

Filter thường là điều kiện chính xác trên metadata, còn câu hỏi tự nhiên được dùng để tìm kiếm ngữ nghĩa. Ví dụ, câu hỏi “Cách xử lý webhook khi chữ ký không hợp lệ?” được embedding để tìm nội dung gần nghĩa; filter có thể giới hạn tài liệu trong tenant hiện tại và loại `technical`.

Không dùng filter thay cho câu hỏi ngữ nghĩa, và cũng không dùng similarity score thay cho kiểm tra quyền truy cập.

## 2. Phân biệt filter cấu hình tại retriever và filter theo request

Hai cách khác nhau chủ yếu ở nơi định nghĩa, thời điểm quyết định và phạm vi áp dụng.

| Tiêu chí | Filter cấu hình tại retriever | Filter truyền theo request |
|---|---|---|
| Nơi khai báo | Khi tạo retriever hoặc cấu hình advisor | Khi gọi advisor hoặc thực hiện retrieval |
| Vòng đời | Theo vòng đời bean/pipeline | Theo một request cụ thể |
| Giá trị | Thường ổn định giữa các request | Có thể thay đổi theo người dùng hoặc màn hình |
| Người quyết định | Nhà phát triển/cấu hình ứng dụng | Lớp xử lý request sau khi xác thực và kiểm tra |
| Trường hợp phù hợp | Chỉ tài liệu đã xuất bản, loại nguồn cố định, ngôn ngữ mặc định | Tenant, quyền, sản phẩm đang chọn, phạm vi tìm kiếm của request |
| Rủi ro chính | Cấu hình quá hẹp hoặc không được cập nhật khi chính sách thay đổi | Tin giá trị do client gửi, ghi đè mất điều kiện bắt buộc hoặc rò rỉ trạng thái giữa request |

Có thể hình dung:

- **Retriever filter** trả lời: “Pipeline này luôn được phép tìm trong tập dữ liệu nào?”
- **Request filter** trả lời: “Trong tập dữ liệu mà pipeline được phép dùng, yêu cầu hiện tại được tìm ở phạm vi nào?”

Trong thực tế, ứng dụng thường cần cả hai. Ví dụ, mọi truy vấn chỉ được tìm tài liệu đã xuất bản; mỗi request còn bị giới hạn theo tenant và category cụ thể.

Không nên giả định filter request tự động được nối với filter cấu hình. Một API có thể dùng filter request để thay thế filter mặc định. Cần kiểm tra hành vi của phiên bản Spring AI và adapter vector store, sau đó chủ động tạo biểu thức cuối cùng có chứa mọi điều kiện bắt buộc.

## 3. Filter cấu hình tại retriever

Filter ở retriever phù hợp với điều kiện ổn định của pipeline, chẳng hạn chỉ dùng tài liệu đã xuất bản hoặc chỉ truy xuất một loại nguồn trong một chức năng riêng.

Với Spring AI, `VectorStoreDocumentRetriever` là một thành phần retrieval trong mô hình Retrieval Augmentation. Có thể cấu hình vector store, top-k, similarity threshold và filter expression khi tạo retriever.

Ví dụ minh họa:

```java
Filter.Expression publishedOnly =
        new FilterExpressionBuilder()
                .eq("status", "published")
                .build();

DocumentRetriever retriever =
        VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .topK(8)
                .similarityThreshold(0.72)
                .filterExpression(publishedOnly)
                .build();
```

Retriever này chỉ tìm trong các tài liệu có metadata `status` bằng `published`, nếu vector store adapter hỗ trợ biểu thức đó. Điều kiện được gắn với retriever đã tạo nên phù hợp cho một pipeline có phạm vi cố định.

Có thể kết hợp thêm các điều kiện ổn định, ví dụ:

```text
status == 'published' && source_type == 'knowledge-base'
```

Cần dùng đúng tên trường, kiểu dữ liệu và cú pháp mà vector store hỗ trợ. Một số adapter có thể hỗ trợ ít toán tử hoặc kiểu metadata hơn các adapter khác.

### 3.1. Khi nào nên dùng filter cấu hình?

Dùng filter ở retriever khi điều kiện có cùng ý nghĩa cho mọi request trong pipeline:

- Một pipeline chỉ đọc knowledge base đã xuất bản.
- Một chức năng chỉ tìm tài liệu hướng dẫn kỹ thuật.
- Một môi trường chỉ truy xuất tập dữ liệu thử nghiệm.
- Một retriever chuyên cho tài liệu tiếng Việt.
- Một quy trình chỉ sử dụng tài liệu đã qua phê duyệt.

Nếu điều kiện phụ thuộc tenant hoặc quyền của người dùng hiện tại, không nên gắn giá trị của một người dùng vào retriever dùng chung. Bean Spring thường được tái sử dụng đồng thời giữa nhiều request; filter gắn cố định theo người dùng đầu tiên có thể làm request khác nhận sai phạm vi.

### 3.2. Lợi ích và giới hạn

Filter cấu hình tại retriever có ưu điểm là dễ đọc, dễ kiểm thử và giúp giữ các quy tắc chung tại một nơi. Nhà phát triển có thể nhìn cấu hình pipeline để biết tập tài liệu nào được tìm.

Giới hạn của nó là không linh hoạt với điều kiện thay đổi theo request. Nếu phải tạo một retriever mới cho mỗi tenant hoặc mỗi người dùng, số lượng cấu hình và bean có thể tăng, đồng thời khó quản lý vòng đời. Cũng không nên thay đổi filter của một retriever singleton bằng cách sửa trạng thái dùng chung trong lúc request đang chạy.

## 4. Filter truyền theo từng request

Request filter phù hợp khi cùng một advisor phục vụ nhiều người dùng hoặc nhiều màn hình, nhưng mỗi yêu cầu cần phạm vi tìm kiếm riêng.

Một số ví dụ:

- Tenant A và tenant B dùng chung một `ChatClient`, nhưng chỉ được truy xuất tài liệu thuộc tenant của mình.
- Người dùng chọn category “policy” hoặc “technical” trong giao diện.
- Một yêu cầu cần tìm tài liệu của sản phẩm đang được chọn.
- Một truy vấn yêu cầu phiên bản hiện hành hoặc tài liệu có hiệu lực tại một ngày cụ thể.
- Quyền đọc tài liệu thay đổi theo nhóm và vai trò của người dùng đã xác thực.

Với `QuestionAnswerAdvisor`, Spring AI có cơ chế truyền filter expression qua tham số advisor trong lời gọi `ChatClient` ở các phiên bản hỗ trợ. Hằng `QuestionAnswerAdvisor.FILTER_EXPRESSION` xác định tên tham số mà advisor sử dụng.

Ví dụ cấu hình advisor với các tham số tìm kiếm chung:

```java
QuestionAnswerAdvisor questionAnswerAdvisor =
        QuestionAnswerAdvisor.builder(vectorStore)
                .searchRequest(SearchRequest.builder()
                        .topK(8)
                        .similarityThreshold(0.72)
                        .build())
                .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(questionAnswerAdvisor)
        .build();
```

Ở từng request, ứng dụng xây filter từ ngữ cảnh đã xác thực và truyền cho advisor:

```java
String tenantId = authenticatedUser.requireTenantId();
String category = categoryPolicy.validate(requestedCategory);

String filterExpression =
        "tenant_id == '" + tenantId + "'"
        + " && status == 'published'"
        + " && category == '" + category + "'";

String answer = chatClient.prompt()
        .advisors(advisorSpec -> advisorSpec.param(
                QuestionAnswerAdvisor.FILTER_EXPRESSION,
                filterExpression))
        .user(question)
        .call()
        .content();
```

Ví dụ minh họa cách truyền tham số request-scoped cho `QuestionAnswerAdvisor`. Cú pháp filter, kiểu giá trị tham số và khả năng override `SearchRequest` mặc định cần được xác minh theo phiên bản Spring AI và vector store đang sử dụng.

Trong ví dụ này, `tenantId` phải đến từ principal hoặc security context phía server, không lấy trực tiếp từ request body. `category` phải được kiểm tra bằng enum hoặc allowlist. Điều kiện `status` là chính sách chung và vẫn được đưa vào biểu thức cuối cùng.

### 4.1. Không để filter của request làm mất điều kiện bắt buộc

Giả sử cấu hình mặc định có filter:

```text
status == 'published'
```

Request gửi filter:

```text
tenant_id == 'tenant-a'
```

Nếu API thay thế filter mặc định bằng filter request, điều kiện `status == 'published'` sẽ bị mất. Khi đó, tài liệu draft hoặc chưa được duyệt có thể xuất hiện trong kết quả.

Cách an toàn là xây dựng biểu thức cuối cùng có đủ các điều kiện:

```text
status == 'published' && tenant_id == 'tenant-a'
```

Không dựa vào giả định rằng framework tự merge hai filter. Kiểm tra precedence trong tài liệu API hoặc mã nguồn đúng phiên bản, và viết kiểm thử xác nhận biểu thức thực sự được gửi đến vector store.

## 5. Kết hợp điều kiện bắt buộc và điều kiện tùy chọn

Nên phân loại filter thành các nhóm trước khi xây dựng biểu thức.

| Nhóm | Ví dụ | Quy tắc |
|---|---|---|
| Bảo mật bắt buộc | tenant, quyền đọc, vùng dữ liệu | Luôn áp dụng; không cho request loại bỏ |
| Chính sách dữ liệu | trạng thái published, thời gian hiệu lực | Luôn áp dụng theo chính sách |
| Phạm vi nghiệp vụ | category, product, document type | Có thể thay đổi theo request sau khi validation |
| Điều kiện tìm kiếm | ngày tài liệu, phiên bản cần so sánh | Áp dụng khi câu hỏi hoặc use case yêu cầu |

Một filter cuối cùng có thể có dạng:

```text
tenant_id == 'tenant-a'
&& status == 'published'
&& category == 'policy'
&& product_id == 'payments'
```

Tuy nhiên, không phải mọi request đều có category hoặc product. Khi một điều kiện tùy chọn không được chọn, ứng dụng có thể bỏ riêng điều kiện đó trong khi vẫn giữ toàn bộ điều kiện bảo mật và chính sách.

Nên xây dựng filter qua một thành phần tập trung thay vì ghép chuỗi ở nhiều controller:

```java
public String buildRequestFilter(
        AuthenticatedUser user,
        Optional<DocumentCategory> requestedCategory) {

    String tenantId = user.requireTenantId();

    List<String> clauses = new ArrayList<>();
    clauses.add("tenant_id == '" + validateTenantId(tenantId) + "'");
    clauses.add("status == 'published'");

    requestedCategory.ifPresent(category ->
            clauses.add("category == '" + category.metadataValue() + "'"));

    return String.join(" && ", clauses);
}
```

Đây là ví dụ về cấu trúc trách nhiệm của ứng dụng. `validateTenantId` cần xác thực và chuẩn hóa giá trị theo định dạng định danh được phép. Với giá trị chuỗi tự do, cần dùng cơ chế escape literal đúng theo DSL của vector store hoặc API builder có kiểu dữ liệu. Không tự tạo hàm escape theo phỏng đoán.

Nếu danh sách category hoặc document ID rỗng, hãy xác định rõ ý nghĩa. Với danh sách quyền được phép rỗng, truy vấn phải trả về không có dữ liệu hoặc bị từ chối. Không được bỏ filter vì danh sách rỗng, vì điều đó có thể mở rộng truy cập ngoài ý muốn.

## 6. Dùng filter động với RetrievalAugmentationAdvisor

Cần phân biệt `QuestionAnswerAdvisor` với pipeline dùng `RetrievalAugmentationAdvisor`.

`QuestionAnswerAdvisor` có tham số filter được định nghĩa riêng cho advisor. Trong khi đó, `VectorStoreDocumentRetriever` thường nhận filter qua cấu hình retriever khi tạo. Không nên truyền `QuestionAnswerAdvisor.FILTER_EXPRESSION` rồi giả định mọi `DocumentRetriever` trong Retrieval Augmentation đều tự hiểu tham số đó.

Nếu pipeline dùng retriever được cấu hình tĩnh nhưng cần filter động, có thể chọn một trong các cách:

1. Dùng một API advisor có hỗ trợ request parameter và filter đúng nhu cầu.
2. Xây dựng `DocumentRetriever` tùy chỉnh, nhận ngữ cảnh request đã xác thực rồi tạo `SearchRequest` cho vector store.
3. Tách pipeline theo phạm vi dữ liệu thực sự cố định, nếu số phạm vi nhỏ và có lý do vận hành rõ ràng.

Một retriever tùy chỉnh có thể triển khai ý tưởng sau:

```java
public List<Document> retrieve(
        Query query,
        RetrievalScope scope) {

    Filter.Expression filter =
            filterFactory.buildFor(scope);

    SearchRequest request = SearchRequest.builder()
            .query(query.text())
            .topK(8)
            .filterExpression(filter)
            .build();

    return vectorStore.similaritySearch(request);
}
```

Đây là mã giả ở mức thiết kế. Kiểu `Query`, chữ ký `DocumentRetriever` và cách truyền `RetrievalScope` phụ thuộc abstraction và phiên bản Spring AI. Ý chính là lấy phạm vi đã được server xác thực làm đầu vào cho retriever, rồi tạo filter ở đúng request. Không lưu phạm vi người dùng vào một field mutable của retriever singleton.

## 7. Metadata và filter phải thống nhất

Filter chỉ hoạt động nếu metadata được ghi khi indexing có đúng trường, kiểu dữ liệu và giá trị mà truy vấn mong đợi.

Ví dụ một chunk có thể mang metadata:

```java
Map<String, Object> metadata = Map.of(
        "tenant_id", tenantId,
        "status", "published",
        "category", "policy",
        "product_id", "payments",
        "document_version", 4
);

Document document = new Document(chunkId, chunkText, metadata);
vectorStore.add(List.of(document));
```

Các quy tắc cần giữ nhất quán:

- Tên metadata phải thống nhất giữa ingestion và retrieval.
- Kiểu dữ liệu phải ổn định; không lúc lưu số nguyên, lúc lưu chuỗi.
- Giá trị enum phải dùng một biểu diễn chuẩn.
- Tenant và quyền phải được gắn từ nguồn đáng tin cậy trong pipeline ingest.
- Trạng thái và phiên bản phải được cập nhật khi tài liệu thay đổi.
- Không dựa vào metadata do người dùng gửi để xác định quyền của chính họ.

Ví dụ, `document_version` lưu dưới dạng số nguyên thì filter cần so sánh bằng giá trị số theo DSL tương ứng. Nếu lưu chuỗi `"v4"`, phải dùng so sánh chuỗi. Cũng cần xác minh vector store có hỗ trợ lọc trên trường đó và kiểu toán tử được sử dụng.

Metadata phục vụ filter không nhất thiết cần đưa vào nội dung embedding. Tenant ID, role, checksum hoặc mã định danh thường là điều kiện lọc/định danh; chúng không phải lúc nào cũng bổ sung ngữ nghĩa cho vector. Đưa metadata vào embedding và dùng metadata để lọc là hai quyết định khác nhau.

## 8. Filter được áp dụng ở đâu trong quá trình retrieval?

Tốt nhất, vector store hoặc search backend áp dụng filter như một phần của truy vấn tìm kiếm để các bản ghi ngoài phạm vi không đi vào danh sách ứng viên. Khả năng thực hiện filter trước hay trong quá trình tìm kiếm phụ thuộc backend và adapter.

Cần xác minh:

- Filter có được đẩy xuống vector store hay không?
- Filter được áp dụng trước khi chọn top-k hay sau khi lấy top-k?
- Các toán tử AND, OR, IN, so sánh số và ngày có được hỗ trợ không?
- Metadata nested hoặc danh sách có thể lọc được không?
- Khi filter không hợp lệ, adapter báo lỗi hay bỏ qua điều kiện?
- Filter có được áp dụng giống nhau cho mọi loại search request không?

Nếu backend chỉ lọc sau khi lấy top-k, các kết quả ngoài phạm vi có thể chiếm vị trí đầu rồi bị loại, khiến số chunk còn lại ít hơn mong muốn. Có thể cần lấy dư ứng viên hoặc đổi cách truy vấn. Với dữ liệu nhạy cảm, phải bảo đảm tài liệu ngoài quyền không được đưa vào context ở bất kỳ bước nào.

Không nên coi hậu kiểm sau retrieval là biện pháp bảo mật duy nhất nếu backend có thể trả nội dung trái quyền cho ứng dụng. Lọc và xác thực quyền phải diễn ra trước khi nội dung được gửi đến chat model.

## 9. Xử lý lỗi filter theo nguyên tắc fail-closed

Một filter sai cú pháp hoặc thiếu metadata có thể khiến truy vấn thất bại. Với điều kiện bảo mật, hành vi an toàn là dừng hoặc trả kết quả rỗng theo chính sách. Không tự động bỏ filter rồi truy xuất toàn bộ vector store.

| Tình huống | Hành động |
|---|---|
| Không có tenant trong security context | Từ chối truy vấn |
| Người dùng không có quyền đọc tài liệu nào | Trả kết quả rỗng hoặc từ chối theo chính sách |
| Category không nằm trong allowlist | Trả lỗi validation |
| Filter expression không hợp lệ | Dừng truy vấn và ghi nhận lỗi |
| Metadata bắt buộc bị thiếu | Loại tài liệu khỏi tập được công bố hoặc xử lý dữ liệu |
| Vector store không hỗ trợ toán tử cần thiết | Dùng cách lọc được hỗ trợ hoặc đổi thiết kế; không bỏ điều kiện |
| Request muốn bỏ điều kiện tenant/status | Từ chối yêu cầu thay đổi chính sách |

Fail-closed đặc biệt quan trọng khi có nhiều tenant. Một lỗi filter không được biến thành quyền truy cập rộng hơn.

## 10. Kiểm thử filter cấu hình và filter theo request

Cần kiểm tra riêng hai cấp filter và cách chúng tương tác.

### 10.1. Kiểm thử filter cấu hình tại retriever

- Tài liệu published được tìm thấy.
- Tài liệu draft hoặc retired không xuất hiện.
- Thay đổi cấu hình filter làm thay đổi đúng tập ứng viên.
- Pipeline không truy xuất nguồn ngoài phạm vi được thiết kế.
- Filter cấu hình vẫn được giữ khi có nhiều request đồng thời.

### 10.2. Kiểm thử filter request-scoped

- Tenant A chỉ nhận chunk của A.
- Tenant B chỉ nhận chunk của B.
- Thay category trong request làm thay đổi tập kết quả đúng phạm vi.
- Request không có quyền không nhận tài liệu.
- Filter sai cú pháp không dẫn đến truy vấn không lọc.
- Request không thể truyền tenant khác để vượt quyền.
- Hai request đồng thời không dùng nhầm filter của nhau.

### 10.3. Kiểm thử kết hợp và precedence

Tạo các trường hợp để xác định filter request có thay thế hay kết hợp với filter mặc định:

| Filter cấu hình | Filter request | Kết quả cần kiểm tra |
|---|---|---|
| published | tenant A | Chỉ tài liệu published của A |
| published | tenant B | Chỉ tài liệu published của B |
| published | category policy | Có còn giới hạn published không? |
| tenant A | tenant B | Phải từ chối hoặc giữ tenant bắt buộc; không được mở rộng sang B |
| không có | không có | Có áp dụng chính sách mặc định an toàn không? |

Kiểm thử nên quan sát document ID và metadata thực tế được trả về từ retriever, không chỉ kiểm tra câu trả lời cuối cùng. Một câu trả lời có vẻ đúng không chứng minh rằng không có tài liệu trái quyền đã được đưa vào context.

## 11. Quan sát và vận hành

Filter động có thể làm thay đổi số lượng ứng viên, độ trễ và tỷ lệ kết quả rỗng. Nên theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Filter validation failure rate | Tỷ lệ request có filter không hợp lệ |
| Empty retrieval rate | Tỷ lệ truy vấn không có kết quả sau lọc |
| Retrieved chunk count | Số chunk trả về theo request |
| Tenant isolation violation | Số trường hợp phát hiện chunk ngoài tenant được phép |
| Retrieval latency by filter | Độ trễ theo độ phức tạp hoặc nhóm filter |
| Filter override rate | Tỷ lệ request cung cấp filter khác cấu hình mặc định |
| Scope rejection rate | Tỷ lệ request bị từ chối do vượt phạm vi |
| Recall@k by category | Khả năng tìm bằng chứng theo nhóm tài liệu |

Khi ghi log, nên lưu request ID, loại filter, số điều kiện, phiên bản chính sách và số kết quả. Tránh ghi thông tin nhạy cảm hoặc toàn bộ filter chứa định danh người dùng nếu không cần thiết. Log cần có quyền truy cập và thời hạn lưu phù hợp.

Nếu tỷ lệ kết quả rỗng tăng, kiểm tra metadata, quyền, trạng thái tài liệu và cách tạo filter trước khi giảm similarity threshold. Giảm threshold không giải quyết được lỗi filter sai hoặc thiếu metadata.

## 12. Quy tắc lựa chọn

Dùng filter cấu hình tại retriever khi điều kiện ổn định và giống nhau cho toàn pipeline. Dùng filter request khi phạm vi thay đổi theo từng người dùng, tenant hoặc yêu cầu nghiệp vụ. Kết hợp hai cách khi hệ thống có cả chính sách chung và phạm vi riêng của request.

Trước khi triển khai, xác định rõ:

1. Điều kiện nào là bắt buộc về bảo mật và chính sách?
2. Điều kiện nào được phép thay đổi theo request?
3. Giá trị request được lấy từ danh tính đã xác thực hay từ đầu vào đã validation?
4. API có merge hay override filter mặc định?
5. Vector store có thực sự áp dụng filter trong truy vấn không?
6. Nếu filter lỗi hoặc rỗng, hệ thống sẽ dừng hay xử lý theo chính sách nào?
7. Có kiểm thử concurrency để chứng minh filter không rò rỉ giữa request không?

Trong Spring AI, `VectorStoreDocumentRetriever` phù hợp để cấu hình retrieval và filter cố định cho pipeline. `QuestionAnswerAdvisor` có thể nhận filter expression qua tham số theo từng request ở các phiên bản hỗ trợ. Khi dùng `RetrievalAugmentationAdvisor` hoặc retriever khác, cần kiểm tra API tương ứng hoặc xây dựng retriever nhận phạm vi request một cách tường minh.

Thiết kế đúng giúp ứng dụng tái sử dụng retriever và advisor an toàn, giữ các điều kiện bắt buộc trong mọi truy vấn, đồng thời cho phép từng request tìm đúng tập tài liệu cần thiết. Filter chỉ thực sự đáng tin cậy khi metadata nhất quán, quyền được xác định ở server, hành vi kết hợp được kiểm thử và lỗi được xử lý theo nguyên tắc fail-closed.
