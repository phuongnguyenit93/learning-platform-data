# Mối liên hệ giữa DevOps, SRE, ITSM và quản lý sự cố

Một dịch vụ vừa được triển khai phiên bản mới. Năm phút sau, tỷ lệ thanh toán thất bại tăng mạnh. Kỹ sư trực muốn rollback, bộ phận chăm sóc khách hàng cần thông tin để trả lời, quản lý vận hành muốn biết mức độ ảnh hưởng, còn đội phát triển cần tìm nguyên nhân và sửa lỗi. Những yêu cầu này xuất phát từ các góc nhìn khác nhau nhưng cùng phục vụ một mục tiêu: **giữ dịch vụ đáng tin cậy, giảm tác động tới người dùng và cải thiện hệ thống sau sự cố**.

Trong thực tế, ba khái niệm **DevOps**, **Site Reliability Engineering (SRE)** và **IT Service Management (ITSM)** thường xuất hiện cùng **incident management**. Chúng có vùng giao nhau lớn nhưng không đồng nghĩa:

- **DevOps** nhấn mạnh văn hóa cộng tác giữa phát triển và vận hành, tự động hóa, dòng chảy thay đổi nhanh và vòng phản hồi liên tục.
- **SRE** áp dụng các nguyên tắc kỹ thuật phần mềm để vận hành hệ thống tin cậy ở quy mô lớn, dựa trên mục tiêu mức dịch vụ, giám sát, tự động hóa và quản lý rủi ro độ tin cậy.
- **ITSM** quản lý dịch vụ công nghệ thông tin xuyên suốt vòng đời cung cấp giá trị cho người sử dụng, với các thực hành như quản lý sự cố, yêu cầu dịch vụ, vấn đề, thay đổi và mức dịch vụ.
- **Incident management** là hoạt động ứng phó có tổ chức khi dịch vụ bị gián đoạn, suy giảm hoặc gặp nguy cơ đáng kể; nó có thể được thực hiện bởi tổ chức sử dụng DevOps, SRE, ITSM hoặc kết hợp cả ba.

Bài này thuộc phần **Tổng quan** của module **DEVOPS_INCIDENT_MANAGEMENT**. Trọng tâm là hiểu mỗi góc nhìn đóng góp điều gì cho toàn bộ quá trình: phát hiện, phân cấp ảnh hưởng, Incident Command, điều tra và giảm thiểu, xác minh khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, runbook và diễn tập.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt DevOps, SRE, ITSM và incident management theo mục tiêu, phạm vi, cách đo và trách nhiệm.
2. Giải thích tại sao quản lý sự cố là **điểm giao thực hành** của kỹ thuật, quản trị dịch vụ và trải nghiệm người dùng.
3. Kết hợp quy trình khai báo incident, đánh giá SEV, chỉ định Incident Commander với hệ thống on-call, quan sát dịch vụ và tuyến hỗ trợ.
4. Liên hệ SLI, SLO, error budget với SLA và các yêu cầu truyền thông, không dùng các khái niệm thay thế nhau.
5. Thiết kế luồng khôi phục và triển khai thay đổi khẩn có kiểm soát, đồng thời giữ tốc độ phản ứng.
6. Chuyển bài học từ incident thành cải tiến kỹ thuật, quy trình, runbook và diễn tập có chủ sở hữu rõ ràng.

## 2. Bốn khái niệm nhìn từ những câu hỏi khác nhau

| Góc nhìn | Câu hỏi trọng tâm | Công cụ/thực hành tiêu biểu | Giá trị đem lại khi xảy ra incident |
|---|---|---|---|
| **DevOps** | Làm thế nào để xây dựng, phát hành và vận hành dịch vụ cùng nhau, phản hồi nhanh, thay đổi an toàn? | CI/CD, infrastructure as code, GitOps, observability, phát hành nhỏ, tự động rollback, chia sẻ trách nhiệm | Truy vết thay đổi, phối hợp Dev–Ops, khôi phục nhanh, đưa bản sửa đã kiểm chứng vào sản xuất |
| **SRE** | Dịch vụ đáng tin cậy đến mức nào, đo bằng gì và làm sao duy trì mục tiêu mà vẫn phát triển? | SLI/SLO, error budget, on-call, alert gắn hành động, toil reduction, capacity planning, game day | Phát hiện tác động, định lượng suy giảm, lựa chọn giảm thiểu và xác minh khôi phục dựa trên bằng chứng |
| **ITSM** | Làm sao cung cấp và hỗ trợ dịch vụ nhất quán, có trách nhiệm, có giao tiếp và kiểm soát thay đổi? | Incident, problem, service request, change enablement, service level, knowledge, service desk | Phân tuyến, cấp ưu tiên, quản trị trách nhiệm, cập nhật khách hàng, liên kết hồ sơ và xử lý hậu quả |
| **Incident management** | Khi dịch vụ không còn đạt kỳ vọng, ai điều phối, giảm thiệt hại và xác nhận đã phục hồi thế nào? | Incident declaration, SEV, Incident Command, timeline, mitigation, recovery check, communication, postmortem | Huy động đúng người và đúng hành động để rút ngắn ảnh hưởng và bảo vệ người dùng |

Đây không phải bốn phòng ban bắt buộc tách biệt. Một kỹ sư trong nhóm phát triển có thể tham gia on-call, làm Incident Commander và thực hiện quy trình ITSM. Một công ty không có nhóm “SRE” theo tên gọi vẫn có thể dùng SLO và thực hành SRE. Một đơn vị có service desk vẫn cần kỹ sư hiểu sâu dịch vụ để khắc phục sự cố production.

**Cần phân biệt khái niệm với cơ cấu tổ chức:** DevOps là tập hợp nguyên tắc và thực hành cộng tác; SRE là một cách tiếp cận kỹ thuật về độ tin cậy, đôi khi là tên của một đội; ITSM là lĩnh vực quản trị dịch vụ; incident management là quy trình/thực hành có thể nằm trong tất cả các cách tổ chức đó.

## 3. DevOps đóng góp gì cho quản lý sự cố?

DevOps giải quyết khoảng cách giữa người tạo thay đổi và người chịu trách nhiệm vận hành kết quả của thay đổi đó. Nếu nhóm phát triển chỉ bàn giao mã nguồn, còn nhóm vận hành chỉ nhận hệ thống sau phát hành, khi sự cố xảy ra rất dễ xuất hiện tình trạng chờ đợi và đùn đẩy: “bản phát hành do nhóm khác làm” hoặc “monitoring là trách nhiệm của vận hành”.

Một mô hình DevOps trưởng thành hướng tới **trách nhiệm chung đối với kết quả dịch vụ**, thông qua cộng tác xuyên vai trò, tự động hóa và vòng phản hồi từ sản xuất về phát triển.

