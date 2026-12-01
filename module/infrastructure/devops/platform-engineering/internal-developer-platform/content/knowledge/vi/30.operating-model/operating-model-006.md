# Phân bổ nguồn lực cho phát triển mới, vận hành và giảm công việc lặp lại

## Nguồn lực của đội Platform phải phục vụ cả hiện tại và tương lai

Đội Platform Engineering xây dựng Internal Developer Platform (IDP) như một sản phẩm nội bộ. Công việc của đội không dừng ở việc phát triển Portal, service catalog, template hay self-service API. Platform còn phải vận hành các capability đã phát hành, xử lý incident, hỗ trợ developer, cập nhật dependency, đáp ứng yêu cầu bảo mật và cải thiện độ tin cậy. Nếu toàn bộ nguồn lực tập trung vào tính năng mới, nền tảng có thể tích lũy nợ vận hành và trở nên khó duy trì. Nếu toàn bộ thời gian bị tiêu thụ bởi support và xử lý sự cố, đội không còn khả năng cải thiện sản phẩm.

Phân bổ nguồn lực là quá trình quyết định năng lực của đội được dùng cho những loại công việc nào, trong khoảng thời gian nào, với trách nhiệm và giới hạn ra sao. Một mô hình tốt cân bằng phát triển capability mới, vận hành dịch vụ hiện có, cải thiện độ tin cậy, giảm công việc lặp lại và đầu tư năng lực dài hạn.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, nguồn lực không chỉ là số người. Cần tính cả kỹ năng chuyên môn, thời gian on-call, khả năng xử lý dependency, ngân sách, cloud capacity, quyền quyết định và sự chú ý của những người giữ vai trò then chốt. Một đội có đủ headcount vẫn có thể thiếu năng lực nếu mọi thay đổi đều phụ thuộc vào một chuyên gia Kubernetes, một người quản lý identity hoặc một reviewer duy nhất.

Một kế hoạch phân bổ cần trả lời:

- Nhu cầu phát triển mới nào tạo ra giá trị lớn nhất cho developer và tổ chức?
- Năng lực tối thiểu nào phải dành cho vận hành, support và incident response?
- Bao nhiêu công việc lặp lại đang chiếm thời gian của đội?
- Việc nào nên tự động hóa để giảm tải lâu dài?
- Kỹ năng hoặc dependency nào đang là nút thắt?
- Làm thế nào xử lý công việc đột xuất mà không phá vỡ mọi cam kết?
- Khi nhu cầu vượt năng lực, công việc nào được trì hoãn và ai quyết định?
- Làm thế nào chứng minh việc phân bổ đã cải thiện trải nghiệm developer và độ tin cậy?

Không có một tỷ lệ cố định phù hợp cho mọi đội Platform. Tỷ lệ phát triển mới, vận hành và toil phải dựa trên mức độ trưởng thành, độ ổn định của nền tảng, quy mô người dùng, lịch sử incident, giai đoạn sản phẩm và mức tự phục vụ thực tế.

## Phân loại công việc trước khi chia năng lực

### Phát triển capability mới

Đây là công việc tạo ra hoặc mở rộng khả năng của IDP:

- Xây dựng self-service workflow mới.
- Phát triển service catalog hoặc developer portal.
- Tạo project template và golden path.
- Tích hợp cloud service, identity provider hoặc artifact registry.
- Mở rộng API và automation cho provisioning.
- Cải thiện developer experience hoặc khả năng khám phá tài liệu.
- Hỗ trợ một product domain hoặc loại workload mới.

Capability mới cần có người dùng mục tiêu, giả thuyết giá trị, phạm vi MVP, owner sản phẩm và tiêu chí đo adoption/outcome. Không nên xem mọi yêu cầu tính năng là ưu tiên phát triển; một yêu cầu chỉ phục vụ một trường hợp hiếm có thể phù hợp hơn với tài liệu, extension hoặc quy trình có kiểm soát.

### Vận hành dịch vụ hiện có

Run work là công việc cần để giữ các capability đã phát hành hoạt động:

- On-call và incident response.
- Theo dõi SLO, alert và capacity.
- Patch hệ điều hành, runtime, dependency và control plane.
- Quản lý certificate, secret, backup và restore.
- Xử lý request support và lỗi vận hành.
- Nâng cấp cluster, database, queue và integration.
- Access review, policy review và audit.
- Kiểm tra DR, failover và recovery procedure.

Run work thường không thể dừng hoàn toàn. Nếu không dành năng lực cho nó, các công việc này vẫn xuất hiện nhưng sẽ chen vào thời gian phát triển theo cách khó dự đoán hơn.

### Reliability và bảo trì chủ động

Reliability work giảm xác suất hoặc tác động của sự cố:

