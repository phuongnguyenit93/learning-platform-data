# Viết remediation plan

## Bối cảnh

Sau khi kiểm kê bề mặt tấn công và đánh giá các phát hiện, tổ chức cần chuyển kết quả thành kế hoạch khắc phục có thể thực hiện, theo dõi và xác minh. Một danh sách lỗ hổng hoặc ticket riêng lẻ chưa đủ để điều phối công việc: nhiều phát hiện có thể cùng xuất phát từ một nguyên nhân, một thay đổi có thể xử lý nhiều điểm phơi lộ, và một biện pháp kỹ thuật có thể phụ thuộc vào chủ sở hữu dịch vụ hoặc nhà cung cấp.

Remediation plan là tài liệu mô tả cách giảm hoặc loại bỏ các rủi ro đã xác định. Kế hoạch phải liên kết phát hiện với tài sản, đường tấn công, hành động, người chịu trách nhiệm, thời hạn, phụ thuộc, tiêu chí hoàn thành và bằng chứng xác minh. Nó cũng cần chỉ rõ biện pháp giảm thiểu tạm thời trong lúc chờ sửa triệt để, cách quản lý rủi ro còn lại và cách xử lý khi thay đổi gây ảnh hưởng vận hành.

Trong quản lý bề mặt tấn công, một kế hoạch tốt ưu tiên giảm các điểm truy cập không cần thiết, giới hạn mức phơi lộ, thu hẹp quyền, xử lý điểm yếu và rút ngắn thời gian tồn tại của đường tấn công. Kế hoạch phải phản ánh rủi ro của hệ thống thực tế và được cập nhật khi có bằng chứng hoặc thay đổi mới.

## Kết quả cần đạt

Sau bài học, người học có thể:

- Chuyển phát hiện và attack path thành mục tiêu khắc phục rõ ràng.
- Xếp thứ tự hành động theo tác động, khả năng khai thác, mức phơi lộ và phụ thuộc.
- Xây dựng work package có owner, thời hạn, điều kiện tiên quyết và tiêu chí nghiệm thu.
- Phân biệt remediation, mitigation, workaround và risk acceptance.
- Lập kế hoạch triển khai, rollback, kiểm thử và xác minh sau khắc phục.
- Theo dõi rủi ro còn lại, ngoại lệ và hiệu quả của kế hoạch.

## 1. Remediation plan giải quyết vấn đề gì?

Một phát hiện bảo mật mô tả điều kiện có thể gây hại. Remediation plan mô tả cách tổ chức sẽ thay đổi hệ thống hoặc quy trình để giảm điều kiện đó. Kế hoạch cần trả lời:

1. Tài sản, dữ liệu và ranh giới tin cậy nào bị ảnh hưởng?
2. Đối thủ có thể sử dụng điểm phơi lộ hoặc điểm yếu nào để đạt mục tiêu?
3. Rủi ro cần giảm là gì và kết quả mong muốn được đo bằng cách nào?
4. Những thay đổi nào cần thực hiện, theo thứ tự nào và ai chịu trách nhiệm?
5. Điều kiện triển khai, phụ thuộc và tác động vận hành là gì?
6. Làm sao chứng minh biện pháp có hiệu lực và rủi ro còn lại được chấp nhận?

Kế hoạch nên tập trung vào nguyên nhân và đường tấn công. Ví dụ, nếu ba máy chủ cùng mở cổng quản trị vì một module cấu hình dùng chung, chỉ tạo ba ticket “đóng cổng” có thể bỏ sót nguyên nhân. Một work package sửa module cấu hình, triển khai lại ba máy chủ và xác minh từ các vùng mạng phù hợp có thể giải quyết gốc vấn đề hiệu quả hơn.

## 2. Phân biệt các loại xử lý

Các thuật ngữ cần được dùng chính xác để báo cáo không tạo cảm giác rủi ro đã biến mất khi thực tế chỉ được giảm tạm thời.

