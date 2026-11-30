# Lưu trữ và sao lưu

> **Chương:** Vòng đời dữ liệu  
> **Phạm vi:** Thiết kế, vận hành và kiểm soát nơi lưu trữ, các bản sao và bản sao lưu chứa dữ liệu cá nhân. Nội dung kết hợp yêu cầu an toàn thông tin với bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **lưu trữ vận hành (primary storage)**, **bản sao hoạt động (replica)**, **bộ nhớ đệm (cache)**, **bản chụp (snapshot)**, **bản sao lưu (backup)** và **lưu trữ dài hạn (archive)**.
2. Chọn vị trí, hình thức, phạm vi và thời hạn lưu dữ liệu cá nhân dựa trên **mục đích xử lý, tối thiểu hóa dữ liệu, yêu cầu sử dụng và nghĩa vụ áp dụng**.
3. Giải thích mục tiêu **RPO/RTO**, cơ chế sao lưu và các đánh đổi về chi phí, khả năng phục hồi, bảo mật và quyền riêng tư.
4. Thiết kế kiểm soát truy cập, mã hóa, quản lý khóa, kiểm tra khôi phục và phòng chống xóa/sửa trái phép đối với cả dữ liệu chính lẫn bản sao.
5. Mô tả cách xử lý **quyền của chủ thể dữ liệu**, đặc biệt là xóa dữ liệu, khi thông tin còn tồn tại trong snapshot, backup, log hoặc ở nhà cung cấp dịch vụ.
6. Xây dựng danh mục hệ thống lưu trữ, chính sách giữ dữ liệu, quy trình khôi phục và bằng chứng kiểm soát có thể kiểm tra được.

## 1. Vì sao lưu trữ và sao lưu là một vấn đề privacy?

Khi phát triển một hệ thống phần mềm, đội kỹ thuật thường hỏi: “Dữ liệu được lưu ở đâu?”, “Nếu máy chủ hỏng thì khôi phục thế nào?”, “Ai được truy cập cơ sở dữ liệu?”. Đây là các câu hỏi thiết yếu về độ tin cậy và **security**.

Nhưng với **dữ liệu cá nhân**, câu hỏi chưa dừng ở đó:

- Vì sao mỗi trường dữ liệu phải được lưu?
- Ai được sử dụng và dùng vào mục đích gì?
- Dữ liệu đã được thông báo cho người dùng sẽ đi qua những vị trí nào?
- Khi người dùng sửa hoặc yêu cầu xóa thông tin, bản gốc và các bản sao có được xử lý nhất quán không?
- Có bản sao nào còn tồn tại sau khi mục đích lưu trữ đã kết thúc?
- Nếu khôi phục một bản sao cũ, thông tin đã xóa có **xuất hiện trở lại** không?

**Bảo vệ quyền riêng tư (privacy)** là quản lý việc xử lý dữ liệu cá nhân đúng mục đích, có giới hạn, minh bạch và tôn trọng các quyền áp dụng của cá nhân. **Security** bảo vệ dữ liệu trước truy cập trái phép, sửa đổi, mất mát và gián đoạn. Sao lưu phục vụ tính sẵn sàng, nhưng mỗi bản sao bổ sung cũng kéo dài bề mặt cần kiểm soát.

Ví dụ: nền tảng học trực tuyến lưu tên, email, lịch sử học và kết quả đánh giá trong database. Hàng ngày, hệ thống tạo backup; sự kiện học được sao chép sang kho phân tích; log ứng dụng ghi một phần request. Khi học viên yêu cầu xóa dữ liệu hợp lệ, câu lệnh xóa một hàng ở database chính **chưa phản ánh toàn bộ phạm vi lưu trữ**.

Bài học này tập trung vào hai mục tiêu phải được thiết kế cùng nhau:

1. **Không mất dữ liệu cần thiết:** hệ thống có thể phục hồi sau lỗi phần cứng, thao tác nhầm, sự cố vận hành hoặc tấn công.
2. **Không giữ và sử dụng dữ liệu cá nhân quá mức:** các bản lưu có lý do tồn tại, thời hạn xác định, quyền truy cập phù hợp và đường xử lý khi mục đích kết thúc.

Các quy định cụ thể về căn cứ xử lý, thời hạn lưu, quyền xóa, chuyển dữ liệu qua biên giới hoặc nghĩa vụ bảo toàn chứng cứ phụ thuộc pháp luật áp dụng, loại dữ liệu và vai trò của tổ chức. Bảng thời gian trong ví dụ dưới đây là giả định để học thiết kế, **không phải mốc bắt buộc chung**.

## 2. Nhận diện mọi nơi dữ liệu có thể tồn tại

### 2.1. Không phải “một cơ sở dữ liệu” là “một bản dữ liệu”

| Loại lưu trữ | Mục đích chính | Đặc điểm và câu hỏi privacy |
| --- | --- | --- |
| **Primary storage** | Phục vụ yêu cầu nghiệp vụ hiện tại | Là nguồn cập nhật chính nhưng chưa chắc là nơi duy nhất chứa dữ liệu cá nhân. |
| **Replica** | Tăng khả dụng hoặc tốc độ đọc | Sao chép gần thời gian thực; cần quyền truy cập, chính sách vị trí và đồng bộ xóa. |
| **Cache** | Giảm độ trễ truy vấn | Có thể giữ thông tin tài khoản lâu hơn dự kiến nếu TTL, cơ chế invalidation không đúng. |
| **Search index** | Tìm kiếm, lọc nội dung | Thường nhân bản một phần thông tin cá nhân; xóa database chưa chắc xóa chỉ mục. |
| **Event stream/queue** | Truyền thay đổi giữa dịch vụ | Có cơ chế lưu giữ hoặc phát lại, cần xem xét payload, TTL và quyền truy cập. |
| **Audit/operational log** | Giám sát, xử lý sự cố và kiểm toán | Dễ ghi quá nhiều request body, token hoặc định danh cá nhân. |
| **Data warehouse/lake** | Báo cáo, thống kê, phân tích | Có bản sao, bản xuất, phân vùng lịch sử và các kết quả suy luận. |
| **Snapshot** | Giữ trạng thái hệ thống tại một thời điểm | Có thể chứa dữ liệu đã bị xóa khỏi hệ thống chính sau thời điểm chụp. |
| **Backup** | Khôi phục sau mất mát/hỏng dữ liệu | Có chu kỳ lưu riêng, thường không cho chỉnh sửa từng bản ghi trực tiếp. |
| **Archive** | Giữ dữ liệu ít truy cập nhưng cần bảo tồn lâu hơn | Không đồng nghĩa với giữ vĩnh viễn; cần căn cứ, quyền và thời hạn rõ. |
| **Object storage và các version cũ** | Lưu file hoặc đối tượng, có thể có versioning | Xóa object hiện tại chưa chắc xóa các phiên bản trước hoặc bản sao khác. |

