# Ứng phó khi audit phát hiện gap

## Mở đầu: phát hiện audit là điểm bắt đầu của hành động quản trị

Một cuộc kiểm toán nội bộ về quản lý truy cập phát hiện rằng một tài khoản hỗ trợ của nhà cung cấp vẫn có quyền quản trị trên nền tảng khách hàng sau khi đợt bảo trì kết thúc. Nhật ký cho thấy tài khoản đã đăng nhập nhiều lần, nhưng một số hành động quản trị không được chuyển đầy đủ về hệ thống giám sát tập trung. Đơn vị vận hành giải thích rằng quyền truy cập được cấp để xử lý sự cố trước đó và dự kiến sẽ thu hồi sau khi hoàn tất công việc. Tuy nhiên, ticket hỗ trợ đã đóng mà không có bước xác nhận thu hồi. Báo cáo audit ghi nhận một gap về quản lý quyền đặc quyền và khả năng truy vết hoạt động của nhà cung cấp.

Phát hiện này không chỉ là một mục cần trả lời trong báo cáo kiểm toán. Nó đặt ra các câu hỏi quản trị: quyền truy cập có còn được sử dụng không, dữ liệu nào có thể bị ảnh hưởng, tổ chức có thể xác định hành động đã thực hiện không, ai chịu trách nhiệm, có cần thông báo hoặc điều tra thêm không, và làm sao chứng minh vấn đề đã được xử lý bền vững?

**Ứng phó khi audit phát hiện gap** là quá trình tiếp nhận, đánh giá, kiểm soát, điều tra, khắc phục và xác minh một khoảng trống được kiểm toán phát hiện. Mục tiêu là giảm rủi ro, xử lý nguyên nhân, đáp ứng tiêu chí kiểm toán và ngăn vấn đề tái diễn. Một gap có thể liên quan đến thiết kế kiểm soát, việc thực hiện kiểm soát, bằng chứng không đầy đủ, trách nhiệm không rõ hoặc thay đổi trong môi trường khiến kiểm soát không còn phù hợp.

Trong module **SECURITY_GOVERNANCE_RISK**, cách ứng phó cần liên kết finding với risk register, control register, risk owner, control owner, kế hoạch hành động, quyết định chấp nhận rủi ro và bằng chứng kiểm toán. Việc trả lời audit cần trung thực, có căn cứ và theo dõi đến khi hiệu lực khắc phục được xác minh. Đóng một ticket hoặc gửi một bản giải trình không tự động có nghĩa là rủi ro đã được giảm.

Case study dưới đây mô phỏng một doanh nghiệp cung cấp dịch vụ số xử lý phát hiện audit về quyền truy cập của nhà cung cấp. Các tên, thời gian và số liệu là giả định phục vụ học tập. Khi áp dụng thực tế, tổ chức cần điều chỉnh theo tiêu chí audit, chính sách, hợp đồng và nghĩa vụ pháp lý của mình.

## 1. Bối cảnh tổ chức và phạm vi kiểm toán

Công ty An Phúc vận hành nền tảng dịch vụ khách hàng trực tuyến. Nền tảng lưu thông tin liên hệ, lịch sử yêu cầu hỗ trợ và một số dữ liệu giao dịch. Hạ tầng được vận hành bởi đội IT nội bộ; một nhà cung cấp bên ngoài hỗ trợ bảo trì hệ thống và xử lý sự cố ngoài giờ.

Nhà cung cấp được cấp tài khoản truy cập từ xa có quyền quản trị giới hạn theo hệ thống. Theo quy trình, mỗi lần hỗ trợ phải có ticket, người nội bộ phê duyệt, thời hạn truy cập và xác nhận thu hồi quyền sau khi công việc hoàn tất. Hoạt động quản trị cần được ghi log và chuyển về hệ thống giám sát tập trung.

Kiểm toán nội bộ thực hiện cuộc kiểm toán về quản lý truy cập đặc quyền và giám sát nhà cung cấp. Phạm vi gồm:
- Quy trình yêu cầu, phê duyệt và cấp quyền đặc quyền.
- Tài khoản nhân viên và tài khoản của nhà cung cấp.
- Quyền truy cập từ xa và cơ chế xác thực.
- Nhật ký hoạt động quản trị.
- Quy trình thu hồi quyền sau khi hỗ trợ.
- Hồ sơ giám sát và rà soát định kỳ.
- Trách nhiệm giữa chủ sở hữu hệ thống, IT, security và quản lý nhà cung cấp.

Tiêu chí audit được lấy từ chính sách kiểm soát truy cập nội bộ, tiêu chuẩn quản lý tài khoản đặc quyền, quy trình hỗ trợ từ xa và các điều khoản bảo mật trong hợp đồng với nhà cung cấp. Audit không đánh giá việc tuân thủ một tiêu chuẩn bên ngoài cụ thể; trọng tâm là xác định kiểm soát đã được thiết kế và vận hành theo yêu cầu nội bộ đã phê duyệt hay chưa.

### 1.1. Bằng chứng audit thu thập

Kiểm toán viên xem xét:
- Danh sách tài khoản đặc quyền và chủ sở hữu.
- Ticket hỗ trợ trong kỳ được chọn mẫu.
- Phê duyệt cấp quyền và thời hạn.
- Nhật ký đăng nhập từ cổng truy cập từ xa.
- Nhật ký quản trị trên nền tảng.
- Cấu hình chuyển log về SIEM.
- Biên bản rà soát quyền truy cập định kỳ.
- Hồ sơ đánh giá nhà cung cấp và điều khoản hợp đồng.
- Phỏng vấn nhân viên vận hành và quản lý hệ thống.

Mẫu kiểm tra gồm 25 ticket hỗ trợ có sử dụng quyền đặc quyền trong ba tháng. Audit phát hiện 4 ticket không có bằng chứng xác nhận thu hồi quyền sau khi hoàn tất. Trong đó, một tài khoản của nhà cung cấp vẫn hoạt động tại thời điểm kiểm toán. Ngoài ra, log từ một thành phần quản trị không được chuyển đầy đủ về SIEM trong một khoảng thời gian.

