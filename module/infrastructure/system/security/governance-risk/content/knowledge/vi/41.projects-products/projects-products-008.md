# Đóng risk sau go-live

Trong chương **Dự án và sản phẩm**, đóng risk sau go-live là quá trình rà soát, xác minh và quyết định trạng thái cuối cùng của các rủi ro đã được ghi nhận trong dự án hoặc quá trình phát triển sản phẩm sau khi giải pháp được đưa vào vận hành. Mục tiêu là bảo đảm rủi ro đã được xử lý đúng cách, phần rủi ro còn tồn tại có chủ sở hữu vận hành, biện pháp kiểm soát và cơ chế theo dõi rõ ràng, đồng thời hồ sơ phản ánh đúng trạng thái thực tế.

Trong module **SECURITY_GOVERNANCE_RISK**, việc đóng risk sau go-live kết nối quản trị dự án, quản trị sản phẩm, quản lý thay đổi, quản lý vận hành và quản trị rủi ro an toàn thông tin. Go-live là một mốc chuyển trạng thái của giải pháp, không tự động làm biến mất các rủi ro đã phát hiện. Một rủi ro có thể được đóng khi nguyên nhân đã được loại bỏ hoặc điều kiện rủi ro không còn tồn tại và có bằng chứng xác minh; có thể được chuyển giao sang vận hành nếu vẫn cần giám sát; hoặc được giữ ở trạng thái chấp nhận có thời hạn theo đúng thẩm quyền. Quyết định cần dựa trên tiêu chí đã thống nhất, có người chịu trách nhiệm và có thể truy nguyên.

## 1. Đóng risk sau go-live là gì?

**Go-live** là thời điểm hệ thống, sản phẩm, tính năng hoặc dịch vụ được đưa vào môi trường vận hành thực tế để phục vụ người dùng hoặc hoạt động kinh doanh. Sau go-live, dự án thường chuyển sang giai đoạn ổn định, bàn giao và kết thúc; sản phẩm tiếp tục được vận hành, bảo trì và phát triển theo vòng đời riêng.

**Đóng risk sau go-live (post-go-live risk closure)** là quá trình xem xét từng rủi ro trong risk register của dự án hoặc sản phẩm, đánh giá kết quả xử lý, xác minh bằng chứng và ghi nhận quyết định: đóng, chuyển giao, tiếp tục theo dõi, chấp nhận có điều kiện hoặc mở lại.

Hoạt động này trả lời các câu hỏi:
- Rủi ro ban đầu có còn tồn tại sau khi triển khai không?
- Biện pháp xử lý đã được triển khai đầy đủ và có hiệu lực chưa?
- Có bằng chứng cho thấy mức rủi ro đã giảm đến mức mục tiêu không?
- Rủi ro còn lại có cần được chuyển sang Risk Register vận hành hoặc sản phẩm không?
- Ai sẽ chịu trách nhiệm theo dõi sau khi nhóm dự án giải thể?
- Có điều kiện, thời hạn hoặc trigger nào cần rà soát lại?
- Ai có thẩm quyền phê duyệt đóng hoặc chấp nhận phần rủi ro còn lại?

Đóng risk là một quyết định quản trị dựa trên bằng chứng. Cập nhật trường trạng thái trong công cụ quản lý dự án chỉ là thao tác ghi nhận quyết định đã được xác minh.

## 2. Vì sao phải rà soát risk sau go-live?

Trong dự án, rủi ro thường được nhận diện khi thiết kế, phát triển, kiểm thử hoặc chuẩn bị phát hành. Một số biện pháp chỉ có thể được đánh giá đầy đủ khi hệ thống chạy trong môi trường thực tế. Một số rủi ro khác chỉ xuất hiện khi có người dùng, dữ liệu thật, tải thực tế hoặc phụ thuộc vận hành.

Rà soát sau go-live giúp:
1. Xác nhận các hành động giảm thiểu trước phát hành đã hoàn thành.
2. Phát hiện rủi ro mới hoặc thay đổi mức độ rủi ro khi vận hành thật.
3. Xác minh các kiểm soát kỹ thuật và quy trình hoạt động trong production.
4. Chuyển trách nhiệm cho đúng đội vận hành, sản phẩm hoặc chủ sở hữu nghiệp vụ.
5. Tránh thất lạc rủi ro khi dự án đóng hoặc nhân sự dự án chuyển công việc.
6. Bảo đảm các ngoại lệ, khoản nợ kỹ thuật và hành động còn mở có kế hoạch.
7. Tạo cơ sở cho post-implementation review, audit và cải tiến sản phẩm.
8. Cập nhật Risk Register doanh nghiệp theo mức rủi ro thực tế.

Nếu không có bước này, nhóm dự án có thể đánh dấu tất cả risk là “Closed” khi dự án kết thúc, trong khi các lỗ hổng, quyền truy cập, thiếu giám sát hoặc phụ thuộc nhà cung cấp vẫn tồn tại. Khi đó, tổ chức mất khả năng theo dõi và không rõ ai có trách nhiệm xử lý tiếp.

## 3. Phân biệt risk, issue, action và decision