Không nên coi **replication** là backup. Replica thường nhận cả lệnh xóa nhầm hoặc dữ liệu bị hỏng. Backup tách biệt và có khả năng quay về thời điểm trước có thể phục hồi từ các sự cố đó, nhưng cần chính sách bảo vệ và thời hạn riêng.

Cũng không nên coi **archive** là một tên khác của backup. Archive thường phục vụ mục đích giữ hồ sơ hoặc tra cứu ít thường xuyên; backup ưu tiên khả năng phục hồi. Cả hai đều có thể chứa dữ liệu cá nhân và đều cần quản trị vòng đời.

### 2.2. Một ví dụ bản đồ lưu trữ

~~~mermaid
flowchart LR
    U["Người học"] --> API["API ứng dụng"]
    API --> DB[("Primary DB<br/>tài khoản và tiến độ")]
    DB --> RP[("Read replica")]
    DB --> BK[("Backup / Snapshot<br/>bản sao phục hồi")]
    API --> CA[("Cache")]
    DB --> IDX[("Search index")]
    API --> EV["Event / Queue"]
    EV --> DW[("Analytics Warehouse")]
    API --> LOG[("Application Logs")]
    BK --> OFF["Vùng lưu bản sao<br/>tách biệt"]
    REQ["Yêu cầu truy cập / sửa / xóa"] --> WF["Quy trình quyền dữ liệu"]
    WF -. "Xác định phạm vi" .-> DB
    WF -. "Đồng bộ tác vụ" .-> CA
    WF -. "Đồng bộ tác vụ" .-> IDX
    WF -. "Đồng bộ tác vụ" .-> DW
    WF -. "Chính sách backup<br/>và khôi phục" .-> BK
~~~

Trong thực tế, sơ đồ cần phản ánh luồng dữ liệu hiện hữu, vị trí địa lý, nhà cung cấp và bên xử lý. Một công cụ theo dõi lỗi bên ngoài hoặc máy tính cá nhân chứa bản export cũng có thể trở thành điểm lưu dữ liệu cá nhân.

### 2.3. Những câu hỏi phải có trong data map

Với mỗi vị trí lưu, ghi lại: **dữ liệu nào, từ đâu, mục đích gì, ai chịu trách nhiệm, ai được truy cập, khu vực/vị trí xử lý, hình thức mã hóa, thời hạn/điều kiện lưu giữ, điểm phát sinh bản sao, cơ chế sửa/xóa và cách xác minh kết quả**.

Không thể bảo đảm xóa dữ liệu nhất quán nếu tổ chức chưa biết dữ liệu đã đi tới đâu.

## 3. Thiết kế lưu trữ bắt đầu từ mục đích và tối thiểu hóa

### 3.1. Chỉ lưu điều cần thiết

Giả sử sản phẩm cần hiển thị “bài học đang học dở”. Để đáp ứng tính năng, có thể chỉ cần:

- ID người học được kiểm tra quyền;
- ID bài học hoặc khóa học;
- vị trí tiếp tục và thời điểm cập nhật.

Không tự động cần vị trí GPS, danh bạ, lịch sử trình duyệt hay nội dung truy vấn tìm kiếm. Mã hóa các trường không cần thiết không khiến việc thu thập hoặc giữ chúng trở nên phù hợp.

**Tối thiểu hóa dữ liệu** áp dụng cho cả backup. Trước khi chụp cả cụm cơ sở dữ liệu, nhóm cần xem liệu nguồn chứa dữ liệu thật sự cần phục hồi hay có các tập dữ liệu tạm, dữ liệu thử nghiệm, cache có thể tái tạo không cần sao lưu. Giảm phạm vi bản sao giúp giảm chi phí, thời gian phục hồi và diện tích rủi ro.

### 3.2. Xác định mục đích riêng cho từng loại dữ liệu

Một hệ thống có thể cần giữ:

- **Dữ liệu tài khoản:** phục vụ xác thực và sử dụng dịch vụ;
- **Tiến độ học:** hỗ trợ trải nghiệm tiếp tục học;
- **Bản ghi giao dịch:** phục vụ chứng từ hoặc nghĩa vụ pháp lý nếu áp dụng;
- **Nhật ký bảo mật:** phát hiện bất thường và điều tra sự cố;
- **Bản sao lưu:** phục hồi sau mất dữ liệu ngoài ý muốn.

Các mục đích này không tự động có cùng thời hạn lưu. Ví dụ, việc một số bản ghi giao dịch có nghĩa vụ bảo toàn không phải lý do giữ toàn bộ lịch sử hoạt động học tập vĩnh viễn.

### 3.3. Phân loại dữ liệu và chọn biện pháp phù hợp

Các nhóm dữ liệu nhận diện trực tiếp, thông tin đăng nhập, dữ liệu nhạy cảm theo pháp luật áp dụng và dữ liệu suy luận nên được đánh giá rủi ro theo bối cảnh. Tùy mức rủi ro, có thể cân nhắc:

- Tách kho chứa hoặc tách quyền truy cập giữa dữ liệu hoạt động và dữ liệu nhạy cảm.
- Giới hạn trường dữ liệu xuất sang các dịch vụ phân tích.
- Dùng dữ liệu tổng hợp, dữ liệu giả hoặc xử lý trên thiết bị nếu phù hợp với mục đích.
- Áp dụng mã hóa, quản lý khóa và kiểm soát quyền mạnh hơn cho các tập dữ liệu rủi ro cao.
- Hạn chế lưu thông tin nhạy cảm trong log, exception trace, bản dump và công cụ hỗ trợ.

**Giả danh hóa** có thể giảm khả năng nhận diện trực tiếp nhưng dữ liệu vẫn có thể là dữ liệu cá nhân khi còn khả năng liên kết trở lại một người. **Ẩn danh hóa** cần xem xét nguy cơ tái nhận diện trong bối cảnh thực tế, không chỉ xóa cột `name`.

