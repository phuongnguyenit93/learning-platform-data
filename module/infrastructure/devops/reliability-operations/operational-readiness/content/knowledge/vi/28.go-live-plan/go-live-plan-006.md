# Truyền đạt thời gian thay đổi và ảnh hưởng dự kiến tới bên liên quan

Một thay đổi production có thể được triển khai đúng kỹ thuật nhưng vẫn gây gián đoạn không cần thiết nếu người bị ảnh hưởng không biết thời điểm, phạm vi hoặc hành động cần chuẩn bị. Bộ phận hỗ trợ có thể tiếp tục hướng dẫn khách hàng theo quy trình cũ; đội vận hành khác có thể chạy batch trùng với maintenance window; khách hàng có thể gửi giao dịch đúng lúc chức năng bị tạm dừng; nhà cung cấp có thể không bố trí người hỗ trợ khi cutover diễn ra. Những vấn đề này thường bắt nguồn từ việc thông tin thay đổi không đến đúng người, không đủ sớm hoặc không mô tả đúng tác động.

Truyền đạt thời gian thay đổi và ảnh hưởng dự kiến là một phần của kế hoạch go-live. Thông tin cần cho người nhận biết thay đổi gì, diễn ra khi nào, kéo dài bao lâu, hệ thống hoặc nhóm người dùng nào bị ảnh hưởng, chức năng nào bị hạn chế, họ cần làm gì và nhận cập nhật ở đâu. Nội dung phải nhất quán với change record, kế hoạch cutover, đánh giá rủi ro và quyết định go/no-go. Khi thời gian hoặc phạm vi thay đổi, các bên liên quan cần được cập nhật kịp thời bằng cùng một nguồn trạng thái chính thức.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, truyền thông go-live là một phần của khả năng bàn giao an toàn. Module học đánh giá mức sẵn sàng vận hành dịch vụ trước production, từ ownership, SLI/SLO và năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố. Vì vậy, kế hoạch thông tin phải kết nối release owner, operations/on-call, service owner, support, business owner, security, vendor và khách hàng khi phù hợp. Operational Readiness Review (ORR) cần kiểm tra bằng chứng rằng thời gian thay đổi, tác động, kênh cập nhật, người phê duyệt và đường escalation đã được xác định trước khi bắt đầu.

## 1. Mục đích và nguyên tắc truyền thông thay đổi

### 1.1. Truyền thông là một phần của kiểm soát thay đổi

Thông báo thay đổi không chỉ là lời nhắc lịch. Nó giúp các bên liên quan điều chỉnh hoạt động, tránh xung đột, chuẩn bị hỗ trợ và nhận biết khi cần hành động. Một thông báo tốt phải phù hợp với change record đã được duyệt và phản ánh đúng trạng thái thực tế.

Thông tin tối thiểu cần làm rõ:

- Thay đổi nào sẽ diễn ra và mục tiêu của thay đổi.
- Thời điểm bắt đầu, thời lượng dự kiến và thời điểm kết thúc dự kiến.
- Múi giờ được sử dụng và cách quy đổi nếu người nhận ở nhiều khu vực.
- Service, feature, API, tenant, region hoặc quy trình nghiệp vụ bị ảnh hưởng.
- Tác động dự kiến: downtime, degraded performance, read-only, queue delay, giới hạn chức năng hoặc không có tác động dự kiến tới người dùng.
- Hành động người nhận cần thực hiện trước, trong hoặc sau thay đổi.
- Kênh xem trạng thái và thời điểm cập nhật tiếp theo.
- Đầu mối liên hệ, escalation và cách báo cáo vấn đề.

### 1.2. Nguyên tắc chính xác và nhất quán

Chỉ truyền đạt thời gian, phạm vi và tác động đã được owner xác nhận. Phân biệt rõ thời lượng maintenance window với thời gian gián đoạn dự kiến; phân biệt downtime hoàn toàn với suy giảm một phần; nêu rõ phần nào đã biết và phần nào còn phụ thuộc kết quả kiểm tra.

Không dùng nhiều thông điệp khác nhau cho cùng một thay đổi nếu không có lý do theo đối tượng. Có thể điều chỉnh mức chi tiết, nhưng thời điểm, scope, trạng thái và next update phải nhất quán giữa status page, support brief, internal channel và vendor notice.

### 1.3. Thông báo đủ sớm và theo đúng nhu cầu

Thời gian báo trước phụ thuộc mức độ ảnh hưởng, hợp đồng, chính sách và khả năng chuẩn bị của người nhận. Một thay đổi nội bộ ít ảnh hưởng có thể cần notice ngắn; maintenance ảnh hưởng khách hàng hoặc đối tác tích hợp có thể cần thông báo theo notice period đã cam kết.

Không chọn notice window chỉ dựa vào lịch của đội triển khai. Hãy tính thời gian để Support cập nhật kịch bản, khách hàng điều chỉnh batch, vendor bố trí người trực và các nhóm phụ thuộc tránh lịch chạy trùng.

### 1.4. Nêu rõ điều người nhận cần làm

Thông báo cần có action cụ thể nếu có: tránh gửi request trong một khoảng thời gian, tạm dừng batch, chuyển sang endpoint dự phòng, lưu lại thao tác chưa hoàn tất, kiểm tra trạng thái giao dịch sau maintenance hoặc liên hệ support khi gặp lỗi. Nếu người nhận không cần làm gì, nói rõ điều đó để tránh tạo công việc không cần thiết.

### 1.5. Không hứa điều chưa được kiểm chứng

