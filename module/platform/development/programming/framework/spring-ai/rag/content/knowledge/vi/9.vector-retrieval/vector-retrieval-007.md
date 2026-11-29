# Kết hợp bộ lọc ngôn ngữ, phiên bản và phạm vi tài liệu

Vector search thường tìm những đoạn có nội dung gần với câu hỏi, nhưng độ tương đồng ngữ nghĩa không cho biết đoạn đó có đúng ngôn ngữ, đúng phiên bản hay thuộc phạm vi mà người hỏi được phép xem hay không. Một truy vấn tiếng Việt có thể tìm thấy tài liệu tiếng Anh; một câu hỏi về quy trình hiện hành có thể lấy bản đã hết hiệu lực; một người dùng có thể nhận được đoạn thuộc tenant hoặc dự án khác nếu metadata không được lọc đúng.

Trong Spring AI, `SearchRequest` cho phép truyền điều kiện lọc metadata cùng truy vấn vector. Để kết quả phù hợp, ứng dụng cần gắn metadata nhất quán khi lập chỉ mục và xây filter theo chính sách truy cập ở phía máy chủ khi truy vấn. Ngôn ngữ, phiên bản và phạm vi tài liệu nên được xem là các chiều lọc độc lập, sau đó kết hợp với tenant, nhóm quyền và trạng thái phát hành khi hệ thống yêu cầu.

## 1. Vì sao cần lọc trước khi xếp hạng kết quả?

Vector similarity đo mức gần nhau giữa embedding của câu hỏi và embedding của chunk. Nó không tự biết một chunk đã bị thu hồi, viết cho sản phẩm khác hoặc chỉ dành cho một nhóm nội bộ. Nếu truy vấn tìm `topK` trước rồi mới loại các kết quả không phù hợp, nhiều vị trí đầu có thể đã bị chiếm bởi tài liệu sai phạm vi. Kết quả cuối cùng khi đó vừa ít bằng chứng hơn, vừa có nguy cơ đưa nội dung không được phép vào bước xử lý tiếp theo.

Lọc metadata ngay trong truy vấn giúp vector store giới hạn tập ứng viên trước hoặc trong quá trình tìm kiếm, tùy implementation. Đây là cách ưu tiên để giảm kết quả sai phạm vi và bảo vệ dữ liệu. Ứng dụng vẫn có thể kiểm tra quyền lần nữa trước khi dựng context hoặc mở nguồn, đặc biệt khi quyền thay đổi nhanh hoặc provider không hỗ trợ đầy đủ điều kiện lọc.

Ba chiều chính của bài học:

| Chiều lọc | Câu hỏi cần trả lời | Metadata thường dùng |
|---|---|---|
| Ngôn ngữ | Người dùng cần nội dung bằng ngôn ngữ nào? | `language`, `locale` |
| Phiên bản | Phiên bản tài liệu hoặc chỉ mục nào đang có hiệu lực? | `document_version`, `index_version`, `is_current`, `status` |
| Phạm vi tài liệu | Tài liệu thuộc tổ chức, dự án, sản phẩm hoặc khu vực nào? | `tenant_id`, `project_id`, `product_id`, `document_scope` |

Trong hệ thống nhiều tenant hoặc có tài liệu hạn chế, cần thêm các trường quyền truy cập như `access_group` hoặc `classification`. Các điều kiện này thường là bắt buộc và phải được kết hợp với ba chiều trên.

## 2. Thiết kế metadata nhất quán khi lập chỉ mục

Filter chỉ hoạt động đáng tin cậy khi metadata có quy ước rõ ràng. Mỗi chunk nên kế thừa các thuộc tính phân loại và quyền từ tài liệu cha. Nếu một tài liệu có nhiều phiên bản hoặc nhiều ngôn ngữ, mỗi bản biểu diễn được lập chỉ mục phải mang đúng giá trị tương ứng.

Ví dụ một chunk có thể mang metadata:

```java
Map<String, Object> metadata = Map.of(
    "tenant_id", "tenant-42",
    "document_id", "refund-policy",
    "language", "vi",
    "document_version", "2026-03",
    "index_version", "rag-index-v3",
    "status", "published",
    "document_scope", "support",
    "project_id", "customer-portal",
    "access_group", "support-team"
);
```