Cần phân biệt các đối tượng để không đóng nhầm một rủi ro chỉ vì đã xử lý một sự kiện hoặc hoàn thành một ticket.

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Risk | Sự kiện không chắc chắn có thể ảnh hưởng đến mục tiêu trong tương lai | Tài khoản đặc quyền có thể bị lạm dụng do thiếu MFA |
| Issue | Vấn đề đã xảy ra hoặc đang tồn tại | Một tài khoản production đang không bật MFA |
| Action | Công việc cụ thể để xử lý risk hoặc issue | Bật MFA, thu hồi quyền không cần thiết và kiểm tra lại |
| Decision | Quyết định có thẩm quyền về cách xử lý | Chấp nhận rủi ro tạm thời đến khi nhà cung cấp hỗ trợ MFA |
| Control | Cơ chế giảm khả năng xảy ra hoặc tác động | Chính sách MFA, PAM và rà soát quyền |
| Evidence | Thông tin chứng minh trạng thái hoặc hiệu lực | Cấu hình IAM, log xác thực và biên bản kiểm tra |

Một issue được khắc phục có thể làm giảm một risk, nhưng chưa chắc risk đã biến mất. Ví dụ, một tài khoản bị cấu hình sai đã được sửa; nguy cơ cấu hình sai vẫn có thể tái diễn nếu quy trình cấp quyền và giám sát chưa được cải thiện.

## 4. Phân biệt đóng, chuyển giao và chấp nhận risk

Ba quyết định thường bị nhầm lẫn:

| Quyết định | Khi nào phù hợp | Trạng thái sau quyết định |
|---|---|---|
| Đóng (Closed) | Điều kiện rủi ro không còn tồn tại hoặc đã được xử lý đến mức đáp ứng tiêu chí đóng; có bằng chứng xác minh | Risk được đóng, lưu lịch sử |
| Chuyển giao (Transferred / Handover) | Rủi ro vẫn tồn tại và cần được quản lý trong vận hành hoặc sản phẩm | Risk được tạo/cập nhật trong register vận hành với owner và lịch theo dõi |
| Chấp nhận (Accepted) | Rủi ro còn lại được cấp có thẩm quyền chấp nhận trong giới hạn cho phép | Risk vẫn được theo dõi theo điều kiện và thời hạn; không tự động thành Closed |

Chuyển giao không có nghĩa là chuyển trách nhiệm rồi xóa khỏi hồ sơ dự án. Cần có người nhận, xác nhận, mã risk vận hành và liên kết giữa hai hồ sơ.

Chấp nhận risk cũng không đồng nghĩa rủi ro đã được loại bỏ. Nếu có thời hạn, điều kiện hoặc biện pháp bù đắp, các nội dung này cần được theo dõi đến khi được đánh giá lại. Chấp nhận nội bộ không thay thế nghĩa vụ pháp lý hoặc hợp đồng bắt buộc.

## 5. Các nhóm risk thường gặp sau go-live

Đối với dự án và sản phẩm trong lĩnh vực công nghệ và an toàn thông tin, các nhóm rủi ro thường gồm:

| Nhóm | Ví dụ risk sau go-live |
|---|---|
| Identity and access | Tài khoản đặc quyền, tài khoản dịch vụ hoặc quyền nhà cung cấp chưa được rà soát |
| Vulnerability and patching | Lỗ hổng còn mở, bản vá chưa triển khai hoặc chưa xác minh |
| Secure configuration | Cấu hình production chưa đồng nhất với baseline đã duyệt |
| Data protection | Dữ liệu nhạy cảm được ghi vào log hoặc lưu giữ quá thời hạn |
| Privacy | Luồng dữ liệu hoặc mục đích xử lý thực tế khác với đánh giá trước triển khai |
| Logging and monitoring | Nguồn log chưa đầy đủ, cảnh báo chưa được xử lý hoặc thiếu trực ca |
| Incident response | Runbook, đầu mối hoặc cơ chế phối hợp chưa được kiểm thử |
| Backup and recovery | Backup chạy nhưng restore chưa được kiểm chứng theo mục tiêu |
| Availability and capacity | Tải thực tế vượt dự báo, có điểm lỗi đơn hoặc thiếu dự phòng |
| Third-party dependency | Nhà cung cấp hoặc nhà thầu phụ chưa hoàn tất thẩm định |
| Change and release | Quy trình hotfix, rollback hoặc phê duyệt thay đổi chưa ổn định |
| Compliance | Nghĩa vụ hoặc evidence chưa được ánh xạ đầy đủ |
| Operational readiness | Thiếu tài liệu, quyền vận hành, nhân lực hoặc đào tạo |
| Technical debt | Biện pháp tạm thời hoặc thành phần lỗi thời còn tồn tại |

Danh sách này hỗ trợ rà soát, không thay thế risk assessment cụ thể. Mỗi risk cần được diễn đạt theo nguyên nhân, sự kiện và hậu quả để có thể xác định kiểm soát và tiêu chí đóng.

## 6. Điều kiện cần có trước khi đóng risk

Trước khi xem xét đóng, cần kiểm tra các điều kiện chung:
- Risk statement và phạm vi ban đầu được ghi rõ.
- Risk owner và người chịu trách nhiệm xử lý được xác định.
- Hành động xử lý đã hoàn thành hoặc có quyết định thay thế hợp lệ.
- Kiểm soát liên quan đã được triển khai trong đúng môi trường và phạm vi.
- Evidence có nguồn, thời điểm, phiên bản và kết quả xác minh.
- Residual risk đã được đánh giá lại.
- Tiêu chí chấp nhận và đóng đã được đáp ứng.
- Không còn action bắt buộc hoặc phụ thuộc chưa được giải quyết.
- Các bên vận hành đã nhận thông tin nếu risk còn ảnh hưởng sau go-live.
- Risk Register, issue log, change record và hồ sơ liên quan được cập nhật.