### 3.1. Trước khi sự cố xảy ra

Các thực hành DevOps giúp giảm xác suất và phạm vi sự cố:

- **Thay đổi nhỏ và thường xuyên:** một thay đổi có phạm vi hẹp thường dễ phân tích và hoàn tác hơn một gói phát hành lớn; vẫn phải kiểm soát tương thích dữ liệu.
- **CI/CD và kiểm thử tự động:** phát hiện lỗi trước khi phát hành; không giả định test đã bao phủ mọi điều kiện tải thực tế.
- **Canary/rolling deployment/feature flag:** giảm số người dùng nhận thay đổi rủi ro và cung cấp khả năng dừng, tắt hoặc rollback.
- **Infrastructure as code và quản lý cấu hình có phiên bản:** giúp biết ai thay đổi gì, khi nào và có thể so sánh trạng thái mong muốn với trạng thái thực.
- **Telemetry cùng với sản phẩm:** metric, log, trace và đánh dấu phiên bản phát hành cho phép điều tra theo hành trình người dùng.
- **Runbook và cơ chế on-call rõ ràng:** người trực biết cách liên hệ, kiểm tra và phục hồi trong phạm vi được phép.

### 3.2. Trong lúc ứng phó

DevOps hỗ trợ đội incident bằng tốc độ truy vết và triển khai có kiểm soát. Ví dụ, khi tỷ lệ lỗi tăng sau release, nhóm có thể lấy mốc triển khai, so sánh hai phiên bản, kiểm tra tính tương thích và quyết định rollback hoặc tắt feature flag.

Tuy nhiên, **khả năng triển khai nhanh không đồng nghĩa nên triển khai nhiều thay đổi cùng lúc**. Trong incident, mỗi thay đổi phải có người thực hiện, lý do, mục tiêu, rủi ro, tín hiệu quan sát và phương án hoàn tác; IC cần có bức tranh thống nhất để tránh các thao tác xung đột.

### 3.3. Sau khi phục hồi

Bài học từ production nên quay về backlog kỹ thuật:

1. Ghi hành vi lỗi và điều kiện tái hiện, thêm regression test có ý nghĩa.
2. Sửa thiết kế, cấu hình, giới hạn, đường fallback hoặc khả năng tự phục hồi.
3. Bổ sung kiểm tra rollout và quan sát tác động từ người dùng.
4. Đưa cải tiến vào quy trình phát hành, kiểm tra hiệu quả qua thử nghiệm và diễn tập.

Đây là vòng **phản hồi liên tục** của DevOps. Nếu postmortem chỉ dừng ở báo cáo mà không tác động đến cách xây dựng và phát hành phần mềm, vòng phản hồi còn thiếu.

## 4. SRE đóng góp gì cho quản lý sự cố?

SRE bổ sung một cách tiếp cận **đo độ tin cậy bằng mức dịch vụ từ góc nhìn người dùng**, rồi dùng kỹ thuật phần mềm và tự động hóa để đạt mục tiêu một cách bền vững.

### 4.1. SLI, SLO và error budget

- **SLI (Service Level Indicator):** chỉ số được đo để thể hiện chất lượng dịch vụ, ví dụ tỷ lệ yêu cầu thanh toán hợp lệ thành công hoặc độ trễ ở p99.
- **SLO (Service Level Objective):** mục tiêu đặt cho một SLI trong khoảng thời gian xác định, ví dụ 99,9% yêu cầu thanh toán hợp lệ thành công trong 30 ngày.
- **Error budget:** mức sai lệch được chấp nhận so với SLO trong cùng phạm vi và khoảng đo. Với SLO tỷ lệ thành công 99,9%, phần thất bại cho phép là 0,1% số yêu cầu hợp lệ theo định nghĩa.

Ví dụ minh họa:

~~~text
SLI = số giao dịch hợp lệ thành công / tổng giao dịch hợp lệ
SLO = SLI >= 99,9% trong cửa sổ 30 ngày
Error budget = 0,1% tổng giao dịch hợp lệ trong cửa sổ
~~~

Những định nghĩa này phải quy định rõ **“hợp lệ”**, cách phân loại thất bại, hành trình cần bảo vệ và nguồn đo. Một endpoint trả HTTP 200 có thể vẫn tạo đơn hàng sai. Một chỉ số trung bình toàn hệ thống có thể che giấu một khu vực bị mất khả năng thanh toán.

Trong incident, SRE dùng những số đo này để:

- Phát hiện và định lượng suy giảm thay vì chỉ dựa trên CPU, RAM hay số máy chủ sống.
- Ưu tiên các luồng quan trọng và nhóm khách hàng đang chịu tác động.
- Đánh giá liệu phương án giảm thiểu có thật sự cải thiện trải nghiệm.
- Định nghĩa tiêu chí xác nhận restored sau khi triển khai biện pháp.
- Theo dõi rủi ro tái diễn và tác động dài hạn tới mục tiêu độ tin cậy.

**Error budget không phải giấy phép làm mất dữ liệu hoặc bỏ qua khách hàng.** Nó là công cụ cân bằng mức độ phát triển và rủi ro chấp nhận được trong điều kiện SLO xác định. Một lỗi dữ liệu hoặc gián đoạn nghiêm trọng vẫn cần xử lý dù ngân sách lỗi của kỳ đo chưa bị tiêu hết.

### 4.2. Alert hữu ích phải dẫn đến hành động

SRE thường ưu tiên cảnh báo gắn với triệu chứng người dùng và điều kiện cần người trực phản ứng. Một alert chỉ nói “CPU > 90%” có thể hữu ích cho chẩn đoán nhưng chưa đủ để kết luận SEV1. Ngược lại, synthetic check giao dịch thất bại ở nhiều vùng có thể cung cấp tín hiệu trực tiếp hơn.

Một alert tốt cần:

- Định nghĩa tín hiệu, ngưỡng, thời gian duy trì và phạm vi.
- Chỉ rõ dịch vụ và người trực chịu trách nhiệm.
- Cung cấp link dashboard, log/trace và bước triage đầu tiên.
- Có điều kiện leo thang khi ảnh hưởng hoặc nguy cơ lan rộng.
- Được đánh giá lại sau incident để giảm false positive và false negative.

### 4.3. On-call và giảm việc vận hành lặp lại

Một đội SRE không nên biến con người thành bộ phận thực hiện thủ công cho mọi lỗi. Với tác vụ khôi phục lặp lại và an toàn, đội có thể tự động hóa phát hiện, hạn chế tải, rollback hoặc thu thập bằng chứng. Tuy nhiên, các tác vụ có nguy cơ mất dữ liệu, tác động khách hàng lớn hoặc khó đảo ngược cần có guardrail và quyền quyết định phù hợp.

