# Đánh giá control hiện có

Khi đánh giá một rủi ro an toàn thông tin, tổ chức cần xác định những biện pháp nào đang được áp dụng để ngăn sự kiện xảy ra, phát hiện sự kiện hoặc giảm hậu quả. Tuy nhiên, việc một kiểm soát xuất hiện trong chính sách, có cấu hình trong hệ thống hoặc được ghi trong danh mục chưa đủ để kết luận rủi ro đã được kiểm soát. Kiểm soát có thể được thiết kế chưa phù hợp, chỉ triển khai ở một phần phạm vi, vận hành không đều hoặc không tạo ra bằng chứng đáng tin cậy.

**Đánh giá control hiện có (assessment of existing controls)** là quá trình xác định, xem xét và kiểm tra các kiểm soát đang tồn tại để hiểu chúng có phù hợp với kịch bản rủi ro hay không, đã được triển khai đến đâu và hoạt động hiệu quả như thế nào. Kết quả giúp tổ chức xác định mức độ rủi ro hiện tại, khoảng trống cần xử lý và mức rủi ro còn lại sau khi tính đến các kiểm soát thực sự có hiệu lực.

Trong module **SECURITY_GOVERNANCE_RISK**, đánh giá kiểm soát là bước nối giữa nhận diện kịch bản rủi ro và quyết định ứng phó. Việc đánh giá cần gắn với tài sản, mục tiêu, chủ sở hữu rủi ro, khẩu vị rủi ro và bằng chứng. Kết luận phải đủ rõ để người có thẩm quyền quyết định tiếp tục duy trì, cải thiện, bổ sung hoặc thay thế kiểm soát.

## 1. Vì sao cần đánh giá kiểm soát hiện có?

Một kịch bản rủi ro có thể đã có nhiều lớp kiểm soát. Ví dụ, tổ chức bảo vệ tài khoản quản trị bằng xác thực đa yếu tố (MFA), phân quyền tối thiểu, quản lý phiên, ghi nhật ký và rà soát quyền định kỳ. Mỗi biện pháp tác động vào một phần của kịch bản. Nếu chỉ ghi “đã bật MFA”, tổ chức chưa biết MFA có áp dụng cho mọi tài khoản quản trị không, có phương thức yếu được cho phép không, người dùng có thể vượt qua chính sách không và hoạt động có được giám sát không.

Đánh giá kiểm soát giúp trả lời các câu hỏi:

- Kiểm soát nào đang được dùng để xử lý kịch bản rủi ro cụ thể?
- Kiểm soát có mục tiêu và thiết kế phù hợp với nguyên nhân, sự kiện hoặc hậu quả cần xử lý không?
- Kiểm soát đã được triển khai trên toàn bộ phạm vi cần bảo vệ chưa?
- Kiểm soát có được thực hiện đúng, đủ và liên tục trong khoảng thời gian đánh giá không?
- Bằng chứng nào chứng minh kiểm soát đang hoạt động?
- Có phụ thuộc, giới hạn hoặc điểm yếu nào làm giảm hiệu lực kiểm soát không?
- Nếu kiểm soát thất bại, tổ chức có lớp bảo vệ khác để phát hiện, ngăn lan rộng hoặc phục hồi không?
- Mức rủi ro còn lại có nằm trong khẩu vị và ngưỡng chấp nhận không?

Kết quả đánh giá hỗ trợ ưu tiên nguồn lực. Một kiểm soát có thể tồn tại nhưng chưa đủ mạnh; một kiểm soát khác có thể được thiết kế tốt nhưng không cần đầu tư thêm nếu kịch bản có tác động thấp và rủi ro đã nằm trong giới hạn. Quyết định phải dựa trên kịch bản, bằng chứng và tiêu chí rủi ro đã thống nhất.

## 2. Kiểm soát là gì và có những loại nào?

**Kiểm soát (control)** là biện pháp duy trì hoặc thay đổi rủi ro. Kiểm soát có thể là chính sách, quy trình, trách nhiệm, hoạt động của con người, cấu hình kỹ thuật, công nghệ hoặc kết hợp nhiều yếu tố. Một kiểm soát có mục tiêu rõ ràng và cần được thiết kế, triển khai, vận hành, giám sát.

### Phân loại theo mục đích tác động

| Loại kiểm soát | Mục đích | Ví dụ |
|---|---|---|
| Phòng ngừa (preventive) | Giảm khả năng sự kiện xảy ra | MFA, phân quyền tối thiểu, phân đoạn mạng, phê duyệt trước khi thay đổi |
| Phát hiện (detective) | Nhận biết sự kiện hoặc sai lệch đã xảy ra/đang diễn ra | Cảnh báo đăng nhập bất thường, rà soát nhật ký, đối chiếu giao dịch |
| Khắc phục (corrective) | Giảm hậu quả hoặc đưa trạng thái về mức phù hợp | Thu hồi tài khoản, vá lỗi, khôi phục bản sao lưu, sửa cấu hình |
| Chỉ đạo (directive) | Hướng dẫn hành vi và yêu cầu cần tuân thủ | Chính sách, tiêu chuẩn, quy trình, đào tạo bắt buộc |
| Bù đắp (compensating) | Giảm rủi ro khi kiểm soát chính chưa thể áp dụng hoặc chưa đủ hiệu lực | Giám sát tăng cường, giới hạn truy cập tạm thời, phê duyệt kép |

Một kiểm soát có thể thuộc nhiều nhóm tùy mục tiêu. Ví dụ, quy trình rà soát quyền vừa có tính phát hiện vì tìm ra quyền không phù hợp, vừa có tính khắc phục khi quyền được thu hồi. Cần phân loại theo mục tiêu chính trong kịch bản đang đánh giá.

### Phân loại theo cách vận hành

- **Thủ công:** con người thực hiện một bước theo quy trình, chẳng hạn chủ sở hữu dữ liệu phê duyệt yêu cầu truy cập.
- **Tự động:** hệ thống thực hiện theo quy tắc cấu hình, chẳng hạn khóa tài khoản sau số lần đăng nhập thất bại đã định nghĩa.
- **Kết hợp:** hệ thống thu thập hoặc đề xuất, con người xem xét và quyết định, chẳng hạn công cụ phát hiện quyền bất thường và chủ sở hữu xác nhận thu hồi.

Kiểm soát tự động không mặc nhiên hiệu quả hơn kiểm soát thủ công. Cần đánh giá chất lượng cấu hình, dữ liệu đầu vào, quyền thay đổi quy tắc, xử lý ngoại lệ và giám sát hệ thống. Kiểm soát thủ công có thể phù hợp với quyết định cần hiểu bối cảnh, nhưng dễ bị bỏ sót nếu thiếu phân công, thời hạn và bằng chứng.

