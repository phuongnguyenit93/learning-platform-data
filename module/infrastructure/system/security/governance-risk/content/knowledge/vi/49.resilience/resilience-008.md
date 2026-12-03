# Đánh giá sau gián đoạn

## Mở đầu: khôi phục dịch vụ chưa phải là kết thúc sự cố

Một nền tảng giao dịch trực tuyến bị gián đoạn sau khi thay đổi cấu hình làm hệ thống xác thực không thể xử lý yêu cầu đăng nhập. Đội vận hành quay lại cấu hình trước đó và dịch vụ hoạt động trở lại. Tuy nhiên, tổ chức vẫn cần trả lời nhiều câu hỏi: vì sao thay đổi được triển khai mà không phát hiện rủi ro, cảnh báo nào đã xuất hiện, thời gian gián đoạn có vượt mục tiêu phục hồi không, dữ liệu giao dịch có bị mất hoặc xử lý trùng không, thông tin đến khách hàng có kịp thời không và biện pháp khắc phục có ngăn sự cố tương tự tái diễn không?

**Đánh giá sau gián đoạn (post-disruption review)** là quá trình có cấu trúc nhằm xem xét một sự kiện làm suy giảm hoặc gián đoạn hoạt động, hệ thống hay dịch vụ để hiểu điều gì đã xảy ra, tác động ra sao, tổ chức đã phát hiện và ứng phó thế nào, việc khôi phục có đạt mục tiêu không và cần cải thiện điều gì. Quá trình này có thể được gọi là post-incident review, post-event review, after-action review hoặc lessons-learned review tùy loại sự kiện và cách tổ chức đặt tên.

Trong module **SECURITY_GOVERNANCE_RISK**, đánh giá sau gián đoạn giúp kiểm tra khả năng chống chịu của tổ chức qua bằng chứng thực tế. Kết quả được dùng để cập nhật risk register, cải thiện kế hoạch liên tục kinh doanh và khôi phục thảm họa, điều chỉnh kiểm soát, xử lý điểm yếu, xem xét nhà cung cấp và xác nhận các quyết định quản trị rủi ro. Đánh giá cần xem cả tác động đến khách hàng, nhân viên, dữ liệu, nghĩa vụ và các quy trình phụ thuộc.

Mục đích của review là học hỏi và cải thiện khả năng chống chịu. Việc quy trách nhiệm cá nhân một cách vội vàng thường làm giảm khả năng chia sẻ thông tin và che khuất những điều kiện trong quy trình, công nghệ hoặc quản trị đã góp phần tạo ra sự kiện. Tổ chức vẫn phải xử lý hành vi cố ý hoặc vi phạm trách nhiệm theo quy định phù hợp, nhưng phân tích sự cố cần dựa trên dữ kiện, công bằng và tập trung vào các nguyên nhân có thể kiểm soát.

## 1. Đánh giá sau gián đoạn là gì?

Đánh giá sau gián đoạn là hoạt động xem xét sau khi một sự kiện đã làm hoạt động bị gián đoạn, suy giảm, mất khả năng cung cấp hoặc phải chuyển sang phương án dự phòng. Review tìm hiểu cả diễn biến của sự kiện và khả năng của tổ chức trong việc duy trì hoặc khôi phục hoạt động.

Sự kiện cần đánh giá có thể gồm:

- Dịch vụ số hoặc hệ thống trọng yếu ngừng hoạt động.
- Tấn công mạng, mã độc, chiếm đoạt tài khoản hoặc sự cố bảo mật.
- Mất kết nối mạng, điện, trung tâm dữ liệu hoặc hạ tầng đám mây.
- Lỗi phần mềm, thay đổi cấu hình hoặc triển khai không thành công.
- Hỏng thiết bị, hư hại cơ sở hoặc sự cố môi trường.
- Nhà cung cấp ngừng dịch vụ hoặc không đáp ứng nghĩa vụ.
- Dữ liệu bị hỏng, sai lệch, mất hoặc không thể truy cập.
- Thiếu nhân sự, lỗi quy trình hoặc sự kiện làm gián đoạn hoạt động nghiệp vụ.
- Sự kiện ảnh hưởng đến an toàn con người hoặc khả năng tiếp cận địa điểm làm việc.

Review có thể được tổ chức sau một sự cố thực tế, một lần kích hoạt kế hoạch liên tục kinh doanh, một bài diễn tập, một lần chuyển đổi sang hệ thống dự phòng hoặc một sự kiện suýt gây gián đoạn (near miss). Sự kiện không gây thiệt hại lớn vẫn có thể cung cấp thông tin quan trọng về điểm yếu tiềm ẩn.

### 1.1. Phân biệt các loại đánh giá

| Hoạt động | Trọng tâm | Thời điểm điển hình |
| --- | --- | --- |
| Incident review | Phát hiện, phân loại, điều tra, ứng phó và xử lý sự cố cụ thể | Sau khi sự cố được khống chế hoặc theo mốc điều tra |
| Post-disruption review | Tác động đến hoạt động, khả năng duy trì và khôi phục dịch vụ | Sau khi hoạt động đã ổn định |
| Business continuity review | Khả năng duy trì quy trình trọng yếu và hiệu lực phương án liên tục | Sau lần kích hoạt hoặc diễn tập BCP |
| Disaster recovery review | Khả năng khôi phục hệ thống, dữ liệu và hạ tầng | Sau lần kích hoạt hoặc diễn tập DR |
| After-action review (AAR) | Mục tiêu, kế hoạch, điều đã xảy ra, lý do và cải thiện | Sau sự kiện, hoạt động hoặc bài tập |
| Root cause analysis (RCA) | Nguyên nhân và điều kiện góp phần tạo ra vấn đề | Trong hoặc sau điều tra |
| Lessons-learned review | Bài học có thể chuyển thành thay đổi thực tế | Sau khi có đủ thông tin về sự kiện |

Các hoạt động có thể được kết hợp trong một quy trình. Tuy nhiên, cần xác định rõ câu hỏi review để không chỉ phân tích nguyên nhân kỹ thuật mà bỏ qua tác động nghiệp vụ, truyền thông, nhà cung cấp và quyết định quản trị.

### 1.2. Review khác với báo cáo sự cố

Báo cáo sự cố thường ghi nhận sự kiện, mức độ, thời gian, hệ thống bị ảnh hưởng, hành động ứng phó và trạng thái. Đánh giá sau gián đoạn đi sâu hơn: xem xét chất lượng quyết định, hiệu lực kiểm soát, sự phối hợp, mức đạt mục tiêu phục hồi, nguyên nhân và các thay đổi cần thực hiện.

Một báo cáo ghi “dịch vụ gián đoạn 45 phút, đã khôi phục” chưa giải thích vì sao sự kiện kéo dài 45 phút, liệu có vượt RTO, dữ liệu có bị ảnh hưởng hay không và tổ chức cần thay đổi gì.

## 2. Mục tiêu của đánh giá sau gián đoạn

**Hiểu tác động thực tế.** Xác định dịch vụ, quy trình, khách hàng, dữ liệu và nghĩa vụ bị ảnh hưởng trong phạm vi và thời gian nào.

**Đánh giá khả năng phát hiện và ứng phó.** Xem cảnh báo có được nhận biết, phân loại, chuyển cấp và xử lý đúng lúc không.

**Đánh giá khả năng duy trì và khôi phục.** So sánh kết quả thực tế với BIA, RTO, RPO, MTPD/MAO và các mục tiêu đã phê duyệt.

**Xác định nguyên nhân và điều kiện góp phần.** Tìm hiểu các yếu tố kỹ thuật, quy trình, con người, nhà cung cấp và quản trị.

**Kiểm tra hiệu lực kiểm soát.** Xác định kiểm soát nào hoạt động, thất bại, bị bỏ qua hoặc không bao phủ kịch bản.

**Chuyển bài học thành hành động.** Đặt owner, thời hạn, ưu tiên, bằng chứng và tiêu chí xác minh.

**Cải thiện quyết định quản trị rủi ro.** Cập nhật risk register, risk appetite, phương án xử lý và mức residual risk khi có cơ sở.

