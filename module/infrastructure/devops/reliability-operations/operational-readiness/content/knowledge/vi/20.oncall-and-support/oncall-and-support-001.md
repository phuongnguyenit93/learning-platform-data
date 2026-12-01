# Xác định khung giờ hỗ trợ phù hợp cam kết dịch vụ

Một dịch vụ có thể chạy liên tục 24 giờ mỗi ngày nhưng đội hỗ trợ không nhất thiết phải có nhân sự làm việc trực tiếp suốt 24 giờ. Ngược lại, một dịch vụ chỉ có lượng người dùng lớn trong giờ hành chính vẫn có thể cần người trực ngoài giờ nếu lỗi có thể làm mất dữ liệu, ảnh hưởng giao dịch hoặc vi phạm cam kết với khách hàng.

Khung giờ hỗ trợ cần được thiết kế dựa trên mức độ quan trọng của dịch vụ, cam kết hợp đồng, SLO, thời điểm khách hàng sử dụng, tác động của sự cố và khả năng tổ chức ca trực. Không nên chọn 24x7 chỉ vì đó là mô hình phổ biến, cũng không nên chọn giờ hành chính chỉ vì đội ngũ đang làm việc tại một múi giờ.

Trong Operational Readiness Review (ORR), nhóm cần chứng minh giờ tiếp nhận yêu cầu, giờ có người phản hồi, thời gian trực xử lý sự cố nghiêm trọng và tuyến escalation phù hợp với cam kết dịch vụ. Khung giờ phải có owner, lịch trực, phương án thay thế, ngày nghỉ và cơ chế bàn giao rõ ràng.

## 1. Phân biệt giờ dịch vụ và giờ hỗ trợ

Hai khái niệm thường bị nhầm lẫn:

- **Service hours:** khoảng thời gian dịch vụ được kỳ vọng hoạt động và phục vụ người dùng.
- **Support hours:** khoảng thời gian khách hàng có thể nhận được hỗ trợ từ một kênh hoặc đội ngũ cụ thể.

Một API thanh toán có thể phục vụ 24x7 trong khi đội hỗ trợ yêu cầu thông thường hoạt động 8x5. Tuy nhiên, sự cố nghiêm trọng làm thanh toán ngừng hoạt động có thể cần on-call 24x7.

Vì vậy, cần mô tả riêng:

1. Dịch vụ có được kỳ vọng hoạt động vào những giờ nào?
2. Khách hàng có thể gửi yêu cầu hỗ trợ vào những giờ nào?
3. Khi nào yêu cầu được con người tiếp nhận?
4. Khi nào có người chịu trách nhiệm phản hồi sự cố nghiêm trọng?
5. Những loại yêu cầu nào chỉ được xử lý trong giờ làm việc?
6. Điều gì xảy ra ngoài khung giờ hỗ trợ?

Không quảng bá dịch vụ là “24x7 support” nếu thực tế chỉ có hệ thống nhận ticket tự động ngoài giờ và nhân sự bắt đầu xử lý vào ngày làm việc kế tiếp. Tương tự, support 24x7 không có nghĩa mọi yêu cầu đều được giải quyết ngay lập tức.

## 2. Phân biệt tiếp nhận, phản hồi, khôi phục và giải quyết

Cam kết hỗ trợ thường chứa nhiều mốc thời gian khác nhau. Cần định nghĩa rõ để khách hàng và đội vận hành hiểu cùng một cách.

| Mốc | Ý nghĩa | Ví dụ |
|---|---|---|
| Acknowledge | Xác nhận đã nhận yêu cầu hoặc alert | Hệ thống gửi mã ticket hoặc người trực xác nhận page |
| First response | Có phản hồi ban đầu có ý nghĩa từ người hỗ trợ | Xác nhận tác động, yêu cầu thông tin cần thiết và nêu bước tiếp theo |
| Triage | Phân loại mức độ, phạm vi và nhóm xử lý | Xác định đây là P1 ảnh hưởng toàn bộ giao dịch |
| Mitigation | Giảm hoặc ngăn tác động tiếp diễn | Chuyển traffic, tắt feature lỗi hoặc khôi phục dependency |
| Service restoration | Khôi phục chức năng dịch vụ ở mức chấp nhận được | Giao dịch thành công trở lại |
| Resolution | Xử lý hoàn chỉnh yêu cầu hoặc nguyên nhân theo tiêu chí đã thống nhất | Bản sửa được triển khai và ticket được đóng |

