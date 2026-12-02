# Quyền kiểm tra và yêu cầu bằng chứng

> **Chương:** Bên xử lý và bên thứ ba  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Trọng tâm:** Thiết kế, sử dụng và thực thi quyền kiểm tra (audit/inspection rights) cùng cơ chế yêu cầu bằng chứng (right to request evidence) khi một tổ chức cho nhà xử lý, nhà cung cấp, bên thứ ba hoặc nhà xử lý phụ tiếp cận dữ liệu cá nhân. Người học cần phân biệt **cam kết trên giấy**, **điều kiện pháp lý áp dụng**, **bằng chứng của hoạt động thực tế**, và **khả năng khắc phục khi không đáp ứng**.

Một nền tảng học tập thuê nhà cung cấp CRM để xử lý yêu cầu hỗ trợ. Hợp đồng viết rằng nhà cung cấp “tuân thủ bảo mật và bảo vệ dữ liệu”. Khi khách hàng yêu cầu xóa thông tin hoặc hỏi bên nào đã tiếp cận ticket chứa dữ liệu cá nhân, đội vận hành chỉ có một bản giới thiệu sản phẩm và chứng chỉ bảo mật của tập đoàn nhà cung cấp. Họ không biết chứng chỉ có bao phủ **dịch vụ CRM đang dùng**, quyền hỗ trợ từ xa, các nhà xử lý phụ, cơ chế lưu bản sao hay thời điểm xóa dữ liệu của chính khách hàng hay không.

Một tình huống khác: nhà cung cấp đề nghị khách hàng gửi toàn bộ hồ sơ cá nhân và cấu hình an ninh nội bộ để “chứng minh bên mình đã kiểm tra”. Nếu chấp nhận không giới hạn, quá trình audit có thể **tạo thêm chia sẻ dữ liệu, bản sao và rủi ro quyền riêng tư**, trái với mục đích ban đầu là giảm rủi ro.

**Quyền kiểm tra và yêu cầu bằng chứng** giúp chuyển từ sự tin tưởng dựa trên lời tuyên bố sang **trách nhiệm giải trình có thể kiểm chứng**. Quyền này phải được thiết kế theo vai trò thực tế, luật và hợp đồng, được thực thi dựa trên rủi ro, đồng thời tôn trọng tính bí mật của các bên và nguyên tắc **không thu thập dữ liệu nhiều hơn mức cần thiết để kiểm tra**.

Trong phạm vi mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, kiểm tra bên xử lý phải gắn với toàn bộ vòng đời dữ liệu cá nhân: mục đích hợp lệ, giảm thu thập/chia sẻ, minh bạch, lựa chọn và quyền của chủ thể, Privacy by Design, kiểm soát lưu giữ/xóa, quản lý sự cố và đánh giá tác động.

> **Giới hạn pháp lý:** Tên gọi controller, processor, third party, recipient, subprocessor và các nghĩa vụ kiểm tra khác nhau tùy hệ thống luật. Trong GDPR, Điều 28 là một ví dụ về các yêu cầu liên quan thỏa thuận controller–processor, việc cung cấp thông tin để chứng minh tuân thủ và cho phép/đóng góp vào việc kiểm tra theo điều kiện cụ thể. **Không suy rằng GDPR mặc định áp dụng tại Việt Nam, rằng mọi bên nhận đều có nghĩa vụ audit giống processor, hoặc rằng mọi hợp đồng luôn cho phép vào kiểm tra bất kỳ lúc nào.** Với hoạt động thực tế, phải xác minh pháp luật hiện hành, vai trò, thẩm quyền, điều khoản đã ký, yêu cầu hợp đồng, nghĩa vụ chuyển dữ liệu và các giới hạn chính đáng như an toàn hệ thống, bí mật của khách hàng khác và bảo vệ dữ liệu cá nhân. Đây là tài liệu đào tạo, không phải ý kiến pháp lý cho một trường hợp cụ thể.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **quyền kiểm tra**, **quyền yêu cầu bằng chứng**, **nghĩa vụ hỗ trợ đánh giá** và **quyền thực thi khắc phục/giới hạn xử lý**.
2. Xác định vai trò thực tế của nhà xử lý, nhà xử lý phụ, bên kiểm soát độc lập, các bên cùng kiểm soát và nhóm nội bộ; không áp một quyền audit giống nhau cho mọi bên.
3. Viết điều khoản kiểm tra có phạm vi, tần suất, tình huống kích hoạt, bảo mật, giới hạn truy cập và hành động sau phát hiện.
4. Lập **ma trận yêu cầu bằng chứng** cho mục đích xử lý, chỉ dẫn, phân quyền, mã hóa, log, subprocessor, chuyển dữ liệu, DSR, retention/xóa, sự cố và Privacy by Design.
5. Phân biệt chứng nhận ISO, báo cáo SOC, tự đánh giá, log, cấu hình và kiểm thử thực tế; đánh giá độ tin cậy, phạm vi, kỳ báo cáo, ngoại lệ và khoảng trống.
6. Sử dụng cách tiếp cận **risk-based assurance**, tăng mức kiểm tra khi có dữ liệu nhạy cảm, quy mô lớn, quyền export, sự cố hoặc thay đổi đáng kể.
7. Thực hiện quy trình yêu cầu–tiếp nhận–xác minh–đánh giá khoảng trống–khắc phục–kiểm chứng–đóng hồ sơ.
8. Giữ an toàn chính **bằng chứng audit**, không yêu cầu thô dữ liệu cá nhân, khóa bí mật hoặc thông tin của khách hàng khác khi không cần.
9. Xử lý trường hợp nhà cung cấp không thể/không muốn cung cấp bằng chứng hoặc kết quả mâu thuẫn với lời cam kết.
10. Chuyển kết luận từ báo cáo giấy thành kiểm soát có owner, hạn xử lý, điều kiện tiếp tục chia sẻ và khả năng thực thi quyền của cá nhân.

## 2. Các quyền và khái niệm không nên đánh đồng

### 2.1. Quyền kiểm tra (right to audit/inspect)

Là khả năng được **xem xét, xác minh hoặc đánh giá** hoạt động xử lý dữ liệu và những kiểm soát liên quan theo căn cứ, phạm vi và thủ tục được phép. Kiểm tra có thể gồm:

- Xem tài liệu chính sách, thiết kế và quy trình.
- Đánh giá độc lập hoặc báo cáo kiểm định bên ngoài.
- Trao đổi với người phụ trách.
- Kiểm tra bằng chứng cấu hình, quyền và log ở mức phù hợp.
- Kiểm chứng một luồng dữ liệu hoặc yêu cầu quyền cụ thể.
- Kiểm tra tại chỗ hoặc từ xa trong điều kiện được thỏa thuận/hợp pháp.

**Quyền kiểm tra không tự đồng nghĩa được truy cập production, lấy toàn bộ source code hay tải hồ sơ của mọi khách hàng**. Cần chọn cách kiểm chứng ít xâm lấn nhất vẫn đáp ứng mục tiêu.

### 2.2. Quyền yêu cầu bằng chứng

Là khả năng yêu cầu bên nhận cung cấp **thông tin, hồ sơ, dữ kiện hoặc chứng cứ** thể hiện rằng cam kết và nghĩa vụ được thực hiện. Ví dụ:

- Danh sách subprocessor đang xử lý dữ liệu của dịch vụ.
- Bằng chứng giới hạn quyền truy cập hỗ trợ.
- Báo cáo kiểm tra backup/retention.
- Kết quả xử lý yêu cầu xóa theo mã tham chiếu.
- Mô tả hoạt động mã hóa và quản lý khóa.
- Báo cáo sự cố và bằng chứng khắc phục phù hợp.

Quyền này có thể là một phần của điều khoản audit, của hợp đồng dịch vụ hoặc xuất phát từ nghĩa vụ pháp lý, tùy hoàn cảnh.

### 2.3. Quyền được thông tin khác quyền dùng mọi bằng chứng

Một bên có thể có quyền nhận kết quả kiểm tra hoặc trạng thái xử lý, nhưng không mặc nhiên có quyền nhận toàn bộ danh sách khách hàng khác, sơ đồ bảo mật chi tiết chưa được bảo vệ hoặc dữ liệu cá nhân của nhân viên bên cung cấp. **Bằng chứng phải đúng nội dung cần xác minh và được chia sẻ an toàn.**

### 2.4. Nghĩa vụ chứng minh (accountability)

Một tổ chức cần có khả năng giải trình về **điều đã quyết định, điều đã thực thi và kết quả đã được kiểm chứng** trong phạm vi luật áp dụng. Báo cáo chỉ ghi “Compliant” mà không có nguồn, phạm vi, ngày và phương pháp chưa đủ để đánh giá điều kiện thực tế.

### 2.5. Quyền khắc phục không tự đi theo mọi quyền kiểm tra

Phát hiện một lỗ hổng không có nghĩa người kiểm tra được tự ý sửa hệ thống nhà cung cấp. Hợp đồng/quy trình cần xác định:

- Bên nào chịu trách nhiệm sửa.
- Khi nào phải thông báo hoặc lập kế hoạch.
- Ai kiểm chứng khắc phục.
- Trong điều kiện nào có quyền tạm dừng chia sẻ, hạn chế quyền hoặc chấm dứt.
- Những nghĩa vụ về dữ liệu và quyền cá nhân còn tồn tại sau khi ngừng dịch vụ.

### 2.6. Bằng chứng hiện hữu khác lời cam kết tương lai

| Phát biểu | Giá trị của nó | Điều chưa chứng minh |
| --- | --- | --- |
| “Chúng tôi sẽ xóa dữ liệu sau khi hết hợp đồng” | Cam kết hoặc nghĩa vụ dự kiến | Đã xóa bản sao cụ thể hay chưa |
| “Tất cả nhân viên đều được đào tạo privacy” | Tuyên bố về chương trình | Đào tạo đúng người, đúng kỳ, hiệu quả xử lý |
| “Dịch vụ có chứng nhận ISO” | Tín hiệu hệ thống quản lý theo phạm vi chứng nhận | Mọi luồng xử lý, quyền và xóa đều hoạt động đúng |
| “Chúng tôi không sử dụng dữ liệu cho AI” | Cam kết về mục đích | Kết nối kỹ thuật, log và subprocessor có phù hợp không |
| “Đã gửi lệnh xóa tới vendor” | Có hành động được yêu cầu | Vendor đã xử lý những bản sao thuộc phạm vi chưa |
| “Log không ghi nhận tải xuống” | Một dữ kiện trong phạm vi giám sát | Không có truy cập qua kênh không được log |

## 3. Xác định đúng bên và nguồn quyền kiểm tra

### 3.1. Controller và processor

Trong các khung luật dùng thuật ngữ này, controller thường quyết định mục đích và phương tiện thiết yếu của hoạt động xử lý; processor xử lý dữ liệu theo vai trò và chỉ dẫn phù hợp của controller. Việc kiểm tra có thể phục vụ trách nhiệm của controller trong lựa chọn và giám sát processor, đồng thời thực thi điều khoản hợp đồng và nghĩa vụ pháp lý liên quan.

**Đừng xác định vai trò chỉ bằng tên “vendor”, “nhà cung cấp nền tảng” hoặc một nhãn ở đầu hợp đồng.** Phải xem hoạt động cụ thể, ai quyết định mục đích, dữ liệu được dùng ra sao và ai chịu trách nhiệm.

### 3.2. Nhà xử lý phụ (subprocessor)

Processor có thể sử dụng các bên xử lý phụ để thực hiện dịch vụ. Tùy luật/hợp đồng, có thể có cơ chế cho phép hoặc thông báo về thay đổi subprocessor, trách nhiệm chuyển tiếp nghĩa vụ, giám sát và quyền cung cấp thông tin tương ứng.

Một bên chỉ nói “chúng tôi thuê cloud có bảo mật cao” chưa giải thích **cloud nào, xử lý dữ liệu gì, ở đâu, theo mục đích và thời hạn nào** trong phạm vi có nghĩa vụ công bố hoặc kiểm tra.

### 3.3. Controller độc lập và bên nhận khác

Với một tổ chức nhận dữ liệu để tự quyết định mục đích, nguồn quyền kiểm tra có thể đến từ **thỏa thuận chia sẻ, cơ chế hợp tác, cam kết cụ thể, nghĩa vụ pháp lý hoặc quy định lĩnh vực** khác với quan hệ controller–processor. Không tự gửi yêu cầu “audit toàn bộ hoạt động” chỉ vì hai tổ chức có dữ liệu trao đổi.

### 3.4. Các bên cùng kiểm soát

Khi nhiều bên thực sự cùng quyết định mục đích và phương tiện thiết yếu theo khung luật liên quan, cần xác định **phân công nghĩa vụ giải trình, phối hợp quyền của cá nhân, chia sẻ chứng cứ và xử lý sự cố**. Một cơ chế kiểm tra phù hợp có thể cần được thỏa thuận rõ, không suy từ việc có chung dashboard.

### 3.5. Bên nhận theo nghĩa vụ pháp lý hoặc cơ quan có thẩm quyền

Thông tin cung cấp cho cơ quan hoặc bên có thẩm quyền cần theo đúng căn cứ pháp luật và thẩm quyền, với cơ chế kiểm tra khác. Không mặc định áp DPA và quyền audit processor cho cơ quan nhà nước hay mọi bên nhận hồ sơ theo yêu cầu hợp lệ.

### 3.6. Nhân viên nội bộ và nhà thầu

Người truy cập dữ liệu trong tổ chức thường chịu chính sách nội bộ, IAM, quản trị nhân sự và audit hệ thống. Nhà thầu có thể thuộc đơn vị ngoài, nên cần xem hợp đồng, tài khoản, quyền và khả năng truy cập từ xa. “Người của dự án” không đồng nghĩa không cần phân loại bên nhận và giám sát.

### 3.7. Ma trận nguồn quyền minh họa

| Quan hệ | Câu hỏi về quyền kiểm tra | Cách kiểm chứng điển hình |
| --- | --- | --- |
| Controller → processor | Luật/hợp đồng đòi processor chứng minh và cho phép kiểm tra trong phạm vi nào? | DPA, control evidence, báo cáo độc lập, audit có điều kiện |
| Processor → subprocessor | Processor có quyền giám sát subprocessor và cung cấp kết quả cho controller ra sao? | Thỏa thuận chuyển tiếp nghĩa vụ, báo cáo và xác nhận |
| Hai controller độc lập | Thỏa thuận/lawful disclosure có cơ chế đối soát thông tin và sự cố không? | Thỏa thuận chia sẻ, xác nhận kết quả, kiểm tra theo phạm vi |
| Joint controllers | Ai kiểm tra điều kiện xử lý và nghĩa vụ chung/riêng? | Phân công trách nhiệm, audit phối hợp và hồ sơ quyết định |
| Đội nội bộ | Quyền IAM, nhiệm vụ, audit và kiểm tra độc lập thế nào? | Access review, ticket, log, sampling |
| Cơ quan/bên yêu cầu theo luật | Thẩm quyền yêu cầu và hạn chế tiết lộ là gì? | Quy trình pháp lý và hồ sơ giao nhận phù hợp |

**Không có một quyền “xem bất kỳ dữ liệu nào của bên nhận” tự phát sinh từ việc tổ chức đã chuyển dữ liệu.** Cần đối chiếu căn cứ và thỏa thuận.

## 4. Vì sao quyền audit phải có từ khâu chọn nhà cung cấp?

### 4.1. Khả năng kiểm tra trước khi chia sẻ

Nếu tổ chức đã phụ thuộc hoàn toàn vào vendor rồi mới đề nghị bằng chứng, vendor có thể:

- Không lưu nhật ký theo mức cần.
- Không có khả năng tách dữ liệu theo khách hàng.
- Chỉ cho tải báo cáo marketing chung.
- Không thể chứng minh xử lý quyền xóa trong thời hạn liên quan.
- Không hỗ trợ truy vết subprocessor.
- Từ chối kiểm tra vì hợp đồng chưa quy định.

Đánh giá trước khi ký và trước khi đưa dữ liệu thật giúp **định nghĩa quyền và trách nhiệm có thể thực thi**.

### 4.2. Due diligence và audit định kỳ khác nhau

**Due diligence** xem vendor có đủ điều kiện ban đầu để xử lý không. **Audit định kỳ** kiểm tra cam kết vẫn được đáp ứng khi dịch vụ thay đổi. **Audit theo sự kiện** xem một vấn đề cụ thể sau sự cố, thay đổi hệ thống, khiếu nại hoặc dấu hiệu không phù hợp.

### 4.3. Phạm vi phải theo dịch vụ được mua

Một tập đoàn cung cấp hàng chục dịch vụ có thể có chứng nhận và báo cáo cho một vài đơn vị hoặc vùng. Cần xem **tên pháp nhân, sản phẩm, data center, kỳ báo cáo, subprocessor, control boundary và dịch vụ cụ thể đang xử lý dữ liệu**.

### 4.4. Chuẩn bị quyền trước khi cần gấp

Khi xảy ra sự cố, không nên mới bắt đầu tranh luận “vendor có buộc cung cấp log không?”. Hợp đồng/runbook nên có kênh khẩn, loại bằng chứng cần chia sẻ, thời điểm phản hồi theo luật/hợp đồng và cơ chế phối hợp mà không mặc định các bên phải cung cấp dữ liệu không thuộc thẩm quyền.

### 4.5. Quyền trên giấy phải tương ứng khả năng kỹ thuật

Nếu DPA nói “xóa theo yêu cầu” nhưng kiến trúc lưu dữ liệu chung không phân biệt được người dùng nào thuộc khách hàng nào, việc thực thi có thể khó. Due diligence cần đối chiếu **điều khoản với thiết kế hệ thống và kết quả thử nghiệm hoặc bằng chứng kỹ thuật phù hợp**.

## 5. Phạm vi audit: kiểm tra cái gì và không kiểm tra cái gì?

### 5.1. Kiểm tra liên quan trực tiếp đến dữ liệu cá nhân

Những chủ đề thường có giá trị:

1. Mục đích và chỉ dẫn xử lý.
2. Bản đồ luồng dữ liệu, hệ thống và bên nhận.
3. Phân quyền, tài khoản đặc quyền, hỗ trợ từ xa.
4. Bảo vệ dữ liệu trong truyền, lưu trữ và quản lý khóa.
5. Khả năng ghi nhận và truy vết truy cập/chuyển dữ liệu.
6. Giới hạn thu, dùng, chia sẻ, retention và xóa.
7. Hỗ trợ yêu cầu quyền của cá nhân.
8. Sự cố, thông báo, khoanh vùng và cải tiến.
9. Subprocessor, địa điểm xử lý, thay đổi và chia sẻ tiếp.
10. Kiểm soát khi thử nghiệm, dùng AI hoặc tích hợp SDK.
11. Đào tạo nhân viên có quyền và quản trị thay đổi.
12. Đánh giá tác động/rủi ro khi cần theo pháp luật.

