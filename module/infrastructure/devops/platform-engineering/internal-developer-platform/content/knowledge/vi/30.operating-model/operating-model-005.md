# Quản lý yêu cầu đóng góp từ nhóm dùng nền tảng

Khi nhiều nhóm phát triển cùng sử dụng Internal Developer Platform (IDP), họ sẽ phát hiện nhu cầu mới, lỗi trong golden path, thiếu tính năng, tài liệu chưa rõ hoặc cơ hội cải thiện workflow. Nếu mỗi nhóm gửi yêu cầu qua một kênh khác nhau, platform team khó biết vấn đề nào lặp lại, yêu cầu nào có tác động lớn và ai chịu trách nhiệm xử lý. Nếu mọi yêu cầu đều được đưa thẳng vào backlog, backlog sẽ nhanh chóng trở thành danh sách mong muốn không có thứ tự và không phản ánh năng lực vận hành thực tế.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được xem như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Vì vậy, quản lý yêu cầu đóng góp cần có cách tiếp nhận thống nhất, phân loại rõ, đánh giá tác động, chọn hình thức tham gia phù hợp và phản hồi minh bạch cho nhóm gửi yêu cầu. Bài viết trình bày operating model từ lúc một nhóm nêu nhu cầu đến khi thay đổi được triển khai, đo lường và duy trì lâu dài.

## 1. Vì sao cần mô hình quản lý yêu cầu đóng góp?

Platform team thường nhận yêu cầu từ nhiều nguồn: developer portal, ticket, chat, incident review, roadmap workshop, office hours hoặc pull request trực tiếp. Những yêu cầu này có mức độ khẩn cấp và phạm vi rất khác nhau. Một lỗi khiến toàn bộ nhóm không thể deploy cần được xử lý khác với đề xuất thêm một tùy chọn template cho một use case hiếm.

Mô hình intake tốt giúp biến phản hồi rời rạc thành tín hiệu sản phẩm có thể hành động. Nó cũng giúp các nhóm tiêu thụ biết cách đóng góp mà không cần tự đoán quy trình nội bộ của platform team.

### 1.1. Các kết quả mà operating model cần tạo ra

- Nhóm dùng nền tảng biết gửi yêu cầu ở đâu và cần cung cấp thông tin gì.
- Platform team phân biệt được incident, defect, support question, feature request và contribution proposal.
- Yêu cầu được gắn owner, trạng thái, mức ưu tiên và next action.
- Quyết định ưu tiên dựa trên tác động tới nhiều nhóm, rủi ro và chi phí duy trì.
- Nhóm tiêu thụ có thể đóng góp tài liệu, template, plugin hoặc code theo guardrail rõ ràng.
- Thay đổi được review, kiểm thử, phát hành và có owner vận hành sau khi merge.
- Người gửi nhận được phản hồi ngay cả khi yêu cầu bị hoãn hoặc từ chối.

### 1.2. Đóng góp là một phần của sản phẩm nền tảng

IDP phục vụ nhiều team nhưng không có nghĩa platform team phải tự viết mọi capability. Các nhóm dùng nền tảng có thể hiểu rõ domain, framework hoặc workflow riêng và đóng góp giải pháp dùng chung. Platform team vẫn chịu trách nhiệm về product direction, architecture, security baseline, quality bar và lifecycle của capability được chấp nhận.

### 1.3. Không phải mọi yêu cầu đều là feature

Một báo cáo lỗi có thể là incident cần khôi phục ngay; câu hỏi cấu hình có thể cần tài liệu; một yêu cầu lặp lại có thể chỉ ra thiếu capability; một pull request có thể chưa giải quyết đúng vấn đề. Phân loại đúng ngay từ đầu giúp chọn quy trình và owner phù hợp.

## 2. Xác định phạm vi và nguyên tắc tiếp nhận

Trước khi mở intake, platform team cần công bố phạm vi dịch vụ mà mình sở hữu và những hệ thống do nhóm khác quản lý. Điều này giúp tránh việc một yêu cầu bị chuyển qua nhiều nhóm mà không ai nhận trách nhiệm.

### 2.1. Phạm vi thường thuộc platform team

- Developer portal, service catalog và self-service API.
- Golden paths, project templates và plugin runtime.
- Provisioning workflow, resource profiles và provider adapters.
- Identity integration, policy guardrails và platform-level secrets integration.
- Observability mặc định, deployment integration và platform documentation.
- Platform reliability, support model và developer experience.

### 2.2. Phạm vi cần phối hợp hoặc chuyển tuyến

- Business logic của ứng dụng do service team sở hữu.
- API behavior của cloud provider hoặc SaaS vendor.
- Security policy cấp tổ chức do security/compliance owner phê duyệt.
- Network, identity provider hoặc shared infrastructure do nhóm chuyên trách vận hành.
- Quyết định ngân sách, hợp đồng và procurement do finance/procurement owner quản lý.

Nếu yêu cầu nằm ngoài phạm vi, intake owner vẫn cần giúp người gửi xác định nhóm phù hợp hoặc cung cấp đường dẫn chuyển tuyến. Không đóng yêu cầu chỉ bằng câu “không thuộc platform”.

### 2.3. Nguyên tắc vận hành