Không phải risk nào cũng cần tất cả loại evidence giống nhau. Mức xác minh cần tương xứng với mức độ rủi ro, loại kiểm soát, nghĩa vụ và mục tiêu dự án. Với risk nghiêm trọng hoặc kiểm soát trọng yếu, nên có reviewer độc lập phù hợp.

## 7. Thiết lập tiêu chí đóng risk từ sớm

Tiêu chí đóng nên được thống nhất khi risk được ghi nhận hoặc khi kế hoạch xử lý được phê duyệt, thay vì đợi đến cuối dự án mới xác định.

Một tiêu chí tốt cần:
- Có thể kiểm chứng bằng evidence.
- Nêu rõ phạm vi hệ thống, dữ liệu, người dùng hoặc môi trường.
- Xác định kết quả mong đợi.
- Nêu thời gian hoặc số chu kỳ quan sát nếu cần.
- Xác định ai xác minh và ai phê duyệt.
- Phân biệt tiêu chí đóng với tiêu chí chuyển giao.
- Có điều kiện mở lại nếu trigger xuất hiện.

Ví dụ, risk “log truy cập đặc quyền không được giám sát đầy đủ” có thể có tiêu chí đóng:
1. Tất cả hệ thống production trong phạm vi gửi log đến SIEM.
2. Các loại sự kiện đặc quyền cần thiết được thu thập và đồng bộ thời gian.
3. Rule cảnh báo được kiểm thử bằng sự kiện mô phỏng được phê duyệt.
4. SOC xác nhận nhận cảnh báo và có runbook xử lý.
5. Evidence kiểm tra nguồn log và kết quả kiểm thử được lưu.
6. Security owner và operations owner xác nhận bàn giao.

Nếu chỉ bật kết nối SIEM mà chưa kiểm tra dữ liệu và cảnh báo, tiêu chí chưa đạt.

## 8. Quy trình đóng risk sau go-live

Một quy trình có thể triển khai theo các bước:

~~~mermaid
flowchart TD
    A["Lập danh sách risk của dự án/sản phẩm"] --> B["Rà soát sau go-live"]
    B --> C["Xác minh action và evidence"]
    C --> D["Đánh giá lại residual risk"]
    D --> E{"Risk đã đáp ứng tiêu chí đóng?"}
    E -->|Có| F["Reviewer xác minh và phê duyệt đóng"]
    E -->|Chưa, cần BAU| G["Chuyển giao risk sang vận hành"]
    E -->|Chưa, cần chấp nhận| H["Trình phê duyệt risk acceptance"]
    E -->|Chưa, cần xử lý tiếp| I["Mở action và kế hoạch khắc phục"]
    F --> J["Cập nhật register và lưu audit trail"]
    G --> J
    H --> J
    I --> J
    J --> K["Theo dõi trigger và post-implementation review"]
~~~

### Bước 1: Chốt danh sách risk

Thu thập risk từ Project Risk Register, Product Risk Register, security assessment, threat model, privacy assessment, penetration test, vulnerability register, issue log, change log và các quyết định trong quá trình triển khai.

Kiểm tra mã định danh, risk statement, owner, trạng thái, hành động và liên kết. Loại bỏ bản ghi trùng chỉ sau khi xác minh quan hệ và giữ lại lịch sử.

### Bước 2: Xác định phạm vi rà soát

Làm rõ phiên bản hoặc release đã go-live, môi trường, đơn vị, nhóm người dùng, dữ liệu và thời gian quan sát. Nếu triển khai theo từng đợt, cần ghi rõ đợt nào đã hoàn tất và đợt nào còn nằm ngoài phạm vi.

### Bước 3: Đối chiếu action với kết quả thực tế

Kiểm tra từng action đã hoàn thành, còn mở, bị hoãn hoặc được thay thế. Ticket đóng không tự chứng minh kết quả; cần kiểm tra cấu hình, quy trình hoặc hoạt động thực tế.

### Bước 4: Thu thập và xác minh evidence

Đánh giá nguồn, kỳ, phạm vi, tính đầy đủ và khả năng truy nguyên. Với kiểm soát tự động, xem cấu hình và log; với kiểm soát thủ công, xem hồ sơ thực hiện và người xác nhận; với kiểm soát phụ thuộc nhà cung cấp, kiểm tra báo cáo và bằng chứng có phạm vi phù hợp.

### Bước 5: Đánh giá lại risk

Xác định threat, vulnerability, likelihood, impact và hiệu lực kiểm soát sau triển khai. Cập nhật inherent risk nếu bối cảnh thay đổi và tính residual risk theo phương pháp của tổ chức.

### Bước 6: Chọn quyết định

Chọn một trong các hướng: đóng, chuyển giao, chấp nhận có điều kiện, tiếp tục xử lý hoặc mở lại. Ghi căn cứ, người quyết định, ngày và điều kiện.

### Bước 7: Bàn giao cho vận hành hoặc product owner

Với risk còn tồn tại, xác nhận người nhận, register đích, SLA hoặc thời hạn, nguồn lực, biện pháp bù đắp và lịch rà soát. Người nhận cần xác nhận đã hiểu trách nhiệm.

