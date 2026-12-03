# Mục tiêu quản trị dữ liệu

## Mở đầu: dữ liệu chỉ tạo giá trị khi được quản lý có trách nhiệm

Một doanh nghiệp cung cấp dịch vụ số sử dụng dữ liệu khách hàng từ nhiều hệ thống: nền tảng bán hàng, ứng dụng di động, tổng đài, hệ thống thanh toán và công cụ phân tích. Mỗi hệ thống đặt tên trường khác nhau, cập nhật dữ liệu theo lịch riêng và có nhóm người dùng quản lý quyền truy cập riêng. Bộ phận kinh doanh muốn dùng dữ liệu để phân tích hành vi; bộ phận vận hành cần dữ liệu chính xác để xử lý yêu cầu; nhóm an toàn thông tin cần kiểm soát quyền; bộ phận pháp chế cần biết dữ liệu được lưu và chia sẻ ở đâu. Khi không có định nghĩa chung, chủ sở hữu rõ ràng và quy tắc xử lý nhất quán, cùng một khách hàng có thể có nhiều hồ sơ khác nhau, báo cáo không khớp, dữ liệu được chia sẻ quá mức và không ai chắc chắn có quyền quyết định khi phát sinh vấn đề.

**Data governance (quản trị dữ liệu)** là hệ thống nguyên tắc, chính sách, vai trò, quyền quyết định, quy trình và cơ chế giám sát nhằm bảo đảm dữ liệu được quản lý phù hợp với mục tiêu, nghĩa vụ và mức độ rủi ro của tổ chức trong suốt vòng đời. Quản trị dữ liệu xác định ai chịu trách nhiệm, dữ liệu được định nghĩa và phân loại thế nào, chất lượng được duy trì ra sao, ai được truy cập, dữ liệu được chia sẻ và lưu giữ theo điều kiện nào, và tổ chức chứng minh việc quản lý đó bằng cách nào.

Trong module **SECURITY_GOVERNANCE_RISK**, mục tiêu quản trị dữ liệu gắn dữ liệu với tài sản, rủi ro, kiểm soát, quyền riêng tư, tuân thủ và trách nhiệm giải trình. Tổ chức cần bảo đảm dữ liệu đủ tin cậy để hỗ trợ quyết định, được bảo vệ khỏi truy cập hoặc thay đổi không phù hợp, sẵn sàng khi hoạt động cần, được sử dụng đúng mục đích và được lưu giữ hoặc xóa theo quy định. Các mục tiêu này cần được chuyển thành yêu cầu có thể thực hiện, đo lường và kiểm tra.

Quản trị dữ liệu không chỉ là công việc của bộ phận công nghệ. Đơn vị nghiệp vụ hiểu ý nghĩa và mục đích sử dụng dữ liệu; chủ sở hữu dữ liệu quyết định cách dữ liệu được quản lý; đội ngũ kỹ thuật vận hành nền tảng; an toàn thông tin và privacy tư vấn biện pháp bảo vệ; GRC theo dõi rủi ro và tuân thủ; kiểm toán nội bộ đánh giá độc lập. Khi quyền quyết định và trách nhiệm được xác định rõ, dữ liệu có thể được sử dụng hiệu quả mà vẫn duy trì kiểm soát.

## 1. Mục tiêu quản trị dữ liệu là gì?

Mục tiêu quản trị dữ liệu là những kết quả tổ chức muốn đạt được khi quản lý dữ liệu. Mục tiêu cần phản ánh nhu cầu nghiệp vụ, kỳ vọng của các bên liên quan, yêu cầu pháp lý và mức rủi ro mà tổ chức sẵn sàng chấp nhận.

Ví dụ về mục tiêu:

- Dữ liệu khách hàng trọng yếu có định nghĩa thống nhất và chủ sở hữu được chỉ định.
- Dữ liệu dùng cho báo cáo tài chính được kiểm tra chất lượng và truy xuất nguồn.
- Chỉ người có nhiệm vụ mới được truy cập dữ liệu nhạy cảm.
- Dữ liệu cá nhân chỉ được xử lý cho mục đích đã xác định và theo cơ sở phù hợp.
- Dữ liệu quan trọng có thời hạn lưu giữ, cơ chế sao lưu và quy trình xóa được phê duyệt.
- Việc chia sẻ dữ liệu với nhà cung cấp được đánh giá, phê duyệt và ghi nhận.
- Sai lệch chất lượng dữ liệu được phát hiện, giao owner và xử lý trong thời hạn.
- Thay đổi định nghĩa hoặc cấu trúc dữ liệu có người phê duyệt và có lịch sử.

Mục tiêu cần đủ cụ thể để xác định hoạt động, người chịu trách nhiệm và bằng chứng. Cụm từ “quản lý dữ liệu tốt” không cho biết phải đạt trạng thái nào. Một mục tiêu rõ hơn có thể là: “Tất cả trường dữ liệu trọng yếu dùng trong báo cáo doanh thu phải có định nghĩa, owner, nguồn chính thức và quy tắc kiểm tra chất lượng được phê duyệt”.

### 1.1. Phân biệt mục tiêu, nguyên tắc, chính sách và kiểm soát

| Thành phần | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| Mục tiêu (objective) | Tổ chức muốn đạt kết quả gì? | Dữ liệu khách hàng chính xác, có thể truy xuất và được sử dụng đúng mục đích |
| Nguyên tắc (principle) | Cách tiếp cận nào cần được duy trì? | Chỉ thu thập dữ liệu cần thiết cho mục đích đã xác định |
| Chính sách (policy) | Quy định cấp tổ chức nào phải tuân theo? | Dữ liệu cá nhân phải được phân loại và chỉ chia sẻ theo thẩm quyền |
| Tiêu chuẩn (standard) | Yêu cầu tối thiểu cụ thể là gì? | Dữ liệu nhạy cảm phải được mã hóa khi truyền qua mạng không tin cậy |
| Quy trình (procedure) | Ai thực hiện các bước nào? | Quy trình phê duyệt yêu cầu truy cập dữ liệu |
| Kiểm soát (control) | Hoạt động nào giúp đạt mục tiêu hoặc giảm rủi ro? | Hệ thống chỉ cấp quyền sau khi có phê duyệt và ghi log |
| Chỉ số (metric) | Làm sao biết kết quả đạt đến đâu? | Tỷ lệ tập dữ liệu trọng yếu có owner và định nghĩa được phê duyệt |

Các thành phần phải liên kết với nhau. Nếu có chính sách nhưng không có quy trình, owner và kiểm soát, mục tiêu khó trở thành hoạt động thực tế.

### 1.2. Quản trị dữ liệu và quản lý dữ liệu

**Data governance** tập trung vào quyền quyết định, trách nhiệm, chính sách, tiêu chuẩn và giám sát. **Data management (quản lý dữ liệu)** tập trung vào hoạt động kỹ thuật và nghiệp vụ để thu thập, lưu trữ, tích hợp, bảo vệ, xử lý và cung cấp dữ liệu.

Hai hoạt động bổ trợ nhau. Quản trị xác định ai được quyết định định nghĩa dữ liệu khách hàng và tiêu chuẩn chất lượng; quản lý dữ liệu triển khai mô hình dữ liệu, quy trình kiểm tra và nền tảng lưu trữ. Quản trị không thay thế công việc kỹ thuật, nhưng đặt ra định hướng và tiêu chí để công việc kỹ thuật phục vụ đúng mục tiêu.

### 1.3. Quản trị dữ liệu và an toàn thông tin

An toàn thông tin tập trung bảo vệ tính bí mật, toàn vẹn và sẵn sàng của thông tin. Quản trị dữ liệu có phạm vi rộng hơn, bao gồm cả chất lượng, định nghĩa, nguồn gốc, quyền sử dụng, mục đích, vòng đời và trách nhiệm. Một tập dữ liệu có thể được mã hóa và phân quyền tốt nhưng vẫn không phù hợp nếu sai mục đích, không chính xác hoặc không có căn cứ sử dụng.