- Loại bỏ single point of failure.
- Cải thiện observability và alert quality.
- Tăng khả năng rollback, recovery và reconciliation.
- Giảm coupling giữa Portal, control plane và runtime.
- Cải thiện test, release safety và deployment automation.
- Nâng cấp dependency sắp hết hỗ trợ.
- Xử lý technical debt làm tăng rủi ro thay đổi.

Reliability work thường có lợi ích dài hạn nhưng dễ bị đẩy lùi bởi yêu cầu tính năng có deadline. Cần có tiêu chí ưu tiên dựa trên rủi ro, SLO và chi phí sự cố.

### Toil và công việc lặp lại

Toil là công việc vận hành thủ công, lặp lại, có thể dự đoán và thường tăng theo quy mô hệ thống hoặc số người dùng. Ví dụ:

- Cấp quyền giống nhau cho nhiều developer.
- Sửa tag hoặc metadata resource thủ công.
- Chạy lại workflow do lỗi có thể tự phục hồi.
- Tạo namespace, database hoặc pipeline theo checklist lặp lại.
- Xử lý ticket hỏi trạng thái request mà Portal có thể tự hiển thị.
- Dọn preview environment hết hạn bằng script thủ công.
- Tổng hợp báo cáo vận hành định kỳ từ nhiều nguồn.

Không phải mọi công việc vận hành đều là toil. Điều tra một incident hiếm, thiết kế kiến trúc mới hoặc xử lý một yêu cầu phức tạp có thể là công việc kỹ thuật cần phán đoán. Một lần làm thủ công để xử lý trường hợp đặc biệt cũng chưa chắc là toil.

Toil cần được đo để quyết định có nên tự động hóa. Nếu một công việc lặp lại ít xảy ra, chi phí tự động hóa có thể cao hơn lợi ích. Nếu công việc tăng tuyến tính theo số service hoặc developer, tự động hóa thường có giá trị rõ hơn.

### Năng lực dài hạn và công việc tổ chức

Một phần thời gian cần dành cho:

- Đào tạo và chia sẻ kiến thức.
- Pairing và giảm phụ thuộc chuyên gia đơn lẻ.
- Viết, cập nhật runbook và tài liệu.
- Review kiến trúc và threat model.
- Planning, retrospective và product discovery.
- Phối hợp với Security, Finance, SRE và product team.
- Tuyển dụng, onboarding và phát triển kỹ năng.

Đây là công việc tạo năng lực cho đội. Nếu kế hoạch chỉ tính ticket và story point, các hoạt động này sẽ bị xem như thời gian dư dù chúng quyết định khả năng duy trì và mở rộng nền tảng.

## Xây dựng mô hình capacity planning

### Phân biệt headcount, capacity và availability

Headcount là số người trong đội. Capacity là lượng công việc đội có thể hoàn thành trong một kỳ theo kỹ năng và điều kiện hiện tại. Availability là thời gian thực sự có thể dành cho công việc sau khi trừ nghỉ phép, đào tạo, on-call, họp bắt buộc và các trách nhiệm khác.

Không nên tính một engineer là 100% capacity cho dự án chỉ vì người đó làm toàn thời gian. Một người đang trực on-call, hỗ trợ migration và là reviewer duy nhất cho production change không có cùng availability với người không mang các trách nhiệm đó.

Có thể ước lượng capacity theo person-day hoặc person-week:

    Net Capacity = Gross Working Capacity - Planned Absence - Fixed Responsibilities

Trong đó:

- Gross working capacity: tổng ngày làm việc theo lịch của đội.
- Planned absence: nghỉ phép, ngày lễ, đào tạo hoặc thời gian đã cam kết cho hoạt động tổ chức.
- Fixed responsibilities: trực vận hành, lịch support hoặc vai trò bắt buộc không thể phân bổ cho roadmap.

Sau đó mới chia net capacity cho các nhóm công việc. Cách tính này không dự đoán chính xác mọi việc; nó giúp lập kế hoạch minh bạch và so sánh với actual effort.

### Lập capacity theo kỳ ngắn và dài

Capacity cần được xem ở nhiều nhịp:

- Theo tuần: on-call, incident, support và dependency đang chặn.
- Theo sprint hoặc chu kỳ 2-4 tuần: delivery commitment và maintenance.
- Theo quý: roadmap, hiring, platform investment và capacity forecast.
- Theo năm: headcount, budget, cloud commitment và năng lực chiến lược.

Kế hoạch quý không nên giả định mọi tuần đều có cùng capacity. Lịch nâng cấp cluster, audit, release freeze, DR exercise và mùa cao điểm của sản phẩm có thể làm nhu cầu vận hành thay đổi.

### Phân bổ theo nhóm công việc

Một mô hình tham khảo gồm:

