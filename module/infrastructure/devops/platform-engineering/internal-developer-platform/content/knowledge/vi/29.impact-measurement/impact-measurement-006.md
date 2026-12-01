# Đánh giá tác động đến phân phối phần mềm mà không gán mọi thay đổi cho IDP

Sau khi triển khai Internal Developer Platform (IDP), một tổ chức ghi nhận thời gian từ commit tới production giảm 30%, tần suất deployment tăng 40% và số lần phải nhờ platform team tạo môi trường giảm rõ rệt. Những con số này rất đáng chú ý, nhưng chưa đủ để kết luận IDP tạo ra toàn bộ cải thiện. Trong cùng giai đoạn, tổ chức cũng nâng cấp CI runners, chuẩn hóa quy trình review, thay đổi release policy và bổ sung kỹ sư cho một số team. Một nhóm vừa chuyển sang kiến trúc service nhỏ hơn; nhóm khác ít release hơn vì đang trong mùa freeze.

Câu hỏi đánh giá không chỉ là “các chỉ số có tốt lên sau khi có IDP không?” mà là **IDP đã đóng góp như thế nào vào thay đổi của workflow và kết quả phân phối phần mềm, trong bối cảnh những yếu tố nào khác cũng đang tác động?** Cần nối năng lực platform với hành vi sử dụng, thay đổi quy trình và kết quả delivery; đồng thời xây dựng cách so sánh đủ tin cậy để tránh nhầm tương quan với quan hệ nhân quả.

Bài này hướng dẫn đánh giá tác động của IDP lên software delivery bằng cách xác định outcome, baseline, exposure, counterfactual, confounders, comparison groups và guardrails. Phương pháp kết hợp metric delivery, telemetry IDP, nghiên cứu định tính và thiết kế đánh giá phù hợp với dữ liệu thực tế. Mục tiêu là đưa ra kết luận có mức độ chắc chắn tương xứng với bằng chứng.

Một **Internal Developer Platform** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** khám phá service catalog, template, self-service API, guardrail, vận hành nền tảng và cách đo trải nghiệm nhà phát triển. Bài thuộc chương **Đo hiệu quả**, giúp đánh giá tác động tới phân phối phần mềm mà không quy mọi thay đổi trong tổ chức cho IDP.

Các số liệu, cohort, phương pháp thống kê, schema và tình huống dưới đây là ví dụ minh họa. Việc chọn phương pháp cần dựa trên thiết kế rollout, chất lượng dữ liệu, quy mô mẫu, tính chất workflow và khả năng quan sát của tổ chức.

> **Nguyên tắc:** Không lấy việc metric tăng sau khi launch làm bằng chứng nhân quả. Hãy xác định cơ chế tác động, đo mức tiếp xúc thực tế với IDP, so sánh với một counterfactual hợp lý, kiểm tra các yếu tố gây nhiễu và báo rõ giới hạn. Kết luận có thể là IDP đóng góp một phần, tạo điều kiện cho thay đổi khác, hoặc chưa có đủ bằng chứng để tách riêng tác động.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt output, adoption, workflow outcome và business/delivery impact.
2. Xây dựng theory of change cho một năng lực IDP.
3. Chọn outcome metric phản ánh software delivery và developer experience.
4. Định nghĩa exposure/treatment: team đã thực sự sử dụng capability nào, từ khi nào và ở mức độ nào.
5. Thiết lập baseline và observation window phù hợp.
6. Nhận diện confounders, selection bias, survivorship bias, seasonality và spillover.
7. Xây dựng comparison group và counterfactual.
8. Chọn phương pháp before/after, matched cohort, difference-in-differences, interrupted time series hoặc staged rollout.
9. Diễn giải correlation, contribution và causation đúng mức bằng chứng.
10. Kết hợp delivery metrics với IDP telemetry và qualitative research.
11. Phân biệt thay đổi throughput, flow, stability, quality và risk.
12. Thiết lập guardrails để tránh cải thiện tốc độ bằng cách làm giảm chất lượng hoặc bảo mật.
13. Phân tích khác biệt theo team maturity, service class, capability và adoption depth.
14. Viết impact narrative có evidence, assumptions, limitations và confidence.
15. Chuyển kết quả đánh giá thành quyết định product/platform roadmap.

## 2. Phân biệt output, outcome và impact

Một platform có thể phát hành nhiều template, endpoint và workflow nhưng điều đó chưa chắc tạo ra thay đổi trong delivery.

| Tầng kết quả | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Input | Đầu tư gì? | Platform engineers, cloud budget, tooling |
| Activity | Đã làm gì? | Xây template, tích hợp provisioning, tạo catalog |
| Output | Đã cung cấp gì? | 12 golden paths, 5 self-service APIs |
| Reach/adoption | Ai sử dụng? | 25/40 team có qualifying use |
| Workflow outcome | Cách làm việc thay đổi ra sao? | Ít ticket cấp resource, ít bước handoff |
| Delivery outcome | Phân phối phần mềm thay đổi thế nào? | Lead time giảm, deploy thường xuyên hơn |
| Business/organizational impact | Tổ chức nhận lợi ích gì? | Thời gian đưa capability tới người dùng giảm, platform toil giảm |

### 2.1. Output không phải impact

Số lượng template được phát hành là output. Số team dùng template để tạo service là adoption. Tỷ lệ service mới được tạo và deploy qua golden path là workflow outcome. Thời gian thay đổi được đưa tới production là delivery outcome. Lợi ích kinh doanh cần một lập luận rộng hơn và thường chịu tác động của nhiều yếu tố.

### 2.2. Adoption là điều kiện trung gian

Nếu một capability không được dùng, khó kỳ vọng nó tạo tác động delivery. Nhưng adoption cao cũng không đảm bảo tác động: team có thể dùng template rồi sửa lại nhiều, hoặc sử dụng portal chỉ vì quy định mà workflow không nhanh hơn.

### 2.3. Không gộp các tầng thành một score

Giữ output, adoption, workflow, delivery và business outcomes riêng. Một score tổng hợp có thể che giấu việc adoption tăng nhưng reliability giảm hoặc manual work chuyển sang nhóm khác.

## 3. Theory of change: mô tả cơ chế IDP tạo tác động

Theory of change (ToC) giải thích chuỗi logic từ capability tới kết quả.

~~~mermaid
flowchart TD
    INPUT["Platform investment and ownership"] --> CAP["IDP capabilities"]
    CAP --> USE["Developer/team adoption"]
    USE --> WORK["Workflow changes"]
    WORK --> FLOW["Delivery flow outcomes"]
    FLOW --> IMPACT["Organizational/product impact"]
    WORK --> QUALITY["Quality and operational outcomes"]
    QUALITY --> IMPACT
    CONTEXT["Team maturity, architecture, policy, staffing, market"] -. influences .-> USE
    CONTEXT -. influences .-> WORK
    CONTEXT -. influences .-> IMPACT
    GUARD["Security, reliability, compliance guardrails"] --> WORK
    GUARD --> QUALITY
~~~

### 3.1. Ví dụ: self-service provisioning