### 1.2. Finding được ghi nhận

Audit đưa ra finding mức Cao (High) theo thang phân loại nội bộ giả định:

**Tiêu đề:** Kiểm soát quyền truy cập đặc quyền của nhà cung cấp và ghi log chưa được thực hiện đầy đủ.

**Tiêu chí (Criteria):** Quy trình yêu cầu mọi quyền truy cập đặc quyền của nhà cung cấp phải được phê duyệt, giới hạn thời gian, gắn với ticket và thu hồi sau khi công việc hoàn tất. Hoạt động quản trị phải được ghi log và chuyển về hệ thống giám sát theo yêu cầu.

**Hiện trạng (Condition):** 4/25 ticket không có bằng chứng thu hồi quyền; một tài khoản vẫn hoạt động sau khi ticket đã đóng. Một số log quản trị không được chuyển đầy đủ về SIEM.

**Nguyên nhân sơ bộ (Cause):** Quy trình dựa vào thao tác thủ công; ticket đóng không tự kích hoạt thu hồi quyền; trách nhiệm xác nhận giữa service owner, IT và vendor manager chưa rõ. Cấu hình log chưa được giám sát bằng cảnh báo về tình trạng mất nguồn.

**Tác động/rủi ro (Effect/Risk):** Quyền truy cập kéo dài ngoài nhu cầu có thể tạo cơ hội truy cập trái phép hoặc ngoài phạm vi. Thiếu log làm giảm khả năng phát hiện, điều tra và chứng minh hoạt động quản trị. Dữ liệu khách hàng và tính toàn vẹn của hệ thống có thể bị ảnh hưởng.

**Khuyến nghị (Recommendation):** Chuẩn hóa cấp và thu hồi quyền theo ticket, áp dụng thời hạn tự động, xác định owner, giám sát việc chuyển log và rà soát định kỳ tài khoản nhà cung cấp.

Finding được lập dựa trên bằng chứng và tiêu chí đã xác định. Đây là khoảng trống kiểm soát; nó chưa tự chứng minh rằng nhà cung cấp đã truy cập dữ liệu trái phép hoặc đã xảy ra vi phạm dữ liệu. Tổ chức phải điều tra khả năng và phạm vi ảnh hưởng trước khi đưa ra kết luận về sự kiện.

## 2. Tiếp nhận finding và xác nhận thông tin

Khi nhận báo cáo audit, đơn vị được kiểm toán cần xác nhận đã tiếp nhận, chỉ định đầu mối và kiểm tra tính chính xác của nội dung. Mục tiêu là bắt đầu xử lý có kiểm soát, không tranh luận dựa trên cảm tính hoặc vội vàng cam kết một thời hạn chưa khả thi.

### 2.1. Các bước tiếp nhận

1. Ghi nhận mã finding, ngày phát hành, mức độ và người phụ trách.
2. Xác định đơn vị, hệ thống, quy trình và nhà cung cấp liên quan.
3. Xác nhận tiêu chí audit và phạm vi mẫu.
4. Kiểm tra bằng chứng được trích dẫn.
5. Xác định điều gì đã được xác minh và điều gì còn cần điều tra.
6. Chỉ định Finding Owner và Action Owner.
7. Đánh giá yêu cầu phản hồi ban đầu và hạn nộp kế hoạch.

### 2.2. Phân biệt bất đồng về sự kiện và bất đồng về mức độ

Đơn vị có thể phát hiện một dữ kiện chưa chính xác, ví dụ tài khoản đã bị vô hiệu hóa trước ngày kiểm toán nhưng báo cáo dùng ảnh chụp cũ. Khi đó, cần cung cấp bằng chứng có thời điểm và nguồn rõ ràng để auditor xem xét.

Đơn vị cũng có thể đồng ý với hiện trạng nhưng cho rằng mức độ nghiêm trọng cần được hiệu chỉnh. Đây là vấn đề phân loại rủi ro; cần dùng tiêu chí đã thống nhất, đánh giá tác động và khả năng xảy ra, đồng thời ghi nhận quan điểm khác biệt nếu chưa đạt đồng thuận.

Không nên yêu cầu auditor sửa finding chỉ vì nội dung gây bất lợi cho đơn vị. Phản hồi cần dựa trên dữ kiện, tiêu chí và bằng chứng.

### 2.3. Xác nhận phạm vi

Trong case này, nhóm xử lý xác nhận:
- Tài khoản nhà cung cấp được nêu trong finding vẫn đang ở trạng thái hoạt động.
- Ticket hỗ trợ đã đóng trước ngày audit.
- Quyền được cấp cho mục đích bảo trì, nhưng chưa có bằng chứng thu hồi.
- Có một nguồn log không được chuyển đầy đủ về SIEM.
- Chưa có bằng chứng cho thấy dữ liệu khách hàng đã bị truy cập ngoài phạm vi; cần kiểm tra thêm.

Nhóm không kết luận “không có sự cố” chỉ vì chưa thấy dấu hiệu bất thường trong log hiện có. Khoảng trống log chính là một giới hạn của khả năng xác minh.

## 3. Đánh giá mức độ và rủi ro tức thời

Finding audit cần được chuyển thành đánh giá rủi ro có thể hành động. Mức độ do audit phân loại là đầu vào quan trọng, nhưng risk owner vẫn phải đánh giá tác động thực tế trong bối cảnh hệ thống và hoạt động.

### 3.1. Câu hỏi đánh giá tức thời

- Quyền nào đang tồn tại và có hiệu lực?
- Tài khoản thuộc cá nhân hay tài khoản dùng chung?
- MFA và cơ chế truy cập từ xa có được bật không?
- Tài khoản có thể truy cập hệ thống hoặc dữ liệu nào?
- Có phiên đăng nhập đang hoạt động không?
- Có hành động quản trị gần đây cần xác minh không?
- Log nào còn sẵn có và log nào bị thiếu?
- Có dữ liệu cá nhân hoặc dữ liệu nhạy cảm trong phạm vi không?
- Có nghĩa vụ thông báo theo hợp đồng hoặc pháp luật nếu phát hiện dấu hiệu vi phạm không?
- Có nguy cơ ảnh hưởng đến dịch vụ nếu thu hồi quyền ngay không?