## 4. Kiểm soát bảo mật của hệ thống lưu trữ

Privacy yêu cầu sử dụng dữ liệu đúng mục đích; security cung cấp biện pháp cần thiết để ngăn truy cập và thay đổi không phù hợp.

### 4.1. Quyền tối thiểu và phân tách trách nhiệm

Áp dụng quyền truy cập theo **vai trò, tài nguyên, mục đích thực hiện nhiệm vụ và thời điểm cần thiết**. Một tài khoản dịch vụ gửi thông báo khóa học có thể cần email người nhận nhưng không cần xem hồ sơ thanh toán hoặc toàn bộ lịch sử học tập.

Đối với backup, tài khoản phục hồi, tài khoản tạo bản sao và tài khoản xóa bản sao nên có quyền phù hợp và được quản trị riêng. Không để mọi nhân viên có quyền truy vấn ứng dụng đều tự tải được backup chứa toàn bộ người dùng.

Các biện pháp điển hình:

1. Xác thực mạnh cho nhân sự có quyền quản trị và phục hồi; kiểm soát truy cập đặc quyền.
2. Mỗi dịch vụ dùng danh tính và quyền riêng, giới hạn ở nguồn dữ liệu phải dùng.
3. Ghi nhận sự kiện tạo, đọc, xuất, phục hồi và hủy backup ở mức cần thiết.
4. Kiểm tra và thu hồi quyền khi nhân sự đổi vai trò hoặc nhà cung cấp kết thúc hợp tác.
5. Kiểm soát quyền đọc môi trường khôi phục tạm thời như đối với production.

### 4.2. Mã hóa, quản lý khóa và hạn chế suy diễn sai

**Mã hóa khi truyền và khi lưu** giúp giảm rủi ro lộ dữ liệu do đánh cắp thiết bị, kết nối bị nghe lén hoặc bản sao bị truy cập sai. Nhưng mã hóa không trả lời việc dữ liệu có cần thu thập, được dùng đúng mục đích hoặc phải xóa lúc nào.

Trong thiết kế cần ghi rõ:

- Dữ liệu có được mã hóa khi lưu tại database, object storage, snapshot và backup không?
- Khóa mã hóa nằm ở đâu? Ai có thể sử dụng, thay đổi hoặc thu hồi?
- Có tách quyền quản lý khóa và quyền truy cập dữ liệu phù hợp không?
- Sao lưu khóa hoặc cơ chế khôi phục khóa thế nào để không biến sự cố khóa thành mất dữ liệu vĩnh viễn?
- Khi xoay vòng khóa, các bản backup cũ còn có thể giải mã theo chính sách lưu giữ không?
- Khi xóa khóa để làm dữ liệu không thể đọc được, đã đánh giá mọi bản sao khóa, cache khóa và khả năng khôi phục chưa?

**Crypto-shredding** (làm dữ liệu không thể giải mã bằng cách hủy khóa chuyên biệt) có thể hỗ trợ xóa trong một số kiến trúc, nhất là khi bản backup bất biến; nhưng chỉ hiệu quả khi phạm vi khóa thực sự tách biệt, mọi bản sao khóa được quản lý và không còn bản dữ liệu giải mã nào ở hệ thống khác. Không mặc định rằng “hủy khóa” luôn tương đương với hoàn tất yêu cầu xóa theo pháp luật.

### 4.3. Tính toàn vẹn, giám sát và khả năng kiểm chứng

Backup chỉ hữu ích nếu không bị sửa hỏng và có thể phục hồi. Cần có cơ chế kiểm tra tệp, manifest, checksum hoặc khả năng xác thực tương đương; kiểm tra kết quả tạo bản sao và phát hiện bản sao thiếu hoặc hỏng.

Giám sát nên theo dõi **kết quả thao tác** và rủi ro truy cập, nhưng không sao chép dữ liệu cá nhân thô vào nhật ký chỉ để kiểm tra backup. Một log sự kiện “snapshot X được tạo bởi job Y lúc T” thường phù hợp hơn việc in nội dung toàn bộ hồ sơ người học.

## 5. Backup, replication và các mục tiêu khôi phục

### 5.1. Những cơ chế dễ nhầm lẫn

| Cơ chế | Cách hoạt động điển hình | Phù hợp với trường hợp nào | Hạn chế chính |
| --- | --- | --- | --- |
| **Replication** | Sao chép cập nhật sang nút khác | Sẵn sàng cao và đọc phân tán | Có thể sao chép cả lỗi ứng dụng và lệnh xóa nhầm. |
| **Snapshot** | Ghi trạng thái lưu trữ tại một thời điểm | Quay về mốc thời gian, tạo điểm khôi phục | Phụ thuộc kiến trúc, không luôn độc lập với hệ thống nguồn. |
| **Full backup** | Sao lưu tập dữ liệu cần bảo vệ ở thời điểm tạo | Nền tảng phục hồi độc lập | Tốn dung lượng và thời gian hơn khi dữ liệu lớn. |
| **Incremental backup** | Chỉ lưu thay đổi từ mốc trước theo cơ chế của công cụ | Giảm dữ liệu truyền/lưu | Chuỗi phục hồi có thể phụ thuộc nhiều bản sao. |
| **Differential backup** | Lưu thay đổi từ mốc full gần nhất | Đơn giản hóa một số đường khôi phục | Kích thước thường tăng giữa hai lần full backup. |
| **Point-in-time recovery (PITR)** | Dùng backup cùng nhật ký thay đổi để khôi phục gần mốc mong muốn | Phục hồi trước thao tác nhầm/hỏng dữ liệu | Cần quản trị chuỗi log, khả năng khôi phục và thời hạn giữ. |
| **Archive** | Chuyển dữ liệu ít sử dụng sang kho lưu khác | Giữ hồ sơ theo mục đích và thời hạn đã xác định | Truy cập chậm hơn và vẫn chịu yêu cầu bảo vệ, xóa phù hợp. |

**Sao lưu không thay thế kiểm tra khôi phục.** Một hệ thống báo “backup job succeeded” nhưng không thể khôi phục dữ liệu nhất quán là hệ thống chưa chứng minh khả năng phục hồi.