**Tăng khả năng chống chịu.** Giảm thời gian gián đoạn, giới hạn hậu quả và cải thiện khả năng thích ứng với sự kiện tương tự.

Review không chỉ nhằm chứng minh tổ chức đã tuân theo quy trình. Một quy trình có thể được thực hiện đầy đủ nhưng vẫn không hiệu quả; ngược lại, đội ngũ có thể khôi phục nhanh nhờ ứng biến dù kế hoạch chính thức có thiếu sót. Cả hai trường hợp đều cần được phân tích để xác định điều gì nên duy trì và điều gì cần cải thiện.

## 3. Khi nào cần thực hiện review?

Tổ chức nên xác định tiêu chí kích hoạt trước khi sự kiện xảy ra. Nếu chỉ review các sự cố gây thiệt hại lớn, tổ chức có thể bỏ qua nhiều dấu hiệu cảnh báo.

### 3.1. Các trigger phổ biến

- Sự cố đạt ngưỡng nghiêm trọng theo phân loại nội bộ.
- Dịch vụ trọng yếu bị gián đoạn hoặc suy giảm vượt ngưỡng.
- RTO, RPO hoặc MTPD/MAO không đạt.
- Kích hoạt BCP, DRP hoặc phương án vận hành thay thế.
- Dữ liệu bị mất, hỏng, sai lệch hoặc phải khôi phục.
- Có ảnh hưởng đến khách hàng, quyền riêng tư hoặc nghĩa vụ báo cáo.
- Nhà cung cấp trọng yếu không đáp ứng SLA hoặc kế hoạch liên tục.
- Sự cố lặp lại hoặc có nhiều sự kiện tương tự.
- Near miss cho thấy một điểm yếu có thể dẫn đến gián đoạn lớn.
- Bài diễn tập cho thấy kế hoạch, nhân sự hoặc công nghệ không đáp ứng.
- Lãnh đạo, khách hàng hoặc cơ quan có thẩm quyền yêu cầu đánh giá.

### 3.2. Mức độ và phạm vi review

Không phải sự kiện nào cũng cần một cuộc đánh giá dài. Có thể phân tầng:

| Mức | Ví dụ | Cách review |
| --- | --- | --- |
| Nhẹ | Sự cố giới hạn, không ảnh hưởng quy trình trọng yếu | Review ngắn, ghi nguyên nhân và hành động |
| Trung bình | Một dịch vụ bị suy giảm, có ảnh hưởng người dùng hoặc cần phương án dự phòng | Review liên chức năng, phân tích timeline và kiểm soát |
| Cao | Nhiều quy trình hoặc khách hàng bị ảnh hưởng, có thể vượt mục tiêu phục hồi | Review chính thức, có lãnh đạo bảo trợ và theo dõi hành động |
| Nghiêm trọng | Ảnh hưởng rộng, nghĩa vụ hoặc an toàn bị đe dọa, cần kích hoạt khủng hoảng | Review độc lập hoặc chuyên sâu, có báo cáo cấp quản trị |

Ngưỡng cụ thể phải được xác định theo mức độ quan trọng của dịch vụ, khẩu vị rủi ro, nghĩa vụ và mô hình hoạt động của tổ chức.

### 3.3. Review sau diễn tập và near miss

Diễn tập và near miss có thể cho thấy kế hoạch không khả thi trước khi tổ chức phải dùng đến trong tình huống thật. Cần ghi nhận:

- Mục tiêu và kịch bản đã đặt ra.
- Các giả định và giới hạn của bài tập.
- Điều đội ngũ đã làm so với kế hoạch.
- Quyết định nào bị chậm hoặc thiếu thông tin.
- Năng lực và công cụ nào chưa sẵn sàng.
- Thay đổi nào cần hoàn tất trước lần diễn tập tiếp theo.

Kết quả diễn tập không chứng minh chắc chắn tổ chức sẽ xử lý thành công sự cố thật. Cần nêu rõ khác biệt giữa môi trường thử nghiệm và vận hành.

## 4. Chuẩn bị đánh giá sau gián đoạn

Review cần có người điều phối, phạm vi, nguồn thông tin và quy tắc xử lý bằng chứng. Chuẩn bị tốt giúp giảm tranh luận dựa trên trí nhớ hoặc nhận định chưa kiểm chứng.

### 4.1. Chọn người điều phối

Người điều phối có thể thuộc resilience, business continuity, GRC, quản lý sự cố hoặc một chức năng độc lập phù hợp. Với sự kiện nghiêm trọng hoặc có khả năng xung đột lợi ích, nên cân nhắc người đánh giá không trực tiếp chịu trách nhiệm cho quyết định đang được xem xét.

Người điều phối cần:

- Xác định mục tiêu và câu hỏi review.
- Lập danh sách bên tham gia.
- Thu thập hồ sơ và bảo toàn dữ liệu liên quan.
- Điều hành phỏng vấn và phiên review.
- Phân biệt dữ kiện, giả định và ý kiến.
- Theo dõi kết quả và hành động.
- Báo cáo vấn đề cần quyết định hoặc chuyển cấp.

### 4.2. Xác định phạm vi

Phạm vi cần nêu:

- Sự kiện và khoảng thời gian.
- Dịch vụ, hệ thống, địa điểm và quy trình.
- Nhóm khách hàng, nhân viên hoặc đối tác bị ảnh hưởng.
- Nhà cung cấp và phụ thuộc liên quan.
- Các mục tiêu phục hồi cần đánh giá.
- Các giai đoạn cần xem xét: chuẩn bị, phát hiện, ứng phó, duy trì, khôi phục và hậu kiểm.
- Nội dung loại trừ và lý do.

Không nên mở rộng phạm vi vô hạn. Nếu phát hiện vấn đề ngoài phạm vi, ghi nhận và chuyển thành review hoặc hành động riêng.

### 4.3. Xác định câu hỏi review

Một số câu hỏi:

- Điều gì đã xảy ra và thời điểm nào?
- Dịch vụ hoặc quy trình nào bị ảnh hưởng?
- Tổ chức phát hiện sự kiện bằng cách nào?
- Quyết định nào được đưa ra và dựa trên thông tin nào?
- Kế hoạch nào được kích hoạt?
- Thời gian khôi phục thực tế so với mục tiêu ra sao?
- Dữ liệu có bị mất, sai lệch hoặc xử lý trùng không?
- Khách hàng và bên liên quan được thông tin thế nào?
- Nhà cung cấp đã thực hiện trách nhiệm ra sao?
- Điều gì hoạt động tốt, điều gì không?
- Nguyên nhân và điều kiện góp phần là gì?
- Cần thay đổi gì, ai chịu trách nhiệm và bằng chứng nào xác nhận?

### 4.4. Lập kế hoạch và bảo vệ bằng chứng

Xác định nguồn log, ticket, email, cảnh báo, lịch thay đổi, cuộc gọi, báo cáo trạng thái, dữ liệu hiệu năng, bản ghi sao lưu và tài liệu liên quan. Cần lưu bản gốc hoặc bản trích xuất có kiểm soát, thời điểm, nguồn, người thu thập và phương pháp.

Nếu sự kiện liên quan điều tra bảo mật, tranh chấp hoặc nghĩa vụ pháp lý, phải phối hợp với chức năng có thẩm quyền để bảo toàn bằng chứng và chuỗi lưu giữ. Không được làm thay đổi dữ liệu điều tra chỉ để phục vụ một báo cáo cải tiến.

## 5. Thu thập dữ liệu và dựng timeline

Timeline là cơ sở để tái dựng diễn biến và kiểm tra các quyết định. Nó giúp phân biệt thời điểm sự kiện thực sự xảy ra, thời điểm được phát hiện, thời điểm được báo cáo và thời điểm dịch vụ được khôi phục.

### 5.1. Các mốc thời gian cần thu thập

