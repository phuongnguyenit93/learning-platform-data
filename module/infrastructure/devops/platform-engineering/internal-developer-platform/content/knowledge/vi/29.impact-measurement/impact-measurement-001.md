# Đo tỷ lệ sử dụng, người dùng quay lại và mức hoàn thành hành trình

Một Internal Developer Platform (IDP) có thể có hàng trăm service catalog entries, hàng chục template và một portal đẹp, nhưng điều đó chưa chứng minh developer đang nhận được giá trị. Có người đăng nhập mỗi ngày nhưng vẫn phải nhắn platform team để tạo service. Có người chỉ vào portal một lần, hoàn tất tạo service, cấp môi trường và deploy trong vài phút rồi quay lại làm việc với sản phẩm. Có team dùng golden path thường xuyên nhưng vẫn mắc ở bước cấp quyền production. Nếu chỉ đếm page views, login hoặc số lần click nút Deploy, platform có thể báo tăng trưởng trong khi công việc thực tế của developer không được cải thiện.

Đo hiệu quả IDP cần trả lời ba câu hỏi khác nhau:

1. **Tỷ lệ sử dụng (adoption/usage):** bao nhiêu developer hoặc team trong nhóm có thể sử dụng đã thực sự dùng những năng lực có giá trị của platform?
2. **Người dùng quay lại (retention/repeat use):** sau lần sử dụng đầu tiên, developer có tiếp tục quay lại khi có nhu cầu phù hợp hay platform chỉ được thử một lần?
3. **Mức hoàn thành hành trình (journey completion):** người dùng có hoàn thành công việc đầu-cuối như tạo service, cấp tài nguyên, triển khai và xác minh kết quả hay bị mắc ở một bước?

Một **Internal Developer Platform** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Vì vậy đo lường cần theo dõi **công việc developer muốn hoàn thành**, không chỉ hoạt động trên giao diện. Bài này xây dựng cách đo adoption, retention và journey completion có định nghĩa rõ, mẫu số hợp lý, event đáng tin, phân nhóm phù hợp, quyền riêng tư và vòng lặp cải tiến sản phẩm.

Bài thuộc chương **Đo hiệu quả** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Module khám phá service catalog, template, self-service API, guardrail, vận hành nền tảng và cách đo trải nghiệm nhà phát triển. Các ví dụ event, schema, metric và endpoint trong bài là mô hình tham khảo; tổ chức cần điều chỉnh theo hệ thống identity, telemetry và privacy policy đang sử dụng.

> **Nguyên tắc:** Đo **người dùng có hoàn thành công việc phù hợp hay không**, theo một mẫu số có thể giải thích; phân biệt người dùng, team, service và workload; tính retention theo cơ hội sử dụng; và kết hợp tốc độ với chất lượng, độ tin cậy, bảo mật cùng trải nghiệm developer.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt adoption, usage, activation, retention, repeat use và journey completion.
2. Chọn đơn vị đo phù hợp: developer, team, service, journey, environment hoặc capability.
3. Xây dựng eligible population và denominator chính xác cho adoption rate.
4. Định nghĩa active use dựa trên hành động có giá trị, không dựa riêng login/page view.
5. Đo activation từ lần đầu đến thời điểm developer đạt giá trị đầu tiên.
6. Đo retention theo cohort, time window và opportunity-to-use.
7. Thiết kế funnel và journey completion cho service creation, provisioning và deployment.
8. Phân biệt completion, success, abandonment, blocked, retry và unknown.
9. Xây dựng event taxonomy, event schema, identity mapping và instrumentation.
10. Phân nhóm theo team, role, service class, capability, maturity và platform version.
11. Bảo vệ privacy, giảm dữ liệu nhạy cảm và tránh theo dõi cá nhân quá mức.
12. Kiểm tra chất lượng dữ liệu, attribution, deduplication và event ordering.
13. Thiết kế dashboard/metric tree kết hợp adoption, retention, task success, DX và guardrails.
14. Dùng cohort analysis, experiment và qualitative feedback để tìm nguyên nhân.
15. Biến số liệu thành quyết định sản phẩm, ưu tiên roadmap và hành động cải tiến.

## 2. Vì sao login và page view chưa chứng minh adoption?

Giả sử một portal có 1.000 developer được cấp quyền. Trong tháng:

- 800 người đăng nhập.
- 700 người xem trang chủ.
- 300 người mở service catalog.
- 120 người tạo service mới.
- 90 người hoàn tất tạo service và deploy staging.
- 40 người dùng lại self-service provisioning trong một hành trình khác.

Nếu báo cáo chỉ nói “80% developer active” dựa trên login, platform có vẻ được sử dụng rộng rãi. Nhưng chỉ 12% eligible developers hoàn thành một hành trình tạo service có giá trị trong tháng. Hai số đo trả lời hai câu hỏi khác nhau.

### 2.1. Activity không đồng nghĩa value

| Hành vi | Có thể đo gì? | Có đủ để kết luận adoption? |
| --- | --- | --- |
| Login | Có truy cập | Không |
| Page view | Có xem trang | Không |
| Search catalog | Có tìm kiếm | Chưa đủ |
| Mở template detail | Có cân nhắc | Chưa đủ |
| Submit service request | Bắt đầu hành trình | Chưa đủ |
| Service được tạo và catalog record Ready | Hoàn thành một tác vụ | Có thể là activation |
| Provision resource và dùng được | Nhận giá trị self-service | Có |
| Deploy qua golden path và runtime Ready | Hoàn thành delivery journey | Có |
| Quay lại dùng capability khi có nhu cầu tiếp theo | Repeat use/retention | Có, nếu cơ hội sử dụng được xác định |

### 2.2. Đo theo giá trị sản phẩm

IDP không phải mạng xã hội cần tối đa thời gian ở lại portal. Một trải nghiệm tốt có thể giúp developer hoàn thành tác vụ nhanh rồi rời đi. Do đó, session duration tăng có thể là dấu hiệu tốt hoặc xấu; phải đọc cùng completion, error và time-to-task.

### 2.3. Số liệu cần có ngữ cảnh

“Có 500 lần deploy” không cho biết:
- 500 deploy thành công hay có nhiều retry?
- 500 operation thuộc 500 service hay một service?
- Có bao nhiêu team đủ điều kiện dùng?
- Deploy qua IDP hay native pipeline bên ngoài?
- Có deploy vào production hay chỉ staging?
- Runtime có đạt Ready?
- Người dùng có phải nhờ platform operator thao tác hộ?

## 3. Từ điển metric: adoption, activation, retention và completion

| Khái niệm | Định nghĩa thực dụng trong IDP | Ví dụ |
| --- | --- | --- |
| **Eligible population** | Nhóm developer/team có nhu cầu và quyền sử dụng capability trong kỳ | Developers thuộc team đã onboard |
| **Reach** | Người dùng đã biết/đã truy cập sản phẩm | Mở portal |
| **Adoption** | Tỷ lệ eligible population thực sự dùng capability có giá trị | Dùng template để tạo service |
| **Activation** | Người dùng đạt first value event sau onboarding | Service đầu tiên được provision thành công |
| **Active use** | Có ít nhất một hành động có giá trị trong window | Hoàn thành deployment journey |
| **Repeat use** | Thực hiện tác vụ có giá trị lần nữa | Provision/deploy service khác |
| **Retention** | Cohort tiếp tục dùng trong các kỳ sau khi có cơ hội | Team quay lại dùng self-service trong tuần tiếp theo |
| **Journey start** | Bắt đầu một workflow được định nghĩa | Submit create-service request |
| **Journey completion** | Đạt điều kiện kết thúc của workflow | Service Ready và owner/catalog binding hợp lệ |
| **Task success rate** | Tỷ lệ journey đạt kết quả thành công | Completed / eligible started journeys |
| **Abandonment** | Journey bắt đầu nhưng không có completion trong thời hạn | Request bị bỏ dở |
| **Time to value** | Thời gian từ điểm bắt đầu đến kết quả có giá trị đầu tiên | Onboarding tới first deploy Ready |
| **Friction** | Bước lỗi, retry, chờ, hỗ trợ hoặc thao tác thủ công | Ticket để cấp quyền |
| **Capability adoption** | Mức sử dụng của một năng lực riêng | Golden path deployment |

### 3.1. Định nghĩa phải gắn với hành vi quan sát được

“Active developer” cần được mô tả bằng event cụ thể và điều kiện. Ví dụ: một developer được tính active trong tháng nếu họ là actor của ít nhất một self-service journey hoàn thành, hoặc một thao tác có giá trị được policy chấp nhận. Đừng đổi định nghĩa giữa các dashboard.

### 3.2. Một user có thể active nhưng team chưa adopted

Một người thử template không có nghĩa team đã chuyển workflow. Cần đo ở cả cấp cá nhân và team, tránh dùng một active champion để kết luận toàn team đã adoption.

### 3.3. Một team có thể adopted dù mỗi cá nhân dùng ít

