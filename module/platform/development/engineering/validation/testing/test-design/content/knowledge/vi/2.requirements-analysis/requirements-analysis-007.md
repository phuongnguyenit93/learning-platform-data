# Xác định đối tượng sử dụng, vai trò và ngữ cảnh vận hành

Muốn thiết kế test case đúng, trước hết cần hiểu ai sử dụng hệ thống, họ đang thực hiện công việc gì, được phép làm đến đâu và thao tác trong điều kiện nào. Cùng một chức năng có thể cho kết quả khác nhau tùy người dùng, vai trò, dữ liệu họ được phép truy cập, trạng thái quy trình hoặc môi trường vận hành. Nếu chỉ đọc mô tả chức năng mà không xác định các yếu tố này, bộ test dễ bỏ sót lỗi phân quyền, lỗi hiển thị dữ liệu, luồng nghiệp vụ không phù hợp và các tình huống chỉ xảy ra trong môi trường thực tế.

Trong **VALIDATION_TESTING_TEST_DESIGN**, việc phân tích đối tượng sử dụng, vai trò và ngữ cảnh là bước chuyển yêu cầu nghiệp vụ thành những điều kiện có thể kiểm tra. Mỗi test cần xác định được ai thực hiện, hành động trên tài nguyên nào, trong điều kiện nào và hệ thống phải phản hồi ra sao. Bài viết này trình bày cách thu thập, mô hình hóa và xác nhận các thông tin đó trước khi thiết kế test case.

## 1. Phân biệt stakeholder, actor, người dùng và vai trò

Các khái niệm liên quan đến con người và hệ thống thường bị dùng thay thế cho nhau. Phân biệt chúng giúp xác định đúng phạm vi phân tích.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Stakeholder (bên liên quan) | Cá nhân hoặc nhóm có nhu cầu, ảnh hưởng hoặc chịu tác động từ sản phẩm | Nhân viên, quản lý, bộ phận tài chính, bộ phận bảo mật, khách hàng |
| Actor (tác nhân) | Người, tổ chức hoặc hệ thống bên ngoài tương tác với hệ thống đang xét | Nhân viên gửi yêu cầu; dịch vụ thanh toán gửi kết quả giao dịch |
| User (người dùng) | Người trực tiếp sử dụng giao diện hoặc API được cấp quyền sử dụng | Nhân viên đăng nhập cổng nội bộ |
| User type / persona (nhóm người dùng / chân dung người dùng) | Nhóm người có mục tiêu, nhiệm vụ, kiến thức hoặc cách sử dụng tương tự | Nhân viên mới, nhân viên thường xuyên đi công tác, quản lý nhóm |
| Role (vai trò) | Tập quyền và trách nhiệm được gán cho tài khoản trong một phạm vi | Nhân viên, quản lý, kế toán, kiểm toán viên |
| Context (ngữ cảnh) | Các điều kiện tại thời điểm tương tác có thể ảnh hưởng đến hành vi hoặc kết quả | Đơn vị tổ chức, thiết bị, vị trí, trạng thái hồ sơ, thời điểm, kết nối mạng |

Một stakeholder không nhất thiết là người đăng nhập. Ví dụ, bộ phận pháp chế có thể đặt ra yêu cầu lưu trữ hồ sơ nhưng không trực tiếp thao tác trên hệ thống. Một actor cũng không nhất thiết là con người: dịch vụ định danh hoặc cổng thanh toán có thể gửi yêu cầu qua API. Một người có thể mang nhiều vai trò, và một vai trò có thể được gán cho nhiều người. Vì vậy, không nên đồng nhất persona với role.

Persona giúp hiểu mục tiêu, nhu cầu và cách người dùng làm việc. Role xác định quyền hạn trong hệ thống. Ngữ cảnh mô tả các điều kiện cụ thể của một lần sử dụng. Ba góc nhìn bổ sung cho nhau: persona giúp chọn tình huống sử dụng có ý nghĩa, role giúp xác định hành động được phép, còn context giúp xác định điều kiện làm thay đổi kết quả.

## 2. Xác định nhóm người dùng và mục tiêu công việc