- Thời điểm bắt đầu sự kiện hoặc dấu hiệu đầu tiên.
- Thời điểm hệ thống hoặc người dùng phát hiện.
- Thời điểm xác nhận sự kiện.
- Thời điểm phân loại mức độ.
- Thời điểm chuyển cấp và kích hoạt đội ứng phó.
- Thời điểm quyết định kích hoạt BCP/DRP.
- Thời điểm áp dụng biện pháp khống chế.
- Thời điểm bắt đầu khôi phục.
- Thời điểm dịch vụ hoạt động trở lại.
- Thời điểm xác nhận dữ liệu và chức năng ổn định.
- Thời điểm đóng sự cố hoặc chuyển sang theo dõi.
- Thời điểm thông báo cho khách hàng, lãnh đạo hoặc cơ quan liên quan.

### 5.2. Chuẩn hóa thời gian

Các hệ thống có thể dùng múi giờ, đồng hồ và độ chính xác khác nhau. Khi dựng timeline:

- Ghi rõ múi giờ hoặc chuẩn thời gian.
- Kiểm tra độ lệch đồng hồ của nguồn.
- Phân biệt timestamp hệ thống với thời điểm người dùng ghi nhận.
- Ghi rõ thời gian ước lượng nếu không có dữ liệu chính xác.
- Không tự tạo mốc chỉ để lấp khoảng trống.
- Lưu nguồn hỗ trợ cho từng mốc quan trọng.

### 5.3. Mẫu timeline

| Thời điểm | Sự kiện | Nguồn | Quyết định/hành động | Người hoặc nhóm |
| --- | --- | --- | --- | --- |
| 09:12 | Tỷ lệ đăng nhập thất bại tăng | Dashboard giám sát | Cảnh báo được tạo | Monitoring |
| 09:18 | Service desk nhận phản ánh | Ticket | Chuyển nhóm vận hành | Service desk |
| 09:27 | Xác nhận lỗi liên quan cấu hình xác thực | Log và kiểm tra kỹ thuật | Mở incident mức cao | Incident lead |
| 09:35 | Quyết định rollback | Change record | Thực hiện quay lại phiên bản trước | Operations |
| 09:52 | Tỷ lệ đăng nhập phục hồi | Monitoring | Tiếp tục theo dõi | Operations |
| 10:20 | Xác nhận chức năng ổn định | Kiểm thử nghiệp vụ | Chuyển sang hậu kiểm | Business owner |

Các mốc trên chỉ minh họa cách trình bày. Trong review thực tế, cần dùng thời gian và nguồn dữ liệu của sự kiện.

### 5.4. Phân biệt thời gian kỹ thuật và thời gian nghiệp vụ

Hệ thống có thể báo đã hoạt động trở lại, nhưng người dùng vẫn không thể hoàn tất giao dịch do dữ liệu chờ xử lý hoặc một dịch vụ phụ thuộc chưa phục hồi. Cần xác định:

- Thời điểm hạ tầng sẵn sàng.
- Thời điểm chức năng kỹ thuật hoạt động.
- Thời điểm quy trình nghiệp vụ hoạt động bình thường.
- Thời điểm tồn đọng được xử lý.
- Thời điểm khách hàng thực sự nhận lại dịch vụ.

Đánh giá chỉ dựa trên thời điểm máy chủ hoạt động có thể đánh giá thấp thời gian gián đoạn thực tế.

## 6. Đánh giá tác động và phạm vi ảnh hưởng

Review cần lượng hóa và mô tả tác động theo các khía cạnh phù hợp. Không nên chỉ dùng số phút gián đoạn hoặc chi phí trực tiếp.

### 6.1. Tác động đến dịch vụ và hoạt động

- Quy trình nào ngừng hoặc hoạt động ở mức suy giảm?
- Số đơn vị, địa điểm và người dùng bị ảnh hưởng?
- Khối lượng công việc tồn đọng là bao nhiêu?
- Có phải chuyển sang xử lý thủ công không?
- Có ảnh hưởng đến quy trình phụ thuộc hoặc dịch vụ liên kết không?
- Khi khôi phục, có cần xử lý lại giao dịch hoặc đối soát không?

### 6.2. Tác động đến khách hàng và các bên liên quan

- Số khách hàng bị ảnh hưởng và nhóm khách hàng trọng yếu.
- Mức độ ảnh hưởng đến khả năng sử dụng dịch vụ.
- Giao dịch bị chậm, thất bại hoặc xử lý trùng.
- Khiếu nại, yêu cầu hỗ trợ và bồi hoàn.
- Ảnh hưởng đến đối tác hoặc nhà cung cấp.
- Nhu cầu thông báo, hướng dẫn hoặc hỗ trợ bổ sung.

### 6.3. Tác động đến dữ liệu

- Dữ liệu có bị mất, hỏng, sai lệch hoặc không nhất quán?
- Có dữ liệu bị truy cập hoặc tiết lộ trái phép không?
- Có giao dịch cần tái xử lý hoặc đối soát?
- Bản sao lưu có đủ mới và toàn vẹn không?
- Dữ liệu khôi phục có đầy đủ quan hệ và metadata không?
- Có ảnh hưởng đến quyền riêng tư hoặc nghĩa vụ lưu giữ không?

### 6.4. Tác động tài chính, pháp lý và danh tiếng

- Chi phí xử lý, phục hồi, làm thêm giờ và thuê chuyên gia.
- Doanh thu mất đi hoặc giao dịch bị trì hoãn.
- Chi phí bồi hoàn, hỗ trợ và khắc phục cho khách hàng.
- Nghĩa vụ báo cáo hoặc thông báo theo luật và hợp đồng.
- Rủi ro tranh chấp, chế tài hoặc vi phạm SLA.
- Ảnh hưởng đến niềm tin và quan hệ với đối tác.

### 6.5. Tác động đến con người và an toàn

Với sự kiện tại cơ sở, nhà máy hoặc môi trường OT, cần xem xét an toàn con người, điều kiện làm việc, khả năng tiếp cận và tác động môi trường. Khôi phục hoạt động không được ưu tiên hơn an toàn của nhân viên, khách hàng hoặc cộng đồng.

### 6.6. Ghi nhận phạm vi và mức độ không chắc chắn

Nếu chưa thể xác định chính xác số người hoặc dữ liệu bị ảnh hưởng, cần ghi khoảng ước lượng, giả định và bước xác minh còn thiếu. Không nên trình bày con số ước tính như số liệu đã xác nhận.

## 7. Đánh giá mục tiêu phục hồi và khả năng chống chịu

Kết quả thực tế cần được so sánh với các mục tiêu đã xác định trong BIA, BCP, DRP, SLA và hồ sơ quản trị.

### 7.1. RTO — Recovery Time Objective

RTO là khoảng thời gian mục tiêu để khôi phục một hoạt động hoặc hệ thống sau gián đoạn, theo định nghĩa và phạm vi được tổ chức phê duyệt.

Review cần xác định:

- RTO được đặt cho dịch vụ, hệ thống hay quy trình nào?
- Đồng hồ RTO bắt đầu từ mốc nào theo phương pháp của tổ chức?
- Thời gian phục hồi thực tế được tính đến khi nào?
- Có phân biệt phục hồi kỹ thuật với phục hồi nghiệp vụ không?
- Có đạt RTO hay cần ngoại lệ?

### 7.2. RPO — Recovery Point Objective

RPO thể hiện mức mất dữ liệu tối đa theo thời gian mà tổ chức đặt mục tiêu chấp nhận sau sự cố. Review cần so sánh điểm dữ liệu gần nhất có thể khôi phục với mốc dữ liệu cần có, đồng thời xác minh tính toàn vẹn và khả năng sử dụng.

Khôi phục được một bản sao lưu không tự động chứng minh RPO đạt. Cần xác định dữ liệu thực tế bị mất hoặc phải tái tạo, và thời điểm dữ liệu nhất quán gần nhất.

### 7.3. MTPD/MAO — thời gian gián đoạn tối đa

Maximum Tolerable Period of Disruption (MTPD) hoặc Maximum Acceptable Outage (MAO) mô tả khoảng gián đoạn tối đa mà tổ chức có thể chịu trước khi hậu quả trở nên không thể chấp nhận theo đánh giá của mình. Thuật ngữ và cách dùng có thể khác nhau giữa các phương pháp.