## 3. Ba khía cạnh cần đánh giá: thiết kế, triển khai và vận hành

Đánh giá kiểm soát cần tách ba câu hỏi. Một kiểm soát có thể được thiết kế đúng nhưng chưa triển khai; đã triển khai nhưng không vận hành đều; hoặc có hoạt động nhưng không xử lý đúng rủi ro.

### Tính phù hợp của thiết kế (design effectiveness)

Đánh giá thiết kế xem xét liệu kiểm soát, nếu được thực hiện đúng như mô tả, có thể ngăn ngừa, phát hiện hoặc giảm rủi ro đến mức dự kiến hay không.

Các câu hỏi cần xem xét:

- Mục tiêu kiểm soát có liên kết trực tiếp với nguyên nhân, sự kiện hoặc hậu quả trong kịch bản không?
- Kiểm soát có đủ phạm vi, tần suất và độ chính xác không?
- Người thực hiện có đúng vai trò, năng lực và thẩm quyền không?
- Có phân tách nhiệm vụ hoặc phê duyệt độc lập khi cần không?
- Điều kiện ngoại lệ, trường hợp khẩn cấp và tình huống thất bại đã được xử lý chưa?
- Kiểm soát có phụ thuộc vào dữ liệu, hệ thống hoặc kiểm soát khác không?
- Nếu kiểm soát thất bại, có cơ chế phát hiện hoặc giảm tác động tiếp theo không?

Ví dụ, chính sách yêu cầu phê duyệt quyền truy cập nhạy cảm nhưng không xác định ai là người có thẩm quyền hoặc phải xem xét thuộc tính nào. Thiết kế này chưa đủ rõ để bảo đảm quyền được cấp phù hợp. Việc gửi email xin xác nhận không khắc phục được khoảng trống nếu người nhận không có trách nhiệm hoặc không có thông tin để đánh giá.

### Mức độ triển khai (implementation)

Đánh giá triển khai xác định kiểm soát đã được đưa vào thực tế và bao phủ đúng phạm vi chưa. Có thể kiểm tra:

- Chính sách và quy trình đã được phê duyệt, truyền thông và áp dụng chưa?
- Cấu hình hoặc công cụ đã được triển khai trên những hệ thống nào?
- Tài sản, người dùng, nhà cung cấp và môi trường nào nằm ngoài phạm vi?
- Vai trò, người thực hiện, người phê duyệt và người giám sát đã được chỉ định chưa?
- Kiểm soát có hoạt động trong môi trường sản xuất hoặc phạm vi thực tế không?
- Các ngoại lệ hoặc hệ thống cũ có được nhận diện và quản lý không?

Ví dụ, tổ chức tuyên bố MFA bắt buộc cho tài khoản quản trị nhưng kiểm tra danh sách tài khoản cho thấy một số máy chủ cũ vẫn cho phép đăng nhập chỉ bằng mật khẩu. Kiểm soát đã được triển khai một phần, nhưng độ bao phủ chưa đáp ứng mục tiêu.

### Hiệu lực vận hành (operating effectiveness)

Đánh giá vận hành xem xét kiểm soát có được thực hiện nhất quán, đúng thời điểm, đúng người và theo đúng yêu cầu trong khoảng thời gian cần đánh giá hay không.

Các câu hỏi gồm:

- Kiểm soát có được thực hiện theo đúng tần suất và thời hạn không?
- Người thực hiện có tuân thủ các bước và tiêu chí không?
- Có bằng chứng cho từng lần thực hiện không?
- Các sai lệch có được phát hiện, xử lý và theo dõi không?
- Kiểm soát có bị vô hiệu hóa, bỏ qua hoặc thay đổi không được phê duyệt không?
- Kết quả có được xem xét bởi người có thẩm quyền không?

Ví dụ, chủ sở hữu hệ thống phải rà soát quyền truy cập mỗi quý. Nếu hồ sơ cho thấy ba kỳ liên tiếp đều thực hiện đúng phạm vi, có người phê duyệt và quyền không phù hợp được thu hồi, đây là bằng chứng hỗ trợ hiệu lực vận hành. Nếu chỉ có một email nhắc rà soát mà không có danh sách quyền và kết quả quyết định, chưa đủ căn cứ kết luận kiểm soát đã vận hành.

| Khía cạnh | Điều cần chứng minh | Câu hỏi trọng tâm |
|---|---|---|
| Thiết kế | Kiểm soát có thể xử lý rủi ro nếu được thực hiện đúng | Biện pháp có đúng mục tiêu, đủ phạm vi và có xử lý ngoại lệ không? |
| Triển khai | Kiểm soát đã hiện diện trong môi trường và phạm vi thực tế | Những tài sản nào đã áp dụng, còn tài sản nào chưa? |
| Vận hành | Kiểm soát đã hoạt động nhất quán trong kỳ đánh giá | Có được thực hiện đúng, đủ, đúng hạn và có bằng chứng không? |

Không nên gộp ba khía cạnh thành một trạng thái “có/không”. Việc phân biệt giúp xác định chính xác vấn đề nằm ở thiết kế, độ bao phủ hay kỷ luật vận hành.

## 4. Liên kết kiểm soát với kịch bản rủi ro

Một kiểm soát chỉ có ý nghĩa khi biết nó xử lý phần nào của kịch bản. Kịch bản rủi ro thường mô tả điều kiện hoặc nguồn đe dọa, sự kiện có thể xảy ra, tài sản bị ảnh hưởng và hậu quả đối với mục tiêu. Kiểm soát có thể tác động vào một hoặc nhiều thành phần.

Ví dụ với kịch bản “tài khoản quản trị bị chiếm và dữ liệu khách hàng bị xuất trái phép”:

| Thành phần kịch bản | Kiểm soát có thể liên quan | Tác động dự kiến |
|---|---|---|
| Mật khẩu bị lộ | MFA, quản lý bí mật, phát hiện thông tin xác thực bị lộ | Giảm khả năng đăng nhập chỉ bằng mật khẩu |
| Tài khoản có quyền quá rộng | Quyền tối thiểu, RBAC, rà soát quyền, PAM | Giới hạn phạm vi hành động nếu tài khoản bị chiếm |
| Truy cập bất thường không được phát hiện | Ghi nhật ký, phân tích hành vi, cảnh báo và trực giám sát | Rút ngắn thời gian phát hiện và phản ứng |
| Dữ liệu có thể xuất hàng loạt | Giới hạn xuất, DLP, phê duyệt bổ sung, giám sát tải xuống | Giảm khả năng hoặc quy mô thất thoát dữ liệu |
| Sự cố không được xử lý kịp thời | Quy trình ứng phó, khóa tài khoản, thu hồi phiên và điều tra | Giảm thời gian hoạt động trái phép và tác động |