Không nên bắt đầu bằng việc liệt kê tên phòng ban rồi coi đó là danh sách người dùng hoàn chỉnh. Hãy xác định mục tiêu và nhiệm vụ mà mỗi nhóm cần hoàn thành. Một nhóm người dùng có thể gồm nhiều chức danh nhưng thực hiện cùng một luồng; ngược lại, những người có cùng chức danh có thể có quyền hoặc quy trình khác nhau theo đơn vị, địa điểm hay loại hợp đồng.

Với mỗi nhóm, hãy thu thập các thông tin sau:

- **Mục tiêu:** Người dùng muốn đạt kết quả gì khi sử dụng chức năng?
- **Nhiệm vụ:** Họ thực hiện những bước nào, thường xuyên đến mức nào và bước nào quan trọng?
- **Đầu vào và đầu ra:** Họ cung cấp dữ liệu gì, nhận kết quả gì và dữ liệu đến từ đâu?
- **Kiến thức và hỗ trợ:** Họ hiểu thuật ngữ nghiệp vụ đến đâu, có cần hướng dẫn hoặc xác nhận trước thao tác không?
- **Điểm khó và ngoại lệ:** Họ thường gặp lỗi gì, khi nào phải nhờ người khác xử lý hoặc chuyển sang kênh khác?
- **Mức độ ảnh hưởng:** Nếu thao tác sai hoặc không thực hiện được, ai chịu ảnh hưởng và hậu quả là gì?

Ví dụ với cổng quản lý chi phí, các nhóm có thể gồm nhân viên tạo đề nghị, quản lý duyệt đề nghị, kế toán xử lý thanh toán và kiểm toán viên tra cứu lịch sử. Mục tiêu của nhân viên là gửi hồ sơ hợp lệ; quản lý cần đánh giá hồ sơ thuộc phạm vi phụ trách; kế toán cần xử lý hồ sơ đã được phê duyệt; kiểm toán viên cần tra cứu dấu vết thay đổi. Mỗi mục tiêu dẫn đến các hành động và kết quả kỳ vọng khác nhau.

Hãy phỏng vấn hoặc quan sát người dùng thực tế khi có thể. Tài liệu quy trình cho biết cách tổ chức mong muốn công việc diễn ra, còn quan sát giúp phát hiện bước thủ công, dữ liệu ngoài hệ thống và ngoại lệ chưa được ghi lại. Khi thông tin đến từ giả định hoặc một cá nhân duy nhất, cần đánh dấu để xác nhận với chủ sở hữu nghiệp vụ.

## 3. Mô hình hóa vai trò và quyền hạn

Vai trò trả lời câu hỏi: tài khoản này được phép thực hiện hành động nào trên loại tài nguyên nào và trong phạm vi nào? Chỉ liệt kê tên role là chưa đủ. Cần làm rõ quyền theo hành động, đối tượng dữ liệu, phạm vi sở hữu và điều kiện nghiệp vụ.

### 3.1. Phân rã quyền theo hành động và tài nguyên

Với mỗi chức năng, liệt kê các hành động có ý nghĩa nghiệp vụ, chẳng hạn:

- Tạo mới, xem, tìm kiếm và tải xuống.
- Sửa, gửi, rút lại, xóa hoặc lưu trữ.
- Duyệt, từ chối, yêu cầu bổ sung hoặc chuyển tiếp.
- Cấu hình, quản lý tài khoản và phân quyền.
- Xuất báo cáo, xem lịch sử và truy cập dữ liệu nhạy cảm.

Sau đó xác định tài nguyên mà hành động tác động tới: hồ sơ của chính người dùng, hồ sơ của nhóm trực tiếp, dữ liệu của đơn vị, dữ liệu toàn tổ chức hoặc cấu hình toàn hệ thống. Quyền xem danh sách không mặc nhiên đồng nghĩa với quyền xem chi tiết, tải tệp đính kèm hay xuất dữ liệu hàng loạt. Tương tự, quyền sửa một hồ sơ đang ở trạng thái nháp không đồng nghĩa với quyền sửa hồ sơ đã duyệt.

### 3.2. Lập ma trận vai trò và quyền