### 5.2. RPO và RTO

- **Recovery Point Objective (RPO):** mức mất dữ liệu tối đa có thể chấp nhận, tính theo khoảng thời gian dữ liệu chưa kịp được bảo vệ trước sự cố.
- **Recovery Time Objective (RTO):** thời gian mục tiêu để khôi phục dịch vụ sau sự cố.

Ví dụ **giả định**: nếu nền tảng đặt RPO là 15 phút và RTO là 4 giờ cho dữ liệu tiến độ học, kiến trúc cần có cơ chế ghi và giữ bản thay đổi đủ thường xuyên, đồng thời quy trình khôi phục đáp ứng thời gian cho phép. Đây là quyết định nghiệp vụ dựa trên rủi ro, không phải chuẩn chung cho mọi dữ liệu.

RPO/RTO càng nghiêm ngặt có thể làm tăng tần suất sao lưu, số bản sao và chi phí vận hành. Đội phụ trách privacy cần tham gia để xem **bản sao mới được tạo ra có được đưa vào data map, phân quyền và quy tắc lưu giữ không**.

### 5.3. Các nguyên tắc dự phòng

Mô hình “**3-2-1**” thường được dùng như nguyên tắc khởi đầu: có nhiều bản sao, đa dạng phương tiện/vùng lưu và ít nhất một bản nằm ở vị trí tách biệt. Trong nhiều hệ thống hiện đại, cần cân nhắc thêm **bản sao bất biến hoặc cách ly**, khả năng phục hồi khóa và kiểm thử phục hồi định kỳ.

Dù chọn chiến lược nào, phải xác định:

- Sao lưu để khôi phục lỗi nào, trong phạm vi hệ thống nào?
- Bản sao độc lập tới mức nào khi production bị xóa, ransomware hoặc quyền quản trị bị chiếm?
- Bản sao lưu ở quốc gia/khu vực nào? Có luồng chuyển dữ liệu cần đánh giá thêm không?
- Ai đọc, giải mã, phục hồi và hủy bản sao?
- Bản sao tồn tại tối đa bao lâu và bằng cơ chế nào hết hạn?
- Khi khôi phục dữ liệu cũ, quy trình sửa/xóa dữ liệu cá nhân sẽ được áp lại như thế nào?

## 6. Thời hạn lưu giữ: một chính sách cho từng mục đích

**Retention (lưu giữ)** là quy định về thời gian hoặc điều kiện dữ liệu được phép tiếp tục tồn tại. Với mỗi nhóm dữ liệu, chính sách cần có:

1. **Loại dữ liệu và mục đích**: ví dụ email tài khoản, tiến độ học, nhật ký bảo mật.
2. **Căn cứ xử lý và điều kiện giữ lại**: nhu cầu dịch vụ, nghĩa vụ pháp lý, yêu cầu xử lý tranh chấp nếu thực sự áp dụng.
3. **Thời điểm bắt đầu tính**: khi tạo bản ghi, kết thúc giao dịch, đóng tài khoản, hết hợp đồng hoặc một sự kiện đã xác định.
4. **Thời hạn/tiêu chí kết thúc**: quy tắc cụ thể đã được phê duyệt, không phải “lưu cho đến khi tiện xóa”.
5. **Hành động kết thúc**: xóa, ẩn danh hoặc chuyển sang lưu hạn chế nếu có căn cứ phù hợp.
6. **Phạm vi bản sao**: primary, replica, cache, log, export, analytics, snapshot, backup, archive và bên nhận.
7. **Chủ sở hữu, bằng chứng và ngoại lệ**: ai phê duyệt, chạy tác vụ, xem lỗi và xác nhận hoàn tất.

### 6.1. Ví dụ ma trận lưu giữ

| Tập dữ liệu | Vì sao giữ | Điều kiện xem xét kết thúc | Lưu ý backup |
| --- | --- | --- | --- |
| Hồ sơ tài khoản | Xác thực và sử dụng dịch vụ | Đóng tài khoản hoặc hết mục đích, trừ dữ liệu phải giữ hợp lệ | Xem xét dữ liệu cũ trong ảnh chụp và khả năng tái xuất hiện khi restore. |
| Tiến độ học | Hiển thị và tiếp tục khóa học | Kết thúc mục đích hoặc yêu cầu quyền hợp lệ | Lệnh xóa cần tính tới kho phân tích và bản sao phục hồi. |
| Nhật ký đăng nhập | Bảo mật và điều tra | Hết thời hạn của chính sách log | Tránh log trùng lặp và ghi nội dung nhạy cảm không cần thiết. |
| Chứng từ giao dịch (nếu có) | Vận hành và nghĩa vụ áp dụng | Hết thời hạn nghĩa vụ tương ứng | Phân tách khỏi dữ liệu khác để không giữ dư thừa. |
| Snapshot/backup | Khôi phục sự cố | Hết chu kỳ backup và ngoại lệ hợp lệ | Hết hạn và hủy theo cơ chế được xác minh, hạn chế sử dụng ngoài mục đích phục hồi. |

Không đặt thời hạn số cụ thể chỉ bằng suy đoán. Quy tắc chính thức phải do chủ sở hữu dữ liệu và bộ phận có trách nhiệm phê duyệt dựa trên mục đích, yêu cầu vận hành và pháp luật áp dụng.

### 6.2. TTL, versioning và vòng đời đối tượng

**TTL (time to live)** có thể dùng cho cache hoặc bản ghi có hạn rõ ràng, nhưng cần biết TTL bắt đầu từ lúc nào và tác vụ hết hạn hoạt động ra sao. Object storage có **versioning**, log có **rotation**, database có **partition** và backup có **retention schedule**: các cơ chế này cần được phối hợp, vì xóa phiên bản hiện tại chưa chắc xóa phiên bản cũ.

Với dữ liệu liên quan pháp lý, chính sách có thể yêu cầu **legal hold** hoặc bảo toàn tạm thời. Phạm vi bảo toàn phải được xác định và kiểm soát; không dùng một ngoại lệ hẹp làm lý do giữ mọi bản sao hoặc sử dụng dữ liệu cho các mục đích khác.

## 7. Khi người dùng yêu cầu xóa nhưng dữ liệu còn trong backup

Đây là một trong những tình huống thực tế quan trọng nhất.

