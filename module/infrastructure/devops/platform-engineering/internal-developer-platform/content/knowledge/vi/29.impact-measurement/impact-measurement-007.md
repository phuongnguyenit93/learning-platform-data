# Phân biệt mức dùng bắt buộc với giá trị người dùng tự nguyện lựa chọn

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi đánh giá hiệu quả nền tảng, một câu hỏi quan trọng là developer sử dụng capability vì họ thấy nó hữu ích hay vì tổ chức yêu cầu phải dùng. Hai động lực này tạo ra những tín hiệu khác nhau và cần được đo riêng.

Một pipeline được security policy bắt buộc có thể đạt tỷ lệ sử dụng 100%, nhưng con số đó không chứng minh developer thích trải nghiệm hoặc công cụ giúp họ làm việc nhanh hơn. Ngược lại, một template tùy chọn được nhiều team chủ động chọn lại có thể là bằng chứng mạnh hơn về giá trị cảm nhận. Tuy nhiên, lựa chọn tự nguyện cũng cần được diễn giải cẩn thận: developer có thể chọn vì giải pháp thay thế khó tiếp cận, vì default đã được bật sẵn hoặc vì họ chưa biết lựa chọn khác.

Đo lường tốt cần phân biệt **compliance**, **exposure**, **choice**, **repeat use** và **outcome**. Mục tiêu là biết nền tảng đang được dùng vì lý do gì, người dùng có thực sự lựa chọn hay không và capability đó tạo ra kết quả nào cho developer cũng như tổ chức.

## 1. Phân biệt mức dùng bắt buộc và giá trị tự nguyện

### Mức dùng bắt buộc (mandated usage)

Mandated usage xảy ra khi người dùng hoặc team phải sử dụng một capability để đáp ứng policy, tiêu chuẩn kỹ thuật, quy trình vận hành hoặc điều kiện truy cập. Họ có thể không có lựa chọn hợp lệ để bỏ qua.

Ví dụ trong IDP:

- Mọi repository production phải chạy qua CI pipeline đã được phê duyệt.
- Secret phải được lưu trong secret manager do tổ chức quản lý.
- Workload production phải có owner, cost center và data classification.
- Deployment production phải qua approval workflow.
- Image phải được scan trước khi được đưa vào runtime.
- Service phải dùng workload identity thay cho cloud key tĩnh.

Mức sử dụng cao ở các capability này phản ánh độ bao phủ và mức tuân thủ policy. Nó không tự chứng minh trải nghiệm tốt, thao tác đơn giản hoặc giá trị người dùng cảm nhận.

### Giá trị tự nguyện lựa chọn (voluntary pull/value)

Voluntary usage xảy ra khi developer có một lựa chọn thực tế và chủ động chọn capability của IDP vì nó giúp công việc tốt hơn. Họ có thể dùng cách khác được chấp nhận, nhưng vẫn chọn platform capability.

Ví dụ:

- Developer tự chọn project template vì có sẵn cấu hình, test và pipeline phù hợp.
- Team chủ động dùng preview environment để review pull request.
- Service owner chọn self-service database request vì nhanh hơn ticket thủ công.
- Developer quay lại dùng service catalog để tìm tài liệu và owner của dependency.
- Team chọn golden path vì giảm thời gian thiết lập và bảo trì.

Voluntary pull là tín hiệu về giá trị cảm nhận, nhưng cần biết người dùng đã có lựa chọn thực sự hay chưa và có tiếp tục sử dụng sau lần đầu không.

### Phân biệt qua câu hỏi

| Góc nhìn | Mandated usage | Voluntary usage |
|---|---|---|
| Vì sao sử dụng? | Policy, tiêu chuẩn hoặc quy trình yêu cầu | Người dùng thấy hữu ích và chủ động chọn |
| Có lựa chọn thay thế? | Thường không, hoặc chỉ có exception | Có lựa chọn hợp lệ khác |
| Tín hiệu chính | Compliance và coverage | Choice, repeat use và preference |
| Chỉ số phù hợp | Tỷ lệ tuân thủ, scope coverage, exception rate | Adoption among exposed users, repeat choice, task outcomes |
| Câu hỏi quản trị | Policy có được thực thi đúng và ít ma sát không? | Capability có tạo giá trị đủ lớn để người dùng tự chọn không? |
| Rủi ro diễn giải | Coi tuân thủ là sự hài lòng | Coi mọi lượt dùng là lựa chọn tự nguyện |

Một capability có thể vừa bắt buộc vừa tạo giá trị. Ví dụ, pipeline security scan là bắt buộc nhưng có thể giảm thao tác thủ công và cung cấp feedback nhanh. Khi đó cần đo riêng compliance và chất lượng trải nghiệm.

## 2. Phân loại mức độ bắt buộc của từng capability

Không phải mọi thứ được tổ chức khuyến nghị đều thật sự bắt buộc. Nên phân loại rõ để tránh gắn nhãn voluntary cho những lựa chọn chỉ tồn tại trên lý thuyết.