Platform provisioning thường có tần suất thấp. Team có thể hoàn thành một service onboarding trong quý rồi không cần tạo service mới trong nhiều tháng. Không dùng DAU/MAU như KPI chính duy nhất cho tác vụ hiếm.

## 4. Xác định đơn vị đo và phạm vi phân tích

Trước khi tính metric, quyết định đơn vị phân tích:

| Đơn vị | Dùng để trả lời | Lưu ý |
| --- | --- | --- |
| Developer | Ai đang dùng capability? | Không dùng để xếp hạng cá nhân |
| Team | Team đã đưa golden path vào workflow chưa? | Xử lý team size/ownership changes |
| Service/component | Bao nhiêu service được quản lý qua IDP? | Một service có nhiều owner |
| Journey/operation | Tác vụ có hoàn tất không? | Cần unique journey ID |
| Capability | Template/provision/deploy nào được dùng? | So sánh các capability |
| Environment | Adoption ở staging/production? | Risk và permission khác nhau |
| Organization/business unit | Mức bao phủ toàn tổ chức | Tránh che khác biệt team |
| Cohort | Nhóm onboard cùng thời gian có tiếp tục dùng? | Cần cohort definition ổn định |

### 4.1. Chọn grain trước khi tổng hợp

Một event có thể được tính theo user, operation hoặc service. Nếu cộng cả ba, cùng một hành động có thể bị đếm nhiều lần. Bảng fact nên có grain rõ, ví dụ **một hàng cho một journey**, và event stream chi tiết được dùng để tái dựng các bước.

### 4.2. Actor khác beneficiary

Một platform engineer có thể tạo service thay cho developer; developer là beneficiary nhưng không phải actor thực hiện. Nếu chỉ đếm owner của service, có thể kết luận sai rằng developer tự phục vụ. Cần phân biệt:
- **Actor:** principal thực hiện hành động.
- **Requester:** người gửi yêu cầu.
- **Owner/beneficiary:** team/service nhận giá trị.
- **Executor:** machine identity thực hiện provisioning/deployment.

### 4.3. User identity và service identity

Automation chạy pipeline hàng ngày không phải một developer quay lại portal. Machine principal cần phân loại riêng; không cộng service accounts vào active developer counts.

## 5. Eligible population: mẫu số quyết định metric có ý nghĩa

Adoption rate thường được tính:

\[
\text{Adoption rate} =
\frac{\text{Eligible units with qualifying use in period}}
{\text{Eligible units in period}} \times 100\%
\]

Công thức đơn giản nhưng **eligible units** cần được định nghĩa. Ví dụ, developer chưa được cấp quyền production không nên nằm trong mẫu số của “production deployment capability adoption”, nhưng có thể nằm trong mẫu số của “service catalog adoption”.

### 5.1. Ví dụ mẫu số khác nhau

| Metric | Eligible population | Không nên tính vào mẫu số |
| --- | --- | --- |
| Catalog adoption | Developer/team được onboard và có nhu cầu tạo/own service | External users, bot identities, team chưa onboard |
| Template adoption | Team tạo service mới trong kỳ và có template phù hợp | Team không có nhu cầu tạo service |
| Provisioning adoption | Team có quyền và use case provisioning | Team chỉ dùng tài nguyên có sẵn, không cần provisioning |
| Production deploy adoption | Service/team được phép deploy production qua IDP | Service không có production target hoặc chưa được cấp quyền |
| Rollback capability usage | Release/incident có rollback use case | Không tính mọi service như thể đều cần rollback trong kỳ |

### 5.2. Eligibility phải được snapshot theo thời gian

Team có thể onboard giữa tháng, rời tổ chức, đổi owner hoặc mất quyền. Dùng trạng thái hiện tại để tính lại mẫu số của các tháng trước có thể làm lịch sử thay đổi. Lưu effective dates hoặc snapshot cohort.

### 5.3. Exclusion cần công khai

Nếu loại team không có nhu cầu hoặc service không có target production, ghi lý do. Đừng âm thầm loại những team adoption thấp để làm tỷ lệ đẹp hơn.

### 5.4. Tránh denominator inflation

Một người có thể thuộc nhiều team hoặc một service có nhiều owner. Chọn quy tắc:
- Unique developer theo canonical identity.
- Team theo stable team ID.
- Service theo canonical component ID.
- Nếu một người thuộc nhiều team, attribution theo team context của journey hoặc quy tắc primary team đã công bố.

## 6. Đo tỷ lệ sử dụng (adoption)

Adoption nên được đo theo capability và population phù hợp.

### 6.1. Developer adoption

\[
\text{Developer adoption} =
\frac{\text{Eligible developers with qualifying use}}
{\text{Eligible developers}} \times 100\%
\]

Qualifying use có thể là hoàn tất ít nhất một self-service journey trong kỳ. Nếu chỉ mở portal, đó là reach chứ chưa phải adoption.

### 6.2. Team adoption

\[
\text{Team adoption} =
\frac{\text{Eligible teams with qualifying use}}
{\text{Eligible teams}} \times 100\%
\]

Một team được coi adopted khi có service owner sử dụng capability theo golden path và kết quả được xác nhận. Có thể bổ sung ngưỡng coverage như phần lớn service mới của team được tạo qua IDP, nhưng ngưỡng phải phù hợp và được công bố.

### 6.3. Service coverage

\[
\text{IDP-managed service coverage} =
\frac{\text{Eligible services registered and managed through IDP}}
{\text{Eligible services}} \times 100\%
\]

Chỉ đăng ký catalog chưa chắc managed. Cần định nghĩa điều kiện, ví dụ ownership, deployment binding, operational metadata và lifecycle được đồng bộ.

### 6.4. Capability adoption

| Capability | Qualifying use gợi ý |
| --- | --- |
| Service catalog | Owner cập nhật metadata/ownership hoặc dùng catalog để khám phá service |
| Template | Tạo repository/service từ template và qua validation |
| Provisioning | Resource request được provision và Ready |
| Deployment | Deployment operation đạt trạng thái mục tiêu |
| Rollback | Rollback operation đạt recovery criteria |
| Policy self-service | Request được evaluate và người dùng giải quyết đúng requirement |
| Observability onboarding | Service có health profile/telemetry được xác nhận |
| Golden path | Journey create→provision→deploy hoàn thành theo chuẩn |

### 6.5. Adoption depth

Có thể phân biệt:
- **Registered:** service đã có catalog record.
- **Configured:** ownership, repo và bindings đã được thiết lập.
- **Operationalized:** có health, support và policy metadata.
- **Self-served:** team tự hoàn thành tác vụ qua platform contract.
- **Standardized:** service tiếp tục dùng golden path trong lifecycle.

Không gộp các cấp này thành một con số adoption duy nhất nếu chúng thể hiện mức trưởng thành khác nhau.

## 7. Active use: chọn window theo tần suất tác vụ

DAU, WAU và MAU có thể hữu ích cho portal discovery, nhưng với provisioning/deployment cần chọn window theo chu kỳ công việc.

| Window | Có thể phù hợp với | Hạn chế |
| --- | --- | --- |
| Daily | CI troubleshooting, frequent operational workflows | Quá ngắn cho service creation |
| Weekly | Deployment, catalog maintenance, team workflows | Không phản ánh tác vụ hiếm |
| Monthly | Provisioning, service onboarding | Che mất thay đổi ngắn hạn |
| Quarterly | New service creation, environment onboarding | Khó phản hồi nhanh |
| Per opportunity | Mỗi lần có nhu cầu tạo service/release | Cần nhận diện opportunity |

### 7.1. Không ép mọi capability thành MAU

Nếu team chỉ tạo service mỗi quý, MAU thấp có thể hoàn toàn bình thường. Đo adoption/retention theo **opportunity** và task completion phù hợp hơn.

### 7.2. Active use không chỉ là click

Qualifying event nên phản ánh kết quả hoặc bước có ý nghĩa. Ví dụ:
- **service.create.completed**.
- **resource.provision.ready**.
- **deployment.operation.ready**.
- **catalog.ownership.confirmed**.

Các event như **button.clicked** dùng để phân tích UX friction, không phải adoption chính.

### 7.3. Đếm unique actor và unique team riêng

Một developer deploy 50 lần trong tháng có thể là active user nhưng không phải 50 users. Báo cáo nên có:
- Unique developers.
- Unique teams.
- Unique services.
- Unique journeys.
- Number of operations.

Không dùng số operation thay số người dùng.

## 8. Activation: thời điểm người dùng nhận giá trị đầu tiên

Activation là mốc user/team hoàn thành một hành động chứng minh platform giúp họ làm được việc.

### 8.1. Activation event theo use case