| Loại xử lý | Ý nghĩa | Ví dụ |
|---|---|---|
| Remediation | Loại bỏ nguyên nhân hoặc sửa điểm yếu để đạt trạng thái an toàn mục tiêu | Vá thư viện dễ bị tổn thương, sửa kiểm tra quyền trong API |
| Mitigation | Giảm khả năng khai thác hoặc tác động trong khi chưa thể sửa gốc | Giới hạn IP truy cập, cô lập workload, tắt chức năng bị ảnh hưởng |
| Workaround | Cách vận hành thay thế để duy trì dịch vụ trong lúc chờ sửa | Chuyển client sang endpoint đã được bảo vệ |
| Risk acceptance | Người có thẩm quyền chấp nhận rủi ro còn lại trong phạm vi và thời hạn xác định | Chấp nhận tạm thời một giao thức cũ do phụ thuộc thiết bị, kèm phân đoạn và ngày thay thế |

Mitigation và workaround không tự động đồng nghĩa remediation đã hoàn tất. Risk acceptance cũng không phải hành động khắc phục; nó là quyết định quản trị về rủi ro còn lại. Mỗi loại cần có trạng thái, người phê duyệt và bằng chứng riêng.

## 3. Thu thập đầu vào cho kế hoạch

Trước khi viết kế hoạch, tập hợp dữ liệu từ inventory, hệ thống quản lý lỗ hổng, công cụ cloud, sơ đồ kiến trúc, log, hồ sơ thay đổi và chủ sở hữu dịch vụ. Mỗi phát hiện nên có:

- ID và mô tả phát hiện; nguồn và thời điểm phát hiện.
- Tài sản, môi trường, owner, dữ liệu và chức năng liên quan.
- Bằng chứng, mức độ tin cậy và trạng thái xác minh.
- Severity kỹ thuật, risk theo bối cảnh và mức ưu tiên.
- Điểm truy cập, ranh giới tin cậy và attack path liên quan.
- Biện pháp hiện có, ngoại lệ và phụ thuộc vận hành.
- Điều kiện để xác nhận khắc phục thành công.

Gộp các phát hiện cùng nguyên nhân khi có thể, nhưng vẫn giữ liên kết tới từng tài sản và bằng chứng gốc. Không gộp các vấn đề chỉ vì chúng có cùng tên loại lỗ hổng nếu cách khai thác, owner hoặc biện pháp sửa khác nhau.

Nếu dữ liệu còn thiếu, ghi rõ giả định và tạo work item xác minh. Không tự đặt owner, mức ảnh hưởng hoặc thời hạn dựa trên thông tin chưa được xác nhận. Với rủi ro cao, có thể lập biện pháp giảm thiểu ngay trong khi tiếp tục thu thập dữ liệu.

## 4. Xếp thứ tự công việc

Ưu tiên dựa trên rủi ro và khả năng giảm rủi ro, không chỉ dựa trên số lượng phát hiện hoặc điểm scanner. Các yếu tố nên xem xét:

1. Tác động tới hoạt động kinh doanh, dữ liệu và tài sản trọng yếu.
2. Khả năng tiếp cận từ Internet, mạng đối tác hoặc đường đi ngang nội bộ.
3. Khả năng khai thác, exploit đã biết và bằng chứng khai thác thực tế.
4. Vị trí của phát hiện trong attack path và khả năng mở rộng quyền.
5. Số tài sản, dịch vụ hoặc người dùng bị ảnh hưởng.
6. Độ tin cậy của phát hiện và chất lượng bằng chứng.
7. Thời gian triển khai, phụ thuộc và rủi ro gây gián đoạn.

Có thể dùng các mức P1–P4 theo chính sách nội bộ. Điều kiện bắt buộc như khai thác đang diễn ra, tài khoản đặc quyền bị xâm phạm hoặc dữ liệu trọng yếu đang bị phơi lộ phải có quy tắc nâng cấp rõ ràng. Điểm tổng hợp không được làm giảm mức ưu tiên của tình huống đã xác nhận là nghiêm trọng.

Khi nhiều hành động cùng xử lý một đường tấn công, ưu tiên biện pháp chặn đường đi tới tài sản trọng yếu trước. Ví dụ, thu hồi role cloud quá rộng có thể giảm ngay khả năng di chuyển ngang, trong khi bản vá ứng dụng cần thêm thời gian kiểm thử. Kế hoạch có thể chia thành containment ngắn hạn và remediation dài hạn, với điều kiện xác minh riêng cho mỗi giai đoạn.

## 5. Cấu trúc của một remediation plan

Một tài liệu có thể gồm các phần sau:

### Tóm tắt và mục tiêu

