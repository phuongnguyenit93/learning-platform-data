# Thiết lập lịch trực chính, dự phòng và bàn giao ca

Lịch trực là cơ chế bảo đảm luôn có người chịu trách nhiệm tiếp nhận và điều phối phản ứng khi dịch vụ production gặp sự cố. Một lịch trực tốt xác định rõ ai là người trực chính, ai là người dự phòng, phạm vi dịch vụ nào được bao phủ, cách liên hệ, thời điểm bắt đầu/kết thúc ca và cách chuyển giao công việc đang mở. Lịch trực chỉ có giá trị khi người được phân công có năng lực, có quyền truy cập cần thiết, biết runbook và có thể phản hồi qua kênh đã kiểm thử.

Thiết lập lịch trực không đơn thuần là chia đều các ngày trong tuần. Nhóm cần tính đến mức độ quan trọng của dịch vụ, số lượng người đủ năng lực, múi giờ, ngày nghỉ, tải sự cố, khả năng nghỉ ngơi sau ca đêm, vai trò hỗ trợ chuyên môn và cơ chế thay thế khi người trực không thể phản hồi. Nếu chỉ có một người biết cách khôi phục hệ thống, lịch có thể ghi tên người đó mỗi tuần nhưng dịch vụ vẫn có rủi ro vận hành cao.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, lịch trực là một phần của ownership, alerting, incident response và bàn giao production. Dịch vụ cần chứng minh alert được định tuyến đến người đang trực, có người dự phòng khi primary không phản hồi, có escalation đến đúng owner và ca mới nhận đủ ngữ cảnh về incident/action còn mở. Operational Readiness Review (ORR) cần xem cả lịch, năng lực, công cụ liên hệ và bằng chứng diễn tập.

## Mục tiêu của lịch trực

Lịch trực cần bảo đảm bốn kết quả:

1. **Coverage:** luôn có người hoặc nhóm chịu trách nhiệm trong toàn bộ khoảng thời gian cần hỗ trợ.
2. **Reachability:** page đến được người được phân công qua kênh đã kiểm thử, kể cả khi primary không phản hồi.
3. **Capability:** người trực có đủ kiến thức, quyền truy cập và runbook để xác minh, giảm tác động hoặc gọi đúng chuyên gia.
4. **Continuity:** thông tin về incident, thay đổi, rủi ro và công việc còn mở được bàn giao giữa các ca mà không mất trách nhiệm.

Coverage không đồng nghĩa một người phải tự giải quyết mọi sự cố. Primary on-call thường chịu trách nhiệm tiếp nhận, đánh giá mức độ, bắt đầu phản ứng và điều phối. Secondary hoặc chuyên gia theo domain hỗ trợ khi cần. Incident commander điều phối sự cố lớn theo quy trình riêng. Ranh giới giữa các vai trò cần được ghi rõ để tránh tình trạng mọi người đều nghĩ người khác đang xử lý.

## Các vai trò trong mô hình trực

Tên vai trò có thể khác giữa các tổ chức, nhưng trách nhiệm phải phân biệt được.

| Vai trò | Trách nhiệm chính | Điều không nên mặc định |
|---|---|---|
| Primary on-call | Nhận page đầu tiên, acknowledge, đánh giá impact, mở incident khi cần, thực hiện bước an toàn trong runbook và điều phối escalation | Không phải tự xử lý mọi domain hoặc tự phê duyệt mọi thay đổi rủi ro cao |
| Secondary on-call | Dự phòng khi primary không phản hồi, quá tải hoặc cần thêm người; hỗ trợ điều tra và continuity | Không chỉ là tên thứ hai trên lịch mà không có quyền nhận page |
| Service owner | Chịu trách nhiệm cuối cùng về readiness, ownership, rủi ro, SLO và cải tiến vận hành | Không nhất thiết phải trực mọi ca |
| Domain specialist | Hỗ trợ database, network, security, platform, storage hoặc dependency cụ thể | Không thay thế primary trong việc duy trì incident coordination nếu chưa được chỉ định |
| Incident commander (IC) | Điều phối incident lớn, phân công vai trò, giữ nhịp cập nhật và quyết định escalation theo thẩm quyền | Không mặc định là người thực hiện lệnh kỹ thuật |
| Communications lead | Chuẩn bị cập nhật cho khách hàng, nội bộ hoặc stakeholder theo quy trình | Không tự diễn giải nghĩa vụ thông báo pháp lý/hợp đồng nếu không có thẩm quyền |
| Scribe / incident recorder | Ghi timeline, quyết định, hành động, owner và bằng chứng | Không trì hoãn hành động khẩn cấp chỉ để ghi chép |
| Duty manager / operations lead | Điều phối nguồn lực, phê duyệt hoặc gọi cấp quản lý theo policy | Không thay thế technical owner trong chẩn đoán chuyên môn |

Ở dịch vụ nhỏ, một người có thể đảm nhiệm nhiều vai trò trong incident. Khi sự cố tăng mức độ, cần tách vai trò để primary không vừa thao tác kỹ thuật, vừa điều phối, vừa cập nhật stakeholder đến mức quá tải.

### Primary và secondary phải có khả năng hoạt động thực tế

Secondary chỉ có ý nghĩa nếu biết mình đang dự phòng, nhận được page hoặc escalation và có quyền truy cập cần thiết. Lịch cần thể hiện rõ secondary nhận page đồng thời, chỉ nhận khi primary không acknowledge hay được gọi theo yêu cầu. Cấu hình paging phải khớp với quy tắc đó.

Không để secondary chỉ được thông báo qua một kênh mà họ không theo dõi trong ca trực. Kiểm thử cả trường hợp primary không nhận được page, mất kết nối, đang xử lý incident khác hoặc cần domain specialist. Nếu không có secondary cho dịch vụ trọng yếu, ghi rõ rủi ro, phương án bù trừ và người có thẩm quyền chấp nhận.