| Mắt xích | Giả thuyết |
| --- | --- |
| Capability | Developer có thể yêu cầu database theo approved profile |
| Adoption | Team dùng self-service request thay ticket/manual |
| Workflow change | Ít handoff và copy/paste, request có status rõ |
| Intermediate outcome | Resource usable nhanh hơn, manual assistance giảm |
| Delivery outcome | Team có thể bắt đầu integration/test sớm hơn |
| Potential impact | Giảm thời gian chờ để đưa thay đổi tới production |

Nếu database provisioning chỉ chiếm 2% tổng lead time, dù TTU giảm mạnh thì tác động tới end-to-end delivery có thể nhỏ. ToC giúp kiểm tra cơ chế có đủ gần outcome cần đo không.

### 3.2. Ví dụ: golden path deployment

Golden path có thể chuẩn hóa pipeline, policy checks, artifact provenance, rollout và health verification. Cơ chế tác động có thể là giảm cấu hình riêng, giảm lỗi deployment và tăng khả năng lặp lại. Cần đo cả adoption, rework, failure và recovery.

### 3.3. Nêu assumptions

ToC thường dựa trên giả định:
- Developer có quyền và kỹ năng sử dụng capability.
- Golden path phù hợp service class.
- Platform dependency đủ tin cậy.
- Team không phải sửa quá nhiều generated output.
- Policy/approval không tạo bottleneck mới.
- Metrics phản ánh đúng workflow.

Nếu assumptions không đúng, adoption có thể không chuyển thành outcome.

### 3.4. Xác định cơ chế có thể kiểm chứng

Mỗi mũi tên cần một tín hiệu:
- Capability availability/version.
- Qualifying use và eligible opportunities.
- Manual steps/support contacts.
- Stage duration/queue/retry.
- Delivery outcome.
- Quality/security guardrails.

Không chỉ viết một câu “IDP giúp developer nhanh hơn”.

## 4. Chọn outcome cho software delivery

IDP có thể ảnh hưởng nhiều chiều. Cần chọn metric phù hợp với cơ chế và tránh tối ưu một chiều.

### 4.1. Flow và throughput

Các metric có thể xem xét:
- Change lead time: thời gian từ một mốc thay đổi được định nghĩa tới khi change được đưa vào môi trường mục tiêu.
- Deployment frequency: số lần deployment đạt điều kiện được công bố trong một đơn vị thời gian.
- Change throughput: số thay đổi hoàn tất trong kỳ.
- Work in progress (WIP): số thay đổi đang ở trạng thái chưa hoàn tất.
- Queue/wait time: thời gian chờ ở review, CI, approval, provisioning hoặc release.
- Rework: thay đổi phải sửa lại do lỗi hoặc yêu cầu chưa đạt.

Mỗi metric phải có grain, start/end và eligibility rõ. “Lead time” có nhiều định nghĩa; ghi rõ từ commit, merge, ready-for-deploy hay request tới production.

### 4.2. Stability và quality

Có thể theo dõi:
- Change failure rate theo định nghĩa incident/rollback/hotfix.
- Failed deployment recovery time hoặc time to restore service.
- Rollback/roll-forward rate.
- Escaped defects hoặc production defect rate.
- SLO attainment/error budget consumption.
- Security/policy violations.
- Deployment verification failure.

Không giả định deployment frequency tăng là tốt nếu incident và failed changes cũng tăng.

### 4.3. Developer experience và self-service

Các metric gần cơ chế IDP:
- Time-to-usable resource.
- Time-to-first-service/first deployment.
- Self-service completion share.
- Manual intervention rate.
- Support contacts per 100 journeys.
- Golden-path coverage.
- Template rework rate.
- Developer task success/satisfaction.
- Catalog ownership/metadata completeness.

Những metric này giúp xác định IDP có thực sự thay đổi workflow mà delivery outcomes có thể phản ánh hay không.

### 4.4. Không dùng một metric duy nhất

Một balanced view có thể nhóm:
- Flow: lead time, deployment frequency, throughput.
- Stability: change failure, recovery, SLO.
- Developer workflow: TTU, manual work, self-service.
- Guardrails: security, policy, data quality.

### 4.5. Định nghĩa theo đơn vị phân tích

Deployment frequency có thể tính theo service hoặc team; lead time có thể tính theo change; TTU theo request/journey. Không so sánh các số có grain khác nhau như thể chúng cùng mẫu số.

## 5. Phân biệt IDP exposure và adoption

Một team “đã được onboard” chưa chắc đã sử dụng capability đang được đánh giá. Treatment/exposure phải phản ánh mức tiếp xúc thực tế.

### 5.1. Exposure levels

| Level | Định nghĩa ví dụ | Cách sử dụng |
| --- | --- | --- |
| Available | Capability được mở cho team | Đo rollout/reach |
| Enabled | Quyền/configuration đã sẵn sàng | Đo access readiness |
| Tried | Có qualifying attempt | Đo thử nghiệm ban đầu |
| Adopted | Có qualifying successful use | Đo adoption |
| Embedded | Golden path được dùng lặp lại trong workflow | Đo integration vào cách làm việc |
| Broad coverage | Phần lớn eligible service/journeys dùng capability | Đo độ phủ |

### 5.2. Treatment date

Chọn thời điểm bắt đầu exposure:
- Feature available date.
- Team enablement date.
- First qualifying use.
- First successful use.
- Date đạt adoption threshold.

Mỗi mốc trả lời một câu hỏi khác nhau. Nếu đo tác động của rollout, có thể dùng enablement date; nếu đo tác động của actual use, cần phân tích exposure theo usage và xử lý selection bias.

### 5.3. Adoption intensity

Có thể đo:
- Share of eligible journeys through IDP.
- Share of new services created through golden path.
- Share of eligible deployments using platform workflow.
- Number of capabilities used.
- Repeat use across time.

Đừng dùng login count làm treatment intensity nếu login không phản ánh capability.

### 5.4. Team-level vs service-level exposure

Một team có thể dùng template cho service mới nhưng deploy service cũ qua pipeline khác. Ghi exposure ở đúng grain. Khi outcome là service-level, cần biết service nào thực sự dùng capability.

### 5.5. Avoid post-treatment classification errors

Không phân loại team thành “adopter” dựa trên một hành vi xảy ra sau outcome window rồi dùng nhãn đó để giải thích outcome trước đó. Treatment timing phải có thứ tự hợp lý.

## 6. Baseline và observation window

Baseline là trạng thái trước can thiệp mà từ đó thay đổi được đánh giá.

### 6.1. Chọn baseline

Có thể dùng:
- 8–12 tuần trước rollout cho workflow thường xuyên.
- Nhiều tháng hoặc quý cho service creation có tần suất thấp.
- Một release cycle đầy đủ nếu có seasonality.
- Nhiều chu kỳ nếu metric biến động lớn.

Đây là ví dụ thời lượng, không phải quy tắc cố định. Chọn dựa vào tần suất event, variability và thay đổi lịch làm việc.

### 6.2. Chọn post-period

Post-period phải đủ để:
- Team onboard và thực sự dùng capability.
- Outcome có thời gian xuất hiện.
- Workflow đi qua đủ release cycles.
- Metric có sample size hợp lý.
- Các thay đổi song song được ghi nhận.

### 6.3. Không so sánh các window khác mùa

