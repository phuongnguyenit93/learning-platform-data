# Xác định quyền truy cập, điều kiện sử dụng và trách nhiệm dữ liệu

Một nhà phân tích nhận yêu cầu: “Hãy nối dữ liệu giao dịch với CRM, lịch sử sự kiện và khảo sát để tìm nhóm khách thường hủy đơn”. Dù các bảng dữ liệu đã tồn tại, việc truy vấn và kết hợp chúng chưa chắc được phép. Dữ liệu CRM có thể chứa thông tin liên hệ, log ứng dụng có thể ghi định danh thiết bị, khảo sát có thể có lời kể tự do và dữ liệu đối tác có thể bị giới hạn mục đích sử dụng. Một thành viên có quyền xem dashboard tổng hợp cũng không đương nhiên được tải bản ghi gốc về máy.

Trong **Data Analytics**, xác định quyền truy cập, điều kiện sử dụng và người chịu trách nhiệm là một phần của **kế hoạch phân tích dữ liệu**, đi cùng việc xác định câu hỏi kinh doanh, nguồn dữ liệu và chỉ số. Trước khi dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc hay dự báo, nhóm phải thống nhất **ai được dùng dữ liệu nào, để làm gì, bằng cách nào, trong bao lâu, ai phê duyệt và ai xử lý nếu có vấn đề**.

Sau bài học, người học có thể:

- Phân biệt **quyền truy cập kỹ thuật**, **điều kiện sử dụng dữ liệu**, **trách nhiệm quản trị** và **giới hạn công bố kết quả**.
- Kiểm kê mức nhạy cảm, nguồn gốc, điều kiện cấp phép và vòng đời của một tập dữ liệu.
- Lập ma trận quyền theo vai trò, mục đích, phạm vi cột/hàng, thao tác và thời hạn.
- Xác định người sở hữu dữ liệu, người quản lý chất lượng, người vận hành hệ thống, người dùng dữ liệu và người phê duyệt phù hợp.
- Viết một phiếu đề nghị truy cập và kế hoạch sử dụng dữ liệu có thể xét duyệt, kiểm tra và thu hồi.
- Xử lý tình huống khi dữ liệu có sẵn nhưng không đủ quyền hoặc không phù hợp mục đích phân tích.

## 1. Ba câu hỏi khác nhau cần được trả lời

Ba khái niệm sau thường bị trộn lẫn:

| Khái niệm | Câu hỏi | Ví dụ với dữ liệu khách hàng |
| --- | --- | --- |
| **Quyền truy cập** (*access rights*) | Ai có thể đọc, truy vấn, sửa, xuất hoặc chia sẻ tập dữ liệu? | Nhà phân tích được truy vấn bảng tổng hợp theo tuần, nhưng không được xem email cá nhân. |
| **Điều kiện sử dụng** (*usage conditions*) | Dữ liệu được dùng cho mục đích nào, trong môi trường nào và có ràng buộc gì? | Được dùng để đánh giá chuyển đổi nội bộ; việc gửi dữ liệu cho đối tác hoặc huấn luyện mô hình phải được đánh giá riêng. |
| **Trách nhiệm dữ liệu** (*data accountability*) | Ai quyết định mục đích, xác nhận ý nghĩa, quản lý quyền và chịu trách nhiệm khắc phục vấn đề? | Bộ phận nghiệp vụ xác nhận phạm vi; đội dữ liệu triển khai kiểm soát; người phân tích chịu trách nhiệm xử lý đúng mục đích. |

**Có quyền truy vấn không có nghĩa là được phép sử dụng vào mọi mục đích.** Tương tự, có nhu cầu kinh doanh hợp lý chưa tạo thành quyền truy cập tự động. Hai điều kiện phải cùng được đáp ứng: **mục đích hợp lệ và được chấp thuận** và **quyền thao tác phù hợp trên hệ thống**.

Ví dụ, nhân viên chăm sóc khách hàng có thể xem số điện thoại để hỗ trợ một trường hợp cụ thể. Quyền đó không mặc nhiên cho phép sao chép toàn bộ số điện thoại để xây mô hình dự báo, chạy chiến dịch tiếp thị hoặc đưa vào dịch vụ AI bên ngoài. Mỗi cách dùng có phạm vi và rủi ro riêng.

Một câu hỏi thực hành hữu ích là: **Nếu người quản lý hỏi vì sao tài khoản này được mở quyền và vì sao dữ liệu được xử lý theo cách này, nhóm có bằng chứng để trả lời không?**

## 2. Bắt đầu từ mục đích phân tích và dữ liệu tối thiểu

Quyền dữ liệu nên được thiết kế từ quyết định kinh doanh cần hỗ trợ, không từ việc “cho toàn bộ quyền để làm cho nhanh”.

Ví dụ, mục tiêu là đo **tỷ lệ yêu cầu thuê được xác nhận trong 24 giờ theo nhóm khách và khu vực**. Những trường thiết yếu có thể là:

- Mã yêu cầu thuê, thời điểm tạo, thời điểm xác nhận, trạng thái hợp lệ.
- Mã khách nội bộ được cấp cho phân tích hoặc khóa ánh xạ qua môi trường kiểm soát.
- Phân khúc khách **tại thời điểm yêu cầu được tạo**, khu vực theo mức tổng hợp cần thiết.
- Thuộc tính thiết bị hoặc phiên bản ứng dụng nếu câu hỏi có phân tích theo các nhóm đó.

Không nhất thiết cần họ tên, email, số điện thoại, địa chỉ chính xác, nội dung trao đổi chăm sóc khách hàng hay toàn văn câu trả lời khảo sát. Những trường này chỉ được bổ sung khi có **một câu hỏi cụ thể**, cơ sở sử dụng phù hợp và kế hoạch kiểm soát tương ứng.

Nguyên tắc **tối thiểu hóa dữ liệu** gồm ba phần:

1. **Tối thiểu trường:** Chỉ lấy cột cần thiết cho mục tiêu được phê duyệt.
2. **Tối thiểu bản ghi:** Giới hạn theo quần thể, kỳ dữ liệu, khu vực và phạm vi hợp lệ.
3. **Tối thiểu thời gian:** Cấp quyền, lưu trữ và sử dụng trong khoảng cần thiết, có ngày rà soát hoặc thu hồi.

Cần phân biệt việc loại một trường nhạy cảm với loại một **nhóm đối tượng** khỏi mẫu số. Tối thiểu hóa để bảo vệ quyền riêng tư không được tùy tiện làm mất các yêu cầu thất bại hoặc nhóm có dữ liệu khó lấy, khiến KPI tăng giả tạo. Nếu không thể lấy đủ quần thể một cách hợp lệ, phải nêu giới hạn và điều chỉnh mục tiêu hoặc phương pháp.