| Nhóm | Mục tiêu | Ví dụ |
|---|---|---|
| Build | Tạo capability và sản phẩm mới | Template, self-service API, catalog |
| Run | Duy trì dịch vụ và hỗ trợ | On-call, support, patching |
| Improve | Giảm rủi ro và cải thiện hiệu năng | Reliability, technical debt, capacity |
| Automate toil | Loại bỏ công việc lặp lại | Auto-remediation, cleanup, self-service |
| Enable | Tăng năng lực và phối hợp | Docs, training, architecture, onboarding |

Tổ chức có thể gộp Improve và Automate toil trong báo cáo capacity nhưng vẫn nên phân biệt outcome. Reliability improvement giảm xác suất hoặc tác động sự cố; toil automation giảm thời gian thao tác lặp lại.

### Tỷ lệ là giả thuyết, không phải chỉ tiêu cứng

Đội mới vận hành một platform có thể cần dành phần lớn năng lực cho stabilization, support và reliability. Đội có nền tảng trưởng thành, automation tốt và SLO ổn định có thể dành nhiều hơn cho capability mới. Một giai đoạn migration hoặc incident liên tục sẽ làm tỷ lệ run tăng tạm thời.

Có thể bắt đầu bằng một giả thuyết phân bổ theo quý, ví dụ:

- 40-50% cho capability mới và roadmap.
- 25-35% cho vận hành và support.
- 10-20% cho reliability và technical debt.
- 5-10% cho toil automation và enablement.

Đây chỉ là các khoảng tham khảo để thảo luận; khi lập kế hoạch thực tế, cần chọn tỷ lệ cụ thể sao cho tổng các nhóm bằng 100% capacity đã phân bổ. Không nên ép các nhóm vào đúng tỷ lệ này hoặc coi phần trăm là mục tiêu thành tích. Nếu incident và toil đang tăng, cần thay đổi kế hoạch dựa trên dữ liệu.

### Giữ capacity buffer cho công việc không dự đoán được

Platform thường nhận incident, security request và dependency issue không thể lên roadmap từ đầu. Có thể dành một phần capacity buffer hoặc dùng historical unplanned work để dự báo.

Buffer quá nhỏ khiến roadmap liên tục bị phá vỡ. Buffer quá lớn làm giảm khả năng sử dụng năng lực cho công việc có giá trị. Cần xem lại tỷ lệ buffer sau mỗi vài chu kỳ bằng cách so sánh dự báo với actual interrupt work.

Không nên coi buffer là phần capacity trống để tự động nhận thêm feature. Nó có vai trò hấp thụ biến động và giữ cam kết thực tế.

## Ví dụ tính capacity cho đội Platform

### Từ headcount tới net capacity

Giả sử đội Platform có 8 engineer và lập kế hoạch cho chu kỳ 10 ngày làm việc:

| Thành phần | Person-days |
|---|---:|
| Gross capacity: 8 người x 10 ngày | 80 |
| Nghỉ phép, đào tạo và hoạt động cố định | -8 |
| Net capacity | 72 |

Trong 72 person-days, đội dựa trên dữ liệu ba chu kỳ trước để dành 34 ngày cho công việc run đã dự đoán:

| Run work | Person-days |
|---|---:|
| On-call và incident response dự kiến | 12 |
| Support và request vận hành lặp lại | 10 |
| Patching, backup, access review và maintenance | 12 |
| Tổng run allocation | 34 |

38 person-days còn lại được phân bổ cho thay đổi có kế hoạch:

| Planned change | Person-days |
|---|---:|
| Capability mới trong roadmap | 24 |
| Reliability và technical debt | 10 |
| Tự động hóa toil | 4 |
| Tổng planned change | 38 |

Phân bổ này không có nghĩa mọi engineer phải dành chính xác cùng tỷ lệ thời gian cho từng nhóm. Một người có thể trực on-call trong tuần đầu và tập trung roadmap ở tuần sau. Cần bảo đảm kỹ năng phù hợp có mặt tại thời điểm cần thiết.

### So sánh forecast với actual

Sau chu kỳ, actual run work có thể là 42 person-days thay vì 34 vì có incident cloud và certificate rotation khẩn cấp. Khi đó planned change thực tế chỉ còn 30 person-days hoặc một số công việc phải chuyển sang kỳ sau.

Điều cần làm:

- Ghi lại nguyên nhân 8 person-days phát sinh.
- Xác định phần nào là incident bất thường và phần nào là nhu cầu lặp lại.
- Cập nhật forecast nếu cùng loại việc xuất hiện nhiều kỳ.
- Đánh giá cam kết roadmap nào cần điều chỉnh.
- Không âm thầm yêu cầu đội làm bù bằng overtime.