Review cần xem thời gian gián đoạn thực tế có tiến gần hoặc vượt ngưỡng này không, và các biện pháp tạm thời có duy trì được hoạt động ở mức chấp nhận được không.

### 7.4. Ví dụ so sánh mục tiêu

| Chỉ tiêu | Mục tiêu đã phê duyệt | Kết quả thực tế | Đánh giá |
| --- | --- | --- | --- |
| RTO dịch vụ | 60 phút | 75 phút | Không đạt |
| RPO dữ liệu | 15 phút | 8 phút dữ liệu cần tái tạo | Đạt theo giả định dữ liệu đã xác minh |
| MTPD | 4 giờ | 75 phút gián đoạn dịch vụ | Chưa vượt, nhưng RTO vẫn không đạt |

Bảng là ví dụ. Cách tính RTO/RPO và tiêu chí xác nhận phải được thống nhất trước. Việc không vượt MTPD không có nghĩa mọi mục tiêu phục hồi khác đều đạt.

### 7.5. Đánh giá năng lực thực tế

Ngoài thời gian, cần xem:

- Năng lực xử lý khi tải tăng sau khôi phục.
- Tính toàn vẹn và nhất quán của dữ liệu.
- Khả năng vận hành thủ công hoặc phương án thay thế.
- Năng lực nhân sự và quyền truy cập khẩn cấp.
- Phụ thuộc vào nhà cung cấp và các dịch vụ khác.
- Khả năng duy trì dịch vụ trong thời gian dài.
- Khả năng chuyển về hoạt động bình thường an toàn.

## 8. Đánh giá phát hiện, ứng phó và truyền thông

Một tổ chức có thể có công nghệ tốt nhưng vẫn chịu gián đoạn kéo dài nếu không phát hiện kịp, không rõ người chỉ huy hoặc không truyền thông đúng lúc.

### 8.1. Phát hiện và xác nhận

- Cảnh báo có được tạo đúng lúc không?
- Nguồn giám sát có bao phủ dịch vụ và phụ thuộc không?
- Có cảnh báo giả hoặc cảnh báo bị bỏ qua không?
- Nhân viên có biết cách báo cáo sự kiện không?
- Thời gian xác nhận sự cố có phù hợp không?
- Có dấu hiệu trước sự kiện mà tổ chức chưa nhận ra không?

### 8.2. Phân loại và chuyển cấp

- Mức độ sự cố có phản ánh tác động thực tế không?
- Có tiêu chí rõ để kích hoạt đội ứng phó hoặc khủng hoảng không?
- Người ra quyết định có sẵn sàng và có thẩm quyền không?
- Thông tin được chuyển giữa SOC, IT, nghiệp vụ, GRC và lãnh đạo có đầy đủ không?
- Có điểm nghẽn hoặc bàn giao không rõ không?

### 8.3. Ứng phó và khống chế

- Hành động ban đầu có giảm tác động không?
- Có đánh giá rủi ro trước khi cô lập hoặc tắt hệ thống không?
- Có bảo toàn bằng chứng và dữ liệu điều tra không?
- Có tránh làm lan rộng sự cố hoặc gây thêm mất dữ liệu không?
- Có sử dụng đúng quy trình thay đổi khẩn cấp không?
- Có phương án thay thế để duy trì dịch vụ không?

### 8.4. Truyền thông nội bộ và bên ngoài

- Ai chịu trách nhiệm phê duyệt thông điệp?
- Nhân viên và khách hàng nhận được thông tin có thể hành động không?
- Thông điệp có nhất quán với dữ kiện đã xác minh không?
- Có thông báo cho nhà cung cấp, đối tác hoặc cơ quan có thẩm quyền theo yêu cầu không?
- Có cập nhật khi tình hình thay đổi không?
- Có lưu bản thông báo, thời điểm, đối tượng và kênh gửi không?

Thông báo cần chính xác và kịp thời theo nghĩa vụ áp dụng. Nếu chưa biết đầy đủ nguyên nhân, có thể thông báo tình trạng và hướng dẫn đã xác nhận, sau đó cập nhật khi có thông tin mới. Không nên suy đoán nguyên nhân hoặc cam kết thời gian phục hồi khi chưa có cơ sở.

## 9. Đánh giá phối hợp và vai trò

Gián đoạn thường vượt ranh giới một nhóm. Review cần xác định ai chịu trách nhiệm điều phối, ai quyết định và ai cung cấp thông tin.

### 9.1. Vai trò thường tham gia

- Incident commander hoặc người chỉ huy sự cố.
- Đội vận hành IT, cloud, network và ứng dụng.
- SOC và đội ứng phó an ninh mạng.
- Business continuity và disaster recovery.
- Chủ sở hữu quy trình nghiệp vụ.
- CISO, CIO và lãnh đạo liên quan.
- GRC, risk management, compliance và privacy.
- Truyền thông, chăm sóc khách hàng và pháp chế.
- Nhà cung cấp, đối tác và bên xử lý dữ liệu.

### 9.2. Câu hỏi đánh giá phối hợp

- Danh sách liên lạc và phương án thay thế có cập nhật không?
- Vai trò có rõ trước khi sự kiện xảy ra không?
- Quyền ra quyết định khẩn cấp có được hiểu không?
- Có nhiều nhóm thực hiện hành động xung đột không?
- Thông tin trạng thái có được cập nhật tại một nguồn thống nhất không?
- Nhà cung cấp có tham gia đúng trách nhiệm và thời gian không?
- Có bàn giao rõ giữa ứng phó, khôi phục và vận hành bình thường không?

### 9.3. RACI minh họa

| Hoạt động | Incident lead | IT/Operations | Business owner | GRC/Resilience | Executive |
| --- | --- | --- | --- | --- | --- |
| Phân loại và điều phối sự cố | A/R | C | C | C | I |
| Khôi phục kỹ thuật | C | A/R | C | I | I |
| Xác nhận quy trình nghiệp vụ | C | R | A | C | I |
| Đánh giá tác động và nghĩa vụ | C | C | R | A/R theo phạm vi | I |
| Quyết định khủng hoảng trọng yếu | R | C | C | C | A |
| Điều phối post-disruption review | C | C | C | A/R | I |
| Phê duyệt hành động cải tiến | C | R | R | C | A theo thẩm quyền |

R = Responsible (thực hiện), A = Accountable (chịu trách nhiệm cuối cùng), C = Consulted (được tham vấn), I = Informed (được thông báo). Ma trận thực tế cần phù hợp mô hình tổ chức và không thay thế quy trình chỉ huy sự cố đã được phê duyệt.

## 10. Phân tích nguyên nhân và yếu tố góp phần

Mục tiêu của phân tích nguyên nhân là hiểu vì sao sự kiện xảy ra và vì sao các lớp phòng ngừa, phát hiện, ứng phó hoặc phục hồi không ngăn được tác động như mong đợi.

### 10.1. Phân biệt nguyên nhân trực tiếp và nguyên nhân hệ thống

Ví dụ, một dịch vụ ngừng hoạt động sau khi cấu hình chứng thực được thay đổi:

- **Sự kiện trực tiếp:** dịch vụ không xác thực được yêu cầu đăng nhập.
- **Điều kiện góp phần:** cấu hình mới không tương thích với một thành phần phụ thuộc.
- **Khoảng trống kiểm soát:** kiểm thử trước triển khai không bao phủ luồng xác thực liên hệ thống.
- **Yếu tố quản trị:** quy trình thay đổi không yêu cầu xác nhận của owner dịch vụ phụ thuộc.
- **Yếu tố phát hiện:** cảnh báo được tạo nhưng không chuyển cấp ngay do ngưỡng chưa phù hợp.

Chỉ ghi “nhân viên cấu hình sai” không giải thích vì sao thay đổi có thể được triển khai, vì sao kiểm thử không phát hiện và vì sao tác động kéo dài.

### 10.2. Phương pháp 5 Whys