## 2. Các mục tiêu cốt lõi của quản trị dữ liệu

Tổ chức có thể đặt nhiều mục tiêu tùy lĩnh vực. Các mục tiêu dưới đây thường tạo thành nền tảng cho một chương trình quản trị dữ liệu.

### 2.1. Gắn dữ liệu với mục tiêu và giá trị nghiệp vụ

Dữ liệu cần phục vụ mục tiêu cụ thể như cung cấp dịch vụ, quản lý hoạt động, đáp ứng nghĩa vụ, phân tích hoặc đổi mới. Tổ chức cần xác định dữ liệu nào quan trọng, ai sử dụng, quyết định nào dựa vào dữ liệu và giá trị nào được kỳ vọng.

Các câu hỏi:

- Dữ liệu hỗ trợ mục tiêu hoặc quy trình nào?
- Nếu dữ liệu sai, thiếu hoặc không sẵn sàng thì quyết định nào bị ảnh hưởng?
- Dữ liệu có được sử dụng đúng mục đích đã xác định không?
- Có tập dữ liệu trùng lặp hoặc không còn giá trị cần loại bỏ không?
- Chi phí quản lý có tương xứng với giá trị và mức rủi ro không?

Không phải mọi dữ liệu đều cần cùng mức đầu tư. Dữ liệu trọng yếu đối với dịch vụ, an toàn, tài chính hoặc quyền của cá nhân cần mức quản trị cao hơn dữ liệu ít quan trọng.

### 2.2. Xác định quyền sở hữu và trách nhiệm

Mỗi miền dữ liệu hoặc tập dữ liệu trọng yếu cần có người chịu trách nhiệm. Owner phải có quyền quyết định hoặc cơ chế đưa ra quyết định về định nghĩa, chất lượng, quyền truy cập, chia sẻ, lưu giữ và xử lý vấn đề.

Mục tiêu là tránh tình trạng nhiều đơn vị cùng sử dụng dữ liệu nhưng không ai chịu trách nhiệm khi dữ liệu sai, bị chia sẻ sai hoặc không được xóa đúng hạn.

### 2.3. Bảo đảm chất lượng dữ liệu

Dữ liệu cần phù hợp với mục đích sử dụng. Chất lượng không chỉ là dữ liệu không có lỗi; nó còn phụ thuộc vào tính đầy đủ, chính xác, nhất quán, hợp lệ, duy nhất và kịp thời.

Ví dụ, dữ liệu địa chỉ có thể đầy đủ nhưng không còn chính xác; dữ liệu giao dịch có thể chính xác trong từng hệ thống nhưng không nhất quán khi đối chiếu; dữ liệu cập nhật đúng nhưng đến quá muộn để hỗ trợ quyết định.

### 2.4. Bảo vệ dữ liệu và kiểm soát truy cập

Dữ liệu cần được bảo vệ phù hợp với mức độ nhạy cảm, giá trị, tác động và yêu cầu áp dụng. Mục tiêu bao gồm:

- Chỉ người được phép mới truy cập dữ liệu.
- Quyền được giới hạn theo nhiệm vụ và thời gian cần thiết.
- Dữ liệu được bảo vệ khi truyền, lưu trữ và sử dụng.
- Hoạt động truy cập và thay đổi quan trọng có thể được giám sát.
- Dữ liệu được sao lưu và có thể khôi phục khi cần.
- Sự cố và sai lệch được phát hiện, xử lý và ghi nhận.

### 2.5. Bảo vệ quyền riêng tư và sử dụng đúng mục đích

Đối với dữ liệu cá nhân, tổ chức cần xác định mục đích, cơ sở xử lý, nhóm cá nhân, bên nhận, thời hạn và quyền của cá nhân theo luật áp dụng. Mục tiêu là hạn chế thu thập quá mức, sử dụng ngoài mục đích, chia sẻ không phù hợp, lưu giữ quá lâu và tác động bất lợi đến cá nhân.

### 2.6. Bảo đảm khả năng truy xuất và nguồn gốc

Tổ chức cần biết dữ liệu đến từ đâu, đã được biến đổi thế nào, được chuyển qua hệ thống nào và đang được sử dụng ở đâu. Metadata, data lineage và lịch sử thay đổi hỗ trợ điều tra, đối chiếu, kiểm toán và giải thích kết quả phân tích.

### 2.7. Quản lý vòng đời dữ liệu

Dữ liệu cần được quản lý từ lúc tạo hoặc thu thập đến khi lưu trữ, sử dụng, chia sẻ, lưu giữ, ẩn danh, xóa hoặc tiêu hủy. Mỗi giai đoạn cần có owner, điều kiện xử lý và bằng chứng phù hợp.

### 2.8. Hỗ trợ chia sẻ và tích hợp có kiểm soát

Dữ liệu có thể cần được chia sẻ giữa đơn vị, hệ thống, đối tác hoặc nhà cung cấp. Mục tiêu là bảo đảm chia sẻ có mục đích, đúng thẩm quyền, đúng phạm vi, đúng định dạng và có cơ chế bảo vệ, giám sát, kết thúc.

### 2.9. Đáp ứng nghĩa vụ và trách nhiệm giải trình

Tổ chức cần xác định yêu cầu pháp lý, quy định, hợp đồng và chính sách áp dụng cho từng loại dữ liệu. Cần có bằng chứng để giải thích dữ liệu được quản lý theo yêu cầu nào, ai phê duyệt và sai lệch được xử lý ra sao.

### 2.10. Duy trì khả năng phục hồi

Dữ liệu quan trọng cần có phương án sao lưu, khôi phục, dự phòng và duy trì khả năng truy cập khi xảy ra lỗi, sự cố hoặc gián đoạn. Mục tiêu cần gắn với mức độ quan trọng của dữ liệu và yêu cầu hoạt động.

## 3. Nguyên tắc thiết kế mục tiêu quản trị dữ liệu

### 3.1. Hướng theo mục tiêu tổ chức

Mục tiêu quản trị dữ liệu cần xuất phát từ chiến lược và nhu cầu thực tế. Nếu tổ chức cung cấp dịch vụ tài chính, dữ liệu giao dịch và định danh có thể có yêu cầu cao về tính chính xác, truy xuất và bảo mật. Nếu tổ chức vận hành dịch vụ y tế, tính sẵn sàng, toàn vẹn, quyền riêng tư và khả năng truy cập đúng lúc có thể đặc biệt quan trọng.

### 3.2. Dựa trên rủi ro

Không nên áp dụng cùng một mức kiểm soát cho mọi dữ liệu. Mức quản trị cần tương xứng với:

- Mức độ nhạy cảm và khả năng nhận diện cá nhân.
- Tầm quan trọng với hoạt động.
- Tác động nếu dữ liệu sai, mất hoặc bị lộ.
- Mức độ chia sẻ và số lượng bên truy cập.
- Yêu cầu pháp lý hoặc hợp đồng.
- Khả năng khôi phục và thay thế.
- Mức độ phụ thuộc của các quyết định vào dữ liệu.

### 3.3. Xác định được và đo lường được

Mục tiêu nên có trạng thái mong muốn, phạm vi, thời hạn và cách đo. Ví dụ:

> Đến cuối quý IV, 100% tập dữ liệu trọng yếu trong danh mục được gán Data Owner, Data Steward, phân loại và có quy tắc chất lượng được phê duyệt.

Mục tiêu này cho phép kiểm tra phạm vi, tỷ lệ hoàn thành, người chịu trách nhiệm và bằng chứng.

### 3.4. Có thể thực hiện và duy trì

Mục tiêu cần phù hợp với nguồn lực, kiến trúc và năng lực. Nếu yêu cầu mọi tập dữ liệu phải được rà soát thủ công hằng ngày nhưng không có người hoặc công cụ, mục tiêu khó duy trì. Có thể phân tầng theo mức rủi ro và tự động hóa kiểm tra ở nơi phù hợp.

