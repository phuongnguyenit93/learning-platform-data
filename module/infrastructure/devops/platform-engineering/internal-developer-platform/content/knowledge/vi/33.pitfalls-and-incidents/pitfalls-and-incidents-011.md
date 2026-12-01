# Nền tảng có nhiều khả năng nhưng ít người hoàn thành hành trình cần thiết

## Nhiều tính năng không đồng nghĩa developer giải quyết được công việc

Internal Developer Platform (IDP) có thể cung cấp service catalog, project template, golden path, self-service API, provisioning workflow, môi trường phát triển, CI/CD, policy automation, secrets integration và observability. Tuy nhiên, một nền tảng có danh sách capability dài vẫn có thể thất bại nếu developer không tìm thấy đường đi phù hợp hoặc không hoàn thành được tác vụ đầu cuối.

Ví dụ, developer có thể tạo repository bằng template nhưng không biết cách đăng ký service vào catalog. Họ có thể yêu cầu database nhưng không hiểu request đang chờ approval hay đã được provision. Họ có thể triển khai thành công nhưng không tìm được log, metric hoặc runbook để vận hành. Mỗi capability riêng lẻ có thể hoạt động đúng, nhưng hành trình giữa chúng bị đứt đoạn.

Đây là một dạng thất bại về trải nghiệm sản phẩm và tích hợp quy trình. Người dùng nhìn thấy nhiều chức năng nhưng phải tự nối các bước, tìm owner, chuyển qua nhiều công cụ hoặc mở ticket để hoàn thành công việc. Khi ma sát lớn hơn lợi ích, họ quay lại quy trình cũ, tạo script riêng hoặc chỉ dùng một phần nhỏ của IDP.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, cần đánh giá thành công theo khả năng hoàn thành các journey quan trọng như tạo service mới, cấp tài nguyên, triển khai lên môi trường và vận hành service. Số lượng plugin, API, template hoặc lượt truy cập Portal chỉ phản ánh một phần hoạt động; chúng không chứng minh developer đã đạt được kết quả cần thiết.

Một nền tảng có nhiều capability nhưng tỷ lệ hoàn thành thấp cần trả lời:

- Developer đang cố hoàn thành công việc gì và kết quả mong muốn là gì?
- Họ dừng ở bước nào, vì sao và phải chuyển sang kênh nào?
- Những capability có thực sự được nối thành một hành trình không?
- Quyền, policy, metadata, approval và dependency có tạo ra điểm chờ không?
- Các công cụ dùng chung service identity và operation status nhất quán không?
- Người dùng có hiểu bước tiếp theo và cách xác nhận thành công không?
- Capability nào đang được dùng riêng lẻ nhưng không tạo ra giá trị đầu cuối?
- Nên đơn giản hóa, tích hợp, loại bỏ hay phát triển thêm điều gì?

Giải pháp thường bắt đầu bằng việc quan sát journey thực tế, tìm điểm đứt và sửa nguyên nhân. Thêm một tính năng mới trước khi hiểu lý do người dùng không hoàn thành các bước hiện tại có thể làm vấn đề phức tạp hơn.

## Phân biệt capability adoption với journey completion

### Một capability có thể được dùng mà công việc vẫn chưa hoàn tất

Giả sử một developer:

1. Mở Portal và tìm template.
2. Tạo repository.
3. Đăng ký service vào catalog.
4. Yêu cầu database.
5. Cấu hình secret reference.
6. Chạy pipeline.
7. Triển khai lên development.
8. Kiểm tra health và telemetry.

Portal có thể ghi nhận template đã được sử dụng, catalog có record mới và provisioning API nhận request. Nhưng nếu database không được cấp, secret không được liên kết hoặc pipeline không biết resource endpoint, developer vẫn chưa hoàn thành hành trình.

Capability adoption đo một thành phần được sử dụng. Journey completion đo người dùng đạt kết quả đầu cuối trong một phạm vi và điều kiện xác định.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Capability availability | Nền tảng có cung cấp chức năng không? | Có template Node.js |
| Capability adoption | Người dùng có sử dụng chức năng không? | 60% service mới được tạo từ template |
| Step completion | Một bước cụ thể có hoàn tất không? | 90% repository generation thành công |
| Journey completion | Người dùng có đạt kết quả đầu cuối không? | 45% service mới có deployment development đã xác minh |
| Time to value | Mất bao lâu để đạt kết quả có ích đầu tiên? | Thời gian từ bắt đầu onboarding tới deployment đầu tiên |
| Sustained use | Người dùng có tiếp tục sử dụng quy trình không? | Service tiếp tục deploy qua golden path trong các lần release sau |

Không nên dùng một tỷ lệ adoption cao để che giấu journey completion thấp. Hai chỉ số cần được xem cùng nhau.