Release freeze, holiday, peak business season, incident lớn, migration hoặc audit có thể làm delivery thay đổi. Dùng cùng mùa/chu kỳ nếu có thể và ghi calendar context.

### 6.4. Baseline phải cùng định nghĩa

Nếu trước rollout lead time tính từ merge tới production, sau rollout lại tính từ first commit, trend không còn so sánh được. Giữ metric contract hoặc tạo series mới có annotation.

### 6.5. Dữ liệu lịch sử có thể không đủ

Nếu trước IDP không có telemetry tương đương, đừng tạo số giả. Có thể dùng SCM/CI/incident records, sampling, retrospective estimates có ghi rõ confidence hoặc bắt đầu baseline đáng tin từ hiện tại.

## 7. Counterfactual: điều gì có thể đã xảy ra nếu không có IDP?

Counterfactual là kết quả giả định của cùng population trong cùng thời kỳ nếu can thiệp không xảy ra. Ta không quan sát trực tiếp được cả hai trạng thái cho cùng một team cùng thời điểm, nên phải ước lượng bằng thiết kế phù hợp.

### 7.1. Before/after không phải counterfactual mạnh

Nếu delivery lead time giảm sau khi launch, thay đổi có thể do:
- IDP.
- CI runner upgrade.
- Review policy thay đổi.
- Team staffing.
- Architecture migration.
- Release calendar.
- Workload mix.
- Incident load.

So sánh trước/sau mô tả thay đổi theo thời gian, nhưng chưa tách được nguyên nhân.

### 7.2. Comparison group

Một nhóm tương đồng chưa được rollout có thể giúp ước lượng xu hướng nền. Nhưng nhóm phải đủ giống về:
- Service class.
- Team maturity.
- Baseline delivery performance.
- Architecture/toolchain.
- Release cadence.
- Risk/compliance requirements.
- Staffing và workload.

### 7.3. Counterfactual cần có giả định

Viết rõ:
- Vì sao nhóm so sánh phù hợp?
- Hai nhóm có xu hướng trước rollout tương tự không?
- Có spillover hoặc shared platform changes không?
- Có khác biệt về eligibility/adoption?
- Những yếu tố không quan sát được là gì?

Không có comparison group tốt không làm mọi đánh giá vô ích; chỉ cần hạ mức kết luận.

## 8. Confounders và các yếu tố gây nhiễu

Confounder là yếu tố liên quan cả khả năng tiếp xúc IDP và outcome delivery, có thể làm sai ước lượng tác động.

| Yếu tố | Có thể làm metric thay đổi như thế nào? | Cách ghi nhận/kiểm soát |
| --- | --- | --- |
| Team maturity | Team mature thường delivery tốt hơn và dễ adopt IDP | Baseline maturity, prior performance |
| Architecture | Service nhỏ/ít dependency dễ deploy hơn | Service class, dependency complexity |
| CI/CD upgrade | Tăng tốc build/deploy độc lập với IDP | Change log/version |
| Staffing | Thêm senior engineer tăng throughput | Team size/role changes |
| Review policy | Giảm queue hoặc tăng approval time | Policy effective date |
| Release freeze | Giảm deployment frequency | Release calendar |
| Workload mix | Thay đổi độ khó của changes | Change/service classification |
| Incident load | Chiếm capacity và làm recovery metrics xấu | Incident timeline/severity |
| Cloud/provider changes | Thay đổi provisioning/latency | Provider/region version |
| Security controls | Thêm scan/approval làm lead time tăng nhưng risk giảm | Control changes |
| Product demand | Nhiều urgent work làm WIP và throughput thay đổi | Demand/priority mix |
| Team reorganization | Thay ownership và collaboration | Effective-dated team mapping |
| Migration | Có thể tạm thời làm metrics xấu hoặc tốt | Migration cohort/status |
| Skill/training | Onboarding hoặc enablement làm adoption/outcome đổi | Training dates/coverage |

### 8.1. Confounder không phải noise có thể bỏ qua

Một số yếu tố là phần quan trọng của bối cảnh. Ví dụ policy change có thể là một phần chương trình cải tiến cùng IDP. Khi đó đánh giá package of changes, không gán riêng cho platform.

### 8.2. Tránh over-adjustment

Không điều chỉnh máy móc mọi biến. Một số biến như manual intervention giảm có thể là mediator nằm trên đường tác động của IDP. Nếu điều chỉnh nó đi, ta có thể loại bỏ một phần tác động cần đo. Xác định biến là confounder, mediator hay outcome trước khi đưa vào model.

### 8.3. Treatment selection

Team tự chọn tham gia sớm có thể là team có động lực, leadership tốt hoặc technical maturity cao. Nếu không xử lý selection bias, adopter outcomes sẽ có vẻ tốt hơn ngay cả khi IDP không tạo ra toàn bộ khác biệt.

## 9. Các thiết kế đánh giá tác động

Chọn design theo cách rollout và dữ liệu.

| Design | Ý tưởng | Khi phù hợp | Giới hạn |
| --- | --- | --- | --- |
| Before/after | So outcome trước và sau | Baseline sơ bộ | Confounders mạnh |
| Matched cohort | Ghép team/service tương đồng | Có nhóm adopter/non-adopter | Unobserved differences |
| Difference-in-differences | So thay đổi của treatment/control | Có pre/post và parallel trends hợp lý | Assumption khó kiểm tra hoàn toàn |
| Interrupted time series | Xem level/trend thay đổi quanh rollout | Có nhiều time points | Concurrent events/seasonality |
| Staggered rollout | Team nhận capability ở các thời điểm khác nhau | Rollout theo đợt | Spillover, timing selection |
| Randomized rollout | Phân bổ ngẫu nhiên khi khả thi | Feature/enablement có thể thử có kiểm soát | Contamination/ethics/operations |
| Qualitative contribution analysis | Kiểm tra cơ chế qua nhiều evidence | Sample nhỏ hoặc nhiều yếu tố cùng tác động | Không ước lượng causal effect đơn giản |

### 9.1. Không có một design tốt nhất cho mọi IDP

Một template mới có thể rollout ngẫu nhiên theo team; một platform-wide identity migration có thể không thể randomize. Một feature ít dùng có thể cần observation và case studies hơn statistical test.

### 9.2. Design cần được chọn trước khi xem kết quả

Nếu chọn phương pháp sau khi thấy metric thuận lợi, nguy cơ cherry-picking tăng. Ghi protocol: population, outcome, window, comparison, exclusions và analysis plan trước khi đánh giá.

## 10. Before/after: dùng đúng giới hạn

### 10.1. Công thức mô tả

\[
\Delta = Outcome_{\text{post}} - Outcome_{\text{pre}}
\]

Có thể tính relative change:

\[
\%\ Change =
\frac{Outcome_{\text{post}} - Outcome_{\text{pre}}}
{Outcome_{\text{pre}}} \times 100\%
\]

Với metric càng thấp càng tốt (ví dụ lead time), giảm 20% là cải thiện; với deployment frequency, tăng 20% có thể là tốt nhưng cần đọc cùng stability.

### 10.2. Ví dụ