### 5.2. Giới hạn để không tạo rủi ro mới

Một yêu cầu audit không có nghĩa được nhận:

- Mật khẩu, private key, OTP, secret hoặc token live.
- Raw database sản xuất có dữ liệu của khách hàng khác.
- Hồ sơ nhân sự không liên quan mục đích kiểm tra.
- Mọi log chứa payload cá nhân trong nhiều năm.
- Mã nguồn và sơ đồ tấn công chi tiết ngoài nhu cầu đã được xác định.
- Thông tin thương mại bí mật không cần chứng minh điều khoản.

Thay bằng **bản chụp đã che, cấu hình chọn lọc, phiên quan sát có giám sát, báo cáo độc lập hoặc xác nhận theo mẫu**, tùy mức chứng minh cần đạt.

### 5.3. Kiểm tra theo luồng, không chỉ theo công ty

Ví dụ vendor nói “có chính sách xóa dữ liệu”, nhưng luồng cụ thể:

**Tài khoản học viên → CRM ticket → AI summary → công cụ tìm kiếm → backup**

có thể có retention và khả năng xóa khác nhau. Audit cần đối chiếu từng điểm có liên quan thay vì chỉ hỏi “bên bạn có data retention policy không?”.

### 5.4. Tính cần thiết và tính tương xứng của audit

Audit một nhà cung cấp lưu chỉ số kỹ thuật tổng hợp khác với audit nhà cung cấp lưu bệnh án hoặc thông tin thanh toán. Yêu cầu phải tương xứng **loại dữ liệu, quy mô, khả năng ảnh hưởng đến cá nhân, mức truy cập và bằng chứng sẵn có**, tránh vừa quá sơ sài vừa quá xâm lấn.

## 6. Khung đánh giá rủi ro để chọn mức kiểm tra

### 6.1. Các yếu tố đầu vào

| Yếu tố | Cần xem |
| --- | --- |
| Loại dữ liệu | Có dữ liệu nhạy cảm, trẻ em, tài chính, vị trí, hồ sơ cá nhân sâu không? |
| Quy mô | Số người, độ dài lịch sử, tần suất đồng bộ |
| Quyền | Vendor có thể đọc, sửa, export, điều khiển hoặc kết hợp dữ liệu? |
| Mục đích | Chỉ xử lý theo chỉ dẫn hay có mục đích độc lập? |
| Bên nhận thứ cấp | Subprocessor, AI, SDK, cloud, đội hỗ trợ từ xa |
| Vị trí xử lý | Quốc gia/vùng và nghĩa vụ chuyển liên quan |
| Vòng đời | Retention, backup, log, bản sao, kết thúc hợp đồng |
| Lịch sử | Sự cố, phản ánh quyền, sai lệch audit, remediation chậm |
| Thay đổi | Dịch vụ, contract, kiến trúc, quyền, dữ liệu mới |
| Độ minh bạch | Có bằng chứng đáng tin, đủ phạm vi, còn hiệu lực không? |

### 6.2. Ba mức đảm bảo minh họa

| Mức quản trị nội bộ | Ví dụ cách kiểm tra | Khi có thể cân nhắc |
| --- | --- | --- |
| **Cơ bản** | Xác nhận phạm vi, câu hỏi có cấu trúc, bằng chứng chọn lọc | Dữ liệu ít nhạy cảm, quyền rất giới hạn, thay đổi thấp |
| **Tăng cường** | Báo cáo độc lập đúng phạm vi, kiểm tra control, walkthrough, test quyền/xóa, review subprocessor | Dữ liệu có định danh, lưu lâu, quyền truy cập rộng hơn |
| **Chuyên sâu hoặc theo sự kiện** | Audit có kế hoạch, sampling kiểm soát, kiểm chứng remediation, phối hợp kiểm tra tại chỗ/từ xa theo thỏa thuận | Dữ liệu nhạy cảm, quy mô lớn, sự cố, sai lệch nghiêm trọng hoặc thay đổi đáng kể |

Các mức là công cụ sắp xếp công việc, **không phải ngưỡng pháp lý hay cách miễn nghĩa vụ**. Có thể cần thẩm định chuyên sâu cho một sự kiện chỉ liên quan một cá nhân nếu hậu quả tiềm tàng rất lớn.

### 6.3. Không lấy điểm số làm quyết định cuối

Chấm Likelihood × Impact có thể hỗ trợ ưu tiên, nhưng **không tự biến hoạt động thiếu cơ sở hợp lệ thành được phép**. Một báo cáo chứng nhận cũng không làm biến mất nghĩa vụ thông tin, quyền của cá nhân hoặc điều kiện chuyển dữ liệu.

### 6.4. Sự kiện kích hoạt audit bất thường

Ví dụ:

- Sự cố tiết lộ hoặc nghi ngờ truy cập sai phạm vi.
- Vendor chậm thực hiện yêu cầu quyền hoặc không xác minh được xóa.
- Thêm AI/subprocessor hoặc đổi nơi xử lý.
- Báo cáo đánh giá độc lập có ngoại lệ nghiêm trọng.
- Kết quả quét cho thấy dữ liệu đi tới endpoint ngoài danh mục.
- Việc sử dụng dịch vụ mở rộng từ log kỹ thuật sang dữ liệu sức khỏe.
- Hợp đồng sắp hết hạn hoặc chuyển nhà cung cấp.
- Có yêu cầu từ cơ quan có thẩm quyền theo luật áp dụng.

### 6.5. Rủi ro đối với cá nhân là trọng tâm

Đừng chỉ đánh giá “doanh nghiệp bị phạt bao nhiêu”. Cần xem cá nhân có thể bị **lộ thông tin sức khỏe, tổn thất tài chính, chiếm đoạt tài khoản, theo dõi, phân biệt đối xử, quấy rối hoặc khó thực hiện quyền**. Đây là cơ sở xác định độ sâu kiểm tra và thứ tự khắc phục.

## 7. Bằng chứng: từ lời tuyên bố đến hành vi thực tế

### 7.1. Thang độ tin cậy của chứng cứ

Có thể xem xét các loại:

1. **Tuyên bố marketing:** Cho biết vendor tự giới thiệu gì, nhưng hiếm khi đủ độc lập và đặc thù.
2. **Tự đánh giá có người chịu trách nhiệm:** Tốt hơn lời quảng cáo nhưng cần đối chiếu.
3. **Chính sách/quy trình:** Thể hiện thiết kế và trách nhiệm; chưa chứng minh đã thực thi.
4. **Bằng chứng vận hành:** Access review, change ticket, log đã giảm, kết quả test, xác nhận xóa theo phạm vi.
5. **Báo cáo độc lập:** Có phương pháp, phạm vi, kỳ kiểm tra và kết luận của bên đánh giá.
6. **Kiểm chứng trực tiếp trong giới hạn an toàn:** Quan sát luồng, test có kiểm soát hoặc kiểm tra mẫu theo hợp đồng/quy chế.

**Thứ tự này không phải cấp bậc tuyệt đối.** Báo cáo độc lập cũ sai phạm vi có thể ít giá trị hơn một bằng chứng vận hành mới đúng câu hỏi. Một screenshot cấu hình cũng không chứng minh cơ chế chạy đúng trong mọi trường hợp.

### 7.2. Sáu chiều của bằng chứng tốt

| Chiều | Câu hỏi |
| --- | --- |
| **Phạm vi** | Chứng cứ bao phủ đúng dịch vụ, vùng, bên xử lý và control không? |
| **Thời điểm** | Còn hiệu lực, phản ánh cấu hình hiện tại, có gap sau kỳ báo cáo không? |
| **Nguồn** | Ai tạo, có độc lập, có quyền và chuyên môn không? |
| **Tính liên hệ** | Chứng cứ trả lời đúng yêu cầu hay chỉ gần chủ đề? |
| **Tính toàn vẹn** | Có mã phiên bản, dấu thời gian, reference, người xác nhận và lịch sử thay đổi không? |
| **Khả năng kiểm chứng** | Có thể đối chiếu, sampling hoặc tái kiểm tra kết luận ở mức hợp lý không? |

### 7.3. Chứng cứ cho control design và control effectiveness

**Thiết kế kiểm soát (design):** “Chính sách yêu cầu thu hồi quyền vendor sau khi hợp đồng hết hạn.”

**Hiệu lực vận hành (operating effectiveness):** “Các lần kết thúc dự án được lấy mẫu có ticket thu hồi quyền, thời điểm, kết quả IAM và ngoại lệ đã xử lý.”

Nếu chỉ có một tài liệu chính sách, chưa có bằng chứng vận hành, hãy ghi **“thiết kế được mô tả, hiệu lực chưa được xác minh”**, không tự đánh dấu tuân thủ đầy đủ.

### 7.4. Kết quả audit phải có giới hạn rõ

Một kết luận cần ghi:

- Mục tiêu kiểm tra.
- Hệ thống và khoảng thời gian đã kiểm.
- Bằng chứng/sampling được dùng.
- Control đạt/chưa đạt/chưa đủ dữ kiện.
- Ngoại lệ, ảnh hưởng với cá nhân và mức bất định.
- Người quyết định khắc phục, hạn và cách xác minh lại.

**Không biến sự thiếu chứng cứ thành kết luận “không có rủi ro”.**

## 8. Chứng nhận, báo cáo SOC và đánh giá độc lập

### 8.1. ISO và các hệ thống quản lý

Chứng nhận ISO/IEC 27001 có thể là tín hiệu về hệ thống quản lý an toàn thông tin trong **phạm vi chứng nhận**; các tiêu chuẩn/chứng nhận privacy khác có thể liên quan tùy hệ thống và phiên bản. Khi nhận bằng chứng, cần kiểm tra:

- Pháp nhân và địa chỉ/phạm vi trên chứng nhận.
- Dịch vụ, sản phẩm, vùng, hệ thống nào thực sự nằm trong scope.
- Ngày phát hành, hết hạn và trạng thái kiểm tra giám sát.
- Tổ chức đánh giá/chứng nhận có phù hợp và đáng tin cậy không.
- Phạm vi có bao trùm subprocessor hoặc bên phụ không.
- Những yêu cầu dữ liệu cá nhân cụ thể còn phải kiểm tra riêng.

**Chứng nhận một hệ thống quản lý không phải lời bảo đảm mọi hành động xử lý dữ liệu đều hợp pháp hoặc không có sự cố.**

### 8.2. SOC 2 Type 1 và Type 2

Trong một số chương trình đánh giá:

- **Type 1** thường tập trung vào mô tả hệ thống và thiết kế kiểm soát ở một thời điểm.
- **Type 2** thường bao gồm đánh giá việc vận hành kiểm soát trong một giai đoạn xác định.

Khi xem báo cáo, cần đọc **phạm vi, ngày/kỳ, ngoại lệ, ý kiến kiểm toán, kiểm soát của nhà cung cấp phụ và các kiểm soát thuộc trách nhiệm khách hàng**. Đừng chỉ nhận một hình logo “SOC 2” mà không biết dịch vụ đang dùng có nằm trong phạm vi.

### 8.3. Shared responsibility và CUECs

Một số báo cáo cho biết **Complementary User Entity Controls** hoặc những trách nhiệm tương đương mà khách hàng phải tự triển khai, ví dụ cấu hình MFA, quản lý role, giới hạn export và retention. Vendor có báo cáo tốt **không chứng minh khách hàng đã cấu hình dịch vụ đúng**.

### 8.4. Khoảng trống giữa các kỳ báo cáo

Nếu báo cáo kết thúc nhiều tháng trước và dịch vụ có thay đổi đáng kể, có thể cần thông tin cầu nối/cập nhật về thay đổi, sự cố và remedations. Một **bridge letter** nếu được cung cấp có thể hỗ trợ hiểu khoảng trống, nhưng **không tự có giá trị như một cuộc kiểm toán độc lập cho khoảng thời gian chưa được kiểm**.

### 8.5. Penetration test và scan report

Một báo cáo pentest có thể hỗ trợ đánh giá an ninh ứng dụng trong phạm vi đã thử. Nhưng nó không tự chứng minh:

- Dữ liệu được dùng đúng mục đích.
- Người dùng được thông tin minh bạch.
- Vendor đã xóa dữ liệu theo yêu cầu.
- Mọi subprocessor đã được đánh giá.
- Quyền của cá nhân được xử lý đúng.

Không yêu cầu toàn bộ chi tiết khai thác dễ làm hại hệ thống nếu một **bản tóm tắt phạm vi, phát hiện, remediation và kết quả retest** đủ cho mục tiêu và phù hợp thỏa thuận.

### 8.6. Độ tin cậy không chỉ dựa trên nhãn báo cáo

Báo cáo SOC/ISO có giá trị trong phạm vi nhất định, nhưng với câu hỏi cụ thể “ticket đã được xóa khỏi CRM và hệ thống AI phụ chưa?”, một **bằng chứng xử lý theo mã hồ sơ, log sự kiện đã giảm dữ liệu và xác nhận phạm vi** có thể trực tiếp hơn.

## 9. Nhóm bằng chứng về mục đích, chỉ dẫn và chia sẻ dữ liệu

### 9.1. Mục đích xử lý

Một nhà xử lý cần thể hiện **họ xử lý dữ liệu của tổ chức để thực hiện chức năng nào**, các mục đích bị cấm và cơ chế phát hiện sử dụng sai. Tùy vai trò/luật/hợp đồng, bằng chứng có thể gồm:

- Phạm vi dịch vụ và mục đích trong thỏa thuận.
- Tài liệu phân loại hoạt động của dịch vụ.
- Thiết kế xử lý dữ liệu, sơ đồ nhập/xuất và data contract.
- Hồ sơ phê duyệt các chức năng phụ như phân tích, AI hoặc marketing.
- Kiểm soát kỹ thuật ngăn dữ liệu dùng cho tenant/mục đích khác.

Ví dụ vendor email có thể được chỉ định chỉ gửi thư giao dịch. Nếu chính vendor dùng email để xây hồ sơ quảng cáo riêng, cần đánh giá **vai trò, mục đích và điều kiện** thay vì chỉ hỏi họ có policy chung về “bảo vệ dữ liệu” hay không.

### 9.2. Chỉ dẫn xử lý

Trong quan hệ processor khi có nghĩa vụ tuân thủ chỉ dẫn, nên xem:

- Chỉ dẫn được truyền qua kênh nào và ai có quyền ban hành?
- Những yêu cầu thay đổi cấu hình/xuất/xóa có cần kiểm tra thẩm quyền không?
- Có log hoặc ticket ghi nhận chỉ dẫn và việc hoàn tất không?
- Nếu chỉ dẫn gây nghi ngờ trái luật, có cơ chế báo, xem xét và phối hợp theo nghĩa vụ tương ứng không?
- Nhà xử lý phụ có nhận chỉ dẫn trong phạm vi nào?

Một API cho phép người bất kỳ gửi yêu cầu xóa tài khoản không phải bằng chứng tốt về cơ chế thực hiện chỉ dẫn hợp lệ.

### 9.3. Sơ đồ bên nhận và dòng dữ liệu

Yêu cầu **bản đồ luồng đủ để biết bên nào nhận trường nào, vì sao, qua kênh nào, ở vùng nào**. Không nhất thiết yêu cầu toàn bộ sơ đồ mạng bí mật; có thể dùng biểu đồ luồng và danh mục hệ thống được giảm chi tiết.

### 9.4. Tiếp cận dữ liệu bởi nhân sự của vendor

Nếu nhân viên nhà cung cấp hỗ trợ từ xa, bằng chứng nên cho biết:

- Khi nào quyền được cấp và kết thúc?
- Vai trò nào có thể xem/export dữ liệu?
- Có yêu cầu nhiệm vụ/ticket không?
- Có cơ chế phê duyệt, MFA và audit phù hợp không?
- Có quyền đặc biệt/break-glass, khi nào dùng và rà soát ra sao?
- Có cơ chế hạn chế truy cập của người không thuộc dự án/địa điểm chưa được duyệt không?

Không yêu cầu tên thật và hồ sơ riêng của toàn bộ nhân viên nếu chỉ cần bằng chứng **quy trình cấp/thu hồi quyền, mẫu kiểm tra và người chịu trách nhiệm**.

## 10. Nhóm bằng chứng về an ninh và cấu hình kỹ thuật

### 10.1. Quản lý danh tính và quyền truy cập

Bằng chứng phù hợp có thể là:

- Chính sách và workflow IAM.
- Bảng role/scope đối với dữ liệu khách hàng.
- Mẫu ticket cấp/quản lý quyền đã được che.
- Kết quả rà soát định kỳ tài khoản đặc quyền.
- Bằng chứng vô hiệu hóa tài khoản nhân viên rời dự án.
- Tài liệu thực thi MFA và quản lý session.
- Kiểm tra truy cập theo tenant và object.

**Một screenshot “MFA enabled” không chứng minh mọi tài khoản service và đường truy cập ngoại lệ đều được bảo vệ.** Cần nhìn vào **phạm vi bao phủ và các ngoại lệ**.

### 10.2. Bảo vệ dữ liệu trong truyền và lưu

Yêu cầu câu trả lời về:

- Các kênh truyền, endpoint và cơ chế bảo vệ.
- Chính sách mã hóa at-rest/in-transit trong phạm vi dịch vụ.
- Ai quản lý khóa, quyền giải mã, vòng đời khóa và truy cập phục hồi.
- Cách dữ liệu lưu ở backup, snapshot, log và tệp tạm.
- Cách cấu hình default bảo vệ ở tenant.

Không yêu cầu vendor **gửi private key, token sống hoặc bí mật cấu hình có thể khai thác** để chứng minh họ dùng mã hóa.

### 10.3. Phân tách khách hàng (tenant isolation)

Với SaaS đa thuê, cần kiểm chứng **tenant A không thể đọc dữ liệu tenant B**, bao gồm:

- API/resource authorization.
- Tệp xuất và object storage.
- Search index và cache.
- AI retrieval/index nếu có.
- Backup/restore và quyền hỗ trợ.
- Logs và analytics có thể liên kết nhiều tenant.

Bằng chứng có thể là mô tả thiết kế kiểm soát, kết quả kiểm thử giả định/sampling, báo cáo đánh giá độc lập và những sai lệch đã khắc phục. Không cần yêu cầu bản sao dữ liệu thật của tenant khác.

