# Kiểm soát xuất dữ liệu nội bộ

Trong chương **Sử dụng dữ liệu nội bộ** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, xuất dữ liệu là một thao tác có thể biến thông tin vốn nằm trong hệ thống có kiểm soát thành **bản sao độc lập, dễ chuyển tiếp, chỉnh sửa và khó thu hồi**. Nút tải CSV, báo cáo PDF, truy vấn SQL, bản chụp cơ sở dữ liệu, tệp log hay notebook phân tích đều có thể là những con đường xuất dữ liệu.

Ví dụ, nhân viên phụ trách cấp chứng chỉ chỉ cần biết **học viên nào đủ điều kiện hoàn thành khóa**. Nếu chức năng Export tự tải mọi tên, email, điểm số, bài làm, ghi chú hỗ trợ và lịch sử truy cập, bản xuất chứa nhiều dữ liệu không cần thiết. Tệp có thể được gửi nhầm, nằm lâu trên laptop hoặc bị tự đồng bộ lên nơi khác. **Việc người xuất và người nhận đều thuộc tổ chức không tự khiến hoạt động trở nên phù hợp với mục đích hoặc an toàn.**

**Kiểm soát xuất dữ liệu nội bộ** là tập hợp quyết định và biện pháp nhằm xác định **mục đích, quyền, phạm vi bản ghi, trường dữ liệu, người nhận, kênh truyền, thời hạn, khả năng truy vết và cách thu hồi/xóa** một bản xuất. Nó nối **Privacy by Design** với giới hạn mục đích, tối thiểu hóa, minh bạch, quyền chủ thể dữ liệu, chia sẻ, lưu giữ và đánh giá tác động quyền riêng tư.

> **Thông điệp:** Có quyền xem một màn hình không đồng nghĩa có quyền tải toàn bộ dữ liệu phía sau màn hình đó. Một bản xuất nên chỉ có **dữ liệu tối thiểu cho mục đích được phép, được tạo và trao đúng người, trong môi trường được bảo vệ, với thời hạn và trách nhiệm xử lý rõ ràng**.

**Giới hạn pháp lý:** Danh mục dữ liệu nhạy cảm, điều kiện xử lý, quyền, nghĩa vụ thông báo và yêu cầu PIA/DPIA thay đổi theo luật và bối cảnh. Các vai trò, ngưỡng, quy trình và thời hạn trong bài là minh họa quản trị; **không mặc định là yêu cầu pháp lý chung**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **xem dữ liệu, truy vấn, tải bản xuất, chia sẻ nội bộ và chuyển cho bên thứ ba**.
2. Nhận diện các đường xuất qua **CSV, XLSX, PDF, JSON, API, BI, SQL, notebook, job ETL, backup, log và ảnh chụp**.
3. Đánh giá nhu cầu theo **mục đích, dữ liệu, quyền, chủ thể, người nhận, kênh và thời hạn**.
4. Áp dụng **least privilege, RBAC/ABAC, phân quyền theo hàng/cột, phân tách quyền xem/xuất** và phê duyệt theo rủi ro.
5. Giảm dữ liệu xuất bằng **lọc dòng, chọn cột, tổng hợp, giảm độ chính xác, masking và bút danh hóa**.
6. Mô tả giới hạn của **anonymization, hashing, DLP, watermark và revoke link**.
7. Thiết kế export service có **policy enforcement, schema allowlist, file delivery an toàn, audit và retention**.
8. Viết acceptance criteria cho đường đi bình thường, truy cập sai, export quá rộng, retry, thay đổi quyền và bản xuất hết hạn.
9. Hỗ trợ quyền chủ thể và xử lý sự cố khi xuất nhầm hoặc rò dữ liệu.
10. Dùng biểu mẫu, ma trận truy vết, risk register, kịch bản và checklist để cải thiện vận hành.

## 2. Định nghĩa và ranh giới xuất dữ liệu nội bộ

**Data export** là việc tạo hoặc chuyển một bản biểu diễn dữ liệu khỏi điểm kiểm soát ban đầu để một người, hệ thống hoặc tác vụ khác có thể dùng. Kết quả không nhất thiết là tệp: một API, bộ kết quả truy vấn, bản sao clipboard hoặc kho phân tích mới cũng có thể đóng vai trò bản xuất.

**Nội bộ** mô tả phạm vi tổ chức theo mô hình vận hành. Nó không tự bảo đảm dữ liệu chỉ được dùng đúng mục đích, không có người nhận ngoài tổ chức, hoặc không phát sinh nghĩa vụ về quyền riêng tư.

| Thao tác | Ví dụ | Đặc điểm rủi ro |
| --- | --- | --- |
| Xem tại ứng dụng | Nhân viên xem tiến độ của khóa được phân công. | Quyền truy cập tại nguồn có thể còn được thực thi. |
| Tải báo cáo | Download CSV danh sách học viên. | Tạo bản sao dễ sao chép, lưu lâu, chuyển nhầm. |
| Sao chép thủ công | Copy bảng, chụp màn hình, in giấy. | Khó giám sát và thu hồi. |
| Truy vấn BI/SQL | Kết quả truy vấn chứa hồ sơ cá nhân. | Có thể bỏ qua ràng buộc của giao diện sản phẩm. |
| Job xuất định kỳ | Báo cáo tự tạo hằng ngày. | Bản sao tăng dần, người nhận hoặc quyền thay đổi. |
| Chuyển hệ thống nội bộ | ETL từ hệ thống học sang warehouse. | Mở rộng mục đích, nơi lưu, người truy cập và thời hạn. |
| Sao lưu/phục hồi | Clone database để debug. | Bản sao có thể chứa toàn bộ dữ liệu và quyền. |
| Chuyển ra vendor | Gửi tệp cho đối tác nghiên cứu. | Cần thêm quy trình chia sẻ bên ngoài và điều kiện áp dụng. |

**Không chỉ kiểm soát nút Export.** Nếu một tài khoản bị chặn tải CSV nhưng vẫn có quyền đọc toàn bộ bảng qua SQL, API phân trang, notebook hoặc snapshot, bản chất rủi ro chưa được giải quyết.

### 2.1. Export không tự là hành vi sai

Đối soát chứng chỉ, hỗ trợ người học, điều tra sự cố hoặc đáp ứng quyền cá nhân có thể cần một bản xuất. Mục tiêu là **cho phép đúng nhu cầu trong phạm vi được đánh giá**, không phải cấm mọi bản sao rồi buộc nhân viên dùng đường vòng.

## 3. Vì sao bản xuất có rủi ro privacy?

Tại ứng dụng gốc, tổ chức có thể kiểm soát quyền theo lớp/khóa, che một số trường, ghi log truy cập, hết hạn dữ liệu và thực hiện yêu cầu xóa. Khi người dùng tải tệp:

- Dữ liệu có thể nằm trên thiết bị không được quản lý.
- File bị chuyển tiếp đến danh sách email hoặc workspace rộng quyền.
- Người nhận có thể liên kết với dữ liệu ở mục đích khác.
- Bản xuất có thể tồn tại sau khi quyền bị thu hồi.
- Dữ liệu sai hoặc đã được đính chính vẫn nằm ở file cũ.
- Một yêu cầu xóa/hạn chế khó xác định hết các bản sao.
- Những trường không cần cho công việc có thể gây tiết lộ riêng tư.
- Nội dung được chuyển sang công cụ AI, phân tích hoặc cloud khác.
- Việc tạo nhiều file định kỳ làm tăng bề mặt rủi ro theo thời gian.

**Một hoạt động nội bộ cũng có thể ảnh hưởng nghiêm trọng đến cá nhân mà không có tấn công bên ngoài.** Ví dụ giảng viên của khóa A xuất nhầm điểm của khóa B, hoặc bộ phận tuyển dụng dùng dữ liệu tiến độ vốn chỉ nhằm phục vụ học tập.

## 4. Những đường xuất phải được kiểm kê

### 4.1. Do con người thao tác

- Download, Export, Print trong sản phẩm.
- CSV, XLSX, PDF, JSON, email attachment.
- Trích kết quả từ dashboard, report builder hoặc BI.
- SQL client và notebook.
- Công cụ hỗ trợ/ticket hoặc CRM nội bộ.
- Tải log, APM trace, crash dump và tệp điều tra.
- Copy/paste, ảnh chụp, chuyển đổi dữ liệu hoặc in giấy.
- Admin console và giao diện tệp lưu trên object storage.

### 4.2. Do hệ thống tự động

- Scheduled report, email digest, API đồng bộ.
- ETL/ELT, CDC, data warehouse export, bản sao data mart.
- Service account chạy truy vấn hàng loạt.
- Backup, snapshot, bản clone sang môi trường test.
- Queue, webhook nội bộ, file share, data lake.
- AI/ML pipeline, feature store và bộ dữ liệu đánh giá.
- CI artifact, file debug, kết quả test và notebook output.

### 4.3. Kiểm kê cả đường lỗi

File export có thể tồn tại trong **thư mục tạm, hàng đợi xử lý, job failure log, dead-letter queue, cache, bản preview, bản backup hoặc bucket của nhà cung cấp**. Đường lỗi phải được kiểm soát cùng đường thành công.

### 4.4. Thông tin kiểm kê tối thiểu

Mỗi đường xuất cần có **owner, điểm khởi tạo, nguồn, mục đích, loại dữ liệu, phạm vi chủ thể, người nhận, đích đến, tần suất, retention, phân quyền và phương thức kiểm thử**.

## 5. Bắt đầu từ mục đích và nhu cầu nghiệp vụ

Một yêu cầu “cho tôi danh sách toàn bộ học viên” không đủ để cấp quyền. Hãy viết:

> “Để [kết quả cụ thể], [vai trò được phép] cần [những trường và bản ghi tối thiểu] của [khóa/nhóm/thời kỳ], chuyển tới [đích được duyệt], sử dụng đến [khi nào], và không dùng cho [mục đích ngoài phạm vi].”

Ví dụ:

> “Để đối soát việc cấp chứng chỉ cho khóa X trong kỳ Y, nhân viên quản lý khóa X cần mã học viên có phạm vi, mã khóa và trạng thái đủ điều kiện chứng chỉ, tại workspace được quản lý. Không xuất ghi chú hỗ trợ, lịch sử đăng nhập hoặc dữ liệu khóa khác.”

Đây là **ví dụ yêu cầu cần đánh giá**, không là khẳng định căn cứ pháp lý đã hoàn tất.

### 5.1. Một mục đích có thể được đáp ứng bằng cách ít dữ liệu hơn

| Nhu cầu | Phương án đáng xem trước | Vì sao? |
| --- | --- | --- |
| Đo tỷ lệ hoàn thành | Số tổng hợp theo khóa/kỳ. | Không cần danh sách tên/email của mọi người. |
| Đối soát chứng chỉ | Trường tối thiểu theo lớp phụ trách. | Giảm cột và số học viên bị ảnh hưởng. |
| Hỗ trợ một ticket | Dữ liệu liên quan ticket/người gửi. | Không cần toàn bộ lịch sử mọi học viên. |
| Khắc phục lỗi kỹ thuật | Metadata lỗi và dữ liệu giả. | Tránh clone production không cần thiết. |
| Thử thuật toán | Tập giả lập hoặc dữ liệu giảm nhận diện đã đánh giá. | Giảm rủi ro truy cập/bản sao không kiểm soát. |
| Điều tra truy cập đáng ngờ | Dấu hiệu sự kiện liên quan, có giới hạn. | Tránh sao chép toàn log/record ngoài phạm vi. |

### 5.2. Đổi mục đích phải review

Dữ liệu xuất để quản lý khóa học **không tự được phép dùng để chấm điểm tuyển dụng, tiếp thị, huấn luyện mô hình hoặc chia sẻ thương mại**. Khi mục đích, người nhận, nguồn, dữ liệu suy diễn hoặc thời hạn đổi, cần mở đánh giá theo quy trình.

### 5.3. Có quyền xem không có nghĩa được phép tạo bản sao