### 3.2. Đánh giá tác động

Nhóm xem xét ba chiều:
- **Tác động bảo mật:** khả năng truy cập, thay đổi hoặc tiết lộ trái phép.
- **Tác động vận hành:** khả năng nhà cung cấp không thể hỗ trợ khi cần nếu quyền bị thu hồi mà chưa có quy trình thay thế.
- **Tác động giải trình:** thiếu log làm giảm khả năng xác định ai đã thực hiện hành động và hành động nào đã diễn ra.

Rủi ro không chỉ nằm ở tài khoản còn hiệu lực mà còn ở khả năng phát hiện. Một quyền có phạm vi rộng nhưng log không đầy đủ làm tăng độ không chắc chắn khi điều tra.

### 3.3. Phân loại theo mức độ nội bộ

Tổ chức giả định dùng bốn mức:
- **Critical:** có nguy cơ tức thời gây hậu quả nghiêm trọng hoặc đã có dấu hiệu xâm phạm lớn.
- **High:** kiểm soát trọng yếu không hoạt động, phơi nhiễm đáng kể hoặc có thể ảnh hưởng dữ liệu/dịch vụ quan trọng.
- **Medium:** điểm yếu có phạm vi giới hạn, có kiểm soát bù đắp đáng tin cậy.
- **Low:** sai lệch nhỏ, tác động hạn chế và dễ khắc phục.

Finding hiện ở mức High do tài khoản còn hiệu lực sau nhu cầu, phạm vi quyền quản trị và thiếu log. Nếu điều tra phát hiện hành động bất thường, dữ liệu bị truy cập trái phép hoặc dấu hiệu xâm nhập, sự kiện cần được chuyển sang quy trình incident response tương ứng. Audit finding và security incident có thể liên quan nhưng là hai luồng quản lý khác nhau.

## 4. Hành động kiểm soát tức thời

Trong khi điều tra nguyên nhân, tổ chức cần giảm phơi nhiễm. Các hành động tức thời nhằm giới hạn rủi ro và bảo vệ bằng chứng; chúng không thay thế khắc phục nguyên nhân gốc.

### 4.1. Containment trong case study

Nhóm thực hiện:
1. Xác nhận tài khoản còn hoạt động và người/đơn vị sở hữu.
2. Kiểm tra có phiên truy cập đang mở hay không.
3. Thu hồi quyền của tài khoản không còn nhu cầu; nếu cần duy trì hỗ trợ khẩn cấp, tạo tài khoản có thời hạn và phạm vi tối thiểu theo phê duyệt mới.
4. Thu hồi hoặc xoay vòng thông tin xác thực có nguy cơ bị lộ.
5. Kiểm tra và lưu log hiện có trước khi thay đổi cấu hình.
6. Bật giám sát bổ sung đối với hoạt động quản trị.
7. Hạn chế truy cập từ xa theo nguồn, thời gian và ticket.
8. Thông báo cho nhà cung cấp về thay đổi và yêu cầu xác nhận nhân sự được phép truy cập.

### 4.2. Bảo toàn bằng chứng

Trước khi vô hiệu hóa hoặc thay đổi tài khoản, nhóm ghi lại:
- Trạng thái tài khoản và nhóm quyền.
- Người phê duyệt và ticket liên quan.
- Thời điểm cấp quyền, lần đăng nhập gần nhất và nguồn truy cập.
- Nhật ký hệ thống, cổng truy cập và nền tảng.
- Cấu hình chuyển log và thời gian bị thiếu.
- Các thay đổi được thực hiện trong quá trình containment.

Bằng chứng được lưu trong kho có kiểm soát truy cập, ghi nguồn, thời điểm thu thập và người chịu trách nhiệm. Nếu có dấu hiệu điều tra bảo mật, việc bảo toàn được phối hợp với đội incident response và chức năng có thẩm quyền.

### 4.3. Không làm gián đoạn hỗ trợ trọng yếu

Nếu nhà cung cấp đang chịu trách nhiệm hỗ trợ hệ thống quan trọng, thu hồi toàn bộ quyền có thể tạo rủi ro vận hành. Tổ chức cần:
- Xác định dịch vụ nào phụ thuộc vào quyền hỗ trợ.
- Chỉ duy trì quyền cần thiết trong thời gian ngắn.
- Dùng tài khoản cá nhân, không dùng tài khoản chia sẻ.
- Bắt buộc MFA và phê duyệt từng phiên nếu nền tảng hỗ trợ.
- Giám sát phiên và ghi lại hành động.
- Xác định người nội bộ giám sát và thời điểm hết hạn.
- Chuẩn bị phương án hỗ trợ thay thế.

Quyền tạm thời phải có ngày hết hiệu lực và owner. Không nên để một biện pháp khẩn cấp trở thành cấu hình thường trực.

## 5. Phân tích nguyên nhân gốc

Sau khi giảm phơi nhiễm, nhóm cần tìm hiểu vì sao kiểm soát không hoạt động. Nếu chỉ xóa tài khoản hiện tại mà không sửa quy trình, các tài khoản khác có thể tiếp tục tồn tại sau khi ticket đóng.

### 5.1. Phân tích 5 Whys

**Vấn đề:** Tài khoản nhà cung cấp vẫn có quyền đặc quyền sau khi công việc hỗ trợ hoàn tất.

1. Vì sao quyền chưa bị thu hồi? Vì ticket đóng không kích hoạt thao tác thu hồi.
2. Vì sao ticket đóng không kích hoạt thu hồi? Vì hệ thống ticket và hệ thống IAM chưa tích hợp bước thu hồi.
3. Vì sao quy trình vẫn dựa vào thao tác thủ công? Vì owner cấp quyền và người xác nhận hoàn tất chưa được phân định rõ.
4. Vì sao trách nhiệm chưa rõ? Vì quy trình quản lý nhà cung cấp tập trung vào phê duyệt cấp quyền, chưa quy định rõ trách nhiệm thu hồi và xác minh.
5. Vì sao quy trình chưa bao phủ vòng đời quyền? Vì thiết kế kiểm soát ban đầu chưa được rà soát sau khi mô hình hỗ trợ từ xa và số lượng nhà cung cấp tăng.