## Xác định phạm vi coverage trước khi lập lịch

Trước khi chia ca, cần biết dịch vụ cần được hỗ trợ ở mức nào và khi nào. Một số hệ thống chỉ cần hỗ trợ trong giờ làm việc; dịch vụ cốt lõi có thể cần 24/7; một số thành phần có thể dùng follow-the-sun hoặc vendor support theo hợp đồng.

### Phân loại mức hỗ trợ

| Mô hình | Phạm vi | Cách tổ chức thường gặp |
|---|---|---|
| Business-hours support | Tiếp nhận và xử lý trong giờ làm việc đã công bố | Lịch theo giờ địa phương, ticket queue và escalation cho sự cố ngoài giờ nếu có |
| Extended-hours coverage | Bao phủ ngoài giờ ở các khoảng xác định | Ca sáng/tối, primary và backup theo khung giờ |
| 24/7 on-call | Có người nhận page mọi thời điểm | Rota theo ca hoặc tuần, primary/secondary và escalation xuyên múi giờ |
| Follow-the-sun | Các nhóm ở nhiều múi giờ tiếp nối coverage | Bàn giao rõ giữa vùng, có khoảng overlap và owner xuyên suốt |
| Vendor-supported coverage | Một số thành phần được vendor hỗ trợ theo gói dịch vụ | Ghi rõ giờ hỗ trợ, severity, kênh liên hệ, response target và trách nhiệm nội bộ |
| Hybrid | Kết hợp trực nội bộ, tự động hóa và vendor | Ma trận trách nhiệm theo service/component và thời gian |

Không chọn 24/7 chỉ vì đó là thông lệ. Mức coverage phải dựa trên criticality, SLO, tác động khi không có người phản ứng, hợp đồng và năng lực đội ngũ. Nếu dịch vụ không có 24/7 coverage, phải mô tả rõ điều kiện page ngoài giờ và cách quản lý rủi ro.

### Xác định service và dependency được bao phủ

Một lịch trực có thể bao phủ một service hoặc một domain. Cần xác định những component mà primary chịu trách nhiệm: API, worker, database, queue, scheduler, storage, network, deployment pipeline và dependency ngoài. Với dependency thuộc nhóm khác, ghi route/escalation thay vì giả định primary có thể xử lý trực tiếp.

Lập service-to-owner map để trả lời:

- Service nào có primary on-call riêng?
- Component nào được bao phủ bởi platform/database/network/security on-call?
- Nếu nhiều service cùng bị ảnh hưởng, ai điều phối incident liên dịch vụ?
- Vendor nào cần liên hệ, qua kênh nào và trong khung giờ nào?
- Alert nào gửi đến service owner, domain owner hoặc incident commander?
- Có dependency đơn lẻ nào không có người nhận page rõ ràng không?

Một service có thể dùng chung rota với nhóm platform nếu mức độ và năng lực phù hợp, nhưng cần tránh việc một nhóm nhận quá nhiều page từ các dịch vụ không liên quan. Khi nhiều service dùng chung primary, phải tính tổng tải và khả năng xử lý đồng thời.

## Thiết kế rota: người, ca và thời lượng

Rota là thứ tự phân công người trực theo thời gian. Mục tiêu là coverage liên tục và công bằng, đồng thời duy trì kỹ năng cần thiết. Chọn độ dài ca theo tải, múi giờ, quy mô đội và khả năng nghỉ ngơi.

### Chọn độ dài ca

Các mô hình thường gặp:

- **Theo tuần:** một người primary trong một tuần, phù hợp nhóm nhỏ và workload không quá nặng; cần chú ý mệt mỏi nếu tuần trực có nhiều page đêm.
- **Theo ngày hoặc ca 8/12 giờ:** phù hợp hoạt động có nhiều ca và nhóm đủ lớn; cần quy trình bàn giao nhiều lần hơn.
- **Follow-the-sun:** mỗi nhóm địa lý nhận ca trong giờ làm việc của họ, giảm trực đêm kéo dài nhưng cần overlap và handoff chặt.
- **Primary theo service, secondary theo domain:** primary tiếp nhận liên tục, specialist được gọi khi cần; cần kiểm soát tải khi nhiều service gặp sự cố cùng lúc.

Không có độ dài ca tối ưu cho mọi tổ chức. Rota tuần giảm số lần bàn giao nhưng có thể gây mệt mỏi; rota ngắn giảm thời gian mỗi người trực nhưng tăng số lần chuyển giao và yêu cầu phối hợp. Dùng dữ liệu page volume, thời gian xử lý, số incident ngoài giờ và phản hồi của người trực để điều chỉnh.

### Tính số người cần thiết

Số người trong rota không chỉ là số slot trên lịch. Cần có đủ người đủ năng lực để luân phiên, nghỉ phép, đào tạo và xử lý tình huống vắng mặt. Một nhóm quá nhỏ có thể tạo ra tần suất trực cao và không có backup thực sự.

Đánh giá:

- Số tuần/ca cần coverage trong chu kỳ.
- Số người đã hoàn thành onboarding và được xác nhận đủ năng lực.
- Tần suất trực mỗi người và khoảng nghỉ giữa các ca.
- Ngày nghỉ, nghỉ phép, ngày lễ và lịch làm việc địa phương.
- Secondary coverage và domain specialist availability.
- Tải page dự kiến, số incident đồng thời và khả năng gọi thêm người.
- Thời gian training, shadowing và thời gian người mới chưa thể trực độc lập.

Không đưa người chưa hoàn thành onboarding vào primary chỉ để lấp lịch. Có thể xếp họ shadow cùng người có kinh nghiệm, nhưng phải thể hiện rõ ai là người chịu trách nhiệm chính và page đến đâu.

### Công bằng và sức khỏe người trực