First response không đồng nghĩa với resolution. Với sự cố phức tạp, có thể cần nhiều giờ hoặc nhiều ngày để tìm nguyên nhân gốc, dù đội on-call đã phản hồi và khôi phục dịch vụ nhanh hơn.

Khi công bố SLA, phải nêu rõ đồng hồ bắt đầu lúc nào, dừng khi nào, múi giờ áp dụng, cách xử lý ticket chờ khách hàng và điều kiện loại trừ. Không dùng cụm “response time” mà không định nghĩa nó là xác nhận tự động hay phản hồi của kỹ sư.

## 3. Thu thập dữ liệu trước khi chọn khung giờ

Khung giờ hỗ trợ nên dựa trên bằng chứng về nhu cầu và rủi ro. Trước khi quyết định, thu thập:

- Phân bố request, giao dịch và người dùng theo giờ trong ngày.
- Phân bố theo ngày trong tuần, cuối tuần và ngày lễ.
- Múi giờ và khu vực của khách hàng.
- Thời điểm batch, settlement, import/export và job nền chạy.
- Lịch phát hành, bảo trì và thay đổi dependency.
- Lịch sử incident theo thời điểm, mức độ và thời gian phát hiện.
- Thời gian khách hàng kỳ vọng có phản hồi.
- SLA/SLO, điều khoản hợp đồng và yêu cầu pháp lý.
- Khả năng phát hiện và tự phục hồi khi không có người trực.
- Năng lực, số lượng và kỹ năng của đội hỗ trợ.

Không chỉ nhìn vào request volume. Một luồng có ít giao dịch nhưng giá trị cao hoặc ảnh hưởng tới dữ liệu quan trọng vẫn có thể cần hỗ trợ liên tục. Ngược lại, nhiều yêu cầu tra cứu thông thường có thể được tiếp nhận bằng portal và xử lý trong giờ làm việc.

Nên phân tích dữ liệu qua nhiều chu kỳ kinh doanh để tránh chọn khung giờ dựa trên một tuần bất thường. Nếu dịch vụ mới chưa có lịch sử, cần dùng mô hình kinh doanh, cam kết khách hàng, dependency profile và kịch bản tải dự kiến, sau đó review lại khi có dữ liệu thực tế.

## 4. Đánh giá mức độ quan trọng của dịch vụ

Mức độ quan trọng phản ánh hậu quả khi dịch vụ không hoạt động và thời gian tổ chức có thể chấp nhận trước khi tác động trở nên nghiêm trọng.

Các câu hỏi đánh giá:

- Dịch vụ có nằm trong luồng giao dịch cốt lõi không?
- Khi lỗi, người dùng có thể tiếp tục công việc bằng cách khác không?
- Có nguy cơ mất dữ liệu, giao dịch trùng hoặc sai số tài chính không?
- Sự cố có ảnh hưởng tới nhiều khách hàng hoặc dịch vụ phụ thuộc không?
- Có nghĩa vụ hợp đồng, quy định hoặc yêu cầu an toàn không?
- Thời gian gián đoạn tối đa có thể chấp nhận là bao lâu?
- Có thể tự động phát hiện và giảm thiểu lỗi không?
- Sự cố có thể phát sinh vào cuối tuần, ban đêm hoặc ngày lễ không?

Một ma trận tham khảo:

| Mức | Đặc điểm | Mô hình hỗ trợ thường cân nhắc |
|---|---|---|
| Critical | Luồng kinh doanh cốt lõi, tác động lớn hoặc có nguy cơ dữ liệu/an toàn | 24x7 incident on-call; hỗ trợ chuyên sâu theo severity |
| High | Dịch vụ quan trọng, có workaround hạn chế, downtime gây thiệt hại đáng kể | Giờ hỗ trợ mở rộng hoặc 24x7 cho P1/P2 |
| Medium | Tác động giới hạn, có workaround và có thể chờ một phần | 8x5 hoặc 12x5, escalation ngoài giờ theo điều kiện |
| Low | Không ảnh hưởng trực tiếp tới luồng cốt lõi, có thể xử lý theo lịch | 8x5 hoặc khung giờ hành chính |

Đây là cách phân nhóm tham khảo. Tên tier và mô hình hỗ trợ phải được tổ chức phê duyệt dựa trên hợp đồng và rủi ro thực tế.

## 5. Kết nối khung giờ hỗ trợ với SLA và SLO

SLA là cam kết dịch vụ với khách hàng; SLO là mục tiêu độ tin cậy nội bộ hoặc mục tiêu được công bố; SLI là chỉ số đo kết quả thực tế. Khung giờ hỗ trợ cần phản ánh mức độ quan trọng của các cam kết này.

