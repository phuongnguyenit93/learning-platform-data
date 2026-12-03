# Enterprise security policy

## Mở đầu: chính sách cấp doanh nghiệp tạo ra chuẩn mực chung

Một tổ chức có nhiều đơn vị, hệ thống và cách làm việc khác nhau. Bộ phận kinh doanh cần truy cập dữ liệu khách hàng để phục vụ giao dịch; nhóm phát triển cần môi trường thử nghiệm; bộ phận vận hành cần quyền quản trị hệ thống; nhà cung cấp có thể cần kết nối để hỗ trợ dịch vụ. Nếu mỗi đơn vị tự đặt quy tắc, tổ chức dễ xuất hiện các khoảng trống: dữ liệu được chia sẻ không nhất quán, quyền truy cập không được rà soát, sự cố không được báo cáo đúng thời hạn hoặc ngoại lệ không có người phê duyệt.

**Enterprise security policy (chính sách an toàn thông tin cấp doanh nghiệp)** thiết lập định hướng, nguyên tắc và yêu cầu bắt buộc áp dụng chung cho tổ chức. Chính sách thể hiện cam kết của lãnh đạo, xác định phạm vi bảo vệ, phân định trách nhiệm và đặt ra những yêu cầu tối thiểu để các đơn vị xây dựng tiêu chuẩn, quy trình và kiểm soát phù hợp.

Trong module **SECURITY_GOVERNANCE_RISK**, chính sách là cầu nối giữa mục tiêu governance và việc quản lý rủi ro trong hoạt động. Chính sách giúp tổ chức nhận diện tài sản cần bảo vệ, quy định cách đánh giá và xử lý rủi ro, xác định ai có quyền quyết định, theo dõi rủi ro còn lại và duy trì bằng chứng phục vụ quản lý cũng như kiểm toán.

Một chính sách có hiệu lực cần được phê duyệt đúng thẩm quyền, truyền đạt đến người phải thực hiện, chuyển thành yêu cầu có thể kiểm tra và được xem xét lại khi bối cảnh thay đổi. Chỉ ban hành một tài liệu mà không giao trách nhiệm, nguồn lực và cơ chế giám sát thì chưa tạo ra một hệ thống quản trị.

## 1. Enterprise security policy là gì?

Chính sách an toàn thông tin cấp doanh nghiệp là tài liệu quản trị cấp cao do tổ chức phê duyệt, nêu mục đích, phạm vi, nguyên tắc, trách nhiệm và các yêu cầu bắt buộc để bảo vệ thông tin, hệ thống và hoạt động trước rủi ro an toàn thông tin.

Chính sách trả lời những câu hỏi nền tảng:

- Tổ chức cam kết bảo vệ những loại thông tin, tài sản và dịch vụ nào?
- Các mục tiêu bảo mật, toàn vẹn, sẵn sàng và những yêu cầu liên quan được hiểu ra sao?
- Ai chịu trách nhiệm quản lý tài sản, rủi ro, chính sách và kiểm soát?
- Những hành vi hoặc hoạt động nào được phép, bị hạn chế hoặc bị cấm?
- Các đơn vị phải áp dụng yêu cầu tối thiểu nào khi thiết kế và vận hành hệ thống?
- Rủi ro, sự cố, ngoại lệ và vi phạm được báo cáo hoặc xử lý theo cơ chế nào?
- Làm thế nào để xác minh việc tuân thủ và hiệu lực của chính sách?

Chính sách cấp doanh nghiệp thường áp dụng cho toàn tổ chức hoặc phạm vi được xác định rõ. Các chính sách chuyên đề có thể quy định sâu hơn về quản lý truy cập, phân loại dữ liệu, mã hóa, sử dụng thiết bị, phát triển phần mềm, quản lý nhà cung cấp và ứng phó sự cố.

### Chính sách khác gì với tiêu chuẩn, quy trình và hướng dẫn?

| Loại tài liệu | Vai trò | Ví dụ |
| --- | --- | --- |
| Chính sách (policy) | Đặt cam kết, nguyên tắc, phạm vi và yêu cầu bắt buộc ở cấp quản trị | Mọi tài sản thông tin phải có chủ sở hữu và được bảo vệ theo mức phân loại, rủi ro. |
| Tiêu chuẩn (standard) | Quy định yêu cầu kỹ thuật hoặc quản lý cụ thể, thống nhất | Tài khoản quản trị phải sử dụng xác thực đa yếu tố; dữ liệu nhạy cảm phải mã hóa theo tiêu chuẩn được phê duyệt. |
| Quy trình (procedure) | Mô tả trình tự, vai trò, đầu vào, đầu ra và điểm kiểm soát | Quy trình yêu cầu, phê duyệt, cấp, rà soát và thu hồi quyền truy cập. |
| Hướng dẫn (guideline) | Đưa ra khuyến nghị hoặc cách thực hiện trong tình huống cụ thể | Hướng dẫn nhận biết email lừa đảo và báo cáo thư đáng ngờ. |
| Quy định kỹ thuật / cấu hình chuẩn | Mô tả cấu hình được phép hoặc cấu hình cần áp dụng | Baseline cấu hình máy chủ, thiết bị đầu cuối hoặc dịch vụ đám mây. |

Các tài liệu này cần liên kết với nhau. Chính sách nêu điều tổ chức yêu cầu; tiêu chuẩn cụ thể hóa mức tối thiểu; quy trình mô tả cách thực hiện; hướng dẫn giúp người dùng áp dụng đúng trong thực tế. Nếu chính sách yêu cầu rà soát quyền định kỳ nhưng không có quy trình xác định người rà soát, dữ liệu đầu vào và cách lưu bằng chứng, yêu cầu khó được thực hiện nhất quán.

## 2. Mục đích và phạm vi áp dụng

### 2.1. Mục đích

Chính sách cấp doanh nghiệp thường hướng đến các mục tiêu:

1. Bảo vệ tính bảo mật, toàn vẹn và sẵn sàng của thông tin và hệ thống theo mức độ quan trọng.
2. Gắn hoạt động an toàn thông tin với mục tiêu kinh doanh, dịch vụ và nghĩa vụ của tổ chức.
3. Thiết lập nguyên tắc quản lý rủi ro, quyền quyết định và trách nhiệm giải trình.
4. Đặt yêu cầu tối thiểu để các đơn vị triển khai kiểm soát nhất quán.
5. Hỗ trợ bảo vệ dữ liệu khách hàng, nhân viên, đối tác và thông tin nội bộ.
6. Tạo căn cứ cho đào tạo, giám sát, xử lý vi phạm và cải tiến.
7. Cung cấp nền tảng để chứng minh cam kết với lãnh đạo, khách hàng, đối tác, cơ quan quản lý và kiểm toán.

Tùy bối cảnh, tổ chức có thể bổ sung mục tiêu về quyền riêng tư, an toàn con người, khả năng phục hồi, sở hữu trí tuệ, chống gian lận hoặc bảo vệ chuỗi cung ứng.

### 2.2. Phạm vi tổ chức và đối tượng

Phạm vi cần được viết rõ để người đọc biết chính sách áp dụng cho ai và hoạt động nào. Một chính sách có thể áp dụng cho:

- Hội đồng quản trị, ban điều hành và toàn thể nhân viên.
- Nhân viên chính thức, thời vụ, thực tập sinh và người làm việc theo hợp đồng.
- Nhà thầu, tư vấn, nhà cung cấp và bên thứ ba khi họ truy cập thông tin hoặc hệ thống của tổ chức, theo hợp đồng và phạm vi được phép.
- Các đơn vị, chi nhánh, văn phòng, địa điểm và hoạt động thuộc phạm vi quản trị.
- Hệ thống thông tin, ứng dụng, thiết bị, hạ tầng, dịch vụ đám mây và môi trường phát triển/kiểm thử/sản xuất.
- Dữ liệu do tổ chức sở hữu, kiểm soát, xử lý hoặc được giao trách nhiệm bảo vệ.

Nếu có công ty con, liên doanh, đơn vị độc lập hoặc hệ thống do bên thứ ba vận hành, chính sách cần nêu cách áp dụng, yêu cầu tương đương và thẩm quyền chấp thuận khác biệt. Không nên giả định một tài liệu tự động ràng buộc pháp lý mọi đối tác; nghĩa vụ với bên thứ ba cần được đưa vào hợp đồng hoặc thỏa thuận phù hợp.

### 2.3. Phạm vi thông tin và công nghệ

Chính sách cần bao phủ thông tin ở mọi dạng phù hợp: dữ liệu điện tử, tài liệu giấy, trao đổi bằng lời, bản ghi âm, hình ảnh, mã nguồn, bản sao lưu, dữ liệu phân tích và thông tin được xử lý bởi dịch vụ bên ngoài.

Tài sản công nghệ có thể bao gồm máy chủ, máy trạm, thiết bị di động, mạng, thiết bị IoT, hệ thống điều khiển, ứng dụng, cơ sở dữ liệu, nền tảng đám mây, API, công cụ cộng tác và tài khoản dịch vụ. Danh mục cụ thể cần được quản lý trong hệ thống tài sản thay vì cố liệt kê mọi sản phẩm trong chính sách cấp cao.

### 2.4. Quan hệ với pháp luật và nghĩa vụ bên ngoài

Chính sách cần yêu cầu các đơn vị nhận diện và tuân thủ nghĩa vụ pháp lý, quy định ngành, hợp đồng, cam kết với khách hàng và yêu cầu của cơ quan có thẩm quyền áp dụng cho hoạt động của mình. Khi có xung đột giữa yêu cầu nội bộ và nghĩa vụ bắt buộc, đơn vị cần tham vấn pháp chế/tuân thủ và xử lý theo yêu cầu có thẩm quyền. Việc áp dụng cụ thể phụ thuộc quốc gia, ngành nghề, loại dữ liệu và hợp đồng; không nên sao chép một danh sách quy định chung mà không xác định tính áp dụng.

## 3. Nguyên tắc nền tảng của chính sách

Một chính sách cấp doanh nghiệp cần thể hiện những nguyên tắc có thể chuyển thành hành động:

**Gắn với mục tiêu tổ chức.** Yêu cầu bảo vệ phải hỗ trợ hoạt động, dịch vụ, khách hàng và nghĩa vụ của tổ chức. Mức kiểm soát cần tương xứng với giá trị tài sản và hậu quả có thể xảy ra.

**Quản lý dựa trên rủi ro.** Ưu tiên và biện pháp bảo vệ dựa trên khả năng xảy ra, tác động, mức độ phơi nhiễm, khẩu vị rủi ro và yêu cầu bắt buộc. Không phải mọi tài sản đều cần cùng một mức kiểm soát.

**Trách nhiệm rõ ràng.** Mỗi tài sản, rủi ro, chính sách và kiểm soát trọng yếu phải có người hoặc vai trò chịu trách nhiệm. Quyền quyết định và cơ chế chuyển cấp cần được quy định.

**Quyền tối thiểu cần thiết.** Người dùng, dịch vụ và ứng dụng chỉ được cấp quyền cần thiết cho nhiệm vụ, trong phạm vi và thời gian phù hợp.

**An toàn theo thiết kế.** Yêu cầu bảo mật và quyền riêng tư cần được xem xét từ giai đoạn lập kế hoạch, mua sắm, thiết kế và phát triển, không chỉ khi hệ thống chuẩn bị đưa vào sử dụng.

**Bảo vệ trong toàn bộ vòng đời.** Thông tin và công nghệ cần được bảo vệ từ lúc tạo hoặc tiếp nhận đến khi lưu trữ, sử dụng, chia sẻ, lưu giữ và hủy.

**Minh bạch và có thể kiểm chứng.** Quyết định, ngoại lệ, kiểm soát và kết quả quan trọng cần có bằng chứng phù hợp, nguồn gốc và khả năng truy xuất.

**Liên tục cải tiến.** Chính sách và kiểm soát phải được xem xét khi tổ chức, công nghệ, rủi ro, sự cố hoặc nghĩa vụ thay đổi.

## 4. Nội dung cốt lõi của chính sách cấp doanh nghiệp

Chính sách cấp doanh nghiệp không cần chứa mọi hướng dẫn kỹ thuật, nhưng cần đặt ra các yêu cầu tối thiểu đủ rõ để các đơn vị triển khai.

### 4.1. Quản lý tài sản và thông tin