Phân bổ ca cần minh bạch và xem xét mức độ tải, không chỉ số ngày. Một ca có nhiều page đêm có thể nặng hơn nhiều ca yên tĩnh. Theo dõi page theo người/ca, thời gian bị gián đoạn, thời gian nghỉ bù, thời gian phục hồi sau incident lớn và mức độ sẵn sàng tiếp tục công việc.

Nguyên tắc vận hành bền vững:

- Có thời gian nghỉ hợp lý giữa các ca và sau incident kéo dài.
- Không mặc định người vừa kết thúc ca đêm tiếp tục làm việc bình thường mà không xem xét sức khỏe và policy.
- Có người thay thế khi primary bị ốm, mất kết nối hoặc phải rời ca.
- Hạn chế nhiều rota nặng chồng lên cùng một người.
- Có cơ chế đổi ca được xác nhận, không chỉ thỏa thuận miệng.
- Review tình trạng alert fatigue và tải trực như một chỉ số sức khỏe vận hành.
- Có quyền escalation khi rota không đủ người hoặc tải vượt khả năng.

Lịch trực cần phù hợp quy định lao động, thỏa thuận và chính sách nhân sự tại nơi tổ chức hoạt động. Owner rota phối hợp HR/People hoặc quản lý liên quan khi thiết kế ca, nghỉ bù và phụ cấp; kỹ sư không tự suy ra quy định từ mẫu lịch kỹ thuật.

## Primary, secondary và escalation coverage

Một cấu hình cơ bản có primary và secondary, nhưng hệ thống quan trọng có thể cần nhiều lớp chuyên môn hoặc quản lý.

### Mô hình phân cấp tham khảo

| Cấp | Ai nhận | Khi nào được kích hoạt | Mục đích |
|---|---|---|---|
| Primary | Người trực chính của service | Page đầu tiên | Xác nhận, phân loại, bắt đầu runbook và điều phối ban đầu |
| Secondary | Người dự phòng cùng service/domain | Primary không acknowledge, cần thêm người hoặc primary yêu cầu | Đảm bảo page không bị bỏ lỡ và bổ sung năng lực |
| Domain escalation | DBA, platform, network, security hoặc specialist | Vấn đề vượt phạm vi hoặc cần quyền/chuyên môn riêng | Xử lý dependency hoặc rủi ro chuyên biệt |
| Incident commander | Người có vai trò IC theo rota hoặc được gọi | Incident đạt severity cần điều phối | Giữ bức tranh chung, phân công và quyết định escalation |
| Management escalation | Duty manager/service owner/engineering lead | Tác động lớn, kéo dài, cần nguồn lực hoặc quyết định kinh doanh | Điều phối tổ chức và phê duyệt theo thẩm quyền |
| Vendor escalation | Support của nhà cung cấp | Dependency/vendor service gặp lỗi cần hỗ trợ | Kích hoạt hợp đồng support và phối hợp khắc phục |

### Quy định thời gian acknowledge và escalation

Paging policy cần quy định thời gian primary phải acknowledge theo severity, khi nào gọi secondary và khi nào mở rộng incident. Thời gian cụ thể phải theo incident policy/SLO nội bộ, không sao chép một con số chung cho mọi hệ thống.

Ví dụ luồng logic:

1. Page đến primary qua paging app và kênh dự phòng.
2. Nếu primary acknowledge trong khoảng thời gian theo policy, primary chịu trách nhiệm cập nhật trạng thái.
3. Nếu không acknowledge, hệ thống page secondary và/hoặc gọi escalation target.
4. Nếu primary acknowledge nhưng không thể xử lý, primary gọi specialist hoặc IC theo severity.
5. Nếu incident tăng mức, IC điều phối thêm vai trò và cập nhật stakeholder.
6. Khi người khác nhận takeover, phải xác nhận rõ người chịu trách nhiệm tiếp theo.

Acknowledgement chỉ xác nhận đã nhận page, không chứng minh sự cố đã được xử lý. Paging system cần phân biệt delivered, acknowledged, assigned, escalated và resolved. Kiểm thử các trạng thái này, bao gồm trường hợp notification được gửi nhưng thiết bị không nhận hoặc người dùng không thể đăng nhập.

### Secondary nhận page như thế nào?

Có hai cách phổ biến:

- **Simultaneous notification:** primary và secondary cùng nhận page; secondary biết mình đang dự phòng và chỉ can thiệp nếu primary không phản hồi hoặc cần hỗ trợ.
- **Escalation-only:** secondary chỉ được page khi primary không acknowledge hoặc khi primary yêu cầu.

Lựa chọn phụ thuộc mức độ quan trọng và chi phí gián đoạn. Simultaneous notification tăng khả năng phát hiện nhưng có thể làm nhiều người bị đánh thức; escalation-only giảm nhiễu nhưng cần timer và fallback hoạt động chính xác. Có thể áp dụng khác nhau theo severity.

## Xây dựng lịch trực và quản lý thay đổi

Lịch cần được công bố ở một nguồn có thẩm quyền và đồng bộ với paging system. Không để bảng tính cá nhân hoặc lịch chat là nguồn duy nhất mà hệ thống alert không thể đọc.

### Các trường thông tin của một ca

Mỗi slot nên có:

- Service/domain và môi trường được bao phủ.
- Vai trò: primary, secondary, specialist hoặc incident commander.
- Người trực và thông tin định danh trong paging system.
- Thời điểm bắt đầu/kết thúc kèm timezone.
- Kênh page, voice/SMS/app và phương án dự phòng.
- Người thay thế hoặc quy tắc swap.
- Handover owner và trạng thái bàn giao.
- Ghi chú ngoại lệ: ngày nghỉ, maintenance hoặc hạn chế năng lực.