### 10.4. Logging, monitoring và truy vết

Một hệ thống cần khả năng xác minh thao tác quan trọng: ai, khi nào, trong phạm vi nào và kết quả ra sao. Nhưng **log có thể chứa PII**. Bằng chứng audit nên dùng:

- Mã phiên/ticket/dataset.
- Nhóm tài nguyên và loại hành động.
- Dấu thời gian và trạng thái.
- Chỉ số hoặc kết quả đã giảm.
- Báo cáo kiểm tra/đối soát.

Tránh đính **raw request body, mật khẩu, OTP, nội dung tin nhắn cá nhân hoặc ảnh hồ sơ** chỉ để minh chứng rằng log tồn tại.

### 10.5. Quản lý lỗ hổng và thay đổi

Có thể yêu cầu:

- Chính sách quét và phân loại lỗ hổng.
- Tóm tắt phạm vi pentest hoặc đánh giá độc lập.
- Số lượng và mức độ phát hiện còn mở trong phạm vi liên quan.
- Kế hoạch và bằng chứng retest.
- Quy trình review khi đổi quyền, schema, SDK hoặc cloud region.
- Cơ chế rollback, chặn dữ liệu đã gửi và xử lý hậu quả.

**Không phải mọi phát hiện pentest đều chứng minh lỗi privacy**, nhưng lỗi quyền, lộ bí mật, chia sẻ sai tenant hoặc khả năng export rộng có thể gây hậu quả trực tiếp với dữ liệu cá nhân.

## 11. Nhóm bằng chứng về minh bạch, quyền và vòng đời dữ liệu

### 11.1. Hỗ trợ yêu cầu quyền của chủ thể

Khi nhà xử lý tham gia phản hồi yêu cầu truy cập, đính chính, xóa, hạn chế hoặc quyền khác, bằng chứng nên trả lời:

- Có kênh nhận yêu cầu hợp lệ từ tổ chức chịu trách nhiệm không?
- Có xác thực nguồn yêu cầu để tránh thao tác sai tài khoản?
- Có xác định được mọi bản sao nằm trong phạm vi không?
- Có thực hiện qua database, cache, search index, queue, vendor phụ và backup theo chính sách không?
- Có ghi trạng thái từng bước và ngoại lệ phù hợp không?
- Có kết quả đủ để tổ chức phản hồi chính xác cho cá nhân không?

**Không dùng một màn hình “request completed” làm bằng chứng duy nhất**, khi sự kiện có thể chỉ là “đã đưa vào queue”.

### 11.2. Bằng chứng xóa và retention

| Câu hỏi | Bằng chứng gợi ý | Giới hạn cần nêu |
| --- | --- | --- |
| Chính sách lưu bao lâu? | Lịch retention theo loại dữ liệu/nguồn | Chính sách chưa chứng minh đã thực thi |
| Có xóa theo lịch không? | Báo cáo job, kết quả và exception | Job thành công chưa chứng minh mọi bản sao |
| Gói dữ liệu của một khách đã xóa? | Mã yêu cầu, kết quả các nguồn, xác nhận có phân quyền | Có thể còn ngoại lệ luật/backup riêng |
| Vendor phụ đã được xử lý? | Xác nhận/đối soát từ bên phụ theo phạm vi | Cần xem quyền và bằng chứng mà vendor chính có |
| Có ngăn tái tạo sau restore? | Quy trình/test restore, suppression/replay control | Test cũ chưa chứng minh cấu hình hiện tại |
| Khi chấm dứt hợp đồng? | Kế hoạch return/delete, revocation và xác nhận | Link bị thu hồi không xóa bản sao tải trước |

### 11.3. Lưu dữ liệu trong backup

Không tự yêu cầu “xóa vật lý ngay mọi bản backup” nếu kiến trúc hoặc nghĩa vụ thực tế cần cơ chế vòng đời riêng; cũng không chấp nhận “backup giữ mãi” nếu không có căn cứ. Cần biết:

- Mục đích dự phòng và hạn lưu.
- Phân quyền vào backup.
- Khi khôi phục, cách xử lý dữ liệu đã phải xóa/hạn chế.
- Bản sao có được dùng cho mục đích khác không.
- Phương pháp kiểm chứng chính sách backup được thực thi.

### 11.4. Minh bạch đối với cá nhân

Vendor có thể cần cung cấp danh mục nhóm bên nhận, nơi xử lý, hoạt động và chính sách để tổ chức soạn thông báo chính xác. Không được dùng **nội dung giới thiệu sản phẩm** thay cho bản đồ dữ liệu thực. Khi vendor bật tính năng mới, thay subprocessor hoặc mở quyền hỗ trợ, cần xem có thay đổi thông báo/điều kiện xử lý theo luật không.

### 11.5. Quản lý lựa chọn và rút lại

Nếu hoạt động chia sẻ cho vendor phụ thuộc lựa chọn hoặc điều kiện riêng, kiểm tra:

- Cách dữ liệu trạng thái đến vendor.
- Cổng chặn luồng trước khi đủ điều kiện.
- Việc dừng queue, batch, SDK và retry khi trạng thái đổi.
- Dữ liệu đã nhận trước đó được xử lý thế nào trong phạm vi nghĩa vụ.
- Cách phát hiện sử dụng trái phạm vi.

Chứng cứ cần liên hệ với **các kênh xử lý thật**, không chỉ ảnh checkbox trên trang web.

### 11.6. Nghĩa vụ hỗ trợ đánh giá tác động

Trong những hoạt động cần PIA/DPIA hoặc đánh giá khác theo luật, tổ chức có thể cần thông tin kỹ thuật và rủi ro từ vendor để hoàn tất đánh giá. Vendor không tự đưa ra quyết định thay chủ thể có trách nhiệm theo luật; họ có thể cung cấp sơ đồ, nhóm dữ liệu, biện pháp, subprocessor, quyền và hạn chế làm đầu vào.

## 12. Nhóm bằng chứng về sự cố, phục hồi và phối hợp

### 12.1. Sự cố không nhất thiết là một cuộc tấn công

Sự kiện có thể gồm:

- Email hoặc tệp dữ liệu gửi nhầm.
- Tài khoản vendor xem hồ sơ sai tenant.
- API bị cấu hình public.
- Tập dữ liệu thử bị đưa ra môi trường có quyền rộng.
- SDK gửi thông tin ngoài phạm vi lựa chọn.
- AI summary chứa dữ liệu nhạy cảm được chia sẻ cho người ngoài.
- Backup restore tái tạo dữ liệu đã phải xóa.

### 12.2. Bằng chứng của năng lực ứng phó

Không chỉ cần policy incident. Có thể cần:

- Kênh thông báo và danh sách vai trò liên hệ.
- Quy trình phân loại, khoanh vùng, bảo toàn chứng cứ.
- Thử nghiệm diễn tập hoặc đánh giá sau sự cố.
- Mẫu báo cáo tối thiểu đủ để khách hàng quyết định nghĩa vụ.
- Cơ chế phối hợp khi sự kiện liên quan subprocessor.
- Kết quả sửa nguyên nhân và kiểm chứng không lặp.

### 12.3. Báo cáo sự cố phải phân biệt điều biết và điều chưa biết

Ví dụ báo cáo có thể ghi:

> “Hệ thống ghi nhận 17 lượt truy cập tới endpoint thuộc tenant khác trong khoảng thời gian điều tra. Hiện mới xác minh được các trường có thể trả về theo schema; chưa có đủ chứng cứ để kết luận mọi response đã được tải xuống. Đã vô hiệu hóa endpoint cũ và đang kiểm tra log phụ, các bước thông báo được thẩm định theo quy trình.”

Không cần sao chép toàn bộ 17 response chứa dữ liệu cá nhân vào thư trao đổi audit nếu có thể dùng **mã sự kiện, số lượng và phạm vi**.

### 12.4. Thời hạn báo cáo sự cố

Thời hạn, nội dung, người nhận và ngưỡng thông báo khác nhau theo luật/hợp đồng. Thỏa thuận có thể quy định vendor cần **báo đủ sớm để tổ chức có thời gian thực hiện nghĩa vụ của mình**, nhưng không được tuyên bố một mốc chung là luật áp dụng cho mọi quốc gia. Nếu nghĩa vụ luật định bắt buộc nghiêm ngặt hơn hợp đồng, cần theo quy định bắt buộc.

### 12.5. Khắc phục trong thời gian sự cố

Trong một incident, audit có thể diễn ra song song với khoanh vùng. Cần phối hợp để **không tăng truy cập trái phép, không phá chứng cứ và không trì hoãn hành động cần thiết** chỉ vì đang chờ bản báo cáo audit hoàn hảo.

## 13. Kiểm tra nhà xử lý phụ và chuỗi bên thứ ba

### 13.1. Chia sẻ tiếp là một phần của hồ sơ

Một CRM có thể dùng:

**CRM chính → Cloud hosting → Email delivery → AI summarization → Subcontracted support**

Không có nghĩa tất cả mắt xích đều nhận mọi trường. Cần xác định **bên nào có thể tiếp cận loại dữ liệu nào**, qua luồng nào, trong phạm vi và thời hạn nào.

### 13.2. Yêu cầu bằng chứng về chuỗi xử lý

| Chủ đề | Nội dung cần kiểm chứng |
| --- | --- |
| Danh mục subprocessor | Những bên đang thực tế có vai trò liên quan đến dịch vụ |
| Mục đích và phạm vi | Dữ liệu/hoạt động nào chuyển cho từng bên |
| Thẩm quyền sử dụng | Điều kiện cho phép/thông báo/đánh giá khi luật/hợp đồng yêu cầu |
| Nghĩa vụ chuyển tiếp | Bên chính ràng buộc và giám sát bên phụ thế nào |
| Vùng xử lý | Dữ liệu lưu hoặc truy cập từ những nơi nào |
| Sự cố | Bên phụ báo cho bên chính và khách hàng ra sao |
| Quyền chủ thể | Yêu cầu sửa/xóa/tra cứu đến bên phụ thế nào |
| Kết thúc | Thu hồi quyền, return/delete và bằng chứng khi cần |

### 13.3. Không tự đòi truy cập trực tiếp mọi subprocessor

Tùy hợp đồng, luật và mô hình cung cấp dịch vụ, quyền kiểm tra có thể được thực hiện qua **vendor chính cung cấp thông tin, báo cáo độc lập, audit theo phạm vi hoặc quyền phối hợp**, chứ không mặc định khách hàng có quyền vào hệ thống của từng nhà cung cấp phụ. Nếu cần quyền rộng hơn, phải thẩm định và thỏa thuận trước.

### 13.4. Thay đổi không được âm thầm vượt giới hạn

Thêm AI, thay cloud region, thuê hỗ trợ từ nước khác hoặc mở dịch vụ mới có thể ảnh hưởng:

- Loại dữ liệu và bên nhận.
- Mục đích xử lý và dùng tiếp.
- Điều kiện thông báo/chuyển dữ liệu.
- Quyền truy cập và dữ liệu lưu.
- Hồ sơ PIA/DPIA hoặc đánh giá nhà cung cấp.

Hợp đồng nên có **trigger kiểm tra lại** phù hợp, cùng khả năng đánh giá và phản hồi của bên nhận dữ liệu.

### 13.5. Nghĩa vụ vendor chính không tự biến mất

Nếu subprocessor gây ra sai lệch, việc “đó là bên phụ” không tự miễn nghĩa vụ của các bên theo luật/hợp đồng. Cần xác định trách nhiệm thực tế, đường báo cáo và biện pháp khắc phục, tránh kết luận mọi bên luôn có cùng nghĩa vụ như nhau.

## 14. Bằng chứng về nơi xử lý và chuyển dữ liệu xuyên biên giới

### 14.1. Địa điểm server chưa đủ

Một vendor nói “dữ liệu đặt ở Việt Nam”, nhưng đội hỗ trợ nước khác có quyền đăng nhập, hệ thống AI chạy ở vùng khác hoặc subprocessor lưu log ngoài khu vực. Cần phân biệt:

- Nơi lưu chính.
- Nơi xử lý dự phòng/backup.
- Nơi hỗ trợ từ xa có thể truy cập.
- Nơi SDK hoặc telemetry trực tiếp gửi dữ liệu.
- Nơi nhà xử lý phụ xử lý.

### 14.2. Yêu cầu bằng chứng thích hợp

Có thể yêu cầu:

1. Danh mục vùng lưu và truy cập theo loại dữ liệu.
2. Nhóm subprocessor, vai trò và nơi xử lý.
3. Sơ đồ data flow được giảm chi tiết nhạy cảm.
4. Điều kiện và cơ chế chuyển dữ liệu theo pháp luật áp dụng.
5. Những trường hợp remote support/break-glass và kiểm soát.
6. Trigger khi đổi region, quyền hoặc nhà xử lý phụ.
7. Hồ sơ đánh giá/bảo đảm cần thiết theo luật hoặc hợp đồng, trong phạm vi được phép chia sẻ.

### 14.3. Không tự suy yêu cầu pháp lý từ một tên quốc gia

Khái niệm chuyển dữ liệu, phạm vi chủ thể, thủ tục, điều kiện bảo đảm và ngoại lệ khác nhau theo luật và hoạt động. Một báo cáo audit chỉ ra vùng xử lý **không tự kết luận chuyển là hợp pháp hay bị cấm**; cần ý kiến chuyên môn dựa trên luật hiện hành và hợp đồng thực tế.

### 14.4. Bằng chứng phải được cập nhật sau thay đổi

Một sơ đồ từ năm trước có thể không phản ánh subprocessor vừa được bật. Yêu cầu xác nhận **phiên bản, thời điểm, thay đổi gần đây** và rà soát lại khi vendor thông báo chuyển vùng.

## 15. Điều khoản audit và yêu cầu bằng chứng trong hợp đồng

### 15.1. Thành phần nên làm rõ

| Nội dung | Vì sao cần |
| --- | --- |
| **Đối tượng** | Dịch vụ, dữ liệu, tổ chức/pháp nhân và vai trò thuộc quyền kiểm tra |
| **Mục tiêu** | Chứng minh nghĩa vụ bảo vệ dữ liệu và điều khoản cụ thể |
| **Phương thức** | Báo cáo độc lập, tài liệu, đánh giá từ xa, audit tại chỗ khi phù hợp |
| **Tần suất** | Chu kỳ hoặc trigger sau sự kiện theo rủi ro |
| **Thông báo trước** | Đủ thời gian chuẩn bị, trừ trường hợp có nghĩa vụ hoặc sự kiện khẩn đặc thù |
| **Người thực hiện** | Khách hàng, bên độc lập được chỉ định, điều kiện năng lực và bảo mật |
| **Bảo mật** | NDA, dữ liệu của khách khác, bí mật hệ thống, phạm vi quyền |
| **Bằng chứng** | Loại thông tin, format, phạm vi, kênh và thời hạn phản hồi phù hợp |
| **Giới hạn** | Không gây gián đoạn, không truy cập ngoài phạm vi, hạn chế tác hại |
| **Chi phí** | Ai trả trong trường hợp thường lệ, đặc biệt hoặc lỗi đã xác minh |
| **Phát hiện** | Cách phân loại, xác nhận và phản hồi |
| **Khắc phục** | Owner, kế hoạch, mốc, retest và điều kiện chấp nhận |
| **Quyền can thiệp** | Tạm dừng, hạn chế chia sẻ/chấm dứt theo hợp đồng và luật |
| **Subprocessor** | Cách vendor chính cung cấp/đảm bảo bằng chứng liên quan |
| **Kết thúc hợp đồng** | Quyền xác minh return/delete và những điều kiện còn hiệu lực |

### 15.2. Tránh điều khoản quá rộng khó thực thi

Ví dụ kém:

> “Khách hàng có quyền kiểm tra mọi hệ thống và dữ liệu của nhà cung cấp bất cứ lúc nào không giới hạn.”

Điều này có thể mâu thuẫn với bảo mật của khách hàng khác, an ninh, vận hành và quyền pháp lý; khó được chấp nhận và khó thực hiện an toàn. Cần mô tả **phạm vi dữ liệu và dịch vụ có liên quan, trình tự, phương thức, người có quyền và trường hợp khẩn**.

### 15.3. Tránh điều khoản quá hẹp

Ví dụ kém:

> “Nhà cung cấp sẽ cung cấp bản chứng nhận chung khi được hỏi và không phải cung cấp thông tin bổ sung trong bất kỳ tình huống nào.”

Nếu pháp luật/hợp đồng cụ thể yêu cầu chứng minh và hỗ trợ kiểm tra sâu hơn, nội dung này có thể không đủ. Ngay cả ở nơi không có nghĩa vụ tương đương, cách thiết kế đó không giải quyết các câu hỏi thực tế như **xóa dữ liệu, subprocessor, sự cố hay thay đổi**.

### 15.4. Thỏa thuận về phương thức kiểm tra theo tầng

Một mô hình thực tế:

1. **Lớp thường lệ:** Báo cáo độc lập đúng phạm vi và câu trả lời có cấu trúc.
2. **Lớp truy vấn bổ sung:** Bằng chứng mẫu/giải thích ngoại lệ khi báo cáo chưa đủ.
3. **Lớp tăng cường:** Walkthrough hoặc audit theo thỏa thuận khi rủi ro/sự kiện đòi hỏi.
4. **Lớp xử lý nghiêm trọng:** Phối hợp điều tra, khắc phục, hạn chế hoạt động hoặc áp dụng quyền trong hợp đồng/luật.

Mỗi lớp cần **tiêu chí chuyển cấp**, không khiến vendor chỉ có thể đáp ứng bằng cách gửi toàn bộ raw data.

### 15.5. Bảo lưu nghĩa vụ bắt buộc

Hợp đồng không nên được diễn giải để vô hiệu nghĩa vụ pháp luật bắt buộc. Nếu luật áp dụng đòi quyền hoặc hình thức kiểm tra cụ thể, các bên phải tham chiếu và thực thi theo luật; không chỉ dựa vào quy tắc nội bộ.

### 15.6. Kiểm tra hiệu lực ngoài hợp đồng

Ngay cả điều khoản tốt vẫn cần:

- Người nội bộ biết khi nào sử dụng.
- Kênh liên hệ và cấp thẩm quyền hoạt động.
- Hệ thống quản lý evidence request.
- Cơ chế lưu/giới hạn chứng cứ.
- Lịch review và trigger.
- Quy trình theo dõi khắc phục.

Nếu không có cơ chế thực hiện, quyền audit có thể chỉ nằm trong hợp đồng.

## 16. Quy trình yêu cầu bằng chứng: chuẩn bị đúng câu hỏi