Quyền read là một **khả năng kỹ thuật**. Quyền export cho một hoạt động là quyết định có **ngữ cảnh, mục đích, dữ liệu, người nhận và điều kiện cụ thể**.

## 6. Phân loại dữ liệu trước khi xuất

| Loại dữ liệu | Ví dụ trên nền tảng học tập | Cần quan tâm |
| --- | --- | --- |
| Định danh | Tên, email, số liên lạc, mã học viên. | Khả năng liên kết và rủi ro tiết lộ. |
| Học tập | Tiến độ, điểm, nội dung bài làm, chứng chỉ. | Kỳ vọng, quyền và hậu quả khi bị dùng sai. |
| Hỗ trợ | Ticket, ghi chú tự do, tệp đính kèm. | Dữ liệu nhạy cảm/người thứ ba có thể xuất hiện. |
| Nhạy cảm theo luật hoặc bối cảnh | Hồ sơ sức khỏe, trẻ em, dữ liệu sinh trắc, hoàn cảnh riêng. | Điều kiện xử lý đặc biệt và giảm phạm vi. |
| Suy diễn | Nhãn rủi ro, điểm dự đoán, phân khúc. | Sai lệch, hệ quả và quyền khi sử dụng. |
| Bảo mật | IP, dấu hiệu gian lận, log xác thực. | Mục đích riêng, quyền hẹp và retention. |
| Tổng hợp | Tỷ lệ hoàn thành theo nhóm. | Nhóm nhỏ và suy luận từ báo cáo chồng lặp. |
| Bút danh hóa | Mã thay tên hoặc email. | Có thể nối lại qua bảng ánh xạ hoặc nguồn khác. |

Đừng coi tên cột hay nhãn “non-sensitive” là đủ. Một tập không có tên vẫn có thể nhận diện lại người qua **khóa học hiếm, độ tuổi, thời gian và dữ liệu bổ trợ**.

### 6.1. Những trường không xuất mặc định

Không mặc định đưa **token, mật khẩu, OTP, ghi chú sức khỏe, dữ liệu của người ngoài phạm vi, định danh quảng cáo, toàn bộ prompt, raw clickstream và nội dung hỗ trợ tự do** vào một bản xuất chỉ cần trạng thái chứng chỉ. Nếu có nhu cầu hợp lệ đặc biệt, phải dùng **luồng kiểm soát theo mục đích và độ rủi ro**.

## 7. Vòng đời bản xuất

Quy trình nên bao trùm:

1. **Yêu cầu** — mục đích, người đề xuất, kết quả cần.
2. **Xác định phạm vi** — chủ thể, hàng, cột, thời kỳ, tần suất.
3. **Kiểm tra quyền và điều kiện** — role, tài nguyên, mục đích, quyết định.
4. **Giảm dữ liệu** — dùng dashboard/tổng hợp nếu đủ; lọc hàng/cột.
5. **Phê duyệt theo rủi ro** — người có thẩm quyền và điều kiện.
6. **Tạo bản xuất** — policy enforcement, schema, xử lý lỗi và file tạm.
7. **Phân phối** — đích an toàn, đúng người, có quyền và thời hạn.
8. **Sử dụng đúng mục đích** — không tái dùng hoặc phát tán tùy tiện.
9. **Ghi vết và giám sát** — theo metadata cần thiết.
10. **Xóa/hết hạn/hạn chế** — sau mục đích, đúng retention/ngoại lệ.
11. **Xác minh** — các bản sao, người nhận, audit và việc đóng yêu cầu.
12. **Review lại** — khi cần xuất thêm hoặc mục đích thay đổi.

Không nên mặc định cấp quyền tải vĩnh viễn để giải quyết một yêu cầu đối soát ngắn hạn.

## 8. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| **Requester** | Nêu mục đích, phạm vi, người nhận, thời hạn; dùng và xóa theo điều kiện. |
| **Data owner/Product owner** | Xác định dữ liệu thực sự cần và nhu cầu nghiệp vụ. |
| **Privacy/Legal/DPO theo vai trò thực tế** | Đánh giá mục đích, quyền, nghĩa vụ, rủi ro và PIA/DPIA khi cần. |
| **Security/IAM** | Đánh giá quyền, ranh giới, kênh, DLP, audit và ứng phó sự cố. |
| **Engineering/Data platform** | Xây policy enforcement, row/column filters, giới hạn file và test. |
| **BI/Analytics** | Tổng hợp dữ liệu, giảm độ chi tiết và kiểm tra đầu ra. |
| **Operations/SRE** | Vận hành job, kho lưu, retention, backup và giám sát. |
| **Approver** | Ra quyết định có phạm vi và điều kiện theo thẩm quyền. |
| **Recipient/custodian** | Bảo vệ, không sử dụng ngoài mục đích và xử lý tệp khi hết nhu cầu. |

Không tự cho rằng “người yêu cầu là trưởng nhóm” thì mọi dữ liệu đều được phép xuất. Với bản xuất có rủi ro cao, cân nhắc **tách người yêu cầu/người phê duyệt**, nguyên tắc bốn mắt và xác thực bổ sung theo chính sách.

### 8.1. RACI tham khảo

| Hoạt động | Requester | Data owner | Privacy/Security | Engineering | Approver |
| --- | --- | --- | --- | --- | --- |
| Mô tả mục đích | **R** | C | C | C | I |
| Xác nhận dữ liệu và phạm vi | C | **R** | C | C | I |
| Đánh giá điều kiện/rủi ro | C | C | **R/C** | C | A theo tổ chức |
| Quyết định cho phép | C | C | C | C | **A** |
| Tạo dữ liệu và kiểm tra | I | C | C | **R** | I |
| Phân phối/sử dụng đúng phạm vi | **R** | C | C | **R** hệ thống | I |
| Dọn bản sao/đóng yêu cầu | **R** người giữ tệp | C | C | **R** hệ thống | I |

Tổ chức phải điều chỉnh thẩm quyền thực tế; bảng chỉ minh họa cách phối hợp, không định nghĩa nghĩa vụ pháp lý thống nhất.

## 9. Hồ sơ yêu cầu xuất dữ liệu

Một hồ sơ đủ rõ cần các trường:

- **Request ID, người đề xuất, nhóm và owner.**
- **Mục đích cụ thể** và quyết định/báo cáo sẽ dùng kết quả.
- **Căn cứ và điều kiện** xử lý đã được đánh giá hoặc còn chờ.
- **Dataset/source** và nơi lưu, có dữ liệu suy diễn hoặc nhạy cảm không.
- **Số lượng dự kiến, hàng, cột, khoảng thời gian** và bộ lọc.
- **Người nhận**, danh sách tài khoản/nhóm thực tế.
- **Kênh và đích**: workspace được quản lý, dịch vụ, file server.
- **Tần suất và thời hạn**: xuất một lần hay định kỳ, khi nào kết thúc.
- **Phương án ít dữ liệu hơn** và lý do không dùng nếu bị từ chối.
- **Điều kiện kỹ thuật**: phân quyền, mask, log, hạn mức, file expiry.
- **Phê duyệt, điều kiện, risk review và test evidence**.
- **Trách nhiệm xóa/thu hồi** và đối soát bản sao.

Không coi các giá trị “N/A” hoặc “Internal” không giải thích là đủ. Nếu chưa rõ người nhận hoặc mục đích, nên giữ trạng thái **NeedsInformation**.

## 10. Phân loại rủi ro để chọn mức kiểm soát

| Mức tham khảo | Đặc điểm tình huống | Biện pháp có thể phù hợp |
| --- | --- | --- |
| **Thấp hơn theo bối cảnh** | Số liệu đã tổng hợp, ít nguy cơ nhận diện, người nhận đúng vai trò. | Self-service theo role và kiểm tra đầu ra. |
| **Trung bình** | Dữ liệu định danh trong lớp được phân công, mục đích rõ. | Phân quyền theo hàng/cột, giới hạn bản ghi, audit, expiry. |
| **Cao** | Lượng lớn, dữ liệu nhạy cảm, nhiều hệ thống hoặc mục đích mở rộng. | Review chuyên môn, giảm dữ liệu, approval theo yêu cầu, kiểm soát kênh. |
| **Rất cao/chưa đủ điều kiện** | Dump production toàn bộ, bên nhận không xác định, căn cứ/mục đích chưa được đánh giá. | Chặn, thiết kế lại hoặc đánh giá thêm trước khi xử lý. |

Khi đánh giá cần xem **loại dữ liệu, mức nhận diện, số chủ thể, người nhận, nơi lưu, khả năng thu hồi, hậu quả, thời gian và những giả định chưa được xác minh**. Thang này là công cụ ưu tiên, không phải xác nhận tuân thủ.

## 11. Quy trình quyết định trước khi xuất

Hỏi theo thứ tự:

1. Có mục đích được xác định và điều kiện xử lý phù hợp không?
2. Có thể đáp ứng bằng **xem dữ liệu tại nguồn, một chỉ số hoặc dashboard** thay file chi tiết không?
3. Người yêu cầu có thẩm quyền và nhu cầu hiện tại với tập dữ liệu không?
4. Có giới hạn hàng/cột, thời kỳ và nhóm chủ thể rõ không?
5. Có trường nhạy cảm hoặc dữ liệu suy diễn cần review riêng không?
6. Người nhận có thật sự cần và sẽ lưu ở đâu?
7. Kênh truyền, thiết bị, quyền và retention đã phù hợp chưa?
8. Có yêu cầu đánh giá PIA/DPIA, mục đích mới hay nhà cung cấp không?
9. Có các bản sao trung gian, log, cache và backup ngoài dự kiến không?
10. Có cách xác minh dữ liệu thực tế khớp phạm vi và xóa khi hết nhu cầu không?

Kết quả có thể là **cho phép đúng phạm vi**, **cho phép có điều kiện**, **yêu cầu giảm dữ liệu**, **hoãn**, hoặc **từ chối**. Không nên mặc định phê duyệt mọi yêu cầu chỉ vì chúng phục vụ công việc.

## 12. Authentication, authorization và mục đích

**Authentication** xác minh người đang thao tác. **Authorization** xác định họ được phép làm gì với tài nguyên nào. **Purpose limitation** còn hỏi hoạt động xuất có phục vụ đúng mục đích đã được xác định không.

### 12.1. RBAC và ABAC

**RBAC** phân biệt vai trò như học viên, giảng viên, nhà phân tích. Tuy nhiên, vai trò “giảng viên” không có nghĩa xem được mọi khóa. **ABAC** hoặc chính sách theo tài nguyên có thể kiểm tra lớp/khóa được phân công, tình trạng quyền, loại dữ liệu, mục đích, mức rủi ro và đích nhận.

### 12.2. Tách quyền xem, xuất và xuất hàng loạt

Một người có thể được xem từng hồ sơ phục vụ hỗ trợ, nhưng **không có quyền tải hàng nghìn hồ sơ**. Quyền export nên riêng với view, và export số lượng lớn hoặc trường nhạy cảm có thể cần điều kiện bổ sung.

### 12.3. Không tin tham số tự khai từ client

Một request gắn role=admin, include_all_students=true hoặc course_id của lớp khác **không phải bằng chứng cấp quyền**. Backend phải lấy quyền từ nguồn tin cậy và kiểm tra từng tài nguyên, không chỉ dựa vào UI.

### 12.4. Service account và quyền tạm thời

Job có lịch không nên chạy với quyền siêu quản trị khi chỉ cần một view. Có thể dùng **quyền giới hạn theo nguồn, mục đích và thời hạn**; với tình huống khẩn cấp, thiết kế break-glass có ghi vết, căn cứ và rà soát sau sử dụng.

### 12.5. Thay đổi quyền trong khi job chạy

Một job xuất bất đồng bộ có thể khởi tạo khi giảng viên còn quyền và hoàn tất sau khi giảng viên đã chuyển lớp. Cần xác định cách **tái kiểm tra ở thời điểm tải** hoặc vô hiệu hóa bản xuất nếu điều kiện không còn.

