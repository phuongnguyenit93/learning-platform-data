# Data inventory là gì?

> **Chương:** Khám phá và lập bản đồ dữ liệu  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch, quyền của chủ thể đến Privacy by Design, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Đối tượng:** Product/Business Analyst, Data Engineer, Backend Developer, Security, Privacy/Legal, Operations và người quản trị dữ liệu.  
> **Mục tiêu:** Hiểu **data inventory (kiểm kê dữ liệu)**, biết lập một bản kiểm kê có ích cho bảo vệ quyền riêng tư và duy trì nó khi hệ thống thay đổi.

## 1. Định nghĩa: Data inventory là gì?

**Data inventory (bản kiểm kê dữ liệu)** là một danh mục được quản lý có cấu trúc, ghi lại **tổ chức đang có hoặc xử lý những tập dữ liệu nào, dữ liệu liên quan tới ai, nằm ở đâu, đến từ đâu, dùng để làm gì, ai chịu trách nhiệm, ai có thể truy cập hoặc nhận dữ liệu, được giữ trong bao lâu và kết thúc xử lý như thế nào**.

Đối với bảo vệ quyền riêng tư, data inventory không dừng ở bảng danh sách cơ sở dữ liệu. Một kho có thể chứa dữ liệu cá nhân trong file xuất, log, email, ảnh, hàng đợi, hệ thống phân tích, nhà cung cấp và bản sao lưu. Ngay cả khi một hệ thống không lưu họ tên, định danh tài khoản, mã thiết bị, lịch sử hành vi hoặc các trường có thể kết hợp để nhận diện cá nhân vẫn cần được xem xét.

**Ví dụ:** Một ứng dụng đăng ký hội thảo có bảng đăng ký với tên và email, dịch vụ gửi vé qua nhà cung cấp email, log API, dashboard phân tích, tệp CSV từng được nhân viên tải xuống và bản sao lưu. Tất cả có thể là **điểm cần kiểm kê**, dù người dùng chỉ nhìn thấy một biểu mẫu đăng ký.

Một inventory tốt trả lời được sáu câu hỏi vận hành:

1. **Dữ liệu nào?** Nhóm trường dữ liệu, loại dữ liệu cá nhân, mức nhạy cảm theo bối cảnh, định dạng.
2. **Của ai?** Người dùng, khách chưa đăng nhập, nhân viên, người nhận hàng, ứng viên, người được nhắc đến trong nội dung tự do.
3. **Vì sao?** Mục đích cụ thể và hoạt động xử lý, kể cả mục đích thứ cấp như phân tích hoặc tiếp thị.
4. **Ở đâu và qua ai?** Nguồn, hệ thống đang giữ hoặc truy cập, luồng chia sẻ, nhà cung cấp và bản sao.
5. **Đến khi nào?** Thời điểm bắt đầu giữ, quy tắc lưu giữ, nơi xóa/ẩn danh, ngoại lệ và bản sao lưu.
6. **Ai chịu trách nhiệm và bằng chứng gì?** Chủ sở hữu nghiệp vụ, người quản trị kỹ thuật, trạng thái xác minh, lịch cập nhật, rủi ro còn mở.

Data inventory là **tài liệu và quy trình liên tục**, không phải một lần xuất danh sách bảng rồi lưu trong spreadsheet. Nếu không có chủ sở hữu và cơ chế cập nhật, inventory có thể lỗi thời ngay sau lần phát hành tiếp theo.

### Kết quả học tập mong đợi

Sau bài này, bạn có thể:

- Phân biệt data inventory với data catalog, data mapping, data lineage, danh mục tài sản và hồ sơ hoạt động xử lý (ROPA) khi áp dụng.
- Xác định mức độ chi tiết phù hợp để kiểm kê mà không tự sao chép dữ liệu cá nhân.
- Tạo bản ghi kiểm kê tối thiểu cho một tập dữ liệu và bổ sung trường phục vụ mục đích, quyền chủ thể, chia sẻ, lưu giữ, xóa.
- Lập quy trình kiểm kê theo hệ thống, luồng và nhóm chủ thể; đối chiếu với vận hành thực tế.
- Tìm những điểm bị bỏ sót như SDK, log, cache, dữ liệu phi cấu trúc, môi trường thử nghiệm, tệp xuất và nhà cung cấp.
- Dùng inventory làm đầu vào của Privacy by Design, đánh giá tác động quyền riêng tư và kiểm soát thay đổi.

## 2. Vì sao data inventory quan trọng trong Data Protection Privacy?

Không thể bảo vệ, giảm thu thập hoặc xóa đúng dữ liệu nếu tổ chức **không biết dữ liệu đang tồn tại ở những đâu**. Những vấn đề tưởng chừng độc lập thường có cùng nguyên nhân: thiếu cái nhìn đáng tin cậy về tập dữ liệu và hành trình của chúng.

| Tình huống | Khi không có kiểm kê đáng tin cậy | Inventory hỗ trợ thế nào? |
| --- | --- | --- |
| Người dùng yêu cầu xem hoặc xóa dữ liệu | Chỉ tìm được dữ liệu trong bảng tài khoản, bỏ sót dữ liệu ở nhà cung cấp và file xuất | Liệt kê tập dữ liệu liên quan tới chủ thể, nơi lưu, chủ sở hữu và điểm cần kiểm tra |
| Product đề xuất thêm trường ngày sinh | Không biết dữ liệu này đã được lấy ở đâu, vì mục đích gì | So sánh mục đích, dữ liệu hiện có và cách làm ít dữ liệu hơn |
| Phát hiện sự cố rò rỉ hệ thống hỗ trợ | Mất thời gian xác định dữ liệu, nhóm người và bên nhận liên quan | Hỗ trợ khoanh vùng ban đầu và tìm đội chịu trách nhiệm, sau đó xác minh bằng bằng chứng sự cố |
| Nhà cung cấp mới cần dữ liệu khách hàng | Không biết chính xác dữ liệu nào sẽ đi ra ngoài, có dữ liệu nhạy cảm không | Mô tả tập dữ liệu và mục đích, nối sang data flow và quy trình đánh giá bên nhận |
| Cần xây dựng quy tắc lưu giữ/xóa | Mỗi đội đặt thời hạn riêng, có bản sao không được xử lý | Tìm nơi lưu và các bên liên quan để triển khai, kiểm chứng quy tắc |
| Chuẩn bị PIA/DPIA | Danh mục chủ thể, hoạt động xử lý và luồng dữ liệu thiếu bằng chứng | Cung cấp đầu vào để phân tích tính cần thiết, tương xứng, rủi ro và biện pháp |
| Thêm dashboard hoặc mô hình AI | Không rõ dữ liệu huấn luyện, phân tích hoặc suy luận được lấy từ đâu | Theo dõi nguồn, mục đích, quyền truy cập, thời hạn và khả năng dùng lại |