Tổ chức phải duy trì danh mục tài sản thông tin và công nghệ phù hợp với mức độ quan trọng. Mỗi tài sản trọng yếu cần có chủ sở hữu, mục đích sử dụng, phân loại, vị trí hoặc môi trường lưu trữ, phụ thuộc chính và yêu cầu bảo vệ.

Các đơn vị phải cập nhật danh mục khi tạo mới, mua sắm, thay đổi, chuyển giao hoặc ngừng sử dụng tài sản. Tài sản không rõ chủ sở hữu hoặc không còn được hỗ trợ cần được đánh giá và xử lý theo cơ chế quản lý rủi ro.

### 4.2. Phân loại và xử lý dữ liệu

Thông tin phải được phân loại theo giá trị, mức nhạy cảm, nghĩa vụ và tác động nếu bị tiết lộ, thay đổi hoặc mất. Tổ chức cần quy định cách gắn nhãn, truy cập, lưu trữ, truyền, sao chép, chia sẻ và hủy dữ liệu theo từng mức.

Dữ liệu cá nhân, bí mật kinh doanh, thông tin xác thực, khóa mã hóa và dữ liệu khách hàng cần được bảo vệ theo yêu cầu áp dụng. Chỉ thu thập và sử dụng dữ liệu cho mục đích hợp lệ, trong phạm vi cần thiết và theo thời hạn đã xác định.

### 4.3. Quản lý danh tính và quyền truy cập

Quyền truy cập phải được cấp theo nhu cầu công việc và được phê duyệt bởi chủ sở hữu phù hợp. Tổ chức cần:

- Định danh riêng cho từng người dùng; hạn chế tài khoản dùng chung và có kiểm soát bù trừ nếu chưa thể loại bỏ.
- Áp dụng xác thực mạnh phù hợp với mức rủi ro, đặc biệt cho truy cập từ xa và tài khoản đặc quyền.
- Cấp quyền tối thiểu, phân tách nhiệm vụ và giới hạn quyền theo thời gian khi cần.
- Rà soát quyền định kỳ và khi thay đổi vai trò, chuyển bộ phận hoặc chấm dứt hợp đồng.
- Thu hồi quyền kịp thời khi không còn nhu cầu hoặc khi có dấu hiệu bị xâm phạm.
- Ghi nhận và giám sát hoạt động truy cập có rủi ro cao.

### 4.4. Sử dụng chấp nhận được và bảo vệ thiết bị

Người dùng phải sử dụng tài sản và hệ thống cho mục đích công việc được phép, tuân thủ quy định về phần mềm, thiết bị, lưu trữ, trao đổi thông tin và truy cập Internet. Không được tự ý vô hiệu hóa kiểm soát, cài phần mềm trái phép, chia sẻ thông tin xác thực hoặc đưa dữ liệu nhạy cảm vào dịch vụ chưa được phê duyệt.

Thiết bị dùng để truy cập dữ liệu tổ chức phải đáp ứng cấu hình và biện pháp bảo vệ tối thiểu, bao gồm cập nhật, chống mã độc hoặc cơ chế bảo vệ tương đương, khóa màn hình, mã hóa khi phù hợp và khả năng thu hồi quyền. Việc dùng thiết bị cá nhân phải theo chính sách riêng được phê duyệt.

### 4.5. Quản lý cấu hình, lỗ hổng và bản vá

Hệ thống cần được cấu hình theo tiêu chuẩn được phê duyệt, giảm dịch vụ và quyền không cần thiết. Tổ chức phải duy trì quy trình nhận diện, phân loại, ưu tiên và xử lý lỗ hổng theo mức nghiêm trọng, khả năng khai thác, mức quan trọng của tài sản và mức phơi nhiễm.

Các lỗ hổng không thể xử lý đúng hạn phải được đánh giá rủi ro, áp dụng biện pháp bù đắp, giao chủ sở hữu và trình phê duyệt ngoại lệ đúng thẩm quyền. Tình trạng bản vá cần được xác minh sau triển khai.

### 4.6. Phát triển, mua sắm và thay đổi an toàn

Yêu cầu an toàn thông tin phải được đưa vào dự án, mua sắm, phát triển phần mềm và thay đổi hệ thống. Trước khi đưa vào vận hành, hệ thống cần được đánh giá theo mức rủi ro, kiểm thử phù hợp, phê duyệt và có phương án khôi phục hoặc quay lui.

Mã nguồn, thư viện bên thứ ba, bí mật ứng dụng, môi trường phát triển và quy trình triển khai phải được quản lý theo tiêu chuẩn an toàn. Không sử dụng dữ liệu thật trong môi trường thử nghiệm nếu chưa có căn cứ và biện pháp bảo vệ phù hợp.

### 4.7. Mã hóa và quản lý khóa

Dữ liệu cần được mã hóa khi truyền hoặc lưu trữ theo phân loại, rủi ro và tiêu chuẩn kỹ thuật đã phê duyệt. Khóa mã hóa phải được tạo, lưu, sử dụng, luân chuyển, sao lưu và thu hồi theo quy trình kiểm soát; quyền truy cập khóa cần được giới hạn và ghi nhận.

Việc mã hóa không thay thế quản lý truy cập, giám sát hoặc kiểm soát sử dụng dữ liệu. Các trường hợp ngoại lệ phải có đánh giá và phê duyệt phù hợp.

### 4.8. Nhật ký, giám sát và phát hiện

Hệ thống trọng yếu phải tạo và bảo vệ nhật ký cần thiết để phát hiện hành vi bất thường, điều tra sự cố và chứng minh hoạt động kiểm soát. Tổ chức cần xác định loại sự kiện cần ghi, thời gian lưu, quyền truy cập, đồng bộ thời gian và cách bảo vệ tính toàn vẹn.

Giám sát phải có quy trình xử lý cảnh báo, phân loại mức độ, chuyển cấp và lưu bằng chứng. Việc thu thập nhật ký cần tuân thủ yêu cầu về quyền riêng tư, mục đích và thời hạn lưu giữ.

### 4.9. Quản lý và ứng phó sự cố

Nhân viên và bên thứ ba thuộc phạm vi phải báo cáo ngay khi phát hiện hoặc nghi ngờ sự cố theo kênh đã quy định. Tổ chức cần có quy trình tiếp nhận, phân loại, điều phối, khống chế, loại bỏ nguyên nhân, khôi phục, thông báo và rút kinh nghiệm.