Thời lượng và tác động thường là ước tính. Dùng cách diễn đạt như “dự kiến”, “có thể”, “trong cửa sổ đã thông báo” và nêu thời điểm cập nhật tiếp theo. Không cam kết “không có downtime” nếu vẫn có khả năng gián đoạn trong bước chuyển traffic hoặc migration.

## 2. Xác định bên liên quan và nhu cầu thông tin

### 2.1. Lập stakeholder map

Stakeholder map xác định ai bị ảnh hưởng, ai cần phối hợp và ai có quyền quyết định. Có thể gồm:

| Nhóm | Mối quan tâm | Thông tin cần nhận |
|---|---|---|
| Service owner | Tác động tổng thể, readiness và trách nhiệm dịch vụ | Scope, timeline, risk, go/no-go, status và finding |
| Release/change owner | Tiến độ, dependency và quyết định triển khai | Milestone, owner, approval, stop condition và rollback |
| Operations/on-call/SRE | Khả năng giám sát và ứng phó | Alert, runbook, maintenance window, expected signals và escalation |
| Business owner | Ảnh hưởng tới quy trình và doanh thu | Journey bị ảnh hưởng, workaround, thời gian và điều kiện hoàn tất |
| Customer Support/Success | Câu hỏi và khiếu nại từ khách hàng | FAQ, thông điệp được duyệt, impact, workaround và contact |
| Security/privacy/legal | Rủi ro, dữ liệu và nghĩa vụ thông báo | Scope, data exposure possibility, control, approval và incident path |
| Platform/data/network teams | Thay đổi dependency hoặc tài nguyên dùng chung | Component, routing, schema, capacity, sequence và validation |
| Vendor/provider | Tích hợp, quota, callback và hỗ trợ | Endpoint, time window, expected traffic, contact và escalation |
| Khách hàng/end users | Khả năng sử dụng dịch vụ | Thời gian, chức năng bị ảnh hưởng, hành động cần làm và status channel |
| Management/leadership | Rủi ro, tác động và quyết định | Summary, readiness, business impact, status và decision owner |

Một cá nhân có thể thuộc nhiều nhóm. Stakeholder map cần nêu người/nhóm nhận thông báo, kênh, owner gửi và người thay thế.

### 2.2. Phân biệt người bị ảnh hưởng và người cần biết

Người bị ảnh hưởng trực tiếp cần thông tin hành động và tác động. Người cần biết để điều phối có thể cần timeline, dependency và decision point. Không gửi cùng một bản kỹ thuật chi tiết cho toàn bộ khách hàng hoặc toàn bộ nhân viên.

Ví dụ, khách hàng cần biết chức năng tạo đơn bị tạm dừng trong 15 phút và cách tra cứu đơn hiện tại; đội database cần biết schema migration, replication checkpoint và điều kiện dừng; lãnh đạo cần biết phạm vi khách hàng, rủi ro và trạng thái quyết định.

### 2.3. Phân loại stakeholder theo mức tác động

Có thể phân nhóm theo:

- **Directly impacted:** người dùng hoặc hệ thống có chức năng bị thay đổi.
- **Operationally involved:** đội phải thực hiện, giám sát hoặc hỗ trợ.
- **Dependency owners:** nhóm có thành phần hoặc dịch vụ nằm trên critical path.
- **Decision makers:** người có thẩm quyền phê duyệt, dừng hoặc chấp nhận rủi ro.
- **Informed parties:** cần biết để điều chỉnh kế hoạch hoặc hỗ trợ khi có câu hỏi.

Nhóm trực tiếp bị ảnh hưởng không nên bị bỏ sót chỉ vì họ không tham gia dự án. Ví dụ, một nhóm vận hành batch có thể không biết mình phụ thuộc vào database đang được migration.

### 2.4. Xác định người nhận và danh sách liên hệ

Danh sách liên hệ phải lấy từ nguồn được quản lý: service catalog, on-call schedule, account/customer contact registry hoặc vendor support record. Xác minh primary/secondary, distribution list, timezone, ngôn ngữ và quyền nhận thông tin.

Tránh dùng danh sách email cũ trong tài liệu cá nhân. Trước thay đổi quan trọng, kiểm tra người nhận còn đúng vai trò và kênh liên hệ hoạt động.

### 2.5. Owner của từng luồng truyền thông

Chỉ định rõ:

- Người soạn nội dung kỹ thuật.
- Người xác nhận thời gian và scope.
- Người xác nhận business/customer impact.
- Người phê duyệt thông báo bên ngoài.
- Người gửi thông báo và cập nhật trạng thái.
- Người theo dõi phản hồi và chuyển câu hỏi tới đúng owner.

Communications Lead hoặc change coordinator có thể điều phối, nhưng facts kỹ thuật phải do technical/service owner xác nhận; nội dung khách hàng phải tuân theo quy trình phê duyệt.

## 3. Đánh giá và mô tả ảnh hưởng dự kiến

### 3.1. Bắt đầu từ hành trình người dùng

Không chỉ liệt kê server hoặc API. Xác định người dùng đang làm gì trong khoảng thời gian thay đổi: đăng nhập, tạo đơn, thanh toán, truy vấn báo cáo, gửi batch, nhận webhook hoặc đồng bộ dữ liệu.

Với từng journey, xác định:

- Bước nào bị gián đoạn hoặc chậm.
- Người dùng nhìn thấy lỗi gì hoặc trạng thái nào.
- Request đã gửi có được tiếp nhận, xử lý sau hay bị từ chối.
- Dữ liệu có thể ở trạng thái pending/unknown không.
- Workaround có sẵn và giới hạn của nó.
- Khi nào người dùng có thể tiếp tục bình thường.

### 3.2. Phân loại mức ảnh hưởng