*Toil* là công việc vận hành thủ công, lặp lại, có thể tự động hóa và ít tạo giá trị lâu dài. Sau incident, việc giảm toil có thể là một action item: tự tạo timeline từ deployment event, chuẩn hóa dashboard, cập nhật runbook hay tự động hóa bước xác minh an toàn.

## 5. ITSM đóng góp gì cho quản lý sự cố?

**IT Service Management (ITSM)** nhìn dịch vụ như một cách tạo giá trị cho người dùng và tổ chức. Vì vậy, cùng với kỹ thuật khôi phục, ITSM quan tâm đến cách **tiếp nhận, phân loại, điều phối, thông báo, ghi nhận trách nhiệm và duy trì chất lượng hỗ trợ**.

Các thực hành thường liên quan gồm:

| Thực hành ITSM | Mục tiêu | Liên hệ trực tiếp với incident |
|---|---|---|
| **Monitoring and event management** | Quan sát trạng thái và nhận diện sự kiện có ý nghĩa | Tạo tín hiệu, tương quan event/alert và phát hiện tác động |
| **Incident management** | Giảm ảnh hưởng và khôi phục hoạt động bình thường của dịch vụ | Khai báo, phân cấp, điều phối, xác nhận phục hồi |
| **Service desk / service request management** | Tiếp nhận, hỗ trợ và phản hồi người sử dụng | Thu thập phản ánh, nhận diện mẫu lỗi, cập nhật ticket liên quan |
| **Problem management** | Phân tích và quản lý nguyên nhân thực tế/tiềm tàng gây incident | Điều tra tái diễn, xác định workaround và cải tiến dài hạn |
| **Change enablement** | Tăng khả năng thay đổi thành công bằng đánh giá rủi ro và kiểm soát thích hợp | Quản lý rollback/hotfix/thay đổi phục hồi theo chính sách; triển khai fix sau incident |
| **Service level management** | Thỏa thuận, theo dõi và cải thiện mức dịch vụ | Giải thích cam kết, tác động và nhu cầu thông báo |
| **Knowledge management** | Giữ và chia sẻ kiến thức có thể tái sử dụng | Runbook, bài học, hướng dẫn cho support và on-call |

Các thực hành trên được ITIL 4 mô tả như một tập thực hành quản lý dịch vụ; **ITIL và ITSM không đồng nhất**: ITSM là lĩnh vực rộng hơn, ITIL là một bộ hướng dẫn được sử dụng phổ biến. Quy trình nội bộ có thể áp dụng một phần hoặc điều chỉnh cho phù hợp với mức rủi ro và quy mô của tổ chức.

### 5.1. Incident không phải problem hay change request

- **Incident:** một tình huống cần phục hồi dịch vụ hoặc giảm tác động ngay.
- **Problem:** nguyên nhân hoặc nguyên nhân tiềm ẩn của một hay nhiều incident cần phân tích, xử lý để giảm tái diễn.
- **Change request (RFC):** đề xuất thay đổi được đánh giá và điều phối theo mức rủi ro.
- **Service request:** yêu cầu cung cấp dịch vụ hoặc hỗ trợ thông thường theo cơ chế đã biết.

Một incident có thể được giảm thiểu bằng rollback và đóng sau xác minh; việc sửa lâu dài vẫn có thể tiếp tục trong problem/bug và change request. Một ticket người dùng có thể vẫn mở nếu khách hàng chưa được đối soát dù dịch vụ chung đã phục hồi.

### 5.2. ITSM không bắt buộc tạo nút thắt phê duyệt

Quy trình quản lý thay đổi có thể phân loại:

- **Standard change:** loại thay đổi đã xác định rõ, rủi ro thấp, lặp lại và được phê duyệt trước theo quy trình.
- **Normal change:** đánh giá và ủy quyền tùy mức rủi ro trước khi thực hiện.
- **Emergency change:** thay đổi khẩn để giải quyết rủi ro/sự cố, theo cơ chế ủy quyền và lưu vết khẩn cấp phù hợp.

Không nhất thiết mọi lần deployment đều phải chờ một cuộc họp phê duyệt thủ công; cơ chế tự động và phê duyệt trước có thể được thiết kế theo mức rủi ro. Ngược lại, **“emergency” không đồng nghĩa bỏ mọi kiểm soát**: vẫn phải biết người chịu trách nhiệm, phương án, rủi ro và bằng chứng khôi phục.

Đội thực hiện incident cần rõ chính sách nào cho phép rollback/hotfix khẩn, ai có quyền thao tác, cách ghi lại, và khi nào cần đối chiếu sau triển khai. Sự rõ ràng đó giúp ứng phó nhanh mà vẫn bảo vệ hệ thống.

## 6. Incident management là điểm giao, không phải phần riêng của một nhóm

~~~mermaid
flowchart LR
    D["DevOps<br/>Thay đổi nhanh, an toàn<br/>Phản hồi và tự động hóa"]
    S["SRE<br/>SLI/SLO, on-call<br/>Đo và cải thiện độ tin cậy"]
    T["ITSM<br/>Quản trị dịch vụ<br/>Phân tuyến và truyền thông"]
    I["Incident management<br/>Phát hiện - điều phối<br/>Giảm thiểu - khôi phục - học hỏi"]
    D --> I
    S --> I
    T --> I
    I --> O["Dịch vụ hoạt động đúng<br/>Người dùng được bảo vệ"]
    I -.-> D
    I -.-> S
    I -.-> T
~~~

Các mũi tên hai chiều thể hiện việc incident vừa **nhận** năng lực từ ba góc nhìn, vừa **tạo phản hồi** để cải thiện chúng. Ví dụ:

- DevOps cung cấp hệ thống triển khai và rollback; postmortem trả lại yêu cầu thêm canary.
- SRE cung cấp SLI/SLO và alert; incident chỉ ra một phân khúc người dùng chưa được đo.
- ITSM cung cấp mẫu incident, phân tuyến và truyền thông; thực tế ứng phó cho thấy cần đổi quy tắc escalation hoặc đường liên lạc support.

Không cần xây ba “quy trình sự cố” khác nhau cho DevOps, SRE và ITSM. Nên có **một cơ chế chỉ huy và nguồn trạng thái chung**, cho phép từng nhóm đóng góp kỹ năng và dữ liệu vào cùng mục tiêu.

## 7. Kết nối với vòng đời incident từ đầu đến cuối