1. **Một điểm vào dễ tìm:** mọi loại yêu cầu đều bắt đầu từ một portal hoặc queue được công bố.
2. **Phân loại theo bản chất:** incident, defect, support, feature và contribution có flow riêng.
3. **Minh bạch trạng thái:** người gửi biết ai đang xử lý, bước tiếp theo và khi nào có cập nhật.
4. **Ưu tiên theo tác động:** xem xét số nhóm bị ảnh hưởng, mức độ nghiêm trọng, rủi ro và effort.
5. **Owner rõ ràng:** mỗi yêu cầu có một người hoặc nhóm chịu trách nhiệm điều phối.
6. **Đóng vòng phản hồi:** người gửi nhận kết quả và lý do quyết định.
7. **Thiết kế cho bảo trì:** không nhận code hoặc capability nếu chưa có kế hoạch owner, support và lifecycle.

## 3. Phân loại yêu cầu trước khi đưa vào backlog

Taxonomy nhất quán giúp routing đúng và tạo dữ liệu để hiểu nhu cầu của developer.

| Loại yêu cầu | Mục đích | Ví dụ | Flow chính |
|---|---|---|---|
| Incident | Khôi phục dịch vụ hoặc capability đang gián đoạn | Không thể tạo service trên diện rộng | Incident management |
| Defect/bug | Sửa behavior sai so với contract | Template tạo sai quyền workload identity | Bug triage và fix |
| Support question | Giải đáp cách dùng hoặc cấu hình | Cách thêm dependency vào template | Support/documentation |
| Feature request | Đề xuất capability hoặc behavior mới | Thêm profile database read replica | Product discovery và prioritization |
| Improvement | Cải thiện usability, performance hoặc vận hành | Rút ngắn bước approval | Product backlog |
| Contribution proposal | Nhóm dùng nền tảng đề xuất tự thực hiện thay đổi | Đóng góp plugin hoặc template | Contribution workflow |
| Documentation change | Sửa hoặc bổ sung nội dung hướng dẫn | Thêm migration guide | Docs review |
| Security/compliance report | Báo rủi ro hoặc vi phạm chính sách | Token scope quá rộng | Security response |

### 3.1. Incident không đi qua hàng đợi feature thông thường

Nếu capability production bị gián đoạn, cần dùng incident channel và severity model. Sau khi khôi phục, có thể tạo follow-up improvement hoặc problem record để xử lý nguyên nhân gốc. Không để incident chờ trong backlog feature chỉ vì người gửi chọn sai loại.

### 3.2. Defect và feature request

Defect là behavior không đáp ứng contract đã công bố. Feature request đề xuất behavior mới hoặc thay đổi contract. Nếu chưa rõ, intake owner có thể hỏi thêm hoặc tạo một discovery task, nhưng cần giữ nguyên vấn đề mà người dùng báo cáo.

### 3.3. Contribution proposal không phải cam kết merge

Người gửi có thể đề xuất tự triển khai, nhưng platform team cần xác nhận phạm vi, architecture, security và maintenance owner trước khi đầu tư code. Một pull request đã mở không tạo nghĩa vụ phải merge.

## 4. Thiết kế kênh intake thống nhất

Một điểm vào thống nhất có thể là mục “Request a platform change” trong developer portal. Portal có thể tạo ticket trong hệ thống quản lý công việc và liên kết với service catalog, team owner hoặc operation liên quan.

### 4.1. Những kênh nên hỗ trợ

- Portal/form: kênh chính cho feature, improvement và contribution proposal.
- Incident/on-call: kênh khẩn cấp cho production impact.
- Support queue/office hours: câu hỏi và vấn đề cần hướng dẫn.
- Pull request: đóng góp code/docs theo repository và contribution guide.
- Roadmap review: thảo luận nhu cầu liên team và ưu tiên dài hạn.

Các kênh phụ cần trỏ về record chính. Một yêu cầu gửi trong chat chỉ được xem là đã intake khi có ticket hoặc issue ID và owner.

### 4.2. Biểu mẫu cần ngắn nhưng đủ thông tin

Form nên dùng câu hỏi có điều kiện theo loại yêu cầu. Không bắt developer điền các trường kỹ thuật không liên quan. Những trường nền tảng gồm:

- Tiêu đề và mô tả vấn đề.
- Loại yêu cầu và capability liên quan.
- Team/service/environment bị ảnh hưởng.
- Kết quả mong muốn và cách người dùng đang làm hiện tại.
- Số nhóm hoặc workflow bị ảnh hưởng, nếu biết.
- Mức độ ảnh hưởng và deadline có lý do.
- Workaround hiện tại.
- Log, screenshot, operation ID hoặc link tài liệu phù hợp.
- Người liên hệ và người chịu trách nhiệm phía consumer.
- Có sẵn sàng đóng góp code/docs/test hay không.

### 4.3. Hỏi về vấn đề trước khi hỏi giải pháp

Người gửi thường đề xuất một cách làm cụ thể, ví dụ “thêm field X vào API”. Intake nên hỏi thêm vấn đề nào đang xảy ra và outcome cần đạt. Có thể tồn tại giải pháp đơn giản hơn hoặc một capability đã có nhưng chưa được khám phá.

### 4.4. Không yêu cầu dữ liệu nhạy cảm trong form

Không yêu cầu paste token, password, private key, customer data hoặc toàn bộ production payload. Nếu cần điều tra, dùng kênh incident/security được kiểm soát và hướng dẫn redaction.

