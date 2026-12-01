# Đo tỷ lệ sử dụng, người dùng quay lại và mức hoàn thành hành trình

## 1. Vì sao cần đo mức sử dụng và hành trình của IDP?

Internal Developer Platform (IDP) cung cấp portal, service catalog, template, self-service API, workflow provisioning, pipeline triển khai và các capability vận hành dùng chung. Việc một tính năng đã được triển khai hoặc có nhiều lượt đăng nhập chưa chứng minh rằng developer đang nhận được giá trị từ nền tảng.

Một IDP có thể có hàng nghìn tài khoản nhưng chỉ một nhóm nhỏ thực sự tạo service. Developer có thể mở portal nhiều lần nhưng không tìm được template phù hợp; một request có thể được gửi thành công nhưng bị bỏ dở ở bước approval; một nhóm có thể tạo service đầu tiên rồi quay lại dùng platform cho những service tiếp theo, trong khi nhóm khác quay về quy trình thủ công. Các tình huống này cần những phép đo khác nhau.

Đo tỷ lệ sử dụng (adoption/usage), người dùng quay lại (returning users/retention) và mức hoàn thành hành trình (journey completion) giúp trả lời ba câu hỏi:

- **Ai đang sử dụng IDP và capability nào được sử dụng?**
- **Người dùng có quay lại khi phát sinh nhu cầu tiếp theo không?**
- **Người dùng có hoàn thành được công việc từ lúc bắt đầu đến kết quả có giá trị không?**

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, các phép đo này cần phản ánh kết quả công việc của developer: tạo service đúng, cấp tài nguyên an toàn, triển khai thành công và tìm được thông tin để tiếp tục vận hành. Đăng nhập, page view hay số request chỉ là tín hiệu hành vi; chúng cần được đặt trong bối cảnh của hành trình và outcome thực tế.

## 2. Phân biệt adoption, usage, retention và journey completion

Các thuật ngữ có liên quan nhưng không thể dùng thay thế nhau.

| Khái niệm | Câu hỏi | Ví dụ IDP |
|---|---|---|
| Availability/eligibility | Ai có thể dùng capability? | Developer thuộc project đã được cấp quyền tạo service |
| Adoption | Bao nhiêu người/nhóm đủ điều kiện đã bắt đầu sử dụng? | Tỷ lệ developer đủ điều kiện đã tạo hoặc quản lý service qua IDP |
| Usage/engagement | Người dùng sử dụng thường xuyên hoặc sâu tới mức nào? | Số developer thực hiện thao tác self-service có ý nghĩa trong 28 ngày |
| Activation | Người dùng đã đạt giá trị đầu tiên chưa? | Service đầu tiên được tạo và deployment development thành công |
| Returning use | Người dùng có quay lại thực hiện một hành động có ý nghĩa trong kỳ sau không? | Developer quay lại tạo môi trường hoặc deploy service khác |
| Retention | Một cohort người dùng còn hoạt động sau một khoảng thời gian không? | Cohort onboard trong tháng vẫn có hành động self-service ở tuần thứ tư |
| Journey completion | Người dùng có hoàn thành toàn bộ hành trình mục tiêu không? | Từ chọn template tới service healthy và tìm được endpoint |
| Outcome/impact | Công việc có cải thiện không? | Giảm thời gian đưa service đầu tiên lên môi trường phát triển |

Một tính năng có thể có adoption cao nhưng journey completion thấp: nhiều người bắt đầu request nhưng ít người nhận được resource. Retention thấp cũng không nhất thiết là vấn đề nếu capability chỉ được dùng vài tháng một lần; cần so sánh với nhịp công việc tự nhiên.

## 3. Xác định đơn vị đo và mẫu số

Trước khi tính tỷ lệ, cần xác định đang đo người dùng, team, service, project hay operation. Mẫu số sai sẽ khiến chỉ số có vẻ tốt hoặc xấu dù hành vi không đổi.

### 3.1. Các đơn vị thường dùng

| Đơn vị | Dùng để đo | Lưu ý |
|---|---|---|
| User/developer | Adoption và returning use ở cấp cá nhân | Cần định nghĩa identity ổn định và loại tài khoản kỹ thuật |
| Team | Mức thâm nhập trong tổ chức và mức sử dụng theo nhóm | Một team có nhiều developer và nhiều service |
| Service | Adoption của template/capability theo vòng đời service | Một service có thể do nhiều người vận hành |
| Project | Mức sử dụng theo phạm vi ngân sách hoặc sản phẩm | Cần xử lý project đổi owner hoặc hợp nhất |
| Operation | Kết quả của request/provisioning/deployment | Một người có thể tạo nhiều operation |
| Journey instance | Một lần người dùng thực hiện hành trình cụ thể | Cần có journey ID và định nghĩa điểm bắt đầu/kết thúc |

Không cộng lẫn số user, team và service thành một chỉ số tổng. Có thể báo cáo song song để thấy adoption ở nhiều cấp.

### 3.2. Eligible population

Mẫu số của adoption nên là số đối tượng thực sự có khả năng và nhu cầu sử dụng capability trong kỳ đo. Ví dụ, tỷ lệ sử dụng tính năng tạo database chỉ nên tính developer thuộc project có quyền và use case cần database, không phải toàn bộ nhân viên công ty.

Định nghĩa eligibility cần rõ:

- Người dùng đã được provision account và có quyền phù hợp.
- Team/project đã onboard vào IDP.
- Capability đã khả dụng ở environment và region của họ.
- Tác vụ thực sự nằm trong phạm vi công việc của đối tượng.
- Thời gian tính bắt đầu sau khi người dùng có cơ hội sử dụng.

Nếu đưa cả tài khoản chưa onboard hoặc nhóm không có nhu cầu vào mẫu số, adoption sẽ bị đánh giá thấp. Nếu chỉ đưa những người đã sử dụng vào mẫu số, tỷ lệ sẽ bị thổi phồng.

## 4. Định nghĩa một active user có ý nghĩa

Active user nên được xác định bằng hành động thể hiện việc sử dụng capability, không chỉ bằng đăng nhập hoặc tải trang.

Một định nghĩa cho IDP có thể tính người dùng là active khi trong cửa sổ thời gian đã chọn họ thực hiện ít nhất một hành động có ý nghĩa, chẳng hạn:

- Tạo hoặc cập nhật service metadata.
- Chọn template và gửi yêu cầu tạo service.
- Yêu cầu hoặc cấu hình resource qua self-service.
- Khởi chạy deployment hoặc phê duyệt operation trong phạm vi vai trò.
- Thực hiện hành động quản lý service qua portal/API.
- Xem và xử lý operation đang cần hành động từ họ.

Các hành động như login, page view, refresh dashboard, heartbeat hoặc API polling tự động không nên tự động làm người dùng trở thành active. Một bot hoặc service account chạy pipeline cũng không phải developer active.

### 4.1. Tách human activity và automation activity

IDP có nhiều hành động do automation thực hiện: controller reconcile, bot mở pull request, CI poll trạng thái, webhook retry hoặc agent gửi telemetry. Nếu tính tất cả thành user activity, số active user và usage sẽ sai lệch.

Event cần có actor type, ví dụ `human`, `service`, `bot`, `system` hoặc `unknown`. Dashboard adoption ở cấp developer chỉ tính human actor; usage của automation được báo cáo riêng vì nó phản ánh độ phủ và vận hành của platform.

### 4.2. Tác động của role

Developer, service owner, approver và platform operator có các hành động khác nhau. Một approver có thể hoạt động bằng cách duyệt request; không cần tạo service để được xem là active. Cần định nghĩa meaningful action theo từng persona và không so sánh trực tiếp các role có nhiệm vụ khác nhau.

## 5. Đo adoption ở cấp người dùng, team và service

Adoption cần có numerator và denominator rõ ràng, cùng thời gian đo.

### 5.1. User adoption rate

\[
\text{User adoption rate} = \frac{\text{Số developer đủ điều kiện có meaningful action}}{\text{Tổng developer đủ điều kiện}} \times 100\%
\]

Ví dụ minh họa: trong 200 developer đã onboard và có quyền dùng service catalog, 120 người thực hiện ít nhất một hành động self-service có ý nghĩa trong 28 ngày. User adoption rate của kỳ đó là 60%. Con số này không có nghĩa 60% developer đã hoàn thành mọi hành trình.

### 5.2. Team adoption rate

\[
\text{Team adoption rate} = \frac{\text{Số team đủ điều kiện có ít nhất một meaningful outcome}}{\text{Tổng team đủ điều kiện}} \times 100\%
\]

Team adoption cho biết nền tảng đã được đưa vào hoạt động của bao nhiêu nhóm. Tuy nhiên, một team chỉ có một champion sử dụng IDP có thể làm team được tính adopted dù phần lớn thành viên vẫn làm thủ công. Vì vậy, nên báo cáo thêm mức độ thâm nhập trong từng team, ví dụ tỷ lệ developer active hoặc tỷ lệ service onboard.

### 5.3. Service adoption rate

\[
\text{Service adoption rate} = \frac{\text{Số service đủ điều kiện được quản lý qua IDP}}{\text{Tổng service đủ điều kiện}} \times 100\%
\]

Service adoption hữu ích khi IDP được áp dụng dần theo portfolio. Cần xác định service đủ điều kiện dựa trên loại workload, mức độ hỗ trợ và trạng thái vòng đời; không tính service đã retire hoặc nằm ngoài phạm vi platform.

### 5.4. Adoption theo capability

Đo riêng adoption của template, provisioning, deployment, catalog, observability và self-service operations. Một team có thể sử dụng catalog thường xuyên nhưng chưa dùng provisioning tự phục vụ. Một con số adoption chung có thể che khuất điểm nghẽn của từng capability.

## 6. Chọn cửa sổ thời gian phù hợp với nhịp công việc

DAU, WAU và MAU là các cách tổng hợp active user trong ngày, tuần hoặc tháng. Với IDP, công việc không nhất thiết diễn ra mỗi ngày: developer có thể tạo service một lần, sau đó deploy theo sprint hoặc chỉ thay đổi hạ tầng vài tuần một lần.

Do đó, chọn cửa sổ đo dựa trên chu kỳ công việc:

- Daily active users (DAU) hữu ích cho portal hoặc workflow được dùng hàng ngày, nhưng có thể gây hiểu nhầm với provisioning.
- Weekly active users (WAU) phù hợp hơn với nhiều hoạt động theo sprint.
- Monthly active users (MAU) giúp quan sát mức sử dụng rộng hơn trong tháng.
- Cửa sổ 28 ngày hoặc một chu kỳ release có thể hữu ích khi cần so sánh nhất quán giữa các kỳ.