## 13. Tối thiểu hóa theo hàng và cột

### 13.1. Row-level scope

Nếu người xuất phụ trách khóa A, chỉ dữ liệu học viên trong **khóa A và khoảng thời gian có nhu cầu** mới thuộc phạm vi. Backend phải kiểm tra quan hệ tại thời điểm thích hợp, không tin bộ lọc do người dùng nhập.

### 13.2. Column-level scope

Bản đối soát chứng chỉ có thể cần mã học viên, mã khóa và kết quả đủ điều kiện. Không tự thêm email, địa chỉ, ghi chú, timestamp từng click hoặc số liên hệ từ đối tượng database gốc.

### 13.3. Giảm độ chính xác và tần suất

Nếu chỉ cần báo cáo hoàn thành theo tháng, không nhất thiết xuất timestamp tới giây. Nếu đã có dashboard đáp ứng mục đích, cân nhắc không tạo file hằng ngày cho nhiều người.

### 13.4. Không bỏ qua free text và người thứ ba

Một cột có tên “notes” có thể chứa thông tin của người khác; dùng row filter theo learner ID chưa chứng minh nội dung chỉ liên quan người đó. Phải đánh giá **nội dung tự do, file đính kèm và dữ liệu nhóm**.

### 13.5. Data contract theo mục đích

Nên có **allowlist trường và nguồn**, cấm ngầm mở thêm cột khi schema source thay đổi. Không dùng SELECT * hoặc serialization toàn object làm mặc định cho endpoint xuất.

## 14. Tổng hợp và dữ liệu đã giảm nhận diện

Khi mục tiêu chỉ là đo tỷ lệ hoàn thành theo khóa, **dữ liệu tổng hợp** thường là phương án cần đánh giá trước khi xuất bản ghi cá nhân.

| Cách xuất | Dữ liệu ra khỏi nguồn | Rủi ro cần kiểm tra |
| --- | --- | --- |
| Sự kiện thô từng học viên | ID, thời gian, tiến độ, hành vi. | Liên kết, số bản sao, tác động riêng tư. |
| Danh sách học viên theo khóa | Bản ghi định danh trong phạm vi hẹp. | Quyền và cột tối thiểu. |
| Tỷ lệ tổng theo khóa | Kết quả mức nhóm. | Nhóm nhỏ hoặc bộ lọc chồng lặp có thể suy ra cá nhân. |
| Phân tích trong môi trường kiểm soát | Không xuất dữ liệu thô, chỉ báo cáo. | Quyền truy vấn và kiểm tra kết quả xuất. |
| Dữ liệu bút danh hóa | Mã thay tên, dữ liệu có thể còn liên kết. | Bảng ánh xạ, mã ổn định, nguồn bổ trợ. |

### 14.1. Masking khác bút danh hóa và ẩn danh

- **Masking** che giá trị tại một điểm hiển thị; bản gốc có thể còn ở API/storage.
- **Pseudonymization** giảm định danh trực tiếp nhưng có thể nối lại qua bảng ánh xạ hoặc dữ liệu bổ trợ.
- **Anonymization** đòi hỏi đánh giá khả năng nhận diện trong bối cảnh và tiêu chí pháp luật áp dụng.

**Xóa tên, băm email hay dùng mã ẩn danh không tự chứng minh dữ liệu không còn là dữ liệu cá nhân.**

### 14.2. Nhóm nhỏ và báo cáo chồng lặp

Nếu một lớp chỉ có ba học viên, báo cáo số người “cần hỗ trợ đặc biệt” có thể làm lộ thuộc tính khi đối chiếu danh sách lớp. Ẩn một ô nhỏ cũng có thể bị suy ra từ tổng các ô khác. Cần đánh giá **bộ kết quả, người nhận và nguồn bổ trợ**, không dùng một ngưỡng chung cho mọi trường hợp.

## 15. Kiến trúc export service có kiểm soát

Một export service nên có:

1. **Request intake:** người yêu cầu, mục đích, dataset, trường, thời gian, người nhận.
2. **Policy decision:** quyền theo tài nguyên, mục đích, rủi ro và phê duyệt.
3. **Data scoping:** ràng buộc hàng/cột tại server; không dựa vào client.
4. **Output review:** dữ liệu nhạy cảm, nhóm nhỏ, liên kết, mức giảm nhận diện.
5. **Generation:** kết quả đúng schema, tệp tạm có bảo vệ, xử lý lỗi.
6. **Delivery:** đích có quyền, file/link có thời hạn và kiểm soát tải xuống.
7. **Audit metadata:** quyết định, ai yêu cầu/tải, tập/phiên bản, số hàng/cột, thời điểm.
8. **Lifecycle:** TTL, kiểm soát bản sao, xóa/hạn chế và khôi phục.
9. **Monitoring:** phát hiện bất thường và sai lệch policy.

### 15.1. Đừng tạo file trước khi kiểm tra quyền

Nếu ứng dụng tạo toàn bộ CSV nhạy cảm trong bucket rồi mới hỏi user có quyền không, dữ liệu đã tồn tại ngoài nguồn. Cần **kiểm tra trước khi truy vấn và sinh file**, đồng thời xử lý việc quyền thay đổi trước khi download.

### 15.2. Export bất đồng bộ cần lưu ý

Tệp sinh tạm, job thất bại, retry, dead-letter và metadata của file đều có thể chứa dữ liệu. Thiết kế **kho tạm được phân quyền, TTL, cleanup khi lỗi và không log payload**.

### 15.3. Không mặc định revoke link là thu hồi mọi dữ liệu

Sau khi người dùng đã tải file, các bản sao ở máy, email hoặc workspace khác không tự biến mất khi link hết hạn. Cần giới hạn người nhận, mục đích và lưu giữ **từ đầu**.

## 16. Định dạng bản xuất và rủi ro phụ

| Format | Rủi ro cần nhớ | Kiểm soát |
| --- | --- | --- |
| **CSV** | Dễ sao chép; nội dung do người dùng nhập có thể bị bảng tính xử lý như công thức. | Field allowlist, kiểm tra nguy cơ formula injection, test bằng dữ liệu giả. |
| **XLSX** | Sheet ẩn, comment, metadata, bảng công thức và bản sao. | Kiểm tra sheet, trường, metadata và phân quyền file. |
| **PDF** | Có thể copy text, có metadata, attachment hoặc layer. | Giảm trường, kiểm tra nội dung/metadata và kênh phân phối. |
| **JSON** | Object nested chứa trường ngoài phạm vi. | Response schema, không serialize toàn bản ghi. |
| **Ảnh/screenshot** | Lộ thông tin đang hiển thị, người thứ ba, khó thu hồi. | Giới hạn quyền hiển thị và hướng dẫn xử lý an toàn. |
| **Database dump** | Phạm vi rất rộng, chứa secret hoặc bảng ánh xạ. | Chặn khi không cần; review đặc biệt, giảm dữ liệu/đích/kho lưu. |

**Không có định dạng tệp tự động an toàn.** Ngoài file content, tên file và đường dẫn cũng có thể tiết lộ thông tin. Nên tránh ghi họ tên, tình trạng cá nhân, email hoặc token vào tên file.

### 16.1. Formula injection là một vấn đề phụ cần tránh

Nếu một ô CSV chứa văn bản do người dùng nhập bắt đầu bằng ký tự khiến spreadsheet diễn giải như công thức, file mở có thể hành xử ngoài ý định. Cần **xuất dữ liệu theo chế độ text hoặc xử lý escape phù hợp với ứng dụng đích**, kiểm thử bằng giá trị giả và cân nhắc môi trường nhận. Đây là kiểm soát an toàn file, không thay thế quyền riêng tư về mục đích và phạm vi.

## 17. Thiết bị và nơi lưu bản xuất

### 17.1. Thiết bị được quản lý

Một bản xuất tải về laptop không được quản lý có thể bị ứng dụng sync tự đưa sang cloud khác, giữ trong Downloads hoặc chia sẻ qua tài khoản cá nhân. Chính sách cần xác định **thiết bị và nơi lưu phù hợp từng loại dữ liệu**.

### 17.2. Managed workspace

Ưu tiên môi trường có quyền theo người dùng/nhóm, khả năng **thu hồi quyền, ghi vết, kiểm soát link, thời hạn và xóa**. Nhưng phải xem cấu hình thật; thư mục tên “Internal” vẫn có thể có quyền rộng hoặc tài khoản ngoài tổ chức.

### 17.3. Email, chat và file server

Email nội bộ có thể bị forward, đính kèm giữ dài, gửi nhầm nhóm hoặc truy cập trên thiết bị cá nhân. Nếu mục đích có thể đạt bằng dashboard hoặc link có kiểm soát, **nên so sánh trước khi đính kèm file nhiều dữ liệu cá nhân**.

### 17.4. Screenshot, copy/paste và in giấy

Không thể bảo đảm hết rủi ro chỉ bằng việc ẩn nút Download. Cần kết hợp **quyền hiển thị phù hợp, hướng dẫn, kiểm soát thiết bị, giám sát tương xứng và cơ chế xử lý vi phạm**, tránh biện pháp giám sát nhân viên quá mức gây rủi ro riêng tư mới.

### 17.5. Thời hạn có ý nghĩa ở cả nơi nhận

Nếu job xóa file ở server sau một ngày nhưng nhân viên giữ bản tải xuống nhiều năm, tổ chức vẫn có khoảng trống quản trị. Cần chỉ rõ **người giữ bản sao, nơi được lưu, thời hạn và phương thức kiểm chứng xử lý**.


## 18. Kiểm soát công cụ BI, SQL và notebook

Một nhà phân tích có quyền sử dụng công cụ BI có thể truy vấn những cột mà ứng dụng không bao giờ hiển thị. Câu hỏi cốt lõi là **quyền trong dữ liệu nguồn**, không chỉ quyền trên dashboard đã chia sẻ.

### 18.1. View theo mục đích

Thay vì trao quyền truy cập bảng toàn phần, có thể tạo **view hoặc dataset đã giới hạn hàng/cột theo mục đích đã duyệt**. Chẳng hạn một view đối soát chỉ trả learner_scoped_id, course_id và completion_status của các khóa thuộc phạm vi được phép.

Đây là **một lớp kỹ thuật**, không tự quyết định liệu hoạt động đối soát có điều kiện xử lý hợp lệ hay không.

### 18.2. Query và bản kết quả

Công cụ BI thường lưu **query history, cached result, scheduled delivery, snapshot và file đã xuất**. Các bản này có thể tồn tại sau khi bảng nguồn đã sửa, hết thời hạn hoặc bị áp hạn chế. Cần xem retention và quyền của toàn bộ chuỗi.

### 18.3. Query có quyền rộng

Nếu nhân viên được phép tự viết SQL trên dữ liệu gốc, cần phân biệt **quyền khám phá dữ liệu với quyền tạo bản xuất**. Chính sách nên xem quy mô truy vấn, loại trường, dữ liệu người thứ ba, danh mục mục đích và nơi kết quả được lưu.

### 18.4. Notebook và file phụ

Notebook có thể lưu:

- Các hàng dữ liệu in ra stdout.
- Bảng kết quả trong file HTML hoặc notebook metadata.
- Ảnh biểu đồ có nhãn người học.
- CSV tạm, checkpoints và model artifact.
- Prompt và câu trả lời AI dùng để xử lý tập dữ liệu.
- Exception trace chứa dữ liệu hoặc token.

Nhóm Data cần kiểm soát **môi trường, artifact, quyền truy cập, export, thời hạn và xóa**, không chỉ database nguồn.

### 18.5. Không dùng dữ liệu thật khi không cần

Để thử truy vấn, minh họa báo cáo hoặc xây dashboard mới, ưu tiên **dữ liệu tổng hợp, dữ liệu giả hoặc bộ dữ liệu đã được giảm nhận diện và đánh giá phù hợp**. Việc sao chép production sang môi trường test là một hoạt động xử lý riêng cần có phạm vi và điều kiện.