Việc liệt kê kiểm soát cần dựa trên bằng chứng thực tế. Không nên ghi một biện pháp dự kiến trong lộ trình như thể nó đã tồn tại. Cũng không nên gán một kiểm soát vào mọi kịch bản chỉ vì tên kiểm soát có vẻ liên quan.

## 5. Xác định danh mục kiểm soát hiện có

Trước khi đánh giá hiệu lực, cần lập danh mục kiểm soát đang được dùng trong phạm vi. Nguồn thông tin có thể gồm chính sách, tiêu chuẩn, quy trình, sơ đồ kiến trúc, cấu hình hệ thống, hồ sơ vận hành, báo cáo giám sát và trao đổi với chủ sở hữu.

Một hồ sơ kiểm soát hữu ích nên ghi nhận:

- Mã và tên kiểm soát.
- Mục tiêu kiểm soát và rủi ro/kịch bản liên quan.
- Loại kiểm soát: phòng ngừa, phát hiện, khắc phục hoặc chỉ đạo.
- Cách vận hành: thủ công, tự động hoặc kết hợp.
- Tài sản, hệ thống, dữ liệu và đơn vị thuộc phạm vi.
- Chủ sở hữu kiểm soát và người thực hiện.
- Tần suất, thời điểm, điều kiện kích hoạt và đầu ra.
- Hệ thống hoặc dữ liệu phụ thuộc.
- Bằng chứng vận hành và nơi lưu trữ.
- Ngoại lệ, giới hạn và biện pháp bù trừ.
- Kết quả đánh giá thiết kế, triển khai và vận hành.

Danh mục cần phân biệt kiểm soát đã vận hành với kiểm soát đang được xây dựng, kiểm soát dự kiến và kiểm soát chỉ tồn tại trên tài liệu. Trạng thái nên phản ánh bằng chứng tại thời điểm đánh giá.

## 6. Chủ sở hữu kiểm soát và trách nhiệm

Kiểm soát cần có người chịu trách nhiệm duy trì và người thực hiện các bước cụ thể. Nếu không xác định rõ vai trò, hoạt động có thể bị bỏ sót hoặc không ai chịu trách nhiệm xử lý sai lệch.

| Vai trò | Trách nhiệm |
|---|---|
| Chủ sở hữu rủi ro | Xác định mục tiêu xử lý, xem xét mức rủi ro và quyết định hoặc đề xuất ứng phó theo thẩm quyền |
| Chủ sở hữu tài sản | Xác định yêu cầu bảo vệ, phạm vi truy cập và mức tác động của tài sản |
| Chủ sở hữu kiểm soát | Thiết kế, duy trì, phân công vận hành, theo dõi hiệu quả và xử lý thiếu sót của kiểm soát |
| Người thực hiện kiểm soát | Thực hiện hoạt động theo quy trình, lưu bằng chứng và báo cáo sai lệch |
| Bộ phận an toàn thông tin | Đưa ra tiêu chuẩn, tư vấn kỹ thuật, hỗ trợ đánh giá và theo dõi rủi ro |
| Chức năng quản trị rủi ro | Duy trì phương pháp, tổng hợp đánh giá, theo dõi ngưỡng và báo cáo |
| Kiểm toán nội bộ hoặc bên đánh giá độc lập | Đánh giá độc lập theo phạm vi, tiêu chí và phương pháp được giao |
| Lãnh đạo có thẩm quyền | Phê duyệt nguồn lực, ngoại lệ và chấp nhận rủi ro trong phạm vi được giao |

Chủ sở hữu kiểm soát và chủ sở hữu rủi ro có thể là hai người khác nhau. Người chịu trách nhiệm vận hành kiểm soát không mặc nhiên có quyền chấp nhận rủi ro còn lại. Khi một người vừa thiết kế vừa tự đánh giá kiểm soát, tổ chức cần xem xét nguy cơ tự rà soát và bổ sung bước kiểm tra độc lập phù hợp.

## 7. Thu thập và đánh giá bằng chứng kiểm soát

Bằng chứng cho biết kiểm soát đã được thiết kế, triển khai và vận hành ra sao. Bằng chứng cần phù hợp với mục tiêu, phạm vi và khoảng thời gian đánh giá. Một tài liệu đơn lẻ hiếm khi đủ để chứng minh toàn bộ hiệu lực.

### Các loại bằng chứng

- **Tài liệu quản trị:** chính sách, tiêu chuẩn, quy trình, ma trận trách nhiệm và phê duyệt.
- **Cấu hình kỹ thuật:** thiết lập MFA, quy tắc firewall, chính sách phân quyền, cấu hình sao lưu và tham số giám sát.
- **Hồ sơ giao dịch:** yêu cầu truy cập, phê duyệt, thay đổi cấu hình, phiếu xử lý và biên bản rà soát.
- **Nhật ký hệ thống:** đăng nhập, thay đổi quyền, cảnh báo, hoạt động quản trị và kết quả tác vụ.
- **Báo cáo vận hành:** danh sách lỗ hổng, tỷ lệ vá lỗi, kết quả sao lưu, sự cố và thời gian xử lý.
- **Quan sát trực tiếp:** xem người thực hiện thao tác theo quy trình hoặc kiểm tra trạng thái hệ thống.
- **Xác nhận của người có trách nhiệm:** giải thích về cách vận hành, phạm vi và ngoại lệ; cần đối chiếu với bằng chứng khác khi phù hợp.
- **Kết quả kiểm thử:** thử phục hồi, thử cảnh báo, kiểm tra cấu hình hoặc thực hiện lại một bước kiểm soát.

### Đánh giá chất lượng bằng chứng

Khi xem xét bằng chứng, cần hỏi:

- Bằng chứng đến từ hệ thống hoặc người có nguồn gốc xác định không?
- Thời điểm có phù hợp với kỳ đánh giá không?
- Phạm vi có bao phủ tài sản và đối tượng cần kiểm tra không?
- Bằng chứng có đầy đủ, chính xác và không bị sửa đổi trái phép không?
- Có thể liên kết bằng chứng với người thực hiện, người phê duyệt và kết quả không?
- Bằng chứng có cho thấy hoạt động đã thực sự xảy ra hay chỉ cho thấy quy định tồn tại?

Ví dụ, ảnh chụp cấu hình MFA có thể chứng minh một thiết lập tại thời điểm chụp, nhưng chưa chứng minh tất cả tài khoản thuộc phạm vi đều được áp dụng hoặc chính sách không bị thay đổi trong kỳ. Cần kết hợp danh sách tài khoản, cấu hình, nhật ký thay đổi và kiểm tra mẫu.

### Phân biệt bằng chứng thiết kế và bằng chứng vận hành