Không có cửa sổ duy nhất đúng cho mọi capability. Nên công bố cửa sổ và hành động được tính, giữ định nghĩa ổn định khi so sánh theo thời gian và báo cáo nhiều cửa sổ khi nhịp sử dụng khác nhau.

### 6.1. DAU/MAU không phải mục tiêu độc lập

Tỷ lệ DAU/MAU có thể cho thấy tần suất quay lại tương đối trong sản phẩm được dùng thường xuyên. Với IDP, một developer hoàn thành công việc trong một phiên rồi không cần quay lại trong vài tuần vẫn có thể nhận được giá trị cao. Không nên tối ưu tỷ lệ này bằng cách tạo thông báo hoặc thao tác không cần thiết chỉ để tăng số lần truy cập.

## 7. Đo người dùng quay lại và retention theo cohort

Returning user là người đã thực hiện một hành động có ý nghĩa trước đó và tiếp tục thực hiện một hành động có ý nghĩa trong kỳ sau. Chỉ mở lại portal hoặc nhận notification không đủ để kết luận người dùng quay lại sử dụng platform.

### 7.1. Returning user rate

Một định nghĩa đơn giản cho một kỳ đo:

\[
\text{Returning user rate} = \frac{\text{Active users kỳ này đã active ở kỳ trước}}{\text{Active users kỳ trước}} \times 100\%
\]

Định nghĩa này cần ghi rõ cách xử lý user mới, user không còn đủ điều kiện và khoảng thời gian giữa hai kỳ. Một cách khác là tính tỷ lệ user active trong kỳ trước có ít nhất một meaningful action trong kỳ hiện tại.

### 7.2. Cohort retention

Cohort là nhóm người dùng có cùng mốc bắt đầu, ví dụ tháng họ onboard hoặc tuần họ hoàn thành activation đầu tiên. Retention theo cohort theo dõi tỷ lệ thành viên của nhóm đó còn thực hiện meaningful action sau các khoảng thời gian xác định.

\[
\text{Retention}_{k} = \frac{\text{Số thành viên cohort có meaningful action ở kỳ } k}{\text{Số thành viên ban đầu của cohort}} \times 100\%
\]

Ví dụ, cohort gồm 40 developer hoàn thành activation trong tháng 10. Ở tuần thứ tư, 24 người có một hành động self-service có ý nghĩa. Retention tuần thứ tư là 60%, nếu cả 40 người vẫn đủ điều kiện và kỳ quan sát đã hoàn tất.

### 7.3. Nên đo retention theo activation

Nếu bắt đầu cohort từ ngày tạo tài khoản, một người chưa từng hoàn thành tác vụ đầu tiên vẫn có thể được tính vào retention. Với IDP, có thể định nghĩa cohort từ lần activation đầu tiên, chẳng hạn service đầu tiên được tạo và deployment development thành công. Sau đó theo dõi họ có quay lại sử dụng các capability khác hay không.

Nên báo cáo cả hai góc nhìn khi cần: account onboarding retention để đo hiệu quả đưa người dùng vào platform, và activated-user retention để đo mức sử dụng sau khi đã nhận giá trị đầu tiên.

### 7.4. Retention không phải lúc nào cũng phải tăng liên tục

Một nhóm có thể dùng IDP hiệu quả nhưng chỉ phát sinh nhu cầu provisioning theo dự án. Nếu retention giảm vào kỳ ít hoạt động, cần kiểm tra lịch release, kỳ nghỉ, vòng đời dự án và cơ hội sử dụng. Retention phải được đọc cùng journey completion, task frequency và kết quả công việc.

## 8. Định nghĩa activation và time to first value

Activation là thời điểm người dùng đạt được giá trị đầu tiên có ý nghĩa từ IDP. Đây là mốc quan trọng vì tạo tài khoản hoặc đăng nhập lần đầu chưa chứng minh người dùng đã có thể tự phục vụ.

Các mốc activation có thể là:

- Developer tìm và chọn được template phù hợp.
- Service đầu tiên được tạo với owner đúng.
- Repository và pipeline đầu tiên được provision.
- Deployment development đầu tiên thành công.
- Developer tìm được endpoint, dashboard và runbook cần thiết.

Tùy mục tiêu sản phẩm, có thể chọn một mốc activation chính và các milestone hỗ trợ. Với IDP, một định nghĩa mạnh thường dựa trên kết quả thực tế như service đầu tiên được tạo và chạy thành công, thay vì một click hoặc request được gửi.

Time to first value (TTFV) đo thời gian từ điểm bắt đầu đã chọn tới khi đạt activation. Điểm bắt đầu có thể là thời điểm account được cấp, project được onboard hoặc người dùng bắt đầu journey. Cần ghi rõ mốc để các nhóm so sánh được.

Ví dụ:

\[
\text{TTFV} = t_{\text{first successful outcome}} - t_{\text{eligible start}}
\]

Nên tách thời gian người dùng thao tác, thời gian chờ approval và thời gian backend provisioning. Nếu approval kéo dài, chỉ nhìn tổng TTFV có thể khiến đội portal bị quy trách nhiệm cho điểm nghẽn nằm ở governance.

## 9. Xác định hành trình (journey) và điểm bắt đầu/kết thúc

Hành trình là chuỗi bước mà một người dùng hoặc nhóm thực hiện để đạt một mục tiêu. Hành trình cần bắt đầu từ nhu cầu của người dùng, không nhất thiết bắt đầu ở trang đầu tiên của portal.