Đặt câu hỏi “vì sao” liên tiếp để đi sâu hơn biểu hiện:

1. Vì sao dịch vụ không đăng nhập được? Vì cấu hình chứng thực không tương thích.
2. Vì sao cấu hình không tương thích được đưa vào sản xuất? Vì kiểm thử không bao phủ thành phần phụ thuộc.
3. Vì sao thành phần phụ thuộc không được kiểm thử? Vì sơ đồ phụ thuộc không được cập nhật.
4. Vì sao sơ đồ không cập nhật? Vì quy trình thay đổi không yêu cầu xác nhận owner liên quan.
5. Vì sao quy trình thiếu yêu cầu đó? Vì trách nhiệm quản lý phụ thuộc chưa được xác định.

Kết quả chỉ là giả thuyết cho đến khi được kiểm tra bằng hồ sơ, phỏng vấn và dữ liệu. Không nhất thiết có đúng năm câu hỏi; dừng khi đã xác định được nguyên nhân có thể hành động và có bằng chứng.

### 10.3. Fishbone/Ishikawa

Có thể phân nhóm yếu tố:

- Con người và năng lực.
- Quy trình và tiêu chuẩn.
- Công nghệ và kiến trúc.
- Dữ liệu và giám sát.
- Nhà cung cấp và phụ thuộc.
- Môi trường và điều kiện bên ngoài.
- Quản trị, nguồn lực và quyết định.

### 10.4. Phân tích theo chuỗi sự kiện

Có thể xem xét:

- Sự kiện khởi phát.
- Lớp phòng ngừa có thể ngăn sự kiện.
- Lớp phát hiện có thể nhận biết sớm.
- Hành động khống chế có thể giới hạn tác động.
- Phương án duy trì có thể giữ hoạt động.
- Khả năng phục hồi có thể rút ngắn gián đoạn.

### 10.5. Tránh thiên kiến nhìn lại

Sau khi biết kết quả, con người dễ cho rằng dấu hiệu trước đó rất rõ và mọi người đáng lẽ phải biết. Review cần xem thông tin nào thực sự có sẵn tại từng thời điểm, người ra quyết định có quyền gì, mức áp lực và điều kiện vận hành ra sao. Cách tiếp cận này giúp đánh giá quyết định công bằng và xác định cải tiến phù hợp.

## 11. Đánh giá hiệu lực kiểm soát

Review cần xem kiểm soát hoạt động như thiết kế hay không, có bao phủ kịch bản và có tạo ra kết quả mong đợi không.

### 11.1. Kiểm soát phòng ngừa

Ví dụ:

- Phê duyệt thay đổi và kiểm thử trước triển khai.
- Phân tách môi trường và quyền quản trị.
- Kiến trúc dự phòng và loại bỏ điểm lỗi đơn.
- Quản lý cấu hình chuẩn.
- Kiểm soát thay đổi nhà cung cấp.

Câu hỏi: kiểm soát có ngăn được điều kiện khởi phát không? Nếu không, thiết kế, phạm vi hoặc việc thực hiện có thiếu sót gì?

### 11.2. Kiểm soát phát hiện

Ví dụ:

- Giám sát tính sẵn sàng và hiệu năng.
- Cảnh báo lỗi và bất thường.
- Đối chiếu dữ liệu sau phục hồi.
- Theo dõi SLA nhà cung cấp.
- Cảnh báo dung lượng hoặc lỗi sao lưu.

Câu hỏi: tổ chức có phát hiện sớm không? Cảnh báo có đến đúng người và có tiêu chí chuyển cấp không?

### 11.3. Kiểm soát ứng phó và phục hồi

Ví dụ:

- Incident response plan.
- Business continuity plan.
- Disaster recovery plan.
- Runbook và danh sách liên lạc.
- Backup/restore và failover.
- Quy trình vận hành thủ công.

Câu hỏi: kế hoạch có được kích hoạt đúng lúc, đủ nguồn lực, đúng trình tự và có thể thực hiện trong điều kiện thực tế không?

### 11.4. Kiểm soát quản trị và giám sát

Ví dụ:

- Báo cáo rủi ro và khả năng chống chịu.
- Rà soát BIA, RTO/RPO và phụ thuộc.
- Kiểm tra kết quả diễn tập.
- Theo dõi hành động khắc phục.
- Phê duyệt ngoại lệ và chấp nhận rủi ro.

Câu hỏi: lãnh đạo có nhận được thông tin cần thiết, quyết định có được ghi nhận và hành động có được theo dõi đến khi xác minh không?

### 11.5. Kiểm tra cả thiết kế và vận hành

Một kế hoạch DR có thể được viết tốt nhưng không có bản sao lưu đủ mới; một bản sao lưu có thể chạy thành công nhưng không thể khôi phục ứng dụng; một phương án failover có thể hoạt động nhưng không đồng bộ dữ liệu. Review cần kiểm tra bằng chứng thực tế và các phụ thuộc, không chỉ kiểm tra sự tồn tại của tài liệu.

## 12. Đánh giá khôi phục và chuyển về hoạt động bình thường

Khôi phục không kết thúc khi dịch vụ bật lại. Cần xác minh hoạt động ổn định, dữ liệu nhất quán, tồn đọng được xử lý và kiểm soát tạm thời được gỡ bỏ an toàn.

### 12.1. Xác nhận kỹ thuật

- Hệ thống và thành phần phụ thuộc hoạt động bình thường.
- Cấu hình đã được kiểm tra và ghi nhận.
- Giám sát, cảnh báo và logging hoạt động.
- Backup mới được thực hiện theo lịch.
- Tài khoản khẩn cấp hoặc quyền tạm thời được thu hồi.
- Lỗ hổng hoặc cấu hình phát sinh trong khôi phục được xử lý.

### 12.2. Xác nhận nghiệp vụ

- Người dùng có thể hoàn tất quy trình.
- Giao dịch tồn đọng được xử lý và đối soát.
- Dữ liệu chính xác, đầy đủ và nhất quán.
- Khách hàng nhận được hướng dẫn hoặc hỗ trợ cần thiết.
- Quy trình thủ công được kết thúc hoặc bàn giao.
- Các nhóm vận hành xác nhận dịch vụ ổn định.

### 12.3. Chuyển từ phương án dự phòng về hoạt động chính

Việc failback có thể tạo rủi ro mới. Cần xác định:

- Điều kiện được phép chuyển về.
- Ai phê duyệt và điều phối.
- Cách đồng bộ dữ liệu giữa các môi trường.
- Kế hoạch rollback nếu failback thất bại.
- Cách theo dõi sau chuyển đổi.
- Thời điểm kết thúc trạng thái khẩn cấp.

### 12.4. Gỡ bỏ kiểm soát tạm thời

Trong sự cố, tổ chức có thể cấp quyền khẩn cấp, mở kết nối tạm hoặc dùng quy trình thủ công. Sau khi ổn định, cần rà soát và thu hồi các quyền, cấu hình hoặc biện pháp tạm thời không còn cần thiết.

## 13. Đánh giá nhà cung cấp và phụ thuộc bên ngoài

Nhiều gián đoạn xảy ra ở một thành phần bên ngoài nhưng tác động lan sang dịch vụ của tổ chức. Review cần xem cả trách nhiệm của nhà cung cấp và khả năng tổ chức quản lý phụ thuộc.

### 13.1. Câu hỏi đánh giá

- Nhà cung cấp phát hiện và thông báo sự kiện khi nào?
- Thông tin được cung cấp có đủ để đánh giá tác động không?
- SLA và cam kết phục hồi có đạt không?
- Có phương án dự phòng hoặc nhà cung cấp thay thế không?
- Quyền truy cập hỗ trợ có được kiểm soát không?
- Có thể nhận log và bằng chứng điều tra không?
- Dữ liệu có được khôi phục đầy đủ không?
- Hợp đồng có quy định trách nhiệm và cơ chế chuyển cấp không?
- Tổ chức có kiểm tra định kỳ kế hoạch liên tục của nhà cung cấp không?

### 13.2. Phụ thuộc bậc hai và chuỗi cung ứng