Giả sử học viên yêu cầu xóa dữ liệu và yêu cầu được xác định là hợp lệ. Nhóm xóa tài khoản trong database chính lúc 10:00, nhưng backup được tạo lúc 09:00 vẫn giữ hồ sơ đó. Nếu bản backup được dùng để phục hồi vào tuần sau, hồ sơ có thể quay lại trừ khi quy trình có biện pháp ngăn chặn.

**Không nên tuyên bố “đã xóa hoàn toàn khỏi mọi nơi”** chỉ sau một câu lệnh xóa trên database chính.

### 7.1. Phân biệt nguồn đang hoạt động và backup phục hồi

**Trong hệ thống hoạt động**, dữ liệu đủ điều kiện xóa nên được xử lý theo quy trình có thể theo dõi: database, replica, cache, chỉ mục, kho phân tích, export hoặc dịch vụ đối tác tương ứng.

**Trong backup phục hồi**, việc xóa chọn lọc ngay một bản sao có thể bất khả thi hoặc làm hỏng tính toàn vẹn phục hồi, tùy công nghệ và cấu hình bất biến. Cách xử lý cần được đánh giá theo pháp luật áp dụng, khả năng kỹ thuật và chính sách được phê duyệt; các biện pháp có thể gồm:

- Hạn chế truy cập và sử dụng backup **chỉ cho mục đích khôi phục**.
- Giữ backup trong **chu kỳ hết hạn xác định**, không kéo dài vô thời hạn.
- Ghi nhận các yêu cầu xóa hoặc thay đổi đã có hiệu lực để **tái áp dụng** sau khi khôi phục.
- Nếu kiến trúc hỗ trợ, dùng mã hóa/khóa chuyên biệt hoặc giải pháp xử lý bản sao phù hợp.
- Ghi rõ hạn chế và thời gian xử lý phù hợp trong quy trình nội bộ, tránh cam kết với chủ thể dữ liệu vượt quá điều đã xác minh.

Không có một thiết kế duy nhất hợp lệ cho mọi hệ thống. Cần đánh giá từng trường hợp và yêu cầu pháp lý tương ứng, đặc biệt khi xử lý dữ liệu nhạy cảm hoặc dữ liệu thuộc phạm vi phải bảo toàn.

### 7.2. Luồng xóa và khôi phục an toàn

~~~mermaid
flowchart TD
    A["Yêu cầu xóa hợp lệ"] --> B["Xác định phạm vi và<br/>ngoại lệ giữ lại"]
    B --> C["Xóa/ẩn danh<br/>nguồn đang hoạt động"]
    C --> D["Đồng bộ cache, index,<br/>analytics và bên nhận"]
    D --> E["Ghi bằng chứng tối thiểu<br/>và trạng thái xử lý"]
    E --> F["Backup được bảo vệ,<br/>giữ theo lịch hết hạn"]
    G["Sự cố cần restore"] --> H["Khôi phục vào môi trường<br/>cách ly, kiểm tra bảo mật"]
    H --> I["Tái áp dụng những thay đổi/xóa<br/>còn hiệu lực sau mốc backup"]
    I --> J["Kiểm tra dữ liệu và quyền<br/>trước khi mở dịch vụ"]
    F -. "Bản backup được dùng" .-> H
~~~

Điểm đặc biệt cần lưu ý: nếu bản sao lưu được dùng để phục hồi dữ liệu vào thời điểm trước khi xóa, bước xử lý sau khôi phục phải có đủ thông tin để không đưa dữ liệu đã xóa quay lại hệ thống phục vụ người dùng.

### 7.3. Nhật ký xóa cũng cần được tối thiểu hóa

Một **deletion journal** hoặc sổ sự kiện có thể hỗ trợ áp lại thao tác đã thực hiện sau thời điểm backup. Nhưng sổ này cũng có thể là dữ liệu cá nhân, cần có mục đích, quyền, thời hạn và dữ liệu tối thiểu. Có thể lưu mã đối tượng, loại sự kiện, phiên bản hoặc thời điểm cần thiết; không tự động lưu bản sao toàn bộ hồ sơ vừa xóa.

Ví dụ **mã giả** về chuỗi khôi phục, không phải đoạn mã production:

~~~text
restore(candidate_backup)
verify_backup_integrity()
isolate_restored_environment()

for event in approved_post_backup_change_log:
    if event.kind == "DELETE_SUBJECT_DATA":
        apply_deletion_to_all_relevant_stores(event.subject_reference)
    if event.kind == "RESTRICT_PROCESSING":
        reapply_processing_restriction(event.subject_reference)

verify_authorization_and_privacy_state()
verify_required_data_consistency()
approve_service_reopening()
~~~

Giải pháp thực tế còn phải xử lý **đơn hàng, giao dịch, thay đổi dữ liệu khác** sau mốc backup, tính nhất quán giữa dịch vụ, dữ liệu phát sinh mới và thứ tự sự kiện. Mục tiêu ở đây là nhận diện **rủi ro tái xuất hiện dữ liệu cá nhân**, không trình bày mã giả như một quy trình khôi phục hoàn chỉnh.

## 8. Sao lưu bất biến và quyền xóa: quản lý đánh đổi đúng cách

Backup **immutable** hoặc **write once/read many (WORM)** có thể ngăn kẻ tấn công, mã độc tống tiền hoặc người quản trị xóa/sửa bản phục hồi trong thời gian bảo vệ. Đây là biện pháp tăng khả năng khôi phục.

Tuy nhiên, khả năng **không thể sửa/xóa ngay** có thể mâu thuẫn với kỳ vọng xóa trực tiếp từng bản ghi khi một yêu cầu quyền dữ liệu được chấp nhận. Vì vậy, trước khi bật chính sách bất biến dài hạn, phải trả lời:

- Phạm vi snapshot/backup bao gồm những dữ liệu cá nhân nào?
- Thời gian bất biến có ngắn nhất có thể mà vẫn đáp ứng mục tiêu khôi phục không?
- Có thể phân vùng dữ liệu hoặc tách khóa để giảm việc phải giữ cả tập lớn không?
- Lịch hết hạn có thực thi tự động và có thể chứng minh không?
- Sau restore, các yêu cầu xóa, hạn chế xử lý và thay đổi quyền được áp dụng lại thế nào?
- Có ngoại lệ bắt buộc nào cần xử lý qua quy trình pháp lý và quản trị đã xác định không?