## 3. Kiểm kê và phân loại dữ liệu trước khi phân quyền

Một bảng có thể chứa đồng thời dữ liệu công khai, dữ liệu nội bộ, thông tin cá nhân và thông tin nhạy cảm đối với hoạt động kinh doanh. Mức phân loại cần xét **nội dung, khả năng liên kết và bối cảnh sử dụng**, không chỉ tên bảng.

| Nhóm thông tin | Ví dụ trong nền tảng cho thuê | Điều cần xem xét |
| --- | --- | --- |
| Dữ liệu tổng hợp ít nhạy cảm | Số yêu cầu thuê theo tháng ở cấp khu vực đủ lớn | Có nhóm ít người hoặc khả năng suy ngược bằng bộ lọc không? |
| Dữ liệu vận hành nội bộ | Trạng thái đơn, mã yêu cầu, giá trị giao dịch | Có thể liên kết về khách, nhà cung cấp hoặc tiết lộ hoạt động kinh doanh không? |
| Thông tin nhận dạng trực tiếp | Họ tên, số điện thoại, email, địa chỉ cụ thể | Cần thiết cho câu hỏi không? Ai được phép truy cập và xuất? |
| Thông tin định danh gián tiếp | Mã người dùng, cookie, ID thiết bị, tọa độ, lịch sử giao dịch | Có thể kết hợp với bảng khác để nhận ra cá nhân không? |
| Nội dung tự do | Ghi chú CRM, phản hồi khảo sát, ticket hỗ trợ | Có thể chứa thông tin cá nhân hoặc nội dung nhạy cảm người dùng tự điền. |
| Dữ liệu đối tác hoặc bên ngoài | Bảng giá, chỉ số thị trường, dữ liệu thời tiết, tệp nghiên cứu mua quyền | Hợp đồng hoặc giấy phép cho phép dùng, lưu và chia sẻ đến mức nào? |

Quy tắc phân loại cụ thể của tổ chức có thể dùng các mức như **công khai**, **nội bộ**, **hạn chế** và **rất nhạy cảm**. Những nhãn này chỉ có ý nghĩa khi đi kèm định nghĩa và chính sách truy cập được phê duyệt. Không tự suy rằng tất cả dữ liệu từ hệ thống nội bộ đều cùng mức phân loại.

### 3.1. Ẩn tên không đồng nghĩa ẩn danh

Thay email bằng mã khách, băm ID hoặc loại tên thường chỉ làm dữ liệu **ít nhận dạng trực tiếp hơn**. Nếu còn bảng ánh xạ hoặc có thể kết hợp thời gian, khu vực và lịch sử giao dịch để xác định lại người dùng, tập dữ liệu có thể vẫn là **dữ liệu cá nhân có thể liên kết**.

- **Pseudonymization (dùng định danh thay thế):** Thay giá trị nhận dạng trực tiếp bằng mã; vẫn có thể liên kết lại trong điều kiện nhất định. Cần bảo vệ bảng ánh xạ và kiểm soát khóa.
- **Anonymization (ẩn danh đúng nghĩa trong bối cảnh áp dụng):** Xử lý để không còn khả năng nhận diện cá nhân theo tiêu chuẩn và điều kiện áp dụng. Đây là kết luận phải được đánh giá, không phải nhãn tự gắn sau khi xóa cột tên.
- **Aggregation (tổng hợp):** Gộp theo ngày, vùng hoặc nhóm; vẫn có nguy cơ suy ngược khi nhóm quá nhỏ, kết hợp nhiều bảng hoặc dùng bộ lọc khác nhau.

Nhóm phân tích không nên tự quyết rằng một bảng là “đã ẩn danh” chỉ vì không còn họ tên. Hãy yêu cầu đầu mối bảo vệ dữ liệu hoặc người được ủy quyền xác nhận mức phân loại và điều kiện phát hành.

## 4. Kiểm tra nguồn gốc và điều kiện được phép sử dụng

Mỗi tập dữ liệu cần một câu trả lời cho câu hỏi **vì sao tổ chức có dữ liệu và được phép xử lý dữ liệu cho mục đích nào**. Phạm vi sử dụng phụ thuộc quy định áp dụng, thông báo và lựa chọn của người dùng, hợp đồng, chính sách nội bộ cũng như hoàn cảnh thu thập.

| Nguồn dữ liệu | Vấn đề cần xác minh trước khi phân tích |
| --- | --- |
| **Giao dịch** | Mục đích ghi nhận, quyền dùng lịch sử giao dịch cho đo lường nội bộ, phạm vi chia sẻ với bên thứ ba, thời hạn giữ hồ sơ. |
| **Sự kiện web/app** | Thông báo và cơ chế lựa chọn liên quan đến tracking; loại sự kiện, ID thiết bị, dữ liệu vị trí; mục đích được phép. |
| **CRM và hỗ trợ** | Quyền truy cập trường liên hệ, ghi chú tự do, nguồn hồ sơ, thông tin từ đối tác, mục đích chăm sóc so với phân tích/tiếp thị. |
| **Khảo sát và phỏng vấn** | Nội dung thông báo, điều kiện đồng ý khi áp dụng, phạm vi dùng câu trả lời, giới hạn trích dẫn và liên kết danh tính. |
| **Nguồn bên ngoài** | Giấy phép, điều khoản API, phạm vi thương mại, lưu trữ, chia sẻ, tái phân phối, truy cập qua dịch vụ hoặc phiên bản dữ liệu. |

**Sự đồng ý không phải cơ sở hợp lệ duy nhất trong mọi bối cảnh**, và cũng không được mặc định rằng dữ liệu đã có thì mọi hình thức sử dụng mới đều hợp lệ. Cơ sở sử dụng và nghĩa vụ cụ thể cần được xác định theo quy định áp dụng và chính sách của tổ chức bởi đầu mối có thẩm quyền.

Các câu hỏi bắt buộc nên được ghi lại:

1. Nguồn được thu thập hoặc nhận theo cơ chế nào? Có tài liệu nguồn gốc không?
2. Mục đích phân tích hiện tại có phù hợp phạm vi sử dụng đã xác lập không?
3. Dữ liệu có điều kiện riêng về tiếp thị, đánh giá tự động, huấn luyện mô hình hoặc chuyển ra ngoài tổ chức không?
4. Có quy định, thỏa thuận hay yêu cầu liên quan đến lưu trữ, thời hạn, xóa hoặc quyền của chủ thể dữ liệu không?
5. Nếu dữ liệu do đối tác cung cấp, hợp đồng cho phép **nối**, **biến đổi**, **phái sinh**, **xuất** và **chia sẻ kết quả** tới mức nào?
6. Có hạn chế về lãnh thổ, hệ thống xử lý, bên nhận hoặc công cụ bên ngoài không?

