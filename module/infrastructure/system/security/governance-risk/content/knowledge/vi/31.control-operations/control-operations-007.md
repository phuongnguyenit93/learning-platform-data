# Hiệu lực kiểm soát (Control Effectiveness)

Một tổ chức có thể ban hành chính sách bảo mật, mua công cụ giám sát, cấu hình xác thực đa yếu tố và yêu cầu nhân viên rà soát quyền truy cập định kỳ. Tuy nhiên, việc một biện pháp được ghi trong chính sách hoặc xuất hiện trong danh mục kiểm soát chưa chứng minh rằng rủi ro đã được giảm. Kiểm soát có thể được thiết kế không phù hợp, chỉ triển khai trên một phần tài sản, vận hành không đều hoặc không tạo ra bằng chứng đủ tin cậy.

**Hiệu lực kiểm soát (control effectiveness)** là mức độ mà một kiểm soát được thiết kế phù hợp, triển khai đúng phạm vi và vận hành nhất quán để đạt mục tiêu kiểm soát đã xác định. Đánh giá hiệu lực giúp tổ chức biết biện pháp có thực sự ngăn ngừa, phát hiện hoặc giảm tác động của sự kiện rủi ro hay không, khoảng trống nằm ở đâu và cần cải thiện điều gì.

Trong module **SECURITY_GOVERNANCE_RISK**, hiệu lực kiểm soát là căn cứ để đánh giá residual risk, theo dõi khẩu vị rủi ro, quyết định xử lý và cung cấp bằng chứng cho lãnh đạo hoặc kiểm toán. Kết luận cần gắn với một mục tiêu kiểm soát, phạm vi, khoảng thời gian, tiêu chí và bằng chứng cụ thể. Không nên kết luận một kiểm soát “hiệu quả” chỉ vì nó tồn tại hoặc chưa ghi nhận sự cố.

## 1. Hiệu lực kiểm soát là gì?

Một kiểm soát có hiệu lực khi nó giúp đạt được mục tiêu đã đặt ra trong điều kiện vận hành thực tế. Mục tiêu có thể là ngăn truy cập trái phép, phát hiện thay đổi bất thường, bảo đảm bản sao lưu có thể phục hồi hoặc thu hồi quyền khi nhân sự rời tổ chức.

Đánh giá hiệu lực cần trả lời ba câu hỏi:

1. **Thiết kế có phù hợp không?** Nếu được thực hiện đúng, kiểm soát có xử lý đúng nguyên nhân, sự kiện hoặc hậu quả cần quản lý không?
2. **Kiểm soát đã được triển khai chưa?** Biện pháp có hiện diện trên đúng hệ thống, tài khoản, dữ liệu, quy trình và phạm vi không?
3. **Kiểm soát có vận hành hiệu quả không?** Trong khoảng thời gian đánh giá, nó có được thực hiện đúng, đủ, đúng người, đúng thời điểm và tạo ra kết quả mong đợi không?

Ba khía cạnh này liên quan nhưng không thay thế nhau. Một quy trình được thiết kế tốt nhưng chưa triển khai không thể giảm rủi ro. Một công cụ đã triển khai rộng nhưng cấu hình sai cũng không đạt mục tiêu. Một kiểm soát có thiết kế và cấu hình phù hợp nhưng thường xuyên bị bỏ qua vẫn không thể được xem là vận hành hiệu quả.

### Phân biệt hiệu lực và hiệu quả chi phí

Hiệu lực (effectiveness) tập trung vào việc kiểm soát có đạt mục tiêu hay không. Hiệu quả chi phí (efficiency) xem xét nguồn lực cần dùng để đạt mục tiêu đó. Một kiểm soát có thể rất hiệu lực nhưng tốn nhiều thời gian thủ công; một kiểm soát tự động có thể tiết kiệm nguồn lực nhưng không hiệu lực nếu cấu hình hoặc dữ liệu đầu vào sai.

Khi lựa chọn phương án, tổ chức nên xem xét cả hai khía cạnh cùng với mức rủi ro, khả năng mở rộng và tác động đến hoạt động. Không nên hy sinh mục tiêu kiểm soát trọng yếu chỉ để giảm chi phí vận hành.

## 2. Xác định mục tiêu kiểm soát trước khi đánh giá

Không thể đánh giá hiệu lực nếu chưa xác định kiểm soát phải đạt điều gì. Tên như “quản lý truy cập”, “bảo vệ dữ liệu” hoặc “giám sát hệ thống” quá rộng để làm tiêu chí kiểm tra.

Một mục tiêu kiểm soát nên nêu:

- **Đối tượng được bảo vệ:** tài sản, dữ liệu, dịch vụ, tài khoản hoặc quy trình.
- **Rủi ro cần xử lý:** sự kiện hoặc điều kiện có thể ảnh hưởng mục tiêu.
- **Hành động cần thực hiện:** phê duyệt, xác thực, rà soát, ghi nhận, cảnh báo, thu hồi hoặc khôi phục.
- **Người chịu trách nhiệm:** chủ sở hữu, người thực hiện, người phê duyệt và người giám sát.
- **Phạm vi:** hệ thống, môi trường, người dùng, nhà cung cấp và loại giao dịch.
- **Tần suất hoặc điều kiện kích hoạt:** liên tục, theo sự kiện, hằng ngày, hằng tháng hoặc theo một thời hạn cụ thể.
- **Kết quả mong đợi:** trạng thái hoặc bằng chứng chứng minh mục tiêu đã đạt.
- **Ngoại lệ:** điều kiện được phép khác quy trình, người phê duyệt và thời hạn xử lý.

Ví dụ, mục tiêu “kiểm soát quyền truy cập” có thể được cụ thể hóa thành: “Mọi quyền truy cập vào dữ liệu khách hàng nhạy cảm phải được chủ sở hữu dữ liệu phê duyệt trước khi cấp; quyền phải phù hợp vai trò, được ghi nhận và rà soát tối thiểu mỗi quý; quyền không còn nhu cầu phải được thu hồi trong thời hạn quy định.” Mục tiêu này tạo ra tiêu chí có thể kiểm tra.

## 3. Ba khía cạnh của hiệu lực kiểm soát

### 3.1. Hiệu lực thiết kế (design effectiveness)

Hiệu lực thiết kế xem xét liệu kiểm soát, nếu được thực hiện đúng như mô tả, có đủ khả năng đạt mục tiêu hay không. Đây là bước đánh giá logic và cấu trúc của biện pháp trước khi kết luận về vận hành.

Các câu hỏi trọng tâm:

- Kiểm soát có xử lý đúng nguyên nhân hoặc bước sự kiện cần ngăn chặn không?
- Phạm vi có bao phủ đúng tài sản, dữ liệu, tài khoản và môi trường không?
- Tần suất có phù hợp với tốc độ thay đổi và mức độ rủi ro không?
- Người thực hiện có đủ năng lực, quyền hạn và thông tin không?
- Người phê duyệt có độc lập phù hợp với mức độ nhạy cảm không?
- Tiêu chí ra quyết định có rõ ràng và nhất quán không?
- Ngoại lệ, tình huống khẩn cấp và trường hợp thất bại có được xử lý không?
- Kiểm soát có phụ thuộc vào dữ liệu, công cụ hoặc kiểm soát nền tảng nào không?

Ví dụ, quy trình yêu cầu phê duyệt quyền truy cập nhưng không chỉ rõ ai có quyền phê duyệt, phải xem xét thuộc tính nào hoặc xử lý quyền khẩn cấp ra sao. Quy trình này có khoảng trống thiết kế. Việc người vận hành gửi email xin xác nhận không khắc phục được khoảng trống nếu người nhận không có thẩm quyền hoặc không có thông tin để quyết định.

### 3.2. Hiệu lực triển khai (implementation effectiveness)

Hiệu lực triển khai xem xét kiểm soát đã được đưa vào môi trường thực tế và bao phủ đúng phạm vi chưa. Tổ chức cần xác minh trạng thái thực tế, thay vì chỉ dựa vào kế hoạch hoặc mô tả trong tài liệu.

Các câu hỏi cần xem xét:

- Chính sách và quy trình đã được phê duyệt, truyền thông và áp dụng chưa?
- Cấu hình kỹ thuật đã được triển khai trên các hệ thống thuộc phạm vi chưa?
- Tài sản, tài khoản, dữ liệu, môi trường hoặc nhà cung cấp nào bị bỏ sót?
- Người thực hiện, người phê duyệt và người giám sát đã được phân công chưa?
- Kiểm soát có hoạt động trong môi trường sản xuất hoặc phạm vi thực tế không?
- Có hệ thống cũ, tài khoản dịch vụ hoặc trường hợp ngoại lệ chưa được đưa vào không?

Ví dụ, tổ chức tuyên bố MFA bắt buộc cho tài khoản quản trị. Đối chiếu danh mục tài khoản cho thấy phần lớn tài khoản người dùng đã bật MFA, nhưng một số tài khoản quản trị cục bộ và tài khoản hỗ trợ của nhà cung cấp chưa được áp dụng. Kiểm soát mới được triển khai một phần.

### 3.3. Hiệu lực vận hành (operating effectiveness)

Hiệu lực vận hành xem xét kiểm soát có được thực hiện đúng, đủ và nhất quán trong khoảng thời gian đánh giá hay không. Một cấu hình hoặc quy trình có thể hiện diện nhưng không hoạt động đúng trong từng lần thực hiện.

Các câu hỏi gồm:

- Hoạt động có được thực hiện theo đúng tần suất và thời hạn không?
- Người thực hiện có tuân thủ đầy đủ các bước và tiêu chí không?
- Kết quả có được người có thẩm quyền xem xét không?
- Sai lệch có được ghi nhận, xử lý và theo dõi đến khi hoàn tất không?
- Kiểm soát có bị vô hiệu hóa, bỏ qua hoặc thay đổi không được phê duyệt không?
- Có bằng chứng đáng tin cậy cho các lần thực hiện không?

Ví dụ, chủ sở hữu hệ thống phải rà soát quyền truy cập mỗi quý. Hồ sơ ba kỳ liên tiếp có danh sách quyền, xác nhận của chủ sở hữu, quyết định thu hồi và bằng chứng hoàn tất. Đây là căn cứ hỗ trợ kết luận vận hành. Nếu chỉ có email nhắc rà soát mà không có kết quả hoặc bằng chứng thu hồi, chưa đủ căn cứ.

| Khía cạnh | Điều cần chứng minh | Ví dụ bằng chứng |
|---|---|---|
| Thiết kế | Biện pháp có thể đạt mục tiêu nếu được thực hiện đúng | Mục tiêu kiểm soát, quy trình, tiêu chí và phân công trách nhiệm |
| Triển khai | Biện pháp đã hiện diện trong phạm vi thực tế | Cấu hình, danh mục tài sản, danh sách tài khoản và hồ sơ áp dụng |
| Vận hành | Biện pháp được thực hiện nhất quán trong kỳ | Nhật ký, hồ sơ phê duyệt, kết quả rà soát và xử lý sai lệch |

## 4. Các yếu tố cấu thành hiệu lực kiểm soát

Ngoài ba khía cạnh trên, người đánh giá nên xem xét những đặc tính quyết định chất lượng của kiểm soát.

### Phạm vi bao phủ (coverage)

Kiểm soát có áp dụng cho toàn bộ đối tượng cần bảo vệ không? Cần đối chiếu danh sách tài sản, người dùng, tài khoản, dữ liệu, ứng dụng và nhà cung cấp với phạm vi kiểm soát. Mẫu số không đầy đủ có thể làm tỷ lệ bao phủ trông cao hơn thực tế.

### Tần suất và tính kịp thời (frequency and timeliness)

Kiểm soát có diễn ra đủ thường xuyên và đúng thời hạn không? Rà soát quyền mỗi quý có thể phù hợp với một số hệ thống, nhưng tài khoản đặc quyền hoặc môi trường thay đổi nhanh có thể cần giám sát liên tục và thu hồi ngay khi điều kiện thay đổi.

### Độ chính xác và tính nhất quán (accuracy and consistency)

Kiểm soát có đưa ra kết quả đúng và áp dụng cùng tiêu chí cho các trường hợp tương tự không? Quy trình phê duyệt có thể được thực hiện đúng hạn nhưng vẫn kém hiệu lực nếu người phê duyệt không kiểm tra quyền có phù hợp vai trò hay không.

### Năng lực và phân tách nhiệm vụ

Người thực hiện có hiểu quy trình và có đủ thẩm quyền không? Với giao dịch nhạy cảm, người tạo yêu cầu, người phê duyệt và người triển khai có được phân tách phù hợp không? Nếu một người có thể tự yêu cầu, tự phê duyệt và tự cấp quyền, nguy cơ sai sót hoặc lạm dụng tăng lên.

### Xử lý ngoại lệ

Ngoại lệ có lý do, người phê duyệt, thời hạn, biện pháp bù trừ và điều kiện kết thúc không? Ngoại lệ không thời hạn có thể làm mất hiệu lực của kiểm soát chính dù quy trình chuẩn được thiết kế tốt.