| Mức | Mô tả | Cách truyền đạt |
|---|---|---|
| No expected user impact | Thay đổi nền tảng không dự kiến ảnh hưởng chức năng; vẫn cần theo dõi | Nêu rõ không dự kiến downtime, phạm vi và kênh status |
| Degraded performance | Một số request chậm, retry hoặc giới hạn tạm thời | Nêu chức năng, triệu chứng và hành động nếu timeout |
| Partial unavailability | Một feature/region/tenant không khả dụng | Nêu rõ phần bị ảnh hưởng và phần vẫn hoạt động |
| Read-only/restricted mode | Có thể đọc nhưng không ghi hoặc giới hạn thao tác | Nêu thao tác bị khóa, dữ liệu được giữ và cách tiếp tục |
| Full outage | Dịch vụ hoặc journey không thể sử dụng | Nêu downtime window, workaround, update cadence và support path |
| Data processing delay | Request được tiếp nhận nhưng kết quả đến trễ | Nêu queue/backlog, thời gian xử lý dự kiến và cách tra cứu |

Mức ảnh hưởng có thể khác nhau giữa region, tenant, client version hoặc loại giao dịch. Nếu chỉ một nhóm bị ảnh hưởng, nêu điều kiện nhận diện nhóm đó thay vì nói chung “dịch vụ bị gián đoạn”.

### 3.3. Phân biệt thời gian thay đổi và thời gian ảnh hưởng

Một maintenance window có thể kéo dài 60 phút, trong đó chỉ có 10 phút downtime và 20 phút degraded mode. Thông báo cần phân biệt:

- **Change window:** khoảng thời gian đội kỹ thuật được phép thực hiện thay đổi.
- **Expected impact window:** khoảng thời gian người dùng có thể nhận thấy tác động.
- **Expected downtime:** khoảng thời gian chức năng dự kiến không khả dụng hoàn toàn.
- **Validation/hypercare window:** khoảng thời gian đội vận hành theo dõi sau khi thay đổi.

Không nói “downtime 60 phút” nếu 60 phút chỉ là cửa sổ thay đổi; cũng không nói “downtime 10 phút” nếu có thể phát sinh degraded performance ngoài khoảng đó.

### 3.4. Nêu mức độ chắc chắn

Mô tả rõ điều gì đã xác nhận, điều gì là ước tính và điều gì phụ thuộc kết quả. Ví dụ:

- Đã xác nhận: endpoint tạo đơn sẽ chuyển sang read-only trong bước migration.
- Dự kiến: thời gian read-only khoảng 10–15 phút.
- Có thể xảy ra: một số request đang xử lý cần retry sau khi mở lại.
- Chưa xác định: thời gian drain backlog nếu provider tiếp tục throttling.

Đưa phần chưa xác định vào risk/contingency plan và chỉ định người cập nhật khi có kết quả.

### 3.5. Nêu rõ những gì không bị ảnh hưởng

Nếu có cơ sở, nói rõ chức năng/region nào vẫn hoạt động. Điều này giúp Support và người dùng lựa chọn phương án phù hợp. Không khẳng định “các dịch vụ khác bình thường” nếu dependency dùng chung có thể ảnh hưởng chúng.

## 4. Lập timeline thông báo và cập nhật

### 4.1. Các mốc truyền thông

Một kế hoạch thay đổi thường có các mốc:

1. **Initial notice:** thông báo kế hoạch, thời gian dự kiến và tác động sơ bộ.
2. **Reminder:** nhắc trước khi bắt đầu theo notice window đã cam kết.
3. **Pre-change confirmation:** xác nhận change vẫn diễn ra, scope và thời gian còn đúng.
4. **Start notice:** thông báo bắt đầu thực hiện.
5. **Progress update:** cập nhật theo cadence hoặc khi có thay đổi quan trọng.
6. **Delay/impact update:** thông báo nếu kéo dài, phạm vi tăng hoặc tác động khác dự kiến.
7. **Completion notice:** thông báo hoàn tất và chức năng đã được xác minh ở mức nào.
8. **Post-change follow-up:** thông tin hypercare, việc cần người dùng kiểm tra và kênh báo lỗi.

Không phải thay đổi nào cũng cần đủ tám mốc. Chọn theo mức ảnh hưởng, nghĩa vụ thông báo và số nhóm liên quan.

### 4.2. Notice period

Notice period phải đáp ứng hợp đồng, policy và nhu cầu chuẩn bị. Cần tính thời gian để:

- Khách hàng lên lịch công việc hoặc tạm dừng batch.
- Support cập nhật FAQ, macro và lịch trực.
- Vendor bố trí kỹ sư hỗ trợ.
- Các nhóm nội bộ điều chỉnh job, deployment hoặc integration.
- Business owner xác nhận thời điểm không xung đột với hoạt động quan trọng.

Nếu không đủ notice period, cần nêu lý do và xin approval exception theo policy. Không tự rút ngắn thời gian báo trước chỉ vì release đã trễ.

### 4.3. Chọn cadence cập nhật

Cadence phụ thuộc thời lượng và rủi ro. Với maintenance ngắn, có thể gửi thông báo bắt đầu và hoàn tất; với migration kéo dài hoặc outage, cần cập nhật định kỳ và khi có thay đổi trạng thái. Cadence phải đủ để người nhận biết tình hình nhưng không tạo thông báo lặp lại không có thông tin mới.

Nêu “bản cập nhật tiếp theo lúc 02:30 UTC” hoặc “trong vòng 15 phút” thay vì “sẽ cập nhật sớm”. Nếu chưa có thay đổi, có thể gửi xác nhận vẫn đang xử lý theo cadence đã hứa.

