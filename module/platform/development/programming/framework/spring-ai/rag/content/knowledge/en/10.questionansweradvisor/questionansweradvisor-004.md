# Bộ lọc động theo yêu cầu qua tham số advisor

Trong ứng dụng **SPRING_AI_RAG**, `QuestionAnswerAdvisor` kết nối câu hỏi của người dùng với bước truy xuất tài liệu từ `VectorStore`, sau đó bổ sung các đoạn tìm được vào ngữ cảnh gửi đến chat model. Nhiều ứng dụng cần giới hạn việc truy xuất theo từng yêu cầu: người dùng chỉ được tìm tài liệu của tổ chức mình, một màn hình chỉ tìm trong một nhóm tài liệu, hoặc câu hỏi hiện tại chỉ áp dụng cho một sản phẩm hay phiên bản nhất định.

Bộ lọc cố định trong cấu hình advisor không đáp ứng được mọi trường hợp đó. Spring AI hỗ trợ truyền filter expression theo từng lời gọi thông qua tham số của advisor ở những phiên bản có hỗ trợ cơ chế này. Nhờ đó, cùng một `QuestionAnswerAdvisor` có thể phục vụ nhiều yêu cầu với phạm vi truy xuất khác nhau mà không phải thay đổi cấu hình dùng chung giữa các request.

Điểm quan trọng là bộ lọc phải được xây dựng từ ngữ cảnh đáng tin cậy của ứng dụng. Thông tin tenant và quyền truy cập phải đến từ danh tính đã xác thực ở phía server. Các giá trị người dùng chọn có thể bổ sung điều kiện nghiệp vụ sau khi được kiểm tra. Không để người dùng hoặc chat model tự quyết định phạm vi bảo mật của truy vấn.

## 1. Vì sao cần bộ lọc động?

Vector search tìm các chunk gần với câu hỏi theo embedding. Nếu không có điều kiện bổ sung, hệ thống có thể tìm thấy đoạn rất liên quan nhưng thuộc một tổ chức, sản phẩm, loại tài liệu hoặc phiên bản mà yêu cầu hiện tại không được phép sử dụng.

Ví dụ, một hệ thống tri thức có các tài liệu sau:

| Tài liệu | tenant_id | category | version | status |
|---|---|---|---|---|
| Hướng dẫn thanh toán | tenant-a | technical | v3 | active |
| Chính sách hoàn tiền | tenant-a | policy | v2 | active |
| Hướng dẫn thanh toán | tenant-b | technical | v4 | active |
| Chính sách hoàn tiền | tenant-a | policy | v1 | retired |

Cùng một câu hỏi “Quy trình hoàn tiền như thế nào?” có thể cần truy xuất khác nhau:

- Nhân viên thuộc `tenant-a` chỉ được tìm tài liệu của `tenant-a`.
- Một yêu cầu từ màn hình chính sách có thể giới hạn `category = policy`.
- Hệ thống chỉ nên sử dụng phiên bản đang hoạt động.
- Một nhóm người dùng có thể chỉ được đọc tài liệu được gán cho vai trò của họ.

Nếu dùng một filter cố định cho tất cả request, ứng dụng có thể bỏ lỡ các điều kiện theo ngữ cảnh hoặc phải tạo nhiều advisor riêng. Filter động cho phép cung cấp điều kiện phù hợp với từng yêu cầu trong lúc giữ nguyên cấu hình chung như top-k và similarity threshold.

## 2. Tham số advisor được truyền theo từng request

Advisor tham gia vào luồng xử lý của `ChatClient`. Với QuestionAnswerAdvisor, luồng cơ bản gồm:

1. Nhận câu hỏi và các tham số của request.
2. Đọc filter expression được truyền cho advisor.
3. Dùng điều kiện đó khi truy vấn `VectorStore`.
4. Lấy các tài liệu phù hợp và bổ sung vào ngữ cảnh.
5. Gửi câu hỏi cùng ngữ cảnh đến chat model.
6. Trả câu trả lời về cho ứng dụng.