Khi câu trả lời chưa rõ, nên dừng **hoạt động sử dụng đang thiếu căn cứ**, ghi nhận điểm mở và nhờ đầu mối quản trị, pháp chế hoặc bảo vệ dữ liệu xác nhận. Không cần dừng mọi công việc: nhóm vẫn có thể hoàn thiện định nghĩa KPI, thiết kế phép đo trên dữ liệu giả định hoặc chuẩn bị danh sách trường tối thiểu.

## 5. Xác định chính xác thao tác cần cấp quyền

Một vai trò “có quyền đọc dữ liệu” chưa đủ để mô tả mức rủi ro. Cần phân biệt những thao tác khác nhau:

| Thao tác | Ví dụ | Yêu cầu kiểm soát thường cần |
| --- | --- | --- |
| **Xem kết quả tổng hợp** | Xem dashboard tỷ lệ xác nhận theo tháng | Kiểm soát quyền xem, bộ lọc phân khúc, nhóm có ít quan sát. |
| **Truy vấn dữ liệu chi tiết** | Chạy SQL trên bản ghi yêu cầu thuê | Giới hạn cột/hàng, tài khoản xác thực, ghi log truy cập. |
| **Nối liên nguồn** | Kết hợp giao dịch và CRM | Quyền trên cả hai nguồn, căn cứ dùng chung, bảo vệ khóa ánh xạ. |
| **Xuất dữ liệu** | Tải CSV hoặc kết quả notebook | Kiểm soát điểm đến, mức chi tiết, thời hạn lưu, khả năng chuyển tiếp. |
| **Sửa hoặc ghi dữ liệu** | Cập nhật nhãn hoặc bảng sản phẩm | Quyền thay đổi, quy trình duyệt và khả năng phục hồi; khác với quyền đọc. |
| **Chia sẻ ra ngoài** | Gửi tập dữ liệu hoặc biểu đồ cho nhà cung cấp dịch vụ | Xác minh người nhận, hợp đồng, giấy phép và điều kiện công bố. |
| **Sử dụng cho mục đích khác** | Dùng dữ liệu chăm sóc khách hàng để huấn luyện mô hình | Đánh giá mục đích mới, nguồn gốc, rủi ro suy luận và phê duyệt bổ sung. |

Một dự án có thể được cấp quyền **truy vấn trong kho dữ liệu quản lý**, nhưng không được **tải bản ghi cá nhân ra máy cá nhân**. Quyền export, khả năng copy/paste, API hoặc chia sẻ notebook cần được xét riêng nếu chúng có thể đưa dữ liệu ra ngoài ranh giới kiểm soát.

### 5.1. Nguyên tắc quyền tối thiểu

Áp dụng **least privilege**: chỉ cấp đúng dữ liệu, thao tác, phạm vi và thời hạn cần thiết. Kết hợp với:

- **Default deny:** Không tự mở quyền khi chưa có phê duyệt và cấu hình phù hợp.
- **RBAC:** Phân quyền theo vai trò như analyst, data steward, vận hành, chủ sở hữu.
- **ABAC khi cần:** Ràng buộc theo thuộc tính như dự án, khu vực, mục đích, mức phân loại, loại môi trường hoặc thời hạn.
- **Kiểm soát cấp hàng/cột:** Giới hạn quần thể, che trường nhạy cảm hoặc cung cấp bảng phân tích tối thiểu.
- **Xác thực và truy vết:** Tài khoản cá nhân, cơ chế xác thực phù hợp, nhật ký truy cập, chính sách quản lý tài khoản dịch vụ.
- **Quyền có hạn:** Gắn ngày hết hạn và rà soát lại khi dự án đổi mục đích hoặc thành viên chuyển nhóm.

Không xem một bộ lọc do chính notebook của nhà phân tích viết như một hàng rào phân quyền đáng tin cậy. Phạm vi được phép nên được **thực thi trong nền tảng dữ liệu hoặc cơ chế truy cập được quản lý**.

## 6. Xác định người chịu trách nhiệm: ai quyết, ai quản, ai dùng?

Trách nhiệm không nên được gộp thành một câu “đội Data chịu trách nhiệm”. Với mỗi tập dữ liệu và hoạt động xử lý, nên có các vai trò sau; tên gọi thực tế tùy cơ cấu tổ chức.

| Vai trò | Trách nhiệm chính | Ví dụ trong dự án phân tích |
| --- | --- | --- |
| **Người yêu cầu / người quyết định kinh doanh** | Nêu mục đích, quyết định cần hỗ trợ, rủi ro chấp nhận và giá trị sử dụng | Trưởng bộ phận Vận hành yêu cầu phân tích việc xác nhận đơn. |
| **Data owner (chủ sở hữu nghiệp vụ)** | Chịu trách nhiệm về phạm vi sử dụng, ý nghĩa nghiệp vụ và phê duyệt quyền theo chính sách | Chủ sở hữu dữ liệu giao dịch xác nhận có thể dùng nhóm trường nào. |
| **Data steward** | Duy trì định nghĩa, metadata, quy tắc chất lượng, vòng đời và tuyến xử lý sai lệch | Xác nhận ý nghĩa trạng thái, lịch sử thay đổi và mức độ hoàn chỉnh. |
| **Data custodian / đội nền tảng dữ liệu** | Vận hành nơi lưu, thực thi quyền, nhật ký, sao lưu, bảo mật và thu hồi | Tạo view giới hạn, cấp quyền cho vai trò phân tích, kiểm tra audit. |
| **Data analyst / data scientist** | Chỉ xử lý trong phạm vi được cấp, kiểm tra chất lượng, ghi phương pháp và giới hạn, bảo vệ đầu ra | Phân tích theo cohort và bàn giao kết quả tổng hợp. |
| **Đầu mối bảo vệ dữ liệu, bảo mật hoặc pháp chế** | Tư vấn và xác nhận các điều kiện chuyên môn khi chính sách yêu cầu | Đánh giá việc nối dữ liệu CRM/khảo sát và chia sẻ với bên ngoài. |
| **Người nhận kết quả** | Dùng đúng mục đích đã công bố, không tự phát tán kết quả có thể nhận dạng | Quản lý đọc báo cáo để quyết định thử nghiệm cải tiến. |