Nếu 42 ngày run lặp lại trong nhiều chu kỳ, capacity model ban đầu đã không phản ánh thực tế. Đội cần tăng automation, cải thiện reliability, thay đổi support model hoặc bổ sung năng lực.

### Capacity theo kỹ năng

Giả sử tổng capacity còn nhưng mọi thay đổi identity đều cần một engineer duy nhất. Khi người đó nghỉ hoặc trực incident, work item identity sẽ bị chặn. Có thể theo dõi capacity theo skill:

- Kubernetes/runtime operations.
- Identity và access management.
- Networking và cloud infrastructure.
- CI/CD và artifact management.
- Security/policy engineering.
- Product/API engineering.
- Observability và incident management.

Cross-training, pairing, runbook và quyền review phù hợp giúp giảm bottleneck. Không nên giải quyết bằng cách chia đều mọi task cho người chưa có kỹ năng hoặc quyền cần thiết.

## Quản lý nhu cầu và ưu tiên công việc

### Một cửa tiếp nhận nhu cầu

Yêu cầu có thể đến từ developer, product team, Security, SRE, Finance, incident review hoặc leadership. Nếu mỗi nhóm có một kênh riêng, Platform khó nhìn thấy tổng demand và dễ ưu tiên theo người yêu cầu có tiếng nói lớn nhất.

Một intake process nên ghi:

- Người yêu cầu và nhóm hưởng lợi.
- Vấn đề hoặc outcome cần đạt.
- Capability/service bị ảnh hưởng.
- Số người hoặc service có thể hưởng lợi.
- Mức độ khẩn cấp và deadline thực.
- Rủi ro nếu không làm.
- Effort sơ bộ và dependency.
- Cách đo thành công.
- Owner phía Platform và requester.

Không phải mọi yêu cầu cần một biểu mẫu dài. Một ticket incident có thể dùng quy trình incident; một ý tưởng roadmap có thể bắt đầu bằng mô tả ngắn. Quan trọng là mọi demand có thể được nhìn thấy và phân loại.

### Ưu tiên theo giá trị, rủi ro và chi phí trì hoãn

Có thể xem xét:

- Developer impact: số nhóm hoặc người dùng được cải thiện.
- Business impact: ảnh hưởng tới mục tiêu sản phẩm.
- Reliability/security risk: rủi ro nếu trì hoãn.
- Cost of delay: thiệt hại hoặc cơ hội mất đi theo thời gian.
- Effort và uncertainty: nguồn lực và mức chưa rõ.
- Reuse: khả năng capability được nhiều service dùng lại.
- Operational cost: chi phí vận hành mới mà capability tạo ra.

Một feature được nhiều người yêu cầu chưa chắc có giá trị cao nếu nó làm tăng đáng kể độ phức tạp vận hành. Một việc giảm rủi ro security có thể cần ưu tiên dù số người dùng trực tiếp ít.

### Dùng scoring có kiểm soát

Một mô hình đơn giản có thể chấm điểm impact, urgency, risk reduction, reach và effort. Điểm số hỗ trợ thảo luận, không thay thế quyết định của product owner hoặc incident commander.

Ví dụ:

    Priority Index = (Impact + Urgency + Risk Reduction + Reach) / Effort

Các thang điểm phải được định nghĩa rõ và không nên so trực tiếp các loại công việc khác bản chất nếu dữ liệu không tương đương. Incident đang ảnh hưởng production không nên xếp hàng phía sau một feature chỉ vì feature có score cao.

### Phân biệt expedite, fixed-date và standard work

Có thể phân loại:

- Expedite: incident, security exposure hoặc outage cần xử lý ngay; giới hạn số việc expedite đồng thời.
- Fixed-date: audit, contract hoặc migration có deadline thực; lập kế hoạch ngược và xác nhận dependency.
- Standard: roadmap và cải tiến theo thứ tự ưu tiên.
- Intangible/maintenance: nợ kỹ thuật, documentation, reliability và automation; cần capacity riêng để không bị bỏ quên.

Nếu quá nhiều việc được gắn expedite, hệ thống ưu tiên đã mất ý nghĩa. Cần người có thẩm quyền xác nhận điều kiện expedite và review sau sự kiện.

### Giới hạn work in progress

WIP limit giúp đội hoàn thành công việc đang làm trước khi nhận thêm việc. Nhiều task mở cùng lúc làm tăng context switching, thời gian chờ review và dependency contention.

Có thể đặt WIP theo:

- Team hoặc workstream.
- Loại công việc.
- Trạng thái chờ external dependency.
- Số migration hoặc rollout rủi ro cao đang chạy.
- Số incident/expedite đang được xử lý.

WIP limit không nên ngăn xử lý incident nghiêm trọng. Nó giúp hiển thị trade-off: khi có việc khẩn cấp mới, việc nào phải dừng hoặc chuyển trạng thái.