Quyết định trong sự cố phải được ghi nhận theo thẩm quyền. Nghĩa vụ thông báo cho khách hàng, đối tác hoặc cơ quan có thẩm quyền cần được đánh giá với chức năng pháp chế/tuân thủ và thực hiện đúng yêu cầu áp dụng. Không trì hoãn hành động khẩn cấp chỉ để chờ cuộc họp định kỳ.

### 4.10. Sao lưu, khôi phục và tính liên tục

Tài sản và dịch vụ trọng yếu phải có yêu cầu sao lưu, khôi phục và duy trì hoạt động phù hợp với mức độ quan trọng. Tổ chức cần xác định mục tiêu thời gian khôi phục (RTO), mục tiêu điểm khôi phục dữ liệu (RPO), người có quyền kích hoạt và thứ tự ưu tiên.

Bản sao lưu phải được bảo vệ khỏi truy cập hoặc sửa đổi trái phép. Việc sao lưu cần được kiểm tra và khả năng khôi phục phải được diễn tập; chỉ có nhật ký sao lưu thành công chưa đủ chứng minh dữ liệu có thể khôi phục.

### 4.11. Quản lý nhà cung cấp và bên thứ ba

Nhà cung cấp có quyền truy cập thông tin hoặc hệ thống phải được đánh giá trước khi lựa chọn và trong suốt quan hệ phù hợp với mức độ rủi ro. Hợp đồng hoặc thỏa thuận cần xác định yêu cầu bảo mật, quyền truy cập, sử dụng dữ liệu, thông báo sự cố, hỗ trợ điều tra, lưu giữ, xóa và chấm dứt dịch vụ.

Đơn vị sở hữu dịch vụ phải theo dõi hiệu lực kiểm soát và phụ thuộc nhà cung cấp. Việc thuê ngoài không loại bỏ trách nhiệm quản lý rủi ro của tổ chức.

### 4.12. Đào tạo và nhận thức

Người thuộc phạm vi cần được phổ biến chính sách, trách nhiệm và cách báo cáo vấn đề phù hợp với vai trò. Nhóm có quyền đặc biệt hoặc xử lý dữ liệu nhạy cảm cần được đào tạo chuyên sâu tương ứng. Tổ chức cần lưu bằng chứng đào tạo và đánh giá mức độ hiểu hoặc thực hành khi phù hợp.

### 4.13. Quản lý thay đổi và công nghệ mới

Thay đổi quan trọng đối với hệ thống, dữ liệu, kiến trúc, nhà cung cấp hoặc mô hình kinh doanh phải được đánh giá tác động và rủi ro trước khi triển khai. Công nghệ mới, công cụ AI, dịch vụ SaaS hoặc tích hợp bên ngoài cần được xem xét về dữ liệu đầu vào/đầu ra, quyền sử dụng, lưu giữ, quyền truy cập, vị trí xử lý, khả năng giám sát và phụ thuộc.

Không đưa thông tin mật, dữ liệu cá nhân hoặc bí mật tổ chức vào công cụ chưa được phê duyệt. Các yêu cầu chi tiết cần được cụ thể hóa trong tiêu chuẩn và quy trình liên quan.

## 5. Quản trị chính sách và phân định trách nhiệm

Chính sách cần có chủ sở hữu, người phê duyệt, đơn vị triển khai và chức năng giám sát. Phân định trách nhiệm giúp chính sách không trở thành tài liệu của riêng bộ phận an toàn thông tin.

| Vai trò | Trách nhiệm chính |
| --- | --- |
| Hội đồng quản trị hoặc cấp quản trị cao nhất | Giám sát định hướng và rủi ro trọng yếu; phê duyệt hoặc giám sát theo cơ chế quản trị của tổ chức. |
| Ban điều hành | Bảo trợ chính sách, cung cấp nguồn lực, phân công trách nhiệm và yêu cầu các đơn vị thực hiện. |
| CISO hoặc người phụ trách an toàn thông tin | Là chủ sở hữu chuyên môn hoặc điều phối chính sách; đề xuất nội dung, tiêu chuẩn, truyền thông và báo cáo hiệu lực. |
| Pháp chế, quyền riêng tư và tuân thủ | Rà soát nghĩa vụ, điều khoản, tính phù hợp và tác động pháp lý. |
| Chủ sở hữu tài sản và dữ liệu | Xác định phân loại, mục đích, yêu cầu bảo vệ và quyền truy cập. |
| Chủ sở hữu rủi ro | Đánh giá, đề xuất xử lý, theo dõi rủi ro còn lại và trình chấp nhận đúng thẩm quyền. |
| Quản lý đơn vị | Triển khai chính sách trong hoạt động, phân công nhân sự, bảo đảm nguồn lực và xử lý sai lệch. |
| Chủ sở hữu kiểm soát | Thiết kế, duy trì, theo dõi và cung cấp bằng chứng kiểm soát. |
| Nhân viên và nhà thầu | Hiểu và tuân thủ yêu cầu áp dụng; bảo vệ thông tin và báo cáo sự cố hoặc vi phạm. |
| Kiểm toán nội bộ hoặc chức năng bảo đảm độc lập | Đánh giá độc lập về thiết kế và hiệu lực của chính sách, quản trị và kiểm soát. |

### Ma trận trách nhiệm minh họa

| Hoạt động | Ban điều hành | CISO | Pháp chế/tuân thủ | Quản lý đơn vị | Chủ sở hữu tài sản/rủi ro |
| --- | --- | --- | --- | --- | --- |
| Đề xuất chính sách cấp doanh nghiệp | A | R | C | C | C |
| Rà soát yêu cầu pháp lý và hợp đồng | I | C | A/R | C | C |
| Phê duyệt chính sách | A | R/C | C | I | I |
| Truyền thông và hướng dẫn triển khai | I | A/R | C | R | C |
| Thực hiện kiểm soát trong hoạt động | I | C | C | A | R |
| Đề xuất ngoại lệ | I | C | C | A/R | R |
| Phê duyệt ngoại lệ | A hoặc cấp được ủy quyền | C | C | R/C | C |
| Theo dõi và báo cáo hiệu lực | A | R | C | R | R |