## 5. Thông tin cần có trong một contribution request

Một yêu cầu tốt mô tả được bối cảnh, người dùng bị ảnh hưởng, outcome và cách kiểm chứng. Mức chi tiết có thể tăng theo độ phức tạp của thay đổi.

### 5.1. Cấu trúc request

| Nhóm thông tin | Câu hỏi cần trả lời |
|---|---|
| Problem | Vấn đề cụ thể là gì? Hiện tượng quan sát được? |
| Context | Team, service, template, plugin hoặc environment nào liên quan? |
| Users | Ai gặp vấn đề? Một team hay nhiều team? |
| Impact | Công việc bị chậm, lỗi, tăng cost hoặc tăng risk ra sao? |
| Current workaround | Hiện đang giải quyết thế nào? Có tốn công hoặc tạo rủi ro gì? |
| Desired outcome | Khi hoàn tất, người dùng có thể làm gì tốt hơn? |
| Acceptance criteria | Bằng chứng nào cho biết yêu cầu đã được đáp ứng? |
| Constraints | Security, compliance, compatibility, deadline hoặc budget? |
| Contribution | Consumer có thể đóng góp code, test, docs hoặc domain expertise không? |
| Ownership | Ai sẽ phối hợp, thử nghiệm và hỗ trợ sau khi phát hành? |

### 5.2. Ví dụ request YAML

```yaml
apiVersion: platform.example.io/v1
kind: PlatformContributionRequest
metadata:
  requestId: PCR-1042
  submittedByTeam: team-commerce
  submittedAt: "2026-12-01T09:00:00Z"
spec:
  type: feature
  capability: database-provisioning
  title: "Hỗ trợ profile PostgreSQL có read replica"
  problem: >-
    Một số service đọc nhiều cần tách tải truy vấn đọc khỏi primary.
    Hiện nhóm phải tạo replica và cập nhật connection config thủ công.
  affectedServices:
    - orders-api
    - catalog-api
  desiredOutcome: >-
    Developer có thể chọn profile read-replica được hỗ trợ và nhận
    endpoint read-only cùng policy kết nối phù hợp.
  impact:
    teamsAffected: 3
    frequency: recurring
    risk: manual-configuration
  acceptanceCriteria:
    - "Read endpoint được đăng ký trong service catalog"
    - "Workload identity chỉ truy cập đúng endpoint và database"
    - "Backup, failover và cost impact được mô tả"
  contribution:
    code: true
    tests: true
    documentation: true
  consumerOwner: team-commerce-platform
```

Ví dụ minh họa cấu trúc request, không phải schema bắt buộc. Không đưa secret hoặc production payload vào record.

### 5.3. Acceptance criteria phải kiểm chứng được

“Dễ dùng hơn” là mục tiêu tốt nhưng chưa đủ để xác nhận hoàn tất. Có thể chuyển thành tiêu chí: profile xuất hiện trong catalog, estimate hiển thị cost, quota được kiểm tra, resource được tạo trong sandbox, endpoint được ghi vào catalog và workload identity kết nối thành công.

## 6. Triage và xác nhận yêu cầu

Triage là bước xác định yêu cầu thuộc loại nào, có đủ thông tin không, ai cần tham gia và bước tiếp theo là gì. Triage không nhất thiết quyết định ngay yêu cầu có được triển khai hay không.

### 6.1. Quy trình triage

1. Xác nhận đã nhận request và tạo ID.
2. Kiểm tra trùng với issue, incident hoặc capability đã có.
3. Phân loại request type và mức độ ảnh hưởng.
4. Xác định capability owner và consumer owner.
5. Làm rõ problem statement, desired outcome và acceptance criteria.
6. Kiểm tra security/compliance/cost dependency nếu có.
7. Chọn flow: incident, support, bug, discovery, contribution hoặc reject/redirect.
8. Gửi trạng thái, owner và next update cho người gửi.

### 6.2. Triage cadence

Có thể tổ chức:

- Intake review hằng ngày cho incident, blocker và request mới.
- Weekly triage cho feature, improvement và contribution.
- Monthly/quarterly planning để xem nhu cầu liên team và capacity.

Cadence cần phù hợp volume. Request critical không chờ buổi review định kỳ.

### 6.3. Duplicate và related requests

Nếu nhiều team yêu cầu cùng một capability, liên kết chúng vào một parent initiative hoặc problem record. Giữ lại các requester/cohort liên quan để đo độ phổ biến và thông báo khi có tiến triển. Không đóng duplicate mà mất dấu nhu cầu của nhóm gửi.

### 6.4. Thiếu thông tin

Yêu cầu bổ sung thông tin cụ thể, nêu lý do và trạng thái `needs_information`. Không để request ở trạng thái pending không có owner hoặc thời hạn phản hồi.

### 6.5. Chuyển tuyến

Nếu vấn đề thuộc cloud provider, network, identity hoặc security team, tạo handoff có context và giữ một coordinator cho đến khi nhóm nhận xác nhận. Người gửi không nên phải kể lại toàn bộ câu chuyện từ đầu.

## 7. Vòng đời và trạng thái request

Một state model rõ giúp người gửi hiểu yêu cầu đang ở đâu và platform team có thể đo lead time.

### 7.1. Trạng thái tham khảo