| Persona/use case | First-value event gợi ý |
| --- | --- |
| Developer tạo service | Service record/repository được tạo và validation pass |
| Service owner onboard | Ownership, support route và deployment binding hợp lệ |
| Developer cấp resource | Resource provisioned và Ready |
| Developer deploy | Runtime observed revision đạt điều kiện |
| Team dùng golden path | Journey create→provision→deploy hoàn thành |
| Operator tìm service | Tìm đúng owner/runbook và mở được tài nguyên cần thiết |

### 8.2. Time to activation

\[
\text{Time to activation} =
t_{\text{first value}} - t_{\text{eligible/onboarding start}}
\]

Cần chọn start point: ngày team được onboard, ngày user được cấp quyền, hay lúc họ bắt đầu journey. Có thể đo cả hai:
- Onboarding-to-activation.
- Journey-start-to-completion.

### 8.3. Activation rate

\[
\text{Activation rate} =
\frac{\text{Eligible new users/teams reaching first value in window}}
{\text{Eligible new users/teams in cohort}} \times 100\%
\]

Cohort cần có đủ thời gian để kích hoạt; người mới onboard hôm qua không nên bị coi thất bại nếu activation window là 30 ngày.

### 8.4. Activation không đồng nghĩa retention

Một developer tạo service thành công một lần nhưng không quay lại khi có nhu cầu tiếp theo có thể đã activated nhưng chưa retained. Ngược lại, một service owner lâu năm có thể retained mà không tạo service mới.

## 9. Retention: người dùng quay lại khi có cơ hội phù hợp

Retention trả lời liệu user/team có tiếp tục nhận giá trị sau lần đầu hay không.

### 9.1. Cohort retention

Nhóm user/team theo thời điểm first value, sau đó theo dõi tỷ lệ có qualifying use ở các kỳ sau.

\[
\text{Retention}_{k} =
\frac{\text{Cohort members with qualifying use in period } k}
{\text{Cohort members eligible to be observed in period } k}
\times 100\%
\]

Cần xác định N-day/weekly/monthly retention và qualifying event trước khi tính.

### 9.2. Classic retention và rolling retention

- **Classic period retention:** user có qualifying use trong một kỳ cụ thể (ví dụ tuần 4).
- **Rolling retention:** user quay lại ở kỳ đó hoặc bất kỳ thời điểm sau đó.
- **Unbounded retention:** tỷ lệ cohort từng quay lại ít nhất một lần sau mốc ban đầu.

Các định nghĩa khác nhau tạo kết quả khác nhau. Dashboard phải ghi rõ.

### 9.3. Retention theo opportunity

Với capability tần suất thấp, đo:
- Team có nhu cầu tạo service mới có dùng IDP khi cơ hội xuất hiện?
- Release có đủ điều kiện có được thực hiện qua golden path?
- Resource request có được tự phục vụ thay vì ticket/manual?
- Service owner có tiếp tục duy trì metadata/health profile?

Một team không tạo service mới trong tháng không nhất thiết churn.

### 9.4. Repeat-use rate

\[
\text{Repeat-use rate} =
\frac{\text{Users/teams with 2+ qualifying journeys}}
{\text{Users/teams with at least 1 qualifying journey}}
\times 100\%
\]

Có thể đo trong 30/60/90 ngày sau first value. Tách **repeat use cùng service** và **reuse capability trên service khác**.

### 9.5. Churn cần định nghĩa cẩn thận

User nghỉ việc, chuyển team, không còn quyền hoặc không có cơ hội sử dụng không nên tự động coi là product churn. Cần phân loại:
- Inactive but eligible.
- No opportunity.
- Access removed.
- Team moved to another platform.
- Service retired.
- Unknown.

## 10. Cohort analysis: so sánh các nhóm theo thời điểm và bối cảnh

Cohort giúp trả lời onboarding/template/version nào tạo kết quả tốt hơn.

### 10.1. Cohort dimensions

- Tháng/tuần onboard.
- Team/organization unit.
- Developer persona/role.
- Service class: API, worker, batch, stateful.
- Template/version.
- Golden path/version.
- Platform feature release.
- Maturity level.
- Environment/capability.
- Region/tenant nếu policy cho phép.

### 10.2. Ví dụ retention table

| Cohort onboard | Week 0 | Week 1 | Week 2 | Week 3 | Week 4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tháng 1 | 100% | 72% | 65% | 61% | 58% |
| Tháng 2 | 100% | 80% | 74% | 69% | 66% |
| Tháng 3 | 100% | 84% | 77% | 73% | Chưa đủ thời gian |

Cohort mới chưa có đủ observation window phải đánh dấu **censored/incomplete**, không so sánh như đã có đầy đủ bốn tuần.

### 10.3. So sánh cohort cần kiểm soát thay đổi

Nếu cohort tháng 3 có nhiều team giàu kinh nghiệm hoặc template khác, retention cao hơn không nhất thiết do portal mới. Ghi lại các thay đổi về eligibility, onboarding, template và platform version.

### 10.4. Cohort nhỏ và privacy

Nhóm có rất ít người có thể bị nhận diện. Áp dụng minimum group size/aggregation threshold và không công bố bảng retention cá nhân cho quản lý.

## 11. Journey completion: đo công việc đầu-cuối

Journey là chuỗi bước hướng tới một kết quả có ý nghĩa. Một journey tốt có:
- Start event rõ.
- Các bước/branch được định nghĩa.
- Completion condition có thể xác minh.
- Timeout/abandonment rule.
- Failure/blocked states.
- Actor/beneficiary attribution.
- Unique journey/correlation ID.

### 11.1. Journey tạo service

~~~mermaid
flowchart TD
    START["Discover catalog"] --> SELECT["Choose template"]
    SELECT --> FORM["Complete service inputs"]
    FORM --> SUBMIT["Submit create request"]
    SUBMIT --> REPO["Repository created"]
    REPO --> CATALOG["Catalog record valid"]
    CATALOG --> OWNER["Owner/support metadata confirmed"]
    OWNER --> COMPLETE["Service creation complete"]
    SUBMIT --> BLOCK["Blocked / validation error"]
    REPO --> FAIL["Provisioning failed"]
~~~

Completion có thể là repository + catalog record + ownership valid. Nếu mục tiêu của journey là “service production-ready”, cần thêm provisioning, deployment và operational readiness. Đừng thay completion definition tùy theo dashboard.

### 11.2. Journey cấp tài nguyên

~~~mermaid
flowchart TD
    START["Select resource capability"] --> INPUT["Choose approved size/region"]
    INPUT --> REQUEST["Submit request"]
    REQUEST --> POLICY["Policy and quota check"]
    POLICY --> PROVISION["Provisioning operation"]
    PROVISION --> READY["Resource Ready"]
    READY --> CONNECT["Connection/identity verified"]
    CONNECT --> DONE["Resource usable"]
    POLICY --> DENY["Denied with next action"]
    PROVISION --> FAIL["Failed / retry / support"]
~~~

Một resource có status Ready nhưng developer không thể truy cập vì IAM chưa gắn đúng thì journey chưa hoàn thành theo định nghĩa “resource usable”.

### 11.3. Journey triển khai service

~~~mermaid
flowchart TD
    START["Choose verified artifact"] --> TARGET["Select environment"]
    TARGET --> REQUEST["Submit deployment request"]
    REQUEST --> GATE["Policy / approval"]
    GATE --> DESIRED["Desired state accepted"]
    DESIRED --> SYNC["Controller synced"]
    SYNC --> ROLLOUT["Rollout complete"]
    ROLLOUT --> HEALTH["Application health verified"]
    HEALTH --> DONE["Deployment journey complete"]
    GATE --> BLOCK["Blocked / approval pending"]
    SYNC --> ERROR["Sync/rollout failure"]
    HEALTH --> DEGRADED["Health degraded"]
~~~

### 11.4. Journey khác operation

Một journey có thể chứa nhiều operations: create repository, provision database, create deployment và update catalog. Đừng tính mỗi API call thành một completed journey. Dùng parent journey ID và child operation IDs.

## 12. Funnel: tìm bước làm người dùng rơi khỏi hành trình

Funnel đo tỷ lệ chuyển từ một bước sang bước tiếp theo.

\[
\text{Step conversion}_i =
\frac{\text{Unique journeys reaching step } i+1}
{\text{Unique journeys reaching step } i} \times 100\%
\]

\[
\text{Journey completion rate} =
\frac{\text{Unique journeys meeting completion criteria}}
{\text{Eligible started journeys}} \times 100\%
\]

### 12.1. Ví dụ funnel tạo service

| Bước | Unique journeys | Conversion từ bước trước |
| --- | ---: | ---: |
| Mở catalog | 500 | — |
| Chọn template | 350 | 70% |
| Submit request | 280 | 80% |
| Repository created | 260 | 92,9% |
| Catalog valid | 230 | 88,5% |
| First deployment Ready | 180 | 78,3% |

Tỷ lệ hoàn thành đến first deployment là 180/500 = 36% nếu mẫu số là catalog entrants; nhưng nếu journey start được định nghĩa tại submit request thì completion rate là 180/280 = 64,3%. Cả hai có thể hữu ích nhưng phải đặt đúng tên.

