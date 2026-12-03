# Đặt ngưỡng rủi ro

Trong chương **Risk appetite**, đặt ngưỡng rủi ro là việc chuyển khẩu vị rủi ro của tổ chức thành các giới hạn, mức cảnh báo và điều kiện hành động có thể áp dụng cho hoạt động cụ thể. Ngưỡng giúp tổ chức nhận biết khi rủi ro vẫn nằm trong mức được phép, khi nào cần tăng cường kiểm soát và khi nào phải dừng, thay đổi phương án hoặc trình cấp có thẩm quyền quyết định.

Trong module **SECURITY_GOVERNANCE_RISK**, ngưỡng rủi ro kết nối việc nhận diện tài sản, đánh giá tác động, lựa chọn biện pháp ứng phó và theo dõi rủi ro còn lại. Tổ chức cần đặt ngưỡng dựa trên mục tiêu kinh doanh, mức độ trọng yếu của tài sản, nghĩa vụ pháp lý và năng lực kiểm soát; đồng thời phân định ai theo dõi, ai phải hành động và ai có quyền chấp nhận rủi ro vượt giới hạn.

## 1. Ngưỡng rủi ro là gì?

Ngưỡng rủi ro (*risk threshold*) là mức hoặc điều kiện được xác định trước để đánh giá khi nào một chỉ báo, mức phơi nhiễm hoặc rủi ro cần được chú ý, kiểm soát hay nâng cấp. Ngưỡng có thể là con số, khoảng giá trị, thời hạn hoặc điều kiện định tính.

Ví dụ:

- Tỷ lệ tài khoản quản trị chưa bật xác thực đa yếu tố không được vượt quá giới hạn đã phê duyệt.
- Lỗ hổng nghiêm trọng trên hệ thống trọng yếu phải được xử lý trong thời hạn quy định.
- Dịch vụ thanh toán không được gián đoạn vượt quá mục tiêu phục hồi đã xác định.
- Rủi ro còn lại vượt khẩu vị phải được trình cấp có thẩm quyền, kèm phương án và thời hạn xử lý.
- Không chấp nhận việc truy cập dữ liệu nhạy cảm khi chưa có căn cứ và phê duyệt hợp lệ.

Ngưỡng có hai mục đích chính. Thứ nhất, tạo ra điểm tham chiếu chung để các đơn vị đánh giá rủi ro nhất quán. Thứ hai, xác định hành động phải diễn ra khi mức rủi ro thay đổi. Một ngưỡng chỉ có giá trị quản trị khi nó gắn với chủ sở hữu, cách đo, tần suất theo dõi, cấp báo cáo và hành động cụ thể.

## 2. Phân biệt appetite, capacity, tolerance, limit và threshold

Các thuật ngữ này thường được sử dụng cùng nhau nhưng có ý nghĩa khác nhau. Tổ chức cần định nghĩa nhất quán trong chính sách và phương pháp quản trị rủi ro.

| Khái niệm | Ý nghĩa | Ví dụ trong an toàn thông tin |
|---|---|---|
| Risk capacity — năng lực chịu đựng rủi ro | Mức rủi ro tối đa tổ chức có thể chịu mà không đe dọa khả năng tồn tại, nghĩa vụ hoặc mục tiêu cốt lõi | Mức gián đoạn tối đa mà doanh nghiệp có thể chịu trước khi không còn khả năng đáp ứng nghĩa vụ với khách hàng |
| Risk appetite — khẩu vị rủi ro | Loại và mức rủi ro tổ chức sẵn sàng chấp nhận để theo đuổi mục tiêu | Chấp nhận rủi ro vận hành thấp trong giới hạn, nhưng rất thận trọng với việc lộ dữ liệu khách hàng |
| Risk tolerance — mức dung sai rủi ro | Mức biến động hoặc sai lệch có thể chấp nhận quanh mục tiêu hoặc khẩu vị đã đặt | Cho phép một tỷ lệ nhỏ yêu cầu khắc phục trễ trong giới hạn được phê duyệt và có kế hoạch xử lý |
| Risk limit — giới hạn rủi ro | Mức tối đa hoặc điều kiện cụ thể được giao cho đơn vị, hoạt động hoặc loại rủi ro | Giới hạn số tài khoản đặc quyền chưa được rà soát hoặc mức chi phí rủi ro được đơn vị chấp nhận |
| Risk threshold — ngưỡng rủi ro | Điểm kích hoạt cảnh báo, đánh giá hoặc hành động khi chỉ báo đạt một mức xác định | Khi tỷ lệ lỗ hổng nghiêm trọng quá hạn vượt mức cảnh báo, phải nâng cấp đến chủ sở hữu rủi ro |