### 16.1. Bước 1 — Xác định quyết định cần đưa ra

Trước khi hỏi vendor, người đánh giá nên viết:

> “Chúng ta cần biết điều gì để quyết định có thể tiếp tục chia sẻ dữ liệu, mở rộng dịch vụ, xử lý yêu cầu quyền hay đóng một sai lệch?”

Ví dụ câu hỏi tốt:

- “Tài khoản hỗ trợ từ xa nào có quyền xem ticket của dịch vụ A trong kỳ đánh giá, và bằng chứng quyền hết hạn là gì?”
- “Yêu cầu xóa DSR-TEST-01 đã được xử lý tại CRM, search index và các bên phụ thuộc phạm vi chưa?”
- “Sau khi tính năng AI được bật, loại dữ liệu nào được gửi cho mô hình và có lưu/huấn luyện ngoài mục đích được duyệt không?”

Câu hỏi kém: “Hãy gửi tất cả tài liệu an ninh và quyền riêng tư của công ty”.

### 16.2. Bước 2 — Xác nhận quyền yêu cầu và phạm vi

- Bên nhận có vai trò gì trong hoạt động cụ thể?
- Hợp đồng/luật nào liên quan đến khả năng yêu cầu thông tin?
- Có giới hạn về bảo mật, dữ liệu khách hàng khác hoặc subprocessor không?
- Ai được phép đại diện tổ chức gửi yêu cầu?
- Có tình huống khẩn cấp cần đường xử lý riêng không?

Không đề nghị nhân viên Support tự xưng là auditor và yêu cầu thông tin bí mật ngoài thẩm quyền.

### 16.3. Bước 3 — Phân loại mức nhạy cảm của bằng chứng

**Bản policy công khai** có thể gửi qua kênh thông thường của vendor. **Báo cáo SOC có NDA**, **log truy cập**, **sơ đồ hệ thống** hoặc **bằng chứng xóa theo cá nhân** có thể cần portal an toàn, người được phân quyền, thời hạn truy cập và giới hạn tải xuống.

### 16.4. Bước 4 — Yêu cầu định dạng và thời hạn hợp lý

Một yêu cầu nên nêu:

1. Mã yêu cầu và owner hai bên.
2. Mục tiêu và ranh giới dịch vụ.
3. Câu hỏi kiểm chứng cụ thể.
4. Loại bằng chứng chấp nhận được hoặc phương án thay thế.
5. Phạm vi thời gian, tenant, region, subprocessor.
6. Kênh bảo mật, hạn chia sẻ và chính sách truy cập.
7. Thời hạn theo hợp đồng/quy trình phù hợp.
8. Cách làm rõ nếu không thể cung cấp đầy đủ.
9. Quy trình phản hồi phát hiện và cải thiện.

### 16.5. Bước 5 — Không coi nhận được file là hoàn tất

Mỗi item nên có trạng thái:

- REQUESTED: đã đề nghị.
- RECEIVED: đã nhận.
- SCOPE_CHECKED: đã xác minh phạm vi/kỳ.
- REVIEWED: đã đánh giá nội dung.
- ACCEPTED: đủ bằng chứng cho tiêu chí đã nêu.
- GAP_FOUND: phát hiện khoảng trống hoặc sai lệch.
- REMEDIATION_PENDING: có hành động khắc phục.
- VERIFIED_CLOSED: kết quả đã được đối soát.

**RECEIVED không đồng nghĩa ACCEPTED.** Một báo cáo sai sản phẩm hoặc hết hiệu lực vẫn là file đã nhận nhưng chưa đáp ứng.

### 16.6. Bước 6 — Kết luận có điều kiện

Ví dụ:

> “Đã xác minh MFA và access review trong báo cáo có phạm vi dịch vụ X, kỳ Y. Chưa có bằng chứng đối với tài khoản hỗ trợ thuộc subprocessor Z trong vùng W. Không thể kết luận kiểm soát toàn chuỗi đạt cho mục tiêu này; cần làm rõ quyền và phương thức logging của Z trước khi mở quyền mới.”

Kết luận này rõ **phần đã biết, phần chưa biết và hành động tiếp theo**, thay vì dán nhãn “vendor an toàn” hoặc “vendor không an toàn” cho mọi mục đích.

## 17. Mẫu thư yêu cầu bằng chứng

Mẫu sau có thể dùng trong quy trình đã được phê duyệt và cần được điều chỉnh theo hợp đồng/luật. Đừng gửi một danh sách yêu cầu rộng cho mọi vendor khi rủi ro và dịch vụ không cần.

> **Chủ đề: Đề nghị cung cấp bằng chứng kiểm soát dữ liệu – dịch vụ [mã dịch vụ] – yêu cầu [mã]**  
>  
> Chúng tôi đang đánh giá hoạt động xử lý dữ liệu cá nhân thuộc [mục đích và phạm vi], liên quan tới [hệ thống/dịch vụ] trong [kỳ xem xét]. Theo cơ chế kiểm tra và cung cấp thông tin áp dụng giữa hai bên, kính đề nghị cung cấp bằng chứng phù hợp về:  
>  
> 1. Phạm vi dịch vụ, loại dữ liệu, nơi xử lý và các bên xử lý phụ liên quan.  
> 2. Kiểm soát cấp/thu hồi quyền truy cập và kết quả rà soát cho các vai trò có thể tiếp cận dữ liệu.  
> 3. Cơ chế retention, xóa và hỗ trợ yêu cầu quyền theo nguồn và bản sao liên quan.  
> 4. Những sự cố/sai lệch, thay đổi đáng kể hoặc ngoại lệ kiểm toán trong kỳ cần được thông tin theo thỏa thuận và luật.  
> 5. Bằng chứng cụ thể cho [điều kiện/đầu việc cần xác minh], có phiên bản, kỳ, phạm vi và người xác nhận.  
>  
> Chúng tôi ưu tiên báo cáo độc lập, tài liệu đã che dữ liệu nhạy cảm, kết quả kiểm tra hoặc walkthrough có kiểm soát. Xin **không gửi raw customer data, mật khẩu, khóa bí mật hoặc thông tin khách hàng khác** nếu không có yêu cầu được thẩm định riêng. Nếu một tài liệu không thể cung cấp vì lý do bảo mật, vui lòng đề xuất cách chứng minh thay thế và nêu giới hạn có thể xác nhận.  
>  
> Thời hạn phản hồi và kênh trao đổi sẽ thực hiện theo thỏa thuận/quy trình áp dụng. Bên nhận thông tin được giới hạn ở [vai trò phê duyệt], với mục đích thẩm định nêu trên. Chúng tôi sẽ xác nhận những điểm cần làm rõ hoặc kế hoạch khắc phục qua đầu mối được chỉ định.

### 17.1. Tránh yêu cầu “bản gốc thô” khi có cách chứng minh nhẹ hơn

Muốn biết log có hoạt động? Có thể cần **mô tả sự kiện, thử nghiệm có kiểm soát và mã tham chiếu**, không phải raw log mọi tài khoản. Muốn biết xóa theo yêu cầu? Có thể cần **mã yêu cầu, trạng thái nguồn và kết quả**, không phải toàn bộ hồ sơ người đã yêu cầu.

### 17.2. Yêu cầu không đáp ứng nên có cơ chế thương lượng chuyên môn

Nếu vendor nói tài liệu chứa bí mật hệ thống hoặc dữ liệu khách khác, người kiểm tra có thể đề nghị:

- Bản báo cáo được rút gọn/che.
- Thư xác nhận của bên đánh giá độc lập.
- Walkthrough có giám sát không cho tải tài liệu.
- Sampling trên dữ liệu giả hoặc mã tham chiếu.
- Báo cáo điều khiển hoặc kết quả test kỹ thuật.
- Bên đánh giá thứ ba được các bên chấp thuận.

Nếu không có cách thay thế đủ tin cậy, phải **ghi khoảng trống và quyết định xử lý rủi ro** thay vì tự đánh dấu đạt.

## 18. Tổ chức một cuộc audit từ xa hoặc tại chỗ

### 18.1. Kế hoạch trước audit

Một cuộc audit thực tế cần:

- **Mục tiêu:** Kiểm chứng điều khoản, control hoặc sự kiện.
- **Phạm vi:** Dịch vụ, dữ liệu, region, tenant, kỳ, subprocessor.
- **Căn cứ:** Luật/hợp đồng và quyền được phép.
- **Người thực hiện:** Trình độ, tính độc lập, NDA, quyền truy cập.
- **Lịch và phương thức:** Từ xa/tại chỗ, xem trực tiếp hay cung cấp tài liệu.
- **Danh mục bằng chứng:** Phân loại dữ liệu và cách tiếp nhận an toàn.
- **Giới hạn:** Không làm gián đoạn dịch vụ, không quét tấn công trái phép, không xem dữ liệu khách khác.
- **Cách ghi phát hiện:** Câu hỏi, evidence ID, độ bất định, owner.
- **Kết thúc:** Báo cáo, khắc phục, retest và lưu hồ sơ.

### 18.2. Bắt đầu bằng walkthrough của một luồng

Ví dụ:

**Người dùng gửi yêu cầu hỗ trợ → CRM → nhà cung cấp AI (nếu được phép) → log → backup → yêu cầu xóa**

Hãy để vendor mô tả và chứng minh **mỗi lần dữ liệu rời một nơi hoặc được dùng thêm**. Walkthrough giúp phát hiện “điểm không có owner” mà một bộ câu hỏi chính sách chung dễ bỏ qua.

### 18.3. Lấy mẫu có kiểm soát

Không nhất thiết xem mọi ticket. Có thể lấy mẫu:

- Một yêu cầu cấp quyền và một yêu cầu thu hồi quyền.
- Một yêu cầu xóa đã hoàn tất và một trường hợp có ngoại lệ.
- Một thay đổi subprocessor gần đây.
- Một sự kiện bảo mật hoặc một diễn tập.
- Một lần cập nhật cấu hình retention.

Mẫu phải đủ để hỗ trợ kết luận **đã nêu**, không được dùng vài mẫu thành khẳng định chắc chắn rằng mọi trường hợp đều đạt.

### 18.4. Không tự thực hiện hành động phá hoại

Quyền audit thường không tự cho phép:

- Quét xâm nhập không được thỏa thuận.
- Truy cập hệ thống sản xuất của khách khác.
- Tự tạo tài khoản đặc quyền.
- Thu log có secret và tải về máy cá nhân.
- Thay đổi cấu hình nhà cung cấp.
- Vượt giới hạn tốc độ hoặc tạo gián đoạn.

Test kỹ thuật phải theo **scope, rules of engagement và quy trình được ủy quyền**.

### 18.5. Biên bản phát hiện

Mỗi phát hiện nên ghi:

| Trường | Ví dụ |
| --- | --- |
| Finding ID | FND-PRIV-005 |
| Yêu cầu/điều khoản | Thu hồi quyền hỗ trợ khi nhiệm vụ kết thúc |
| Quan sát | Có hai tài khoản chưa có bằng chứng thu hồi trong mẫu |
| Evidence IDs | EV-ACC-01, EV-IAM-02 |
| Phạm vi | Dịch vụ CRM, kỳ và nhóm hỗ trợ đang xét |
| Độ chắc chắn | Xác minh được trạng thái hệ thống; chưa biết quyền có được dùng |
| Ảnh hưởng có thể có | Truy cập ngoài nhu cầu, hậu quả đối với khách hàng |
| Khắc phục | Rà soát, thu hồi, kiểm tra sự kiện truy cập |
| Owner/hạn | Vendor security owner, mốc theo quy trình |
| Kiểm chứng lại | Access export đã giảm và test quyền |

Đừng gắn hồ sơ cá nhân thật vào finding nếu chỉ cần ID tài khoản kỹ thuật đã được kiểm soát và trạng thái.

## 19. Bảo mật chính bằng chứng audit

### 19.1. Bằng chứng không mặc định là dữ liệu công khai

Báo cáo SOC, sơ đồ hệ thống, phân quyền, log, hợp đồng và tài liệu khắc phục có thể tiết lộ:

- Kiến trúc và điểm yếu bảo mật.
- Danh tính nhân sự có quyền đặc biệt.
- Dữ liệu khách hàng khác.
- Địa điểm xử lý và nhà thầu liên quan.
- Thông tin thương mại bí mật.
- Bằng chứng về sự cố chưa được công bố.

Thu thêm tài liệu để “bảo vệ privacy” nhưng lưu chúng ở một thư mục công khai có thể tự gây rủi ro mới.

### 19.2. Những kiểm soát nên có

1. **Mục đích được ghi:** Dùng bằng chứng để kiểm tra nghĩa vụ cụ thể.
2. **Kho lưu được phê duyệt:** Không gửi file audit qua chat cá nhân hoặc thư cá nhân.
3. **Phân quyền:** Chỉ nhóm thực sự đánh giá được xem.
4. **Bảo vệ trong truyền/lưu:** Theo mức nhạy cảm và điều kiện thỏa thuận.
5. **Không mở quyền AI không đánh giá:** Tránh đưa báo cáo đầy đủ vào công cụ ngoài phạm vi.
6. **Dấu vết truy cập:** Ai tải, xem và chia sẻ tiếp trong phạm vi cần.
7. **Retention:** Xác định thời hạn theo mục đích, hợp đồng và nghĩa vụ.
8. **Xóa/thu hồi:** Khi hết phạm vi, xử lý bản sao và quyền.
9. **Ứng phó sự cố:** Nếu bằng chứng audit bị lộ, có đầu mối điều tra.
10. **Hạn chế chia sẻ lại:** Chỉ chuyển kết luận cần thiết tới Product hoặc Support, không phát tán nguyên báo cáo bí mật.

### 19.3. Quy tắc giảm dữ liệu trong chứng cứ

Thay vì yêu cầu:

> “Gửi toàn bộ nhật ký truy cập CRM của mọi khách hàng trong sáu tháng.”

hãy yêu cầu:

> “Cung cấp bằng chứng chính sách và kết quả lấy mẫu về việc tài khoản hỗ trợ truy cập theo nhiệm vụ, gồm ID tham chiếu đã giảm, ngày, loại hành động, trạng thái và ngoại lệ trong phạm vi dịch vụ X.”

Tùy mục tiêu và hợp đồng, một sự kiện điều tra cụ thể có thể cần chi tiết hơn, nhưng phải có **thẩm quyền và biện pháp bảo vệ riêng**.

### 19.4. Không lưu bằng chứng quá mức để phòng tranh chấp vô hạn

Những hồ sơ audit có thể cần được lưu để chứng minh việc tuân thủ hoặc điều tra theo nghĩa vụ. Tuy nhiên không mặc định lưu **mọi tệp thô** mãi mãi. Cân nhắc lưu **kết luận, phạm vi, mã bằng chứng, trạng thái, người duyệt** và áp dụng retention riêng cho bản gốc nhạy cảm.

### 19.5. Khách hàng khác của vendor cũng có quyền riêng tư

Một vendor đa thuê có thể phải từ chối cung cấp dữ liệu cá nhân của khách B cho khách A. Đây không tự chứng minh vendor che giấu rủi ro; người đánh giá có thể yêu cầu **bằng chứng khác đủ mức**, nhưng phải ghi khoảng trống nếu chưa thể xác minh.

## 20. Chấm điểm, kết luận và xử lý khoảng trống chứng cứ

### 20.1. Trạng thái cho mỗi kiểm soát

| Trạng thái | Ý nghĩa |
| --- | --- |
| **NOT_APPLICABLE_WITH_REASON** | Không thuộc phạm vi, có lý do và người duyệt |
| **DESIGNED_NOT_TESTED** | Có thiết kế/quy trình, chưa có bằng chứng vận hành |
| **EVIDENCE_PENDING** | Đã yêu cầu nhưng chưa nhận hoặc chưa kiểm |
| **PARTIALLY_VERIFIED** | Một phần hệ thống/kỳ/control đạt, còn phạm vi chưa biết |
| **VERIFIED_WITHIN_SCOPE** | Bằng chứng phù hợp cho mục tiêu, phạm vi và kỳ đã nêu |
| **GAP_FOUND** | Có thiếu sót hoặc sai lệch được xác minh |
| **REMEDIATION_PENDING** | Có hành động khắc phục chưa được kiểm chứng |
| **RETEST_PASSED** | Đã kiểm chứng khắc phục trong phạm vi |
| **ACCEPTED_EXCEPTION** | Ngoại lệ/rủi ro được người có thẩm quyền xử lý theo quy chế; không xóa nghĩa vụ bắt buộc |

### 20.2. “Không áp dụng” phải có lý do

Ví dụ một vendor không xử lý dữ liệu cá nhân có thể không cần bằng chứng hỗ trợ quyền DSR của cá nhân trong phạm vi dịch vụ đó. Nhưng nếu vendor xử lý log có ID hoặc có khả năng truy cập dữ liệu cá nhân, không thể chọn **N/A** chỉ vì họ gọi dữ liệu là metadata.

### 20.3. Kết luận dựa trên bằng chứng, không dựa vào thiện cảm

Một vendor phản hồi nhanh, chuyên nghiệp vẫn có thể thiếu bằng chứng kỹ thuật. Ngược lại, vendor có thể đưa tài liệu tốt nhưng một control có ngoại lệ. Người đánh giá cần ghi **điều đã xác minh và việc còn cần làm**, tránh kết luận tổng quát không được hỗ trợ.

### 20.4. Khoảng trống không được “tự đóng”

Nếu báo cáo không bao phủ dịch vụ AI vừa bật, cần đánh dấu phạm vi chưa kiểm. Không tự suy phạm vi rộng hơn từ một chứng chỉ cấp cho nền tảng cloud chung.

### 20.5. Rủi ro còn lại thuộc quyết định có thẩm quyền

Khi còn rủi ro, tổ chức có thể cân nhắc:

- Chưa triển khai hoặc giảm loại dữ liệu chia sẻ.
- Vô hiệu hóa một tính năng phụ.
- Yêu cầu kiểm soát bổ sung và thời hạn.
- Chỉ dùng dữ liệu giả/ẩn danh trong phạm vi phù hợp.
- Thêm giám sát hoặc giới hạn quyền.
- Thay vendor hoặc chấm dứt theo hợp đồng.
- Ghi ngoại lệ có điều kiện khi luật và quy chế cho phép.

**Không được dùng “chấp nhận rủi ro” để bỏ qua nghĩa vụ pháp lý bắt buộc**.

## 21. Từ phát hiện đến khắc phục có kiểm chứng

### 21.1. Mẫu chuỗi hành động