Đây là ví dụ về schema metadata, không phải danh sách field bắt buộc của mọi ứng dụng. Chỉ lưu những thuộc tính thực sự có ý nghĩa trong miền dữ liệu. Tên field, kiểu dữ liệu và cách viết giá trị phải thống nhất giữa ingestion và retrieval.

Một số quy tắc thiết kế quan trọng:

- Dùng mã ngôn ngữ chuẩn như `vi`, `en`, `ja` hoặc locale có quy ước rõ như `pt-BR`; không trộn `Vietnamese`, `vn`, `vi-VN` trong cùng một field nếu không có bước chuẩn hóa.
- Lưu phiên bản tài liệu dưới dạng ID hoặc giá trị có thứ tự được định nghĩa rõ; không dựa vào so sánh chuỗi tùy ý để xác định bản mới nhất.
- Phân biệt `document_version` với `index_version`. Phiên bản tài liệu phản ánh nội dung nguồn; phiên bản index phản ánh embedding model, schema metadata hoặc cách chunking.
- Dùng field phạm vi có giá trị ổn định như tenant, project, product hoặc visibility. Tránh nhét nhiều ý nghĩa vào một chuỗi tự do khó lọc.
- Metadata quyền truy cập phải được sao chép hoặc liên kết nhất quán đến mọi chunk phát sinh từ tài liệu.
- Nếu metadata không có giá trị, quy định rõ là bỏ field, dùng trạng thái riêng hay đánh dấu `unknown`; đừng mặc định coi thiếu metadata là tài liệu công khai.

## 3. Lọc theo ngôn ngữ

Một kho tri thức có thể chứa nhiều bản dịch của cùng một tài liệu. Khi người dùng hỏi bằng tiếng Việt, hệ thống thường ưu tiên chunk `language = vi`; khi hỏi bằng tiếng Anh, ưu tiên `en`. Việc lọc theo ngôn ngữ giúp tránh trộn thuật ngữ, đơn vị, tên trường hoặc cách diễn đạt giữa các bản dịch.

### Chuẩn hóa ngôn ngữ

Ngôn ngữ nên được xác định từ metadata nguồn hoặc quy trình nhận diện có kiểm soát khi nạp tài liệu. Không nên suy ra ngôn ngữ chỉ từ tên tệp nếu tên đó không được bảo đảm theo quy ước. Nếu dùng mã BCP 47, hãy thống nhất cách lưu locale và quy tắc fallback. Ví dụ `pt-BR` có thể được xử lý theo chính sách fallback sang `pt`, nhưng chỉ khi sản phẩm cho phép dùng nội dung tiếng Bồ Đào Nha nói chung.

Ngôn ngữ câu hỏi có thể đến từ lựa chọn người dùng trong giao diện, cấu hình hồ sơ hoặc bước nhận diện ngôn ngữ. Nếu nhận diện tự động, nên có giá trị tin cậy và quy tắc xử lý câu hỏi ngắn, câu hỏi trộn ngôn ngữ hoặc chứa nhiều mã kỹ thuật.

### Chính sách fallback

Không nên tự động bỏ filter ngôn ngữ ngay khi không tìm thấy kết quả. Hãy xác định thứ tự fallback phù hợp với sản phẩm:

1. Tìm trong ngôn ngữ người dùng đã chọn hoặc ngôn ngữ được xác định.
2. Nếu không có đủ bằng chứng, thử ngôn ngữ fallback được sản phẩm cho phép, ví dụ ngôn ngữ mặc định của tổ chức.
3. Giữ nguyên các filter bắt buộc về tenant, quyền, phiên bản và phạm vi trong mọi lần thử.
4. Ghi nhận kết quả đến từ ngôn ngữ khác và trình bày rõ với người dùng nếu điều đó ảnh hưởng khả năng hiểu.
5. Nếu không có nguồn phù hợp, báo thiếu dữ liệu thay vì âm thầm mở rộng sang mọi ngôn ngữ.