### Xác định điểm bắt đầu và điều kiện hoàn tất

Một journey cần có trigger và outcome rõ. Ví dụ “tạo service mới” có thể bắt đầu khi developer chọn Create Service và kết thúc khi:

- Repository được tạo.
- Service identity và owner được đăng ký.
- Pipeline build/test thành công.
- Deployment vào môi trường development hoàn tất.
- Health check và telemetry được xác nhận.

Không phải mọi journey đều cần cùng điều kiện hoàn tất. Journey cấp database có thể kết thúc khi resource sẵn sàng, secret reference được tạo và service xác nhận kết nối thành công. Journey release production có thể cần approval, rollout và health verification.

Điều kiện hoàn tất cần phản ánh kết quả người dùng nhận được, không chỉ trạng thái nội bộ như request accepted hoặc workflow started.

### Phân biệt journey của developer và workflow nội bộ

Một workflow backend có thể có nhiều step nhưng không nhất thiết tương ứng với trải nghiệm người dùng. Ngược lại, một bước developer thấy là “Tạo service” có thể kích hoạt nhiều workflow nội bộ.

Nên mô hình hóa cả hai:

- User journey: các hành động và quyết định người dùng nhìn thấy.
- System workflow: các API, policy, queue, provisioner và controller thực hiện phía sau.

Khi một journey thất bại, cần nối được event từ giao diện tới operation và resource đích. Nếu chỉ có log ở từng hệ thống riêng, đội Platform khó biết developer bị dừng ở đâu.

## Dấu hiệu nhận biết nền tảng nhiều tính năng nhưng ít giá trị đầu cuối

### Adoption cao ở đầu phễu, completion thấp ở cuối phễu

Các dấu hiệu thường gặp:

- Nhiều developer mở Portal nhưng ít người hoàn tất quickstart.
- Template được dùng nhiều nhưng ít service có deployment thành công.
- Provisioning request được tạo nhiều nhưng có tỷ lệ timeout, cancel hoặc ticket cao.
- Service catalog có nhiều record nhưng owner/dependency thiếu hoặc stale.
- Developer tạo repository bằng template rồi chuyển sang pipeline thủ công.
- Người dùng xem tài liệu nhiều lần nhưng vẫn hỏi cùng một câu.
- Nhiều operation ở trạng thái pending hoặc unknown.
- Các team duy trì script riêng dù capability tương ứng đã tồn tại.

Đây là tín hiệu để điều tra, không phải bằng chứng ngay lập tức rằng capability vô ích. Có thể journey bị chặn bởi một dependency bên ngoài hoặc nhóm người dùng chưa được cấp quyền.

### Người dùng thường xuyên chuyển kênh

Một hành trình bị phân mảnh thường buộc developer chuyển qua:

- Portal để tạo service.
- Source control để chỉnh file.
- Ticket system để xin quyền.
- Chat để hỏi trạng thái.
- Cloud console để kiểm tra resource.
- Kubernetes dashboard để xem deployment.
- Observability tool để tìm log.

Việc dùng nhiều công cụ không tự động là vấn đề. Vấn đề xuất hiện khi người dùng phải tự tìm đúng nơi, nhập lại thông tin, duy trì nhiều định danh hoặc không biết hệ thống nào là nguồn trạng thái có thẩm quyền.

### Nhiều thao tác thủ công sau bước tự động

Một workflow được quảng bá là self-service nhưng vẫn yêu cầu developer:

- Sao chép endpoint từ một màn hình sang file cấu hình.
- Tự tạo secret sau khi database được provision.
- Gửi ticket để catalog cập nhật owner.
- Chạy lệnh thủ công để hoàn tất deployment.
- Nhờ operator xác nhận request đã thành công.

Đây là dấu hiệu tích hợp chưa hoàn chỉnh. Cần phân biệt thao tác bắt buộc do policy với thao tác lặp lại chỉ vì hệ thống không chia sẻ dữ liệu.

### Capability trùng lặp hoặc không có owner

Portal có thể có nhiều template tương tự, nhiều đường provisioning cho cùng loại resource hoặc plugin không còn người duy trì. Developer không biết chọn phương án nào; Platform phải hỗ trợ nhiều implementation và tài liệu khác nhau.

Capability không có owner, version policy và lifecycle rõ ràng sẽ nhanh chóng trở thành một phần của platform sprawl.

## Phân tích nguyên nhân gốc

### Journey được thiết kế theo cấu trúc tổ chức

Portal có thể phản ánh ranh giới giữa các team Platform: catalog do một nhóm quản lý, provisioning do nhóm khác, CI/CD do nhóm khác nữa. Developer phải hiểu cách tổ chức này để ghép các bước.

Triệu chứng:

- Navigation chia theo tên team hoặc công cụ.
- Một task có nhiều entry point.
- Hướng dẫn phải liên kết qua nhiều khu vực không có thứ tự rõ.
- Người dùng không biết ai chịu trách nhiệm cho bước tiếp theo.

Cách xử lý là tổ chức entry point theo task và outcome, trong khi vẫn giữ ownership nội bộ ở phía sau. Developer nên thấy một journey thống nhất dù backend có nhiều owner.

### Service identity và metadata không nhất quán

Nếu template dùng repository name, catalog dùng service slug, cloud resource dùng project tag và pipeline dùng application ID, hệ thống phải duy trì mapping thủ công.

Hệ quả:

- Catalog không tìm thấy resource.
- Policy không xác định được owner.
- Provisioning không biết environment.
- Observability không liên kết được deployment với service.
- Cost report phân bổ sai hoặc đưa resource vào unallocated.

Cần dùng định danh ổn định xuyên suốt và xác định source of truth cho từng loại metadata. Không nên để người dùng nhập lại cùng một thông tin ở mỗi bước.

### Quyền và approval bị phân mảnh

Developer có thể được phép tạo repository nhưng không có quyền đăng ký catalog; được quyền request database nhưng thiếu membership ở tenant; hoặc đã có approval nhưng workflow không nhận được trạng thái.

Cần phân tích:

- Identity và group sync.
- RBAC/ABAC ở từng capability.
- Delegation và ownership.
- Approval state và approver availability.
- Policy decision và lý do deny.
- Thời gian chờ ở từng bước.

Không nên bỏ qua policy để làm journey trơn tru. Hãy tích hợp quyền và approval vào luồng, giải thích điều kiện và cho phép theo dõi trạng thái.

### Trạng thái operation không được chia sẻ

Portal có thể báo request accepted, nhưng worker và provisioner dùng state store khác nhau. Developer không biết request đang chạy, bị retry, đã thành công hay thất bại.

Các trạng thái như Submitted, Queued, Running, Waiting for Approval, Succeeded, Failed, Cancelled và Unknown cần có ý nghĩa thống nhất. Mỗi operation nên có ID và correlation ID để tra cứu xuyên suốt.

Nếu client timeout, không nên hướng dẫn gửi lại request ngay. Hãy cho người dùng tra operation trước để tránh tạo resource trùng.

### Reliability của dependency không được phản ánh vào journey

Một capability có thể hoạt động tốt khi kiểm thử riêng nhưng phụ thuộc vào identity provider, cloud API, source control hoặc artifact registry đang không ổn định.

Nếu lỗi dependency chỉ xuất hiện như “Something went wrong”, developer không biết chờ, thử lại hay yêu cầu hỗ trợ. Cần hiển thị trạng thái dependency phù hợp, retry guidance và fallback an toàn.

### Tài liệu và error message không gắn với bước hiện tại

Developer gặp lỗi ở provisioning nhưng chỉ tìm thấy tài liệu tổng quan về IDP. Error message không nêu field nào sai, policy nào từ chối hoặc cách sửa request.

Tài liệu nên được liên kết theo context:

- Tại bước chọn template: compatibility và use case.
- Tại bước provisioning: quota, approval và resource profile.
- Tại bước deploy: pipeline failure và health verification.
- Tại bước operate: dashboard, logs và runbook.

Tuy nhiên, không phải vấn đề nào cũng giải quyết bằng thêm tài liệu. Nếu người dùng phải sao chép dữ liệu hoặc lặp lại thao tác, có thể cần sửa workflow hoặc UX.

### Capability được xây từ góc nhìn kỹ thuật

Platform team có thể ưu tiên API, plugin hoặc controller mới vì đó là thành phần thú vị về kỹ thuật. Nhưng người dùng quan tâm tới việc tạo service, triển khai, vận hành và phục hồi.

Một capability chỉ tạo giá trị khi nó giải quyết được task trong bối cảnh thực tế. Trước khi phát triển, cần quan sát hành trình hiện tại và xác nhận vấn đề với developer.

## Đo funnel và tìm điểm rơi

### Xây dựng funnel cho một journey cụ thể

Ví dụ journey tạo service mới:

| Stage | Event bắt đầu | Điều kiện hoàn tất |
|---|---|---|
| Discover | Developer mở Create Service | Chọn template hợp lệ |
| Configure | Bắt đầu nhập thông tin | Input được validate |
| Generate | Gửi request tạo project | Repository được tạo |
| Register | Đăng ký service | Catalog có service ID và owner |
| Provision | Request tài nguyên | Resource sẵn sàng và liên kết đúng |
| Deliver | Chạy pipeline/deploy | Deployment đạt health check |
| Operate | Mở telemetry | Developer xác nhận log/metric/trace truy cập được |

Funnel phải có định nghĩa event và denominator rõ. Nếu developer có thể bắt đầu ở bước Provision cho service hiện có, không nên đưa họ vào funnel tạo service mới.