| Loại | Mô tả | Ví dụ |
|---|---|---|
| Hard mandate | Không thể hoàn tất workflow nếu không dùng capability hoặc đáp ứng policy | Production deployment phải qua approved pipeline |
| Conditional mandate | Bắt buộc với một nhóm resource, môi trường hoặc rủi ro cụ thể | Service xử lý dữ liệu restricted phải dùng profile bảo mật đặc biệt |
| Soft mandate/default | Được chọn sẵn hoặc được khuyến nghị mạnh, nhưng có đường thay thế | Template mặc định trong wizard, có thể chọn template khác |
| Recommended | Có khuyến nghị nhưng người dùng có thể bỏ qua | Gợi ý dùng preview environment cho pull request |
| Voluntary option | Người dùng chủ động chọn trong số các lựa chọn hợp lệ | Chọn một template hoặc self-service capability tùy nhu cầu |
| Legacy/forced by constraint | Người dùng dùng vì giải pháp khác không còn khả dụng hoặc quá khó | Chỉ có một đường triển khai được tổ chức duy trì |

### Đừng đánh đồng default với voluntary choice

Nếu wizard tự chọn một template và developer chỉ bấm Next, sự kiện đó nên được ghi là defaulted selection hoặc auto-provisioned. Nó không phải bằng chứng rõ rằng developer đã so sánh và chủ động chọn template đó.

Nếu developer mở danh sách, xem lựa chọn, chọn template cụ thể và xác nhận, đó là tín hiệu lựa chọn mạnh hơn. Dù vậy, cần ghi nhận các lựa chọn có sẵn tại thời điểm đó để biết lựa chọn có thực sự đa dạng không.

### Ghi nhận nguồn gốc của yêu cầu

Mỗi lần sử dụng nên có thuộc tính thể hiện vì sao capability được kích hoạt:

- `MANDATORY_POLICY`: do policy bắt buộc.
- `CONDITIONAL_POLICY`: do điều kiện resource/environment.
- `DEFAULT_SELECTED`: do default trong UI hoặc template.
- `USER_SELECTED`: người dùng chủ động chọn.
- `AUTOMATION_SELECTED`: pipeline hoặc controller chọn theo cấu hình.
- `MIGRATED`: được chuyển từ cách cũ trong một đợt migration.
- `UNKNOWN`: chưa xác định được nguồn gốc.

Không nên suy ra nguồn gốc chỉ từ tên capability hoặc trạng thái cuối. Cần instrument event ở nơi policy được đánh giá và nơi người dùng thực hiện lựa chọn.

## 3. Xác định đơn vị đo và mẫu số phù hợp

Tỷ lệ sử dụng có thể được tính theo developer, team, service, repository, environment hoặc workflow. Mẫu số không rõ sẽ làm số liệu sai lệch.

Ví dụ, có 100 service trong catalog nhưng chỉ 40 service đủ điều kiện dùng preview environment. Nếu 30 service đã dùng preview, adoption trong nhóm đủ điều kiện là 75%, không phải 30% của toàn bộ catalog. Nếu chỉ 20 team từng nhìn thấy capability, cần tách tỷ lệ tiếp cận khỏi tỷ lệ lựa chọn.

### Các đơn vị đo thường gặp

| Đơn vị | Dùng khi | Lưu ý |
|---|---|---|
| Developer | Đánh giá trải nghiệm cá nhân và repeat use | Một người có thể thuộc nhiều team hoặc quản lý nhiều service |
| Team | Đánh giá adoption ở cấp nhóm | Cần định nghĩa active team và team đủ điều kiện |
| Service/repository | Đánh giá mức triển khai capability | Một service có thể có nhiều repository hoặc environment |
| Workflow/request | Đánh giá hoàn tất và ma sát của một tác vụ | Không đồng nhất số workflow với số người dùng |
| Eligible opportunity | Đo lựa chọn trong những tình huống capability có thể được dùng | Thường là mẫu số tốt cho voluntary choice |
| Environment/resource | Đo compliance hoặc coverage của cấu hình | Cần tránh đếm resource đã decommission |

### Tách eligibility, exposure và adoption

Ba mẫu số cần được phân biệt:

- **Eligible:** user/team/service đáp ứng điều kiện để sử dụng capability.
- **Exposed:** đã thực sự nhìn thấy hoặc được giới thiệu capability trong một tình huống phù hợp.
- **Adopted:** đã sử dụng capability theo định nghĩa sự kiện có ý nghĩa.

Một developer không thấy lựa chọn trong portal không thể được coi là đã từ chối capability. Một team không đủ điều kiện cũng không nên nằm trong mẫu số adoption.

### Ví dụ funnel

Giả sử trong một quý:

- 120 service đủ điều kiện dùng project template.
- 90 service đã được tạo qua portal và nhìn thấy lựa chọn template.
- 54 service được chủ động tạo từ template tùy chọn.
- 36 service được tạo từ template mặc định.
- 42 service trong nhóm đã chọn chủ động tiếp tục dùng template ở lần tạo tiếp theo.

Có thể báo cáo:

- Exposure coverage: 90/120 = 75%.
- Voluntary choice rate trên exposed opportunities: 54/90 = 60%.
- Defaulted usage: 36/90 = 40%.
- Repeat voluntary use: 42/54 = 77,8%, nếu đơn vị và cửa sổ đo phù hợp.

Không nên cộng 54 và 36 rồi gọi toàn bộ 90 là voluntary adoption. Cũng không nên gọi 42/54 là repeat rate nếu 42 là số service còn hoạt động chứ không phải số service có cơ hội sử dụng lần tiếp theo.

## 4. Thiết kế event để phân biệt compliance và choice

Đo lường cần ghi nhận hành trình từ khi capability có thể được dùng tới khi tác vụ hoàn tất. Chỉ ghi một event feature-used sẽ không cho biết người dùng tự chọn hay bị policy yêu cầu.

### Event lifecycle gợi ý

1. capability-eligible: user/team/service đủ điều kiện.
2. capability-exposed: lựa chọn được hiển thị hoặc được giới thiệu.
3. policy-evaluated: policy quyết định mandatory, conditional hoặc optional.
4. option-viewed: người dùng xem thông tin lựa chọn.
5. option-selected: người dùng chọn một option cụ thể.
6. default-accepted: người dùng giữ lựa chọn mặc định.
7. workflow-started: tác vụ được bắt đầu.
8. workflow-completed: tác vụ hoàn tất.
9. alternative-selected: người dùng chọn giải pháp khác được phép.
10. exception-requested: người dùng yêu cầu miễn trừ hoặc override.
11. repeat-use: capability được chọn lại trong một cơ hội mới.
12. outcome-recorded: thời gian, chất lượng hoặc kết quả công việc được đo.

Không phải event nào cũng cần được phát ở mọi sản phẩm. Cần chọn event đủ để trả lời câu hỏi đo lường và không thu thập dữ liệu không cần thiết.

### Thuộc tính cần có

Một event có thể gồm:

- Capability ID và version.
- Principal/team/service identifier ở mức phù hợp.
- Opportunity ID hoặc workflow ID để nối các event cùng một tác vụ.
- Eligibility và exposure status.
- Usage mode/reason: mandatory, conditional, default, user-selected, automation hoặc migrated.
- Policy ID/version và reason code nếu policy có liên quan.
- Option được hiển thị và option được chọn.
- Timestamp, environment và cohort.
- Outcome như completion, duration, error hoặc satisfaction signal.

Không nên đưa token, secret, payload nghiệp vụ hoặc nội dung mã nguồn vào telemetry adoption. Dùng identifier đã kiểm soát, giới hạn retention và phân quyền dashboard.

### Ví dụ event JSON

~~~json
{
  "eventType": "capability_selected",
  "capabilityId": "preview-environment",
  "capabilityVersion": "2.1",
  "opportunityId": "pr-184-review",
  "teamId": "team-commerce",
  "serviceId": "svc-orders",
  "eligibility": "eligible",
  "exposure": "shown",
  "usageMode": "USER_SELECTED",
  "selectedOption": "ephemeral-preview",
  "alternativesAvailable": ["shared-staging", "manual-test"],
  "occurredAt": "2026-12-01T09:30:00Z"
}
~~~

Đây là ví dụ schema telemetry minh họa. Event thực tế cần định nghĩa privacy, cardinality, identity resolution, sampling và cách xử lý khi client gửi event lặp.

## 5. Chỉ số đo lường mức dùng bắt buộc

Với capability bắt buộc, trọng tâm là mức tuân thủ, phạm vi áp dụng, chất lượng enforcement và ma sát do policy tạo ra.

### Compliance rate

\[
ComplianceRate =
\frac{\text{Eligible resources đáp ứng policy}}
{\text{Tổng eligible resources}}
\times 100\%
\]

Mẫu số chỉ gồm resource thực sự thuộc phạm vi policy. Cần loại trừ resource đã decommission, exception hợp lệ và resource chưa đến thời điểm enforcement nếu policy định nghĩa như vậy.

### Các chỉ số bổ sung

| Chỉ số | Ý nghĩa |
|---|---|
| Policy coverage | Tỷ lệ resource eligible đã được policy kiểm tra |
| Compliance rate | Tỷ lệ resource đáp ứng yêu cầu bắt buộc |
| Enforcement success | Tỷ lệ policy decision được thực thi đúng tại API/controller |
| Exception rate | Tỷ lệ resource hoặc request có exception |
| Exception age | Thời gian exception còn hiệu lực |
| Remediation lead time | Thời gian từ phát hiện vi phạm tới khi khắc phục |
| False block rate | Tỷ lệ request hợp lệ bị policy chặn nhầm |
| Policy bypass count | Số trường hợp đi vòng ngoài cơ chế bắt buộc |
| Mandatory workflow failure rate | Tỷ lệ workflow bắt buộc thất bại |
| User effort per compliance task | Thời gian hoặc số bước developer cần để đáp ứng policy |