### 12.2. Denominator theo journey start

Không đưa page view vào mẫu số của journey bắt đầu khi submit request. Nếu funnel bắt đầu từ discovery, đó là discovery-to-completion conversion; nếu bắt đầu từ submit, đó là request-to-completion.

### 12.3. Branches và optional steps

Một số service không cần database; một số deploy không cần production approval. Funnel phải hỗ trợ branch/conditional steps, không đánh fail những bước không áp dụng.

### 12.4. Abandonment và timeout

Journey không hoàn thành trong 24 giờ có thể vẫn đang chờ approval; không nên gọi abandoned quá sớm. Đặt timeout theo workflow:
- UI form abandoned: có thể ngắn.
- Resource provisioning: theo SLO operation.
- Production approval: theo change workflow.
- Multi-step onboarding: theo nhiều ngày/tuần.

### 12.5. Conversion không giải thích nguyên nhân

Funnel cho biết người dùng rơi ở đâu, không tự nói vì sao. Cần kết hợp error reason, support tickets, interviews và qualitative feedback.

## 13. Đo task success, failure, blocked và recovery

Một journey không chỉ có success/fail.

| Outcome | Ý nghĩa | Metric liên quan |
| --- | --- | --- |
| Completed | Đạt điều kiện cuối | Completion rate |
| Failed | Backend xác nhận operation thất bại | Failure rate |
| Blocked | Policy/approval/quota ngăn tiến tiếp | Blocked rate |
| Abandoned | Không tiếp tục trong timeout | Abandonment rate |
| Cancelled | User/system hủy theo contract | Cancellation rate |
| Pending | Đang chờ async operation/approval | Pending age |
| Retried | Có lần thử lại | Retry rate |
| Recovered | Sau lỗi đã hoàn tất | Recovery rate |
| Unknown | Không xác minh được kết quả | Unknown/stale rate |
| Not applicable | Bước không thuộc journey | Không tính fail |

### 13.1. Blocked không luôn là lỗi sản phẩm

Policy chặn deployment vì thiếu approval có thể là hành vi đúng. Nhưng nếu developer không biết ai duyệt hoặc cần bằng chứng gì, UX có vấn đề. Đo blocked reason và time-to-resolution.

### 13.2. Retry có thể che friction

Nếu 90% journey cuối cùng thành công nhưng mỗi journey cần 5 lần retry, completion rate đẹp nhưng trải nghiệm kém. Theo dõi retries per journey, time lost và manual interventions.

### 13.3. Manual assistance rate

\[
\text{Manual assistance rate} =
\frac{\text{Journeys requiring human intervention}}
{\text{Eligible started journeys}} \times 100\%
\]

Human intervention có thể là ticket, chat/incident, operator thực hiện hộ hoặc admin approval ngoài workflow. Cần phân biệt approval được thiết kế với manual workaround ngoài golden path.

### 13.4. Self-service success

Một hành trình chỉ nên được tính là self-service khi user/authorized automation tự hoàn tất qua platform contract, không phải platform operator âm thầm làm phần chính rồi user chỉ nhận kết quả.

## 14. Event taxonomy: instrument hành trình có chủ đích

Event tracking cần phản ánh domain actions và lifecycle transitions, không phải mọi click.

### 14.1. Nhóm event gợi ý

| Domain | Event examples |
| --- | --- |
| Identity/onboarding | user.eligible, team.onboarded, access.granted |
| Catalog | catalog.search, component.viewed, owner.confirmed |
| Template | template.selected, template.validation.failed, service.create.requested, service.create.completed |
| Provisioning | resource.requested, resource.policy.denied, resource.provision.started, resource.provision.ready |
| Delivery | deployment.requested, deployment.approval.pending, deployment.sync.completed, deployment.rollout.ready |
| Health/operations | application.health.degraded, rollback.requested, rollback.recovered |
| Support | support.request.created, manual.assistance.started, manual.assistance.completed |
| Feedback | journey.feedback.submitted, developer.satisfaction.recorded |

### 14.2. Domain event khác UI event

- **button.clicked** là interaction telemetry.
- **service.create.requested** là intent.
- **service.create.completed** là domain outcome.
- **resource.provision.ready** là state transition được backend xác nhận.

Dùng UI events để tìm usability issues; dùng domain events để tính adoption/completion.

### 14.3. Event naming

Chọn convention ổn định: domain.object.action hoặc domain.action. Ghi schema version. Không đổi tên event theo label UI hoặc release copy.

### 14.4. Event source

Mỗi event cần source system:
- Portal frontend.
- IDP backend.
- Catalog service.
- Template engine.
- Provisioning controller.
- CI/CD/GitOps adapter.
- Runtime/monitoring.
- Support system.

Event quan trọng về completion nên phát từ backend/authority có thẩm quyền, không chỉ từ browser callback.

## 15. Event schema: đủ thông tin để phân tích mà không thu thập quá mức

Một event envelope minh họa:

~~~json
{
  "eventId": "evt-01JEXAMPLE0001",
  "eventName": "deployment.journey.completed",
  "schemaVersion": 2,
  "occurredAt": "2026-12-01T09:30:00Z",
  "ingestedAt": "2026-12-01T09:30:02Z",
  "source": "idp-deployment-adapter",
  "actor": {
    "principalType": "human",
    "pseudonymousId": "usr_8f12"
  },
  "beneficiary": {
    "teamId": "team_rentals"
  },
  "context": {
    "componentId": "cmp_booking_api",
    "environmentClass": "staging",
    "capability": "golden-path-deploy",
    "journeyId": "jny_42",
    "operationId": "op_981",
    "platformVersion": "2026.12"
  },
  "outcome": {
    "status": "completed",
    "reasonCode": null,
    "durationMs": 182000
  }
}
~~~

Đây là ví dụ schema. Tránh gửi source code, raw request payload, secret, customer data hoặc full personal identity vào analytics event.

### 15.1. Các field cốt lõi

- Event ID duy nhất.
- Event name/schema version.
- OccurredAt và ingestedAt.
- Source/system.
- Actor type và pseudonymous identifier nếu cần retention.
- Beneficiary/team context.
- Component/capability/environment class.
- Journey/operation correlation.
- Outcome/reason code.
- Duration hoặc timestamps cần thiết.
- Experiment/platform/template version khi có.

### 15.2. Không lưu tất cả field ở mọi event

Chỉ gửi dữ liệu cần cho metric/use case. Event catalog.search có thể không cần component owner; event deployment.journey.completed cần journey/operation/revision references để đối chiếu kết quả.

### 15.3. Schema evolution

Khi thêm/đổi field:
- Tăng schema version theo contract.
- Giữ backward compatibility trong supported window.
- Ghi nullable/optional semantics.
- Không đổi meaning của field cũ.
- Test consumer và metric definitions.
- Có migration/backfill strategy nếu cần.

## 16. Identity, attribution và chống đếm sai

### 16.1. Pseudonymous identity

Analytics có thể dùng stable pseudonymous user ID để đo cohort/retention mà không hiển thị tên cá nhân. Mapping sang identity thật chỉ được giữ trong hệ thống identity có quyền riêng, không đưa vào dashboard chung.

### 16.2. Actor và team attribution

Một developer có thể làm việc trong nhiều team. Event nên chứa team context của component/journey, không suy team chỉ từ profile hiện tại khi phân tích lịch sử.

### 16.3. Bot/service account

Phân loại principal:
- Human developer.
- Human operator.
- Service account.
- CI/CD automation.
- Platform controller.
- External integration.

Báo cáo developer adoption loại machine identities hoặc hiển thị riêng automation adoption.

### 16.4. Deduplication

Webhook/event có thể gửi trùng. Dùng event ID/idempotency/correlation để tránh đếm hai lần. Nếu một journey có 3 retry, đó vẫn là một journey với nhiều attempt.

### 16.5. Identity lifecycle

User có thể đổi email, team, employment status hoặc identity provider. Dùng stable internal subject ID/pseudonymous ID và effective-dated mappings. Không nối hai identity chỉ vì email giống nhau nếu không có authority.

## 17. Journey model và state transitions

Mỗi journey nên có state machine và completion contract.

~~~mermaid
stateDiagram-v2
    [*] --> Started
    Started --> InProgress
    InProgress --> Blocked: Policy/approval/quota
    Blocked --> InProgress: Requirement resolved
    InProgress --> Completed: Completion criteria met
    InProgress --> Failed: Terminal operation failure
    InProgress --> Cancelled: Explicit cancellation
    InProgress --> Abandoned: Timeout and no continuation
    InProgress --> Unknown: Source unavailable
    Unknown --> InProgress: Reconciled
    Unknown --> Completed: Authoritative completion confirmed
    Unknown --> Failed: Authoritative failure confirmed
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
    Abandoned --> [*]
~~~

### 17.1. Started event