Ma trận quyền giúp stakeholder phát hiện quyền thiếu, quyền thừa và các vai trò có phạm vi chồng lấn. Ví dụ minh họa dưới đây giả định hệ thống quản lý đề nghị chi phí:

| Vai trò | Tạo đề nghị | Xem hồ sơ | Duyệt | Xử lý thanh toán | Xem nhật ký |
|---|---|---|---|---|---|
| Nhân viên | Hồ sơ của mình | Hồ sơ của mình | Không | Không | Lịch sử của mình |
| Quản lý | Có thể tạo hồ sơ của mình | Hồ sơ thuộc phạm vi nhóm | Hồ sơ đủ điều kiện thuộc nhóm | Không | Hồ sơ thuộc phạm vi nhóm |
| Kế toán | Theo quy trình được giao | Hồ sơ cần xử lý | Không | Hồ sơ đã được duyệt | Hồ sơ tài chính được phép xem |
| Kiểm toán viên | Không | Phạm vi được kiểm toán | Không | Không | Nhật ký trong phạm vi được cấp |
| Quản trị hệ thống | Theo chính sách được phê duyệt | Theo quyền quản trị được cấp | Không mặc nhiên có | Không mặc nhiên có | Nhật ký quản trị |

Đây là ví dụ để minh họa cách phân tích, không phải chính sách mặc định cho mọi sản phẩm. Quyền thực tế phải được chủ sở hữu nghiệp vụ và người chịu trách nhiệm bảo mật xác nhận. Đặc biệt, không nên suy ra rằng quản trị viên kỹ thuật luôn được xem dữ liệu nghiệp vụ hoặc tự duyệt giao dịch.

### 3.3. Kiểm tra phạm vi và điều kiện của quyền

Một role có thể chỉ được thao tác trên dữ liệu thuộc một phạm vi nhất định. Các phạm vi thường gặp gồm:

- **Sở hữu cá nhân:** người dùng chỉ xem hoặc sửa tài nguyên do mình tạo.
- **Nhóm hoặc đơn vị:** quản lý xem dữ liệu của nhân viên thuộc nhóm hoặc đơn vị được giao.
- **Tổ chức:** một số vai trò nghiệp vụ có quyền trên toàn tổ chức.
- **Phạm vi được ủy quyền:** người thay thế chỉ có quyền trong thời hạn, phạm vi và loại hành động được giao.
- **Phạm vi theo nhiệm vụ:** người dùng chỉ truy cập hồ sơ được phân công xử lý.

Quyền còn có thể phụ thuộc trạng thái. Chẳng hạn, người tạo được sửa hồ sơ khi còn là bản nháp, nhưng sau khi gửi thì phải rút hồ sơ hoặc yêu cầu bổ sung theo quy trình. Người duyệt chỉ được duyệt hồ sơ đã gửi và đủ điều kiện. Hãy ghi rõ điều kiện này trong yêu cầu, vì một ma trận role-action đơn giản không thể diễn đạt hết các quy tắc theo trạng thái và dữ liệu.

### 3.4. Xem xét mô hình phân quyền

Trong mô hình RBAC (Role-Based Access Control), quyền được gắn với vai trò và tài khoản nhận vai trò. Mô hình này phù hợp khi quyền chủ yếu phụ thuộc chức năng công việc. Trong mô hình ABAC (Attribute-Based Access Control), quyết định truy cập còn xét thuộc tính của người dùng, tài nguyên và môi trường, chẳng hạn đơn vị, mức độ nhạy cảm, trạng thái hồ sơ hoặc thời điểm. Nhiều hệ thống kết hợp hai cách: role xác định quyền nền, còn thuộc tính và quy tắc nghiệp vụ giới hạn phạm vi thực tế.

Khi phân tích, cần xác định hệ thống đang dựa trên những thuộc tính nào, nguồn dữ liệu của thuộc tính đó, thời điểm cập nhật và cách xử lý khi thuộc tính thiếu hoặc cũ. Ví dụ, quyền quản lý phụ thuộc quan hệ báo cáo trực tiếp; nếu sơ đồ tổ chức vừa thay đổi nhưng cache chưa cập nhật, hệ thống phải có hành vi được quy định rõ. Đây là điều kiện quan trọng để thiết kế test phân quyền có giá trị.

