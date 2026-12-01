# Phân biệt mức dùng bắt buộc với giá trị người dùng tự nguyện lựa chọn

Một tổ chức yêu cầu mọi service mới phải được đăng ký trong service catalog và dùng pipeline có policy checks chuẩn. Sau sáu tháng, dashboard cho thấy 95% service mới đi qua Internal Developer Platform (IDP). Product team báo adoption gần như phổ cập. Nhưng trong các buổi trao đổi, developer nói họ chỉ dùng portal vì quy định; với những tác vụ không bị ràng buộc, họ vẫn chọn script riêng, copy cấu hình từ service cũ hoặc nhờ platform engineer thao tác hộ. Một số team lại chủ động dùng template và self-service API cho cả workflow mà chính sách không bắt buộc, vì họ thấy cách đó nhanh và dễ dự đoán hơn.

Hai nhóm hành vi có thể tạo ra cùng một con số usage, nhưng ý nghĩa sản phẩm khác nhau. Một bên thể hiện tuân thủ yêu cầu; bên kia có thể phản ánh giá trị mà người dùng tự nguyện lựa chọn. Nếu gộp chúng, IDP có thể nhầm compliance với adoption, hoặc đánh giá thấp giá trị của một capability vốn được sử dụng bắt buộc nhưng vẫn cải thiện chất lượng và an toàn.

Bài này hướng dẫn **phân biệt mức dùng bắt buộc với giá trị người dùng tự nguyện lựa chọn** khi đo hiệu quả Internal Developer Platform. Trọng tâm là làm rõ nguồn gốc của hành vi sử dụng, mức độ lựa chọn thực tế, cơ hội sử dụng, kết quả công việc và bằng chứng cho thấy developer muốn quay lại với capability đó khi có phương án hợp lệ khác.

Một **Internal Developer Platform** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** khám phá service catalog, template, self-service API, guardrail, vận hành nền tảng và cách đo trải nghiệm nhà phát triển. Bài thuộc chương **Đo hiệu quả**, giúp đọc đúng các chỉ số adoption khi một phần hành vi được thúc đẩy bởi policy, tiêu chuẩn hoặc lựa chọn sản phẩm.

Các ví dụ, metric, event và tình huống dưới đây là minh họa. Chính sách nội bộ, yêu cầu bảo mật và điều kiện được phép sử dụng phương án thay thế cần được xác nhận với owner có thẩm quyền của tổ chức.

> **Nguyên tắc:** Usage cho biết capability được dùng; mandate cho biết vì sao người dùng phải dùng; voluntary choice cho biết họ chọn nó khi có lựa chọn thực sự; value cho biết công việc được cải thiện ra sao. Đo bốn khía cạnh riêng, không suy ra sự hài lòng từ compliance hoặc suy ra giá trị từ một lượt sử dụng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt mandated use, default use, encouraged use và voluntary choice.
2. Xác định mức độ bắt buộc của một capability theo policy, workflow và thực tế vận hành.
3. Phân biệt compliance, reach, adoption, repeat use, preference và realized value.
4. Xác định developer có lựa chọn thay thế hợp lệ và khả thi hay không.
5. Thiết kế denominator dựa trên eligible opportunities thay vì chỉ đếm user/login.
6. Đo mandated coverage và voluntary pull bằng các metric riêng.
7. Nhận diện hành vi dùng vì không có lựa chọn, vì default hoặc vì sản phẩm thực sự hữu ích.
8. Kết hợp telemetry, policy metadata, survey, interview và observation.
9. Phân tích theo capability, persona, service class, team maturity và mức độ mandate.
10. Tránh diễn giải usage cao như bằng chứng preference.
11. Đo task outcome, repeat use, expansion và willingness to recommend trong ngữ cảnh phù hợp.
12. Bảo vệ guardrails và không khuyến khích né policy để tạo số liệu voluntary adoption.
13. Đánh giá thay đổi policy/choice architecture mà không làm sai causal interpretation.
14. Xây dashboard tách compliance, voluntary pull, value và friction.
15. Viết impact narrative phản ánh đúng mức độ lựa chọn và bằng chứng.

## 2. Bốn khái niệm cần tách biệt

### 2.1. Usage

Usage là hành vi sử dụng capability được quan sát qua event hoặc nguồn có thẩm quyền. Ví dụ: tạo service bằng template, gọi self-service API, request database, deploy qua golden path hoặc tra cứu service catalog.

Usage không tự giải thích động cơ. Một developer có thể dùng vì policy yêu cầu, vì default, vì không có phương án khác hoặc vì capability thực sự hữu ích.

### 2.2. Mandate

Mandate là yêu cầu có tính bắt buộc đến từ policy, governance, architecture standard, security control hoặc quy trình tổ chức. Nếu developer không dùng capability, họ có thể bị chặn, cần exception hoặc vi phạm quy định.

Ví dụ:
- Mọi production service phải đăng ký owner trong catalog.
- Production deployment phải đi qua pipeline có artifact provenance và approval.
- Resource chứa dữ liệu nhạy cảm phải được cấp qua workflow có audit.
- Service mới thuộc một class cụ thể phải dùng template đã được phê duyệt.

### 2.3. Voluntary choice

Voluntary choice là lựa chọn có ý nghĩa của developer/team khi họ có ít nhất một phương án thay thế hợp lệ, khả thi và đủ thông tin để so sánh.

Ví dụ:
- Team có thể chọn template chuẩn hoặc một template nội bộ đã được phê duyệt; họ vẫn chọn template IDP vì dễ nâng cấp.
- Một tác vụ development có nhiều cách thực hiện được policy cho phép; developer chủ động dùng self-service API.
- Team có thể dùng CLI hoặc portal; họ chọn portal vì progress và error guidance tốt hơn.

Việc một capability được gọi là “optional” trong tài liệu không chứng minh developer có lựa chọn thực tế. Cần kiểm tra quyền, chi phí, hỗ trợ, thời gian và các ràng buộc kỹ thuật của phương án thay thế.

### 2.4. Value

Value là lợi ích có ý nghĩa đối với người dùng hoặc tổ chức, ví dụ:
- Hoàn thành task nhanh hơn hoặc ít effort hơn.
- Ít lỗi/rework và ít thao tác thủ công.
- Có thể tự giải quyết vấn đề mà không cần nhờ người khác.
- Trạng thái đáng tin và khả năng kiểm soát tốt hơn.
- Bảo mật, auditability và reliability được cải thiện.
- Developer muốn tiếp tục sử dụng khi có lựa chọn hợp lệ.

Voluntary choice có thể là tín hiệu value, nhưng chưa đủ chứng minh outcome tốt. Người dùng có thể thích giao diện nhưng task vẫn chậm; họ cũng có thể tiếp tục dùng vì đã đầu tư thời gian học công cụ.

## 3. Vì sao usage cao có thể gây hiểu nhầm?

Một capability đạt 98% usage có thể là:
- Bắt buộc theo policy.
- Default được bật tự động.
- Phương án duy nhất được cấp quyền.
- Điều kiện để request được xử lý.
- Lựa chọn thực sự được developer ưa thích.

Cùng một tỷ lệ nhưng câu chuyện sản phẩm khác nhau.

### 3.1. Compliance không phải preference

Nếu mọi production deployment đều phải qua golden pipeline, tỷ lệ pipeline usage đo compliance/coverage. Nó không cho biết developer sẽ chọn pipeline đó nếu có lựa chọn khác.