| Giai đoạn | DevOps đóng góp | SRE đóng góp | ITSM đóng góp | Kết quả cần đạt |
|---|---|---|---|---|
| **1. Detect** | Deployment marker, telemetry, logs, thay đổi có phiên bản | SLI/SLO, alert, synthetic checks | Service desk, ticket, theo dõi sự kiện dịch vụ | Tín hiệu được phát hiện và có bối cảnh |
| **2. Triage** | Kiểm tra release/config gần nhất | Đánh giá mức suy giảm và phạm vi | Ghi tác động, phân loại dịch vụ và người dùng | Có cơ sở khai báo hoặc loại trừ incident |
| **3. Declare & command** | Nhóm sở hữu dịch vụ và đường gọi kỹ thuật | On-call, người chịu trách nhiệm độ tin cậy | Mã incident, SEV, quy tắc escalation, phối hợp support | IC, vai trò, kênh và ưu tiên rõ |
| **4. Mitigate** | Rollback, feature flag, hotfix, hạ tầng dự phòng | Xem trước rủi ro, theo dõi tín hiệu, guardrail | Thay đổi khẩn có kiểm soát, ghi quyết định, thông báo | Giảm tác hại cho người dùng |
| **5. Validate recovery** | Kiểm tra hành trình và dữ liệu sau thay đổi | SLI, độ ổn định, backlog, phụ thuộc | Xác nhận trạng thái, cập nhật bên liên quan | Bằng chứng khôi phục đầy đủ |
| **6. Close & learn** | Fix bền vững, test, cải tiến CI/CD | Postmortem, SLO, runbook, diễn tập | Problem, change, knowledge, hỗ trợ hậu quả | Tránh tái diễn; việc còn lại có chủ sở hữu |

Đây là ánh xạ chức năng, không phải quy tắc bắt buộc rằng chỉ một chuyên môn được làm một việc. Ví dụ, kỹ sư SRE cũng có thể thực hiện rollback; support có thể báo một incident trước mọi alert; nhóm phát triển cũng có thể tự thiết kế SLI.

### 7.1. Các điểm ra quyết định quan trọng

Trong chuỗi trên, có ít nhất năm câu hỏi cần người chịu trách nhiệm rõ:

1. **Khi nào khai báo?** Khi có tác động hoặc rủi ro đủ nghiêm trọng theo tiêu chí của tổ chức, không đợi xác nhận root cause.
2. **Ai điều phối?** Một Incident Commander có quyền phân vai, ưu tiên khôi phục và xác định nhịp cập nhật.
3. **Thay đổi nào được thực hiện?** Chọn biện pháp giảm thiểu có rủi ro chấp nhận được, ghi lại người thực hiện và khả năng hoàn tác.
4. **Ai xác nhận đã phục hồi?** Người chịu trách nhiệm dựa trên tiêu chí SLI, hành trình người dùng và dữ liệu đã thống nhất, không chỉ alert resolved.
5. **Ai xử lý việc còn lại?** Chủ sở hữu bug/problem/change, backlog dữ liệu, ticket khách hàng và action item sau incident.

Nếu điểm quyết định không rõ, quy trình có thể thất bại dù công cụ kỹ thuật tốt.

## 8. Phối hợp Incident Command, on-call và service desk

Trong sự cố có ảnh hưởng lớn, **Incident Command** là cơ chế điều phối người và thông tin, còn on-call là năng lực phát hiện/ứng phó đầu tiên và service desk là cầu nối với người dùng.

| Vai trò | Phạm vi trách nhiệm chính |
|---|---|
| **Incident Commander (IC)** | Duy trì bức tranh chung, đánh giá/điều chỉnh SEV, ưu tiên, điều phối nhóm, quyết định nhịp cập nhật và bàn giao |
| **Operations/Technical Lead** | Chỉ đạo điều tra, đề xuất phương án, phân công thao tác có kiểm soát, báo bằng chứng và rủi ro |
| **Communications Lead** | Thông tin nhất quán tới nội bộ, support, khách hàng theo dữ kiện đã xác minh |
| **Scribe/Timeline Keeper** | Ghi mốc phát hiện, khai báo, thay đổi, quyết định, quan sát và kết quả |
| **On-call/SME** | Kiểm tra dịch vụ, thực hiện phần việc kỹ thuật đã phân công, leo thang khi thiếu chuyên môn |
| **Service Desk/Support Liaison** | Thu thập phản ánh, liên kết ticket, cập nhật khách hàng và theo dõi trường hợp còn ảnh hưởng |
| **Change authority theo chính sách** | Cấp quyền cho thay đổi có mức rủi ro tương ứng; tham gia khi phương án khôi phục đòi hỏi |

Đội nhỏ có thể kiêm nhiệm nhiều vai, nhưng nên công bố **ai đang giữ vai nào**. IC không nhất thiết là người biết sâu nhất về mã nguồn; nhiệm vụ của IC là giúp cả nhóm quyết định đúng trong điều kiện áp lực và thông tin chưa đầy đủ.

### 8.1. Một nguồn trạng thái chung

Hồ sơ/kênh incident nên tập trung:

- ID, dịch vụ, SEV, người giữ vai trò và đường escalation.
- Tác động **đã xác nhận**, phạm vi chưa chắc chắn, thời điểm bắt đầu và xu hướng.
- Liên kết dashboard SLI, alert, deployment/config change, trace, runbook.
- Timeline hành động, người thao tác, giả thuyết, kết quả trước/sau.
- Biện pháp giảm thiểu, rủi ro, trạng thái dữ liệu/backlog, tiêu chí khôi phục.
- Thông điệp chuẩn, thời điểm cập nhật tiếp theo và liên kết ticket.
- Các problem, bug, change request và action item sau khôi phục.

Nhờ vậy, một người từ ITSM service desk và một kỹ sư SRE có thể nhìn cùng sự thật, dù công cụ làm việc khác nhau. Không cần để mọi nhân viên truy cập được mọi log hoặc dữ liệu khách hàng: **nguồn thông tin chung** phải đi kèm kiểm soát quyền truy cập.

## 9. Tình huống thực hành: thay đổi triển khai gây gián đoạn checkout

**Giả định:** Một nền tảng thương mại điện tử triển khai timeout mới cho dịch vụ checkout. Ở tải cao, timeout ngắn khiến một số yêu cầu thất bại. Một số giao dịch đã được nhà cung cấp thanh toán xử lý nhưng phản hồi về chậm, gây trạng thái chưa rõ.

### 9.1. Timeline minh họa

