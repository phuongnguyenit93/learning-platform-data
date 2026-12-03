# Data retention

## Mục tiêu bài học

Sau bài học, người học có thể:

- Giải thích data retention (lưu giữ dữ liệu), mục đích và rủi ro khi lưu quá lâu hoặc xóa quá sớm.
- Xác định dữ liệu, chủ sở hữu, mục đích sử dụng, nơi lưu trữ và sự kiện bắt đầu tính thời hạn lưu giữ.
- Xây dựng lịch lưu giữ dữ liệu dựa trên nghĩa vụ, nhu cầu nghiệp vụ, rủi ro và yêu cầu hợp đồng.
- Phân biệt lưu trữ phục vụ vận hành, lưu trữ hồ sơ, sao lưu, lưu giữ pháp lý và xóa dữ liệu.
- Thiết kế kiểm soát truy cập, bảo vệ, rà soát, tiêu hủy và xác minh dữ liệu hết thời hạn.
- Quản lý ngoại lệ, legal hold, nhà cung cấp và bằng chứng chứng minh việc lưu giữ/xóa dữ liệu.

## 1. Data retention là gì?

**Data retention (lưu giữ dữ liệu) là việc xác định dữ liệu nào cần được giữ, vì mục đích gì, trong bao lâu, ở đâu, ai được truy cập và khi nào phải xóa hoặc chuyển sang trạng thái lưu trữ phù hợp.** Đây là một phần của quản trị dữ liệu và quản trị rủi ro an toàn thông tin, gắn với toàn bộ vòng đời dữ liệu từ khi tạo/thu thập đến khi sử dụng, lưu trữ, lưu giữ dài hạn và tiêu hủy.

Tổ chức cần lưu dữ liệu đủ lâu để thực hiện hoạt động, đáp ứng nghĩa vụ pháp lý và hợp đồng, xử lý tranh chấp, kiểm toán, điều tra sự cố hoặc bảo vệ quyền lợi hợp pháp. Tuy nhiên, lưu giữ không giới hạn làm tăng lượng dữ liệu có thể bị truy cập trái phép, rò rỉ, sử dụng sai mục đích, phát sinh chi phí và nghĩa vụ quản lý. Xóa quá sớm có thể làm mất hồ sơ cần thiết, cản trở điều tra, vi phạm nghĩa vụ lưu trữ hoặc khiến tổ chức không thể chứng minh quyết định đã thực hiện.

Ví dụ, một nền tảng thương mại điện tử có dữ liệu đơn hàng, thông tin liên hệ, nhật ký truy cập, hồ sơ hỗ trợ khách hàng và bản sao lưu. Mỗi loại có mục đích, thời hạn và yêu cầu khác nhau. Hồ sơ giao dịch có thể cần lưu theo nghĩa vụ kế toán hoặc hợp đồng; dữ liệu liên hệ dùng cho hỗ trợ có thể không cần giữ sau khi mục đích kết thúc; nhật ký bảo mật cần thời gian đủ để phát hiện và điều tra hành vi bất thường; bản sao lưu cần có chu kỳ luân chuyển riêng.

Data retention không đơn thuần là đặt một con số năm cho toàn bộ dữ liệu. Tổ chức cần xác định cơ sở lưu giữ, phạm vi, điểm bắt đầu tính thời hạn, điều kiện gia hạn, cơ chế tạm dừng xóa và bằng chứng chứng minh dữ liệu được xử lý đúng lịch.

## 2. Mục đích và rủi ro của việc lưu giữ dữ liệu

### Mục đích hợp lệ

Các lý do lưu giữ thường gồm:

- **Hoạt động nghiệp vụ:** hỗ trợ giao dịch, chăm sóc khách hàng, vận hành dịch vụ và quản lý quan hệ.
- **Nghĩa vụ pháp lý/quy định:** duy trì hồ sơ theo thời hạn và điều kiện được quy định cho loại dữ liệu hoặc hoạt động cụ thể.
- **Hợp đồng và cam kết:** đáp ứng điều khoản với khách hàng, đối tác, nhà cung cấp hoặc điều kiện dịch vụ.
- **Kế toán, tài chính và kiểm toán:** chứng minh giao dịch, quyết định, phê duyệt và kết quả kiểm soát.
- **An toàn thông tin:** phát hiện, điều tra, truy vết và phản ứng trước sự cố.
- **Tranh chấp và điều tra:** bảo toàn hồ sơ có liên quan khi phát sinh khiếu nại, yêu cầu pháp lý hoặc legal hold.
- **Lưu trữ lịch sử:** bảo tồn hồ sơ có giá trị lâu dài theo chính sách lưu trữ được phê duyệt.

Mỗi mục đích cần được xác định cụ thể. Cụm từ “có thể hữu ích trong tương lai” không phải là cơ sở đủ rõ để lưu mọi dữ liệu vô thời hạn.

### Rủi ro khi lưu quá lâu

- Tăng lượng dữ liệu bị ảnh hưởng nếu xảy ra truy cập trái phép hoặc sự cố.
- Tạo thêm dữ liệu cho tài khoản nội bộ, nhà thầu hoặc nhà cung cấp có thể truy cập.
- Tăng chi phí lưu trữ, sao lưu, tìm kiếm, bảo vệ và đáp ứng yêu cầu của cá nhân.
- Tăng nguy cơ dữ liệu cũ, không chính xác hoặc ngoài mục đích tiếp tục được sử dụng.
- Làm phức tạp việc xác định dữ liệu cần cung cấp, bảo toàn hoặc xóa khi có yêu cầu.
- Tăng phạm vi ảnh hưởng và chi phí điều tra khi xảy ra sự cố.

### Rủi ro khi xóa quá sớm

- Không đáp ứng thời hạn lưu giữ bắt buộc hoặc nghĩa vụ hợp đồng.
- Mất hồ sơ cần cho kiểm toán, đối soát, tranh chấp hoặc điều tra.
- Không thể tái dựng hoạt động hoặc chứng minh việc kiểm soát đã được thực hiện.
- Làm gián đoạn dịch vụ hoặc quy trình cần dữ liệu lịch sử.
- Xóa dữ liệu đang thuộc diện legal hold hoặc yêu cầu bảo toàn bằng chứng.