| Trạng thái | Ý nghĩa |
|---|---|
| `submitted` | Request đã được gửi và có ID |
| `triage` | Đang phân loại, xác định owner và scope |
| `needs_information` | Chờ người gửi bổ sung thông tin |
| `discovery` | Đang xác minh vấn đề, user need và lựa chọn giải pháp |
| `accepted` | Đã được đưa vào phạm vi công việc có owner |
| `planned` | Đã có vị trí dự kiến trong roadmap/backlog |
| `in_progress` | Đang thiết kế hoặc triển khai |
| `review` | Đang qua design, security, code hoặc acceptance review |
| `released` | Capability đã phát hành theo phạm vi công bố |
| `monitoring` | Đang theo dõi adoption, lỗi và phản hồi sau release |
| `completed` | Tiêu chí hoàn tất và follow-up đã đạt |
| `declined` | Không thực hiện, có lý do và hướng thay thế nếu có |
| `withdrawn` | Người gửi rút yêu cầu |
| `deferred` | Hoãn đến điều kiện hoặc thời điểm xem xét sau |

### 7.2. Trạng thái không phải cam kết lịch phát hành

`accepted` nghĩa là yêu cầu được chấp nhận để xử lý hoặc discovery theo phạm vi đã nêu. Nó không mặc nhiên có nghĩa đã được xếp lịch release. `planned` có thể chỉ là cửa sổ dự kiến và cần được cập nhật nếu roadmap thay đổi.

### 7.3. Mỗi trạng thái cần có owner và next action

Ví dụ `needs_information` phải nêu câu hỏi cần trả lời; `review` phải nêu nhóm reviewer; `deferred` phải có trigger hoặc thời điểm xem xét lại. Không dùng trạng thái như nhãn trang trí.

### 7.4. Audit trail

Lưu người thay đổi trạng thái, timestamp, lý do, quyết định và liên kết tài liệu. Với yêu cầu security hoặc policy, cần lưu review evidence theo retention policy.

## 8. Đánh giá tác động và ưu tiên

Không thể triển khai mọi yêu cầu. Ưu tiên cần phản ánh tác động lên developer, độ rộng ảnh hưởng, rủi ro, chiến lược nền tảng và effort duy trì.

### 8.1. Các tiêu chí đánh giá

- **Reach:** số team, service hoặc journey bị ảnh hưởng.
- **Frequency:** vấn đề xảy ra thường xuyên hay chỉ một lần.
- **Severity:** mức độ chặn công việc, ảnh hưởng production hoặc security.
- **Developer impact:** thời gian, thao tác thủ công, context switching và frustration.
- **Strategic fit:** có hỗ trợ golden path, platform capability hoặc mục tiêu roadmap không.
- **Risk reduction:** giảm misconfiguration, security exposure hoặc operational toil.
- **Cost impact:** chi phí xây dựng, vận hành và resource usage.
- **Effort/complexity:** engineering effort, dependency và migration burden.
- **Maintenance ownership:** ai sẽ hỗ trợ và cập nhật sau release.
- **Evidence confidence:** dữ liệu đủ mạnh hay mới là giả thuyết từ một request.

### 8.2. Ma trận impact/effort

| | Effort thấp | Effort cao |
|---|---|---|
| Impact cao | Ưu tiên xử lý sớm nếu dependency sẵn sàng | Discovery/roadmap initiative, chia nhỏ milestone |
| Impact thấp | Có thể đưa vào maintenance batch | Hoãn, từ chối hoặc tìm phương án đơn giản hơn |

Ma trận giúp thảo luận nhưng không thay thế security/compliance gate hoặc incident severity.

### 8.3. Dùng scoring có trách nhiệm

Có thể dùng RICE (Reach, Impact, Confidence, Effort) hoặc WSJF như công cụ hỗ trợ so sánh. Điểm số không phải quyết định tự động. Một yêu cầu ít người dùng nhưng xử lý lỗ hổng nghiêm trọng có thể cần ưu tiên cao hơn một feature có reach lớn.

Ví dụ scorecard đơn giản:

| Tiêu chí | Điểm 1–5 | Ghi chú |
|---|---:|---|
| Reach | 4 | Nhiều service trong một domain dùng |
| Impact | 4 | Giảm thao tác cấu hình thủ công |
| Risk reduction | 3 | Giảm sai cấu hình endpoint |
| Strategic fit | 4 | Phù hợp roadmap database self-service |
| Confidence | 3 | Có usage data và một số phỏng vấn |
| Effort | 3 | Cần provider adapter và catalog changes |

Điểm minh họa cần đi kèm rationale. Không cộng các tiêu chí tùy tiện thành một con số duy nhất nếu trọng số chưa được thống nhất.

### 8.4. Phân biệt urgency và priority

Urgency nói về thời điểm cần hành động; priority phản ánh giá trị tương đối so với công việc khác. Một request có deadline do team tự đặt không tự động trở thành P0. Cần xác minh dependency, business event và impact nếu trễ.

### 8.5. Chọn từ chối cũng là quyết định sản phẩm

Có thể decline nếu yêu cầu chỉ phục vụ một use case rất riêng, làm tăng complexity không tương xứng, vi phạm guardrail hoặc đã có cách giải quyết phù hợp. Cần giải thích rationale và đưa lựa chọn thay thế hoặc điều kiện để xem xét lại.