### Khả năng chống vượt qua và phụ thuộc

Kiểm soát có thể bị vô hiệu hóa hoặc né tránh không? Có phụ thuộc vào một dịch vụ định danh, nguồn log, nhà cung cấp hoặc nhóm vận hành duy nhất không? Các lớp kiểm soát cùng dựa trên một điểm lỗi không nên được xem là độc lập.

## 5. Phân loại kiểm soát và cách đánh giá

Mục tiêu kiểm soát quyết định cách kiểm tra. Các loại phổ biến gồm:

| Loại kiểm soát | Mục tiêu | Ví dụ | Cách đánh giá phù hợp |
|---|---|---|---|
| Phòng ngừa (preventive) | Giảm khả năng sự kiện xảy ra | MFA, phân quyền tối thiểu, phân đoạn mạng, phê duyệt trước thay đổi | Kiểm tra cấu hình, phạm vi, thử đường truy cập và ngoại lệ |
| Phát hiện (detective) | Nhận biết sự kiện hoặc sai lệch | Cảnh báo đăng nhập bất thường, rà soát log, đối chiếu giao dịch | Kiểm tra độ bao phủ dữ liệu, quy tắc, cảnh báo và xử lý |
| Khắc phục (corrective) | Sửa sai lệch hoặc giảm hậu quả | Thu hồi tài khoản, vá lỗi, sửa cấu hình | Kiểm tra thời gian, kết quả và xác minh sau khắc phục |
| Chỉ đạo (directive) | Hướng dẫn hành vi và yêu cầu tuân thủ | Chính sách, tiêu chuẩn, quy trình, đào tạo | Kiểm tra phê duyệt, truyền thông, hiểu biết và áp dụng thực tế |
| Bù trừ (compensating) | Giảm rủi ro khi kiểm soát chính chưa thể áp dụng | Giám sát tăng cường, giới hạn truy cập tạm thời | Kiểm tra mục tiêu tương ứng, thời hạn, bằng chứng và kế hoạch dài hạn |

Một kiểm soát có thể thuộc nhiều loại tùy mục tiêu đang đánh giá. Ví dụ, rà soát quyền vừa phát hiện quyền không phù hợp vừa dẫn đến thu hồi quyền. Cần ghi rõ mục tiêu chính và kết quả mong đợi để chọn phương pháp kiểm tra.

## 6. Kiểm soát thủ công, tự động và kết hợp

### Kiểm soát thủ công

Con người thực hiện hoạt động theo quy trình, chẳng hạn chủ sở hữu dữ liệu phê duyệt yêu cầu truy cập. Đánh giá cần xem xét năng lực, tính độc lập, khối lượng công việc, tần suất, hướng dẫn, dấu vết phê duyệt và khả năng bỏ sót.

### Kiểm soát tự động

Hệ thống thực hiện theo quy tắc hoặc cấu hình, chẳng hạn khóa tài khoản khi phát hiện điều kiện xác định. Đánh giá cần xem xét logic, cấu hình, dữ liệu đầu vào, quyền thay đổi, nhật ký, xử lý lỗi và kiểm soát quản trị công nghệ thông tin hỗ trợ.

### Kiểm soát kết hợp

Hệ thống hỗ trợ thu thập hoặc đề xuất, con người xem xét và quyết định. Ví dụ, công cụ phát hiện quyền bất thường, tạo danh sách đề xuất và chủ sở hữu xác nhận thu hồi. Cần đánh giá cả phần tự động lẫn bước xem xét của con người, bao gồm việc các đề xuất có được xử lý đầy đủ hay không.

Kiểm soát tự động không mặc nhiên hiệu quả hơn kiểm soát thủ công. Một quy tắc tự động có thể áp dụng nhất quán nhưng sai logic hoặc dùng dữ liệu thiếu. Kiểm soát thủ công có thể phù hợp với quyết định cần bối cảnh nhưng dễ bị bỏ sót nếu không có phân công, thời hạn và giám sát.

### Kiểm soát công nghệ thông tin hỗ trợ

Khi dựa vào một ứng dụng hoặc nền tảng, cần đánh giá các kiểm soát hỗ trợ như quản lý truy cập đặc quyền, thay đổi chương trình, vận hành hệ thống, sao lưu, quản lý cấu hình và giám sát. Nếu người dùng có thể thay đổi quy tắc tự động mà không được phê duyệt hoặc ghi log, kết luận về hiệu lực của kiểm soát tự động sẽ bị suy yếu.

## 7. Xây dựng tiêu chí đánh giá có thể kiểm chứng

Tiêu chí đánh giá (evaluation criteria) mô tả điều kiện để kết luận kiểm soát đạt hay không đạt. Tiêu chí cần cụ thể, có thể quan sát hoặc kiểm tra và gắn với mục tiêu.

Ví dụ với kiểm soát rà soát quyền truy cập:

- Quần thể gồm toàn bộ tài khoản có quyền truy cập dữ liệu khách hàng trong kỳ.
- Chủ sở hữu dữ liệu hoặc người được ủy quyền rà soát tối thiểu mỗi quý.
- Mỗi tài khoản có chủ sở hữu, vai trò và mục đích sử dụng xác định.
- Quyền không còn phù hợp phải có yêu cầu thu hồi và hoàn tất trong thời hạn quy định.
- Tài khoản khẩn cấp và tài khoản dịch vụ phải có quy trình rà soát riêng.
- Kết quả rà soát và bằng chứng thu hồi phải được lưu trữ.

Tiêu chí nên phân biệt yêu cầu bắt buộc và ngưỡng chấp nhận sai lệch. Nếu một kiểm soát phải xử lý mọi tài khoản đặc quyền, không nên đặt tỷ lệ chấp nhận 95% mà không có quyết định rủi ro phù hợp. Ngưỡng sai lệch phải được xác định trước khi kiểm tra và phù hợp với mức độ trọng yếu.

## 8. Phương pháp kiểm tra hiệu lực kiểm soát

Không có một phương pháp duy nhất phù hợp với mọi kiểm soát. Người đánh giá có thể kết hợp nhiều cách để thu thập bằng chứng.

### Phỏng vấn (inquiry)

Trao đổi với chủ sở hữu và người thực hiện để hiểu mục tiêu, quy trình, vai trò, ngoại lệ và vấn đề thường gặp. Phỏng vấn giúp định hướng kiểm tra nhưng lời xác nhận không nên là bằng chứng duy nhất cho kết luận vận hành.