| Metric | Trước | Sau | Thay đổi |
| --- | ---: | ---: | ---: |
| Median change lead time | 4,0 ngày | 3,0 ngày | Giảm 25% |
| Deployment frequency | 2,0/tuần | 2,6/tuần | Tăng 30% |
| Change failure rate | 12% | 13% | Tăng 1 điểm % |
| Manual provisioning rate | 35% | 18% | Giảm 17 điểm % |
| Recovery time p90 | 70 phút | 82 phút | Xấu đi |

Các số liệu minh họa. Delivery flow cải thiện trong khi stability/recovery xấu đi; không thể gọi tổng thể là thành công chỉ dựa trên lead time.

### 10.3. Báo cả absolute và relative changes

“Giảm 25%” cần đi cùng 4 ngày xuống 3 ngày. Với tỷ lệ, phân biệt percentage points và relative percent. Ví dụ 12% xuống 9% là giảm 3 điểm phần trăm, tương đương giảm tương đối 25%.

### 10.4. Annotate thay đổi đồng thời

Ghi các event:
- CI runner rollout.
- Team reorg.
- Policy change.
- Migration.
- Incident.
- Release freeze.
- New product launch.

Before/after phù hợp làm baseline/narrative ban đầu, nhưng không tự chứng minh IDP là nguyên nhân.

## 11. Matched cohorts: so sánh nhóm tương đồng

### 11.1. Mục tiêu

Tìm team/service chưa dùng capability nhưng có bối cảnh gần giống nhóm đã dùng, để giảm khác biệt nền.

### 11.2. Matching dimensions

- Baseline lead time/frequency/failure rate.
- Team size/maturity.
- Service class/architecture.
- Repository/CI provider.
- Release cadence.
- Criticality/risk class.
- Region/cloud environment.
- Prior platform usage.

### 11.3. Matching không tạo ngẫu nhiên

Hai team giống nhau ở những biến đã đo vẫn có thể khác về leadership, motivation, skill hoặc product pressure. Matching giảm một phần bias quan sát được, không loại bỏ mọi confounder.

### 11.4. Kiểm tra balance

Sau matching, so sánh baseline distributions và standardized differences nếu có công cụ phù hợp. Không chỉ báo rằng “đã match” mà không cho thấy balance.

### 11.5. Không match trên mediator

Nếu IDP làm giảm manual intervention, matching/control cho manual intervention hậu rollout có thể loại một phần tác động. Ưu tiên baseline characteristics trước treatment.

## 12. Difference-in-differences (DiD)

DiD so sánh mức thay đổi theo thời gian giữa nhóm nhận IDP (treatment) và nhóm so sánh (control).

\[
DiD = (Y_{T,post} - Y_{T,pre}) -
      (Y_{C,post} - Y_{C,pre})
\]

### 12.1. Ví dụ đơn giản

Giả sử metric là median lead time (ngày):

| Nhóm | Trước | Sau | Thay đổi |
| --- | ---: | ---: | ---: |
| Treatment | 5,0 | 3,5 | -1,5 |
| Control | 4,8 | 4,2 | -0,6 |

\[
DiD = (-1.5) - (-0.6) = -0.9 \text{ ngày}
\]

Diễn giải thận trọng: dưới các giả định của DiD, treatment group cải thiện thêm khoảng 0,9 ngày so với thay đổi quan sát ở control group.

### 12.2. Parallel trends assumption

Nếu không có IDP, treatment và control được giả định sẽ có xu hướng outcome tương tự. Có thể kiểm tra xu hướng trước rollout qua nhiều time points; không thể chứng minh assumption chắc chắn chỉ bằng một biểu đồ.

### 12.3. Các giả định khác

- Không có thay đổi khác tác động riêng treatment group cùng thời điểm.
- Không có spillover đáng kể từ treatment sang control.
- Population/measurement definitions ổn định.
- Không có anticipation effect lớn trước treatment.
- Composition của nhóm không thay đổi theo cách làm sai so sánh.

### 12.4. DiD với rollout theo nhiều đợt

Staggered adoption có thể cần estimator phù hợp với thời điểm treatment khác nhau; mô hình two-way fixed effects đơn giản có thể gây trọng số/diễn giải khó khi effects khác nhau theo cohort/time. Không áp dụng một công thức duy nhất mà không kiểm tra thiết kế.

### 12.5. Diễn giải

DiD cho một ước lượng có điều kiện trên assumptions, không phải bằng chứng tuyệt đối. Báo uncertainty/interval, số team, time points, pre-trend diagnostics và sensitivity checks.

## 13. Interrupted time series

Khi không có control group tốt nhưng có nhiều điểm dữ liệu trước và sau rollout, interrupted time series (ITS) có thể đánh giá thay đổi level và trend.

~~~mermaid
flowchart LR
    PRE["Pre-rollout observations"] --> CUT["IDP rollout date"]
    CUT --> POST["Post-rollout observations"]
    PRE --> MODEL["Estimate baseline level and trend"]
    POST --> MODEL
    CUT --> MODEL
    MODEL --> RESULT["Level change + slope change"]
~~~

### 13.1. Ý tưởng

Đánh giá:
- Level change: outcome nhảy lên/xuống quanh mốc rollout?
- Slope change: xu hướng tăng/giảm sau rollout có khác trước?
- Seasonality/autocorrelation: chuỗi thời gian có cấu trúc cần model không?

### 13.2. Cần nhiều time points

Một điểm trước và một điểm sau không phải ITS đáng tin. Cần đủ observations để hiểu trend và biến động; tần suất lấy mẫu phụ thuộc metric và volume.

### 13.3. Concurrent interventions

Nếu CI upgrade, policy change và IDP rollout cùng ngày, ITS khó tách tác động. Cần event annotations, control series hoặc contribution analysis bổ sung.

### 13.4. Metric count/rate

Deployment counts có thể thay đổi theo team/service count. Cân nhắc rate per eligible service/team hoặc model phù hợp với count data, đồng thời báo raw volume.

## 14. Staged rollout và randomized evaluation

### 14.1. Staged rollout

Triển khai theo cohort:
- Wave 1: team pilot.
- Wave 2: team có service class tương đồng.
- Wave 3: population còn lại.

Nếu thứ tự rollout được quyết định bởi capacity và readiness, timing không ngẫu nhiên; cần ghi lý do và không mặc định nhóm đến sau là control hoàn hảo.

### 14.2. Randomized enablement

Khi có thể, phân bổ team đủ điều kiện vào rollout sớm/muộn một cách ngẫu nhiên. Điều này giúp giảm selection bias, nhưng không phải lúc nào cũng khả thi hoặc hợp lý cho capability thiết yếu.

### 14.3. Unit of randomization

Nếu developer trong cùng team chia sẻ template, docs và support, randomize theo team để giảm contamination. Nếu feature chỉ ảnh hưởng UI cá nhân, user-level có thể phù hợp hơn.

### 14.4. Intention-to-treat và actual use

- **Intention-to-treat:** phân tích theo nhóm được phân bổ/được mời dùng, dù không phải ai cũng adopt.
- **Per-protocol/actual-use:** phân tích những team thực sự sử dụng theo tiêu chí.

Intention-to-treat thường giữ lợi ích của randomization; actual-use dễ bị selection bias. Báo cả hai khi phù hợp và nêu rõ câu hỏi mỗi cách trả lời.

### 14.5. Không giữ lại control khi có risk