Tham số động được gắn vào lời gọi prompt, ví dụ qua `advisors(...)` của `ChatClient`. Cách này giúp phạm vi truy xuất thuộc về request hiện tại. Advisor có thể được dùng chung giữa nhiều request đồng thời mà không cần thay đổi một biến filter dùng chung theo từng người dùng.

Với các phiên bản Spring AI có hỗ trợ dynamic filter expression của QuestionAnswerAdvisor, có thể truyền tham số qua hằng `QuestionAnswerAdvisor.FILTER_EXPRESSION`. Tên hằng, cú pháp filter và hành vi của advisor cần được đối chiếu với phiên bản Spring AI đang sử dụng.

## 3. Cấu hình QuestionAnswerAdvisor với tham số mặc định

Trước tiên, cấu hình advisor với các lựa chọn tìm kiếm chung như số lượng kết quả và ngưỡng tương đồng. Những giá trị này thường là cấu hình nền của ứng dụng, không thay đổi theo tenant:

```java
QuestionAnswerAdvisor questionAnswerAdvisor =
        QuestionAnswerAdvisor.builder(vectorStore)
                .searchRequest(SearchRequest.builder()
                        .topK(6)
                        .similarityThreshold(0.72)
                        .build())
                .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(questionAnswerAdvisor)
        .build();
```

Ví dụ minh họa cách cấu hình advisor và SearchRequest; tên phương thức hoặc hành vi cụ thể có thể khác theo phiên bản. `topK` giới hạn số ứng viên, còn `similarityThreshold` áp dụng ngưỡng theo cách adapter của vector store diễn giải điểm. Cả hai cần được hiệu chỉnh trên dữ liệu đánh giá.

Sau đó, mỗi request có thể cung cấp filter riêng. Ví dụ tiếp theo dùng `tenantId` từ ngữ cảnh xác thực của server và `category` đã được chuyển thành enum hợp lệ:

```java
String tenantId = currentUserContext.requireTenantId();
DocumentCategory category =
        DocumentCategory.fromRequest(requestedCategory);

String filterExpression =
        "tenant_id == '" + tenantId + "'"
        + " && category == '" + category.metadataValue() + "'"
        + " && status == 'active'";

String answer = chatClient.prompt()
        .advisors(advisor -> advisor.param(
                QuestionAnswerAdvisor.FILTER_EXPRESSION,
                filterExpression))
        .user(question)
        .call()
        .content();
```

Đây là ví dụ minh họa cho các phiên bản có hỗ trợ `QuestionAnswerAdvisor.FILTER_EXPRESSION`. Tên metadata, toán tử so sánh và cú pháp chuỗi phải khớp với filter DSL của vector store. `currentUserContext` và `DocumentCategory` là thành phần do ứng dụng định nghĩa.

Trong ví dụ này:

- `tenant_id` lấy từ danh tính đã xác thực ở phía server.
- `category` được kiểm tra và ánh xạ qua enum hoặc allowlist.
- `status` là điều kiện do chính sách ứng dụng quy định.
- Cả ba điều kiện được kết hợp trong một filter của request.

Không nhận trực tiếp `tenant_id` từ query string hoặc body rồi dùng ngay. Nếu người dùng sửa giá trị thành tenant khác, họ có thể truy xuất dữ liệu ngoài phạm vi. Tương tự, không đưa nguyên văn một chuỗi filter do trình duyệt gửi lên vào advisor.

## 4. Xây dựng filter từ ngữ cảnh đáng tin cậy

Bộ lọc động thường kết hợp ba nhóm điều kiện:

| Nhóm điều kiện | Nguồn giá trị | Ví dụ |
|---|---|---|
| Bảo mật bắt buộc | Danh tính, tenant và quyền đã xác thực ở server | tenant, allowed roles, data partition |
| Phạm vi nghiệp vụ | Tham số request đã xác thực và kiểm tra allowlist | category, product, document type |
| Trạng thái dữ liệu | Chính sách và catalog của ứng dụng | active version, effective date, published status |