Các tổ chức có thể dùng thuật ngữ tolerance và threshold theo cách khác nhau. Điều quan trọng là tài liệu nội bộ phải định nghĩa rõ: giá trị nào là mục tiêu, giá trị nào là mức cảnh báo sớm, giá trị nào là giới hạn không được vượt và hành động nào được kích hoạt tại từng mức.

Một ngưỡng cảnh báo thường được đặt thấp hơn giới hạn tối đa để tổ chức có thời gian hành động trước khi vượt giới hạn. Nếu chỉ phát hiện khi giới hạn đã bị vượt, tổ chức có thể không còn đủ thời gian hoặc nguồn lực để giảm rủi ro.

## 3. Nguyên tắc đặt ngưỡng rủi ro

Ngưỡng cần phản ánh mức độ rủi ro mà tổ chức có thể chấp nhận và khả năng thực tế để kiểm soát. Các nguyên tắc sau giúp ngưỡng có thể áp dụng và giải trình.

### 3.1. Gắn với mục tiêu và tài sản

Ngưỡng phải liên quan đến một mục tiêu, dịch vụ, tài sản hoặc nghĩa vụ cụ thể. Không nên đặt một con số chung cho toàn bộ tổ chức nếu các dịch vụ có mức độ trọng yếu và đặc điểm rủi ro rất khác nhau.

### 3.2. Phù hợp với khẩu vị và không vượt năng lực chịu đựng

Ngưỡng vận hành cần nằm trong giới hạn mà tổ chức có thể chịu. Một rủi ro có thể được chấp nhận về mặt chiến lược nhưng không được phép vượt giới hạn pháp lý, hợp đồng hoặc an toàn đã xác định.

### 3.3. Đo được và có thể kiểm chứng

Mỗi ngưỡng định lượng cần có công thức, nguồn dữ liệu, đơn vị đo, kỳ đo và người chịu trách nhiệm. Ngưỡng định tính cần có tiêu chí và ví dụ đủ rõ để người đánh giá không diễn giải tùy tiện.

### 3.4. Có cảnh báo sớm và hành động tương ứng

Nên thiết lập nhiều mức như bình thường, cảnh báo và vượt giới hạn. Mỗi mức cần gắn với hành động, thời hạn và cấp báo cáo. Chỉ đổi màu trên dashboard mà không có hành động thì không tạo ra kiểm soát.

### 3.5. Dựa trên bằng chứng và khả năng vận hành

Ngưỡng cần dựa trên dữ liệu sự cố, kết quả kiểm soát, BIA, yêu cầu phục hồi, đánh giá nhà cung cấp và năng lực nguồn lực. Không nên đặt mục tiêu quá chặt đến mức không thể thực hiện hoặc quá rộng đến mức không phát hiện được rủi ro.

### 3.6. Rõ người sở hữu và thẩm quyền

Cần xác định ai theo dõi chỉ báo, ai xác nhận dữ liệu, ai chịu trách nhiệm về rủi ro và ai được phép phê duyệt ngoại lệ hoặc chấp nhận rủi ro. Người tổng hợp số liệu không mặc nhiên có quyền chấp nhận rủi ro.

### 3.7. Được rà soát khi bối cảnh thay đổi

Ngưỡng có thể mất phù hợp khi tổ chức mở rộng dịch vụ, thay đổi công nghệ, xử lý dữ liệu mới, thay đổi nhà cung cấp hoặc xuất hiện mối đe dọa mới. Cần có chu kỳ và sự kiện kích hoạt rà soát.

## 4. Các loại ngưỡng trong quản trị rủi ro an toàn thông tin

Ngưỡng có thể được thiết lập theo nhiều chiều. Một chỉ báo đơn lẻ thường không phản ánh toàn bộ rủi ro.

| Loại ngưỡng | Nội dung | Ví dụ |
|---|---|---|
| Ngưỡng tác động | Mức hậu quả tối đa có thể chấp nhận | Thời gian gián đoạn dịch vụ trọng yếu, số lượng hồ sơ dữ liệu bị ảnh hưởng |
| Ngưỡng khả năng xảy ra | Mức tần suất hoặc xác suất sự kiện | Tần suất sự cố lặp lại trong một kỳ |
| Ngưỡng kiểm soát | Mức hiệu lực hoặc độ bao phủ kiểm soát tối thiểu | Tỷ lệ hệ thống trọng yếu áp dụng MFA |
| Ngưỡng thời gian | Thời hạn phát hiện, xử lý, khắc phục hoặc phục hồi | Thời gian khắc phục lỗ hổng theo mức nghiêm trọng |
| Ngưỡng phơi nhiễm | Mức tài sản, người dùng hoặc dữ liệu có thể bị ảnh hưởng | Số tài khoản đặc quyền hoặc hệ thống chưa được giám sát |
| Ngưỡng nhà cung cấp | Mức phụ thuộc hoặc hiệu quả dịch vụ bên ngoài | Số lần vi phạm SLA hoặc thời gian gián đoạn nhà cung cấp |
| Ngưỡng tuân thủ | Điều kiện bắt buộc theo pháp luật, hợp đồng hoặc chính sách | Không cho phép xử lý dữ liệu ngoài phạm vi được phê duyệt |
| Ngưỡng rủi ro còn lại | Mức rủi ro sau khi xét kiểm soát | Rủi ro còn lại không được vượt mức đã được cấp có thẩm quyền chấp nhận |