Ví dụ:

- SLA availability 99,9% theo tháng có thể áp dụng cho toàn bộ thời gian lịch, không chỉ giờ làm việc.
- SLO về thời gian phản hồi P1 có thể yêu cầu phản hồi trong 15 phút bất kể ngày hay đêm.
- Yêu cầu hỗ trợ P3 có thể được xử lý trong 8 giờ làm việc.
- RTO quy định thời gian mục tiêu khôi phục dịch vụ; đây không phải thời gian phản hồi ticket.

Không suy ra rằng availability 24x7 tự động yêu cầu mọi ticket có hỗ trợ con người 24x7. Nhưng nếu dịch vụ có thể gặp sự cố nghiêm trọng bất kỳ lúc nào và RTO ngắn, phải có cách phát hiện, gọi người và khôi phục đáp ứng mục tiêu.

### Không trộn lẫn SLA response với SLO availability

Một dịch vụ có thể đạt availability SLO nhưng không đạt cam kết phản hồi ticket nếu đội hỗ trợ không có người ngoài giờ. Ngược lại, đội có thể phản hồi nhanh nhưng dịch vụ vẫn gián đoạn lâu.

Nên quản lý các mục tiêu riêng:

- Availability/latency/error SLO.
- Incident acknowledgement target.
- First human response target.
- Mitigation/restoration target nếu được cam kết.
- Resolution target hoặc update cadence.
- Support channel availability.

Mỗi mục tiêu cần có cách đo, nguồn dữ liệu và owner.

## 6. Chọn mô hình 8x5, 12x5, 24x7 hoặc Follow-the-Sun

Các mô hình phổ biến:

| Mô hình | Ý nghĩa | Phù hợp khi |
|---|---|---|
| 8x5 | 8 giờ mỗi ngày, 5 ngày làm việc | Nhu cầu chủ yếu trong giờ hành chính, rủi ro ngoài giờ thấp |
| 12x5 | 12 giờ mỗi ngày, 5 ngày | Khách hàng ở nhiều múi giờ nhưng cuối tuần ít nhu cầu |
| 16x5 | 16 giờ mỗi ngày, 5 ngày | Cần mở rộng thời gian trong ngày nhưng chưa cần weekend coverage |
| 24x5 | 24 giờ mỗi ngày, ngày làm việc | Hoạt động liên tục trong tuần, nhu cầu cuối tuần khác biệt |
| 24x7 | Liên tục cả ngày và cuối tuần/ngày lễ | Luồng critical hoặc nghĩa vụ hỗ trợ liên tục |
| Follow-the-Sun | Các nhóm ở nhiều múi giờ lần lượt tiếp nhận | Có đội ngũ phân bố địa lý và handover được chuẩn hóa |
| Business-hours + on-call | Yêu cầu thường xử lý giờ hành chính; incident nghiêm trọng có người trực ngoài giờ | Cần kiểm soát chi phí nhưng vẫn bảo vệ dịch vụ critical |

Không chọn mô hình chỉ dựa trên tên. Phải định nghĩa giờ bắt đầu/kết thúc, ngày áp dụng, ngày nghỉ, múi giờ và loại yêu cầu được bao phủ.

### Ví dụ khung giờ theo múi giờ

Một dịch vụ phục vụ khách hàng Việt Nam và Singapore có thể chọn khung hỗ trợ 08:00–20:00 ICT/SGT cho yêu cầu thông thường, đồng thời duy trì incident on-call 24x7 cho P1. Việt Nam dùng UTC+7 và Singapore dùng UTC+8, vì vậy cần ghi rõ giờ địa phương hoặc UTC để tránh lệch một giờ.

Khi phục vụ nhiều quốc gia, nên lưu khung giờ bằng IANA time zone như Asia/Ho_Chi_Minh hoặc Asia/Singapore thay vì chỉ ghi “GMT+7” nếu có thể có quy tắc DST ở khu vực khác.

## 7. Business-hours support kết hợp on-call ngoài giờ

Đây là mô hình thường dùng khi phần lớn yêu cầu không khẩn cấp nhưng sự cố nghiêm trọng vẫn cần phản ứng liên tục.

Trong giờ hỗ trợ:

- Service desk tiếp nhận ticket, câu hỏi và yêu cầu thay đổi.
- Kỹ sư hỗ trợ xử lý P2/P3/P4 theo SLA.
- Service owner và dependency owner tham gia khi cần.

Ngoài giờ:

- Portal vẫn nhận ticket và gửi xác nhận tự động.
- P1/P2 theo policy được chuyển tới on-call qua paging.
- P3/P4 chờ giờ hỗ trợ kế tiếp.
- Yêu cầu bảo mật hoặc mất dữ liệu có tuyến escalation riêng.

Mô hình này chỉ hiệu quả nếu severity được định nghĩa rõ, paging hoạt động và có người thực sự chịu trách nhiệm nhận page. Một email gửi vào mailbox chung không phải là on-call coverage.

## 8. Định nghĩa severity và thời gian phản hồi

Severity phải dựa trên tác động, phạm vi và mức độ khẩn cấp, không dựa trên chức danh hoặc mức độ sốt ruột của người báo.

Ví dụ minh họa:

| Severity | Tác động | Phản hồi mục tiêu | Coverage |
|---|---|---:|---|
| P1 / Critical | Dịch vụ cốt lõi ngừng hoạt động, mất dữ liệu hoặc ảnh hưởng diện rộng | 15 phút | 24x7 on-call |
| P2 / High | Chức năng quan trọng suy giảm, nhiều người dùng bị ảnh hưởng, workaround hạn chế | 30 phút | Theo tier; có thể 24x7 |
| P3 / Medium | Tác động giới hạn, có workaround | 4 giờ làm việc | Business hours |
| P4 / Low | Câu hỏi, yêu cầu thông thường hoặc lỗi ít tác động | 1 ngày làm việc | Business hours |

Các thời gian trên chỉ là ví dụ, không phải cam kết mặc định. Hợp đồng, SLO, năng lực tổ chức và mức độ critical của dịch vụ quyết định giá trị thực tế.

Severity cần có quy tắc nâng/hạ mức. Nếu P3 lan rộng hoặc workaround không còn hiệu quả, ticket phải được nâng severity và chuyển tuyến phù hợp. Nếu P1 đã được giảm thiểu, mức độ có thể thay đổi nhưng incident vẫn cần được theo dõi tới khi đủ điều kiện đóng.

## 9. Xác định đồng hồ SLA chạy khi nào

Một SLA response cần định nghĩa thời điểm bắt đầu và điều kiện dừng:

- Bắt đầu khi ticket được tạo thành công hay khi được phân loại?
- Yêu cầu gửi ngoài giờ có bắt đầu đồng hồ ngay hay bắt đầu ở giờ hỗ trợ kế tiếp?
- Xác nhận tự động có được tính là first response không?
- Thời gian chờ khách hàng có tạm dừng đồng hồ không?
- Thời gian chờ nhà cung cấp hoặc dependency có được loại trừ không?
- Ngày nghỉ và lịch bảo trì được tính như thế nào?
- Ticket được mở lại có bắt đầu một đồng hồ mới không?

Ví dụ, yêu cầu P3 được tạo lúc 22:00 thứ Sáu trong mô hình 8x5 có thể bắt đầu SLA business-hours vào 09:00 thứ Hai nếu hợp đồng định nghĩa như vậy. P1 vẫn phải đi theo tuyến on-call 24x7 nếu cam kết quy định.

Không tự ý dừng đồng hồ chỉ vì ticket đã được chuyển nhóm. Trách nhiệm nội bộ có thể thay đổi nhưng cam kết với khách hàng vẫn cần được quản lý liên tục.

## 10. Múi giờ, ngày nghỉ và thay đổi giờ mùa hè

Khung giờ hỗ trợ cần xác định:

- Múi giờ chính thức của hợp đồng.
- Múi giờ hiển thị trên portal.
- Ngày làm việc và ngày nghỉ áp dụng.
- Lịch nghỉ của từng quốc gia hoặc khu vực.
- Cách xử lý ngày nghỉ bù.
- Daylight Saving Time (DST) nếu khu vực có áp dụng.
- Múi giờ dùng trong log, ticket và audit record.

Nên lưu timestamp kỹ thuật theo UTC và hiển thị theo timezone của khách hàng hoặc support team. Lịch ca nên dùng timezone database/IANA để xử lý DST thay vì tự cộng trừ offset cố định.

Nếu khách hàng và support team ở múi giờ khác nhau, hợp đồng phải nói rõ khung giờ theo timezone nào. Tránh câu “giờ làm việc địa phương” nếu chưa xác định địa phương của bên nào.

## 11. Thiết kế Follow-the-Sun

Follow-the-Sun chuyển trách nhiệm giữa các đội ở nhiều múi giờ để duy trì coverage dài hơn hoặc 24x7 mà không bắt một nhóm làm ca đêm liên tục.