### Tính completion rate

Một phép đo đơn giản:

    Journey Completion Rate =
      Number of journeys reaching verified outcome
      / Number of eligible journeys started

Ví dụ, trong 30 ngày có 100 journey tạo service đủ điều kiện; 62 journey đạt deployment development đã xác minh. Completion rate là 62%.

Nên hiển thị thêm:

- Số journey bắt đầu.
- Số journey tới từng stage.
- Tỷ lệ chuyển tiếp giữa các stage.
- Tỷ lệ thất bại, hủy và bỏ dở.
- Thời gian tại từng stage.
- Số lần retry và handoff.

Không tính journey chưa đủ thời gian hoàn tất như một failure nếu workflow còn đang chạy trong SLA dự kiến. Có thể phân loại in-progress, completed, failed, cancelled và abandoned theo timeout policy.

### Phân biệt abandonment và failure

Abandonment xảy ra khi người dùng dừng trước khi đạt outcome mà không có failure event rõ ràng. Failure xảy ra khi hệ thống hoặc policy xác nhận tác vụ không thể tiếp tục trong điều kiện hiện tại.

Một người đóng browser không nhất thiết đã bỏ cuộc; workflow có thể tiếp tục chạy. Cần kết hợp client event, operation state và outcome event để phân loại.

### Theo dõi time-to-completion và waiting time

Tổng thời gian hành trình có thể gồm:

    Journey Time = Active Time + Automated Processing + Queue Wait + Human Wait + Rework

Không nên chỉ đo thời gian API xử lý. Developer có thể chờ approval 2 ngày trong khi API chỉ mất 2 giây.

Ghi timestamp cho:

- User action.
- Request accepted.
- Queue entered/left.
- Approval requested/granted/denied.
- Provisioning started/completed.
- Deployment started/verified.
- User confirmation nếu có.

Từ đó xác định bước nào có thời gian chờ lớn nhất và phần nào có thể tự động hóa hoặc làm rõ.

### Phân tầng theo cohort và persona

Funnel aggregate có thể che giấu nhóm người dùng gặp khó khăn. Nên phân tích theo:

- Developer mới và developer đã quen IDP.
- Team, tenant và product.
- Service type và runtime.
- Template/golden path version.
- Environment.
- Quyền và loại approval.
- Kênh bắt đầu journey.

Nếu người mới hoàn thành thấp nhưng người dùng cũ hoàn thành cao, có thể vấn đề nằm ở discoverability, access hoặc prerequisite. Nếu mọi cohort đều dừng ở provisioning, cần điều tra workflow hoặc dependency.

## Thiết kế instrumentation xuyên suốt

### Dùng journey ID và operation ID

Mỗi journey có thể có một journey ID để nhóm các thao tác của người dùng. Mỗi operation backend có operation ID riêng. Các event nên mang:

- journey_id.
- operation_id.
- request_id/correlation_id.
- actor hoặc principal reference theo chính sách privacy.
- tenant_id, team_id và service_id.
- capability/template version.
- stage và event type.
- timestamp và source system.
- outcome/reason code.

Không dùng email hoặc tên hiển thị làm khóa liên kết chính. Ưu tiên ID ổn định và giảm dữ liệu cá nhân được thu thập.

### Ví dụ event schema

~~~json
{
  "event_type": "journey.stage.completed",
  "journey_id": "jrn_01HXYZ",
  "operation_id": "op_01HABC",
  "service_id": "svc-inventory-api",
  "tenant_id": "tenant-commerce",
  "stage": "provision",
  "capability": "database.self-service",
  "capability_version": "2.4",
  "outcome": "succeeded",
  "occurred_at": "2026-12-01T03:00:00Z"
}
~~~

Đây là event minh họa. Schema thực tế cần quy định version, required fields, enum values, retention và privacy classification. Không đưa secret, raw token hoặc payload nhạy cảm vào event.

### Correlate frontend và backend

Khi developer bấm Create Service, frontend tạo hoặc nhận journey ID và truyền correlation context qua API. API tạo operation ID, sau đó workflow, provisioner và resource event tiếp tục mang ID liên quan.

Khi điều tra, operator có thể lần theo:

1. User journey event.
2. API request và policy decision.
3. Operation state transition.
4. Queue/worker execution.
5. Cloud/Kubernetes resource result.
6. Catalog update và deployment verification.

Nếu một hệ thống không hỗ trợ correlation header, có thể tạo mapping ở integration layer. Không nên nối event chỉ bằng timestamp gần nhau nếu có thể có nhiều request đồng thời.

### Instrumentation không được làm chậm workflow

Telemetry cho journey nên không đồng bộ với critical request path nếu việc ghi event có thể làm request thất bại. Dùng event buffer hoặc queue bền vững phù hợp, có retry và monitoring cho chính pipeline telemetry.