Không trì hoãn security fix hoặc capability thiết yếu chỉ để làm experiment. Có thể dùng staged rollout ngắn, stepped-wedge hoặc observational evaluation với guardrails.

## 15. Contribution analysis: khi không thể chứng minh causal effect

Trong platform engineering, nhiều thay đổi xảy ra cùng lúc và không phải lúc nào cũng có control group. Khi đó có thể đánh giá **mức độ đóng góp** (contribution) bằng cách kiểm tra chuỗi cơ chế và nhiều nguồn evidence.

### 15.1. Các bước

1. Viết theory of change và giả định.
2. Xác định outcome đã thay đổi và magnitude.
3. Kiểm tra IDP capability có được dùng ở đúng population.
4. Xác minh workflow mechanism có thay đổi.
5. Kiểm tra yếu tố thay thế có thể giải thích outcome.
6. Tìm bằng chứng trái chiều/negative cases.
7. Đánh giá mức contribution và confidence.
8. Ghi phần chưa thể quy kết.

### 15.2. Evidence chain

Ví dụ:
- Team dùng golden path deployment.
- Pipeline config drift giảm.
- Manual steps và deployment setup time giảm.
- Change lead time của service đó giảm.
- Failure rate không tăng.
- Interview xác nhận ít phải sửa pipeline hơn.

Chuỗi này củng cố luận điểm IDP đóng góp vào cải thiện. Nhưng nếu CI runner upgrade đồng thời, không thể gán toàn bộ mức giảm lead time cho IDP.

### 15.3. Contribution không phải attribution tuyệt đối

Có thể kết luận “IDP là một yếu tố đóng góp có bằng chứng trong nhóm service đã adopt” mà không nói “IDP tạo ra 100% cải thiện”.

### 15.4. Ghi contribution của các yếu tố khác

Ví dụ:
- CI platform upgrade đóng góp vào build duration.
- Review policy đóng góp vào queue time.
- IDP template giảm cấu hình thủ công.
- Team training giúp adoption.
- Architecture migration giảm dependency.

Một impact narrative tốt mô tả hệ sinh thái thay đổi thay vì tranh công.

## 16. Mediators: kiểm tra cơ chế trung gian

Mediators là biến nằm trên đường từ IDP tới delivery outcome.

Ví dụ:
- IDP adoption → manual provisioning giảm → time-to-environment giảm → change lead time có thể giảm.
- Golden path → pipeline standardization → config errors giảm → deployment failures giảm.
- Catalog ownership → routing đúng → support resolution nhanh hơn.

### 16.1. Vì sao cần đo mediator?

Nếu delivery outcome không thay đổi, có thể:
- Capability chưa được adopt.
- Workflow không thay đổi.
- Mediator thay đổi nhưng không đủ ảnh hưởng outcome.
- Outcome bị yếu tố khác che lấp.
- Metric không nhạy hoặc window chưa đủ.

### 16.2. Không điều chỉnh mediator một cách máy móc

Nếu mục tiêu là total effect của IDP, điều chỉnh biến mediator hậu treatment có thể loại bỏ phần tác động qua mediator. Có thể phân tích mediation riêng, nhưng cần assumptions và design phù hợp.

### 16.3. Mediator không phải outcome cuối

Manual steps giảm là bằng chứng workflow thay đổi; chưa tự chứng minh business value tăng. Cần nối tới task completion, delivery và quality.

## 17. Spillover và network effects

IDP không chỉ tác động team đã enable:
- Platform engineer cải thiện template dùng chung.
- Team adopter chia sẻ docs/workaround với team control.
- Shared CI runner upgrade ảnh hưởng mọi team.
- Service catalog metadata được sửa cho toàn organization.
- Developer chuyển team và mang workflow mới theo.

### 17.1. Spillover làm control bị nhiễm

Nếu control team dùng template được chia sẻ từ adopter, khác biệt treatment/control có thể giảm. Ghi shared dependencies và contamination.

### 17.2. Interference giữa team

Outcome của một team có thể phụ thuộc adoption của team khác, ví dụ shared platform queue hoặc service dependencies. Khi đó giả định mỗi unit độc lập không còn đúng.

### 17.3. Đánh giá ở nhiều grain

Có thể đo:
- Team-level direct effect.
- Service-level exposure.
- Organization-wide shared platform effect.
- Network/spillover signals.

Không cộng các effect ở các grain khác nhau thành một con số mà không mô hình hóa.

## 18. DORA và delivery metrics: dùng có ngữ cảnh

Các metric delivery phổ biến có thể hỗ trợ đánh giá, nhưng không nên biến thành bảng xếp hạng team.

| Metric family | Câu hỏi | Lưu ý khi dùng với IDP |
| --- | --- | --- |
| Deployment frequency | Team đưa thay đổi vào production thường xuyên thế nào? | Phụ thuộc service type, batch size và release policy |
| Change lead time | Thay đổi mất bao lâu từ mốc code tới production? | Định nghĩa start/end nhất quán |
| Change failure rate | Bao nhiêu thay đổi gây failure theo contract? | Định nghĩa failure, denominator và attribution |
| Failed deployment recovery time | Khôi phục sau deployment failure mất bao lâu? | Không đồng nhất với mọi incident MTTR |
| Reliability/SLO | Service đáp ứng reliability objective ra sao? | Theo service criticality và user impact |
| Rework/defect | Bao nhiêu công việc phải sửa lại? | Phân loại escaped defect và planned change |
| Developer experience | Developer có hoàn thành task dễ dàng không? | Kết hợp task success và feedback |

### 18.1. Không áp cùng target cho mọi team

Service batch, internal API, mobile backend và stateful system có release cadence khác nhau. Team compliance-heavy có approval path khác team internal tooling.

### 18.2. Không tối ưu metric đơn lẻ

Deployment frequency tăng có thể đi cùng batch size nhỏ hơn, hoặc có thể do deploy không có thay đổi có ý nghĩa. Lead time giảm có thể do bỏ review. Cần balanced metrics.

### 18.3. Reliability là guardrail và outcome

Nếu IDP làm release nhanh nhưng incident tăng, tác động tổng thể không thể gọi là tích cực mà không xem severity, recovery và user impact.

### 18.4. Metric definitions phải versioned

Định nghĩa change failure, recovery time và lead time cần owner, source, event semantics và effective date. Thay đổi cách đo có thể tạo break in series.

## 19. Phân tích theo capability và adoption depth

Không đánh giá IDP như một treatment đồng nhất nếu platform có nhiều capability.

### 19.1. Capability-specific evaluation

| Capability | Mediator gần nhất | Delivery outcome có thể liên quan |
| --- | --- | --- |
| Service template | Scaffold/rework time giảm | Time to first change, setup lead time |
| Self-service provisioning | Request-to-usable và manual steps giảm | Environment wait, change lead time |
| Golden path CI/CD | Pipeline consistency, retry giảm | Change lead time, deployment reliability |
| Service catalog | Ownership resolution nhanh | Support resolution, incident routing |
| Policy-as-code | Policy feedback sớm, evidence đầy đủ | Approval wait, compliance/quality |
| Observability onboarding | Telemetry coverage tăng | Detection/diagnosis/recovery |
| Rollback workflow | Recovery operation nhanh hơn | Failed deployment recovery |