## 9. Quản lý capacity và cam kết roadmap

Ưu tiên không có ý nghĩa nếu không liên kết với năng lực thực hiện. Platform team cần cân bằng feature work, reliability, security, support và maintenance.

### 9.1. Phân bổ capacity

Một mô hình minh họa:

| Work type | Phần capacity tham khảo |
|---|---:|
| Reliability, security và maintenance | 30% |
| Roadmap capability | 40% |
| Consumer contributions và enablement | 20% |
| Unplanned support/incident buffer | 10% |

Tỷ lệ thực tế tùy maturity và incident load. Đây không phải quota cố định cho mọi tổ chức. Nếu incident tăng, capacity roadmap cần được điều chỉnh công khai.

### 9.2. Không cam kết ngày release quá sớm

Trong discovery, chưa biết đủ dependency và effort. Có thể cam kết ngày phản hồi hoặc thời điểm quyết định tiếp theo trước khi cam kết ngày phát hành. Khi đã có scope, owner và dependency rõ hơn mới đưa vào roadmap.

### 9.3. Roadmap theo outcome

Nhóm yêu cầu liên quan có thể được gom thành initiative, ví dụ “giảm thời gian tạo database” thay vì tạo một ticket riêng cho mỗi option. Roadmap nên mô tả outcome, cohort, metric và milestone.

### 9.4. WIP limits

Giới hạn số initiative đang triển khai giúp giảm context switching và tăng khả năng hoàn tất. Khi vượt WIP limit, team cần hoàn tất hoặc dừng một việc trước khi nhận thêm công việc mới, trừ incident có ưu tiên cao.

### 9.5. Review backlog định kỳ

Đóng hoặc gộp request trùng, cập nhật nhu cầu đã thay đổi, xem lại dependency và xác minh owner. Backlog không nên giữ yêu cầu vô thời hạn chỉ vì chưa ai đưa ra quyết định.

## 10. Các mô hình đóng góp từ nhóm tiêu thụ

Không phải mọi team đều cần hoặc có thể đóng góp code. Operating model nên cung cấp nhiều mức tham gia.

| Mức đóng góp | Việc consumer có thể làm | Vai trò platform team |
|---|---|---|
| Feedback | Mô tả vấn đề, nhu cầu và tác động | Triage, discovery, quyết định roadmap |
| Documentation | Sửa hướng dẫn, ví dụ, FAQ | Review tính chính xác và ownership |
| Test contribution | Thêm test case, fixture, contract test | Duy trì test architecture và quality gate |
| Template contribution | Đề xuất hoặc sửa template/profile | Review security, compatibility và support |
| Plugin/adapter contribution | Bổ sung integration hoặc capability | Review API contract, runtime, permission và lifecycle |
| Core code contribution | Sửa IDP API, workflow hoặc controller | Kiểm soát architecture, compatibility và release |
| Domain ownership | Duy trì capability thuộc domain chuyên biệt | Công bố support boundary và governance |

### 10.1. Contribution tiers

Có thể chia thành:

- **Tier 1 — Feedback:** không cần quyền repository; tập trung vào problem statement và evidence.
- **Tier 2 — Docs/tests:** thay đổi có blast radius thấp, có review và preview rõ.
- **Tier 3 — Template/plugin:** cần contract, security review, compatibility và owner.
- **Tier 4 — Core platform:** cần design review, migration plan, rollout/rollback và platform owner approval.

Tier giúp xác định guardrail, không dùng để đánh giá mức độ quan trọng của người đóng góp.

### 10.2. Consumer contribution không chuyển toàn bộ trách nhiệm sang platform team

Nếu team đóng góp một plugin nhưng không thể duy trì nó, hai bên cần thống nhất owner sau release. Có thể platform team nhận ownership, consumer team giữ domain support, hoặc plugin được công bố best-effort. Không merge khi trách nhiệm vận hành chưa rõ.

## 11. Quy trình đề xuất và review thay đổi

Thay đổi lớn nên có design proposal trước khi code. Mục tiêu là phát hiện incompatibility, security issue và maintenance cost sớm.

### 11.1. Khi nào cần RFC/design review?

- Thay đổi public API hoặc resource schema.
- Thay đổi workflow/state machine hoặc plugin contract.
- Thêm provider, permission scope hoặc external dependency.
- Thay đổi default security/cost policy.
- Tạo capability được nhiều team dùng.
- Breaking change hoặc migration/deprecation.
- Thay đổi có ảnh hưởng đến reliability hoặc data ownership.

Thay đổi docs nhỏ hoặc test fixture thường không cần RFC đầy đủ.

### 11.2. Nội dung design proposal

- Problem statement và affected personas.
- Current behavior và desired outcome.
- Proposed design và alternatives.
- API/data model/contract changes.
- Security, identity, privacy và threat considerations.
- Cost/capacity impact.
- Reliability, failure mode và observability.
- Compatibility, migration và rollback.
- Ownership, support và lifecycle.
- Test strategy và acceptance criteria.

### 11.3. Reviewers cần đúng chuyên môn

Không phải mọi thay đổi đều cần tất cả reviewer. Chọn platform architecture owner, capability owner, security, SRE, finance hoặc target-system owner theo tác động. Reviewer cần có thời hạn phản hồi và cơ chế escalation nếu review bị chặn.

