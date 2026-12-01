# Hợp tác với nhóm dùng thử để xây phiên bản nền tảng tối thiểu

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) được thiết kế như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi bắt đầu xây dựng nền tảng, đội ngũ thường có nhiều ý tưởng về portal, service catalog, template, self-service API, workflow, policy và tích hợp. Tuy nhiên, triển khai đồng loạt tất cả các năng lực trước khi hiểu rõ cách developer làm việc có thể tạo ra một nền tảng lớn nhưng ít được sử dụng.

Hợp tác với nhóm dùng thử (pilot team) giúp platform team kiểm chứng vấn đề, hành trình và giả định bằng công việc thực tế. Nhóm dùng thử cùng xác định nhu cầu, chọn một số use case có giá trị, thử phiên bản nền tảng tối thiểu và phản hồi dựa trên trải nghiệm. Mục tiêu là xây dựng Minimum Viable Platform (MVP) đủ để giải quyết một vấn đề cụ thể từ đầu đến cuối, đo được kết quả và tạo nền tảng cho những vòng cải tiến tiếp theo.

Một MVP của IDP không phải là một portal có vài trang hoặc một tập hợp công cụ được cài đặt. Nó phải giúp một nhóm developer hoàn thành một hành trình có ý nghĩa, ví dụ tạo service mới từ template, tạo repository, thiết lập pipeline, cấp môi trường development và triển khai bản đầu tiên theo golden path. Phạm vi cần nhỏ đủ để học nhanh, nhưng đủ hoàn chỉnh để kiểm chứng giá trị và những trách nhiệm vận hành liên quan.

## 1. Vì sao cần pilot team trước khi mở rộng IDP?

Một IDP phục vụ nhiều team có nhu cầu và mức trưởng thành khác nhau. Nhóm backend có thể cần tạo API và database; nhóm data cần pipeline xử lý dữ liệu; nhóm frontend cần preview environment; nhóm platform nội bộ có thể cần workflow quản lý hạ tầng. Nếu thiết kế dựa trên giả định của một vài kỹ sư nền tảng, sản phẩm có thể giải quyết sai vấn đề hoặc tạo thêm bước cho developer.

Pilot giúp:

- Xác minh vấn đề thực tế trước khi đầu tư lớn.
- Quan sát hành trình hiện tại và điểm gây chậm trễ.
- Kiểm tra khả năng sử dụng của template, portal và workflow.
- Tìm dependency, quyền truy cập và policy còn thiếu.
- Đo thời gian và công sức để hoàn thành công việc.
- Kiểm chứng operating model và support boundary.
- Thu thập phản hồi có ngữ cảnh thay vì ý kiến chung chung.
- Tạo một nhóm developer đầu tiên có kinh nghiệm sử dụng và chia sẻ thực tế.
- Giảm rủi ro rollout rộng một capability chưa ổn định.

Pilot không nhằm chứng minh ý tưởng của platform team luôn đúng. Nó tạo điều kiện để giả định được kiểm tra và thay đổi trước khi nhiều nhóm phụ thuộc vào nền tảng.

## 2. Chọn đúng nhóm dùng thử

Nhóm pilot nên đại diện cho một nhu cầu có thật và có khả năng tham gia tích cực. Không nhất thiết chọn team lớn nhất hoặc team có nhiều kỹ sư nhất. Một nhóm phù hợp thường có use case rõ, owner sẵn sàng phối hợp và có thể dành thời gian thử nghiệm.

Các tiêu chí lựa chọn:

- Có nhu cầu lặp lại mà IDP dự kiến giải quyết.
- Có một service hoặc dự án đủ phù hợp để thử hành trình.
- Có technical owner và developer trực tiếp tham gia.
- Có khả năng cung cấp baseline về quy trình hiện tại.
- Có thể thử trên môi trường an toàn, không ảnh hưởng production.
- Có dependency đủ đại diện nhưng không quá phức tạp cho vòng đầu.
- Sẵn sàng phản hồi, ghi lại trở ngại và tham gia review.
- Có khả năng phối hợp với security, infrastructure hoặc service owner khi cần.

Nên tránh chọn một nhóm chỉ vì họ thân thiết với platform team nếu workload của họ không đại diện cho nhóm người dùng mục tiêu. Cũng không nên bắt đầu với một use case có quá nhiều ngoại lệ, tích hợp độc quyền hoặc yêu cầu tuân thủ đặc biệt nếu mục tiêu của MVP là xác minh golden path cơ bản.

## 3. Xác định pilot cohort và quy mô thử nghiệm

Pilot cohort là tập hợp người và service tham gia thử nghiệm. Quy mô cần đủ để phát hiện vấn đề sử dụng nhưng vẫn đủ nhỏ để platform team hỗ trợ và phản hồi nhanh.

Một cohort ban đầu có thể gồm:

- Một team ứng dụng với 3–8 developer.
- Một technical lead hoặc service owner.
- Một đại diện platform team làm đầu mối.
- Đại diện infrastructure/security theo nhu cầu tích hợp.
- Một người ghi nhận feedback và kết quả thử nghiệm.

Các con số chỉ mang tính gợi ý. Với capability đơn giản, một nhóm nhỏ có thể đủ; với workflow có nhiều vai trò phê duyệt, cần thêm stakeholder liên quan. Không nên mời quá nhiều team trước khi support process và telemetry sẵn sàng.

Có thể chia pilot thành các vòng:

1. Design partner: tham gia discovery và thiết kế.
2. Early pilot: sử dụng MVP với một use case thực tế.
3. Extended pilot: thêm service hoặc team để kiểm tra khả năng lặp lại.
4. Limited availability: mở cho nhóm người dùng rộng hơn với support rõ.
5. General availability: công bố capability theo tiêu chí production.

## 4. Bắt đầu bằng discovery và quan sát công việc hiện tại

Trước khi xây MVP, platform team cần hiểu developer đang hoàn thành công việc bằng cách nào. Discovery nên tập trung vào hành vi thực tế, không chỉ hỏi người dùng muốn tính năng nào.

Các câu hỏi hữu ích:

- Khi tạo service mới, developer bắt đầu từ đâu?
- Ai tạo repository, pipeline, secret và environment?
- Những bước nào cần ticket hoặc approval thủ công?
- Thời gian chờ thường nằm ở đâu?
- Developer phải sao chép cấu hình từ dự án khác không?
- Có lỗi hoặc sai lệch nào lặp lại giữa các service?
- Làm sao developer biết request đã hoàn tất?
- Khi workflow thất bại, họ liên hệ ai?
- Những policy nào thường bị phát hiện muộn?
- Bước nào cần kiến thức chuyên môn mà developer khó tự tiếp cận?

Nên theo dõi một developer thực hiện tác vụ hiện tại, xem ticket, pipeline history và tài liệu liên quan nếu được phép. Ghi nhận thời gian thao tác, thời gian chờ, số lần handoff, thông tin phải nhập lại và các điểm cần hỗ trợ.

Không nên bắt đầu bằng danh sách màn hình cần xây. Hãy bắt đầu bằng công việc developer muốn hoàn thành và điều gì đang ngăn họ hoàn thành nhanh, an toàn.

## 5. Lập bản đồ hành trình hiện tại và hành trình mục tiêu

Journey map giúp nhìn thấy toàn bộ công việc thay vì tối ưu một bước riêng lẻ.

Ví dụ hành trình tạo service hiện tại:

1. Developer tìm tài liệu và xin tên service.
2. Tạo repository hoặc yêu cầu một nhóm khác tạo.
3. Sao chép project skeleton từ repository cũ.
4. Chỉnh pipeline và cấu hình môi trường.
5. Gửi yêu cầu tạo namespace, secret và database.
6. Chờ phê duyệt hoặc cấp tài nguyên.
7. Cấu hình deployment và ingress.
8. Hỏi cách xem log, metric và alert.
9. Khắc phục các lỗi do thiếu cấu hình hoặc quyền.

Hành trình mục tiêu qua MVP:

1. Chọn template service đã được hỗ trợ.
2. Nhập metadata và lựa chọn profile.
3. Xác nhận policy, owner và cost estimate.
4. Gửi một yêu cầu self-service.
5. Theo dõi operation và lỗi theo từng bước.
6. Nhận repository, pipeline và môi trường development.
7. Deploy ứng dụng mẫu hoặc bản đầu tiên.
8. Xem dashboard, runbook và hướng dẫn tiếp theo.

MVP cần xác định điểm kết thúc rõ ràng. Nếu mục tiêu là first deployment, việc tạo repository thành công chưa đủ; cần xác minh ứng dụng có thể build, deploy và đạt trạng thái health mong đợi.

## 6. Chọn một use case đầu cuối có giá trị

Một use case tốt cho MVP thường có các đặc điểm:

- Được nhiều developer lặp lại.
- Có thể mô tả bằng một hành trình cụ thể.
- Có đầu vào và kết quả rõ.
- Có thể thực hiện trên môi trường test hoặc development.
- Có dependency mà platform team kiểm soát hoặc phối hợp được.
- Có thể đo trước và sau.
- Không cần giải quyết quá nhiều ngoại lệ ngay từ đầu.

Ví dụ use case: tạo một service HTTP nội bộ từ template, tự động tạo repository, cấu hình pipeline cơ bản, đăng ký catalog, cấp namespace development và triển khai ứng dụng mẫu.

Use case này kiểm tra được nhiều phần quan trọng của IDP: catalog, template, API, workflow, identity, provisioning, CI/CD, observability và support. Tuy nhiên, không cần đưa tất cả biến thể runtime, database, production approval và multi-region vào vòng đầu.

Nếu pilot team cần một use case khác có giá trị hơn, có thể chọn tạo preview environment hoặc onboarding observability. Điều quan trọng là MVP phải chứng minh một kết quả hoàn chỉnh thay vì tạo nhiều thành phần rời rạc.