Thời gian nên lưu theo UTC trong hệ thống máy và hiển thị timezone địa phương rõ ràng cho người dùng. Tránh nhập thời điểm không có timezone, đặc biệt khi rota đi qua nhiều khu vực hoặc thời điểm đổi giờ mùa hè (DST).

### Quy trình lập và công bố lịch

1. Xác định coverage window và service ownership.
2. Lập danh sách người đủ điều kiện primary/secondary và domain escalation.
3. Kiểm tra ngày nghỉ, ngày lễ, đào tạo và các rota khác.
4. Phân bổ ca theo quy tắc công bằng và khoảng nghỉ.
5. Kiểm tra không có khoảng trống, chồng lấn ngoài ý muốn hoặc một người giữ nhiều slot xung đột.
6. Đồng bộ lịch với paging provider và calendar chính thức.
7. Thông báo lịch cho người tham gia và các service owner liên quan.
8. Yêu cầu xác nhận nhận ca hoặc kiểm tra tự động theo policy.
9. Chạy test page đến primary, secondary và escalation.
10. Lưu phiên bản lịch, người phê duyệt và ngày review.

### Đổi ca và thay thế

Đổi ca cần có người nhận thay rõ ràng và cập nhật nguồn lịch chính thức. Người đang trực vẫn chịu trách nhiệm cho đến khi người thay thế xác nhận takeover theo quy trình. Không dựa vào tin nhắn riêng mà không cập nhật paging system.

Quy trình swap nên ghi:

- Slot gốc và slot thay thế.
- Người yêu cầu và người nhận thay.
- Thời gian hiệu lực và timezone.
- Vai trò có được chuyển cùng không (primary/secondary).
- Ai xác nhận thay đổi.
- Paging/calendar đã cập nhật và test route nếu cần.
- Handover hiện tại và incident đang mở.

Nếu người trực đột ngột không thể tiếp tục ca, dùng backup/escalation path. Không để slot trống trong lúc chờ manager cập nhật bảng lịch.

### Ngày nghỉ và sự kiện bất thường

Lịch cần tính trước ngày lễ, nghỉ phép, đào tạo, hội nghị, bảo trì lớn và thời điểm release có rủi ro. Với follow-the-sun, kiểm tra lịch nghỉ của từng vùng và khoảng overlap. Nếu một nhóm không thể cung cấp coverage, chuyển trách nhiệm sang nhóm khác bằng handoff được xác nhận.

Không mặc định vendor hoặc nhóm khác sẽ nhận trách nhiệm chỉ vì họ có người làm việc trong thời gian đó. Phạm vi support, severity, response target và quyền truy cập phải được xác nhận.

## Thiết kế follow-the-sun và bàn giao giữa múi giờ

Follow-the-sun phân chia coverage giữa các nhóm ở múi giờ khác nhau để giảm trực ngoài giờ và duy trì phản ứng liên tục. Mô hình này chỉ hoạt động khi handoff có cấu trúc và trách nhiệm không bị rơi vào khoảng trống.

### Overlap window

Tạo khoảng thời gian hai nhóm cùng online để bàn giao incident, công việc và thay đổi đang diễn ra. Overlap cần đủ để trao đổi những việc quan trọng, nhưng không nên kéo dài đến mức làm mất lợi ích của mô hình. Nếu không có overlap, dùng handoff bất đồng bộ theo mẫu thống nhất và yêu cầu người nhận xác nhận.

### Timezone và DST

Lịch cần lưu timezone định danh (ví dụ `Asia/Ho_Chi_Minh`, `Europe/London`) thay vì chỉ ghi `UTC+7` hoặc tên viết tắt mơ hồ. Khi DST thay đổi, thời gian bắt đầu/kết thúc ca có thể dịch chuyển. Hệ thống lịch nên xử lý timezone database; owner cần review các tuần chuyển đổi và kiểm tra page route.

Trong incident timeline, dùng UTC để sắp xếp sự kiện xuyên vùng; trong giao tiếp, có thể hiển thị giờ địa phương kèm timezone. Không giả định một giờ địa phương luôn tương ứng cùng một UTC offset quanh năm.

### Handoff xuyên vùng

Nhóm bàn giao cần truyền đạt trạng thái dịch vụ, incident, quyết định, rủi ro và người đang sở hữu từng action. Người nhận phải xác nhận hiểu và có quyền tiếp tục. Nếu incident đang ở mức nghiêm trọng, có thể cần overlap trực tiếp hoặc takeover call thay vì chỉ gửi note.

## Bàn giao ca (shift handover)

Bàn giao ca là chuyển trách nhiệm vận hành từ người sắp kết thúc ca sang người bắt đầu ca. Bàn giao tốt giúp người mới nắm được trạng thái hiện tại, những gì đã thử, điều gì còn chưa rõ và bước tiếp theo. Đây là một hoạt động có xác nhận, không chỉ là gửi một tin nhắn tổng kết.

### Thông tin tối thiểu cần bàn giao

| Nhóm thông tin | Nội dung |
|---|---|
| Service health | Availability, latency, error rate, SLO/error budget và trạng thái dependency đáng chú ý |
| Active incidents | Incident ID, severity, impact, IC/owner, trạng thái và kênh phối hợp |
| Open alerts | Alert đang firing, đã acknowledge, đang silence hoặc chờ điều tra |
| Actions in progress | Việc đã thực hiện, kết quả, việc tiếp theo, owner và deadline |
| Recent changes | Deploy, config, migration, maintenance, feature flag và rollback gần đây |
| Risks/watch items | Xu hướng capacity, queue, certificate, backup, vendor hoặc dữ liệu cần theo dõi |
| Customer/stakeholder | Cập nhật đã gửi, cam kết tiếp theo và người phụ trách communication |
| Access/constraints | Quyền tạm thời, break-glass, change freeze hoặc hạn chế đang có hiệu lực |
| Escalation | Ai đã được gọi, ai chưa phản hồi và điều kiện gọi cấp tiếp theo |
| Next checkpoint | Thời điểm kiểm tra tiếp theo và tiêu chí hoàn tất |