### Bước 8: Phê duyệt và cập nhật hồ sơ

Reviewer kiểm tra tiêu chí và evidence. Người có thẩm quyền phê duyệt quyết định theo risk level. Cập nhật register, liên kết ticket, change record và hồ sơ bàn giao.

### Bước 9: Theo dõi sau quyết định

Theo dõi trigger, thời hạn chấp nhận, hành động vận hành và sự kiện có thể làm risk tăng. Nếu điều kiện thay đổi, mở lại risk hoặc tạo risk mới có liên kết.

## 9. Đánh giá residual risk sau triển khai

Residual risk là mức rủi ro còn lại sau khi tính đến các kiểm soát đã triển khai. Go-live có thể làm thay đổi cả likelihood và impact: hệ thống mới có thể giảm một số rủi ro nhưng cũng tạo bề mặt tấn công, dữ liệu và phụ thuộc mới.

Khi đánh giá lại, cần xem:
- Kiểm soát có thực sự hoạt động trong production không?
- Có đủ bằng chứng về phạm vi và thời gian không?
- Threat landscape hoặc mức phơi nhiễm đã thay đổi không?
- Có phát hiện mới từ telemetry, incident hoặc phản hồi người dùng không?
- Có phụ thuộc nhà cung cấp hoặc cấu hình thủ công chưa được tính không?
- Biện pháp bù đắp có hiệu lực và có owner không?
- Mức residual risk có nằm trong khẩu vị và hạn mức không?

Ví dụ, kiểm thử trước go-live không phát hiện lỗ hổng nghiêm trọng. Sau go-live, log cho thấy endpoint quản trị bị truy cập từ dải mạng rộng hơn dự kiến. Risk về truy cập trái phép cần được đánh giá lại theo bằng chứng thực tế; kết quả kiểm thử trước phát hành không đủ để kết luận risk đã đóng.

## 10. Khi nào đóng risk?

Có thể xem xét đóng khi một hoặc nhiều điều kiện sau được xác minh:
- Nguyên nhân hoặc điều kiện tạo risk đã được loại bỏ.
- Tài sản, dịch vụ hoặc hoạt động liên quan đã ngừng và việc ngừng được xác minh.
- Kiểm soát mới đã được triển khai và chứng minh hiệu lực theo tiêu chí.
- Risk statement không còn phù hợp vì bối cảnh thay đổi, và việc loại bỏ bản ghi đã được kiểm soát, liên kết sang hồ sơ thay thế.
- Một risk trùng đã được hợp nhất vào bản ghi chuẩn, giữ liên kết và lịch sử.

Không đóng risk chỉ vì:
- Dự án đã hết ngân sách hoặc kết thúc hợp đồng.
- Nhóm dự án đã giải thể.
- Ticket đã chuyển sang trạng thái Done.
- Risk owner rời tổ chức.
- Risk đã được đưa vào biên bản chấp nhận nhưng không có thẩm quyền.
- Không có sự cố nào xảy ra trong thời gian ngắn.
- Risk được chuyển sang đội vận hành nhưng chưa có người nhận.
- Dashboard cần giảm số lượng risk đang mở.

## 11. Khi nào phải chuyển risk sang vận hành?

Chuyển giao phù hợp khi risk còn tồn tại sau go-live và cần được quản lý như một phần của hoạt động thường xuyên hoặc vòng đời sản phẩm.

Các ví dụ:
- Lỗ hổng có biện pháp bù đắp và kế hoạch vá theo lịch vận hành.
- Tài khoản nhà cung cấp cần rà soát theo quý.
- Cảnh báo SIEM cần theo dõi liên tục.
- Rủi ro capacity cần theo dõi theo tải thực tế.
- Nhà cung cấp cloud có rủi ro phụ thuộc và cần rà soát assurance định kỳ.
- Một khoản technical debt đã được chấp thuận tạm thời và cần roadmap xử lý.
- Quyền truy cập dữ liệu cần rà soát khi nhân sự thay đổi.

Hồ sơ chuyển giao tối thiểu:
- Risk ID gốc và Risk ID vận hành.
- Risk statement, nguyên nhân và hậu quả.
- Phạm vi hệ thống, sản phẩm, dữ liệu và môi trường.
- Inherent và residual risk.
- Kiểm soát hiện tại và biện pháp bù đắp.
- Action còn mở, owner và hạn.
- Risk owner mới và control owner.
- Trigger, KRI, ngưỡng cảnh báo và lịch review.
- Điều kiện chấp nhận hoặc phê duyệt liên quan.
- Bằng chứng, liên kết ticket và quyết định bàn giao.

Cần có xác nhận của người nhận. Nếu chưa xác định được owner hoặc register đích, risk chưa được bàn giao hoàn tất và cần được escalation.

## 12. Quản lý risk acceptance sau go-live

Có trường hợp rủi ro còn lại chưa thể xử lý ngay do phụ thuộc nhà cung cấp, giới hạn kỹ thuật hoặc kế hoạch phát hành. Tổ chức có thể xem xét chấp nhận nếu quy định và hợp đồng cho phép, mức rủi ro nằm trong thẩm quyền và có biện pháp giám sát.