Một số ngưỡng là giới hạn cứng. Ví dụ, nếu pháp luật hoặc hợp đồng cấm một hành vi, tổ chức không thể cho phép vượt ngưỡng chỉ vì điểm rủi ro tổng hợp thấp. Một số ngưỡng khác là giới hạn quản trị có thể được điều chỉnh qua quy trình phê duyệt. Phải phân biệt hai loại này trong tài liệu.

## 5. Chuyển khẩu vị rủi ro thành ngưỡng cụ thể

Quá trình chuyển từ khẩu vị cấp tổ chức xuống ngưỡng vận hành cần có các bước rõ ràng.

### Bước 1: Xác định mục tiêu và phạm vi

Làm rõ mục tiêu kinh doanh, dịch vụ, tài sản, dữ liệu hoặc quy trình được quản lý. Xác định ranh giới của đơn vị, hệ thống và nhà cung cấp liên quan.

### Bước 2: Xác định loại rủi ro

Phân loại rủi ro theo nhóm như bí mật dữ liệu, toàn vẹn giao dịch, sẵn sàng dịch vụ, danh tính và truy cập, nhà cung cấp, tuân thủ hoặc ứng phó sự cố.

### Bước 3: Diễn giải khẩu vị

Chuyển tuyên bố khẩu vị thành nguyên tắc có thể áp dụng. Ví dụ, tổ chức có khẩu vị rất thấp đối với việc lộ dữ liệu nhạy cảm. Điều này cần được cụ thể hóa thành yêu cầu phân loại, giới hạn truy cập, mã hóa, giám sát và điều kiện báo cáo.

### Bước 4: Xác định năng lực chịu đựng và giới hạn

Xem xét mức tổn thất, gián đoạn, nguồn lực và nghĩa vụ mà tổ chức có thể chịu. Giới hạn không được vượt quá năng lực chịu đựng và các yêu cầu bắt buộc.

### Bước 5: Chọn chỉ báo và cách đo

Chọn chỉ báo phản ánh trực tiếp rủi ro hoặc hiệu lực kiểm soát. Xác định công thức, dữ liệu đầu vào, kỳ đo và cách xử lý dữ liệu thiếu.

### Bước 6: Thiết lập các mức cảnh báo và giới hạn

Xác định mức bình thường, cảnh báo sớm và vượt giới hạn. Nêu rõ hành động tại từng mức, người nhận thông báo và thời hạn phản hồi.

### Bước 7: Thử nghiệm và hiệu chỉnh

Kiểm tra ngưỡng với dữ liệu lịch sử, tình huống giả định và khả năng vận hành. Đánh giá số cảnh báo sai, cảnh báo bị bỏ sót và khả năng phản ứng trong thời gian cho phép.

### Bước 8: Phê duyệt và truyền thông

Trình đúng cấp có thẩm quyền. Công bố ngưỡng, vai trò, hướng dẫn xử lý và cách báo cáo cho các đơn vị chịu ảnh hưởng.

### Bước 9: Theo dõi và rà soát

Theo dõi xu hướng, kiểm tra chất lượng dữ liệu và đánh giá lại khi có sự cố, thay đổi hoặc ngưỡng thường xuyên bị vượt.

## 6. Xây dựng chỉ báo và ngưỡng KRI

*Key Risk Indicator (KRI)* là chỉ báo rủi ro chính giúp nhận biết mức phơi nhiễm hoặc xu hướng rủi ro có thể ảnh hưởng đến mục tiêu. KRI hỗ trợ cảnh báo sớm, nhưng không thay thế việc đánh giá rủi ro đầy đủ.

Một KRI tốt cần:

- Liên kết với một rủi ro cụ thể.
- Có định nghĩa và công thức rõ ràng.
- Dùng nguồn dữ liệu có thể kiểm chứng.
- Có chủ sở hữu và tần suất đo.
- Có ngưỡng cảnh báo và giới hạn.
- Có hành động tương ứng khi vượt ngưỡng.
- Có thể so sánh theo thời gian và phạm vi.