### 3.2. Default không đồng nghĩa lựa chọn chủ động

Một capability được preselect có thể có usage cao dù user không nhận biết hoặc không chủ động lựa chọn. Default có thể hữu ích và giảm effort, nhưng cần phân biệt default activation với explicit selection.

### 3.3. Không có alternative thì không đo được preference

Nếu portal là kênh duy nhất được phép và mọi CLI/API khác bị chặn, usage portal cao không chứng minh developer thích portal. Nó chỉ chứng minh portal là con đường khả dụng trong policy hiện tại.

### 3.4. Adoption thấp không nhất thiết là value thấp

Một capability ít được dùng có thể phục vụ tác vụ hiếm, chỉ dành cho một persona hoặc chưa có cơ hội phù hợp trong kỳ. Phải xem eligible opportunity và frequency.

### 3.5. Usage bắt buộc vẫn có thể tạo value

Một security policy bắt buộc có thể giảm rủi ro; một catalog registration bắt buộc có thể cải thiện ownership. Không nên hạ thấp giá trị chỉ vì người dùng không có quyền bỏ qua nó. Hãy đo compliance và value riêng.

## 4. Phân loại mức độ mandate

Mandate không chỉ có hai trạng thái bắt buộc/tự nguyện. Có thể dùng một taxonomy có ngữ cảnh.

| Mức | Mô tả | Ví dụ | Cách đo |
| --- | --- | --- | --- |
| Required by policy | Không dùng sẽ vi phạm policy hoặc không được phép | Production deployment phải qua approved pipeline | Compliance/coverage |
| Required by workflow | Hệ thống chặn tiến trình nếu không dùng | Service creation yêu cầu catalog owner | Workflow completion |
| Required by contract | API/consumer contract buộc phải tích hợp | Resource request phải có workload identity | Contract compliance |
| Default with opt-out | Mặc định bật, có đường tắt hợp lệ | Template mặc định chọn observability bundle | Default acceptance và opt-out |
| Strongly encouraged | Có khuyến nghị và ưu đãi nhưng không bắt buộc | Golden path được ưu tiên hỗ trợ | Voluntary uptake có context |
| Recommended | Có docs/examples, alternative vẫn hợp lệ | CLI guide đề xuất self-service API | Choice share |
| Fully optional | Người dùng có thể bỏ qua mà không bị bất lợi đáng kể | Preview dashboard cho dev environment | Voluntary adoption |
| Unknown/unclear | Không xác định được policy/choice thực tế | Team không biết alternative có được hỗ trợ không | Research/data-quality gap |

### 4.1. Mandate có thể khác theo environment

Một capability có thể bắt buộc trong production nhưng tự nguyện ở development. Không gán một nhãn mandate cho toàn bộ capability nếu scope thay đổi theo environment, data classification hoặc risk class.

### 4.2. Mandate có thể khác theo persona

Service owner có thể phải hoàn tất ownership metadata; application developer chỉ cần đọc catalog. Approver có thể phải dùng approval queue; developer không cần quyền đó.

### 4.3. Ghi nguồn và owner của mandate

Mỗi mandate nên có:
- Policy/standard reference.
- Owner có thẩm quyền.
- Effective date/version.
- Scope (persona, service class, environment).
- Consequence nếu không tuân thủ.
- Approved alternatives/exceptions.
- Review/expiry date nếu có.

Không tự suy diễn rằng một quy trình là bắt buộc chỉ vì nhiều team đang làm theo.

### 4.4. Soft mandate và áp lực xã hội

Một quy trình có thể không bắt buộc trên giấy nhưng manager hoặc platform team gây áp lực mạnh. Hỏi về trải nghiệm thực tế và chi phí khi chọn alternative. Không gọi đó là voluntary chỉ vì policy không ghi từ “must”.

## 5. Meaningful choice: khi nào lựa chọn thực sự tự nguyện?

Để xem một hành vi là voluntary choice, cần kiểm tra các điều kiện:

1. Có ít nhất một alternative hợp lệ theo policy.
2. Alternative có thể truy cập với quyền hiện có hoặc quy trình cấp quyền hợp lý.
3. Alternative có thể hoàn thành cùng outcome, hoặc khác biệt outcome được nói rõ.
4. Developer biết các lựa chọn và trade-offs.
5. Chọn alternative không kéo theo hình phạt, trì hoãn bất hợp lý hoặc mất hỗ trợ.
6. Chi phí migration/learning không khiến lựa chọn chỉ tồn tại trên lý thuyết.
7. Choice không bị ép bởi default không rõ ràng hoặc thông tin gây hiểu lầm.

### 5.1. Alternative hợp lệ nhưng không khả thi

Một CLI có thể được policy cho phép nhưng không có docs, không được support và yêu cầu quyền mà team không thể xin. Nó chưa chắc là lựa chọn thực tế.

### 5.2. Choice architecture ảnh hưởng hành vi

Default, vị trí nút, recommendation, approval path và thông tin hiển thị có thể ảnh hưởng lựa chọn. Ghi rõ cách UI trình bày alternatives và không gọi default acceptance là explicit preference.

### 5.3. Người dùng có thể chọn vì trade-off hợp lý

Developer chọn portal vì có progress tracking, hoặc chọn API vì dễ automation. Không cần giả định một kênh tốt hơn mọi trường hợp. Value có thể phụ thuộc task/persona.

### 5.4. Voluntary không đồng nghĩa không có tiêu chuẩn

Một team có thể tự nguyện chọn golden path trong phạm vi các option đã được policy phê duyệt. Các guardrails vẫn áp dụng; choice tồn tại trong một tập lựa chọn an toàn.

## 6. Chuỗi đo lường: mandate → use → outcome → value

~~~mermaid
flowchart TD
    POLICY["Policy / default / recommendation"] --> CHOICE["Actual choice set"]
    CHOICE --> BEHAVIOR["Observed use"]
    BEHAVIOR --> TASK["Task outcome"]
    TASK --> VALUE["User / delivery value"]
    CONTEXT["Persona, service class, maturity, alternatives"] -. shapes .-> CHOICE
    CONTEXT -. shapes .-> BEHAVIOR
    CONTEXT -. shapes .-> TASK
    QUALITY["Security, reliability, compliance guardrails"] --> TASK
    QUALITY --> VALUE
~~~

### 6.1. Mỗi mắt xích cần bằng chứng riêng

- Policy: mandate registry hoặc policy owner.
- Choice set: alternatives được phép, có thể truy cập và được hỗ trợ.
- Behavior: qualifying use event.
- Task outcome: completion, correctness, time, rework.
- Value: user feedback, repeat choice, downstream delivery outcome.
- Guardrails: security, reliability, audit và policy correctness.

### 6.2. Không suy ngược từ outcome tới động cơ

Một team delivery tốt có thể dùng IDP vì mandate; một team delivery kém có thể tự nguyện dùng IDP nhưng gặp dependency bottleneck. Behavior, motive và outcome cần được phân tích riêng.

### 6.3. Không suy ra value chỉ từ preference

Developer có thể thích cách nhanh nhất nhưng bỏ qua quality. Preference là một tín hiệu UX; value cần được đánh giá cùng kết quả và guardrails.

## 7. Xây dựng denominator theo eligible opportunities

Một lỗi phổ biến là chia số user có dùng capability cho toàn bộ nhân viên. Denominator cần phản ánh ai có cơ hội và lý do hợp lệ để dùng.