Không cần sao chép toàn bộ log vào handover. Gắn liên kết đến incident record, dashboard, timeline và runbook có quyền truy cập phù hợp. Không ghi password, token, secret hoặc dữ liệu cá nhân không cần thiết.

### Cấu trúc handover note

Một note có thể theo thứ tự:

1. **Tình trạng chung:** service khỏe/suy giảm, SLO và phạm vi người dùng bị ảnh hưởng.
2. **Incident đang mở:** ID, severity, người điều phối, impact và trạng thái mới nhất.
3. **Hành động đã thực hiện:** thay đổi, kết quả, bằng chứng và rủi ro còn lại.
4. **Việc cần tiếp tục:** action, owner, deadline và điều kiện dừng.
5. **Watch items:** tín hiệu chưa cần page nhưng cần xem trong ca mới.
6. **Thay đổi gần đây:** release/config/dependency có liên quan.
7. **Escalation/contact:** người đã liên hệ và bước tiếp theo nếu chưa phản hồi.
8. **Xác nhận takeover:** người nhận, thời điểm và câu hỏi còn mở.

### Handover đồng bộ và bất đồng bộ

Handover đồng bộ qua cuộc gọi hoặc trao đổi trực tiếp phù hợp với incident đang mở, thay đổi rủi ro cao hoặc tình huống phức tạp. Handover bất đồng bộ qua incident system/ticket phù hợp với ca bình thường, nhưng cần người nhận xác nhận và có cách hỏi lại.

Không kết thúc ca chỉ vì note đã được gửi. Người nhận cần biết mình đã tiếp quản trách nhiệm và paging system cần phản ánh người đang trực. Nếu người nhận chưa xuất hiện hoặc không xác nhận, primary hiện tại phải dùng escalation path để tìm người thay thế.

### Bàn giao incident đang mở

Với incident đang diễn ra, người giao ca cần tóm tắt:

- Mốc thời gian quan trọng và diễn biến từ lần cập nhật gần nhất.
- Tác động hiện tại và phạm vi chưa xác định.
- Giả thuyết đã kiểm tra, kết quả và giả thuyết chưa kiểm chứng.
- Thay đổi đã thực hiện, lệnh/operation có tác động và trạng thái hiện tại.
- Quyết định của IC/service owner và các ràng buộc.
- Action đang chạy, người chịu trách nhiệm và deadline.
- Điều kiện escalation hoặc rollback tiếp theo.
- Thời điểm cập nhật stakeholder tiếp theo.

Người nhận cần lặp lại hoặc xác nhận các điểm quan trọng, nhất là owner của action và điều kiện dừng. Với incident lớn, IC nên chủ động công bố thay đổi người trực trong incident channel để mọi bên biết ai đang điều phối.

## Kiểm soát tải trực và khả năng phục hồi của đội ngũ

Lịch trực phải được điều chỉnh theo dữ liệu vận hành. Nếu primary nhận nhiều page đồng thời từ nhiều service, việc có secondary trên giấy không đủ nếu secondary không được route hoặc không có năng lực.

### Các chỉ số nên theo dõi

- Số page và incident theo người, ca, service và severity.
- Tỷ lệ page ngoài giờ và số lần bị đánh thức.
- Thời gian acknowledge, thời gian điều tra và thời gian cần hỗ trợ thêm.
- Số lần escalation sang secondary/domain specialist.
- Số incident đồng thời và số lần primary bị quá tải.
- Số ca swap, slot trống hoặc thay thế khẩn cấp.
- Tỷ lệ handover có xác nhận và action bị bỏ sót sau bàn giao.
- Phản hồi của người trực về tính rõ ràng của runbook và khả năng truy cập.
- Thời gian nghỉ/nghỉ bù sau incident kéo dài theo policy.
- Tỷ lệ page không có hành động và alert fatigue.

Các chỉ số này cần được dùng để cải thiện hệ thống và phân bổ tải, không dùng riêng lẻ để đánh giá hiệu suất cá nhân. Số page cao có thể do dịch vụ không ổn định hoặc alert nhiễu; cần tìm nguyên nhân hệ thống trước khi quy trách nhiệm cho người trực.

### Khi tải vượt khả năng

Nếu primary đang xử lý incident nhưng nhận thêm page, cần quy tắc ưu tiên và cơ chế gọi secondary. Nếu nhiều service dùng chung rota, IC hoặc duty manager có thể phân bổ thêm người. Có thể cần tạm chuyển page không khẩn cấp sang ticket hoặc giảm phạm vi trực trong thời gian ngắn theo quyết định có thẩm quyền.

Không giải quyết quá tải bằng cách mute page diện rộng. Xác định alert nào cần phản ứng, nhóm incident liên quan và owner. Sau incident, review số lượng page, concurrency và khả năng rota để điều chỉnh.

## Công cụ lịch trực và tích hợp paging

Lịch trực cần đồng bộ với hệ thống phát page. Nguồn lịch chính thức có thể là paging provider, incident platform hoặc hệ thống schedule được tích hợp. Calendar cá nhân hỗ trợ nhắc lịch nhưng không nên là nguồn duy nhất quyết định route production.

Kiểm tra các khả năng:

- Lịch có primary/secondary và override theo service/severity không?
- Có timezone, holiday, rotation, swap và exception không?
- Có thể xác nhận ai đang trực tại một timestamp trong quá khứ không?
- Page route có theo lịch mới sau khi swap hoặc thay ca không?
- Có escalation khi không acknowledge và fallback khi provider lỗi không?
- Có test notification mà không đánh thức toàn bộ đội không?
- Có audit cho thay đổi lịch, người sửa và thời điểm hiệu lực không?
- Có export hoặc API để incident tool tra cứu on-call hiện tại không?