## 19. ETL, CDC, snapshot và bản sao kỹ thuật

Không phải mọi bản xuất xuất phát từ người dùng bấm nút. Những job chạy tự động có thể chuyển **nhiều dữ liệu hơn tất cả tệp thủ công cộng lại**.

### 19.1. ETL/ELT và data warehouse

Một pipeline phân tích chỉ cần tổng số hoàn thành theo khóa nhưng lại kéo **toàn bộ email, điểm, ghi chú, timestamp và định danh thiết bị** là ví dụ cần xem xét minimization.

Nên có:

- Mapping dữ liệu theo mục đích.
- Danh sách trường cho phép và contract version.
- Quyền theo dataset/consumer.
- Retention và xóa dữ liệu ở kho phụ.
- Test khi thêm cột mới vào nguồn.
- Phát hiện pipeline ghi raw payload ngoài mục đích.

### 19.2. CDC có thể đưa cột mới sang downstream

Khi một bảng nguồn có trường mới, CDC hoặc cơ chế replication tự động có thể đưa nó vào warehouse. **Không phải cứ đã tồn tại trong bảng nguồn là mọi consumer được phép nhận.**

Change review nên kiểm tra schema diff, trường nhạy cảm mới, consumer và quy tắc lọc trước khi đồng bộ.

### 19.3. Snapshot/backup phục vụ migration hoặc debug

Database snapshot có phạm vi rất lớn; có thể chứa dữ liệu cá nhân, log, bảng ánh xạ và dữ liệu lưu theo nghĩa vụ riêng. Một snapshot không nên được tạo chỉ để giải quyết lỗi nhỏ nếu có phương án ít dữ liệu hơn.

Khi thật cần, xem:

- Mục đích, điều kiện và người phê duyệt.
- Phạm vi dữ liệu/nguồn.
- Vùng lưu, mã hóa và phân quyền.
- Nơi tệp được di chuyển hoặc sao chép.
- Thời hạn/ngoại lệ và phương thức xóa.
- Kịch bản backup/restore và dữ liệu đã xử lý xóa trước đó.

### 19.4. Service account và scheduled export

Phân quyền theo **mục đích, dataset và đích**; không trao quyền superuser lâu dài cho job chỉ cần thống kê một khóa. Theo dõi drift khi chủ sở hữu đổi, lịch gửi thay đổi hoặc hệ thống nhận bị thay thế.

## 20. DLP: phát hiện và hạn chế luồng dữ liệu

**Data Loss Prevention (DLP)** là tập công nghệ/quy trình giúp nhận diện, cảnh báo hoặc ngăn dữ liệu rời khỏi phạm vi được xác định qua endpoint, email, cloud, trình duyệt hoặc các kênh khác.

### 20.1. DLP có thể hỗ trợ

- Cảnh báo tệp chứa loại dữ liệu có nguy cơ cao.
- Hạn chế tải dữ liệu đến thiết bị không được quản lý theo chính sách.
- Ngăn gửi attachment tới nhóm người nhận ngoài phạm vi.
- Theo dõi lượng bản ghi xuất bất thường.
- Đánh giá hoặc chặn upload lên dịch vụ không được duyệt.
- Giới hạn sao chép từ workspace rủi ro cao trong môi trường được hỗ trợ.
- Phát hiện một phần thông tin nhạy cảm dựa trên pattern, label hoặc quy tắc.

### 20.2. DLP không thay thế quản trị mục đích

Một file chứa email có thể được xuất hợp lệ trong một nghiệp vụ nhưng không phù hợp ở nghiệp vụ khác. DLP chỉ dựa vào chuỗi ký tự **không biết đầy đủ mục đích, thẩm quyền, kỳ vọng hay căn cứ xử lý**.

DLP có thể không phát hiện:

- Dữ liệu suy diễn nhạy cảm không có từ khóa rõ.
- Bản xuất đã được mã hóa mà công cụ không xem được nội dung.
- Ảnh chụp hoặc bản in trong một số bối cảnh.
- Dữ liệu đã biến đổi hoặc nhóm nhỏ có khả năng suy luận.
- Tài khoản có quyền hợp lệ nhưng sử dụng sai mục đích.

Vì vậy DLP chỉ là **một lớp trong defense in depth**, bổ sung cho minimization, phân quyền, chính sách xuất, huấn luyện, giám sát và xử lý sự cố.

### 20.3. Cân bằng phát hiện với privacy của nhân viên

Giám sát để chống thất thoát dữ liệu cũng là hoạt động có thể xử lý dữ liệu cá nhân của nhân viên. Cần xác định mục đích, phạm vi, thông tin thích hợp, quyền, retention và biện pháp tương xứng; **không mặc định thu mọi thao tác của mọi người**.

### 20.4. Xử lý false positive và false negative

DLP có thể chặn nhầm một báo cáo hợp lệ hoặc bỏ sót nội dung nhạy cảm. Nên có:

- Kênh yêu cầu xem xét ngoại lệ, không khuyến khích dùng đường vòng.
- Người có thẩm quyền review và quyết định có ghi vết.
- Cơ chế không ghi nguyên dữ liệu nhạy cảm vào cảnh báo rộng quyền.
- Đánh giá định kỳ hiệu quả, lỗi và khả năng bị bỏ qua.
- Điều kiện hết hiệu lực của ngoại lệ.

## 21. Audit và bằng chứng xuất dữ liệu

Một hệ thống kiểm soát tốt cần trả lời **ai đã xuất gì, vì sao, theo quyết định nào, tới đâu và khi nào**. Nhưng audit không nên trở thành một **kho thứ hai chứa đầy dữ liệu cá nhân**.

### 21.1. Metadata audit cần xem

- Request/decision ID, purpose reference và policy version.
- Định danh tài khoản người yêu cầu trong phạm vi cần thiết.
- Tài khoản dịch vụ và hệ thống tạo file.
- Dataset/source và danh mục các trường được xuất.
- Phạm vi hàng/khóa/lớp, khoảng thời gian, số bản ghi.
- Mốc request, approve, generate, download, expire và delete.
- Recipient/destination đã được xác định.
- Trạng thái chấp thuận/từ chối và lý do phân loại.
- Mã file/object reference và trạng thái vòng đời.
- Kết quả test/kiểm soát có liên quan nếu cần truy vết.

### 21.2. Không nên audit bằng full payload

Nếu log chứa **toàn bộ CSV, truy vấn kèm dữ liệu thô hoặc link có token tải**, hệ thống audit có thể tự tạo rủi ro mới. Ghi metadata phù hợp, bảo vệ log và xác định retention.

### 21.3. Dấu vết không thay quyền

Audit cho biết hành động đã xảy ra, nhưng không ngăn file được tạo sai. Cần **enforcement trước khi xuất**, sau đó audit để giám sát, giải trình và điều tra.

### 21.4. Không hứa khả năng truy xuất tuyệt đối

Bản tải xuống có thể bị chụp ảnh, copy hoặc lưu trong môi trường không quản lý. Audit của export service giúp biết **lần tạo/tải**, nhưng không chứng minh mọi bản sao đã được theo dõi. Phải diễn đạt đúng giới hạn giám sát.

## 22. Phê duyệt theo rủi ro và ngoại lệ

### 22.1. Khi nào cần phê duyệt bổ sung?

Có thể cần review sâu khi:

- Xuất nhiều người hoặc nhiều trường định danh.
- Dữ liệu nhạy cảm, liên quan trẻ em hoặc người thứ ba.
- Dùng cho mục đích mới hoặc quyết định có hậu quả lớn.
- Xuất sang nhóm người nhận rộng hoặc môi trường khó thu hồi.
- Dữ liệu lịch sử nhiều năm hoặc nguồn pha trộn.
- Có AI/profiling hoặc tập dữ liệu có thể nhận diện lại.
- Thiếu retention, thiếu người giữ hoặc thiếu phương án xử lý quyền.

Quy trình chính xác và ngưỡng phải do tổ chức xác định, không dùng các ví dụ này như ngưỡng pháp lý.

### 22.2. Quyết định phải chỉ rõ phạm vi

“Cho phép export dữ liệu khóa học” là quá rộng. Quyết định tốt ghi **purpose ID, dataset, cột, hàng, đối tượng, người nhận, thời hạn, số lần, kênh, điều kiện và người phê duyệt**.

### 22.3. Quyền tạm thời và hết hạn

Với nhu cầu một lần, có thể cấp quyền **chỉ trong cửa sổ nghiệp vụ cần thiết** hoặc link có thời hạn; sau đó thu hồi và kiểm tra tệp. Với việc lặp lại, nên tạo pipeline có kiểm soát thay vì cấp quyền kéo tệp thủ công vô thời hạn.

### 22.4. Break-glass

Đối với sự cố thật, cơ chế khẩn cấp có thể có phạm vi riêng, giới hạn thời gian, đánh dấu sử dụng, báo người phụ trách và review sau. Không biến chữ “urgent” trong ticket thành đường bỏ qua mọi điều kiện xử lý.

### 22.5. Từ chối là một kết quả hợp lệ

Nếu mục đích chưa được xác định, dữ liệu quá mức, bên nhận không rõ hoặc biện pháp không thể bảo đảm mức rủi ro phù hợp, người có thẩm quyền có thể **yêu cầu thiết kế lại, tổng hợp, hoãn hoặc từ chối**. Không ép mọi workflow kết thúc bằng Approved.

## 23. Dữ liệu đã xuất và quyền của chủ thể

Các quyền cụ thể, điều kiện và ngoại lệ phụ thuộc luật áp dụng. Tuy nhiên **bản xuất không nằm ngoài vòng đời dữ liệu cá nhân chỉ vì nó là file**.

### 23.1. Quyền truy cập và cung cấp bản sao

Khi tổ chức cung cấp bản sao cho chủ thể, cần xác minh người nhận/thẩm quyền tương xứng, tìm đúng dữ liệu, loại thông tin của người thứ ba hoặc áp dụng giới hạn phù hợp. Đây là **một quy trình xuất chuyên biệt**, không nên dùng ngay nút tải nội bộ không có kiểm soát.

### 23.2. Đính chính

Nếu một điểm số được sửa trong ứng dụng, file đã gửi cho bộ phận khác có thể còn điểm cũ. Cần xác định nơi bản xuất được dùng và phương án cập nhật/hạn chế **trong phạm vi cần thiết và được phép**, đặc biệt khi dữ liệu ảnh hưởng quyết định.

### 23.3. Xóa và hạn chế

Yêu cầu quyền có thể tác động bản xuất, kho phân tích, kết quả suy diễn, cache, bản in và nhà cung cấp. Không tự nói “đã xóa” chỉ vì database nguồn xóa thành công. Cần biết **người nhận, file có thể quản lý và ngoại lệ lưu giữ**.

### 23.4. Rút consent hoặc phản đối

Nếu một mục đích phụ thuộc vào consent hoặc có quyền phản đối/hạn chế, hệ thống cần biết việc thay đổi trạng thái ảnh hưởng **những export/job nào**. Một lịch gửi file không được tiếp tục dựa vào trạng thái cũ khi điều kiện xử lý đã thay đổi trong phạm vi phải chặn.

### 23.5. Định danh đúng chủ thể

Xuất dữ liệu theo họ tên hoặc email tự khai có thể ghép nhầm người. Cần dùng **mapping đáng tin, xác minh quyền và kiểm tra dữ liệu người thứ ba**, đặc biệt với DSAR và những thao tác khó đảo ngược.

## 24. Retention, xóa và quản lý bản sao

### 24.1. Retention của dữ liệu nguồn và bản xuất có thể khác

Cơ sở dữ liệu nguồn có lịch giữ theo nghiệp vụ; tệp xuất tạm phục vụ đối soát **không nên tự giữ cùng thời hạn dài** nếu nhu cầu bản sao ngắn hơn. Cần có thời hạn hoặc tiêu chí được phê duyệt, không tự điền một con số để “cho đủ trường”.

### 24.2. Nơi phải xem xét