Fallback không được làm yếu điều kiện phân quyền. Ví dụ, tìm tài liệu tiếng Anh thay cho tiếng Việt có thể chấp nhận được; tìm tài liệu của tenant khác thì không.

## 4. Lọc theo phiên bản tài liệu và phiên bản chỉ mục

Tài liệu có thể được cập nhật, thay thế hoặc thu hồi. Nếu mọi phiên bản đều nằm trong vector store và truy vấn không có điều kiện phiên bản, mô hình có thể nhận cả quy định cũ lẫn quy định mới. Điều này đặc biệt nguy hiểm với chính sách, quy trình vận hành, điều khoản hợp đồng hoặc hướng dẫn bảo mật.

Nên phân biệt:

| Field | Ý nghĩa | Ví dụ |
|---|---|---|
| `document_version` | Phiên bản nội dung do hệ thống nguồn quản lý | `2026-03`, revision ID |
| `status` | Trạng thái nghiệp vụ của tài liệu | `draft`, `published`, `retired` |
| `valid_from`, `valid_to` | Khoảng thời gian hiệu lực nếu nguồn có quy định | Ngày bắt đầu và kết thúc |
| `index_version` | Phiên bản pipeline hoặc schema vector | `rag-index-v3` |
| `embedding_model` | Model tạo vector | Tên model và phiên bản |

`document_version` mới nhất không nhất thiết là phiên bản đang có hiệu lực. Một bản nháp vừa tạo có thể có timestamp mới hơn nhưng chưa được phê duyệt. Vì vậy, trạng thái `published` hoặc một con trỏ `active_version` được quản lý ở nguồn có thẩm quyền thường đáng tin hơn việc chọn chuỗi version lớn nhất.

Với tài liệu có thời hạn hiệu lực, truy vấn có thể lọc `valid_from` và `valid_to` theo thời điểm cần tra cứu. Nếu người dùng hỏi về quy định tại một ngày trong quá khứ, phải dùng thời điểm đó làm tham số nghiệp vụ thay vì luôn lọc theo ngày hiện tại. Cú pháp so sánh ngày và kiểu metadata ngày tháng cần được xác nhận theo vector store.

`index_version` là chiều khác. Khi thay embedding model hoặc quy tắc chunking, không nên trộn vector tạo từ các không gian embedding không tương thích. Hãy lập chỉ mục mới, kiểm tra rồi chuyển con trỏ phiên bản đang hoạt động. Filter truy vấn cần giới hạn vào index version đang phục vụ.

## 5. Lọc theo phạm vi tài liệu

Phạm vi tài liệu thể hiện bối cảnh mà nội dung được phép áp dụng hoặc được phép tìm kiếm. Một ứng dụng RAG cho nhiều tổ chức có thể phân chia theo tenant; một hệ thống nội bộ có thể phân chia theo dự án, phòng ban, sản phẩm, khu vực hoặc mức độ công khai.

Ví dụ:

| Field | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| `tenant_id` | `tenant-42` | Tổ chức sở hữu dữ liệu |
| `project_id` | `customer-portal` | Dự án mà tài liệu áp dụng |
| `product_id` | `billing` | Sản phẩm liên quan |
| `document_scope` | `support` | Phạm vi sử dụng nghiệp vụ |
| `classification` | `internal` | Mức phân loại thông tin |
| `access_group` | `support-team` | Nhóm được phép đọc |

Một câu hỏi về sản phẩm Billing trong dự án Customer Portal có thể cần filter cả `project_id` và `product_id`. Nếu người dùng thuộc nhóm Support, điều kiện quyền cần giới hạn vào tài liệu mà nhóm đó được phép đọc. Tên field và giá trị phải đến từ danh mục chuẩn của ứng dụng; không lấy chuỗi tùy ý từ câu hỏi để tạo filter.

### Phân biệt phạm vi áp dụng và quyền đọc

`document_scope` mô tả tài liệu áp dụng cho bối cảnh nào; `access_group` mô tả ai được phép đọc. Hai ý này không giống nhau. Một tài liệu có thể áp dụng cho mọi dự án nhưng chỉ nhóm Security được đọc; một tài liệu khác có thể công khai cho toàn công ty nhưng chỉ áp dụng cho một sản phẩm.