**Inventory không tự chứng minh một hoạt động xử lý là hợp pháp hoặc an toàn.** Nó tạo ra bản đồ thông tin để Product, Legal/Privacy, Security và Engineering đặt câu hỏi, triển khai kiểm soát và kiểm tra các điều kiện áp dụng.

## 3. Những khái niệm dễ nhầm với data inventory

Các công cụ có thể tích hợp nhiều chức năng, nhưng mục đích từng khái niệm khác nhau.

| Khái niệm | Trọng tâm | Kết quả thường thấy | Quan hệ với data inventory |
| --- | --- | --- | --- |
| **Data inventory** | Những tập dữ liệu nào đang được xử lý, ai chịu trách nhiệm, mục đích, chủ thể, nơi lưu, lưu giữ | Danh mục tập dữ liệu có chủ sở hữu và metadata phục vụ quản trị | Nền tảng cho việc nhận diện và quản lý dữ liệu |
| **Data catalog** | Tìm kiếm, hiểu và tái sử dụng tài sản dữ liệu, schema, thuật ngữ và chất lượng | Catalog kỹ thuật có bảng, cột, mô tả, tags, chủ sở hữu | Có thể cung cấp nhiều metadata cho inventory nhưng không mặc định đủ nghĩa vụ privacy |
| **Data mapping / Data flow map** | Dữ liệu di chuyển và biến đổi giữa nguồn, xử lý, nơi nhận | Sơ đồ node/edge, các luồng vào–ra, điểm chia sẻ | Trả lời rõ câu “dữ liệu đi đâu?” dựa trên các mục trong inventory |
| **Data lineage** | Nguồn gốc, phép biến đổi, sự phụ thuộc giữa tập dữ liệu | Dòng dữ liệu cấp bảng/cột/job từ nguồn đến sản phẩm đầu ra | Hỗ trợ truy vết bản sao, dữ liệu dẫn xuất và mức lan truyền |
| **Processing activity record / ROPA** | Hồ sơ hoạt động xử lý theo chế độ pháp lý áp dụng | Hoạt động/mục đích, nhóm chủ thể, người nhận, thời hạn, biện pháp, các trường luật yêu cầu | Inventory có thể cấp dữ liệu nhưng ROPA có cấu trúc/nghĩa vụ riêng |
| **IT asset inventory / CMDB** | Máy chủ, ứng dụng, tài khoản hạ tầng, tài sản và quan hệ cấu hình | Danh sách tài sản, chủ quản, môi trường, vòng đời thiết bị | Cho biết nơi dữ liệu có thể tồn tại nhưng không đủ để suy ra loại/mục đích dữ liệu |
| **Data classification** | Xếp loại dữ liệu theo độ nhạy, mức bảo vệ hoặc chính sách | Nhãn internal/confidential/restricted hoặc loại dữ liệu cá nhân | Là một thuộc tính và biện pháp của inventory |

**Ví dụ khác biệt:** CMDB ghi “server-analytics-01” và đội vận hành; data catalog ghi bảng “event_stream” với các cột; inventory ghi “sự kiện hành vi gắn với mã phiên”, mục đích, nhóm chủ thể, nguồn, thời hạn, người nhận; data map thể hiện luồng website → collector → kho phân tích → dashboard.

Đừng cố biến một danh sách trường trong database thành ROPA bằng cách đổi tên. Ngược lại, một hồ sơ hoạt động xử lý ở mức nghiệp vụ có thể chưa đủ chi tiết để kỹ sư xác minh dữ liệu trong log, job hoặc backup. Hai lớp cần liên kết với nhau.

## 4. Chọn đơn vị kiểm kê và mức độ chi tiết

Trước khi điền hàng trăm dòng, xác định **đơn vị của một hàng** để các nhóm nhập dữ liệu nhất quán. Có ba mức thường gặp:

| Mức | Ví dụ | Phù hợp khi nào? |
| --- | --- | --- |
| **Hệ thống / dịch vụ** | Hệ thống CRM, hệ thống giao hàng, nền tảng phân tích | Bắt đầu khám phá phạm vi và xác định đầu mối; chưa đủ để mô tả mỗi mục đích |
| **Tập dữ liệu / data asset** | Hồ sơ khách hàng, đơn hàng, log đăng nhập, sự kiện hành vi | Mức trung tâm của inventory, cân bằng mức chi tiết và khả năng duy trì |
| **Trường dữ liệu hoặc phần tử nhạy cảm** | Email, IP, mã thiết bị, địa chỉ giao hàng, kết quả học tập | Cần khi trường có mục đích, rủi ro, thời hạn hoặc quyền truy cập riêng |

Ngoài ra, phải nhận diện **hoạt động xử lý** như đăng ký tài khoản, gửi hóa đơn, chống gian lận, marketing. Một hoạt động có thể dùng nhiều tập dữ liệu; một tập dữ liệu có thể được dùng trong nhiều hoạt động. Có thể lưu quan hệ này bằng bảng liên kết hoặc trường danh sách. Nếu chỉ có một dòng “dữ liệu khách hàng” cho mọi mục đích, rất khó phát hiện việc tái sử dụng ngoài dự kiến.

### Nguyên tắc xác định ranh giới một tập dữ liệu

- Tập hợp các trường có **mục đích, chủ sở hữu, người truy cập, nơi lưu và chu kỳ xử lý** tương đối giống nhau.
- Tách thành bản ghi riêng nếu dữ liệu có điều kiện pháp lý, mức nhạy cảm, bên nhận hoặc thời hạn lưu khác đáng kể.
- Liên kết dữ liệu dẫn xuất, bản sao và báo cáo bằng mã tham chiếu; không tự giả định chúng luôn có cùng căn cứ hoặc thời hạn với nguồn.
- Giữ thông tin **metadata**, tránh sao chép bản ghi khách hàng, token hoặc giá trị bí mật vào inventory.
- Khi chưa rõ có nên tách, chọn mức dữ liệu đủ để quyết định và kiểm thử, ghi giả định rồi rà soát.

## 5. Một bản ghi data inventory nên có những gì?

Thông tin tối thiểu phải phục vụ **khám phá, vận hành và quyền riêng tư**, không phải gom càng nhiều metadata càng tốt. Có thể triển khai trước những trường chủ chốt rồi mở rộng theo rủi ro.

### 5.1. Trường định danh và trách nhiệm

