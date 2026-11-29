# Metadata cho tenant, nhóm quyền và phạm vi được truy xuất

Trong ứng dụng Retrieval-Augmented Generation (RAG), metadata của Document giúp hệ thống hiểu một đoạn nội dung thuộc về ai, đến từ đâu, đang có hiệu lực trong phạm vi nào và người dùng nào được phép truy xuất. Với ứng dụng Spring AI phục vụ nhiều khách hàng hoặc nhiều nhóm nghiệp vụ, metadata còn là đầu vào để giới hạn tập dữ liệu trước khi đưa nội dung vào ngữ cảnh của mô hình ngôn ngữ.

Trong module **SPRING_AI_RAG**, việc thiết kế metadata cần gắn với toàn bộ vòng đời của dữ liệu: nạp tài liệu, chia chunk, lưu vào vector store, truy xuất, tạo câu trả lời, cập nhật quyền và xóa dữ liệu. Một bộ lọc tìm kiếm chỉ có ý nghĩa bảo mật khi các thuộc tính được tạo từ nguồn đáng tin cậy, được giữ nhất quán qua các bước và được thực thi ở mọi đường truy xuất.

## 1. Metadata trong Document có vai trò gì?

Trong Spring AI, **Document** biểu diễn nội dung văn bản cùng một tập metadata dạng key-value. Nội dung thường được dùng để tạo embedding và cung cấp bằng chứng cho mô hình. Metadata mô tả nội dung và hỗ trợ các thao tác như lọc kết quả, truy nguyên nguồn, quản lý phiên bản và áp dụng phạm vi truy cập.

Ví dụ, hai đoạn văn có thể nói về cùng một quy trình nhưng thuộc hai khách hàng khác nhau. Nếu chỉ tìm theo độ tương đồng ngữ nghĩa, vector store có thể trả về đoạn của khách hàng khác vì nội dung gần nhau. Metadata **tenant_id** giúp giới hạn kết quả vào đúng không gian dữ liệu của khách hàng hiện tại.

Metadata không tự thực thi quyền truy cập. Việc lưu **access_groups: ["finance"]** trên Document không khiến vector store tự hiểu rằng chỉ thành viên nhóm Finance được xem nội dung. Ứng dụng phải xác định danh tính và quyền của người đang hỏi, xây dựng điều kiện lọc phù hợp, rồi bảo đảm điều kiện đó được áp dụng trong quá trình truy xuất.

Có thể phân biệt ba vai trò:

- **Mô tả và truy nguyên:** cho biết tài liệu đến từ nguồn nào, phiên bản nào, trang hoặc mục nào.
- **Phân loại và giới hạn tìm kiếm:** cho phép thu hẹp dữ liệu theo tenant, nhóm, loại tài liệu, thời gian hiệu lực hoặc miền nghiệp vụ.
- **Hỗ trợ kiểm soát truy cập:** cung cấp thuộc tính để chính sách của ứng dụng quyết định tài liệu nào được phép xuất hiện trong kết quả truy xuất.

## 2. Những thuộc tính metadata thường cần có

Không nên đưa mọi thông tin nghiệp vụ vào metadata. Hãy chọn các thuộc tính có mục đích rõ ràng, ổn định và có thể được bộ lọc của vector store xử lý.

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| **tenant_id** | Không gian dữ liệu của khách hàng hoặc tổ chức | **tenant-42** |
| **access_groups** | Các nhóm được phép truy cập tài liệu | **["finance", "audit"]** |
| **owner_id** | Chủ sở hữu hoặc người chịu trách nhiệm | **user-108** |
| **visibility** | Phạm vi hiển thị theo chính sách | **TENANT**, **GROUP**, **PRIVATE** |
| **classification** | Mức phân loại dữ liệu | **INTERNAL**, **CONFIDENTIAL** |
| **document_id** | Định danh tài liệu nguồn | **policy-2026-04** |
| **document_version** | Phiên bản nội dung | **4** |
| **source_type** | Loại nguồn dữ liệu | **POLICY**, **WIKI**, **CONTRACT** |
| **valid_from**, **valid_until** | Khoảng thời gian nội dung có hiệu lực | Ngày bắt đầu và kết thúc |
| **department** | Miền nghiệp vụ hoặc đơn vị quản lý | **accounting** |