### 7.1. Eligible population

Ví dụ:
- Service owner có quyền tạo component mới.
- Team có service class được template hỗ trợ.
- Developer có ít nhất một lần cần provisioning database.
- Production deployment thuộc policy yêu cầu golden pipeline.
- Team có capability được enable và alternative hợp lệ.

### 7.2. Eligible opportunity

Một opportunity là một lần xuất hiện nhu cầu/tác vụ mà capability có thể giải quyết. Một user có thể có nhiều opportunities; nhiều user không phát sinh cơ hội trong kỳ.

### 7.3. Tách user-level và opportunity-level

- User-level adoption: người có qualifying use / người đủ điều kiện.
- Opportunity-level adoption: opportunities dùng capability / opportunities đủ điều kiện.
- Journey-level choice: journeys chọn capability / journeys có choice thực sự.

Không thay thế các denominator này cho nhau.

### 7.4. Không tính mandatory opportunity vào voluntary denominator

Nếu production pipeline bắt buộc, usage của nó thuộc compliance coverage. Chỉ tính voluntary choice trong những opportunities có alternative hợp lệ và không có mandate áp dụng.

### 7.5. No opportunity không phải non-adoption

Team không tạo service mới trong quý không có opportunity để chọn template. Họ không nên bị tính là non-adopter của service creation trong kỳ đó.

## 8. Các metric tách mandatory use và voluntary pull

### 8.1. Mandated coverage

Tỷ lệ eligible mandatory opportunities tuân thủ requirement:

~~~text
Mandated coverage =
  compliant mandatory opportunities
  / eligible mandatory opportunities
  * 100%
~~~

### 8.2. Voluntary choice share

Tỷ lệ opportunities có meaningful choice mà developer chọn capability IDP:

~~~text
Voluntary choice share =
  eligible choice opportunities choosing IDP
  / eligible opportunities with a valid alternative
  * 100%
~~~

### 8.3. Voluntary repeat use

Tỷ lệ users/teams quay lại dùng capability trong cơ hội tiếp theo khi vẫn có alternative hợp lệ:

~~~text
Voluntary repeat use =
  eligible users/teams choosing IDP again
  / users/teams with a subsequent eligible choice opportunity
  * 100%
~~~

### 8.4. Explicit preference

Tỷ lệ người dùng nói họ sẽ chọn capability trong một tình huống có alternatives, kết hợp với evidence hành vi. Self-report không thay thế behavioral choice.

### 8.5. Task value

Đo task success, time-to-usable, rework, manual steps, support demand, confidence và downstream outcome. So sánh trong cùng capability/service class và điều kiện.

### 8.6. Mandate dependence

Tỷ lệ usage xảy ra trong scope mandatory, default, encouraged và fully optional. Đây là phân bố exposure/constraint, không phải score chất lượng.

### 8.7. Alternative usage

Đo tỷ lệ chọn approved alternative trong opportunities có choice. Đây là dữ liệu để hiểu fit, không phải hành vi cần trừng phạt.

### 8.8. Không tạo một voluntary score duy nhất

Một score tổng hợp có thể che việc choice share cao nhưng task success thấp. Giữ riêng choice, repeat, outcome, effort và guardrails.

## 9. Ví dụ tính toán: cùng usage, ý nghĩa khác nhau

Giả sử trong một quý có 100 eligible service creation opportunities:
- 60 thuộc scope có template IDP là đường bắt buộc.
- 40 thuộc scope cho phép lựa chọn template IDP hoặc alternative nội bộ được duyệt.
- 60 mandatory opportunities đều dùng IDP.
- Trong 40 voluntary opportunities, 28 chọn IDP và 12 chọn alternative.

Kết quả:
- Mandated coverage = 60/60 = 100%.
- Voluntary choice share = 28/40 = 70%.
- Overall IDP usage = 88/100 = 88%.

Nếu chỉ báo overall usage 88%, người đọc không biết 60 lần là compliance và 28 lần là voluntary choice. Tách metric giúp hiểu cả khả năng thực thi policy lẫn sức hút sản phẩm.

### 9.1. Cần bảo đảm opportunities độc lập và đúng scope

Nếu một opportunity vừa mandatory vừa được user chọn chủ động, phân loại theo policy applicability trước. Có thể ghi thêm self-reported preference, nhưng không đếm cùng opportunity vào cả hai denominator chính.

### 9.2. Usage không chứng minh repeat preference

28 opportunities có thể đến từ 28 team thử một lần, hoặc từ 4 team lặp lại nhiều lần. Báo unique teams, first use và repeat use.

### 9.3. Volume và rate đi cùng nhau

70% trên 40 opportunities có uncertainty lớn hơn 70% trên 4.000 opportunities. Luôn hiển thị numerator, denominator và observation window.

## 10. Event taxonomy: ghi nhận lý do và bối cảnh sử dụng

Để phân biệt mandate với choice, usage event đơn thuần là chưa đủ. Cần context về scope và choice set.

| Event/domain | Dữ liệu cần |
| --- | --- |
| policy.scope.evaluated | Policy ID/version, scope, mandatory status |
| capability.available | Capability/version, eligible population |
| capability.enabled | Enablement source/date |
| choice.options.presented | Các option hợp lệ được hiển thị |
| choice.option.selected | Option do requester chọn |
| choice.default.accepted | Default được giữ lại |
| choice.alternative.selected | Alternative hợp lệ được chọn |
| journey.started | Journey/capability/eligible opportunity |
| journey.completed | Outcome/source of truth |
| exception.requested | Mandate exception request/reason |
| exception.approved | Decision/owner/effective period |
| capability.reused | Subsequent qualifying use |
| task.feedback.submitted | Feedback reference/outcome context |

### 10.1. Không để frontend tự quyết định mandate

Policy applicability phải đến từ policy engine hoặc registry có thẩm quyền. UI có thể hiển thị lý do, nhưng không được tự gán mandatory flag chỉ dựa trên button state.

### 10.2. Ghi choice set, không chỉ selected option

Nếu chỉ lưu option được chọn, không biết alternatives nào user có thể thấy. Ghi choiceSetVersion hoặc eligibleAlternativeSet theo scope; không cần lưu mọi chi tiết không liên quan.

### 10.3. Default và explicit selection là hai event

Nếu user không thay đổi preselected option, không ghi như explicit choice. Có thể ghi default accepted sau khi user xác nhận workflow, nhưng semantics phải rõ.

### 10.4. Không thu thập nội dung nhạy cảm

Không đưa secrets, source code hoặc customer payload vào choice events. Chỉ lưu metadata cần cho phân tích.

## 11. Event schema và mandate registry

Ví dụ choice event:

~~~json
{
  "eventId": "evt-choice-0042",
  "eventName": "choice.option.selected",
  "schemaVersion": 1,
  "occurredAt": "2026-12-01T09:15:00Z",
  "source": "idp-service-orchestrator",
  "journeyId": "jny-service-42",
  "opportunityId": "opp-service-42",
  "capability": "service-scaffold",
  "serviceClass": "standard-api",
  "environment": "development",
  "policyContext": {
    "mandateStatus": "optional",
    "policyVersion": "service-create-v3"
  },
  "choiceContext": {
    "choiceSetVersion": "scaffold-options-v2",
    "availableOptions": [
      "idp-golden-template",
      "approved-team-template"
    ],
    "selectedOption": "idp-golden-template",
    "selectionMode": "explicit"
  },
  "outcome": {
    "status": "completed"
  }
}
~~~