### Quan sát (observation)

Quan sát trực tiếp một hoạt động hoặc thao tác, chẳng hạn cách nhân viên kiểm tra và phê duyệt thay đổi. Quan sát phản ánh thời điểm được xem; người thực hiện có thể hành động khác khi không có người đánh giá.

### Kiểm tra hồ sơ và cấu hình (inspection)

Kiểm tra chính sách, yêu cầu, phê duyệt, nhật ký, báo cáo, cấu hình và kết quả xử lý. Cần xác định nguồn, thời điểm, phạm vi và tiêu chí đối chiếu.

### Thực hiện lại (reperformance)

Người đánh giá độc lập thực hiện lại một bước kiểm soát để xem kết quả có phù hợp không. Ví dụ, chọn một số yêu cầu cấp quyền và kiểm tra lại việc đối chiếu vai trò, phê duyệt và quyền thực tế đã cấp.

### Kiểm thử kỹ thuật

Kiểm tra cấu hình, truy cập, cảnh báo, phân đoạn hoặc khả năng phục hồi trong phạm vi được phê duyệt. Kiểm thử cần có giới hạn rõ, tránh gây ảnh hưởng hệ thống thật và lưu kết quả có thể tái lập.

### Phân tích dữ liệu

Phân tích toàn bộ hoặc một phần dữ liệu để tìm ngoại lệ, xu hướng và dấu hiệu bất thường, chẳng hạn tài khoản không có chủ sở hữu, quyền không dùng, bản vá quá hạn hoặc cảnh báo chưa được xử lý. Cần xác minh chất lượng và tính đầy đủ của dữ liệu trước khi kết luận.

| Phương pháp | Phù hợp khi | Giới hạn cần lưu ý |
|---|---|---|
| Phỏng vấn | Cần hiểu quy trình, vai trò và ngoại lệ | Phụ thuộc lời khai; cần đối chiếu bằng chứng |
| Quan sát | Cần hiểu thao tác thực tế | Chỉ phản ánh thời điểm quan sát |
| Kiểm tra hồ sơ | Có dấu vết phê duyệt và thực hiện | Hồ sơ có thể thiếu, sai hoặc không đại diện |
| Thực hiện lại | Có thể tái tạo một bước kiểm soát | Không phải mọi kiểm soát đều có thể thực hiện lại |
| Kiểm thử kỹ thuật | Cần xác minh cấu hình hoặc phản ứng hệ thống | Cần phê duyệt và kiểm soát tác động |
| Phân tích dữ liệu | Có dữ liệu cấu trúc và quần thể đủ tin cậy | Phụ thuộc chất lượng và độ bao phủ dữ liệu |

## 9. Quần thể và lấy mẫu kiểm tra

Khi kiểm soát phát sinh nhiều lần, người đánh giá có thể cần chọn mẫu. Mẫu phải được chọn từ một quần thể xác định, chẳng hạn toàn bộ yêu cầu cấp quyền trong một quý hoặc toàn bộ thay đổi cấu hình trên hệ thống trọng yếu trong một tháng.

Trước khi chọn mẫu, cần xác định:

- **Quần thể (population):** toàn bộ lần thực hiện kiểm soát hoặc giao dịch thuộc kỳ đánh giá.
- **Đơn vị mẫu:** một yêu cầu truy cập, một lần rà soát, một thay đổi, một cảnh báo hoặc một tác vụ sao lưu.
- **Kỳ kiểm tra:** khoảng thời gian cần đánh giá.
- **Cách chọn:** ngẫu nhiên, theo rủi ro, theo giá trị trọng yếu hoặc kết hợp.
- **Kích thước mẫu:** dựa trên tần suất, mức rủi ro, độ tin cậy cần đạt và phương pháp.
- **Tiêu chí sai lệch:** xác định trước điều gì được xem là ngoại lệ hoặc thất bại.

Mẫu có chủ đích tập trung vào giao dịch nhạy cảm có thể hữu ích để tìm vấn đề, nhưng không nên suy rộng tỷ lệ sai lệch của mẫu đó cho toàn bộ quần thể như thể đã chọn ngẫu nhiên. Khi dùng lấy mẫu thống kê, cần áp dụng phương pháp phù hợp và ghi rõ giới hạn.

Nếu quần thể không đầy đủ hoặc dữ liệu không đáng tin cậy, kết luận cần nêu giới hạn. Không thể kết luận kiểm soát bao phủ toàn bộ tài sản khi danh sách tài sản hoặc tài khoản đầu vào còn thiếu.

## 10. Đánh giá bằng chứng kiểm soát

Bằng chứng cho biết kiểm soát đã được thiết kế, triển khai và vận hành ra sao. Bằng chứng phải phù hợp với mục tiêu, phạm vi và khoảng thời gian đánh giá.

### Các loại bằng chứng

- **Tài liệu quản trị:** chính sách, tiêu chuẩn, quy trình, ma trận trách nhiệm và phê duyệt.
- **Cấu hình kỹ thuật:** thiết lập MFA, quy tắc firewall, chính sách phân quyền, cấu hình sao lưu và tham số giám sát.
- **Hồ sơ giao dịch:** yêu cầu truy cập, phê duyệt, thay đổi cấu hình, phiếu xử lý và biên bản rà soát.
- **Nhật ký hệ thống:** đăng nhập, thay đổi quyền, cảnh báo, hoạt động quản trị và kết quả tác vụ.
- **Báo cáo vận hành:** danh sách lỗ hổng, tỷ lệ vá lỗi, kết quả sao lưu, sự cố và thời gian xử lý.
- **Quan sát trực tiếp:** ghi nhận thao tác theo quy trình hoặc trạng thái hệ thống.
- **Xác nhận của người có trách nhiệm:** giải thích cách vận hành, phạm vi và ngoại lệ; cần đối chiếu khi phù hợp.
- **Kết quả kiểm thử:** thử phục hồi, thử cảnh báo, kiểm tra cấu hình hoặc thực hiện lại bước kiểm soát.

### Đánh giá chất lượng bằng chứng

Khi xem xét bằng chứng, cần hỏi:

- Nguồn gốc có xác định được không?
- Thời điểm có phù hợp với kỳ đánh giá không?
- Phạm vi có bao phủ tài sản và đối tượng cần kiểm tra không?
- Bằng chứng có đầy đủ, chính xác và được bảo vệ khỏi sửa đổi trái phép không?
- Có thể liên kết với người thực hiện, người phê duyệt và kết quả không?
- Bằng chứng cho thấy hoạt động đã thực sự xảy ra hay chỉ cho thấy quy định tồn tại?