Các mối liên hệ là giả thuyết cần kiểm chứng, không phải causal claims mặc định.

### 19.2. Adoption depth

So sánh available, enabled, tried, adopted và embedded. Team mới thử một lần không tương đương team dùng golden path cho phần lớn eligible journeys.

### 19.3. Dose-response

Nếu outcome cải thiện theo mức adoption intensity, đó là tín hiệu hỗ trợ nhưng vẫn có thể do team có maturity cao adopt nhiều hơn. Cần kiểm tra baseline và selection.

### 19.4. Capability interactions

Template và CI/CD golden path có thể bổ trợ nhau. Đánh giá từng capability riêng có thể bỏ lỡ interaction; ghi combination/version trong exposure model.

## 20. Guardrails: bảo đảm tốc độ không đánh đổi chất lượng

Một impact review cần xem:
- Change failure rate.
- Production incidents theo severity.
- Recovery time.
- SLO attainment/error budget.
- Security findings và policy violations.
- Unauthorized access.
- Change review/evidence completeness.
- Rollback correctness.
- False-ready/false-success.
- Data integrity và compliance exceptions.
- Developer satisfaction/trust.

### 20.1. Guardrail không chỉ là metric phụ

Nếu flow metric tốt lên nhưng guardrail vượt ngưỡng, cần điều tra trước khi mở rộng rollout.

### 20.2. Chọn guardrail theo cơ chế

Golden path deployment cần theo dõi artifact provenance, policy checks, rollout health. Provisioning cần theo dõi access correctness, quota và data safety. Catalog cần theo dõi owner freshness và routing accuracy.

### 20.3. Không xem mọi policy block là xấu

Một policy block đúng có thể ngăn risk. Đo clarity, time-to-resolution và false denial riêng; không tối ưu giảm block bằng cách nới policy không kiểm soát.

## 21. Qualitative triangulation và contribution narrative

Kết hợp telemetry với interview/observation để kiểm tra cơ chế:
- Developer có thực sự dùng golden path?
- Họ còn phải sửa generated output?
- Manual steps nào biến mất, bước nào chuyển sang team khác?
- Status có đáng tin?
- Support demand giảm vì self-service tốt hơn hay vì help channel khó tìm?
- Team nào không hưởng lợi và vì sao?

### 21.1. Evidence matrix

| Claim | Quantitative evidence | Qualitative evidence | Alternative explanation |
| --- | --- | --- | --- |
| Template giảm setup work | Setup duration/rework giảm | Developer ít copy repo cũ | Team mới có service đơn giản hơn |
| Provisioning giảm wait | TTU/queue p90 giảm | Interview xác nhận ít ticket hơn | Provider capacity vừa tăng |
| Golden path cải thiện reliability | Failure rate/rollback trend | Operators thấy config drift giảm | Monitoring/release policy thay đổi |
| Catalog cải thiện ownership | Time-to-owner/support routing | Developer tìm owner dễ hơn | Ownership cleanup campaign |

### 21.2. Tìm negative cases

Ví dụ:
- Team adopt nhiều nhưng lead time không giảm.
- Team không dùng portal nhưng delivery tốt hơn qua API.
- Team có TTU tốt nhưng change failure tăng.
- Capability có adoption thấp nhưng người dùng hài lòng.
- Team control được hưởng lợi từ shared platform changes.

Negative cases giúp refine theory of change.

### 21.3. Contribution narrative

Một narrative có thể nói:
“Trong nhóm service API đã dùng template và golden path deployment, setup rework và pipeline-related support contacts giảm. Delivery lead time cũng giảm trong cùng kỳ. CI runner upgrade diễn ra đồng thời và có khả năng đóng góp vào build time. Evidence từ journey traces và interview cho thấy IDP loại bỏ một số bước cấu hình lặp; vì vậy IDP có bằng chứng đóng góp vào workflow improvement, nhưng chưa thể quy toàn bộ mức giảm lead time cho IDP.”

## 22. Data quality và causal validity

Metric sai có thể tạo ra causal story sai.

### 22.1. Kiểm tra exposure

- Team/service có thực sự dùng capability?
- Adoption timestamp đúng?
- Bot/automation có bị tính nhầm?
- Treatment group có bị phân loại dựa trên future behavior?
- Shared capability có tạo spillover?

### 22.2. Kiểm tra outcome

- Metric contract ổn định?
- Event source authoritative?
- Denominator có thay đổi?
- Team/service mapping effective-dated?
- Failed/pending/unknown có bị bỏ?
- Workload mix có đổi?

### 22.3. Kiểm tra comparison

- Baseline trends có tương tự?
- Sample size đủ?
- Population có overlap?
- Control group có nhận shared changes?
- Exclusions có được công bố?
- Có survivorship/selection bias?

### 22.4. Robustness checks

Có thể thử:
- Alternate time windows.
- Alternate outcome definitions.
- Excluding major incident periods (và báo rõ).
- Service-class stratification.
- Placebo rollout dates.
- Sensitivity to unmatched teams.
- Different adoption thresholds.

Không chọn chỉ kết quả thuận lợi; ghi trước các checks quan trọng.

## 23. Statistical uncertainty và practical significance

Một estimated effect luôn có uncertainty.

### 23.1. Báo sample và uncertainty

Nêu:
- Số team/service/change.
- Observation window.
- Median/percentile hoặc mean phù hợp.
- Confidence interval/credible interval nếu phương pháp hỗ trợ.
- Missingness/censoring.
- Variance giữa các team.

### 23.2. Statistical significance không phải business value

Một cải thiện nhỏ có thể có p-value thấp khi sample rất lớn nhưng không đáng kể với developer. Ngược lại, một cải thiện lớn ở nhóm nhỏ có thể quan trọng nhưng uncertainty rộng.

### 23.3. Practical threshold

Xác định trước mức thay đổi có ý nghĩa:
- Giảm 15 phút provisioning wait.
- Giảm 20% manual intervention.
- Không tăng change failure vượt ngưỡng.
- Tăng tỷ lệ service mới dùng golden path.
- Cải thiện task success mà không làm policy bypass tăng.

Các ngưỡng cần dựa baseline và nhu cầu, không sao chép máy móc.

### 23.4. Tránh p-hacking và cherry-picking

Không thử nhiều metric/window rồi chỉ báo con số tốt nhất. Ghi primary outcome và secondary outcomes trước; mọi exploratory finding cần được đánh dấu.

## 24. Impact dashboard và review

### 24.1. Exposure/adoption

- Eligible team/service population.
- Enabled/adopted/embedded share.
- Qualifying journey volume.
- Capability/template/platform version.
- Adoption intensity.

### 24.2. Workflow mechanism

- Self-service completion.
- Manual intervention/assisted journey.
- Provisioning TTU.
- Queue/approval/rework.
- Pipeline configuration drift.
- Support demand.

### 24.3. Delivery outcomes

- Change lead time.
- Deployment frequency.
- Change failure/recovery.
- Throughput/WIP.
- SLO/reliability.
- Service-class breakdown.

### 24.4. Guardrails

- Security/policy.
- Incident severity.
- Access correctness.
- Artifact integrity.
- Verification coverage.
- Developer satisfaction.
- Data quality.

### 24.5. Attribution context