Kết luận sơ bộ: nguyên nhân không chỉ là nhân viên quên thu hồi. Quy trình, tích hợp hệ thống, trách nhiệm và giám sát chưa bảo đảm việc thu hồi được thực hiện và xác minh.

### 5.2. Phân tích nguyên nhân log không đầy đủ

- Một thành phần quản trị được cấu hình chuyển log thủ công.
- Không có cảnh báo khi nguồn log ngừng gửi.
- Kiểm tra định kỳ tập trung vào việc SIEM hoạt động, chưa kiểm tra tính đầy đủ của từng nguồn.
- Owner kỹ thuật của nguồn log không được ghi trong danh mục.
- Tiêu chí nghiệm thu tích hợp log chưa có kiểm tra liên tục.

Nguyên nhân hệ thống là thiếu kiểm soát về tính đầy đủ và sức khỏe của nguồn log, không chỉ là một cấu hình bị bỏ sót.

### 5.3. Xem xét yếu tố góp phần

Nhóm ghi nhận:
- Ticket có trường “ngày kết thúc” nhưng không có trạng thái xác nhận thu hồi.
- Nhà cung cấp dùng nhiều nhân sự luân phiên.
- Quyền được cấp theo nhóm thay vì từng cá nhân trong một số trường hợp.
- Báo cáo rà soát quyền không bao gồm tài khoản truy cập từ xa.
- Không có chỉ số theo dõi thời gian từ đóng ticket đến thu hồi quyền.
- Hợp đồng có điều khoản bảo mật chung nhưng chưa quy định đủ chi tiết việc thông báo thay đổi nhân sự và thu hồi truy cập.

Các yếu tố này giúp xác định phạm vi hành động rộng hơn một tài khoản cụ thể.

### 5.4. Xác minh giả thuyết

Mỗi nguyên nhân cần được kiểm tra bằng bằng chứng:
- Cấu hình workflow ticket.
- Log IAM và cổng truy cập.
- Quy trình đã phê duyệt.
- Hồ sơ phân công trách nhiệm.
- Mẫu ticket và kết quả rà soát quyền.
- Hợp đồng và danh sách nhân sự nhà cung cấp.
- Cấu hình pipeline log và cảnh báo.

Nếu bằng chứng chưa đủ, ghi nguyên nhân ở trạng thái giả thuyết và giao hành động điều tra. Không trình bày giả thuyết như kết luận đã xác minh.

## 6. Xây dựng Corrective Action Plan

Corrective Action Plan (CAP) chuyển finding thành các hành động có owner, thời hạn và tiêu chí hoàn thành. Kế hoạch cần xử lý hiện trạng, nguyên nhân và phạm vi tương tự.

### 6.1. Ba lớp hành động

**Khắc phục ngay (correction/containment):**
- Thu hồi tài khoản đang tồn tại ngoài nhu cầu.
- Rà soát toàn bộ tài khoản nhà cung cấp có quyền đặc quyền.
- Bổ sung giám sát tạm thời cho nguồn log chưa đầy đủ.

**Hành động khắc phục nguyên nhân (corrective action):**
- Tích hợp ticket với IAM để tạo yêu cầu thu hồi.
- Thiết lập thời hạn tự hết hiệu lực cho quyền hỗ trợ.
- Xác định owner phê duyệt và xác minh thu hồi.
- Tạo cảnh báo khi nguồn log ngừng gửi hoặc thiếu dữ liệu.

**Phòng ngừa tái diễn và cải tiến (preventive/systemic action):**
- Chuẩn hóa quy trình vòng đời quyền nhà cung cấp.
- Cập nhật hợp đồng và quy trình onboarding/offboarding.
- Rà soát tài khoản đặc quyền theo chu kỳ.
- Mở rộng kiểm soát sang các hệ thống khác có mô hình hỗ trợ tương tự.
- Đào tạo IT, service owner và vendor manager.
- Đưa chỉ số quyền tồn tại sau ticket đóng vào dashboard.

### 6.2. Kế hoạch hành động minh họa

| ID | Hành động | Owner | Hạn giả định | Bằng chứng hoàn thành | Ưu tiên |
| --- | --- | --- | --- | --- | --- |
| CAP-01 | Thu hồi tài khoản không còn nhu cầu và xác minh phiên hoạt động | IAM Owner | 1 ngày | IAM log, ảnh chụp trạng thái, ticket | Khẩn cấp |
| CAP-02 | Rà soát 100% tài khoản đặc quyền của nhà cung cấp | IT Operations Manager | 5 ngày | Danh sách tài khoản, owner, quyền và kết quả xử lý | Cao |
| CAP-03 | Bổ sung thời hạn tự hết hiệu lực và workflow thu hồi | IAM Product Owner | 30 ngày | Cấu hình, test case và log kiểm thử | Cao |
| CAP-04 | Xác định owner cho mọi nguồn log và cảnh báo mất nguồn | SIEM Owner | 20 ngày | Danh mục nguồn, rule cảnh báo và kết quả test | Cao |
| CAP-05 | Cập nhật quy trình hỗ trợ từ xa và phân công RACI | Vendor Manager | 25 ngày | Quy trình được phê duyệt, RACI | Cao |
| CAP-06 | Rà soát điều khoản và danh sách nhân sự nhà cung cấp | Procurement/Legal | 30 ngày | Phụ lục hoặc xác nhận hợp đồng, danh sách được duyệt | Trung bình |
| CAP-07 | Đào tạo nhóm vận hành và service owner | IT Manager | 40 ngày | Nội dung, danh sách và kết quả đánh giá | Trung bình |
| CAP-08 | Kiểm tra hiệu lực sau hai chu kỳ hỗ trợ | Internal Control Owner | 60 ngày | Kết quả lấy mẫu độc lập và báo cáo | Cao |

Thời hạn trong bảng chỉ để minh họa. Tổ chức cần đặt hạn theo mức độ rủi ro, nguồn lực và nghĩa vụ thực tế.