Không dùng một field `scope` chung để vừa biểu diễn dự án, vừa biểu diễn phân quyền, vừa biểu diễn loại tài liệu. Việc tách field giúp truy vấn dễ kiểm tra và tránh vô tình mở rộng quyền khi một giá trị nghiệp vụ thay đổi.

## 6. Kết hợp nhiều điều kiện trong SearchRequest

Spring AI cho phép truyền biểu thức filter vào `SearchRequest`. Ví dụ dưới đây dùng các điều kiện so sánh scalar minh họa:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .similarityThreshold(0.70)
    .filterExpression(
        "tenant_id == 'tenant-42' && " +
        "language == 'vi' && " +
        "status == 'published' && " +
        "index_version == 'rag-index-v3' && " +
        "project_id == 'customer-portal'"
    )
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Đây là ví dụ minh họa cú pháp filter theo abstraction của Spring AI. Các toán tử, cách biểu diễn chuỗi, ngày tháng, mảng và metadata lồng nhau có thể khác theo vector store và phiên bản integration. Hãy kiểm tra tài liệu của implementation đang dùng và thử các điều kiện trên dữ liệu thật trước khi phát hành. `similarityThreshold` cũng cần hiệu chỉnh theo embedding model và thang điểm của provider.

Trong ứng dụng thật, không viết cứng tenant hoặc nhóm quyền như ví dụ. Hãy lấy tenant, danh tính và quyền từ security context đã xác thực; lấy ngôn ngữ từ chính sách truy vấn; lấy index version đang hoạt động từ cấu hình hoặc registry có thẩm quyền. Một service có thể chịu trách nhiệm tạo filter:

```java
public SearchRequest buildRequest(
        String question,
        AuthenticatedPrincipal principal,
        RetrievalPolicy policy) {

    String trustedFilter = filterFactory.forPrincipalAndPolicy(
        principal,
        policy
    );

    return SearchRequest.builder()
        .query(question)
        .topK(policy.topK())
        .filterExpression(trustedFilter)
        .build();
}
```

`AuthenticatedPrincipal`, `RetrievalPolicy` và `filterFactory` là các thành phần do ứng dụng định nghĩa. `filterFactory` cần kiểm tra quyền, chuẩn hóa giá trị và tạo biểu thức phù hợp với dialect của vector store. Không nhận trực tiếp biểu thức filter từ client và không nối nguyên văn đầu vào người dùng vào biểu thức; làm vậy có thể gây lỗi cú pháp hoặc mở rộng điều kiện ngoài ý muốn.

Nếu người dùng thuộc nhiều nhóm quyền, biểu thức có thể cần điều kiện OR giữa các nhóm hợp lệ, kết hợp AND với tenant và trạng thái. Cách biểu diễn danh sách, toán tử `IN` hoặc các nhánh OR phải được xác minh theo provider. Với provider không hỗ trợ lọc mảng hoặc biểu thức phức tạp, có thể chuẩn hóa quan hệ quyền thành các bản ghi metadata phù hợp, dùng collection riêng hoặc bổ sung bước kiểm tra quyền theo ID trước khi dựng context. Mọi phương án phải giữ nguyên nguyên tắc không trả nội dung ngoài quyền.

## 7. Xây dựng chính sách truy vấn từ danh tính và ngữ cảnh

Một filter hoàn chỉnh thường được tạo từ nhiều nguồn tin cậy khác nhau:

| Thành phần filter | Nguồn giá trị | Có thể do client tự quyết định? |
|---|---|---|
| `tenant_id` | Token hoặc security context đã xác thực | Không |
| `access_group` | Quyền đã được máy chủ kiểm tra | Không |
| `language` | Lựa chọn người dùng hoặc kết quả nhận diện đã qua quy tắc | Có thể chọn trong danh sách được hỗ trợ |
| `index_version` | Registry/cấu hình triển khai | Không |
| `status` | Chính sách truy xuất, thường chỉ `published` | Không |
| `project_id`, `product_id` | Ngữ cảnh nghiệp vụ đã xác minh | Chỉ trong phạm vi người dùng có quyền |
| `valid_at` | Thời điểm nghiệp vụ được yêu cầu | Có thể yêu cầu ngày quá khứ nếu chính sách cho phép |