| Thời điểm (UTC+7) | Diễn biến | Đóng góp của các góc nhìn |
|---|---|---|
| **09:00** | CI/CD triển khai timeout mới, ghi lại phiên bản/cấu hình | DevOps có event và đường rollback |
| **09:05** | Tỷ lệ thanh toán thất bại tăng tại một vùng | SRE SLI theo vùng cho thấy ảnh hưởng người dùng |
| **09:08** | Alert kích hoạt; service desk nhận nhiều ticket cùng triệu chứng | SRE on-call và ITSM support cùng tạo bằng chứng |
| **09:10** | Mở incident và gán cấp SEV phù hợp; chỉ định IC | Incident Command + ITSM phân tuyến/escalation |
| **09:14** | Cập nhật ban đầu: đang có lỗi thanh toán, một số giao dịch chưa rõ trạng thái | Communications lead đưa hướng dẫn an toàn |
| **09:19** | Nhóm đánh giá rollback cấu hình và rủi ro tương thích | DevOps phương án kỹ thuật, SRE đo tác động, change theo chính sách |
| **09:24** | Rollback thực hiện; lỗi giảm | Timeline ghi người, mốc và số đo trước/sau |
| **09:31** | Giao dịch mới hoạt động qua kiểm tra đầu cuối, SLI bình thường hơn | SRE và kỹ thuật cùng xác minh phục hồi |
| **09:38** | IC xác nhận luồng mới restored; vẫn còn 80 giao dịch pending cần đối soát | ITSM ghi phần việc còn lại; support thông báo đúng phạm vi |
| **Sau sự cố** | Postmortem về kiểm thử timeout, guardrail và cảnh báo theo vùng | DevOps sửa pipeline; SRE cải tiến đo/alert; ITSM theo dõi problem/change |

Các con số và thời điểm là **ví dụ học tập**, không phải sự cố có thật.

### 9.2. Vì sao không nên đợi root cause trước khi giảm thiểu?

Trong ví dụ, thời điểm rollout và lỗi tăng là dữ kiện hữu ích nhưng chưa tự chứng minh mọi chi tiết nhân quả. Nếu rollback an toàn, nó có thể giảm tác động nhanh trong khi đội kỹ thuật tiếp tục điều tra. Tuy nhiên, **không được rollback mù quáng** nếu có nguy cơ làm hỏng dữ liệu hoặc mất tương thích schema. Quyết định phải căn cứ vào tác động, rủi ro và tín hiệu kiểm chứng.

### 9.3. Vì sao không thể coi biểu đồ xanh là mọi thứ đã xong?

Giả sử sau rollback tỷ lệ lỗi HTTP 5xx giảm về mức thấp. Vẫn cần kiểm tra:

- Thanh toán có thực sự tạo đúng đơn và trả đúng trạng thái không?
- Các giao dịch timeout phía client có bị thực hiện trùng bởi retry không?
- 80 giao dịch pending được đối soát với nguồn có thẩm quyền chưa?
- Có nhóm người dùng hoặc vùng nào chưa phục hồi?
- Support có các ticket cần phản hồi riêng không?

SRE cung cấp đo lường, DevOps giúp xử lý hạ tầng/phần mềm, ITSM giữ trách nhiệm hỗ trợ và hồ sơ hậu quả. **Khôi phục an toàn đòi hỏi cả ba**.

## 10. Tránh xung đột giữa tốc độ triển khai và quản trị thay đổi

Một quan niệm sai là “DevOps triển khai liên tục nên không thể áp dụng ITSM” hoặc “ITSM phải phê duyệt thủ công mọi thay đổi nên sẽ cản SRE khôi phục”. Hai cực đoan này bỏ qua cách quản trị dựa trên rủi ro.

| Tình huống | Kiểm soát hợp lý | Lý do |
|---|---|---|
| Phát hành nhỏ, đã có kiểm thử và rollback chuẩn, rủi ro thấp | Có thể dùng change chuẩn/tiền phê duyệt hoặc kiểm soát tự động theo chính sách | Giữ tốc độ và khả năng truy vết |
| Thay đổi schema quan trọng, có nguy cơ mất dữ liệu | Cần đánh giá tương thích, dự phòng, kế hoạch di chuyển và quyền quyết định rõ | Rủi ro khó đảo ngược |
| SEV1 do cấu hình mới gây ra, rollback an toàn | Dùng quyền và quy trình emergency change đã xác định, lưu bằng chứng | Giảm thời gian ảnh hưởng mà vẫn có trách nhiệm |
| Hệ thống thanh toán chưa biết giao dịch đã thành công chưa | Tạm dừng thao tác gây trùng, đối soát trước khi replay hoặc failover | Bảo vệ người dùng hơn việc chỉ tối ưu uptime |
| Bản sửa lâu dài sau khi đã restored | Tiếp tục review, kiểm thử, rollout và theo dõi change theo mức rủi ro | Không đánh đổi chất lượng chỉ vì sự cố đã qua |

**Quy tắc thực tế:** kiểm soát phải tương xứng với hậu quả của thay đổi. Cơ chế phê duyệt tự động, phân quyền trước, runbook an toàn và ghi nhật ký đầy đủ có thể hỗ trợ cả DevOps, SRE và ITSM.

### 10.1. “Change failure rate” và incident có quan hệ gì?

**Change failure rate** là một chỉ số thường được dùng trong đo hiệu quả phân phối phần mềm: tỷ lệ thay đổi triển khai gây suy giảm cần khắc phục, theo định nghĩa được tổ chức thống nhất. Nó có thể cho thấy chất lượng phát hành và guardrail. Tuy nhiên, không phải mọi incident đều do change; hạ tầng, tải bất thường, phụ thuộc bên ngoài hay hành vi người dùng cũng có thể gây ảnh hưởng.

Một incident xuất hiện sau deployment **không tự chứng minh** deployment là nguyên nhân. Cần sử dụng timeline, bằng chứng thực nghiệm và phân tích kỹ thuật. Tổ chức cũng nên tránh dùng chỉ số này để quy lỗi cá nhân, vì động cơ che giấu sự cố sẽ làm dữ liệu kém tin cậy.

## 11. Phân biệt SLO, SLA, SEV và các chỉ số thời gian

| Thuật ngữ | Trả lời điều gì? | Ví dụ | Lưu ý |
|---|---|---|---|
| **SLI** | Đang đo chất lượng dịch vụ bằng tín hiệu nào? | Tỷ lệ thanh toán thành công | Phải gắn hành trình và mẫu hợp lệ |
| **SLO** | Chất lượng mục tiêu là bao nhiêu trong cửa sổ đo? | 99,9% trong 30 ngày | Mục tiêu kỹ thuật/nội bộ; có thể khác cam kết hợp đồng |
| **Error budget** | Còn bao nhiêu khoảng sai lệch so với SLO? | 0,1% số yêu cầu hợp lệ | Không cho phép bỏ qua an toàn hoặc tác hại lớn |
| **SLA** | Đơn vị cung cấp dịch vụ đã cam kết gì với khách hàng/đối tác? | Mức sẵn sàng và điều kiện xử lý theo hợp đồng | Phụ thuộc điều khoản cụ thể, có thể liên quan nghĩa vụ thông báo |
| **SEV** | Sự cố hiện tại nghiêm trọng đến đâu? | SEV1 khi luồng cốt lõi gián đoạn rộng | Tiêu chí/nhịp phản ứng do tổ chức định nghĩa |
| **Time to detect** | Mất bao lâu từ lúc ảnh hưởng bắt đầu đến lúc được phát hiện? | 09:05 → 09:08: 3 phút | Cần ghi rõ nguồn xác định impact start |
| **Time to mitigate** | Mất bao lâu để giảm ảnh hưởng đáng kể? | 09:05 → 09:24: 19 phút | “Mitigated” phải có tiêu chí cụ thể |
| **Time to restore** | Mất bao lâu để đạt điều kiện phục hồi dịch vụ? | 09:05 → 09:38: 33 phút | Chưa chắc hậu quả dữ liệu đã giải quyết xong |