Một chính sách đã phê duyệt là bằng chứng về thiết kế hoặc ý định quản trị. Danh sách hệ thống đã triển khai cho thấy độ bao phủ. Nhật ký, hồ sơ phê duyệt và kết quả kiểm tra theo kỳ cho thấy kiểm soát đã được thực hiện. Cần chọn đúng loại bằng chứng cho từng kết luận.

## 8. Phương pháp kiểm tra kiểm soát

Phương pháp cần phù hợp với loại kiểm soát, mức rủi ro, tần suất và mức độ tin cậy cần đạt. Có thể kết hợp nhiều phương pháp.

### Phỏng vấn (inquiry)

Trao đổi với chủ sở hữu hoặc người thực hiện để hiểu mục tiêu, quy trình, vai trò, ngoại lệ và vấn đề thường gặp. Phỏng vấn hữu ích để định hướng kiểm tra nhưng lời xác nhận không nên là bằng chứng duy nhất cho kết luận về hiệu lực vận hành.

### Quan sát (observation)

Quan sát trực tiếp một hoạt động hoặc quy trình, chẳng hạn cách người quản trị phê duyệt và triển khai thay đổi. Quan sát cho thấy cách thực hiện tại thời điểm kiểm tra; cần cân nhắc liệu hành vi có khác khi không có người đánh giá và có đủ đại diện cho cả kỳ hay không.

### Kiểm tra tài liệu và hồ sơ (inspection)

Kiểm tra chính sách, yêu cầu, phê duyệt, nhật ký, báo cáo và hồ sơ hoàn tất để xác minh hoạt động. Cần xác định nguồn, thời điểm, phạm vi và tiêu chí đối chiếu.

### Thực hiện lại (reperformance)

Người đánh giá độc lập thực hiện lại một bước kiểm soát để xem kết quả có phù hợp không. Ví dụ, chọn một số yêu cầu truy cập và kiểm tra lại việc đối chiếu vai trò, phê duyệt và quyền thực tế đã cấp.

### Kiểm thử kỹ thuật

Thực hiện kiểm tra cấu hình, truy cập, cảnh báo hoặc phục hồi trong phạm vi được phê duyệt. Kiểm thử cần có giới hạn rõ, tránh gây ảnh hưởng hệ thống thật và lưu kết quả có thể tái lập.

### Phân tích dữ liệu

Phân tích toàn bộ hoặc một phần dữ liệu để tìm ngoại lệ, xu hướng hoặc dấu hiệu bất thường, chẳng hạn tài khoản không có chủ sở hữu, quyền không dùng, bản vá quá hạn hoặc cảnh báo chưa được xử lý. Cần xác minh chất lượng và tính đầy đủ của dữ liệu đầu vào trước khi kết luận.

| Phương pháp | Phù hợp khi | Giới hạn cần lưu ý |
|---|---|---|
| Phỏng vấn | Cần hiểu quy trình, vai trò và ngoại lệ | Phụ thuộc lời khai; cần đối chiếu bằng chứng |
| Quan sát | Cần hiểu thao tác thực tế | Chỉ phản ánh thời điểm quan sát |
| Kiểm tra hồ sơ | Có dấu vết phê duyệt và thực hiện | Hồ sơ có thể thiếu, sai hoặc không đại diện |
| Thực hiện lại | Có thể tái tạo một bước kiểm soát | Không phải mọi kiểm soát đều có thể thực hiện lại |
| Kiểm thử kỹ thuật | Cần xác minh cấu hình hoặc phản ứng hệ thống | Cần phạm vi và phê duyệt để tránh gây gián đoạn |
| Phân tích dữ liệu | Có dữ liệu cấu trúc và quần thể đủ tin cậy | Phụ thuộc chất lượng, độ bao phủ và logic phân tích |

## 9. Lấy mẫu và xác định phạm vi kiểm tra

Khi kiểm soát phát sinh nhiều lần, người đánh giá có thể cần chọn mẫu. Mẫu phải được chọn từ một quần thể xác định, chẳng hạn toàn bộ yêu cầu cấp quyền trong một quý hoặc toàn bộ thay đổi cấu hình trên hệ thống trọng yếu trong một tháng.

Trước khi chọn mẫu, cần xác định:

- **Quần thể (population):** toàn bộ giao dịch hoặc lần thực hiện kiểm soát thuộc kỳ đánh giá.
- **Đơn vị mẫu:** một yêu cầu truy cập, một lần rà soát, một thay đổi, một cảnh báo hoặc một tác vụ sao lưu.
- **Kỳ kiểm tra:** khoảng thời gian cần đánh giá.
- **Cách chọn:** ngẫu nhiên, theo rủi ro, theo giá trị trọng yếu hoặc kết hợp.
- **Kích thước mẫu:** dựa trên tần suất kiểm soát, mức độ tin cậy cần đạt, rủi ro và phương pháp kiểm tra.
- **Tiêu chí sai lệch:** xác định trước điều gì được xem là ngoại lệ hoặc thất bại.

Mẫu có chủ đích tập trung vào giao dịch nhạy cảm có thể hữu ích để tìm vấn đề, nhưng không nên suy rộng tỷ lệ sai lệch của mẫu đó cho toàn bộ quần thể như thể đã chọn ngẫu nhiên. Khi dùng mẫu thống kê, cần áp dụng phương pháp phù hợp và ghi rõ giới hạn.

Nếu quần thể không đầy đủ hoặc dữ liệu không đáng tin cậy, kết luận cần nêu giới hạn. Không thể kết luận kiểm soát bao phủ toàn bộ tài sản khi danh sách tài sản hoặc tài khoản đầu vào còn thiếu.

## 10. Đánh giá hiệu lực kiểm soát theo mức độ và phạm vi

Kết quả đánh giá nên phản ánh ít nhất ba chiều: thiết kế, triển khai và vận hành. Có thể dùng trạng thái định tính để giúp người đọc hiểu tình trạng, miễn là định nghĩa rõ.

| Trạng thái tham khảo | Diễn giải | Hướng xử lý |
|---|---|---|
| Hiệu quả | Thiết kế phù hợp, triển khai đủ phạm vi và có bằng chứng vận hành nhất quán | Duy trì, giám sát và đánh giá lại theo kỳ |
| Hiệu quả một phần | Có tác dụng nhưng còn thiếu phạm vi, tần suất, bằng chứng hoặc xử lý ngoại lệ | Xác định khoảng trống, ưu tiên cải thiện và đánh giá lại |
| Không hiệu quả | Thiết kế không phù hợp hoặc kiểm soát không hoạt động theo yêu cầu | Xử lý nguyên nhân, áp dụng biện pháp tạm thời và đánh giá lại rủi ro |
| Chưa đủ bằng chứng | Không thể kết luận do thiếu dữ liệu hoặc phạm vi kiểm tra | Bổ sung bằng chứng, mở rộng kiểm tra hoặc ghi nhận bất định |
| Không áp dụng | Kiểm soát không liên quan đến kịch bản hoặc phạm vi đã xác định | Ghi rõ căn cứ loại trừ và xem xét liệu có kiểm soát thay thế phù hợp |