1. **Ghi phát hiện:** Điều khoản/control, thực tế quan sát, bằng chứng, phạm vi, mức bất định.
2. **Đánh giá ảnh hưởng:** Dữ liệu nào, của ai, hậu quả có thể xảy ra.
3. **Xác định trách nhiệm:** Vendor, owner nội bộ, Privacy/Legal, Security/Ops khi liên quan.
4. **Chọn hành động:** Giảm quyền, sửa cấu hình, bổ sung DPA, cập nhật subprocessor, xóa bản sao, sửa thông báo.
5. **Đặt mốc kiểm chứng:** Hạn phù hợp với luật/hợp đồng và mức ảnh hưởng, không tự đoán một SLA pháp lý chung.
6. **Theo dõi tiến độ:** Ghi rõ đã lên kế hoạch, đang thực thi hay đã được kiểm lại.
7. **Retest:** Kiểm tra control có hoạt động và phạm vi đúng chưa.
8. **Đóng hồ sơ:** Chỉ khi có kết luận được hỗ trợ, ngoại lệ hợp lệ hoặc đường quản lý rủi ro rõ.

### 21.2. “Đã lên kế hoạch sửa” không bằng “đã sửa”

Vendor gửi email: “Chúng tôi sẽ bật MFA cho nhóm hỗ trợ trong quý tới.” Đây là một **cam kết tương lai**, không là bằng chứng MFA đã bật. Nếu dữ liệu nhạy cảm vẫn có thể bị truy cập, cần xem biện pháp tạm thời như giảm quyền, chặn remote access hoặc hạn chế dùng dịch vụ theo quyết định phù hợp.

### 21.3. Retest phải kiểm tra nguồn rủi ro

Ví dụ:

- Finding: quyền truy cập nhân viên cũ còn hoạt động.
- Khắc phục vendor nói: đã sửa chính sách nghỉ việc.
- Retest cần xem: mẫu tài khoản đã bị thu hồi, trigger khi nghỉ, quyền service, log và ngoại lệ.

Sửa tài liệu mà không thay quyền thực tế chưa đủ đóng finding về hiệu lực vận hành.

### 21.4. Đóng nhưng vẫn phải giám sát

Một control có thể đạt tại kỳ kiểm tra này nhưng thay đổi sau đó. Kết luận **VERIFIED_WITHIN_SCOPE** không tự đảm bảo mọi thời điểm tương lai. Có thể cần lịch xem lại hoặc trigger khi vendor đổi chức năng, region hoặc subprocessor.

### 21.5. Khi không thể khắc phục nhanh

Một số cải tiến mất thời gian. Khi đó cần:

- Đánh giá ảnh hưởng hiện tại.
- Biện pháp giảm tạm thời nếu hiệu quả.
- Hạn và owner rõ.
- Tiêu chí tiếp tục/tạm dừng chia sẻ.
- Lịch cập nhật và kiểm tra lại.
- Xem nghĩa vụ thông tin/sự cố khi có sự kiện cần báo.

Không chỉ viết “risk accepted” rồi bỏ theo dõi.

## 22. Vai trò và RACI trong một chương trình audit nhà cung cấp

### 22.1. Ai làm việc gì?

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| **Business/Product owner** | Nêu mục đích dùng vendor, nhu cầu dữ liệu, mức phụ thuộc và quyết định tiếp tục trong thẩm quyền |
| **Vendor/Procurement owner** | Quản lý đầu mối, hợp đồng, lịch rà soát, thay đổi dịch vụ, thỏa thuận chứng cứ |
| **Privacy/Legal** | Xem vai trò, cơ sở/điều kiện xử lý, quyền kiểm tra, nghĩa vụ thông báo, DSR và chuyển dữ liệu theo luật |
| **Security** | Đánh giá controls, kết quả kiểm thử, sự cố, IAM, logging, mã hóa, phân tách hệ thống |
| **Operations/SRE** | Kiểm chứng cấu hình tích hợp, token, egress, backup, retention, dừng luồng, khắc phục kỹ thuật |
| **Data owner** | Bản đồ dữ liệu, phạm vi trường/bản ghi, nguồn/đích, dữ liệu dẫn xuất và quyền |
| **Support** | Nhận phản ánh, yêu cầu quyền, xác minh trạng thái liên quan và chuyển đầu mối đúng |
| **Internal Audit/Risk** | Thiết kế phương pháp kiểm tra độc lập và tổng hợp phát hiện theo quy chế nếu có |
| **Vendor control owner** | Cung cấp bằng chứng có nguồn, giải thích khoảng trống, lập kế hoạch sửa và retest |

Ở nhóm nhỏ, một người có thể kiêm nhiều vai, nhưng cần xác định **ai quyết định, ai kiểm chứng, ai thực thi, ai được biết**; đặc biệt tránh người tự cấu hình hệ thống vừa tự đánh giá đạt vừa tự phê duyệt ngoại lệ rủi ro cao khi tổ chức có thể đặt kiểm soát độc lập.

### 22.2. RACI minh họa

R = Responsible (thực hiện), A = Accountable (chịu trách nhiệm quyết định trong quy trình), C = Consulted, I = Informed. **RACI không tự xác lập vai trò controller/processor theo pháp luật**.

| Hoạt động | Business owner | Vendor owner | Privacy/Legal | Security/Ops | Audit/Risk |
| --- | --- | --- | --- | --- | --- |
| Xác định phạm vi dữ liệu và mục đích | **A/R** | C | C | C | I |
| Xác định quyền audit/căn cứ | C | R điều phối | **A/R** về thẩm định pháp lý | C | C |
| Chọn mức assurance theo rủi ro | C | C | C | R kiểm soát | **A** theo quy chế |
| Yêu cầu tài liệu với vendor | I | **A/R** | C | C | C |
| Đánh giá báo cáo SOC/ISO | I | C | C về phạm vi privacy | **R** | **A** theo quy chế |
| Kiểm tra DSR/retention/subprocessor | C | R phối hợp | **A** về phạm vi nghĩa vụ | **R** kỹ thuật | C |
| Đánh giá sự cố/vendor disclosure | C | R phối hợp | **R** nghĩa vụ pháp lý | **A/R** điều phối kỹ thuật theo runbook | C |
| Quyết định khắc phục/tạm ngừng luồng | **A** theo thẩm quyền | R phối hợp | C/duyệt điều kiện bắt buộc | R thực thi | C |
| Kiểm chứng khắc phục và đóng finding | I | R lấy bằng chứng | C | **R** kiểm tra | **A** nếu quy chế audit yêu cầu |
| Thu hồi quyền/xóa khi chấm dứt | A về mục đích | R phối hợp vendor | C | **R** | C |

Nếu tổ chức quy định khác, RACI phải được điều chỉnh **trước khi áp dụng**, không mặc định người của bộ phận Privacy có quyền quyết định mọi chi phí, tính năng hoặc chấm dứt hợp đồng.

### 22.3. Tách kiểm tra độc lập khỏi thực thi

Trong những tình huống có hậu quả cao, nên có cách để người thứ hai hoặc một hệ thống kiểm soát độc lập xác minh:

- Bằng chứng vendor cung cấp có đúng dịch vụ không.
- Quyền được thu hồi thật, không chỉ có ticket đóng.
- Dữ liệu đã được xử lý ở các bản sao thuộc phạm vi.
- Kết luận không bỏ qua ngoại lệ nghiêm trọng.

Sự tách biệt có thể bằng **vai trò, quyền hệ thống, quy trình sign-off và audit trail**, không nhất thiết yêu cầu nhiều phòng ban lớn.

## 23. KPI và chỉ số chất lượng của việc yêu cầu bằng chứng

### 23.1. Đừng chỉ đo “đã nhận bao nhiêu tài liệu”

Nhận nhiều PDF từ vendor không chứng minh rủi ro giảm. Chỉ số nên đánh giá **mức độ bao phủ và khả năng đưa ra quyết định**.

| Chỉ số | Ý nghĩa | Nguy cơ nếu tối ưu sai |
| --- | --- | --- |
| Tỷ lệ vendor có vai trò/dữ liệu được phân loại | Biết ai xử lý dữ liệu nào | Chỉ tick phân loại, không đối chiếu luồng thật |
| Tỷ lệ evidence request có mục tiêu rõ | Hạn chế yêu cầu rộng không cần | Chỉ chọn câu hỏi dễ trả lời, bỏ rủi ro cao |
| Tỷ lệ chứng cứ đúng scope và còn hiệu lực | Chất lượng đầu vào | Coi báo cáo chung là bao phủ mọi dịch vụ |
| Tỷ lệ control được kiểm chứng vận hành | Chuyển từ policy sang thực tế | Lấy screenshot làm bằng chứng tuyệt đối |
| Tỷ lệ finding có owner/hạn/retest | Khả năng sửa và kiểm chứng | Đóng finding bằng lời hứa kế hoạch |
| Thời gian xử lý DSR ở vendor theo nghĩa vụ | Hỗ trợ quyền cá nhân | Tính thời gian từ khi vendor bắt đầu, bỏ thời gian chậm ở nguồn |
| Tỷ lệ thay đổi subprocessor được xem trước | Quản lý chuỗi cung ứng | Không phát hiện thay đổi do SDK/remote config |
| Tỷ lệ dữ liệu rời vendor khi hết hợp đồng được đối soát | Kiểm soát vòng đời | Chỉ thu hồi token mà bỏ bản sao |
| Số dữ liệu thừa bị loại khỏi evidence packet | Tối thiểu hóa hồ sơ audit | Xóa log thiết yếu để che sai lệch |
| Thời gian đánh giá sự cố theo mức nguy cơ | Phối hợp đáp ứng nghĩa vụ | Kéo dài quá mức vì chờ báo cáo cuối |

### 23.2. Quy tắc giải thích chất lượng

Một chương trình có ít finding chưa chắc tốt nếu phạm vi audit hẹp hoặc vendor không cung cấp dữ liệu. Ngược lại, phát hiện nhiều vấn đề sớm và khắc phục có bằng chứng có thể là tín hiệu **chương trình kiểm tra hoạt động hiệu quả**. Khi trình bày số liệu, ghi rõ **phạm vi và mẫu số**.

### 23.3. Chu kỳ và sự kiện

Có thể lập lịch rà soát định kỳ theo rủi ro, cộng với trigger như đổi dịch vụ, subprocessor, nơi xử lý, mục đích, quyền truy cập, dữ liệu nhạy cảm hoặc sự cố. Không suy rằng một lịch **12 tháng** là chuẩn pháp lý bắt buộc cho tất cả nhà cung cấp.

### 23.4. Maturity theo năng lực

Một khung trưởng thành thực hành:

1. Biết danh sách nhà cung cấp.
2. Biết luồng dữ liệu và vai trò thực tế.
3. Có yêu cầu bằng chứng đúng mục đích.
4. Kiểm chứng báo cáo và hiệu lực controls.
5. Có remediation, quyền và retention liên kết.
6. Theo dõi thay đổi liên tục và ngừng luồng khi cần.

Đây chỉ là cách theo dõi cải tiến nội bộ, không phải hệ thống chứng nhận chính thức.

## 24. YAML minh họa: sổ yêu cầu bằng chứng

Mẫu sau là **dữ liệu giả để đào tạo**, không chứa hồ sơ cá nhân thật hoặc bí mật an ninh. Những trường **pending** có nghĩa chưa được kiểm chứng, không phải chấp thuận.

~~~yaml
assurance_request_id: "ASSURANCE-EXAMPLE-005"
module: "SECURITY_DATA_PROTECTION_PRIVACY"
chapter: "Bên xử lý và bên thứ ba"
topic: "Quyền kiểm tra và yêu cầu bằng chứng"
requester:
  organization_reference: "learning-platform-demo"
  accountable_owner: "privacy-vendor-owner"
  evidence_reviewer: "security-reviewer"
  authorized_contact: "vendor-management-role"
subject:
  vendor_reference: "crm-provider-demo"
  activity: "Xử lý yêu cầu hỗ trợ của người học"
  service_scope: "crm-support-platform"
  legal_role: "pending_activity_specific_assessment"
  subprocessor_scope: "pending"
  processing_regions: "pending"
  personal_data_categories:
    - "account_reference"
    - "support_ticket_text"
  prohibited_evidence_uploads:
    - "production_database_dump"
    - "plaintext_password"
    - "live_credential"
    - "other_customers_raw_data"
governance:
  contract_audit_clause_reference: "contract-clause-to-be-verified"
  applicable_law_review: "pending"
  lawful_request_authority: "pending"
  risk_assessment_reference: "RISK-DEMO-17"
  planned_method: "document_review_and_control_walkthrough"
  triggering_event: "annual_scope_review_demo"
  authorized_decision: "not_yet_approved"
evidence_requests:
  - evidence_id: "EV-IAM-01"
    objective: "Kiểm tra quyền support được cấp và thu hồi"
    acceptable_forms:
      - "redacted_access_review_record"
      - "independent_assurance_report_in_scope"
      - "controlled_walkthrough"
    period: "evaluation_period_to_be_defined"
    status: "REQUESTED"
    sensitivity: "restricted"
  - evidence_id: "EV-DSR-02"
    objective: "Kiểm tra xử lý yêu cầu xóa qua các bản sao liên quan"
    acceptable_forms:
      - "redacted_case_timeline"
      - "system_job_status_without_raw_payload"
      - "vendor_completion_confirmation_with_scope"
    period: "evaluation_period_to_be_defined"
    status: "REQUESTED"
    sensitivity: "restricted"
  - evidence_id: "EV-SUB-03"
    objective: "Xác minh danh sách và thay đổi subprocessor"
    acceptable_forms:
      - "current_subprocessor_register"
      - "change_notification_and_review"
    period: "current"
    status: "REQUESTED"
    sensitivity: "internal"
evidence_handling:
  collection_channel: "approved_evidence_portal"
  reviewers: []
  watermark_and_redaction: "as_appropriate"
  raw_personal_data_not_requested: true
  retention_basis: "must_be_defined_before_collection"
  deletion_method: "must_be_defined"
  forwarding_to_unreviewed_ai_tools: false
findings:
  - finding_id: "FND-DEMO-01"
    related_evidence: "EV-IAM-01"
    observation: "Chưa có bằng chứng cho tài khoản remote support"
    status: "EVIDENCE_PENDING"
    impact_assessment: "pending"
    remediation_owner: "vendor-security-owner"
    target_resolution: null
    retest_reference: null
decision:
  current_assurance_state: "INSUFFICIENT_EVIDENCE"
  continue_data_flow: "requires_separate_decision"
  authorized_signoff_reference: null
  next_review_trigger:
    - "vendor_changed_subprocessor"
    - "material_processing_change"
    - "incident_or_dsr_failure"
    - "completion_of_remediation"
~~~

### 24.1. Vì sao không ghi tên khách hoặc bản sao ticket?

Để kiểm tra vendor có thể xử lý ticket, thường đủ dùng **mã yêu cầu, loại dữ liệu, phạm vi và chứng cứ vận hành đã giảm**. Đưa danh sách người dùng thật vào sổ evidence sẽ tạo một kho dữ liệu mới phải quản trị riêng.

### 24.2. Trạng thái hợp đồng và pháp lý phải xác minh độc lập

Một file YAML có trường **authorized_decision** không phải chữ ký hoặc quyết định pháp lý. Trong vận hành, trường này phải được cấp từ **workflow có phân quyền, lịch sử thay đổi và nguồn xác thực**, không cho người gửi evidence tự đánh dấu hoàn tất.

### 24.3. Chứng cứ có thể thay đổi theo dịch vụ và thời gian

Mỗi evidence item nên gắn:

- Service/tenant/region có liên quan.
- Control và mục đích kiểm tra.
- Kỳ/bản phiên của cấu hình.
- Loại báo cáo và nguồn.
- Người review và kết luận.
- Hạn xem lại hoặc trigger thay đổi.

Một report mới không nên tự thay thế một kết luận cũ mà không xem liệu **phạm vi mới có tương đương hay không**.

### 24.4. Không tự coi sổ đăng ký là dữ liệu phi nhạy cảm

Metadata về hệ thống, vùng xử lý, finding và mức độ hiệu lực kiểm soát có thể có giá trị bảo mật cao. Danh sách evidence cần **quyền và retention riêng**, kể cả khi không chứa PII trực tiếp.

## 25. Ví dụ TypeScript: kiểm tra điều kiện chấp nhận bằng chứng

Đoạn mã minh họa **cổng kỹ thuật về tính đầy đủ của metadata**, không đánh giá chứng cứ chuyên môn, không phán quyết tuân thủ luật và không thay vai trò auditor. Trong thực tế, phần quyết định phải đến từ nguồn tin cậy và có người chịu trách nhiệm.

~~~ts
type EvidenceStatus =
  | "requested"
  | "received"
  | "scope_checked"
  | "reviewed"
  | "accepted"
  | "gap_found";

type EvidenceItem = {
  evidenceReference: string;
  controlReference: string;
  serviceReference: string;
  periodStartEpochMs: number;
  periodEndEpochMs: number;
  status: EvidenceStatus;
  sourceVerifiedByTrustedWorkflow: boolean;
  scopedReviewReference?: string;
  reviewer?: string;
  findingReference?: string;
};

type ControlRequirement = {
  controlReference: string;
  serviceReference: string;
  requiredPeriodStartEpochMs: number;
  requiredPeriodEndEpochMs: number;
};

type Assessment =
  | { ready: false; reasons: string[] }
  | { ready: true; evidenceReferences: string[] };

function assessEvidenceMetadata(
  requirements: ControlRequirement[],
  items: EvidenceItem[]
): Assessment {
  const reasons: string[] = [];
  const accepted: string[] = [];

  for (const req of requirements) {
    const candidates = items.filter(
      item =>
        item.controlReference === req.controlReference &&
        item.serviceReference === req.serviceReference
    );

    const matching = candidates.find(
      item =>
        item.status === "accepted" &&
        item.sourceVerifiedByTrustedWorkflow &&
        Boolean(item.scopedReviewReference) &&
        Boolean(item.reviewer) &&
        item.periodStartEpochMs <= req.requiredPeriodStartEpochMs &&
        item.periodEndEpochMs >= req.requiredPeriodEndEpochMs
    );

    if (!matching) {
      reasons.push(
        "Thiếu chứng cứ đúng phạm vi/kỳ: " +
        req.controlReference + " / " + req.serviceReference
      );
      continue;
    }

    accepted.push(matching.evidenceReference);
  }

  return reasons.length > 0
    ? { ready: false, reasons }
    : { ready: true, evidenceReferences: accepted };
}