| Trường | Ý nghĩa | Ví dụ minh họa |
| --- | --- | --- |
| **Inventory ID** | Mã duy nhất, ổn định để liên kết sơ đồ, test, tài liệu | INV-REG-001 |
| **Tên tập dữ liệu** | Tên dễ hiểu, mô tả nội dung thay vì chỉ tên bảng | Đăng ký hội thảo |
| **Mô tả và phạm vi** | Tập dữ liệu gồm gì và không gồm gì | Tên, email, mã vé; không gồm thanh toán |
| **Business owner** | Người chịu trách nhiệm về mục đích và vòng đời nghiệp vụ | Đầu mối vận hành sự kiện |
| **Technical custodian** | Người biết vị trí, luồng và triển khai kiểm soát | Nhóm Backend/Data |
| **Hệ thống lưu/xử lý** | Tên dịch vụ, môi trường và hệ thống phụ | Registration API, database chính |
| **Trạng thái và bằng chứng** | Đã xác minh/chưa xác minh, ngày rà soát, tài liệu chứng minh | Confirmed qua data flow và schema review |

### 5.2. Trường bảo vệ quyền riêng tư

| Trường | Câu hỏi cần trả lời | Ví dụ minh họa |
| --- | --- | --- |
| **Nhóm chủ thể** | Dữ liệu liên quan đến ai? | Người tham dự, người mua vé hộ |
| **Loại dữ liệu cá nhân** | Có định danh trực tiếp/gián tiếp, dữ liệu nhạy cảm hoặc dữ liệu suy luận không? | Email, mã vé, trạng thái tham dự |
| **Nguồn dữ liệu** | Cá nhân nhập, bên khác cung cấp, thiết bị quan sát hay hệ thống suy luận? | Biểu mẫu đăng ký hoặc người đăng ký hộ |
| **Hoạt động và mục đích xử lý** | Vì sao dữ liệu được lấy và sử dụng? Có mục đích phụ không? | Gửi vé, xác nhận tham dự; tiếp thị là mục đích riêng |
| **Căn cứ và điều kiện xử lý** | Theo quy định áp dụng, căn cứ/điều kiện nào đã được xác minh? | Chưa xác minh — chuyển Legal/Privacy |
| **Minh bạch và quyền của chủ thể** | Thông báo ở đâu? Khi có yêu cầu, tìm bản ghi bằng cách nào? | Thông báo ở form, kênh hỗ trợ |
| **Bên nhận / chia sẻ** | Ai nhận dữ liệu, để làm gì, ở môi trường hoặc khu vực nào? | Nhà cung cấp gửi email giao dịch |
| **Quyền truy cập / phân loại** | Ai được xem, sửa, xuất; có mức bảo vệ nào? | Nhân viên hỗ trợ được phân quyền |
| **Retention / deletion** | Thời hạn, điểm bắt đầu đếm, nơi xóa và ngoại lệ? | Theo chính sách đã được phê duyệt; gồm bản sao |
| **Biện pháp và rủi ro** | Kiểm soát nào áp dụng và điểm chưa giải quyết nào cần đánh giá? | Giới hạn xuất danh sách, giảm log, kiểm tra xóa |

Đừng tự điền **“consent”** cho mọi mục đích chỉ vì hệ thống có checkbox. Căn cứ, tính tương xứng, quyền cá nhân và thời hạn phản hồi phải được xác định theo luật áp dụng và trường hợp thực tế. Inventory nên có trạng thái **chưa xác minh** thay vì tạo ra kết luận pháp lý không có bằng chứng.

### 5.3. Độ tin cậy của metadata cũng cần được quản lý

Với từng thông tin quan trọng, ghi nguồn bằng chứng: cấu hình đang chạy, định nghĩa schema, bản chụp API có kiểm soát, tài liệu đã phê duyệt, hợp đồng hoặc xác nhận của owner. Phân biệt:

- **Declared:** Chủ sở hữu hoặc tài liệu khẳng định có dữ liệu/luồng.
- **Observed:** Công cụ hoặc hoạt động rà soát đã quan sát metadata/luồng thực tế.
- **Verified:** Người có thẩm quyền đã đối chiếu cả nguồn và mục đích, giải quyết khác biệt.
- **Unverified / stale:** Chưa được xác nhận hoặc đã quá thời điểm rà soát dự kiến.

Không dùng máy móc các trạng thái này để chứng minh tuân thủ. Chúng cho biết mức độ tin cậy của **bản kiểm kê** để nhóm quản trị biết còn phải xác minh điều gì.

## 6. Data inventory liên hệ thế nào với vòng đời dữ liệu?

~~~mermaid
flowchart LR
    A["Xác định mục đích<br/>và dữ liệu cần thiết"] --> B["Thu thập từ cá nhân<br/>hoặc nguồn khác"]
    B --> C["Lưu / xử lý<br/>và phân quyền"]
    C --> D["Chia sẻ / phân tích<br/>và dữ liệu dẫn xuất"]
    D --> E["Lưu giữ và<br/>rà soát thời hạn"]
    E --> F["Xóa, ẩn danh<br/>hoặc xử lý hợp lệ khác"]
    I["DATA INVENTORY<br/>định danh, owner, luồng,<br/>nhóm chủ thể, retention"] -.-> A
    I -.-> C
    I -.-> E
    F --> G["Xác minh log, bản sao,<br/>backup và bên nhận"]
~~~

Khi một tập dữ liệu được đưa vào inventory, việc lập danh mục giúp đặt câu hỏi Privacy by Design ở **mỗi giai đoạn**:

| Giai đoạn | Câu hỏi dùng inventory để kiểm tra |
| --- | --- |
| Mục đích và thiết kế | Cùng mục đích đã có dữ liệu tương đương chưa? Có thể giảm trường, tránh tạo định danh hoặc tổng hợp không? |
| Thu thập | Dữ liệu có được khai báo đúng nguồn và nhóm chủ thể? Thông báo liên quan có phản ánh thực tế không? |
| Xử lý | Quyền truy cập nào cần thiết? Có dữ liệu bị đưa vào log, telemetry, staging ngoài dự kiến không? |
| Chia sẻ | Tập dữ liệu nào được gửi cho bên nhận? Hợp đồng và điều kiện xử lý nào cần xác minh? |
| Lưu giữ | Thời hạn gắn với mục đích nào? Job hết hạn, điều kiện kích hoạt, ngoại lệ và bản sao ở đâu? |
| Quyền chủ thể | Tìm dữ liệu liên quan một cá nhân xuyên các hệ thống bằng khóa nào; dữ liệu của người khác có bị tiết lộ không? |
| Xóa/ẩn danh | Hành động đã đến hệ thống phụ và nhà cung cấp chưa? Có nguy cơ khôi phục lại dữ liệu đã xóa không? |
| PIA/DPIA | Những nhóm người nào bị tác động, quy mô, dữ liệu nhạy cảm, hoạt động suy luận và rủi ro nào xuất hiện? |

Một inventory cần **liên kết được**, không nhất thiết phải tự chứa tất cả chứng cứ. Ví dụ, inventory giữ mã liên kết đến tài liệu hợp đồng, sơ đồ luồng, lịch retention, quyết định PIA và ca kiểm thử, trong khi quyền truy cập tài liệu chi tiết vẫn được kiểm soát.