Compliance cao nhưng false block, exception và remediation time cũng cao có thể cho thấy policy khó dùng hoặc được thiết kế chưa phù hợp. Nên đo chất lượng enforcement cùng trải nghiệm hoàn thành yêu cầu.

### Không dùng compliance để tuyên bố product-market fit nội bộ

Nếu security policy bắt buộc mọi repository dùng approved scanner, tỷ lệ sử dụng scanner là chỉ số governance. Nó không thể hiện developer có chủ động chọn scanner đó nếu có lựa chọn khác hay không. Có thể đo tốc độ scan, độ chính xác, tỷ lệ finding hữu ích và thời gian remediation để đánh giá giá trị của capability.

## 6. Chỉ số đo lường giá trị tự nguyện

Voluntary usage cần đo cả lựa chọn ban đầu và việc người dùng tiếp tục chọn capability khi có cơ hội tương tự.

### Voluntary choice rate

\[
VoluntaryChoiceRate =
\frac{\text{Eligible opportunities có lựa chọn chủ động}}
{\text{Eligible opportunities đã được expose}}
\times 100\%
\]

Chỉ số này chỉ có ý nghĩa khi người dùng được nhìn thấy các lựa chọn thực tế và có quyền chọn phương án khác. Default được giữ nguyên mà không có hành động chủ động nên được báo cáo riêng.

### Repeat voluntary use

\[
RepeatVoluntaryUse =
\frac{\text{Users hoặc teams chọn lại capability ở cơ hội mới}}
{\text{Users hoặc teams đã chọn capability và có cơ hội mới}}
\times 100\%
\]

Mẫu số phải chỉ gồm những người/team đã có cơ hội sử dụng lại. Một team chưa có service mới trong kỳ không thể bị tính là không quay lại sử dụng.

### Choice share

Choice share đo tỷ trọng lựa chọn capability trong tổng số lựa chọn hợp lệ giữa các phương án.

Ví dụ, trong 80 lần tạo environment mà developer có thể chọn preview platform hoặc shared staging:

- 50 lần chọn preview platform.
- 30 lần chọn shared staging.

Choice share của preview platform là 62,5%. Cần ghi rõ đây là lựa chọn theo opportunity, không phải tỷ lệ developer duy nhất.

### Các chỉ số giá trị bổ sung

| Chỉ số | Ý nghĩa |
|---|---|
| Voluntary adoption among exposed | Tỷ lệ người dùng chủ động chọn sau khi đã thấy capability |
| Repeat choice rate | Tỷ lệ chọn lại ở cơ hội tiếp theo |
| Share of eligible workflows | Tỷ trọng workflow đủ điều kiện được thực hiện qua platform capability |
| Organic discovery | Lượt người dùng tìm capability mà không qua campaign bắt buộc |
| Self-service completion | Tỷ lệ tác vụ người dùng tự hoàn tất mà không cần hỗ trợ thủ công |
| Alternative abandonment | Tỷ lệ bắt đầu nhưng rời bỏ capability để dùng phương án khác |
| Voluntary referral | Team giới thiệu capability cho team khác dựa trên trải nghiệm |
| Preference score | Mức ưu tiên lựa chọn được thể hiện qua khảo sát hoặc phỏng vấn |

Một chỉ số đơn lẻ không đủ chứng minh giá trị. Repeat use có thể phản ánh thói quen hoặc lock-in; cần kết hợp với task outcome, friction và qualitative feedback.

## 7. Đo lường default, recommendation và lựa chọn có chủ đích

Default có thể cải thiện trải nghiệm bằng cách giảm số quyết định cần đưa ra. Tuy nhiên, default acceptance không giống voluntary selection.

### Ba loại hành vi

| Hành vi | Cách ghi nhận | Cách diễn giải |
|---|---|---|
| Auto-selected | Hệ thống chọn option và workflow chạy mà không cần xác nhận | Default/automation usage |
| Default accepted | Người dùng nhìn thấy default nhưng giữ nguyên | Chấp nhận default; tín hiệu lựa chọn yếu |
| Explicit choice | Người dùng xem các lựa chọn và chủ động chọn một option | Tín hiệu voluntary choice mạnh hơn |

### Ghi nhận lựa chọn có ý nghĩa

Để hiểu lựa chọn, nên lưu:

- Các option thực sự khả dụng tại thời điểm đó.
- Option mặc định và lý do được đề xuất.
- Người dùng có mở chi tiết hoặc xem so sánh không.
- Người dùng chọn option nào và có thay đổi default không.
- Có chọn alternative hay yêu cầu exception không.
- Tác vụ có hoàn tất và đạt kết quả mong đợi không.