### 6.3. Tiêu chí hành động tốt

Mỗi action cần:
- Mô tả rõ vấn đề và kết quả mong đợi.
- Một owner chịu trách nhiệm cuối cùng.
- Nguồn lực và quyền hạn phù hợp.
- Ngày đến hạn và mốc trung gian.
- Bằng chứng phải tạo ra.
- Người xác minh độc lập hoặc có thẩm quyền phù hợp.
- Tiêu chí hiệu lực, không chỉ tiêu chí hoàn thành.
- Cách xử lý nếu quá hạn hoặc không đạt.

### 6.4. Không dùng hành động hình thức

Các hành động như “nhắc nhở nhân viên”, “tăng cường chú ý” hoặc “rà soát lại quy trình” thường chưa đủ nếu không chỉ rõ thay đổi cụ thể. Đào tạo có thể cần thiết nhưng không thay thế kiểm soát kỹ thuật tự động nếu nguyên nhân là quy trình phụ thuộc thao tác thủ công.

## 7. Đánh giá rủi ro còn lại và quyết định quản lý

Trong thời gian hành động chưa hoàn tất, tổ chức cần hiểu residual risk và quyết định cách quản lý. Không nên coi việc audit đã ghi nhận finding là bằng chứng rủi ro đã được kiểm soát.

### 7.1. Liên kết finding với risk register

Finding có thể liên kết với một hoặc nhiều risk scenario:
- Tài khoản bên thứ ba duy trì quyền sau khi hết nhu cầu dẫn đến truy cập trái phép.
- Thiếu log làm chậm phát hiện và giảm khả năng điều tra.
- Quy trình quản lý nhà cung cấp không kiểm soát đầy đủ vòng đời truy cập.
- Phụ thuộc vào thao tác thủ công khiến kiểm soát dễ thất bại.

Risk Owner cần đánh giá khả năng, tác động, kiểm soát hiện có và mức residual risk. Finding ID và Risk ID nên được liên kết để tránh hai hệ thống theo dõi tách rời.

### 7.2. Phương án xử lý

Tổ chức có thể:
- **Avoid:** dừng hoặc thay đổi mô hình hỗ trợ từ xa nếu không thể kiểm soát phù hợp.
- **Mitigate:** tự động hóa cấp/thu hồi, giới hạn quyền và tăng giám sát.
- **Transfer/share:** phân bổ nghĩa vụ và trách nhiệm với nhà cung cấp qua hợp đồng, bảo hiểm hoặc cơ chế dịch vụ; trách nhiệm quản trị của tổ chức vẫn phải được xem xét.
- **Accept:** chấp nhận phần rủi ro còn lại trong phạm vi thẩm quyền, có lý do, thời hạn và điều kiện.

Trong case này, phương án chính là mitigate. Nếu cần duy trì quyền hỗ trợ trong thời gian chuyển đổi, quyền phải có phạm vi tối thiểu, thời hạn ngắn, MFA, phê duyệt theo phiên và giám sát tăng cường.

### 7.3. Khi nào cần chấp nhận rủi ro?

Chỉ cân nhắc chấp nhận khi:
- Rủi ro đã được mô tả và đánh giá.
- Biện pháp bổ sung đã được xem xét.
- Không có nghĩa vụ bắt buộc bị vi phạm.
- Người phê duyệt có thẩm quyền.
- Có owner, thời hạn và trigger đánh giá lại.
- Có biện pháp bù đắp trong thời gian chấp nhận.

Không được dùng “đã có kế hoạch khắc phục” để mặc nhiên chấp nhận rủi ro. Kế hoạch và quyết định chấp nhận là hai nội dung khác nhau.

### 7.4. Chuyển cấp

Cần chuyển cấp khi:
- Rủi ro vượt khẩu vị hoặc thẩm quyền của đơn vị.
- Có dấu hiệu truy cập trái phép hoặc ảnh hưởng dữ liệu.
- Hành động trọng yếu không thể hoàn tất đúng hạn.
- Nhà cung cấp không hợp tác hoặc không cung cấp bằng chứng.
- Có nghĩa vụ thông báo, điều tra hoặc bảo toàn dữ liệu.
- Các đơn vị không thống nhất về mức rủi ro hoặc phương án xử lý.

## 8. Phối hợp giữa các bên liên quan

Ứng phó finding cần phối hợp giữa đơn vị được kiểm toán, risk owner, control owner, audit, security, legal/privacy và nhà cung cấp. Mỗi bên có vai trò khác nhau.

### 8.1. Vai trò chính

| Vai trò | Trách nhiệm trong case |
| --- | --- |
| Business/System Owner | Chịu trách nhiệm về hệ thống và quyết định nghiệp vụ trong phạm vi |
| Finding Owner | Điều phối phản hồi và kế hoạch xử lý finding |
| Risk Owner | Đánh giá rủi ro, phương án xử lý và residual risk |
| Control Owner | Thiết kế/vận hành kiểm soát quyền và log |
| IAM/IT Operations | Thu hồi quyền, cấu hình IAM và vận hành |
| Security/SOC | Đánh giá dấu hiệu bất thường, log và khả năng sự cố |
| Vendor Manager | Quản lý nhân sự, quyền và nghĩa vụ nhà cung cấp |
| Legal/Privacy | Đánh giá nghĩa vụ hợp đồng, dữ liệu và thông báo |
| GRC | Liên kết finding, risk register, action tracking và báo cáo |
| Internal Audit | Làm rõ tiêu chí, xem xét phản hồi và xác minh closure theo vai trò độc lập |
| Executive Sponsor | Gỡ trở ngại và quyết định vấn đề vượt thẩm quyền |

### 8.2. RACI minh họa

| Hoạt động | System Owner | IAM/IT | Security | Vendor Manager | GRC | Internal Audit |
| --- | --- | --- | --- | --- | --- | --- |
| Tiếp nhận finding | A | I | I | I | R | C |
| Đánh giá rủi ro tức thời | A | R | R | C | C | I |
| Containment tài khoản | A | R | C | C | I | I |
| Điều tra log | C | R | A/R | C | I | I |
| Phân tích nguyên nhân | A | R | R | R | C | I |
| Xây dựng CAP | A | R | C | R | C | I |
| Chấp nhận residual risk | A theo thẩm quyền | C | C | C | C | I |
| Xác minh hiệu lực | C | R cung cấp bằng chứng | C | C | C | A/R theo kế hoạch audit |