Các điều kiện bảo mật phải luôn được áp dụng. Điều kiện nghiệp vụ có thể thay đổi theo request, nhưng không được làm mất các điều kiện bảo mật bắt buộc.

Một hàm tạo filter có thể nhận ngữ cảnh đã xác thực thay vì nhận trực tiếp chuỗi do người dùng gửi:

```java
public String buildFilter(
        AuthenticatedUser user,
        DocumentCategory category) {

    String tenantId = user.requireTenantId();

    return "tenant_id == '" + tenantId + "'"
            + " && category == '" + category.metadataValue() + "'"
            + " && status == 'active'";
}
```

Để cách ghép chuỗi này an toàn, các giá trị cần được kiểm tra theo kiểu dữ liệu và quy tắc cho phép trước khi đưa vào expression. Ví dụ, tenant ID có thể được parse thành UUID rồi chuyển lại dạng chuẩn; category nên là enum với các giá trị cố định. Với chuỗi tự do, cần dùng cơ chế escape literal đúng theo filter DSL hoặc API builder có kiểu dữ liệu nếu integration cung cấp. Không tự viết hàm escape theo phỏng đoán.

Nếu một filter có nhiều giá trị, chẳng hạn danh sách loại tài liệu người dùng được phép đọc, hãy xây dựng biểu thức từ tập giá trị đã xác thực và kiểm tra trường hợp danh sách rỗng. Danh sách rỗng thường cần dẫn đến không có kết quả hoặc từ chối request, thay vì bỏ điều kiện lọc và truy xuất toàn bộ dữ liệu.

## 5. Phân biệt filter cố định và filter động

Filter cố định phù hợp với điều kiện chung của một advisor hoặc một pipeline. Filter động phù hợp với những điều kiện phụ thuộc vào request. Khi phối hợp, cần xác định rõ điều kiện nào là bắt buộc và cách kết hợp chúng.

Ví dụ:

- Điều kiện cố định: chỉ tài liệu đã xuất bản mới được dùng.
- Điều kiện động: tenant hiện tại, loại tài liệu được chọn và sản phẩm đang thao tác.
- Điều kiện theo thời gian: tài liệu phải có hiệu lực tại thời điểm truy vấn.

Về mặt logic, điều kiện truy xuất có thể biểu diễn:

```text
mandatory_policy
AND authenticated_tenant
AND request_scope
AND effective_at_request_time
```

Không giả định filter động tự động được nối với filter mặc định trong mọi phiên bản. Một tham số động có thể thay thế filter expression đã cấu hình trong SearchRequest. Hãy kiểm tra hành vi thực tế của advisor và adapter. Nếu cần, tạo toàn bộ expression kết hợp từ một hàm tập trung, trong đó các điều kiện bắt buộc luôn được thêm vào trước khi gửi truy vấn.

Một quy tắc quan trọng là request không thể yêu cầu bỏ qua tenant hoặc quyền truy cập. Nếu một màn hình cho phép chọn “tất cả loại tài liệu”, ứng dụng có thể bỏ điều kiện category, nhưng vẫn phải giữ tenant và quyền đã xác thực.

## 6. Metadata cần nhất quán với filter expression

Filter chỉ hoạt động khi các trường metadata đã được ghi vào vector store và kiểu dữ liệu tương thích với phép so sánh.

Ví dụ metadata khi lập chỉ mục:

```java
Map<String, Object> metadata = Map.of(
        "tenant_id", tenantId,
        "category", "policy",
        "status", "active",
        "document_version", 3,
        "product_id", "payments"
);

Document document = new Document(chunkId, chunkText, metadata);
vectorStore.add(List.of(document));
```

Các trường metadata cần có quy ước rõ ràng:

- Tên trường ổn định, thống nhất giữa ingest và retrieval.
- Kiểu dữ liệu nhất quán: số không lưu lúc là chuỗi, lúc là số.
- Giá trị enum dùng một cách viết chuẩn.
- Trường tenant được lấy từ nguồn dữ liệu đáng tin cậy.
- Trạng thái và phiên bản được cập nhật khi tài liệu thay đổi.
- Không nhầm metadata phục vụ lọc với văn bản được đưa vào embedding.

Ví dụ, nếu metadata lưu `document_version` dưới dạng số nguyên, filter phải so sánh với số nguyên theo cú pháp mà vector store hỗ trợ. Nếu lưu chuỗi `"v3"`, biểu thức phải dùng literal chuỗi. Không nên thay đổi kiểu metadata mà không lập kế hoạch cập nhật dữ liệu hiện có.

## 7. Xử lý request không có điều kiện lọc hoặc có điều kiện không hợp lệ

Ứng dụng cần xác định rõ hành vi khi request thiếu hoặc sai tham số. Một số tình huống:

| Tình huống | Cách xử lý |
|---|---|
| Không xác định được tenant từ session/token | Từ chối truy vấn hoặc yêu cầu xác thực |
| Người dùng không có category được chọn | Dùng phạm vi mặc định được phép hoặc truy vấn trong toàn bộ phạm vi họ có quyền |
| Category không nằm trong allowlist | Trả lỗi validation |
| Danh sách quyền rỗng | Không truy xuất dữ liệu |
| Filter expression không hợp lệ | Ghi nhận lỗi cấu hình/request và không chạy truy vấn không lọc |
| Metadata thiếu ở một số chunk | Loại các chunk không đáp ứng chính sách hoặc xử lý dữ liệu trước khi công bố |
| Filter không trả kết quả | Trả lời không tìm thấy bằng chứng phù hợp hoặc đề nghị điều chỉnh phạm vi |

Đặc biệt, không được xử lý lỗi parse filter bằng cách tự động bỏ filter rồi chạy tìm kiếm toàn kho. Đây là lỗi fail-open có thể làm rò rỉ dữ liệu. Với điều kiện bảo mật, cần fail-closed: nếu không tạo hoặc áp dụng được filter hợp lệ thì không trả dữ liệu.

## 8. Kiểm thử bộ lọc động

Bộ lọc cần được kiểm thử cả về tính đúng đắn và tính cô lập dữ liệu. Không chỉ kiểm tra rằng advisor trả về một câu trả lời; cần xác minh những chunk nào đã được truy xuất và vì sao.

Một bộ kiểm thử tối thiểu có thể gồm:

1. User thuộc tenant A chỉ nhận chunk của tenant A.
2. User thuộc tenant B không thể truy xuất chunk của tenant A dù câu hỏi và nội dung giống nhau.
3. Thay category trong request làm thay đổi tập kết quả đúng phạm vi.
4. Chunk có trạng thái retired hoặc draft không xuất hiện nếu chính sách chỉ cho phép active.
5. Request có filter sai cú pháp không dẫn đến truy vấn không lọc.
6. Request có category ngoài allowlist bị từ chối.
7. Hai request đồng thời với hai tenant khác nhau không dùng nhầm filter của nhau.
8. Request không có quyền truy cập tài liệu trả về kết quả rỗng hoặc bị từ chối theo chính sách.

Để kiểm tra concurrency, chạy đồng thời các request với tenant và category khác nhau, sau đó kiểm tra danh sách document ID và metadata đã được trả về. Đây là cách phát hiện lỗi khi ứng dụng vô tình lưu filter request vào một biến dùng chung hoặc thay đổi cấu hình advisor singleton.

Có thể ghi log filter đã chuẩn hóa cùng request ID và số kết quả để chẩn đoán. Không ghi token, thông tin cá nhân hoặc nội dung nhạy cảm không cần thiết. Filter log cũng cần được bảo vệ vì nó có thể tiết lộ cấu trúc tenant hoặc phân loại nội bộ.

## 9. Quan sát và tối ưu truy xuất theo filter