Một mô hình có thể gồm:

- Nhóm APAC tiếp nhận trong giờ làm việc châu Á.
- Nhóm EMEA tiếp nhận khi APAC kết thúc.
- Nhóm Americas tiếp nhận trong giờ làm việc châu Mỹ.
- Nhóm tiếp theo nhận trạng thái incident, ticket và action đang mở.

Mô hình chỉ hoạt động khi handover được chuẩn hóa. Mỗi lần chuyển ca cần ghi:

- Incident/ticket ID và severity.
- Tác động hiện tại và timeline.
- Những giả thuyết đã kiểm tra và bằng chứng.
- Mitigation đang áp dụng.
- Rủi ro và hành động tiếp theo.
- Owner hiện tại và người nhận.
- Thời điểm cập nhật tiếp theo.

Không bàn giao chỉ bằng một cuộc gọi miệng hoặc link chat không có context. Người nhận cần xác nhận tiếp nhận trách nhiệm và biết cách escalation nếu sự cố vượt khả năng.

## 12. Tính toán năng lực và tính bền vững của ca trực

24x7 coverage không chỉ là một dòng trong tài liệu. Tổ chức cần đủ người, kỹ năng, backup và thời gian nghỉ để duy trì lịch trực.

Khi lập kế hoạch, xem xét:

- Số giờ coverage cần mỗi tuần.
- Số người đủ kỹ năng trong mỗi rotation.
- Tần suất page ngoài giờ và thời lượng xử lý trung bình.
- Số incident đồng thời có thể xảy ra.
- Thời gian nghỉ bù và quy định lao động.
- Kỳ nghỉ, nghỉ bệnh và người backup.
- Nhu cầu specialist của database, network, security và dependency.
- Khả năng xử lý từ xa và quyền truy cập production.
- Chi phí trực, chi phí vendor và chi phí follow-the-sun.

Ví dụ, một vị trí phải được bao phủ 168 giờ mỗi tuần. Không thể mặc định một nhóm nhỏ sẽ tự chia đều toàn bộ giờ này mà vẫn có thời gian nghỉ, đào tạo và xử lý incident kéo dài. Cần tính cả người dự phòng và tải công việc thực tế.

Không nên dùng một người duy nhất làm primary on-call lâu dài cho dịch vụ critical. Rotation cần đủ người có năng lực, có backup và có escalation tới specialist hoặc vendor khi vượt phạm vi.

### Theo dõi sức khỏe rotation

Các chỉ số hữu ích:

- Page count theo người/ca và theo severity.
- Số page ngoài giờ và thời gian xử lý.
- Tỷ lệ page không được acknowledge đúng hạn.
- Số lần escalation tới specialist.
- Số ca trực liên tiếp hoặc overtime.
- Thời gian nghỉ sau incident kéo dài.
- Số tuần không có backup đủ năng lực.
- Tỷ lệ incident cần người không nằm trong rotation.

Nếu page load quá cao, cần cải thiện alert quality, automation hoặc staffing. Không coi overtime kéo dài là một phương án coverage bền vững.

## 13. Phân biệt service desk, on-call và specialist escalation

Các lớp hỗ trợ có nhiệm vụ khác nhau:

| Lớp | Vai trò | Ví dụ |
|---|---|---|
| L1 / Service Desk | Tiếp nhận, xác minh thông tin, phân loại và xử lý hướng dẫn chuẩn | Kiểm tra account, hướng dẫn sử dụng, tạo ticket |
| L2 / Service Operations | Điều tra vận hành, chạy runbook và mitigation được ủy quyền | Restart worker, kiểm tra queue lag |
| L3 / Engineering/Specialist | Sửa lỗi code, database, network hoặc kiến trúc | Hotfix, query plan, thay đổi schema |
| Incident Commander | Điều phối sự cố lớn, ưu tiên và giao tiếp | Quản lý bridge, timeline và quyết định incident |
| Vendor/Provider | Hỗ trợ dependency ngoài tổ chức | Cloud provider, payment gateway hoặc SaaS |

Không phải mọi P1 đều cần tất cả lớp cùng tham gia ngay lập tức. Quy trình cần quy định điều kiện gọi specialist và cách giữ một incident owner duy nhất để tránh nhiều nhóm xử lý rời rạc.

## 14. Kênh hỗ trợ theo khung giờ

Mỗi kênh cần mô tả giờ hoạt động và cách xử lý ngoài giờ:

- Portal/ticket: có thể nhận yêu cầu 24x7 nhưng người xử lý theo lịch.
- Email: không phù hợp làm kênh duy nhất cho P1 vì không bảo đảm paging.
- Phone/pager: dành cho sự cố khẩn cấp theo severity và rotation.
- Chat/bridge: phục vụ phối hợp incident, cần có owner và retention.
- Status page: cung cấp cập nhật trạng thái cho khách hàng.
- Self-service/knowledge base: hỗ trợ yêu cầu phổ biến ngoài giờ.

Nếu portal tiếp nhận ngoài giờ, cần hiển thị rõ thời điểm dự kiến có người phản hồi. Nếu P1 cần gọi hotline, phải công bố điều kiện sử dụng và cách xác thực người báo để tránh abuse.

Kênh khẩn cấp cần được kiểm thử định kỳ. Số điện thoại cũ, pager không nhận hoặc routing sai múi giờ có thể khiến cam kết 24x7 chỉ tồn tại trên giấy.

## 15. Coverage cho dependency và nhà cung cấp

Một dịch vụ có thể có đội on-call nội bộ nhưng dependency quan trọng chỉ được nhà cung cấp hỗ trợ theo giờ hành chính. Đây là khoảng trống cần được thể hiện trong service profile.

Với từng dependency, ghi:

- Mức độ quan trọng và failure mode.
- Giờ hỗ trợ của provider.
- Severity và SLA response của provider.
- Kênh liên hệ khẩn cấp.
- Thông tin cần cung cấp khi mở case.
- Khả năng tự mitigation hoặc failover.
- Workaround khi provider ngoài giờ chưa phản hồi.
- Hợp đồng support tier và ngày hết hạn.

Không hứa với khách hàng thời gian khôi phục phụ thuộc provider nếu tổ chức không có quyền kiểm soát. Cần phân biệt mục tiêu phản hồi nội bộ, thời gian escalation provider và thời gian phục hồi cuối cùng.

Nếu dependency là điểm lỗi đơn, ORR cần ghi nhận rủi ro và quyết định chấp nhận, giảm thiểu hoặc thay đổi kiến trúc.

## 16. Kết hợp support hours với bảo trì và phát hành

Khung giờ hỗ trợ phải bao phủ các thay đổi production có rủi ro. Không nên triển khai thay đổi lớn khi không có người đủ quyền và kỹ năng theo dõi.

Release/change plan cần xác định:

- Khung giờ triển khai và observation window.
- Release Owner và Release Observer.
- On-call primary/backup.
- Dependency owner và vendor contact.
- Thời điểm hết giờ hỗ trợ thường lệ.
- Điều kiện kéo dài observation hoặc chuyển giao.
- Ai có quyền pause, rollback hoặc roll forward.

Nếu một release bắt đầu trước khi kết thúc giờ làm việc nhưng observation window kéo dài sang ban đêm, cần có bàn giao rõ cho on-call hoặc lên lịch phát hành vào thời điểm có đủ người theo dõi.

## 17. Escalation ngoài giờ

Escalation phải dựa trên severity, thời gian acknowledge và khả năng xử lý.

Một luồng tham khảo:

1. Monitoring hoặc khách hàng báo sự cố.
2. Hệ thống xác định severity và route tới primary on-call.
3. Primary acknowledge trong thời gian mục tiêu.
4. Nếu không acknowledge, paging hệ thống gọi backup.
5. Nếu vượt khả năng, gọi service owner hoặc specialist.
6. Nếu ảnh hưởng diện rộng, chỉ định Incident Commander và mở incident bridge.
7. Nếu dependency ngoài tổ chức, mở case theo kênh khẩn cấp của provider.
8. Cập nhật khách hàng theo communication cadence.
9. Khi service phục hồi, tiếp tục theo dõi và bàn giao action item.

Escalation timer cần được cấu hình và diễn tập. Chỉ gửi page một lần rồi chờ vô hạn không phải là cơ chế escalation.

## 18. Ví dụ thiết kế khung giờ cho ba loại dịch vụ

### Dịch vụ báo cáo nội bộ

- Service hours: 06:00–22:00 ngày làm việc.
- Support hours: 08:00–17:00, thứ Hai đến thứ Sáu.
- P1: escalation tới platform on-call nếu lỗi ảnh hưởng báo cáo điều hành quan trọng.
- P3/P4: xử lý trong giờ hỗ trợ.
- Ngoài giờ: portal và knowledge base vẫn hoạt động.

Mô hình này phù hợp nếu dữ liệu có thể được xử lý lại, không có giao dịch thời gian thực và người dùng có workaround.