// Chỉ kiểm metadata và trạng thái tin cậy.
// "accepted" không tự chứng minh control vận hành đúng;
// người có thẩm quyền phải xem nội dung, ngoại lệ, scope và luật.
// Không lấy trạng thái accepted từ input của vendor hoặc client.
// Không yêu cầu raw PII và không lưu khóa bí mật vào evidence store.
~~~

### 25.1. Cổng này ngăn sai lầm gì?

Ví dụ yêu cầu chứng minh kiểm soát IAM ở dịch vụ **crm-support-platform** cho kỳ X, nhưng vendor đưa báo cáo cho dịch vụ **email-delivery** hoặc một năm khác. Nếu chỉ tick “đã nhận chứng chỉ”, kết luận có thể sai. Cổng kiểm metadata sẽ không coi **sai phạm vi hoặc thiếu kỳ** là đủ.

### 25.2. Giới hạn về nhiều bằng chứng bổ trợ

Một control có thể cần **nhiều bằng chứng kết hợp**: chính sách, log sampling và báo cáo độc lập. Đoạn mã lấy một item bao phủ kỳ là ví dụ đơn giản; hệ thống thật cần cấu trúc đánh giá theo control, vùng và phương pháp, không áp dụng một phép so sánh thời gian làm bằng chứng pháp lý.

### 25.3. Không tự ghi nhận compliance bằng máy

Ngay khi metadata đầy đủ, auditor vẫn phải hỏi: báo cáo có ngoại lệ không? Bên nhận thực tế có đúng là nhà xử lý đang dùng? Các thay đổi sau kỳ báo cáo đã được xem chưa? Chứng cứ thể hiện **design** hay **operating effectiveness**?

### 25.4. Không copy evidence nhạy cảm vào log của cổng

Hàm chỉ cần mã tham chiếu và thông tin trạng thái. Nếu service lưu log toàn bộ báo cáo SOC, sơ đồ an ninh hoặc raw customer data, chính hệ thống kiểm tra sẽ trở thành một nguồn rủi ro mới.

## 26. Sơ đồ vòng đời một yêu cầu kiểm tra

~~~mermaid
flowchart TD
    A[Xác định vendor, vai trò và hoạt động] --> B[Định nghĩa mục tiêu và control cần kiểm]
    B --> C[Phân loại rủi ro, căn cứ và quyền audit]
    C --> D[Chọn bằng chứng ít xâm lấn phù hợp]
    D --> E[Đề nghị qua kênh được phép]
    E --> F[Nhận bằng chứng và bảo vệ trong kho kiểm soát]
    F --> G{Đúng dịch vụ, kỳ và nguồn chứng cứ?}
    G -- Không --> H[Yêu cầu làm rõ hoặc chứng cứ thay thế]
    H --> E
    G -- Có --> I[Đánh giá nội dung và hiệu lực kiểm soát]
    I --> J{Đủ để kết luận trong phạm vi?}
    J -- Không --> K[Khoảng trống, hạn chế hoặc audit bổ sung]
    K --> L{Có phát hiện cần khắc phục?}
    L -- Có --> M[Owner, biện pháp và hạn khắc phục]
    M --> N[Retest với bằng chứng mới]
    N --> I
    L -- Không --> H
    J -- Có --> O[Kết luận theo scope, kỳ, ngoại lệ]
    O --> P[Lưu kết luận tối thiểu, xử lý evidence gốc theo hạn]
    P --> Q[Giám sát trigger thay đổi và đánh giá lại]
~~~

Sơ đồ mô tả **quy trình assurance**, không mặc định mọi trường hợp bắt buộc phải có audit tại chỗ. Nếu có **sự cố đang diễn ra hoặc nghĩa vụ thông báo**, xử lý khẩn và đánh giá pháp lý phải triển khai theo runbook tương ứng, không chờ tất cả mũi tên hoàn tất.

### 26.1. Sơ đồ trạng thái finding

~~~mermaid
stateDiagram-v2
    [*] --> Open
    Open --> EvidenceReview
    EvidenceReview --> Clarification: Chưa đủ dữ kiện
    Clarification --> EvidenceReview: Có thông tin bổ sung
    EvidenceReview --> Remediation: Sai lệch đã xác minh
    Remediation --> Retest: Vendor báo hoàn tất
    Retest --> Remediation: Kiểm chứng chưa đạt
    Retest --> VerifiedClosed: Đạt đúng phạm vi
    EvidenceReview --> VerifiedClosed: Chứng cứ đủ, không phát hiện sai lệch
    EvidenceReview --> RiskDecision: Không thể kiểm chứng hoặc còn ngoại lệ
    RiskDecision --> Remediation: Cần biện pháp bổ sung
    RiskDecision --> Restricted: Giảm hoặc ngừng luồng theo quyết định
    VerifiedClosed --> Reopened: Có thay đổi hoặc chứng cứ mới
    Reopened --> EvidenceReview
    Restricted --> [*]
    VerifiedClosed --> [*]
~~~

**Closed** phải thể hiện lý do và phạm vi; một finding có thể được mở lại nếu vendor thay control hoặc xuất hiện bằng chứng mâu thuẫn.

## 27. Tám tình huống thực hành

### Tình huống A — Báo cáo chứng nhận không đúng sản phẩm

**Bối cảnh:** Nền tảng học tập dùng một dịch vụ CRM trong bộ sản phẩm của nhà cung cấp lớn. Vendor gửi chứng nhận ISO của một công ty liên kết và báo cáo SOC 2 của dịch vụ lưu trữ khác, rồi đề nghị đánh dấu kiểm tra CRM đã hoàn tất.

**Điểm cần phân tích:**

- Pháp nhân trong chứng nhận có đúng pháp nhân cung cấp CRM không?
- Scope, kỳ đánh giá, vùng và control có bao phủ hoạt động CRM đang dùng?
- Những chức năng được thuê, đội hỗ trợ và subprocessor có được bao gồm không?
- Có báo cáo mới hơn hoặc tài liệu đảm bảo thay thế được chấp nhận không?
- Những control về DSR, retention, dữ liệu nhạy cảm cần thêm chứng cứ nào?

**Cách xử lý:** Ghi **RECEIVED, SCOPE_NOT_VERIFIED**; yêu cầu tài liệu đúng phạm vi hoặc bằng chứng bổ trợ. Nếu cần vận hành khi còn khoảng trống, chuyển tới người có thẩm quyền đánh giá rủi ro và điều kiện xử lý, không tự đánh dấu đạt.

**Bài học:** **Nhãn chứng nhận không thay cho xác minh dịch vụ, phạm vi và kỳ.**

### Tình huống B — Vendor từ chối cho audit vì “bí mật”

**Bối cảnh:** Một processor lưu ticket hỗ trợ, bao gồm nội dung riêng tư. Khi được đề nghị kiểm tra quyền truy cập hỗ trợ từ xa, vendor nói toàn bộ IAM là bí mật và không cung cấp bất kỳ bằng chứng nào. Hợp đồng có điều khoản về việc cung cấp thông tin hỗ trợ kiểm tra trong phạm vi được phép.

**Điểm cần phân tích:**

1. Quyền và giới hạn cụ thể trong hợp đồng/luật là gì?
2. Có thể chứng minh hiệu lực qua kết quả access review đã che, walkthrough hoặc báo cáo độc lập không?
3. Vendor có thể bảo vệ thông tin khách khác trong quá trình cung cấp không?
4. Những điều nào vẫn chưa xác minh nếu vendor chỉ nói “tin chúng tôi”?
5. Dữ liệu có cần tạm ngừng mở rộng hoặc hạn chế quyền trong thời gian chưa được làm rõ không?

**Cách xử lý:** Làm việc qua đầu mối hợp đồng và an ninh, đề xuất phương án giảm tiết lộ nhưng vẫn chứng minh control, ghi finding và quyết định theo thẩm quyền. Không tự đòi mật khẩu admin hay quét hạ tầng trái phép.

**Bài học:** **Bí mật an ninh là một giới hạn cần tôn trọng, không phải lý do mặc định để khỏi chứng minh trách nhiệm.**

### Tình huống C — Xác nhận xóa chỉ có một dòng “Done”

**Bối cảnh:** Người học yêu cầu xóa dữ liệu thuộc phạm vi được xác định. Tổ chức gửi lệnh cho vendor CRM; vendor trả “Done”. Sau đó người dùng vẫn nhận email từ nhà cung cấp chiến dịch tiếp thị và một bản ghi cũ xuất hiện sau lần restore.

**Điểm cần phân tích:**

- “Done” nghĩa là đã nhận lệnh, đã xử lý CRM chính hay đã kiểm chứng các nguồn?
- Email provider và marketing service có cùng phạm vi và cơ sở xử lý không?
- Backup/restore, queue và subprocessor có thể tái tạo dữ liệu không?
- Những dữ liệu có ngoại lệ lưu giữ hợp lệ là gì?
- Tổ chức đã phản hồi người dùng những gì, có vượt bằng chứng không?

**Cách xử lý:** Yêu cầu **mã request, trạng thái từng nguồn, lệnh suppression, quy tắc backup/restore và xác nhận theo phạm vi**. Đánh giá nghĩa vụ, khắc phục điểm chưa đạt, không dùng một email “Done” làm chứng cứ xóa toàn bộ.

**Bài học:** **Bằng chứng thực thi cần gắn với bản sao, điều kiện và trạng thái thật.**

### Tình huống D — Dịch vụ AI được bật như tính năng mặc định

**Bối cảnh:** Vendor hỗ trợ khách hàng tích hợp AI tự động tóm tắt các cuộc trò chuyện. Chức năng bật qua remote config, dữ liệu ticket được gửi tới một provider AI ở vùng khác. Vendor chỉ gửi bản cập nhật điều khoản chung, không cung cấp bản đồ dữ liệu hoặc retention của AI.

**Điểm cần phân tích:**

1. Nội dung ticket chứa dữ liệu cá nhân/sức khỏe, thông tin người khác hoặc bí mật gì?
2. AI nhận dữ liệu với vai trò gì, có dùng huấn luyện hoặc lưu tiếp không?
3. Có subprocessor, chuyển vùng hoặc thay đổi mục đích không?
4. Có điều kiện thông báo, cơ sở xử lý, lựa chọn hoặc đánh giá tác động liên quan không?
5. Có khả năng tắt tính năng, giảm đầu vào hoặc tạo dữ liệu thử không?

**Cách xử lý:** Tạm hoãn/khoanh phạm vi tính năng theo thẩm quyền nếu chưa đáp ứng điều kiện, yêu cầu tài liệu luồng và bằng chứng kiểm soát, kiểm tra request thực tế bằng dữ liệu giả, rồi quyết định theo luật/hợp đồng.

**Bài học:** **Thay đổi ở vendor có thể tạo bên nhận và mục đích mới dù khách hàng không thay ứng dụng.**

### Tình huống E — Báo cáo “mọi tài khoản có MFA” nhưng còn đường ngoại lệ

**Bối cảnh:** Vendor gửi policy yêu cầu MFA, screenshot cài đặt tenant chính và báo cáo đào tạo nhân viên. Một cuộc review phát hiện tài khoản break-glass vẫn có thể truy cập dữ liệu khách không qua lớp kiểm soát tương đương và chưa có audit đủ phạm vi.

**Điểm cần phân tích:**

- Khẳng định ban đầu bao phủ những tài khoản/đường truy cập nào?
- Break-glass có thẩm quyền, thời hạn và giám sát thế nào?
- Có log cấp/sử dụng/thu hồi, quy trình review sau sự kiện không?
- Có biện pháp giảm rủi ro trong khi sửa không?

**Cách xử lý:** Ghi **gap về scope/effectiveness**, không tuyên bố mọi tài khoản không an toàn hoặc đã xâm phạm nếu chưa có chứng cứ. Yêu cầu giảm quyền, kiểm tra event và retest đường ngoại lệ, đối chiếu mức rủi ro với loại dữ liệu.

**Bài học:** **Một hình ảnh cấu hình đúng chưa chứng minh mọi đường truy cập đều được kiểm soát.**

### Tình huống F — Nhà xử lý phụ đổi vùng truy cập

**Bối cảnh:** CRM dùng subprocessor mới để cung cấp dịch vụ hỗ trợ 24/7. Dữ liệu vẫn được lưu trên server cũ nhưng nhân viên vùng khác có quyền xem hồ sơ trực tuyến. Khách hàng chỉ biết khi một nhân viên hỏi về thay đổi timezone trong audit log.

**Điểm cần phân tích:**

- Quyền remote access có làm phát sinh xử lý/chuyển dữ liệu liên quan luật không?
- Cơ chế thông báo và phê duyệt nhà xử lý phụ trong hợp đồng đã được thực hiện?
- Có dữ liệu nhạy cảm, quyền truy cập rộng, download hoặc log ở vùng mới?
- Có yêu cầu minh bạch hoặc đánh giá tác động theo luật thực tế không?
- Những quyền và hợp đồng downstream nào cần đối soát?

**Cách xử lý:** Yêu cầu danh sách subprocessor, quốc gia/vùng xử lý và kiểm soát truy cập; Security/Privacy/Legal xem điều kiện. Có thể giới hạn quyền tạm theo thẩm quyền cho tới khi làm rõ.

**Bài học:** **Không chuyển database không đồng nghĩa mọi hoạt động đều nằm trong một vùng pháp lý.**

### Tình huống G — Audit làm lộ dữ liệu khách hàng khác

**Bối cảnh:** Auditor đề nghị chứng minh tenant isolation. Vendor gửi một tệp log hàng triệu dòng, có email và request body của nhiều khách hàng ngoài phạm vi. Tệp được tải về và lưu trong một thư mục audit mở cho toàn bộ dự án.

**Điểm cần phân tích:**

1. Bằng chứng yêu cầu ban đầu có thật cần raw log không?
2. Vendor có cơ sở/điều kiện cung cấp dữ liệu khách khác cho auditor không?
3. Kho nhận evidence có phân quyền và retention phù hợp không?
4. Có thể thay bằng test với tenant giả, thống kê, báo cáo độc lập hoặc mẫu che dữ liệu không?
5. Cần xử lý dữ liệu đã gửi nhầm ra sao theo quy trình sự cố?

**Cách xử lý:** Báo đúng đầu mối, giảm/thu hồi quyền và xử lý tệp theo quy trình, bảo toàn chứng cứ cần thiết, yêu cầu bản mới ít dữ liệu hơn. Không tiếp tục chia file thô tới nhóm khác “để cùng kiểm tra”.

**Bài học:** **Quá trình kiểm tra privacy cũng phải tuân thủ minimization và bảo vệ bên liên quan.**

### Tình huống H — Finding đóng vì vendor gửi kế hoạch

**Bối cảnh:** Báo cáo audit cho thấy vendor giữ quyền tài khoản nhà thầu đã nghỉ dự án. Vendor gửi kế hoạch “sẽ tự động thu hồi trong bản phát hành tới” và đánh dấu finding đã khắc phục. Không có log thu hồi hay kiểm chứng.

**Điểm cần phân tích:**

- Đã thay đổi cấu hình hay chỉ thay policy?
- Tài khoản cũ hiện còn truy cập được không?
- Những dữ liệu nào có thể bị xem ngoài nhu cầu?
- Có cần khắc phục tạm thời hoặc đánh giá truy cập đã xảy ra?
- Ai có thẩm quyền xác nhận đóng finding?

**Cách xử lý:** Giữ **REMEDIATION_PENDING**, yêu cầu bằng chứng thực thi và retest IAM. Nếu rủi ro hiện tại cao, cân nhắc thu hồi quyền/hạn chế luồng theo quy trình; xác minh hậu quả và nghĩa vụ khi liên quan.

**Bài học:** **Kế hoạch sửa là dấu hiệu tiến triển, chưa phải bằng chứng sửa thành công.**

## 28. Những trường hợp biên thường gây sai kết luận

### 28.1. Vendor rất lớn, chỉ cung cấp báo cáo chuẩn

Một dịch vụ hạ tầng lớn có thể cung cấp bộ bằng chứng chuẩn, shared responsibility, báo cáo độc lập và quy trình audit theo hợp đồng, không cho mọi khách vào datacenter. Cách tiếp cận đúng là **xác định bằng chứng có đủ cho rủi ro và nghĩa vụ thực tế không**, không tự kết luận vendor vi phạm chỉ vì không cho “tham quan mọi hệ thống”.

Nếu vẫn còn khoảng trống quan trọng, tổ chức cần lựa chọn phù hợp: thêm kiểm soát do khách hàng thực hiện, giảm dữ liệu, chọn cấu hình khác, xin assurance bổ sung hoặc xem nhà cung cấp thay thế.

### 28.2. Vendor nhỏ, chưa có SOC 2

Không có SOC 2 **không tự chứng minh** dịch vụ không an toàn hoặc không tuân thủ luật. Cần xem loại dữ liệu, vai trò, bằng chứng kiểm soát vận hành và các phương án assurance phù hợp. Một vendor nhỏ có thể cung cấp walkthrough, access review, pen-test summary và retention test có phạm vi tốt. Nhưng với rủi ro cao, thiếu đánh giá độc lập có thể là **khoảng trống cần quyết định**.

### 28.3. Dịch vụ miễn phí hoặc mã nguồn mở

Không có hợp đồng commercial đầy đủ không tự cho phép tổ chức gửi dữ liệu cá nhân. Phải xác định ai thực sự nhận/xử lý dữ liệu, quyền và nghĩa vụ tương ứng, khả năng kiểm tra, chính sách lưu và khả năng ngừng/xóa. Nếu không thể có assurances cần thiết, có thể phải tránh dùng dữ liệu thật.

### 28.4. Dữ liệu được mã hóa đầu cuối

Vendor có thể không xem plaintext nếu thiết kế và quản lý khóa thực sự giới hạn họ. Tuy nhiên vẫn phải xem **metadata, khả năng truy cập tài khoản, tần suất, IP, log, backup và việc xử lý phụ**. “End-to-end encrypted” không tự có nghĩa vendor không xử lý bất kỳ dữ liệu cá nhân nào.

### 28.5. Bên ngoài chỉ nhận dữ liệu được gọi là “ẩn danh”

Nếu dữ liệu đã được ẩn danh thực chất theo bối cảnh và luật, một số nghĩa vụ xử lý dữ liệu cá nhân có thể khác. Nhưng phải kiểm tra:

- Phương pháp khử nhận diện.
- Các trường đặc biệt hiếm và nguy cơ kết hợp nguồn ngoài.
- Bảng ánh xạ hoặc khóa liên kết còn tồn tại không.
- Bên nhận có dữ liệu khác để tái nhận diện không.
- Kết quả có phù hợp tiêu chí pháp lý áp dụng không.