| Nơi dữ liệu có thể còn | Nguy cơ | Biện pháp hoặc câu hỏi |
| --- | --- | --- |
| Kho tạo file | File tạm, phiên bản lỗi. | TTL, ACL, cleanup và log. |
| Kênh tải | Link, cache, lịch sử tải. | Hạn quyền, expiry, không lộ token. |
| Laptop/thiết bị | Downloads, bản copy, sync. | Chính sách thiết bị và trách nhiệm người giữ. |
| Email/chat | Attachment, forwarded messages. | Hạn chế kênh, người nhận, retention. |
| Managed workspace | File chia sẻ quá rộng hoặc quá hạn. | Review ACL và dọn theo chính sách. |
| BI/result cache | Query result và scheduled export. | Retention, quyền và kiểm tra nhóm nhận. |
| Notebook/CI | Artifact, checkpoint, stdout. | Cấm hoặc giảm dữ liệu thật ngoài nhu cầu. |
| Backup | Bản cũ xuất hiện sau restore. | Chu kỳ/ngoại lệ và tái áp dụng trạng thái. |
| Vendor | Bản sao hoặc lưu riêng bên nhận. | Điều kiện, trách nhiệm và bằng chứng xử lý. |
| Bản in | Không có TTL kỹ thuật. | Quản lý, nơi giữ, hủy an toàn khi hết nhu cầu. |

### 24.3. Không hứa xóa tức thì mọi bản sao khi không thể kiểm chứng

Một số backup, chứng cứ hoặc nghĩa vụ giữ có quy định riêng. Cần phân biệt **hết quyền truy cập, xóa dữ liệu hoạt động, loại khỏi bản xuất, ngăn tái xử lý, chu kỳ sao lưu và các ngoại lệ hợp lệ**.

### 24.4. Restore và replay

Một bản sao có thể tái tạo dữ liệu đã được xóa/hạn chế trước đó. Cần thiết kế cơ chế **khôi phục trạng thái hiện hành**, ngăn job replay sai mục đích và kiểm tra sau restore.

## 25. Minh bạch, lựa chọn và giới hạn mục đích

### 25.1. Nội bộ vẫn phải phù hợp mục đích

Nếu notice và hoạt động đã được đánh giá chỉ mô tả việc hiển thị tiến độ cho học viên và người hướng dẫn thuộc lớp, việc gửi tệp tiến độ cho nhóm tiếp thị hoặc tuyển dụng có thể là **mục đích mới cần xem xét**, dù người nhận là đồng nghiệp.

### 25.2. Không mặc định consent cho mọi hoạt động

Consent có thể là một căn cứ/điều kiện phù hợp trong một số bối cảnh; ở bối cảnh khác có thể có căn cứ và quyền khác. Nhóm xuất dữ liệu cần **dựa trên quyết định đúng theo mục đích**, không tự yêu cầu một checkbox chung hoặc coi “đã xem notice” là đồng ý.

### 25.3. Dữ liệu lịch sử

Quyền xuất cho mục đích mới không tự bao trùm mọi dữ liệu đã thu nhiều năm trước. Khi muốn dùng dữ liệu cũ cho analytics hoặc AI mới, cần đánh giá **bối cảnh thu ban đầu, mục đích, điều kiện, minh bạch, quyền, retention và dữ liệu suy diễn**.

### 25.4. Không sửa policy cho khớp hoạt động sai

Nếu kiểm tra cho thấy một job xuất dữ liệu ngoài phạm vi đã được duyệt, không chỉ thêm dòng vào bảng inventory để “hợp thức hóa”. Cần **giảm tác động, đánh giá việc xử lý, sửa cấu hình/code và cập nhật tài liệu theo quyết định phù hợp**.

## 26. Bên thứ ba và ranh giới “nội bộ”

Một bộ phận có thể gọi công cụ SaaS là “workspace nội bộ” vì nhân viên đăng nhập bằng SSO của công ty. Nhưng nhà cung cấp vẫn có thể **nhận và xử lý dữ liệu** theo vai trò và hợp đồng cụ thể.

### 26.1. Câu hỏi cần đặt

- Đơn vị vận hành và chủ thể pháp lý của nơi nhận là ai?
- Vendor có quyền truy cập hoặc dùng dữ liệu cho mục đích khác không?
- Có bên xử lý phụ hoặc vùng lưu mới không?
- Điều kiện chuyển giao theo luật áp dụng là gì?
- Dữ liệu nào thực sự rời hệ thống và có bản sao nào?
- Retention và xóa/DSAR ở bên nhận được hỗ trợ thế nào?
- API/SDK hoặc workspace có thu metadata không được dự kiến không?

### 26.2. Export từ ứng dụng sang SaaS

Gửi CSV học viên vào công cụ quản lý chiến dịch, hệ thống tuyển dụng hoặc AI của nhà cung cấp có thể là **chia sẻ ra ngoài phạm vi tổ chức**, bất kể người thao tác là nhân viên. Cần review mục đích, điều kiện và vendor, không chỉ phê duyệt trong hệ thống export nội bộ.

### 26.3. Không dựa vào tên miền

Đường dẫn có tên “internal” hoặc “corp” không phải bằng chứng duy nhất rằng dữ liệu nằm trong đúng vùng xử lý hoặc chỉ được người nội bộ truy cập. Cần đánh giá **dòng dữ liệu thực tế và hợp đồng/quyền**.

## 27. AI, dữ liệu suy diễn và việc tái sử dụng bản xuất

Một bộ dữ liệu xuất sang notebook/AI có thể tạo **bản mới hoặc kết quả suy diễn về cá nhân**. Cần đánh giá:

- Mục đích sử dụng model: gợi ý bài học, phân tích nhóm hay quyết định khác?
- Dữ liệu nào đi vào prompt, feature store, training và evaluation?
- Có dữ liệu nhạy cảm hoặc người thứ ba trong file/ghi chú không?
- AI vendor/log có nhận hoặc giữ payload không?
- Kết quả có thể nhận diện học viên hoặc ảnh hưởng cơ hội không?
- Khi dữ liệu nguồn sai, có cơ chế sửa hoặc vô hiệu kết quả không?
- Khi hết mục đích, dữ liệu và bản sao/model artifacts được quản lý thế nào?
- Có cần PIA/DPIA hoặc review mục đích mới theo luật và rủi ro không?

**Mã bút danh hoặc embedding không tự bảo đảm dữ liệu đã ẩn danh.** Không dùng dữ liệu học tập đã có cho huấn luyện tùy tiện chỉ vì nhóm phân tích được cấp quyền truy cập kho.

## 28. Đánh giá rủi ro privacy và PIA/DPIA

Một kịch bản rủi ro tốt mô tả **hành vi → điều kiện xảy ra → nhóm bị tác động → hậu quả**.

Ví dụ:

> “Để đối soát khóa A, nhân viên xuất CSV chứa tất cả học viên toàn nền tảng và ghi chú hỗ trợ. Vì endpoint không áp dụng row/column security và email được gửi tới danh sách rộng, người không phụ trách có thể tiếp cận kết quả học tập và thông tin riêng, gây tiết lộ ngoài mục đích và khó thu hồi bản sao.”

### 28.1. Khả năng xảy ra

Cân nhắc **quyền, số đường xuất, số bản sao, cấu hình mặc định, khả năng truy cập, tần suất, kiểm soát tại nguồn, thiết bị và người nhận**.

### 28.2. Mức tác động

Xem **số người, độ nhạy cảm, nhận diện lại, quyết định sai, trẻ em, khả năng phục hồi, lộ ra bên ngoài và phạm vi quyền bị ảnh hưởng**.

### 28.3. Sàng lọc PIA/DPIA

Khi hoạt động mới có dữ liệu nhạy cảm, quy mô lớn, kết hợp nhiều nguồn, quyết định tự động tác động đáng kể hoặc bên nhận phức tạp, cần sàng lọc và thực hiện đánh giá theo **điều kiện luật và quy trình áp dụng**. Không có ngưỡng chung trong bài để kết luận mọi export trên một số hàng đều bắt buộc DPIA.

### 28.4. Rủi ro ban đầu và rủi ro còn lại

- **Ban đầu:** trước khi xét biện pháp.
- **Kiểm soát đề xuất:** giảm trường, giới hạn người nhận, approval, file expiry, DLP.
- **Còn lại:** chỉ đánh giá sau khi kiểm soát đã **thực sự triển khai và kiểm thử**.

Không hạ điểm rủi ro chỉ vì một task bảo mật đang ở trạng thái planned.

## 29. Một risk register mẫu

~~~yaml
privacy_export_risk:
  risk_id: PRIV-EXP-007
  scenario: "Xuất vượt phạm vi lớp học trong báo cáo chứng chỉ"
  data_subjects:
    - learner
  affected_data:
    - scoped_learner_reference
    - course_completion_status
    - possible_support_notes_if_unfiltered
  threat_event: unauthorized_or_excessive_internal_export
  potential_harms:
    - unintended_disclosure_to_staff_outside_scope
    - unsupported_secondary_use
    - outdated_records_affecting_decisions
  initial_risk:
    likelihood: needs_evidence
    impact: needs_evidence
    uncertainty: medium
  existing_controls:
    - authenticated_staff_accounts
  planned_controls:
    - server_side_course_authorization
    - field_allowlist_for_certificate_export
    - download_expiry
    - minimal_audit_metadata
    - export_regression_tests
  residual_risk:
    status: pending_implementation_and_validation
  owner: assigned_export_data_owner
  privacy_review: pending_if_required
  approval_gate: blocked_until_requirements_pass
  review_triggers:
    - new_recipient
    - new_field
    - new_purpose
    - larger_dataset
    - changed_destination
~~~

**Mẫu minh họa**, không phải dữ liệu đánh giá thật. Những mục pending phải có quyết định/bằng chứng hoặc giữ là blocker; không tự ghi điểm thấp để tăng tỷ lệ phê duyệt.


## 30. Mẫu chính sách xuất dữ liệu theo mục đích

Một cách hỗ trợ kỹ thuật là liên kết yêu cầu xuất với **policy đã được đánh giá**, không chỉ với một nút “export_allowed”.

~~~yaml
export_policy:
  policy_id: course_certificate_reconciliation_v1
  status: draft_requires_approval
  purpose: reconcile_certificates_for_assigned_courses
  requester:
    allowed_roles:
      - authorized_course_operations
    subject_relation: assigned_course_only
  source:
    dataset: course_completion
    data_owner: assigned_learning_data_owner
  allowed_columns:
    - learner_scoped_reference
    - course_id
    - certificate_eligibility_status
    - certificate_issue_day
  prohibited_without_new_review:
    - health_support_notes
    - unrelated_course_history
    - raw_email
    - authentication_secrets
    - device_activity_stream
  row_scope:
    condition: current_assigned_courses_and_approved_period
  output:
    preferred_mode: controlled_workspace
    allowed_formats:
      - csv_with_safe_cell_handling
      - managed_report
    prevent_unapproved_external_sharing: true
    file_expiry_ref: approved_schedule_required
    recipient_scope: designated_course_operations_team
  safeguards:
    require_authenticated_user: true
    enforce_server_side_authorization: true
    require_approval_for_high_risk_variants: true
    exclude_raw_payload_from_audit_log: true
    link_download_to_current_authorization: true
  lifecycle:
    custodian: assigned_requester
    retention_policy_ref: pending
    deletion_evidence_ref: pending
  privacy_review:
    purpose_conditions: pending
    residual_risk_review: pending
  release_gate:
    active: false
    blockers:
      - confirm_purpose_and_legal_conditions
      - confirm_retention_and_delivery
~~~

### 30.1. Vì sao để trạng thái pending?

Đây là **ví dụ schema**, không phải policy đã ký. Một biến trong YAML có tên approved hoặc một trường active=true **không tự tạo điều kiện xử lý hợp lệ**. Quyết định phải do người có thẩm quyền đưa ra theo quy trình, và hệ thống cần kiểm tra triển khai thực tế.

### 30.2. Policy phải có version