Đây là bài toán thiết kế đồng thời giữa **khả năng phục hồi, nghĩa vụ dữ liệu và tính khả thi kỹ thuật**. Trì hoãn quyết định đến khi nhận yêu cầu xóa đầu tiên thường làm tăng chi phí và rủi ro.

## 9. Minh bạch về lưu trữ, chia sẻ và vị trí dữ liệu

Người dùng có thể được thông báo rằng một dịch vụ dùng dữ liệu để cung cấp khóa học. Nhưng nếu dữ liệu cũng chuyển tới dịch vụ email, trung tâm hỗ trợ, kho phân tích hoặc vùng backup khác quốc gia, tổ chức cần xem thông báo và căn cứ xử lý hiện có có phản ánh đúng hoạt động đó không.

Các câu hỏi cần đối chiếu:

1. **Nhóm bên nhận** dữ liệu là ai, nhận trường nào và dùng vào mục đích gì?
2. Nhà cung cấp có được sử dụng dữ liệu cho mục đích riêng hoặc giao nhà thầu phụ xử lý không?
3. Họ lưu dữ liệu ở đâu? Vị trí phục hồi dự phòng có khác vị trí hoạt động không?
4. Khi hợp đồng kết thúc, có điều kiện hoàn trả/xóa dữ liệu và xác nhận thích hợp không?
5. Khi có yêu cầu truy cập, sửa hoặc xóa, họ có quy trình phối hợp và thời hạn phù hợp không?
6. Việc chuyển dữ liệu giữa các quốc gia/khu vực có phát sinh nghĩa vụ bổ sung theo pháp luật áp dụng không?

Một hệ thống có thể lưu database chính trong khu vực dự kiến nhưng bản backup tự động sang khu vực khác. Vì vậy, data map và đánh giá vị trí xử lý phải bao gồm **toàn bộ cơ chế dự phòng**, không chỉ cấu hình vùng của primary database.

## 10. Ví dụ thiết kế chính sách lưu trữ và backup

Đội kỹ thuật có thể dùng một bản ghi cấu hình hoặc tài liệu có cấu trúc để mô tả quyết định đã được duyệt, nhưng phải tách **mẫu tài liệu** khỏi hệ thống thực thi.

Ví dụ YAML minh họa:

~~~yaml
data_asset: learner_progress
owner: learning_product_team
data_subject: learner

purpose:
  primary: resume_learning_and_track_completion
  authorized_secondary: []

storage:
  primary: learning_database
  replicas: [learning_read_replica]
  derived_copies: [learning_analytics_aggregate]
  logs: minimize_personal_fields

security_controls:
  encryption_in_transit: required
  encryption_at_rest: required
  access: least_privilege
  restore_access: restricted_and_audited

backup:
  objective: disaster_recovery
  schedule: approved_recovery_policy
  protection: isolated_and_integrity_checked
  restore_validation: scheduled_restore_test
  retention: approved_backup_retention
  expiration: automated_and_verified

lifecycle:
  retention_trigger: account_closed_or_purpose_ended
  exceptions: evaluate_applicable_legal_obligations
  deletion_targets:
    - primary_database
    - read_replica
    - cache
    - search_index
    - relevant_analytics_copies
  restored_data: reapply_effective_deletion_and_restriction_events

accountability:
  policy_approver: privacy_and_data_owner
  operations_owner: platform_operations
  review_trigger: new_storage_or_new_processing_purpose
~~~

**Giới hạn ví dụ:** các giá trị như `approved_backup_retention` và `approved_recovery_policy` là chỗ dành cho chính sách đã phê duyệt, **không phải thời hạn hoặc biện pháp có hiệu lực tự động**. Khả năng xóa/chỉ mục/kho dữ liệu phụ thuộc kiến trúc. Nhóm phải điền quy tắc, nơi lưu thật, người chịu trách nhiệm và cơ chế kiểm chứng trước khi đưa vào vận hành.

### Lưu trữ “ít dữ liệu” khác gì với “ít bản sao”?

Có thể một tập dữ liệu cần **nhiều bản sao để phục hồi** nhưng chỉ chứa **những trường cần thiết**. Ngược lại, một database đơn lẻ nhưng giữ quá nhiều trường trong nhiều năm vẫn có rủi ro privacy. Cần đánh giá **cả số lượng bản sao, loại dữ liệu, mục đích và thời gian**.

## 11. Khôi phục dữ liệu an toàn: từng bước có trách nhiệm

Một quy trình khôi phục cần đi xa hơn lệnh restore kỹ thuật:

### Trước khi xảy ra sự cố

1. Xác định **dịch vụ, tập dữ liệu, RPO/RTO** và bản sao phù hợp.
2. Lập bản đồ các thành phần liên quan: ứng dụng, database, object storage, khóa, queue, search, analytics.
3. Quản lý quyền và thông tin bí mật cho quá trình khôi phục; có môi trường cách ly để kiểm tra.
4. Ghi chính sách giữ bản sao và cách xử lý dữ liệu cá nhân đã thay đổi/xóa sau thời điểm backup.
5. Kiểm thử phục hồi theo lịch và theo thay đổi lớn, ghi lại thời gian và lỗi phát hiện.

### Khi cần khôi phục

1. **Xác định phạm vi sự cố và mốc dữ liệu** có thể khôi phục; tránh mở bản sao bị xâm nhập hoặc hỏng.
2. **Kiểm tra tính toàn vẹn, quyền truy cập và khóa** trước khi đọc bản sao.
3. **Phục hồi vào môi trường cách ly**, giới hạn quyền truy cập nhân sự và dịch vụ.
4. **Đối soát thay đổi sau mốc backup**, đặc biệt những tác vụ xóa, hạn chế xử lý hoặc sửa dữ liệu đã có hiệu lực.
5. **Xác minh dữ liệu nghiệp vụ, quyền truy cập và trạng thái privacy**, gồm bản sao dẫn xuất có thể cần tái tạo.
6. **Phê duyệt mở dịch vụ**, theo dõi những lỗi còn lại và hoàn tất báo cáo sự cố.

### Sau khi khôi phục