**Data owner không mặc nhiên sở hữu pháp lý mọi dữ liệu cá nhân**, và chức danh trên không thay thế các vai trò theo luật hoặc hợp đồng, chẳng hạn bên quyết định mục đích và phương tiện xử lý hay bên xử lý thay. Khi các thuật ngữ pháp lý này áp dụng, tổ chức cần xác định rõ theo quan hệ và quy định cụ thể.

### 6.1. Dùng RACI để tránh “không ai chốt”

RACI phân biệt:

- **R – Responsible:** Người thực hiện công việc.
- **A – Accountable:** Người chịu trách nhiệm chốt hoặc phê duyệt kết quả của công việc đó.
- **C – Consulted:** Người được tham vấn.
- **I – Informed:** Người cần được thông báo.

Ví dụ minh họa:

| Hoạt động | A – Chịu trách nhiệm chốt | R – Thực hiện | C – Tham vấn | I – Thông báo |
| --- | --- | --- | --- | --- |
| Xác định mục đích phân tích | Người quyết định kinh doanh | Người yêu cầu + analyst | Data owner, bảo vệ dữ liệu | Nhóm triển khai |
| Xác nhận phạm vi nguồn giao dịch | Data owner | Data steward | Analyst, bảo mật | Người yêu cầu |
| Đánh giá điều kiện dùng thông tin CRM | Đầu mối có thẩm quyền theo quy trình của tổ chức | Người quản trị dữ liệu liên quan | Pháp chế/bảo vệ dữ liệu, CRM owner | Analyst |
| Cấu hình quyền kỹ thuật đã được duyệt | Chủ trách nhiệm vận hành phân quyền | Đội nền tảng/IAM | Bảo mật, data owner | Người được cấp quyền |
| Phân tích, kiểm tra và ghi giới hạn | Trưởng nhóm phân tích | Analyst | Data steward, nghiệp vụ | Người quyết định |
| Chấp thuận công bố báo cáo | Người có thẩm quyền phát hành | Người lập báo cáo | Data owner, bảo mật khi cần | Người nhận |

Đây là một **mẫu phân vai**, không phải cấu trúc bắt buộc. Trong tổ chức có quy trình phê duyệt nhiều cấp, phải ghi rõ **ai được ủy quyền chốt từng quyết định** và điều kiện phê duyệt đồng thời. Một người gửi email yêu cầu không tự động trở thành người có quyền cấp dữ liệu.

## 7. Quy trình xin, cấp và thu hồi quyền cho một phân tích

Có thể tổ chức quy trình thành bảy bước có dấu vết:

1. **Xác nhận nhu cầu:** Mô tả câu hỏi kinh doanh, người quyết định, mục đích, phạm vi và thời hạn.
2. **Lập danh sách trường tối thiểu:** Chọn nguồn, cột, dòng, kỳ dữ liệu, khóa nối và mức chi tiết đầu ra; xác định phần không cần.
3. **Kiểm tra điều kiện sử dụng:** Xem nguồn gốc, phân loại, cơ sở sử dụng, thỏa thuận với bên thứ ba và rủi ro khi nối nguồn.
4. **Xác định phê duyệt:** Data owner và các đầu mối chuyên trách theo chính sách đánh giá đúng phạm vi; ghi quyết định và điều kiện đi kèm.
5. **Cấp quyền có kiểm soát:** Đội vận hành cấu hình truy cập theo người/nhóm, môi trường, phạm vi và thời hạn đã duyệt; không dùng chung tài khoản.
6. **Kiểm tra sau cấp:** Analyst thử một truy vấn được phép, đối chiếu quyền từ chối, kiểm tra log, bộ lọc và việc xuất dữ liệu có đúng chính sách.
7. **Rà soát và kết thúc:** Theo dõi thay đổi mục đích/thành viên; thu hồi khi hết hạn, hoàn tất xử lý và xóa hoặc lưu giữ theo lịch đã được phê duyệt.

### 7.1. Một yêu cầu truy cập cần ghi rõ những gì?

Ví dụ phiếu yêu cầu, chỉ dùng dữ liệu giả định:

~~~yaml
request_id: ANALYTICS-EXAMPLE-012
project: "Đánh giá thời gian xác nhận yêu cầu thuê"
business_decider: "Trưởng bộ phận Vận hành"
requester_role: "Data Analyst"
purpose: "So sánh tỷ lệ xác nhận 24 giờ theo thiết bị và phân khúc khách"
sources:
  - dataset: "rental_requests"
    fields:
      - "request_id"
      - "created_at"
      - "first_confirmed_at"
      - "validity_flag"
      - "device_at_creation"
    scope: "Yêu cầu hợp lệ trong quý được phê duyệt"
  - dataset: "customer_segments_view"
    fields:
      - "analysis_customer_key"
      - "segment_at_request_time"
    scope: "Chỉ các khách liên quan đến cohort đã chọn"
joins: "Qua khóa ánh xạ được bảo vệ trong môi trường quản lý"
environment: "Kho phân tích có kiểm soát"
operations: ["read", "aggregate"]
export: "Chỉ kết quả tổng hợp đã được rà soát"
retention: "Theo thời hạn được phê duyệt cho dự án"
access_expiry: "Ngày kết thúc dự án hoặc mốc rà soát quyền"
approvals_required:
  - "Data owner của từng nguồn"
  - "Đầu mối bảo vệ dữ liệu nếu chính sách yêu cầu"
audit: "Ghi người, thời điểm, mục đích và phạm vi truy cập"
~~~

Các tên trường, vai trò và nguồn trong mẫu là **minh họa**, không phải cấu hình hay chính sách đang tồn tại của một doanh nghiệp. Phiếu chưa hoàn thành chỉ khi nào đã có người duyệt, phạm vi cụ thể, ngày hết hạn và cơ chế thu hồi thực tế.

### 7.2. Khi nào phải xin duyệt lại?

Cần xem lại phê duyệt khi có thay đổi đáng kể như:

- Thêm nguồn dữ liệu mới hoặc nối bảng làm tăng khả năng nhận diện.
- Chuyển từ phân tích mô tả sang phân loại cá nhân hay cá nhân hóa hành động.
- Mở rộng kỳ dữ liệu, địa bàn, tập đối tượng hoặc trường nhạy cảm.
- Dùng dữ liệu để huấn luyện hoặc đánh giá mô hình, đặc biệt qua công cụ bên thứ ba.
- Chuyển dữ liệu ra hệ thống, đối tác hoặc môi trường chưa nằm trong phê duyệt.
- Tăng thời gian lưu, thay đổi người nhận hoặc mục đích công bố.

Một yêu cầu được duyệt cho **phân tích chuyển đổi nội bộ** không tự động bao gồm **chạy chiến dịch tiếp thị**, dù cả hai dùng cùng cột dữ liệu.