Một hồ sơ acceptance cần:
- Risk ID và risk statement.
- Inherent và residual risk.
- Lý do chưa xử lý.
- Các phương án đã xem xét.
- Tác động và nhóm chịu ảnh hưởng.
- Biện pháp bù đắp.
- Owner chịu trách nhiệm.
- Cấp phê duyệt và ngày quyết định.
- Ngày hết hạn hoặc ngày xem xét lại.
- Điều kiện làm mất hiệu lực quyết định.
- Kế hoạch giảm thiểu dài hạn.

Chấp nhận rủi ro không nên được dùng để trì hoãn vô thời hạn. Nếu quyết định hết hạn, cần đánh giá lại trước khi tiếp tục. Nếu phát sinh sự cố, thay đổi phạm vi hoặc tăng mức phơi nhiễm, cần xem xét lại ngay.

## 13. Bàn giao risk và control cho BAU

**BAU (Business as Usual)** là hoạt động vận hành thường xuyên sau khi dự án bàn giao. Việc chuyển risk sang BAU cần đi cùng việc chuyển giao kiểm soát và năng lực vận hành.

Các nội dung bàn giao:
- Mô tả risk và cách nhận diện.
- Control objective và control procedure.
- Tần suất, trigger và cửa sổ thực hiện.
- Người thực hiện, reviewer và approver.
- Hệ thống hoặc công cụ hỗ trợ.
- Runbook và hướng dẫn xử lý ngoại lệ.
- Bằng chứng cần lưu và vị trí lưu.
- SLA, KRI, threshold và cơ chế escalation.
- Phụ thuộc nhà cung cấp hoặc đội khác.
- Lịch review và điều kiện tái đánh giá.

Ví dụ, nhóm dự án triển khai rule cảnh báo đăng nhập bất thường. Bàn giao không chỉ là gửi file cấu hình. SOC cần biết mục tiêu rule, nguồn log, ngưỡng, cách triage, cách xử lý false positive, đầu mối escalation và cách ghi nhận evidence. Nếu thiếu các nội dung này, kiểm soát có thể tồn tại trên hệ thống nhưng không vận hành hiệu quả.

## 14. Bàn giao từ dự án sang product management

Đối với sản phẩm phát triển liên tục, risk không chỉ được chuyển sang BAU mà còn cần gắn với product backlog và roadmap.

Product owner cần biết:
- Risk nào ảnh hưởng đến người dùng và giá trị sản phẩm.
- Risk nào cần ưu tiên trong backlog.
- Risk nào là điều kiện phát hành hoặc giới hạn tính năng.
- Risk nào cần theo dõi bằng telemetry.
- Risk nào phụ thuộc quyết định kiến trúc hoặc nhà cung cấp.
- Risk nào cần review khi thay đổi tính năng hoặc dữ liệu.

Một risk có thể có action kỹ thuật trong backlog, nhưng việc đóng chỉ xảy ra khi tiêu chí được xác minh. Story hoàn thành không đồng nghĩa risk đã giảm nếu không có kết quả kiểm thử hoặc bằng chứng vận hành.

## 15. Post-implementation review và giai đoạn hypercare

Sau go-live, tổ chức thường có giai đoạn hypercare để theo dõi sát lỗi, hiệu năng, sự cố và phản hồi. Post-implementation review (PIR) đánh giá kết quả triển khai so với mục tiêu, giả định và tiêu chí ban đầu.

PIR có thể xem xét:
- Sự cố, lỗi và rollback.
- Mức tải và hiệu năng thực tế.
- Tình trạng kiểm soát bảo mật và quyền riêng tư.
- Kết quả backup, restore và giám sát.
- Mức đáp ứng SLA và trải nghiệm người dùng.
- Hành động dự án còn mở.
- Rủi ro mới hoặc thay đổi mức rủi ro.
- Chất lượng bàn giao và mức sẵn sàng của vận hành.
- Bài học và cải tiến cho release tiếp theo.

PIR không thay thế quy trình đóng risk. Kết quả PIR là đầu vào để xác minh, cập nhật hoặc tạo risk; mỗi quyết định vẫn cần owner, evidence và phê duyệt phù hợp.

## 16. Theo dõi risk trong giai đoạn ổn định

Trong thời gian hypercare hoặc stabilization, cần xác định thời lượng, tiêu chí thoát và cơ chế chuyển sang vận hành chuẩn. Các chỉ báo có thể gồm:
- Số incident theo mức độ.
- Tỷ lệ lỗi giao dịch hoặc yêu cầu thất bại.
- Tỷ lệ rollback hoặc hotfix.
- Tình trạng nguồn log và cảnh báo.
- Lỗ hổng nghiêm trọng còn mở.
- Tỷ lệ hoàn tất action sau go-live.
- Kết quả kiểm thử backup/restore.
- Tình trạng quyền đặc quyền và tài khoản nhà cung cấp.
- Mức sử dụng tài nguyên và capacity.
- Tình trạng phụ thuộc dịch vụ bên thứ ba.

Tiêu chí thoát hypercare cần được xác định trước, ví dụ không còn incident nghiêm trọng chưa có containment, các cảnh báo được phân công, runbook được vận hành và các risk còn lại có owner BAU. Không nên dùng một khoảng thời gian cố định làm tiêu chí duy nhất nếu chất lượng vận hành chưa ổn định.

## 17. Risk closure register và các trường dữ liệu

Một Risk Closure Register giúp quản lý quyết định sau go-live có cấu trúc.