### Kiểm thử đường liên hệ

Test cần xác nhận:

1. Page test được gửi đến đúng primary trong ca hiện tại.
2. Secondary nhận theo chính sách đồng thời hoặc escalation-only.
3. Khi primary không acknowledge, escalation đến đúng người trong thời gian quy định.
4. Swap ca cập nhật route và calendar.
5. Kênh dự phòng hoạt động khi ứng dụng chính không khả dụng.
6. Người nhận có thể acknowledge và hệ thống ghi trạng thái.
7. Lịch ngày lễ/múi giờ không tạo khoảng trống.
8. Người hết ca không tiếp tục nhận page sau khi takeover hoàn tất, trừ khi được giữ vai trò hỗ trợ rõ ràng.

Test page cần dùng receiver/schedule được chỉ định và thông báo trước. Không gửi test page tùy tiện đến rota production khi chưa thống nhất với người trực.

## Quyền truy cập và năng lực của người trực

Người trực cần có quyền tối thiểu nhưng đủ để thực hiện nhiệm vụ. Thiếu quyền có thể làm chậm incident; quyền quá rộng thường trực làm tăng rủi ro. Cần kiểm tra quyền truy cập trước khi xếp một người vào primary.

On-call readiness có thể bao gồm:

- Đăng nhập SSO/MFA và thiết bị đáp ứng policy.
- Quyền đọc dashboard, log, trace và incident system.
- Quyền truy cập runbook, service catalog và dependency map.
- Quyền thực hiện thao tác được phê duyệt hoặc yêu cầu JIT access.
- Kênh liên hệ secondary, IC, Security, DBA, platform và vendor.
- Hiểu severity, SLO, alert semantics và escalation policy.
- Hoàn thành shadowing hoặc diễn tập phù hợp.
- Biết cách mở incident, ghi timeline và bàn giao.

Không cấp quyền admin vĩnh viễn chỉ vì một người có tên trong lịch. Dùng role read-only mặc định và JIT theo action/resource khi cần. Runbook phải nêu cách yêu cầu quyền khẩn cấp và break-glass theo policy.

### Onboarding người mới vào rota

Một lộ trình onboarding tham khảo:

1. Đọc service overview, architecture, dependency map, SLI/SLO và service ownership.
2. Làm quen alert inventory, paging route, severity và escalation.
3. Đọc runbook cho các tình huống thường gặp và thao tác rủi ro cao.
4. Kiểm tra quyền truy cập và thực hiện thao tác read-only trong môi trường an toàn.
5. Shadow một hoặc nhiều ca cùng người có kinh nghiệm.
6. Thực hiện diễn tập: nhận page, acknowledge, mở incident, tìm evidence và handoff.
7. Được owner xác nhận năng lực trước khi làm primary độc lập.
8. Có secondary/mentor trong các ca đầu nếu cần.

Điều kiện đủ năng lực phải được định nghĩa theo service. Một kỹ sư có kinh nghiệm chung không mặc nhiên biết recovery procedure đặc thù của database hoặc domain nghiệp vụ.

## Runbook và handover phải khớp với rota

Lịch trực chỉ hoạt động khi người nhận có thể làm theo runbook. Runbook cần nêu service owner, primary/secondary route, escalation, quyền cần thiết, dashboard, bước xác minh và điều kiện phục hồi. Nếu runbook chỉ liên hệ một người đã rời nhóm, rota không thực sự có coverage.

Rà soát đồng bộ:

- Tên service và team trong alert trùng với service catalog.
- Primary/secondary route khớp lịch hiện tại.
- Runbook có kênh liên hệ dự phòng và domain escalation.
- Incident template có trường handover, owner và checkpoint.
- Dashboard/trace/log có quyền truy cập cho người trực.
- Vendor support detail còn hiệu lực và có hợp đồng tương ứng.
- Quy trình break-glass và JIT access hoạt động khi cần.
- Handover note liên kết đến incident và action record thay vì phụ thuộc chat riêng.

Sau khi thay đổi rota, team ownership hoặc paging provider, phải kiểm thử alert route và cập nhật runbook. Sau incident hoặc diễn tập, cập nhật hướng dẫn dựa trên điều đã học.

## Ví dụ: rota primary/secondary cho dịch vụ API giao dịch

Giả sử `orders-api` có coverage 24/7, một nhóm gồm nhiều kỹ sư đã được onboarding và có domain specialist cho database/platform. Rota tuần dùng một primary và một secondary; database và platform có rota riêng. Các thời gian acknowledge và escalation lấy từ incident policy của tổ chức.

Trong ca bình thường:

1. Page mức cao gửi đến primary `orders-api`.
2. Primary acknowledge, kiểm tra SLO dashboard, release gần nhất và runbook.
3. Nếu vấn đề thuộc database, primary gọi DBA on-call qua route được định nghĩa, đồng thời vẫn giữ ownership điều phối service incident.
4. Nếu primary không acknowledge, paging system gửi đến secondary; nếu cả hai không phản hồi, escalation chuyển đến duty manager/IC theo policy.
5. Nếu incident cần điều phối nhiều nhóm, IC được kích hoạt và phân công người điều tra, người ghi timeline và người cập nhật stakeholder.
6. Trước khi hết ca, primary cập nhật incident record, action đang mở và watch item.
7. Người primary ca sau xác nhận takeover; lịch/paging route được chuyển theo thời điểm hiệu lực.

Nếu ca cuối tuần có một incident kéo dài qua thời điểm đổi ca, người đang xử lý không tự động giữ trách nhiệm vô thời hạn. Họ bàn giao cho primary mới bằng cuộc gọi có xác nhận; IC công bố người tiếp quản và từng action được chuyển owner. Người cũ có thể ở lại hỗ trợ theo yêu cầu nhưng vai trò phải rõ.