Ví dụ về KRI trong an toàn thông tin:

| KRI | Cách đo tham khảo | Rủi ro được phản ánh |
|---|---|---|
| Tỷ lệ tài khoản đặc quyền chưa được rà soát đúng hạn | Số tài khoản quá hạn rà soát / tổng tài khoản đặc quyền | Quyền truy cập không phù hợp có thể tồn tại kéo dài |
| Số lỗ hổng nghiêm trọng quá hạn | Đếm lỗ hổng nghiêm trọng chưa khắc phục sau thời hạn | Hệ thống có thể bị khai thác qua điểm yếu đã biết |
| Tỷ lệ hệ thống trọng yếu thiếu nhật ký giám sát | Số hệ thống thiếu nguồn nhật ký / tổng hệ thống trọng yếu | Sự cố có thể không được phát hiện kịp thời |
| Tỷ lệ kiểm thử khôi phục không đạt mục tiêu | Số lần kiểm thử không đạt RTO/RPO / tổng lần kiểm thử | Dịch vụ có thể không phục hồi đúng yêu cầu |
| Số ngoại lệ bảo mật hết hạn chưa đóng | Đếm ngoại lệ quá hạn chưa được gia hạn hoặc khắc phục | Rủi ro tạm thời có thể trở thành rủi ro kéo dài |
| Số sự cố lặp lại cùng nguyên nhân | Đếm sự cố tái diễn trong kỳ | Hành động khắc phục nguyên nhân gốc chưa hiệu quả |

Không phải chỉ báo nào cũng là KRI. Một chỉ số đo số lượng khóa đào tạo hoặc số bản vá được cài đặt có thể là chỉ số hoạt động. Để trở thành KRI, chỉ báo cần phản ánh mức phơi nhiễm hoặc xu hướng rủi ro, và phải có quan hệ giải thích được với một kịch bản rủi ro.

## 7. Thiết lập mức bình thường, cảnh báo và vượt giới hạn

Một mô hình phổ biến dùng ba vùng:

| Vùng | Ý nghĩa | Hành động |
|---|---|---|
| Xanh — trong giới hạn | Chỉ báo nằm trong mức mục tiêu | Tiếp tục theo dõi theo chu kỳ |
| Vàng — cảnh báo sớm | Chỉ báo tiến gần giới hạn hoặc có xu hướng xấu | Chủ sở hữu phân tích nguyên nhân, chuẩn bị hành động và tăng tần suất theo dõi |
| Đỏ — vượt giới hạn | Ngưỡng hoặc điều kiện không chấp nhận đã bị vượt | Kích hoạt nâng cấp, hành động khắc phục và quyết định của cấp có thẩm quyền |

Màu sắc chỉ là cách trình bày. Tổ chức cần định nghĩa bằng giá trị hoặc điều kiện cụ thể. Ví dụ, nếu ngưỡng tối đa cho số tài khoản đặc quyền chưa được rà soát là 5, mức cảnh báo có thể được đặt ở 3 để có thời gian xử lý trước khi chạm giới hạn. Con số này chỉ có ý nghĩa nếu tổ chức xác định mẫu số, kỳ đo, nguồn dữ liệu và người chịu trách nhiệm.

Với một số rủi ro, chỉ một lần vi phạm đã đủ kích hoạt mức đỏ. Ví dụ, truy cập trái phép vào dữ liệu được bảo vệ hoặc vi phạm nghĩa vụ bắt buộc không nên được bù trừ bằng nhiều chỉ số khác đang ở mức xanh.

## 8. Ví dụ đặt ngưỡng cho các miền rủi ro

Các con số sau chỉ là ví dụ minh họa cách thiết kế. Tổ chức cần hiệu chỉnh theo khẩu vị, quy mô, dữ liệu lịch sử, yêu cầu áp dụng và khả năng kiểm soát.