Trong báo cáo, **MTTR** có thể được mở rộng thành *mean time to restore*, *repair* hoặc *recover* tùy nguồn. Hãy ghi nguyên định nghĩa và mốc đo thay vì dùng chữ viết tắt gây hiểu nhầm.

### 11.1. Những chỉ số có thể gây hành vi lệch

Nếu chỉ khen đội nào “ít incident”, người trực có thể ngại khai báo. Nếu chỉ ép giảm MTTR, nhóm có thể đóng sự cố trước khi đối soát dữ liệu. Nếu chỉ đếm số change được triển khai, nhóm có thể tăng tốc nhưng tăng rủi ro production. Nếu chỉ nhìn SLA phản hồi support, hệ thống vẫn có thể hỏng dù ticket được trả lời đúng giờ.

Một hệ đo trưởng thành cần kết hợp **mức ảnh hưởng thực, tốc độ phục hồi, tính đúng dữ liệu, trải nghiệm người dùng và hiệu quả cải tiến lâu dài**.

## 12. Mô hình phối hợp trách nhiệm: một ví dụ RACI giản lược

RACI là một cách làm rõ vai trò: **R** = người thực hiện (*Responsible*); **A** = người chịu trách nhiệm cuối cùng (*Accountable*); **C** = người được tham vấn (*Consulted*); **I** = người nhận thông tin (*Informed*). Bảng dưới là ví dụ để thiết kế quy trình, không phải cấu trúc bắt buộc.

| Hoạt động | IC | Technical/On-call | Comms/Support | Service/Change owner |
|---|---|---|---|---|
| Khai báo và đánh giá SEV | **A/R** | C | C | I |
| Thu thập bằng chứng, thử giả thuyết | A | **R** | C | C |
| Phân công giảm thiểu trong incident | **A** | **R** | I | C |
| Cấp quyền cho thay đổi có rủi ro theo chính sách | C | R | I | **A** |
| Cập nhật tình trạng cho người dùng | A | C | **R** | I |
| Xác minh tiêu chí restored | **A** | **R** | C | C |
| Bàn giao vấn đề tồn đọng, hậu quả khách hàng | A | R | R | **A** cho các đầu việc thuộc mình |
| Hoàn thành action items dài hạn | I | R | C | **A** |

Một tác vụ cụ thể nên có **một người A rõ ràng**; nếu hoạt động trải qua nhiều loại quyết định, tách thành các tác vụ nhỏ. Ví dụ, IC chịu trách nhiệm tuyên bố phục hồi, còn quyền chấp thuận khôi phục dữ liệu có thể thuộc chủ dữ liệu hoặc cơ chế được ủy quyền. Vai trò thực tế phải được ghi trong chính sách trực và ma trận phân quyền của tổ chức.

## 13. Một hồ sơ incident tích hợp có thể trông như thế nào?

Ví dụ YAML dưới đây minh họa cách kết nối dữ liệu từ các thực hành. Các tên, thời điểm, mã ticket, chỉ số và giá trị đều giả định; chúng không phải schema chính thức của một công cụ ITSM.

~~~yaml
incident:
  id: INC-2026-014
  service: checkout
  severity: SEV1
  status: restored_with_followups
  impact:
    started_at: "2026-11-30T09:05:00+07:00"
    affected_journey: customer_payment
    scope: one_region_and_selected_users
  detected_at: "2026-11-30T09:08:00+07:00"
  declared_at: "2026-11-30T09:10:00+07:00"
  restored_at: "2026-11-30T09:38:00+07:00"
  roles:
    commander: checkout-incident-commander
    technical_lead: checkout-oncall
    communications: support-lead
  telemetry:
    sli: valid_payment_success_ratio
    dashboard: monitoring/checkout-payments
    alert_ids: [ALT-842]
  changes:
    preceding_deploy: DEPLOY-2026-117
    mitigation: rollback_timeout_configuration
    approval_path: emergency_change_policy
  validation:
    evidence: payment_sli_and_safe_end_to_end_tests
    pending_transactions: 80
    reconciliation_owner: payment-operations
  communications:
    next_update_at: "2026-11-30T10:00:00+07:00"
    related_support_tickets: [SUP-227, SUP-231]
  followup:
    problem_id: PRB-061
    change_ids: [CHG-141, CHG-142]
    postmortem_owner: checkout-team
~~~

Điểm quan trọng không phải số lượng trường, mà là **khả năng trả lời kịp thời**: người dùng bị ảnh hưởng ra sao, ai đang xử lý, bản thay đổi nào liên quan, chỉ số nào chứng minh phục hồi, còn điều gì chưa giải quyết và ai chịu trách nhiệm tiếp.

Khi ghi dữ liệu incident, chỉ lưu tối thiểu dữ kiện cần thiết. Không đưa mật khẩu, token, nội dung thanh toán nhạy cảm hoặc dữ liệu cá nhân vào kênh chat rộng rãi. Trường hợp cần điều tra theo giao dịch, sử dụng mã tham chiếu và quyền truy cập phù hợp.

## 14. Postmortem không đổ lỗi là vòng học hỏi chung

Trong DevOps và SRE, một postmortem có giá trị khi giúp đội hiểu vì sao hệ thống đã vận hành như vậy trong hoàn cảnh thực tế, chứ không chỉ nêu tên ai triển khai. Trong ITSM, kết quả đó cần được chuyển thành problem, change, tài liệu tri thức và thông báo cho những bên liên quan.

### 14.1. Cấu trúc tối thiểu