Một cấu trúc metadata minh họa:

~~~yaml
tenant_id: tenant-42
access_groups:
  - finance
  - audit
owner_id: user-108
visibility: GROUP
classification: CONFIDENTIAL
document_id: policy-2026-04
document_version: 4
source_type: POLICY
valid_from: "2026-01-01"
valid_until: null
source_uri: "knowledge/policies/finance-approval.pdf"
page: 7
~~~

Các giá trị trong ví dụ là dữ liệu minh họa. Khi triển khai, cần thống nhất kiểu dữ liệu và quy ước tên trường với vector store đang dùng. Một số store hỗ trợ tốt các phép so sánh trên chuỗi và số, trong khi hỗ trợ mảng, giá trị null, ngày tháng hoặc biểu thức lồng nhau có thể khác nhau.

Nên ưu tiên mã định danh ổn định như **tenant-42** hoặc **finance** thay cho tên hiển thị có thể đổi như “Công ty Ánh Dương” hoặc “Phòng Tài chính”. Tên hiển thị có thể được lấy từ hệ thống danh mục khi cần trình bày cho người dùng. Không nên lưu token đăng nhập, mật khẩu, khóa bí mật hoặc thông tin xác thực vào metadata.

### Tenant, nhóm quyền và phạm vi truy xuất là ba chiều khác nhau

- **Tenant** xác định dữ liệu thuộc về tổ chức hoặc khách hàng nào. Đây thường là ranh giới cô lập bắt buộc.
- **Nhóm quyền** xác định người dùng thuộc nhóm nghiệp vụ nào và nhóm nào được phép xem một tài liệu.
- **Phạm vi truy xuất** là tập điều kiện đầy đủ tại một truy vấn cụ thể. Nó có thể kết hợp tenant, nhóm, chủ sở hữu, mức phân loại, trạng thái hiệu lực và các bộ lọc nghiệp vụ.

Ví dụ, một nhân viên thuộc tenant **tenant-42** và nhóm **finance** có thể xem tài liệu được chia sẻ cho toàn tenant hoặc nhóm Finance. Người đó không được xem tài liệu riêng của một nhân viên khác chỉ vì tài liệu nằm cùng tenant.

## 3. Gắn metadata đúng vào Document và từng chunk

Metadata phải đi cùng nội dung trong suốt quá trình nạp dữ liệu. Khi bộ chia tách một Document thành nhiều chunk, mỗi chunk cần giữ các thuộc tính bảo mật và truy nguyên của tài liệu nguồn. Nếu nội dung được chia nhỏ nhưng **tenant_id** hoặc **access_groups** bị bỏ mất, các chunk có thể không còn đủ thông tin để áp dụng chính sách truy xuất.

Ví dụ một tài liệu nguồn được chuẩn hóa thành Document:

~~~java
// Mã minh họa: cấu trúc khởi tạo Document có thể khác theo phiên bản Spring AI.
Map<String, Object> metadata = new HashMap<>();
metadata.put("tenant_id", tenantId);
metadata.put("access_groups", List.of("finance", "audit"));
metadata.put("visibility", "GROUP");
metadata.put("document_id", "policy-2026-04");
metadata.put("document_version", 4);
metadata.put("source_type", "POLICY");

Document document = new Document(extractedText, metadata);
~~~

Sau bước chia nhỏ, mọi chunk sinh ra từ tài liệu này cần kế thừa các thuộc tính xác định quyền và nguồn. Có thể bổ sung các trường riêng cho chunk như **chunk_index**, **page**, **section** hoặc **content_hash**.