## 4. Xác định ngữ cảnh vận hành

Ngữ cảnh vận hành là tập điều kiện bao quanh một lần sử dụng hệ thống. Không phải mọi điều kiện đều ảnh hưởng đến mọi chức năng, vì vậy hãy chọn những yếu tố có khả năng làm thay đổi hành vi, quyền truy cập, dữ liệu hoặc trải nghiệm.

| Nhóm ngữ cảnh | Câu hỏi cần làm rõ | Ví dụ yếu tố kiểm thử |
|---|---|---|
| Tổ chức và nghiệp vụ | Người dùng thuộc đơn vị nào? Đang xử lý loại hồ sơ nào? | Công ty con, chi nhánh, nhóm, loại hợp đồng |
| Người dùng và phiên | Tài khoản ở trạng thái nào? Đăng nhập bằng cách nào? | Hoạt động, khóa, hết hạn mật khẩu, MFA, phiên hết hạn |
| Dữ liệu và quy trình | Tài nguyên đang ở trạng thái nào? Ai sở hữu hoặc được giao xử lý? | Nháp, đã gửi, chờ duyệt, bị từ chối, đã hoàn tất |
| Thiết bị và giao diện | Người dùng thao tác trên thiết bị hoặc kênh nào? | Máy tính, điện thoại, trình duyệt, ứng dụng di động |
| Kết nối và tích hợp | Hệ thống phụ thuộc dịch vụ nào? Mạng có ổn định không? | Mất mạng, timeout, callback chậm, dịch vụ không khả dụng |
| Thời gian và địa phương | Quy tắc thời gian, ngôn ngữ và định dạng nào áp dụng? | Múi giờ, thời hạn, ngày nghỉ, định dạng số và tiền tệ |
| Vị trí và môi trường | Có giới hạn theo địa điểm hoặc môi trường không? | Mạng nội bộ, vùng được phép, môi trường thử nghiệm hoặc sản xuất |
| Hỗ trợ tiếp cận | Người dùng có phương thức tương tác hoặc hỗ trợ nào? | Bàn phím, trình đọc màn hình, phóng to, tương phản |

Hãy phân biệt điều kiện bắt buộc với yếu tố chỉ ảnh hưởng cách trình bày. Ví dụ, ngôn ngữ giao diện có thể làm thay đổi nhãn và thông báo, còn múi giờ có thể làm thay đổi ngày hết hạn của một hồ sơ. Một yếu tố chỉ cần trở thành chiều kiểm thử riêng khi có yêu cầu hoặc rủi ro cho thấy nó có thể làm thay đổi kết quả.

### 4.1. Ngữ cảnh tổ chức và dữ liệu

Trong hệ thống nhiều đơn vị hoặc nhiều khách hàng (multi-tenant), cần xác định ranh giới dữ liệu. Người dùng thuộc tenant A không được nhìn thấy dữ liệu tenant B chỉ vì biết mã hồ sơ hoặc gọi trực tiếp API. Cần kiểm tra cả giao diện, API, chức năng tìm kiếm, báo cáo, tệp đính kèm và các tác vụ nền. Nếu có chia sẻ dữ liệu xuyên đơn vị, hãy ghi rõ loại dữ liệu, người cấp quyền, thời hạn và cách thu hồi.

Ngữ cảnh dữ liệu cũng bao gồm nguồn gốc, độ đầy đủ, độ mới và mức độ nhạy cảm. Một người có quyền xem hồ sơ có thể không có quyền xem một trường dữ liệu nhạy cảm hoặc tải tệp đính kèm. Khi dữ liệu thiếu hoặc không nhất quán, hệ thống cần có cách phản hồi đã được quy định; không nên tự giả định rằng dữ liệu thiếu đồng nghĩa với giá trị mặc định.

### 4.2. Ngữ cảnh phiên và thiết bị

Xác định cách hệ thống xử lý phiên đăng nhập, thiết bị dùng chung, đăng xuất, hết hạn phiên và xác thực bổ sung. Ví dụ, người dùng mở hồ sơ trên máy tính dùng chung rồi rời đi; người tiếp theo không được tiếp tục truy cập dữ liệu của phiên trước. Khi phiên hết hạn giữa lúc gửi biểu mẫu, hệ thống cần quy định dữ liệu đã nhập được giữ hay phải đăng nhập lại, và thao tác có được gửi lặp hay không.