## Tổ chức trách nhiệm giữa build và run

### Product team sở hữu capability sau khi phát hành

Platform capability cần có owner sau launch. Nếu nhóm phát triển tính năng chuyển ngay sang dự án khác, support và maintenance sẽ rơi vào một nhóm vận hành không có đủ kiến thức.

Có thể dùng nguyên tắc:

- Team xây dựng chịu trách nhiệm vận hành capability trong giai đoạn đầu.
- Ownership và runbook được xác định trước production release.
- Telemetry, alert, SLO và support model là tiêu chí release.
- Team nhận bàn giao có quyền truy cập và kỹ năng phù hợp.
- Incident/postmortem tạo feedback vào roadmap.

Build và run không nhất thiết phải do hai team tách biệt. Điều quan trọng là ownership và capacity vận hành được tính vào chi phí vòng đời của capability.

### On-call rotation và load balancing

On-call nên được tổ chức để không làm một số người liên tục mất khả năng làm roadmap. Cần:

- Lịch trực primary/secondary rõ.
- Escalation path theo service/dependency.
- Handover và runbook.
- Theo dõi alert volume, page rate và after-hours load.
- Compensatory time hoặc cách phục hồi sau ca trực theo chính sách tổ chức.
- Review alert không actionable và nguồn toil.

Nếu cùng một người vừa trực primary, vừa là reviewer duy nhất và owner của roadmap quan trọng, capacity của họ cần được điều chỉnh. Không nên lập kế hoạch như thể thời gian on-call không ảnh hưởng công việc khác.

### Rotating support và specialist support

Một mô hình có thể luân phiên support giữa các engineer để chia sẻ hiểu biết và tránh một người làm help desk toàn thời gian. Tuy nhiên, công việc chuyên sâu như identity, network hoặc database có thể cần specialist escalation.

Mô hình phù hợp thường kết hợp:

- First response luân phiên cho request phổ biến.
- Service owner xử lý lỗi thuộc capability của mình.
- Specialist hỗ trợ vấn đề chuyên môn cao.
- Product/Platform lead xử lý ưu tiên và trade-off.
- Tài liệu và automation giảm nhu cầu hỏi lặp.

Nếu support rotation làm mọi người liên tục bị gián đoạn, có thể tạo support window hoặc triage queue để gom request, miễn là không làm chậm incident quan trọng.

### Phân biệt support, incident và product discovery

Support là trợ giúp người dùng sử dụng capability hiện có. Incident là sự cố làm suy giảm hoặc mất dịch vụ cần response theo severity. Product discovery là tìm hiểu nhu cầu và vấn đề trước khi xây capability.

Ba loại công việc cần cách đo khác nhau:

- Support: volume, response time, resolution time, repeat contact.
- Incident: severity, impact, time to detect/recover, follow-up actions.
- Discovery: vấn đề được xác thực, giả thuyết, prototype và quyết định đầu tư.

Gộp tất cả thành một loại ticket làm mất thông tin về nguyên nhân tiêu thụ capacity.

## Đo và giảm toil một cách có hệ thống

### Định nghĩa toil có thể áp dụng

Một công việc thường có đặc điểm toil khi:

- Mang tính thủ công và lặp lại.
- Có thể dự đoán trước các bước.
- Không tạo ra giá trị lâu dài tương ứng với thời gian bỏ ra.
- Tăng theo quy mô service, developer hoặc resource.
- Có thể được chuẩn hóa, tự động hóa hoặc loại bỏ.

Không nên gắn nhãn toil cho mọi công việc không thích làm. Điều tra incident phức tạp hoặc thiết kế một capability mới có thể cần chuyên môn và phán đoán.

### Đo toil bằng thời gian và tần suất

Có thể ghi:

- Loại tác vụ.
- Số lần thực hiện trong kỳ.
- Thời gian trung vị mỗi lần.
- Tổng person-hours.
- Số người tham gia.
- Tỷ lệ phải làm lại.
- Mức độ ảnh hưởng nếu thao tác sai.
- Khả năng tự động hóa.

Tổng toil time:

    Toil Hours = Occurrences x Median Handling Time

Ví dụ, cấp quyền thủ công xảy ra 40 lần mỗi tháng, trung vị 15 phút mỗi lần:

    40 x 15 minutes = 600 minutes = 10 hours/month

Nếu automation cần 3 ngày công để xây dựng và 2 giờ/tháng để duy trì, thời gian hoàn vốn theo effort trực tiếp xấp xỉ:

    Payback = 24 engineering hours / (10 - 2 saved hours per month)
            = 3 months

Đây là ước lượng đơn giản. Cần tính thêm thời gian review, vận hành, security control, lỗi automation và giá trị giảm lead time cho developer.