### 4.4. Múi giờ và định dạng thời gian

Khi stakeholder ở nhiều quốc gia, luôn ghi timezone cùng thời điểm. Dùng định dạng không mơ hồ, ví dụ `2026-12-10 02:00 UTC` và ghi giờ địa phương nếu cần. Tránh chỉ ghi “10 PM” hoặc “sáng thứ Sáu”.

Kiểm tra daylight saving time ở nơi áp dụng và các hệ thống lịch. Với đội vận hành đa vùng, UTC thường phù hợp cho timeline kỹ thuật; thông báo khách hàng có thể thêm timezone địa phương của nhóm nhận.

### 4.5. Buffer và thay đổi lịch

Kế hoạch cần có buffer cho validation, DNS/cache propagation, backlog drain hoặc dependency response. Nếu thay đổi không thể bắt đầu đúng giờ, gửi update trước khi người nhận phải suy đoán. Nêu lịch mới, lý do ở mức phù hợp và hành động nào thay đổi.

Nếu hoãn, thông báo phải nói rõ maintenance không diễn ra trong cửa sổ cũ và khi nào sẽ có lịch mới. Không để khách hàng tiếp tục chuẩn bị cho một cửa sổ đã bị hủy.

## 5. Thiết kế nội dung thông báo theo đối tượng

### 5.1. Thông báo cho khách hàng/end users

Thông tin nên tập trung vào:

- Dịch vụ hoặc chức năng họ sử dụng.
- Ngày, giờ bắt đầu/kết thúc dự kiến và timezone.
- Tác động có thể quan sát: không đăng nhập được, không tạo giao dịch, dữ liệu cập nhật chậm hoặc một feature bị tắt.
- Việc họ nên tránh hoặc cần làm.
- Workaround nếu có và giới hạn của workaround.
- Kênh xem trạng thái và liên hệ hỗ trợ.
- Thời điểm cập nhật tiếp theo nếu maintenance kéo dài.

Tránh dùng tên pod, database host, IP quản trị, tên nội bộ của project hoặc chi tiết security không cần thiết. Dùng ngôn ngữ trực tiếp và không hứa thời gian khôi phục tuyệt đối khi chưa chắc chắn.

### 5.2. Thông báo cho Customer Support/Success

Support cần thêm thông tin để trả lời câu hỏi:

- Danh sách feature/tenant/region bị ảnh hưởng.
- Triệu chứng người dùng có thể gặp và thông báo lỗi thường thấy.
- Giao dịch nào được tiếp nhận, giao dịch nào cần retry hoặc kiểm tra trạng thái.
- FAQ, macro và hướng dẫn escalation.
- Câu hỏi không được tự trả lời hoặc cam kết.
- Người liên hệ kỹ thuật và cadence nhận update.
- Cách nhận biết service đã phục hồi hoàn toàn hay chỉ ở degraded mode.

Support brief cần được phát trước customer notice đủ lâu để đội hỗ trợ chuẩn bị. Nếu scope thay đổi, Communications Lead cập nhật cùng lúc cho Support và các kênh khách hàng.

### 5.3. Thông báo nội bộ cho operations và engineering

Thông báo kỹ thuật cần nêu:

- Change ID, service/version và môi trường.
- Change window, impact window và timezone.
- Thành phần/dependency, thứ tự thao tác và owner từng bước.
- Alert/dashboards cần theo dõi và baseline.
- Stop condition, rollback/failover và người ra quyết định.
- On-call coverage, bridge/channel và escalation.
- Job/batch/deployment nào cần tạm dừng hoặc tránh chạy trùng.

Đường dẫn runbook phải có quyền truy cập và đã được thử. Không chỉ gửi một link mà không nêu người chịu trách nhiệm hoặc thời điểm cần tham gia.

### 5.4. Thông báo cho business owner và leadership

Business summary cần mô tả mục tiêu thay đổi, tác động lên quy trình, nhóm khách hàng, rủi ro, phương án dự phòng và quyết định cần hỗ trợ. Leadership thường cần thông tin ngắn gọn về phạm vi, mức ảnh hưởng, khả năng gián đoạn, readiness, owner và thời điểm quyết định.

Không chuyển nguyên văn một runbook kỹ thuật cho người cần ra quyết định nghiệp vụ. Hãy nêu hậu quả và lựa chọn có ý nghĩa đối với hoạt động kinh doanh.

### 5.5. Thông báo cho vendor/provider

Vendor cần biết:

- Endpoint, integration hoặc account liên quan ở mức được phép chia sẻ.
- Thời gian maintenance và timezone.
- Traffic pattern hoặc callback có thể thay đổi.
- Thời gian có thể gián đoạn, retry hoặc queue delay.
- Người liên hệ và case/reference.
- Yêu cầu hỗ trợ trong cửa sổ và escalation nếu provider cũng cần hành động.
- Cách xác minh tích hợp sau thay đổi.

Không gửi secret, dữ liệu khách hàng hoặc sơ đồ nội bộ vượt nhu cầu. Nếu vendor phải thay allowlist, certificate hoặc endpoint, xác nhận hoàn tất trước cutover.

## 6. Kênh truyền thông và nguồn trạng thái chính thức

### 6.1. Chọn kênh theo đối tượng

Kênh có thể gồm status page, email thông báo, in-app banner, customer portal, internal chat/channel, incident bridge, ticket/change record, vendor support portal hoặc lịch bảo trì. Mỗi kênh cần owner và quy tắc phát hành.

Không dùng chat thời gian thực làm nơi lưu duy nhất các quyết định hoặc thời gian chính thức. Ghi quyết định vào change/incident record hoặc status page được chỉ định.