## Mẫu lịch trực và handover record

YAML dưới đây minh họa cấu trúc rota và bản ghi bàn giao. Đây không phải schema bắt buộc của một paging provider cụ thể.

```yaml
on_call_schedule:
  service: orders-api
  timezone: Asia/Ho_Chi_Minh
  coverage: "24x7"
  rotation_period: "weekly"
  escalation_policy: "orders-api-escalation-v1"
  slots:
    - starts_at: "2026-12-07T00:00:00+07:00"
      ends_at: "2026-12-14T00:00:00+07:00"
      primary: "engineer-a"
      secondary: "engineer-b"
      status: confirmed
    - starts_at: "2026-12-14T00:00:00+07:00"
      ends_at: "2026-12-21T00:00:00+07:00"
      primary: "engineer-c"
      secondary: "engineer-d"
      status: confirmed
  contacts:
    incident_commander_route: "ic-oncall"
    database_route: "database-oncall"
    platform_route: "platform-oncall"
  review:
    owner: "service-owner"
    next_review: "2027-01-01"
```

Tên người, thời gian và route trong ví dụ là dữ liệu giả định. Lịch thật phải dùng timezone đúng, người đã đủ năng lực, slot không chồng lấn ngoài ý muốn và paging provider đã đồng bộ. Không dùng mẫu này làm nguồn lịch production nếu chưa tích hợp với hệ thống thực.

Mẫu handover:

```yaml
handover:
  service: orders-api
  from: "engineer-a"
  to: "engineer-c"
  shift_ends_at: "2026-12-14T00:00:00+07:00"
  accepted_at: "2026-12-14T00:05:00+07:00"
  service_health: "degraded"
  active_incidents:
    - id: "INC-2048"
      severity: "SEV-2"
      owner: "incident-commander"
      impact: "Checkout latency elevated in region-a"
      next_checkpoint: "2026-12-14T00:30:00+07:00"
  open_actions:
    - id: "ACT-17"
      description: "Verify database connection saturation after traffic shift"
      owner: "database-oncall"
      due_at: "2026-12-14T00:20:00+07:00"
  watch_items:
    - "Queue oldest-message-age is elevated but within processing objective"
  recent_changes:
    - "Release 2026.12.3 rolled back; schema remains expanded"
  confirmation:
    receiver_acknowledged: true
    paging_schedule_updated: true
```

Không ghi secret hoặc dữ liệu khách hàng vào handover. `accepted_at` cần phản ánh thời điểm người nhận xác nhận thực tế. Nếu chưa có xác nhận, trạng thái bàn giao vẫn pending và cần escalation.

## Diễn tập lịch trực và bàn giao

Trước khi đưa dịch vụ vào production, nên diễn tập ít nhất các tình huống liên quan đến nhận page, dự phòng và chuyển trách nhiệm. Bài diễn tập không cần tạo sự cố thật; có thể dùng test receiver hoặc tabletop theo policy.

| Kịch bản | Điều cần kiểm chứng | Bằng chứng |
|---|---|---|
| Page đến primary | Đúng người nhận trong slot hiện tại | Test notification, timestamp và acknowledgement |
| Primary không phản hồi | Secondary/escalation được gọi đúng thời hạn | Paging event và escalation log |
| Primary đang xử lý incident khác | Có thể gọi thêm người và phân chia trách nhiệm | Incident exercise record |
| Đổi ca giữa incident | Người mới tiếp quản incident và action rõ ràng | Handover note và takeover confirmation |
| Swap ca đột xuất | Calendar và paging route được cập nhật đồng nhất | Change audit và test page |
| Ngày nghỉ hoặc timezone transition | Không có khoảng trống coverage | Schedule validation và test route |
| Paging app không khả dụng | Kênh liên hệ dự phòng hoạt động | Fallback exercise |
| Người mới vào rota | Đủ quyền, kiến thức và runbook familiarity | Onboarding/shadowing sign-off |
| Vendor cần escalation | Contact, contract route và phạm vi support đúng | Vendor contact test hoặc tabletop |
| Nhiều service cùng page | Có cơ chế điều phối và phân bổ người | Multi-incident exercise |

Sau diễn tập, ghi finding về thời gian nhận, lỗi route, nội dung handover thiếu, quyền không đủ hoặc người nhận không biết bước tiếp theo. Mỗi finding cần owner, deadline và test lại sau khi sửa.

## Tích hợp vào Operational Readiness Review

ORR cần xác minh rằng lịch trực có coverage thật, route hoạt động và trách nhiệm được chuyển giao rõ ràng. Người đánh giá nên kiểm tra:

1. Dịch vụ cần business-hours, extended-hours, 24/7 hay follow-the-sun coverage? Căn cứ là gì?
2. Primary, secondary, domain specialist và incident commander được xác định rõ chưa?
3. Rota có đủ người đã onboarding, có khoảng nghỉ và kế hoạch cho ngày lễ/nghỉ phép không?
4. Paging system đồng bộ với lịch chính thức và timezone chưa?
5. Có acknowledgement timer, secondary escalation và fallback khi paging provider lỗi không?
6. Swap/override ca có approval, audit và cập nhật route không?
7. Người trực có quyền, thiết bị, MFA, dashboard, runbook và contact cần thiết không?
8. Handover có template, incident owner, action owner và receiver confirmation không?
9. Incident đang mở có quy trình takeover và công bố người điều phối mới không?
10. Có kiểm thử page, no-ack escalation, swap, ngày nghỉ và fallback channel không?
11. Có theo dõi tải trực, page ngoài giờ, incident đồng thời và alert fatigue không?
12. Các gap về staffing, skill coverage hoặc vendor support có owner và risk acceptance phù hợp không?