Ví dụ hành trình tạo service:

1. Nhận nhu cầu tạo API.
2. Tìm template và đọc thông tin hỗ trợ.
3. Chọn project/team và khai báo metadata.
4. Review defaults, policy và dependency.
5. Gửi request.
6. Chờ workflow provision repository và resource.
7. Xác nhận service đã được đăng ký trong catalog.
8. Deploy phiên bản đầu tiên lên development.
9. Tìm endpoint, dashboard và runbook.

Điểm bắt đầu có thể là khi developer mở form tạo service hoặc khi project được onboard. Điểm kết thúc nên là outcome xác minh được, chẳng hạn deployment development healthy và thông tin kết nối được tìm thấy. Nếu chỉ kết thúc ở nút Submit, phép đo không phản ánh hành trình hoàn chỉnh.

### 9.1. Journey instance ID

Mỗi lần người dùng bắt đầu một journey cần có ID hoặc correlation context để liên kết event qua nhiều trang, API và worker. Journey ID không nên được dùng thay cho operation ID: một journey có thể chứa nhiều operation, còn một operation có thể được theo dõi bởi nhiều người dùng.

### 9.2. Hành trình có nhánh

Không phải mọi người dùng đều đi qua cùng một bước. Request có thể cần approval hoặc không; service có thể dùng database hoặc không; một deployment có thể bị policy deny. Mô hình journey cần ghi các nhánh và điều kiện đủ để phân biệt đường đi hợp lệ với bỏ dở.

## 10. Đo journey completion và funnel

Journey completion rate là tỷ lệ journey đã bắt đầu và đạt tiêu chí kết thúc trong cửa sổ thời gian được xác định.

\[
\text{Journey completion rate} = \frac{\text{Journey instances hoàn thành}}{\text{Journey instances đủ điều kiện đã bắt đầu}} \times 100\%
\]

Mẫu số nên gồm các journey đã bắt đầu và có đủ thời gian quan sát. Journey còn đang chạy không nên bị coi là thất bại trước khi hết thời gian hoàn thành hợp lý; cần phân loại `in_progress`, `completed`, `abandoned`, `failed` và `cancelled`.

### 10.1. Funnel conversion theo bước

Funnel cho biết bao nhiêu journey đi từ bước này sang bước tiếp theo. Ví dụ:

```mermaid
flowchart LR
    A[Open catalog] --> B[Select template]
    B --> C[Submit service request]
    C --> D[Provisioning completed]
    D --> E[First deployment healthy]
    E --> F[Find endpoint and runbook]
```

Với mỗi bước, đo:

- Số journey vào bước.
- Số journey chuyển sang bước kế tiếp.
- Conversion rate và drop-off rate.
- Thời gian ở bước và thời gian chờ hệ thống.
- Số lần validation error, retry và help request.
- Nhánh policy denial, approval và cancellation.

Conversion giữa hai bước có thể tính:

\[
\text{Step conversion}_{i} = \frac{\text{Journey đạt bước } i+1}{\text{Journey đủ điều kiện đạt bước } i} \times 100\%
\]

Phải giữ cùng cohort và cửa sổ quan sát khi so sánh các bước. Nếu mẫu số gồm mọi user từng mở catalog trong một năm còn tử số chỉ gồm request tuần này, tỷ lệ sẽ không có ý nghĩa.

### 10.2. Drop-off không đồng nghĩa thất bại

Người dùng có thể dừng vì đổi ưu tiên, thiếu approval, request không còn cần thiết hoặc chọn một quy trình khác phù hợp. Cần phân loại abandonment reason nếu biết được và không mặc định mọi điểm dừng là lỗi UX.

## 11. Xử lý workflow bất đồng bộ và operation kéo dài

Provisioning và deployment thường chạy bất đồng bộ. Một request được chấp nhận có thể mất vài phút hoặc chờ approval nhiều giờ. Journey analytics phải phân biệt event người dùng với event backend.

Ví dụ các trạng thái operation:

- `submitted`: request đã được tiếp nhận.
- `waiting_approval`: đang chờ người có thẩm quyền.
- `provisioning`: backend đang tạo hoặc cấu hình resource.
- `partially_succeeded`: một số bước đã hoàn thành.
- `succeeded`: kết quả cuối đã được xác minh.
- `failed`: operation thất bại theo reason code đã xác định.
- `outcome_unknown`: chưa xác minh được provider đã thực hiện side effect hay chưa.
- `cancelled`: đã hủy theo semantics được định nghĩa.

Không tính `submitted` là journey completion. Cũng không tính mỗi lần worker retry là một journey mới. Event cần operation ID, task ID và attempt ID để phân biệt một công việc với các lần thực thi.

### 11.1. Completion có thể đến muộn

Nếu người dùng submit hôm nay nhưng database chỉ được provision ngày mai, journey cần được theo dõi qua nhiều session. Hệ thống có thể liên kết các event bằng journey ID và operation ID; không yêu cầu người dùng giữ nguyên tab hoặc session browser.

### 11.2. Định nghĩa kết quả cuối

Một journey chỉ được tính hoàn thành khi outcome cần thiết đã được xác minh từ nguồn có thẩm quyền. Ví dụ, deployment healthy cần được xác nhận từ deployment/runtime status; việc người dùng mở trang deployment không đủ. Nếu bước cuối là tìm endpoint, có thể đo việc endpoint được hiển thị hoặc truy cập thử thành công, tùy mục tiêu nghiên cứu.