Nêu vấn đề chính, phạm vi, tác động tiềm tàng, mức ưu tiên cao nhất và kết quả cần đạt. Viết theo ngôn ngữ mà cả chủ sở hữu kỹ thuật và quản lý dịch vụ đều hiểu. Tránh đưa danh sách kỹ thuật dài vào phần tóm tắt.

### Phạm vi và tài sản

Liệt kê hệ thống, môi trường, hostname, resource ID, ứng dụng, dữ liệu và bên thứ ba liên quan. Nêu rõ những thành phần ngoài phạm vi cùng lý do. Ghi lại ranh giới tin cậy và phụ thuộc có thể ảnh hưởng kế hoạch.

### Phát hiện và đường tấn công

Liên kết từng finding với bằng chứng, risk, attack vector và attack path. Mô tả điều kiện để đối thủ đạt mục tiêu, chẳng hạn từ cổng quản trị công khai tới tài khoản đặc quyền rồi tới kho dữ liệu. Điều này giúp người thực hiện hiểu vì sao hành động được yêu cầu.

### Work package và trách nhiệm

Chia công việc thành các gói có kết quả cụ thể. Mỗi gói cần một accountable owner, người thực hiện, người phối hợp, thời hạn, phụ thuộc và trạng thái. Tránh giao việc cho một nhóm chung chung mà không có đầu mối quyết định.

### Lịch triển khai và kiểm soát thay đổi

Ghi thứ tự, cửa sổ thay đổi, môi trường thử nghiệm, phê duyệt, kế hoạch truyền thông, rollback và điều kiện dừng. Nếu nhiều dịch vụ phụ thuộc, nêu thứ tự triển khai và điểm kiểm tra giữa các giai đoạn.

### Tiêu chí nghiệm thu và bằng chứng

Mô tả phép kiểm tra có thể lặp lại để chứng minh mục tiêu đạt được. Ví dụ: cổng không còn truy cập từ Internet; API từ chối danh tính ngoài scope; phiên bản thư viện đã được cập nhật; scanner xác nhận không còn phát hiện; log chứng minh credential cũ không còn được chấp nhận.

### Rủi ro còn lại và ngoại lệ

Ghi nhận phần chưa xử lý, biện pháp bù đắp, người có thẩm quyền chấp nhận, lý do, ngày hết hạn và điều kiện xem xét lại. Ngoại lệ không được tồn tại vô thời hạn hoặc thiếu owner.

## 6. Chuyển phát hiện thành hành động cụ thể

Một hành động tốt bắt đầu bằng động từ, nêu phạm vi và kết quả kiểm chứng được.

| Phát hiện chung chung | Hành động có thể nghiệm thu |
|---|---|
| Cổng quản trị mở công khai | Gỡ rule ingress công khai khỏi security group của resource cụ thể; xác minh từ Internet không còn kết nối và truy cập quản trị qua gateway được phê duyệt vẫn hoạt động |
| Tài khoản dịch vụ có quyền quá rộng | Tạo policy theo đúng API và resource cần thiết; thay role đang gắn; xác minh các thao tác ngoài phạm vi bị từ chối |
| API thiếu kiểm tra quyền đối tượng | Thêm kiểm tra quyền ở phía máy chủ theo chủ thể và đối tượng; chạy bộ kiểm thử quyền ngang và quyền dọc trên các vai trò đã định nghĩa |
| Thư viện có lỗ hổng | Nâng lên phiên bản đã được xác nhận sửa lỗi; build lại artifact; quét dependency và xác minh runtime dùng artifact mới |
| Endpoint debug không cần thiết | Gỡ route khỏi bản phát hành và cấu hình gateway; xác minh endpoint không còn được công bố trên mọi môi trường |

Tránh các câu như “tăng cường bảo mật”, “kiểm tra hệ thống” hoặc “vá càng sớm càng tốt”. Chúng không xác định đầu ra, owner hay bằng chứng hoàn thành.

## 7. Ví dụ kế hoạch theo giai đoạn

Giả sử một cổng quản trị cloud đang truy cập từ Internet, tài khoản quản trị chưa dùng phương thức chống phishing và role của một workload có quyền đọc nhiều bucket. Các phát hiện cùng tạo thành đường tấn công từ điểm truy cập công khai tới dữ liệu nhạy cảm.

Một kế hoạch minh họa:

| Giai đoạn | Hành động | Owner chính | Ưu tiên | Tiêu chí hoàn thành |
|---|---|---|---|---|
| Giảm thiểu ngay | Giới hạn cổng quản trị vào access gateway và nhóm nguồn đã phê duyệt | Cloud operations | P1 | Kiểm tra từ Internet bị từ chối; đường quản trị hợp lệ vẫn hoạt động |
| Gia cố danh tính | Bắt buộc passkey hoặc khóa bảo mật cho nhóm quản trị; rà soát tài khoản khẩn cấp | Identity team | P1 | Tài khoản trong phạm vi không thể đăng nhập bằng phương thức yếu đã bị loại bỏ |
| Thu hẹp quyền | Tách role workload và chỉ cấp quyền tới bucket cần thiết | Cloud platform | P1/P2 | Kiểm thử quyền hợp lệ thành công, quyền ngoài phạm vi bị từ chối |
| Sửa cấu hình gốc | Cập nhật module IaC để rule công khai và role rộng không tái xuất hiện | Platform engineering | P2 | Pipeline policy check chặn cấu hình vi phạm; môi trường triển khai đã hội tụ |
| Xác minh tổng thể | Rà soát attack path và kiểm thử lại các điểm liên quan | Security engineering | P2 | Đường tấn công đã bị chặn; bằng chứng được lưu trong ticket |
| Duy trì | Thêm cảnh báo drift và review quyền định kỳ | Asset / cloud owner | P3 | Có owner, ngưỡng cảnh báo và lịch rà soát được phê duyệt |

Thứ tự cụ thể phụ thuộc kiến trúc và tác động thay đổi. Ví dụ, giới hạn truy cập có thể cần chuẩn bị gateway trước để tránh khóa nhầm người vận hành. Kế hoạch phải ghi rõ điều kiện triển khai và người phê duyệt thay đổi.

## 8. Quản lý phụ thuộc và rủi ro thay đổi

Một remediation có thể tác động tới tính sẵn sàng, tương thích, hiệu năng hoặc luồng dữ liệu. Trước khi triển khai, xác định:

- Client, dịch vụ và nhóm người dùng phụ thuộc vào thành phần.
- Các môi trường cần cập nhật và thứ tự triển khai.
- Nhà cung cấp hoặc nhóm khác cần thay đổi trước.
- Thời gian bảo trì, yêu cầu kiểm thử và tiêu chí dừng.
- Cấu hình hoặc artifact cần lưu để rollback.
- Cách phát hiện lỗi và người có quyền quyết định rollback.

Rollback phải đưa hệ thống về trạng thái vận hành có kiểm soát mà không khôi phục điểm yếu nguy hiểm. Nếu không thể rollback an toàn, cần phương án forward-fix, cô lập hoặc giảm chức năng. Không đưa bí mật hoặc dữ liệu nhạy cảm vào tài liệu kế hoạch; tham chiếu kho được phân quyền.

Với thay đổi có thể làm gián đoạn dịch vụ trọng yếu, triển khai theo từng đợt hoặc canary khi phù hợp. Xác minh từng đợt trước khi mở rộng. Giữ kênh liên lạc giữa owner, vận hành và bảo mật để xử lý sự cố phát sinh.

## 9. Kiểm thử và xác minh sau khắc phục

Tiêu chí nghiệm thu cần đo được và liên kết với rủi ro ban đầu. Chọn phép kiểm tra tương ứng:

- **Kiểm tra cấu hình:** xác nhận rule mạng, IAM policy, DNS, TLS và setting đã đúng.
- **Kiểm tra khả năng tiếp cận:** xác minh điểm không còn truy cập từ vùng không được phép.
- **Kiểm tra xác thực và ủy quyền:** thử danh tính hợp lệ, không hợp lệ và quyền ngoài phạm vi.
- **Quét lại:** xác nhận finding không còn trên đúng tài sản và phiên bản.
- **Kiểm tra runtime:** xác minh dịch vụ đang chạy artifact hoặc cấu hình mới.
- **Kiểm tra log:** xác nhận sự kiện cần thiết được ghi nhận và có thể cảnh báo.
- **Kiểm tra đường tấn công:** đánh giá lại chuỗi bước để chứng minh mục tiêu không còn đạt được trong phạm vi kiểm thử.