| Miền rủi ro | Chỉ báo | Cảnh báo sớm | Vượt giới hạn / hành động |
|---|---|---|---|
| Danh tính và truy cập | Tài khoản đặc quyền chưa được rà soát đúng kỳ | Số lượng hoặc tỷ lệ tăng gần giới hạn | Vượt mức được phê duyệt: rà soát ngay, thu hồi quyền không cần thiết và nâng cấp |
| Quản lý lỗ hổng | Lỗ hổng nghiêm trọng quá hạn | Có xu hướng tăng hoặc gần hết thời hạn xử lý | Vượt SLA: lập kế hoạch khắc phục khẩn, biện pháp bù đắp và báo cáo risk owner |
| Bảo vệ dữ liệu | Hệ thống trọng yếu chưa mã hóa dữ liệu theo yêu cầu | Có tài sản sắp triển khai nhưng chưa hoàn tất kiểm soát | Dữ liệu nhạy cảm được lưu không đáp ứng yêu cầu: hạn chế xử lý, khắc phục và đánh giá nghĩa vụ |
| Giám sát | Hệ thống trọng yếu mất nguồn nhật ký | Nguồn nhật ký gián đoạn trong khoảng cảnh báo | Vượt thời gian cho phép: khôi phục giám sát hoặc kích hoạt biện pháp thay thế |
| Khả năng phục hồi | Kiểm thử khôi phục không đạt RTO/RPO | Kết quả tiến gần mục tiêu nhưng có xu hướng suy giảm | Không đạt mục tiêu: đánh giá tác động, bổ sung năng lực và trình quyết định rủi ro |
| Nhà cung cấp | Số lần vi phạm SLA hoặc sự cố nghiêm trọng | Tăng tần suất vi phạm | Vượt giới hạn hợp đồng hoặc ảnh hưởng dịch vụ trọng yếu: nâng cấp và xem xét phương án thay thế |
| Ngoại lệ | Ngoại lệ quá hạn chưa khắc phục | Sắp đến ngày hết hạn mà kế hoạch chưa đạt | Hết hạn: dừng quyền ngoại lệ hoặc trình gia hạn có đánh giá mới theo thẩm quyền |

Không nên dùng cùng một ngưỡng cho mọi hệ thống. Tài sản trọng yếu có thể cần thời hạn xử lý ngắn hơn, mức giám sát cao hơn và điều kiện báo cáo nghiêm ngặt hơn tài sản ít quan trọng.

## 9. Phân cấp ngưỡng và quyền hành động

Ngưỡng cần được phân bổ từ cấp tổ chức xuống đơn vị, quy trình, dịch vụ và tài sản. Các giới hạn cấp thấp phải phù hợp với khẩu vị và giới hạn cấp cao hơn.

| Cấp | Vai trò đặt hoặc phê duyệt | Ví dụ |
|---|---|---|
| Cấp tổ chức | Hội đồng hoặc cấp quản trị được quy định | Khẩu vị rủi ro, nguyên tắc không chấp nhận, ngưỡng rủi ro trọng yếu |
| Cấp danh mục hoặc đơn vị | Ban điều hành hoặc lãnh đạo đơn vị theo ủy quyền | Giới hạn rủi ro cho nhóm dịch vụ hoặc chương trình |
| Cấp quy trình hoặc dịch vụ | Chủ sở hữu nghiệp vụ, process owner và risk owner | Mục tiêu xử lý, thời hạn khắc phục, ngưỡng gián đoạn |
| Cấp kiểm soát hoặc hệ thống | Chủ sở hữu kiểm soát và chủ sở hữu hệ thống trong phạm vi được giao | Tỷ lệ bao phủ MFA, thời gian khắc phục, mức cảnh báo giám sát |

Cần xác định rõ quyền hành động tại từng cấp. Ví dụ, chủ sở hữu hệ thống có thể được quyền cô lập một thành phần theo playbook đã duyệt; risk owner có thể chấp nhận rủi ro trong hạn mức; rủi ro vượt khẩu vị cần trình cấp cao hơn. Một người có trách nhiệm theo dõi chỉ báo không nhất thiết có quyền thay đổi giới hạn.

## 10. Hành động khi ngưỡng bị chạm hoặc vượt

Khi một chỉ báo chạm ngưỡng, tổ chức cần phản ứng theo quy trình đã xác định. Không nên đợi đến khi xảy ra sự cố mới xem xét.

Một luồng xử lý có thể gồm:

1. **Phát hiện:** hệ thống hoặc người phụ trách ghi nhận chỉ báo chạm mức cảnh báo hoặc vượt giới hạn.
2. **Xác minh:** kiểm tra nguồn dữ liệu, phạm vi, kỳ đo và khả năng sai lệch.
3. **Đánh giá:** xác định nguyên nhân, xu hướng, tài sản ảnh hưởng và mức rủi ro hiện tại.
4. **Hành động ban đầu:** tăng giám sát, hạn chế phơi nhiễm, khắc phục hoặc áp dụng biện pháp bù đắp.
5. **Nâng cấp:** thông báo chủ sở hữu rủi ro và cấp quản lý theo ngưỡng.
6. **Quyết định:** lựa chọn xử lý, tránh, chuyển giao hoặc chấp nhận rủi ro trong thẩm quyền.
7. **Theo dõi:** ghi nhận người chịu trách nhiệm, thời hạn và bằng chứng.
8. **Đóng hoặc điều chỉnh:** xác nhận chỉ báo trở về mức phù hợp hoặc trình điều chỉnh ngưỡng theo quy trình chính thức.