### 6.2. Một nguồn trạng thái chính thức

Chỉ định một nơi để người nhận xem trạng thái mới nhất. Các kênh khác nên dẫn về nguồn này hoặc được cập nhật đồng bộ. Nguồn trạng thái cần có:

- Change/incident ID.
- Status: Scheduled, Confirmed, In progress, Monitoring, Completed, Delayed, Postponed hoặc Cancelled.
- Thời gian và timezone.
- Scope và impact hiện tại.
- Update timestamp và next update.
- Owner/contact.

Nếu status page và internal record khác nhau, Communications Lead phải xác định nguồn chuẩn và sửa sự không nhất quán.

### 6.3. Kiểm soát quyền và thông tin nhạy cảm

Thông tin khách hàng không nên chứa chi tiết hạ tầng, địa chỉ quản trị, token, cấu hình bảo mật hoặc lỗ hổng chưa công bố. Thông báo nội bộ cũng cần tuân theo classification và need-to-know. Dùng nhóm quyền phù hợp cho bridge và evidence.

### 6.4. Kiểm tra khả năng nhận thông tin

Với thay đổi quan trọng, xác nhận thông báo tới đúng distribution list hoặc người đại diện. Có thể yêu cầu acknowledgement cho đội cần hành động, ví dụ Support lead hoặc vendor on-call. Không cần yêu cầu mọi khách hàng xác nhận đã đọc nếu kênh status page đã đáp ứng policy.

### 6.5. Kênh dự phòng

Nếu email/status page/internal chat không khả dụng, xác định kênh dự phòng được phê duyệt và người có quyền kích hoạt. Ghi lại việc dùng kênh dự phòng và cập nhật lại nguồn chính thức khi khôi phục.

## 7. Quản lý thay đổi lịch và tác động ngoài dự kiến

### 7.1. Khi bắt đầu trễ

Nếu change chưa bắt đầu đúng giờ, thông báo trạng thái và quyết định: tiếp tục trong window với thời gian còn lại, rút ngắn scope, hoãn hoặc hủy. Không kéo dài window một cách âm thầm.

### 7.2. Khi thời gian kéo dài

Thông báo ngay khi dự báo vượt thời gian đã công bố hoặc vượt buffer. Nêu:

- Thời điểm kết thúc mới dự kiến.
- Lý do ở mức người nhận cần biết.
- Chức năng hiện bị ảnh hưởng.
- Workaround hoặc hành động người dùng cần làm.
- Thời điểm update tiếp theo.
- Quyết định đang cân nhắc nếu chưa chắc có thể tiếp tục.

Không đợi tới khi window cũ kết thúc mới thông báo rằng maintenance vẫn đang diễn ra.

### 7.3. Khi phạm vi ảnh hưởng tăng

Nếu lỗi lan sang region, tenant hoặc chức năng khác, cập nhật severity và audience. Thông tin ban đầu phải được sửa rõ ràng, không chỉ thêm một comment khó tìm. Communications Lead phối hợp Incident Commander và Service Owner để xác nhận facts.

### 7.4. Khi hoãn hoặc hủy

Thông báo rõ thay đổi không diễn ra, lý do phù hợp, tác động tới lịch người nhận và cách nhận lịch mới. Hủy các reminder cũ hoặc đánh dấu lịch cũ đã vô hiệu. Đừng để các nhóm tiếp tục dừng batch hoặc bố trí support cho một change đã hủy.

### 7.5. Khi phát sinh incident trong change window

Chuyển sang incident communications process nếu thay đổi gây sự cố hoặc có tác động vượt kế hoạch. Nêu rõ maintenance status, incident status và người chỉ huy. Không dùng thông báo hoàn tất maintenance khi dịch vụ vẫn đang được xử lý như incident.

## 8. Nhịp cập nhật trong khi triển khai

### 8.1. Cập nhật theo mốc và theo thời gian

Có thể kết hợp milestone update và time-based update. Milestone update phù hợp khi hoàn tất bước migration, chuyển traffic hoặc validation; time-based update bảo đảm người nhận không bị bỏ quên trong một giai đoạn kéo dài.

Cadence cần được nêu trước. Nếu không có thông tin mới, cập nhật ngắn “đang tiếp tục bước validation, chưa thay đổi impact, bản tiếp theo lúc…” để giữ cam kết thông tin.

### 8.2. Phân biệt trạng thái kỹ thuật và tác động người dùng

Thông báo “database migration hoàn tất” không đồng nghĩa người dùng đã sử dụng bình thường. Có thể cần thời gian warm-up, queue drain, cache refresh hoặc reconciliation. Cập nhật nên nói rõ:

- Bước kỹ thuật đã hoàn tất.
- Chức năng nào đã mở lại.
- Chức năng nào vẫn đang monitoring hoặc degraded.
- Có giao dịch nào cần kiểm tra/retry không.
- Khi nào xác nhận full recovery.

### 8.3. Tránh thông báo mâu thuẫn

Communications Lead nhận facts từ Technical Lead/IC và chuyển thành nội dung cho từng audience. Không để nhiều nhóm tự công bố trạng thái độc lập. Nếu có thông tin mới chưa xác minh, ghi rõ đang xác minh và không phát biểu như sự thật đã xác nhận.

### 8.4. Ghi decision và timestamp

Khi đổi lịch, scope hoặc trạng thái, ghi người quyết định, timestamp/timezone, rationale và evidence. Timeline này giúp giải thích vì sao thay đổi kéo dài hoặc ảnh hưởng khác dự kiến, đồng thời hỗ trợ post-incident review.