1. **Tóm tắt tác động:** chức năng, người dùng, thời lượng, dữ liệu và mức tin cậy của số liệu.
2. **Timeline:** mốc thay đổi, alert, ticket, khai báo, quyết định, thao tác, xác minh và truyền thông.
3. **Cơ chế lỗi và điều kiện góp phần:** tác nhân, khoảng trống giám sát, guardrail, quy trình và sự phụ thuộc.
4. **Điều đã hiệu quả và chưa hiệu quả:** phát hiện, on-call, handoff, rollback, thông điệp tới người dùng.
5. **Action items:** việc cụ thể, người sở hữu, độ ưu tiên, hạn thực hiện và tiêu chí xác nhận.
6. **Liên kết theo dõi:** bug/problem, change request, runbook, đào tạo và diễn tập liên quan.

Ví dụ câu phân tích hữu ích:

> Cấu hình timeout mới không được kiểm thử với phân phối độ trễ ở tải đại diện. Canary chưa kiểm tra tỷ lệ giao dịch thất bại theo khu vực. Support nhận phản ánh trước khi cảnh báo đủ điều kiện kích hoạt; quy trình escalation chưa chỉ rõ người nhận khi on-call đang bận.

Phân tích này nêu cơ chế có thể cải tiến, thay vì kết luận “kỹ sư cấu hình sai nên phải cẩn thận hơn”. **Không đổ lỗi không đồng nghĩa thiếu trách nhiệm**: vẫn cần chủ sở hữu cho các hành động khắc phục và tiêu chí đo kết quả.

### 14.2. Bảng action items mẫu

| Hành động | Góc nhìn thúc đẩy | Người sở hữu theo vai trò | Kiểm chứng |
|---|---|---|---|
| Thêm kiểm thử timeout theo độ trễ backend thực tế | DevOps | Nhóm checkout | Test tái hiện lỗi cũ và chặn phát hành cấu hình không phù hợp |
| Đặt canary tự dừng khi tỷ lệ thanh toán thất bại tăng | DevOps + SRE | Nhóm phát hành/observability | Diễn tập cho thấy rollout dừng trước khi mở rộng |
| Bổ sung SLI thanh toán theo khu vực và loại khách hàng | SRE | Chủ dịch vụ | Cảnh báo phát hiện kịch bản giả định đúng thời gian mục tiêu |
| Chuẩn hóa đường escalation từ support đến IC | ITSM | Support/service owner | Diễn tập có người nhận rõ và bản cập nhật đầu tiên đúng nhịp |
| Viết runbook giao dịch pending/unknown | SRE + ITSM | On-call + payment operations | Diễn tập đối soát thành công, không tạo thanh toán trùng |

Nếu không có cơ chế theo dõi các việc này đến lúc hoàn tất, tổ chức có thể lặp lại cùng một incident với cùng một bài học.

## 15. Runbook và diễn tập là nơi kiểm tra các mối liên kết

Một runbook tốt không chỉ có lệnh kỹ thuật; nó còn có **khi nào dùng, ai có quyền thao tác, rủi ro gì, kiểm tra ra sao và cần thông tin cho ai**.

Ví dụ cấu trúc:

~~~text
RUNBOOK: Checkout payment failures

Khi nào kích hoạt:
- SLI thanh toán hợp lệ thất bại vượt ngưỡng; hoặc
- Support xác nhận nhiều trường hợp có cùng triệu chứng.

Triage:
1. Xác nhận người dùng/chức năng/khu vực bị ảnh hưởng, thời điểm ban đầu.
2. Kiểm tra dashboard SLI, log/trace, trạng thái provider, deployment gần nhất.
3. Xác định có cần mở incident, phân SEV và chỉ định IC không.

Giảm thiểu:
4. Xem xét rollback, feature flag, chế độ suy giảm hoặc giới hạn tải.
5. Với giao dịch chưa rõ kết quả: kiểm tra idempotency, không replay mù.
6. Ghi quyết định, quyền thay đổi, người làm, rủi ro, kết quả trước/sau.

Khôi phục:
7. Kiểm tra giao dịch đầu cuối an toàn, SLI theo khu vực, queue và dữ liệu.
8. Xác nhận hậu quả còn tồn, owner đối soát và thông báo tới support.
9. IC công bố trạng thái theo bằng chứng, mốc cập nhật tiếp theo.

Sau incident:
10. Postmortem, liên kết problem/bug/change, cập nhật runbook và diễn tập.

Liên kết cần có:
- Dashboard, on-call schedule, deployment history, change policy,
  incident channel, provider contacts, support update template.
~~~

**Diễn tập (tabletop/game day)** nên kiểm tra cả ba góc nhìn:

- **DevOps:** Có biết bản thay đổi nào gần nhất, rollback có an toàn và nhanh không?
- **SRE:** Alert có phát ra từ tín hiệu gắn người dùng, nhóm trực có xác minh SLI, backlog và dữ liệu không?
- **ITSM:** Support có biết chuyển tín hiệu cho ai, IC có công bố SEV, thông báo có nhất quán và ticket có chủ sở hữu không?

Ghi nhận thời gian, bước bị kẹt và sự thiếu rõ ràng. Kết quả có ích của diễn tập là **điểm yếu được phát hiện và sửa**, không phải việc diễn tập đã được tổ chức đủ số lần.

## 16. Những hiểu lầm thường gặp

| Hiểu lầm | Vì sao thiếu chính xác | Cách nhìn đúng |
|---|---|---|
| “DevOps là nhóm deploy, SRE là nhóm trực đêm, ITSM là nhóm ticket” | Đồng nhất thực hành với sơ đồ phòng ban | Xác định năng lực, trách nhiệm và luồng thông tin xuyên nhóm |
| “Có SRE thì không cần quản lý sự cố của ITSM” | SRE mạnh về kỹ thuật không tự thay thế trao đổi khách hàng, phân tuyến, quản trị hậu quả | Kết hợp observability/on-call với incident record, service desk và change |
| “Áp dụng ITSM sẽ làm deployment chậm” | Bỏ qua quản trị rủi ro theo loại thay đổi và tự động hóa kiểm soát | Thiết kế standard/normal/emergency changes với mức thẩm quyền phù hợp |
| “CPU cao nghĩa là incident SEV1” | Alert kỹ thuật chưa đo trực tiếp tác động người dùng | Đánh giá hành trình, SLI, dữ liệu, rủi ro lan rộng và tiêu chí SEV |
| “Rollback xong là không cần postmortem” | Giảm triệu chứng chưa sửa nguyên nhân hoặc điều kiện tái diễn | Liên kết problem/change và kiểm chứng cải tiến |
| “Incident phải có nguyên nhân gốc trước khi khai báo” | Làm chậm huy động và khôi phục | Khai báo theo tác động/nguy cơ, điều tra song song |
| “Service desk chỉ việc chuyển ticket” | Bỏ mất tín hiệu từ người dùng và trách nhiệm cập nhật | Tạo vòng phản hồi hai chiều giữa support, IC và kỹ thuật |
| “Đã đạt SLO thì sự cố nhỏ có thể bỏ qua” | SLO tổng hợp có thể che tác động dữ liệu hoặc nhóm người dùng | Kết hợp mục tiêu số đo với đánh giá tác động thực tế |