- Rollout dates.
- CI/toolchain changes.
- Policy/review changes.
- Team/staffing changes.
- Migration/reorg.
- Incident/release calendar.
- Research themes and confidence.

### 24.6. Ví dụ impact summary

| Dimension | Trước | Sau | Đọc cùng bằng chứng |
| --- | ---: | ---: | --- |
| Golden-path coverage | 30% | 65% | Exposure tăng |
| Manual provisioning rate | 38% | 17% | Workflow thay đổi |
| Environment TTU p90 | 50 phút | 28 phút | Gần cơ chế IDP |
| Change lead time median | 4,2 ngày | 3,4 ngày | Delivery outcome cải thiện |
| Deployment frequency | 1,8/tuần | 2,2/tuần | Throughput tăng |
| Change failure rate | 10% | 10,5% | Guardrail hơi xấu |
| Recovery time p90 | 65 phút | 60 phút | Cải thiện nhẹ |
| Security policy bypass | 0 | 0 | Guardrail giữ ổn định |

Số liệu minh họa. Bảng cho thấy adoption và workflow metrics thay đổi cùng delivery outcome; để quy kết mức tác động cần comparison/counterfactual và kiểm tra confounders.

## 25. Viết impact report: claim, evidence và limitation

Một impact report ngắn nên có:

1. **Question:** quyết định nào cần hỗ trợ?
2. **Intervention:** capability/version/rollout.
3. **Population/exposure:** ai thực sự dùng và ở mức nào?
4. **Theory of change:** cơ chế dự kiến.
5. **Baseline/comparison:** trước, sau và counterfactual.
6. **Outcome:** thay đổi nào quan sát được?
7. **Mechanism evidence:** workflow/mediator có thay đổi?
8. **Guardrails:** quality/security/reliability ra sao?
9. **Alternative explanations:** yếu tố khác có thể đóng góp?
10. **Confidence/limitations:** điều gì có thể và chưa thể kết luận?
11. **Decision:** mở rộng, điều chỉnh, giữ, hoặc nghiên cứu thêm?
12. **Next measurement:** đo gì và khi nào?

### 25.1. Cách viết claim có mức độ

| Mức claim | Cách diễn đạt |
| --- | --- |
| Descriptive | “Lead time giảm sau rollout ở nhóm được quan sát.” |
| Associational | “Team có adoption cao có lead time thấp hơn trong kỳ.” |
| Contribution | “Evidence cho thấy IDP góp phần giảm manual setup và queue.” |
| Quasi-causal | “Ước lượng DiD cho thấy nhóm rollout cải thiện thêm so với control, dưới giả định parallel trends.” |
| Causal | Chỉ dùng khi design/assumptions đủ hỗ trợ kết luận nhân quả |

### 25.2. Nêu limitation rõ ràng

Ví dụ:
- Nhóm pilot được chọn vì maturity cao.
- CI upgrade diễn ra cùng thời điểm.
- Control group nhận shared template changes.
- Event history trước rollout thiếu.
- Sample nhỏ ở service class stateful.
- Outcome window chưa đủ cho recovery metrics.

### 25.3. Không overclaim ROI

Giảm 10 phút provisioning không tự động quy đổi thành 10 phút developer productivity saved nếu developer vẫn phải chờ dependency khác. Muốn ước tính capacity/cost, cần effort data, counterfactual và assumptions công khai.

## 26. Bài thực hành: đánh giá tác động IDP tại Rental App

**Bối cảnh:** Rental App rollout golden path service creation và deployment cho 12 team trong quý 1; 12 team tương đồng chưa rollout trong cùng kỳ. Có dữ liệu 8 tuần trước và 8 tuần sau. Cùng thời điểm, tổ chức nâng cấp CI runners cho toàn bộ team và thay đổi quy trình code review ở một số team.

Số liệu minh họa:

| Metric | 12 team rollout trước | 12 team rollout sau | 12 team comparison trước | 12 team comparison sau |
| --- | ---: | ---: | ---: | ---: |
| Change lead time median | 5,0 ngày | 3,8 ngày | 4,8 ngày | 4,2 ngày |
| Deployment frequency | 1,5/tuần | 2,2/tuần | 1,6/tuần | 1,9/tuần |
| Change failure rate | 9% | 9,5% | 8,5% | 8,7% |
| Manual setup rate | 40% | 15% | 38% | 32% |
| Environment TTU p90 | 48 phút | 27 phút | 46 phút | 40 phút |

### 26.1. Nhiệm vụ A — Theory of change và exposure

1. Viết chuỗi capability → adoption → workflow → delivery outcome.
2. Định nghĩa treatment date.
3. Phân biệt enabled, tried, adopted và embedded.
4. Xác định unit phân tích phù hợp cho lead time và deployment frequency.
5. Xác định mediators gần nhất.

### 26.2. Nhiệm vụ B — Tính DiD mô tả

1. Tính thay đổi lead time của treatment và comparison.
2. Tính DiD lead time.
3. Tính thay đổi deployment frequency và DiD.
4. Tính thay đổi manual setup rate và DiD.
5. Diễn giải tại sao đây vẫn là ước lượng phụ thuộc assumptions.
6. Kiểm tra pre-trends trước khi đưa ra kết luận.

### 26.3. Nhiệm vụ C — Confounders và guardrails

1. CI runner upgrade tác động thế nào?
2. Code review policy thay đổi ở một số team gây bias gì?
3. Change failure rate tăng nhẹ cần xử lý thế nào?
4. Team rollout có được chọn vì maturity cao không?
5. Shared templates tạo spillover sang comparison không?
6. Chọn thêm data cần thu thập.

### 26.4. Nhiệm vụ D — Contribution narrative

1. Viết claim ở mức contribution phù hợp.
2. Kết hợp telemetry với interview/observation.
3. Nêu ít nhất ba alternative explanations.
4. Chọn decision: mở rộng, điều chỉnh hay nghiên cứu thêm.
5. Xác định primary outcome và guardrails cho wave tiếp theo.

### 26.5. Đáp án định hướng

- Lead time treatment: 3,8 - 5,0 = **-1,2 ngày**.
- Lead time comparison: 4,2 - 4,8 = **-0,6 ngày**.
- DiD lead time: -1,2 - (-0,6) = **-0,6 ngày**.
- Deployment frequency treatment: +0,7/tuần; comparison: +0,3/tuần; DiD mô tả: **+0,4 deployment/tuần**.
- Manual setup rate treatment: -25 điểm phần trăm; comparison: -6 điểm phần trăm; DiD mô tả: **-19 điểm phần trăm**.
- Environment TTU p90 treatment: -21 phút; comparison: -6 phút; chênh lệch thay đổi: **-15 phút**.

Những con số này chỉ là DiD minh họa. Cần kiểm tra parallel trends, thành phần team/service, treatment timing, CI runner effect và code review changes. Change failure rate tăng 0,5 điểm phần trăm ở treatment cần phân tích confidence interval, severity, sample và guardrail threshold; không thể kết luận chắc chắn chỉ từ hai tỷ lệ.