Nếu mất event, cần phát hiện completeness gap. Dashboard không nên hiển thị completion rate chính xác giả tạo khi event cuối của một số hệ thống không được thu thập.

### Bảo vệ privacy và dữ liệu người dùng

Chỉ thu thập thông tin cần để hiểu journey. Phân tích ở cấp team/service/cohort khi đủ; giới hạn quyền truy cập dữ liệu actor-level; xác định retention và mục đích sử dụng.

Không dùng journey telemetry để suy ra năng suất cá nhân nếu không có mục đích và governance riêng. Event nên tránh ghi command line, payload hoặc nội dung secret.

## Tìm điểm ma sát bằng định lượng và định tính

### Kết hợp funnel với phỏng vấn

Funnel cho biết người dùng dừng ở bước nào. Phỏng vấn và quan sát task giúp hiểu lý do.

Có thể hỏi:

- Bạn định hoàn thành công việc gì?
- Bạn kỳ vọng bước tiếp theo sẽ xảy ra như thế nào?
- Tại bước này, thông tin nào chưa rõ?
- Bạn có biết request đang ở trạng thái nào không?
- Bạn đã chuyển sang công cụ hoặc người nào khác?
- Điều gì khiến bạn quyết định dừng hoặc dùng cách thủ công?
- Nếu sửa một điều, điều gì sẽ giúp bạn hoàn thành nhanh hơn?

Nên quan sát người dùng thực hiện task trong môi trường an toàn. Đừng chỉ hỏi họ có thích Portal hay không; câu trả lời chung không chỉ ra ma sát cụ thể.

### Phân tích support tickets và workaround

Support ticket có thể được phân loại theo journey stage và nguyên nhân:

- Không tìm thấy capability.
- Không đủ quyền hoặc không rõ approval.
- Input/metadata không hợp lệ.
- Workflow pending hoặc timeout.
- Dependency lỗi.
- Resource được tạo nhưng không liên kết.
- Không biết kiểm tra kết quả.
- Tài liệu hoặc error message thiếu.

Workaround cũng là bằng chứng quan trọng. Script riêng, spreadsheet, chat request và cloud console thao tác thủ công có thể cho thấy một đoạn journey chưa được nền tảng hỗ trợ tốt.

### Journey map và friction log

Một journey map nên ghi:

- Hành động người dùng.
- Kỳ vọng và câu hỏi tại bước đó.
- Hệ thống họ phải tương tác.
- Owner của capability.
- Thời gian xử lý và chờ.
- Failure mode.
- Cảm xúc/độ tin cậy theo feedback.
- Cơ hội cải thiện.

Friction log tập hợp vấn đề có bằng chứng, kèm tần suất, mức độ ảnh hưởng và cohort. Điều này giúp tránh ưu tiên theo một câu chuyện đơn lẻ.

## Ưu tiên sửa hành trình thay vì thêm tính năng

### Tìm bottleneck lớn nhất

Một điểm ma sát đáng ưu tiên thường có:

- Nhiều người gặp.
- Làm journey dừng hoặc phải chuyển kênh.
- Tạo thời gian chờ lớn.
- Gây rework hoặc lỗi vận hành.
- Ảnh hưởng capability quan trọng.
- Có thể sửa với effort và risk hợp lý.

Có thể dùng mô hình ưu tiên:

    Friction Priority =
      (Reach x Impact x Confidence) / Effort

Thang điểm phải được định nghĩa nội bộ và dùng như công cụ thảo luận, không phải công thức khách quan tuyệt đối. Security, compliance hoặc reliability risk có thể là hard gate cần xử lý dù reach thấp.

### Ưu tiên end-to-end outcome

Thay vì phát triển thêm một màn hình cấu hình database, có thể cải thiện journey:

- Lấy service identity và environment từ catalog.
- Hiển thị resource profile phù hợp.
- Kiểm tra quota trước khi gửi.
- Tự động tạo secret reference.
- Liên kết resource với service.
- Cập nhật operation status.
- Hướng dẫn kiểm tra kết nối.

Kết quả là developer hoàn thành tác vụ database provisioning mà không phải tự nối nhiều bước.

### Đơn giản hóa lựa chọn

Quá nhiều template, resource profile và đường triển khai khiến người dùng khó chọn. Có thể:

- Đưa lựa chọn khuyến nghị lên trước.
- Nhóm tùy chọn theo use case.
- Ẩn advanced settings cho người mới nhưng vẫn cho phép truy cập.
- Nêu rõ khi nào cần lựa chọn khác.
- Loại bỏ capability trùng hoặc đã deprecated.
- Giữ extension path cho use case đặc thù.