Kiểm thử phải nằm trong phạm vi được phê duyệt, sử dụng tài khoản và dữ liệu thử nghiệm phù hợp. Không dùng một kết quả scanner “không phát hiện” làm bằng chứng duy nhất nếu scanner không có quyền hoặc không bao phủ thành phần liên quan. Ghi công cụ, thời điểm, cấu hình, phạm vi và kết quả.

## 10. Rủi ro còn lại và chấp nhận ngoại lệ

Không phải mọi vấn đề đều có thể sửa ngay. Một hệ thống cũ có thể phụ thuộc giao thức chưa hỗ trợ, một nhà cung cấp có lịch vá riêng hoặc thay đổi cần thời gian kiểm thử. Khi đó, kế hoạch phải chỉ rõ:

1. Phần rủi ro chưa được xử lý và lý do.
2. Tác động có thể xảy ra và nhóm tài sản chịu ảnh hưởng.
3. Biện pháp bù đắp đang hoạt động, cùng cách xác minh.
4. Người có thẩm quyền chấp nhận rủi ro và ngày phê duyệt.
5. Ngày hết hạn, mốc xem xét lại và điều kiện hủy ngoại lệ.
6. Kế hoạch dài hạn để loại bỏ nguyên nhân.

Nếu mức rủi ro tăng, exploit mới xuất hiện hoặc biện pháp bù đắp mất hiệu lực, phải đánh giá lại ngay. Chấp nhận rủi ro không phải là giấy phép bỏ qua giám sát.

## 11. Theo dõi tiến độ và quản trị kế hoạch

Kế hoạch cần có trạng thái thống nhất, ví dụ: Draft, Approved, In progress, Blocked, Mitigated, Remediated, Verified, Accepted risk và Closed. Định nghĩa rõ điều kiện chuyển trạng thái. “Mitigated” chỉ cho biết rủi ro đã giảm tạm thời; “Verified” cần bằng chứng cho mục tiêu đã đạt.

Mỗi tuần hoặc theo nhịp quản trị, xem xét:

- Hành động quá hạn, bị chặn và phụ thuộc chưa giải quyết.
- Rủi ro mới hoặc bằng chứng khiến mức ưu tiên thay đổi.
- Tỷ lệ hoàn thành theo owner, hệ thống và mức ưu tiên.
- Ngoại lệ sắp hết hạn và quyết định cần gia hạn hoặc loại bỏ.
- Kết quả kiểm thử, lỗi phát sinh và kế hoạch rollback hoặc forward-fix.

Khi phạm vi thay đổi, cập nhật lại kế hoạch và thông báo cho các bên liên quan. Không giữ lịch cũ nếu phát hiện mới cho thấy đường tấn công rộng hơn hoặc biện pháp ban đầu không đủ.

## 12. Chỉ số đánh giá hiệu quả

Theo dõi cả tiến độ và mức giảm rủi ro:

- Tỷ lệ P1/P2 được giảm thiểu trong thời hạn mục tiêu.
- Thời gian trung bình từ phát hiện tới containment và remediation.
- Tỷ lệ hành động hoàn tất có bằng chứng xác minh độc lập.
- Số đường tấn công trọng yếu bị loại bỏ hoặc bị giới hạn.
- Số điểm phơi lộ, quyền dư thừa hoặc endpoint không cần thiết đã được loại bỏ.
- Tỷ lệ phát hiện tái xuất hiện sau khi đóng.
- Số ngoại lệ còn hiệu lực, quá hạn hoặc không có kế hoạch kết thúc.
- Tỷ lệ thay đổi remediation gây rollback hoặc gián đoạn ngoài dự kiến.

Không đánh giá hiệu quả chỉ bằng số ticket đóng. Một kế hoạch có thể đóng nhiều ticket nhưng vẫn để lại cùng một nguyên nhân trong module cấu hình hoặc pipeline. Hãy đo việc giảm khả năng tiếp cận, quyền, thời gian phơi lộ và khả năng thực hiện attack path.

## 13. Sai lầm thường gặp

**Chỉ ghi hành động kỹ thuật.** Kế hoạch thiếu owner, phụ thuộc, thời hạn và bằng chứng sẽ khó triển khai và khó kiểm toán.

**Chọn bản vá mà bỏ qua containment.** Với đường tấn công đang phơi lộ, cần biện pháp giảm thiểu trong lúc chuẩn bị thay đổi dài hạn.