Journey start phải phát một lần theo idempotency key hoặc canonical journey ID. Reload trang hoặc retry browser request không tạo journey mới nếu vẫn là cùng request.

### 17.2. Completion event

Completion được phát khi backend xác nhận tất cả required conditions. Ví dụ:
- Service create: repo created + catalog record valid.
- Provision: resource Ready + access/connection check.
- Deploy: target digest/config observed + rollout/health contract đạt.

### 17.3. Pending và blocked

Approval pending có thể kéo dài theo quy trình; không tự động tính abandonment sau một giờ. Ghi blocked reason, owner và time-to-unblock.

### 17.4. Reconciliation và late events

Một completion event có thể đến sau timeout event do queue delay. Dùng state transition guard, occurredAt/ingestedAt và authoritative query để sửa projection. Không để late event làm journey terminal sai.

## 18. Journey completion rate: công thức và ví dụ

Một công thức cơ bản:

\[
\text{Completion rate} =
\frac{\text{Unique eligible journeys completed within window}}
{\text{Unique eligible journeys started}}
\times 100\%
\]

Cần công bố:
- Journey start definition.
- Required completion criteria.
- Observation window.
- Exclusions.
- Treatment của pending/unknown/cancelled.
- Unit of count (journey, not event).
- Attribution rule.

### 18.1. Ví dụ

Trong tháng có 200 service-create journeys:
- 150 hoàn tất.
- 20 bị policy blocked và chưa giải quyết.
- 10 failed do backend.
- 8 cancelled bởi user.
- 7 pending trong window.
- 5 unknown vì mất event.

Nếu chỉ tính completed / started, completion = 75%. Nhưng cần phân tích:
- Backend failure = 5%.
- Policy blocked = 10%.
- User cancelled = 4%.
- Pending = 3,5%.
- Unknown = 2,5%.

Không nên loại blocked/pending/unknown khỏi mẫu số chỉ để tỷ lệ đẹp. Có thể báo thêm **resolved completion rate** cho cohort đủ observation window, nhưng giữ raw breakdown.

### 18.2. Window ảnh hưởng kết quả

Nếu provisioning thường mất 40 phút, window 15 phút sẽ đánh fail journeys bình thường. Nếu approval có SLA 2 ngày, window 1 giờ không phù hợp. Chọn window theo workflow SLO.

### 18.3. Completion time

Đo median và p75/p90, không chỉ average. Average có thể bị vài journey cực dài kéo lệch. Phân biệt:
- Active processing time.
- Queue/wait time.
- Human approval wait.
- External dependency wait.
- User think time nếu có thể đo mà không xâm phạm privacy.

### 18.4. Time to completion của completed-only có bias

Nếu chỉ đo các journey đã hoàn tất, các journey bị kẹt lâu biến mất khỏi metric. Báo thêm pending age/abandonment/failure và survival/time-to-event analysis khi phù hợp.

## 19. Retention matrix và opportunity-aware retention

Một retention matrix theo cohort có thể hữu ích cho capability dùng thường xuyên. Nhưng IDP cần điều chỉnh cho workflow không phát sinh hàng tuần.

### 19.1. Opportunity-based retention

Định nghĩa opportunity, ví dụ:
- Team có một service mới cần tạo.
- Service cần resource mới.
- Có release đủ điều kiện để deploy.
- Có incident cần rollback.
- Component cần owner/health metadata review.

Sau đó đo **platform usage among eligible opportunities**:

\[
\text{Opportunity adoption} =
\frac{\text{Eligible opportunities completed through IDP}}
{\text{Eligible opportunities observed}} \times 100\%
\]

Mẫu số phải đến từ nguồn độc lập/có thẩm quyền nếu có thể. Nếu chỉ đếm cơ hội được IDP ghi nhận, những workflow đi ngoài platform sẽ biến mất khỏi mẫu số.

### 19.2. Repeat usage theo capability

Team có thể retained ở service catalog nhưng không dùng template nữa; có thể dùng deploy golden path thường xuyên nhưng chưa cần provisioning. Tính retention riêng theo capability, rồi có thể xây view tổng hợp.

### 19.3. Dormancy khác churn

- **Dormant:** chưa dùng trong window nhưng vẫn eligible.
- **Churned:** đã rời platform hoặc chuyển sang workflow khác theo bằng chứng.
- **No opportunity:** không phát sinh tác vụ phù hợp.
- **Unknown:** thiếu telemetry/identity mapping.

Không gọi team dormant là churned nếu không biết nhu cầu của họ.

## 20. Segmentation: xem nhóm nào được hưởng lợi và nhóm nào bị mắc kẹt

Các dimension hữu ích:

| Dimension | Câu hỏi |
| --- | --- |
| Team/business unit | Team nào adoption thấp/cao? |
| Persona | Developer, service owner, operator, approver có journey khác nhau? |
| Service class | API, worker, batch, stateful có completion khác nhau? |
| Capability | Template, provisioning, deploy, rollback, catalog nào có friction? |
| Template/version | Version nào activation và completion tốt hơn? |
| Platform version | Release IDP nào cải thiện task success? |
| Maturity | Team mới onboard so với team mature |
| Environment | Development, staging, production |
| Risk class | Policy/approval ảnh hưởng journey ra sao? |
| Region/tenant | Có khác biệt hạ tầng/quyền/latency? |
| Journey outcome | Completed, blocked, failed, pending, abandoned, unknown |

### 20.1. Tránh leaderboard cá nhân

Dashboard adoption nên hỗ trợ product improvement, không tạo bảng xếp hạng developer. Dùng aggregation cấp team/capability; cá nhân chỉ dùng trong hỗ trợ tác vụ có quyền và purpose rõ.

### 20.2. Team size matters

Team 3 người và team 80 người không nên được so bằng số lượng event tuyệt đối. Dùng rate/eligible opportunities, đồng thời hiển thị sample size.

### 20.3. Simpson's paradox

Tỷ lệ tổng có thể tăng dù mọi nhóm đều giảm nếu tỷ trọng team thay đổi. Luôn xem phân nhóm và cohort, không chỉ tổng organization.

### 20.4. Small samples

Với team có ít journey, một sự cố đơn lẻ có thể làm completion rate thay đổi lớn. Hiển thị confidence/volume và tránh kết luận mạnh từ mẫu quá nhỏ.

## 21. Metric tree: từ mục tiêu sản phẩm tới chỉ số hành động

Một metric tree tham khảo:

~~~mermaid
flowchart TD
    NORTH["Developer work completed safely through IDP"]
    NORTH --> ADOPT["Adoption"]
    NORTH --> RETAIN["Retention / repeat use"]
    NORTH --> COMPLETE["Journey completion"]
    NORTH --> TIME["Time to value"]
    NORTH --> QUALITY["Quality and guardrails"]
    ADOPT --> A1["Eligible developers/teams using capability"]
    ADOPT --> A2["Service coverage / golden-path share"]
    RETAIN --> R1["Cohort retention"]
    RETAIN --> R2["Opportunity adoption"]
    COMPLETE --> C1["Task success / funnel conversion"]
    COMPLETE --> C2["Blocked, failed, abandoned, unknown"]
    TIME --> T1["Onboarding-to-first-value"]
    TIME --> T2["Journey p50/p90 duration"]
    QUALITY --> Q1["Manual assistance / retries"]
    QUALITY --> Q2["Policy violations / false success"]
    QUALITY --> Q3["Runtime health / recovery"]
~~~

### 21.1. North Star không phải một số duy nhất cho mọi quyết định

Một north-star có thể là **tỷ lệ eligible developer journeys hoàn thành qua golden path với guardrails đạt**. Nhưng để cải tiến, vẫn cần các metric thành phần. Một số tổng hợp không thay thế dashboard chuyên sâu.

### 21.2. Guardrail metrics

Khi adoption/completion tăng, theo dõi:
- Policy bypass/violation.
- Production incidents.
- False Ready/false success.
- Rollback/forward-fix rate.
- Security findings.
- Manual intervention.
- Developer satisfaction.

Tăng completion bằng cách bỏ gate không phải cải thiện sản phẩm.

### 21.3. Metric owner

Mỗi metric cần owner chịu trách nhiệm về:
- Definition.
- Source data.
- Quality checks.
- Dashboard.
- Review cadence.
- Threshold/action.
- Change log.

## 22. Event instrumentation trong IDP architecture

Một pipeline telemetry tham khảo:

~~~mermaid
flowchart LR
    PORTAL["Portal interactions"] --> COLLECT["Event collector"]
    IDP["IDP backend domain events"] --> COLLECT
    CATALOG["Catalog/template services"] --> COLLECT
    PROV["Provisioning controllers"] --> COLLECT
    CD["CI/CD/GitOps adapters"] --> COLLECT
    SUPPORT["Support/workflow systems"] --> COLLECT
    COLLECT --> VALIDATE["Schema validation + privacy filter"]
    VALIDATE --> BUS["Event bus"]
    BUS --> WAREHOUSE["Analytics warehouse"]
    WAREHOUSE --> MODEL["Metric models / cohorts / funnels"]
    MODEL --> DASH["Dashboards / alerts"]
    MODEL --> RESEARCH["Product research / experiments"]