Mục tiêu là lưu giữ có kiểm soát và có thời hạn, đồng thời bảo đảm dữ liệu được xóa hoặc ẩn danh khi không còn cơ sở hợp lệ để tiếp tục giữ.

## 3. Phân biệt các khái niệm liên quan

Một số hoạt động có thể dùng chung hạ tầng lưu trữ nhưng có mục tiêu và thời hạn khác nhau.

| Khái niệm | Mục đích | Đặc điểm cần lưu ý |
|---|---|---|
| Data retention | Giữ dữ liệu trong thời hạn có cơ sở và kiểm soát. | Gắn với mục đích, loại dữ liệu, sự kiện bắt đầu và ngày hết hạn. |
| Archiving (lưu trữ hồ sơ) | Bảo tồn hồ sơ ít được truy cập nhưng cần giữ lâu dài hoặc phục vụ tra cứu. | Cần kiểm soát tính toàn vẹn, khả năng đọc, quyền truy cập và thời hạn. |
| Backup (sao lưu) | Hỗ trợ khôi phục dữ liệu khi mất, hỏng hoặc bị mã hóa. | Có lịch sao lưu, chu kỳ luân chuyển, kiểm thử phục hồi và quy tắc hết hạn bản sao. |
| Legal hold (tạm dừng tiêu hủy vì pháp lý) | Bảo toàn dữ liệu liên quan đến tranh chấp, điều tra hoặc yêu cầu có thẩm quyền. | Tạm dừng quy trình xóa trong phạm vi xác định cho đến khi được giải tỏa hợp lệ. |
| Deletion/disposal (xóa/tiêu hủy) | Loại bỏ dữ liệu khi hết mục đích hoặc thời hạn và không còn yêu cầu giữ. | Cần chọn phương pháp phù hợp với phương tiện, bản sao và khả năng xác minh. |
| Anonymization (ẩn danh) | Biến đổi dữ liệu để cá nhân không còn có thể được nhận diện theo tiêu chí áp dụng. | Cần đánh giá khả năng tái nhận diện và dữ liệu phụ trợ; loại bỏ tên đơn thuần chưa chắc là ẩn danh. |

Backup không phải là archive. Bản sao lưu thường được luân chuyển để phục hồi trong một khoảng thời gian; archive thường được tổ chức để bảo tồn hồ sơ và truy xuất có kiểm soát. Một bản sao lưu không nên được dùng làm lý do giữ mọi dữ liệu đã hết mục đích vô thời hạn.

## 4. Xây dựng chính sách và lịch lưu giữ dữ liệu

Chính sách lưu giữ dữ liệu (data retention policy) xác định nguyên tắc, vai trò, yêu cầu và cách quản lý. Lịch lưu giữ (retention schedule) cụ thể hóa các nguyên tắc theo từng nhóm hồ sơ hoặc loại dữ liệu.

### Nội dung chính sách

Chính sách nên nêu:

- Mục đích và phạm vi áp dụng.
- Nguyên tắc tối thiểu hóa dữ liệu và giới hạn lưu giữ.
- Cách phân loại dữ liệu và xác định chủ sở hữu.
- Cơ sở xác định thời hạn: pháp lý, quy định, hợp đồng, nghiệp vụ và nhu cầu an toàn thông tin.
- Trách nhiệm phê duyệt lịch lưu giữ và ngoại lệ.
- Yêu cầu bảo vệ dữ liệu trong thời gian lưu giữ.
- Quy trình rà soát, lưu trữ, xóa, tiêu hủy và xác minh.
- Cơ chế legal hold và giải tỏa legal hold.
- Quản lý dữ liệu trong backup, archive, hệ thống thử nghiệm và nhà cung cấp.
- Bằng chứng, giám sát, báo cáo vi phạm và xử lý sai lệch.

### Trường thông tin trong retention schedule

| Trường | Ý nghĩa |
|---|---|
| Record/data category | Nhóm hồ sơ hoặc loại dữ liệu. |
| Description | Mô tả nội dung và phạm vi. |
| Business purpose | Mục đích nghiệp vụ hoặc mục đích xử lý. |
| Source/system | Hệ thống, kho dữ liệu, ứng dụng hoặc nhà cung cấp lưu giữ. |
| Data owner | Người chịu trách nhiệm về mục đích và yêu cầu của dữ liệu. |
| Classification | Mức phân loại và độ nhạy cảm. |
| Retention basis | Cơ sở pháp lý, quy định, hợp đồng, nghiệp vụ hoặc an toàn thông tin. |
| Retention period | Thời hạn lưu giữ đã được xác định và phê duyệt. |
| Trigger/start event | Sự kiện bắt đầu tính thời hạn. |
| End-of-period action | Xóa, ẩn danh, lưu trữ tiếp có căn cứ hoặc rà soát. |
| Legal hold | Cách nhận biết và tạm dừng tiêu hủy. |
| Storage/copies | Vị trí lưu chính, bản sao, archive và nhà cung cấp liên quan. |
| Disposal evidence | Bằng chứng hoàn tất xóa/tiêu hủy. |
| Review owner/date | Người rà soát và ngày cập nhật gần nhất. |

### Ví dụ retention schedule minh họa