## 7. Xác định MVP bằng outcome và phạm vi

MVP cần được mô tả bằng kết quả mà pilot team đạt được. Ví dụ:

“Developer thuộc pilot team có thể tạo một service HTTP mới từ template được phê duyệt, nhận repository và pipeline đã cấu hình, provision môi trường development, deploy ứng dụng mẫu và xem trạng thái cùng hướng dẫn vận hành mà không cần ticket thủ công cho các bước nằm trong phạm vi.”

Sau đó xác định rõ:

**In scope:**
- Một runtime hoặc một loại service.
- Một template được hỗ trợ.
- Một source control provider.
- Một môi trường development.
- Một resource profile mặc định.
- Một pipeline build/deploy cơ bản.
- Catalog registration và owner metadata.
- Trạng thái operation và thông báo lỗi.
- Hướng dẫn và support path.

**Out of scope trong vòng đầu:**
- Mọi ngôn ngữ và framework.
- Production deployment cho mọi service.
- Multi-cloud hoặc multi-region.
- Tùy chỉnh script tùy ý.
- Mọi loại database và network topology.
- Migration tự động cho repository cũ.
- Các tích hợp không cần thiết cho use case đã chọn.

Out of scope không có nghĩa nhu cầu đó không quan trọng. Nó giúp nhóm biết điều gì sẽ được kiểm tra ở vòng sau và tránh làm MVP phình ra.

## 8. Viết pilot charter

Pilot charter là thỏa thuận ngắn giữa platform team và pilot team. Nó xác định mục tiêu, phạm vi, thời gian, vai trò, dữ liệu đo và điều kiện kết thúc.

Một charter minh họa:

~~~yaml
pilot:
  name: first-service-bootstrap
  objective: Enable a developer to deploy a new internal service
  cohort:
    team: team-commerce
    participants: 5
    serviceOwner: commerce-platform-api
  scope:
    template: web-service
    runtime: node-lts
    environment: development
    integrations:
      - source-control
      - ci-cd
      - service-catalog
      - development-cluster
  successCriteria:
    - first-deployment-completes
    - no-manual-ticket-for-in-scope-steps
    - owner-and-runbook-are-registered
  duration:
    plannedWeeks: 4
  support:
    channel: platform-pilot
    platformOwner: team-platform-experience
    pilotLead: team-commerce
~~~

Đây là ví dụ cấu trúc. Charter thực tế cần bổ sung thời gian, owner, dữ liệu baseline, guardrails, cách xử lý sự cố và điều kiện dừng. Không đưa secret hoặc thông tin truy cập vào charter.

## 9. Phân định trách nhiệm trong pilot

Pilot cần một đầu mối điều phối và trách nhiệm rõ cho từng phần.

| Vai trò | Trách nhiệm trong pilot |
|---|---|
| Platform product owner | Chốt outcome, phạm vi và quyết định ưu tiên |
| Platform capability owner | Thiết kế và vận hành hành trình MVP |
| Integration owner | Duy trì connector và xử lý dependency |
| Pilot team lead | Chọn service, sắp xếp người tham gia và xác nhận kết quả |
| Pilot developer | Thực hiện tác vụ, ghi nhận trải nghiệm và lỗi |
| Infrastructure representative | Xác nhận quota, môi trường và khả năng hỗ trợ |
| Security representative | Xác nhận guardrails và policy cần thiết |
| Pilot coordinator | Lịch review, feedback log, issue tracking và quyết định checkpoint |

Pilot team phải tham gia thiết kế và kiểm chứng, không chỉ chờ platform team gửi sản phẩm hoàn chỉnh. Platform team cũng cần chủ động hỗ trợ, quan sát và phản hồi thay vì yêu cầu developer tự đọc tài liệu rồi báo lỗi.

## 10. Đồng thiết kế với pilot team

Co-design giúp platform team và developer thống nhất cách giải quyết vấn đề trước khi đầu tư triển khai đầy đủ.

Các hoạt động:

- Workshop journey mapping.
- Review template và parameter schema.
- Walkthrough prototype của portal hoặc CLI.
- Thử nghiệm API contract với một service mẫu.
- Review error messages và operation status.
- Xác định metadata cần có trong catalog.
- Thống nhất policy và approval cần thiết.
- Review support path và runbook.

Nên đưa prototype sớm để người dùng thao tác và phản hồi. Một biểu mẫu có vẻ rõ với người xây dựng có thể khó hiểu với developer không biết tên resource hoặc thuật ngữ nội bộ. Quan sát người dùng tự hoàn thành tác vụ sẽ phát hiện điểm mơ hồ tốt hơn một buổi trình diễn.

Ghi lại quyết định, giả định chưa xác minh và vấn đề chưa giải quyết. Không nên biến mọi đề xuất từ một pilot developer thành yêu cầu bắt buộc cho toàn nền tảng; cần đối chiếu với nhu cầu của nhóm người dùng rộng hơn.