### 11.1. Mandate registry minh họa

~~~yaml
apiVersion: platform.example/v1
kind: CapabilityMandate
metadata:
  id: production-deployment-pipeline
spec:
  capability: golden-deployment-pipeline
  scope:
    environment: production
    serviceClass:
      - standard-api
      - stateful-service
  mandate:
    level: required-by-policy
    policyRef: policy:production-change-control
    effectiveFrom: "2026-01-01T00:00:00Z"
  alternatives:
    approved: []
  owner: team:platform-governance
  reviewAt: "2027-01-01T00:00:00Z"
~~~

Đây là ví dụ cấu trúc, không phải policy thực tế.

### 11.2. Versioning

Policy applicability, alternatives và choice set có thể thay đổi theo thời gian. Lưu effective dates và version để phân tích lịch sử đúng.

### 11.3. Exception

Exception được approved có thể tạo choice hợp lệ khác trong một thời hạn/scope. Ghi owner, reason category và expiry; không suy ra exception nghĩa là policy không còn mandatory cho mọi người.

### 11.4. Identity và privacy

Dùng pseudonymous user/team references khi cần repeat analysis. Không xây leaderboard cá nhân về mức độ tuân thủ hoặc preference.

## 12. Phân biệt default acceptance với voluntary choice

Default có thể cải thiện trải nghiệm bằng cách giảm decision effort và tạo cấu hình an toàn. Nhưng default acceptance không giống explicit preference.

### 12.1. Các trạng thái

- Default shown: hệ thống đề xuất một option.
- Default retained: user không đổi option.
- Explicitly selected: user chủ động chọn option.
- Alternative selected: user chọn option khác.
- System assigned: policy/workflow tự gán option mà user không có control.
- Not exposed: option không được hiển thị trong choice set.

### 12.2. Đo default acceptance

Có thể đo tỷ lệ default retained trong eligible opportunities. Nhưng cần hỏi:
- User có nhận biết default không?
- Có thể đổi không?
- Đổi có dễ không?
- Có bị mất quyền/support nếu đổi?
- Default có được chọn vì nó tốt nhất hay chỉ vì ít effort?

### 12.3. Không làm default tối nghĩa

Nêu rõ option đang được đề xuất và hậu quả của việc chọn. Đặc biệt với security, data access và destructive operations, không dùng default để che quyết định quan trọng.

### 12.4. Default vẫn có thể tạo value

Nếu default an toàn, phù hợp và giảm cấu hình lặp, đó là giá trị UX. Hãy đo task success, errors và user understanding cùng default acceptance.

## 13. Phân biệt recommendation với mandate

Một platform team có thể khuyến nghị golden path vì nó có support tốt, nhưng không bắt buộc. Recommendation cần được phân biệt với soft mandate.

| Dạng | Dấu hiệu | Cách đo |
| --- | --- | --- |
| Recommendation | Docs giải thích lợi ích, alternatives vẫn được hỗ trợ | Choice share và repeat choice |
| Preferred path | Support/docs ưu tiên nhưng alternatives vẫn hợp lệ | Choice share + support parity |
| Soft mandate | Manager/approver yêu cầu dùng dù policy chưa ghi rõ | Interview về perceived pressure |
| De facto mandate | Alternative bị làm khó hoặc không có owner/support | Choice availability audit |
| Formal mandate | Policy/contract bắt buộc | Compliance coverage |

### 13.1. Support parity

Nếu alternative được phép nhưng không được hỗ trợ, lựa chọn không thực sự cân bằng. Ghi rõ support model, documentation và expected lead time cho mỗi option.

### 13.2. Recommendation transparency

Nêu tại sao platform đề xuất một option: security, reliability, maintenance, speed hoặc fit. Đừng dùng “recommended” như một nhãn mơ hồ.

### 13.3. Không trừng phạt lựa chọn hợp lệ

Nếu alternative được phê duyệt, việc team chọn nó không phải adoption failure. Cần hiểu lý do và outcome.

## 14. Voluntary pull: tín hiệu người dùng chủ động quay lại

Một tín hiệu mạnh hơn first use là user/team quay lại trong một opportunity tiếp theo khi choice vẫn có thật.

Các tín hiệu có thể gồm:
- Repeat use trong các eligible opportunities.
- Chọn IDP khi alternatives hợp lệ.
- Mở rộng sang capability khác có liên quan.
- Dùng golden path cho service class mới.
- Chủ động chia sẻ/recommend workflow cho team khác.
- Tự tìm docs/API và hoàn thành task mà không cần nhắc.
- Chọn giữ capability sau pilot khi mandate/pilot condition kết thúc.

### 14.1. Repeat choice phải có opportunity

Nếu team không có request mới trong kỳ, họ không thể được tính là không quay lại. Dùng denominator là teams/users có subsequent eligible opportunity.

### 14.2. Repeat use không luôn là preference

Có thể do migration cost, lock-in, default, policy hoặc thiếu alternative. Kết hợp choice context và feedback.

### 14.3. Expansion

Một team bắt đầu với service template rồi chủ động dùng provisioning API và deployment workflow có thể cho thấy giá trị mở rộng. Nhưng kiểm tra các capability mới có thực sự optional hay đã được mandate.

### 14.4. Recommendation

Hỏi “Bạn sẽ giới thiệu capability này cho team có use case tương tự không?” và hỏi lý do. Không xem một điểm rating như bằng chứng duy nhất.

### 14.5. Retention và voluntary choice

Retention cần opportunity-aware. Team dùng lại vì policy mỗi tuần không phải cùng tín hiệu với team tự chọn dùng lại khi có alternatives.

## 15. Đo value trực tiếp từ task outcome

Để hiểu giá trị, đo kết quả công việc thay vì chỉ hành vi.

| Dimension | Metric/Signal |
| --- | --- |
| Effectiveness | Task success/completion, first-pass success |
| Efficiency | Active effort, time-to-usable, wait time |
| Quality | Rework, config defects, verification failures |
| Autonomy | Self-service completion, manual assistance |
| Clarity | Error comprehension, next-action confidence |
| Reliability | Operation success, repeatability, recovery |
| Trust | Confidence in status/policy and verification |
| Satisfaction | Task-level feedback, perceived usefulness |
| Delivery | Change lead time, deployment reliability, flow |

### 15.1. Task-based comparison

So sánh cùng task/service class giữa IDP path và approved alternative. Kiểm soát complexity, environment, permissions và team maturity.

### 15.2. Không chỉ đo tốc độ

Một path nhanh hơn nhưng tạo cấu hình sai hoặc support burden cao hơn không nhất thiết có value tốt hơn.

### 15.3. Perceived value và realized value

Perceived value là người dùng cảm nhận hữu ích; realized value là outcome quan sát được. Cả hai quan trọng và có thể khác nhau.

### 15.4. Value theo persona

Portal có thể có value với new developer nhờ guided flow; API có value với platform engineer nhờ automation. Không ép mọi persona đánh giá cùng một interface.

## 16. Interview và survey để hiểu động cơ sử dụng

Telemetry không thể trực tiếp cho biết người dùng cảm thấy có lựa chọn hay không. Cần nghiên cứu định tính có chủ đích.

### 16.1. Câu hỏi về mandate