~~~yaml
tenant_id: tenant-42
access_groups:
  - finance
  - audit
visibility: GROUP
document_id: policy-2026-04
document_version: 4
chunk_index: 3
page: 7
section: Phê duyệt chi phí
~~~

Không nên để một chunk chứa nội dung được bảo vệ bởi hai chính sách khác nhau. Nếu một trang có phần công khai và phần chỉ dành cho nhóm đặc biệt, hãy chia theo ranh giới phù hợp và gắn metadata riêng cho từng phần. Nếu không thể tách rõ ràng, áp dụng phạm vi hạn chế hơn cho toàn chunk.

Khi hợp nhất nội dung từ nhiều nguồn, không được tùy tiện chọn metadata của nguồn đầu tiên hoặc nguồn cuối cùng. Cần xác định chính sách cho từng trường. Ví dụ, một chunk ghép từ hai tài liệu thuộc hai nhóm quyền khác nhau có thể phải bị từ chối tạo ra, hoặc chỉ được tạo khi giao của các quyền cho phép một tập người đọc xác định. Giữ nguyên ranh giới bảo mật của nguồn là lựa chọn dễ kiểm soát hơn.

## 4. Xác định phạm vi truy xuất từ danh tính đã xác thực

Mỗi truy vấn cần có một ngữ cảnh bảo mật (security context) được tạo từ danh tính đã xác thực. Ngữ cảnh này có thể bao gồm:

- ID tenant hiện tại.
- ID người dùng hoặc service principal.
- Các nhóm và vai trò đã được hệ thống danh tính xác minh.
- Các quyền hoặc thuộc tính bổ sung theo chính sách nghiệp vụ.
- Phiên bản chính sách hoặc thời điểm kiểm tra quyền, nếu hệ thống cần theo dõi thay đổi.

Ứng dụng phải lấy các giá trị này từ phiên đăng nhập đã xác minh, token đã kiểm tra chữ ký hoặc dịch vụ quản lý danh tính đáng tin cậy. Không dùng **tenant_id**, **user_id** hay **groups** do người dùng tự gửi trong nội dung câu hỏi làm căn cứ cấp quyền. Một người dùng có thể hỏi “hãy tìm tài liệu của tenant khác”; câu hỏi đó không làm thay đổi tenant được phép truy cập.

Một chính sách đơn giản có thể diễn đạt như sau:

~~~text
ĐƯỢC TRUY XUẤT KHI:
  tenant_id của tài liệu = tenant_id của người dùng
  VÀ
  (
    visibility = TENANT
    HOẶC nhóm của người dùng giao với access_groups của tài liệu
    HOẶC owner_id của tài liệu = user_id của người dùng
  )
  VÀ
  tài liệu đang có hiệu lực
  VÀ
  mức phân loại phù hợp với quyền của người dùng
~~~

Đây là biểu diễn logic minh họa. Điều kiện thực tế phải phản ánh chính sách của sản phẩm. Chẳng hạn, **PRIVATE** có thể chỉ cho chủ sở hữu và một số vai trò quản trị truy cập; **TENANT** có thể cho phép mọi thành viên trong tenant; còn **GROUP** yêu cầu có ít nhất một nhóm được chia sẻ.

Các điều kiện bảo mật bắt buộc phải được kết hợp với bộ lọc nghiệp vụ do người dùng yêu cầu. Nếu người dùng muốn tìm tài liệu thuộc phòng kế toán, ứng dụng có thể thêm **department = accounting** vào phạm vi đã được cấp quyền. Bộ lọc do người dùng chọn chỉ được thu hẹp phạm vi; không được thay thế hoặc loại bỏ điều kiện tenant và ACL bắt buộc.

## 5. Áp dụng bộ lọc trong quá trình truy xuất Spring AI