Không nên để client gửi một object metadata tùy ý rồi dùng trực tiếp làm filter. Một client có thể sửa `tenant_id`, `access_group` hoặc `status` để cố truy cập tài liệu khác. Máy chủ cần kiểm tra từng tham số theo danh tính, vai trò và ngữ cảnh nghiệp vụ.

Đối với câu hỏi yêu cầu dữ liệu hiện hành, chính sách thường lọc `status = published` và index version đang hoạt động. Đối với câu hỏi lịch sử, service có thể cho phép chọn `document_version` hoặc `valid_at` cụ thể, nhưng chỉ sau khi xác thực người dùng có quyền xem phiên bản đó.

## 8. Thứ tự lọc, fallback và kiểm tra quyền

Một luồng truy xuất có thể thực hiện theo trình tự:

1. Xác thực người dùng và lấy tenant, nhóm quyền cùng phạm vi nghiệp vụ từ máy chủ.
2. Xác định ngôn ngữ truy vấn và phiên bản/index đang hoạt động.
3. Tạo filter bắt buộc cho tenant, quyền, trạng thái và phạm vi tài liệu.
4. Thêm điều kiện ngôn ngữ và thời điểm/phiên bản theo chính sách.
5. Gọi `VectorStore.similaritySearch` với `SearchRequest` có filter.
6. Kiểm tra quyền và phiên bản nguồn lần nữa nếu hệ thống yêu cầu kiểm soát bổ sung.
7. Loại trùng, xếp hạng và dựng context trong giới hạn token.
8. Giữ metadata nguồn để câu trả lời có thể dẫn chứng và mở đúng tài liệu.

Nếu tìm kiếm ngôn ngữ ưu tiên không đủ kết quả, có thể chạy truy vấn fallback. Mỗi lần chạy phải giữ nguyên các điều kiện bắt buộc về tenant, ACL, phạm vi, trạng thái và index version. Không được fallback bằng cách bỏ toàn bộ filter rồi chọn các kết quả gần nhất.

Kiểm tra quyền sau truy xuất là lớp phòng vệ bổ sung. Nó không thay thế filter ở vector store: nếu chỉ lấy `topK` toàn kho rồi loại các kết quả không có quyền, kết quả hợp lệ có thể không còn đủ do các vị trí đầu đã bị chiếm. Với kho lớn, cách này còn gây lãng phí truy vấn và có thể làm rò rỉ metadata qua log hoặc thời gian xử lý.

## 9. Đánh giá hiệu quả của filter

Filter quá rộng có thể trả tài liệu sai ngôn ngữ hoặc sai phạm vi. Filter quá hẹp có thể loại bỏ bằng chứng cần thiết. Vì vậy, cần đánh giá cả tính đúng đắn về quyền lẫn chất lượng retrieval.

| Kiểm tra | Cách đánh giá | Kết quả mong đợi |
|---|---|---|
| Ngôn ngữ | Cùng câu hỏi chạy với `vi` và `en` | Chỉ lấy bản ngôn ngữ được yêu cầu hoặc fallback đã cho phép |
| Phiên bản | Lưu cả bản draft, published và retired | Truy vấn thông thường chỉ lấy bản đang có hiệu lực |
| Phạm vi | Tạo tài liệu cho nhiều project/product | Kết quả chỉ thuộc phạm vi nghiệp vụ được yêu cầu |
| Tenant | Chạy cùng câu hỏi bằng hai danh tính tenant khác nhau | Không có chunk của tenant kia xuất hiện |
| ACL | Thử người dùng thuộc và không thuộc access group | Người không có quyền không nhận nội dung hoặc metadata nhạy cảm |
| Fallback | Không có kết quả ở ngôn ngữ ưu tiên | Fallback giữ nguyên tenant, ACL, phiên bản và scope |
| Metadata thiếu | Tạo chunk thiếu field bắt buộc | Chunk bị loại hoặc chuyển trạng thái kiểm tra, không mặc định công khai |
| Nguồn dẫn | Mở citation từ kết quả | Nguồn trỏ đúng phiên bản và người dùng có quyền xem |