## 7. Nguồn khám phá dữ liệu: nhìn rộng hơn database

Trên thực tế, một phần lớn dữ liệu cá nhân nằm **ngoài bảng nghiệp vụ chính**. Trong giai đoạn discovery, dùng nhiều nguồn để giảm điểm mù.

| Nhóm nguồn | Những thứ cần kiểm tra | Lưu ý cho quyền riêng tư |
| --- | --- | --- |
| Cơ sở dữ liệu quan hệ / NoSQL | Schema, collection, bảng sự kiện, quan hệ khóa, bản sao | Khóa kỹ thuật hoặc trường JSON có thể chứa định danh |
| Object storage, thư mục và file | CSV, JSON export, ảnh, tài liệu, hồ sơ đính kèm | Tệp có thể chứa nhiều chủ thể hoặc dữ liệu nhạy cảm |
| API, message queue và ETL | Request/response schema, event, topic, job, data pipeline | Dữ liệu có thể truyền đi nhưng không tồn tại lâu ở nguồn |
| Logging, monitoring và analytics | Request log, trace, crash report, user session, tracking SDK | Tránh payload thô chứa email, token, địa chỉ hoặc dữ liệu nhạy cảm |
| Cache, search index và backup | Redis, chỉ mục tìm kiếm, snapshot, bản sao phục hồi | Phải hiểu thời gian giữ, xóa, khôi phục và rủi ro tái tạo |
| SaaS và bên thứ ba | CRM, email, thanh toán, vận chuyển, support, cloud, công cụ AI | Xác minh mục đích, bên nhận, nơi xử lý và khả năng xóa/trả dữ liệu |
| Môi trường dev/test/staging | Dữ liệu thử, dump, tài khoản kiểm thử, dữ liệu sao chép từ production | Không mặc định môi trường không chính thức là không có dữ liệu thật |
| Máy cá nhân và quy trình thủ công | Tệp xuất, spreadsheet, email gửi kèm, công cụ đồng bộ | Dễ bỏ sót quyền truy cập và vòng đời khi nhân sự thay đổi |
| Nội dung phi cấu trúc | Email, chat, ticket, ảnh, video, âm thanh, PDF | Có thể chứa dữ liệu của người không sử dụng dịch vụ |
| Dữ liệu suy luận/dẫn xuất | Điểm rủi ro, dự báo, phân khúc, vector/embedding | Có thể liên quan đến cá nhân và tạo tác động mới |

**Nguyên tắc thực hành an toàn:** Ưu tiên **metadata, cấu hình, mô tả schema, danh sách service, tài liệu API và xác minh từ owner**. Nếu cần lấy mẫu nội dung để nhận diện loại dữ liệu, thực hiện theo thẩm quyền đã có, trong môi trường có kiểm soát, giới hạn số lượng, che dữ liệu và không đưa giá trị cá nhân thật vào inventory hoặc tài liệu học tập. Không tự chạy quét diện rộng trên các nguồn không được phép truy cập.

### Công cụ có thể hỗ trợ, nhưng không thay thế con người

Tổ chức có thể dùng script đọc metadata, data catalog, data classification, quan sát luồng API, công cụ phát hiện trường nhạy cảm và workflow quản lý yêu cầu. Kết quả tự động thường có **false positive/false negative**: trường mang tên “comment” có thể chứa dữ liệu cá nhân dù bộ quét không gắn nhãn; ngược lại một cột “email_template” có thể chỉ chứa mẫu thư.

Do đó, kết quả tự động cần người hiểu ngữ cảnh xác minh, bổ sung **mục đích, nhóm chủ thể, thời hạn và quan hệ với bên nhận**.

## 8. Quy trình xây dựng data inventory từ con số không

### Bước 1 — Chọn ranh giới và ưu tiên

Xác định phạm vi: một sản phẩm, quy trình, môi trường hay toàn tổ chức. Ưu tiên hệ thống chứa dữ liệu cá nhân, dữ liệu nhạy cảm, chia sẻ ra bên ngoài, hoạt động theo dõi/suy luận, nhóm khó thực hiện quyền hoặc nơi từng xảy ra sai lệch. Ghi rõ phạm vi ngoài dự án và lý do; tránh tuyên bố inventory “toàn bộ” khi mới khảo sát một đội.

**Đầu ra:** danh sách phạm vi, mục đích kiểm kê, thứ tự ưu tiên, người chịu trách nhiệm.

### Bước 2 — Tìm chủ sở hữu nghiệp vụ và người giữ hệ thống

Product giải thích mục đích, nhu cầu; Engineering/Data biết schema và pipeline; Security kiểm soát quyền; Operations biết log/backup; Legal/Privacy xác minh những nghĩa vụ cần điền. Một hàng không có owner rất dễ lỗi thời sau lần thay đổi nhân sự.

**Đầu ra:** danh sách đầu mối và quy tắc cập nhật.

### Bước 3 — Lập danh sách hệ thống và tập dữ liệu ban đầu

Kết hợp phỏng vấn nhóm với thông tin kỹ thuật hiện có. Không chỉ hỏi “Có database nào?” mà hỏi “Dữ liệu được xuất đâu?”, “Có SDK nào?”, “Ai nhận dữ liệu qua API?”, “Bản sao lưu và log ở đâu?”, “Có ai gửi danh sách qua email hoặc tải về không?”.

**Đầu ra:** bản nháp inventory theo tập dữ liệu, đã gắn nơi lưu, nguồn và owner.

### Bước 4 — Phân loại dữ liệu và nhóm chủ thể

Ghi danh mục trường quan trọng: định danh, liên hệ, hành vi, vị trí, tài chính, sức khỏe, sinh trắc học, dữ liệu suy luận và thông tin khác theo ngữ cảnh; xác định người dữ liệu liên quan đến. Người nhập dữ liệu không nhất thiết là chủ thể duy nhất. Phân loại mức bảo vệ theo chính sách và khung áp dụng, ghi điều chưa rõ.

**Đầu ra:** nhóm chủ thể và thuộc tính nhạy cảm của từng tập dữ liệu.

### Bước 5 — Nối nguồn, đích và mục đích xử lý

Với mỗi điểm nhập/xuất, ghi **nguồn → đích → loại dữ liệu → mục đích → bên chịu trách nhiệm → cách truyền → dữ liệu còn được lưu không**. Nếu thông tin được biến đổi hoặc sao chép, liên kết bản ghi dẫn xuất với bản ghi gốc. Đây là bước nối inventory sang data map và lineage.

**Đầu ra:** sơ đồ luồng và danh mục bên nhận; bổ sung bản sao và nơi xử lý thứ cấp.

### Bước 6 — Xác định giữ bao lâu, xóa thế nào và quyền chủ thể