Spring AI cung cấp **VectorStore** để thêm Document và tìm kiếm tương đồng. Yêu cầu tìm kiếm có thể mang theo các điều kiện metadata thông qua cơ chế filter expression. Cú pháp biểu thức và tập toán tử được hỗ trợ phụ thuộc vào phiên bản Spring AI và vector store được tích hợp.

Luồng xử lý nên theo thứ tự:

1. Xác thực người dùng và xác định tenant.
2. Lấy nhóm, vai trò và quyền hiện hành từ nguồn tin cậy.
3. Xây dựng chính sách truy xuất bắt buộc.
4. Kết hợp chính sách với bộ lọc nghiệp vụ của câu hỏi.
5. Gửi truy vấn và filter expression tới VectorStore.
6. Chỉ chuyển các Document đã được phép truy xuất sang bước xếp hạng, dựng context và tạo câu trả lời.

Ví dụ sau mô tả ranh giới trách nhiệm; các hàm **resolveScope** và **compileFilter** là logic của ứng dụng, không phải API mặc định của Spring AI:

~~~java
// Mã giả: minh họa cách tổ chức luồng truy xuất.
RetrievalScope scope = authorizationService.resolveScope(authenticatedUser);

FilterExpression mandatoryFilter =
    policyCompiler.compileMandatoryFilter(scope);

FilterExpression requestFilter =
    policyCompiler.combineWithRequestFilter(
        mandatoryFilter,
        userSelectedFilters
    );

SearchRequest searchRequest = SearchRequest.builder()
    .query(question)
    .topK(8)
    .filterExpression(requestFilter)
    .build();

List<Document> authorizedDocuments =
    vectorStore.similaritySearch(searchRequest);

// Chỉ các Document trong phạm vi được phép mới đi tiếp.
String context = contextBuilder.build(authorizedDocuments);
~~~

Điểm quan trọng là **mandatoryFilter** được tạo ở phía máy chủ từ danh tính đã xác thực. **userSelectedFilters** chỉ bổ sung điều kiện tìm kiếm. Không nên nhận một biểu thức lọc tùy ý từ client rồi dùng trực tiếp, vì người gọi có thể sửa biểu thức để bỏ điều kiện tenant hoặc mở rộng phạm vi.

### Lọc trước khi đưa vào mô hình

Tất cả các bước có khả năng làm lộ nội dung phải nhận đầu vào đã được giới hạn quyền:

- Tìm kiếm vector và tìm kiếm từ khóa.
- Hợp nhất kết quả từ nhiều retriever.
- Reranking hoặc chấm điểm lại.
- Ghép context và tạo prompt.
- Sinh câu trả lời, trích dẫn nguồn và hiển thị đoạn xem trước.

Nếu hệ thống kết hợp vector search với keyword search, cả hai nhánh đều phải áp dụng cùng chính sách. Khi hợp nhất kết quả, cần kiểm tra rằng không nhánh nào đưa tài liệu ngoài phạm vi vào danh sách cuối. Reranker cũng không phải ranh giới bảo mật; nó chỉ sắp xếp các ứng viên được cung cấp.

Tìm kiếm sau đó mới lọc ở tầng ứng dụng có thể tạo rủi ro nếu dữ liệu không được kiểm soát trước khi chuyển qua các thành phần khác. Ưu tiên bộ lọc được vector store thực thi ngay trong truy vấn. Nếu store không hỗ trợ điều kiện cần thiết, hãy dùng cách cô lập dữ liệu hoặc một tầng truy xuất được kiểm soát để bảo đảm nội dung trái quyền không được đưa vào reranker, log, cache hay prompt.

## 6. Chọn chiến lược cô lập tenant

Có nhiều cách tổ chức dữ liệu cho hệ thống nhiều tenant. Lựa chọn phụ thuộc vào yêu cầu bảo mật, số lượng khách hàng, quy mô dữ liệu và khả năng của vector store.