### Chọn việc để tự động hóa

Ưu tiên các tác vụ:

- Có tần suất cao.
- Quy tắc rõ và ít ngoại lệ.
- Tạo nhiều lỗi do thao tác thủ công.
- Có dữ liệu đầu vào đáng tin cậy.
- Có API hoặc interface ổn định.
- Có thể rollback hoặc reconcile.
- Đang chặn nhiều developer.

Không nên tự động hóa một quy trình chưa được hiểu hoặc còn thay đổi liên tục. Trước tiên cần chuẩn hóa policy, input và trạng thái; sau đó mới tự động hóa.

### Tính tổng chi phí sở hữu của automation

Automation có thể tạo thêm chi phí:

- Xây dựng và kiểm thử.
- Monitoring và alert.
- Secret/credential management.
- API version maintenance.
- Exception handling.
- Incident response khi automation lỗi.
- Documentation và ownership.

Một script không có owner, test và telemetry có thể trở thành toil mới. Automation tốt phải giảm tổng công việc thủ công và không tạo ra rủi ro vận hành lớn hơn.

### Vòng lặp cải tiến toil

Quy trình có thể gồm:

1. Thu thập và phân loại toil.
2. Đo tần suất, thời gian và rủi ro.
3. Xác định nguyên nhân gốc.
4. Chuẩn hóa input và policy.
5. Chọn automation hoặc loại bỏ bước không cần thiết.
6. Triển khai theo canary hoặc phạm vi nhỏ.
7. Đo thời gian tiết kiệm và lỗi phát sinh.
8. Cập nhật runbook, owner và alert.
9. Dùng capacity tiết kiệm được cho reliability hoặc capability mới.

Không nên chỉ đo số script được viết. Outcome là thời gian toil giảm, lỗi thao tác giảm và developer tự hoàn thành công việc nhiều hơn.

## Bảo vệ capacity cho reliability và giảm nợ kỹ thuật

### Reliability work cần backlog riêng

Reliability improvement có thể gồm:

- Loại bỏ single point of failure.
- Cải thiện backup/restore và disaster recovery.
- Giảm alert noise.
- Cải thiện SLO instrumentation.
- Tăng khả năng rollback và progressive delivery.
- Giảm queue backlog và retry storm.
- Nâng cấp dependency có rủi ro.
- Tách failure domain và giới hạn blast radius.

Nếu các việc này chỉ được làm khi còn thời gian, chúng thường bị đẩy lùi bởi roadmap. Có thể dành capacity theo quý hoặc gắn reliability work với capability đang phát triển.

### Sử dụng SLO và error budget để ưu tiên

Service Platform có SLO cho availability, latency hoặc operation success. Error budget cho biết mức độ lỗi có thể chấp nhận trong kỳ theo định nghĩa SLO.

Khi error budget bị tiêu thụ nhanh:

- Tạm giảm tốc độ thay đổi rủi ro cao.
- Ưu tiên remediation và reliability work.
- Điều tra incident lặp lại.
- Giảm toil do alert và retry.
- Cải thiện rollback/recovery.

Khi service ổn định, đội có thể tăng đầu tư vào capability mới. Không nên dùng error budget như cơ chế tự động cấm mọi release; cần đánh giá severity, trend và loại thay đổi.

### Theo dõi technical debt theo tác động

Không phải mọi khoản nợ kỹ thuật đều cần xử lý ngay. Ưu tiên theo:

- Tần suất làm chậm delivery.
- Rủi ro security hoặc end-of-life.
- Tác động tới incident và recovery.
- Chi phí thay đổi trong tương lai.
- Số capability bị chặn.
- Khả năng giảm toil hoặc shared bottleneck.

Backlog debt nên có mô tả hậu quả và owner, không chỉ ghi “refactor module X”. Điều này giúp product owner so sánh với công việc phát triển mới.

## Theo dõi hiệu quả phân bổ

### Forecast accuracy

So sánh capacity dự kiến với actual theo từng nhóm:

- Build/roadmap.
- Run/support.
- Incident.
- Reliability.
- Toil automation.
- Enablement.

Forecast accuracy giúp biết mô hình có phản ánh nhu cầu thực hay không. Nếu run work liên tục vượt forecast, cần cập nhật staffing, automation hoặc support model thay vì xem đó là ngoại lệ mãi mãi.

### Chỉ số flow

Có thể theo dõi:

- Throughput theo work type.
- Cycle time và lead time.
- Work item age.
- WIP và blocked time.
- Interrupt rate.
- Reopen/rework rate.
- Planned-to-unplanned work ratio.

Story point không phải thước đo capacity tuyệt đối giữa các team. Có thể dùng throughput và cycle time nội bộ để dự báo, nhưng cần tránh biến chúng thành mục tiêu cá nhân.