Không nên buộc developer đi qua một wizard dài chỉ để đo choice. Instrumentation cần quan sát hành vi tự nhiên và chỉ hỏi thêm khi có giá trị rõ ràng.

### Recommendation có thể ảnh hưởng lựa chọn

Nếu portal gắn nhãn Recommended cho một template, choice rate có thể tăng do hiệu ứng khuyến nghị. Đó vẫn là lựa chọn của người dùng, nhưng cần ghi nhận recommendation exposure để phân tích. Nếu mọi option khác bị ẩn hoặc khó tìm, choice không phản ánh sự tự nguyện đầy đủ.

## 8. Kết hợp usage với kết quả công việc

Mức sử dụng cho biết capability được dùng đến đâu; impact cho biết công việc có tốt hơn hay không. Cần nối usage mode với outcome thay vì chỉ báo cáo số lượt gọi API.

### Developer outcomes

- Thời gian từ lúc bắt đầu tới khi hoàn tất tác vụ.
- Số bước thủ công hoặc số ticket cần tạo.
- Thời gian chờ provisioning hoặc approval.
- Tỷ lệ tác vụ hoàn tất ngay lần đầu.
- Tỷ lệ workflow lỗi, retry hoặc cần intervention.
- Thời gian từ commit tới deploy.
- Thời gian developer dành cho toil và troubleshooting.
- Mức hài lòng và khả năng tự giải quyết vấn đề.

### Platform/organization outcomes

- Change failure rate và rollback rate.
- Policy compliance và security finding remediation.
- Resource utilization, idle cost và capacity recovered.
- Reliability của service được tạo qua platform.
- Thời gian hỗ trợ và chi phí vận hành platform.
- Tỷ lệ service có owner, runbook và metadata đầy đủ.

### Phân tích theo usage mode

Ví dụ, hai nhóm đều sử dụng approved pipeline:

- Nhóm A dùng vì policy bắt buộc.
- Nhóm B chủ động chọn pipeline template vì có cache, test report và feedback nhanh.

Nếu nhóm B có thời gian hoàn tất ngắn hơn, ít retry hơn và satisfaction cao hơn, đó là bằng chứng về giá trị bổ sung của trải nghiệm. Tuy nhiên, cần kiểm tra khác biệt về độ phức tạp repository, ngôn ngữ, quy mô team và mức kinh nghiệm trước khi kết luận nguyên nhân.

## 9. Xác định counterfactual và tránh kết luận nhân quả sai

Một capability có thể được dùng nhiều vì team có workload lớn, không phải vì nó tạo giá trị cao. Team trưởng thành hơn cũng có thể vừa chọn platform nhiều hơn vừa triển khai nhanh hơn. Đây là selection bias.

### Những cách so sánh hữu ích

- So sánh cùng team trước và sau khi capability được giới thiệu, đồng thời ghi nhận thay đổi khác trong giai đoạn đó.
- So sánh các team tương đồng về quy mô, loại service và mức độ phức tạp.
- Dùng rollout theo cohort hoặc stepped-wedge khi có thể triển khai theo từng nhóm.
- Thực hiện usability study hoặc task-based test để quan sát điểm ma sát.
- Dùng A/B test cho nội dung hướng dẫn, discovery hoặc trải nghiệm tùy chọn khi không ảnh hưởng policy bắt buộc.

Không nên randomize hoặc tắt security control bắt buộc chỉ để đo voluntary adoption. Với capability compliance, cần đo hiệu quả enforcement và trải nghiệm trong khi vẫn giữ yêu cầu bảo vệ.

### Câu hỏi counterfactual

Khi developer dùng capability, hãy hỏi:

- Nếu capability không có, họ sẽ dùng phương án nào?
- Phương án thay thế có được phép và dễ tiếp cận không?
- Thời gian hoặc công sức có thay đổi so với cách cũ không?
- Team nào có khả năng chọn capability nhưng không chọn, và vì sao?
- Người dùng có quay lại khi không còn campaign hoặc yêu cầu bắt buộc không?

Counterfactual có thể được thu thập qua khảo sát, phỏng vấn, telemetry về alternative hoặc quan sát task. Cần kết hợp nhiều nguồn thay vì tin một câu trả lời hồi tưởng.

## 10. Phân tích theo cohort và bối cảnh

Một tỷ lệ chung toàn tổ chức có thể che giấu khác biệt giữa team mới và team lâu năm, giữa service đơn giản và workload phức tạp.

Nên phân tích theo:

- Team size và mức độ trưởng thành engineering.
- Ngôn ngữ/framework và loại workload.
- Service tier và data classification.
- New service so với service legacy.
- Development, test, staging và production.
- Team đã được onboarding hay chưa.
- Capability có mandatory, default hay voluntary.
- Khu vực hoặc provider nếu ảnh hưởng khả năng cung cấp.

### Cohort adoption

Theo dõi cohort từ thời điểm được expose lần đầu:

1. Khi nào team đủ điều kiện?
2. Khi nào team nhìn thấy capability?
3. Khi nào team dùng lần đầu?
4. Có hoàn tất tác vụ không?
5. Có quay lại ở cơ hội tiếp theo không?
6. Có tiếp tục sử dụng sau khi hết hỗ trợ onboarding không?

Một team dùng nhiều ngay trong tuần onboarding chưa chắc đã adopt bền vững. Cohort retention và repeat choice sau thời gian đầu giúp phân biệt campaign-driven usage với giá trị lâu dài.

## 11. Khảo sát và bằng chứng định tính

Telemetry cho biết người dùng làm gì, nhưng không luôn cho biết vì sao. Phỏng vấn, khảo sát và quan sát tác vụ giúp giải thích động lực sử dụng.

### Câu hỏi khảo sát phù hợp

- Bạn dùng capability này vì policy yêu cầu hay vì nó giúp công việc dễ hơn?
- Nếu có lựa chọn hợp lệ khác, bạn sẽ chọn phương án nào?
- Tác vụ nào được rút ngắn hoặc trở nên dễ hiểu hơn?
- Bạn gặp bước nào phải làm lại hoặc cần nhờ platform team?
- Điều gì khiến bạn quay lại sử dụng capability?
- Nếu capability tạm thời không có, bạn sẽ làm gì?

Nên hỏi sau một tác vụ cụ thể hoặc trong khoảng thời gian gần để giảm sai lệch hồi tưởng. Không nên hỏi theo cách dẫn dắt như “Bạn có thích golden path nhanh hơn không?”.

### Kết hợp evidence

| Nguồn | Trả lời tốt câu hỏi |
|---|---|
| Product telemetry | Người dùng thấy, chọn, hoàn tất hoặc rời bỏ bước nào? |
| Workflow metrics | Tác vụ mất bao lâu, retry và intervention ra sao? |
| Survey | Người dùng cảm nhận giá trị và ma sát thế nào? |
| Interview | Vì sao họ chọn hoặc không chọn capability? |
| Support tickets | Vấn đề nào khiến họ cần trợ giúp? |
| Repository/config analysis | Team có dùng artifact hoặc pattern được tạo từ platform không? |

Không nên kết luận từ một nguồn duy nhất. Ví dụ, survey nói hài lòng nhưng workflow completion thấp có thể cho thấy chỉ nhóm người dùng tích cực trả lời khảo sát.

## 12. Ví dụ: đo approved pipeline và optional preview environment

Giả sử IDP cung cấp hai capability:

1. Approved CI pipeline bắt buộc cho mọi repository production.
2. Preview environment tùy chọn cho pull request.

### Approved CI pipeline

Đo:

- Tỷ lệ repository production nằm trong policy scope.
- Tỷ lệ repository chạy pipeline được phê duyệt.
- Tỷ lệ pipeline pass security gate.
- Thời gian scan và thời gian remediation.
- False block và exception rate.
- Tỷ lệ deployment thất bại do pipeline/platform.

Kết luận phù hợp: “Approved pipeline đạt 98% compliance trong scope và giảm thời gian xử lý finding trung vị.” Không nên kết luận “98% developer tự nguyện yêu thích pipeline”.

### Optional preview environment

Đo:

- Số pull request đủ điều kiện và đã thấy lựa chọn preview.
- Tỷ lệ developer chủ động chọn preview thay vì shared staging.
- Tỷ lệ preview environment được tạo thành công.
- Tỷ lệ review hoàn tất bằng preview.
- Tỷ lệ team quay lại chọn preview ở pull request tiếp theo.
- Thời gian review, số lỗi phát hiện trước merge và chi phí preview.

Kết luận phù hợp: “Trong các pull request đủ điều kiện đã thấy lựa chọn, 64% chủ động chọn preview; 72% team có cơ hội mới đã chọn lại trong tháng tiếp theo.” Cần kèm outcome review và chi phí để xác định giá trị ròng.

### Bảng dashboard minh họa

| Capability | Usage mode | Metric chính | Outcome |
|---|---|---|---|
| Approved CI | Hard mandate | Compliance, false block, exception | Security coverage, remediation time |
| Secret manager integration | Hard/conditional mandate | Coverage, rotation compliance | Credential risk, developer effort |
| Project template | Default + voluntary options | Explicit choice, repeat choice | Bootstrap time, first build success |
| Preview environment | Voluntary | Choice rate, repeat use | Review lead time, cost per PR |
| Service catalog | Voluntary/operational habit | Search-to-action, repeat visits | Discovery time, ownership resolution |

## 13. Thiết kế dashboard không trộn lẫn hai loại adoption

Dashboard impact nên có các nhóm chỉ số riêng:

### Governance and compliance

- Eligible scope.
- Policy coverage.
- Compliance rate.
- Exception and bypass rate.
- Remediation lead time.
- False block rate.

### Product discovery and voluntary pull