## 8. Quyền truy cập phải đi kèm giới hạn xuất và công bố

Quyền đọc trong kho dữ liệu có thể bị mở rộng thực tế nếu người sử dụng xuất CSV, chụp màn hình, dán dữ liệu vào ticket, gửi notebook hoặc tạo dashboard công khai. Vì vậy cần quản lý cả **đầu ra phái sinh**.

### 8.1. Quy tắc theo mức đầu ra

| Đầu ra | Rủi ro | Thực hành phù hợp |
| --- | --- | --- |
| Notebook chứa bản ghi chi tiết | Có thể chứa ID, dữ liệu thô, đường dẫn truy cập, cache | Để trong môi trường được quản lý, hạn chế chia sẻ, tách secrets và dữ liệu. |
| Bảng tổng hợp theo khu vực | Nhóm nhỏ có thể bị suy ngược | Xem kích thước nhóm, bộ lọc kết hợp và yêu cầu ẩn/ghép nhóm nếu cần. |
| Dashboard nội bộ | Người xem có thể mở bộ lọc tới cấp cá nhân | Phân quyền theo vai trò, kiểm tra drill-down, giới hạn xuất. |
| Biểu đồ đưa vào thuyết trình | Có thể lộ dữ liệu nhạy cảm qua nhãn, chú thích, hình chụp | Rà soát nội dung và người nhận, sử dụng mức tổng hợp được duyệt. |
| Tập dữ liệu gửi cho đối tác | Mất quyền kiểm soát vận hành trực tiếp | Xác minh hợp đồng, bên nhận, phạm vi, phương thức truyền và thời hạn xóa. |
| Kết quả mô hình | Có thể tiết lộ thông tin từ dữ liệu huấn luyện hoặc đầu vào | Đánh giá mục đích, khả năng tiết lộ và quyền sử dụng trước khi phát hành. |

**Ngưỡng nhóm tối thiểu** có thể giảm một số rủi ro, nhưng chỉ đặt điều kiện “nhóm có ít nhất 10 người” không bảo đảm không nhận diện: người xem có thể kết hợp nhiều bộ lọc hoặc lấy hiệu giữa hai báo cáo để suy ra thông tin của nhóm nhỏ. Cần đánh giá khả năng truy vấn nhiều lần và toàn bộ thiết kế công bố.

### 8.2. Notebook Python/R và công cụ bên ngoài

Trong Data Analytics, nhà phân tích thường thử nhanh bằng pandas, R, SQL và các công cụ trực quan hóa. Cần bảo đảm:

- Dữ liệu chỉ được truy vấn từ môi trường và tài khoản được phê duyệt.
- Không lưu mật khẩu, API key hay chuỗi kết nối trong notebook, Git hoặc báo cáo.
- Không đẩy tập dữ liệu thô vào kho mã nguồn hoặc tệp chia sẻ rộng.
- Không đưa dữ liệu cá nhân hoặc dữ liệu hạn chế vào dịch vụ AI, môi trường tính toán, plugin hay API bên ngoài nếu chưa được phép.
- Các tệp tạm, cache, log, kết quả trung gian, bản sao và bản xuất đều thuộc phạm vi kiểm soát lưu giữ/xóa.
- Báo cáo sử dụng số liệu tổng hợp phù hợp với mức quyền của người nhận.

Việc mã hóa khi truyền hoặc lưu trữ là biện pháp cần thiết trong nhiều môi trường, nhưng **không thay thế** việc xác định đúng mục đích, người nhận và giới hạn dữ liệu.

## 9. Tình huống xuyên suốt: Phân tích xác nhận yêu cầu thuê

*Tình huống này hoàn toàn giả định để luyện quy trình quản trị nguồn; không mô tả quyền hay dữ liệu thực tế của bất kỳ doanh nghiệp nào.*

Trưởng bộ phận Vận hành muốn biết **tỷ lệ xác nhận trong 24 giờ** khác nhau thế nào giữa khách mới và khách quay lại, đồng thời tìm giả thuyết về điểm nghẽn của nhóm có tỷ lệ thấp. Dữ liệu có sẵn trong năm nguồn:

| Nguồn giả định | Trường liên quan | Nguy cơ / điều kiện cần kiểm tra |
| --- | --- | --- |
| **Giao dịch** | request_id, created_at, confirmed_at, customer_id, status | Định nghĩa trạng thái và mẫu số, khóa khách, phạm vi giao dịch được phép. |
| **Event tracking** | request_id, event_name, event_time, device_id | Khả năng liên kết định danh, thiếu/gửi lặp sự kiện, mục đích tracking. |
| **CRM** | customer_id, segment, email, phone, support_note | Email, điện thoại và ghi chú tự do không cần thiết cho thống kê theo nhóm; thuộc tính thời điểm lịch sử. |
| **Khảo sát** | response_id, customer_id, rating, free_text | Người dùng được mời và điều kiện dùng câu trả lời, nguy cơ chứa dữ liệu cá nhân trong free_text. |
| **Nguồn ngoài** | region, calendar_date, weather_code | Độ phù hợp địa bàn/ngày, nguồn gốc và điều khoản sử dụng. |

### 9.1. Xác định sản phẩm phân tích tối thiểu

Trưởng bộ phận Vận hành cần:

1. KPI tỷ lệ xác nhận 24 giờ trên **yêu cầu hợp lệ và đủ thời gian quan sát**.
2. So sánh khách mới/quay lại theo **phân khúc tại lúc yêu cầu được tạo**.
3. Bảng điểm rơi của các bước tương tác đã được tracking tin cậy.
4. Khuyến nghị những giả thuyết nên kiểm định, kèm giới hạn suy luận.

Để làm bốn việc đó, nhóm **không cần** truy cập email, số điện thoại, địa chỉ hay toàn văn ghi chú CRM. Không nhất thiết cần ghép từng phản hồi khảo sát với từng khách nếu chỉ muốn tóm tắt chủ đề ở mức tổng hợp.

### 9.2. Quyết định quyền theo nguyên tắc tối thiểu