Ví dụ, ảnh chụp cấu hình MFA có thể chứng minh một thiết lập tại thời điểm chụp, nhưng chưa chứng minh tất cả tài khoản thuộc phạm vi đều được áp dụng hoặc chính sách không bị thay đổi trong kỳ. Cần kết hợp danh sách tài khoản, cấu hình, nhật ký thay đổi và kiểm tra mẫu.

### Bằng chứng thiết kế, triển khai và vận hành

Một chính sách đã phê duyệt là bằng chứng về yêu cầu hoặc thiết kế. Danh sách hệ thống và cấu hình cho thấy độ bao phủ triển khai. Nhật ký, hồ sơ phê duyệt và kết quả kiểm tra theo kỳ cho thấy hoạt động đã được thực hiện. Cần chọn đúng loại bằng chứng cho từng kết luận.

## 11. Đánh giá sai lệch và thiếu sót kiểm soát

Sai lệch (exception/deviation) là trường hợp kiểm soát không đáp ứng tiêu chí đã xác định. Sai lệch có thể do thiết kế, triển khai, vận hành, dữ liệu đầu vào hoặc thay đổi môi trường.

Ví dụ:

- Tài khoản đặc quyền không có MFA.
- Quyền truy cập được cấp trước khi phê duyệt.
- Rà soát quyền bị bỏ lỡ hoặc thực hiện trễ.
- Cảnh báo được tạo nhưng không có người tiếp nhận.
- Bản sao lưu báo thành công nhưng không thể khôi phục.
- Một thay đổi sản xuất không có bằng chứng kiểm thử hoặc phê duyệt.
- Ngoại lệ kiểm soát hết hạn nhưng chưa được đóng.

### Phân tích nguyên nhân

Không nên dừng ở việc ghi “không tuân thủ”. Cần xác định nguyên nhân gốc, chẳng hạn:

- Quy trình thiếu bước hoặc tiêu chí không rõ.
- Vai trò và trách nhiệm không được phân công.
- Thiếu năng lực, thời gian hoặc nguồn lực.
- Công cụ không hỗ trợ hoặc cấu hình sai.
- Danh mục tài sản và dữ liệu đầu vào không đầy đủ.
- Ngoại lệ không có người giám sát hoặc không có ngày hết hạn.
- Thay đổi công nghệ không được phản ánh vào kiểm soát.
- Có hành vi cố ý vượt qua kiểm soát hoặc lạm dụng quyền.

Một sai lệch đơn lẻ có thể chỉ ra lỗi cá biệt; nhiều sai lệch lặp lại thường là dấu hiệu của vấn đề mang tính hệ thống. Cần xem xét số lượng, mức độ, thời gian tồn tại, phạm vi và khả năng tái diễn.

### Đánh giá mức độ thiếu sót

Mức độ thiếu sót nên dựa trên khả năng và tác động nếu kiểm soát không đạt mục tiêu, không chỉ dựa trên số lượng trường hợp sai. Cần xem xét:

- Mức độ trọng yếu của tài sản và dữ liệu.
- Mức độ nhạy cảm của quyền hoặc giao dịch.
- Thời gian và phạm vi kiểm soát không hoạt động.
- Khả năng sự kiện xảy ra trong thời gian thiếu kiểm soát.
- Có kiểm soát bù trừ thực sự hiệu quả hay không.
- Sai lệch có lặp lại hoặc ảnh hưởng nhiều hệ thống không.
- Nghĩa vụ pháp lý, hợp đồng hoặc chính sách có bị vi phạm không.

## 12. Xếp loại hiệu lực kiểm soát

Tổ chức có thể dùng thang định tính để trình bày kết quả. Các mức dưới đây là ví dụ; cần thống nhất định nghĩa trong phương pháp quản trị nội bộ.

| Mức đánh giá | Diễn giải | Hướng xử lý |
|---|---|---|
| Hiệu quả (Effective) | Thiết kế phù hợp, triển khai đầy đủ và vận hành nhất quán; bằng chứng đủ tin cậy | Duy trì, giám sát và đánh giá lại theo kỳ |
| Hiệu quả một phần (Partially effective) | Kiểm soát có tác dụng nhưng còn khoảng trống về thiết kế, phạm vi, tần suất, vận hành hoặc bằng chứng | Xác định nguyên nhân, ưu tiên cải thiện và đánh giá lại |
| Không hiệu quả (Ineffective) | Thiết kế không xử lý đúng rủi ro hoặc kiểm soát không hoạt động đến mức không đạt mục tiêu | Áp dụng biện pháp tạm thời, xử lý nguyên nhân và xem xét tăng mức rủi ro |
| Chưa đủ bằng chứng (Not enough evidence) | Không thể đưa ra kết luận do thiếu dữ liệu, hồ sơ hoặc phạm vi kiểm tra | Bổ sung bằng chứng, mở rộng kiểm tra và ghi nhận bất định |
| Không áp dụng (Not applicable) | Kiểm soát không liên quan đến phạm vi hoặc kịch bản đã xác định | Ghi rõ căn cứ loại trừ và phê duyệt khi cần |

“Chưa đủ bằng chứng” không đồng nghĩa với “hiệu quả” hoặc “không hiệu quả”. Đây là giới hạn của đánh giá. Với kiểm soát trọng yếu, tổ chức không nên giả định rủi ro đã được giảm khi chưa có bằng chứng xác nhận.

### Kết luận tổng thể khi các khía cạnh khác nhau

| Thiết kế | Triển khai | Vận hành | Nhận định gợi ý |
|---|---|---|---|
| Phù hợp | Đầy đủ | Nhất quán, có bằng chứng | Có cơ sở kết luận hiệu quả |
| Phù hợp | Một phần | Tốt trong phạm vi đã triển khai | Hiệu quả một phần do thiếu độ bao phủ |
| Không phù hợp | Đầy đủ | Thực hiện đúng quy trình hiện tại | Không hiệu quả vì thiết kế không xử lý đúng rủi ro |
| Phù hợp | Đầy đủ | Không ổn định hoặc nhiều lần bỏ sót | Hiệu quả một phần hoặc không hiệu quả tùy mức độ |
| Chưa rõ | Chưa rõ | Thiếu bằng chứng | Chưa đủ căn cứ để kết luận |

Không nên dùng điểm trung bình để che khuất một thiếu sót nghiêm trọng. Nếu thiết kế không phù hợp với kịch bản, việc vận hành đều đặn không làm kiểm soát trở nên hiệu quả.

## 13. Liên hệ hiệu lực kiểm soát với residual risk