- Exposure coverage.
- Explicit choice rate.
- Default acceptance.
- Alternative selection.
- Repeat voluntary use.
- Retention theo cohort.

### Task outcomes

- Task completion rate.
- Time to complete.
- Manual intervention.
- Failure/retry rate.
- Developer satisfaction.

### Cost and operational impact

- Cost per completed task.
- Idle resource cost.
- Capacity recovered.
- Support effort.
- Platform operating cost.

Mỗi biểu đồ cần ghi rõ unit, denominator, time window, eligibility rule và usage mode. Tránh hiển thị một con số platform adoption tổng hợp nếu nó trộn mandatory compliance với voluntary choice.

## 14. Tránh metric gaming và hành vi tối ưu sai

Khi metric được dùng để đánh giá thành công của platform team, nhóm có thể vô tình tối ưu con số thay vì giá trị.

Các anti-pattern thường gặp:

- Đếm số lần API được gọi để tuyên bố adoption.
- Tính default auto-selected là explicit voluntary choice.
- Đưa cả service không đủ điều kiện vào mẫu số để làm adoption thấp hoặc loại nhóm khó để làm adoption cao.
- Ép mọi team dùng một capability rồi báo cáo đó là pull.
- Tạo campaign onboarding ngắn hạn và coi lượt dùng ban đầu là retention.
- Đếm một team dùng nhiều lần như nhiều team đã adopt.
- Không ghi nhận alternative hoặc exception.
- Tối ưu compliance bằng cách tăng false block hoặc làm đường exception quá khó.
- Tối ưu voluntary choice bằng cách ẩn lựa chọn khác.
- Dùng satisfaction score riêng lẻ mà không xem non-response bias.

### Nguyên tắc chống gaming

1. Định nghĩa metric và denominator trước khi rollout.
2. Lưu usage mode và policy reason tại thời điểm phát sinh.
3. Phân biệt người, team, service và opportunity.
4. Công bố cả compliance, exception, false block và user outcome.
5. Theo dõi cohort đủ dài để thấy repeat use.
6. Kiểm tra dữ liệu bằng sample audit và phỏng vấn.
7. Không gắn thưởng/phạt cho một metric adoption đơn lẻ.

## 15. Mô hình dữ liệu đo lường gợi ý

Một record usage có thể tách thành capability, opportunity, decision và outcome để tránh gộp mọi thứ vào một event.

~~~yaml
capability:
  id: preview-environment
  version: "2.1"
  category: developer-workflow

opportunity:
  id: pr-184-review
  teamId: team-commerce
  serviceId: svc-orders
  eligible: true
  exposed: true
  availableOptions:
    - preview-environment
    - shared-staging

decision:
  usageMode: USER_SELECTED
  selectedOption: preview-environment
  defaultOption: shared-staging
  policyId: preview-optional-v1

execution:
  workflowId: wf-preview-921
  status: COMPLETED
  durationSeconds: 148
  manualInterventions: 0

outcome:
  taskCompleted: true
  reviewCompleted: true
  satisfactionSignal: positive
~~~

Đây là mô hình minh họa. Hệ thống thật cần định nghĩa identity pseudonymization, event deduplication, retention, access control và cách liên kết các event. Không lưu nội dung pull request hoặc dữ liệu nghiệp vụ chỉ để đo adoption.

### Data quality checks

- Opportunity ID duy nhất trong phạm vi tác vụ.
- Event timestamp theo chuẩn thống nhất.
- Usage mode phải thuộc enum được công bố.
- Mandatory event phải có policy reference.
- Explicit choice phải có option khả dụng và actor.
- Default acceptance phải phân biệt với auto-selected.
- Outcome phải liên kết đúng execution.
- Event trùng phải được deduplicate.
- Unknown mode phải được báo cáo riêng, không tự quy về voluntary.

## 16. Quy trình xây dựng chương trình đo lường

Một quy trình thực tế có thể triển khai theo các bước:

1. Lập inventory capability và owner.
2. Phân loại hard mandate, conditional, default, recommended và voluntary.
3. Xác định đối tượng eligible, exposure point và opportunity.
4. Định nghĩa event taxonomy, usage mode và outcome.
5. Chọn metric cùng denominator, cohort và cửa sổ đo.
6. Kiểm tra telemetry trên một capability đại diện.
7. Đối chiếu dữ liệu với phỏng vấn và workflow evidence.
8. Phân tích compliance và voluntary pull riêng.
9. Thử cải thiện discovery, default hoặc workflow friction.
10. Theo dõi repeat use, outcome và cost sau thay đổi.
11. Review metric definitions khi policy hoặc capability thay đổi.

### Phân công trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Platform product owner | Xác định câu hỏi impact và capability owner |
| Platform engineering | Instrument event, workflow và reliability metrics |
| Security/governance | Xác định mandate, scope và policy reason |
| Developer experience/research | Thiết kế khảo sát, interview và usability study |
| Service teams | Xác nhận eligibility, outcome và alternative thực tế |
| Data/FinOps | Kiểm tra denominator, cost và quality của số liệu |