## 12. Phân biệt completion, success và chất lượng outcome

Người dùng có thể hoàn thành hành trình nhưng đạt kết quả sai. Ví dụ, họ tạo service thành công nhưng chọn nhầm team owner hoặc public network exposure. Vì vậy, journey completion cần có correctness criteria.

Một outcome có thể cần xác minh:

- Resource thuộc đúng team/project/service.
- Environment và region đúng yêu cầu.
- Policy và approval được tuân thủ.
- Resource ở trạng thái healthy hoặc usable.
- Không tạo resource trùng.
- Developer tìm được thông tin cần thiết để tiếp tục.
- Chi phí và quota nằm trong giới hạn.

Nên báo cáo riêng:

- **Journey completion:** người dùng đạt điểm kết thúc.
- **Correct completion:** kết quả đạt các điều kiện đúng và an toàn.
- **First-pass success:** hoàn thành mà không cần retry hoặc can thiệp.
- **Recovery success:** hoàn thành sau khi có lỗi nhưng được phục hồi đúng.

Điều này ngăn đội sản phẩm tối ưu completion bằng cách bỏ qua approval hoặc giảm kiểm tra cần thiết.

## 13. Event instrumentation và taxonomy

Các phép đo chỉ đáng tin khi event được định nghĩa nhất quán và được phát ở đúng thời điểm. Trước khi thêm analytics, cần tạo event taxonomy có tên, nghĩa, actor, nguồn và điều kiện phát.

Một event record có thể chứa:

- `event_name` và `event_version`.
- `occurred_at` và `received_at`.
- `actor_id` dạng pseudonymous và `actor_type`.
- `team_id`, `project_id`, `service_id` theo quyền và mục đích thu thập.
- `journey_id`, `operation_id` và `correlation_id`.
- `capability`, `action`, `environment_class`.
- `result` và `reason_category`.
- `source` như portal, API, CLI hoặc automation.
- `platform_release` hoặc template version khi cần phân tích thay đổi.

Ví dụ event schema khái niệm:

```json
{
  "event_name": "service_provisioning_completed",
  "event_version": 2,
  "occurred_at": "2026-12-01T09:15:00Z",
  "actor_type": "human",
  "actor_id": "user-pseudo-184",
  "team_id": "team-commerce",
  "service_id": "svc-order-status",
  "journey_id": "journey-482",
  "operation_id": "op-8f21",
  "capability": "service-provisioning",
  "source": "portal",
  "result": "succeeded"
}
```

Đây là ví dụ minh họa, không phải schema bắt buộc. Event thực tế cần tuân theo data governance của tổ chức và chỉ chứa metadata cần thiết.

### 13.1. Định nghĩa event bằng ngữ nghĩa nghiệp vụ

Tên event nên thể hiện điều đã xảy ra, không chỉ component nào được gọi. `service_created` nên phát khi service record được tạo theo định nghĩa; `service_provisioning_completed` chỉ phát khi resource đã được xác minh; `deployment_healthy` cần phản ánh health condition chứ không phải API request trả 200.

Phân biệt event `requested`, `started`, `completed`, `failed` và `cancelled`. Nếu cùng một tên event được dùng cho nhiều trạng thái, funnel sẽ không thể phân tích đúng.

### 13.2. Deduplication và event ordering

Queue, webhook và client retry có thể phát event trùng hoặc đến sai thứ tự. Event cần event ID ổn định, operation/attempt ID và timestamp từ nguồn phù hợp. Pipeline analytics cần deduplicate theo semantics; không loại mọi event có payload giống nhau vì hai hành động hợp lệ có thể có nội dung giống nhau.

Event đến muộn cần được xử lý theo `occurred_at` và watermark; không chỉ dựa trên thời điểm ingest. Journey có thể được cập nhật khi event completion tới sau nhiều giờ.

## 14. Data quality và kiểm chứng metric

Metric sai thường xuất phát từ dữ liệu thiếu, event phát sai thời điểm hoặc identity mapping không nhất quán.

Các kiểm tra cần có:

- Event bắt buộc có schema version và timestamp hợp lệ.
- Actor type phân biệt human, bot, service và system.
- Journey/operation ID tồn tại ở các event cần liên kết.
- Không có event completion trước event start nếu không có lý do được định nghĩa.
- Duplicate rate nằm trong ngưỡng theo từng nguồn.
- Event volume không đột ngột tăng do polling hoặc instrumentation bug.
- Identity/team mapping được cập nhật khi thành viên chuyển nhóm.
- Event được gửi từ phiên bản platform đã biết.
- Metric được đối chiếu định kỳ với operation ledger và service catalog.

### 14.1. Source of truth

Portal analytics có thể ghi nhận click và page view; operation ledger ghi trạng thái workflow; service catalog ghi owner và resource mapping; deployment system ghi rollout/health. Không nên coi một event phía client là nguồn sự thật cho kết quả provisioning.

Với metric journey completion, cần liên kết event analytics với backend state có thẩm quyền. Nếu hai nguồn khác nhau, giữ trạng thái discrepancy để điều tra thay vì tự chọn nguồn thuận lợi hơn.

### 14.2. Kiểm tra denominator drift

Nếu số developer đủ điều kiện thay đổi do onboarding, chuyển team hoặc thay đổi quyền, adoption rate có thể thay đổi dù số active user không đổi. Báo cáo cả numerator, denominator và tỷ lệ; lưu lịch sử eligibility để so sánh công bằng giữa các kỳ.