Kết quả đánh giá kiểm soát là đầu vào để xác định mức rủi ro hiện tại hoặc rủi ro còn lại. Tổ chức cần chỉ tính những kiểm soát đã được triển khai và có bằng chứng phù hợp. Biện pháp đang nằm trong kế hoạch hoặc chưa được kiểm chứng không thể được xem là đã làm giảm rủi ro.

Khi đánh giá tác động của kiểm soát, cần xác định:

1. Kiểm soát tác động đến khả năng xảy ra, tác động hay cả hai?
2. Kiểm soát bao phủ đúng tài sản, người dùng, môi trường và khoảng thời gian không?
3. Có bằng chứng về thiết kế, triển khai và vận hành không?
4. Các kiểm soát có độc lập hay cùng phụ thuộc một thành phần?
5. Có đường sự kiện nào vẫn có thể vượt qua các lớp bảo vệ không?
6. Mức độ không chắc chắn của kết luận là bao nhiêu?

Ví dụ, MFA làm giảm khả năng đăng nhập bằng thông tin xác thực bị lộ, nhưng không tự loại bỏ nguy cơ chiếm phiên, lạm dụng quyền hợp lệ hoặc khai thác lỗi phân quyền ứng dụng. Không thể kết luận rủi ro dữ liệu khách hàng thấp chỉ vì MFA đã được bật.

Nếu kiểm soát trọng yếu không hiệu quả, tổ chức cần xem xét khả năng và tác động của kịch bản trong điều kiện thiếu kiểm soát. Nếu kiểm soát chỉ hiệu quả một phần, cần ghi rõ phạm vi được bảo vệ và phần còn lại. Nếu chưa đủ bằng chứng, phải thể hiện bất định thay vì tự động giảm điểm.

## 14. Kiểm soát bù trừ

**Kiểm soát bù trừ (compensating control)** là biện pháp bổ sung nhằm giảm rủi ro khi kiểm soát chính chưa thể áp dụng hoặc chưa đủ hiệu lực. Biện pháp bù trừ cần xử lý được cùng mục tiêu rủi ro hoặc giảm một phần đáng kể khả năng/tác động.

Ví dụ, một hệ thống cũ chưa hỗ trợ MFA có thể được bảo vệ tạm thời bằng cách chỉ cho phép truy cập qua máy chủ trung gian, giới hạn nguồn kết nối, cấp quyền theo từng phiên, giám sát tăng cường và phê duyệt bổ sung. Các biện pháp này không mặc nhiên tương đương MFA; cần đánh giá riêng tính phù hợp và hiệu lực.

Kiểm soát bù trừ cần có:

- Khoảng trống của kiểm soát chính và lý do chưa thể áp dụng.
- Mục tiêu và cơ chế tác động của biện pháp bù trừ.
- Phạm vi, chủ sở hữu, người thực hiện và người phê duyệt.
- Thời hạn, điều kiện thu hồi và kế hoạch xử lý dài hạn.
- Bằng chứng triển khai, vận hành và giám sát.
- Đánh giá residual risk và điều kiện chuyển cấp nếu biện pháp thất bại.

Không nên gọi một biện pháp bất kỳ là “bù trừ” chỉ vì nó tồn tại cùng kiểm soát chính. Cần chứng minh mối liên hệ với kịch bản và mức giảm rủi ro thực tế.

## 15. Quy trình đánh giá hiệu lực kiểm soát

Một quy trình có thể triển khai theo các bước sau:

### Bước 1: Xác định mục tiêu và rủi ro liên quan

Làm rõ mục tiêu kiểm soát, kịch bản rủi ro, tài sản, sự kiện và hậu quả. Nếu mục tiêu quá rộng, cần cụ thể hóa trước khi kiểm tra.

### Bước 2: Xác định phạm vi và kỳ đánh giá

Chốt hệ thống, môi trường, dữ liệu, đơn vị, người dùng, thời kỳ và nhóm giao dịch. Xác định rõ các trường hợp loại trừ.

### Bước 3: Thu thập mô tả và danh mục kiểm soát

Ghi nhận mã, tên, mục tiêu, loại kiểm soát, cách vận hành, chủ sở hữu, người thực hiện, tần suất, phụ thuộc và bằng chứng dự kiến.

### Bước 4: Đánh giá thiết kế

Xem xét kiểm soát có xử lý đúng kịch bản, đủ phạm vi, có trách nhiệm rõ và có xử lý ngoại lệ không. Ghi nhận khoảng trống thiết kế.

### Bước 5: Xác minh triển khai

Kiểm tra cấu hình, danh sách tài sản, nhóm người dùng, môi trường và hồ sơ thực tế để xác định độ bao phủ. Xác định các đối tượng ngoài phạm vi.

### Bước 6: Kiểm tra vận hành

Chọn phương pháp và mẫu phù hợp; kiểm tra hồ sơ, nhật ký, quan sát, thực hiện lại hoặc kiểm thử kỹ thuật. Xác định kiểm soát có được thực hiện đúng và nhất quán trong kỳ không.

### Bước 7: Đánh giá sai lệch và phụ thuộc

Mô tả ngoại lệ, nguyên nhân, phạm vi, tác động và kiểm soát phụ thuộc. Phân biệt sai lệch đơn lẻ với vấn đề có tính hệ thống.

### Bước 8: Kết luận hiệu lực

Đánh giá riêng thiết kế, triển khai và vận hành; xác định trạng thái hiệu quả, hiệu quả một phần, không hiệu quả hoặc chưa đủ bằng chứng. Nêu căn cứ cho từng kết luận.

### Bước 9: Đề xuất khắc phục

Xác định nguyên nhân gốc, biện pháp xử lý, chủ sở hữu, nguồn lực, thời hạn và tiêu chí hoàn thành. Xem xét biện pháp tạm thời nếu rủi ro cao.

### Bước 10: Xác minh và đánh giá lại

Kiểm tra bằng chứng khắc phục, thực hiện lại các bước cần thiết và đánh giá hiệu lực sau thay đổi. Cập nhật residual risk nếu có đủ căn cứ.

```mermaid
flowchart TD
    A[Xác định mục tiêu và rủi ro] --> B[Chốt phạm vi và kỳ đánh giá]
    B --> C[Thu thập mô tả và bằng chứng]
    C --> D[Đánh giá thiết kế]
    D --> E[Xác minh triển khai]
    E --> F[Kiểm tra vận hành]
    F --> G[Phân tích sai lệch và phụ thuộc]
    G --> H[Kết luận hiệu lực]
    H --> I{Đạt mục tiêu?}
    I -->|Có| J[Duy trì và giám sát]
    I -->|Một phần hoặc không| K[Lập kế hoạch khắc phục]
    I -->|Thiếu bằng chứng| L[Bổ sung kiểm tra]
    K --> M[Xác minh sau khắc phục]
    L --> H
    M --> H
```