Một nhà cung cấp có thể phụ thuộc nền tảng đám mây, trung tâm dữ liệu, mạng viễn thông hoặc subprocessor khác. Tổ chức cần xem các phụ thuộc quan trọng và liệu kế hoạch liên tục của nhà cung cấp có bao phủ chúng không.

### 13.3. Bằng chứng từ nhà cung cấp

Có thể yêu cầu báo cáo sự cố, timeline, phân tích nguyên nhân, kết quả khôi phục, thông tin phạm vi, biện pháp khắc phục và bằng chứng kiểm thử lại. Cần kiểm tra tính nhất quán với dữ liệu giám sát và tác động mà tổ chức tự quan sát.

## 14. Lessons learned và chuyển bài học thành hành động

Một review chỉ tạo giá trị khi kết quả được chuyển thành thay đổi cụ thể và được theo dõi.

### 14.1. Phân biệt bài học và hành động

**Bài học:** “Cảnh báo về lỗi xác thực chưa được chuyển cấp vì ngưỡng giám sát chỉ dựa trên tỷ lệ lỗi toàn hệ thống.”

**Hành động:** “Monitoring owner cập nhật cảnh báo theo từng luồng xác thực trọng yếu, kiểm thử cảnh báo trong môi trường thử nghiệm và xác minh việc chuyển cấp đến incident lead trước ngày đã phê duyệt.”

Bài học mô tả điều cần hiểu; hành động mô tả thay đổi có thể thực hiện và xác minh.

### 14.2. Xác định loại hành động

- Khắc phục nguyên nhân kỹ thuật.
- Cải thiện kiến trúc hoặc loại bỏ điểm lỗi đơn.
- Cập nhật BIA, BCP, DRP hoặc runbook.
- Cải thiện giám sát và cảnh báo.
- Làm rõ quyền quyết định và trách nhiệm.
- Bổ sung đào tạo hoặc diễn tập.
- Thay đổi hợp đồng hoặc giám sát nhà cung cấp.
- Cải thiện quản lý thay đổi, cấu hình và phát hành.
- Cập nhật risk appetite, risk register hoặc tiêu chí phân loại.

### 14.3. Ưu tiên hành động

Ưu tiên nên dựa trên:

- Mức độ rủi ro nếu không xử lý.
- Khả năng tái diễn.
- Phạm vi hệ thống và quy trình bị ảnh hưởng.
- Nghĩa vụ hoặc thời hạn bắt buộc.
- Mức phụ thuộc và tác động lan truyền.
- Thời gian và nguồn lực cần thiết.
- Khả năng giảm rủi ro tạm thời.

Không nên ưu tiên chỉ theo mức dễ thực hiện. Một thay đổi tài liệu nhanh có thể ít giảm rủi ro hơn một cải tiến kỹ thuật cần nhiều thời gian.

### 14.4. Tiêu chí hành động tốt

Mỗi hành động nên có:

- Mã action và liên kết với sự kiện/review.
- Mô tả vấn đề và nguyên nhân.
- Kết quả mong đợi.
- Owner có thẩm quyền và nguồn lực.
- Ngày đến hạn và mốc trung gian.
- Rủi ro trong thời gian chờ.
- Bằng chứng hoàn thành.
- Người xác minh và tiêu chí xác minh.
- Trạng thái, lịch sử gia hạn và quyết định đóng.

### 14.5. Kiểm tra hiệu lực sau khắc phục

Không đóng hành động chỉ vì tài liệu đã sửa hoặc ticket đã hoàn thành. Cần kiểm tra thay đổi đã được triển khai, hoạt động đúng và có thể duy trì. Với hành động về khả năng phục hồi, có thể cần diễn tập lại, kiểm thử restore, failover hoặc kiểm tra thời gian phục hồi.

## 15. Cập nhật hồ sơ rủi ro và kế hoạch resilience

Kết quả review có thể cho thấy đánh giá rủi ro trước đây chưa phản ánh đầy đủ khả năng xảy ra, tác động hoặc hiệu lực kiểm soát.

### 15.1. Cập nhật risk register

Xem xét:

- Kịch bản rủi ro có cần bổ sung hoặc sửa không?
- Inherent risk có thay đổi do điều kiện mới không?
- Kiểm soát hiện có có hoạt động như kỳ vọng không?
- Residual risk có cần điều chỉnh không?
- Có rủi ro liên quan đến nhà cung cấp hoặc dữ liệu không?
- Owner và thời hạn xử lý có rõ không?
- Có cần chấp nhận hoặc chuyển cấp rủi ro không?

Không nên tự động tăng hoặc giảm điểm rủi ro chỉ dựa trên việc đã xảy ra một sự kiện. Cần xem tần suất, tác động, phạm vi, kiểm soát và thông tin mới.

### 15.2. Cập nhật BIA

Review có thể cho thấy:

- Mức độ quan trọng của quy trình đã thay đổi.
- Phụ thuộc dữ liệu hoặc nhà cung cấp chưa được ghi nhận.
- Tác động tích lũy tăng nhanh hơn giả định.
- MTPD/MAO không còn phù hợp.
- Một quy trình thủ công không thể duy trì như dự kiến.

### 15.3. Cập nhật BCP và DRP

Cần xem lại:

- Trigger kích hoạt.
- Vai trò và danh sách liên lạc.
- Phương án vận hành thay thế.
- Thứ tự ưu tiên phục hồi.
- Runbook và quyền khẩn cấp.
- Backup, restore, failover và failback.
- Kênh liên lạc dự phòng.
- Phụ thuộc nhà cung cấp.
- Tiêu chí xác nhận khôi phục.

### 15.4. Cập nhật risk appetite và ngưỡng

Nếu tổ chức thường xuyên vượt ngưỡng gián đoạn hoặc không đạt mục tiêu phục hồi, cần xem xét liệu risk appetite, mục tiêu dịch vụ, ngân sách resilience và mức đầu tư kiểm soát có phù hợp không. Thay đổi khẩu vị rủi ro phải do cấp có thẩm quyền quyết định và không được dùng để hợp thức hóa việc bỏ qua nghĩa vụ bắt buộc.

## 16. Tổ chức phiên After-action Review

Phiên review cần có cấu trúc để các bên cùng xây dựng bức tranh sự kiện và thống nhất hành động.

### 16.1. Chuẩn bị trước phiên

- Gửi mục tiêu, phạm vi và chương trình.
- Chia sẻ timeline sơ bộ và các dữ kiện đã xác minh.
- Mời người có thông tin ở các giai đoạn khác nhau.
- Chuẩn bị câu hỏi, hồ sơ và danh sách quyết định.
- Thông báo quy tắc trao đổi công bằng và bảo mật.
- Xác định cách xử lý nội dung còn tranh luận.

### 16.2. Cấu trúc phiên review

1. Nhắc lại mục tiêu và phạm vi.
2. Xác nhận tác động và timeline.
3. Xem xét điều đã được chuẩn bị trước sự kiện.
4. Xem xét phát hiện, phân loại và chuyển cấp.
5. Xem xét ứng phó, duy trì và khôi phục.
6. Xem xét truyền thông và phối hợp.
7. Xác định điều đã hoạt động tốt.
8. Xác định khoảng trống và nguyên nhân.
9. Thống nhất bài học và hành động.
10. Xác định owner, hạn, bằng chứng và cơ chế báo cáo.

### 16.3. Câu hỏi giúp trao đổi công bằng

- Điều gì đã được kỳ vọng sẽ xảy ra?
- Điều gì thực sự xảy ra?
- Thông tin nào có sẵn tại thời điểm quyết định?
- Điều kiện nào giúp đội ngũ xử lý tốt?
- Điều gì làm phản ứng chậm hoặc khó khăn?
- Kế hoạch có giả định nào không đúng?
- Có dấu hiệu nào đã xuất hiện trước sự kiện?
- Thay đổi nhỏ nào có thể giảm đáng kể rủi ro?
- Cần hỗ trợ hoặc quyết định nào từ lãnh đạo?

### 16.4. Ghi nhận bất đồng