| Trường | Mục đích |
|---|---|
| Risk ID | Mã risk gốc, giữ ổn định |
| Project/Product ID | Dự án hoặc sản phẩm liên quan |
| Release / Go-live date | Phiên bản và ngày triển khai |
| Risk statement | Nguyên nhân, sự kiện và hậu quả |
| Risk owner | Chủ sở hữu risk trước bàn giao |
| Treatment action | Hành động xử lý và trạng thái |
| Evidence reference | Liên kết bằng chứng |
| Initial rating | Mức risk ban đầu |
| Residual rating | Mức risk sau xử lý |
| Closure criteria | Điều kiện đóng đã thống nhất |
| Decision | Close, Transfer, Accept, Continue hoặc Reopen |
| Decision rationale | Căn cứ quyết định |
| New owner | Owner vận hành hoặc sản phẩm nếu chuyển giao |
| Target date / Review date | Hạn hành động hoặc ngày review |
| Approval | Người phê duyệt và thẩm quyền |
| Trigger / KRI | Điều kiện làm risk cần đánh giá lại |
| Linked operational risk ID | Mã risk vận hành liên kết |
| Closure date | Ngày quyết định đóng có hiệu lực |
| Audit trail | Người cập nhật, thời điểm và lịch sử |

Không nên xóa risk gốc khi chuyển sang vận hành. Giữ mã gốc và liên kết sang bản ghi mới giúp truy nguyên quyết định từ dự án đến vận hành.

## 18. Mẫu biên bản quyết định đóng risk

Mẫu sau có thể dùng làm cấu trúc tham khảo:

~~~yaml
risk_closure:
  risk_id: PRJ-SEC-042
  project_id: PAYMENTS-PLATFORM
  product_release: "2.4.0"
  go_live_date: "2026-10-15"
  risk_title: "Thiếu giám sát truy cập đặc quyền"
  decision: TRANSFERRED
  rationale: "Giám sát đã được triển khai nhưng cần vận hành liên tục"
  initial_rating: HIGH
  residual_rating: MEDIUM
  closure_criteria:
    - "Nguồn log production được xác nhận đầy đủ"
    - "Rule cảnh báo đã được kiểm thử"
    - "SOC đã tiếp nhận runbook và lịch trực"
  evidence:
    - "EV-SIEM-014"
    - "EV-RUNBOOK-009"
  receiving_owner: "Security Operations Manager"
  operational_risk_id: "OPS-SEC-018"
  review_date: "2027-01-15"
  approved_by: "CISO"
  status: TRANSFERRED
~~~

Đây là dữ liệu minh họa, không phải mẫu bắt buộc. Khi áp dụng, cần dùng mã định danh, tên vai trò và quy tắc trạng thái của tổ chức. Nếu quyết định là **CLOSED**, cần có căn cứ xác minh và ngày đóng; nếu là **ACCEPTED**, cần có thời hạn hoặc điều kiện review phù hợp.

## 19. Evidence cho quyết định đóng risk

Evidence phải hỗ trợ cả việc hoàn thành hành động lẫn hiệu lực của kiểm soát. Tùy risk, có thể cần:

| Loại risk | Evidence có thể dùng |
|---|---|
| Access control | Danh sách tài khoản, phê duyệt, cấu hình IAM/PAM, log và kết quả access review |
| Vulnerability | Báo cáo scan trước/sau, ticket, phiên bản bản vá và xác minh lại |
| Logging | Danh sách nguồn log, trạng thái ingestion, test event, alert và xác nhận SOC |
| Backup and recovery | Job history, restore test, kết quả đo RTO/RPO và biên bản diễn tập |
| Privacy/data | Data flow, cấu hình masking, retention rule, kết quả kiểm tra xóa và phê duyệt |
| Third party | Due diligence, hợp đồng, báo cáo assurance, xác nhận khắc phục và quyền audit |
| Availability | Load test, capacity report, failover test và monitoring |
| Secure release | Pipeline, kết quả kiểm thử, phê duyệt release và change record |

Evidence cần đúng môi trường, phiên bản và kỳ. Ảnh chụp cấu hình hiện tại có thể không chứng minh trạng thái tại thời điểm go-live. Nếu có biến đổi dữ liệu hoặc báo cáo, cần giữ nguồn gốc, bộ lọc và lịch sử xử lý.

## 20. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Project sponsor | Bảo đảm quyết định rủi ro phù hợp mục tiêu và thẩm quyền dự án |
| Project manager | Điều phối risk review, action, bàn giao và hồ sơ kết thúc |
| Product owner | Tiếp nhận risk liên quan roadmap, tính năng và người dùng |
| Risk owner | Đánh giá risk, đề xuất xử lý và chịu trách nhiệm theo dõi |
| Control owner | Xác nhận thiết kế, triển khai và hiệu lực kiểm soát |
| Security / GRC | Đánh giá rủi ro an toàn thông tin, tiêu chí và evidence |
| Operations owner | Nhận risk vận hành, runbook, monitoring và SLA |
| Service manager | Quản lý chất lượng dịch vụ, ổn định và phụ thuộc |
| QA / Test lead | Cung cấp kết quả kiểm thử và xác minh tiêu chí kỹ thuật |
| Change / Release manager | Xác nhận phiên bản, phê duyệt và hồ sơ go-live |
| Internal audit | Đánh giá độc lập theo kế hoạch và phạm vi được giao |
| Approver | Phê duyệt đóng, chuyển giao hoặc chấp nhận theo thẩm quyền |