## 16. Ví dụ: đánh giá hiệu lực kiểm soát truy cập

Một tổ chức lưu trữ dữ liệu khách hàng trong hệ thống CRM. Mục tiêu kiểm soát là chỉ người có nhu cầu công việc và được phê duyệt mới được truy cập dữ liệu; quyền phải được rà soát và thu hồi khi không còn cần thiết.

### Thiết kế

Quy trình yêu cầu quản lý trực tiếp xác nhận nhu cầu, chủ sở hữu dữ liệu phê duyệt quyền nhạy cảm, nhóm IAM cấp quyền theo vai trò và quyền được rà soát mỗi quý. Tài khoản nhà cung cấp và tài khoản khẩn cấp có quy trình riêng.

Người đánh giá kiểm tra xem tiêu chí cấp quyền có rõ, vai trò có được định nghĩa, người phê duyệt có thẩm quyền và thời hạn thu hồi có được nêu không. Nếu quy trình không đề cập tài khoản dịch vụ, đây là khoảng trống thiết kế.

### Triển khai

Đối chiếu danh mục tài khoản CRM với hệ thống IAM và danh mục nhà cung cấp. Kiểm tra cấu hình cho thấy hầu hết tài khoản nhân viên được quản lý tập trung, nhưng một số tài khoản hỗ trợ cũ chưa được đưa vào quy trình.

Kiểm soát chưa bao phủ đầy đủ. Cần xác định quyền của tài khoản ngoài phạm vi và rủi ro phát sinh.

### Vận hành

Chọn mẫu yêu cầu cấp quyền, thay đổi quyền và kết quả rà soát quý. Một số hồ sơ có phê duyệt đầy đủ và quyền thực tế phù hợp. Tuy nhiên, có yêu cầu được cấp quyền trước khi hoàn tất phê duyệt; một tài khoản của nhân viên đã chuyển bộ phận vẫn giữ quyền cũ sau kỳ rà soát.

Các sai lệch cho thấy kiểm soát chưa vận hành nhất quán. Nhóm cần xác định nguyên nhân là quy trình chuyển bộ phận chưa liên kết với IAM, người phê duyệt không được thông báo hay công cụ không tự cập nhật quyền.

### Kết luận và hành động

Kiểm soát có thiết kế cơ bản phù hợp nhưng triển khai chưa đầy đủ và vận hành có sai lệch. Kết luận có thể là hiệu quả một phần. Hành động gồm đưa tài khoản cũ vào IAM, tự động hóa thay đổi quyền theo dữ liệu nhân sự, ngăn cấp quyền trước phê duyệt và kiểm tra lại trong kỳ tiếp theo.

Chỉ sau khi hành động được triển khai, kiểm tra và có bằng chứng, tổ chức mới có căn cứ nâng mức đánh giá hiệu lực.

## 17. Ví dụ: đánh giá hiệu lực kiểm soát sao lưu và phục hồi

Một dịch vụ xử lý đơn hàng cần duy trì dữ liệu và hoạt động khi xảy ra mã độc hoặc hỏng hệ thống. Kiểm soát được khai báo gồm sao lưu hằng ngày, bản sao lưu tách biệt và quy trình khôi phục.

Đánh giá thiết kế xem xét tần suất sao lưu có đáp ứng RPO, bản sao có tách biệt khỏi môi trường chính, quyền xóa có được giới hạn và quy trình phục hồi có bao gồm kiểm tra tính toàn vẹn không.

Đánh giá triển khai xác minh máy chủ, cơ sở dữ liệu và dịch vụ phụ thuộc nào thực sự được sao lưu, bản sao lưu được lưu ở đâu và tài khoản nào có quyền truy cập. Đánh giá vận hành kiểm tra lịch sử tác vụ, cảnh báo thất bại, xử lý lỗi và kết quả thử khôi phục.

Một báo cáo “backup job successful” không đủ chứng minh dịch vụ có thể phục hồi trong RTO/RPO. Cần kiểm tra việc khôi phục thực tế, tính nhất quán dữ liệu, thời gian phục hồi và các dịch vụ phụ thuộc. Nếu tác vụ sao lưu chạy đúng lịch nhưng chưa từng thử khôi phục, tổ chức có thể xác nhận tác vụ đang hoạt động nhưng chưa đủ bằng chứng về hiệu lực phục hồi.

## 18. Báo cáo kết quả và theo dõi chỉ số

Một báo cáo đánh giá kiểm soát nên đủ thông tin để người khác hiểu mục tiêu, phạm vi, tiêu chí, phương pháp, bằng chứng, sai lệch và kết luận.

### Trường thông tin trong hồ sơ

| Trường | Nội dung cần ghi |
|---|---|
| Mã và tên kiểm soát | Định danh duy nhất và tên dễ hiểu |
| Mục tiêu kiểm soát | Kết quả kiểm soát cần đạt |
| Rủi ro liên quan | Mã rủi ro và kịch bản |
| Chủ sở hữu/người thực hiện | Vai trò chịu trách nhiệm và người vận hành |
| Phạm vi và kỳ | Hệ thống, tài sản, người dùng, địa điểm và thời gian |
| Tiêu chí | Điều kiện để kết luận đạt hoặc không đạt |
| Thiết kế | Nhận định về tính phù hợp và ngoại lệ |
| Triển khai | Trạng thái cấu hình và độ bao phủ |
| Vận hành | Phương pháp, quần thể, mẫu, kết quả và sai lệch |
| Bằng chứng | Tài liệu, nhật ký, hồ sơ, kết quả thử nghiệm và nơi lưu |
| Phụ thuộc/giới hạn | Dữ liệu, hệ thống, con người, nhà cung cấp và giả định |
| Kết luận | Hiệu quả, hiệu quả một phần, không hiệu quả hoặc chưa đủ bằng chứng |
| Hành động | Nguyên nhân, biện pháp, owner, thời hạn và tiêu chí xác minh |
| Ảnh hưởng đến rủi ro | Căn cứ cập nhật likelihood, impact hoặc residual risk |