## 11. Chọn capability tối thiểu nhưng hoàn chỉnh

Một MVP của IDP cần có đủ thành phần để hành trình hoạt động và có thể hỗ trợ. Với use case tạo service, có thể cần:

- Catalog chứa template được hỗ trợ.
- Form hoặc API có schema và validation.
- Authentication và authorization.
- Workflow tạo operation và theo dõi trạng thái.
- Adapter tạo repository.
- Pipeline bootstrap.
- Provisioning môi trường development.
- Owner metadata và resource tagging.
- Logging, metrics và trace cho operation.
- Tài liệu, runbook và support channel.

Không cần xây một hệ thống plugin tổng quát hoặc policy engine phức tạp nếu use case chỉ cần một tập rule nhỏ. Tuy nhiên, không nên bỏ authorization, audit, idempotency, timeout hoặc error handling chỉ để demo nhanh. MVP vẫn phải an toàn trong phạm vi thử nghiệm.

## 12. Thiết kế golden path đầu tiên

Golden path là lộ trình được hỗ trợ và khuyến nghị để developer đạt kết quả phổ biến. Trong pilot, golden path nên ngắn, có lựa chọn hợp lý và hạn chế cấu hình không cần thiết.

Ví dụ:

~~~mermaid
flowchart TD
    A[Choose web-service template] --> B[Enter service metadata]
    B --> C[Validate owner and policy]
    C --> D[Create repository]
    D --> E[Generate project and pipeline]
    E --> F[Provision development environment]
    F --> G[Build and deploy]
    G --> H[Verify health and register catalog]
    H --> I[Show dashboard and runbook]
~~~

Mỗi bước cần xác định input, output, owner, timeout và cách xử lý lỗi. Nếu tạo repository thành công nhưng provision môi trường thất bại, workflow cần giữ trạng thái và cho phép tiếp tục hoặc retry an toàn. Không nên yêu cầu developer chạy lại toàn bộ hành trình và tạo repository thứ hai.

Golden path nên có một cấu hình mặc định đủ tốt. Người dùng có thể mở rộng sau khi hiểu contract, nhưng không cần chọn hàng chục thông số ngay trong lần tạo đầu tiên.

## 13. Thiết lập guardrails cho MVP

MVP không phải vùng miễn trừ policy. Cần có guardrails tối thiểu theo rủi ro và phạm vi pilot:

- Chỉ cho phép team và environment đã đăng ký.
- Template và artifact đến từ nguồn được phê duyệt.
- Resource profile có quota rõ.
- Workload identity dùng scope tối thiểu.
- Secret được tham chiếu qua secret manager.
- Network và namespace được giới hạn.
- Không cấp quyền production mặc định.
- Operation có audit và owner.
- Có TTL/cleanup cho tài nguyên tạm.
- Có giới hạn chi phí và kill switch.

Guardrails nên được tích hợp vào workflow để developer nhận phản hồi sớm. Nếu policy yêu cầu approval, portal cần cho biết ai phê duyệt và trạng thái hiện tại. Không nên để người dùng phát hiện một yêu cầu bị chặn sau nhiều phút provisioning.

## 14. Chuẩn bị môi trường pilot và dữ liệu thử nghiệm

Môi trường pilot nên phản ánh đủ các dependency cần kiểm chứng nhưng giới hạn blast radius. Có thể dùng cloud account/project, cluster namespace, repository organization và secret scope riêng.

Cần chuẩn bị:

- Tenant/team và danh sách người dùng pilot.
- Repository hoặc template source đã pin version.
- Cluster/namespace và resource quota.
- Provider credentials hoặc workload identity.
- CI runner và artifact registry.
- Secret references và test values.
- Observability dashboard.
- Sample application và test data.
- Cleanup workflow và budget cap.

Dữ liệu thử nghiệm cần tránh thông tin nhạy cảm thật nếu không cần thiết. Mọi resource tạo trong pilot nên gắn tag hoặc metadata nhận diện để inventory và cleanup chính xác.

## 15. Xác định baseline trước khi thử nghiệm

Không thể chứng minh MVP cải thiện quy trình nếu không biết tình trạng trước đó. Baseline nên được đo trên cùng use case hoặc nhóm tác vụ tương đương.

Các chỉ số có thể gồm:

- Thời gian từ yêu cầu tới repository sẵn sàng.
- Thời gian tới deployment đầu tiên.
- Số ticket hoặc handoff thủ công.
- Số lần developer phải hỏi hỗ trợ.
- Số bước phải sao chép hoặc cấu hình thủ công.
- Tỷ lệ request hoàn tất đúng lần đầu.
- Tỷ lệ lỗi do thiếu quyền hoặc cấu hình.
- Thời gian chờ approval và provisioning.
- Mức độ hài lòng hoặc effort score của developer.