Người thực hiện action không nên tự phê duyệt việc đóng risk nghiêm trọng nếu quy trình yêu cầu kiểm tra độc lập. Phân tách trách nhiệm giúp giảm xung đột lợi ích và tăng độ tin cậy của quyết định.

## 21. Tình huống cần mở lại risk

Một risk đã đóng có thể cần mở lại khi điều kiện ban đầu xuất hiện trở lại hoặc bằng chứng đóng không còn đúng.

Các trigger:
- Lỗ hổng tương tự xuất hiện ở phiên bản mới.
- Kiểm soát bị vô hiệu hóa hoặc cấu hình thay đổi.
- Incident cho thấy giả định risk trước đó không đúng.
- Nhà cung cấp hoặc nhà thầu phụ thay đổi.
- Dữ liệu, phạm vi hoặc nhóm người dùng mở rộng.
- KRI vượt ngưỡng.
- Kiểm tra định kỳ phát hiện kiểm soát không hoạt động.
- Hành động khắc phục không bền vững hoặc tái diễn.
- Có quy định hoặc nghĩa vụ mới làm thay đổi tiêu chí.

Khi mở lại, giữ lịch sử quyết định trước, ghi trigger, ngày phát hiện, owner và ảnh hưởng. Không xóa quyết định đóng cũ; cần có audit trail để hiểu vì sao risk được mở lại.

## 22. Ví dụ: đóng risk sau go-live cho nền tảng thanh toán

Một dự án triển khai nền tảng thanh toán trực tuyến đã go-live. Trong project risk register có risk: “Tài khoản đặc quyền của nhà cung cấp có thể truy cập production ngoài khung hỗ trợ được phê duyệt”.

### 22.1. Trạng thái trước go-live

Risk được đánh giá High vì:
- Nhà cung cấp có quyền quản trị từ xa.
- Một số tài khoản dùng chung trong giai đoạn triển khai.
- Chưa có cơ chế ghi nhận đầy đủ phiên truy cập.
- Quy trình thu hồi quyền sau mỗi đợt hỗ trợ chưa rõ.

Action trước go-live:
- Chuyển sang tài khoản định danh riêng.
- Bật MFA và PAM.
- Giới hạn quyền theo ticket và thời hạn.
- Ghi log phiên và gửi log về SIEM.
- Thiết lập quy trình phê duyệt truy cập khẩn cấp.

### 22.2. Xác minh sau go-live

Nhóm dự án và security kiểm tra:
- Danh sách tài khoản nhà cung cấp trong IAM/PAM.
- Cấu hình MFA và thời hạn quyền.
- Log phiên truy cập production.
- Ticket phê duyệt và đối chiếu với log.
- Kết quả kiểm thử cảnh báo truy cập ngoài khung.
- Quy trình thu hồi quyền và biên bản kiểm tra.

Kết quả cho thấy tài khoản dùng chung đã bị loại bỏ, MFA và PAM hoạt động, log được gửi đầy đủ trong phạm vi kiểm tra. Tuy nhiên, việc rà soát tài khoản và quyền nhà cung cấp cần tiếp tục theo chu kỳ vận hành.

### 22.3. Quyết định

Risk gốc không nên được đánh dấu Closed nếu nghĩa vụ rà soát và giám sát vẫn cần tiếp tục. Nhóm thực hiện:
- Đóng action triển khai tài khoản riêng, MFA, PAM và SIEM sau khi evidence đạt.
- Chuyển phần risk còn lại về Operational Risk Register.
- Giao Security Operations Manager làm owner.
- Thiết lập rà soát quyền theo chu kỳ và trigger khi thay đổi nhân sự nhà cung cấp.
- Liên kết Risk ID dự án với Risk ID vận hành.
- Yêu cầu owner vận hành xác nhận tiếp nhận và reviewer phê duyệt.

Nếu sau một giai đoạn vận hành, kiểm soát đã hoạt động ổn định và risk statement ban đầu không còn đúng, risk vận hành có thể được đánh giá và đóng theo quy trình riêng. Việc đóng đó cần dựa trên bằng chứng của kỳ vận hành tương ứng.

## 23. Chỉ số theo dõi post-go-live risk closure

| Chỉ số | Cách đo tham khảo | Ý nghĩa |
|---|---|---|
| Tỷ lệ risk được rà soát sau go-live | Risk đã được review / tổng risk thuộc phạm vi | Đo mức bao phủ |
| Tỷ lệ risk có quyết định rõ | Risk có close/transfer/accept/continue/reopen và căn cứ / tổng risk đã review | Đo chất lượng quyết định |
| Tỷ lệ risk chuyển giao có owner xác nhận | Risk transfer có owner nhận và register đích / tổng risk cần transfer | Đo chất lượng bàn giao |
| Tỷ lệ action quá hạn | Action quá hạn chưa hoàn tất / tổng action đang mở | Theo dõi tồn đọng |
| Tỷ lệ closure có evidence | Risk đóng có evidence được xác minh / tổng risk đóng | Đo độ tin cậy |
| Tỷ lệ risk mở lại | Risk đã đóng nhưng mở lại / tổng risk đã đóng trong kỳ | Phát hiện đóng sớm hoặc kiểm soát không bền |
| Tỷ lệ acceptance hết hạn | Risk acceptance hết hạn chưa review / tổng acceptance đến hạn | Theo dõi quyết định tạm thời |
| Tỷ lệ risk vận hành được liên kết | Risk chuyển giao có mã register vận hành liên kết / tổng risk chuyển giao | Đo khả năng truy nguyên |
| Thời gian xử lý closure | Thời gian từ go-live đến quyết định cuối cho risk | Theo dõi hiệu quả |
| Tỷ lệ PIR có cập nhật risk | PIR hoàn tất có cập nhật register / tổng PIR đến hạn | Đo tích hợp cải tiến |