“Chưa đủ bằng chứng” không đồng nghĩa với “hiệu quả” hoặc “không hiệu quả”. Đây là một kết luận về giới hạn đánh giá. Khi kiểm soát trọng yếu không có bằng chứng, tổ chức không nên giả định rủi ro đã được giảm.

Có thể đánh giá riêng từng khía cạnh:

| Thiết kế | Triển khai | Vận hành | Nhận định tổng thể gợi ý |
|---|---|---|---|
| Phù hợp | Đầy đủ | Nhất quán, có bằng chứng | Có cơ sở xem kiểm soát là hiệu quả |
| Phù hợp | Một phần | Không ổn định hoặc chưa bao phủ | Hiệu quả một phần; cần xử lý độ bao phủ và vận hành |
| Không phù hợp | Đầy đủ | Thực hiện đúng quy trình hiện tại | Vẫn không hiệu quả vì bản thân thiết kế không xử lý đúng rủi ro |
| Phù hợp | Đầy đủ | Thiếu bằng chứng hoặc nhiều lần bỏ sót | Chưa thể xác nhận hiệu lực vận hành |
| Chưa rõ | Chưa rõ | Chưa đủ dữ liệu | Cần bổ sung đánh giá trước khi kết luận |

Không nên dùng điểm trung bình để che khuất một thiếu sót nghiêm trọng. Nếu kiểm soát có thiết kế không phù hợp với kịch bản, việc vận hành đều đặn không làm nó trở thành hiệu quả.

## 11. Xem xét phụ thuộc và giới hạn của kiểm soát

Kiểm soát thường phụ thuộc vào các thành phần khác. Một quy trình rà soát quyền có thể phụ thuộc vào danh sách tài khoản đầy đủ, dữ liệu nhân sự chính xác, chủ sở hữu có thời gian xem xét và cơ chế thu hồi quyền hoạt động. Nếu một thành phần nền tảng thất bại, kiểm soát tổng thể có thể mất hiệu lực.

Các loại phụ thuộc cần xem xét:

- **Phụ thuộc dữ liệu:** nguồn dữ liệu có đầy đủ, chính xác, cập nhật và được bảo vệ không?
- **Phụ thuộc công nghệ:** hệ thống hỗ trợ kiểm soát có sẵn sàng, cấu hình đúng và có quản lý thay đổi không?
- **Phụ thuộc con người:** người thực hiện có năng lực, thời gian, quyền hạn và người thay thế không?
- **Phụ thuộc quy trình:** các bước trước và sau có được thực hiện đúng thời hạn không?
- **Phụ thuộc nhà cung cấp:** dịch vụ ngoài có đáp ứng cam kết và cung cấp bằng chứng không?
- **Phụ thuộc kiểm soát khác:** kiểm soát này có chỉ hiệu quả khi một kiểm soát nền tảng khác đang hoạt động không?

Ví dụ, cảnh báo đăng nhập bất thường chỉ có tác dụng nếu nguồn log được thu thập đầy đủ, thời gian hệ thống đồng bộ, quy tắc cảnh báo phù hợp và có người tiếp nhận. Chỉ kiểm tra cấu hình công cụ mà không xem xét quy trình xử lý cảnh báo sẽ đánh giá thiếu năng lực phát hiện.

### Giới hạn vốn có

Không kiểm soát nào loại bỏ hoàn toàn rủi ro. Kiểm soát có thể thất bại do lỗi cấu hình, thay đổi môi trường, hành vi cố ý, thông tin đầu vào sai, phụ thuộc chung hoặc tình huống chưa được dự liệu. Một số kiểm soát còn có thể bị vượt qua hoặc tạo ra rủi ro mới, chẳng hạn quy trình phê duyệt quá chậm khiến người dùng tìm cách dùng kênh không được phép.

Đánh giá cần ghi rõ giới hạn và giả định, thay vì mô tả kiểm soát như một bảo đảm tuyệt đối.

## 12. Kiểm soát bù trừ

Khi kiểm soát chính chưa thể triển khai hoặc chưa đủ hiệu lực, tổ chức có thể áp dụng **kiểm soát bù trừ (compensating control)** để giảm rủi ro trong thời gian chờ hoặc trong phạm vi ngoại lệ.

Ví dụ, một hệ thống cũ chưa hỗ trợ MFA có thể được bảo vệ tạm thời bằng cách giới hạn truy cập qua máy chủ trung gian, chỉ cho phép từ thiết bị quản lý, phê duyệt từng phiên, giám sát chặt và giới hạn thời gian. Các biện pháp này không nhất thiết tương đương MFA; cần đánh giá xem chúng có xử lý được kịch bản và mức rủi ro còn lại hay không.

Kiểm soát bù trừ cần có:

- Rủi ro và khoảng trống của kiểm soát chính được mô tả rõ.
- Lý do chưa thể áp dụng kiểm soát chính.
- Mục tiêu và cơ chế tác động của biện pháp bù trừ.
- Chủ sở hữu, người phê duyệt và phạm vi áp dụng.
- Thời hạn, điều kiện thu hồi và kế hoạch xử lý dài hạn.
- Bằng chứng triển khai, vận hành và giám sát.
- Đánh giá rủi ro còn lại và cơ chế chuyển cấp nếu biện pháp bù trừ thất bại.

Không nên gọi một biện pháp bất kỳ là “bù trừ” chỉ vì nó tồn tại cùng kiểm soát chính. Biện pháp cần có liên hệ thực tế với kịch bản và giảm được khả năng hoặc tác động. Nếu không đủ bằng chứng, phải ghi nhận mức bất định và không giả định mức giảm rủi ro.

## 13. Từ hiệu lực kiểm soát đến mức rủi ro còn lại

Đánh giá kiểm soát là đầu vào để xác định rủi ro hiện tại hoặc rủi ro còn lại. Tổ chức cần phân biệt:

- **Rủi ro vốn có (inherent risk):** mức rủi ro trước khi tính đến tác động của kiểm soát.
- **Rủi ro hiện tại (current risk):** mức rủi ro trong điều kiện hiện tại, xét các kiểm soát đang tồn tại và bằng chứng về hiệu lực của chúng.
- **Rủi ro còn lại (residual risk):** phần rủi ro còn tồn tại sau khi tính đến các kiểm soát và biện pháp xử lý đã triển khai.