Khi thêm trường, đổi người nhận, xuất thêm dữ liệu lịch sử hoặc thay mục đích, policy hiện tại không tự bao trùm thay đổi. Cần **đối chiếu version, điều kiện và change record**.

## 31. Mã giả export service có kiểm soát

~~~text
function requestDataExport(request, authenticatedActor):
    purposePolicy = loadApprovedExportPolicy(request.purposeId)

    if purposePolicy is missing or not active:
        return EXPORT_NOT_ALLOWED

    if not actorAuthorizedForPolicy(authenticatedActor, purposePolicy):
        return GENERIC_FORBIDDEN

    requestedScope = validateRequestedScope(request, purposePolicy)

    if not subjectAndResourceScopeAllowed(
        authenticatedActor,
        requestedScope,
        purposePolicy
    ):
        return GENERIC_FORBIDDEN

    if request.columns contains fieldsOutside(
        purposePolicy.allowedColumns
    ):
        return REQUIRES_REVIEW_WITHOUT_LOGGING_FIELD_VALUES

    if requiresAdditionalApproval(request, purposePolicy):
        if not approvalValidForExactRequestVersion(request):
            return HOLD_FOR_APPROVAL

    if not destinationPermitted(request.destination, purposePolicy):
        return DESTINATION_NOT_ALLOWED

    queryPlan = buildServerSideScopedQuery(
        purposePolicy,
        requestedScope,
        request.columns
    )

    result = executeWithLimits(queryPlan)

    if resultFailsOutputRiskChecks(result, purposePolicy):
        return HOLD_FOR_SAFE_REVIEW

    exportRef = createProtectedExpiringExport(
        result,
        purposePolicy,
        authenticatedActor
    )

    auditMetadataWithoutRawData({
        requestId: request.id,
        policyVersion: purposePolicy.version,
        exportRef: exportRef.id,
        rowCount: result.rowCount,
        fieldSet: request.columns,
        actorRef: authenticatedActor.scopedId
    })

    return exportRef
~~~

### 31.1. Trước khi tạo file

Mục đích, quyền, hàng/cột, rủi ro và đích tải cần được xét trước lúc dữ liệu được ghi ra vùng file. Với job bất đồng bộ, cần đảm bảo **quyết định còn phù hợp ở thời điểm job chạy**.

### 31.2. Khi tải file

~~~text
function downloadProtectedExport(exportRef, authenticatedActor):
    metadata = loadExportMetadata(exportRef)

    if metadata is expired or revoked:
        return NOT_AVAILABLE

    if not currentActorAuthorizedToDownload(
        authenticatedActor,
        metadata
    ):
        return GENERIC_FORBIDDEN

    if not policyVersionStillAllowsDownload(metadata):
        return REQUIRE_REVIEW_OR_REGENERATION

    recordMinimalDownloadMetadata(metadata, authenticatedActor)

    return streamProtectedFileWithApprovedResponseHeaders(metadata)
~~~

### 31.3. Mã giả chưa đủ cho production

Cần bổ sung cơ chế xác thực thật, kiểm soát tham số, bất đồng bộ, transaction, chống phát lại, tránh race condition, rate limit, đối soát trạng thái file, bảo mật khóa và storage, quyền với file object, monitoring và các nghĩa vụ cụ thể.

Không diễn giải mã giả rằng **mọi bản xuất tự động phải có cùng quy trình phê duyệt**; mức kiểm soát phụ thuộc mục đích, dữ liệu và rủi ro được đánh giá.

## 32. Luồng phê duyệt và xuất dữ liệu

~~~mermaid
flowchart TD
    A["Nhu cầu xuất dữ liệu"] --> B["Mô tả mục đích, người nhận, phạm vi"]
    B --> C["Kiểm tra mục đích/điều kiện và dữ liệu nguồn"]
    C --> D{"Có thể dùng dashboard hoặc số tổng hợp?"}
    D -- "Có" --> E["Ưu tiên phương án ít dữ liệu"]
    D -- "Không/Chưa đủ" --> F["Giới hạn hàng, cột, thời gian, độ chi tiết"]
    E --> G["Phân loại rủi ro, xác minh quyền"]
    F --> G
    G --> H{"Đủ điều kiện xuất?"}
    H -- "Chưa rõ" --> I["Bổ sung thông tin, review hoặc thiết kế lại"]
    I --> B
    H -- "Không" --> X["Từ chối/không kích hoạt"]
    H -- "Có, cần phê duyệt" --> J["Approver quyết định theo phạm vi"]
    H -- "Có, được self-service" --> K["Policy enforcement tại nguồn"]
    J --> L{"Phê duyệt đúng yêu cầu?"}
    L -- "Không" --> X
    L -- "Có" --> K
    K --> M["Sinh bản xuất tối thiểu vào vùng bảo vệ"]
    M --> N["Kiểm tra người tải và kênh nhận"]
    N --> O["Ghi audit metadata, theo dõi"]
    O --> P["Hết mục đích: xóa/hạn chế, kiểm chứng"]
    P --> Q["Review định kỳ và khi có thay đổi"]
~~~

### 32.1. Các điểm không được bỏ qua

- Chặn **trước khi sinh file** khi chưa đủ quyền/điều kiện.
- Không tự biến quyết định “xem dữ liệu” thành “xuất dữ liệu”.
- Với bản xuất có rủi ro, xem **người phê duyệt và phạm vi quyết định**.
- Giữ khả năng theo dõi **tệp tạm, tệp phát hành, người nhận và thời hạn**.
- Không đếm việc user bấm “Delete” trên UI là bằng chứng mọi bản sao đã hết.

## 33. Acceptance criteria bằng Gherkin

~~~gherkin
Feature: Xuất dữ liệu chứng chỉ đúng phạm vi

  Scenario: Nhân viên xuất khóa được phân công
    Given nhân viên có quyền hiện hành với khóa A
    And mục đích đối soát chứng chỉ đã đủ điều kiện
    When nhân viên yêu cầu xuất tiến độ khóa A
    Then server chỉ lấy bản ghi thuộc khóa A và thời kỳ được duyệt
    And file chỉ có các trường của hợp đồng đối soát
    And không có ghi chú hỗ trợ hoặc dữ liệu khóa khác
    And bản xuất có quy tắc quyền và hết hạn phù hợp

  Scenario: Nhân viên thay tham số khóa
    Given nhân viên chỉ có quyền đối với khóa A
    When request yêu cầu export khóa B
    Then API từ chối truy cập vào dữ liệu khóa B
    And phản hồi lỗi không lộ thông tin học viên của khóa B

  Scenario: Request thêm cột nhạy cảm
    Given policy chỉ cho phép mã học viên và trạng thái chứng chỉ
    When request gửi thêm support_health_note
    Then cột ngoài hợp đồng không được đưa vào file
    And hệ thống không ghi giá trị cột đó vào log hoặc phản hồi
    And thay đổi phạm vi được chuyển review theo quy trình

  Scenario: Tệp hết hiệu lực
    Given bản xuất đã hết hạn hoặc bị thu hồi
    When người dùng mở lại link
    Then hệ thống không cung cấp tệp
    And việc từ chối được ghi bằng metadata tối thiểu

  Scenario: Quyền thay đổi khi job đang chạy
    Given một job xuất đang được xử lý
    And quyền với khóa đã bị thu hồi trước khi tải
    When người dùng thử download file
    Then hệ thống kiểm tra lại điều kiện hiện hành
    And không giao tệp nếu quyền không còn phù hợp

  Scenario: Dữ liệu được xuất và người dùng sửa thông tin
    Given một bản xuất chứa dữ liệu tiến độ từng cá nhân
    When dữ liệu nguồn được đính chính hợp lệ
    Then quy trình xác định bản xuất và bên nhận liên quan
    And xử lý bản xuất theo phạm vi quyền, retention và quyết định được duyệt
~~~

**Scenario trên minh họa hành vi kiểm thử**, không thay thế đánh giá căn cứ, retention và quyền. Một test UI thành công không chứng minh rằng SQL, notebook, export API và job định kỳ cũng tuân thủ.

## 34. Ma trận kiểm thử hệ thống xuất

| Nhóm test | Tình huống | Điều cần xác minh |
| --- | --- | --- |
| **Phân quyền** | User đổi course_id, tenant_id, learner_id. | Không xuất ngoài tài nguyên và vai trò. |
| **Schema** | Request thêm field lạ hoặc nested object. | Không đưa vào file/log ngoài phạm vi. |
| **Tối thiểu hóa** | Chỉ cần thống kê. | Có phương án không xuất người cụ thể. |
| **Khối lượng** | Xuất số lượng vượt phạm vi. | Hạn mức và approval/review phù hợp. |
| **Quyền tạm thời** | Quyền hết hạn giữa generate và download. | Tái kiểm tra hoặc từ chối hợp lệ. |
| **File delivery** | Link bị chuyển tiếp hoặc hết hạn. | Không truy cập trái quyền/điều kiện. |
| **Audit** | Xuất thành công/thất bại. | Metadata đúng, không ghi raw file hoặc token. |
| **Format** | CSV có giá trị giống công thức. | Phương thức xử lý an toàn khi mở trong spreadsheet. |
| **BI/SQL** | Truy vấn thông qua kênh khác UI. | Quyền dataset/view và ranh giới export. |
| **Job** | Scheduled export hoặc service account. | Consumer, trường, tần suất và owner đúng. |
| **Lỗi và retry** | Job failure, file tạo dở, DLQ. | Không có bản sao lộ dữ liệu hoặc tệp vô thời hạn. |
| **Storage** | File đặt nhầm bucket/workspace. | ACL, vùng lưu và retention phù hợp. |
| **DLP** | Cảnh báo hoặc ngoại lệ. | Không tự tạo log nhạy cảm; có review đúng. |
| **DSAR** | Sửa/xóa/hạn chế dữ liệu nguồn. | Có khả năng xác định bản xuất liên quan. |
| **Backup/restore** | Phục hồi tệp đã hết hạn. | Chính sách hiện hành được tái áp dụng. |
| **Vendor** | Công cụ SaaS nhận bản xuất. | Review vai trò/điều kiện bên nhận, không coi tự là nội bộ. |
| **Privacy drift** | Thêm cột/recipient/SDK. | Trigger thay đổi và policy version. |

### 34.1. Kiểm thử nên dùng dữ liệu giả

Tạo các hồ sơ giả trùng tên, lớp khác nhau, trường nhạy cảm giả và giá trị canary. Không cần xuất dữ liệu học viên thật ra môi trường test để chứng minh kiểm soát.

### 34.2. Kiểm thử tại ranh giới thực

Cần kiểm tra file và payload thực tế của exporter, endpoint tải, object storage, log, BI cache và job. Chỉ nhìn kết quả preview trong UI là thiếu.

## 35. Quy trình xử lý sự cố xuất dữ liệu sai phạm vi

Khi một bản xuất chứa dữ liệu của người không thuộc phạm vi, gửi sai người hoặc được tạo ngoài mục đích, có thể áp dụng các bước sau tùy chính sách và pháp luật.

### Bước 1 — Phát hiện và ghi nhận

Ghi **thời gian, nguồn, loại dữ liệu, hệ thống, người nhận hoặc phạm vi nghi vấn**, không copy nguyên file nhạy cảm vào ticket rộng quyền.

### Bước 2 — Khoanh vùng

Khi phù hợp, **dừng job, vô hiệu link, hạn chế quyền hoặc ngăn bản xuất tiếp theo**. Không tự phá hủy chứng cứ có nghĩa vụ giữ trước khi nhóm có thẩm quyền quyết định.

### Bước 3 — Xác định nội dung thực tế

Cần biết **trường nào, bản ghi của ai, bao nhiêu chủ thể, bản xuất nào, từ khi nào**, và có dữ liệu nhạy cảm/trẻ em/người thứ ba không. Điều tra phải giữ quyền ở mức tối thiểu.

### Bước 4 — Xác định điểm đến