Không nên tối ưu tỷ lệ đóng risk bằng cách chuyển tất cả sang trạng thái Closed. Cần báo cáo riêng risk đã đóng, chuyển giao, chấp nhận, còn xử lý và chưa đánh giá để phản ánh đúng phần trách nhiệm còn lại.

## 24. Những sai lầm thường gặp

- **Đóng tất cả risk khi dự án kết thúc:** bỏ qua rủi ro vẫn tồn tại trong vận hành.
- **Coi go-live là bằng chứng kiểm soát hoạt động:** chưa xác minh production.
- **Đóng risk vì ticket Done:** không kiểm tra kết quả và hiệu lực.
- **Không có tiêu chí đóng:** quyết định dựa trên cảm tính hoặc áp lực tiến độ.
- **Nhầm chuyển giao với đóng:** risk mất owner và không còn được theo dõi.
- **Chấp nhận risk vô thời hạn:** không có ngày review hoặc trigger.
- **Không đánh giá residual risk:** bỏ qua mức rủi ro sau triển khai.
- **Không chuyển hồ sơ và evidence:** đội vận hành không biết bối cảnh hoặc cách xử lý.
- **Không liên kết mã risk:** mất dấu vết từ dự án sang vận hành.
- **Người thực hiện tự duyệt:** giảm tính độc lập đối với risk quan trọng.
- **Không rà soát risk mới:** bỏ qua telemetry, incident và dữ liệu thực tế.
- **Không mở lại khi trigger xuất hiện:** tiếp tục dựa vào kết luận đã lỗi thời.
- **Không cập nhật Product Backlog:** rủi ro dài hạn không được ưu tiên xử lý.
- **Không theo dõi acceptance hết hạn:** biện pháp tạm thời trở thành trạng thái thường trực.

## 25. Checklist đóng risk sau go-live

Trước khi hoàn tất risk review, hãy kiểm tra:
1. Danh sách risk có bao phủ project register, security assessment, test, vulnerability và issue log không?
2. Phiên bản, release, môi trường và phạm vi go-live có được xác định rõ không?
3. Mỗi risk có owner, risk statement và tiêu chí đóng không?
4. Action đã hoàn thành có evidence xác minh trong đúng môi trường không?
5. Residual risk đã được đánh giá lại theo trạng thái thực tế chưa?
6. Quyết định Close, Transfer, Accept hoặc Continue có căn cứ và đúng thẩm quyền không?
7. Risk chuyển giao có owner vận hành xác nhận và register đích không?
8. Risk acceptance có lý do, biện pháp bù đắp, thời hạn và trigger không?
9. Các action còn mở có owner, deadline và cơ chế escalation không?
10. Runbook, monitoring, KRI và lịch review đã được bàn giao chưa?
11. Risk Register, Product Backlog, Issue Log và Change Record có được cập nhật liên kết không?
12. Reviewer phù hợp đã xác minh và phê duyệt chưa?
13. Có điều kiện mở lại risk và cách lưu audit trail không?
14. Kết quả PIR và hypercare đã được phản ánh vào risk register chưa?

## 26. Bài tập thực hành

Một sản phẩm quản lý hồ sơ khách hàng vừa go-live. Project Risk Register có ba risk:

- **R-01:** Tài khoản hỗ trợ của nhà cung cấp có quyền truy cập production lâu hơn thời gian cần thiết.
- **R-02:** Chưa xác minh khôi phục dữ liệu đạt RPO đã cam kết.
- **R-03:** Một cảnh báo SIEM chưa được tuning và có nhiều false positive.

Hãy lập quyết định sau go-live cho từng risk bằng cách:
1. Viết lại risk statement theo nguyên nhân, sự kiện và hậu quả.
2. Xác định evidence cần thu thập và tiêu chí đóng.
3. Đánh giá residual risk sau khi kiểm tra.
4. Chọn đóng, chuyển giao, chấp nhận có điều kiện hoặc tiếp tục xử lý.
5. Xác định owner, thời hạn, KRI/trigger và người phê duyệt.
6. Mô tả cách liên kết risk dự án với register vận hành.

Gợi ý: R-01 có thể đóng action thu hồi quyền cũ nhưng vẫn cần risk vận hành về rà soát quyền nhà cung cấp. R-02 chưa thể đóng nếu chưa có kết quả restore test phù hợp. R-03 có thể cần chuyển giao cho SOC/Security Operations với ngưỡng cảnh báo, runbook và thời hạn tuning.

Đóng risk sau go-live giúp bảo đảm các quyết định từ giai đoạn dự án tiếp tục có hiệu lực trong vận hành. Khi từng risk được xác minh bằng evidence, residual risk được đánh giá, quyết định đóng hoặc chuyển giao có owner và thẩm quyền rõ ràng, tổ chức tránh mất dấu các vấn đề an toàn thông tin sau phát hành và duy trì khả năng theo dõi, giải trình trong suốt vòng đời sản phẩm.