Sơ đồ xử lý:

~~~mermaid
flowchart TD
    A["Theo dõi KRI"] --> B{"Chạm ngưỡng?"}
    B -->|Không| A
    B -->|Có| C["Xác minh dữ liệu và phạm vi"]
    C --> D["Đánh giá nguyên nhân và rủi ro"]
    D --> E["Thực hiện hành động ban đầu"]
    E --> F{"Vượt giới hạn hoặc khẩu vị?"}
    F -->|Không| G["Chủ sở hữu theo dõi và khắc phục"]
    F -->|Có| H["Nâng cấp cấp có thẩm quyền"]
    H --> I["Quyết định phương án xử lý"]
    G --> J["Lưu bằng chứng và rà soát"]
    I --> J
    J --> K["Xác nhận mức rủi ro"]
    K --> A
~~~

Nếu ngưỡng liên quan đến nghĩa vụ bắt buộc, tổ chức cần thực hiện yêu cầu đó theo đúng thời hạn. Không được trì hoãn chỉ vì đang chờ cuộc họp hoặc chờ điều chỉnh chỉ báo.

## 11. Phân biệt vượt ngưỡng với chấp nhận rủi ro

Việc một chỉ báo vượt ngưỡng không tự động có nghĩa rủi ro đã được chấp nhận. Vượt ngưỡng là tín hiệu cần hành động. Chấp nhận rủi ro là quyết định có chủ đích của người có thẩm quyền sau khi xem xét tác động và lựa chọn.

Khi vượt ngưỡng, cần:

- Xác minh mức vượt và dữ liệu.
- Xác định nguyên nhân và tác động.
- Đánh giá các phương án xử lý.
- Xác định có cần hành động khẩn cấp hay không.
- Trình đúng cấp có thẩm quyền.
- Ghi rõ quyết định, điều kiện, thời hạn và ngày rà soát.

Nếu tổ chức quyết định chấp nhận rủi ro trong phạm vi cho phép, hồ sơ cần nêu lý do, mức rủi ro còn lại, biện pháp bù đắp, người phê duyệt và thời hạn. Nếu rủi ro vượt năng lực chịu đựng hoặc vi phạm nghĩa vụ bắt buộc, không thể hợp thức hóa chỉ bằng một phê duyệt nội bộ.

## 12. Hiệu chỉnh ngưỡng và tránh cảnh báo sai

Ngưỡng quá thấp có thể tạo nhiều cảnh báo không cần thiết, làm nhóm vận hành mệt mỏi và bỏ qua cảnh báo quan trọng. Ngưỡng quá cao có thể khiến tổ chức phát hiện muộn hoặc chỉ hành động sau khi rủi ro đã vượt giới hạn.

Để hiệu chỉnh:

- Xem dữ liệu lịch sử và phân bố thông thường của chỉ báo.
- Phân tích các sự cố đã xảy ra và dấu hiệu xuất hiện trước sự cố.
- Xem xét mức độ trọng yếu và khác biệt giữa các nhóm tài sản.
- Đánh giá khả năng phản ứng trong thời gian cảnh báo.
- Thử nghiệm ngưỡng trên dữ liệu quá khứ hoặc môi trường thử nghiệm.
- Theo dõi số cảnh báo sai, cảnh báo bị bỏ lỡ và thời gian xử lý.
- Tham vấn người vận hành để xác định tính khả thi.
- Ghi lại căn cứ, người phê duyệt và ngày rà soát.

Không nên điều chỉnh ngưỡng chỉ để làm dashboard chuyển từ đỏ sang xanh. Nếu chỉ báo liên tục vượt giới hạn, tổ chức cần xem xét nguyên nhân thực tế, hiệu lực kiểm soát, nguồn lực hoặc tính phù hợp của mục tiêu. Điều chỉnh ngưỡng phải dựa trên thay đổi có căn cứ và đúng thẩm quyền, không dùng để che giấu rủi ro.

## 13. Bằng chứng cần lưu khi đặt và theo dõi ngưỡng

Để hỗ trợ quản trị và kiểm toán, tổ chức cần lưu được cả căn cứ thiết lập ngưỡng và bằng chứng vận hành.