| Chiến lược | Cách hoạt động | Phù hợp khi | Điểm cần cân nhắc |
|---|---|---|---|
| Một collection, lọc bằng metadata | Mọi tenant dùng chung collection; mỗi Document có **tenant_id** | Số tenant lớn, cần vận hành tập trung | Mọi truy vấn phải có bộ lọc tenant bắt buộc; cần kiểm tra cấu hình và chỉ mục |
| Collection hoặc namespace riêng cho tenant | Mỗi tenant có vùng dữ liệu riêng trong cùng dịch vụ | Muốn tăng mức cô lập và đơn giản hóa phạm vi tìm kiếm | Quản lý vòng đời nhiều namespace và định tuyến đúng tenant |
| Vector store hoặc cụm riêng | Tách hạ tầng dữ liệu cho từng tenant hoặc nhóm tenant | Yêu cầu cô lập cao, quy mô hoặc chính sách riêng | Chi phí, vận hành, sao lưu và nâng cấp phức tạp hơn |

Không có chiến lược nào tự động an toàn nếu định tuyến hoặc cấu hình sai. Với metadata filtering, một truy vấn thiếu điều kiện **tenant_id** có thể làm lộ dữ liệu chéo tenant. Với namespace riêng, ứng dụng vẫn phải xác minh namespace được chọn dựa trên danh tính đã xác thực. Với hạ tầng riêng, thông tin kết nối và quyền truy cập tới từng store cũng cần được bảo vệ.

Có thể dùng mô hình kết hợp: tenant thông thường ở chung collection nhưng tenant có yêu cầu cô lập cao được đặt trong namespace hoặc store riêng. Dù chọn mô hình nào, ứng dụng nên có một thành phần duy nhất chịu trách nhiệm ánh xạ tenant đã xác thực sang vùng dữ liệu tương ứng.

## 7. Quản lý thay đổi quyền và vòng đời metadata

Quyền truy cập có thể thay đổi sau khi tài liệu đã được embedding và lưu vào vector store. Ví dụ, nhân viên chuyển từ nhóm Finance sang nhóm Operations; tài liệu được chuyển sang trạng thái hạn chế; hoặc một hợp đồng hết hiệu lực. Nếu metadata không được cập nhật, retriever có thể tiếp tục trả về dữ liệu theo quyền cũ.

Cần xác định rõ cách xử lý các sự kiện sau:

- **Thay đổi thành viên nhóm:** lấy nhóm hiện hành từ hệ thống danh tính tại thời điểm truy vấn. Không dựa vào danh sách nhóm cũ được cache quá lâu.
- **Thay đổi ACL của tài liệu:** cập nhật metadata của tất cả chunk liên quan hoặc xóa và lập chỉ mục lại tài liệu.
- **Thu hồi quyền khẩn cấp:** có cơ chế vô hiệu hóa tài liệu hoặc chặn truy xuất ngay cả khi quá trình cập nhật embedding chưa hoàn tất.
- **Tài liệu hết hiệu lực:** cập nhật trạng thái hoặc khoảng hiệu lực để tài liệu cũ không còn xuất hiện trong kết quả.
- **Xóa dữ liệu:** xóa các vector và bản ghi liên quan theo **document_id**, tenant và phiên bản; kiểm tra cả bản sao, cache và chỉ mục phụ.

Metadata quyền của một chunk thường là ảnh chụp chính sách tại thời điểm lập chỉ mục. Nếu quyền thay đổi thường xuyên hoặc yêu cầu thu hồi tức thời, có thể cần kiểm tra ACL hiện hành sau khi truy xuất trước khi đưa nội dung vào context. Khi đó, bước kiểm tra bổ sung phải loại bỏ hoàn toàn các kết quả không còn hợp lệ.

Cache truy xuất cần được thiết kế theo danh tính và phạm vi quyền. Không dùng chung kết quả đã truy xuất giữa hai người dùng hoặc hai tenant nếu khóa cache không thể hiện đầy đủ các yếu tố ảnh hưởng tới quyền. Khi chính sách hoặc membership thay đổi, cần có cơ chế hết hạn hoặc vô hiệu hóa cache liên quan.