Rà soát **kho tạo, người tải, thiết bị, email/chat, file server, cloud, BI/notebook, backup, vendor và bản sao phụ**. Không tự kết luận file chưa bị xem chỉ vì không thấy sự kiện tải trên một dịch vụ.

### Bước 5 — Đánh giá tác động và nghĩa vụ

Security/Privacy/Legal và owner xác định hậu quả với cá nhân, điều kiện xử lý, rủi ro, nghĩa vụ thông báo nếu có. **Không tự nói không cần báo cáo vì “chỉ trong công ty”**.

### Bước 6 — Xử lý bản xuất

Theo quyết định: thu hồi quyền, yêu cầu xóa/hạn chế bản sao, xử lý dữ liệu ở các kho phụ và bên nhận, giữ chứng cứ có kiểm soát nếu có nghĩa vụ.

### Bước 7 — Khắc phục nguyên nhân

Sửa **row filter, column allowlist, IAM, code export, link expiry, nhóm nhận, DLP hoặc policy**; thêm test hồi quy.

### Bước 8 — Xác minh và đóng

Kiểm tra không còn xuất sai theo cùng đường, xác nhận xử lý dữ liệu và rủi ro còn lại, ghi owner, bài học và trigger review.

### 35.1. Không chỉ sửa query

Nếu file đã được tạo hoặc gửi, việc vá SQL hôm nay chỉ ngăn dữ liệu mới. Cần **đánh giá dữ liệu đã thoát khỏi phạm vi và các bản sao thực tế**.

### 35.2. Cân bằng trách nhiệm và riêng tư nhân viên

Điều tra không cần tạo thêm bản sao rộng của lịch sử hoạt động nhân viên. Chỉ thu bằng chứng cần thiết trong phạm vi, có người chịu trách nhiệm và retention phù hợp.

## 36. Ví dụ xuyên suốt: đối soát cấp chứng chỉ

Một nhóm vận hành có 12 người phụ trách nhiều khóa. Họ đề nghị tính năng tải **“Danh sách toàn bộ học viên và kết quả”** vì hàng tháng phải xác minh chứng chỉ.

### 36.1. Bước A — Mục đích

Chỉ cần đối soát **học viên đủ điều kiện cấp chứng chỉ trong khóa và kỳ đang phụ trách**. Mục đích không yêu cầu hồ sơ học tập nhiều năm, ghi chú hỗ trợ hoặc dữ liệu của khóa không liên quan.

### 36.2. Bước B — Dữ liệu ban đầu được đề xuất

| Cột | Ban đầu đề xuất | Quyết định tham khảo |
| --- | --- | --- |
| Mã học viên có phạm vi | Có. | Giữ nếu thật cần đối soát. |
| Khóa và kỳ học | Có. | Giữ. |
| Trạng thái đủ điều kiện | Có. | Giữ. |
| Ngày cấp chứng chỉ | Có. | Giữ nếu cần. |
| Email | Có. | Xem có cần hay dùng mã liên kết nội bộ. |
| Điểm từng bài | Có. | Bỏ nếu chỉ đối soát trạng thái. |
| Nội dung bài làm | Có. | Bỏ khỏi chức năng này. |
| Ghi chú hỗ trợ | Có. | Không đưa vào bản xuất thường lệ. |
| Lịch sử IP/đăng nhập | Có. | Không cần cho mục đích đối soát. |
| Nhãn dự đoán học lực | Có. | Mục đích khác; không mặc định dùng. |

### 36.3. Bước C — Quyền theo tài nguyên

Nhân viên X được phân công khóa A và B; phải **không xuất khóa C** dù có biết course_id. Admin hỗ trợ có thể được xem một số thông tin để xử lý lỗi nhưng không mặc nhiên có quyền tải tất cả dữ liệu.

### 36.4. Bước D — Cách cung cấp

So sánh:

- Dashboard thống kê theo khóa cho việc xem thường xuyên.
- Tệp giới hạn hàng/cột cho hoạt động đối soát cần bản xuất.
- Kho được quản lý hoặc link có xác thực, TTL và người nhận hẹp.
- Không gửi file mỗi ngày nếu chỉ đối soát theo kỳ.

### 36.5. Bước E — Quyết định

Ví dụ một quyết định có điều kiện: **chỉ xuất cột đã duyệt, chỉ dữ liệu khóa được phân công, vào workspace kiểm soát, có người giữ tệp và lịch xử lý sau đối soát, audit metadata và kiểm thử endpoint**.

Đây không phải quyết định pháp lý cho sản phẩm cụ thể; các điều kiện thực tế phải được xác minh theo tổ chức.

### 36.6. Bước F — Kiểm thử

Thử nhân viên đổi course_id sang khóa không phụ trách, yêu cầu thêm notes, mở link sau khi hết hạn, chuyển quyền khi job còn chạy, truy cập qua API trực tiếp và khôi phục file tạm. Kiểm tra cả log và bucket, không chỉ trang tải xuống.

## 37. Một số tình huống dễ tạo đường vòng

### 37.1. Dashboard bị khóa nút tải nhưng API không bị khóa

Nhân viên có thể gọi endpoint trực tiếp hoặc truy vấn cùng dữ liệu qua BI. Cần **kiểm soát tại server và dữ liệu nguồn**, không chỉ CSS/ẩn nút.

### 37.2. Export chia thành nhiều lần để tránh hạn mức

Nếu hệ thống chỉ kiểm tra số hàng của từng tệp, một người có thể xuất nhiều lần. Cần xem **tổng lượng trong cửa sổ thời gian hoặc theo nhu cầu**, cân bằng với nghiệp vụ và rủi ro.

### 37.3. Tệp có quyền hợp lệ nhưng được chuyển tiếp

Người nhận ban đầu có thể được phép, nhưng người nhận tiếp theo không. Cần quản lý **cơ chế chia sẻ, thời hạn, văn hóa xử lý, DLP tương xứng** và việc thu hồi quyền.

### 37.4. Trường mới tự xuất qua SELECT *

Một schema mới có cột liên quan hỗ trợ đặc biệt có thể tự lọt vào exporter cũ. Nên dùng **allowlist và schema contract tests**, trigger review khi thay đổi.

### 37.5. File được sinh cho người không còn quyền

Job chạy chậm, quyền người phụ trách khóa thay đổi. Cần kiểm tra lại **quyền tại thời điểm giao tệp** hoặc theo chính sách đã xác định.

### 37.6. “Dữ liệu tổng hợp” nhưng vẫn có người cụ thể

Một báo cáo có nhóm chỉ một học viên hoặc bộ lọc quá chi tiết có thể cho phép suy ra thuộc tính cá nhân. Cần đánh giá **nhóm nhỏ, dữ liệu bổ trợ và các báo cáo chồng lặp**.

### 37.7. Export để điều tra nhưng lưu vô thời hạn

Một bản file phục vụ sự cố có thể cần giữ theo quy trình, nhưng không tự được giữ vĩnh viễn trong thư mục Downloads. Cần xác định **mục đích điều tra, ngoại lệ và điểm kết thúc**.

## 38. Bài tập thực hành

### Tình huống A — Xuất toàn công ty để gửi email cho một lớp

Một nhân viên chỉ phụ trách khóa A muốn tải toàn bộ tên, email và điểm của mọi khóa để lọc thủ công.

**Câu hỏi:** Tại sao đây là yêu cầu cần giảm phạm vi?

**Gợi ý:** Mục đích chỉ cần người thuộc khóa A và trường cần thiết; lọc tại nguồn thay vì xuất toàn bảng. Đánh giá kênh gửi và mục đích liên lạc.

### Tình huống B — Báo cáo BI công khai theo link

Một dashboard có quyền xem đúng nhóm nhưng tính năng export tạo link mà bất kỳ ai có URL đều tải được.

**Câu hỏi:** Kiểm soát nào bị thiếu?

**Gợi ý:** Phải kiểm tra người nhận/điều kiện khi tải, link hết hạn, audit và khả năng chuyển tiếp; không coi URL dài là đủ bảo vệ.

### Tình huống C — Dữ liệu thí nghiệm trong notebook

Nhà phân tích xuất 100.000 dòng dữ liệu học viên và dùng notebook trên môi trường cá nhân để thử mô hình.

**Câu hỏi:** Có phương án ít xâm lấn hơn không?

**Gợi ý:** Dữ liệu giả/tổng hợp hoặc workspace có kiểm soát, giảm trường, quyền, retention và review mục đích AI nếu có dữ liệu suy diễn.

### Tình huống D — Danh sách người nhận tự động mở rộng

Một job gửi báo cáo chứng chỉ tới email group. Sau thay đổi cơ cấu, group có nhiều người không còn phụ trách khóa.

**Câu hỏi:** Điều kiện cần theo dõi là gì?

**Gợi ý:** Quyền theo vai trò/tài nguyên hiện hành, review nhóm nhận, lịch gửi, bản đính kèm cũ và phương án link có kiểm soát.

### Tình huống E — Dữ liệu đã xóa xuất hiện lại

Một bản xuất cũ chứa học viên đã được xử lý yêu cầu xóa trong phạm vi áp dụng. Nhân viên dùng file cũ nhập lại vào CRM.

**Câu hỏi:** Cần bảo vệ ở tầng nào?

**Gợi ý:** Lifecycle của bản xuất, trách nhiệm người giữ, kiểm soát import, trạng thái xóa/hạn chế, replay và bản sao; không chỉ xóa DB nguồn.

### Tình huống F — Tệp được bảo vệ bằng mật khẩu chung

Nhân viên gửi dữ liệu nhạy cảm qua email nội bộ và chia sẻ mật khẩu trong cùng chuỗi thư.

**Câu hỏi:** Có được coi đã kiểm soát đủ không?

**Gợi ý:** Không. Cần xét người nhận, mức cần, kênh, quyền, thời hạn và khả năng forward; mật khẩu file đơn lẻ không giải quyết mục đích và bản sao.

### Tình huống G — Bản xuất hỗ trợ điều tra sự cố

SRE cần xem log của một tài khoản nghi vấn; họ xin toàn bộ database vì “sẽ nhanh hơn”.

**Câu hỏi:** Làm thế nào đáp ứng nhu cầu mà giảm rủi ro?

**Gợi ý:** Chỉ lấy log/metadata có liên quan trong khoảng thời gian, tài khoản và hệ thống cần; cơ chế khẩn cấp có thẩm quyền và bằng chứng tối thiểu.

### Tình huống H — Thêm đối tác nội bộ giả định

Một nhân viên tải CSV lên dịch vụ SaaS được đăng nhập bằng SSO tổ chức để dựng dashboard.

**Câu hỏi:** Vì sao cần xem lại phạm vi?

**Gợi ý:** Vendor có thể là bên nhận ngoài tổ chức; đánh giá mục đích, trường chuyển, hợp đồng, vùng xử lý, quyền, retention và dữ liệu đã chuyển.

### Tình huống I — Nhãn AI trong báo cáo

Nhóm Data thêm cột “khả năng bỏ học” vào báo cáo tiến độ rồi gửi cho tất cả giảng viên.

**Câu hỏi:** Cần review những gì?

**Gợi ý:** Mục đích và dữ liệu suy diễn, tính đúng, hậu quả, quyền, người nhận, retention, PIA/DPIA khi cần; không coi một cột mới là thay đổi nhỏ.

### Tình huống J — Data export chia nhỏ vượt limit

Giới hạn một file là 1.000 bản ghi. Người dùng tạo 50 file liên tiếp cùng dữ liệu khác phân trang.

**Câu hỏi:** Kiểm soát volume có đủ không?

**Gợi ý:** Cần xem tổng phạm vi và tần suất theo requester/mục đích trong cửa sổ phù hợp, khả năng chia nhỏ và hành vi nghiệp vụ hợp lệ.

## 39. Chỉ số và giám sát