Nên phân biệt active work time và waiting time. Nếu tổng thời gian tạo service là hai ngày nhưng developer chỉ thao tác một giờ, phần lớn cơ hội cải thiện có thể nằm ở handoff hoặc chờ cấp tài nguyên.

## 16. Định nghĩa success criteria trước khi bắt đầu

Tiêu chí thành công cần đo được và gắn với outcome. Không nên chỉ dùng “pilot team thích portal” hoặc “workflow chạy được”.

Ví dụ:

| Tiêu chí | Cách đo | Mục tiêu minh họa |
|---|---|---|
| First deployment | Từ submit tới ứng dụng healthy | Dưới 60 phút |
| Self-service completion | Tỷ lệ hành trình hoàn tất không cần ticket ngoài phạm vi | Trên 80% |
| First-time success | Tỷ lệ hoàn tất không cần chạy lại thủ công | Trên 85% |
| Owner metadata | Service có owner hợp lệ | 100% |
| Operation visibility | Mọi operation có trạng thái và correlation ID | 100% |
| Developer effort | Số bước thủ công và effort feedback | Giảm rõ so với baseline |
| Safety | Không có policy bypass hoặc resource vượt quota | 0 vi phạm nghiêm trọng |

Các ngưỡng chỉ là ví dụ. Pilot team và platform owner cần chọn mục tiêu phù hợp baseline, use case và mức độ trưởng thành. Nên định nghĩa trước cách tính, nguồn dữ liệu và điều kiện ngoại lệ để tránh thay đổi tiêu chí sau khi thấy kết quả.

## 17. Chạy pilot theo vòng lặp ngắn

Một pilot hiệu quả nên chia thành các vòng nhỏ:

1. Developer thực hiện một hành trình có hướng dẫn.
2. Platform team quan sát và ghi nhận thời gian, lỗi và câu hỏi.
3. Hai bên phân loại vấn đề theo mức độ ảnh hưởng.
4. Chọn một số thay đổi ưu tiên.
5. Cập nhật MVP và tài liệu.
6. Developer thử lại cùng use case.
7. So sánh kết quả với baseline và vòng trước.

Nên có feedback session ngắn sau mỗi lần thử, thay vì chờ đến cuối pilot mới hỏi người dùng. Lỗi blocker cần được xử lý sớm; vấn đề usability có thể đưa vào backlog; yêu cầu đặc thù cần được đánh giá xem có đại diện cho nhiều team hay không.

Không nên thay đổi quá nhiều thành phần cùng lúc mà không ghi lại version. Nếu kết quả cải thiện hoặc xấu đi, cần biết thay đổi nào gây ra tác động.

## 18. Thiết kế feedback loop có cấu trúc

Feedback cần đủ chi tiết để biến thành hành động. Một feedback record có thể gồm:

~~~yaml
feedback:
  id: pilot-feedback-014
  journey: first-service-bootstrap
  step: provision-development-environment
  category: usability
  impact: high
  observed:
    summary: Developer cannot tell whether the request is waiting for quota
    operationId: op-test-104
  expected:
    summary: Show queue state and the reason for waiting
  frequency: observed-by-3-participants
  owner: team-platform-provisioning
  nextAction: clarify-operation-state
~~~

Đây là ví dụ minh họa; không đưa token, secret hoặc dữ liệu cá nhân vào feedback record. Nên phân loại:

- Product gap: thiếu capability hoặc hành trình.
- Usability issue: người dùng khó hiểu hoặc khó thao tác.
- Reliability defect: lỗi, timeout hoặc trạng thái không nhất quán.
- Documentation gap: thiếu hướng dẫn hoặc ví dụ.
- Policy friction: rule hoặc approval không rõ.
- Integration issue: provider hoặc connector thất bại.
- Team-specific request: nhu cầu chỉ có ở một nhóm.
- Training need: thiếu hiểu biết về cách sử dụng.

Mỗi feedback cần có mức độ ảnh hưởng, tần suất, owner và quyết định: fix ngay, đưa backlog, thử nghiệm thêm hoặc từ chối kèm lý do.

## 19. Đo adoption và trải nghiệm developer

Adoption không chỉ là số người đăng nhập portal. Cần biết developer có thực sự dùng capability để hoàn thành công việc và có quay lại sử dụng không.

Các chỉ số:

- Eligible teams và active pilot teams.
- Developer activation: người dùng hoàn thành hành trình đầu tiên.
- Template usage và template completion rate.
- Self-service success/failure rate.
- Time-to-first-service và time-to-first-deploy.
- Tỷ lệ workflow cần manual intervention.
- Tỷ lệ developer quay lại dùng golden path.
- Số ticket cho các bước đã được self-service.
- Developer satisfaction hoặc perceived effort.
- Tỷ lệ service mới có owner, documentation và telemetry đầy đủ.

Nên đo theo team và journey để phát hiện nhóm nào gặp trở ngại. Số lượt click hoặc page view không chứng minh adoption có giá trị.