| Hoạt động | Bằng chứng | Điều cần xác minh |
|---|---|---|
| Diễn giải khẩu vị | Tuyên bố khẩu vị, chính sách và nguyên tắc rủi ro | Ngưỡng có liên kết với định hướng được phê duyệt không? |
| Thiết kế ngưỡng | Phương pháp, công thức, dữ liệu lịch sử và giả định | Căn cứ có hợp lý và có thể kiểm tra không? |
| Phê duyệt | Biên bản, quyết định, ma trận ủy quyền | Người phê duyệt có đúng thẩm quyền không? |
| Đo lường | Nguồn dữ liệu, báo cáo KRI, lịch chạy và kết quả xác minh | Số liệu có đầy đủ, chính xác và đúng kỳ không? |
| Cảnh báo | Nhật ký cảnh báo, thời điểm phát hiện và người nhận | Cảnh báo có được chuyển đến đúng người không? |
| Xử lý vượt ngưỡng | Hồ sơ đánh giá, kế hoạch khắc phục, quyết định và thời hạn | Hành động có tương xứng và được nâng cấp đúng lúc không? |
| Chấp nhận rủi ro | Hồ sơ risk acceptance, biện pháp bù đắp và ngày rà soát | Rủi ro còn lại có được chấp nhận đúng cấp và trong thời hạn không? |
| Rà soát ngưỡng | Biên bản đánh giá, lịch sử thay đổi và lý do | Ngưỡng có được cập nhật dựa trên bằng chứng không? |

Bằng chứng nên có người tạo, người xác nhận, thời điểm, phạm vi, phiên bản và nguồn dữ liệu. Nếu chỉ lưu ảnh dashboard mà không lưu công thức, nguồn dữ liệu và lịch sử, tổ chức khó tái dựng cách tính và lý do hành động.

## 14. Ví dụ thực tế: đặt ngưỡng cho quyền truy cập đặc quyền

Một doanh nghiệp có nhiều hệ thống trọng yếu và tài khoản quản trị được sử dụng bởi nhóm vận hành. Rà soát cho thấy một số tài khoản đặc quyền chưa được xác nhận chủ sở hữu và có tài khoản chưa được kiểm tra trong kỳ.

**Xác định mục tiêu**

Tổ chức muốn bảo đảm mọi tài khoản đặc quyền trên hệ thống trọng yếu có chủ sở hữu, được phê duyệt, dùng xác thực phù hợp và được rà soát đúng chu kỳ.

**Chọn chỉ báo**

KRI được chọn là tỷ lệ tài khoản đặc quyền quá hạn rà soát:

```text
Tỷ lệ tài khoản quá hạn rà soát
= Số tài khoản đặc quyền quá hạn rà soát
  / Tổng số tài khoản đặc quyền thuộc phạm vi
  x 100%
```

**Đặt ngưỡng minh họa**

- Mức xanh: không có tài khoản trọng yếu quá hạn; các tài khoản khác vẫn trong thời hạn.
- Mức vàng: có tài khoản sắp đến hạn hoặc tỷ lệ quá hạn bắt đầu tăng, cần chủ sở hữu lập kế hoạch xử lý.
- Mức đỏ: có tài khoản trên hệ thống trọng yếu quá hạn vượt giới hạn nội bộ; cần rà soát ngay, thu hồi quyền không cần thiết và nâng cấp risk owner.

Các ngưỡng cụ thể phải được xác định từ khẩu vị, quy mô, chu kỳ rà soát và mức độ rủi ro của tổ chức. Không nên chỉ dựa vào tỷ lệ tổng thể; một tài khoản đặc quyền có quyền truy cập dữ liệu rất nhạy cảm có thể cần xử lý ngay dù tỷ lệ chung thấp.

**Phân công trách nhiệm**

- Chủ sở hữu hệ thống xác nhận danh sách tài khoản và phạm vi quyền.
- Chủ sở hữu kiểm soát theo dõi lịch rà soát và bằng chứng xác nhận.
- Nhóm IAM cung cấp dữ liệu và thực hiện thu hồi hoặc điều chỉnh quyền.
- Risk owner đánh giá rủi ro còn lại và theo dõi hành động.
- Cấp quản lý được ủy quyền quyết định ngoại lệ nếu có căn cứ hợp lệ.

**Xử lý khi vượt ngưỡng**

Khi phát hiện tài khoản quá hạn, nhóm IAM xác minh dữ liệu và chủ sở hữu. Quyền không còn cần thiết được thu hồi theo quy trình. Nếu chưa thể thu hồi vì phụ thuộc vận hành, phải áp dụng biện pháp bù đắp, ghi rõ thời hạn và trình cấp có thẩm quyền. Hồ sơ lưu danh sách tài khoản, phê duyệt, kết quả rà soát, hành động và ngày hoàn tất.

Ví dụ này cho thấy một KRI cần kết hợp số liệu tổng hợp với thông tin về tài sản và mức quyền cụ thể. Một tỷ lệ nhỏ không có nghĩa rủi ro thấp nếu tài khoản bị ảnh hưởng có quyền đặc biệt lớn.