Nếu các nhóm có cách hiểu khác nhau, ghi rõ quan điểm, bằng chứng và vấn đề cần xác minh. Không ép thống nhất khi dữ kiện chưa đủ. Có thể giao một hành động điều tra bổ sung và xác định thời điểm xem xét lại.

## 17. Báo cáo kết quả review

Báo cáo cần đủ để lãnh đạo hiểu sự kiện, mức tác động, nguyên nhân, khả năng phục hồi và hành động cần quyết định.

### 17.1. Cấu trúc báo cáo

1. Tóm tắt điều hành.
2. Mục tiêu, phạm vi và phương pháp review.
3. Mô tả sự kiện và phân loại.
4. Timeline và nguồn bằng chứng.
5. Tác động đến dịch vụ, khách hàng, dữ liệu và nghĩa vụ.
6. So sánh RTO, RPO, MTPD/MAO và SLA.
7. Đánh giá phát hiện, ứng phó, truyền thông và khôi phục.
8. Phân tích nguyên nhân và yếu tố góp phần.
9. Kiểm soát hoạt động tốt và điểm yếu.
10. Bài học và khuyến nghị.
11. Kế hoạch hành động, owner, thời hạn và ưu tiên.
12. Rủi ro còn lại, giới hạn và quyết định cần thiết.

### 17.2. Phân biệt sự kiện, phân tích và kết luận

Báo cáo nên phân biệt:

- **Fact:** dữ kiện có nguồn xác minh.
- **Assumption:** giả định dùng trong phân tích.
- **Analysis:** diễn giải quan hệ giữa các dữ kiện.
- **Finding:** điểm yếu hoặc tiêu chí chưa đạt.
- **Conclusion:** kết luận trong phạm vi review.
- **Recommendation/action:** thay đổi được đề xuất hoặc thống nhất.

Phân biệt các lớp này giúp người đọc hiểu kết luận nào đã được chứng minh và nội dung nào còn cần xác minh.

### 17.3. Phân phối và bảo mật

Báo cáo có thể chứa kiến trúc, lỗ hổng, thông tin khách hàng hoặc chi tiết ứng phó. Cần phân loại, giới hạn người nhận, dùng kênh được phê duyệt và xác định phần nào có thể chia sẻ cho khách hàng hoặc bên ngoài.

## 18. Chỉ số đánh giá sau gián đoạn

Chỉ số cần được diễn giải trong bối cảnh. Không nên tối ưu một chỉ số riêng lẻ vì có thể tạo hành vi không mong muốn.

| Chỉ số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| Time to Detect (TTD) | Thời gian từ khi sự kiện bắt đầu đến khi được phát hiện | Cần xác định mốc bắt đầu và nguồn thời gian |
| Time to Acknowledge | Thời gian từ cảnh báo đến khi có người xác nhận | Không đồng nghĩa sự cố đã được hiểu |
| Time to Respond | Thời gian đến khi hành động ứng phó có ý nghĩa bắt đầu | Cần định nghĩa hành động được tính |
| Time to Contain | Thời gian giới hạn được phạm vi hoặc tác động | Phụ thuộc loại sự kiện |
| Time to Recover | Thời gian khôi phục theo tiêu chí đã định | Phân biệt kỹ thuật và nghiệp vụ |
| RTO attainment | Mức đạt mục tiêu RTO | Nêu phạm vi và phương pháp tính |
| RPO attainment | Mức đạt mục tiêu RPO | Cần xác minh dữ liệu nhất quán |
| Service availability | Mức sẵn sàng của dịch vụ trong kỳ | Cần xem cả suy giảm chức năng |
| Data reconciliation rate | Tỷ lệ dữ liệu/giao dịch được đối soát sau khôi phục | Xác định mẫu số và sai lệch |
| Repeat incident rate | Tỷ lệ sự kiện lặp lại theo nhóm nguyên nhân | Cần phân loại nguyên nhân nhất quán |
| Action closure effectiveness | Tỷ lệ hành động được xác minh hiệu lực | Không chỉ tính ticket đã đóng |
| Exercise success rate | Mức đạt mục tiêu diễn tập | Cần xét giới hạn của kịch bản |
| Supplier recovery performance | Mức nhà cung cấp đáp ứng cam kết phục hồi | Đối chiếu hợp đồng và dữ liệu thực tế |

### 18.1. Chỉ số cần có định nghĩa

Mỗi chỉ số nên có:

- Mục tiêu và công thức.
- Mốc bắt đầu và kết thúc.
- Phạm vi dịch vụ hoặc quy trình.
- Nguồn dữ liệu và owner.
- Kỳ báo cáo và cách xử lý dữ liệu thiếu.
- Ngưỡng cảnh báo và hành động khi vượt ngưỡng.

### 18.2. Không nhầm tốc độ với chất lượng

Khôi phục nhanh nhưng dữ liệu sai hoặc quyền khẩn cấp không được thu hồi vẫn là kết quả chưa tốt. Cần kết hợp thời gian phục hồi với chất lượng dữ liệu, mức dịch vụ, tác động khách hàng, tính an toàn và khả năng duy trì sau khôi phục.

## 19. Hồ sơ và bằng chứng cần lưu

Một bộ hồ sơ review cần giúp người khác tái dựng sự kiện và xác minh hành động.

Có thể gồm:

- Incident ID, thời điểm, mức độ và mô tả sự kiện.
- BIA, BCP, DRP và runbook phiên bản áp dụng.
- Cảnh báo, log, ticket và timeline.
- Quyết định kích hoạt và chuyển cấp.
- Hồ sơ truyền thông và thông báo.
- Dữ liệu tác động, phạm vi khách hàng và giao dịch.
- Kết quả backup, restore, failover và failback.
- Báo cáo nhà cung cấp và SLA.
- Biên bản phỏng vấn và phiên AAR.
- Phân tích nguyên nhân và giả định.
- Kết quả đánh giá kiểm soát.
- Danh sách bài học và action tracker.
- Quyết định chấp nhận rủi ro hoặc gia hạn.
- Bằng chứng xác minh và phê duyệt đóng.

### 19.1. Metadata cho hồ sơ review

| Trường | Nội dung |
| --- | --- |
| Review ID | Mã đánh giá sau gián đoạn |
| Incident/Event ID | Mã sự kiện liên quan |
| Service/Process | Dịch vụ hoặc quy trình bị ảnh hưởng |
| Review owner | Người điều phối |
| Review scope | Phạm vi và kỳ |
| Severity | Mức độ sự kiện |
| Timeline reference | Hồ sơ timeline và nguồn |
| Impact summary | Tóm tắt tác động |
| Recovery objectives | RTO, RPO, MTPD/MAO áp dụng |
| Root cause status | Nguyên nhân đã xác minh hoặc còn giả thuyết |
| Risk IDs / Control IDs | Liên kết sổ rủi ro và kiểm soát |
| Action IDs | Hành động cải tiến |
| Approval | Người phê duyệt báo cáo |
| Evidence location | Vị trí lưu hồ sơ |
| Classification/retention | Mức phân loại và thời hạn lưu |

### 19.2. Bảo vệ dữ liệu và bằng chứng

Log, báo cáo và hồ sơ review có thể chứa dữ liệu cá nhân, thông tin xác thực, lỗ hổng hoặc chi tiết kiến trúc. Cần giới hạn truy cập, giảm dữ liệu không cần thiết, bảo vệ tính toàn vẹn và áp dụng thời hạn lưu. Nếu hồ sơ liên quan điều tra hoặc tranh chấp, phối hợp với pháp chế và chức năng có thẩm quyền về yêu cầu bảo toàn.

## 20. Tình huống thực hành: gián đoạn nền tảng giao dịch

Một nền tảng giao dịch trực tuyến bị gián đoạn sau một thay đổi cấu hình dịch vụ xác thực. Người dùng không thể đăng nhập, một số giao dịch được gửi nhưng không nhận được phản hồi rõ ràng. Đội vận hành rollback cấu hình và khôi phục dịch vụ. Review được mở vì dịch vụ trọng yếu bị gián đoạn và có khả năng ảnh hưởng dữ liệu giao dịch.