### 3.5. Cân bằng giá trị và bảo vệ

Quản trị dữ liệu cần cho phép dữ liệu được sử dụng đúng mục đích, đồng thời hạn chế tác động không mong muốn. Kiểm soát quá yếu tạo rủi ro; kiểm soát quá nặng có thể làm dữ liệu không thể được sử dụng cho hoạt động hợp lệ. Quyết định cần dựa trên lợi ích, rủi ro, nghĩa vụ và khẩu vị rủi ro.

### 3.6. Gắn với bằng chứng

Mỗi mục tiêu quan trọng cần xác định bằng chứng để chứng minh kết quả. Ví dụ, mục tiêu “dữ liệu nhạy cảm chỉ được truy cập theo nhiệm vụ” cần có danh mục dữ liệu, ma trận quyền, phê duyệt, nhật ký và kết quả rà soát.

## 4. Xác định miền dữ liệu và dữ liệu trọng yếu

Để áp dụng quản trị nhất quán, tổ chức cần nhóm dữ liệu theo miền (data domain) và xác định tập dữ liệu quan trọng.

### 4.1. Miền dữ liệu (data domain)

Miền dữ liệu là nhóm dữ liệu có ngữ nghĩa, nghiệp vụ và trách nhiệm quản lý tương đối thống nhất. Ví dụ:

- Khách hàng.
- Nhân sự.
- Sản phẩm và dịch vụ.
- Nhà cung cấp.
- Tài chính và kế toán.
- Giao dịch và thanh toán.
- Tài sản và hạ tầng.
- Vận hành và sự cố.
- Rủi ro, kiểm soát và tuân thủ.

Miền dữ liệu giúp xác định owner và tiêu chuẩn dùng chung. Một miền có thể chứa nhiều tập dữ liệu, hệ thống và nguồn.

### 4.2. Dữ liệu trọng yếu (critical data)

Dữ liệu trọng yếu là dữ liệu mà sai lệch, mất mát, không sẵn sàng hoặc sử dụng sai có thể gây ảnh hưởng đáng kể đến mục tiêu, nghĩa vụ hoặc hoạt động của tổ chức.

Tiêu chí xác định có thể gồm:

- Được dùng trong quyết định trọng yếu.
- Là đầu vào của báo cáo tài chính hoặc báo cáo quản trị quan trọng.
- Liên quan đến dữ liệu cá nhân hoặc dữ liệu nhạy cảm.
- Hỗ trợ dịch vụ hoặc quy trình không thể gián đoạn lâu.
- Được chia sẻ với nhiều đơn vị hoặc bên thứ ba.
- Có yêu cầu lưu giữ hoặc truy xuất bắt buộc.
- Khó tái tạo hoặc thay thế.

### 4.3. Phân loại dữ liệu

Một mô hình phổ biến có thể gồm:

| Mức phân loại | Mô tả | Cách xử lý điển hình |
| --- | --- | --- |
| Công khai | Được phép công bố theo phê duyệt | Kiểm tra tính chính xác và quyền công bố |
| Nội bộ | Dùng trong tổ chức, không dành cho công chúng | Giới hạn truy cập theo nhu cầu công việc |
| Mật | Có thể gây tác động đáng kể nếu tiết lộ | Phân quyền chặt, bảo vệ khi lưu/truyền, theo dõi truy cập |
| Rất nhạy cảm | Có tác động nghiêm trọng hoặc nghĩa vụ đặc biệt | Kiểm soát tăng cường, phê duyệt riêng và giám sát phù hợp |

Tên mức và yêu cầu cụ thể cần được tổ chức chuẩn hóa. Dữ liệu cá nhân, dữ liệu tài chính, thông tin xác thực, bí mật kinh doanh hoặc dữ liệu an toàn có thể cần nhãn bổ sung theo quy định.

### 4.4. Phân loại theo nhiều chiều

Một tập dữ liệu có thể được phân loại đồng thời theo:

- Chủ thể dữ liệu.
- Mức nhạy cảm.
- Mục đích xử lý.
- Mức độ trọng yếu nghiệp vụ.
- Yêu cầu lưu giữ.
- Khu vực pháp lý.
- Mức độ chia sẻ.

Không nên chỉ dựa vào một nhãn “Mật” để xác định mọi biện pháp. Dữ liệu có thể không nhạy cảm nhưng vẫn trọng yếu về tính toàn vẹn hoặc sẵn sàng.

## 5. Mục tiêu về quyền sở hữu và trách nhiệm dữ liệu

Quyền sở hữu dữ liệu trong quản trị thường chỉ trách nhiệm quản lý và ra quyết định, không mặc nhiên đồng nghĩa quyền sở hữu pháp lý đối với dữ liệu của cá nhân hoặc bên khác.

### 5.1. Data Owner

Data Owner là vai trò chịu trách nhiệm nghiệp vụ đối với một miền hoặc tập dữ liệu. Trách nhiệm có thể gồm:

- Phê duyệt định nghĩa và mục đích sử dụng.
- Xác định mức phân loại và mức độ trọng yếu.
- Chấp thuận quyền truy cập theo thẩm quyền.
- Đặt tiêu chí chất lượng.
- Quyết định chia sẻ và sử dụng lại.
- Xem xét thời hạn lưu và xử lý ngoại lệ.
- Theo dõi vấn đề và rủi ro dữ liệu.

### 5.2. Data Steward

Data Steward hỗ trợ triển khai quy tắc quản trị hằng ngày:

- Duy trì định nghĩa và metadata.
- Theo dõi chất lượng và xử lý sai lệch.
- Phối hợp giữa các đơn vị sử dụng.
- Kiểm tra việc tuân thủ tiêu chuẩn dữ liệu.
- Ghi nhận vấn đề và chuyển đến owner.
- Hỗ trợ báo cáo và bằng chứng.

### 5.3. Data Custodian

Data Custodian thường là vai trò kỹ thuật chịu trách nhiệm lưu trữ, vận hành, sao lưu, phân quyền kỹ thuật, bảo vệ và cung cấp dữ liệu theo quyết định được phê duyệt. Vai trò này không tự quyết định mục đích nghiệp vụ hoặc quyền sử dụng dữ liệu.

### 5.4. Data Producer và Data Consumer

- **Data Producer:** tạo hoặc cung cấp dữ liệu từ quy trình, hệ thống hoặc nguồn.
- **Data Consumer:** sử dụng dữ liệu cho nghiệp vụ, báo cáo, phân tích hoặc dịch vụ.

Producer cần bảo đảm dữ liệu được tạo theo quy tắc; consumer cần sử dụng đúng mục đích, không tự ý mở rộng quyền hoặc chia sẻ.

### 5.5. Các chức năng hỗ trợ

Security, privacy, legal, compliance, architecture, GRC và internal audit cung cấp tiêu chuẩn, tư vấn, giám sát hoặc đánh giá độc lập. Trách nhiệm cụ thể cần được ghi trong mô hình vận hành.

### 5.6. Ma trận trách nhiệm minh họa

| Hoạt động | Data Owner | Data Steward | IT/Custodian | Security/Privacy | GRC |
| --- | --- | --- | --- | --- | --- |
| Định nghĩa dữ liệu | A | R | C | C | I |
| Phân loại dữ liệu | A | R | C | C | C |
| Quy tắc chất lượng | A | R | C | I | C |
| Cấp quyền nghiệp vụ | A | C | R thực hiện | C | I |
| Bảo vệ nền tảng | C | I | R | A/C theo chính sách | I |
| Chia sẻ dữ liệu | A | R phối hợp | C | C | I |
| Lưu giữ và xóa | A | R theo dõi | R thực hiện | C | C |
| Theo dõi vấn đề | A | R | C | C | C |