## 15. Chỉ số đánh giá chất lượng quản trị ngưỡng

Ngoài các KRI phản ánh rủi ro, tổ chức có thể theo dõi chất lượng của chính cơ chế ngưỡng:

- Tỷ lệ KRI có định nghĩa, công thức, nguồn dữ liệu và chủ sở hữu được phê duyệt.
- Tỷ lệ chỉ báo được đo đúng chu kỳ.
- Tỷ lệ cảnh báo được xác minh trong thời hạn.
- Thời gian trung bình từ lúc vượt ngưỡng đến khi có hành động.
- Tỷ lệ hành động khắc phục hoàn thành đúng hạn.
- Số lần vượt giới hạn lặp lại cùng nguyên nhân.
- Tỷ lệ ngưỡng được rà soát đúng chu kỳ.
- Số ngoại lệ hoặc quyết định chấp nhận rủi ro hết hạn chưa được xem xét.
- Tỷ lệ cảnh báo sai và số sự kiện bị bỏ lỡ khi đánh giá lại.

Cần xem xét các chỉ số này cùng với tác động thực tế. Một tổ chức có ít cảnh báo có thể do rủi ro thấp, nhưng cũng có thể do nguồn dữ liệu không đầy đủ hoặc ngưỡng được đặt quá cao.

## 16. Những sai lầm thường gặp khi đặt ngưỡng

- **Dùng một ngưỡng cho mọi tài sản:** bỏ qua khác biệt về trọng yếu, dữ liệu và phụ thuộc.
- **Nhầm appetite với limit:** tuyên bố khẩu vị cấp tổ chức không tự động trở thành giới hạn vận hành.
- **Chỉ có ngưỡng đỏ:** thiếu cảnh báo sớm và không còn thời gian hành động.
- **Không gắn ngưỡng với hành động:** chỉ số vượt mức nhưng không ai chịu trách nhiệm xử lý.
- **Dùng số liệu không đáng tin cậy:** công thức, mẫu số hoặc nguồn dữ liệu không rõ làm kết quả sai lệch.
- **Chỉ dùng điểm trung bình:** một vi phạm nghiêm trọng bị che bởi các chỉ báo khác đang tốt.
- **Đặt ngưỡng theo cảm tính:** không dựa trên dữ liệu, BIA, nghĩa vụ hoặc năng lực kiểm soát.
- **Điều chỉnh ngưỡng để làm đẹp báo cáo:** che giấu xu hướng rủi ro thay vì xử lý nguyên nhân.
- **Không phân cấp thẩm quyền:** người theo dõi chỉ báo không biết khi nào phải trình cấp cao hơn.
- **Không rà soát khi bối cảnh thay đổi:** ngưỡng cũ không còn phản ánh mục tiêu và mức phơi nhiễm hiện tại.
- **Coi vượt ngưỡng là đã được chấp nhận:** không có quyết định risk acceptance hợp lệ và không theo dõi rủi ro còn lại.

## 17. Tự kiểm tra trước khi ban hành ngưỡng

Khi xây dựng hoặc rà soát ngưỡng rủi ro, hãy kiểm tra:

1. Ngưỡng có liên kết với mục tiêu, tài sản, dịch vụ hoặc nghĩa vụ cụ thể không?
2. Định nghĩa risk capacity, appetite, tolerance, limit và threshold có rõ trong tài liệu không?
3. Mức cảnh báo có đủ sớm để tổ chức hành động trước khi vượt giới hạn không?
4. Chỉ báo có công thức, nguồn dữ liệu, kỳ đo và chủ sở hữu không?
5. Ngưỡng có phân biệt theo mức độ trọng yếu và loại rủi ro không?
6. Có điều kiện cứng cho nghĩa vụ pháp lý, hợp đồng hoặc an toàn không?
7. Mỗi mức ngưỡng có hành động, người nhận báo cáo và thời hạn cụ thể không?
8. Ma trận thẩm quyền có nêu ai được chấp nhận rủi ro và ai phải nâng cấp không?
9. Ngưỡng đã được thử nghiệm và hiệu chỉnh bằng dữ liệu hoặc tình huống chưa?
10. Có bằng chứng phê duyệt, đo lường, xử lý vượt ngưỡng và rà soát định kỳ không?

Đặt ngưỡng rủi ro giúp khẩu vị rủi ro trở thành giới hạn vận hành có thể theo dõi và hành động. Khi ngưỡng được gắn với mục tiêu, tài sản, chỉ báo, thẩm quyền và bằng chứng, tổ chức có thể phát hiện sớm xu hướng bất lợi, xử lý vượt giới hạn đúng cấp và giải thích rõ cách mình kiểm soát rủi ro còn lại.