### API thanh toán

- Service hours: 24x7.
- Incident coverage: 24x7 primary/backup on-call.
- P1: page ngay, mục tiêu acknowledge theo cam kết.
- P2: 24x7 nếu ảnh hưởng tỷ lệ giao dịch hoặc reconciliation.
- Yêu cầu tích hợp và câu hỏi thông thường: business hours.
- Provider payment gateway: có hotline theo hợp đồng và fallback đã kiểm thử.

Đây là mô hình business-hours support kết hợp 24x7 incident response.

### Nền tảng SaaS phục vụ nhiều múi giờ

- Service hours: 24x7.
- Support hours: follow-the-sun theo các khu vực có đội hỗ trợ.
- P1/P2: incident on-call liên tục, không phụ thuộc lịch ticket thông thường.
- P3/P4: xử lý theo giờ làm việc khu vực khách hàng hoặc hợp đồng.
- Handover: dùng incident record và xác nhận trách nhiệm giữa các region.

Mô hình này cần lịch trực thống nhất, knowledge base dùng chung và quy trình handover có thể kiểm chứng.

## 19. Công bố khung giờ hỗ trợ cho khách hàng

Thông tin support hours nên xuất hiện nhất quán trong hợp đồng, service catalog, portal và status page.

Nội dung cần công bố:

- Ngày và giờ hỗ trợ.
- Múi giờ.
- Ngày lễ hoặc ngoại lệ.
- Kênh liên hệ cho từng severity.
- Cách phân loại mức độ.
- Mục tiêu acknowledge/first response.
- Phạm vi hỗ trợ 24x7 nếu chỉ áp dụng cho incident khẩn cấp.
- Cách gửi yêu cầu ngoài giờ.
- Lịch thông báo bảo trì.

Tránh dùng từ “always available” hoặc “24/7 support” nếu không có người trực phù hợp. Nếu có nhiều gói dịch vụ, nêu rõ tier nào được hưởng coverage nào và cách nâng cấp.

## 20. Đánh giá và điều chỉnh khung giờ theo dữ liệu

Khung giờ hỗ trợ không phải quyết định bất biến. Nên review theo chu kỳ và khi có thay đổi:

- Mở rộng sang quốc gia hoặc múi giờ mới.
- Thay đổi hợp đồng hoặc support tier.
- SLO/RTO thay đổi.
- Incident ngoài giờ tăng.
- Page load vượt năng lực rotation.
- Ra mắt chức năng hoặc dependency mới.
- Thay đổi giờ hoạt động kinh doanh.
- Provider thay đổi support policy.

Các chỉ số cần theo dõi:

- Ticket volume theo giờ/ngày/múi giờ.
- P1/P2 ngoài giờ và thời gian acknowledge.
- First response và resolution theo severity.
- Service restoration time.
- SLA breach và nguyên nhân.
- Page load và overtime của rotation.
- Tỷ lệ handover thiếu thông tin.
- Incident bị chậm do không có specialist hoặc vendor.

Nếu dữ liệu cho thấy nhiều yêu cầu P3/P4 xuất hiện ngoài giờ nhưng không gây tác động lớn, có thể cải thiện self-service hoặc mở rộng portal thay vì lập ca trực kỹ thuật. Nếu P1 thường xuyên xảy ra ban đêm và ảnh hưởng khách hàng, cần xem xét 24x7 coverage hoặc cải thiện khả năng tự phục hồi.

## 21. Những lỗi thường gặp

- **Đồng nhất service hours với support hours:** khách hàng nghĩ có người phản hồi 24x7 dù chỉ có service chạy liên tục.
- **Đếm auto-reply là first human response:** số liệu SLA đẹp nhưng không phản ánh hỗ trợ thật.
- **Không ghi múi giờ:** khách hàng và đội trực hiểu khác nhau về thời điểm bắt đầu/kết thúc.
- **Không tính ngày nghỉ:** SLA bị vi phạm trong các kỳ nghỉ đã biết trước.
- **Dùng 24x7 nhưng không có backup:** một người không thể duy trì rotation lâu dài.
- **Severity không rõ:** yêu cầu thông thường bị page hoặc incident nghiêm trọng không được ưu tiên.
- **Không kiểm thử paging:** số điện thoại, escalation policy hoặc lịch trực đã lỗi thời.
- **Không có handover:** incident bị mất ngữ cảnh khi chuyển vùng hoặc đổi ca.
- **Bỏ qua provider coverage:** nội bộ trực 24x7 nhưng dependency không có tuyến hỗ trợ.
- **Cam kết resolution quá cứng:** thời gian phụ thuộc bên thứ ba hoặc mức độ phức tạp không thể bảo đảm.
- **Không review theo dữ liệu:** khung giờ không còn phù hợp với khách hàng và tải thực tế.
- **Dùng overtime làm mô hình vận hành:** tăng nguy cơ mệt mỏi và bỏ sót cảnh báo.