## 20. Đo chất lượng kỹ thuật và độ tin cậy của MVP

Một MVP có adoption cao nhưng thường xuyên thất bại sẽ làm mất niềm tin. Cần đo cả product outcome và technical health.

Theo dõi:

- API availability và latency.
- Workflow success rate.
- Queue wait và operation completion time.
- Tỷ lệ retry, timeout và reconciliation.
- Lỗi theo provider/integration.
- Template generation errors.
- Build/deploy success rate.
- Resource provisioning failure.
- Policy denial và authorization errors.
- Worker saturation và quota consumption.
- Cleanup success và tài nguyên mồ côi.

Với operation bất đồng bộ, cần đo cả admission latency và end-to-end completion. Một API trả 202 nhanh nhưng operation không hoàn tất không phải thành công.

## 21. Quản lý issue và ưu tiên trong pilot

Không phải mọi issue đều có cùng mức ưu tiên. Có thể dùng một rubric đơn giản:

- **Blocker:** developer không thể hoàn thành hành trình cốt lõi hoặc có rủi ro bảo mật/ dữ liệu nghiêm trọng.
- **High:** nhiều người gặp, tạo thao tác thủ công đáng kể hoặc làm sai kết quả.
- **Medium:** gây khó hiểu hoặc chậm nhưng có workaround an toàn.
- **Low:** cải tiến tiện ích hoặc yêu cầu chưa phổ biến.

Ưu tiên nên cân nhắc impact, frequency, risk, effort và khả năng tái sử dụng. Một lỗi authorization có thể ít xảy ra nhưng severity cao; một vấn đề label nhỏ có thể xuất hiện nhiều lần nhưng tác động thấp.

Mỗi issue cần owner, expected behavior, reproduction steps, affected version và acceptance criteria. Sau khi sửa, pilot developer nên xác minh lại nếu lỗi ảnh hưởng trải nghiệm.

## 22. Xác định readiness để mở rộng pilot

Không nên mở rộng chỉ vì hết thời gian pilot. Cần một checkpoint quyết định dựa trên bằng chứng.

Có thể mở rộng khi:

- Hành trình MVP hoàn tất end-to-end.
- Success criteria chính đạt hoặc có kế hoạch rõ cho phần chưa đạt.
- Không còn blocker về security, data integrity hoặc ownership.
- Workflow có observability và support path.
- Template/API contract đủ ổn định cho cohort tiếp theo.
- Các lỗi phổ biến có remediation hoặc workaround rõ.
- Platform team có capacity hỗ trợ nhóm tiếp theo.
- Dependency owners xác nhận mức hỗ trợ và quota.
- Tài liệu onboarding và troubleshooting được kiểm tra.
- Có feedback cho thấy capability giải quyết vấn đề có thật.

Nếu chưa đạt, có thể kéo dài pilot có giới hạn, giảm scope hoặc quay lại discovery. Không nên mở rộng một capability mà platform team chưa thể vận hành.

## 23. Mở rộng từ pilot tới rollout theo giai đoạn

Rollout có thể đi qua các giai đoạn:

~~~mermaid
flowchart LR
    A[Discovery partners] --> B[Small pilot]
    B --> C[Extended pilot]
    C --> D[Limited availability]
    D --> E[General availability]
    E --> F[Continuous improvement]
~~~

Mỗi giai đoạn cần có điều kiện vào/ra:

| Giai đoạn | Phạm vi | Điều kiện chuyển tiếp |
|---|---|---|
| Discovery partner | Một vài developer cùng thiết kế | Problem và use case đã xác minh |
| Small pilot | Một team, một journey | MVP hoạt động và feedback được xử lý |
| Extended pilot | Thêm service hoặc team tương tự | Kết quả lặp lại, support ổn định |
| Limited availability | Nhiều team đăng ký có kiểm soát | Capacity, docs, SLO và ownership sẵn sàng |
| General availability | Mở theo policy tổ chức | Support, lifecycle, security và operation đạt chuẩn |
| Continuous improvement | Tối ưu liên tục | Roadmap và metrics được review |

Không nên coi general availability là đích cuối. Capability cần tiếp tục được đo, cập nhật, deprecate và cải tiến theo nhu cầu.

## 24. Tránh biến MVP thành giải pháp riêng cho một team

Pilot thường bắt đầu với một team cụ thể nên dễ xuất hiện yêu cầu đặc thù. Nếu mọi yêu cầu đều được đưa vào core platform, MVP có thể trở thành một hệ thống bespoke khó mở rộng.

Cần phân loại yêu cầu:

- Nhu cầu phổ biến có thể trở thành default capability.
- Biến thể có thể cấu hình qua schema hoặc profile.
- Tích hợp đặc thù nên nằm trong adapter/module riêng nếu có giá trị.
- Quy trình chỉ dành cho một service có thể ở repository của service.
- Yêu cầu chưa rõ giá trị nên thử nghiệm trước khi đưa vào roadmap.