R = Responsible (thực hiện), A = Accountable (chịu trách nhiệm cuối cùng), C = Consulted (được tham vấn), I = Informed (được thông báo). Ma trận thực tế cần điều chỉnh theo cơ cấu và quy chế. Internal Audit giữ tính độc lập; đơn vị được kiểm toán chịu trách nhiệm triển khai và cung cấp bằng chứng khắc phục.

### 8.3. Trao đổi với auditor

Phản hồi nên:
- Dùng đúng mã finding và tiêu chí.
- Nêu rõ phần đồng ý, phần cần làm rõ và bằng chứng hỗ trợ.
- Phân biệt hành động đã hoàn tất với hành động đang triển khai.
- Đưa owner và hạn có thể thực hiện.
- Báo cáo thay đổi hoặc rủi ro mới phát sinh.
- Không tuyên bố closure khi chưa đạt tiêu chí.

## 9. Quản lý tiến độ và bằng chứng

Action tracking cần giúp quản lý biết việc nào đang mở, ai chịu trách nhiệm, điều gì đang cản trở và liệu rủi ro có đang tăng không.

### 9.1. Trạng thái hành động

Có thể dùng:
- **Open:** đã ghi nhận nhưng chưa bắt đầu.
- **In progress:** đang thực hiện.
- **Pending evidence:** đã triển khai nhưng đang chờ bằng chứng.
- **Pending validation:** đã gửi bằng chứng và chờ xác minh.
- **Closed:** đáp ứng tiêu chí hoàn thành và hiệu lực đã được xác minh.
- **Overdue:** quá hạn, cần lý do và quyết định xử lý.
- **Reopened:** phát hiện lại vấn đề hoặc bằng chứng không đạt.

Trạng thái cần được định nghĩa thống nhất. Không nên cho phép owner tự chuyển sang Closed chỉ vì họ đã đánh dấu công việc hoàn tất.

### 9.2. Evidence matrix cho case study

| Yêu cầu | Bằng chứng | Người cung cấp | Cách xác minh |
| --- | --- | --- | --- |
| Tài khoản hết nhu cầu được thu hồi | IAM record, timestamp và ticket | IAM Owner | Đối chiếu tài khoản và thời điểm |
| Quyền mới có thời hạn | Cấu hình expiry và test result | IAM Product Owner | Kiểm tra cấu hình và thử hết hạn |
| Mọi quyền có owner | Danh mục tài khoản và owner | System Owner | Lấy mẫu và xác nhận với owner |
| Ticket đóng kích hoạt thu hồi | Workflow và audit log | ITSM Owner | Kiểm thử ticket mẫu |
| Log được chuyển đầy đủ | SIEM source status, heartbeat và event sample | SIEM Owner | So sánh nguồn và đích |
| Mất nguồn log tạo cảnh báo | Rule, alert và test evidence | SOC/SIEM | Thực hiện test có kiểm soát |
| Nhà cung cấp cập nhật nhân sự | Danh sách nhân sự và xác nhận hợp đồng | Vendor Manager | Đối chiếu danh sách được duyệt |
| Quy trình được truyền đạt | Quy trình, đào tạo và đánh giá | IT Manager | Kiểm tra mẫu và phỏng vấn |

### 9.3. Bằng chứng cần có chất lượng

Bằng chứng nên:
- Có nguồn và thời điểm rõ.
- Bao phủ đúng phạm vi finding.
- Có thể xác thực và truy xuất.
- Phản ánh hoạt động thực tế.
- Không bị chỉnh sửa không kiểm soát.
- Có owner và người xác minh.
- Được bảo vệ theo mức phân loại.

Ảnh chụp màn hình có thể hỗ trợ nhưng thường không đủ nếu không có timestamp, nguồn, phạm vi và khả năng đối chiếu. Log hệ thống, cấu hình, ticket và kết quả kiểm thử có thể bổ sung cho nhau.

### 9.4. Bảo vệ thông tin nhạy cảm

Hồ sơ audit có thể chứa tên tài khoản, địa chỉ truy cập, cấu hình bảo mật và thông tin lỗ hổng. Chỉ chia sẻ phần cần thiết cho auditor và người có thẩm quyền; dùng kho lưu trữ được kiểm soát và tuân thủ thời hạn lưu. Không gửi mật khẩu, token hoặc secrets trong phản hồi finding.

## 10. Xác minh và đóng finding

Closure là quyết định dựa trên tiêu chí và bằng chứng. Người thực hiện hành động không nên là người duy nhất xác nhận hiệu lực nếu quy trình yêu cầu kiểm tra độc lập.

### 10.1. Các lớp xác minh

**Xác minh thiết kế:** kiểm soát mới có được mô tả đầy đủ, có owner, phạm vi, trigger và tiêu chí không?

**Xác minh triển khai:** cấu hình, workflow, quyền, cảnh báo và quy trình đã được đưa vào môi trường thực tế chưa?

**Xác minh vận hành:** kiểm soát đã hoạt động qua đủ chu kỳ hoặc mẫu đại diện chưa?

**Xác minh hiệu lực:** kiểm soát có ngăn hoặc phát hiện đúng vấn đề đã nêu trong finding không? Có vấn đề tương tự ở hệ thống hoặc nhà cung cấp khác không?

### 10.2. Tiêu chí closure trong case

Finding chỉ được đề xuất đóng khi:
- Tài khoản tồn tại ngoài nhu cầu đã được xử lý.
- Danh sách tài khoản đặc quyền của nhà cung cấp đã được rà soát và có owner.
- Quyền được cấp theo thời hạn và có cơ chế thu hồi.
- Ticket đóng hoặc hết thời hạn dẫn đến thu hồi hoặc cảnh báo xử lý.
- Log quản trị được chuyển đầy đủ và có cảnh báo mất nguồn.
- Quy trình và RACI được phê duyệt, truyền đạt.
- Mẫu vận hành đủ chứng minh kiểm soát hoạt động.
- Residual risk được đánh giá và xử lý theo thẩm quyền.
- Bằng chứng có thể truy xuất và được người có thẩm quyền xem xét.