Một số tổ chức dùng “rủi ro hiện tại” và “rủi ro còn lại” gần như đồng nghĩa ở thời điểm đánh giá. Điều quan trọng là phương pháp nội bộ phải định nghĩa nhất quán, nêu rõ kiểm soát nào được tính đến và thời điểm đánh giá.

### Cách xem xét mức giảm rủi ro

Không nên tự động trừ điểm cho mỗi kiểm soát hoặc cộng điểm hiệu lực của nhiều biện pháp. Cần xem xét:

1. Kiểm soát tác động vào khả năng xảy ra, tác động hay cả hai?
2. Kiểm soát có bao phủ đúng tài sản, người dùng, môi trường và khoảng thời gian không?
3. Có bằng chứng về thiết kế, triển khai và vận hành không?
4. Các kiểm soát có độc lập hay cùng phụ thuộc một thành phần?
5. Có kịch bản nào vẫn có thể vượt qua tất cả các lớp bảo vệ không?
6. Mức độ không chắc chắn của đánh giá là bao nhiêu?

Ví dụ, MFA làm giảm khả năng đăng nhập bằng thông tin xác thực bị lộ, nhưng không tự loại bỏ nguy cơ chiếm phiên, lạm dụng quyền hợp lệ hoặc khai thác lỗ hổng ứng dụng. Vì vậy, không thể kết luận rủi ro dữ liệu khách hàng thấp chỉ vì MFA đã được bật.

### So sánh với khẩu vị và ngưỡng chấp nhận

Sau khi đánh giá kiểm soát, chủ sở hữu rủi ro so sánh mức rủi ro còn lại với khẩu vị và ngưỡng đã phê duyệt. Nếu nằm trong giới hạn, tổ chức có thể duy trì kiểm soát và giám sát theo kỳ. Nếu vượt ngưỡng, cần bổ sung biện pháp, thay đổi hoạt động, chia sẻ rủi ro hoặc đưa ra quyết định khác đúng thẩm quyền. Việc chấp nhận cần có lý do, người phê duyệt, thời hạn và điều kiện xem xét lại.

## 14. Quy trình đánh giá control hiện có

Quy trình có thể được thực hiện theo các bước sau:

### Bước 1: Xác định kịch bản và mục tiêu kiểm soát

Làm rõ tài sản, sự kiện, nguyên nhân, hậu quả và mục tiêu cần đạt. Nếu kịch bản còn quá chung, cần cụ thể hóa trước khi chọn kiểm soát để tránh đánh giá những biện pháp không liên quan.

### Bước 2: Xác định phạm vi và tiêu chí

Chốt hệ thống, môi trường, dữ liệu, đơn vị, thời kỳ và nhóm người dùng. Xác định tiêu chí thiết kế, phạm vi triển khai, tần suất vận hành và bằng chứng cần có. Tiêu chí phải phù hợp với chính sách, tiêu chuẩn và mức rủi ro của tổ chức.

### Bước 3: Lập danh mục kiểm soát

Thu thập các kiểm soát đang tồn tại từ hồ sơ, cấu hình và phỏng vấn. Ghi nhận chủ sở hữu, người thực hiện, mục tiêu, phạm vi, tần suất, phụ thuộc và trạng thái. Tách kiểm soát thực tế khỏi kế hoạch hoặc cam kết chưa triển khai.

### Bước 4: Đánh giá thiết kế

Xem xét kiểm soát có xử lý đúng kịch bản, đủ phạm vi, có người chịu trách nhiệm và có xử lý ngoại lệ không. Ghi nhận khoảng trống thiết kế trước khi kiểm tra vận hành.

### Bước 5: Xác minh triển khai

Kiểm tra cấu hình, danh sách tài sản, nhóm người dùng và hồ sơ thực tế để xác định kiểm soát đã được áp dụng ở đâu. Ghi nhận các hệ thống chưa bao phủ hoặc ngoại lệ.

### Bước 6: Kiểm tra vận hành

Chọn phương pháp và mẫu phù hợp; kiểm tra hồ sơ, nhật ký, quan sát, thực hiện lại hoặc thử nghiệm kỹ thuật. Xác định kiểm soát có được thực hiện đúng, đủ và đúng thời hạn trong kỳ đánh giá không.

### Bước 7: Ghi nhận sai lệch và phụ thuộc

Mô tả ngoại lệ, nguyên nhân, phạm vi, tác động và kiểm soát phụ thuộc. Phân biệt sai lệch đơn lẻ với vấn đề có tính hệ thống. Nếu bằng chứng không đủ, ghi rõ giới hạn.

### Bước 8: Kết luận hiệu lực

Đánh giá riêng thiết kế, triển khai và vận hành; xác định kiểm soát hiệu quả, hiệu quả một phần, không hiệu quả hoặc chưa đủ bằng chứng. Nêu căn cứ cho từng kết luận.

### Bước 9: Cập nhật rủi ro và đề xuất hành động

Xem xét mức giảm rủi ro có thể ghi nhận, đánh giá rủi ro còn lại và so sánh với ngưỡng. Đề xuất duy trì, cải thiện, bổ sung, thay thế hoặc chấp nhận có điều kiện.

### Bước 10: Theo dõi và đánh giá lại

Giao chủ sở hữu và thời hạn cho hành động; xác minh bằng chứng hoàn thành; đánh giá lại khi kiểm soát thay đổi, sự cố xảy ra hoặc môi trường rủi ro biến động.

```mermaid
flowchart TD
    A[Xác định kịch bản và mục tiêu kiểm soát] --> B[Chốt phạm vi, kỳ và tiêu chí]
    B --> C[Lập danh mục kiểm soát hiện có]
    C --> D[Đánh giá tính phù hợp của thiết kế]
    D --> E[Xác minh triển khai và độ bao phủ]
    E --> F[Kiểm tra hiệu lực vận hành]
    F --> G[Đánh giá bằng chứng, sai lệch và phụ thuộc]
    G --> H[Kết luận hiệu lực kiểm soát]
    H --> I[Đánh giá rủi ro còn lại]
    I --> J{Rủi ro trong ngưỡng?}
    J -->|Có| K[Duy trì và giám sát]
    J -->|Không| L[Bổ sung hoặc cải thiện kiểm soát]
    L --> I
    K --> M[Xem xét lại khi có thay đổi]
    M --> C
```

## 15. Ví dụ: đánh giá kiểm soát truy cập tài khoản đặc quyền

Giả sử một tổ chức có hệ thống quản lý khách hàng chứa dữ liệu cá nhân. Kịch bản rủi ro là tài khoản quản trị bị chiếm hoặc bị lạm dụng để xem, xuất hay sửa dữ liệu trái phép.

### Kiểm soát được khai báo

Tổ chức cho biết đang có các biện pháp:

- MFA cho tài khoản quản trị.
- Tài khoản quản trị tách khỏi tài khoản làm việc thông thường.
- Quyền được phê duyệt bởi chủ sở hữu hệ thống.
- Hoạt động quản trị được ghi nhật ký.
- Quyền được rà soát mỗi quý.

### Đánh giá thiết kế

Nhóm đánh giá kiểm tra các biện pháp có bao phủ cả truy cập từ xa, tài khoản nhà cung cấp, tài khoản dịch vụ và tài khoản khẩn cấp không. Quy trình phê duyệt có xác định người có thẩm quyền và tiêu chí quyền tối thiểu không. Nhật ký có ghi nhận người dùng, thời điểm, hành động và kết quả không. Việc rà soát quý có yêu cầu thu hồi quyền không còn phù hợp và thời hạn hoàn thành không.

Kết quả cho thấy mục tiêu kiểm soát nhìn chung phù hợp, nhưng quy trình chưa nêu rõ cách xử lý tài khoản dịch vụ và tài khoản khẩn cấp. Đây là khoảng trống thiết kế cần bổ sung.

### Xác minh triển khai

Nhóm đối chiếu danh sách tài khoản đặc quyền từ hệ thống quản lý danh tính với danh mục máy chủ và hệ thống quản lý khách hàng. Kết quả cho thấy MFA đã bật trên hầu hết tài khoản người dùng, nhưng một số tài khoản quản trị cục bộ và tài khoản hỗ trợ của nhà cung cấp chưa nằm trong phạm vi chính sách.

Kiểm soát được triển khai một phần. Cần xác định các tài khoản ngoài phạm vi có quyền gì và có biện pháp bù trừ nào đang hoạt động.

### Kiểm tra vận hành

Nhóm chọn mẫu yêu cầu cấp quyền, hồ sơ rà soát quý và nhật ký sử dụng trong kỳ. Một số yêu cầu có đủ phê duyệt và quyền được cấp đúng. Tuy nhiên, một tài khoản của nhà cung cấp vẫn hoạt động sau khi yêu cầu hỗ trợ kết thúc; một kỳ rà soát không có bằng chứng xác nhận đã thu hồi quyền không còn phù hợp.

Kết quả cho thấy vận hành chưa nhất quán và còn sai lệch. Cần xác định nguyên nhân là quy trình kết thúc phiên hỗ trợ chưa liên kết với thu hồi quyền, trách nhiệm chưa rõ hay công cụ không tự hết hạn.

### Kết luận và hành động

Tổ chức kết luận kiểm soát có thiết kế cơ bản phù hợp nhưng độ bao phủ và hiệu lực vận hành chưa đầy đủ. Rủi ro tài khoản quản trị bị chiếm vẫn cao hơn mức dự kiến. Hành động có thể gồm đưa tài khoản cục bộ và nhà cung cấp vào quản lý tập trung, yêu cầu MFA mạnh, giới hạn thời gian, tự động thu hồi, cải thiện rà soát và giám sát hoạt động quản trị.

Sau khi hành động hoàn thành, nhóm đánh giá cần xác minh bằng chứng mới và đánh giá lại rủi ro còn lại. Không nên giảm mức rủi ro chỉ dựa trên cam kết rằng công cụ đã được mua hoặc cấu hình đã được lên kế hoạch.

## 16. Ví dụ: đánh giá kiểm soát sao lưu và phục hồi

Một tổ chức có rủi ro dữ liệu đơn hàng bị mất hoặc mã hóa do mã độc. Kiểm soát hiện có gồm sao lưu hằng ngày, bản sao lưu lưu ở môi trường riêng và quy trình khôi phục.

Đánh giá thiết kế xem xét tần suất sao lưu có phù hợp với RPO, bản sao có tách biệt khỏi môi trường chính, quyền xóa có được giới hạn và quy trình khôi phục có bao gồm kiểm tra tính toàn vẹn không. Đánh giá triển khai xác minh những cơ sở dữ liệu và máy chủ nào thực sự được sao lưu, bản sao được lưu ở đâu và tài khoản nào có quyền truy cập.

Đánh giá vận hành kiểm tra lịch sử tác vụ, cảnh báo thất bại, xử lý lỗi, kết quả thử khôi phục và thời gian phục hồi thực tế. Một báo cáo “backup job successful” không đủ để chứng minh tổ chức có thể khôi phục dữ liệu và dịch vụ trong RTO/RPO. Cần xem xét kết quả khôi phục thử, dữ liệu có nhất quán không, bản sao có sạch không và dịch vụ phụ thuộc có hoạt động sau khôi phục không.

Nếu tổ chức chỉ có log sao lưu thành công nhưng chưa từng thử khôi phục, có thể kết luận tác vụ sao lưu đang chạy theo lịch nhưng chưa đủ bằng chứng về năng lực phục hồi. Khoảng trống này cần được ghi nhận trong đánh giá kiểm soát và ảnh hưởng đến mức rủi ro còn lại.

## 17. Ghi nhận kết quả trong hồ sơ kiểm soát

Một hồ sơ đánh giá nên đủ thông tin để người khác hiểu kiểm soát nào được xem xét, tiêu chí nào được áp dụng, bằng chứng nào được kiểm tra và vì sao đưa ra kết luận.

Mẫu trường thông tin tham khảo:

| Trường | Nội dung cần ghi |
|---|---|
| Mã kiểm soát | Mã định danh duy nhất |
| Tên và mục tiêu | Kiểm soát làm gì và xử lý phần nào của kịch bản |
| Rủi ro liên quan | Mã rủi ro và mô tả kịch bản |
| Chủ sở hữu/người thực hiện | Vai trò chịu trách nhiệm và người thực hiện |
| Loại và cách vận hành | Phòng ngừa/phát hiện/khắc phục; thủ công/tự động/kết hợp |
| Phạm vi | Hệ thống, tài sản, người dùng, địa điểm và kỳ áp dụng |
| Thiết kế | Tiêu chí, tần suất, điều kiện và xử lý ngoại lệ |
| Triển khai | Trạng thái cấu hình và độ bao phủ |
| Vận hành | Kết quả kiểm tra, mẫu, sai lệch và xu hướng |
| Bằng chứng | Tài liệu, nhật ký, hồ sơ, kết quả thử nghiệm và vị trí lưu |
| Phụ thuộc/giới hạn | Dữ liệu, hệ thống, con người, nhà cung cấp và giả định |
| Kết luận | Hiệu quả, hiệu quả một phần, không hiệu quả hoặc chưa đủ bằng chứng |
| Hành động | Khoảng trống, người phụ trách, thời hạn và tiêu chí xác minh |
| Ảnh hưởng đến rủi ro | Căn cứ điều chỉnh rủi ro hiện tại/còn lại |