Phối hợp để ghi chính sách retention đã được phê duyệt hoặc đánh dấu cần xác minh, điểm bắt đầu tính thời hạn, ngoại lệ, loại job xóa, nơi cần thực thi và phương án kiểm chứng. Xem liệu một người không có tài khoản có thể thực hiện quyền phù hợp hay không, hoặc một record chứa dữ liệu nhiều người có nguy cơ lộ dữ liệu khi xuất hay không.

**Đầu ra:** ma trận retention/xóa và cách định vị dữ liệu liên quan đến chủ thể.

### Bước 7 — Đối chiếu với hệ thống và kiểm tra độ đầy đủ

So sánh khai báo với thực tế qua schema, cấu hình, pipeline, API và metadata quan sát được. Ưu tiên xem **luồng rủi ro cao** và nơi có dấu hiệu chênh lệch. Xác nhận bằng chứng, ngày kiểm tra, người xác minh và điểm mở; không ghi “không có dữ liệu cá nhân” khi chỉ chưa tìm thấy.

**Đầu ra:** inventory có trạng thái verified/unverified, đường liên kết bằng chứng và danh sách việc cần làm.

### Bước 8 — Xuất bản nội bộ, gắn kiểm soát thay đổi và duy trì

Lưu bản kiểm kê ở nơi có phân quyền và cơ chế sửa đổi. Bất kỳ thay đổi mục đích, trường dữ liệu, SDK, pipeline, bên thứ ba, nơi lưu hoặc thời hạn phải kích hoạt cập nhật. Gắn một đầu việc cập nhật inventory vào checklist thiết kế/phát hành thay vì chờ một đợt kiểm kê hằng năm.

**Đầu ra:** phiên bản chuẩn để tham chiếu, owner của từng bản ghi, nhịp review và quy tắc xử lý dữ liệu cũ.

~~~mermaid
flowchart TD
    A["Phạm vi và mức ưu tiên"] --> B["Chủ sở hữu / đầu mối"]
    B --> C["Khám phá hệ thống và tập dữ liệu"]
    C --> D["Phân loại dữ liệu và chủ thể"]
    D --> E["Luồng / bên nhận / mục đích"]
    E --> F["Retention, quyền, xóa"]
    F --> G["Đối chiếu bằng chứng và review"]
    G --> H["Công bố inventory nội bộ"]
    H --> I{"Thay đổi dữ liệu<br/>hoặc hoạt động xử lý?"}
    I -->|"Có"| C
    I -->|"Chưa"| J["Rà soát theo lịch và theo rủi ro"]
    J --> G
~~~

## 9. Ví dụ xuyên suốt: inventory cho ứng dụng đăng ký hội thảo

Giả sử người dùng điền tên, email và sự kiện muốn tham dự. Hệ thống tạo mã vé, gửi email qua nhà cung cấp, ghi log vận hành và thống kê số lượt tham dự. Một số trường hợp người mua đăng ký hộ người khác.

### 9.1. Sơ đồ luồng ở mức khái quát

~~~mermaid
flowchart LR
    U["Người đăng ký<br/>hoặc người nhập hộ"] --> F["Form đăng ký"]
    F --> A["API đăng ký"]
    A --> DB[("Kho đăng ký")]
    A --> Q["Hàng đợi gửi vé"]
    Q --> M["Nhà cung cấp email"]
    A --> LOG["Log vận hành<br/>đã giảm dữ liệu"]
    DB --> P["Job thống kê"]
    P --> R["Báo cáo tổng hợp"]
    DB --> BK["Bản sao lưu"]
~~~

### 9.2. Bảng kiểm kê ban đầu

| ID / tập dữ liệu | Dữ liệu và nhóm chủ thể | Mục đích | Nơi lưu / bên nhận | Những điểm còn phải xác minh |
| --- | --- | --- | --- | --- |
| **INV-REG-001: Đăng ký tham dự** | Tên, email, mã vé, trạng thái; người tham dự, người đăng ký hộ nếu có | Tạo đăng ký và phục vụ kiểm tra vé | Registration DB; đội vận hành được phân quyền | Căn cứ, thông báo với người được đăng ký hộ, thời hạn giữ |
| **INV-MAIL-002: Gửi vé** | Địa chỉ nhận, nội dung thư, mã vé; người nhận email | Gửi xác nhận và cập nhật sự kiện | Hàng đợi; nhà cung cấp email | Chính sách lưu của nhà cung cấp, quyền truy cập, cơ chế xóa |
| **INV-LOG-003: Log API** | Thời điểm, request ID, trạng thái, IP nếu thực tế cần; người truy cập | Điều tra lỗi và bảo vệ vận hành | Nền tảng logging, người hỗ trợ vận hành | Có log payload không, thời hạn và cách giảm định danh |
| **INV-STAT-004: Báo cáo tham dự** | Số lượng theo buổi, có thể có dữ liệu dẫn xuất | Thống kê nhu cầu tổ chức | Kho báo cáo; người phân tích | Dữ liệu có đủ tổng hợp hay có thể liên kết về cá nhân? |
| **INV-BACKUP-005: Bản sao lưu đăng ký** | Bản sao các trường trong DB | Khôi phục dữ liệu khi gặp sự cố | Kho backup hạn chế truy cập | Lịch quay vòng, thời gian tồn tại, cách xử lý khi khôi phục sau yêu cầu xóa |

**Những ô chưa xác minh không phải chỗ trống để tự điền mặc định.** Người phụ trách cần thu bằng chứng và quyết định theo mục đích, nghĩa vụ vận hành và luật áp dụng. Không có một thời hạn lưu giữ chung đúng cho mọi loại dữ liệu và tổ chức.

### 9.3. Phân biệt bản sao và hoạt động xử lý

Ví dụ, email có thể được gửi từ **INV-REG-001** sang **INV-MAIL-002**. Đó là một luồng và có thể là một hoạt động xử lý gắn mục đích “gửi vé”. **INV-BACKUP-005** là bản sao phục hồi của dữ liệu đăng ký, không phải một mục đích kinh doanh hoàn toàn độc lập, nhưng phải được kiểm kê vì ảnh hưởng đến retention, truy cập và khôi phục. **INV-STAT-004** có thể là dữ liệu tổng hợp ít khả năng nhận diện; vẫn cần kiểm tra trường thực tế và khả năng liên kết trước khi kết luận.

Nếu người tham dự yêu cầu xóa dữ liệu trong trường hợp được phép, hệ thống phải xem mọi bản ghi liên quan, những nơi cần xử lý và ngoại lệ hợp lệ. Inventory giúp xác định **điểm đến và đầu mối**, nhưng thao tác xóa thực tế cần luồng kỹ thuật, kiểm thử và xác minh riêng.

## 10. Mẫu bản ghi inventory có thể áp dụng