R = thực hiện; A = chịu trách nhiệm cuối cùng; C = tham vấn; I = được thông báo. Đây là ví dụ; tổ chức phải điều chỉnh theo điều lệ, quy mô và ma trận phân quyền. Với mỗi quyết định, cần xác định rõ người có thẩm quyền phê duyệt cuối cùng.

## 6. Quy trình xây dựng và ban hành chính sách

Một quy trình quản lý chính sách có thể gồm các bước:

1. **Xác định nhu cầu:** xuất phát từ mục tiêu, rủi ro, sự cố, thay đổi công nghệ, kết quả kiểm toán hoặc nghĩa vụ mới.
2. **Xác định phạm vi và chủ sở hữu:** chỉ rõ đơn vị, dữ liệu, hệ thống, đối tượng và người chịu trách nhiệm.
3. **Thu thập yêu cầu:** tổng hợp yêu cầu kinh doanh, an toàn thông tin, pháp lý, hợp đồng và kỳ vọng của bên liên quan.
4. **Đánh giá khoảng cách và rủi ro:** xác định hiện trạng, điểm yếu, tác động và nguồn lực cần thiết.
5. **Soạn thảo:** viết yêu cầu rõ ràng, có thể kiểm tra; phân biệt điều bắt buộc với hướng dẫn.
6. **Tham vấn:** lấy ý kiến các đơn vị sẽ thực hiện, vận hành, giám sát và chịu tác động.
7. **Rà soát:** kiểm tra tính nhất quán, khả thi, thuật ngữ, nghĩa vụ và xung đột với tài liệu hiện hành.
8. **Phê duyệt:** trình đúng cấp có thẩm quyền; ghi ngày phê duyệt và ngày hiệu lực.
9. **Công bố và truyền thông:** phát hành phiên bản có kiểm soát, thông báo đối tượng áp dụng và cung cấp đào tạo cần thiết.
10. **Triển khai và theo dõi:** chuyển yêu cầu thành tiêu chuẩn, quy trình, kiểm soát, chỉ số và bằng chứng.
11. **Rà soát và cập nhật:** đánh giá định kỳ hoặc khi có sự kiện kích hoạt; quản lý phiên bản và thu hồi bản lỗi thời.

Việc tham vấn cần diễn ra trước phê duyệt để phát hiện yêu cầu khó thực hiện hoặc có tác động ngoài dự kiến. Nếu đơn vị phải thay đổi hệ thống hoặc đầu tư nguồn lực lớn, kế hoạch triển khai cần được xem xét cùng chính sách.

### Cấu trúc khuyến nghị của một chính sách

Một tài liệu chính sách cấp doanh nghiệp có thể sử dụng cấu trúc:

| Mục | Nội dung |
| --- | --- |
| Thông tin kiểm soát tài liệu | Mã, phiên bản, chủ sở hữu, người phê duyệt, ngày hiệu lực và lịch sử thay đổi |
| 1. Mục đích | Vì sao chính sách được ban hành và kết quả cần đạt |
| 2. Phạm vi | Đối tượng, đơn vị, tài sản, dữ liệu và hoạt động áp dụng |
| 3. Thuật ngữ | Định nghĩa các khái niệm quan trọng |
| 4. Nguyên tắc | Các nguyên tắc định hướng và yêu cầu bắt buộc |
| 5. Yêu cầu chính | Quy định về tài sản, dữ liệu, truy cập, vận hành, sự cố và bên thứ ba |
| 6. Vai trò và trách nhiệm | Chủ sở hữu, người thực hiện, người phê duyệt và chức năng giám sát |
| 7. Ngoại lệ | Điều kiện, hồ sơ, thẩm quyền, thời hạn và rà soát |
| 8. Tuân thủ và xử lý vi phạm | Cơ chế giám sát, báo cáo, điều tra và xử lý theo quy định |
| 9. Bằng chứng và lưu giữ | Hồ sơ cần tạo, bảo vệ, truy xuất và lưu giữ |
| 10. Rà soát và cập nhật | Chu kỳ, sự kiện kích hoạt và quy trình quản lý phiên bản |
| Phụ lục | Liên kết tiêu chuẩn, quy trình, biểu mẫu và tài liệu liên quan |

### Viết yêu cầu chính sách có thể kiểm tra

Yêu cầu nên nêu rõ chủ thể, hành động, phạm vi và điều kiện. Tránh các câu như “cần bảo mật phù hợp” nếu không có tiêu chí hoặc tài liệu cấp dưới làm rõ.

Ví dụ:

| Cách viết mơ hồ | Cách viết rõ hơn |
| --- | --- |
| Hệ thống nên được cập nhật thường xuyên. | Chủ sở hữu hệ thống phải bảo đảm lỗ hổng được phân loại và xử lý theo thời hạn trong tiêu chuẩn quản lý lỗ hổng; trường hợp quá hạn phải được đánh giá và báo cáo theo cơ chế ngoại lệ. |
| Người dùng cần có quyền phù hợp. | Quyền truy cập phải có yêu cầu, mục đích, chủ sở hữu phê duyệt và được rà soát theo chu kỳ quy định; quyền không còn cần thiết phải được thu hồi. |
| Dữ liệu phải được bảo vệ. | Dữ liệu phải được phân loại và xử lý theo yêu cầu tương ứng; việc chia sẻ ra ngoài phải được chủ sở hữu dữ liệu phê duyệt và đáp ứng thỏa thuận áp dụng. |
| Sự cố cần được báo cáo kịp thời. | Người dùng phải báo cáo ngay khi phát hiện hoặc nghi ngờ sự cố qua kênh đã công bố; đơn vị tiếp nhận phải phân loại và chuyển cấp theo quy trình ứng phó sự cố. |

Chính sách cấp cao không nhất thiết phải chứa con số kỹ thuật có thể thay đổi thường xuyên. Có thể dẫn chiếu đến tiêu chuẩn được kiểm soát phiên bản để cập nhật chi tiết mà không phải sửa chính sách mỗi khi thông số thay đổi.

## 7. Ngoại lệ chính sách và chấp nhận rủi ro

Trong thực tế, có thể xuất hiện trường hợp chưa thể đáp ứng một yêu cầu do giới hạn công nghệ, hợp đồng, vận hành hoặc chuyển đổi. Ngoại lệ cần được quản lý chính thức để tổ chức hiểu rõ rủi ro và thời hạn khắc phục.