| Nhóm dữ liệu | Mục đích | Cơ sở xác định thời hạn | Hành động khi hết hạn |
|---|---|---|---|
| Hồ sơ giao dịch | Đối soát, hỗ trợ và chứng minh giao dịch. | Nghĩa vụ pháp lý/kế toán và hợp đồng áp dụng. | Xóa hoặc lưu trữ theo yêu cầu hồ sơ còn hiệu lực. |
| Hồ sơ hỗ trợ khách hàng | Giải quyết yêu cầu và khiếu nại. | Mục đích hỗ trợ, thời hạn giải quyết và nghĩa vụ liên quan. | Xóa dữ liệu không còn cần thiết; giữ phần hồ sơ tranh chấp theo hold nếu có. |
| Nhật ký truy cập bảo mật | Phát hiện và điều tra hành vi bất thường. | Mức rủi ro, nhu cầu điều tra, yêu cầu và cam kết áp dụng. | Luân chuyển/xóa an toàn sau thời hạn được phê duyệt. |
| Hồ sơ nhân sự | Quản lý quan hệ lao động và nghĩa vụ liên quan. | Quy định áp dụng, hợp đồng và chính sách hồ sơ nhân sự. | Xóa hoặc lưu trữ theo nhóm hồ sơ và cơ sở tương ứng. |
| Bản sao lưu | Khôi phục sau sự cố. | Mục tiêu phục hồi, chu kỳ backup và yêu cầu nghiệp vụ. | Luân chuyển hoặc hết hạn theo chính sách backup; xử lý hold nếu áp dụng. |
| Dữ liệu thử nghiệm | Phát triển, kiểm thử và xác nhận thay đổi. | Nhu cầu kiểm thử và giới hạn sử dụng dữ liệu. | Xóa sau khi hoàn tất; ưu tiên dữ liệu giả lập/ẩn danh. |

Bảng trên không quy định số năm cụ thể. Thời hạn thực tế phải được xác minh theo văn bản hiện hành, ngành, loại hồ sơ, vai trò của tổ chức và điều khoản hợp đồng. Không áp một thời hạn chung cho toàn bộ dữ liệu chỉ vì các dữ liệu cùng nằm trong một hệ thống.

## 5. Xác định thời hạn và sự kiện bắt đầu tính

Thời hạn lưu giữ chỉ có thể vận hành nhất quán khi tổ chức biết bắt đầu tính từ thời điểm nào. Cùng một loại dữ liệu có thể có nhiều sự kiện bắt đầu tùy mục đích và nguồn nghĩa vụ.

Các sự kiện bắt đầu thường gặp:

- Ngày tạo hoặc thu thập dữ liệu.
- Ngày kết thúc giao dịch hoặc hợp đồng.
- Ngày chấm dứt quan hệ khách hàng/nhân viên/nhà cung cấp.
- Ngày đóng hồ sơ hoặc kết thúc vụ việc.
- Ngày phát hành hoặc phê duyệt tài liệu.
- Ngày kết thúc kỳ kế toán hoặc kỳ báo cáo.
- Ngày kết thúc bảo hành, khiếu nại hoặc thời hạn nghĩa vụ được xác định.

Ví dụ, thời hạn lưu hồ sơ hỗ trợ có thể bắt đầu từ ngày đóng yêu cầu; thời hạn lưu hồ sơ hợp đồng có thể bắt đầu từ ngày chấm dứt hoặc ngày hoàn tất nghĩa vụ; thời hạn nhật ký có thể được tính theo ngày tạo. Điểm bắt đầu phải được ghi trong lịch lưu giữ và triển khai nhất quán trong hệ thống.

Khi một hồ sơ có nhiều cơ sở lưu giữ, tổ chức cần phân tích từng nghĩa vụ. Có thể phải giữ một phần dữ liệu lâu hơn phần còn lại. Không nên giữ toàn bộ tập dữ liệu chỉ vì một trường hoặc một tài liệu con có thời hạn dài hơn nếu có thể tách riêng an toàn.

### Chọn thời hạn hợp lý

Quy trình xác định thời hạn có thể gồm:

1. Xác định loại dữ liệu và mục đích cụ thể.
2. Xác định nghĩa vụ pháp lý, quy định, hợp đồng và yêu cầu ngành liên quan.
3. Xác định nhu cầu nghiệp vụ có căn cứ và thời gian cần thiết để đạt mục đích.
4. Đánh giá rủi ro khi giữ và khi xóa dữ liệu.
5. Xác định sự kiện bắt đầu, thời hạn, ngoại lệ và hành động khi hết hạn.
6. Tham vấn pháp chế/tuân thủ, chủ sở hữu dữ liệu và bộ phận vận hành.
7. Phê duyệt, công bố và triển khai lịch lưu giữ.
8. Rà soát khi nguồn nghĩa vụ hoặc mục đích thay đổi.

Nếu có nhiều thời hạn áp dụng, cần ghi rõ căn cứ nào quyết định thời hạn cuối cùng và vì sao. Trường hợp chưa xác định được cơ sở, đánh dấu cần xác minh và giao người phụ trách; không tự đặt một thời hạn tùy ý.

## 6. Phân loại dữ liệu và chủ sở hữu

Lịch lưu giữ chỉ hoạt động khi tổ chức biết dữ liệu nào đang tồn tại và ai chịu trách nhiệm. Cần duy trì kiểm kê dữ liệu (data inventory) hoặc danh mục hồ sơ có liên kết đến hệ thống lưu trữ.

Thông tin nên thu thập:

- Tên nhóm dữ liệu và mô tả.
- Mục đích thu thập, tạo và sử dụng.
- Chủ thể dữ liệu hoặc đối tượng liên quan.
- Mức phân loại, độ nhạy cảm và yêu cầu bảo vệ.
- Hệ thống nguồn, bản sao, vị trí lưu trữ và luồng truyền.
- Người dùng, vai trò và nhà cung cấp có thể truy cập.
- Chủ sở hữu dữ liệu và người vận hành hệ thống.
- Cơ sở, thời hạn lưu giữ và sự kiện bắt đầu.
- Cơ chế xóa, archive, backup và legal hold.

### Vai trò và trách nhiệm