### 11.4. Quyết định phải được ghi lại

Ghi decision, rationale, reviewer và điều kiện còn mở. Nếu có ý kiến không đồng thuận, lưu trade-off thay vì chỉ giữ trạng thái “approved”.

## 12. Guardrails chất lượng cho contribution

Contribution cần đáp ứng cùng quality bar như code do platform team viết. Quy trình review nên tương xứng với blast radius và capability tier.

### 12.1. Code và test

- Lint, unit/component và contract tests phù hợp.
- Integration/E2E test cho các boundary quan trọng.
- Test negative path, retry, timeout và idempotency khi có side effect.
- Không giảm coverage hoặc vô hiệu hóa guardrail để làm CI pass.
- Test có thể chạy lại và không phụ thuộc thứ tự.

### 12.2. API và compatibility

- Contract có schema và version.
- Backward compatibility được đánh giá.
- Breaking change có migration/deprecation plan.
- Error semantics, timeout, retry và idempotency rõ.
- Feature flag hoặc staged rollout nếu blast radius lớn.

### 12.3. Security và compliance

- Least privilege và workload identity.
- Secret handling đúng policy, không ghi plaintext vào logs/config.
- Input validation và authorization phía server.
- Dependency/artifact scanning, SBOM/provenance/signature theo yêu cầu.
- Data classification, retention và privacy được xem xét.
- Threat model cho capability có quyền tạo/sửa/xóa resource.

### 12.4. Documentation và operability

- README/usage guide và example được cập nhật.
- Runbook, dashboard, alert và support route nếu cần.
- Owner, lifecycle state và compatibility matrix được khai báo.
- Metrics đo adoption, success/failure và operational impact.
- Limitations và unsupported scenarios được nêu rõ.

### 12.5. Definition of Done

Một contribution chỉ hoàn tất khi code được review/merge, test đạt, tài liệu và metadata cập nhật, owner xác nhận, release được công bố và có cách theo dõi sau phát hành. “Merged” không đồng nghĩa “available to consumers” hoặc “supported”.

## 13. Phối hợp và hỗ trợ contributor

Contributor thường không quen codebase hoặc quy trình platform. Hướng dẫn tốt giảm vòng review và giúp nhiều team có thể tham gia an toàn.

### 13.1. Contribution guide

Guide nên giải thích:

- Repository nào nhận loại thay đổi nào.
- Cách tạo issue/proposal và chọn owner.
- Local setup và cách chạy test.
- Code style, branching và pull request template.
- Review policy và expected response time.
- Security disclosure và cách xử lý dữ liệu nhạy cảm.
- Release, changelog và compatibility rules.
- Cách nhận hỗ trợ và escalation.

### 13.2. Office hours và pairing

Platform team có thể tổ chức office hours, design clinic hoặc pairing session cho thay đổi khó. Đây là cách giảm rào cản cho consumer team nhưng cần ghi lại quyết định vào issue/RFC để tránh kiến thức chỉ tồn tại trong cuộc trò chuyện.

### 13.3. Review feedback có thể hành động

Reviewer nên phân biệt blocker, suggestion và optional improvement. Comment cần chỉ rõ contract/rule bị vi phạm và cách sửa hoặc tài liệu tham khảo. Tránh review theo sở thích cá nhân khi không ảnh hưởng maintainability.

### 13.4. Acknowledge contribution

Ghi nhận contributor trong changelog hoặc release note theo chính sách tổ chức. Quan trọng hơn, thông báo khi thay đổi được phát hành và giải thích nó tác động đến workflow nào.

## 14. Quy trình phát hành và chuyển giao ownership

Sau khi contribution được chấp nhận, cần đưa nó vào release process thống nhất. Một capability mới phải có trạng thái rõ trong catalog và support model.

### 14.1. Trước release

- Xác nhận acceptance criteria.
- Chạy test và security gates.
- Kiểm tra compatibility và migration.
- Cập nhật docs, examples và release notes.
- Xác định rollout cohort và feature flag.
- Chuẩn bị dashboard, alert và runbook.
- Xác nhận owner/support team và escalation.

### 14.2. Rollout

Có thể phát hành cho internal users, preview consumers, một cohort production nhỏ rồi mở rộng. Theo dõi adoption, error rate, latency, cost và support tickets. Dừng rollout khi guardrail vi phạm.

### 14.3. Ownership sau merge

Record capability cần ghi:

- Product/technical owner.
- Consumer support contact.
- Supported versions và dependencies.
- SLO hoặc operating target nếu áp dụng.
- Security contact và permission scope.
- Runbook, dashboard và lifecycle dates.

### 14.4. Maintenance budget

Mỗi capability thêm vào đều tạo chi phí bảo trì: dependency update, security patch, compatibility, support và documentation. Roadmap cần tính chi phí vòng đời, không chỉ effort ban đầu.

### 14.5. Khi contributor không còn duy trì

Nếu consumer team đổi ưu tiên hoặc giải thể, cần chuyển ownership, giảm support tier, tìm maintainer mới hoặc deprecate capability. Không để thành phần không owner tiếp tục được dùng như thể được hỗ trợ đầy đủ.

## 15. Giao tiếp trạng thái và kỳ vọng

Minh bạch không chỉ là cập nhật trạng thái ticket. Người gửi cần biết điều gì sẽ xảy ra tiếp theo và khi nào nên quay lại.