### Chỉ số vận hành và toil

Nên theo dõi:

- On-call pages theo người và service.
- Alert actionable ratio.
- Incident hours và after-hours load.
- Support ticket volume và repeat contact.
- Toil hours theo loại công việc.
- Tỷ lệ self-service completion.
- Số bước manual trong workflow.
- Automation failure và manual fallback rate.

Nếu số ticket giảm nhưng incident hoặc manual work ngoài hệ thống tăng, toil chưa chắc đã giảm.

### Chỉ số outcome

Kết quả dài hạn có thể gồm:

- Provisioning lead time.
- Time to first successful deployment.
- Developer waiting time.
- Deployment frequency và lead time for changes.
- Change failure và recovery time.
- Platform SLO và error budget.
- Cost per service hoặc per operation.
- Developer satisfaction theo task.

Không nên kết luận phân bổ tốt chỉ vì đội hoàn thành nhiều ticket hơn. Cần xem kết quả của người dùng và độ tin cậy của platform.

### Capacity review định kỳ

Trong mỗi review:

1. So sánh forecast với actual.
2. Xem run/incident/toil có xu hướng tăng hay giảm.
3. Xác định skill bottleneck và dependency wait.
4. Đánh giá roadmap item bị trì hoãn và cost of delay.
5. Kiểm tra SLO/error budget và reliability backlog.
6. Chọn toil automation có payback hợp lý.
7. Điều chỉnh buffer, staffing hoặc support model.
8. Công bố trade-off và cam kết mới.

Review cần dẫn tới quyết định cụ thể: tiếp tục, dừng, giảm scope, tự động hóa, chuyển owner hoặc bổ sung năng lực.

## Ví dụ xuyên suốt: tái cân bằng năng lực đội IDP

Đội Platform có 8 engineer đang chịu trách nhiệm Portal, catalog, template, provisioning API và Kubernetes runtime. Trong ba tháng, đội nhận thấy roadmap thường trễ, support ticket tăng và hai engineer dành phần lớn thời gian xử lý request cấp quyền cùng cleanup preview.

**1. Đo hiện trạng:** Team ghi nhận 38% capacity thực tế dùng cho run/support, 17% cho incident và maintenance ngoài kế hoạch, 35% cho roadmap và 10% cho enablement. Một phần support là thao tác cấp quyền và cleanup lặp lại.

**2. Phân tích toil:** Cấp quyền thủ công chiếm khoảng 10 giờ/tháng; cleanup preview chiếm 18 giờ/tháng; xử lý ticket hỏi trạng thái provisioning chiếm 12 giờ/tháng. Tổng 40 giờ/tháng có quy tắc tương đối rõ và có thể giảm bằng self-service, TTL và status visibility.

**3. Ưu tiên:** Đội chọn ba việc: self-service access request có policy, preview TTL controller và operation status page. Các việc này giảm toil và cải thiện trải nghiệm trực tiếp.

**4. Bảo vệ reliability:** Trong lúc xây capability, đội dành một phần capacity cho nâng cấp controller và cải thiện alert để giảm incident lặp lại. Roadmap feature ít tác động được lùi sang quý sau.

**5. Thực hiện:** Một engineer xây access workflow, hai người làm TTL controller và resource reconciliation, một người cải thiện operation status; on-call rotation và support triage tiếp tục được duy trì.

**6. Đo lại:** Sau hai chu kỳ, số giờ cleanup thủ công giảm, ticket hỏi trạng thái giảm và tỷ lệ request tự hoàn tất tăng. Tuy nhiên, access request exception vẫn cần review thủ công; đội giữ bước approval cho quyền nhạy cảm.

**7. Tái đầu tư:** Thời gian tiết kiệm được chuyển sang cải thiện golden path và DR automation. Team tiếp tục đo run load để xác định liệu mức giảm toil có bền vững hay chỉ chuyển công việc sang một nhóm khác.

Sơ đồ phân bổ và cải tiến:

~~~mermaid
flowchart TD
    A[Collect demand and actual work] --> B[Classify build, run, reliability, toil and enablement]
    B --> C[Estimate net capacity and skill constraints]
    C --> D[Prioritize by impact, risk and cost of delay]
    D --> E[Set WIP and operational reserve]
    E --> F[Deliver capability and operate platform]
    F --> G[Measure toil, reliability and developer outcomes]
    G --> H{Recurring manual work or reliability gap?}
    H -->|Yes| I[Automate or improve reliability]
    I --> J[Measure saved effort and new operational cost]
    J --> K[Reinvest sustainable capacity]
    K --> A
    H -->|No| A
~~~