| Vai trò | Trách nhiệm chính |
|---|---|
| Data owner/chủ sở hữu dữ liệu | Xác định mục đích, phân loại, nhu cầu và thời hạn lưu giữ; phê duyệt yêu cầu nghiệp vụ. |
| Data steward/người quản lý dữ liệu | Duy trì mô tả, chất lượng, metadata và thực hiện rà soát theo phân công. |
| IT/system owner | Triển khai cấu hình lưu giữ, quyền truy cập, archive, backup và xóa trong hệ thống. |
| Pháp chế/tuân thủ | Xác định và diễn giải nghĩa vụ, thời hạn, legal hold và điều kiện lưu hồ sơ. |
| An toàn thông tin | Xác định yêu cầu bảo vệ, giám sát, mã hóa, kiểm soát truy cập và bằng chứng. |
| Records management/lưu trữ | Quản lý hồ sơ, phân loại, lịch lưu trữ và tiêu hủy theo quy định. |
| Privacy/data protection | Tư vấn mục đích xử lý, tối thiểu hóa, quyền của cá nhân và yêu cầu xóa/ẩn danh. |
| Procurement/vendor management | Đưa nghĩa vụ lưu giữ, hoàn trả, xóa và bằng chứng vào hợp đồng nhà cung cấp. |
| Người có thẩm quyền | Phê duyệt chính sách, lịch, ngoại lệ và quyết định rủi ro theo thẩm quyền. |

Ở tổ chức nhỏ, một người có thể đảm nhiệm nhiều vai trò. Tuy nhiên, cần xác định ai chịu trách nhiệm cuối cùng và có cơ chế rà soát độc lập cho quyết định nhạy cảm, đặc biệt là ngoại lệ kéo dài hoặc legal hold.

## 7. Kiểm soát dữ liệu trong thời gian lưu giữ

Dữ liệu chưa hết hạn vẫn cần được bảo vệ phù hợp với phân loại và rủi ro. Việc lưu giữ không có nghĩa mọi người đều được quyền truy cập.

Các kiểm soát quan trọng gồm:

- **Phân quyền tối thiểu:** chỉ cấp quyền cho người có nhu cầu nghiệp vụ và rà soát định kỳ.
- **Xác thực phù hợp:** bảo vệ tài khoản, đặc biệt với kho dữ liệu nhạy cảm và tài khoản quản trị.
- **Mã hóa:** bảo vệ dữ liệu khi truyền và khi lưu theo yêu cầu, quản lý khóa và quyền truy cập khóa.
- **Ghi nhật ký:** ghi nhận truy cập, xuất dữ liệu, thay đổi quyền, xóa và thao tác quản trị.
- **Phân tách môi trường:** tránh sao chép dữ liệu thật sang môi trường phát triển/kiểm thử nếu không cần thiết; dùng dữ liệu giả lập hoặc đã ẩn danh khi phù hợp.
- **Bảo vệ tính toàn vẹn:** hạn chế sửa đổi trái phép, dùng kiểm soát phiên bản hoặc cơ chế lưu hồ sơ phù hợp.
- **Giám sát và cảnh báo:** phát hiện truy cập bất thường, tải dữ liệu hàng loạt hoặc hành vi xóa ngoài quy trình.
- **Quản lý bản sao:** xác định bản sao, cache, export, thiết bị đầu cuối và kho lưu trữ bên ngoài.
- **Rà soát định kỳ:** kiểm tra dữ liệu tồn đọng, quyền truy cập và tính cần thiết của việc lưu giữ.

Với hồ sơ cần bảo đảm tính toàn vẹn trong thời gian dài, tổ chức có thể cần metadata, dấu thời gian, kiểm soát phiên bản và cơ chế chứng minh hồ sơ không bị thay đổi trái phép. Cần chọn biện pháp phù hợp với giá trị và yêu cầu của hồ sơ.

## 8. Archive, backup và bản sao dữ liệu

Một trong những khó khăn lớn của data retention là dữ liệu có thể tồn tại ở nhiều vị trí ngoài hệ thống chính. Lịch lưu giữ cần xét cả dữ liệu gốc và bản sao.

### Archive

Archive dùng để bảo tồn hồ sơ ít được truy cập nhưng vẫn cần giữ. Cần xác định định dạng, khả năng đọc lâu dài, quyền truy cập, tính toàn vẹn, metadata, vị trí lưu và thời hạn. Nếu định dạng hoặc nền tảng không còn được hỗ trợ, cần có kế hoạch di chuyển mà vẫn bảo toàn nội dung và lịch sử.

### Backup

Backup phục vụ khôi phục khi xảy ra mất dữ liệu hoặc sự cố. Cần quy định:

- Dữ liệu nào được sao lưu và tần suất.
- Số phiên bản hoặc chu kỳ giữ bản sao.
- Thời hạn luân chuyển và xóa bản sao hết hạn.
- Cơ chế mã hóa, phân quyền và bảo vệ khỏi sửa/xóa trái phép.
- Kiểm thử khôi phục và xác nhận dữ liệu có thể sử dụng.
- Cách xử lý dữ liệu thuộc legal hold hoặc yêu cầu xóa trong khi vẫn tồn tại trong bản sao lưu.

Khi dữ liệu được xóa khỏi hệ thống chính, bản sao lưu có thể còn tồn tại đến khi hết chu kỳ luân chuyển. Chính sách cần mô tả rõ khoảng thời gian này, giới hạn việc khôi phục lại dữ liệu đã xóa và cách xử lý nếu backup được phục hồi. Sau khôi phục, các yêu cầu xóa và hold cần được áp dụng lại theo quy trình.

### Export, cache và bản sao do người dùng tạo

Tệp xuất, bảng tính tải xuống, email đính kèm, cache, bản sao trên thiết bị và dữ liệu trong công cụ cộng tác có thể nằm ngoài hệ thống nguồn. Cần xác định trách nhiệm và kiểm soát để các bản sao không bị bỏ quên sau khi dữ liệu chính đã hết hạn.

## 9. Xóa và tiêu hủy dữ liệu an toàn

Khi hết thời hạn và không còn cơ sở hợp lệ để tiếp tục giữ, dữ liệu cần được xóa, ẩn danh hoặc tiêu hủy theo phương pháp phù hợp. Xóa dữ liệu cần được quản lý như một hoạt động có kiểm soát vì thao tác sai có thể gây mất hồ sơ hoặc làm gián đoạn dịch vụ.