~~~

### 22.1. Domain source ưu tiên

Completion, resource Ready và deployment Ready nên lấy từ domain backend/runtime authority. Frontend event có ích cho:
- Form interactions.
- Search terms đã được privacy-filter.
- Validation feedback.
- Help-link use.
- Navigation friction.

Không dùng browser event để xác nhận resource đã provision hoặc deployment đã thành công.

### 22.2. Correlation

Giữ journeyId xuyên suốt các operations. Có thể có:
- requestId cho API call.
- operationId cho backend task.
- deploymentId cho resource.
- journeyId cho parent workflow.
- traceId cho distributed trace.

Không dùng trace ID thay journey ID nếu trace chỉ bao phủ một request.

### 22.3. Event loss và reconciliation

Không thể giả định mọi event đều được gửi đúng một lần. Dùng outbox/transactional event pattern nếu phù hợp, idempotent consumers và periodic reconciliation từ domain records. Nếu completion event thiếu, query source có thẩm quyền trước khi đánh dấu journey failed.

## 23. Data quality: metric chỉ đáng tin khi event đáng tin

Các kiểm tra cơ bản:

- Schema validation và version compatibility.
- Required fields/null semantics.
- Event ID uniqueness.
- Timestamp validity/timezone.
- Duplicate and late events.
- Journey state transition validity.
- Identity/team mapping coverage.
- Bot/service-account classification.
- Eligible population snapshot.
- Missing source/operation references.
- Reconciliation counts với backend records.
- Metric model tests và backfill controls.

### 23.1. Freshness

Dashboard phải hiển thị dữ liệu cập nhật đến thời điểm nào. Event ingestion lag có thể khiến completion rate trong ngày thấp giả. Không so số liệu hôm nay với tháng trước nếu window chưa đủ và data chưa ổn định.

### 23.2. Completeness

Đối chiếu số service provisioned trong backend với số resource.provision.ready trong warehouse. Nếu chênh lệch lớn, adoption metric không đáng tin.

### 23.3. Duplicate

Một webhook retry không được làm adoption tăng gấp đôi. Dedupe theo event ID; journey completion chỉ được ghi một lần theo state machine/canonical journey.

### 23.4. Late and out-of-order

Một operation có thể Completed ở backend nhưng event đến sau timeout. Dùng authoritative source, occurrence time và ingestion time. Đừng kết luận abandoned trước khi hết reconciliation window.

### 23.5. Backfill và metric versioning

Khi sửa logic metric, ghi version và backfill theo policy. Không silently thay lịch sử dashboard; người đọc cần biết vì sao số tháng trước thay đổi.

## 24. Privacy và ethical analytics cho developer platform

Đo sản phẩm nội bộ vẫn phải tôn trọng quyền riêng tư. Dữ liệu hành vi developer có thể bị dùng sai thành giám sát năng suất cá nhân nếu không có governance.

### 24.1. Data minimization

Thu thập những gì cần để trả lời câu hỏi sản phẩm:
- Event name, outcome, capability.
- Pseudonymous actor ID khi cần retention.
- Team/service context.
- Duration/reason code.
- Platform/template version.

Tránh:
- Nội dung source code.
- Raw command output.
- Secret/token.
- Customer/production payload.
- Keystrokes hoặc screen recordings.
- Nội dung chat/terminal không cần thiết.
- Exact location hoặc dữ liệu cá nhân không liên quan.

### 24.2. Purpose limitation

Nêu rõ analytics dùng để cải thiện IDP, phát hiện friction và reliability. Không tái sử dụng để đánh giá hiệu suất cá nhân hoặc xếp hạng developer nếu chưa có governance/notice/authority phù hợp.

### 24.3. Pseudonymization và access

Dùng stable pseudonymous IDs; mapping identity thật giữ trong identity system với quyền hạn chế. Dashboard mặc định aggregate theo nhóm đủ lớn. Truy cập raw event cần purpose và audit.

### 24.4. Retention policy

Định nghĩa thời hạn cho:
- Raw events.
- Aggregated metrics.
- Pseudonymous identity mapping.
- Support correlation.
- Security/audit events.

Các loại dữ liệu có yêu cầu retention khác nhau; không giữ raw behavioral data vô hạn.

### 24.5. Small group disclosure

Nếu một team chỉ có 2 người, metric cá nhân có thể suy ra. Áp minimum cohort size, suppression hoặc aggregation. Không hiển thị chi tiết cá nhân trên dashboard organization-wide.

## 25. Qualitative feedback: vì sao người dùng không hoàn thành?

Quantitative funnel chỉ cho biết điểm rơi. Kết hợp:
- Short in-product feedback sau journey.
- Developer interviews.
- Usability sessions.
- Support ticket themes.
- Office hours/platform community.
- Incident retrospectives.
- Open-text comments được xử lý/redact phù hợp.

### 25.1. Câu hỏi feedback tốt

Sau khi hoàn thành:
- “Bước nào mất nhiều thời gian nhất?”
- “Bạn có phải nhờ người khác hỗ trợ không?”
- “Bạn có hiểu trạng thái hiện tại và bước tiếp theo không?”

Sau khi thất bại/bị block:
- “Lý do bị chặn có rõ không?”
- “Bạn có biết ai có thể giúp không?”
- “Bạn đã thử cách nào để tiếp tục?”

Tránh hỏi leading question như “Bạn có thích portal mới tuyệt vời này không?”.

### 25.2. Feedback sampling

Không hỏi sau mọi event; có thể sampling theo journey outcome và giới hạn tần suất. Nếu chỉ hỏi người hoàn thành, sẽ bỏ qua nhóm gặp friction nặng.

### 25.3. Kết hợp evidence

Một funnel rơi ở bước approval có thể do:
- Không biết approver.
- Approval SLA dài.
- Policy yêu cầu evidence thiếu.
- Backend approval API chậm.
- Người dùng không thực sự cần production.

Phỏng vấn, reason codes và operation timestamps giúp phân biệt.

## 26. Dashboard cho adoption, retention và journey completion

Một dashboard cấp sản phẩm có thể có các khu vực:

### 26.1. Adoption overview

- Eligible developers/teams.
- Active adopters theo qualifying events.
- Adoption rate theo capability.
- Service coverage và golden-path share.
- New activation và time-to-first-value.
- Population exclusions/eligibility changes.

### 26.2. Retention/cohort

- Cohort by first value date.
- Week/month retention.
- Repeat-use rate.
- Opportunity adoption.
- Dormant/no-opportunity/access-removed breakdown.
- Cohort sample size và observation completeness.

### 26.3. Journey funnel

- Started/completed/blocked/failed/pending/abandoned/unknown.
- Conversion theo bước.
- p50/p90 duration.
- Retry/manual assistance.
- Top reason codes và support routes.
- Branch/optional step handling.

### 26.4. Guardrails and DX

- Policy violations/bypass.
- Runtime health and deployment success.
- False success/unknown/stale.
- Support tickets per 100 journeys.
- Developer satisfaction.
- Data freshness/completeness.

### 26.5. Ví dụ dashboard summary

| Metric | Kỳ này | Kỳ trước | Diễn giải |
| --- | ---: | ---: | --- |
| Eligible teams | 40 | 38 | Population tăng |
| Teams with qualifying use | 28 | 23 | 5 team mới sử dụng |
| Team adoption | 70% | 60,5% | Tăng 9,5 điểm % |
| Service-create completion | 64% | 61% | Cải thiện nhẹ |
| Provisioning p90 | 18 phút | 24 phút | Chờ backend giảm |
| Production deploy journeys completed | 82% | 85% | Giảm; cần phân tích policy/approval |
| Manual assistance rate | 22% | 27% | Ít phải nhờ hỗ trợ hơn |
| Repeat use within 60 days | 58% | 55% | Tăng nhẹ |
| Stale/unknown status | 3,2% | 1,8% | Tăng; data quality concern |

Số liệu minh họa. Không nên diễn giải một metric đơn lẻ như bằng chứng nhân quả.

## 27. Đặt mục tiêu và ngưỡng không tạo hành vi xấu

### 27.1. Target theo maturity

Một platform mới có thể ưu tiên activation và first journey success. Platform mature có thể tập trung opportunity adoption, service coverage, self-service share và giảm manual interventions.

### 27.2. Target theo capability

Template creation, production deployment và rollback có tần suất/risk khác nhau. Không dùng cùng target adoption hoặc retention cho tất cả.

### 27.3. Tránh vanity metrics

- Số login tăng.
- Số page views tăng.
- Số template tạo ra tăng nhưng không ai dùng.
- Số service catalog records tăng nhưng ownership stale.
- Số deploy clicks tăng dù operation fail.
- Session duration dài hơn.