Ví dụ cho thấy mục tiêu không phải giảm run work bằng mọi giá. Đội cần giảm công việc lặp lại có thể loại bỏ, giữ đủ năng lực vận hành và dùng phần capacity bền vững được giải phóng cho cải tiến có giá trị.

## Những sai lầm thường gặp

- **Dành toàn bộ capacity cho roadmap**: support và incident chen vào làm trễ mọi cam kết. Hãy dự báo run load và giữ operational reserve.
- **Dành toàn bộ capacity cho vận hành**: nền tảng không tiến hóa và toil tiếp tục tăng. Hãy bảo vệ năng lực build và improve.
- **Dùng tỷ lệ cố định cho mọi quý**: nhu cầu và độ trưởng thành thay đổi. Hãy xem tỷ lệ là giả thuyết và điều chỉnh theo actual.
- **Coi headcount là capacity**: nghỉ phép, on-call và kỹ năng làm availability khác nhau. Hãy tính net capacity.
- **Chỉ phân bổ theo số người**: skill bottleneck có thể chặn cả workstream. Hãy theo dõi capacity theo kỹ năng và dependency.
- **Gọi mọi support là toil**: bỏ qua công việc cần phán đoán. Hãy dùng tiêu chí lặp lại, dự đoán được và có thể chuẩn hóa.
- **Tự động hóa quy trình chưa ổn định**: script tạo thêm ngoại lệ và support. Hãy chuẩn hóa input, policy và trạng thái trước.
- **Đo số automation thay vì thời gian tiết kiệm**: không chứng minh được outcome. Hãy đo toil trước/sau và chi phí duy trì.
- **Không dành capacity cho reliability**: nợ kỹ thuật và incident tích lũy. Hãy có backlog và guardrail theo SLO.
- **Nhận mọi yêu cầu như việc khẩn cấp**: mất ưu tiên và tăng WIP. Hãy định nghĩa expedite policy.
- **Bắt đội bù capacity bằng overtime**: tạo mệt mỏi và rủi ro vận hành. Hãy điều chỉnh scope, buffer hoặc staffing.
- **Chuyển toil sang team khác**: tổng chi phí tổ chức không giảm. Hãy theo dõi end-to-end workflow.
- **Chỉ nhìn story point**: không thấy thời gian chờ và interrupt. Hãy kết hợp flow, operational load và outcome.
- **Không review forecast**: kế hoạch sai lặp lại qua nhiều chu kỳ. Hãy so forecast với actual và cập nhật mô hình.

## Checklist phân bổ nguồn lực cho phát triển mới, vận hành và giảm công việc lặp lại

- [ ] Phân loại rõ build, run, reliability, toil automation và enablement.
- [ ] Tính net capacity từ lịch làm việc, absence và fixed responsibilities.
- [ ] Lập kế hoạch theo kỳ ngắn, quý và năm.
- [ ] Dùng lịch sử incident, support và unplanned work để dự báo operational reserve.
- [ ] Xem tỷ lệ phân bổ là giả thuyết có thể điều chỉnh.
- [ ] Theo dõi capacity theo kỹ năng và specialist bottleneck.
- [ ] Có một cách tiếp nhận và hiển thị demand chung.
- [ ] Ưu tiên theo impact, urgency, risk, cost of delay, effort và reuse.
- [ ] Giới hạn expedite và work in progress.
- [ ] Xác định owner vận hành cho capability trước khi phát hành.
- [ ] On-call rotation có handover, runbook và cách phục hồi sau ca trực.
- [ ] Phân biệt support, incident, product discovery và toil.
- [ ] Đo tần suất, thời gian, rework và rủi ro của toil.
- [ ] Tính chi phí xây dựng, duy trì và lỗi của automation.
- [ ] Bảo vệ capacity cho reliability, technical debt và DR.
- [ ] Dùng SLO/error budget làm tín hiệu ưu tiên phù hợp.
- [ ] So sánh forecast với actual theo work type.
- [ ] Theo dõi throughput, cycle time, WIP, interrupt và blocked time.
- [ ] Đo developer waiting time, provisioning lead time và self-service completion.
- [ ] Đánh giá toil có giảm ở cấp toàn workflow hay chỉ chuyển sang team khác.
- [ ] Review capacity định kỳ và công bố trade-off.
- [ ] Chuyển thời gian tiết kiệm được vào capability hoặc reliability có outcome rõ.

Phân bổ nguồn lực cho phát triển mới, vận hành và giảm công việc lặp lại giúp đội IDP duy trì khả năng phục vụ trong khi vẫn cải thiện sản phẩm. Khi capacity được tính theo availability và kỹ năng, demand được ưu tiên minh bạch, toil được đo bằng thời gian thực tế và reliability có nguồn lực riêng, đội Platform có thể đưa ra cam kết phù hợp và tái đầu tư phần năng lực được giải phóng vào giá trị dài hạn.