| Chỉ số | Cách đo tham khảo | Tránh hiểu sai |
| --- | --- | --- |
| **Tỷ lệ export có purpose/owner** | Bản xuất có mục đích/owner được xác định / tổng bản xuất đã kiểm kê. | Đừng bỏ SQL, job, notebook và API khỏi mẫu số. |
| **Tỷ lệ export được giảm dữ liệu** | Có đánh giá hàng/cột/phương án tổng hợp. | Không chỉ đếm checkbox. |
| **Số lần từ chối ngoài quyền** | Server chặn course/tenant/user ngoài phạm vi. | Cần phân biệt lỗi test và sự cố thật. |
| **Số bản xuất rủi ro cao** | Theo dữ liệu, quy mô, đích và mục đích. | Nhóm rủi ro phải dựa trên bối cảnh. |
| **Độ bao phủ file expiry** | File đã có thời hạn/owner / file cần quản lý. | Revoke link chưa xóa bản tải xuống. |
| **Tỷ lệ kiểm soát row/column** | Luồng xuất có test và policy hợp lệ. | Không chỉ kiểm tra UI. |
| **Thời gian dọn bản xuất** | Từ hết mục đích tới xác nhận xử lý trong phạm vi. | Có ngoại lệ giữ hợp lệ và backup. |
| **Số người nhận ngoài phạm vi** | Sự cố/near miss được xác minh. | Số 0 không chứng minh không có rủi ro khi chưa đo. |
| **Số lần review change** | Schema, recipient, SDK, mục đích, khu vực. | Không ít review là tốt nếu thay đổi bị bỏ qua. |
| **DSAR và export lineage** | Bản xuất liên quan có thể truy vết và xử lý. | Không khẳng định theo dõi được mọi bản copy ngoài quản lý. |

**Không xây hệ thống giám sát xâm lấn hơn cả hoạt động đang muốn bảo vệ.** Chọn audit metadata vừa đủ, phân quyền và retention cho log, có mục đích rõ.

## 40. Các ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai/thiếu | Cách tốt hơn |
| --- | --- | --- |
| “Nội bộ nên ai cũng có thể nhận file.” | Nhu cầu và mục đích khác nhau. | Need-to-know, role/resource authorization. |
| “Có quyền xem thì có quyền xuất tất cả.” | Export tạo bản sao khó thu hồi. | Tách quyền view, export, bulk export. |
| “Đã đăng nhập là đủ.” | Không kiểm tra tài nguyên, mục đích và người nhận. | Authorization server-side. |
| “Chỉ xuất CSV nhỏ là an toàn.” | Có thể chứa thông tin nhạy cảm hoặc nhóm hiếm. | Đánh giá dữ liệu và hậu quả, không chỉ dung lượng. |
| “Băm email là dữ liệu ẩn danh.” | Mã vẫn có thể liên kết hoặc đoán lại. | Đánh giá bút danh hóa và nguồn bổ trợ. |
| “Có DLP nên khỏi cần review.” | DLP có false negative và không biết mọi mục đích. | Defense in depth và phê duyệt đúng ngữ cảnh. |
| “Khóa nút Download là đủ.” | SQL/API/notebook/snapshot còn đường khác. | Kiểm soát tại nguồn và ranh giới dữ liệu. |
| “File ở bucket nội bộ là an toàn.” | ACL, link, retention, quyền rộng có thể sai. | Kiểm thử truy cập và vòng đời. |
| “Xóa link đã thu hồi mọi bản sao.” | Tệp tải về có thể còn. | Quản trị nơi nhận và người giữ. |
| “Có audit là không thể rò dữ liệu.” | Audit ghi vết nhưng không chặn mọi lộ. | Enforcement trước export. |
| “Dữ liệu tổng hợp luôn không cá nhân.” | Nhóm nhỏ, suy luận chồng lặp. | Kiểm tra rủi ro nhận diện lại. |
| “Job cũ được duyệt thì mãi được chạy.” | Mục đích, quyền, schema, người nhận đổi. | Version và change control. |
| “Backup không tính là export.” | Snapshot là bản sao rộng. | Quản trị nơi lưu, mục đích và phục hồi. |
| “Bên nhận dùng SSO nên không phải vendor.” | SSO không quyết định vai trò pháp lý. | Xác định đơn vị nhận và điều kiện chia sẻ. |
| “Đã xóa DB chính thì file cũ không liên quan.” | Dữ liệu tồn tại độc lập ngoài nguồn. | Traceability, retention và xử lý bản xuất. |

## 41. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao quyền xem không tự bao gồm quyền xuất?

*Gợi ý:* Xuất tạo bản sao độc lập, dễ chuyển tiếp và khó áp dụng quyền/retention tại nguồn; cần kiểm tra mục đích và phạm vi riêng.

**Câu 2.** Nếu file chỉ gửi cho đồng nghiệp, đã chắc không có vấn đề privacy chưa?

*Gợi ý:* Chưa. Nội bộ vẫn có giới hạn mục đích, need-to-know, phạm vi dữ liệu và nghĩa vụ xử lý.

**Câu 3.** Tại sao export chỉ cần ID có thể vẫn liên quan dữ liệu cá nhân?

*Gợi ý:* Mã có thể ổn định hoặc có bảng ánh xạ và khả năng liên kết với cá nhân.

**Câu 4.** Row-level security giúp điều gì?

*Gợi ý:* Hạn chế bản ghi theo tài nguyên/chủ thể được phép, ví dụ chỉ khóa mà giảng viên phụ trách.

**Câu 5.** Column-level allowlist giúp điều gì?

*Gợi ý:* Ngăn các trường không cần, như hỗ trợ riêng tư hoặc dữ liệu xác thực, đi vào file.

**Câu 6.** DLP có thể thay thế đánh giá mục đích không?

*Gợi ý:* Không. DLP giúp cảnh báo/chặn một số luồng nhưng không biết đầy đủ điều kiện và tác động.

**Câu 7.** Vì sao khóa một link chưa đủ để bảo đảm đã xóa dữ liệu?

*Gợi ý:* File có thể đã được tải, sao chép, gửi qua email hoặc lưu trong backup.

**Câu 8.** Trong một export async, điều gì phải kiểm tra ở thời điểm tải?

*Gợi ý:* Quyền, trạng thái phê duyệt và điều kiện còn phù hợp; người yêu cầu có thể đã mất quyền.

**Câu 9.** Có cần rà soát mục đích khi cùng dataset được dùng để tạo mô hình tuyển dụng?

*Gợi ý:* Có thể là mục đích mới với hậu quả và điều kiện khác. Không tự coi quyền đọc database là phép dùng cho AI.

**Câu 10.** Nếu kiểm tra thấy tệp xuất sai gồm dữ liệu người khác, sửa SQL đã đủ chưa?

*Gợi ý:* Chưa. Cần điều tra tệp đã tạo/đến đâu, tác động, nghĩa vụ, xử lý bản sao và test hồi quy.

**Câu 11.** Dữ liệu tổng hợp theo lớp có luôn không thể nhận diện lại?

*Gợi ý:* Không. Lớp nhỏ, bộ lọc chồng lặp và nguồn bổ trợ có thể suy ra cá nhân.

**Câu 12.** Một report đã được phê duyệt có tự tiếp tục hợp lệ sau khi thêm cột nhạy cảm?

*Gợi ý:* Không tự động. Cần data contract/version và change review.

## 42. Checklist kiểm soát xuất dữ liệu nội bộ

### 42.1. Trước khi tạo bản xuất

- [ ] Mục đích và kết quả sử dụng đã được mô tả cụ thể.
- [ ] Người yêu cầu và data owner được xác định.
- [ ] Hoạt động nằm trong điều kiện xử lý đã được đánh giá hoặc đã được chuyển review.
- [ ] Đã xem phương án không cần xuất file: dashboard, truy vấn tại nguồn, số tổng hợp.
- [ ] Tập dữ liệu, nguồn, chủ thể, khoảng thời gian và số lượng đã rõ.
- [ ] Có row-level và column-level scope phù hợp.
- [ ] Đã kiểm tra dữ liệu nhạy cảm, người thứ ba, trẻ em và kết quả suy diễn khi liên quan.
- [ ] Đã đánh giá nhóm nhỏ/nhận diện lại đối với dữ liệu tổng hợp hoặc bút danh hóa.
- [ ] Người nhận/đích lưu và thời hạn được xác định.
- [ ] Mức rủi ro và điều kiện phê duyệt đã được quyết định.
- [ ] Không coi việc user có quyền read là đủ để export.

### 42.2. Trong tạo và phân phối

- [ ] API thực thi authorization server-side, không tin role/filter tự khai.
- [ ] Phạm vi dữ liệu và contract được thực thi trước khi sinh file.
- [ ] Có hạn mức và biện pháp với các lần xuất lặp theo nhu cầu/rủi ro.
- [ ] Format được kiểm tra, gồm rủi ro formula injection với spreadsheet khi liên quan.
- [ ] Tên file, log và URL không tiết lộ dữ liệu hoặc token không cần thiết.
- [ ] File tạm/job lỗi/retry có bảo vệ và expiry.
- [ ] File được giao qua kênh/thiết bị và workspace được duyệt.
- [ ] Quyền được kiểm tra ở thời điểm tải khi thiết kế yêu cầu.
- [ ] Không tự gửi attachment tới group rộng hoặc link công khai.
- [ ] Audit lưu metadata cần thiết, không sao chép raw dataset.

### 42.3. Sau xuất và khi thay đổi

- [ ] Người giữ tệp biết rõ mục đích và điều kiện sử dụng.
- [ ] Có retention và cơ chế xử lý bản xuất, workspace, cache, job, backup phù hợp.
- [ ] Có khả năng truy vết bản xuất trong phạm vi hệ thống quản lý.
- [ ] Các yêu cầu truy cập, sửa, xóa hoặc hạn chế được xem xét với bản xuất liên quan.
- [ ] Có review khi thêm trường, thay người nhận, mục đích, vendor, schema hoặc vùng lưu.
- [ ] Job định kỳ và service account được kiểm tra quyền định kỳ.
- [ ] Đã test các đường SQL, BI, notebook và API ngoài nút export.
- [ ] Có giám sát drift và DLP tương xứng, không giám sát cá nhân quá mức.
- [ ] Có runbook xử lý file gửi sai hoặc xuất quá phạm vi.
- [ ] Những blocker không được biến thành trạng thái approved bằng cách sửa thủ công.
- [ ] Sau sự cố, biện pháp được kiểm thử lại và có bằng chứng xử lý.
- [ ] Content/điều kiện được cập nhật theo luật và chính sách áp dụng, không dựa mãi vào một mẫu cũ.

## 43. Tổng kết

**Kiểm soát xuất dữ liệu nội bộ** là việc giữ giới hạn quyền riêng tư ngay cả khi dữ liệu rời ứng dụng gốc. Những giới hạn đó gồm **mục đích cụ thể, dữ liệu tối thiểu, đúng người nhận và tài nguyên, kênh an toàn, thời hạn xác định, khả năng truy vết, xử lý quyền và khắc phục sai sót**.

Không nên chỉ tập trung vào nút tải CSV. Các đường **BI, SQL, API, notebook, ETL, snapshot, backup, job định kỳ và AI** đều có thể tạo bản sao hoặc mục đích xử lý mới. Vì vậy cần kết hợp **phân quyền ở nguồn, hàng/cột, policy và phê duyệt theo rủi ro, giới hạn đích nhận, DLP như lớp hỗ trợ, audit metadata và vòng đời file có kiểm soát**.

Trong học phần **SECURITY_DATA_PROTECTION_PRIVACY**, nội dung này hiện thực hóa **Privacy by Design** qua toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập/sử dụng, thông báo minh bạch, lựa chọn khi áp dụng, hỗ trợ quyền, giới hạn chia sẻ, retention/xóa và đánh giá tác động theo rủi ro.

**Bài học cuối cùng:** Một bản xuất tốt không được đánh giá bằng việc tải nhanh hay chứa nhiều cột nhất, mà bằng việc nó **cung cấp vừa đủ thông tin cho đúng công việc, chỉ tới người được phép, có điểm kết thúc rõ ràng và có thể chứng minh những kiểm soát đó thực sự hoạt động**.