Những số liệu này có thể hữu ích để chẩn đoán, nhưng không phải kết quả cuối.

### 27.4. Tránh gaming

Nếu đặt KPI “100% team dùng template”, team có thể tạo service giả hoặc chọn template rồi bỏ dở. Đặt target trên **completed useful journeys** và quality guardrails, có audit/validation.

### 27.5. Baseline trước khi đặt target

Đo baseline, kiểm tra data quality, phân nhóm theo maturity và xác định khoảng thời gian đủ dài. Không đặt target tăng 20% khi denominator hoặc event definition còn thay đổi.

## 28. Experimentation: kiểm tra thay đổi UX có thực sự cải thiện kết quả

Có thể thử:
- Simplify template selection.
- Cải thiện error messages.
- Thêm preview/diff trước provisioning.
- Hiển thị approver owner.
- Cung cấp progress timeline.
- Gợi ý next action theo reason code.
- Tự động điền metadata từ catalog.
- Rút gọn form nhưng giữ guardrails.

### 28.1. Hypothesis rõ

“Hiển thị owner/next action ngay khi request bị blocked sẽ tăng tỷ lệ blocked journeys được giải quyết trong 1 ngày và giảm support tickets.”

### 28.2. Primary và guardrail metrics

Primary:
- Blocked-to-resolved conversion.
- Time-to-unblock.

Guardrails:
- Policy bypass.
- Incorrect approvals.
- Production incident rate.
- Privacy exposure.
- User confusion/negative feedback.

### 28.3. Experiment unit

Randomize theo team hoặc cohort nếu người trong cùng team chia sẻ workflow. Randomize từng user có thể gây contamination khi họ hỗ trợ nhau. Với platform change ảnh hưởng mọi người, có thể dùng staged rollout/time-based comparison.

### 28.4. Không kết luận nhân quả từ before/after đơn giản

Seasonality, team onboarding, release freeze, outage hoặc thay đổi policy có thể ảnh hưởng. Dùng control group hoặc phân tích cohort phù hợp nếu có thể; ghi limitations.

### 28.5. Sample size và significance

IDP có thể có lượng journey thấp. Không cần ép A/B test cho mọi thay đổi; usability test/interview có thể phù hợp hơn. Khi dùng statistical test, báo sample size, confidence interval và practical significance.

## 29. Attribution: platform đã tạo ra giá trị gì?

Một team có thể hoàn thành deploy nhanh hơn sau khi onboard IDP, nhưng còn nhiều yếu tố khác:
- CI runner được nâng cấp.
- Service architecture được đơn giản hóa.
- Team có thêm senior engineer.
- Change approval policy thay đổi.
- Cloud region được cải thiện.
- Release frequency thay đổi.

Không gán toàn bộ cải thiện cho portal chỉ vì xảy ra sau khi launch.

### 29.1. Before/after có kiểm soát

So sánh nhóm đã onboard với nhóm tương đồng chưa onboard, nếu có. Điều chỉnh theo service class, maturity, criticality và workload.

### 29.2. Contribution vs causation

Có thể nói IDP **đóng góp** vào giảm provisioning wait nếu event data cho thấy operation được tự phục vụ; nhưng để khẳng định IDP gây ra toàn bộ giảm lead time cần thiết kế đánh giá nhân quả mạnh hơn.

### 29.3. Qualitative triangulation

Kết hợp metric, interview và ticket analysis. Nếu completion tăng nhưng developer satisfaction giảm, cần tìm friction bị che bởi automation hoặc chất lượng output.

## 30. Governance của metric definitions

Một metric registry nên lưu:

~~~yaml
apiVersion: analytics.idp.example/v1
kind: MetricDefinition
metadata:
  id: team-adoption-rate
spec:
  description: "Tỷ lệ team đủ điều kiện có ít nhất một qualifying journey trong kỳ."
  entity: team
  numerator:
    event: journey.completed
    uniqueBy: beneficiary.teamId
    qualifyingCapabilities:
      - service-create
      - resource-provision
      - golden-path-deploy
  denominator:
    source: team-eligibility-snapshot
    filter: eligible == true
  window: calendar-month
  exclusions:
    - bot-only activity
    - team not onboarded
  owner: team-platform-product
  version: 2
  privacyClass: aggregated-internal
~~~

Đây là schema minh họa. Mỗi metric cần:
- Name/description.
- Formula.
- Grain/entity.
- Numerator/denominator.
- Event/source.
- Window/cohort.
- Exclusions.
- Owner.
- Version/effective date.
- Data quality checks.
- Privacy classification.
- Dashboard/decision it supports.

### 30.1. Metric versioning

Nếu qualifying event thay đổi từ “request submitted” sang “journey completed”, metric cũ và mới không thể so trực tiếp nếu không backfill. Tạo version mới hoặc ghi rõ break in series.

### 30.2. Ownership

Product/platform team sở hữu ý nghĩa metric; data/analytics team có thể sở hữu model pipeline; domain owners xác nhận event semantics. Không để dashboard author tự thay công thức không review.

### 30.3. Data contract

Event producers và analytics consumers cần contract: field meaning, schema compatibility, latency, retention và quality SLA. Khi producer đổi state names, consumer phải được thông báo.

## 31. Common failure modes và cách xử lý

| Failure mode | Tác động | Cách xử lý |
| --- | --- | --- |
| Login được tính là adoption | Thổi phồng usage | Qualifying domain events |
| Denominator thiếu eligible population | Rate sai | Eligibility snapshot/source |
| Team size khác nhau | So sánh lệch | Rate + volume + segmentation |
| Bot tính là developer | Adoption giả | Principal classification |
| Event duplicate | Đếm trùng | Event ID/dedupe |
| Completion chỉ từ frontend | False success | Backend authoritative event |
| Journey ID bị mất | Không nối được funnel | Correlation contract |
| Pending bị tính abandoned sớm | Completion thấp giả | Workflow-specific timeout |
| Unknown bị tính failed | Sai trách nhiệm | Separate unknown/stale |
| Manual workaround không được ghi | Self-service adoption giả | Capture intervention event |
| Cohort chưa đủ thời gian | Retention thấp giả | Censor/incomplete cohort |
| No opportunity bị tính churn | Retention sai | Opportunity-aware model |
| Identity/team mapping đổi | Lịch sử biến động | Effective-dated mapping |
| Một metric gộp mọi capability | Không biết chỗ cần cải thiện | Capability-specific metrics |
| Small team bị nhận diện | Privacy risk | Minimum group size |
| Dashboard freshness thấp | Quyết định sai | Freshness/completeness indicators |
| Metric formula đổi âm thầm | Mất khả năng so sánh | Metric versioning |
| A/B contamination | Kết luận sai | Team-level randomization |
| Before/after gán nhân quả | Overclaim impact | Control/cohort/triangulation |
| Completion tăng nhờ bỏ gate | Risk tăng | Guardrail metrics |
| Chỉ hỏi user thành công | Bỏ qua pain points | Sample failed/blocked journeys |
| Session time được tối ưu | UX tệ hơn | Task success/time-to-value |
| Catalog record được tính managed | Coverage giả | Operationalized criteria |

## 32. Bài thực hành: xây dựng metric framework cho IDP

**Bối cảnh:** IDP của Rental App phục vụ 40 team, 500 developer và 180 service components. Có các capability: service catalog, template, resource provisioning, deployment và rollback. Một số team mới onboard, một số team chỉ có service ổn định ít thay đổi; một số team có nhiều production releases mỗi tuần.

Trong tháng vừa rồi:
- 320 developer đăng nhập.
- 220 developer mở catalog.
- 90 developer là actor của ít nhất một qualifying journey.
- 28/40 team có qualifying use.
- 160 service được catalog đăng ký; 110 service có ownership, deployment binding và health profile hợp lệ.
- 200 service-create journeys started, 150 completed.
- 120 resource-provision journeys started, 96 resource usable.
- 100 deployment journeys started, 82 đạt rollout/health criteria.
- 35 journeys cần manual assistance.
- 12 teams chưa có opportunity tạo service hoặc provision resource trong kỳ.

### 32.1. Nhiệm vụ A — Định nghĩa adoption

1. Tính developer adoption theo qualifying journey.
2. Tính team adoption.
3. Tính operationalized service coverage.
4. Giải thích vì sao 320 login không phải adoption rate.
5. Xác định eligible population cho production deployment adoption.
6. Phân loại machine accounts và operator-assisted activity.

### 32.2. Nhiệm vụ B — Journey completion

1. Tính service-create completion rate.
2. Tính resource provisioning completion rate.
3. Tính deployment journey completion rate.
4. Tính manual assistance rate trên tổng journey started (nếu 35 unique journeys).
5. Đề xuất timeout riêng cho create/provision/deploy.
6. Phân biệt blocked, pending, failed và unknown.

### 32.3. Nhiệm vụ C — Retention/cohort