Một narrative phù hợp: “Trong 12 team rollout, golden path adoption đi cùng mức giảm manual setup và environment TTU. Chênh lệch thay đổi so với nhóm comparison gợi ý IDP có thể đóng góp vào cải thiện workflow và lead time. CI runner upgrade ảnh hưởng cả hai nhóm, trong khi code review policy thay đổi ở một số team làm giảm khả năng tách riêng tác động. Cần kiểm tra pre-trends, service mix và failure outcomes trước khi khẳng định causal effect hoặc mở rộng toàn bộ.”

## 27. Câu hỏi tự kiểm tra

**Câu 1.** Số template phát hành là delivery impact?  
**Đáp án:** Không. Đó là output.

**Câu 2.** Adoption cao có chứng minh delivery tốt hơn?  
**Đáp án:** Không. Cần kiểm tra workflow và outcome.

**Câu 3.** Vì sao cần theory of change?  
**Đáp án:** Để nêu cơ chế từ capability tới outcome và xác định evidence cho từng mắt xích.

**Câu 4.** Before/after có đủ chứng minh causal effect?  
**Đáp án:** Không. Có thể có confounders và thay đổi đồng thời.

**Câu 5.** Counterfactual là gì?  
**Đáp án:** Outcome giả định nếu can thiệp không xảy ra.

**Câu 6.** Team tự chọn pilot có thể gây bias gì?  
**Đáp án:** Selection bias; team mature/motivated có thể vốn đã tốt hơn.

**Câu 7.** Confounder khác mediator thế nào?  
**Đáp án:** Confounder ảnh hưởng treatment và outcome; mediator nằm trên đường tác động của treatment tới outcome.

**Câu 8.** Vì sao không nên điều chỉnh mediator một cách máy móc?  
**Đáp án:** Có thể loại bỏ một phần total effect cần đo.

**Câu 9.** DiD dựa trên assumption quan trọng nào?  
**Đáp án:** Parallel trends nếu không có treatment.

**Câu 10.** DiD có chứng minh assumption bằng một pre-period?  
**Đáp án:** Không. Cần nhiều pre-treatment observations và vẫn còn giới hạn.

**Câu 11.** ITS cần gì?  
**Đáp án:** Nhiều time points trước và sau intervention, cùng kiểm tra seasonality/concurrent changes.

**Câu 12.** Vì sao staged rollout có thể không ngẫu nhiên?  
**Đáp án:** Team sẵn sàng hoặc mature thường được chọn trước.

**Câu 13.** Intention-to-treat khác actual-use analysis thế nào?  
**Đáp án:** Một bên theo nhóm được phân bổ; bên kia theo mức sử dụng thực tế, dễ bị selection bias hơn.

**Câu 14.** Spillover làm gì với control group?  
**Đáp án:** Control có thể nhận lợi ích gián tiếp, làm chênh lệch treatment/control nhỏ đi.

**Câu 15.** Deployment frequency tăng luôn tốt?  
**Đáp án:** Không. Cần xem change failure, recovery và quality.

**Câu 16.** Change lead time cần định nghĩa gì?  
**Đáp án:** Start/end event, grain, population và observation window.

**Câu 17.** Contribution có giống causal attribution tuyệt đối?  
**Đáp án:** Không. Contribution mô tả bằng chứng IDP góp phần vào kết quả.

**Câu 18.** Vì sao cần negative cases?  
**Đáp án:** Để thử thách theory of change và tìm ngoại lệ.

**Câu 19.** Có nên quy đổi TTU giảm thành productivity saved trực tiếp?  
**Đáp án:** Không nếu chưa biết active effort, downstream wait và assumptions.

**Câu 20.** Impact report cần nêu gì ngoài con số kết quả?  
**Đáp án:** Exposure, baseline/comparison, mechanism, confounders, guardrails, confidence và limitations.

## 28. Checklist đánh giá tác động IDP

- [ ] Outcome, output, adoption và impact được phân biệt.
- [ ] Theory of change có cơ chế và assumptions cụ thể.
- [ ] Primary outcomes phù hợp capability và software delivery.
- [ ] Flow, stability, DX và guardrails được xem cùng nhau.
- [ ] Exposure/treatment có definition, timestamp và grain.
- [ ] Available/enabled/tried/adopted/embedded được phân biệt.
- [ ] Baseline và post-period đủ observation cycles.
- [ ] Metric contract và denominator nhất quán.
- [ ] Comparison group/counterfactual có rationale.
- [ ] Team maturity, architecture, staffing, policy và toolchain changes được ghi.
- [ ] Confounders, mediators và selection bias được phân biệt.
- [ ] Before/after không bị diễn giải thành causal proof.
- [ ] Matching có balance checks và không match trên post-treatment mediator.
- [ ] DiD có pre-trend diagnostics và assumptions.
- [ ] ITS có đủ time points và event annotations.
- [ ] Staged/randomized rollout ghi unit, contamination và treatment timing.
- [ ] Spillover/shared platform changes được xem xét.
- [ ] Delivery metrics có service/team grain và definitions rõ.
- [ ] Quality, reliability, security và compliance guardrails được giữ.
- [ ] Quantitative evidence được triangulate với interview/observation.
- [ ] Negative cases và alternative explanations được ghi.
- [ ] Uncertainty, sample size và practical significance được báo.
- [ ] Claim dùng đúng mức: descriptive, associational, contribution hoặc causal.
- [ ] Impact report nêu limitation, decision và next measurement.
- [ ] Privacy và purpose limitation được tuân thủ.
- [ ] Không dùng metric để xếp hạng cá nhân/team thiếu ngữ cảnh.
- [ ] STEP 4/readback không đồng nghĩa impact evaluation đã chạy hoặc QA học thuật.

## 29. Tổng kết

**Đánh giá tác động đến phân phối phần mềm mà không gán mọi thay đổi cho IDP** đòi hỏi nối được năng lực platform với adoption, thay đổi workflow và delivery outcome. Theory of change giúp xác định cơ chế; exposure model cho biết ai thực sự dùng capability; baseline và counterfactual giúp ước lượng điều có thể đã xảy ra nếu không có can thiệp. Confounders như team maturity, CI upgrade, staffing, policy, architecture và workload mix cần được ghi nhận.

Before/after hữu ích để mô tả nhưng yếu về causal attribution. Matched cohorts, difference-in-differences, interrupted time series, staged rollout hoặc randomized evaluation có thể tăng độ tin cậy khi assumptions phù hợp. Khi không thể xây counterfactual mạnh, contribution analysis kết hợp telemetry, workflow evidence và qualitative research cho phép mô tả phần đóng góp một cách trung thực.

Đừng tối ưu deployment frequency hoặc lead time riêng lẻ. Đọc cùng change failure, recovery, SLO, security, policy correctness và developer experience. Một kết quả có ý nghĩa cần cho thấy capability được sử dụng, workflow thực sự thay đổi, outcome có cải thiện và guardrails vẫn đạt. Đồng thời phải công bố yếu tố khác, uncertainty và những điều chưa thể kết luận.

Khi IDP team quản lý metric definitions, rollout exposure, comparison cohorts, research evidence và impact narrative có kiểm chứng, **Internal Developer Platform trở thành sản phẩm nội bộ có thể chứng minh đóng góp của mình vào phân phối phần mềm bằng bằng chứng có ngữ cảnh, thay vì nhận công cho mọi cải thiện xảy ra sau ngày ra mắt**.