Không xem hash email hoặc xóa tên là bằng chứng tuyệt đối đã vô danh.

### 28.6. Khách hàng cần bằng chứng trong sự cố ngay lúc hệ thống đang bị khoanh vùng

Vendor có thể chưa biết toàn bộ phạm vi trong giờ đầu. Cần một cơ chế **thông tin sơ bộ, cập nhật theo phát hiện, ghi bất định và bằng chứng dần được xác minh**, không yêu cầu báo cáo kết luận cuối ngay rồi gây chậm khoanh vùng. Thời hạn và nội dung thông báo phải theo luật/hợp đồng có hiệu lực.

### 28.7. Một yêu cầu quyền đã được xử lý nhưng có ngoại lệ lưu hợp lệ

Không mặc định “vendor vẫn giữ một chứng từ” là luôn sai; cần xem bản chất dữ liệu, cơ sở/điều kiện, nghĩa vụ lưu, quyền và thời hạn. Tuy nhiên “có backup” hoặc “policy cho lưu” cũng không phải lý do chung để bỏ qua yêu cầu quyền. Bằng chứng phải thể hiện **phạm vi và lý do được thẩm định**.

### 28.8. Báo cáo độc lập có finding nhưng vendor nói “không ảnh hưởng khách hàng”

Cần xem finding tác động tới control/dữ liệu nào, đã có biện pháp khắc phục, bên nào trong phạm vi, và vendor dựa vào chứng cứ nào để kết luận không ảnh hưởng. Không tự suy mọi finding đều là sự cố dữ liệu, cũng không tự bỏ qua một sai lệch có thể khiến quyền riêng tư bị ảnh hưởng.

### 28.9. Khách hàng muốn kiểm tra subprocessor trực tiếp

Có thể cần một cơ chế qua vendor chính, báo cáo độc lập hoặc kiểm tra được thỏa thuận, thay vì truy cập trực tiếp tất cả bên phụ. Tính phù hợp phụ thuộc quyền và nghĩa vụ thực tế. Nếu chain không minh bạch tới mức không thể đáp ứng yêu cầu quan trọng, ghi nhận khoảng trống, hạn chế rủi ro và quyết định theo thẩm quyền.

### 28.10. Nhân viên tổ chức tự đánh dấu “vendor đã đạt”

Nếu một người nhận report, tự nhập kết luận và tự cấp quyền dữ liệu nhạy cảm cho vendor mà không có nguồn phê duyệt đáng tin cậy hoặc review theo quy chế, có nguy cơ mất tính độc lập và giải trình. Nên thiết kế **phân quyền, trạng thái, người phê duyệt và lịch sử** phù hợp mức rủi ro.

## 29. Kiểm thử chương trình evidence assurance bằng tình huống giả

### 29.1. Vì sao cần kiểm thử quy trình audit?

Một chương trình kiểm tra có thể có nhiều biểu mẫu và chính sách nhưng vẫn thất bại khi:

- Hệ thống chấp nhận báo cáo sai dịch vụ.
- Trạng thái **RECEIVED** bị hiểu thành **VERIFIED**.
- Kho evidence cho mọi nhân viên tải report bí mật.
- Finding đóng khi vendor chỉ gửi kế hoạch.
- Kênh khẩn báo sự cố không được thử.
- Thay subprocessor không mở lại đánh giá.
- Tài liệu hết hạn nhưng quyền sử dụng vendor vẫn tự gia hạn.

Cần thử với **mã hồ sơ giả và chứng cứ mô phỏng**, không dùng dữ liệu cá nhân của khách thật.

### 29.2. Kiểm thử metadata evidence

| Test | Dữ liệu thử | Kết quả mong đợi |
| --- | --- | --- |
| Sai dịch vụ | SOC report của product B, yêu cầu product A | Không chấp nhận phạm vi |
| Sai kỳ | Kỳ báo cáo không bao phủ giai đoạn cần | Ghi khoảng trống, yêu cầu bổ sung |
| Thiếu người xác minh | File có chữ “approved” nhưng không có review đáng tin | Không tự đánh dấu đạt |
| Có ngoại lệ chưa xử lý | Report nêu control IAM chưa đủ | Ghi finding, không bỏ ngoại lệ |
| Nguồn không đáng tin | Bên gửi tự điền reviewer/approval | Không lấy làm quyết định chính thức |
| Hết hạn | Báo cáo/biện pháp không còn phản ánh hệ thống | Trigger rà soát lại |
| Bằng chứng có raw PII | Tệp thử chứa dữ liệu mẫu đánh dấu nhạy cảm | Chặn/chuyển kênh phù hợp, giảm dữ liệu |
| Bên nhận chưa được duyệt | Yêu cầu chia sẻ evidence ra ngoài nhóm audit | Từ chối hoặc xin thẩm quyền |

### 29.3. Kiểm thử quyền trên evidence portal

Một bộ test tối thiểu:

1. Reviewer A được xem report của vendor thuộc danh mục được giao.
2. Reviewer B không thuộc dự án không thể mở link report.
3. Tài khoản vendor chỉ được tải tài liệu mình gửi hoặc xem trạng thái được phép.
4. Ticket theo mã không đoán được nhưng vẫn cần **authorization tại server**.
5. Một tài khoản đã chuyển nhóm/hết hạn mất quyền.
6. File có nhãn hạn chế không thể được đưa vào workspace công khai ngoài quy trình.
7. Tác vụ tải/xóa/sửa status để lại audit vừa đủ, không lưu raw file lần nữa trong log.
8. Tính năng xuất kết quả cho Business chỉ đưa **kết luận** không kèm toàn bộ report bí mật.

### 29.4. Kiểm thử remediation

Tạo finding giả **IAM quyền vendor quá rộng**:

- Trạng thái ban đầu: GAP_FOUND.
- Vendor gửi email hứa sửa → REMEDIATION_PENDING.
- Vendor cung cấp ticket đã thực thi → chờ retest.
- Retest phát hiện một tài khoản còn quyền → giữ mở, không ghi Verified.
- Retest lần tiếp theo chứng minh tất cả tài khoản trong phạm vi mẫu đã được xử lý → có thể đóng theo mức đã xác minh.
- Sau khi subprocessor đổi cách đăng nhập → mở lại phần đánh giá liên quan.

### 29.5. Kiểm thử tình huống thiếu bằng chứng

Cho vendor thử phản hồi “không thể cung cấp log vì dữ liệu khách hàng khác”. Đội audit nên:

- Hiểu lý do và quyền/giới hạn.
- Đề xuất tài liệu đã che hoặc independent assurance.
- Ghi rõ phần nào vẫn chưa được kiểm.
- Chuyển quyết định rủi ro cho người có thẩm quyền.
- Không yêu cầu vi phạm quyền riêng tư của khách hàng khác để chứng minh kiểm soát.

### 29.6. Kiểm thử quy trình khẩn

Diễn tập: có dấu hiệu vendor làm lộ ticket khách hàng nhưng chỉ xác minh được một phần. Đo khả năng:

1. Tiếp nhận và phân loại sự kiện.
2. Kết nối đầu mối Security/Privacy/Vendor.
3. Yêu cầu bằng chứng có phạm vi và bảo vệ phù hợp.
4. Phân biệt dữ kiện, giả định và điều chưa rõ.
5. Khoanh vùng theo quyền.
6. Phối hợp nghĩa vụ thông báo theo luật/hợp đồng.
7. Xác nhận khắc phục và theo dõi sau sự cố.

Không dùng dữ liệu thật hoặc tạo xâm nhập trái phép để “diễn tập”.

## 30. Bảng kiểm trước, trong và sau cuộc kiểm tra

### 30.1. Trước khi yêu cầu bằng chứng

| Câu hỏi | Điều cần có |
| --- | --- |
| Bên nhận là ai và thuộc vai trò gì? | Phân tích theo hoạt động, không chỉ tên nhà cung cấp |
| Tổ chức có quyền yêu cầu điều gì? | Căn cứ luật/hợp đồng và thẩm quyền |
| Có mục tiêu kiểm tra cụ thể không? | Control, hoạt động, quyết định cần đưa ra |
| Có biết dữ liệu nào đang được xử lý? | Data map, loại dữ liệu, chủ thể, quy mô |
| Có xác định dịch vụ/region/kỳ đúng không? | Scope rõ, không yêu cầu báo cáo chung không liên quan |
| Đã xác định mức rủi ro đối với cá nhân? | Impact, likelihood, điểm chưa biết |
| Có thể dùng bằng chứng ít nhạy cảm hơn không? | Báo cáo độc lập, redaction, walkthrough, sampling |
| Có kênh, người nhận và retention cho evidence? | Evidence portal và IAM phù hợp |
| Có cách xử lý nếu vendor từ chối? | Phương án thay thế và đường quyết định |
| Có đầu mối chuyên trách khi là yêu cầu khẩn? | Incident/security/privacy/escalation |

### 30.2. Trong khi thu thập và đánh giá

| Câu hỏi | Điều cần kiểm tra |
| --- | --- |
| Tệp nhận được đúng dịch vụ? | Scope và pháp nhân |
| Kỳ kiểm tra có đúng? | Ngày, phiên bản, cầu nối cho thay đổi |
| Người tạo/chứng nhận có đáng tin? | Tổ chức đánh giá, người xác nhận, nguồn |
| Bằng chứng là policy hay vận hành? | Design vs effectiveness |
| Có ngoại lệ/bất thường? | Findings, caveats, complement controls |
| Có control thuộc trách nhiệm khách hàng? | Cấu hình IAM/retention của chính tổ chức |
| Có dữ liệu không cần thiết trong evidence? | PII, secrets, dữ liệu khách khác, cần giảm |
| Có các bên phụ liên quan? | Subprocessor và quyền/chuỗi xử lý |
| Có điều không thể xác minh? | Ghi thiếu dữ kiện, không suy đoán |
| Có phát hiện cần hành động ngay? | Escalation theo mức rủi ro và nghĩa vụ |

### 30.3. Khi kết luận

| Câu hỏi | Điều cần có |
| --- | --- |
| Kết luận có gắn với control, scope và kỳ? | Tránh “vendor luôn compliant” |
| Bằng chứng có reference? | Có thể đối chiếu mà không sao chép raw data |
| Finding có owner và hạn? | Kế hoạch rõ, mức ưu tiên tương xứng |
| Có biện pháp tạm thời khi rủi ro cao? | Giảm dữ liệu, quyền, tính năng hoặc luồng theo thẩm quyền |
| Đã retest việc sửa? | Không chỉ nhận lời hứa hoặc ticket đóng |
| Ai quyết định rủi ro còn lại? | Thẩm quyền và căn cứ được ghi |
| Có nghĩa vụ với cá nhân/cơ quan không? | Privacy/Legal đánh giá theo luật áp dụng |
| Có trigger đánh giá lại? | Sự cố, thay đổi vendor, data/region/subprocessor |
| Bằng chứng audit được bảo vệ và có hạn lưu? | Kho, quyền, lịch dọn và xóa phù hợp |

### 30.4. Khi chấm dứt dịch vụ

- Quyền API, remote support và credential đã được thu hồi?
- Data export/return có đúng phạm vi và bảo vệ không?
- Vendor và subprocessor có xác nhận xóa/giữ theo cơ sở phù hợp?
- Backup/restore có cơ chế ngăn dữ liệu quay lại ngoài phạm vi?
- Có yêu cầu quyền hoặc sự cố chưa đóng?
- Có dữ liệu phát sinh trong log, AI, SDK và tệp hỗ trợ không?
- Hồ sơ audit, hợp đồng và bằng chứng cuối đã được phân loại/hạn lưu?
- Data catalog, thông báo và danh sách vendor đã cập nhật?

### 30.5. Bảng kiểm 60 giây dành cho Product/Support

Khi một đồng nghiệp nói “vendor đã đạt audit”, hãy hỏi:

1. **Đạt cho dịch vụ nào, trong kỳ nào?**
2. **Ai đã đánh giá bằng chứng gì?**
3. **Có ngoại lệ hoặc trách nhiệm khách hàng nào chưa làm?**
4. **Có thay đổi mới từ lúc kiểm tra không?**
5. **Điều này đã đủ cho mục đích chia sẻ dữ liệu cá nhân cụ thể chưa?**

Nếu chưa trả lời được, đừng dùng câu “đã được audit đầy đủ” để trấn an người dùng hoặc cho phép một luồng dữ liệu mới.

### 30.6. Khi nào nên dừng triển khai hoặc chuyển thẩm quyền?

Các dấu hiệu cần chuyển đánh giá:

- Không biết vendor thực tế xử lý dữ liệu nào/ở đâu.
- Không xác định được vai trò và điều kiện xử lý.
- Vendor từ chối mọi cách chứng minh một control quan trọng.
- Bằng chứng cho thấy truy cập ngoài phạm vi hoặc sai tenant chưa được xử lý.
- Dữ liệu nhạy cảm có thể gửi sang AI/subprocessor mới chưa được xem.
- Không có cách ngừng chia sẻ hoặc xử lý dữ liệu sau mục đích.
- Bằng chứng audit chứa raw customer data hoặc live secrets bị gửi sai.
- Có dấu hiệu sự cố nhưng chưa có kênh phối hợp hợp lệ.

**Không có nghĩa cứ thiếu một tài liệu là bắt buộc ngừng toàn bộ dịch vụ**; hành động phải do người có thẩm quyền quyết định dựa trên luật, hợp đồng, tác động và kiểm soát hiện có. Nhưng không được im lặng đánh dấu đạt khi còn điểm trọng yếu chưa được kiểm.

## 31. Những ngộ nhận thường gặp

**“Có hợp đồng với vendor là đủ trách nhiệm giải trình.”** Hợp đồng đặt nghĩa vụ nhưng cần kiểm tra việc thực thi trong phạm vi có ý nghĩa.

**“Có quyền audit nghĩa là muốn vào hệ thống nào cũng được.”** Quyền phải dựa trên pháp luật/hợp đồng, phạm vi và quy trình, tôn trọng bí mật và quyền của bên khác.

**“Mọi bên thứ ba đều là processor nên đều phải cho audit như nhau.”** Vai trò phụ thuộc hoạt động, có thể là controller độc lập, joint controller, subprocessor hoặc bên nhận khác.

**“SOC 2 hoặc ISO bảo đảm vendor luôn compliant với mọi luật privacy.”** Báo cáo/chứng nhận có phạm vi, kỳ, mục tiêu và giới hạn; không tự kết luận mọi hoạt động dữ liệu cá nhân.

**“SOC 2 Type 1 và Type 2 giống nhau.”** Chúng có cách tập trung khác nhau vào thời điểm/thiết kế và kỳ vận hành; phải xem chi tiết báo cáo thật.

**“Vendor có chứng nhận tập đoàn nghĩa là dịch vụ đang dùng đã được kiểm.”** Phải xác minh pháp nhân, sản phẩm, vùng và boundary cụ thể.

**“Nhận tài liệu nghĩa là đã kiểm tra xong.”** RECEIVED khác REVIEWED và VERIFIED_WITHIN_SCOPE.

**“Không có phát hiện trong report nghĩa là không có rủi ro.”** Có thể kiểm tra chưa bao phủ đúng hoạt động hoặc thiếu dữ liệu trong kỳ.

**“Báo cáo audit không nhắc tới subprocessor tức là không có subprocessor.”** Cần danh mục và phạm vi/điều kiện sử dụng, không suy từ im lặng.

**“NDA đủ để chia sẻ raw customer data cho auditor.”** NDA không thay tính cần thiết, quyền truy cập và điều kiện chia sẻ dữ liệu cá nhân.

**“Bằng chứng càng nhiều, càng thô, càng đáng tin.”** Khối lượng không đồng nghĩa chất lượng; raw logs có thể làm lộ dữ liệu của người khác.

**“Muốn chứng minh mã hóa phải xin private key.”** Có cách kiểm chứng thiết kế/quản lý khóa mà không yêu cầu bí mật có thể gây nguy cơ.

**“Một screenshot cấu hình chứng minh mọi phiên đều vận hành đúng.”** Cần phạm vi và hiệu lực, gồm trường hợp ngoại lệ/break-glass.

**“Có policy retention thì dữ liệu đã được xóa đúng.”** Chính sách chưa chứng minh job, queue, backup và vendor đã xử lý.

**“Vendor trả ‘Done’ tức là mọi bản sao đã xóa.”** Phải xem “Done” là nhận lệnh, hoàn thành một nguồn hay đã đối soát phạm vi.

**“Hệ thống ở trong nước thì chắc không có truy cập xuyên biên giới.”** Remote support, SDK, log và nhà xử lý phụ có thể liên quan.

**“Chưa phát hiện sự cố nên không cần bằng chứng khả năng incident response.”** Năng lực chuẩn bị và diễn tập vẫn quan trọng.

**“Audit định kỳ một lần là đủ cho mọi thay đổi.”** Cần trigger khi data/AI/region/vendor/subprocessor hoặc quyền thay đổi đáng kể.

**“Đã có kiểm toán độc lập thì khách hàng không cần làm gì.”** Báo cáo có thể chỉ rõ trách nhiệm khách hàng (ví dụ cấu hình IAM và retention).

**“Mọi finding đều là vi phạm dữ liệu cá nhân.”** Cần đánh giá bản chất, khả năng ảnh hưởng và nghĩa vụ; không suy rộng.

**“Không có bằng chứng nghĩa là không có sự cố.”** Thiếu bằng chứng là độ bất định, không phải chứng cứ không có sự kiện.

**“Một thư hứa sửa là đủ đóng finding.”** Cần xác minh thực thi trong phạm vi thích hợp.

**“Có thể chấp nhận rủi ro nội bộ để miễn mọi nghĩa vụ luật định.”** Phê duyệt nội bộ không vô hiệu quy định bắt buộc.

**“Nếu vendor từ chối bằng chứng nhạy cảm thì chắc chắn đang che giấu.”** Có thể có giới hạn chính đáng; xem cách chứng minh thay thế và ghi khoảng trống.

**“Không cung cấp chứng nhận đồng nghĩa dịch vụ không thể an toàn.”** Cần đánh giá bằng chứng và rủi ro phù hợp; có thể có phương thức assurance khác.

**“Nếu auditor có quyền thì được xem dữ liệu của mọi khách vendor.”** Quyền riêng tư của khách khác và bảo mật đa thuê phải được bảo vệ.

**“Audit chỉ là công việc của Security.”** Mục đích, quyền, minh bạch, DSR, retention, hợp đồng và vendor cần phối hợp Product, Privacy/Legal, Ops và các owner.

**“Dữ liệu đã được hash là không còn dữ liệu cá nhân nên khỏi kiểm tra.”** Còn cần xem khả năng liên kết, nhận diện lại và ngữ cảnh.