Không nên ép mọi service vào cùng một golden path nếu có yêu cầu khác biệt hợp lệ. Mục tiêu là làm lựa chọn phù hợp dễ nhận biết và giảm gánh nặng quyết định.

### Giữ trải nghiệm nhất quán giữa capability

Các capability nên thống nhất:

- Service ID, owner, tenant và environment.
- Tên trạng thái và reason code.
- Cách theo dõi operation.
- Cách hiển thị approval và quota.
- Cách cung cấp link tài liệu theo context.
- Cách xác minh success.
- Cách gửi feedback hoặc support request.

Tính nhất quán giúp người dùng học một mental model và áp dụng qua nhiều loại resource.

### Chỉ thêm capability khi có bằng chứng về nhu cầu

Một capability mới nên có:

- User problem cụ thể.
- Journey hiện tại và điểm thiếu.
- Người dùng mục tiêu.
- Outcome và metric.
- Cách tích hợp vào journey hiện có.
- Owner và lifecycle.
- Support/operational cost.

Nếu chưa rõ nhu cầu, hãy phỏng vấn, prototype hoặc chạy thử nhỏ. Không xây thêm plugin chỉ vì một công cụ có API.

## Thiết kế journey mẫu có thể kiểm chứng

### Ví dụ journey tạo service

Một flow thống nhất có thể gồm:

1. Chọn “Create Service” từ Portal.
2. Chọn loại workload theo use case.
3. Xác nhận team, tenant và service owner.
4. Chọn golden path được khuyến nghị.
5. Xem trước resource và policy mặc định.
6. Tạo repository và catalog record cùng service ID.
7. Provision resource cần thiết qua workflow có operation ID.
8. Liên kết endpoint/secret reference an toàn.
9. Build, test và deploy development.
10. Xác minh health và telemetry.
11. Hiển thị service ownership, dependency và support path.

Người dùng cần thấy tiến độ, bước đang chờ và hành động tiếp theo. Nếu cần approval, Portal phải nói ai cần phê duyệt và request đang chờ từ lúc nào.

### Ví dụ journey cấp database cho service hiện có

Một flow có thể:

1. Chọn service từ catalog.
2. Chọn environment và database profile.
3. Kiểm tra owner, quota và policy.
4. Gửi provisioning request.
5. Theo dõi operation.
6. Provisioner tạo database và access policy.
7. Secret manager tạo reference.
8. Catalog cập nhật dependency.
9. Portal hiển thị endpoint reference và validation status.
10. Developer chạy connection check.

Nếu bước 7 hoặc 8 thất bại sau khi database đã tạo, workflow cần reconciliation thay vì bắt developer tạo database lần nữa.

### Hành trình phải hỗ trợ failure path

Một journey hoàn chỉnh cần chỉ rõ:

- Validation failure: field nào sai và cách sửa.
- Quota exceeded: limit, current usage và đường yêu cầu increase.
- Approval pending: approver và trạng thái.
- Dependency unavailable: retry guidance và trạng thái service.
- Partial success: resource nào đã tạo và cách tiếp tục.
- Unknown state: cách tra operation và reconcile.
- Cancellation: resource nào sẽ được cleanup.

Không nên chỉ thiết kế happy path rồi để người dùng tự xử lý mọi lỗi.

## Ví dụ xuyên suốt: nhiều capability nhưng ít service tới deployment đầu tiên

Một tổ chức đã triển khai Portal, catalog, ba template, self-service database, CI pipeline và observability integration. Dashboard ghi nhận nhiều lượt truy cập và hàng trăm repository được tạo mỗi tháng. Tuy nhiên, chỉ 35% service mới có deployment development được xác minh trong vòng bảy ngày.

**1. Xác định journey:** Đội Platform chọn journey “Tạo service mới tới deployment development đầu tiên”. Completion được tính khi catalog record hợp lệ, pipeline thành công và workload đạt health check.

**2. Đo funnel:** Trong 200 journey bắt đầu, 180 chọn được template, 160 tạo repository, 145 đăng ký catalog, 100 hoàn tất provisioning và 70 có deployment đã xác minh. Tỷ lệ completion là 35%.

**3. Tìm điểm rơi:** 45 journey dừng ở provisioning. Phân tích operation cho thấy phần lớn request chờ approval hoặc bị thiếu tenant quota. Một nhóm khác có database nhưng pipeline không nhận được secret reference.

**4. Quan sát người dùng:** Developer không biết quota thuộc tenant hay team, không thấy approver và phải hỏi Platform qua chat. Khi database tạo xong, họ tự sao chép endpoint vào pipeline variable.

**5. Ưu tiên:** Platform chọn ba thay đổi: hiển thị quota và approval state ngay trong form; tự động liên kết secret reference vào service workflow; thống nhất operation status giữa Portal và provisioning API.