Filter động làm thay đổi tập ứng viên trước khi vector search xếp hạng. Một bộ lọc quá rộng có thể trả nhiều tài liệu nhiễu; bộ lọc quá hẹp có thể khiến hệ thống không tìm thấy bằng chứng. Nên theo dõi chất lượng theo từng nhóm phạm vi.

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Filter validation failure rate | Tỷ lệ request có filter không hợp lệ |
| Empty retrieval rate | Tỷ lệ truy vấn không có tài liệu sau khi lọc |
| Retrieved chunk count | Số chunk được trả về theo từng request |
| Tenant isolation violations | Số lần phát hiện chunk không thuộc tenant được phép |
| Retrieval latency by filter | Độ trễ theo loại hoặc độ phức tạp của filter |
| Recall@k by category | Khả năng tìm bằng chứng theo nhóm tài liệu |
| Answer groundedness by scope | Mức độ câu trả lời được hỗ trợ theo phạm vi truy vấn |

Nếu một category có tỷ lệ kết quả rỗng cao, kiểm tra dữ liệu metadata và cách người dùng chọn phạm vi trước khi giảm threshold. Nếu một tenant có quá nhiều kết quả, kiểm tra việc phân bổ metadata, chỉ mục và các điều kiện bổ sung. Không bỏ điều kiện bảo mật để tăng recall.

## 10. Khi nào cần advisor tùy chỉnh?

Tham số filter của QuestionAnswerAdvisor phù hợp khi ứng dụng chỉ cần cung cấp expression động theo request và vector store hỗ trợ filter tương ứng. Một advisor hoặc retriever tùy chỉnh có thể cần thiết khi:

- Filter cần được tạo từ nhiều nguồn dữ liệu hoặc truy vấn catalog trước.
- Quyền truy cập yêu cầu kiểm tra phức tạp theo người dùng, nhóm và tài liệu.
- Cần kết hợp nhiều kho vector hoặc nhiều chiến lược retrieval.
- Cần áp dụng logic bắt buộc mà không muốn phụ thuộc vào cách advisor mặc định xử lý filter.
- Cần quan sát, kiểm tra và ghi nhận lý do giữ hoặc loại từng kết quả trước khi tạo context.

Dù dùng advisor có sẵn hay tự xây dựng, nguyên tắc vẫn là tạo filter từ ngữ cảnh đã xác thực, kiểm tra biểu thức trước khi truy vấn và không để lỗi filter dẫn đến truy cập rộng hơn.

## 11. Quy trình triển khai thực tế

Khi bổ sung filter động cho QuestionAnswerAdvisor, có thể triển khai theo trình tự:

1. Xác định metadata cần lọc và kiểu dữ liệu của từng trường.
2. Bảo đảm pipeline indexing ghi metadata nhất quán cho từng chunk.
3. Xác định điều kiện bảo mật bắt buộc từ danh tính server đã xác thực.
4. Xác định tham số nghiệp vụ được phép thay đổi theo request và kiểm tra allowlist.
5. Tạo filter expression tập trung, kết hợp các điều kiện bắt buộc và điều kiện động.
6. Truyền filter vào lời gọi advisor theo API của phiên bản Spring AI đang dùng.
7. Kiểm tra kết quả truy xuất, quyền truy cập và trạng thái tài liệu trước khi ghép context.
8. Kiểm thử lỗi cú pháp, filter rỗng, request đồng thời và trường hợp không có kết quả.
9. Theo dõi chất lượng retrieval và answer theo từng phạm vi sau khi triển khai.

Bộ lọc động giúp QuestionAnswerAdvisor sử dụng đúng phạm vi dữ liệu cho từng câu hỏi. Khi metadata được thiết kế nhất quán, filter được tạo từ nguồn tin cậy và hành vi lỗi được kiểm soát, ứng dụng Spring AI có thể tái sử dụng advisor mà vẫn bảo vệ tenant, giới hạn kết quả theo nghiệp vụ và cung cấp ngữ cảnh phù hợp hơn cho chat model.