- Xóa hoặc hạn chế truy cập các bản copy tạm dùng cho kiểm tra, theo chính sách.
- Thu hồi quyền và thông tin xác thực tạm thời nếu đã dùng.
- Xác minh bản sao mới không vô tình thay đổi vị trí, phạm vi hoặc thời hạn lưu đã duyệt.
- Lưu bằng chứng tối thiểu về đợt kiểm thử/khôi phục và các quyết định có trách nhiệm.
- Cập nhật quy trình nếu phát hiện dữ liệu đã xóa tái xuất hiện, tác vụ xóa thất bại hoặc backup không phục hồi được.

## 12. Privacy Impact Assessment cho thay đổi lưu trữ

**Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)** là phương pháp nhận diện tác động đến cá nhân, kiểm tra tính cần thiết và thiết kế biện pháp giảm rủi ro. Việc đánh giá có bắt buộc hay không và ngưỡng thực hiện phụ thuộc pháp luật áp dụng; đây cũng là công cụ quản trị hữu ích khi phạm vi lưu trữ thay đổi đáng kể.

Những thay đổi đáng xem xét gồm:

- Chuyển từ một vùng lưu sang nhiều vùng/nhà cung cấp hoặc chuyển dữ liệu qua biên giới.
- Bật snapshot thường xuyên hơn, lưu backup lâu hơn hoặc dùng backup bất biến dài hạn.
- Tạo kho dữ liệu mới bằng cách kết hợp nhiều nguồn hoặc bổ sung dữ liệu nhạy cảm.
- Đưa dữ liệu production vào môi trường kiểm thử, dịch vụ hỗ trợ hoặc hệ thống AI.
- Thay đổi chính sách thời hạn lưu hoặc chuyển dữ liệu từ kho hoạt động sang archive.
- Triển khai luồng sao lưu/khôi phục không có khả năng áp lại yêu cầu xóa hoặc hạn chế xử lý.

### Bảng rủi ro minh họa

| Tình huống | Hậu quả đối với cá nhân | Biện pháp cần xem xét |
| --- | --- | --- |
| Backup bị đọc trái phép | Tiết lộ hồ sơ và dữ liệu nhạy cảm | Mã hóa, quyền riêng, cách ly, kiểm tra truy cập và quản lý khóa. |
| Lưu bản backup quá lâu | Kéo dài nguy cơ lộ hoặc sử dụng dữ liệu không còn cần thiết | Lịch hết hạn và hủy bản sao, giám sát tuân thủ retention. |
| Restore làm dữ liệu đã xóa xuất hiện lại | Vô hiệu hóa kết quả thực hiện quyền đã được chấp thuận | Nhật ký thay đổi phù hợp, đối soát và tái áp dụng tác vụ sau restore. |
| Bản sao chuyển khu vực ngoài dự kiến | Tác động đến minh bạch, nghĩa vụ chuyển và quyền kiểm soát | Cập nhật data map, đánh giá căn cứ và điều kiện nhà cung cấp/vùng lưu. |
| Tệp xuất/test chứa dữ liệu thật | Rò rỉ qua máy cá nhân hoặc môi trường ít được bảo vệ | Dữ liệu giả/tổng hợp, kiểm soát export, hạn lưu và xóa sau thử nghiệm. |
| Backup chứa quá nhiều dữ liệu không cần thiết | Tăng quy mô hậu quả khi sự cố | Phân loại và tối thiểu hóa tập dữ liệu được sao lưu. |

PIA tốt không dừng ở việc cho điểm “cao/trung bình/thấp”; phải ghi người chịu trách nhiệm, biện pháp giảm thiểu, rủi ro còn lại và điều kiện đưa thay đổi vào vận hành.

## 13. Kiểm thử và bằng chứng vận hành

### 13.1. Kiểm tra nội dung backup và khả năng khôi phục

Một chu kỳ kiểm thử cần kiểm tra:

- **Có đủ bản sao cần thiết không?** Job có chạy theo lịch, kiểm tra thành công và phát hiện thiếu không?
- **Có thể khôi phục được không?** Dữ liệu nhất quán, khóa và các phụ thuộc còn dùng được?
- **Có đáp ứng RPO/RTO đã xác định không?** Đo trên bài thử thực tế, không suy từ thông số nhà cung cấp.
- **Quyền có được giữ đúng không?** Tài khoản thử nghiệm không được mở truy cập rộng hơn production.
- **Privacy có được giữ đúng không?** Dữ liệu đã xóa hoặc hạn chế sử dụng sau mốc backup không vô tình xuất hiện trở lại.
- **Bản sao hết hạn có được hủy không?** Có theo dõi lỗi và xử lý ngoại lệ giữ lại?

### 13.2. Chỉ số có thể theo dõi

| Chỉ số | Ý nghĩa |
| --- | --- |
| Tỷ lệ backup thành công và kết quả kiểm tra tính toàn vẹn | Phát hiện rủi ro mất khả năng phục hồi. |
| Tỷ lệ bài thử khôi phục đạt RPO/RTO | Đo năng lực phục hồi đã thiết kế. |
| Tỷ lệ kho dữ liệu cá nhân có chính sách và chủ sở hữu rõ ràng | Đo độ bao phủ quản trị lưu trữ. |
| Số bản sao quá hạn chính sách chưa được xử lý | Phát hiện kéo dài thời gian giữ không cần thiết. |
| Số yêu cầu xóa/sửa chưa đồng bộ giữa các kho | Phát hiện sai lệch trạng thái vòng đời dữ liệu. |
| Số bài thử restore có lỗi tái xuất hiện dữ liệu đã xóa | Đánh giá hiệu quả quy trình privacy sau khôi phục. |
| Số ngoại lệ truy cập backup chưa được đóng | Phát hiện quyền đặc biệt vượt nhu cầu. |

Chỉ số cũng phải được thiết kế theo nguyên tắc tối thiểu hóa: báo cáo tỷ lệ, trạng thái và định danh tác vụ phù hợp thường đủ; không cần đưa toàn bộ hồ sơ học viên vào dashboard vận hành.

## 14. Tình huống xuyên suốt: mất database của nền tảng học trực tuyến

Giả sử một nền tảng có 200.000 tài khoản. Hệ thống lưu dữ liệu người học trên database chính, sao lưu theo lịch và lưu các snapshot để phục hồi lỗi thao tác. Hai tuần trước sự cố, một số học viên đã yêu cầu xóa dữ liệu và các yêu cầu đủ điều kiện đã được xử lý trên hệ thống hoạt động.