Bằng chứng có thể gồm rota đã phê duyệt, service ownership map, escalation policy, test page, acknowledgement/escalation log, access readiness record, onboarding sign-off, handover template, incident takeover record và kết quả diễn tập. Bằng chứng cần gắn với service, thời điểm, timezone và paging configuration thực tế.

Nếu lịch có tên người nhưng paging system không route đến họ, hoặc primary không có secondary/escalation cho dịch vụ cần coverage liên tục, readiness chưa được chứng minh. Nếu người trực không thể truy cập dashboard hoặc runbook, cần xử lý trước khi bàn giao. Một lịch đẹp trên calendar không thay thế kiểm thử nhận page và chuyển giao trách nhiệm.

## Checklist thiết lập lịch trực và bàn giao

- [ ] Mức coverage và thời gian hỗ trợ được xác định theo criticality, SLO và cam kết dịch vụ.
- [ ] Service/component thuộc phạm vi mỗi rota và dependency escalation được ghi rõ.
- [ ] Primary, secondary, specialist, IC và management escalation có trách nhiệm rõ ràng.
- [ ] Có đủ người đã onboarding; người mới được shadow trước khi trực độc lập.
- [ ] Độ dài ca và tần suất trực phù hợp tải, múi giờ và khả năng nghỉ ngơi.
- [ ] Ngày nghỉ, nghỉ phép, ngày lễ, DST và overlap window được tính đến.
- [ ] Lịch chính thức đồng bộ với paging provider và calendar.
- [ ] Mỗi slot có start/end timezone, primary, secondary và trạng thái xác nhận.
- [ ] Swap/override có người nhận, approval, audit và cập nhật route.
- [ ] Acknowledge timer, secondary escalation và fallback channel đã được kiểm thử.
- [ ] Người trực có identity, MFA, quyền tối thiểu, dashboard, log, trace và runbook.
- [ ] Runbook và service catalog phản ánh đúng owner, rota và contact hiện tại.
- [ ] Handover note bao gồm health, incident, action, watch, change, risk và checkpoint.
- [ ] Người nhận xác nhận takeover; paging route chuyển đúng thời điểm.
- [ ] Incident đang mở có owner mới và action được chuyển giao rõ ràng.
- [ ] Có diễn tập page, no-ack, swap, handover, multi-incident và vendor escalation phù hợp.
- [ ] Có chỉ số theo dõi tải trực, page ngoài giờ, handover quality và slot trống.
- [ ] Gap staffing/skill/vendor có owner, deadline và risk decision.

Mục không áp dụng cần ghi lý do. Mục đạt cần có bằng chứng từ lịch, paging event hoặc diễn tập thực tế. Không đánh dấu coverage đạt chỉ vì rota có người được gán; phải xác nhận người đó nhận được page, có thể hành động và có người tiếp quản khi ca kết thúc.

## Những sai lầm thường gặp

- **Chỉ ghi primary mà không có dự phòng:** page có thể bị bỏ lỡ khi primary mất kết nối hoặc đang xử lý incident khác. Thiết kế secondary và escalation có kiểm thử.
- **Secondary chỉ tồn tại trên lịch:** không nhận page hoặc không biết trách nhiệm. Đồng bộ paging route và xác nhận vai trò dự phòng.
- **Đưa người chưa được đào tạo vào rota:** họ có tên nhưng không thể xử lý. Dùng onboarding, shadowing và sign-off.
- **Chia ca chỉ theo số ngày:** bỏ qua tải page và gián đoạn ban đêm. Đo tải thực tế và cân bằng thời gian nghỉ.
- **Dùng lịch cá nhân làm nguồn duy nhất:** paging provider có thể route sai. Duy trì một nguồn chính thức và đồng bộ tự động.
- **Không ghi timezone:** tạo khoảng trống hoặc chồng lấn khi đổi vùng/DST. Lưu timezone định danh và kiểm tra chuyển đổi.
- **Đổi ca qua chat nhưng không cập nhật route:** người nhận không nhận page. Yêu cầu swap được xác nhận và đồng bộ lịch.
- **Kết thúc ca khi chưa có takeover:** incident hoặc action bị bỏ rơi. Người nhận phải acknowledge trách nhiệm.
- **Handover chỉ nói “đang theo dõi”:** ca sau không biết tín hiệu, ngưỡng và bước tiếp theo. Ghi evidence, owner, checkpoint và điều kiện escalation.
- **Primary phải tự xử lý mọi domain:** làm tăng thời gian phục hồi và quá tải. Xác định domain specialist và IC.
- **Nhiều rota chồng lên một người:** người trực không thể phản ứng với nhiều page đồng thời. Theo dõi concurrency và giới hạn phân công.
- **Không kiểm thử ngày lễ hoặc fallback:** coverage chỉ hoạt động trong tuần bình thường. Diễn tập lịch đặc biệt và kênh dự phòng.
- **Coi vendor support thay thế ownership nội bộ:** không rõ ai điều phối và chịu trách nhiệm với người dùng. Ghi RACI, hợp đồng và escalation nội bộ.
- **Không theo dõi sức khỏe người trực:** tải kéo dài làm tăng lỗi và nghỉ việc. Review alert fatigue, page ngoài giờ và thời gian phục hồi.
- **Không cập nhật rota/runbook sau thay đổi team:** page đi đến người cũ hoặc tài liệu sai. Đồng bộ service catalog, lịch và contact sau mỗi thay đổi.

Lịch trực chính, dự phòng và bàn giao ca là một phần của năng lực vận hành liên tục. Khi coverage được xác định theo nhu cầu dịch vụ, primary/secondary có trách nhiệm và quyền phù hợp, paging route được kiểm thử, lịch có thể xử lý thay ca và handover có xác nhận, nhóm duy trì được ownership xuyên suốt ngày đêm. Đây là bằng chứng thực tế để ORR xác nhận dịch vụ có người tiếp nhận sự cố và không mất thông tin khi chuyển giao production.