Trên thiết bị di động, kích thước màn hình, khả năng kết nối và cách nhập liệu có thể ảnh hưởng đến việc hoàn thành tác vụ. Các yêu cầu tiếp cận cũng cần được xét theo nhiệm vụ: người dùng có thể thao tác bằng bàn phím, dùng trình đọc màn hình hoặc cần thông báo lỗi dễ nhận biết. Không nên coi khả năng mở trang là bằng chứng rằng toàn bộ quy trình có thể hoàn thành.

### 4.3. Ngữ cảnh thời gian và tích hợp

Thời hạn nghiệp vụ cần xác định múi giờ, thời điểm bắt đầu và kết thúc, quy tắc ngày nghỉ và cách xử lý khi thao tác xảy ra đúng ranh giới. Ví dụ, hồ sơ đến hạn vào cuối ngày theo múi giờ của chi nhánh cần được xử lý nhất quán khi người dùng truy cập từ múi giờ khác.

Với tích hợp, cần làm rõ hệ thống nào là nguồn dữ liệu chính, cách xử lý timeout, phản hồi lỗi, sự kiện đến trễ hoặc lặp, và cách đồng bộ khi kết nối phục hồi. Nếu một thao tác có thể được gửi lại, phải xác định cơ chế chống thực hiện trùng hoặc quy tắc xử lý idempotency. Những điều kiện này thường tạo ra các test case quan trọng cho quy trình nhiều bước.

## 5. Thu thập và xác nhận thông tin

Không nên chỉ dựa vào một tài liệu đặc tả. Hãy kết hợp nhiều nguồn để tìm cả quy định chính thức lẫn cách vận hành thực tế:

1. **Tài liệu sản phẩm và quy trình:** yêu cầu, user story, sơ đồ quy trình, chính sách quyền, biểu mẫu, SLA và quy định lưu trữ.
2. **Trao đổi với stakeholder:** hỏi chủ sở hữu nghiệp vụ về mục tiêu, ngoại lệ, ranh giới trách nhiệm và hậu quả khi xử lý sai.
3. **Phỏng vấn và quan sát người dùng:** theo dõi tác vụ thực tế, dữ liệu họ cần, bước ngoài hệ thống và cách họ xử lý trường hợp bất thường.
4. **Trao đổi với nhóm kỹ thuật và vận hành:** xác định cơ chế xác thực, phân quyền, nguồn thuộc tính, tích hợp, giám sát và giới hạn môi trường.
5. **Kiểm tra dữ liệu và hệ thống hiện có:** xem cấu trúc tài khoản, cấu hình role, log và mẫu dữ liệu đã được phép sử dụng; bảo vệ dữ liệu cá nhân và dữ liệu nhạy cảm khi thu thập.
6. **Xác nhận bằng tình huống cụ thể:** trình bày lại luồng bình thường, luồng ngoại lệ và trường hợp quyền bị từ chối để stakeholder xác nhận kết quả mong muốn.

Khi có mâu thuẫn giữa các nguồn, ghi lại nội dung chưa thống nhất, người có thẩm quyền quyết định và thời điểm cần xác nhận. Không tự chọn một cách diễn giải rồi chuyển thành expected result. Một test case dựa trên quy tắc chưa được phê duyệt có thể tạo ra kết quả sai dù bước thực hiện được viết rất chi tiết.

## 6. Chuyển mô hình người dùng và ngữ cảnh thành test case

Sau khi có danh sách actor, role, quyền, phạm vi và điều kiện vận hành, hãy kết hợp chúng với hành động và trạng thái nghiệp vụ. Mỗi test nên tập trung vào một quy tắc có thể quan sát được. Với kiểm thử phân quyền, cần có cả trường hợp được phép và bị từ chối; với kiểm thử ngữ cảnh, cần thay đổi một yếu tố có chủ đích để xác nhận nó có ảnh hưởng đúng như yêu cầu.

### 6.1. Mẫu mô tả test case