Một sự cố vận hành khiến database chính không thể dùng. Đội vận hành chuẩn bị khôi phục từ snapshot cũ hơn thời điểm các yêu cầu xóa.

### Cách làm thiếu kiểm soát

- Restore trực tiếp snapshot vào production và mở ngay cho người dùng.
- Không kiểm tra snapshot có chứa dữ liệu đã xóa hay không.
- Không áp lại các thay đổi và yêu cầu quyền sau mốc snapshot.
- Giữ bản copy tạm để “dùng khi cần”.
- Coi thao tác restore thành công là đủ bằng chứng phục hồi hoàn tất.

Hậu quả có thể là tài khoản đã đóng hoặc dữ liệu cần xóa xuất hiện lại, thông tin học tập cũ được xử lý ngoài phạm vi phù hợp, hoặc dữ liệu được lộ trong môi trường khôi phục.

### Cách tiếp cận có kiểm soát

1. **Xác định mốc phục hồi** và khoảng thay đổi mất mát dự kiến theo RPO.
2. **Kiểm tra tính toàn vẹn và tính an toàn của snapshot**, khôi phục vào vùng cách ly với quyền hạn chế.
3. **Đối soát dữ liệu phát sinh và thay đổi kể từ mốc sao lưu**, gồm cả các sự kiện xóa/sửa/hạn chế xử lý còn hiệu lực.
4. **Đồng bộ các kho liên quan** như cache, search, analytics và hệ thống đối tác theo luồng xử lý đã định.
5. **Kiểm thử nghiệp vụ và quyền truy cập**, xác minh rằng hồ sơ đã được xóa hợp lệ không xuất hiện lại trong dịch vụ.
6. **Phê duyệt mở lại dịch vụ**, theo dõi lỗi và dọn các bản khôi phục tạm theo chính sách.
7. **Ghi lại kết quả và cập nhật bài thử phục hồi**, để lần sau có thể chứng minh quy trình.

Với hệ thống phân tán, không phải mọi thay đổi sau mốc backup đều có thể áp bằng một nhật ký đơn giản. Phải dùng thiết kế nhất quán, log thay đổi và quy trình kiểm thử phù hợp với dữ liệu nghiệp vụ thực tế. Những dữ liệu không thể khôi phục đúng RPO hoặc những quyền chưa thể tái áp dụng phải được đánh giá rõ trước khi mở dịch vụ.

### Câu hỏi để thảo luận

1. Nếu chỉ còn bản snapshot cũ chứa dữ liệu đã xóa, cần kiểm tra điều gì trước khi mở lại dịch vụ?
2. Tại sao backup bất biến có thể vừa tốt cho bảo mật vừa tạo thách thức cho yêu cầu xóa?
3. Vì sao tăng tần suất snapshot không đồng nghĩa giảm mọi rủi ro privacy?
4. Nếu một nhà cung cấp cloud đưa bản sao sang khu vực khác, đội sản phẩm và quyền riêng tư cần xem lại những gì?

**Gợi ý:** cần xem mục đích, phạm vi bản sao, căn cứ và thông báo, người nhận, thời hạn giữ, khả năng khôi phục và cơ chế tái áp dụng yêu cầu quyền dữ liệu.

## 15. Checklist thiết kế lưu trữ và sao lưu có trách nhiệm

Dùng bảng kiểm này khi thiết kế mới hoặc review một hệ thống đang hoạt động.

### Dữ liệu và mục đích

- [ ] Có danh mục trường dữ liệu cá nhân, mục đích và chủ sở hữu từng tập dữ liệu.
- [ ] Đã giảm dữ liệu không cần thiết trước khi đưa vào kho chính, log, cache, analytics và backup.
- [ ] Có sơ đồ data flow thể hiện bản gốc, bản sao và nhà cung cấp.
- [ ] Đã kiểm tra căn cứ xử lý và nội dung thông báo khi thay đổi nơi lưu hoặc mục đích.

### Thiết kế kỹ thuật

- [ ] Dữ liệu được bảo vệ khi truyền và khi lưu bằng biện pháp phù hợp.
- [ ] Quyền backup, quyền khôi phục và quyền quản lý khóa được giới hạn, theo dõi và thu hồi.
- [ ] Replica, snapshot và backup có vai trò rõ; không xem chúng là các cơ chế thay thế cho nhau.
- [ ] RPO/RTO được xác định theo nhu cầu nghiệp vụ và được thử nghiệm.
- [ ] Có khả năng phát hiện backup lỗi, bản sao hỏng và thao tác bất thường.
- [ ] Vị trí lưu và khu vực phục hồi được đánh giá, kể cả nghĩa vụ chuyển dữ liệu nếu có.

### Vòng đời và quyền riêng tư

- [ ] Mỗi tập dữ liệu có chính sách lưu giữ, điều kiện hết hạn và ngoại lệ hợp lệ.
- [ ] Có cách xóa/ẩn danh dữ liệu ở nguồn chính và các bản sao có thể xử lý theo quy trình.
- [ ] Backup có vòng đời hết hạn thực tế và được hạn chế sử dụng ngoài mục đích phục hồi.
- [ ] Đã thiết kế xử lý dữ liệu cá nhân đã xóa/sửa khi restore từ mốc cũ.
- [ ] Quy trình thực hiện quyền của chủ thể dữ liệu có thể kiểm tra kết quả ở các kho liên quan.
- [ ] Có bằng chứng kiểm thử, báo cáo ngoại lệ và người chịu trách nhiệm xử lý lỗi.
- [ ] Thay đổi lớn về lưu trữ, bản sao hoặc thời hạn được xem xét tác động quyền riêng tư.

## Ghi nhớ

**Lưu trữ và sao lưu là hai phần không thể tách rời của vòng đời dữ liệu cá nhân.** Security giúp dữ liệu không bị mất, lộ hoặc bị sửa trái phép; privacy yêu cầu biết vì sao dữ liệu và từng bản sao tồn tại, ai có quyền dùng, được giữ tới khi nào, chia sẻ ở đâu và kết thúc xử lý ra sao. Một kiến trúc tốt bảo đảm **khôi phục được khi cần** đồng thời có thể **thực hiện và chứng minh các quyết định về quyền riêng tư**, kể cả sau khi phục hồi từ một bản sao cũ.