## 22. Đưa support hours vào Operational Readiness Review

ORR cần xác nhận khung giờ hỗ trợ phù hợp với service criticality, hợp đồng, SLO và năng lực nhân sự.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Service criticality | Tác động khi dịch vụ lỗi ngoài giờ là gì? | Service tier, impact assessment và dependency map |
| Service vs support hours | Dịch vụ chạy khi nào và khi nào có người hỗ trợ? | Service catalog và support policy |
| SLA/SLO | Response, mitigation, restoration và availability được định nghĩa riêng chưa? | SLA, SLO, SLI và cách tính đồng hồ |
| Coverage model | 8x5, 24x7, follow-the-sun hay business-hours + on-call? | Support schedule và decision record |
| Time zone/calendar | Múi giờ, ngày nghỉ và DST được xử lý thế nào? | Lịch support đã cấu hình và holiday calendar |
| Severity/routing | P1–P4 được route và escalate đúng người không? | Severity matrix, paging policy và routing test |
| Staffing | Có đủ primary, backup và specialist không? | On-call roster, skill matrix và capacity review |
| Handover | Incident được chuyển giữa ca/region ra sao? | Handover template và exercise result |
| Dependencies | Provider có coverage tương ứng không? | Vendor support contract và escalation contacts |
| Customer communication | Khách hàng biết giờ và kênh hỗ trợ không? | Portal, contract, service catalog và status page |
| Continuous review | Có dữ liệu để điều chỉnh support hours không? | Ticket/page metrics, SLA report và rotation health |

Trước buổi review, Service Owner nên chuẩn bị support schedule, severity matrix, on-call roster, escalation test, lịch ngày nghỉ, provider contact và ví dụ bàn giao incident. Với dịch vụ critical, cần diễn tập page ngoài giờ và xác nhận backup có thể tiếp nhận.

Nếu tổ chức chưa đủ nhân sự cho 24x7, cần ghi rõ phạm vi được bao phủ, khoảng trống ngoài giờ, biện pháp giảm thiểu và người chấp nhận rủi ro. Không ghi 24x7 trong service profile nếu chỉ có hệ thống nhận ticket tự động.

## 23. Checklist xác định khung giờ hỗ trợ

1. Service hours và support hours được định nghĩa riêng.
2. Đã đánh giá criticality, business impact và thời điểm khách hàng sử dụng.
3. SLA, SLO, RTO và severity có liên hệ rõ với coverage.
4. Acknowledge, first human response, mitigation, restoration và resolution được phân biệt.
5. Mô hình 8x5/12x5/16x5/24x5/24x7/follow-the-sun được chọn dựa trên dữ liệu và rủi ro.
6. Time zone, ngày làm việc, ngày nghỉ và DST được ghi rõ.
7. P1/P2 có paging và escalation ngoài giờ theo cam kết.
8. P3/P4 có quy tắc tiếp nhận và xử lý trong giờ hỗ trợ.
9. Primary, backup, specialist và Incident Commander được xác định.
10. Rotation có đủ năng lực, nghỉ bù và phương án thay thế.
11. Paging, hotline, portal và notification được kiểm thử định kỳ.
12. Dependency/vendor support hours và escalation path được ghi nhận.
13. Release/change observation window có người theo dõi và bàn giao.
14. Handover giữa ca hoặc region có record và xác nhận tiếp nhận.
15. Khách hàng được thông báo chính xác về giờ, kênh và mục tiêu phản hồi.
16. Ticket volume, page load, SLA breach và rotation health được review định kỳ.
17. Khoảng trống coverage có mitigation, owner và risk acceptance.

Khung giờ hỗ trợ phù hợp là khung giờ đáp ứng được tác động thực tế và cam kết với khách hàng bằng năng lực vận hành bền vững. Khi phân biệt rõ service hours, support hours và từng mốc phản hồi; chọn coverage theo criticality; đồng thời kiểm soát múi giờ, lịch trực, escalation và handover, nhóm có thể bảo đảm sự cố được tiếp nhận đúng lúc và trách nhiệm hỗ trợ không bị bỏ trống.