| Trường | Nội dung cần ghi |
|---|---|
| Test ID | Mã duy nhất để tham chiếu |
| Yêu cầu / quy tắc | Mã yêu cầu, chính sách hoặc rủi ro được kiểm tra |
| Actor và persona | Ai thực hiện và mục tiêu công việc của họ |
| Tài khoản và role | Vai trò, trạng thái tài khoản và quyền liên quan |
| Tài nguyên và phạm vi | Dữ liệu nào được thao tác, ai sở hữu, thuộc đơn vị nào |
| Ngữ cảnh | Thiết bị, phiên, thời gian, vị trí, kết nối hoặc điều kiện khác liên quan |
| Tiền điều kiện | Trạng thái dữ liệu, quan hệ tổ chức, cấu hình và dữ liệu chuẩn bị |
| Bước thực hiện | Hành động hoặc yêu cầu API cần thực hiện |
| Kết quả kỳ vọng | Kết quả nghiệp vụ, quyền truy cập, dữ liệu trả về và thông báo |
| Bằng chứng | Nhật ký, trạng thái, phản hồi API hoặc dấu vết cần kiểm tra |

Không cần điền mọi chiều ngữ cảnh vào mọi test. Chỉ ghi các yếu tố có liên quan và đặt giá trị cụ thể để người khác có thể chạy lại. Tránh mô tả như “quản lý đăng nhập và duyệt hồ sơ” nếu chưa nêu rõ quản lý nào, hồ sơ của ai, trạng thái nào và điều kiện duyệt nào.

### 6.2. Ví dụ test cho cổng quản lý chi phí

Giả sử chính sách minh họa quy định: nhân viên chỉ xem hồ sơ của mình; quản lý chỉ xem và duyệt hồ sơ của nhân viên thuộc nhóm trực tiếp; người tạo không được tự duyệt hồ sơ của mình; kế toán chỉ xử lý hồ sơ đã được duyệt; kiểm toán viên chỉ đọc dữ liệu và nhật ký trong phạm vi được giao. Các quy tắc này là giả định của ví dụ, cần thay bằng chính sách đã được tổ chức xác nhận khi áp dụng thực tế.

| Test ID | Actor / role | Ngữ cảnh và thao tác | Kết quả kỳ vọng |
|---|---|---|---|
| CTX-01 | Nhân viên A | Đăng nhập bình thường và mở hồ sơ do A tạo | Xem được hồ sơ thuộc quyền của A |
| CTX-02 | Nhân viên A | Thay mã hồ sơ trên URL hoặc gọi API để đọc hồ sơ của B | Bị từ chối; không trả nội dung hoặc tệp của B |
| CTX-03 | Quản lý M | Mở hồ sơ đã gửi của nhân viên thuộc nhóm trực tiếp | Xem được hồ sơ trong phạm vi quản lý |
| CTX-04 | Quản lý M | Mở hồ sơ của nhân viên thuộc nhóm khác | Bị từ chối hoặc không tìm thấy theo chính sách; không tiết lộ dữ liệu ngoài phạm vi |
| CTX-05 | Quản lý M | Thử duyệt hồ sơ do chính M tạo | Không thể tự duyệt nếu chính sách tách biệt người tạo và người duyệt |
| CTX-06 | Kế toán K | Thử xử lý một hồ sơ còn ở trạng thái nháp hoặc đang chờ duyệt | Không được xử lý thanh toán trước khi hồ sơ đủ điều kiện |
| CTX-07 | Kiểm toán viên V | Mở nhật ký của hồ sơ thuộc phạm vi được giao và thử sửa nội dung | Xem được nhật ký; không thể sửa hoặc xóa dữ liệu |
| CTX-08 | Nhân viên A | Phiên đăng nhập hết hạn trước khi gửi hồ sơ | Hệ thống yêu cầu xác thực lại và xử lý dữ liệu đã nhập theo chính sách phiên đã xác nhận |
| CTX-09 | Nhân viên A | Truy cập bằng thiết bị di động và hoàn thành biểu mẫu có trường bắt buộc | Có thể hoàn thành tác vụ; dữ liệu và kiểm tra hợp lệ nhất quán với kênh khác |
| CTX-10 | Quản lý M | Quan hệ quản lý của nhân viên vừa thay đổi; M thử mở hồ sơ sau khi cập nhật có hiệu lực | Quyền phản ánh quan hệ tổ chức mới theo thời gian cập nhật được quy định |