Ví dụ YAML sau chỉ sử dụng **metadata và dữ liệu mô phỏng**, không chứa dữ liệu cá nhân thật. Tên trường là mẫu đề xuất để học, không phải tiêu chuẩn bắt buộc hoặc cấu trúc duy nhất.

~~~yaml
inventory_id: INV-REG-001
dataset_name: "Event registrations"
description: "Hồ sơ đăng ký tham dự và mã vé"
status: "verified"
verification:
  verified_by_role: "Data owner + Engineering"
  evidence: "Schema review / API flow / process owner confirmation"
  reviewed_at: "<YYYY-MM-DD>"
business_owner: "Event Operations"
technical_custodian: "Registration Engineering"
processing_activities:
  - id: ACT-REGISTER
    purpose: "Tạo đăng ký và kiểm tra vé"
    legal_basis_status: "pending_privacy_review"
data_subject_groups:
  - "Người tham dự"
  - "Người đăng ký hộ nếu dữ liệu liên quan được lưu"
data_categories:
  - "Họ tên hiển thị"
  - "Email liên hệ"
  - "Mã vé"
  - "Trạng thái đăng ký"
sources:
  - "Form đăng ký"
  - "API đăng ký hộ"
stores:
  - system: "Registration database"
    environment: "production"
  - system: "Backup storage"
    role: "recovery_copy"
data_flows:
  - destination: "Transactional email provider"
    purpose: "Gửi vé"
    fields: ["Email liên hệ", "Mã vé"]
    verification_status: "pending_vendor_check"
access:
  classification: "personal_data"
  allowed_roles: ["Event support with approved scope"]
retention:
  policy_reference: "pending_approval"
  start_event: "event_end"
  duration: "pending_approval"
  deletion_scope: ["primary", "index", "derived_copies", "downstream"]
  backup_handling: "pending_operational_design"
data_subject_requests:
  intake_channel: "Privacy/Support channel"
  lookup_method: "approved identity and registration correlation"
risk_notes:
  - "Người đăng ký hộ có thể khác người tham dự"
  - "Cần xác minh dữ liệu nhà cung cấp giữ sau khi gửi email"
review_triggers:
  - "new_data_field"
  - "new_purpose"
  - "new_vendor"
  - "retention_change"
~~~

### Đọc mẫu đúng cách

Một số cột như **business owner**, **data category**, **source**, **store**, **retention** và **status** là metadata cơ bản. Cột **processing_activities** liên kết tập dữ liệu với các hoạt động có mục đích cụ thể; không gộp một căn cứ xử lý mặc định cho mọi mục đích. **Data flows** liệt kê những điểm chia sẻ chính, còn bản đồ luồng chi tiết có thể được lưu riêng. **Review triggers** biến inventory thành tài liệu sống.

Trong thực tế, nếu hệ thống đã có data catalog, không nhất thiết tạo bản sao metadata bằng tay. Có thể liên kết hai hệ thống bằng ID, đồng thời quản lý những trường bổ sung cho privacy trong nơi thích hợp.

## 11. Từ inventory đến thực thi quyền, lưu giữ và đánh giá tác động

### 11.1. Tìm dữ liệu khi một cá nhân gửi yêu cầu

Giả sử một người yêu cầu biết tổ chức đang xử lý những thông tin nào liên quan đến họ. Inventory giúp bắt đầu bằng **nhóm chủ thể, tập dữ liệu, hoạt động, khóa tương quan và nơi lưu**. Sau đó các hệ thống có thẩm quyền xác minh danh tính, phạm vi quyền và ngoại lệ; truy tìm bản ghi; tránh tiết lộ dữ liệu người khác; thực hiện/đáp ứng yêu cầu theo quy định áp dụng và lưu bằng chứng tối thiểu phù hợp.

Không đưa email, số định danh hoặc khóa bí mật của người yêu cầu vào một bảng inventory chung. Inventory mô tả **cách tra cứu hợp lệ**, không trở thành kho lưu thêm thông tin cá nhân.

### 11.2. Lưu giữ và xóa

Một quy tắc retention thực hành cần có **mục đích, điểm bắt đầu tính, thời hạn đã xác minh, hành động hết hạn, người chịu trách nhiệm, ngoại lệ và cách kiểm chứng**. Tập dữ liệu phục vụ hóa đơn và tập dữ liệu chỉ phục vụ đo lượt truy cập có thể có quy tắc khác nhau. Inventory ghi nơi cần kiểm tra và liên kết đến chính sách; nó không tự vận hành việc xóa.

Lưu ý các điểm khó: log; tệp CSV từng xuất; kho tìm kiếm; cache; bản sao lưu không thể sửa từng bản ghi ngay; bản dữ liệu ở nhà cung cấp; và dữ liệu dẫn xuất có thể còn liên quan đến cá nhân. Trong quy trình khôi phục, cần kiểm soát để bản ghi đã được xử lý xóa hợp lệ không tự trở lại trạng thái đang sử dụng.

### 11.3. Chia sẻ và đánh giá tác động

Một bên nhận mới, SDK quan sát hành vi, mô hình dự đoán hoặc hoạt động chuyển dữ liệu sang nơi mới phải kích hoạt cập nhật inventory. Từ đó các nhóm có thể đánh giá **mục đích, sự cần thiết, nhóm chủ thể, loại dữ liệu, nơi nhận, cơ chế giảm thiểu, minh bạch, quyền cá nhân và rủi ro**.

PIA hoặc DPIA có thể cần theo mức rủi ro và khung pháp lý áp dụng. Inventory là đầu vào; tài liệu PIA/DPIA còn cần phân tích tác động, tính tương xứng, biện pháp giảm thiểu, trách nhiệm và quyết định rủi ro còn lại.

### 11.4. Khi xảy ra sự cố

Nếu một kho bị truy cập trái phép, inventory giúp nhận diện nhanh **loại dữ liệu, nhóm chủ thể, hệ thống và đầu mối cần phối hợp**. Tuy nhiên, phạm vi sự cố phải được điều tra từ bằng chứng thực tế; không suy ra số người bị ảnh hưởng chỉ bằng tổng số bản ghi mô tả trong inventory. Security điều phối điều tra kỹ thuật; Legal/Privacy đánh giá nghĩa vụ liên quan; Product/Support hỗ trợ giao tiếp theo quyết định được phê duyệt.

## 12. Ai lập và ai duy trì inventory?

Một mô hình phối hợp thực dụng:

| Vai trò | Trách nhiệm chính |
| --- | --- |
| **Product / Business owner** | Mô tả hoạt động, mục đích, lý do cần dữ liệu, nhóm người bị ảnh hưởng và đề xuất thay đổi |
| **Engineering / Data owner** | Xác nhận tập dữ liệu, nguồn, schema, pipeline, nơi lưu, bản sao, cách tìm và xóa |
| **Security** | Đánh giá mức bảo vệ, quyền truy cập, điểm yếu, log/backup và biện pháp an ninh |
| **Legal / Privacy** | Xem xét căn cứ/điều kiện xử lý, minh bạch, quyền chủ thể, chia sẻ, retention và nhu cầu đánh giá tác động |
| **Operations / SRE** | Xác minh môi trường chạy, backup, sự kiện, log, vòng quay dữ liệu và các nhà cung cấp kỹ thuật |
| **QA / Support** | Kiểm tra hành vi thực tế, yêu cầu của chủ thể, tình huống nhập hộ và bằng chứng thực thi |
| **Data governance / điều phối inventory** | Định nghĩa trường, mã ID, tiêu chuẩn bằng chứng, trạng thái, quyền sửa và nhịp rà soát |

**Một chủ sở hữu nghiệp vụ chịu trách nhiệm về tính đúng đắn của bản ghi**, nhưng không có nghĩa họ tự xác minh được mọi điều kiện pháp lý, schema hoặc biện pháp kỹ thuật. Các nhóm chịu trách nhiệm phần bằng chứng thuộc phạm vi chuyên môn. Tùy tổ chức, một người có thể kiêm nhiều vai trò và quy trình phê duyệt có thể khác nhau.

### Khi nào cần cập nhật?

Không chỉ khi kiểm toán yêu cầu. Cập nhật khi:

1. Thêm trường thu thập, đổi ý nghĩa hoặc cấu trúc dữ liệu.
2. Thêm mục đích, thuật toán suy luận, báo cáo hoặc trường hợp sử dụng AI mới.
3. Thêm đối tác, nhà cung cấp, API hoặc SDK; đổi khu vực lưu/xử lý.
4. Di chuyển dữ liệu, đổi kiến trúc, tạo kho dẫn xuất, cache hoặc công cụ phân tích mới.
5. Đổi thời hạn giữ, quy trình xóa, nhà cung cấp backup hoặc cách khôi phục.
6. Phát hiện dữ liệu ngoài dự kiến trong log, ticket, file export hoặc môi trường thử nghiệm.
7. Thay đổi yêu cầu pháp lý, chính sách nội bộ hoặc kết luận đánh giá tác động ảnh hưởng đến nội dung kiểm kê.

Mỗi thay đổi nên có liên kết tới ticket, PR, yêu cầu nghiệp vụ hoặc hồ sơ phê duyệt. Sau khi thay đổi, xác minh **bản ghi nào trong inventory và luồng dữ liệu nào bị tác động**; không chỉ cập nhật mô tả dịch vụ tổng quát.

### Chỉ số chất lượng có thể dùng

| Chỉ số | Cách diễn giải hữu ích | Hạn chế |
| --- | --- | --- |
| **Coverage theo hệ thống được xác định** | Bao nhiêu hệ thống trong phạm vi có inventory và owner | Không chứng minh đã phát hiện mọi hệ thống ngoài phạm vi |
| **Tỷ lệ bản ghi được xác minh gần đây** | Số bản ghi có bằng chứng trong kỳ review | “Verified” chỉ có giá trị khi kiểm tra đủ nguồn đáng tin |
| **Tỷ lệ bản ghi thiếu owner/mục đích/retention** | Khoảng trống quản trị cần khắc phục | Không cổ vũ điền đại để đạt chỉ tiêu |
| **Số luồng chia sẻ chưa xác minh** | Bên nhận và điều kiện chưa rõ cần ưu tiên | Cần phân cấp rủi ro, không chỉ đếm số |
| **Thời gian phản ánh thay đổi vào inventory** | Mức tích hợp với phát hành và vận hành | Cập nhật nhanh nhưng sai vẫn gây hại |
| **Tỷ lệ đối chiếu sai lệch được xử lý** | Khả năng phát hiện, giải quyết drift | Cần ghi phạm vi và độ tin cậy của phương pháp discovery |

Chỉ số giúp điều hành công việc; chúng không tự xác nhận mức độ tuân thủ.

## 13. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| “Data inventory chỉ là danh sách bảng và cột.” | Bỏ sót mục đích, chủ thể, bên nhận, lưu giữ và xóa | Thêm metadata nghiệp vụ/privacy và liên kết data flow |
| “Không có email thì không có dữ liệu cá nhân.” | Mất dấu ID thiết bị, dữ liệu suy luận, mã có bảng ánh xạ | Đánh giá khả năng nhận diện trực tiếp và gián tiếp |
| “Chỉ kiểm kê production database.” | Bỏ quên log, SaaS, export, test, backup và dữ liệu phi cấu trúc | Khảo sát toàn bộ điểm xử lý và bản sao trong phạm vi |
| “Cùng một loại dữ liệu có cùng thời hạn lưu.” | Giữ quá lâu hoặc xóa dữ liệu cần được giữ hợp lệ | Gắn mục đích và điều kiện lưu cho từng hoạt động/tập dữ liệu |
| “Tất cả trường pháp lý đều để consent.” | Có thể sai căn cứ và che khuất mục đích khác | Nhờ Legal/Privacy xác minh theo khung áp dụng; ghi pending khi chưa rõ |
| “Bộ quét tự động đã tìm hết dữ liệu.” | Bỏ sót nội dung tự do, SDK, luồng không ghi log hoặc nhãn sai | Kết hợp công cụ, phỏng vấn owner, bằng chứng và kiểm tra ngữ cảnh |
| “Inventory phải chứa ví dụ giá trị thật để dùng được.” | Tạo thêm nơi lưu dữ liệu cá nhân, tăng rủi ro | Lưu metadata và dữ liệu mô phỏng; kiểm soát mọi thao tác lấy mẫu |
| “Đã điền xong một lần là đủ.” | Mỗi release làm tài liệu lệch thực tế | Gắn cập nhật vào thay đổi và review định kỳ |
| “Inventory thay thế ROPA, DPIA hoặc xử lý yêu cầu.” | Thiếu phân tích nghĩa vụ và thao tác vận hành thực | Dùng inventory làm đầu vào, liên kết các hồ sơ/quy trình tương ứng |

## 14. Bài thực hành: xây inventory tối thiểu cho dịch vụ giao đồ ăn

**Bối cảnh:** Ứng dụng giao đồ ăn nhận đơn đặt từ khách, lưu địa chỉ người nhận (có thể khác người đặt), gửi dữ liệu giao hàng cho tài xế, xử lý thanh toán qua đối tác và lưu ticket hỗ trợ. Ứng dụng có SDK phân tích hành vi, log API và snapshot backup. Nhóm sản phẩm dự kiến thêm tính năng gợi ý món dựa trên lịch sử.

### Nhiệm vụ