## 15. Phân đoạn (segmentation) để hiểu khác biệt

Tỷ lệ tổng hợp thường che giấu nhóm đang gặp khó khăn. Nên phân đoạn theo chiều có ý nghĩa và đủ dữ liệu.

Các chiều hữu ích:

- Vai trò: developer mới, developer có kinh nghiệm, service owner, approver.
- Team/domain: Commerce, Logistics, Data Platform hoặc các nhóm tương ứng.
- Tenure: thời gian kể từ onboarding hoặc activation.
- Capability: catalog, template, provisioning, deployment, observability.
- Journey type: tạo service, yêu cầu database, deploy, decommission.
- Environment: development, staging, production.
- Service maturity/criticality.
- Entry channel: portal, API, CLI hoặc workflow tự động.
- Platform/template version.

Phân đoạn giúp phát hiện ví dụ developer mới có completion thấp ở bước chọn project, trong khi người dùng có kinh nghiệm hoàn thành nhanh; hoặc team có adoption cao nhưng provisioning completion thấp do approval bottleneck.

Tránh tạo quá nhiều lát cắt với số lượng nhỏ, dễ dẫn tới kết luận sai hoặc nhận diện cá nhân. Cần áp dụng ngưỡng tổng hợp và quyền truy cập dữ liệu phù hợp.

## 16. Đo adoption của từng capability

IDP là tập hợp capability; adoption tổng thể không cho biết capability nào đang tạo giá trị.

| Capability | Meaningful action | Outcome nên theo dõi |
|---|---|---|
| Service catalog | Tìm service, cập nhật metadata, xem owner/dependency | Tìm đúng service và thông tin có owner |
| Project template | Chọn template, tạo repository/service | Service khởi tạo đúng chuẩn và build được |
| Self-service provisioning | Gửi request tài nguyên | Resource đúng cấu hình, owner và policy |
| Deployment | Promote artifact hoặc triển khai môi trường | Deployment healthy và đúng release |
| Environment management | Tạo/refresh môi trường | Environment sẵn sàng và được cleanup đúng lúc |
| Observability | Mở dashboard, truy vấn log/trace theo quyền | Người dùng tìm được tín hiệu cần để xử lý vấn đề |
| Access workflow | Yêu cầu/phê duyệt quyền | Quyền đúng scope, có audit và thời hạn |
| Decommission | Khởi tạo và hoàn thành retirement | Resource, identity và dependency được thu hồi an toàn |

Một capability có thể ít được dùng vì đã được tự động hóa hoàn toàn. Ví dụ, developer không cần mở portal để theo dõi từng lần reconcile. Khi đo, cần phân biệt human adoption với automation coverage và platform reliability.

## 17. Liên kết adoption với self-service và giảm quy trình thủ công

Một mục tiêu của IDP là giúp developer hoàn thành công việc qua đường chuẩn mà không phải mở ticket hoặc nhờ platform team thực hiện thủ công.

Có thể đo:

- Tỷ lệ request đủ điều kiện được thực hiện qua self-service.
- Tỷ lệ request phải chuyển sang ticket/manual handling.
- Số lần cần platform operator can thiệp.
- Thời gian từ request tới outcome theo loại resource.
- Tỷ lệ operation hoàn thành mà không có retry hoặc remediation thủ công.
- Tỷ lệ service mới dùng template/golden path được hỗ trợ.

Self-service rate có thể được tính:

\[
\text{Self-service rate} = \frac{\text{Request đủ điều kiện hoàn thành qua workflow tự phục vụ}}{\text{Tổng request đủ điều kiện}} \times 100\%
\]

Phải định nghĩa thế nào là request đủ điều kiện và cách phân loại manual path. Một request cần approval vẫn có thể là self-service nếu người dùng tự khởi tạo và theo dõi workflow; approval không đồng nghĩa manual handling.

## 18. Từ metric hành vi tới impact và outcome

Adoption và retention là tín hiệu sử dụng, chưa phải bằng chứng trực tiếp về tác động kinh doanh. Cần kết nối chúng với outcome như thời gian tạo service, thời gian cấp resource, chất lượng deployment, mức hỗ trợ và độ tin cậy.

Một chuỗi đo lường có thể là:

1. **Reach:** số developer/team đủ điều kiện và đã onboard.
2. **Adoption:** tỷ lệ bắt đầu dùng capability.
3. **Activation:** tỷ lệ đạt outcome đầu tiên.
4. **Retention:** tỷ lệ tiếp tục dùng khi có nhu cầu.
5. **Journey quality:** completion, first-pass success, time và error.
6. **Operational outcome:** ít ticket hơn, ít thao tác thủ công, provisioning đáng tin cậy hơn.
7. **Developer/business impact:** giảm lead time, tăng khả năng giao hàng và giảm thời gian chờ.

Không nên khẳng định adoption tăng đã gây ra lead time giảm nếu chưa kiểm soát yếu tố khác. Team có maturity cao có thể vừa adoption IDP sớm vừa có delivery performance tốt từ trước.

## 19. Phân tích nguyên nhân khi adoption hoặc completion thấp

Khi metric giảm, cần tìm nguyên nhân theo từng bước thay vì lập tức thêm tính năng hoặc gửi nhắc nhở.

Một cách điều tra:

1. Kiểm tra dữ liệu và định nghĩa metric có thay đổi không.
2. Xem denominator và eligibility theo thời gian.
3. Phân đoạn theo team, role, tenure và capability.
4. Xác định bước funnel có drop-off lớn nhất.
5. Đọc reason code, support ticket và operation failure.
6. Thực hiện usability test hoặc interview với nhóm bị ảnh hưởng.
7. Kiểm tra policy, quota, approval và backend latency.
8. Chọn thay đổi cụ thể và xác định metric kiểm chứng.

Ví dụ completion giảm có thể do template khó hiểu, nhưng cũng có thể do cloud provider rate limit, approval queue tăng, quota hết hoặc event completion không còn được phát sau một lần refactor. Cần phân biệt vấn đề UX, policy, vận hành và instrumentation.

## 20. So sánh trước/sau và đánh giá tác động

Khi thay đổi portal hoặc workflow, có thể so sánh metric trước và sau. Tuy nhiên, before/after đơn giản không chứng minh quan hệ nhân quả.

Các yếu tố gây nhiễu gồm:

- Số lượng developer onboard mới.
- Mùa release, kỳ nghỉ và chu kỳ dự án.
- Thay đổi quyền hoặc eligibility.
- Platform outage hoặc provider incident.
- Chính sách mới hoặc thay đổi approval.
- Thay đổi template, API hoặc cách ghi event.
- Team có maturity khác nhau được rollout vào thời điểm khác nhau.

Nếu phù hợp, dùng rollout theo nhóm hoặc A/B test để so sánh trải nghiệm. Với nền tảng nội bộ, cần bảo đảm nhóm đối chứng vẫn có cách hoàn thành công việc và không bị giữ lại capability thiết yếu hoặc kiểm soát bảo mật.

Nếu không thể randomize, có thể dùng nhóm so sánh tương đồng, rollout theo thời gian hoặc phân tích chuỗi thời gian; cần công bố giới hạn và giả định. Luôn kiểm tra metric có thay đổi do instrumentation hay không trước khi diễn giải.

## 21. Dashboard đo adoption, retention và journey

Dashboard nên giúp người ra quyết định hiểu cả quy mô, xu hướng và nơi cần hành động.

Một bố cục có thể gồm:

| Khu vực | Metric | Câu hỏi hỗ trợ |
|---|---|---|
| Reach | Eligible developers, onboarded teams, eligible services | Nền tảng đang phục vụ phạm vi nào? |
| Adoption | User/team/service adoption theo capability | Ai đã bắt đầu dùng? |
| Activation | First successful service/deployment, TTFV | Bao nhiêu người đạt giá trị đầu tiên và mất bao lâu? |
| Returning use | WAU/MAU theo meaningful action, cohort retention | Người dùng có quay lại khi cần không? |
| Journey | Completion, step conversion, drop-off, abandonment | Người dùng mắc kẹt ở đâu? |
| Quality | First-pass success, errors, retries, policy denial | Kết quả có đúng và an toàn không? |
| Operations | Manual intervention, support tickets, provisioning time | IDP có giảm công việc thủ công không? |
| Data quality | Event coverage, duplicate rate, source discrepancy | Metric có đáng tin không? |

Dashboard cần hiển thị định nghĩa, cửa sổ thời gian, denominator, thời điểm cập nhật và các bộ lọc. Không đặt một tỷ lệ phần trăm lớn mà không cho biết số lượng tuyệt đối và đối tượng đủ điều kiện.

### 21.1. Leading và lagging indicators

Adoption, activation và funnel drop-off thường là leading indicators giúp phát hiện vấn đề sớm. Lead time, delivery performance và support burden là outcome/lagging indicators thường thay đổi chậm hơn. Kết hợp hai loại giúp đội platform không chỉ biết số liệu usage mà còn đánh giá giá trị mang lại.

## 22. Quyền riêng tư và quản trị dữ liệu analytics

Event tracking có thể chứa user ID, team, repository, service name, operation metadata hoặc dữ liệu request. Cần thu thập đúng mục đích và giới hạn quyền truy cập.

Các nguyên tắc:

- Chỉ thu thập event và thuộc tính cần cho metric đã định nghĩa.
- Dùng pseudonymous actor ID trong analytics khi không cần danh tính trực tiếp.
- Không ghi access token, secret, source code, request payload nhạy cảm hoặc nội dung log vào analytics event.
- Giới hạn quyền xem dữ liệu theo vai trò và mục đích.
- Xác định retention, aggregation và quy trình xóa.
- Ẩn hoặc gộp các nhóm có số lượng nhỏ để giảm nguy cơ nhận diện cá nhân.
- Công bố mục đích đo lường và tránh dùng metric sản phẩm để xếp hạng hiệu suất cá nhân.
- Bảo đảm team-level report không tiết lộ dữ liệu service/team khác ngoài quyền được phép.

Analytics cần phục vụ cải thiện nền tảng và trải nghiệm, không biến thành giám sát hoạt động cá nhân. Định nghĩa active user và journey phải tập trung vào outcome sản phẩm, không đo thời gian online hoặc số lần click như thước đo năng suất.

## 23. Ví dụ xuyên suốt: đo hành trình tạo service đầu tiên

Đội IDP muốn biết developer mới có thể tự tạo service và triển khai lần đầu hay không. Họ chọn cohort là developer mới được onboard vào project trong tháng và đủ quyền tạo service.

**Eligibility:** account đã hoạt động, project đã được đăng ký và template REST API khả dụng. Bot, service account và người dùng chỉ có quyền xem không nằm trong cohort.