R = Responsible (thực hiện), A = Accountable (chịu trách nhiệm cuối cùng), C = Consulted (được tham vấn), I = Informed (được thông báo). Ma trận thực tế cần điều chỉnh theo cơ cấu tổ chức; mỗi hoạt động nên có một vai trò A rõ ràng.

## 6. Mục tiêu về chất lượng dữ liệu

Chất lượng dữ liệu là mức độ dữ liệu đáp ứng nhu cầu sử dụng đã xác định. Không có một bộ tiêu chí duy nhất phù hợp với mọi tập dữ liệu; cần chọn chiều chất lượng dựa trên mục đích.

### 6.1. Các chiều chất lượng phổ biến

| Chiều chất lượng | Ý nghĩa | Ví dụ kiểm tra |
| --- | --- | --- |
| Accuracy | Dữ liệu phản ánh đúng thực tế hoặc nguồn có thẩm quyền | Đối chiếu địa chỉ với nguồn xác nhận |
| Completeness | Các trường hoặc bản ghi cần thiết không bị thiếu | Tỷ lệ hồ sơ có mã khách hàng |
| Consistency | Dữ liệu thống nhất giữa hệ thống hoặc quy tắc | Đối chiếu trạng thái khách hàng giữa CRM và billing |
| Validity | Dữ liệu tuân thủ định dạng, miền giá trị hoặc quy tắc | Ngày giao dịch hợp lệ, mã quốc gia theo danh mục |
| Uniqueness | Không có bản ghi trùng ngoài trường hợp được phép | Phát hiện hồ sơ khách hàng trùng |
| Timeliness | Dữ liệu được cập nhật và cung cấp đúng thời điểm | Độ trễ cập nhật giao dịch |
| Integrity | Quan hệ và cấu trúc dữ liệu được duy trì | Khóa ngoại tham chiếu đến bản ghi tồn tại |
| Accessibility | Người được phép có thể truy cập khi cần | Tỷ lệ truy vấn thành công trong SLA |

### 6.2. Xây dựng quy tắc chất lượng

Một quy tắc nên xác định:

- Tập dữ liệu và trường áp dụng.
- Chiều chất lượng cần kiểm tra.
- Điều kiện đạt/không đạt.
- Phạm vi và tần suất kiểm tra.
- Ngưỡng cảnh báo.
- Owner xử lý sai lệch.
- Cách ghi nhận và báo cáo.
- Thời hạn khắc phục.

Ví dụ: “Ít nhất 99,5% giao dịch được ghi nhận có mã giao dịch duy nhất; kiểm tra mỗi ngày; sai lệch được chuyển cho Data Steward và chủ sở hữu hệ thống trong một ngày làm việc”.

Ngưỡng chỉ có ý nghĩa khi mẫu số, nguồn và phương pháp tính được thống nhất.

### 6.3. Data quality issue management

Quy trình xử lý vấn đề chất lượng có thể gồm:

1. Phát hiện bằng quy tắc tự động hoặc phản ánh người dùng.
2. Ghi nhận tập dữ liệu, trường, số bản ghi và thời điểm.
3. Phân loại mức độ và tác động.
4. Xác định nguyên nhân tại nguồn, luồng tích hợp hoặc quy trình nhập.
5. Giao owner và thời hạn.
6. Sửa dữ liệu hoặc quy tắc tạo dữ liệu.
7. Kiểm tra lại và xác nhận kết quả.
8. Theo dõi tái diễn và cập nhật tiêu chuẩn.

Không nên chỉ sửa bản ghi cuối cùng nếu nguyên nhân nằm ở hệ thống nguồn hoặc quy trình tích hợp; sai lệch có thể tiếp tục xuất hiện.

### 6.4. Chất lượng phụ thuộc mục đích

Một tập dữ liệu có thể đủ chính xác cho phân tích xu hướng nhưng không đủ chính xác để ra quyết định đối với từng cá nhân. Vì vậy, tiêu chí chất lượng phải gắn với use case và hậu quả nếu dữ liệu sai.

## 7. Mục tiêu về metadata, định nghĩa và nguồn gốc

Metadata là dữ liệu mô tả dữ liệu. Nó giúp người dùng hiểu dữ liệu có ý nghĩa gì, đến từ đâu, ai chịu trách nhiệm và được phép sử dụng thế nào.

### 7.1. Business metadata

Business metadata có thể gồm:

- Tên và định nghĩa nghiệp vụ.
- Chủ sở hữu và steward.
- Miền dữ liệu.
- Quy tắc nghiệp vụ.
- Phân loại và mức độ trọng yếu.
- Mục đích sử dụng.
- Hạn chế và điều kiện chia sẻ.
- Chỉ số chất lượng.

### 7.2. Technical metadata

Technical metadata có thể gồm:

- Tên hệ thống, cơ sở dữ liệu, bảng và trường.
- Kiểu dữ liệu, định dạng và độ dài.
- Khóa chính, khóa ngoại và quan hệ.
- API, schema và phiên bản.
- Vị trí lưu trữ.
- Lịch cập nhật và quy trình xử lý.
- Quyền kỹ thuật và nguồn tạo.

### 7.3. Operational metadata

Operational metadata có thể gồm:

- Thời điểm tải hoặc cập nhật gần nhất.
- Trạng thái job và pipeline.
- Số bản ghi được xử lý.
- Lỗi, cảnh báo và thời gian gián đoạn.
- Lịch sử thay đổi và người thực hiện.
- Kết quả kiểm tra chất lượng.

### 7.4. Data lineage

Data lineage mô tả nguồn gốc và đường đi của dữ liệu qua các hệ thống, bước biến đổi và báo cáo. Lineage hỗ trợ:

- Xác định nguồn dữ liệu của một chỉ số.
- Phân tích tác động khi thay đổi schema.
- Điều tra sai lệch hoặc sự cố.
- Xác định hệ thống và bên nhận bị ảnh hưởng.
- Chứng minh nguồn và phép biến đổi khi kiểm toán.

Ví dụ:

~~~text
CRM source
  -> Customer data pipeline
    -> Validation and deduplication
      -> Customer master dataset
        -> Analytics warehouse
          -> Revenue dashboard
~~~

Sơ đồ cần thể hiện các bước biến đổi quan trọng, không chỉ tên hệ thống. Nếu một báo cáo tổng hợp sai, lineage giúp truy ngược nguồn và logic tạo ra kết quả.

### 7.5. Data catalog

Data catalog là danh mục có thể tìm kiếm các tập dữ liệu, định nghĩa, owner, phân loại, vị trí và thông tin quản trị. Catalog giúp giảm việc tạo bản sao, tăng khả năng tìm kiếm và hỗ trợ thực thi chính sách. Catalog chỉ có giá trị khi metadata được duy trì, owner cập nhật và quyền truy cập được kiểm soát.

## 8. Mục tiêu về bảo mật dữ liệu

Quản trị dữ liệu cần phối hợp với các kiểm soát an toàn thông tin để bảo vệ dữ liệu theo mức rủi ro.

### 8.1. Confidentiality — tính bí mật

Chỉ người hoặc hệ thống được phép mới có thể xem hoặc sử dụng dữ liệu. Biện pháp có thể gồm:

- Phân loại và gắn nhãn dữ liệu.
- Phân quyền theo vai trò và thuộc tính.
- Least privilege và segregation of duties.
- MFA với truy cập nhạy cảm.
- Mã hóa khi truyền và lưu trữ.
- Quản lý khóa và secrets.
- DLP và kiểm soát xuất dữ liệu.
- Rà soát quyền định kỳ.

### 8.2. Integrity — tính toàn vẹn

Dữ liệu phải được bảo vệ khỏi thay đổi trái phép hoặc sai lệch không được phát hiện. Biện pháp có thể gồm:

- Kiểm soát thay đổi và phê duyệt.
- Kiểm tra tính hợp lệ và đối chiếu.
- Nhật ký thay đổi và người thực hiện.
- Chữ ký số hoặc hash khi phù hợp.
- Phân tách quyền nhập, sửa và phê duyệt.
- Sao lưu và kiểm tra khả năng khôi phục.

### 8.3. Availability — tính sẵn sàng

Dữ liệu phải có thể truy cập bởi người được phép khi nghiệp vụ cần. Biện pháp có thể gồm:

- Backup và restore testing.
- Dự phòng và replication.
- Giám sát dịch vụ và dung lượng.
- Kế hoạch phục hồi thảm họa.
- Kiểm soát thay đổi để tránh gián đoạn.
- Xác định RTO/RPO theo mức độ quan trọng.

### 8.4. Accountability — khả năng quy trách nhiệm

Tổ chức cần biết ai truy cập, thay đổi, chia sẻ hoặc phê duyệt dữ liệu. Nhật ký cần có định danh, thời gian, hành động và đối tượng liên quan; được bảo vệ và lưu giữ phù hợp.

### 8.5. Phân tách dữ liệu và môi trường

Dữ liệu sản xuất, thử nghiệm, phát triển và phân tích có thể cần mức bảo vệ khác nhau. Dữ liệu thật không nên được sao chép sang môi trường ít kiểm soát nếu chưa có đánh giá và biện pháp phù hợp. Có thể dùng dữ liệu giả lập, tổng hợp hoặc giảm định danh.

## 9. Mục tiêu về quyền riêng tư và sử dụng dữ liệu có trách nhiệm

Quản trị dữ liệu cần bảo đảm dữ liệu cá nhân được xử lý phù hợp với mục đích, cơ sở và nghĩa vụ áp dụng.

### 9.1. Mục đích và giới hạn sử dụng

Mỗi hoạt động xử lý cần có mục đích xác định. Việc sử dụng dữ liệu cho mục đích mới cần được đánh giá về tính tương thích, cơ sở xử lý, minh bạch và các điều kiện pháp lý liên quan.

### 9.2. Tối thiểu hóa

Chỉ thu thập và sử dụng lượng dữ liệu cần thiết. Tổ chức nên định kỳ xem xét trường dữ liệu không còn cần, dữ liệu trùng và bản sao không có mục đích rõ.

### 9.3. Quyền của cá nhân

Quy trình cần hỗ trợ yêu cầu của cá nhân như truy cập, sửa, xóa hoặc các quyền khác theo luật áp dụng. Cần biết dữ liệu nằm ở đâu, được chia sẻ với ai và có thể cập nhật hoặc xử lý bản sao thế nào.

### 9.4. Minh bạch

Thông tin về mục đích, loại dữ liệu, bên nhận, thời hạn và quyền cần được trình bày dễ hiểu, đúng thời điểm và phù hợp với bối cảnh.

### 9.5. Dữ liệu suy luận và profiling

Kết quả phân tích hoặc hồ sơ suy luận có thể tạo tác động đến cá nhân dù không phải dữ liệu họ trực tiếp cung cấp. Cần đánh giá khả năng nhận diện, thiên lệch, mục đích, mức ảnh hưởng và cơ chế xem xét khi kết quả sai.

### 9.6. Ẩn danh và giả danh

Pseudonymization thay thế định danh trực tiếp nhưng vẫn có thể liên kết lại nếu có thông tin bổ sung. Anonymization hướng đến giảm khả năng nhận diện cá nhân bằng các phương tiện có thể sử dụng hợp lý trong bối cảnh. Không nên coi việc xóa tên hoặc thay mã là ẩn danh hoàn toàn; cần đánh giá khả năng liên kết và tái nhận diện.

## 10. Mục tiêu về vòng đời và lưu giữ dữ liệu

Mỗi tập dữ liệu cần có quy tắc quản lý từ lúc tạo đến khi kết thúc sử dụng.

### 10.1. Tạo và thu thập

- Xác định nguồn và mục đích.
- Chỉ thu thập trường cần thiết.
- Kiểm tra quyền và tính hợp lệ của nguồn.
- Ghi nhận thời điểm, nguồn và phiên bản.
- Thông báo hoặc đáp ứng điều kiện xử lý khi áp dụng.

### 10.2. Lưu trữ và sử dụng

- Chọn nền tảng phù hợp với phân loại.
- Xác định owner, quyền và môi trường.
- Bảo vệ dữ liệu khi truyền, lưu và xử lý.
- Theo dõi chất lượng, thay đổi và truy cập.
- Giám sát việc sử dụng theo mục đích.

### 10.3. Chia sẻ và chuyển giao

- Xác định mục đích và bên nhận.
- Kiểm tra thẩm quyền và cơ sở chia sẻ.
- Giới hạn trường và số lượng dữ liệu.
- Dùng kênh truyền phù hợp.
- Ghi nhận người phê duyệt và thời điểm.
- Quy định trách nhiệm và việc kết thúc quyền truy cập.

### 10.4. Lưu giữ

Thời hạn lưu cần dựa trên mục đích, nghĩa vụ pháp lý/hợp đồng và nhu cầu hoạt động. Không nên giữ dữ liệu vô thời hạn chỉ vì chi phí lưu trữ thấp hoặc có thể hữu ích trong tương lai.

### 10.5. Xóa và tiêu hủy

- Xác định điều kiện kích hoạt xóa.
- Xử lý dữ liệu trên hệ thống chính và bản sao theo chính sách.
- Xem xét backup, log, cache và dữ liệu dẫn xuất.
- Quản lý legal hold hoặc yêu cầu bảo toàn.
- Xác minh kết quả xóa khi cần.
- Lưu bằng chứng ở mức cần thiết mà không tạo thêm bản sao dữ liệu không cần.

### 10.6. Lưu trữ lâu dài và dữ liệu lịch sử

Một số dữ liệu cần được lưu lâu dài để đáp ứng nghĩa vụ hoặc phục vụ mục đích hợp lệ. Cần xác định định dạng, khả năng đọc, quyền truy cập, tính toàn vẹn và kế hoạch di chuyển khi nền tảng cũ hết hỗ trợ.

## 11. Mục tiêu về chia sẻ, tích hợp và sử dụng lại dữ liệu

Chia sẻ dữ liệu có thể tạo giá trị nhưng cũng mở rộng phạm vi rủi ro.

### 11.1. Chia sẻ nội bộ

Chia sẻ giữa các đơn vị cần có mục đích, owner, quyền truy cập và quy tắc sử dụng. Không nên mặc định mọi nhân viên đều có quyền truy cập dữ liệu chỉ vì dữ liệu nằm trong mạng nội bộ.

### 11.2. Chia sẻ với bên thứ ba

Trước khi chia sẻ, cần:

- Xác định dữ liệu và mục đích.
- Xác minh bên nhận và vai trò xử lý.
- Đánh giá rủi ro và năng lực bảo vệ.
- Xác định địa điểm và bên xử lý phụ.
- Ký thỏa thuận phù hợp.
- Giới hạn quyền và thời gian truy cập.
- Theo dõi việc sử dụng và sự cố.
- Quy định hoàn trả, xóa và xác nhận khi kết thúc.

### 11.3. Tích hợp và API

Các luồng tích hợp cần có chủ sở hữu, xác thực, phân quyền, kiểm soát schema, logging, quản lý secrets, giới hạn tốc độ và giám sát lỗi. API không nên cung cấp nhiều trường hoặc quyền hơn nhu cầu của ứng dụng nhận dữ liệu.

### 11.4. Khả năng tương tác

Định nghĩa, định dạng và mã tham chiếu thống nhất giúp các hệ thống trao đổi dữ liệu chính xác. Có thể dùng data standards, master data và reference data để giảm sai lệch. Tuy nhiên, chuẩn hóa cần được quản trị bởi owner và có quy trình thay đổi.

### 11.5. Sử dụng lại dữ liệu