## 17. Bài tập tình huống

### Tình huống A — Cảnh báo và ticket trái ngược

Dashboard hạ tầng xanh, SLO tổng thể đang đạt. Trong 10 phút, support nhận sáu phản ánh về lỗi tạo đơn tại một khu vực. Kiểm tra đầu cuối ở khu vực đó tái hiện lỗi.

**Câu hỏi:** Có cần mở incident? DevOps, SRE và ITSM mỗi bên giúp gì?

**Gợi ý:** Có cơ sở mở incident dựa trên tác động đã được xác minh dù SLO tổng thể tốt. ITSM/service desk cung cấp triệu chứng và liên hệ khách hàng; SRE kiểm tra SLI phân đoạn cùng cảnh báo thiếu sót; DevOps truy vết thay đổi gần nhất và hỗ trợ rollback/feature flag. IC điều phối nguồn thông tin, khôi phục và truyền thông.

### Tình huống B — Emergency change có nguy cơ dữ liệu

Một bản cập nhật schema khiến ứng dụng ghi lỗi. Nhóm kỹ thuật muốn rollback ngay, nhưng phiên bản cũ không tương thích với những bản ghi mới.

**Câu hỏi:** Ai cần tham gia quyết định và nên kiểm chứng gì trước thao tác?

**Gợi ý:** IC điều phối mục tiêu và nhịp ứng phó; technical lead, chủ dữ liệu và thẩm quyền change có liên quan đánh giá khả năng tương thích, điểm khôi phục, nguy cơ mất/trùng dữ liệu và các phương án suy giảm an toàn. SRE/DevOps chuẩn bị số đo, hướng hoàn tác và xác minh sau thực hiện; ITSM ghi quyết định và thông báo ảnh hưởng.

### Tình huống C — SLA hỗ trợ vẫn đạt, khách hàng vẫn mất dịch vụ

Tất cả ticket được phản hồi trong 15 phút theo SLA hỗ trợ. Tuy nhiên, lỗi checkout kéo dài 90 phút và người dùng không thanh toán được.

**Câu hỏi:** Vì sao không thể tuyên bố thành công chỉ nhờ SLA hỗ trợ?

**Gợi ý:** SLA phản hồi hỗ trợ đo một cam kết khác với chất lượng thực tế của hành trình thanh toán. Phải nhìn SLI/SLO, tác động kinh doanh, thời gian phục hồi và mức hỗ trợ hậu quả. Phản hồi nhanh là cần thiết nhưng **không thay thế khôi phục dịch vụ**.

### Tình huống D — Lỗi tái diễn nhưng postmortem không được theo dõi

Trong ba tháng, một lỗi queue tái diễn bốn lần. Sau mỗi lần on-call restart worker, dịch vụ hoạt động lại. Postmortem đều có câu “cần kiểm tra retry”, nhưng không có người sở hữu hoặc bài kiểm chứng.

**Câu hỏi:** Ba góc nhìn cần thay đổi thế nào?

**Gợi ý:** SRE cần đo tuổi queue, throughput và dấu hiệu tái diễn; DevOps/engineering cần sửa retry, kiểm thử và triển khai có kiểm soát; ITSM/problem management cần gộp các incident liên quan, giao action items có owner, hạn xử lý và tiêu chí chứng minh. Runbook có thể giữ workaround tạm nhưng không được coi là permanent fix.

### Tình huống E — Công ty nhỏ không có nhóm SRE riêng

Một nhóm 8 kỹ sư cùng phát triển và vận hành một sản phẩm SaaS, dùng GitOps, on-call luân phiên, SLO thanh toán và một công cụ ticket đơn giản.

**Câu hỏi:** Có thể áp dụng cả DevOps, SRE, ITSM không?

**Gợi ý:** Có. Không cần ba phòng ban mang ba tên. Họ có thể dùng nguyên tắc DevOps để cộng tác và tự động hóa, thực hành SRE để đo độ tin cậy và trực ứng phó, nguyên tắc ITSM để phân tuyến/hỗ trợ/thay đổi, cùng một cơ chế Incident Command khi sự cố nghiêm trọng.

## 18. Checklist thiết kế một cơ chế incident tích hợp

Trước khi coi quy trình quản lý sự cố đã sẵn sàng, hãy kiểm tra:

- [ ] **Dịch vụ trọng yếu** đã có chủ sở hữu, hành trình người dùng và nguồn thông tin liên hệ.
- [ ] **SLI/SLO có ý nghĩa** được đo đủ theo khu vực/nhóm người dùng cần bảo vệ.
- [ ] **Cảnh báo có hành động** và đường on-call/escalation thực sự hoạt động.
- [ ] **Tiêu chí SEV** dựa trên ảnh hưởng/rủi ro và có nguyên tắc điều chỉnh.
- [ ] **Incident Command** quy định ai điều phối, ai kỹ thuật, ai truyền thông, ai ghi timeline.
- [ ] **Service desk/support** biết phát hiện mẫu chung, liên kết ticket và cập nhật khách hàng.
- [ ] **Đường rollback/hotfix/emergency change** rõ thẩm quyền, rủi ro, ghi nhận và xác minh.
- [ ] **Khôi phục** được kiểm tra bằng trải nghiệm, SLI, dữ liệu, backlog và trạng thái phụ thuộc.
- [ ] **Hậu quả còn tồn** có người chịu trách nhiệm và thời hạn theo dõi.
- [ ] **Postmortem không đổ lỗi** tạo ra action items được kiểm chứng bằng thay đổi thực tế.
- [ ] **Runbook và diễn tập** kiểm tra cả đường kỹ thuật lẫn tuyến hỗ trợ và truyền thông.

Hãy ghi nhớ ba câu hỏi bổ trợ lẫn nhau:

> **DevOps:** Chúng ta thay đổi và cải thiện dịch vụ một cách nhanh, an toàn như thế nào?  
> **SRE:** Chúng ta biết dịch vụ đáng tin cậy đến đâu, và làm sao phục hồi theo bằng chứng?  
> **ITSM:** Chúng ta điều phối, hỗ trợ và quản trị vòng đời dịch vụ để người dùng nhận đúng giá trị như thế nào?

**Incident management** là nơi những câu hỏi ấy gặp nhau trong một tình huống cấp bách. Khi có nguồn thông tin chung, người điều phối rõ ràng, thay đổi có kiểm soát, tiêu chí khôi phục đo được và cơ chế học hỏi sau sự cố, đội ngũ có thể vừa phản ứng nhanh trước gián đoạn vừa xây dựng độ tin cậy lâu dài.