## 9. Quy trình truyền thông trước, trong và sau go-live

### Trước go-live

1. Xác định stakeholder và audience theo impact assessment.
2. Chốt change window, impact window, downtime estimate và timezone.
3. Xác nhận scope, chức năng bị ảnh hưởng, workaround và uncertainty.
4. Chỉ định message owner, technical approver và external approver.
5. Soạn initial notice, reminder, support brief và internal runbook notice.
6. Kiểm tra distribution list, status page, vendor contact và kênh dự phòng.
7. Phát thông báo theo notice period và lưu reference.
8. Xác nhận nhóm cần hành động đã nhận và chuẩn bị.

### Trong go-live

1. Gửi start notice khi change thực sự bắt đầu.
2. Cập nhật theo cadence và milestone đã cam kết.
3. Xác nhận thời gian/impact với Technical Lead trước khi thông báo.
4. Gửi delay/impact update khi dự báo thay đổi.
5. Chuyển incident communications nếu có sự cố.
6. Giữ status page/record đồng nhất và ghi timestamp.

### Sau go-live

1. Xác minh business journey và SLI trước khi thông báo hoàn tất.
2. Nêu chức năng đã phục hồi, phần còn degraded và workaround nếu có.
3. Thông báo việc người dùng cần kiểm tra hoặc thực hiện tiếp.
4. Giữ kênh support/hypercare trong khoảng thời gian đã định.
5. Đóng reminder và cập nhật status chính thức.
6. Lưu thông báo, decision timeline và feedback làm evidence.

## 10. Ví dụ: maintenance cho Order API và database

Giả sử đội triển khai cần migration database cho Order API. Trong change window, chức năng tạo đơn sẽ chuyển sang read-only trong khoảng dự kiến 10–15 phút; chức năng xem đơn vẫn hoạt động. Một số request đang xử lý có thể ở trạng thái pending và queue sẽ drain sau khi migration hoàn tất.

### 10.1. Xác định audience

- Khách hàng: người dùng Order API và merchant tích hợp tạo đơn.
- Support: cần hướng dẫn cách tra cứu đơn pending và cách trả lời khi tạo đơn tạm thời bị từ chối.
- Operations: cần dừng một số batch ghi dữ liệu và theo dõi migration/queue.
- Database/platform team: thực hiện migration và xác nhận replication.
- Business owner: xác nhận thời gian không nhận đơn mới có thể chấp nhận.

### 10.2. Thông tin cần công bố

Thông báo ghi rõ ngày giờ UTC và giờ địa phương của nhóm khách hàng chính, change window 60 phút, impact window dự kiến 10–15 phút, chức năng tạo đơn read-only và chức năng xem đơn vẫn hoạt động. Người dùng được khuyến nghị không gửi lặp request khi nhận timeout; dùng order reference để tra cứu trạng thái trước khi thử lại.

### 10.3. Cập nhật trong quá trình

Khi migration hoàn tất nhưng queue còn drain, thông báo rằng tạo đơn đã được mở lại, một số đơn xử lý trễ có thể cập nhật chậm và nhóm đang theo dõi. Không tuyên bố hoàn tất toàn bộ nếu business validation chưa đạt.

Nếu migration kéo dài hơn buffer, gửi delay notice với thời gian cập nhật tiếp theo. Support nhận cùng một nội dung đã xác nhận để tránh hướng dẫn khách hàng khác nhau.

### 10.4. Thông báo hoàn tất

Chỉ gửi completion notice sau khi synthetic order flow hoàn tất, queue age trở lại ngưỡng và không có mismatch chưa phân loại. Nếu còn một số giao dịch cần manual review, nêu rõ chức năng chính đã phục hồi và nhóm đang xử lý các ngoại lệ theo quy trình.

Ví dụ cho thấy thông báo phải theo trạng thái hành trình nghiệp vụ, không chỉ theo trạng thái migration kỹ thuật.

## 11. Mẫu thông báo và communication plan

### 11.1. Mẫu initial notice

```text
Subject: Scheduled maintenance – <service-or-feature> – <date>

Change: <change-id-and-purpose>
Service/feature: <affected-service-or-feature>
Date: <YYYY-MM-DD>
Change window: <start-time> to <end-time> (<timezone>)
Expected impact window: <start-time> to <end-time> (<timezone>)
Expected user impact: <specific-functionality-and-symptoms>
Unaffected functionality: <what-remains-available-if-verified>
User action: <required-action-or-no-action>
Workaround: <approved-workaround-or-none>
Status channel: <official-status-link-or-channel>
Next update: <time-and-timezone>
Contact: <approved-support-channel>
```

### 11.2. Mẫu reminder/pre-change confirmation

```text
Change: <change-id>
Scheduled start: <timestamp-and-timezone>
Current plan: <confirmed-or-postponed>
Scope/impact: <current-confirmed-impact>
Preparation required: <action-or-none>
Support coverage: <contact-or-channel>
Status: <official-status-reference>
```

### 11.3. Mẫu progress/delay update

```text
Change: <change-id>
Status: In progress | Delayed | Monitoring
Last update: <timestamp-and-timezone>
Completed: <confirmed-milestones>
Current impact: <what-users-or-systems-experience>
Current action: <approved-next-step>
Revised end estimate: <time-or-not-yet-known>
User action: <action-or-none>
Next update: <timestamp-and-timezone>
Official status: <reference>
```

### 11.4. Mẫu completion notice

```text
Change: <change-id>
Status: Completed | Monitoring | Partially restored
Completed at: <timestamp-and-timezone>
Verified functionality: <journeys-or-features-confirmed>
Remaining limitations: <known-degradation-or-none>
User action: <check-status-retry-contact-support-or-none>
Monitoring window: <duration>
Support contact: <approved-channel>
Further update: <time-or-not-required>
```