Một yêu cầu ngoại lệ nên có:

- Điều khoản chính sách hoặc tiêu chuẩn đề nghị ngoại lệ.
- Đơn vị, tài sản, dữ liệu, hệ thống và người dùng bị ảnh hưởng.
- Lý do và thời hạn cần ngoại lệ.
- Đánh giá khả năng xảy ra, tác động và rủi ro còn lại.
- Biện pháp bù đắp, cách giám sát và tiêu chí cảnh báo.
- Kế hoạch khắc phục, nguồn lực và mốc hoàn thành.
- Chủ sở hữu rủi ro, người đề xuất và người phê duyệt đúng thẩm quyền.
- Ngày hết hạn, ngày rà soát và điều kiện chấm dứt sớm.

Quy trình xử lý ngoại lệ:

1. Đơn vị đề xuất nêu nhu cầu và phạm vi.
2. Chủ sở hữu tài sản/rủi ro đánh giá tác động và phương án thay thế.
3. CISO hoặc chức năng chuyên môn xem xét biện pháp bù đắp.
4. Pháp chế/tuân thủ đánh giá nghĩa vụ có thể bị ảnh hưởng.
5. Người có thẩm quyền quyết định chấp nhận, từ chối hoặc yêu cầu bổ sung.
6. Ngoại lệ được ghi vào sổ theo dõi, thông báo cho bên liên quan và giám sát.
7. Trước khi hết hạn, chủ sở hữu phải khắc phục, xin gia hạn có căn cứ hoặc chấm dứt hoạt động tạo rủi ro.

Ngoại lệ không được sử dụng để miễn trừ nghĩa vụ pháp lý bắt buộc hoặc che giấu rủi ro. Nếu tổ chức không có thẩm quyền chấp nhận một yêu cầu, vấn đề cần được chuyển đến cấp có thẩm quyền hoặc xử lý theo hướng đáp ứng nghĩa vụ.

## 8. Truyền thông, triển khai và thực thi

Chính sách chỉ có hiệu lực khi người thuộc phạm vi biết yêu cầu và có khả năng thực hiện. Kế hoạch triển khai nên xác định:

- Nhóm đối tượng cần nhận chính sách và nội dung phù hợp với vai trò.
- Kênh công bố chính thức, nơi lưu phiên bản hiện hành và cách thông báo thay đổi.
- Đào tạo bắt buộc, đào tạo chuyên sâu và hướng dẫn tại nơi làm việc.
- Tiêu chuẩn, quy trình, biểu mẫu và công cụ cần ban hành hoặc cập nhật.
- Nguồn lực, người phụ trách, mốc triển khai và tiêu chí nghiệm thu.
- Cơ chế hỏi đáp, báo cáo khó khăn, sự cố và hành vi vi phạm.
- Cách xác nhận người liên quan đã đọc, hiểu hoặc hoàn thành đào tạo khi cần.

Quản lý đơn vị chịu trách nhiệm đưa yêu cầu vào công việc hằng ngày. CISO và chức năng liên quan cung cấp hướng dẫn, tư vấn và theo dõi. Nhân viên cần biết nơi tìm chính sách, cách hỏi khi không rõ và cách báo cáo vấn đề.

Việc thực thi cần nhất quán và phù hợp với quy định nhân sự, hợp đồng và pháp luật áp dụng. Khi phát hiện vi phạm, tổ chức cần ghi nhận, đánh giá tác động, xử lý nguyên nhân và áp dụng biện pháp kỷ luật hoặc hợp đồng theo thẩm quyền. Cần phân biệt lỗi vô ý, thiếu năng lực, quy trình không khả thi và hành vi cố tình vi phạm để chọn biện pháp phù hợp.

## 9. Giám sát tuân thủ và đo lường hiệu lực

Tổ chức cần đánh giá cả mức độ tuân thủ lẫn hiệu lực của chính sách. Tuân thủ cho biết yêu cầu có được thực hiện; hiệu lực cho biết yêu cầu có góp phần kiểm soát rủi ro và đạt mục tiêu không.

Một số chỉ số tham khảo:

| Mục tiêu | Chỉ số | Cách diễn giải |
| --- | --- | --- |
| Phổ biến chính sách | Tỷ lệ đối tượng thuộc phạm vi đã xác nhận hoặc hoàn thành đào tạo | Cho biết mức độ tiếp cận, chưa tự chứng minh người học hiểu và thực hiện đúng. |
| Quản lý tài sản | Tỷ lệ tài sản trọng yếu có chủ sở hữu và phân loại còn hiệu lực | Đánh giá mức độ đầy đủ của phạm vi quản lý. |
| Quản lý quyền | Tỷ lệ quyền truy cập được rà soát đúng kỳ; số quyền quá hạn chưa thu hồi | Phát hiện quyền dư thừa và quy trình rà soát yếu. |
| Quản lý ngoại lệ | Số ngoại lệ hết hạn hoặc thiếu chủ sở hữu/biện pháp bù đắp | Cho biết rủi ro được chấp nhận có được theo dõi không. |
| Quản lý lỗ hổng | Tỷ lệ lỗ hổng nghiêm trọng trên tài sản trọng yếu được xử lý đúng hạn | Đánh giá tiến độ giảm mức phơi nhiễm. |
| Ứng phó sự cố | Thời gian phát hiện, báo cáo và khống chế theo mức độ sự cố | Theo dõi khả năng thực hiện quy trình. |
| Khả năng phục hồi | Tỷ lệ kiểm thử khôi phục đạt RTO, RPO và tiêu chí toàn vẹn | Kiểm tra kết quả thực tế của yêu cầu sao lưu và phục hồi. |
| Chất lượng chính sách | Tỷ lệ chính sách được rà soát đúng kỳ và có chủ sở hữu | Theo dõi tính cập nhật của hệ thống tài liệu. |
| Khắc phục phát hiện | Tỷ lệ phát hiện liên quan chính sách được khắc phục và xác minh đúng hạn | Đánh giá khả năng cải tiến sau kiểm tra. |

Mỗi chỉ số cần có định nghĩa, phạm vi, mẫu số, nguồn dữ liệu, chủ sở hữu, tần suất, mục tiêu và ngưỡng hành động. Báo cáo cần nêu số lượng tuyệt đối và phân nhóm theo mức độ quan trọng để tỷ lệ tổng thể không che giấu rủi ro nghiêm trọng.