- “Trong workflow này, điều gì sẽ xảy ra nếu bạn không dùng IDP?”
- “Ai hoặc hệ thống nào yêu cầu bạn dùng path này?”
- “Có phương án khác được phép không?”
- “Bạn có thể mô tả lần gần nhất bạn chọn một phương án khác?”
- “Nếu policy không yêu cầu, bạn sẽ chọn cách nào và vì sao?”

### 16.2. Câu hỏi về value

- “Bước nào giúp bạn tiết kiệm công sức nhất?”
- “Có bước nào bạn vẫn phải làm lại sau khi dùng template?”
- “Bạn có quay lại dùng capability này cho task tiếp theo không?”
- “Bạn tin trạng thái và kết quả đến mức nào?”
- “Điều gì khiến bạn giới thiệu hoặc không giới thiệu cho team khác?”

### 16.3. Tránh câu hỏi dẫn dắt

Không hỏi “Bạn có thích golden path dù nó bắt buộc không?” Hãy hỏi về hành vi gần nhất, lựa chọn, trade-offs và kết quả.

### 16.4. Survey items

Có thể dùng thang 1–5 cùng “Không áp dụng”:
- “Tôi hiểu những phương án hợp lệ cho task này.”
- “Tôi chọn IDP vì nó giúp hoàn thành task tốt hơn.”
- “Tôi có thể hoàn thành task mà không cần nhờ người khác thao tác hộ.”
- “Nếu có phương án được hỗ trợ tương đương, tôi vẫn muốn dùng capability này.”
- “Tôi hiểu lý do capability này bắt buộc trong scope của mình.”

### 16.5. Sample non-adopters

Mời cả team dùng nhiều, dùng ít, chỉ dùng vì policy và đã chọn alternative hợp lệ. Chỉ phỏng vấn champion sẽ tạo selection bias.

## 17. Quan sát hành vi và alternative workflows

Observation giúp xác minh liệu lựa chọn có thực sự tồn tại và người dùng hiểu các lựa chọn ra sao.

### 17.1. Quan sát task

Yêu cầu developer hoàn thành một task cụ thể bằng các path được phép. Ghi:
- Option được nhìn thấy.
- Option được chọn.
- Có nhận biết mandate/default không.
- Các lần hỏi support.
- Workaround.
- Task outcome và effort.
- Lý do chọn path nếu người tham gia chia sẻ.

### 17.2. So sánh path công bằng

Không so IDP portal đã có docs và support với một alternative không có docs, rồi kết luận user thích portal. Ghi rõ mức hỗ trợ, learning curve, access và maintenance của mỗi path.

### 17.3. Shadow workflow

Một team có thể dùng script, CLI hoặc internal tool ngoài portal. Xác định:
- Nó có được policy cho phép?
- Có owner và support?
- Có audit/security controls tương đương?
- Nó được dùng vì fit tốt hay vì IDP thiếu capability?
- Chi phí maintenance/risk là gì?

Không khuyến khích sử dụng shadow IT vi phạm policy; mục tiêu là hiểu nhu cầu và đưa workflow hợp lệ vào lộ trình được quản trị.

### 17.4. Không quan sát nội dung nhạy cảm

Che secrets, production payload, source code không liên quan và thông tin nhận dạng. Thực hiện consent và access controls phù hợp.

## 18. Phân tích theo capability, persona và context

Một IDP không có một mức mandate duy nhất. Segmentation cần theo:

| Dimension | Câu hỏi |
| --- | --- |
| Capability | Service catalog, template, provisioning, deployment hay observability? |
| Mandate level | Required, default, encouraged hay optional? |
| Environment | Development, staging hay production? |
| Service class | Stateless, stateful, batch, critical? |
| Persona | Developer, owner, SRE, approver, platform engineer? |
| Team maturity | New, growing, mature? |
| Choice set | Có alternatives nào và có support không? |
| Adoption depth | Tried, repeat, embedded? |
| Outcome | Task success, TTU, rework, quality? |
| Platform version | UI/API/policy version nào? |

### 18.1. Không gộp production và development

Một capability có thể bắt buộc ở production nhưng tự nguyện trong development. Tổng hợp chung sẽ làm voluntary share thấp giả hoặc compliance cao giả.

### 18.2. Không gộp portal và API usage

Nếu persona automation dùng API, portal usage thấp không chứng minh IDP value thấp. Định nghĩa qualifying use theo capability, không theo giao diện.

### 18.3. Small sample

Một capability optional có ít opportunity. Báo count, confidence và qualitative evidence; tránh kết luận từ vài lần chọn.

### 18.4. Team-level pressure

Team lead có thể quyết định path thay cho developer. Ghi decision-maker và end user khi phù hợp; không gán lựa chọn của quản lý cho mọi cá nhân.

## 19. Đánh giá khi mandate thay đổi

Khi policy chuyển từ recommended sang required, usage có thể tăng mà value không đổi. Khi mandate được gỡ, usage có thể giảm dù user vẫn thích capability trong các task phù hợp.

### 19.1. Trước khi mandate

Đo:
- Voluntary choice share.
- Task outcome.
- Repeat use.
- Alternative use.
- Support and friction.
- Rationale của lựa chọn.

### 19.2. Khi mandate bắt đầu

Đo:
- Eligible scope/compliance.
- Access/enablement readiness.
- Exceptions/denials.
- Operational load.
- Quality/security outcomes.
- Developer understanding và perceived fairness.

### 19.3. Khi mandate được gỡ hoặc scope thu hẹp

Đo:
- Subsequent eligible opportunities.
- Voluntary repeat choice.
- Alternative selection.
- Task success và effort.
- Reasons for continued use or switching.

### 19.4. Không coi mandate removal là experiment sạch

Các team có thể đã học workflow, migration cost cao hoặc policy khác vẫn ràng buộc. Cần ghi context và không suy ra preference chỉ từ việc tiếp tục dùng.

## 20. Experimentation và choice architecture

Có thể kiểm tra cách recommendation/default ảnh hưởng tới trải nghiệm, nhưng không được thử nghiệm bằng cách bỏ guardrails bắt buộc.

### 20.1. Có thể thử

- Cách giải thích trade-offs giữa approved options.
- Vị trí và nội dung của recommendation.
- Template preview và generated output.
- Default an toàn trong scope optional.
- Help text và next action.
- Guided discovery theo persona/service class.

### 20.2. Không thử bằng cách

- Ẩn policy requirement.
- Cung cấp alternative không được phép.
- Tắt security checks.
- Làm khó việc chọn option hợp lệ khác.
- Gây áp lực để user chọn path được đo adoption.
- Che chi phí/risks của một lựa chọn.

### 20.3. Primary metrics

- Choice share trong eligible optional opportunities.
- Task success/TTU.
- Repeat voluntary choice.
- User understanding of options.
- Support/manual effort.

### 20.4. Guardrails

- Policy violation/bypass.
- Incorrect configuration.
- Security/reliability incidents.
- Wrong service/template selection.
- Unintended default acceptance.
- Accessibility and user trust.

### 20.5. Unit of experiment

Nếu team chia sẻ template hoặc policy, rollout theo team/cohort để tránh contamination. Nếu chỉ đổi copy ở portal, có thể thử theo user/task trong scope an toàn.

## 21. Tránh các bias khi đo voluntary choice

### 21.1. Selection bias

Team mature có thể chọn IDP vì họ hiểu platform hơn và cũng delivery tốt hơn. Voluntary adopters không phải sample ngẫu nhiên.

### 21.2. Survivorship bias