### 11.5. Mẫu stakeholder communication plan

| Audience | Impact/message | Channel | Send time/cadence | Owner | Approval |
|---|---|---|---|---|---|
| Customer | Feature, window, workaround | Status page/email | Initial + reminder + updates | Comms owner | Customer comms approver |
| Support | FAQ, symptoms, escalation | Internal knowledge/channel | Before customer notice | Support liaison | Service owner |
| Operations | Steps, alerts, stop/rollback | Change record/ops channel | Pre-change + milestones | Change coordinator | Technical owner |
| Business | Journey impact and decision | Business channel/brief | Before go/no-go | Business liaison | Business owner |
| Vendor | Integration window and support request | Vendor portal/email | Per contract notice | Vendor owner | Integration owner |
| Leadership | Summary, risk and status | Approved internal channel | Decision points/exception | Service owner | Authorized leader |

### 11.6. Mẫu YAML communication plan

```yaml
go_live_communications:
  change_id: <change-id>
  service: <service-name>
  purpose: <change-purpose>
  schedule:
    change_window:
      start: <timestamp-with-timezone>
      end: <timestamp-with-timezone>
    expected_impact_window:
      start: <timestamp-with-timezone>
      end: <timestamp-with-timezone>
    next_update_at: <timestamp-with-timezone>
  impact:
    severity: <impact-level>
    affected_journeys: <journey-list>
    affected_regions_tenants: <scope>
    expected_symptoms: <user-visible-effects>
    unaffected_functions: <verified-functions>
    uncertainty: <known-unknowns>
    workaround: <approved-guidance>
  audiences:
    - name: <stakeholder-group>
      recipients_reference: <managed-list-reference>
      channel: <approved-channel>
      message_owner: <role>
      approver: <role>
      cadence: <schedule-or-trigger>
  status:
    canonical_source: <status-record-reference>
    update_owner: <role>
    fallback_channel: <approved-fallback>
  escalation:
    incident_commander: <role-or-on-call-reference>
    support_contact: <approved-contact>
    vendor_contact: <approved-reference>
```

Các mẫu chỉ là khung. Điều chỉnh theo policy và đối tượng; không đưa danh sách email cá nhân, secret, dữ liệu khách hàng hoặc URL nội bộ nhạy cảm vào bản chia sẻ rộng.

## 12. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần chuẩn bị | Cách xác minh |
|---|---|---|
| Stakeholder map | Audience, impact, owner, contact và backup | Tabletop kiểm tra một nhóm liên quan có bị bỏ sót không |
| Impact assessment | Journey, chức năng, region/tenant và mức ảnh hưởng | Service/business owner xác nhận với dependency map |
| Timing | Change/impact window, timezone, duration và buffer | So sánh với cutover schedule và lịch các nhóm phụ thuộc |
| Notice period | Policy/contract requirement và ngày gửi | Kiểm tra timestamp gửi và recipient scope |
| Message templates | Initial, reminder, progress, delay và completion | Review nội dung theo từng audience |
| Channel/status source | Status page, internal channel, vendor portal và fallback | Diễn tập publish/update và kiểm tra quyền truy cập |
| Approval | Technical, business và external communication approver | Kiểm tra authority và approval record |
| Support readiness | FAQ, macro, escalation và coverage | Support tabletop xử lý tình huống giả lập |
| Vendor coordination | Contact, notice, support case và integration checks | Xác nhận vendor nhận thông báo và đầu mối trực |
| Change/deviation handling | Delay, postpone, scope expansion và incident transition | Tabletop tình huống kéo dài hoặc impact tăng |
| Completion criteria | Business validation, SLI, remaining limitation và hypercare | Kiểm tra completion notice khớp trạng thái thực tế |
| Evidence retention | Message references, timestamps, decision log và access | Tái dựng được ai đã thông báo gì, khi nào và cho ai |

### 12.1. Tiêu chí sẵn sàng

Kế hoạch truyền thông go-live có thể được xem là sẵn sàng khi:

- Stakeholder trực tiếp bị ảnh hưởng và nhóm cần phối hợp đã được xác định.
- Thời gian change window và impact window được phân biệt, có timezone.
- Tác động được mô tả theo journey, chức năng, region/tenant và triệu chứng người dùng.
- Mức độ chắc chắn, workaround và phần chưa biết được nêu rõ.
- Notice period đáp ứng policy/hợp đồng hoặc có exception được phê duyệt.
- Mỗi audience có kênh, owner, approver và cadence phù hợp.
- Có nguồn trạng thái chính thức và kênh dự phòng.
- Support, operations, business và vendor biết hành động cần chuẩn bị.
- Delay, postpone, scope expansion và incident transition có quy trình cập nhật.
- Completion notice dựa trên business validation và SLI, không chỉ technical milestone.
- Thông báo và quyết định được lưu làm evidence có thể truy vết.

Nếu không xác định được ai bị ảnh hưởng, thời điểm theo timezone hoặc người chịu trách nhiệm cập nhật khi lịch thay đổi, kế hoạch truyền thông chưa sẵn sàng.

## 13. Checklist trước khi gửi thông báo

### Nội dung và phạm vi

- [ ] Change ID, mục tiêu và service/feature được nêu rõ.
- [ ] Change window và impact window có ngày, giờ, timezone.
- [ ] Thời lượng dự kiến và buffer được mô tả chính xác.
- [ ] Tác động được diễn đạt theo hành trình và triệu chứng người dùng.
- [ ] Chức năng không bị ảnh hưởng chỉ được nêu khi đã xác minh.
- [ ] Workaround và user action đã được owner phê duyệt.
- [ ] Phần chưa chắc chắn và thời điểm update tiếp theo được nêu.