### Phương pháp giám sát

Tùy yêu cầu, tổ chức có thể kết hợp:

- Tự đánh giá của đơn vị theo bộ câu hỏi và bằng chứng quy định.
- Kiểm tra mẫu hồ sơ, quyền truy cập, cấu hình và nhật ký.
- Theo dõi tự động qua công cụ quản lý tài sản, danh tính, lỗ hổng và tuân thủ.
- Rà soát của chức năng quản lý rủi ro hoặc tuân thủ.
- Kiểm toán nội bộ hoặc đánh giá độc lập.
- Phân tích sự cố, khiếu nại, ngoại lệ và hành động khắc phục.

Người thực hiện kiểm soát không nên là nguồn bảo đảm duy nhất về hiệu lực của chính kiểm soát đó. Phạm vi và mức độ độc lập của việc đánh giá cần phù hợp với rủi ro và cơ cấu tổ chức.

## 10. Quản lý tài liệu, phiên bản và rà soát

Chính sách cần được quản lý như một tài liệu có kiểm soát. Hồ sơ kiểm soát tài liệu nên nêu:

- Mã tài liệu và tên chính sách.
- Chủ sở hữu tài liệu và đơn vị điều phối.
- Người phê duyệt và thẩm quyền phê duyệt.
- Phiên bản, ngày ban hành, ngày hiệu lực.
- Lịch sử thay đổi và lý do thay đổi.
- Chu kỳ rà soát và sự kiện kích hoạt rà soát bất thường.
- Nơi lưu phiên bản hiện hành và cách thu hồi bản lỗi thời.
- Phân loại thông tin và quyền truy cập.

Chính sách nên được rà soát theo chu kỳ do tổ chức quy định và khi có thay đổi đáng kể, chẳng hạn:

- Mô hình kinh doanh, cơ cấu tổ chức hoặc phạm vi dịch vụ thay đổi.
- Xuất hiện công nghệ, nền tảng hoặc mô hình xử lý dữ liệu mới.
- Có sự cố nghiêm trọng hoặc rủi ro mới.
- Nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu khách hàng thay đổi.
- Kiểm toán phát hiện chính sách thiếu rõ ràng hoặc không khả thi.
- Chỉ số cho thấy mức tuân thủ hoặc hiệu lực giảm.

Khi cập nhật, cần đánh giá tác động đến tiêu chuẩn, quy trình, hợp đồng, đào tạo và hệ thống hỗ trợ. Một thay đổi nội dung có thể làm các tài liệu cấp dưới không còn nhất quán; vì vậy cần có kế hoạch cập nhật đồng bộ.

## 11. Bằng chứng phục vụ quyết định và kiểm toán

Tổ chức cần duy trì hồ sơ chứng minh chính sách được quản trị và thực hiện. Các bằng chứng điển hình gồm:

| Bằng chứng | Có thể chứng minh |
| --- | --- |
| Bản chính sách đã phê duyệt và lịch sử phiên bản | Nội dung, người phê duyệt, ngày hiệu lực và thay đổi |
| Biên bản tham vấn và rà soát | Các đơn vị liên quan đã góp ý và vấn đề được xem xét |
| Quyết định phê duyệt | Chính sách được thông qua đúng thẩm quyền |
| Danh sách phân phối và hồ sơ truyền thông | Đối tượng thuộc phạm vi được thông báo |
| Hồ sơ đào tạo và xác nhận nhận thức | Nhóm liên quan đã được hướng dẫn theo yêu cầu |
| Tiêu chuẩn, quy trình và biểu mẫu liên quan | Yêu cầu cấp chính sách được chuyển thành cách thực hiện |
| Sổ đăng ký ngoại lệ | Ngoại lệ có lý do, chủ sở hữu, phê duyệt, thời hạn và giám sát |
| Báo cáo KPI/KRI/KCI và kiểm tra tuân thủ | Trạng thái thực hiện và xu hướng hiệu lực |
| Hồ sơ sự cố và hành động khắc phục | Vấn đề được xử lý, nguyên nhân được xem xét và cải tiến được theo dõi |
| Báo cáo kiểm toán và kế hoạch khắc phục | Mức độ đáp ứng, phát hiện và bằng chứng đóng vấn đề |

Bằng chứng phải có nguồn gốc, thời điểm, người chịu trách nhiệm và quyền truy cập phù hợp. Tổ chức cần bảo vệ tính toàn vẹn, lưu giữ theo lịch và có thể truy xuất khi cần. Một tài liệu chính sách không có phiên bản hoặc không xác định được người phê duyệt sẽ khó chứng minh đó là yêu cầu hiện hành.

## 12. Tình huống thực tế: ban hành chính sách an toàn thông tin cho doanh nghiệp

Một doanh nghiệp dịch vụ có nhiều chi nhánh, sử dụng hệ thống quản lý khách hàng tại chỗ và một số ứng dụng SaaS. Nhân viên thường làm việc từ xa; dữ liệu khách hàng được trao đổi qua email, công cụ cộng tác và nhà cung cấp hỗ trợ. Kiểm toán gần đây phát hiện quyền truy cập không được rà soát đồng nhất, một số thiết bị chưa mã hóa và các ngoại lệ không có thời hạn.

**Bước 1 — Xác định nhu cầu.** Ban điều hành yêu cầu xây dựng chính sách cấp doanh nghiệp để thống nhất yêu cầu bảo vệ thông tin và làm rõ trách nhiệm giữa các đơn vị.

**Bước 2 — Xác định phạm vi và tài sản.** Nhóm dự án xác định đối tượng áp dụng, hệ thống, dữ liệu khách hàng, thiết bị, dịch vụ SaaS, nhà cung cấp và các quy trình liên quan. Chủ sở hữu được chỉ định cho tài sản trọng yếu.

**Bước 3 — Đánh giá rủi ro và nghĩa vụ.** Nhóm an toàn thông tin phối hợp với kinh doanh, công nghệ, pháp chế và tuân thủ xác định rủi ro về truy cập, thất lạc thiết bị, chia sẻ dữ liệu, nhà cung cấp và sự cố. Các nghĩa vụ hợp đồng và pháp lý được rà soát theo phạm vi hoạt động.