### Chỉ số theo dõi

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Tỷ lệ kiểm soát trọng yếu có chủ sở hữu | Mức độ rõ ràng của trách nhiệm | Xác minh chủ sở hữu thực sự nhận trách nhiệm |
| Tỷ lệ kiểm soát triển khai trên phạm vi yêu cầu | Độ bao phủ | Mẫu số phải dựa trên danh mục tài sản đầy đủ |
| Tỷ lệ lần thực hiện đúng hạn | Mức độ tuân thủ tần suất | Định nghĩa rõ thế nào là đúng hạn |
| Tỷ lệ mẫu có sai lệch | Dấu hiệu về hiệu lực vận hành | Diễn giải theo cách chọn mẫu và mức độ sai lệch |
| Số ngoại lệ chưa xử lý | Khoảng trống còn tồn tại | Phân tích mức độ và thời gian tồn tại |
| Tỷ lệ kiểm soát có bằng chứng đầy đủ | Khả năng xác minh hoạt động | Bằng chứng phải phù hợp mục tiêu và kỳ |
| Tỷ lệ hành động được xác minh | Mức độ đóng khoảng trống bằng bằng chứng | Không chỉ dựa trên trạng thái tự báo cáo |
| Số lần kiểm soát trọng yếu thất bại | Dấu hiệu suy giảm hoặc bị vượt qua | Cần phân tích nguyên nhân và tác động |

Chỉ số cần có định nghĩa, nguồn dữ liệu, phạm vi, tần suất, chủ sở hữu và ngưỡng hành động. Không nên chỉ đo tỷ lệ hoàn thành biểu mẫu; một kiểm soát có thể được ghi nhận hoàn thành 100% nhưng vẫn không xử lý đúng rủi ro.

## 19. Khắc phục và xác minh lại hiệu lực

Khi phát hiện thiếu sót, cần xác định nguyên nhân và biện pháp xử lý tương ứng. Hành động khắc phục nên có:

- Mô tả thiếu sót và rủi ro liên quan.
- Nguyên nhân gốc và phạm vi ảnh hưởng.
- Biện pháp ngắn hạn để hạn chế rủi ro trong khi chờ xử lý dài hạn.
- Hành động khắc phục và kết quả mong đợi.
- Chủ sở hữu, người thực hiện, nguồn lực và thời hạn.
- Bằng chứng cần cung cấp để xác minh hoàn thành.
- Tiêu chí kiểm thử lại và điều kiện đóng hành động.

Không nên đóng hành động chỉ vì chủ sở hữu cập nhật trạng thái “Done”. Người có trách nhiệm cần xác minh cấu hình, hồ sơ hoặc kết quả kiểm tra cho thấy kiểm soát đã được cải thiện. Với kiểm soát vận hành theo kỳ, có thể cần theo dõi một số chu kỳ thực hiện trước khi kết luận hiệu lực đã ổn định.

Nếu kiểm soát trọng yếu không hiệu quả và rủi ro cao, tổ chức nên xem xét biện pháp tạm thời, giới hạn hoạt động hoặc chuyển cấp theo thẩm quyền. Việc chấp nhận rủi ro cần được quyết định riêng, có căn cứ và thời hạn; không được ngầm suy ra từ việc hành động khắc phục bị chậm.

## 20. Những sai lầm thường gặp

- **Đồng nhất có chính sách với hiệu lực:** tài liệu thể hiện yêu cầu, còn hiệu lực cần được xác minh qua triển khai và vận hành.
- **Chỉ phỏng vấn người thực hiện:** lời xác nhận cần được đối chiếu với hồ sơ, nhật ký, cấu hình hoặc quan sát.
- **Chỉ kiểm tra một thời điểm:** ảnh chụp hiện trạng không chứng minh kiểm soát hoạt động nhất quán trong cả kỳ.
- **Không xác định quần thể:** mẫu kiểm tra có thể bỏ sót tài khoản, hệ thống hoặc giao dịch ngoài danh sách.
- **Gộp thiết kế và vận hành:** một quy trình được thực hiện đều đặn vẫn có thể không xử lý đúng rủi ro.
- **Không xem xét phụ thuộc:** kiểm soát có thể thất bại do dữ liệu, hệ thống hoặc nhà cung cấp liên quan.
- **Tự động giảm điểm rủi ro khi thấy kiểm soát:** cần đánh giá bằng chứng và tác động thực tế trước khi điều chỉnh mức rủi ro.
- **Coi kiểm soát bù trừ tương đương kiểm soát chính:** cần đánh giá mức giảm rủi ro và giới hạn riêng.
- **Bỏ qua sai lệch nhỏ lặp lại:** nhiều ngoại lệ nhỏ có thể chỉ ra lỗi thiết kế hoặc thiếu nguồn lực mang tính hệ thống.
- **Đóng hành động khi mới có cam kết:** cần xác minh kiểm soát đã triển khai và hoạt động theo tiêu chí.
- **Không cập nhật theo thay đổi:** kiểm soát có thể suy giảm khi tài sản, kiến trúc, quyền hoặc môi trường đe dọa thay đổi.

## 21. Cách áp dụng khi đánh giá một kiểm soát

Khi đánh giá một kiểm soát cụ thể, người phụ trách có thể lần lượt trả lời:

1. Mục tiêu kiểm soát và kịch bản rủi ro liên quan là gì?
2. Phạm vi, kỳ đánh giá và quần thể cần kiểm tra là gì?
3. Thiết kế có phù hợp với nguyên nhân hoặc sự kiện cần xử lý không?
4. Kiểm soát đã triển khai trên toàn bộ phạm vi cần thiết chưa?
5. Ai sở hữu, ai thực hiện, ai giám sát và tần suất ra sao?
6. Bằng chứng nào chứng minh hoạt động trong kỳ đánh giá?
7. Phương pháp và mẫu kiểm tra có đủ để hỗ trợ kết luận không?
8. Có sai lệch, phụ thuộc, giới hạn hoặc kiểm soát bù trừ nào không?
9. Kết luận về thiết kế, triển khai và vận hành là gì?
10. Thiếu sót ảnh hưởng thế nào đến residual risk?
11. Ai chịu trách nhiệm khắc phục, thời hạn và cách xác minh là gì?

Hiệu lực kiểm soát cho biết các biện pháp quản trị và kỹ thuật có thực sự đạt mục tiêu trong môi trường vận hành hay không. Khi đánh giá riêng thiết kế, triển khai và vận hành; sử dụng tiêu chí rõ ràng; kiểm tra bằng chứng phù hợp; xem xét sai lệch và phụ thuộc; rồi liên kết kết quả với residual risk, tổ chức có cơ sở để duy trì hoặc cải thiện kiểm soát, ưu tiên nguồn lực và giải trình quyết định quản trị.