**Activation:** developer chọn template, tạo service với owner đúng, provisioning hoàn tất, deployment development healthy và endpoint được đăng ký trong catalog. Đây là outcome chính để tính activation.

**Adoption:** trong 28 ngày kể từ khi đủ điều kiện, đo số developer thực hiện meaningful action như tạo service hoặc triển khai qua IDP. Báo cáo user adoption và team adoption riêng.

**Returning use:** trong các tuần tiếp theo, đo developer đã activation có thực hiện hành động self-service mới khi có nhu cầu hay không. Không tính login hoặc page refresh.

**Journey funnel:** theo dõi catalog opened → template selected → request submitted → provisioning completed → first deployment healthy → endpoint discovered. Với từng bước, đo conversion, thời gian, lỗi và help rate.

**Phân tích:** nếu nhiều người chọn template nhưng ít request được gửi, kiểm tra form và thuật ngữ. Nếu request được gửi nhưng provisioning kéo dài, xem quota, approval và provider latency. Nếu deployment healthy nhưng endpoint không được tìm thấy, cải thiện service summary và catalog navigation.

Ví dụ bảng báo cáo với số liệu giả định chỉ nhằm minh họa cách tính:

| Chỉ số | Số liệu minh họa | Cách diễn giải |
|---|---:|---|
| Developer đủ điều kiện | 100 | Mẫu số cohort |
| Có meaningful action trong 28 ngày | 70 | User adoption = 70% |
| Hoàn thành activation | 52 | Activation rate = 52% trên eligible cohort |
| Hoàn thành độc lập | 44 | Phân biệt với người cần trợ giúp |
| Quay lại trong kỳ tiếp theo | 36/52 | Returning rate = 69,2% trên nhóm đã activation |
| Journey đã bắt đầu | 80 | Mẫu số cho journey completion |
| Journey hoàn thành đúng | 56 | Correct journey completion = 70% |

Các tỷ lệ trên có mẫu số khác nhau và không được cộng hoặc so sánh trực tiếp. Báo cáo thực tế cần thêm cửa sổ quan sát, số journey còn đang chạy và cách loại trừ cohort chưa đủ thời gian theo dõi.

## 24. Những sai lầm thường gặp

- **Đếm login là adoption:** người dùng có thể vào portal nhưng không hoàn thành việc gì. Hãy định nghĩa meaningful action.
- **Không xác định eligible population:** mẫu số chứa người không có nhu cầu hoặc không có quyền. Hãy công bố điều kiện eligibility.
- **Gộp human và automation:** bot/controller làm active user tăng giả tạo. Hãy phân loại actor type.
- **Dùng một metric chung cho mọi capability:** che khuất điểm nghẽn. Hãy đo adoption theo feature và journey.
- **Coi MAU cao là thành công:** người dùng có thể quay lại vì workflow lỗi hoặc phải retry. Hãy kết hợp completion và quality.
- **Coi retention thấp luôn là xấu:** nhu cầu provisioning có thể theo chu kỳ. Hãy chọn cửa sổ phù hợp với nhịp công việc.
- **Tính request submit là journey completion:** resource có thể chưa được tạo. Hãy xác minh outcome từ backend.
- **Coi mọi drop-off là thất bại:** người dùng có thể đổi ưu tiên hoặc journey không còn cần thiết. Hãy phân loại reason.
- **Không xử lý event trùng/đến muộn:** funnel và retention bị sai. Hãy deduplicate và xử lý event time.
- **Thay định nghĩa metric giữa các kỳ:** xu hướng mất khả năng so sánh. Hãy version hóa taxonomy và metric definition.
- **Chỉ nhìn tỷ lệ phần trăm:** không thấy denominator thay đổi. Hãy báo cáo cả numerator và denominator.
- **Khẳng định quan hệ nhân quả từ before/after:** yếu tố khác có thể tạo ra thay đổi. Hãy dùng thiết kế đánh giá phù hợp và nêu giới hạn.
- **Thu thập quá nhiều dữ liệu cá nhân:** tăng rủi ro và giảm niềm tin. Hãy giảm thiểu dữ liệu và phân quyền.
- **Tối ưu số lần quay lại bằng thông báo không cần thiết:** tăng engagement nhưng không tăng giá trị. Hãy đo kết quả công việc.

## 25. Kết luận

Đo tỷ lệ sử dụng, người dùng quay lại và mức hoàn thành hành trình cần bắt đầu từ định nghĩa rõ ràng về đối tượng đủ điều kiện, meaningful action, activation và outcome. Adoption cho biết độ phủ; returning use và cohort retention cho biết người dùng tiếp tục sử dụng khi có nhu cầu; journey completion cho biết họ có đạt được kết quả cuối cùng hay bị mắc kẹt ở một bước.

IDP cần phân biệt human activity với automation, theo dõi từng capability, liên kết event qua journey và operation ID, xử lý event trùng/đến muộn, đồng thời xác minh kết quả bằng operation ledger và resource state. Khi báo cáo cả numerator, denominator, cohort, cửa sổ thời gian và chất lượng outcome, đội nền tảng có thể xác định đúng điểm nghẽn và cải thiện self-service dựa trên bằng chứng. Metric nên giúp developer hoàn thành công việc nhanh, đúng và an toàn; số lần đăng nhập hay lượt truy cập tự thân không phải mục tiêu cuối cùng.