Các test trên bao phủ nhiều chiều khác nhau: quyền sở hữu, ranh giới nhóm, tách biệt nhiệm vụ, trạng thái quy trình, chế độ chỉ đọc, phiên đăng nhập, thiết bị và dữ liệu tổ chức. Khi triển khai, mỗi test cần có dữ liệu chuẩn bị và expected result chính xác. Ví dụ, CTX-10 cần ghi rõ thời điểm thay đổi quan hệ có hiệu lực và thời gian đồng bộ tối đa; nếu không, người kiểm thử không thể kết luận một độ trễ cụ thể là lỗi hay hành vi được chấp nhận.

## 7. Ưu tiên kiểm thử theo rủi ro

Không phải mọi role và mọi ngữ cảnh đều cần cùng mức độ kiểm thử. Ưu tiên các tình huống mà lỗi có thể làm lộ dữ liệu, cho phép thao tác trái phép, gây thiệt hại tài chính, phá vỡ quy trình phê duyệt hoặc ngăn người dùng hoàn thành công việc quan trọng.

Một cách đánh giá thực tế là xem xét:

- **Tác động:** hậu quả nếu người dùng sai vai trò truy cập hoặc sửa dữ liệu.
- **Khả năng xảy ra:** mức độ phổ biến của tình huống, tần suất thao tác và độ phức tạp của quy tắc.
- **Phạm vi ảnh hưởng:** một người dùng, một đơn vị hay toàn bộ khách hàng.
- **Khả năng phát hiện:** lỗi có được nhận biết ngay hay có thể tồn tại âm thầm trong dữ liệu và báo cáo.
- **Mức độ thay đổi:** role mới, tái cấu trúc tổ chức, thay đổi chính sách hoặc tích hợp mới.

Các tình huống thường có ưu tiên cao gồm truy cập chéo tenant, xem dữ liệu của người khác, tự phê duyệt, leo thang đặc quyền, dùng quyền sau khi bị thu hồi, truy cập qua API khi giao diện đã ẩn chức năng, và xử lý trùng khi tích hợp gửi lại sự kiện. Những tình huống về khả năng tiếp cận, thiết bị di động hoặc ngôn ngữ cũng cần ưu tiên cao nếu chúng là kênh chính của một nhóm người dùng hoặc có yêu cầu bắt buộc.

Khi nguồn lực hạn chế, hãy ghi rõ phần đã kiểm thử, phần chưa kiểm thử, lý do ưu tiên và rủi ro còn lại. Không dùng tỷ lệ số lượng test để thay thế đánh giá mức độ bao phủ quyền và ngữ cảnh quan trọng.

## 8. Những sai sót thường gặp khi phân tích

| Sai sót | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi chức danh là role | Bỏ sót người có nhiều vai trò hoặc cùng chức danh nhưng phạm vi khác nhau | Mô hình hóa quyền và phạm vi được cấp thực tế |
| Chỉ kiểm tra quyền trên giao diện | API hoặc chức năng xuất dữ liệu vẫn có thể truy cập trái phép | Kiểm tra cùng quy tắc trên mọi điểm truy cập |
| Chỉ kiểm tra trường hợp được phép | Không phát hiện truy cập vượt phạm vi hoặc leo thang đặc quyền | Bổ sung test từ chối và kiểm tra ranh giới dữ liệu |
| Bỏ qua trạng thái hồ sơ | Người dùng thực hiện hành động sai thời điểm | Kết hợp role, trạng thái và điều kiện nghiệp vụ |
| Dùng một tài khoản đại diện cho tất cả | Không phát hiện khác biệt về đơn vị, sở hữu hoặc quan hệ quản lý | Chuẩn bị dữ liệu nhiều người dùng và nhiều phạm vi |
| Không xét thay đổi quyền | Tài khoản tiếp tục dùng quyền cũ sau khi chuyển nhóm hoặc bị thu hồi | Kiểm tra thời điểm hiệu lực, cache, phiên và đồng bộ |
| Gộp mọi điều kiện môi trường vào một test | Khó xác định nguyên nhân khi test thất bại | Thay đổi từng yếu tố có chủ đích, sau đó kiểm tra tương tác rủi ro |
| Tự suy diễn expected result | Test không phản ánh chính sách được phê duyệt | Ghi giả định và xác nhận với chủ sở hữu nghiệp vụ |