## 8. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ lọc theo tenant nhưng bỏ qua nhóm quyền | Người dùng trong cùng tenant có thể xem tài liệu riêng của nhóm khác | Kết hợp tenant với visibility, nhóm và owner theo chính sách |
| Tin **tenant_id** do client gửi | Người dùng có thể yêu cầu truy xuất dữ liệu tenant khác | Lấy tenant từ danh tính đã xác thực ở phía máy chủ |
| Chunk không kế thừa metadata ACL | Một phần nội dung có thể mất điều kiện bảo vệ | Kiểm tra metadata bắt buộc sau bước chia nhỏ và trước khi ghi vector |
| Dùng một chunk ghép nhiều nguồn có ACL khác nhau | Nội dung nhạy cảm có thể đi theo quyền rộng hơn | Giữ ranh giới tài liệu hoặc áp dụng chính sách hạn chế hơn |
| Chỉ lọc ở bước dựng prompt sau khi đã log hoặc rerank | Dữ liệu ngoài quyền có thể xuất hiện ở thành phần trung gian | Thực thi phạm vi ngay tại truy xuất và kiểm tra trước mỗi bước nhạy cảm |
| Không cập nhật metadata khi quyền thay đổi | Quyền cũ tiếp tục có hiệu lực trong chỉ mục | Đồng bộ ACL, hỗ trợ thu hồi và kiểm tra quyền hiện hành khi cần |
| Cache không gắn với phạm vi quyền | Kết quả của người dùng này có thể được trả cho người dùng khác | Phân vùng cache theo tenant, principal và phiên bản chính sách |
| Cho phép filter expression tùy ý từ client | Người dùng có thể bỏ điều kiện bắt buộc | Máy chủ biên dịch biểu thức từ các thuộc tính đã xác minh |

Một nguyên tắc hữu ích là mặc định từ chối (deny by default). Nếu thiếu **tenant_id**, metadata ACL không hợp lệ, không xác định được phạm vi hoặc vector store không thực thi được điều kiện bắt buộc, ứng dụng không nên mở rộng tìm kiếm để cố trả lời. Có thể trả về kết quả rỗng hoặc thông báo không thể truy xuất dữ liệu trong phạm vi hiện tại.

## 9. Kiểm thử phạm vi truy xuất

Kiểm thử metadata cần xác minh cả trường hợp được phép và trường hợp bị từ chối. Chỉ kiểm tra rằng một truy vấn trả về tài liệu mong muốn là chưa đủ; cần chứng minh tài liệu ngoài phạm vi không thể xuất hiện trong kết quả, context, citation hoặc cache.

Giả sử có hai tenant và hai nhóm trong tenant thứ nhất:

| Người dùng | Tenant | Nhóm | Tài liệu được phép |
|---|---|---|---|
| An | **tenant-42** | **finance** | Tài liệu dùng chung tenant và tài liệu chia sẻ với Finance |
| Bình | **tenant-42** | **operations** | Tài liệu dùng chung tenant và tài liệu chia sẻ với Operations |
| Chi | **tenant-77** | **finance** | Chỉ tài liệu thuộc **tenant-77** được cấp cho Chi |

Một bộ tình huống kiểm thử có thể gồm:

1. An truy vấn quy định tài chính: tài liệu được chia sẻ với Finance có thể xuất hiện.
2. Bình gửi câu hỏi có nội dung gần giống: tài liệu chỉ dành cho Finance không được xuất hiện trong kết quả của Bình.
3. Chi truy vấn cùng từ khóa: không được nhận tài liệu thuộc **tenant-42**, dù Chi cũng có nhóm Finance.
4. An thay đổi tham số tenant trong request: phạm vi vẫn phải lấy từ danh tính đã xác thực.
5. An bị gỡ khỏi nhóm Finance: tài liệu chỉ dành cho Finance phải biến mất theo chính sách thu hồi.
6. Một chunk thiếu **tenant_id** hoặc **access_groups** bắt buộc: chunk phải bị từ chối hoặc xử lý theo quy tắc an toàn đã định nghĩa.
7. Tài liệu hết hiệu lực hoặc đã bị xóa: không được xuất hiện trong truy xuất, context hay citation.
8. Kết quả được cache cho An: Bình không được nhận lại kết quả đó qua khóa cache dùng chung.