Một câu hỏi hữu ích là: “Nhóm nào khác có cùng vấn đề và họ sẽ sử dụng năng lực này như thế nào?” Nếu chưa có câu trả lời, không nên vội đưa customization vào platform core.

MVP cần tạo ra một golden path có thể lặp lại. Nếu mỗi lần chạy phải nhờ platform engineer chỉnh tay, đó chưa phải self-service capability có thể rollout.

## 25. Quản lý tài liệu và onboarding từ phản hồi pilot

Tài liệu cần được kiểm tra bởi người chưa tham gia xây dựng. Platform team thường biết sẵn thuật ngữ, bước ẩn và giả định nên có thể bỏ qua hướng dẫn quan trọng.

Bộ tài liệu tối thiểu:

- Khi nào nên dùng capability.
- Điều kiện và quyền cần có.
- Các bước tạo service.
- Parameter và lựa chọn profile.
- Trạng thái operation và cách xử lý lỗi.
- Cách deploy, rollback và xem health.
- Secret và identity guidance.
- Cost, quota và TTL.
- Runbook và support path.
- Known limitations và migration notes.

Nên yêu cầu pilot developer hoàn thành một tác vụ chỉ dựa trên tài liệu. Ghi lại nơi họ phải hỏi người khác hoặc hiểu sai. Tài liệu được cập nhật cùng release của template/API để tránh lệch version.

## 26. Quản lý chi phí và tài nguyên của pilot

Pilot có thể tạo repository, environment, runner, storage và telemetry. Cần giới hạn chi phí và tránh tài nguyên tạm tồn tại sau khi thử nghiệm.

Trước khi chạy:

- Chọn account/project và quota riêng.
- Ước lượng compute, storage, network và license.
- Đặt budget alert và giới hạn resource profile.
- Gắn owner, pilot ID và expiry metadata.
- Định nghĩa TTL cho environment và runner.
- Chuẩn bị cleanup workflow.
- Xác định dữ liệu nào cần giữ lại để đánh giá.
- Không xóa artifact/evidence cần thiết cho review.

Sau mỗi vòng, đối chiếu inventory với danh sách resource đã tạo. Cleanup phải xác minh kết quả và cập nhật catalog; không chỉ gửi lệnh delete rồi coi như hoàn tất.

## 27. Bảo đảm pilot không tạo đường tắt bảo mật

Áp lực làm demo nhanh có thể dẫn tới dùng credential chia sẻ, quyền admin, tắt policy hoặc hard-code secret. Những shortcut này làm sai kết quả thử nghiệm và tạo rủi ro.

MVP cần duy trì các nguyên tắc:

- User và workload identity riêng.
- Least privilege và scope theo team/environment.
- Secret manager thay cho credential trong file.
- Artifact và template có nguồn gốc.
- Audit operation và approval.
- Network scope và resource quota rõ.
- Không cấp production access mặc định.
- Không chạy script tùy ý từ form.
- Có cleanup và thu hồi quyền sau pilot.
- Test data không chứa thông tin nhạy cảm không cần thiết.

Nếu một control chưa thể triển khai tự động, phải ghi rõ giới hạn, owner và compensating control. Không nên đánh dấu pilot thành công bằng cách bỏ qua yêu cầu bảo mật mà rollout chính thức sẽ phải đáp ứng.

## 28. Kế hoạch pilot mẫu trong bốn tuần

Một lịch mẫu:

| Tuần | Hoạt động | Kết quả |
|---|---|---|
| 1 | Discovery, journey mapping, baseline, charter | Problem statement và success criteria |
| 2 | Co-design, prototype, MVP implementation | Golden path và môi trường test |
| 3 | Pilot execution, feedback và fixes | Kết quả sử dụng thực tế và issue log |
| 4 | Retest, đo metrics, review readiness | Quyết định iterate, extend hoặc rollout |

Thời gian thực tế phụ thuộc dependency và độ phức tạp. Nếu provider integration hoặc security review cần lâu hơn, nên điều chỉnh kế hoạch thay vì cắt bỏ bước kiểm chứng.

Cuối mỗi tuần cần review: mục tiêu có còn đúng, blocker nào chưa giải quyết, feedback nào lặp lại, metric nào thay đổi và quyết định nào cần owner đưa ra.

## 29. Ví dụ: pilot tạo service mới từ template

Một team commerce muốn giảm thời gian tạo service API. Baseline cho thấy developer mất khoảng hai ngày từ lúc yêu cầu tới deployment đầu tiên, trong đó nhiều thời gian chờ repository, pipeline và namespace.

Pilot thống nhất outcome: developer tạo service Node.js từ template, có repository, CI pipeline, catalog entry và deployment development.

Quy trình thử:

1. Hai developer cùng platform team review form và template.
2. Platform team chuẩn hóa parameter schema và resource profile.
3. Integration owner kiểm tra Git provider và CI runner.
4. Infrastructure representative xác nhận namespace quota.
5. Developer submit request và theo dõi operation.
6. Workflow tạo repository, sinh project và pipeline.
7. Worker provision namespace và cấu hình workload identity.
8. Pipeline build và deploy ứng dụng mẫu.
9. Developer kiểm tra health, dashboard và runbook.
10. Nhóm ghi nhận thời gian, lỗi, câu hỏi và thao tác thủ công.
11. Platform team xử lý blocker và cải thiện error messages.
12. Pilot chạy lại với developer khác để kiểm tra khả năng lặp lại.

Nếu vòng đầu hoàn tất trong 45 phút nhưng vẫn cần platform engineer sửa quyền thủ công, kết quả chưa đạt self-service hoàn chỉnh. Issue đó cần được ghi nhận và giải quyết trước khi mở rộng.

## 30. Ra quyết định sau pilot

Kết thúc pilot, product owner và pilot team cần review evidence và chọn một trong các hướng:

- **Iterate:** tiếp tục sửa MVP vì vấn đề cốt lõi còn tồn tại.
- **Extend:** mở rộng cohort để kiểm tra khả năng lặp lại với nhóm tương tự.
- **Scale:** chuyển sang limited availability hoặc general availability theo readiness criteria.
- **Pivot:** đổi use case hoặc cách giải quyết vì giả định ban đầu không đúng.
- **Stop:** dừng capability nếu giá trị không đủ hoặc rủi ro/chi phí không hợp lý.

Quyết định cần ghi rõ dữ liệu, tiêu chí đạt/chưa đạt, rủi ro còn lại, owner và bước tiếp theo. Không nên coi việc đã đầu tư code là lý do phải tiếp tục rollout.

## 31. Những sai lầm cần tránh

- **Chọn pilot team chỉ vì dễ phối hợp:** workload không đại diện cho người dùng mục tiêu.
- **Hỏi tính năng thay vì quan sát công việc:** có thể xây sai vấn đề.
- **MVP chỉ là demo UI:** không hoàn thành một hành trình đầu cuối.
- **Phạm vi quá rộng:** kéo dài pilot và làm mờ giả thuyết cần kiểm chứng.
- **Bỏ qua security để chạy nhanh:** kết quả không thể chuyển sang vận hành thật.
- **Không đo baseline:** không chứng minh được cải thiện.
- **Chỉ hỏi feedback cuối kỳ:** bỏ lỡ cơ hội sửa sớm.
- **Không có owner cho feedback:** issue tồn đọng mà không ai quyết định.
- **Biến mọi yêu cầu của pilot thành core feature:** tạo platform bespoke.
- **Không kiểm tra khả năng lặp lại:** một developer thành công chưa chứng minh golden path tốt.
- **Không chuẩn bị support:** pilot team bị bỏ mặc khi workflow lỗi.
- **Không có cleanup và budget:** tài nguyên test tiếp tục phát sinh chi phí.
- **Mở rộng theo lịch thay vì readiness:** capability chưa ổn định đã có thêm consumer.
- **Đo adoption bằng lượt đăng nhập:** không phản ánh công việc đã hoàn thành.
- **Không ghi nhận quyết định sau pilot:** các giả định và bài học bị mất.

## 32. Tiêu chí của một pilot IDP hiệu quả

Một pilot có thể được xem là hiệu quả khi:

- Nhóm dùng thử được chọn dựa trên nhu cầu và khả năng tham gia thực tế.
- Problem statement và journey hiện tại được xác minh.
- Pilot charter có scope, owner, timeline, guardrails và success criteria.
- MVP giải quyết một hành trình end-to-end có giá trị.
- Golden path có input/output, trạng thái, lỗi và support rõ.
- Platform, infrastructure, integration và application owners tham gia đúng phạm vi.
- Baseline và metrics được thu thập trước khi thử.
- Feedback được ghi nhận, phân loại, giao owner và xử lý theo ưu tiên.
- Developer có thể hoàn thành hành trình mà không cần can thiệp ngoài phạm vi đã định.
- Security, quota, cost, audit và cleanup được kiểm soát.
- Kết quả được retest với người dùng hoặc service khác để kiểm tra khả năng lặp lại.
- Readiness gate quyết định rõ iterate, extend, scale, pivot hoặc stop.
- Bài học và giới hạn được đưa vào roadmap, tài liệu và capability backlog.

Hợp tác với nhóm dùng thử giúp IDP phát triển từ một tập hợp ý tưởng thành năng lực giải quyết công việc thực tế. Pilot team cung cấp bối cảnh và bằng chứng sử dụng; platform team biến vấn đề thành golden path có thể lặp lại; các owner của hạ tầng và tích hợp bảo đảm dependency cùng guardrails sẵn sàng. Một MVP nhỏ nhưng hoàn chỉnh, có baseline, feedback loop và readiness criteria tạo cơ sở đáng tin cậy để quyết định nên cải tiến, mở rộng hay dừng trước khi nhiều nhóm phụ thuộc vào nền tảng.