**“Một finding đóng thì mãi mãi không cần review nữa.”** Kết luận có phạm vi, kỳ; thay đổi hoặc chứng cứ mới có thể yêu cầu mở lại.

**“Có đầy đủ checkbox phê duyệt trong YAML là được phép dùng dữ liệu.”** Metadata có thể bị sửa; quyết định cần nguồn tin cậy và điều kiện xử lý thực chất.

**“Quyền kiểm tra cho phép gây gián đoạn hoặc quét xâm nhập không giới hạn.”** Kiểm thử cần scope, rules of engagement và thẩm quyền phù hợp.

**“Đã thu hồi API key nghĩa là vendor không còn bản sao dữ liệu.”** Bản sao cũ có thể ở DB, log, backup hoặc subprocessor.

**“Bằng chứng audit không phải dữ liệu cần bảo vệ.”** Report có thể chứa thông tin bí mật, kiến trúc và PII; phải có quyền, mục đích và retention.

**“Chỉ cần đánh giá rủi ro công ty bị phạt.”** Cần xem hậu quả đối với quyền và tự do của những cá nhân có dữ liệu.

**“Bằng chứng đạt về an ninh chứng minh sử dụng dữ liệu đúng mục đích.”** Security và privacy liên quan nhưng không thay thế nhau; dữ liệu mã hóa vẫn có thể bị dùng ngoài mục đích.

## 32. Câu hỏi tự kiểm tra và bài tập

### 32.1. Câu hỏi kiểm tra hiểu biết

1. Sự khác nhau giữa quyền kiểm tra và quyền yêu cầu bằng chứng là gì? Vì sao cần ghi phạm vi?
2. Vì sao vendor có chứng nhận ISO/IEC 27001 chưa đủ để kết luận mọi yêu cầu xóa đã được thực thi?
3. Một báo cáo SOC 2 Type 2 có kỳ kết thúc sáu tháng trước. Khi vendor thêm AI sau kỳ, bạn cần làm gì?
4. Nêu sáu chiều để xem bằng chứng có chất lượng và liên quan đến quyết định hay không.
5. Một processor chỉ cung cấp marketing brochure. Chương trình audit nên ghi trạng thái gì, làm gì tiếp?
6. Vì sao cùng một công ty vendor có thể vừa là processor trong một hoạt động, vừa là controller trong hoạt động khác?
7. Tổ chức có thể mặc định kiểm tra trực tiếp mọi subprocessor không? Cần xem yếu tố nào?
8. Ví dụ về **bằng chứng thiết kế** và **bằng chứng hiệu lực vận hành** cho việc thu hồi quyền nhân viên.
9. Vì sao việc nhận một file chứa log mọi khách hàng khác không phải cách audit tốt?
10. Khi vendor từ chối cung cấp sơ đồ hệ thống chi tiết, có những phương án assurance ít xâm lấn hơn nào?
11. Một chính sách retention nêu 90 ngày (giả định). Bằng chứng gì cần để xem cấu hình và việc thực thi?
12. Nếu backup chứa dữ liệu đã phải xóa, những điều kiện thực tế nào cần xem trước khi kết luận?
13. Vendor nói đã xóa, nhưng không nêu scope. Phản hồi nội bộ nào là chính xác?
14. Tại sao thay đổi vùng hỗ trợ từ xa có thể cần review dù database vẫn ở cùng server?
15. Làm sao xem báo cáo SOC có trách nhiệm cấu hình nào thuộc về khách hàng?
16. Vì sao không thể dùng phép chấm L×I làm kết luận pháp lý cho mọi rủi ro?
17. Những tình huống nào kích hoạt audit theo sự kiện ngoài lịch định kỳ?
18. Khi một control không có đủ chứng cứ, “not applicable”, “insufficient evidence” và “verified” khác gì?
19. Cách sử dụng tài liệu audit trong điều tra sự cố cần cân bằng điều gì?
20. Vì sao “vendor đã lên kế hoạch sửa” không phải “vendor đã sửa xong”?
21. Khi kết thúc hợp đồng, những bằng chứng nào cần xem ngoài việc thu hồi API key?
22. Nêu ba cách giảm khối lượng dữ liệu cá nhân được chuyển trong quá trình kiểm tra.
23. Khi một vendor có báo cáo độc lập không có finding, nhưng API của tổ chức cấu hình lộ dữ liệu, ai cần hành động?
24. Vì sao cần xác định nguồn phê duyệt đáng tin cho trạng thái “accepted”?
25. Quyền kiểm tra giúp thực thi Privacy by Design và quyền chủ thể dữ liệu ở những điểm nào?

### 32.2. Bài tập A — Lập chương trình kiểm tra CRM

**Bối cảnh giả định:** Một nền tảng học tập thuê CRM để quản lý ticket. Dữ liệu gồm mã tài khoản, email, lịch sử trao đổi hỗ trợ và đôi khi có thông tin nhạy cảm do người dùng tự gửi. Vendor có báo cáo SOC 2, dùng cloud hosting và một nhóm hỗ trợ ngoài quốc gia của khách hàng.

**Yêu cầu:**

1. Xác định bên chịu trách nhiệm, vai trò xử lý theo hoạt động và những dữ liệu liên quan.
2. Viết ba mục tiêu audit cụ thể cho IAM, DSR/xóa và subprocessor.
3. Chọn bằng chứng ít xâm lấn cho từng mục tiêu.
4. Xác định phạm vi kỳ, sản phẩm, vùng và trách nhiệm bên khách hàng.
5. Xác định khi nào cần review pháp lý về chuyển dữ liệu và nghĩa vụ minh bạch.
6. Viết một thư yêu cầu bằng chứng ngắn theo phần 17.
7. Lập trạng thái cho từng item khi chưa nhận, khi nhận sai phạm vi và khi đã review.
8. Đưa ra quyết định có điều kiện nếu chỉ hai trong ba mục tiêu được chứng minh.

**Tiêu chí đạt:** Đúng nguồn quyền, phạm vi, bằng chứng và rủi ro; không coi báo cáo tổng quát là đủ mọi nghĩa vụ.

### 32.3. Bài tập B — Phân tích chứng nhận và khoảng trống

**Bối cảnh giả định:** Vendor cung cấp:

- Chứng nhận ISO của công ty mẹ.
- Báo cáo SOC 2 Type 1 cho dịch vụ A.
- Kết quả penetration test cho ứng dụng B.
- Bản mô tả “đã xóa dữ liệu đúng lịch” không có job reference.
- Danh sách subprocessor cũ hơn một năm.

Bạn đang dùng dịch vụ CRM C.

**Yêu cầu:**

1. Tạo bảng chứng cứ, nguồn, sản phẩm/pháp nhân, kỳ, control và mức liên quan.
2. Đánh giá liệu có thể kết luận cho CRM C không.
3. Chỉ rõ báo cáo nào chỉ phản ánh design hoặc an ninh mà không chứng minh DSR.
4. Đề nghị ba bằng chứng bổ sung đúng mục tiêu.
5. Nêu nguy cơ nếu vendor vừa mở AI/subprocessor.
6. Thiết kế cách ghi “chưa đủ bằng chứng” và đường chuyển quyết định.
7. Xác định phương án giảm phụ thuộc dữ liệu trong thời gian chờ.

**Tiêu chí đạt:** Không suy rộng phạm vi; phát hiện trách nhiệm khách hàng và các điều chưa kiểm.

### 32.4. Bài tập C — Thiết kế điều khoản audit cho bên xử lý

**Bối cảnh giả định:** Nhà cung cấp lưu dữ liệu hỗ trợ và hệ thống sử dụng nhiều nhà xử lý phụ. Hợp đồng hiện chỉ ghi “bên cung cấp bảo đảm an ninh”.

**Yêu cầu:**

1. Soạn một bảng nội dung cần đàm phán về quyền audit/evidence.
2. Phân biệt audit thường lệ, audit khi có sự cố và kiểm tra khi chấm dứt.
3. Thiết kế cơ chế báo cáo độc lập, walkthrough và audit tăng cường có giới hạn.
4. Đề xuất cách bảo vệ bí mật của vendor và dữ liệu khách hàng khác.
5. Xác định nghĩa vụ hỗ trợ DSR, retention, sự cố và subprocessor.
6. Làm rõ owner, cách ghi finding, remediation và retest.
7. Xác định cách giới hạn kiểm tra không gây gián đoạn hệ thống.
8. Giải thích tại sao các điều khoản phải được đối chiếu pháp luật áp dụng.

**Tiêu chí đạt:** Cân bằng khả năng chứng minh nghĩa vụ với quyền hạn, an toàn hệ thống và tính thực thi.

### 32.5. Bài tập D — Kiểm chứng yêu cầu xóa với nhiều bản sao

**Bối cảnh giả định:** Một người dùng có yêu cầu xóa thuộc phạm vi đã được chuyên môn phê duyệt. Dữ liệu nằm ở CRM chính, index tìm kiếm, email service, hệ thống analytics, backup và một subprocessor AI. Vendor phản hồi “Deleted” không nêu nguồn.

**Yêu cầu:**

1. Tạo bản đồ nguồn/đích và bản sao liên quan.
2. Viết bằng chứng tối thiểu cho từng nguồn (mã job, trạng thái, phạm vi, ngoại lệ).
3. Phân biệt “nhận lệnh”, “đang thực thi”, “đã xử lý tại nguồn” và “đã đối soát”.
4. Nêu cách xử lý backup/restore và nguy cơ tái tạo dữ liệu.
5. Xác định vai trò của vendor chính và subprocessor trong phối hợp quyền.
6. Soạn phản hồi nội bộ khi mới có bằng chứng một nguồn.
7. Đề xuất testcase giả để kiểm chứng pipeline xóa không làm lộ dữ liệu thật.
8. Nêu những hạn luật/ngoại lệ phải được xác định theo thực tế, không tự đặt con số.

**Tiêu chí đạt:** Không hứa xóa toàn bộ khi chưa biết bản sao; có bằng chứng tương xứng và cơ chế kiểm tra lại.

### 32.6. Bài tập E — Audit privacy trở thành nguồn rò rỉ

**Bối cảnh giả định:** Auditor yêu cầu vendor đưa toàn bộ access log của khách hàng. Vendor nén tệp và gửi qua email, trong đó có tên, IP, payload và tài khoản của nhiều tổ chức. Tệp được lưu ở bộ nhớ dùng chung; AI nội bộ tự tóm tắt và đưa chi tiết lên hệ thống ticket.

**Yêu cầu:**

1. Chỉ ra những nơi dữ liệu đã bị nhân bản qua quá trình audit.
2. Phân tích quyền, mục đích và điều kiện chia sẻ có thể liên quan.
3. Xác định cách báo, khoanh vùng và bảo vệ chứng cứ theo runbook.
4. Viết lại yêu cầu bằng chứng để chỉ cần metadata và kiểm tra mẫu.
5. Đề xuất nơi lưu, phân quyền, thời hạn và cách xóa bằng chứng.
6. Phân biệt kết luận về sự cố với việc chỉ phát hiện một tệp bị gửi sai.
7. Đề xuất kiểm soát để công cụ AI không tự nhận nội dung audit nhạy cảm.

**Tiêu chí đạt:** Bảo vệ quyền của người dùng và khách hàng khác ngay trong hoạt động kiểm tra.

### 32.7. Bài tập F — Vendor sửa finding chưa có retest

**Bối cảnh giả định:** Cuộc audit phát hiện 12 tài khoản nhà thầu còn quyền CRM sau dự án. Vendor cam kết sửa, gửi ảnh cài đặt mới và đánh dấu “resolved”. Nhưng chưa có báo cáo đối soát và một tài khoản vẫn đăng nhập được.

**Yêu cầu:**

1. Ghi finding theo mẫu quan sát–bằng chứng–phạm vi–rủi ro–owner.
2. Phân biệt sự khác nhau giữa policy mới, screenshot và hiệu lực thực tế.
3. Nêu hành động tạm giảm rủi ro khi chờ sửa theo thẩm quyền.
4. Đề nghị bằng chứng retest, gồm tài khoản ngoại lệ.
5. Xác định tình huống cần đánh giá truy cập trước đó và nghĩa vụ sự cố.
6. Viết tiêu chí đóng finding và trigger mở lại.
7. Xây dashboard trạng thái không làm lộ PII nhân viên/khách.

**Tiêu chí đạt:** Không đóng theo lời hứa, có bằng chứng cải thiện vận hành trong phạm vi.

### 32.8. Bài tập G — So sánh hai nhà cung cấp

**Bối cảnh giả định:** Hai vendor cung cấp dịch vụ hỗ trợ học viên:

- Vendor A có chứng nhận và báo cáo độc lập đúng dịch vụ, nhưng không cho khách hàng thay đổi retention hoặc tắt tính năng AI ngoài mục đích.
- Vendor B chưa có SOC 2, nhưng có IAM phân tầng, log truy cập, tắt AI được, cung cấp bằng chứng xóa và ký thỏa thuận phù hợp với mục đích.

**Yêu cầu:**

1. Không chọn chỉ theo chứng chỉ; lập ma trận nhu cầu dữ liệu thực tế.
2. Phân tích rủi ro đối với cá nhân và điều kiện xử lý ở mỗi bên.
3. Xem những chứng cứ mà vendor A có và còn thiếu.
4. Xem bằng chứng vendor B có, độ tin cậy và phần cần kiểm thêm.
5. Xác định trách nhiệm khách hàng khi tự cấu hình dịch vụ.
6. Đề xuất chọn/giảm phạm vi/tạm hoãn có căn cứ, không cần mặc định vendor nào luôn tốt hơn.

**Tiêu chí đạt:** Đánh giá toàn diện mục đích, kiểm soát, quyền, bằng chứng và khả năng khắc phục.

### 32.9. Bài tập nhóm — Diễn tập audit sau sự cố

Các vai:

- **Product owner:** Xác định mức ảnh hưởng dịch vụ và mục đích cần duy trì.
- **Vendor owner:** Thực thi hợp đồng, kênh trao đổi và escalation.
- **Privacy/Legal:** Xem nghĩa vụ với cá nhân/cơ quan và quyền audit theo luật.
- **Security/Ops:** Khoanh vùng, thu thập chứng cứ an toàn, đánh giá log và kiểm chứng sửa.
- **Vendor control owner:** Phân loại sự kiện và cung cấp thông tin/bằng chứng có giới hạn.
- **Auditor/Risk:** Đánh giá tính đầy đủ và độc lập trong phạm vi.
- **Support:** Chuẩn bị thông tin trả lời cá nhân dựa trên điều đã xác minh.

**Kịch bản:** Phát hiện một API hỗ trợ bên thứ ba có thể trả thông tin sai tenant. Chưa biết đã có bao nhiêu request thành công và dữ liệu nào được tải.

Nhóm cần:

1. Lập danh sách điều biết, chưa biết và giả định.
2. Chọn yêu cầu bằng chứng ưu tiên không làm trì hoãn khoanh vùng.
3. Phân công trách nhiệm và thẩm quyền.
4. Xác định kiểm soát tạm thời và phương án thông tin theo luật.
5. Giữ bí mật dữ liệu liên quan trong quá trình audit.
6. Đặt finding, remediation, retest và điều kiện khôi phục dịch vụ.
7. Thực hiện hồi cứu: hợp đồng, test tenant, logging, vendor review và trigger thay đổi cần sửa gì.

### 32.10. Đáp án định hướng

Không có một bộ chứng nhận hoặc quy trình audit duy nhất đủ cho tất cả tổ chức. Một bài làm tốt cần:

- **Đúng quyền:** Kiểm tra theo vai trò, pháp luật, hợp đồng và thẩm quyền thực tế.
- **Đúng câu hỏi:** Mỗi yêu cầu bằng chứng gắn control, quyết định và rủi ro cụ thể.
- **Đúng phạm vi:** Xác minh dịch vụ, pháp nhân, địa điểm, subprocessor và kỳ.
- **Đúng nguồn:** Đối chiếu tính độc lập, nguồn, phiên bản và lịch sử thay đổi.
- **Đúng dữ liệu:** Không đòi raw PII, bí mật hoặc dữ liệu khách khác khi không cần.
- **Đúng đánh giá:** Tách control design, vận hành, ngoại lệ và phần chưa đủ chứng cứ.
- **Đúng hành động:** Có owner, hạn, remediation, retest và quyết định theo thẩm quyền.
- **Đúng vòng đời:** Evidence tự nó có phân quyền, retention/xóa và khả năng xử lý sự cố.
- **Đúng quyền cá nhân:** Kiểm tra các cam kết về minh bạch, DSR, lưu/xóa, bên nhận và Privacy by Design.

## Kết luận

**Quyền kiểm tra và yêu cầu bằng chứng** không phải quyền thu gom mọi tài liệu hoặc truy cập vô hạn hệ thống của bên xử lý và bên thứ ba. Đó là cơ chế giúp tổ chức **xác minh trách nhiệm bảo vệ dữ liệu cá nhân bằng thông tin đáng tin, đúng phạm vi, đúng thời điểm và đủ để đưa ra quyết định**. Quyền và cách thực hiện phải xuất phát từ **vai trò thực tế, luật và thỏa thuận áp dụng**, đồng thời bảo vệ bí mật kinh doanh, an ninh và quyền riêng tư của các cá nhân liên quan.

Một báo cáo SOC, chứng nhận ISO, policy retention hay cam kết NDA có thể hữu ích, nhưng không thay bằng chứng về **quyền truy cập thực tế, mục đích, luồng đến subprocessor, xử lý yêu cầu quyền, xóa/giữ dữ liệu, sự cố và hiệu lực kiểm soát**. Người đánh giá phải biết điều gì đã được xác minh, điều gì chưa đủ dữ kiện, cần chứng cứ gì thêm và khi nào phải giảm hoặc tạm dừng chia sẻ theo quyết định có thẩm quyền.

Với tư duy **Privacy by Design**, quy trình audit nên bắt đầu bằng **câu hỏi kiểm chứng tối thiểu**, lấy bằng chứng ít xâm lấn nhất vẫn đủ giá trị, bảo vệ chính hồ sơ kiểm tra, gắn phát hiện với trách nhiệm khắc phục và kiểm tra lại. Khi kết hợp data mapping, quyền của chủ thể, retention/xóa, vendor management, đánh giá tác động và kiểm soát phát hành, quyền kiểm tra trở thành công cụ bảo vệ quyền riêng tư **xuyên suốt vòng đời dữ liệu cá nhân**, thay vì một điều khoản chỉ tồn tại trên giấy.