### 20.1. Xác định phạm vi

Review bao gồm nền tảng xác thực, API giao dịch, hệ thống ghi nhận giao dịch, giám sát, quy trình thay đổi và nhà cung cấp hỗ trợ. Khoảng thời gian được xem xét bắt đầu từ dấu hiệu đầu tiên đến khi giao dịch tồn đọng được đối soát.

### 20.2. Dựng timeline

Nhóm thu thập log xác thực, cảnh báo monitoring, change record, ticket service desk, trao đổi của incident team và dữ liệu giao dịch. Các mốc được chuẩn hóa về cùng múi giờ; mốc chưa xác minh được đánh dấu là ước lượng.

### 20.3. Đánh giá tác động

Nhóm xác định số người dùng bị ảnh hưởng, thời gian không thể đăng nhập, giao dịch thất bại hoặc cần tái xử lý, số yêu cầu hỗ trợ và tác động đến SLA. Dữ liệu giao dịch được đối chiếu để xác nhận không có giao dịch trùng hoặc mất.

### 20.4. So sánh mục tiêu phục hồi

RTO được phê duyệt là 60 phút nhưng dịch vụ chỉ phục hồi sau 75 phút. RPO được đặt là 15 phút; dữ liệu cần tái tạo nằm trong khoảng 8 phút và đã được đối soát. Kết quả cho thấy RTO không đạt, còn RPO đạt theo dữ liệu đã xác minh. Review ghi rõ phương pháp tính và phạm vi.

### 20.5. Phân tích nguyên nhân

Thay đổi cấu hình không được kiểm thử với một thành phần xác thực phụ thuộc. Sơ đồ phụ thuộc đã lỗi thời; quy trình change không yêu cầu owner dịch vụ phụ thuộc xác nhận. Cảnh báo lỗi tăng có xuất hiện nhưng chưa chuyển cấp do ngưỡng giám sát chỉ xem tổng tỷ lệ lỗi.

### 20.6. Đánh giá kiểm soát

Rollback hoạt động và giúp khôi phục nhanh. Tuy nhiên, kiểm thử trước triển khai, quản lý phụ thuộc, phân loại cảnh báo và quy trình xác nhận dữ liệu sau phục hồi có khoảng trống. Quy trình liên lạc khẩn cấp hoạt động tốt nhưng chưa có mẫu thông báo thống nhất cho khách hàng.

### 20.7. Hành động

- Cập nhật bản đồ phụ thuộc và owner cho các thành phần xác thực.
- Bổ sung kiểm thử tích hợp trước thay đổi trọng yếu.
- Điều chỉnh cảnh báo theo luồng nghiệp vụ.
- Diễn tập rollback và failback định kỳ.
- Bổ sung bước đối soát giao dịch sau khôi phục.
- Cập nhật mẫu truyền thông và danh sách liên lạc.
- Kiểm tra lại mục tiêu RTO với năng lực và kiến trúc hiện tại.

Mỗi hành động có owner, hạn, bằng chứng và người xác minh. Review được đóng sau khi báo cáo được phê duyệt; hành động cải tiến tiếp tục được theo dõi đến khi hoàn tất và kiểm tra hiệu lực.

## 21. Những sai lầm thường gặp

- **Chỉ xác nhận dịch vụ đã hoạt động lại.** Không đánh giá dữ liệu, giao dịch tồn đọng và hoạt động nghiệp vụ.
- **Chỉ xem nguyên nhân kỹ thuật.** Bỏ qua tác động, quyết định, truyền thông và nhà cung cấp.
- **Dựa vào trí nhớ.** Timeline thiếu nguồn và dễ bị thiên lệch nhìn lại.
- **Quy lỗi cho cá nhân quá sớm.** Không tìm điều kiện hệ thống và khoảng trống kiểm soát.
- **Nhầm khôi phục máy chủ với khôi phục dịch vụ.** Người dùng vẫn có thể chưa hoàn tất quy trình.
- **Không so sánh với RTO/RPO/MTPD.** Tổ chức không biết mục tiêu resilience có thực tế không.
- **Chỉ ghi bài học, không giao hành động.** Không có thay đổi sau review.
- **Hành động không có tiêu chí xác minh.** Ticket đóng nhưng rủi ro vẫn tồn tại.
- **Không theo dõi quyền và cấu hình khẩn cấp.** Quyền tạm thời có thể trở thành quyền lâu dài.
- **Bỏ qua phụ thuộc nhà cung cấp.** Kế hoạch nội bộ không thể hoạt động khi bên ngoài gián đoạn.
- **Không bảo toàn bằng chứng.** Khó xác minh diễn biến hoặc đáp ứng yêu cầu điều tra.
- **Không cập nhật BIA/BCP/DRP.** Kế hoạch tiếp tục dựa trên giả định sai.
- **Không mở rộng bài học sang hệ thống tương tự.** Điểm yếu vẫn tồn tại ở nơi khác.
- **Đóng review khi hành động chưa được xác minh.** Báo cáo và khắc phục bị đánh đồng.
- **Đo thành công chỉ bằng thời gian phục hồi.** Chất lượng dữ liệu và tác động khách hàng bị bỏ qua.

## 22. Tự kiểm tra một post-disruption review

Khi chuẩn bị hoặc rà soát review, hãy tự hỏi:

1. Trigger, mục tiêu và phạm vi review có được xác định rõ không?
2. Người điều phối có phù hợp và đủ độc lập với nội dung cần xem xét không?
3. Timeline có nguồn, múi giờ và mức độ tin cậy cho từng mốc không?
4. Tác động đến dịch vụ, khách hàng, dữ liệu, tài chính và nghĩa vụ đã được đánh giá chưa?
5. Thời gian gián đoạn có được tính theo góc nhìn nghiệp vụ không?
6. RTO, RPO và MTPD/MAO có được so sánh với kết quả thực tế không?
7. Phát hiện, chuyển cấp, ứng phó và truyền thông có được xem xét không?
8. Dữ liệu có được đối soát và xác nhận toàn vẹn sau phục hồi không?
9. Nhà cung cấp và phụ thuộc bên ngoài có được đánh giá không?
10. Nguyên nhân gốc và yếu tố góp phần có được hỗ trợ bằng bằng chứng không?
11. Kiểm soát phòng ngừa, phát hiện, ứng phó và phục hồi có được đánh giá không?
12. Bài học đã được chuyển thành hành động có owner, hạn và tiêu chí chưa?
13. Risk register, BIA, BCP và DRP có cần cập nhật không?
14. Quyền, cấu hình và biện pháp tạm thời đã được rà soát sau khôi phục chưa?
15. Hồ sơ review và bằng chứng có được bảo vệ, phê duyệt và lưu giữ phù hợp không?

Nếu câu trả lời chưa rõ, cần ghi nhận khoảng trống, người chịu trách nhiệm và bước xác minh tiếp theo. Không nên kết luận khả năng chống chịu đã được cải thiện chỉ vì một báo cáo review đã được hoàn thành.

## Kết luận

Đánh giá sau gián đoạn giúp tổ chức hiểu sự kiện đã ảnh hưởng đến hoạt động ra sao, cách phát hiện và ứng phó có hiệu quả không, việc khôi phục có đạt mục tiêu và cần cải thiện điều gì. Review cần dựa trên timeline có nguồn, đánh giá tác động đa chiều, so sánh RTO/RPO/MTPD với kết quả thực tế, phân tích nguyên nhân và kiểm tra hiệu lực của các lớp phòng ngừa, phát hiện, ứng phó và phục hồi.

Kết quả cần được chuyển thành hành động có owner, thời hạn, bằng chứng và tiêu chí xác minh; đồng thời cập nhật risk register, BIA, BCP, DRP, kiểm soát và thỏa thuận nhà cung cấp khi cần. Một quy trình review công bằng, có cấu trúc và theo dõi đến cùng giúp tổ chức học từ sự kiện, giảm khả năng tái diễn và cải thiện khả năng duy trì dịch vụ trong những gián đoạn tiếp theo.