### 15.1. Service expectation

Platform team có thể công bố mục tiêu phản hồi tham khảo theo loại yêu cầu:

| Loại | Mục tiêu phản hồi ban đầu tham khảo | Ghi chú |
|---|---|---|
| Critical incident | Theo incident on-call policy | Không dùng intake SLA thông thường |
| High-impact defect | 1 ngày làm việc | Triage và xác định workaround/owner |
| Standard support | 2 ngày làm việc | Phản hồi hướng dẫn hoặc yêu cầu thêm thông tin |
| Feature/contribution request | 5 ngày làm việc | Xác nhận scope và next step, chưa phải cam kết delivery |
| Docs contribution | 3 ngày làm việc | Triage/review sơ bộ |

Các thời hạn chỉ minh họa; cần điều chỉnh theo quy mô và support capacity. Phải phân biệt first response với resolution/delivery.

### 15.2. Nội dung cập nhật

Mỗi cập nhật nên nêu:

- Trạng thái hiện tại.
- Owner hoặc nhóm đang xử lý.
- Điều đã biết và điều còn chưa rõ.
- Việc tiếp theo và người cần hành động.
- Thời điểm cập nhật kế tiếp.
- Liên kết RFC, PR, release hoặc workaround nếu có.

### 15.3. Khi hoãn hoặc từ chối

Nêu lý do cụ thể: impact thấp hơn ưu tiên khác, thiếu owner, rủi ro không chấp nhận được, capability đã có, effort duy trì quá lớn hoặc dependency chưa sẵn sàng. Đưa ra lựa chọn khác nếu có.

### 15.4. Khi roadmap thay đổi

Thông báo sớm nếu scope hoặc thời gian dự kiến thay đổi. Không để request ở trạng thái `planned` nhiều tháng mà không có cập nhật.

## 16. Đo lường hiệu quả của intake và contribution model

Metrics giúp phát hiện backlog tắc nghẽn, nhu cầu lặp lại và chất lượng phối hợp. Không nên chỉ tối ưu số lượng request đóng.

| Mục tiêu | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Accessibility | Số team gửi request, tỷ lệ request đủ thông tin | Đánh giá khả năng tiếp cận intake |
| Responsiveness | Time to first response, time to triage | Đánh giá tốc độ tiếp nhận |
| Flow efficiency | Lead time theo trạng thái, WIP age | Tìm nơi yêu cầu bị chờ |
| Decision quality | Accepted/declined/deferred mix và lý do | Hiểu nhu cầu và lựa chọn sản phẩm |
| Consumer impact | Số team/service hưởng lợi, workflow cải thiện | Đánh giá phạm vi tác động |
| Contribution health | Số consumer contributors, PR cycle time, review rounds | Đánh giá khả năng tham gia |
| Quality | Post-release defect, rollback, incident | Đánh giá chất lượng thay đổi |
| Sustainability | Capability không owner, maintenance backlog, stale dependency | Đánh giá khả năng duy trì |
| Feedback loop | Tỷ lệ request có update/decision và satisfaction | Đánh giá minh bạch và niềm tin |

### 16.1. Đo lead time theo trạng thái

Tách thời gian chờ triage, discovery, approval, implementation, review và release. Tổng lead time cho biết trải nghiệm; breakdown chỉ ra phần có thể cải thiện. Không loại bỏ thời gian chờ requester hoặc reviewer mà không nêu rõ.

### 16.2. Đo demand signal

Theo dõi yêu cầu trùng, số team đề cập cùng một vấn đề, loại capability được yêu cầu và các workaround phổ biến. Một yêu cầu đơn lẻ có thể đại diện cho một use case chiến lược; tần suất không phải tiêu chí duy nhất.

### 16.3. Đo contributor experience

Hỏi contributor về độ rõ của guide, tốc độ review, khả năng chạy test, chất lượng feedback và mức độ hiểu ownership sau merge. Nếu contribution quá khó, platform team có thể cải thiện SDK, template repository hoặc preview environment.

### 16.4. Tránh gaming metrics

Không đặt mục tiêu “đóng 90% request” mà không phân biệt chất lượng. Điều đó có thể khiến team decline nhanh hoặc đóng ticket khi chưa giải quyết vấn đề. Kết hợp flow metrics với consumer outcome, post-release quality và feedback.

## 17. Ví dụ end-to-end: consumer team đóng góp plugin database

Giả sử ba nhóm phát triển muốn có plugin PostgreSQL hỗ trợ read replica. Họ hiện tự tạo replica và cập nhật connection string thủ công, dẫn đến cấu hình không đồng nhất.

### 17.1. Intake và discovery

Một team gửi contribution request với service IDs, workflow hiện tại, tác động và desired outcome. Intake owner liên kết hai yêu cầu tương tự từ các team khác. Platform team xác nhận đây là nhu cầu dùng chung và tạo discovery item.

### 17.2. Đánh giá

Nhóm đánh giá reach, risk reduction, cost, provider API support, policy và maintenance. Security reviewer xem xét workload identity và quyền read-only. SRE xem xét failover, monitoring và operational burden. Capability owner xác định có thể đưa vào roadmap.

### 17.3. Thống nhất contribution model