Trước khi dùng dữ liệu cho mục đích mới, cần xem tính tương thích, chất lượng, quyền, hạn chế hợp đồng, tác động quyền riêng tư và khả năng suy luận. Dữ liệu đã được cung cấp cho một đơn vị không có nghĩa mọi đơn vị khác đều được quyền sử dụng.

## 12. Mục tiêu về dữ liệu chủ và dữ liệu tham chiếu

### 12.1. Master data

Master data mô tả các thực thể cốt lõi dùng chung trong nhiều quy trình, chẳng hạn khách hàng, sản phẩm, nhà cung cấp, nhân viên hoặc địa điểm. Quản trị master data hướng đến:

- Định nghĩa thống nhất.
- Nguồn dữ liệu có thẩm quyền.
- Định danh duy nhất.
- Quy trình tạo, sửa và hợp nhất.
- Quy tắc chất lượng.
- Owner và lịch sử thay đổi.

### 12.2. Reference data

Reference data là tập giá trị chuẩn được dùng để phân loại hoặc mã hóa dữ liệu, chẳng hạn mã quốc gia, loại tiền tệ, trạng thái giao dịch hoặc nhóm sản phẩm. Cần có nguồn chuẩn, owner, phiên bản và quy trình cập nhật.

### 12.3. Golden record và nguồn có thẩm quyền

Một tổ chức có thể thiết lập bản ghi chuẩn hoặc nguồn có thẩm quyền cho từng thuộc tính. Không nhất thiết mọi thuộc tính của một thực thể phải đến từ cùng một hệ thống. Cần xác định nguồn chuẩn theo trường, quy tắc giải quyết xung đột và cách đồng bộ đến hệ thống sử dụng.

## 13. Mục tiêu về dữ liệu, phân tích và AI

Việc sử dụng dữ liệu cho báo cáo, mô hình phân tích và AI cần quản trị cả dữ liệu đầu vào, phép biến đổi và kết quả.

### 13.1. Dữ liệu cho báo cáo và quyết định

- Xác định định nghĩa chỉ số và công thức.
- Ghi nhận nguồn dữ liệu và lineage.
- Kiểm tra tính đầy đủ và nhất quán.
- Quản lý thay đổi logic tính.
- Xác định owner phê duyệt báo cáo.
- Lưu giả định và giới hạn của dữ liệu.

### 13.2. Dữ liệu cho mô hình và AI

- Xác định nguồn gốc và quyền sử dụng dữ liệu.
- Kiểm tra chất lượng và mức đại diện.
- Xác định dữ liệu cá nhân hoặc dữ liệu nhạy cảm.
- Giới hạn truy cập và lưu trữ dữ liệu huấn luyện.
- Ghi nhận phiên bản tập dữ liệu và phép biến đổi.
- Đánh giá thiên lệch, rò rỉ dữ liệu và khả năng tái nhận diện.
- Theo dõi thay đổi dữ liệu và hiệu năng mô hình.
- Có quy trình xử lý kết quả sai hoặc gây tác động.

### 13.3. Quản trị đầu ra

Đầu ra của mô hình cũng có thể là dữ liệu cần quản lý. Cần xác định ai được sử dụng, lưu bao lâu, có thể chia sẻ không, có cần giải thích và cơ chế sửa khi sai hay không. Không nên chỉ quản lý dữ liệu đầu vào rồi bỏ qua hồ sơ suy luận và kết quả tự động.

## 14. Mô hình vận hành quản trị dữ liệu

Mô hình vận hành cần xác định cách các quyết định được đưa ra, thực thi và giám sát.

### 14.1. Mô hình tập trung

Một nhóm trung tâm đặt chính sách, tiêu chuẩn và điều phối dữ liệu trên toàn tổ chức. Mô hình này giúp nhất quán nhưng có thể chậm nếu mọi quyết định đều phải chờ một đầu mối.

### 14.2. Mô hình liên bang (federated)

Nhóm trung tâm xác định nguyên tắc và tiêu chuẩn chung; các miền dữ liệu có owner và steward chịu trách nhiệm thực hiện trong phạm vi. Mô hình này cân bằng tính nhất quán với hiểu biết nghiệp vụ tại từng miền, nhưng cần cơ chế giải quyết xung đột và kiểm tra tuân thủ.

### 14.3. Mô hình kết hợp

Một số quyết định được tập trung như phân loại, tiêu chuẩn metadata, yêu cầu bảo mật và nền tảng; các quyết định nghiệp vụ như định nghĩa trường, chất lượng và quyền sử dụng được giao cho owner miền dữ liệu theo khung chung.

### 14.4. Data Governance Council

Hội đồng hoặc diễn đàn quản trị dữ liệu có thể:

- Phê duyệt nguyên tắc và tiêu chuẩn.
- Giải quyết xung đột định nghĩa giữa các miền.
- Ưu tiên dữ liệu trọng yếu và vấn đề chất lượng.
- Xem xét ngoại lệ và rủi ro liên miền.
- Theo dõi chỉ số và hành động cải tiến.
- Báo cáo lãnh đạo về vấn đề cần quyết định.

Hội đồng cần có quyền hạn, thành viên, lịch họp và quy trình ghi quyết định rõ ràng. Không nên tạo hội đồng chỉ để họp báo cáo mà không có quyền giải quyết vấn đề.

## 15. Chính sách, tiêu chuẩn và quy trình quản trị dữ liệu

Một bộ tài liệu quản trị có thể gồm:

### 15.1. Data Governance Policy

Quy định mục tiêu, phạm vi, nguyên tắc, vai trò, quyền quyết định, yêu cầu phân loại, chất lượng, bảo mật, quyền riêng tư, chia sẻ, lưu giữ và giám sát.

### 15.2. Data Classification and Handling Standard

Quy định mức phân loại, tiêu chí, nhãn, cách lưu, truyền, chia sẻ, in, xuất và hủy theo từng mức.

### 15.3. Data Quality Standard

Quy định chiều chất lượng, quy tắc, ngưỡng, tần suất kiểm tra, owner và xử lý sai lệch.

### 15.4. Metadata and Data Catalog Standard

Quy định trường metadata bắt buộc, quy ước định danh, owner, lineage, phiên bản và quy trình cập nhật.

### 15.5. Data Access and Sharing Procedure

Quy định yêu cầu, phê duyệt, cấp quyền, rà soát, chia sẻ nội bộ/bên ngoài, thu hồi và lưu bằng chứng.

### 15.6. Data Retention and Disposal Standard

Quy định thời hạn, điều kiện lưu, legal hold, xóa, ẩn danh, tiêu hủy và xác minh.

### 15.7. Data Issue Management Procedure

Quy định tiếp nhận vấn đề chất lượng, quyền truy cập, sai mục đích, chia sẻ sai, sự cố và hành động khắc phục.

Tài liệu cần có owner, người phê duyệt, phiên bản, ngày hiệu lực và lịch rà soát. Chính sách không nên sao chép chung chung từ mẫu mà không phản ánh mô hình dữ liệu và nghĩa vụ thực tế.

## 16. Quy trình triển khai mục tiêu quản trị dữ liệu

Một cách tiếp cận thực hành có thể gồm các bước:

1. **Hiểu mục tiêu tổ chức:** xác định quyết định và quy trình phụ thuộc dữ liệu.
2. **Lập inventory:** xác định miền, tập dữ liệu, nguồn và hệ thống.
3. **Phân loại:** đánh giá độ nhạy cảm, mức trọng yếu và yêu cầu.
4. **Chỉ định vai trò:** gán owner, steward và custodian.
5. **Đánh giá hiện trạng:** xác định khoảng trống về chất lượng, quyền, bảo mật, metadata và vòng đời.
6. **Đặt mục tiêu:** mô tả kết quả, phạm vi, thời hạn và chỉ số.
7. **Thiết kế chính sách và kiểm soát:** chuyển mục tiêu thành quy tắc và hoạt động.
8. **Triển khai:** cập nhật quy trình, công cụ, hợp đồng và trách nhiệm.
9. **Đo lường:** thu thập dữ liệu về hiệu lực và vấn đề.
10. **Rà soát và cải tiến:** điều chỉnh khi có thay đổi hoặc rủi ro mới.