Chỉ hỏi người tiếp tục dùng sẽ bỏ qua người đã bỏ. Tuyển cả non-users, switchers và journeys chưa hoàn tất.

### 21.3. Lock-in bias

Tiếp tục dùng có thể do migration cost, dependency hoặc lack of alternative, không phải preference.

### 21.4. Default bias

Default acceptance không chứng minh explicit preference. Ghi selection mode.

### 21.5. Social desirability

Developer có thể nói họ thích platform vì policy team hoặc manager đang nghe. Tạo điều kiện phản hồi riêng tư, không dùng interview làm performance review.

### 21.6. Opportunity bias

Team có nhiều request có nhiều cơ hội thể hiện repeat use. Normalize theo eligible opportunities.

### 21.7. Measurement bias

Nếu chỉ instrument portal, bỏ qua API/CLI hoặc manual paths. Ghi coverage và nguồn dữ liệu.

### 21.8. Confounding by support

IDP path có thể được support tốt hơn alternative. Choice có thể phản ánh support availability. Ghi support parity và service level.

## 22. Dashboard tách mandate, choice và value

### 22.1. Mandate/compliance

- Eligible mandatory opportunities.
- Mandated coverage.
- Exception rate/reason.
- Policy failure/denial.
- Compliance by environment/service class.
- Policy version/effective date.

### 22.2. Voluntary pull

- Eligible optional opportunities.
- Voluntary choice share.
- Explicit vs default selection.
- Repeat voluntary choice.
- Alternative choice share.
- Capability expansion.
- Voluntary retention after pilot/mandate change.

### 22.3. Realized value

- Task success/first-pass success.
- Time-to-usable.
- Manual steps and effort.
- Support contacts per 100 opportunities.
- Rework/error rate.
- Developer confidence/satisfaction.
- Delivery/quality outcome.

### 22.4. Choice availability and data quality

- Percentage of opportunities with verified alternative set.
- Choice-set coverage.
- Policy metadata completeness.
- Unknown mandate status.
- Event attribution coverage.
- Sample size and observation window.

### 22.5. Ví dụ dashboard summary

| Metric | Kỳ này | Diễn giải |
| --- | ---: | --- |
| Overall IDP usage | 88% | Không tách mandate/choice thì khó diễn giải |
| Mandated coverage | 100% | 60/60 mandatory opportunities tuân thủ |
| Voluntary choice share | 70% | 28/40 optional opportunities chọn IDP |
| Default retained | 82% | Chưa chứng minh explicit preference |
| Explicit voluntary selection | 64% | Trong eligible optional opportunities có choice event |
| Repeat voluntary choice | 76% | Trong nhóm có subsequent opportunity |
| Task success via IDP | 94% | Cần so cùng task/service class |
| Manual assistance | 11% | Xem category và effort |
| Alternative choice share | 30% | Alternative hợp lệ vẫn có giá trị |
| Unknown choice context | 8% | Cần cải thiện mandate/choice metadata |

Số liệu minh họa. Numerator/denominator và cohort của từng metric cần được ghi rõ; không so trực tiếp các tỷ lệ có population khác nhau.

## 23. Viết impact narrative trung thực

Một báo cáo có thể phân biệt các claim:

| Evidence | Claim phù hợp |
| --- | --- |
| Mandatory pipeline usage 98% | “Coverage của policy pipeline đạt 98%.” |
| Optional template choice 72% | “72% eligible optional opportunities chọn template IDP.” |
| Repeat choice tăng | “Repeat voluntary choice tăng trong cohort có cơ hội sử dụng tiếp.” |
| Task success và effort cải thiện | “Trong task được quan sát, path IDP có outcome/effort tốt hơn theo các điều kiện đã nêu.” |
| Interview nói user thích portal | “Một số participant mô tả portal hữu ích”; không suy ra prevalence |
| Mandate removal nhưng usage còn cao | “Usage tiếp tục sau thay đổi policy”; cần kiểm tra alternatives và lock-in trước khi gọi là preference |

### 23.1. Mẫu narrative

“Trong production deployment, golden pipeline được sử dụng theo policy requirement và coverage đạt 98%; đây là compliance result. Trong development service creation, nơi hai template đã được phê duyệt và hỗ trợ tương đương, 72% eligible opportunities chọn template IDP. Team có repeat choice cao cũng ghi nhận ít manual setup hơn, nhưng nhóm adopter có maturity cao hơn. Evidence hiện tại cho thấy IDP có voluntary pull và có thể đóng góp vào giảm effort; cần comparison theo baseline maturity trước khi kết luận tác động.”

### 23.2. Nêu uncertainty

Nếu alternative set không được ghi nhận, gọi đó là “observed repeat use” thay vì “voluntary preference”. Nếu chỉ có survey, gọi đó là stated preference. Dùng từ ngữ đúng evidence.

### 23.3. Không biến voluntary share thành KPI ép buộc

Nếu team bị target phải chọn IDP, metric voluntary choice mất ý nghĩa. Đo lường cần hỗ trợ quyết định sản phẩm, không tạo pressure làm méo hành vi.

## 24. Privacy và responsible measurement

Mandate/compliance analytics có thể nhạy cảm vì liên quan policy, quyền truy cập và hành vi của developer.

### 24.1. Purpose limitation

Nêu rõ dữ liệu được dùng để:
- Đo policy coverage.
- Hiểu lựa chọn sản phẩm.
- Cải thiện workflow và developer experience.
- Đánh giá quality/security và platform value.

Không dùng để xếp hạng cá nhân theo compliance hoặc preference.

### 24.2. Data minimization

Chỉ thu thập:
- Pseudonymous actor/team reference.
- Capability/service class/environment.
- Mandate/policy version.
- Choice set/selection mode.
- Journey/opportunity ID.
- Outcome, duration và reason code.

Không thu thập secrets, raw code, customer payload hoặc nội dung chat không cần thiết.

### 24.3. Aggregate by default

Dashboard sản phẩm nên hiển thị theo capability, team cohort và service class với minimum group size. Raw policy/audit logs vẫn ở hệ thống có quyền hạn chế.

### 24.4. Avoid coercive analytics

Không công bố leaderboard cá nhân hoặc team “ít voluntary adoption”. Không dùng survey để gây áp lực lựa chọn. Developer phải có thể phản hồi về mandate và alternatives an toàn.

### 24.5. Retention và access

Policy audit, choice telemetry và research notes có retention khác nhau. Giữ mapping identity trong hệ thống có kiểm soát; audit truy cập dữ liệu nhạy cảm.

## 25. Data quality và metric governance

Các kiểm tra quan trọng:
- Mandate status có source, owner, scope và effective date.
- Policy version được gắn vào opportunity/journey.
- Choice set ghi các alternatives thực sự khả dụng.
- Default, explicit choice và system assignment được phân biệt.
- Opportunity ID duy nhất và deduplicated.
- Eligible denominator có snapshot.
- API/CLI/portal/manual path coverage được hiểu.
- Exceptions có approval, expiry và scope.
- Repeat use chỉ tính khi có subsequent opportunity.
- Task outcome đến từ authoritative source.
- Team/persona mapping effective-dated.
- Missing/unknown mandate context được hiển thị.
- Metric definitions/version được quản trị.

### 25.1. Policy metadata thiếu

Nếu policy engine không expose mandatory status, đừng suy từ route name. Đánh dấu unknown và yêu cầu policy owner xác nhận.

### 25.2. Alternative set không rõ