Không nên để team sở hữu capability tự quyết định một mình cả cách phân loại mandatory lẫn cách tính thành công. Metric definition cần được review để tránh thiên lệch.

## 17. Chỉ số tổng hợp và cách diễn giải

Một dashboard có thể trình bày ba nhóm tín hiệu song song thay vì một adoption score duy nhất:

| Dimension | Câu hỏi | Ví dụ chỉ số |
|---|---|---|
| Reach | Người đủ điều kiện có tiếp cận capability không? | Eligible exposure coverage |
| Choice/compliance | Họ dùng vì policy hay tự chọn? | Compliance rate, explicit choice rate, default acceptance |
| Value | Tác vụ có tốt hơn không? | Repeat use, task time, completion, intervention, satisfaction |

Nếu cần một scorecard cấp capability, hãy giữ từng dimension riêng và ghi rõ không thể thay thế cho nhau. Ví dụ:

- Reach cao, compliance cao, outcome kém: policy được áp dụng rộng nhưng trải nghiệm hoặc implementation cần cải thiện.
- Reach cao, voluntary choice thấp: người dùng nhìn thấy capability nhưng chưa thấy lý do để chọn.
- Voluntary choice cao, repeat use thấp: lần đầu có hấp dẫn nhưng giá trị dài hạn chưa rõ hoặc capability không phù hợp với mọi cơ hội.
- Voluntary choice và repeat use cao, outcome tốt hơn: tín hiệu mạnh về giá trị, cần kiểm tra counterfactual và cost.
- Compliance thấp, exception cao: policy có thể chưa phù hợp, enforcement có lỗ hổng hoặc migration chưa hoàn tất.

## 18. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Coi mandatory usage là voluntary adoption | Thổi phồng giá trị cảm nhận | Ghi usage mode và policy reason |
| Coi default acceptance là explicit choice | Hiểu sai preference | Tách auto-selected, default accepted và user-selected |
| Không xác định eligible population | Denominator sai | Định nghĩa eligibility theo capability và thời điểm |
| Không đo exposure | Gán việc chưa dùng thành từ chối | Đo exposure trước adoption |
| Chỉ đo first use | Không biết giá trị có bền vững | Đo repeat choice khi có cơ hội mới |
| Chỉ đo usage, không đo outcome | Không chứng minh được tác động | Nối usage với task completion, time và quality |
| Bỏ qua alternative | Choice không phản ánh lựa chọn thực tế | Ghi options khả dụng và alternative selection |
| Dùng một adoption score cho mọi capability | Trộn compliance với preference | Scorecard riêng theo usage mode |
| Không phân tích cohort | Bỏ qua khác biệt giữa team và workload | Segment theo eligibility, maturity và use case |
| Không xét selection bias | Kết luận nhân quả sai | Matched cohort, before/after và qualitative evidence |
| Thu thập telemetry quá mức | Rủi ro privacy và giảm niềm tin | Data minimization, retention và access control |
| Tối ưu metric đơn lẻ | Gaming và trải nghiệm xấu | Kết hợp reach, choice/compliance và outcome |

## Câu hỏi tự kiểm tra

1. Mandated usage và voluntary pull khác nhau ở động lực sử dụng nào?
2. Vì sao compliance rate cao không chứng minh developer yêu thích capability?
3. Hard mandate, conditional mandate, soft default, recommended và voluntary option khác nhau như thế nào?
4. Vì sao default được giữ nguyên không nên tự động tính là explicit voluntary choice?
5. Eligible, exposed, adopted và repeat use cần được định nghĩa ra sao?
6. Chọn developer, team, service hay opportunity làm đơn vị đo trong trường hợp nào?
7. Event nào giúp phân biệt policy-driven usage với user-selected usage?
8. Compliance, exception, false block và remediation lead time bổ sung cho nhau như thế nào?
9. Voluntary choice rate và repeat voluntary use cần mẫu số nào?
10. Vì sao usage cần được nối với task outcome, effort, quality và cost?
11. Selection bias có thể làm sai kết luận về giá trị của IDP như thế nào?
12. Khảo sát và phỏng vấn bổ sung gì cho product telemetry?
13. Làm thế nào để đo approved pipeline bắt buộc và preview environment tùy chọn mà không trộn hai loại adoption?
14. Những anti-pattern nào có thể khiến platform team gaming adoption metrics?

Phân biệt mức dùng bắt buộc với giá trị người dùng tự nguyện lựa chọn giúp đánh giá IDP trung thực hơn. Khi compliance được đo bằng scope và policy, voluntary pull được đo bằng exposure, explicit choice và repeat use, còn impact được xác minh qua kết quả công việc, chi phí và phản hồi, tổ chức có thể biết capability nào đang đáp ứng yêu cầu quản trị, capability nào thực sự được developer lựa chọn và nơi nào cần cải thiện trải nghiệm.