~~~mermaid
flowchart TD
    A[Chiến lược và nhu cầu nghiệp vụ] --> B[Inventory và phân loại dữ liệu]
    B --> C[Owner, steward và quyền quyết định]
    C --> D[Mục tiêu, chính sách và tiêu chuẩn]
    D --> E[Kiểm soát và quy trình]
    E --> F[Triển khai trên hệ thống và quy trình]
    F --> G[Đo lường, bằng chứng và giám sát]
    G --> H[Rà soát rủi ro và cải tiến]
    H --> D
~~~

### 16.1. Ưu tiên triển khai theo mức rủi ro

Có thể bắt đầu với:

- Dữ liệu cá nhân hoặc nhạy cảm.
- Dữ liệu hỗ trợ quy trình trọng yếu.
- Dữ liệu dùng trong báo cáo tài chính hoặc nghĩa vụ.
- Dữ liệu được chia sẻ với nhiều bên.
- Dữ liệu có vấn đề chất lượng hoặc lịch sử sự cố.
- Dữ liệu khó khôi phục hoặc thay thế.

Sau khi có kết quả ở phạm vi ưu tiên, tổ chức mở rộng mô hình sang các miền khác.

### 16.2. Xác định baseline

Trước khi đặt mục tiêu cải thiện, cần đo hiện trạng: số tập dữ liệu đã biết, tỷ lệ có owner, tỷ lệ có phân loại, số vấn đề chất lượng, phạm vi quyền truy cập, dữ liệu quá hạn lưu và mức bao phủ lineage. Baseline giúp xác định mục tiêu thực tế và đánh giá tiến độ.

## 17. Đo lường hiệu quả quản trị dữ liệu

Chỉ số cần phản ánh kết quả, có định nghĩa rõ và có thể truy xuất nguồn.

| Nhóm mục tiêu | Chỉ số tham khảo | Ý nghĩa |
| --- | --- | --- |
| Ownership | Tỷ lệ tập dữ liệu trọng yếu có owner được chỉ định | Đo mức rõ ràng về trách nhiệm |
| Inventory | Tỷ lệ hệ thống và tập dữ liệu trọng yếu có trong catalog | Đo mức độ biết dữ liệu đang tồn tại ở đâu |
| Classification | Tỷ lệ dữ liệu trọng yếu được phân loại | Đo khả năng áp dụng biện pháp phù hợp |
| Quality | Tỷ lệ bản ghi đạt quy tắc chất lượng | Đo mức phù hợp với mục đích sử dụng |
| Timeliness | Độ trễ cập nhật dữ liệu trọng yếu | Đo khả năng cung cấp dữ liệu đúng lúc |
| Access | Tỷ lệ quyền được rà soát đúng hạn | Đo mức kiểm soát quyền |
| Privacy | Tỷ lệ hoạt động xử lý có mục đích và cơ sở được ghi nhận | Đo mức quản lý hoạt động dữ liệu cá nhân |
| Retention | Số tập dữ liệu quá hạn lưu hoặc chưa có quy tắc | Phát hiện rủi ro lưu giữ |
| Lineage | Tỷ lệ báo cáo trọng yếu truy xuất được nguồn | Hỗ trợ giải thích và kiểm toán |
| Sharing | Tỷ lệ luồng chia sẻ có owner và phê duyệt | Đo kiểm soát chia sẻ |
| Resilience | Tỷ lệ dữ liệu trọng yếu có kiểm thử khôi phục phù hợp | Đo khả năng phục hồi |
| Issue management | Thời gian trung vị xử lý vấn đề dữ liệu | Đo năng lực xử lý sai lệch |

### 17.1. Định nghĩa chỉ số

Mỗi chỉ số nên có:

- Tên và mục tiêu.
- Công thức và mẫu số.
- Phạm vi dữ liệu.
- Nguồn và thời điểm trích xuất.
- Kỳ đo và tần suất.
- Owner.
- Ngưỡng cảnh báo.
- Hành động khi vượt ngưỡng.

Ví dụ, “tỷ lệ tập dữ liệu có owner” cần xác định mẫu số là các tập dữ liệu thuộc phạm vi nào, cách tính tập dữ liệu hợp lệ và nguồn danh mục được sử dụng.

### 17.2. Tránh tối ưu chỉ số hình thức

Tỷ lệ có owner cao không chứng minh owner có thực hiện trách nhiệm. Tỷ lệ đạt chất lượng cao có thể do quy tắc quá dễ. Tỷ lệ xóa đúng hạn cần được kiểm tra cả bản sao và hệ thống phụ. Chỉ số cần được kết hợp với kiểm tra mẫu, bằng chứng và kết quả thực tế.

## 18. Bằng chứng phục vụ quản trị và kiểm toán

Tổ chức cần có khả năng chứng minh mục tiêu quản trị dữ liệu đã được chuyển thành trách nhiệm, quy tắc và hoạt động thực tế.

Bằng chứng có thể gồm:

- Chính sách, tiêu chuẩn và quy trình được phê duyệt.
- Danh mục miền dữ liệu và tập dữ liệu.
- Danh sách Data Owner, Steward và Custodian.
- Data catalog, business glossary và metadata.
- Phân loại dữ liệu và hồ sơ đánh giá trọng yếu.
- Quy tắc chất lượng, kết quả kiểm tra và issue log.
- Data lineage và hồ sơ thay đổi.
- Yêu cầu truy cập, phê duyệt và kết quả rà soát quyền.
- Hồ sơ chia sẻ dữ liệu và đánh giá nhà cung cấp.
- Lịch lưu giữ, yêu cầu xóa và bằng chứng tiêu hủy.
- PIA/DPIA hoặc hồ sơ đánh giá quyền riêng tư khi áp dụng.
- Báo cáo sự cố và hành động khắc phục.
- Dashboard chỉ số và biên bản xem xét của quản lý.
- Quyết định ngoại lệ và chấp nhận rủi ro.

### 18.1. Truy xuất từ mục tiêu đến bằng chứng

~~~text
Data governance objective
  -> Data domain / critical data set
    -> Data owner and steward
      -> Policy / standard / rule
        -> Control ID and operating activity
          -> Evidence ID and source
            -> Metric / test result
              -> Finding / action / risk decision
~~~

### 18.2. Bảo vệ bằng chứng dữ liệu

Bằng chứng có thể chứa dữ liệu cá nhân, thông tin xác thực, cấu hình, lỗ hổng hoặc dữ liệu nghiệp vụ nhạy cảm. Cần phân loại, giảm dữ liệu định danh khi có thể, giới hạn truy cập, bảo vệ tính toàn vẹn và lưu giữ theo mục đích. Không nên tạo thêm bản sao dữ liệu thật chỉ để chứng minh kiểm soát nếu có thể dùng báo cáo hoặc bản trích xuất đã giảm định danh.

## 19. Tình huống thực hành: quản trị dữ liệu khách hàng

Một doanh nghiệp có dữ liệu khách hàng trong CRM, ứng dụng di động, tổng đài và hệ thống thanh toán. Các đơn vị muốn hợp nhất dữ liệu để cải thiện dịch vụ và tạo báo cáo quản trị.

### 19.1. Xác định mục tiêu

Nhóm quản trị dữ liệu thống nhất các mục tiêu:

- Có một định nghĩa chung cho mã khách hàng và trạng thái khách hàng.
- Mỗi tập dữ liệu khách hàng trọng yếu có Data Owner và Steward.
- Dữ liệu dùng cho báo cáo được kiểm tra chất lượng và truy xuất nguồn.
- Quyền truy cập dựa trên vai trò và nhu cầu công việc.
- Dữ liệu cá nhân được sử dụng đúng mục đích và thời hạn.
- Luồng chia sẻ giữa CRM, tổng đài và nền tảng phân tích có owner, phê duyệt và log.