**Bước 4 — Soạn yêu cầu chính sách.** Dự thảo quy định về phân loại dữ liệu, quyền tối thiểu, xác thực mạnh, mã hóa thiết bị, sử dụng dịch vụ được phê duyệt, báo cáo sự cố, quản lý nhà cung cấp, ngoại lệ và trách nhiệm của đơn vị.

**Bước 5 — Tham vấn và phê duyệt.** Các đơn vị đánh giá tính khả thi và tác động. Pháp chế rà soát nghĩa vụ; CISO hoàn thiện yêu cầu; ban điều hành hoặc cấp được ủy quyền phê duyệt theo cơ chế quản trị.

**Bước 6 — Chuyển thành quy trình và tiêu chuẩn.** Nhóm chuyên môn ban hành tiêu chuẩn thiết bị, quy trình rà soát quyền, biểu mẫu ngoại lệ và hướng dẫn báo cáo sự cố. Các yêu cầu có thông số kỹ thuật được đặt trong tài liệu cấp dưới.

**Bước 7 — Triển khai.** Quản lý chi nhánh phổ biến chính sách, tổ chức đào tạo và xác định người phụ trách. Nhóm công nghệ triển khai mã hóa thiết bị và rà soát quyền; bộ phận mua sắm cập nhật yêu cầu bảo mật trong hợp đồng nhà cung cấp.

**Bước 8 — Theo dõi và xử lý ngoại lệ.** Tổ chức theo dõi tỷ lệ thiết bị đáp ứng, quyền được rà soát và số ngoại lệ quá hạn. Những trường hợp chưa đáp ứng có chủ sở hữu, biện pháp bù đắp và thời hạn. Rủi ro vượt khẩu vị được trình đúng cấp.

**Bước 9 — Đánh giá lại.** Sau một chu kỳ, tổ chức xem xét chỉ số, sự cố, phản hồi nhân viên và phát hiện kiểm toán để điều chỉnh chính sách hoặc kế hoạch triển khai.

Tình huống cho thấy chính sách cấp doanh nghiệp cần đi cùng tiêu chuẩn, quy trình, nguồn lực và bằng chứng. Khi từng đơn vị hiểu vai trò và yêu cầu áp dụng, tổ chức có thể quản lý ngoại lệ và đánh giá hiệu lực trên cùng một cơ sở.

## 13. Những sai lầm thường gặp khi xây dựng chính sách

- **Chính sách quá chung chung.** Các yêu cầu như “bảo đảm an toàn” không chỉ rõ ai phải làm gì và bằng chứng nào cần có.
- **Chính sách quá chi tiết về cấu hình.** Thông số thay đổi thường xuyên làm tài liệu cấp cao nhanh lỗi thời; nên đưa chi tiết vào tiêu chuẩn được kiểm soát.
- **Không xác định chủ sở hữu và thẩm quyền.** Không rõ ai phê duyệt, ai triển khai và ai giám sát sẽ khiến yêu cầu không được thực hiện.
- **Sao chép chính sách mẫu mà không đánh giá bối cảnh.** Phạm vi, nghĩa vụ, năng lực và rủi ro của tổ chức có thể khác với tài liệu tham khảo.
- **Không tham vấn đơn vị vận hành.** Yêu cầu có thể không khả thi hoặc xung đột với quy trình hiện tại.
- **Không có quy trình ngoại lệ.** Đơn vị có thể tự bỏ qua yêu cầu hoặc duy trì ngoại lệ vô thời hạn.
- **Ban hành nhưng không truyền thông.** Nhân viên không biết phiên bản hiện hành hoặc không hiểu cách áp dụng.
- **Không đo hiệu lực.** Có tài liệu và chữ ký xác nhận không chứng minh kiểm soát đang hoạt động.
- **Không quản lý phiên bản.** Các đơn vị có thể sử dụng bản cũ hoặc tài liệu mâu thuẫn.
- **Chỉ xử lý vi phạm mà không tìm nguyên nhân.** Vi phạm lặp lại có thể do thiết kế quy trình, công cụ hoặc nguồn lực chưa phù hợp.

## 14. Tự kiểm tra một enterprise security policy

Khi rà soát chính sách cấp doanh nghiệp, hãy thử trả lời:

1. Mục đích, phạm vi, đối tượng và tài sản áp dụng có được xác định rõ không?
2. Chính sách có liên kết với mục tiêu, khẩu vị rủi ro và nghĩa vụ của tổ chức không?
3. Các yêu cầu có rõ chủ thể, hành động, phạm vi và điều kiện kiểm tra không?
4. Có phân biệt chính sách với tiêu chuẩn, quy trình và hướng dẫn không?
5. Chủ sở hữu, người phê duyệt, đơn vị thực hiện và chức năng giám sát có được phân định không?
6. Có quy trình ngoại lệ với đánh giá rủi ro, thẩm quyền và thời hạn không?
7. Chính sách đã được truyền thông và chuyển thành kiểm soát có nguồn lực chưa?
8. Có chỉ số, bằng chứng và cơ chế xử lý sai lệch không?
9. Có kiểm soát phiên bản, lịch rà soát và sự kiện kích hoạt cập nhật không?
10. Các đơn vị và bên thứ ba có hiểu nghĩa vụ áp dụng cho mình không?

Nếu chưa thể trả lời rõ, cần xác định khoảng trống, người chịu trách nhiệm và quyết định cần đưa ra trước khi coi chính sách là đã triển khai đầy đủ.

## Kết luận

Enterprise security policy thiết lập chuẩn mực chung để tổ chức bảo vệ thông tin, hệ thống và hoạt động theo mục tiêu và mức rủi ro đã xác định. Chính sách cần nêu rõ phạm vi, nguyên tắc, yêu cầu, trách nhiệm, thẩm quyền, cơ chế ngoại lệ, giám sát và rà soát. Các tiêu chuẩn, quy trình và hướng dẫn chuyển yêu cầu cấp cao thành công việc có thể thực hiện và kiểm chứng.

Khi chính sách được phê duyệt đúng cấp, truyền đạt rõ, có nguồn lực và được theo dõi bằng bằng chứng, tổ chức có thể quản lý rủi ro nhất quán hơn, xử lý ngoại lệ có trách nhiệm và giải trình các quyết định trước lãnh đạo, đối tác và kiểm toán.