| Vai trò | Dữ liệu phù hợp được cấp | Điều không mặc nhiên được phép |
| --- | --- | --- |
| Data Analyst của dự án | View yêu cầu thuê có ID phân tích, thời gian, trạng thái; view phân khúc tại thời điểm yêu cầu; event đã giới hạn trường | Danh sách email/số điện thoại, ghi chú CRM thô, quyền xuất toàn bộ dữ liệu cá nhân. |
| Data Steward | Metadata, quy tắc nghiệp vụ và dữ liệu cần để đánh giá lỗi theo quyền riêng được phân công | Phân phối lại dữ liệu cho người không có quyền. |
| Đội nền tảng dữ liệu | Quyền vận hành để áp chính sách truy cập, giám sát và thu hồi | Dùng dữ liệu cho mục đích phân tích mới ngoài trách nhiệm vận hành. |
| Người quyết định kinh doanh | Báo cáo KPI, phân khúc tổng hợp và khuyến nghị đã rà soát | Tự truy vấn hàng cá nhân hoặc tái xuất dữ liệu thô từ dashboard khi không có quyền. |
| Người quản lý khảo sát được phân công | Dữ liệu trả lời ở mức cần cho xử lý và tổng hợp khảo sát | Chia sẻ nguyên văn có thể nhận dạng sang nhóm khác khi chưa được duyệt. |

Một cách triển khai là đội nền tảng tạo **view phân tích có kiểm soát**, trong đó customer_id được thay bằng khóa phục vụ phân tích do một cơ chế được duyệt quản lý; nhãn phân khúc được tính đúng theo thời điểm; trường liên hệ được loại khỏi view. Việc thay khóa **không bảo đảm ẩn danh**, nên view vẫn phải được phân loại và quản lý quyền.

### 9.3. Xử lý yêu cầu phát sinh ngoài phạm vi

Giả sử sau khi thấy nhóm khách mới có tỷ lệ xác nhận thấp, một thành viên đề nghị: “Hãy xuất danh sách số điện thoại các khách đó để nhóm Marketing gọi ngay”.

Đây là **hoạt động mới**: chuyển từ phân tích tổng hợp sang liên hệ cá nhân nhằm mục đích khác. Nhóm cần:

- Làm rõ người đề nghị có thẩm quyền hay không và mục đích liên hệ cụ thể.
- Kiểm tra điều kiện sử dụng dữ liệu liên hệ, lựa chọn/giới hạn của người dùng và chính sách tiếp thị áp dụng.
- Xác định nhóm chịu trách nhiệm liên hệ, nguồn dữ liệu cần thiết và phương thức xuất/bàn giao an toàn.
- Xin phê duyệt theo quy trình mới nếu cần; không dùng quyền phân tích sẵn có để tự thực hiện.

Trong lúc chờ xác nhận, công việc phân tích vẫn có thể hoàn thành bằng **kết quả tổng hợp**. Việc có thể đọc số điện thoại bằng một truy vấn không biến hành động xuất và gọi thành hợp lệ.

## 10. Thiết kế ma trận quyền theo dữ liệu, thao tác và mục đích

Thay vì viết “Data Team: full access”, nên có ma trận chi tiết đủ để kiểm tra.

| Tài nguyên | Vai trò | Mục đích được duyệt | Thao tác | Phạm vi | Điều kiện / hạn |
| --- | --- | --- | --- | --- | --- |
| Yêu cầu thuê đã giới hạn trường | Analyst dự án | Đo KPI xác nhận | Đọc, tổng hợp | Cohort và kỳ được duyệt | Truy vấn trong kho kiểm soát; hết hạn cuối dự án. |
| Phân khúc CRM dạng view | Analyst dự án | So sánh khách mới/quay lại | Đọc, nối qua khóa đã cấp | Nhãn phân khúc theo thời điểm, không trường liên hệ | Data owner CRM và đầu mối liên quan đã duyệt. |
| Ghi chú CRM thô | Người được phân công xử lý hỗ trợ | Giải quyết ticket | Đọc ở phạm vi công việc | Ticket/khách được giao | Không xuất cho nhóm phân tích mặc định. |
| Khảo sát tổng hợp | Analyst dự án | Tạo giả thuyết về trải nghiệm | Đọc kết quả tổng hợp | Nhóm có phạm vi công bố phù hợp | Kiểm tra thiên lệch phản hồi và rủi ro nhận diện. |
| Dữ liệu bên ngoài được cấp phép | Analyst dự án | Bổ sung biến bối cảnh | Đọc, biến đổi theo giấy phép | Kỳ/vùng được duyệt | Tuân thủ điều khoản lưu và phân phối. |
| Báo cáo phát hành | Trưởng bộ phận Vận hành | Chọn ưu tiên thử nghiệm | Xem | KPI, giới hạn và khuyến nghị | Không cho tải các tập chi tiết ngoài quyền. |

Một ma trận áp dụng thực tế cần bổ sung **định danh vai trò hoặc nhóm quyền trong hệ thống**, mã yêu cầu duyệt, người phê duyệt, ngày bắt đầu/kết thúc và liên kết chính sách nếu có. Các ô “được phép” không chỉ là nhận xét trong tài liệu; chúng phải tương ứng cấu hình vận hành và khả năng kiểm tra.

## 11. Kiểm tra sau cấp quyền và định kỳ trong suốt dự án

Quyền được duyệt trên giấy nhưng không được thực thi sẽ khiến kế hoạch không đáng tin cậy. Sau cấp quyền, nên có kiểm tra thực tế trên môi trường quản lý:

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Analyst truy vấn view được cấp | Truy cập thành công đúng cột, đúng nhóm bản ghi. |
| Analyst truy cập bảng CRM thô không được duyệt | Yêu cầu bị từ chối theo chính sách. |
| Analyst thử tính KPI và đối chiếu tổng | Có kết quả phù hợp định nghĩa; các nhóm thiếu dữ liệu được ghi nhận. |
| Analyst thử thao tác export ngoài phạm vi | Không thể xuất hoặc có quy trình duyệt bổ sung như quy định. |
| Kiểm tra nhật ký | Có định danh, thời điểm, nguồn và loại thao tác theo chính sách ghi log. |
| Người được cấp rời nhóm hoặc hết hạn dự án | Quyền bị thu hồi, tài khoản hoặc nhóm liên quan được rà soát. |
| Có thay đổi schema hoặc thêm trường mới | Kiểm tra quyền đối với cột mới; không tự phơi bày trường nhạy cảm. |

**Khả năng tái lập** kết quả phân tích không đồng nghĩa mọi người phải có quyền truy cập dữ liệu thô. Có thể duy trì truy vấn được kiểm soát, định nghĩa KPI, mã xử lý, dữ liệu kiểm thử giả lập và bằng chứng chạy có quyền, để người kiểm tra được ủy quyền tái lập khi cần.

### 11.1. Rủi ro từ dữ liệu phái sinh

Bản tổng hợp, bảng tạm, trích xuất CSV, notebook, dữ liệu đầu vào mô hình và bảng feature đều là **sản phẩm phái sinh**. Chúng cần thừa hưởng hoặc được đánh giá lại các hạn chế phù hợp; không tự động trở thành “dữ liệu tự do sử dụng” chỉ vì đã qua một bước xử lý.