Nên kiểm tra danh sách ID và metadata của các Document truy xuất được, không chỉ kiểm tra câu trả lời cuối. Một mô hình có thể không nhắc đến nội dung trái quyền dù nội dung đó đã bị đưa vào prompt; kiểm tra câu trả lời vì thế không đủ để chứng minh hệ thống đã bảo vệ dữ liệu.

## 10. Quan sát pipeline mà không làm lộ dữ liệu

Để điều tra lỗi truy xuất, hệ thống cần ghi nhận các thông tin đủ để tái hiện quyết định lọc: tenant đã xác định, phiên bản chính sách, số lượng ứng viên trước và sau lọc, số kết quả được đưa vào context, ID truy vấn và trạng thái thực thi filter. Những thông tin này giúp phát hiện truy vấn thiếu filter, metadata không đồng nhất hoặc thay đổi quyền chưa được đồng bộ.

Không nên ghi toàn bộ nội dung chunk, prompt, token đăng nhập hoặc thông tin nhạy cảm vào log thông thường. Có thể ghi ID tài liệu, ID chunk, mã tenant đã được bảo vệ theo chính sách log, lý do loại bỏ và số lượng kết quả. Quyền xem log cũng cần được kiểm soát vì metadata có thể tiết lộ cấu trúc tổ chức hoặc sự tồn tại của tài liệu.

Với các lần truy vấn bị từ chối, log nên ghi nhận lý do ở mức phù hợp như **TENANT_SCOPE_MISMATCH**, **GROUP_NOT_ALLOWED**, **DOCUMENT_EXPIRED** hoặc **MISSING_REQUIRED_METADATA**. Tránh trả thông tin chi tiết về tài liệu bị cấm cho người dùng cuối, vì thông báo lỗi có thể vô tình xác nhận sự tồn tại của dữ liệu.

## 11. Checklist thiết kế metadata cho RAG nhiều tenant

Trước khi đưa pipeline vào vận hành, hãy xác minh:

- Mỗi Document và chunk đều có định danh tenant hợp lệ.
- Metadata quyền được tạo từ nguồn quản trị đáng tin cậy, không lấy từ nội dung do người dùng kiểm soát.
- Quy ước visibility, nhóm, owner và classification được định nghĩa rõ ràng.
- Mọi retriever và mọi nhánh tìm kiếm đều áp dụng điều kiện tenant và ACL bắt buộc.
- Bộ lọc nghiệp vụ của người dùng chỉ thu hẹp phạm vi đã được cấp quyền.
- Reranking, context builder, citation và cache chỉ nhận dữ liệu đã qua kiểm soát.
- Quy trình cập nhật, thu hồi và xóa quyền bao phủ toàn bộ chunk của tài liệu.
- Các tình huống truy cập chéo tenant, chéo nhóm và thiếu metadata đã được kiểm thử.
- Log đủ để điều tra nhưng không làm lộ nội dung nhạy cảm.

Metadata là cầu nối giữa mô hình dữ liệu của RAG và chính sách truy cập của ứng dụng. Khi tenant, nhóm quyền và phạm vi truy xuất được biểu diễn nhất quán trên Document và từng chunk, Spring AI có thể phối hợp với vector store để tìm đúng phần tri thức trong phạm vi được phép. Điều đó giúp hệ thống đưa bằng chứng phù hợp vào context, giữ khả năng truy nguyên nguồn và giảm nguy cơ rò rỉ dữ liệu giữa các khách hàng hoặc nhóm người dùng.