1. Định nghĩa first-value event cho developer và team.
2. Chọn cohort window cho onboarding.
3. Thiết kế weekly/monthly retention cho deployment capability.
4. Đề xuất opportunity-based retention cho service creation.
5. Phân loại 12 team không có opportunity.
6. Nêu rủi ro privacy khi dashboard hiển thị team nhỏ.

### 32.4. Nhiệm vụ D — Instrumentation và governance

1. Thiết kế event schema có actor, beneficiary, journeyId, operationId và outcome.
2. Xác định event nào phải phát từ backend.
3. Định nghĩa metric registry cho team adoption.
4. Thiết kế deduplication và late-event reconciliation.
5. Chọn 5 dashboard metrics và 3 guardrails.
6. Viết hypothesis cho thay đổi UX giúp giảm manual assistance.

### 32.5. Đáp án định hướng

- Developer adoption = 90/500 = **18%** nếu cả 500 developer đều eligible cho các qualifying capabilities trong kỳ; nếu không, cần mẫu số eligibility theo capability.
- Team adoption = 28/40 = **70%**, với giả định 40 team đều eligible.
- Operationalized service coverage = 110/160 = **68,75%** nếu 160 service đều thuộc population được quản lý.
- Service-create completion = 150/200 = **75%**.
- Resource provisioning usable completion = 96/120 = **80%**.
- Deployment completion = 82/100 = **82%**.
- Manual assistance rate = 35/420 = **8,33%** nếu ba nhóm journey là unique và không overlap; nếu overlap, cần dedupe theo journey ID trước khi tính.
- 12 team không có opportunity nên không mặc định là churn; tách no-opportunity.
- Login/catalog views đo reach/discovery; qualifying completion đo adoption.
- Retention cần cohort theo first value và opportunity window; không ép service creation thành DAU/MAU.

## 33. Câu hỏi tự kiểm tra

**Câu 1.** Login vào portal có đủ để tính adoption?  
**Đáp án:** Không. Cần qualifying action có giá trị.

**Câu 2.** Tại sao cần eligible population?  
**Đáp án:** Để mẫu số chỉ gồm người/team có nhu cầu và quyền sử dụng capability.

**Câu 3.** Một developer tạo service thành công một lần đã retained chưa?  
**Đáp án:** Chưa thể kết luận. Đó có thể là activation; retention cần quay lại khi có cơ hội phù hợp.

**Câu 4.** DAU có phải KPI chính cho provisioning?  
**Đáp án:** Không nhất thiết; provisioning có tần suất thấp, cần opportunity-based measurement.

**Câu 5.** Một team có một champion dùng portal có nghĩa toàn team adopted?  
**Đáp án:** Không. Cần team-level workflow/service coverage.

**Câu 6.** Có nên tính bot/service account vào developer adoption?  
**Đáp án:** Không; báo riêng automation adoption.

**Câu 7.** Funnel completion denominator nên bắt đầu từ đâu?  
**Đáp án:** Theo journey start definition; discovery funnel khác request-to-completion funnel.

**Câu 8.** Policy blocked có phải backend failure?  
**Đáp án:** Không. Blocked là outcome riêng; cần đo time-to-unblock và clarity.

**Câu 9.** Unknown có nên tính Failed?  
**Đáp án:** Không. Cần reconciliation hoặc báo riêng.

**Câu 10.** Retry có làm tăng số journey?  
**Đáp án:** Không. Một journey có thể có nhiều attempts.

**Câu 11.** Vì sao cần actor và beneficiary?  
**Đáp án:** Để biết ai thao tác và team/service nào nhận giá trị.

**Câu 12.** Một team không tạo service trong tháng có churn?  
**Đáp án:** Không nhất thiết; có thể không phát sinh opportunity.

**Câu 13.** Retention matrix cohort mới thiếu tuần 4 nên xử lý thế nào?  
**Đáp án:** Đánh dấu incomplete/censored, không so như cohort đủ thời gian.

**Câu 14.** Event frontend click có thể xác nhận deployment Ready?  
**Đáp án:** Không. Cần backend/CD/runtime authority.

**Câu 15.** Vì sao cần event ID và journey ID?  
**Đáp án:** Event ID chống duplicate; journey ID nối các bước của một workflow.

**Câu 16.** Tăng session duration có luôn là tốt?  
**Đáp án:** Không. Có thể người dùng đang mắc kẹt.

**Câu 17.** Team nhỏ có thể bị nhận diện qua dashboard không?  
**Đáp án:** Có. Cần minimum group size/aggregation.

**Câu 18.** Adoption tăng sau khi launch chứng minh IDP gây ra cải thiện?  
**Đáp án:** Không. Cần kiểm soát yếu tố khác và triangulate.

**Câu 19.** Completion tăng nhờ bỏ production approval có phải thành công?  
**Đáp án:** Không nếu guardrail bị vi phạm; phải theo dõi safety metrics.

**Câu 20.** Metric definition có cần version?  
**Đáp án:** Có. Thay event/denominator/formula ảnh hưởng khả năng so sánh lịch sử.

## 34. Checklist đo adoption, retention và journey completion

- [ ] Adoption, reach, activation, active use, retention và completion được định nghĩa riêng.
- [ ] Eligible population và exclusions có nguồn, owner và effective dates.
- [ ] Metric grain rõ: developer, team, service, journey hay operation.
- [ ] Actor, requester, beneficiary và executor được phân biệt.
- [ ] Bot/service accounts không bị tính thành developer.
- [ ] Qualifying use dựa trên domain outcome, không chỉ login/page view.
- [ ] Activation có first-value event và observation window.
- [ ] Retention có cohort/window/definition được công bố.
- [ ] Opportunity-aware retention phù hợp với tác vụ tần suất thấp.
- [ ] No-opportunity/access-removed/dormant/churned được phân loại.
- [ ] Journey có start, required steps, completion, timeout và terminal states.
- [ ] Funnel denominator khớp journey start definition.
- [ ] Completed/blocked/failed/pending/cancelled/abandoned/unknown tách riêng.
- [ ] Retry và manual assistance được đo.
- [ ] Completion event đến từ backend/domain authority.
- [ ] Event schema có ID, schema version, source, timestamps, actor/beneficiary, journey/operation.
- [ ] Correlation/deduplication và late-event reconciliation được triển khai.
- [ ] Data freshness/completeness và identity mapping được kiểm tra.
- [ ] Cohort segmentation có sample size và observation completeness.
- [ ] Dashboard không xếp hạng cá nhân hoặc lộ nhóm nhỏ.
- [ ] Privacy purpose, minimization, access và retention được định nghĩa.
- [ ] Metric definitions có owner, version và data contract.
- [ ] Qualitative feedback bao gồm cả failed/blocked journeys.
- [ ] Experiment có hypothesis, primary metric và guardrails.
- [ ] Attribution không khẳng định nhân quả từ before/after đơn giản.
- [ ] Adoption/completion tăng phải đi cùng quality/security/reliability guardrails.
- [ ] Metrics dẫn tới action owner, review cadence và cải tiến sản phẩm.
- [ ] STEP 4/readback không đồng nghĩa analytics đã triển khai hoặc QA học thuật.

## 35. Tổng kết

**Đo tỷ lệ sử dụng, người dùng quay lại và mức hoàn thành hành trình** là đo xem IDP có giúp developer hoàn thành công việc thật hay không. Adoption cần mẫu số eligible population và qualifying use; activation xác định thời điểm nhận giá trị đầu tiên; retention theo dõi cohort tiếp tục dùng khi có cơ hội; journey completion đo kết quả đầu-cuối thay vì một chuỗi click.

Để metric đáng tin, cần xác định grain, actor/beneficiary, event source, journey ID, outcome, timeout và denominator. Domain events từ catalog, provisioning, CI/CD và runtime xác nhận kết quả; frontend interactions giúp tìm friction. Unknown, pending, blocked, failed và abandoned phải được phân biệt. Retention của tác vụ tần suất thấp cần tính theo opportunity, không ép mọi capability vào DAU/MAU.

Một IDP không nên tối ưu số login hoặc completion bằng cách bỏ guardrail. Adoption, retention và task success phải được đọc cùng manual assistance, retries, time-to-value, SLO, security, privacy và developer satisfaction. Dashboard cần giúp tìm **bước nào gây friction, nhóm nào chưa nhận giá trị và ai có thể cải thiện**, thay vì tạo leaderboard cá nhân.

Khi service catalog xác định population/ownership, template và self-service API phát ra domain events đáng tin, journey có completion contract rõ, analytics giữ data quality/privacy, còn platform review metric definitions và hành động cải tiến định kỳ, **Internal Developer Platform trở thành sản phẩm nội bộ có thể chứng minh giá trị bằng công việc developer hoàn thành**. Điều cần đo cuối cùng không phải người dùng ở lại portal bao lâu, mà là họ có tự phục vụ được công việc cần thiết, quay lại khi có nhu cầu và hoàn thành nó an toàn, dễ dàng hay không.