**6. Thử nghiệm:** Thay đổi được triển khai cho một cohort nhỏ. Team đo lại completion, provisioning wait, manual handoff và lỗi kết nối database. Không thêm template mới trong giai đoạn thử nghiệm.

**7. Đánh giá:** Completion tăng lên 62% trong cohort thử nghiệm; thời gian chờ provisioning giảm và số ticket hỏi trạng thái giảm. Đội tiếp tục phân tích các journey còn dừng ở pipeline và health verification.

**8. Mở rộng:** Sau khi kiểm tra reliability, policy và feedback, Platform mở rollout cho các team còn lại. Các template và integration không được dùng hoặc trùng lặp được đưa vào review lifecycle.

~~~mermaid
flowchart TD
    A[Start: create service journey] --> B[Choose template]
    B --> C[Generate repository]
    C --> D[Register service and owner]
    D --> E[Provision required resources]
    E --> F{Approval and quota passed?}
    F -->|No| G[Show reason, owner and next action]
    G --> E
    F -->|Yes| H[Create resource and secret reference]
    H --> I[Build and deploy]
    I --> J{Health and telemetry verified?}
    J -->|No| K[Show failure context and recovery guide]
    K --> I
    J -->|Yes| L[Journey completed]
~~~

Ví dụ cho thấy vấn đề không nằm ở việc thiếu tính năng. Các capability đã tồn tại nhưng không chia sẻ trạng thái, metadata và bước tiếp theo. Cải thiện tích hợp giúp người dùng hoàn thành công việc với ít handoff hơn.

## Đo hiệu quả sau khi sửa journey

### Chỉ số chính

Có thể theo dõi:

- End-to-end journey completion rate.
- Time to first successful outcome.
- Median và p90 time-to-completion.
- Step conversion rate.
- Abandonment và failure rate.
- Manual handoff per journey.
- Retry/rework count.
- Support ticket per completed journey.
- Tỷ lệ sustained use sau lần đầu.

Mỗi metric cần scope, denominator và thời gian quan sát rõ. Không nên so completion của journey tạo service với journey deploy release nếu điều kiện hoàn tất khác nhau.

### Guardrail metrics

Completion tăng nhưng chất lượng giảm không phải thành công. Cần theo dõi:

- Change failure rate và rollback.
- Provisioning defect và orphaned resource.
- Policy violation và exception.
- Security/access review.
- Platform SLO và dependency availability.
- Cost per completed journey.
- Resource quota và capacity pressure.

Không nên làm journey nhanh hơn bằng cách bỏ qua approval hoặc giảm validation bắt buộc.

### Phân tích cohort trước và sau

Khi sửa journey, so sánh cohort được áp dụng với baseline hoặc nhóm tương tự chưa áp dụng. Ghi nhận thay đổi khác như template version, staffing, policy và CI runner.

Nếu rollout theo giai đoạn, có thể so sánh:

- Team đã dùng flow mới.
- Team tiếp tục flow cũ trong cùng kỳ.
- Service type và maturity tương đồng.

Đây là bằng chứng hỗ trợ quyết định rollout, không phải lúc nào cũng chứng minh quan hệ nhân quả tuyệt đối. Cần công bố sample size và giới hạn.

### Review theo từng stage

Không chỉ nhìn completion tổng. Nếu completion tăng nhưng một stage vẫn có p90 wait cao, bottleneck có thể sắp trở thành giới hạn tiếp theo khi adoption mở rộng.

Review:

- Conversion từng stage.
- Waiting time và processing time.
- Reason code của failure.
- Handoff và support contact.
- Cohort/persona bị ảnh hưởng.
- Capability owner và action item.

## Quản trị vòng đời capability và giảm platform sprawl

### Capability cần owner và lifecycle

Mỗi capability nên có:

- Product owner hoặc technical owner.
- User problem và supported use case.
- Consumer và adoption evidence.
- Version/compatibility.
- SLO và support model.
- Documentation và runbook.
- Deprecation policy.
- Review date và success criteria.

Capability ít được dùng không nhất thiết phải xóa ngay. Có thể phục vụ use case hiếm nhưng quan trọng. Cần xem criticality, replacement path, operational cost và lý do không adoption trước khi quyết định.

### Phân loại capability

Có thể phân loại:

- Core path: được khuyến nghị cho phần lớn use case.
- Supported extension: dành cho nhu cầu đặc thù có owner.
- Experimental: thử nghiệm với phạm vi và thời hạn rõ.
- Deprecated: không khuyến nghị cho workload mới, có migration path.
- Retired: đã ngừng hỗ trợ và không còn consumer hợp lệ.

Phân loại giúp developer hiểu lựa chọn nào được hỗ trợ. Tránh để các capability thử nghiệm xuất hiện ngang hàng với đường chuẩn mà không có nhãn.

### Đánh giá capability theo journey