### Điều kiện trước khi xóa

Trước khi thực hiện, cần xác minh:

- Dữ liệu đã hết thời hạn theo lịch được phê duyệt.
- Mục đích lưu giữ đã kết thúc hoặc không còn cần thiết.
- Không có legal hold, yêu cầu điều tra hoặc tranh chấp đang áp dụng.
- Không có nghĩa vụ pháp lý, quy định hoặc hợp đồng yêu cầu tiếp tục giữ.
- Chủ sở hữu dữ liệu và người có thẩm quyền đã phê duyệt theo quy trình.
- Phạm vi dữ liệu, bản sao và hệ thống liên quan đã được xác định.

### Phương pháp xóa/tiêu hủy

Phương pháp phụ thuộc loại phương tiện, kiến trúc và mức nhạy cảm:

- Xóa logic theo chức năng được kiểm soát của ứng dụng hoặc hệ thống lưu trữ.
- Xóa an toàn hoặc làm sạch phương tiện theo quy trình kỹ thuật được phê duyệt.
- Hủy phương tiện vật lý khi cần thiết và phù hợp với phân loại.
- Hủy khóa mã hóa trong mô hình phù hợp khi điều đó làm dữ liệu không thể giải mã, đồng thời đánh giá bản sao khóa và các bản dữ liệu khác.
- Ẩn danh hoặc tổng hợp dữ liệu nếu mục đích còn lại có thể đạt được mà không cần giữ dữ liệu nhận diện.

Không phải thao tác “delete” trong giao diện người dùng luôn loại bỏ mọi bản sao. Dữ liệu có thể còn trong thùng rác, phiên bản cũ, snapshot, backup, cache, log, thiết bị hoặc nhà thầu phụ. Quy trình phải chỉ rõ phạm vi và cách xử lý các bản sao đó.

### Xác minh và ghi nhận

Sau khi xóa, cần có bằng chứng phù hợp như nhật ký tác vụ, báo cáo hệ thống, xác nhận của nhà cung cấp, biên bản tiêu hủy phương tiện hoặc kết quả kiểm tra mẫu. Bằng chứng nên thể hiện:

- Dữ liệu và phạm vi đã xử lý.
- Hệ thống/vị trí và bản sao liên quan.
- Phương pháp và thời điểm thực hiện.
- Người thực hiện và người xác nhận.
- Kết quả, ngoại lệ và phần chưa thể xóa ngay.
- Mã yêu cầu hoặc căn cứ theo lịch lưu giữ.

Không lưu lại nội dung nhạy cảm đã xóa trong chính biên bản tiêu hủy. Chỉ giữ metadata cần thiết để chứng minh hoạt động đã diễn ra.

## 10. Legal hold và tạm dừng tiêu hủy

Legal hold là yêu cầu tạm dừng xóa hoặc thay đổi dữ liệu có liên quan đến tranh chấp, điều tra, kiểm toán đặc biệt hoặc yêu cầu có thẩm quyền. Mục tiêu là bảo toàn thông tin có thể cần cho việc xem xét và chứng minh sau này.

### Kích hoạt legal hold

Legal hold có thể được kích hoạt khi tổ chức nhận được thông báo tranh chấp, yêu cầu bảo toàn hồ sơ, điều tra nội bộ, yêu cầu từ cơ quan có thẩm quyền hoặc chỉ đạo của bộ phận pháp chế theo quy trình.

Thông báo hold cần xác định:

- Vụ việc/mã tham chiếu và người có thẩm quyền ban hành.
- Chủ đề, cá nhân, hệ thống, khoảng thời gian và loại dữ liệu liên quan.
- Người sở hữu dữ liệu, hệ thống và nhà cung cấp cần phối hợp.
- Phạm vi tạm dừng xóa, sửa hoặc luân chuyển dữ liệu.
- Thời điểm bắt đầu, cách xác nhận và cơ chế theo dõi.
- Cách bảo toàn tính toàn vẹn và giới hạn quyền truy cập.

### Thực hiện và giám sát

Khi nhận hold, các nhóm liên quan cần xác định dữ liệu trong phạm vi, tạm dừng tác vụ xóa tự động hoặc luân chuyển có thể làm mất dữ liệu, bảo toàn bản ghi và xác nhận đã thực hiện. Với dữ liệu do nhà cung cấp quản lý, tổ chức cần gửi yêu cầu chính thức theo điều khoản và xác nhận nhà cung cấp đã áp dụng hold.

Không nên tạm dừng xóa toàn bộ dữ liệu của tổ chức nếu hold chỉ áp dụng cho một vụ việc hoặc một nhóm hồ sơ. Phạm vi quá rộng làm tăng rủi ro và chi phí lưu giữ. Cần xác định rõ dữ liệu nào thuộc hold và rà soát nếu phạm vi thay đổi.

### Giải tỏa legal hold

Chỉ người hoặc chức năng có thẩm quyền theo quy trình mới được giải tỏa hold. Sau khi nhận xác nhận giải tỏa, chủ sở hữu dữ liệu cần:

1. Ghi nhận thời điểm và căn cứ giải tỏa.
2. Kiểm tra các hold khác có còn áp dụng không.
3. Khôi phục lịch lưu giữ bình thường cho dữ liệu không còn bị giữ.
4. Tính lại ngày hết hạn nếu chính sách quy định.
5. Thực hiện xóa/tiêu hủy các dữ liệu đã hết hạn theo quy trình.
6. Lưu bằng chứng giải tỏa và hành động tiếp theo.

Legal hold không tự động cho phép sử dụng dữ liệu cho mục đích nghiệp vụ khác. Quyền truy cập và sử dụng vẫn cần được giới hạn.

## 11. Dữ liệu của nhà cung cấp và bên thứ ba

Khi thuê ngoài xử lý hoặc lưu trữ dữ liệu, tổ chức cần bảo đảm yêu cầu retention được phản ánh trong hợp đồng và có thể kiểm chứng.

Các nội dung cần quy định hoặc xác minh:

- Loại dữ liệu nhà cung cấp được nhận, tạo, lưu và xử lý.
- Mục đích, vị trí, thời hạn và điều kiện lưu giữ.
- Trách nhiệm thông báo khi có legal hold hoặc yêu cầu bảo toàn.
- Cơ chế hoàn trả, xóa dữ liệu và bản sao khi kết thúc dịch vụ.
- Cách xử lý backup, snapshot, log, cache và dữ liệu tại nhà thầu phụ.
- Thời hạn xóa sau khi nhận yêu cầu hợp lệ và cách xác nhận hoàn tất.
- Quyền kiểm tra hoặc nhận bằng chứng xóa/tiêu hủy.
- Nghĩa vụ lưu hồ sơ riêng của nhà cung cấp và cách tách biệt với dữ liệu của tổ chức.
- Cơ chế thông báo khi nhà cung cấp không thể xóa ngay vì giới hạn kỹ thuật hoặc nghĩa vụ khác.

Không nên chỉ dựa vào câu “nhà cung cấp sẽ xóa dữ liệu khi hợp đồng kết thúc”. Cần xác định dữ liệu nào, bản sao nào, thời hạn nào, ngoại lệ nào và bằng chứng nào sẽ được cung cấp.

Nếu nhà cung cấp dùng nhà thầu phụ, cần xác định nghĩa vụ được chuyển tiếp và cách tổ chức nhận thông tin xác nhận. Việc nhà cung cấp trực tiếp ký hợp đồng không làm mất nhu cầu quản lý rủi ro trong chuỗi cung ứng.

## 12. Quy trình vận hành data retention

Một quy trình thống nhất giúp việc lưu giữ và tiêu hủy không phụ thuộc vào thao tác tự phát của từng nhóm.

```mermaid
flowchart TD
    A[Thu thập/tạo dữ liệu] --> B[Phân loại và gán chủ sở hữu]
    B --> C[Xác định mục đích và cơ sở lưu giữ]
    C --> D[Đưa vào retention schedule]
    D --> E[Lưu giữ và bảo vệ theo phân loại]
    E --> F[Rà soát mục đích, thời hạn và legal hold]
    F --> G{Đã hết hạn và không có hold?}
    G -->|Chưa| E
    G -->|Có| H[Xác minh phê duyệt và phạm vi]
    H --> I[Xóa/ẩn danh/tiêu hủy hoặc archive có căn cứ]
    I --> J[Kiểm chứng và lưu bằng chứng]
    J --> K[Cập nhật inventory và đóng hồ sơ]
```

Các bước vận hành:

1. **Tiếp nhận hoặc tạo dữ liệu:** ghi nhận nguồn, mục đích và hệ thống đích.
2. **Phân loại:** xác định nhóm dữ liệu, mức nhạy cảm và yêu cầu bảo vệ.
3. **Gán chủ sở hữu:** xác định người chịu trách nhiệm về mục đích và thời hạn.
4. **Xác định cơ sở và lịch:** liên kết với nguồn nghĩa vụ, thời hạn và sự kiện bắt đầu.
5. **Lưu giữ có kiểm soát:** áp dụng quyền truy cập, mã hóa, nhật ký và quản lý bản sao.
6. **Rà soát:** kiểm tra dữ liệu còn cần thiết, thời hạn, legal hold và ngoại lệ.
7. **Phê duyệt xử lý cuối kỳ:** xác minh điều kiện xóa, ẩn danh hoặc lưu trữ tiếp.
8. **Thực hiện và xác minh:** xử lý dữ liệu, kiểm tra kết quả và ghi bằng chứng.
9. **Cập nhật hồ sơ:** cập nhật inventory, lịch lưu giữ, trạng thái và ngoại lệ.

Đối với hệ thống có thể tự động hóa, quy tắc xóa cần được kiểm thử và có cơ chế ngăn xóa khi hold đang hoạt động. Với dữ liệu cần phê duyệt thủ công, cần có hàng đợi công việc, người chịu trách nhiệm và cơ chế chuyển cấp khi quá hạn.

## 13. Kiểm soát và bằng chứng kiểm toán

Kiểm toán viên hoặc người đánh giá cần thấy cả thiết kế lẫn hoạt động thực tế của chương trình retention.

| Kiểm soát | Bằng chứng có thể cung cấp |
|---|---|
| Chính sách lưu giữ dữ liệu | Bản chính sách được phê duyệt, phiên bản, ngày hiệu lực và phạm vi. |
| Retention schedule | Danh mục dữ liệu, thời hạn, căn cứ, sự kiện bắt đầu và chủ sở hữu. |
| Data inventory | Danh sách hệ thống, loại dữ liệu, vị trí, luồng và bản sao. |
| Quy trình legal hold | Mẫu thông báo, danh sách hold, xác nhận áp dụng và giải tỏa. |
| Kiểm soát xóa tự động | Cấu hình retention, quy tắc hết hạn, nhật ký thực thi và kết quả kiểm thử. |
| Xóa/tiêu hủy thủ công | Yêu cầu, phê duyệt, biên bản, nhật ký và xác nhận của người thực hiện. |
| Quản lý backup | Chính sách backup, chu kỳ luân chuyển, báo cáo hết hạn và kết quả khôi phục. |
| Quản lý nhà cung cấp | Điều khoản retention, yêu cầu xóa, xác nhận hoàn trả/xóa và bằng chứng nhà thầu phụ. |
| Rà soát định kỳ | Biên bản rà soát, phát hiện, ngoại lệ và hành động khắc phục. |

Một bản chính sách không đủ chứng minh mọi dữ liệu được lưu đúng thời hạn. Có thể cần chọn mẫu từ inventory, truy vết đến hệ thống, kiểm tra cấu hình và hồ sơ xóa thực tế. Ngược lại, một số log kỹ thuật không đủ chứng minh thời hạn đã được phê duyệt có cơ sở. Cần kết hợp bằng chứng theo mục tiêu kiểm soát.

## 14. Chỉ số theo dõi chương trình lưu giữ dữ liệu