1. **Phân định phạm vi:** Liệt kê hệ thống và ít nhất sáu tập dữ liệu nên kiểm kê. Nhóm chủ thể nào chưa chắc có tài khoản?
2. **Lập metadata:** Với ba tập dữ liệu quan trọng nhất, điền ID, chủ sở hữu, nhóm chủ thể, loại dữ liệu, nguồn, mục đích, nơi lưu/bên nhận, retention và trạng thái xác minh.
3. **Vẽ luồng:** Thể hiện khách/người đặt → ứng dụng → xử lý đơn → đơn vị giao/đối tác thanh toán → logging/analytics, kèm nơi dữ liệu có thể sao chép.
4. **Tìm điểm mù:** Nêu ít nhất bốn nơi dữ liệu có thể còn tồn tại sau khi đơn hàng kết thúc.
5. **Privacy by Design:** Đề xuất ba cách giảm thu thập hoặc giảm rủi ro, trong đó có biện pháp cho địa chỉ người nhận và sự kiện SDK.
6. **Thay đổi mục đích:** Đánh giá tính năng gợi ý món có cần cập nhật những trường hoặc quan hệ nào trong inventory; nêu các câu hỏi Legal/Privacy cần xác minh.
7. **Quyền chủ thể:** Mô tả cách tìm dữ liệu của người nhận không có tài khoản mà không tiết lộ thông tin thanh toán của người đặt.

### Gợi ý đối chiếu

Các tập dữ liệu có thể gồm hồ sơ đơn hàng, chi tiết giao hàng, giao dịch thanh toán hoặc mã tham chiếu thanh toán, lịch sử hỗ trợ, sự kiện phân tích, log API, bản sao lưu, dữ liệu gợi ý dẫn xuất. Chủ thể có thể gồm người đặt, người nhận, tài xế, nhân viên hỗ trợ và khách chưa đăng nhập.

Điểm mù thường có dữ liệu ở đối tác giao hàng, bản sao lưu, chỉ mục tìm kiếm, tệp CSV, công cụ phân tích và log. Giảm rủi ro bằng cách gửi cho tài xế đúng trường cần thiết, giới hạn xem địa chỉ sau khi giao, loại email/điện thoại khỏi SDK nếu không cần, dùng dữ liệu tổng hợp khi đủ mục đích và xác định quy tắc retention theo từng hoạt động.

Với tính năng gợi ý món, phải kiểm tra mục đích mới, dữ liệu dẫn xuất, thời hạn giữ, thông báo/điều kiện xử lý và những người bị tác động. Chỉ ghi **pending review** ở điểm chưa xác minh; không tự suy ra việc có dữ liệu giao dịch nghĩa là được phép sử dụng cho cá nhân hóa.

### Tiêu chí hoàn thành

Tự đánh giá theo thang 0–2 (0: chưa làm được; 1: làm được với hướng dẫn; 2: tự thực hiện và giải thích bằng bằng chứng):

| Năng lực | Dấu hiệu đạt mức 2 |
| --- | --- |
| Xác định phạm vi | Nhận diện được cả dữ liệu ngoài database chính và người không có tài khoản |
| Thiết kế bản ghi | Mỗi tập dữ liệu có ID, owner, mục đích, chủ thể, nguồn và nơi lưu |
| Truy vết luồng | Nối được tập dữ liệu với hệ thống và bên nhận thực, gồm bản sao |
| Privacy lifecycle | Xác định câu hỏi cần trả lời cho retention, quyền cá nhân và xóa |
| Tính tin cậy | Phân biệt đã kiểm chứng với cần xác minh và nêu đầu mối xử lý |
| Duy trì | Nêu được trigger cập nhật inventory khi thêm SDK/mục đích/đối tác |

Điểm tối đa **12**; mục tiêu thực hành có thể là **10/12** và không bỏ trống hoàn toàn các phần mục đích, chủ thể, bên nhận hoặc vòng đời. Đây là tiêu chí tự học, không phải chứng nhận tuân thủ.

## 15. Câu hỏi tự kiểm tra cuối bài

1. Data inventory khác bản đồ luồng dữ liệu ở câu hỏi trọng tâm nào?
2. Vì sao danh sách bảng trong production chưa đủ phục vụ bảo vệ quyền riêng tư?
3. Tại sao nên liên kết bản ghi tập dữ liệu với **hoạt động xử lý và mục đích**, thay vì chỉ gắn tên hệ thống?
4. Những dạng dữ liệu nào có thể là dữ liệu cá nhân dù không có tên/email?
5. Làm sao inventory hỗ trợ xử lý yêu cầu xóa, nhưng vẫn chưa đủ để chứng minh xóa hoàn tất?
6. Cần ghi gì khi chưa biết nhà cung cấp giữ bản sao dữ liệu bao lâu?
7. Trong bước discovery, vì sao không nên chép giá trị cá nhân thật vào spreadsheet inventory?
8. Những thay đổi nào của sản phẩm buộc phải rà soát lại inventory?
9. Vì sao inventory không thể thay thế hoàn toàn ROPA hoặc PIA/DPIA?
10. Owner nghiệp vụ và kỹ thuật đóng góp những thông tin khác nhau như thế nào?

**Gợi ý trả lời:** Inventory cho biết những gì tồn tại và metadata quản trị; data map giải thích luồng giữa các điểm. Cần kiểm kê log, cache, file, SaaS, nhà cung cấp và backup; đánh giá khả năng nhận diện gián tiếp. Mục đích quyết định tính cần thiết, điều kiện xử lý và retention; xóa cần thao tác/kiểm chứng riêng. Điểm chưa rõ cần ghi trạng thái, owner và bằng chứng cần thu. Khi đổi nguồn, mục đích, dữ liệu, nơi lưu, bên nhận, chính sách giữ hoặc cách xóa thì cập nhật. ROPA/DPIA có mục đích và điều kiện riêng theo bối cảnh.

## 16. Ghi nhớ và áp dụng

**Data inventory là danh mục có chủ sở hữu và bằng chứng về dữ liệu đang được tổ chức xử lý, đặc biệt là dữ liệu cá nhân và các mối liên hệ của nó với mục đích, người bị ảnh hưởng, hệ thống, bên nhận, lưu giữ và xóa.** Nó nối nhu cầu nghiệp vụ với hiểu biết kỹ thuật, quản trị rủi ro và bảo vệ quyền riêng tư.

Khi bắt đầu một dự án, hãy chọn một chức năng thực tế, tạo **5–10 bản ghi inventory bằng metadata**, tìm các luồng và bản sao thường bị bỏ quên, đánh dấu điều chưa xác minh và review cùng Product, Engineering, Security, Legal/Privacy. Tiếp tục cập nhật trong mỗi thay đổi sản phẩm. Khi inventory đủ đáng tin cậy, nhóm có cơ sở cụ thể để thu thập ít hơn, minh bạch hơn, giới hạn chia sẻ, hỗ trợ quyền của chủ thể, lưu giữ/xóa phù hợp và đánh giá tác động quyền riêng tư.