### 19.2. Lập inventory và lineage

Nhóm xác định các nguồn, trường dữ liệu, người dùng, hệ thống tích hợp, kho phân tích và nhà cung cấp. Data lineage ghi nhận cách dữ liệu được chuẩn hóa, hợp nhất và đưa vào dashboard.

### 19.3. Phân loại và giao trách nhiệm

Dữ liệu liên hệ và giao dịch được phân loại theo chính sách. Chủ sở hữu nghiệp vụ chịu trách nhiệm về định nghĩa và mục đích; Data Steward theo dõi chất lượng; IT quản lý nền tảng và quyền kỹ thuật; Security và Privacy tư vấn biện pháp.

### 19.4. Xác định vấn đề

Kiểm tra cho thấy một số hồ sơ trùng, địa chỉ cũ và trường dữ liệu không có định nghĩa thống nhất. Một nhóm phân tích cũng đang nhận bản sao dữ liệu chứa trường không cần cho báo cáo.

### 19.5. Kiểm soát và hành động

- Xác định nguồn chuẩn cho từng thuộc tính.
- Xây quy tắc phát hiện trùng và dữ liệu lỗi thời.
- Giao owner xử lý sai lệch.
- Loại bỏ trường không cần khỏi luồng phân tích.
- Rà soát quyền truy cập và chia sẻ.
- Thiết lập thời hạn lưu và cơ chế xóa.
- Ghi nhận lineage và metadata.

### 19.6. Đo lường

Nhóm theo dõi tỷ lệ hồ sơ trùng, tỷ lệ trường trọng yếu có định nghĩa, tỷ lệ tập dữ liệu có owner, số luồng chia sẻ được phê duyệt và thời gian xử lý issue. Các chỉ số được xem xét hằng tháng; vấn đề vượt ngưỡng được chuyển cho Data Owner và diễn đàn quản trị dữ liệu.

### 19.7. Bằng chứng

Hồ sơ gồm data catalog, business glossary, ma trận owner, quy tắc chất lượng, báo cáo kiểm tra, ma trận quyền, data flow, phê duyệt chia sẻ và biên bản xem xét. Khi kiểm toán, người đánh giá có thể lần từ mục tiêu đến kiểm soát và kết quả thực tế.

Tình huống cho thấy quản trị dữ liệu không chỉ là hợp nhất hệ thống. Giá trị đến từ định nghĩa thống nhất, trách nhiệm rõ, chất lượng được đo và việc sử dụng dữ liệu được kiểm soát.

## 20. Những sai lầm thường gặp

- **Chỉ xem quản trị dữ liệu là dự án công nghệ.** Quyền quyết định và trách nhiệm nghiệp vụ không được xác định.
- **Không gắn mục tiêu với nhu cầu.** Tạo nhiều tài liệu nhưng không giải quyết vấn đề thực tế.
- **Không chỉ định owner.** Vấn đề chất lượng, quyền và chia sẻ không có người chịu trách nhiệm.
- **Nhầm owner với custodian.** Đội kỹ thuật bị giao quyết định nghiệp vụ mà không có thẩm quyền.
- **Phân loại quá đơn giản.** Không phản ánh mức nhạy cảm, trọng yếu và yêu cầu lưu giữ.
- **Chỉ đo chất lượng bằng độ đầy đủ.** Dữ liệu có thể đầy đủ nhưng sai hoặc quá cũ.
- **Thiếu metadata và lineage.** Không thể giải thích nguồn hoặc tác động của thay đổi.
- **Chia sẻ theo sự thuận tiện.** Không xác định mục đích, bên nhận và thời hạn.
- **Chỉ bảo vệ dữ liệu khi lưu trữ.** Bỏ qua truyền, sử dụng, xuất và chia sẻ.
- **Không quản lý bản sao.** Dữ liệu đã xóa ở hệ thống chính vẫn tồn tại trong môi trường khác.
- **Coi dữ liệu đã thay mã là ẩn danh.** Không đánh giá khả năng tái nhận diện.
- **Không đưa dữ liệu suy luận vào phạm vi.** Hồ sơ phân tích và kết quả AI bị bỏ qua.
- **Đặt chỉ số không có mẫu số.** Kết quả không thể so sánh hoặc xác minh.
- **Tạo hội đồng nhưng không có quyền quyết định.** Vấn đề liên miền không được giải quyết.
- **Không cập nhật khi thay đổi.** Dữ liệu, mục đích, hệ thống và nhà cung cấp thay đổi nhưng quy tắc cũ vẫn được áp dụng.

## 21. Tự kiểm tra mục tiêu quản trị dữ liệu

Khi đánh giá chương trình quản trị dữ liệu, hãy tự hỏi:

1. Mục tiêu quản trị dữ liệu có gắn với chiến lược và quy trình trọng yếu không?
2. Có xác định miền dữ liệu và tập dữ liệu trọng yếu không?
3. Dữ liệu có được phân loại theo độ nhạy cảm, mức trọng yếu và yêu cầu không?
4. Mỗi miền hoặc tập dữ liệu trọng yếu có Data Owner và Steward không?
5. Định nghĩa, metadata và nguồn có thẩm quyền có được duy trì không?
6. Chất lượng có quy tắc, ngưỡng, owner và quy trình xử lý vấn đề không?
7. Data lineage có hỗ trợ truy xuất nguồn và phân tích tác động không?
8. Quyền truy cập và chia sẻ có được phê duyệt, rà soát và ghi log không?
9. Dữ liệu cá nhân có mục đích, cơ sở và thời hạn phù hợp không?
10. Có quy tắc lưu giữ, xóa và xử lý bản sao không?
11. Nhà cung cấp và luồng dữ liệu bên ngoài có được quản lý không?
12. Dữ liệu trọng yếu có backup, khôi phục và kiểm thử phù hợp không?
13. Các chỉ số có định nghĩa, nguồn và ngưỡng hành động không?
14. Bằng chứng có thể truy xuất từ mục tiêu đến hoạt động kiểm soát không?
15. Có cơ chế rà soát khi thay đổi công nghệ, mục đích hoặc nghĩa vụ không?

Nếu câu trả lời chưa rõ, cần ghi nhận khoảng trống, xác định owner và đưa vào kế hoạch xử lý theo mức rủi ro.

## Kết luận

Mục tiêu quản trị dữ liệu xác định kết quả tổ chức cần đạt khi quản lý dữ liệu để phục vụ hoạt động, hỗ trợ quyết định và bảo vệ quyền lợi của các bên liên quan. Những mục tiêu cốt lõi gồm gắn dữ liệu với giá trị nghiệp vụ, xác định quyền sở hữu và trách nhiệm, duy trì chất lượng, bảo vệ bí mật, toàn vẹn và sẵn sàng, quản lý quyền riêng tư, truy xuất nguồn gốc, kiểm soát chia sẻ và quản lý toàn bộ vòng đời.

Để mục tiêu trở thành thực tế, tổ chức cần xác định miền và dữ liệu trọng yếu, chỉ định Data Owner, Data Steward và Data Custodian, xây dựng chính sách và tiêu chuẩn, triển khai kiểm soát, đo lường kết quả và lưu bằng chứng. Cách tiếp cận dựa trên rủi ro giúp tập trung nguồn lực vào dữ liệu có tác động lớn, đồng thời duy trì khả năng sử dụng dữ liệu đúng mục đích. Khi mục tiêu, trách nhiệm, kiểm soát và bằng chứng được liên kết với risk register và control register, quản trị dữ liệu trở thành một phần có thể giám sát và giải trình trong hệ thống quản trị rủi ro của tổ chức.