Ví dụ phát hiện có thể được trình bày theo cấu trúc:

> **Tiêu chí:** Tài khoản quản trị của bên thứ ba phải được cấp theo từng yêu cầu, giới hạn thời gian và thu hồi khi kết thúc hỗ trợ.  
> **Tình trạng:** Kiểm tra hồ sơ cho thấy một tài khoản hỗ trợ vẫn hoạt động sau khi yêu cầu đã đóng.  
> **Nguyên nhân:** Quy trình đóng yêu cầu hỗ trợ chưa kích hoạt bước thu hồi quyền và chưa có người chịu trách nhiệm xác nhận.  
> **Rủi ro:** Tài khoản không còn nhu cầu vẫn có thể được sử dụng để truy cập hệ thống.  
> **Hành động:** Liên kết quy trình hỗ trợ với quản lý danh tính, giới hạn thời hạn và yêu cầu xác nhận thu hồi; giao chủ sở hữu và thời hạn cụ thể.

## 18. Chỉ số theo dõi hiệu lực kiểm soát

Chỉ số giúp theo dõi xu hướng và phát hiện kiểm soát suy giảm. Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, phạm vi, tần suất, chủ sở hữu và ngưỡng hành động.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Tỷ lệ kiểm soát trọng yếu có chủ sở hữu | Mức độ rõ ràng của trách nhiệm | Cần xác minh chủ sở hữu thực sự nhận trách nhiệm |
| Tỷ lệ kiểm soát đã triển khai trên phạm vi yêu cầu | Độ bao phủ triển khai | Mẫu số phải dựa trên danh mục tài sản đầy đủ |
| Tỷ lệ lần thực hiện kiểm soát đúng hạn | Mức độ tuân thủ tần suất | Cần xác định thế nào là đúng hạn và ngoại lệ |
| Tỷ lệ mẫu kiểm tra có sai lệch | Dấu hiệu về hiệu lực vận hành | Diễn giải theo cách chọn mẫu và mức độ sai lệch |
| Số ngoại lệ chưa được xử lý | Khoảng trống kiểm soát còn tồn tại | Phân loại theo mức rủi ro và thời gian tồn tại |
| Tỷ lệ kiểm soát có bằng chứng đầy đủ | Khả năng xác minh hoạt động | Bằng chứng phải phù hợp mục tiêu và kỳ đánh giá |
| Tỷ lệ hành động khắc phục được xác minh | Mức độ đóng khoảng trống bằng bằng chứng | Không chỉ dựa vào trạng thái do chủ sở hữu tự cập nhật |
| Số lần kiểm soát trọng yếu thất bại hoặc bị vô hiệu hóa | Dấu hiệu suy giảm hoặc bị vượt qua | Cần phân tích nguyên nhân và tác động |

Không nên chỉ đặt mục tiêu tăng số lượng kiểm soát hoặc tỷ lệ hoàn thành biểu mẫu. Chỉ số cần phản ánh khả năng giảm rủi ro. Một tỷ lệ thực hiện cao vẫn có thể che giấu thiết kế không phù hợp; một tỷ lệ sai lệch thấp từ mẫu nhỏ không đủ chứng minh kiểm soát hiệu quả trên toàn bộ phạm vi.

## 19. Những sai lầm thường gặp

- **Đánh đồng có chính sách với kiểm soát hiệu quả:** chính sách thể hiện yêu cầu, còn hiệu lực cần được xác minh qua triển khai và vận hành.
- **Chỉ phỏng vấn người thực hiện:** lời xác nhận cần được đối chiếu với hồ sơ, nhật ký, cấu hình hoặc quan sát.
- **Chỉ kiểm tra một thời điểm:** ảnh chụp hiện trạng không chứng minh kiểm soát hoạt động nhất quán trong cả kỳ.
- **Không xác định quần thể:** mẫu kiểm tra có thể bỏ sót tài khoản, hệ thống hoặc giao dịch ngoài danh sách.
- **Gộp thiết kế và vận hành:** một quy trình được thực hiện đều đặn vẫn có thể không xử lý đúng rủi ro.
- **Không xem xét phụ thuộc:** kiểm soát có thể thất bại do dữ liệu, hệ thống hoặc nhà cung cấp liên quan.
- **Tự động giảm điểm rủi ro khi thấy kiểm soát:** cần đánh giá bằng chứng và tác động thực tế trước khi điều chỉnh mức rủi ro.
- **Coi kiểm soát bù trừ tương đương kiểm soát chính:** cần đánh giá mức giảm rủi ro và giới hạn riêng của biện pháp bù trừ.
- **Bỏ qua sai lệch nhỏ lặp lại:** nhiều ngoại lệ nhỏ có thể chỉ ra lỗi thiết kế hoặc thiếu nguồn lực mang tính hệ thống.
- **Đóng hành động khi mới có cam kết:** cần xác minh kiểm soát đã được triển khai và hoạt động theo tiêu chí.
- **Để chủ sở hữu kiểm soát tự xác nhận mà không có kiểm tra phù hợp:** cần xem xét xung đột lợi ích và mức độ độc lập theo rủi ro.

## 20. Cách áp dụng khi đánh giá một kiểm soát

Khi xem xét một kiểm soát cụ thể, người đánh giá có thể lần lượt trả lời:

1. Kịch bản rủi ro và mục tiêu kiểm soát là gì?
2. Kiểm soát tác động đến nguyên nhân, khả năng xảy ra hay hậu quả nào?
3. Thiết kế có phù hợp và có xử lý ngoại lệ không?
4. Kiểm soát đã triển khai trên toàn bộ phạm vi cần thiết chưa?
5. Ai sở hữu, ai thực hiện, ai giám sát và tần suất ra sao?
6. Bằng chứng nào chứng minh hoạt động trong kỳ đánh giá?
7. Phương pháp và mẫu kiểm tra có đủ để hỗ trợ kết luận không?
8. Có sai lệch, phụ thuộc, giới hạn hoặc kiểm soát bù trừ nào không?
9. Kết luận về thiết kế, triển khai và vận hành là gì?
10. Mức rủi ro còn lại có phù hợp với khẩu vị và ngưỡng chấp nhận không?
11. Ai cần quyết định hành động, thời hạn và cách xác minh?

Đánh giá control hiện có giúp tổ chức biết những biện pháp nào thực sự góp phần giảm rủi ro và những khoảng trống nào vẫn tồn tại. Khi tách bạch thiết kế, triển khai và vận hành; kiểm tra bằng chứng phù hợp; xem xét phụ thuộc và giới hạn; rồi liên kết kết quả với rủi ro còn lại, tổ chức có cơ sở để duy trì hoặc cải thiện kiểm soát, ưu tiên nguồn lực và giải trình quyết định quản trị.