### 10.3. Kiểm tra mẫu sau triển khai

Sau khi workflow mới được triển khai, người xác minh chọn mẫu ticket mới trong hai chu kỳ hỗ trợ. Họ kiểm tra:
- Quyền được cấp đúng người và đúng phạm vi.
- Thời hạn được đặt.
- Khi ticket hoàn tất, quyền bị thu hồi hoặc có cảnh báo đến owner.
- Log được ghi nhận và chuyển về SIEM.
- Các trường hợp ngoại lệ có phê duyệt và thời hạn.

Nếu chỉ kiểm tra một ticket do đội triển khai tự chọn, bằng chứng có thể không đại diện. Cần xác định phương pháp chọn mẫu phù hợp với mức rủi ro và phạm vi.

### 10.4. Khi nào cần mở lại finding?

Có thể mở lại nếu:
- Bằng chứng không xác thực hoặc không đủ phạm vi.
- Kiểm soát mới không hoạt động như thiết kế.
- Tài khoản tương tự tiếp tục tồn tại.
- Log vẫn bị thiếu nhưng không có cảnh báo.
- Hành động được đóng trước khi vận hành đủ chu kỳ.
- Rủi ro tái diễn cho thấy nguyên nhân chưa được xử lý.

Việc mở lại cần ghi lý do, bằng chứng và owner xử lý tiếp theo.

## 11. Lịch trình xử lý minh họa

| Thời điểm | Hoạt động | Kết quả mong đợi |
| --- | --- | --- |
| Ngày 0 | Nhận finding, chỉ định owner, xác nhận phạm vi | Finding được đăng ký và có đầu mối |
| Ngày 1 | Thu hồi quyền ngoài nhu cầu, bảo toàn log | Phơi nhiễm tức thời được giảm |
| Ngày 2-5 | Rà soát tài khoản nhà cung cấp và đánh giá tác động | Xác định phạm vi và tài khoản cần xử lý |
| Ngày 5-10 | Phân tích nguyên nhân và thống nhất CAP | Nguyên nhân và kế hoạch có owner |
| Ngày 10-30 | Triển khai expiry, workflow và log monitoring | Kiểm soát được triển khai |
| Ngày 30-40 | Cập nhật quy trình, hợp đồng và đào tạo | Trách nhiệm được làm rõ |
| Ngày 40-60 | Theo dõi vận hành, lấy mẫu và xác minh | Có bằng chứng hiệu lực |
| Ngày 60+ | Đề xuất closure và cập nhật risk register | Finding được đóng hoặc có kế hoạch bổ sung |

Lịch trình là ví dụ, không phải SLA chung. Nếu hành động cần thời gian dài, tổ chức phải xác định biện pháp tạm thời, báo cáo tiến độ và xin quyết định gia hạn đúng thẩm quyền.

## 12. Báo cáo quản lý và giám sát

Lãnh đạo cần nhìn thấy tình trạng finding và phần rủi ro còn lại, không chỉ số lượng hành động đã đóng.

### 12.1. Nội dung báo cáo

- Mã finding, mức độ và phạm vi.
- Risk Owner, Finding Owner và Action Owner.
- Tình trạng containment.
- Nguyên nhân đã xác minh và nội dung còn chưa rõ.
- Residual risk và quyết định.
- Hành động đang mở, quá hạn và phụ thuộc.
- Bằng chứng đã có và bước xác minh tiếp theo.
- Vấn đề cần nguồn lực hoặc quyết định cấp cao.
- Khả năng tái diễn và finding tương tự ở đơn vị khác.

### 12.2. Chỉ số theo dõi

| Chỉ số | Ý nghĩa |
| --- | --- |
| Finding aging | Thời gian finding tồn tại từ ngày phát hành |
| Overdue action rate | Tỷ lệ hành động quá hạn |
| Repeat finding rate | Tỷ lệ finding lặp lại theo chủ đề hoặc nguyên nhân |
| Evidence acceptance rate | Tỷ lệ bằng chứng được chấp nhận sau lần nộp đầu |
| Closure validation pass rate | Tỷ lệ kiểm tra hiệu lực đạt |
| Time to contain | Thời gian từ khi nhận finding đến khi giảm phơi nhiễm tức thời |
| Risk exposure by severity | Tổng hợp residual risk theo mức độ |
| Exception expiry | Số ngoại lệ sắp hết hạn hoặc đã quá hạn |
| Cross-system remediation coverage | Mức bao phủ khắc phục trên các hệ thống tương tự |

Chỉ số cần có định nghĩa, mẫu số, nguồn, kỳ đo và owner. Tỷ lệ đóng finding cao không đồng nghĩa kiểm soát hiệu quả nếu các finding được đóng trước khi xác minh.

### 12.3. Chuyển cấp vấn đề quá hạn

Khi hành động quá hạn, quản lý cần xem:
- Lý do và phụ thuộc.
- Rủi ro trong thời gian chờ.
- Biện pháp bù đắp.
- Nguồn lực hoặc quyết định còn thiếu.
- Tác động đến cam kết audit.
- Có cần điều chỉnh phương án xử lý không.

Gia hạn phải có lý do, người phê duyệt, thời hạn mới và biện pháp tạm thời. Không nên gia hạn lặp lại mà không đánh giá lại residual risk.

## 13. Bài học quản trị từ case study

### 13.1. Finding là tín hiệu về hệ thống kiểm soát

Tài khoản chưa thu hồi là biểu hiện. Nguyên nhân nằm trong cách thiết kế quy trình, phân quyền, tích hợp và giám sát. Nếu chỉ sửa một tài khoản, rủi ro vẫn còn ở các tài khoản khác.

### 13.2. Phân biệt correction và corrective action

Thu hồi tài khoản là correction đối với trường hợp cụ thể. Tự động hóa thời hạn, liên kết ticket-IAM và xác định owner là corrective action xử lý nguyên nhân. Cần cả hai lớp.