**Gộp mọi phát hiện vào một ticket lớn.** Khi không có work package và owner riêng, tiến độ bị che khuất và một phần có thể bị bỏ sót.

**Đánh dấu hoàn tất khi triển khai xong.** Triển khai không chứng minh mục tiêu an toàn đã đạt. Phải kiểm tra cấu hình, runtime và đường tấn công sau thay đổi.

**Chấp nhận rủi ro không thời hạn.** Ngoại lệ thiếu ngày hết hạn có thể trở thành cấu hình vĩnh viễn. Gắn owner, biện pháp bù đắp và mốc xem xét.

**Không sửa nguồn tạo cấu hình sai.** Sửa thủ công một tài nguyên nhưng không cập nhật IaC hoặc pipeline khiến vấn đề quay lại ở lần triển khai tiếp theo.

## 14. Mẫu remediation plan

Có thể dùng cấu trúc sau làm bản ghi cơ sở:

| Trường | Nội dung cần điền |
|---|---|
| Plan ID / phiên bản | Mã kế hoạch, ngày tạo và lịch sử cập nhật |
| Mục tiêu | Kết quả giảm rủi ro có thể đo lường |
| Phạm vi | Hệ thống, môi trường, tài sản, dữ liệu và phụ thuộc |
| Findings | ID, nguồn, bằng chứng, severity, risk và priority |
| Attack path | Chuỗi bước và mục tiêu đối thủ có thể đạt |
| Work package | Hành động, đầu ra, owner, người thực hiện và thời hạn |
| Dependencies | Nhóm, nhà cung cấp, thay đổi hoặc phê duyệt cần trước |
| Mitigation | Biện pháp tạm thời, thời điểm áp dụng và cách xác minh |
| Rollback / forward-fix | Điều kiện dừng, phương án khôi phục và người quyết định |
| Acceptance criteria | Kiểm tra cấu hình, truy cập, runtime và attack path |
| Residual risk | Rủi ro còn lại, người phê duyệt, hạn ngoại lệ và ngày xem xét |
| Evidence | Kết quả quét, log, ticket thay đổi, ảnh chụp cấu hình hoặc báo cáo kiểm thử |
| Closure | Người xác minh, ngày đóng và trạng thái cuối |

## 15. Bài tập áp dụng

Một nền tảng quản lý khách hàng có ba vấn đề liên quan: cổng quản trị cloud mở ra Internet; API xuất dữ liệu không kiểm tra quyền theo từng khách hàng; pipeline triển khai dùng một service account có quyền quản trị trên nhiều project. Đội vận hành cho biết cổng quản trị cần truy cập từ xa, API phục vụ nhiều ứng dụng và pipeline đang được dùng bởi các nhóm phát triển khác nhau.

Hãy viết remediation plan gồm:

1. Tóm tắt rủi ro và mô tả ít nhất một attack path nối ba phát hiện.
2. Xác định owner, bên phối hợp và dữ liệu cần xác minh thêm.
3. Chia kế hoạch thành containment, remediation và duy trì.
4. Xếp thứ tự work package, chỉ rõ phụ thuộc và điều kiện triển khai.
5. Đặt tiêu chí nghiệm thu cho cổng quản trị, API và service account.
6. Xác định cách rollback hoặc forward-fix nếu thay đổi ảnh hưởng dịch vụ.
7. Ghi rủi ro còn lại, người phê duyệt ngoại lệ và ngày xem xét lại.
8. Chọn chỉ số để chứng minh attack path đã bị loại bỏ hoặc giới hạn.

Kế hoạch tốt cần cân bằng khả năng giảm rủi ro với tính liên tục của dịch vụ. Mỗi hành động phải có đầu ra và bằng chứng; các giả định hoặc phụ thuộc chưa được xác minh phải có người chịu trách nhiệm và thời hạn xử lý.

## Kết luận

Remediation plan biến phát hiện bảo mật thành chương trình thay đổi có thể điều phối và kiểm chứng. Bắt đầu từ tài sản, bằng chứng và attack path; xếp ưu tiên theo rủi ro; chia thành work package có owner, thời hạn và phụ thuộc; rồi triển khai, kiểm thử và xác minh kết quả. Ghi riêng mitigation, remediation và risk acceptance để luôn thấy rõ rủi ro nào đã được loại bỏ, rủi ro nào chỉ giảm tạm thời và rủi ro nào còn được chấp nhận.