Nên có các chỉ số theo dõi như tỷ lệ truy vấn không có kết quả sau filter, tỷ lệ fallback, phân bố kết quả theo ngôn ngữ, số chunk bị loại do trạng thái hoặc phạm vi, độ trễ filter và Evidence Recall@k trên tập câu hỏi gắn nhãn. Log nên dùng ID và trạng thái đã được kiểm soát, tránh ghi nội dung tài liệu nhạy cảm.

## 10. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không tìm thấy tài liệu dù có trong kho | Giá trị metadata không chuẩn hóa hoặc filter sai kiểu | Kiểm tra schema, kiểu dữ liệu và giá trị thực tế của chunk |
| Kết quả trộn tiếng Việt và tiếng Anh | Không lọc ngôn ngữ hoặc locale không thống nhất | Chuẩn hóa mã ngôn ngữ và xác định fallback rõ ràng |
| Truy xuất ra bản cũ | Không lọc status/version hoặc bản cũ chưa được thu hồi | Dùng trạng thái phát hành và active version có thẩm quyền |
| Kết quả của dự án khác xuất hiện | Thiếu project/product scope hoặc metadata bị gắn sai | Bổ sung filter phạm vi và kiểm tra inheritance metadata |
| Người dùng nhận tài liệu ngoài quyền | Filter ACL lấy từ client hoặc không áp dụng tại retrieval | Tạo điều kiện quyền từ security context phía máy chủ |
| Fallback trả kết quả ngoài tenant | Nhánh fallback bỏ điều kiện bắt buộc | Dùng chung policy bắt buộc cho mọi lần thử |
| Filter chạy được ở môi trường này nhưng lỗi ở provider khác | Dialect hoặc kiểu metadata không tương thích | Kiểm thử filter theo từng vector store implementation |
| Kết quả ít sau khi thêm nhiều điều kiện | Filter quá hẹp hoặc metadata thiếu | Phân tích từng điều kiện; chỉ nới điều kiện tùy chọn theo policy |

Khi điều tra truy vấn rỗng, hãy kiểm tra từng điều kiện trên một tập dữ liệu thử nghiệm có kiểm soát. Không khắc phục bằng cách tự động bỏ filter bảo mật hoặc tenant. Nếu metadata sai từ ingestion, sửa nguồn dữ liệu và lập chỉ mục lại theo quy trình; không dùng một truy vấn rộng để che lỗi phân loại.

## 11. Quy trình áp dụng trong ứng dụng Spring AI

Khi thiết kế retrieval, hãy định nghĩa schema metadata trước khi nạp tài liệu. Xác định ngôn ngữ được hỗ trợ, cách phát hành phiên bản, phạm vi nghiệp vụ và mô hình quyền. Gắn metadata đó vào mọi chunk, sau đó xây một `RetrievalPolicy` để chuyển danh tính và lựa chọn hợp lệ thành filter expression. Dùng `SearchRequest` truyền filter cùng `query`, `topK` và threshold đã được đánh giá.

Trong môi trường thử nghiệm, tạo các tài liệu có cùng nội dung nhưng khác ngôn ngữ, phiên bản, project và tenant. Chạy các truy vấn bằng nhiều principal và kiểm tra không có kết quả sai phạm vi. Bổ sung các ca thiếu metadata, fallback ngôn ngữ, câu hỏi lịch sử và tài liệu bị thu hồi. Cuối cùng, đánh giá Evidence Recall@k và citation correctness để bảo đảm filter không loại mất bằng chứng hợp lệ.

Khi kết hợp đúng bộ lọc ngôn ngữ, phiên bản và phạm vi tài liệu, vector retrieval của Spring AI có thể trả về những đoạn vừa gần nghĩa với câu hỏi vừa phù hợp với ngữ cảnh và quyền truy cập. Đây là nền tảng để RAG cung cấp câu trả lời đúng phiên bản, đúng đối tượng và có nguồn dẫn kiểm chứng được.