Nếu không biết option nào được phép và support, không tính voluntary choice share. Có thể báo observed selection nhưng gắn limitation.

### 25.3. Late policy changes

Khi mandate thay đổi, effective date phải được giữ để phân loại đúng opportunity theo policy tại thời điểm đó. Không áp policy hiện tại ngược về lịch sử.

### 25.4. Ownership

- Policy owner xác nhận mandate/scope.
- Platform product owner định nghĩa usage/value metrics.
- Domain owners xác nhận task outcome.
- Analytics owner quản lý denominator/event quality.
- Privacy/security owner xác nhận data access/retention.

## 26. Runbooks khi usage cao nhưng voluntary pull thấp

### 26.1. Usage cao, voluntary choice thấp

1. Xác định tỷ lệ opportunities mandatory/default/optional.
2. Kiểm tra alternatives có hợp lệ và khả thi không.
3. Segment theo capability/persona/environment.
4. Interview team chỉ dùng vì policy.
5. Quan sát task và manual work.
6. Xác định product gap thay vì đặt target adoption cao hơn.

### 26.2. Voluntary choice cao nhưng task success thấp

1. Kiểm tra task/service class có tương đương.
2. Phân tích TTU, rework và support demand.
3. Tìm lý do user chọn path (familiarity, default, recommendation).
4. Xem quality/security guardrails.
5. Cải thiện workflow và kiểm tra lại.

### 26.3. Default acceptance cao, explicit selection thấp

1. Kiểm tra UI có làm rõ default không.
2. Xác minh có thể đổi option.
3. Quan sát user hiểu lựa chọn.
4. Đo task outcome và opt-out reasons.
5. Trình bày recommendation minh bạch.

### 26.4. Usage giảm sau mandate removal

1. Kiểm tra opportunity volume.
2. Kiểm tra alternative eligibility/support.
3. Phân biệt switch do preference với migration/lock-in.
4. Interview team đã switch và team tiếp tục.
5. So sánh task outcome giữa paths.
6. Không kết luận value thấp chỉ từ usage giảm.

### 26.5. Compliance giảm

1. Xác minh policy applicability và event coverage.
2. Phân loại exception/denial/technical failure.
3. Kiểm tra access và rollout.
4. Escalate policy gap theo owner.
5. Không khuyến khích bypass để tăng voluntary metric.

## 27. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Usage = preference | Nhầm compliance với value | Tách mandate, choice, outcome |
| Login = adoption | Overcount reach | Qualifying capability use |
| Mandatory use vào voluntary denominator | Voluntary share thấp giả | Opportunity scope theo policy |
| Không ghi alternatives | Không biết choice có thật | Choice-set metadata |
| Default retained = explicit choice | Preference giả | Ghi selection mode |
| Không phân biệt portal/API | Đánh giá sai adoption | Capability-level instrumentation |
| Không tính opportunity | No-use bị gọi non-adoption | Eligible opportunities |
| Mandate gỡ rồi usage còn = preference | Bỏ qua lock-in | Check alternatives/cost/support |
| Ticket giảm = value tăng | Unmet demand có thể tăng | Completion/resolution guardrails |
| Chỉ hỏi champions | Selection bias | Include non-users/switchers |
| Ép target voluntary share | Làm méo hành vi | Dùng như diagnostic, không quota |
| Nới policy để tăng choice | Risk/security giảm | Giữ approved choice set |
| Gộp production và development | Scope mandate sai | Segment environment/risk |
| Không version policy | Historical classification sai | Effective-dated mandate registry |
| Coi alternative không được support là choice | Voluntariness giả | Support parity check |
| Survey preference = behavior | Stated/actual gap | Triangulate with telemetry |
| Repeat use không có opportunity | Retention sai | Subsequent eligible opportunity |
| Một score adoption duy nhất | Che value/quality | Balanced metric set |
| Xếp hạng team theo voluntary use | Áp lực và privacy harm | Aggregate product insight |
| Không ghi unknown | Dữ liệu giả chính xác | Preserve unknown + investigate |
| Completion không có quality check | Fast but broken path | Verify task outcome |
| Đổi mandate âm thầm | Trend mất nghĩa | Version and annotate |

## 28. Bài thực hành: đánh giá voluntary pull tại Rental App

**Bối cảnh:** IDP của Rental App cung cấp service template và deployment workflow. Trong quý có 200 eligible opportunities:
- 120 production deployment opportunities nằm trong scope bắt buộc dùng golden pipeline.
- 80 development service creation opportunities cho phép chọn IDP template hoặc approved team template.
- 120/120 production opportunities dùng golden pipeline.
- 56/80 development opportunities chọn IDP template; 24 chọn approved alternative.
- Trong 56 opportunities chọn IDP, 42 hoàn tất first-pass; 14 cần rework.
- 30/56 có support contact.
- Trong cohort có subsequent opportunity, 18/24 team tiếp tục chọn IDP; 6 chọn alternative.
- 70% người trả lời survey nói họ muốn tiếp tục dùng IDP, nhưng response rate chỉ 35%.

### 28.1. Nhiệm vụ A — Phân loại

1. Phân biệt mandatory và optional opportunities.
2. Xác định denominator cho compliance coverage.
3. Xác định denominator cho voluntary choice share.
4. Phân biệt repeat voluntary choice với overall repeat usage.
5. Nêu giới hạn của survey preference.

### 28.2. Nhiệm vụ B — Tính metric

1. Tính mandated coverage.
2. Tính voluntary choice share.
3. Tính first-pass success trong nhóm chọn IDP.
4. Tính support contact rate trong nhóm chọn IDP.
5. Tính repeat voluntary choice share trong cohort có subsequent opportunity.
6. Giải thích tại sao không gộp tất cả thành một adoption rate.

### 28.3. Nhiệm vụ C — Value và friction

1. Rework 14/56 gợi ý điều gì?
2. Support contacts 30/56 cần được phân tích ra sao?
3. Đề xuất qualitative sample.
4. Xác định alternatives có đủ điều kiện meaningful choice không.
5. Đề xuất primary và guardrail metrics.

### 28.4. Nhiệm vụ D — Impact narrative

1. Viết claim về compliance.
2. Viết claim về voluntary choice.
3. Nêu giới hạn về selection bias và survey response bias.
4. Chọn cải tiến product có thể kiểm chứng.
5. Xác định data quality cần bổ sung.

### 28.5. Đáp án định hướng

- Mandated coverage = 120/120 = **100%**.
- Voluntary choice share = 56/80 = **70%**, với giả định cả 80 opportunities đều có alternative hợp lệ, khả thi và được hỗ trợ.
- First-pass success trong nhóm chọn IDP = 42/56 = **75%**.
- Support contact rate trong nhóm chọn IDP = 30/56 = **53,6%** nếu mỗi opportunity được deduplicate và có ít nhất một contact.
- Repeat voluntary choice = 18/24 = **75%**, với điều kiện 24 team đều có subsequent eligible opportunity và choice set còn tương đương.
- Survey: 70% là tỷ lệ trong respondents, không phải toàn bộ population; response rate 35% tạo nguy cơ non-response bias.
- Compliance 100% không chứng minh preference. Voluntary choice 70% là tín hiệu pull nhưng cần xem rework/support và task outcomes.
- Qualitative sample nên có team chọn IDP, team chọn alternative, team rework, team không support và nhiều service classes.
- Primary metrics có thể là first-pass success và voluntary repeat choice; guardrails gồm policy correctness, config defects, deployment reliability và access security.
- Narrative phù hợp: “Golden pipeline đạt 100% coverage trong scope production bắt buộc. Trong 80 development opportunities có approved alternative, 70% chọn IDP template. Repeat choice là 75% ở cohort có cơ hội tiếp theo. Tuy nhiên first-pass success mới 75% và support contact rate trong nhóm IDP còn cao; cần nghiên cứu nguyên nhân rework/support trước khi kết luận value đã ổn định.”