Nếu mô hình dự báo được huấn luyện từ dữ liệu có giới hạn mục đích, việc dùng mô hình đó trong một sản phẩm khác có thể cần đánh giá lại. Cần kiểm tra cả **phạm vi sử dụng đầu ra** và khả năng kết quả dự báo tiết lộ thông tin về dữ liệu gốc.

## 12. Vòng đời dữ liệu: thu thập, dùng, lưu, xóa

Quyền dữ liệu không kết thúc khi notebook chạy xong. Một kế hoạch cần chỉ rõ vòng đời:

1. **Tiếp nhận:** Nguồn, hợp đồng, cơ sở sử dụng, phạm vi và phiên bản dữ liệu.
2. **Lưu trữ:** Môi trường, mức phân loại, bảo vệ truy cập, nhật ký và bản sao.
3. **Sử dụng:** Mục đích, thao tác, quyền hạn, người xử lý và hạn phân tích.
4. **Chia sẻ:** Người nhận, độ chi tiết, định dạng, kênh chuyển và điều kiện tái sử dụng.
5. **Lưu giữ:** Thời hạn dựa trên nghĩa vụ và mục đích đã phê duyệt; quy trình rà soát.
6. **Kết thúc:** Thu hồi quyền, xử lý tệp tạm/bản xuất, xóa hoặc lưu theo chính sách và ghi nhận việc hoàn tất.

**Không có một thời hạn lưu giữ chung cho mọi bộ dữ liệu.** Hồ sơ giao dịch có thể chịu nghĩa vụ lưu khác với dữ liệu tracking hoặc khảo sát; cần xác nhận các yêu cầu liên quan và không tự chọn ngày xóa chỉ dựa trên sự thuận tiện của dự án.

Khi có yêu cầu của cá nhân liên quan đến dữ liệu hoặc một yêu cầu xóa/sửa theo quy trình, nhà phân tích cần biết **đầu mối tiếp nhận**, tập bản sao/phái sinh nào có thể bị ảnh hưởng và cách phối hợp với chủ sở hữu dữ liệu. Không tự xóa bản ghi nguồn ngoài quy trình, bởi việc đó có thể ảnh hưởng đến kiểm toán, KPI và nghĩa vụ lưu giữ.

## 13. Xử lý sự cố hoặc truy cập sai phạm vi

Giả sử analyst thấy một view tổng hợp vô tình hiển thị email khách sau khi thêm cột mới. Đây là dấu hiệu phạm vi quyền có thể đã mở rộng ngoài phê duyệt. Quy trình xử lý nên gồm:

1. **Ngừng thao tác không cần thiết** trên trường vừa lộ và không chia sẻ hoặc sao chép dữ liệu thêm.
2. **Ghi nhận sự kiện** trong kênh xử lý sự cố được tổ chức quy định, kèm tên nguồn, thời điểm, loại trường và phạm vi quan sát mà không nhân bản dữ liệu nhạy cảm.
3. **Thông báo đầu mối vận hành/bảo mật/chủ sở hữu** để đánh giá và hạn chế quyền phù hợp.
4. **Rà soát tác động và bằng chứng**, gồm log truy cập, kết quả đã xuất và người có thể đã nhận dữ liệu.
5. **Khắc phục, xác nhận lại quyền** và cập nhật quy trình kiểm tra schema/quyền nếu cần.
6. **Tiếp tục phân tích** khi môi trường và phạm vi được xác nhận phù hợp.

Nghĩa vụ thông báo ra bên ngoài hoặc thời hạn xử lý sự cố phụ thuộc quy định và chính sách áp dụng; người phân tích cần báo đúng đầu mối, không tự suy đoán nghĩa vụ pháp lý. Điều quan trọng là không xóa dấu vết hoặc âm thầm bỏ qua một bất thường về quyền truy cập.

## 14. Mẫu phiếu kiểm tra điều kiện dùng dữ liệu trước khi phân tích

Có thể sao chép bảng sau vào ticket dự án và bổ sung liên kết đến bằng chứng phê duyệt:

| Mục | Câu trả lời cần có |
| --- | --- |
| Quyết định kinh doanh | Kết quả phân tích giúp ai quyết định việc gì? |
| Mục đích sử dụng | Đo KPI, kiểm định, phân khúc, dự báo hay xây mô hình? |
| Người yêu cầu và người quyết định | Vai trò và thẩm quyền cần được xác nhận. |
| Danh sách nguồn và nguồn gốc | Tên bảng/API, bên cung cấp, chủ sở hữu, điều khoản liên quan. |
| Đơn vị phân tích và phạm vi | Người, yêu cầu, phiên hay đơn; kỳ dữ liệu và địa bàn. |
| Trường dữ liệu cần thiết | Cột thiết yếu và lý do cần; cột nhạy cảm đã loại. |
| Khóa nối | Mã dùng liên kết, nguồn ánh xạ, nguy cơ nhận diện lại. |
| Mức phân loại | Tập dữ liệu và đầu ra được xếp mức nào? |
| Cơ sở và điều kiện sử dụng | Mục đích được phép, hạn chế theo chính sách/hợp đồng/quy định. |
| Thao tác cần cấp | Xem tổng hợp, truy vấn chi tiết, join, export, sửa, chia sẻ. |
| Môi trường xử lý | Kho quản lý, notebook kiểm soát, công cụ hoặc đối tác nhận. |
| Người phê duyệt | Data owner và đầu mối chuyên trách theo quy trình áp dụng. |
| Thời hạn | Ngày hiệu lực, ngày hết hạn quyền, hạn lưu và rà soát. |
| Bảo vệ đầu ra | Mức tổng hợp, xử lý nhóm nhỏ, quy tắc công bố và người nhận. |
| Kiểm tra truy cập | Log, kiểm soát cấp hàng/cột, thử quyền từ chối, revocation. |
| Trách nhiệm khi có vấn đề | Người phát hiện, đầu mối xử lý, cơ chế báo sự cố. |
| Trạng thái | Đã duyệt / chờ duyệt / bị giới hạn / không được dùng; lý do. |

**Một ô chưa được xác nhận không nên tự động suy thành “đã được phép”.** Có thể đề xuất phương án phân tích thay thế hoặc mức tổng hợp ít nhạy cảm hơn để đáp ứng phần lớn quyết định trong khi chờ xác nhận.

## 15. Bài tập ứng dụng: phân quyền cho một phân tích hủy đơn

*Bối cảnh dưới đây là giả định độc lập, không phải chính sách của doanh nghiệp thực.*

Một nhóm muốn so sánh tỷ lệ hủy đơn trong 30 ngày giữa khách mới và khách quay lại nhằm chọn ưu tiên cải tiến. Hệ thống hiện có:

- **10.000 đơn thuê** trong kỳ, gồm mã đơn, thời điểm tạo/hủy, mã khách và trạng thái.
- CRM có **8.500 hồ sơ khách liên kết được** đến những đơn đủ điều kiện, chứa nhãn khách mới/quay lại, email, số điện thoại và ghi chú hỗ trợ. Con số 8.500 là **số hồ sơ**, chưa xác nhận tương ứng bao nhiêu trong 10.000 đơn.
- Event tracking có thời điểm thao tác và mã yêu cầu nhưng một phần thiếu ID khách.
- Khảo sát có **200 phản hồi**, trong đó 60 phản hồi chứa nội dung tự do; điều kiện tái sử dụng nguyên văn chưa được xác nhận.
- Một nhà cung cấp dữ liệu ngoài cho phép dùng chỉ số thời tiết trong báo cáo **nội bộ**, nhưng hợp đồng chưa xác nhận quyền tái phân phối.

Người quyết định là Trưởng bộ phận Sản phẩm. Analyst được cấp quyền **đọc bảng giao dịch giới hạn trường trong kho phân tích**, chưa được cấp quyền đọc CRM thô hoặc xuất danh sách khách.

**Câu hỏi luyện tập:**

1. Chọn những trường tối thiểu cần có để phân tích tỷ lệ hủy theo khách mới/quay lại. Có cần email, số điện thoại và ghi chú CRM không?
2. Ai phải xác nhận điều kiện dùng nhãn phân khúc CRM và ai thực thi quyền kỹ thuật?
3. Có thể lấy 8.500/10.000 làm tỷ lệ bao phủ CRM theo **đơn thuê** không? Vì sao?
4. Nếu Marketing xin danh sách số điện thoại của khách hủy để gọi, đây có thuộc quyền phân tích hiện tại không?
5. Có được đưa nguyên văn 60 phản hồi khảo sát vào báo cáo công khai hoặc gửi dữ liệu thời tiết đối tác cho một công ty khác không?
6. Nếu analyst thấy một view CRM mới chứa thêm email ngoài phạm vi, nên hành động thế nào?
7. Viết một tiêu chí nghiệm thu chứng minh rằng quyền cấp ra đúng phạm vi.

### Gợi ý tự đối chiếu

1. Cần **mã đơn, thời điểm tạo/hủy, trạng thái, mã khách phân tích và nhãn khách mới/quay lại đúng thời điểm**. Email, số điện thoại và ghi chú CRM không cần cho phép đo theo nhóm đã nêu.
2. **Data owner CRM** và các đầu mối chuyên trách theo chính sách phải xác nhận mục đích và phạm vi dùng; **đội quản trị nền tảng/IAM** cấu hình quyền được duyệt; analyst có trách nhiệm sử dụng đúng phạm vi.
3. **Không.** 8.500 là số **hồ sơ khách**, còn 10.000 là số **đơn**; một khách có thể có nhiều đơn và một đơn có thể thiếu ánh xạ. Cần đối chiếu bằng số đơn có liên kết hợp lệ để tính độ bao phủ theo đơn.
4. **Không mặc nhiên.** Gọi điện là mục đích và thao tác xử lý mới; cần xem điều kiện liên hệ và phê duyệt riêng, không dùng quyền phân tích để tự xuất.
5. **Chưa thể mặc định được phép.** Phải kiểm tra điều kiện dùng và công bố khảo sát, mức nhận diện trong văn bản; hợp đồng nguồn thời tiết chỉ được nêu là cho **báo cáo nội bộ**, nên không suy ra quyền tái phân phối.
6. Ngừng dùng trường email ngoài phạm vi, báo đầu mối theo quy trình, xác minh truy cập và rà soát các đầu ra đã tạo; không sao chép dữ liệu thêm.
7. Ví dụ: “Tài khoản analyst truy vấn thành công view giới hạn gồm mã phân tích và nhãn phân khúc, nhưng bị từ chối khi truy vấn email, số điện thoại, ghi chú CRM thô và khi thử export ngoài phạm vi; có log và phiếu phê duyệt còn hiệu lực”.

## 16. Checklist trước khi sử dụng một nguồn dữ liệu

- [ ] Câu hỏi kinh doanh và mục đích phân tích đã được ghi rõ.
- [ ] Danh sách nguồn, nguồn gốc và người chịu trách nhiệm đã xác định.
- [ ] Các cột, dòng, khóa nối và khoảng thời gian là tối thiểu nhưng đủ để trả lời câu hỏi.
- [ ] Mức phân loại và khả năng nhận diện từ dữ liệu gốc hoặc dữ liệu kết hợp đã được kiểm tra.
- [ ] Điều kiện thu thập, mục đích sử dụng, hợp đồng/giấy phép và chính sách áp dụng đã được xác minh.
- [ ] Quyền xem, truy vấn, nối, xuất, sửa và chia sẻ được xét **riêng theo thao tác**.
- [ ] Vai trò phê duyệt nghiệp vụ, quản trị dữ liệu, vận hành và người dùng đã rõ.
- [ ] Quyền được cấp bằng cơ chế kỹ thuật trong môi trường quản lý, có nhật ký và ngày hết hạn.
- [ ] Quyền trên nguồn bổ sung không bị suy rộng từ quyền nguồn hiện có.
- [ ] Notebook, bảng tạm, báo cáo, dashboard và kết quả mô hình được xem xét theo mức nhạy cảm phù hợp.
- [ ] Cách xử lý nhóm nhỏ, truy vấn lặp, giá trị thiếu và nguy cơ nhận diện lại đã được đánh giá.
- [ ] Có kế hoạch thu hồi quyền, kết thúc lưu giữ/xử lý và phản ứng khi xảy ra bất thường.
- [ ] Mọi thay đổi mục đích, nguồn, đối tượng, bên nhận hoặc môi trường đều được rà soát lại.
- [ ] Kết quả phân tích ghi rõ giới hạn khi không thể truy cập nguồn cần thiết.

**Ghi nhớ:** Một nguồn dữ liệu chỉ sẵn sàng cho phân tích khi đã rõ **được phép dùng gì, cho mục đích nào, bằng thao tác nào, trong thời hạn nào và ai chịu trách nhiệm**. Quyền truy cập kỹ thuật, điều kiện sử dụng và trách nhiệm quản trị cần được gắn với nhau; nhờ vậy, Python, R, các phép kiểm định, phân khúc và dự báo có thể tạo ra khuyến nghị đáng tin cậy mà không vượt quá phạm vi dữ liệu được phép sử dụng.