Chỉ số giúp phát hiện dữ liệu tồn đọng, lịch chưa được triển khai và các hoạt động xóa bị chậm.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Tỷ lệ nhóm dữ liệu có retention schedule | Mức độ bao phủ của lịch lưu giữ. | Phải xác định mẫu số từ inventory đã được xác nhận. |
| Tỷ lệ dữ liệu có chủ sở hữu | Mức độ rõ trách nhiệm. | Không tính chủ sở hữu chỉ có tên nhưng không có quyền/quy trình. |
| Số lượng dữ liệu quá hạn chưa xử lý | Dữ liệu đã hết hạn nhưng chưa được xóa, ẩn danh hoặc có căn cứ giữ tiếp. | Phân loại theo mức nhạy cảm và hệ thống. |
| Tỷ lệ tác vụ xóa hoàn tất đúng hạn | Hiệu quả thực thi lịch lưu giữ. | Cần kiểm tra bằng chứng, không chỉ trạng thái job. |
| Tỷ lệ yêu cầu legal hold được áp dụng đúng hạn | Khả năng bảo toàn dữ liệu có liên quan. | Theo dõi cả xác nhận của nhà cung cấp. |
| Tỷ lệ bản sao lưu tuân thủ chu kỳ luân chuyển | Mức độ phù hợp của backup với chính sách. | Xét snapshot, bản sao ngoại tuyến và bản sao tại bên thứ ba. |
| Số ngoại lệ retention quá hạn | Ngoại lệ chưa được rà soát hoặc giải quyết. | Gắn với người phê duyệt và ngày hết hạn. |
| Tỷ lệ nhà cung cấp có bằng chứng xóa/hoàn trả | Mức độ kiểm chứng nghĩa vụ khi kết thúc dịch vụ. | Phân loại theo mức độ quan trọng của dịch vụ. |

Mỗi chỉ số cần định nghĩa, nguồn dữ liệu, tần suất, người sở hữu và ngưỡng cảnh báo. Không nên đặt mục tiêu “xóa càng nhiều càng tốt”; chỉ số cần phản ánh việc xử lý đúng cơ sở và đúng thời hạn.

## 15. Ví dụ tổng hợp: lưu giữ dữ liệu khách hàng

Một doanh nghiệp cung cấp dịch vụ trực tuyến xử lý thông tin tài khoản, đơn hàng, yêu cầu hỗ trợ và nhật ký truy cập. Dữ liệu được lưu trong ứng dụng chính, kho phân tích, hệ thống hỗ trợ khách hàng và nền tảng backup do nhà cung cấp vận hành.

### Xây dựng nhóm dữ liệu

| Nhóm | Mục đích | Nơi lưu | Câu hỏi retention |
|---|---|---|---|
| Thông tin tài khoản | Xác thực và cung cấp dịch vụ. | Cơ sở dữ liệu người dùng. | Khi tài khoản đóng, dữ liệu nào cần giữ và dữ liệu nào có thể xóa/ẩn danh? |
| Hồ sơ đơn hàng | Thực hiện, đối soát và chứng minh giao dịch. | Hệ thống đơn hàng/kế toán. | Nghĩa vụ nào quy định thời hạn và thời điểm bắt đầu? |
| Yêu cầu hỗ trợ | Giải quyết khiếu nại và hỗ trợ khách hàng. | Nền tảng ticket. | Sau khi đóng yêu cầu, dữ liệu có cần giữ cho tranh chấp hoặc chất lượng dịch vụ không? |
| Nhật ký bảo mật | Phát hiện và điều tra truy cập bất thường. | Nền tảng log/SIEM. | Thời gian nào đủ cho điều tra và phù hợp với nghĩa vụ? |
| Bản sao lưu | Khôi phục khi xảy ra sự cố. | Kho backup của nhà cung cấp. | Chu kỳ luân chuyển, bảo vệ và xử lý dữ liệu đã xóa ra sao? |

### Xác định lịch và kiểm soát

Nhóm pháp chế/tuân thủ xác minh nguồn nghĩa vụ và thời hạn áp dụng cho hồ sơ giao dịch. Chủ sở hữu dịch vụ xác định nhu cầu hỗ trợ và vận hành. An toàn thông tin xác định yêu cầu lưu log, bảo vệ backup và quyền truy cập. Các nhóm thống nhất sự kiện bắt đầu và hành động cuối kỳ cho từng loại dữ liệu.

Khi khách hàng đóng tài khoản, hệ thống không xóa toàn bộ dữ liệu ngay lập tức. Một số hồ sơ có thể phải tiếp tục lưu theo nghĩa vụ; thông tin không còn cần thiết có thể được xóa hoặc ẩn danh theo lịch; dữ liệu thuộc tranh chấp có thể bị legal hold. Các quyết định cần được ghi nhận theo từng nhóm dữ liệu để tránh giữ toàn bộ hồ sơ lâu hơn mức cần thiết.

### Xác minh xóa và backup

Sau khi tác vụ xóa chạy, nhóm kiểm tra nhật ký hệ thống chính, kho phân tích, nền tảng hỗ trợ và hàng đợi xóa của nhà cung cấp. Backup còn chứa bản sao trong chu kỳ luân chuyển đã quy định; tổ chức kiểm tra quyền truy cập, ngày hết hạn và quy trình ngăn dữ liệu bị khôi phục trở lại mà không áp dụng yêu cầu xóa. Khi nhà cung cấp xác nhận xóa, hồ sơ cần liên kết mã yêu cầu, phạm vi và thời điểm thực hiện.

Ví dụ cho thấy retention phải được thiết kế theo dữ liệu và mục đích, đồng thời xét đến bản sao và phụ thuộc bên thứ ba. Xóa bản ghi khỏi ứng dụng chính mới là một phần của quy trình.

## 16. Lỗi thường gặp khi quản lý data retention