### Audience và phê duyệt

- [ ] Khách hàng, Support, Operations, Business, Vendor và Leadership được phân loại phù hợp.
- [ ] Recipient list lấy từ nguồn được quản lý và còn hiệu lực.
- [ ] Message owner, technical approver và external approver đã rõ.
- [ ] Notice period đáp ứng policy/hợp đồng.
- [ ] Ngôn ngữ và mức chi tiết phù hợp người nhận.

### Kênh và vận hành

- [ ] Status source chính thức và link hoạt động.
- [ ] Kênh dự phòng và người kích hoạt đã xác định.
- [ ] Support FAQ/macro và escalation đã chuẩn bị.
- [ ] On-call coverage và change bridge đã sẵn sàng.
- [ ] Vendor/provider đã nhận thông tin nếu cần.
- [ ] Cadence update và completion criteria đã thống nhất.

### Sau thay đổi

- [ ] Start/progress/delay/completion updates được gửi đúng trạng thái.
- [ ] Người nhận được thông báo nếu lịch hoặc scope thay đổi.
- [ ] Completion chỉ được công bố sau business validation.
- [ ] Remaining limitations và hypercare được nêu rõ.
- [ ] Message references và decision timeline được lưu.

## 14. Những sai lầm thường gặp

**Chỉ gửi lịch cho đội triển khai.** Support, business, khách hàng hoặc nhóm batch phụ thuộc có thể không biết thay đổi. Dùng stakeholder map và impact assessment để xác định audience.

**Dùng change window làm downtime duration.** Người nhận hiểu sai thời gian dịch vụ ngừng hoạt động. Tách change window, impact window, downtime và hypercare.

**Không ghi timezone.** Đội ở khu vực khác có thể xuất hiện sai giờ hoặc chạy batch trùng. Ghi timestamp kèm timezone và kiểm tra lịch địa phương.

**Mô tả tác động bằng tên component.** Khách hàng không biết mình cần làm gì. Chuyển thành triệu chứng và hành động theo journey.

**Thông báo “không ảnh hưởng” khi chưa có bằng chứng.** Dependency hoặc cache có thể tạo tác động gián tiếp. Nêu phần đã xác minh và giới hạn còn lại.

**Không thông báo khi maintenance kéo dài.** Người nhận không biết nên tiếp tục chờ hay chuyển phương án. Gửi delay update trước khi hết thời gian đã công bố.

**Nhiều kênh đưa ra trạng thái khác nhau.** Support và khách hàng nhận thông tin mâu thuẫn. Dùng một nguồn trạng thái chính thức và owner cập nhật.

**Support nhận thông tin sau khách hàng.** Support không có câu trả lời khi ticket tăng. Cung cấp brief và FAQ trước customer notice.

**Gửi quá nhiều chi tiết nội bộ ra ngoài.** Thông báo có thể làm lộ topology hoặc security control. Điều chỉnh nội dung theo audience và classification.

**Thông báo hoàn tất ngay khi migration kết thúc.** Queue, cache hoặc business journey có thể chưa phục hồi. Chờ validation và nêu remaining limitation.

**Không có owner khi lịch thay đổi.** Không ai chịu trách nhiệm phát update hoặc điều phối. Chỉ định message owner và người thay thế.

## 15. Duy trì truyền thông go-live trong vòng đời dịch vụ

Stakeholder, kênh liên hệ và mức tác động thay đổi khi dịch vụ mở thêm region, tenant, API, provider hoặc nhóm người dùng. Service owner cần rà soát stakeholder map, notice requirement, support contact, status page owner và escalation path sau các thay đổi kiến trúc/tổ chức. Không dựa vào danh sách liên hệ cũ nếu người phụ trách hoặc hợp đồng đã thay đổi.

Sau mỗi go-live, so sánh thời gian thông báo thực tế với kế hoạch, số nhóm bị bỏ sót, số lần thông tin phải đính chính, thời gian từ khi impact thay đổi tới khi người nhận được cập nhật và phản hồi từ Support. Nếu khách hàng thường xuyên hiểu nhầm downtime hoặc không biết cách tra cứu giao dịch pending, sửa template và hướng dẫn trước lần triển khai tiếp theo.

Diễn tập tình huống maintenance kéo dài, scope tăng, hoãn change và chuyển thành incident. Đưa ra các mốc giả lập để Communications Lead phải xác nhận facts, chọn audience, phát thông báo và cập nhật nguồn trạng thái. Kiểm tra Support có thể trả lời câu hỏi và on-call biết khi nào cần escalation.

Release/change owner chịu trách nhiệm timeline và scope; service/technical owner xác nhận tác động; business owner xác nhận hành trình và workaround; Communications Lead quản lý thông điệp và cadence; Support liaison chuẩn bị đội hỗ trợ; vendor owner điều phối bên cung cấp; Incident Commander tiếp quản khi có sự cố. Các vai trò cần có người thay thế và được ghi trong change record/runbook.

Truyền đạt thay đổi tốt giúp người nhận biết trước điều gì sẽ xảy ra, chuẩn bị đúng việc và phản ứng phù hợp khi kế hoạch thay đổi. Khi thời gian, ảnh hưởng, audience, owner và nguồn trạng thái được xác định rõ, go-live ít tạo bất ngờ hơn và đội vận hành có thể tập trung vào việc kiểm chứng dịch vụ thay vì giải quyết hiểu nhầm do thiếu thông tin.