Consumer team đề xuất implementation adapter và contract tests. Platform team sở hữu plugin runtime, API contract và release; consumer team đóng góp code và duy trì provider-specific test fixtures trong thời gian đã thỏa thuận.

### 17.4. RFC và triển khai

RFC mô tả profile, endpoint read-only, resource mapping, quota/cost impact, failure mode và migration. Sau design review, contributor mở PR. CI chạy unit, contract, sandbox integration và security checks.

### 17.5. Release và đo lường

Plugin được phát hành preview cho ba team. Platform team theo dõi provisioning success, read endpoint usage, configuration drift, support tickets và actual cost. Developer được hỏi về độ rõ của profile và mức độ dễ sử dụng.

### 17.6. Hoàn tất và ownership

Sau khi acceptance criteria đạt, plugin chuyển sang supported theo support contract đã công bố. Catalog ghi owner, compatibility, runbook và lifecycle. Consumer teams nhận thông báo và migration guide. Nếu plugin không có maintainer sau này, operating model có đường chuyển ownership hoặc deprecate.

## 18. Những sai lầm thường gặp

- **Nhận yêu cầu qua nhiều kênh nhưng không có record chính:** mất ngữ cảnh và khó đo lead time. Tạo một intake record và liên kết các kênh phụ.
- **Đưa mọi thứ vào feature backlog:** incident và support bị xử lý chậm. Phân loại trước khi ưu tiên.
- **Hỏi giải pháp mà không hiểu vấn đề:** xây capability chỉ phục vụ một cách làm. Thu thập problem statement và desired outcome.
- **Để request không có owner:** người gửi không biết liên hệ ai. Gán intake owner và capability owner.
- **Xem accepted là đã lên lịch:** tạo kỳ vọng release sai. Phân biệt accepted, planned và committed.
- **Ưu tiên theo người gửi lớn tiếng nhất:** bỏ qua tác động toàn nền tảng. Dùng evidence, reach, risk và strategy.
- **Dùng scoring như quyết định tự động:** điểm số che các constraint quan trọng. Giữ rationale và human review.
- **Nhận PR trước khi thống nhất design:** tăng rework và tranh luận muộn. Dùng RFC cho thay đổi có blast radius.
- **Merge code không có maintainer:** tạo capability không được hỗ trợ. Yêu cầu ownership trước release.
- **Chỉ review code:** bỏ sót security, docs, operability và migration. Dùng definition of done đầy đủ.
- **Không hỗ trợ contributor:** chỉ platform team mới có thể thay đổi. Cung cấp guide, test harness và office hours.
- **Không phản hồi khi decline/defer:** làm giảm niềm tin. Giải thích lý do và next option.
- **Đo số ticket đóng:** khuyến khích đóng nhanh hơn giải quyết tốt. Đo outcome và quality sau release.
- **Không review capability sau phát hành:** dependency stale và support burden tích tụ. Có periodic lifecycle review.

## 19. Checklist quản lý yêu cầu đóng góp từ nhóm dùng nền tảng

Trước khi vận hành intake model, hãy xác nhận:

- [ ] Phạm vi ownership của IDP và các nhóm dependency được công bố.
- [ ] Có một điểm vào chính và liên kết từ các kênh phụ.
- [ ] Taxonomy phân biệt incident, defect, support, feature, improvement, contribution và security report.
- [ ] Form thu thập problem, context, affected users, impact, workaround và desired outcome.
- [ ] Không yêu cầu secret hoặc dữ liệu nhạy cảm trong intake.
- [ ] Request có ID, requester, consumer owner và intake owner.
- [ ] Duplicate/related requests được liên kết mà không mất dấu requester.
- [ ] Triage có cadence và đường xử lý khẩn cấp riêng.
- [ ] State model có owner, next action và audit trail.
- [ ] Acceptance criteria có thể kiểm chứng.
- [ ] Prioritization xem reach, frequency, impact, risk, strategic fit, effort và maintenance.
- [ ] Urgency được phân biệt với priority.
- [ ] Backlog và WIP được review định kỳ; request stale được xử lý.
- [ ] Roadmap cam kết outcome và cập nhật khi thay đổi.
- [ ] Có nhiều contribution tiers cho feedback, docs, tests, template, plugin và core.
- [ ] RFC/design review được yêu cầu tương xứng với blast radius.
- [ ] Quality gates gồm tests, compatibility, security, docs và operability.
- [ ] Contribution có owner/support model trước khi phát hành.
- [ ] Rollout có cohort, monitoring, rollback và feedback path.
- [ ] Consumer được thông báo về trạng thái, quyết định và release.
- [ ] Metrics đo responsiveness, flow, consumer impact, quality và sustainability.
- [ ] Contributor feedback được dùng để cải thiện guide, SDK và review process.

Quản lý yêu cầu đóng góp từ nhóm dùng nền tảng giúp IDP phát triển theo nhu cầu thực tế mà vẫn giữ được định hướng sản phẩm và trách nhiệm vận hành. Một intake thống nhất, taxonomy rõ, triage có owner, ưu tiên dựa trên impact và nhiều mức đóng góp giúp các team tham gia hiệu quả. Khi design review, quality gates, ownership, release communication và lifecycle được nối thành một quy trình liên tục, đóng góp từ consumer có thể mở rộng năng lực nền tảng mà không tạo thêm capability thiếu người duy trì hoặc làm suy yếu độ tin cậy chung.