Một capability có thể:

- Giữ lại nếu giúp hoàn thành journey.
- Tích hợp sâu hơn nếu đang bị cô lập.
- Đơn giản hóa nếu có quá nhiều cấu hình.
- Thay thế nếu tạo nhiều lỗi hoặc khó vận hành.
- Deprecate nếu trùng lặp và có phương án thay thế.
- Mở rộng nếu nhu cầu được xác nhận và có owner.

Không nên dùng page view hoặc số API call làm căn cứ duy nhất để giữ capability.

## Những sai lầm thường gặp

- **Đếm số tính năng như thước đo thành công**: không cho biết developer đạt kết quả. Hãy đo journey completion.
- **Đo từng capability riêng lẻ**: bỏ sót bước nối giữa chúng. Hãy liên kết event đầu cuối.
- **Chỉ tối ưu happy path**: người dùng mắc kẹt khi approval, quota hoặc dependency lỗi. Hãy thiết kế failure path.
- **Tổ chức Portal theo team nội bộ**: developer phải hiểu org chart. Hãy tổ chức theo task và outcome.
- **Dùng nhiều service ID khác nhau**: metadata và operation không liên kết. Hãy dùng identity ổn định.
- **Không chia sẻ operation status**: người dùng gửi request lặp và hỏi support. Hãy dùng operation ID và state model nhất quán.
- **Chỉ đo API latency**: bỏ qua queue và human approval wait. Hãy đo end-to-end time.
- **Coi abandonment là failure ngay lập tức**: workflow có thể vẫn chạy. Hãy đối chiếu user event với backend state.
- **Thêm tài liệu cho mọi điểm ma sát**: workflow có thể cần tích hợp hoặc sửa UX. Hãy xác định nguyên nhân trước.
- **Thêm template mới khi template cũ khó dùng**: tăng lựa chọn và support burden. Hãy cải thiện default path trước.
- **Ép mọi workload vào một golden path**: use case đặc thù bị chặn. Hãy có extension được quản trị.
- **Bỏ qua policy để tăng completion**: tạo rủi ro bảo mật và vận hành. Hãy tích hợp policy vào journey.
- **Chỉ xem số liệu aggregate**: nhóm người mới hoặc service type đặc thù bị che khuất. Hãy phân tầng cohort.
- **Không có owner cho capability**: chức năng lỗi thời tiếp tục tồn tại. Hãy quản trị lifecycle và support.
- **Rollout rộng khi chưa kiểm chứng**: lỗi journey ảnh hưởng nhiều team. Hãy thử nghiệm theo cohort và theo dõi guardrail.

## Checklist chẩn đoán nền tảng nhiều khả năng nhưng ít người hoàn thành hành trình

- [ ] Xác định journey quan trọng và outcome có thể kiểm chứng.
- [ ] Phân biệt capability availability, adoption, step completion và journey completion.
- [ ] Định nghĩa trigger, eligible journey và terminal state.
- [ ] Mô hình hóa user journey cùng system workflow.
- [ ] Đo funnel, conversion, abandonment, failure và time-to-completion.
- [ ] Phân biệt active time, processing time, queue wait, human wait và rework.
- [ ] Dùng journey ID, operation ID và correlation ID xuyên suốt.
- [ ] Liên kết Portal, API, policy, workflow, resource, catalog và deployment event.
- [ ] Kiểm tra service identity, owner, tenant và environment consistency.
- [ ] Hiển thị approval, quota, operation state và next action rõ ràng.
- [ ] Kiểm tra dependency failure, partial success, timeout và unknown state.
- [ ] Phân tích support ticket, workaround và manual handoff.
- [ ] Phỏng vấn/quan sát developer theo task thực tế.
- [ ] Phân tầng kết quả theo persona, team, service type và capability version.
- [ ] Ưu tiên bottleneck theo reach, impact, confidence, effort và risk.
- [ ] Cải thiện end-to-end workflow trước khi thêm capability mới.
- [ ] Chuẩn hóa mental model, status, reason code và success verification.
- [ ] Có owner, version, SLO, support model và lifecycle cho mỗi capability.
- [ ] Thử nghiệm thay đổi với cohort nhỏ và theo dõi guardrail.
- [ ] Đo sustained use, reliability, cost và support demand sau rollout.

Nền tảng có nhiều khả năng nhưng ít người hoàn thành hành trình cần thiết thường đang gặp vấn đề về liên kết, khả năng khám phá hoặc điểm chờ giữa các capability. Khi Platform đo được journey đầu cuối, xác định điểm rơi bằng dữ liệu và quan sát người dùng, sau đó ưu tiên sửa bottleneck có tác động lớn, IDP có thể chuyển từ tập hợp công cụ thành con đường tự phục vụ giúp developer hoàn thành công việc thực tế.