### 13.3. Bằng chứng phải phản ánh hiệu lực

Ảnh chụp cấu hình cho thấy một thiết lập tồn tại, nhưng chưa chứng minh workflow hoạt động trong mọi tình huống. Cần kiểm tra mẫu, log và kết quả qua chu kỳ vận hành.

### 13.4. Audit và incident response cần phối hợp

Finding về quyền và log không tự động có nghĩa đã xảy ra xâm nhập. Tuy nhiên, nếu phát hiện hoạt động bất thường hoặc không thể loại trừ ảnh hưởng, cần kích hoạt quy trình điều tra sự cố. Hai quy trình có thể chạy song song và chia sẻ bằng chứng theo quyền.

### 13.5. Quản lý chịu trách nhiệm về quyết định

Security có thể đề xuất kiểm soát; IT có thể triển khai; GRC có thể theo dõi. System Owner và cấp quản lý có thẩm quyền vẫn phải quyết định cách xử lý rủi ro của hệ thống, bảo đảm nguồn lực và theo dõi kết quả.

### 13.6. Phạm vi khắc phục cần mở rộng theo nguyên nhân

Nếu nguyên nhân là quy trình chung, cần kiểm tra các hệ thống và nhà cung cấp khác đang dùng cùng quy trình. Không nên giới hạn CAP ở đúng tài khoản được audit lấy mẫu.

## 14. Những sai lầm thường gặp khi ứng phó finding

- **Phản bác finding theo phản xạ.** Không kiểm tra tiêu chí và bằng chứng trước khi phản hồi.
- **Chỉ sửa trường hợp được lấy mẫu.** Không xác định phạm vi vấn đề tương tự.
- **Nhầm finding với incident đã được xác nhận.** Kết luận về xâm nhập khi chưa có bằng chứng.
- **Coi chưa có dấu hiệu là không có rủi ro.** Bỏ qua giới hạn do log thiếu hoặc giám sát yếu.
- **Chỉ đóng ticket.** Không xử lý nguyên nhân quy trình hoặc công nghệ.
- **Đào tạo thay cho kiểm soát.** Dùng nhắc nhở để xử lý một lỗi có thể được tự động hóa.
- **Giao action không có owner.** Trách nhiệm bị phân tán giữa nhiều đơn vị.
- **Đặt hạn không khả thi.** Kế hoạch bị trễ và mất độ tin cậy.
- **Chấp nhận rủi ro không đúng thẩm quyền.** Đơn vị tự phê duyệt vấn đề vượt khẩu vị.
- **Gửi bằng chứng không đủ.** Không có timestamp, phạm vi hoặc nguồn xác thực.
- **Để người thực hiện tự đóng finding.** Không có xác minh độc lập khi cần.
- **Đóng trước khi kiểm tra vận hành.** Kiểm soát mới chưa được chứng minh qua chu kỳ.
- **Không cập nhật risk register.** Finding và rủi ro tồn tại ở hai nơi không liên kết.
- **Không báo cáo quá hạn.** Lãnh đạo không biết rủi ro còn tồn tại.
- **Không chia sẻ bài học.** Điểm yếu tương tự vẫn còn ở các đơn vị khác.

## 15. Tự kiểm tra khả năng ứng phó audit gap

Khi nhận một finding, nhóm xử lý có thể dùng các câu hỏi sau:

1. Finding có mã, tiêu chí, hiện trạng, nguyên nhân và tác động rõ không?
2. Bằng chứng audit có nguồn, thời điểm và phạm vi xác định không?
3. Đơn vị đã phân biệt dữ kiện đã xác minh với giả thuyết chưa?
4. Có rủi ro tức thời cần containment không?
5. Có cần phối hợp incident response, privacy hoặc legal không?
6. Finding Owner, Risk Owner và Action Owner đã được chỉ định chưa?
7. Nguyên nhân có được phân tích ở cấp quy trình và hệ thống không?
8. CAP có xử lý hiện trạng, nguyên nhân và phạm vi tương tự không?
9. Mỗi action có hạn, nguồn lực và tiêu chí hiệu lực không?
10. Residual risk có được đánh giá và phê duyệt đúng thẩm quyền không?
11. Bằng chứng có thể truy xuất và đủ phạm vi không?
12. Có người xác minh độc lập hoặc phù hợp không?
13. Việc kiểm tra sau triển khai có đủ chu kỳ và mẫu không?
14. Finding, risk register và control register có được liên kết không?
15. Bài học có được áp dụng cho hệ thống hoặc nhà cung cấp tương tự không?

Nếu câu trả lời chưa rõ, cần ghi nhận khoảng trống, owner và thời hạn xử lý. Không nên tuyên bố finding đã được khắc phục chỉ vì kế hoạch hành động đã được phê duyệt.

## Kết luận

Khi audit phát hiện gap, tổ chức cần tiếp nhận finding một cách khách quan, xác nhận tiêu chí và bằng chứng, đánh giá rủi ro tức thời, áp dụng containment phù hợp, phân tích nguyên nhân và xây dựng kế hoạch khắc phục có thể kiểm chứng. Việc xử lý cần phân biệt sửa lỗi hiện tại với hành động loại bỏ nguyên nhân và phòng ngừa tái diễn; đồng thời liên kết finding với risk register, control owner, residual risk và thẩm quyền chấp nhận.

Một finding chỉ nên được đóng khi hành động đã được triển khai, bằng chứng bao phủ đúng phạm vi và hiệu lực kiểm soát được xác minh theo tiêu chí đã thống nhất. Qua case study về quyền truy cập đặc quyền của nhà cung cấp, có thể thấy trách nhiệm không dừng ở IT hoặc Security: chủ sở hữu hệ thống, quản lý nhà cung cấp, GRC, lãnh đạo và kiểm toán đều có vai trò riêng. Khi các vai trò phối hợp, báo cáo trung thực và theo dõi hành động đến cùng, phát hiện audit trở thành cơ hội cải thiện hệ thống quản trị rủi ro và khả năng giải trình của tổ chức.