- **Một thời hạn cho mọi dữ liệu:** bỏ qua khác biệt về mục đích, nghĩa vụ và rủi ro giữa các loại hồ sơ.
- **Không có sự kiện bắt đầu:** các nhóm tính thời hạn khác nhau hoặc không biết khi nào dữ liệu hết hạn.
- **Giữ vì có thể cần:** không có mục đích hoặc cơ sở rõ ràng, làm tăng lượng dữ liệu và rủi ro.
- **Xóa theo lịch mà không kiểm tra hold:** có thể làm mất bằng chứng đang cần bảo toàn.
- **Chỉ xóa ở hệ thống chính:** bỏ sót backup, snapshot, export, cache, log hoặc nhà thầu phụ.
- **Nhầm backup với archive:** không xác định đúng mục tiêu và chu kỳ của từng loại bản sao.
- **Không xác minh tác vụ xóa:** job báo hoàn tất nhưng dữ liệu vẫn tồn tại ở nơi khác.
- **Không kiểm soát phục hồi backup:** dữ liệu đã xóa có thể xuất hiện lại sau khi khôi phục.
- **Không cập nhật hợp đồng nhà cung cấp:** thiếu quyền yêu cầu hoàn trả, xóa và bằng chứng.
- **Legal hold không có chủ sở hữu:** không ai theo dõi phạm vi, thay đổi hoặc giải tỏa hold.
- **Lưu bằng chứng quá mức:** biên bản xóa lại chứa bản sao nội dung nhạy cảm đã tiêu hủy.
- **Không rà soát lịch lưu giữ:** văn bản, mục đích và hệ thống thay đổi nhưng lịch vẫn cũ.

## 17. Bài tập áp dụng

Một tổ chức cung cấp nền tảng quản lý hồ sơ nhân sự. Dữ liệu gồm hồ sơ nhân viên, hợp đồng, bảng lương, yêu cầu hỗ trợ, nhật ký truy cập, tệp đính kèm và bản sao lưu. Dữ liệu được lưu trên hạ tầng của tổ chức và một dịch vụ đám mây. Bộ phận vận hành đề xuất giữ mọi dữ liệu trong mười năm để “phòng khi cần”; bộ phận pháp chế cho biết một số nhóm hồ sơ có thời hạn riêng và tổ chức đang xử lý một tranh chấp lao động cần bảo toàn một số tài liệu.

**Yêu cầu:**

1. Phân nhóm dữ liệu và xác định mục đích, chủ sở hữu, nơi lưu và mức nhạy cảm.
2. Xác định các nguồn cần kiểm tra để xây retention schedule; không tự đặt thời hạn pháp lý khi chưa có căn cứ.
3. Đề xuất sự kiện bắt đầu tính thời hạn cho từng nhóm hồ sơ.
4. Phân biệt dữ liệu vận hành, archive, backup và dữ liệu thuộc legal hold.
5. Thiết kế quy trình tạm dừng xóa cho tài liệu liên quan đến tranh chấp và cơ chế giải tỏa hold.
6. Đề xuất cách xử lý dữ liệu trong hệ thống chính, kho đám mây, export, log và backup.
7. Xác định bằng chứng cần có để chứng minh việc xóa/tiêu hủy và ít nhất bốn chỉ số theo dõi.

**Gợi ý phân tích:**

- Không dùng một thời hạn mười năm cho mọi loại dữ liệu nếu không có căn cứ tương ứng; tách hồ sơ theo mục đích và nghĩa vụ.
- Pháp chế/tuân thủ xác minh yêu cầu hiện hành; chủ sở hữu dữ liệu xác định nhu cầu nghiệp vụ; IT và nhà cung cấp xác định khả năng triển khai.
- Legal hold chỉ áp dụng cho phạm vi hồ sơ liên quan, có mã vụ việc, người ra lệnh, chủ sở hữu và xác nhận đã tạm dừng tác vụ xóa.
- Dữ liệu không thuộc hold tiếp tục theo lịch thông thường; khi giải tỏa cần kiểm tra các hold khác trước khi xóa.
- Backup cần chu kỳ luân chuyển và quy tắc xử lý khi dữ liệu đã xóa được phục hồi.
- Bằng chứng xóa cần ghi phạm vi, phương pháp, thời điểm, người thực hiện và kết quả mà không lưu lại nội dung nhạy cảm không cần thiết.

## Ghi nhớ

- Data retention xác định dữ liệu nào được giữ, vì mục đích gì, trong bao lâu, ở đâu, ai chịu trách nhiệm và khi nào phải xử lý cuối kỳ.
- Lưu quá lâu làm tăng rủi ro và chi phí; xóa quá sớm có thể vi phạm nghĩa vụ hoặc làm mất bằng chứng cần thiết.
- Retention schedule phải gắn với loại dữ liệu, cơ sở, thời hạn, sự kiện bắt đầu, chủ sở hữu, vị trí và hành động khi hết hạn.
- Archive, backup, legal hold, deletion và anonymization có mục tiêu khác nhau; cần quản lý riêng nhưng liên kết trong vòng đời dữ liệu.
- Dữ liệu cần được bảo vệ trong thời gian lưu giữ bằng phân quyền, mã hóa, nhật ký và rà soát.
- Xóa phải xét hệ thống chính, bản sao, backup, export, cache và nhà cung cấp; cần xác minh bằng chứng.
- Legal hold phải có phạm vi, người có thẩm quyền, cơ chế áp dụng, theo dõi và giải tỏa.
- Thời hạn pháp lý cần được xác minh theo nguồn hiện hành và bối cảnh; không tự áp một thời hạn chung cho mọi dữ liệu.

Quản lý data retention tốt giúp tổ chức giữ đủ hồ sơ cần thiết, giảm dữ liệu dư thừa và chứng minh được cách dữ liệu được bảo vệ, lưu giữ và tiêu hủy. Khi lịch lưu giữ gắn với mục đích, nghĩa vụ, chủ sở hữu và bằng chứng vận hành, tổ chức có thể kiểm soát rủi ro dữ liệu trong toàn bộ vòng đời và đáp ứng yêu cầu quản trị, kiểm toán.