## 29. Câu hỏi tự kiểm tra

**Câu 1.** Usage cao có chứng minh user preference?  
**Đáp án:** Không. Cần biết mandate, default và choice set.

**Câu 2.** Mandated coverage đo điều gì?  
**Đáp án:** Mức tuân thủ trong các opportunities thuộc scope bắt buộc.

**Câu 3.** Voluntary choice cần điều kiện gì?  
**Đáp án:** Có alternative hợp lệ, khả thi, được biết và không bị phạt bất hợp lý khi chọn.

**Câu 4.** Default retained có phải explicit choice?  
**Đáp án:** Không. Ghi selection mode riêng.

**Câu 5.** Không có opportunity trong kỳ có nghĩa non-adoption?  
**Đáp án:** Không. Không có cơ hội để lựa chọn.

**Câu 6.** Production pipeline bắt buộc có vào voluntary denominator?  
**Đáp án:** Không. Nó thuộc compliance scope.

**Câu 7.** Voluntary choice share có chứng minh task value?  
**Đáp án:** Chưa. Cần outcome, effort và quality.

**Câu 8.** Mandated use có thể tạo value?  
**Đáp án:** Có. Compliance và value là hai chiều khác nhau.

**Câu 9.** Nếu alternative được phép nhưng không có support thì choice có meaningful?  
**Đáp án:** Thường không; cần xem khả năng thực tế và support parity.

**Câu 10.** Portal usage thấp có chứng minh IDP adoption thấp?  
**Đáp án:** Không nếu developer dùng API/CLI của platform.

**Câu 11.** Repeat use cần denominator nào?  
**Đáp án:** Users/teams có subsequent eligible opportunity.

**Câu 12.** Mandate removal và continued use có chứng minh preference?  
**Đáp án:** Chưa; có thể do lock-in hoặc alternative không khả thi.

**Câu 13.** Survey preference có thay behavioral choice?  
**Đáp án:** Không. Kết hợp stated preference và actual behavior.

**Câu 14.** Vì sao cần policy effective date?  
**Đáp án:** Để phân loại opportunities theo mandate tại thời điểm xảy ra.

**Câu 15.** Có nên đặt quota voluntary adoption cho team?  
**Đáp án:** Không. Điều đó làm mất ý nghĩa tự nguyện và tạo áp lực.

**Câu 16.** Một team có thể vừa mandatory vừa voluntary use?  
**Đáp án:** Có, ở các capability, environment hoặc opportunity khác nhau.

**Câu 17.** Default có thể tạo value không?  
**Đáp án:** Có, nếu an toàn, minh bạch và giảm effort; vẫn phải đo outcome.

**Câu 18.** Vì sao cần ghi choice set?  
**Đáp án:** Để biết user có lựa chọn thực tế nào tại thời điểm đó.

**Câu 19.** Usage giảm sau khi gỡ mandate luôn là dấu hiệu value thấp?  
**Đáp án:** Không. Cần kiểm tra opportunity, alternatives và migration cost.

**Câu 20.** Dashboard nên tách những dimension nào?  
**Đáp án:** Compliance, voluntary choice, realized value, friction và guardrails.

## 30. Checklist phân biệt mandated use và voluntary value

- [ ] Usage, mandate, voluntary choice và realized value được định nghĩa riêng.
- [ ] Mandate level có source, owner, scope và effective date.
- [ ] Policy scope được phân theo persona, capability, service class và environment.
- [ ] Formal mandate, workflow requirement, default, recommendation và soft mandate được phân biệt.
- [ ] Meaningful choice có alternative hợp lệ và khả thi.
- [ ] Alternative có documentation, access và support phù hợp.
- [ ] Eligible population/opportunity denominator được xác định.
- [ ] Mandatory opportunities không bị đưa vào voluntary denominator.
- [ ] No-opportunity không bị tính là non-adoption.
- [ ] User-level, team-level và opportunity-level rates được tách.
- [ ] Default retained, explicit selection và system assignment được phân biệt.
- [ ] Choice set/version được ghi tại thời điểm lựa chọn.
- [ ] Portal, API, CLI và approved alternative được tính đúng capability.
- [ ] Repeat voluntary choice chỉ tính khi có subsequent opportunity.
- [ ] Stated preference được đối chiếu với behavioral choice.
- [ ] Task success, TTU, rework, manual effort và support demand được đo.
- [ ] Security, reliability, policy correctness và quality là guardrails.
- [ ] Team/persona/environment/service-class segments được phân tích riêng.
- [ ] Non-adopters, switchers và negative cases được nghiên cứu.
- [ ] Lock-in, default bias, selection bias và support parity được xem xét.
- [ ] Policy changes có effective dates và metric versioning.
- [ ] Privacy purpose, minimization, aggregation, access và retention được định nghĩa.
- [ ] Dashboard tách compliance, voluntary pull, value và friction.
- [ ] Không tạo quota voluntary adoption hoặc leaderboard cá nhân.
- [ ] Impact narrative dùng đúng mức bằng chứng và nêu limitations.
- [ ] STEP 4/readback không đồng nghĩa telemetry hoặc policy evaluation đã triển khai hay QA học thuật.

## 31. Tổng kết

**Phân biệt mức dùng bắt buộc với giá trị người dùng tự nguyện lựa chọn** giúp IDP team đọc adoption một cách trung thực. Mandated use cho biết capability đáp ứng policy/contract tới đâu; default use cho biết hệ thống đề xuất và user giữ lựa chọn mặc định; voluntary choice cho biết developer chọn capability trong một opportunity có alternative hợp lệ; realized value cho biết task outcome và công việc thực tế được cải thiện thế nào.

Muốn đo voluntary pull, cần xác minh meaningful choice, ghi choice set, mandate scope và selection mode, rồi tính tỷ lệ trên eligible opportunities. Repeat use chỉ có ý nghĩa khi user có cơ hội tiếp theo. Interview, survey và observation giúp hiểu động cơ, nhưng cần đối chiếu telemetry và tránh selection/recall bias. Một capability được dùng bắt buộc vẫn có thể tạo value; một capability được chọn tự nguyện vẫn có thể gây rework hoặc giảm quality.

Dashboard nên tách compliance coverage, voluntary choice share, repeat voluntary use, task success, effort, support demand và guardrails. Khi mandate thay đổi, version policy và theo dõi lại hành vi trong context mới. Không tạo chỉ tiêu ép người dùng “tự nguyện” chọn platform, vì điều đó làm hỏng chính tín hiệu cần đo.

Khi service catalog và self-service API ghi rõ policy scope, template cho thấy các lựa chọn hợp lệ, workflow đo được outcome, analytics phân biệt default với explicit choice, và platform team lắng nghe cả người chọn lẫn người không chọn, **Internal Developer Platform trở thành sản phẩm nội bộ có thể chứng minh đâu là compliance, đâu là voluntary pull và đâu là giá trị thực sự mà developer nhận được**.