## 9. Quy trình thực hiện và kiểm tra tính đầy đủ

Có thể áp dụng quy trình sau trong một buổi phân tích yêu cầu hoặc khi bổ sung một chức năng mới:

1. **Xác định phạm vi chức năng:** liệt kê các luồng, tài nguyên và hệ thống bên ngoài liên quan.
2. **Lập danh sách stakeholder và actor:** ghi mục tiêu, nhiệm vụ, mức độ ảnh hưởng và kênh tương tác.
3. **Nhóm người dùng theo mục tiêu:** phân biệt persona với role, ghi các nhu cầu và khó khăn có ý nghĩa với chức năng.
4. **Xây dựng ma trận quyền:** ánh xạ role với hành động, tài nguyên, phạm vi sở hữu và trạng thái được phép.
5. **Mô tả ngữ cảnh:** chọn thuộc tính tổ chức, dữ liệu, phiên, thiết bị, thời gian, vị trí và tích hợp có thể ảnh hưởng đến kết quả.
6. **Xác nhận quy tắc và ngoại lệ:** giải quyết mâu thuẫn, ghi giả định, chủ sở hữu quyết định và thời điểm hiệu lực.
7. **Tạo tình huống kiểm thử:** kết hợp actor, role, tài nguyên, hành động, trạng thái và context; có cả luồng hợp lệ, bị từ chối và ngoại lệ.
8. **Đánh giá rủi ro và truy vết:** liên kết test với yêu cầu, chính sách hoặc rủi ro; xác định phần chưa bao phủ.

Trước khi chuyển sang thiết kế chi tiết, hãy kiểm tra các câu hỏi sau:

- Đã xác định ai trực tiếp sử dụng hệ thống và hệ thống bên ngoài nào tương tác chưa?
- Mục tiêu và nhiệm vụ chính của từng nhóm người dùng đã rõ chưa?
- Đã phân biệt stakeholder, persona, actor và role chưa?
- Mỗi role có hành động, tài nguyên và phạm vi quyền cụ thể chưa?
- Đã xem xét quyền bị từ chối, quyền bị thu hồi và thay đổi quan hệ tổ chức chưa?
- Đã xác định các trạng thái dữ liệu và điều kiện nghiệp vụ ảnh hưởng đến quyền chưa?
- Các ngữ cảnh thiết bị, phiên, thời gian, vị trí và tích hợp nào thực sự ảnh hưởng đến chức năng đã được ghi lại chưa?
- Expected result có được xác nhận bởi người có thẩm quyền và có thể quan sát được không?
- Test có liên kết với yêu cầu và mức độ rủi ro, đồng thời ghi nhận khoảng trống bao phủ không?

## 10. Kết luận

Phân tích đối tượng sử dụng, vai trò và ngữ cảnh vận hành tạo nền tảng để thiết kế test case đúng với cách hệ thống được dùng trong thực tế. Persona cho biết người dùng cần hoàn thành công việc gì; actor xác định ai hoặc hệ thống nào tương tác; role và phạm vi quyền xác định hành động nào được phép; context xác định những điều kiện làm thay đổi quyết định hoặc kết quả. Khi các yếu tố này được mô tả rõ, nhóm kiểm thử có thể tạo tình huống có đầu vào, tiền điều kiện, kết quả kỳ vọng và khả năng truy vết.

Một mô hình tốt không cần liệt kê mọi chi tiết về mọi người dùng. Nó cần xác định đúng các khác biệt có ý nghĩa đối với nghiệp vụ, quyền truy cập và rủi ro. Hãy xác nhận quy tắc với stakeholder, kiểm tra cả đường đi được phép lẫn đường đi bị từ chối, và cập nhật mô hình khi tổ chức, chính sách hoặc môi trường vận hành thay đổi.
