# Thiết lập dữ liệu ban đầu và so sánh theo nhóm trường hợp tương đương

Một tổ chức muốn biết liệu Internal Developer Platform (IDP) có giúp developer tạo và triển khai service nhanh hơn hay không. Dashboard hiện tại cho thấy team A có change lead time trung vị 2 ngày, còn team B là 5 ngày. Team A đã dùng golden path từ quý trước; team B mới bắt đầu pilot. Nếu chỉ so hai con số, có thể kết luận team A hưởng lợi từ IDP. Nhưng team A có service stateless, ít dependency và đội ngũ đã vận hành CI/CD nhiều năm; team B quản lý database và workload stateful, có approval/data controls nghiêm ngặt. Hai nhóm không bắt đầu từ cùng một điều kiện.

Đánh giá tác động cần một baseline đáng tin và những trường hợp đủ tương đồng để so sánh. Baseline cho biết tình trạng trước khi thay đổi theo cùng một định nghĩa. Comparison group giúp ước lượng xu hướng có thể xảy ra nếu nhóm được đánh giá không nhận capability. Case matching giúp tránh so sánh những journey khác bản chất, chẳng hạn database production với service scaffold development. Khi không thể tìm cặp tương đương hoàn hảo, cần phân tầng, chuẩn hóa hoặc mô hình hóa khác biệt và công bố giới hạn.

Bài này hướng dẫn **thiết lập dữ liệu ban đầu và so sánh theo nhóm trường hợp tương đương** cho Internal Developer Platform. Nội dung đi từ câu hỏi đánh giá, đơn vị phân tích, metric contract, baseline, data collection, case-mix, matching dimensions, cohort construction, analysis và sensitivity checks tới impact report. Trọng tâm là chất lượng dữ liệu và tính công bằng của so sánh, không phải chọn một phương pháp thống kê phức tạp cho mọi tình huống.

Một **Internal Developer Platform** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** khám phá service catalog, template, self-service API, guardrail, vận hành nền tảng và cách đo trải nghiệm nhà phát triển. Bài thuộc chương **Đo hiệu quả**, giúp xây dựng baseline và so sánh các trường hợp tương đương để đánh giá hiệu quả platform có ngữ cảnh.

Các schema, truy vấn, số liệu và phương pháp trong bài là ví dụ. Cần chọn grain, thời gian quan sát, dimension và phương pháp phân tích theo capability, dữ liệu thực tế và thiết kế rollout của tổ chức.

> **Nguyên tắc:** So sánh những trường hợp có cùng cơ hội, cùng định nghĩa outcome và bối cảnh đủ tương đồng. Ghi baseline trước khi can thiệp, giữ lại cả trường hợp pending/failed, kiểm tra chất lượng dữ liệu và giải thích khác biệt còn lại. Matching làm so sánh công bằng hơn trong những chiều đã đo; nó không tự tạo ra một thí nghiệm ngẫu nhiên.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định câu hỏi đánh giá và đơn vị phân tích phù hợp.
2. Thiết lập metric contract và data dictionary trước khi thu thập baseline.
3. Xác định eligible population, opportunity và observation window.
4. Phân biệt baseline, benchmark, comparison group và counterfactual.
5. Xây dựng baseline đủ đại diện cho biến động bình thường.
6. Thiết kế event/data model nối capability, journey, outcome và context.
7. Kiểm tra completeness, correctness, timeliness và consistency của dữ liệu.
8. Xác định case-mix dimensions ảnh hưởng đến kết quả.
9. Tạo nhóm trường hợp tương đương bằng stratification, exact/coarsened matching hoặc propensity score khi phù hợp.
10. Chọn matching unit và xử lý nhiều journey trong cùng team/service.
11. Tránh matching trên mediator hoặc biến phát sinh sau treatment.
12. Phân tích paired cases, cohort và standardized outcomes.
13. Đọc median, percentile, rate, distribution và uncertainty.
14. Nhận diện Simpson's paradox, selection bias, survivorship bias, missingness và spillover.
15. Thực hiện sensitivity checks và báo giới hạn.
16. Viết impact report có baseline, comparison, assumptions và confidence.
17. Thiết lập governance để baseline và comparison có thể tái lập.

## 2. Baseline, benchmark và comparison group

Các khái niệm này có liên quan nhưng không giống nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Baseline | Mức đo trước một thay đổi, theo metric contract đã xác định | 8 tuần TTU trước khi rollout provisioning API |
| Benchmark | Mốc tham chiếu để hiểu mức tương đối | Target nội bộ hoặc service class tương tự |
| Comparison group | Nhóm được quan sát trong cùng thời kỳ nhưng chưa nhận treatment tương ứng | Team chưa rollout golden path |
| Matched cases | Những journey/service/team có đặc điểm nền tương đồng | Hai database request cùng tier, environment và region |
| Counterfactual | Kết quả giả định nếu treatment không xảy ra | Lead time mà team rollout có thể có nếu chưa dùng IDP |

### 2.1. Baseline không nhất thiết là một con số

Một baseline tốt mô tả:
- Phân phối và xu hướng.
- Population và denominator.
- Capability/service class.
- Team maturity và workload mix.
- Seasonality và incident periods.
- Data quality và missingness.
- Metric definition/version.

Median 20 phút không đủ nếu không biết đó là 20 phút của request nào, trong môi trường nào và có bao nhiêu request chưa hoàn tất.

### 2.2. Benchmark không phải target tự động

Một service class khác có thể có baseline khác. Benchmark bên ngoài hoặc team khác chỉ hữu ích khi định nghĩa và bối cảnh tương đương. Không biến một con số tham khảo thành cam kết mà chưa xác nhận.

### 2.3. Comparison group không nhất thiết là control hoàn hảo

Nhóm chưa rollout có thể vẫn nhận shared platform improvements, CI upgrade hoặc tài liệu do adopter chia sẻ. Ghi nhận exposure gián tiếp và spillover.

### 2.4. Matched case không đồng nghĩa matched team

Có thể so sánh từng request database tương đương trong nhiều team; hoặc ghép team có baseline tương tự. Chọn grain theo câu hỏi và nơi treatment thực sự tác động.

## 3. Bắt đầu từ câu hỏi đánh giá

Một câu hỏi tốt xác định rõ:

- **Intervention:** capability IDP nào thay đổi?
- **Population:** ai/service/journey đủ điều kiện?
- **Outcome:** điều gì cần cải thiện?
- **Comparison:** so với thời điểm hoặc nhóm nào?
- **Context:** khác biệt nào có thể ảnh hưởng outcome?
- **Decision:** kết quả sẽ hỗ trợ quyết định gì?

Ví dụ:

“Đối với các request database development tier tiêu chuẩn ở region A, việc dùng self-service provisioning API có giảm request-to-usable p90 và manual intervention so với các request tương đương xử lý qua quy trình ticket trong cùng giai đoạn hay không?”

Câu hỏi này cụ thể hơn “IDP có làm mọi thứ nhanh hơn không?” vì nó xác định capability, case class, outcome và comparison path.

### 3.1. Phân biệt descriptive và evaluative question

- Descriptive: baseline TTU của database requests hiện tại là bao nhiêu?
- Comparative: request qua IDP nhanh hơn request qua ticket trong nhóm tương đương không?
- Evaluative: sau rollout, workflow và outcome thay đổi thế nào so với comparison group?
- Diagnostic: stage nào giải thích phần lớn chênh lệch?
- Decision: có đủ bằng chứng để mở rộng capability không?

### 3.2. Chọn một primary outcome

Ví dụ primary outcome là request-to-usable p90. Các diagnostic metrics có thể gồm queue wait, access binding, retry và manual assistance. Chọn trước để tránh chỉ báo metric thuận lợi sau khi nhìn kết quả.

### 3.3. Chọn outcome gần cơ chế

Nếu capability là template generator, setup time/rework gần cơ chế hơn business revenue. Nếu capability là catalog ownership, time-to-owner/support routing gần hơn deployment frequency. Không ép mọi capability phải chứng minh tác động trực tiếp lên production lead time.

## 4. Chọn đơn vị phân tích (unit of analysis)

Grain quyết định cách đếm, ghép cặp và diễn giải.

| Unit | Dùng khi | Rủi ro nếu chọn sai |
| --- | --- | --- |
| Request/journey | Đo request-to-usable hoặc manual steps | Nhiều request trong cùng team không độc lập |
| Service/component | Đo adoption, deployment hoặc reliability theo service | Service mới/cũ có lifecycle khác |
| Change/deployment | Đo lead time, deployment frequency, failure | Một service có nhiều changes và release cadence khác |
| Team | Đo rollout/adoption/workflow change theo team | Team size và composition thay đổi |
| Developer | Đo onboarding/task experience | Privacy, repeated observations và opportunity khác nhau |
| Team-week/service-week | Theo dõi time series | Aggregation che phân phối bên trong |

### 4.1. Unit phải khớp treatment

Nếu template được rollout cho cả team, team có thể là treatment assignment unit. Outcome vẫn có thể ở request/service level, nhưng phân tích cần tính clustering trong team.

### 4.2. Unit phải khớp outcome

- TTU: request/journey.
- Change lead time: change.
- Deployment frequency: service/team trong một window.
- Team adoption: team có qualifying use.
- First service: eligible member hoặc first-service journey.

Không dùng số deployment làm denominator cho request TTU.

### 4.3. Repeated measures

Một team tạo 100 requests không tương đương 100 team độc lập. Các observations trong team chia sẻ process, owner, tooling và workload. Phân tích cần cluster/aggregate phù hợp; không phóng đại sample size bằng cách coi mọi row độc lập.

### 4.4. Grain và ID phải được ghi trong data dictionary

Mỗi bảng fact cần mô tả một row đại diện cho điều gì, key nào unique, có thể có nhiều attempt hay không và cách deduplicate.

## 5. Định nghĩa metric contract trước baseline

Một metric contract nên bao gồm:

| Thành phần | Ví dụ |
| --- | --- |
| Metric name | Database request-to-usable duration |
| Purpose | Đo thời gian developer chờ database có thể dùng |
| Grain | Một valid database request journey |
| Start event | request.accepted |
| End event | capability.usable sau connection verification |
| Eligible population | Standard development database requests |
| Unit | Seconds/minutes |
| Aggregation | p50, p90, completed count, pending age |
| Exclusions | Duplicate/idempotent replay theo rule công bố |
| Treatment of states | Pending, denied, failed, cancelled riêng |
| Dimensions | Tier, region, team maturity, platform version |
| Source of truth | IDP orchestrator + verifier |
| Version/effective date | database-usable-v2 từ ngày áp dụng |

### 5.1. Giữ semantics ổn định

Nếu start event chuyển từ request accepted sang first UI click, baseline cũ không còn cùng nghĩa. Version metric và ghi break in series.

### 5.2. Denominator phải xác định trước

Không thay eligible population sau khi xem kết quả. Nếu có exclusion mới, ghi lý do, số case bị loại và phân tích sensitivity.

### 5.3. Tách outcome states

Completed, pending, blocked, denied, failed, cancelled, abandoned và unknown không nên bị gộp. Một số state không có duration hoàn chỉnh; vẫn cần hiển thị counts/age.

### 5.4. Định nghĩa success bằng domain contract

API trả HTTP 202 hoặc provider báo Ready có thể chỉ là intermediate state. Chọn end event thể hiện capability usable theo contract.

## 6. Xác định eligible population và opportunity

Một comparison chỉ công bằng khi hai nhóm có cơ hội tương tự để tạo ra outcome.

### 6.1. Eligibility

Ví dụ eligible database opportunity có thể yêu cầu:
- Team có quyền dùng database capability.
- Request thuộc tier được hỗ trợ.
- Environment là development.
- Region/provider nằm trong scope.
- Request hợp lệ theo schema.
- Nhu cầu phát sinh trong observation window.

### 6.2. Không có opportunity không phải non-adoption

Team không tạo database request trong tháng không phải là team từ chối IDP database provisioning. Họ không có opportunity để lựa chọn.

### 6.3. Eligibility snapshot

Lưu tại thời điểm opportunity:
- Team/service owner.
- Persona/role.
- Service class.
- Environment/risk.
- Capability availability.
- Policy applicability.
- Approved alternatives.
- Platform version.

Không dùng trạng thái hiện tại để suy ngược eligibility lịch sử.

### 6.4. Eligibility khác treatment

Một team có thể đủ điều kiện nhưng chưa enable capability. Một request có thể đủ điều kiện nhưng đi qua alternative path. Eligibility xác định population; treatment/exposure xác định can thiệp đã nhận.

## 7. Chọn baseline window

### 7.1. Dựa trên tần suất và biến động

| Metric/capability | Cách chọn window tham khảo |
| --- | --- |
| API latency/high-volume requests | Nhiều tuần đủ tải và pattern theo ngày |
| Service creation | Vài tháng nếu opportunity ít |
| Deployment frequency | Nhiều release cycles |
| Incident/recovery | Dài hơn vì event hiếm và severity khác nhau |
| Onboarding | Cohort đủ matured observation window |
| Quarterly adoption | Nhiều cohort hoặc quý tương đương |

Đây là gợi ý, không phải quy tắc. Chọn window theo volume, seasonality và lifecycle.

### 7.2. Bao phủ chu kỳ vận hành

Baseline nên bao gồm đủ ngày làm việc, release cadence, change windows và các giai đoạn workload bình thường. Nếu metric chịu ảnh hưởng theo ngày/tuần, một tuần đơn lẻ thường không đủ.

### 7.3. Ghi exceptional periods

Incident lớn, release freeze, migration, audit, holiday hoặc provider outage có thể làm baseline bất thường. Không âm thầm loại bỏ; annotate và báo cả phân tích có/không có giai đoạn đó nếu cần.

### 7.4. Baseline rolling hay fixed

- Fixed baseline: window cố định trước intervention, thuận tiện cho so sánh.
- Rolling baseline: cửa sổ di chuyển, hữu ích cho operational monitoring.
- Historical seasonal baseline: so với cùng kỳ/chu kỳ, hữu ích khi seasonality rõ.

Không thay baseline liên tục trong impact evaluation nếu làm mất mốc so sánh ban đầu.

## 8. Thu thập baseline: nguồn và event

Một baseline có thể cần dữ liệu từ nhiều hệ thống:

| Domain | Nguồn ví dụ | Dữ liệu cần |
| --- | --- | --- |
| IDP | Portal/API/orchestrator | Request, capability, journey, status |
| SCM | Git provider | Commit, PR, merge, repository |
| CI | Pipeline engine | Queue, build, checks, artifact |
| CD/GitOps | Deployment controller | Release, rollout, observed revision |
| Runtime | Health/observability | Health, SLO, incidents |
| Resource provider | Cloud/Kubernetes/database | Provisioning lifecycle |
| IAM | Identity/access service | Grant, binding, verification |
| Catalog | Service catalog | Owner, service class, metadata |
| Support | Ticket/intake | Case, reason, resolution |
| Policy | Policy engine/registry | Scope, decision, version |

### 8.1. Correlation IDs

Nối requestId, journeyId, operationId, componentId, changeId và deploymentId theo quan hệ rõ ràng. Không join chỉ dựa trên tên service hoặc timestamp gần nhau nếu có ID ổn định.

### 8.2. occurredAt và ingestedAt

Lưu thời điểm event thực sự xảy ra và thời điểm analytics nhận. Event late không nên kéo dài duration nếu source timestamp đáng tin.

### 8.3. Source of truth

Xác định hệ thống authoritative cho từng event. Portal click có thể cho biết intent; provider/controller/verifier mới xác nhận resource state.

### 8.4. Backfill lịch sử

Nếu cần backfill từ SCM/CI/provider logs, ghi nguồn, mapping rule, coverage và mức tin cậy. Không trộn event lịch sử suy diễn với event được instrument đầy đủ mà không đánh dấu.

## 9. Data dictionary và canonical dimensions

Một data dictionary giúp các nhóm dùng cùng ngôn ngữ.

| Field | Ý nghĩa | Quy tắc |
| --- | --- | --- |
| journey_id | ID duy nhất cho workflow | Không đổi qua retry |
| request_id | ID request canonical | Idempotency-aware |
| team_id | Team beneficiary tại thời điểm event | Effective-dated |
| service_id | Component/service liên quan | Stable canonical ID |
| capability | IDP capability | Controlled vocabulary |
| service_class | Kiểu workload | Versioned taxonomy |
| environment | Dev/staging/prod | Canonical enum |
| risk_class | Risk/data classification | Policy-owned |
| region | Region/provider scope | Canonical code |
| template_version | Template đã dùng | Immutable version |
| platform_version | Release/capability version | Release registry |
| policy_version | Policy áp dụng | Effective-dated |
| outcome | Terminal/intermediate status | Controlled states |
| start_at/end_at | Mốc metric | UTC, contract-defined |

### 9.1. Canonical IDs

Tên team/service có thể đổi. Dùng stable IDs và lưu mapping lịch sử. Không ghép dữ liệu chỉ bằng display name.

### 9.2. Taxonomy versioning

Service class, risk class, capability và outcome codes cần owner/version. Khi taxonomy đổi, cung cấp mapping và ghi effective date.

### 9.3. Missing values

Phân biệt:
- Unknown: chưa biết.
- Not applicable: không áp dụng.
- Not recorded: nguồn chưa ghi.
- Redacted: bị ẩn theo policy.
- Null by design: field không thuộc event.

Không thay tất cả bằng empty string hoặc một giá trị giả.

### 9.4. PII và secret hygiene

Không đưa secret, token, connection string, customer payload hoặc source code không cần thiết vào analytic facts. Dùng pseudonymous identifiers khi cần link.

## 10. Kiểm tra chất lượng baseline

Trước khi phân tích, kiểm tra ít nhất bốn chiều:

### 10.1. Completeness

- Có start/end events cho journey completed?
- Có status cho pending/failed?
- Có team/service/capability dimensions?
- Có source references?
- Có opportunity denominator?
- Có policy/platform version?

### 10.2. Correctness

- Event có đúng semantics?
- Timestamp order hợp lệ?
- ID có canonical?
- Outcome có được authoritative source xác nhận?
- Retry có bị đếm thành request mới?
- Duration có hợp lý?

### 10.3. Timeliness

- Event ingestion lag bao lâu?
- Dashboard có freshness timestamp?
- Late events có được reconcile?
- Baseline window đã đủ matured?

### 10.4. Consistency

- Cùng metric có cùng definition ở các team?
- Timezone và unit nhất quán?
- Team mapping có effective date?
- Outcome codes có giống nhau?
- Denominator có dùng cùng eligibility rule?

### 10.5. Quality score không thay issue log

Có thể tổng hợp completeness/validity nhưng vẫn phải giữ danh sách lỗi, số record ảnh hưởng, owner và cách xử lý. Không dùng một điểm data quality duy nhất để che missingness nghiêm trọng.

## 11. Xử lý missing, late và anomalous data

| Vấn đề | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Missing start event | Duration không xác định | Reconcile từ source, không tự bịa |
| Missing end event | Completed journey bị bỏ | Reconcile authoritative state |
| Late ingestion | Sai freshness/ordering | Dùng occurredAt và late-event correction |
| Duplicate event | Đếm trùng | Deduplicate bằng event ID/idempotency key |
| Clock skew | Duration âm/sai | Server time sync, source clock validation |
| Unknown outcome | Misclassification | Giữ unknown, điều tra |
| Right-censored journey | Completed-only bias | Báo pending age/survival method |
| Extreme duration | Có thể là real tail hoặc lỗi | Inspect case, không auto-delete |
| Missing dimension | Không match được case | Missingness category/sensitivity |
| Taxonomy drift | So sánh sai nhóm | Version/map effective-dated |

### 11.1. Không loại outlier tự động

Một request chờ 12 giờ có thể là lỗi dữ liệu hoặc một trải nghiệm thực sự tệ. Xác minh từng rule; báo raw và adjusted results nếu có exclusion.

### 11.2. Missingness có thể không ngẫu nhiên

Team gặp khó khăn có thể ít phát event hơn hoặc rời workflow. Nếu chỉ phân tích complete records, kết quả sẽ thiên về journey dễ hoàn tất. Phân tích missingness theo team, outcome và stage.

### 11.3. Reconciliation

So event counts với source systems; kiểm tra request có resource nhưng thiếu usable event, deployment có rollout nhưng không có health event và support case không link được journey.

### 11.4. Freeze baseline dataset

Khi baseline được phê duyệt, lưu query/version, window, eligibility snapshot và extract reference. Late corrections phải có audit trail; không sửa lịch sử âm thầm.

## 12. Case-mix: vì sao các trường hợp không tương đương?

Case-mix là tập đặc điểm của một request/service/team ảnh hưởng đến độ khó và outcome.

Ví dụ hai database requests có thể khác:
- Development vs production.
- Small vs large tier.
- Single-zone vs high availability.
- Region/provider.
- Data classification.
- Backup/restore requirements.
- Network topology.
- Approval path.
- Quota/capacity.
- Team maturity.
- Template/platform version.

Nếu nhóm IDP chủ yếu có dev-small còn nhóm comparison chủ yếu production-HA, so sánh TTU thô sẽ không công bằng.

### 12.1. Chọn dimensions trước khi xem kết quả

Dựa vào domain knowledge, policy và baseline data để chọn variables có thể ảnh hưởng outcome. Không chọn dimension chỉ vì nó làm kết quả đẹp.

### 12.2. Tránh over-segmentation

Quá nhiều dimension tạo ra nhiều cell rất nhỏ, khó so sánh và tăng disclosure risk. Chọn các yếu tố quan trọng nhất; gộp category có lý do và giữ transparency.

### 12.3. Không match mọi khác biệt

Mục tiêu là cân bằng những yếu tố nền liên quan đến treatment/outcome, không tạo ra hai nhóm giống hệt mọi thứ. Nếu case quá khác, có thể giới hạn scope hoặc báo không có common support.

## 13. Phân biệt confounder, mediator và outcome

| Loại biến | Ví dụ trong IDP evaluation | Cách dùng |
| --- | --- | --- |
| Baseline confounder | Team maturity trước rollout | Có thể dùng để stratify/match/adjust |
| Treatment/exposure | Golden path enabled/used | Xác định nhóm nhận can thiệp |
| Mediator | Manual setup giảm sau adoption | Phân tích cơ chế, không máy móc điều chỉnh khi ước lượng total effect |
| Outcome | Change lead time sau rollout | Kết quả cần đánh giá |
| Guardrail | Change failure/security violations | Kiểm tra trade-off |
| Post-treatment variable | Team training phát sinh sau rollout | Cẩn thận vì có thể nằm trên causal path |

### 13.1. Dùng baseline characteristics

Ưu tiên đặc điểm đo trước treatment: service class, baseline volume, team maturity, region, prior performance.

### 13.2. Không match trên hậu quả của treatment

Nếu IDP làm giảm manual intervention, không dùng manual intervention sau rollout làm matching variable cho total-effect analysis. Điều đó có thể loại bỏ cơ chế cần đo.

### 13.3. Training cần phân loại theo thời điểm

Training có trước rollout có thể là confounder; training là một phần intervention package có thể là co-intervention/mediator. Ghi rõ treatment definition.

## 14. Xây nhóm trường hợp tương đương bằng stratification

Stratification chia dữ liệu thành các tầng có case-mix gần nhau rồi so sánh trong từng tầng.

Ví dụ strata:
- Capability = database provisioning.
- Environment = development.
- Tier = standard.
- Region = region-a.
- Risk class = low.
- Team maturity = mature.
- Approval path = auto-approved.

### 14.1. Ưu điểm

- Dễ giải thích với product/platform owners.
- Không cần mô hình thống kê phức tạp.
- Làm rõ nơi không có overlap.
- Giữ được context domain.

### 14.2. Hạn chế

- Nhiều dimension làm strata nhỏ.
- Có thể còn imbalance bên trong strata.
- Không xử lý tốt mọi biến liên tục.
- Có thể loại nhiều observations không match.

### 14.3. So sánh trong strata

Tính outcome riêng trong mỗi stratum; sau đó aggregate bằng weights được định nghĩa trước, ví dụ theo distribution của eligible target population. Không average các median/percentile nhóm một cách tùy tiện.

### 14.4. Khi nào nên dùng

Dùng khi có vài dimension quan trọng, population đủ lớn và domain rules rõ. Nếu sample nhỏ, ưu tiên vài strata có ý nghĩa hơn tạo hàng trăm nhóm.

## 15. Exact và coarsened exact matching

### 15.1. Exact matching

Ghép các cases có cùng giá trị ở những dimension categorical quan trọng, ví dụ:
- Same capability.
- Same environment.
- Same tier.
- Same region.
- Same approval class.

Exact matching rõ ràng nhưng có thể không tìm được cặp cho nhiều case.

### 15.2. Coarsened exact matching

Chia biến liên tục thành bins có ý nghĩa trước khi ghép:
- Team size: 1–5, 6–15, 16–30.
- Prior lead time: dưới 2 ngày, 2–5 ngày, trên 5 ngày.
- Request size: small/medium/large theo quota class.

Bins cần được định nghĩa trước và có rationale. Không chọn cut points sau khi xem treatment effect.

### 15.3. Paired case comparison

Một treatment case được ghép với một hoặc nhiều comparison cases tương tự. So sánh outcome difference trong cặp hoặc set.

### 15.4. Không ép match khi không có support

Nếu production HA database chỉ có ở treatment group, không có common support để so với dev-small comparison. Thu hẹp estimand/scope hoặc mô tả riêng; đừng ghép một case không tương đồng chỉ để đủ cặp.

## 16. Propensity score matching: dùng khi nào?

Propensity score là xác suất một unit nhận treatment dựa trên các đặc điểm nền quan sát được.

~~~text
Propensity score = P(Treatment = 1 | baseline characteristics)
~~~

Có thể dùng logistic regression hoặc model phù hợp để ước lượng score, sau đó match/weight các unit có score gần nhau.

### 16.1. Ví dụ biến nền

- Team maturity trước rollout.
- Service class.
- Prior deployment frequency.
- Prior change lead time.
- Team size.
- Region/provider.
- Prior platform usage.
- Baseline risk/approval class.

### 16.2. Không đưa post-treatment variables vào score

Không dùng TTU sau rollout, manual intervention sau rollout hoặc adoption outcome xảy ra sau treatment để tạo propensity score cho treatment assignment.

### 16.3. Matching không xóa unobserved confounding

Propensity score chỉ cân bằng những biến được đo và model đúng. Leadership, motivation, engineering skill hoặc product pressure không được ghi nhận vẫn có thể gây bias.

### 16.4. Kiểm tra balance sau matching

Báo standardized mean differences hoặc balance diagnostics phù hợp; không chỉ báo số matched pairs. Kiểm tra common support và observations bị loại.

### 16.5. Không bắt buộc dùng propensity score

Với số team nhỏ, exact/stratified matching và case studies có thể minh bạch hơn. Model phức tạp không sửa được dữ liệu kém.

## 17. Matching ở cấp request, service hay team?

### 17.1. Request-level matching

Phù hợp khi outcome là request-to-usable. Match capability, tier, environment, region, approval path và request complexity. Cần tính clustering theo team/provider.

### 17.2. Service-level matching

Phù hợp khi outcome là deployment frequency, lead time hoặc reliability. Match service class, criticality, architecture, age, workload và release cadence.

### 17.3. Team-level matching

Phù hợp khi treatment rollout ở team và outcome là team-level adoption/delivery. Match baseline maturity, size, performance, ownership và toolchain.

### 17.4. Multilevel data

Một team có nhiều service; một service có nhiều requests/deployments. Có thể cần hierarchical/multilevel model hoặc cluster-robust inference để phản ánh cấu trúc lồng nhau.

### 17.5. Không trộn grain

Nếu matching ở team-level nhưng outcome ở request-level, mô tả cách team assignment được gắn vào request và cách uncertainty tính theo team cluster.

## 18. So sánh paired cases và chuẩn hóa outcome

### 18.1. Paired difference

Với từng matched pair:

\[
d_i = Y_{i,\text{IDP}} - Y_{i,\text{comparison}}
\]

Sau đó mô tả phân phối chênh lệch, median/mean phù hợp và uncertainty. Với outcome càng thấp càng tốt, giá trị âm có thể biểu thị cải thiện.

### 18.2. Standardized rate

Nếu strata có volume khác nhau, có thể chuẩn hóa theo target case-mix:

\[
R_{\text{standardized}} = \sum_s w_s R_s
\]

Trong đó \(R_s\) là rate trong stratum \(s\), \(w_s\) là trọng số của stratum trong target population và tổng weights bằng 1.

### 18.3. Chọn weights trước

Có thể dùng distribution của eligible population trước rollout hoặc một reference population được định nghĩa. Nếu weights thay đổi giữa kỳ, trend có thể đổi do composition chứ không phải performance.

### 18.4. Percentile không aggregate như mean

Không average p90 từng strata để tạo p90 chuẩn hóa. Có thể:
- Tính percentile trên pooled matched observations nếu estimand phù hợp.
- Dùng weighted empirical distribution.
- Báo percentile riêng theo strata.
- Dùng quantile model phù hợp.

Nêu rõ phương pháp và population.

### 18.5. Rate và denominator

Một failure rate 5% trên 20 deployments có uncertainty lớn hơn 5% trên 20.000 deployments. Luôn báo numerator, denominator và interval nếu có.

## 19. Simpson's paradox và case-mix shift

Simpson's paradox xảy ra khi xu hướng tổng hợp khác với xu hướng trong từng nhóm do composition thay đổi.

Ví dụ:

| Service class | IDP group success | Comparison success |
| --- | ---: | ---: |
| Simple API | 90/100 = 90% | 18/20 = 90% |
| Stateful service | 18/20 = 90% | 72/100 = 72% |
| Overall | 108/120 = 90% | 90/120 = 75% |

Trong ví dụ này IDP group có nhiều stateful services hơn? Bảng cho thấy cả hai strata đều có tỷ lệ IDP không thấp hơn, nhưng tổng chênh lệch bị ảnh hưởng bởi mix. Cần tính đúng weights và không diễn giải pooled rate nếu case-mix khác nhau.

Một ví dụ đảo chiều:

| Service class | IDP success | Comparison success |
| --- | ---: | ---: |
| Simple API | 18/20 = 90% | 90/100 = 90% |
| Stateful service | 72/100 = 72% | 18/20 = 90% |
| Overall | 90/120 = 75% | 108/120 = 90% |

Trong từng nhóm, hai phương pháp có outcome bằng nhau ở simple API và khác nhau ở stateful service; pooled result bị chi phối bởi tỷ trọng từng loại. Khi đọc, luôn kiểm tra strata và weights.

### 19.1. Composition shift theo thời gian

Sau rollout, team có thể đưa nhiều service đơn giản vào IDP trước. Median TTU giảm dù capability chưa cải thiện cho stateful workloads. Phân tầng theo service class và chuẩn hóa case-mix.

### 19.2. Báo cả crude và adjusted results

Crude result phản ánh population thực tế; adjusted result giúp so sánh dưới case-mix chuẩn. Cả hai trả lời câu hỏi khác nhau. Không giấu crude result nếu adjusted result thuận lợi hơn.

### 19.3. Kiểm tra strata có đủ sample

Một stratum quá nhỏ không nên tạo kết luận chắc chắn. Gộp theo domain logic hoặc báo insufficient evidence.

## 20. Baseline theo time series và cohort

### 20.1. Time-series baseline

Tạo metric theo ngày/tuần/tháng với:
- Numerator/denominator.
- Median/percentile.
- Pending/failed/unknown.
- Capability/platform version.
- Incident/release annotations.
- Data freshness.

### 20.2. Cohort baseline

Cohort có thể dựa trên:
- Ngày team enable capability.
- First qualifying use.
- Service creation date.
- Membership effective date.
- Template/platform version.

Chọn cohort theo câu hỏi và tránh trộn start dates khác nhau.

### 20.3. Matured cohort

Với activation hoặc first-service completion trong 30 ngày, chỉ so các cohort đã có đủ 30 ngày quan sát. Các cohort mới hơn là right-censored; báo riêng.

### 20.4. Calendar time và event time

Calendar time cho biết thay đổi theo ngày/tuần; event time cho biết thời gian kể từ rollout hoặc first use. Có thể cần cả hai để hiểu rollout effect và seasonality.

## 21. Ví dụ baseline và matching cho database provisioning

**Bối cảnh:** Đánh giá self-service database provisioning API. Baseline có 8 tuần trước rollout và 8 tuần sau rollout. Comparison group là các request qua ticket ở những team chưa enable API.

Matching dimensions:
- Database tier: standard.
- Environment: development.
- Region: region-a.
- Data class: non-sensitive.
- Approval path: auto-approved.
- Team maturity: medium/mature.
- Request size: small/medium.
- Provider: same managed database platform.

### 21.1. Baseline

| Metric | IDP team trước | Comparison cùng kỳ |
| --- | ---: | ---: |
| Eligible requests | 120 | 115 |
| Request-to-usable p50 | 34 phút | 33 phút |
| Request-to-usable p90 | 78 phút | 76 phút |
| Manual assistance rate | 32% | 30% |
| Failed/unknown share | 6% | 5% |

### 21.2. Sau rollout

| Metric | IDP team sau | Comparison cùng kỳ |
| --- | ---: | ---: |
| Eligible requests | 140 | 122 |
| Request-to-usable p50 | 19 phút | 31 phút |
| Request-to-usable p90 | 43 phút | 74 phút |
| Manual assistance rate | 12% | 28% |
| Failed/unknown share | 5% | 5% |

Số liệu minh họa. Trước rollout hai nhóm có baseline khá gần ở các metric đã chọn. Sau rollout, IDP group cải thiện rõ hơn comparison group, nhưng vẫn cần kiểm tra team/provider changes, request mix, parallelization và selection.

### 21.3. DiD mô tả cho median

- IDP group: 19 - 34 = -15 phút.
- Comparison group: 31 - 33 = -2 phút.
- Difference in changes: -15 - (-2) = -13 phút.

Đây là phép tính mô tả trên median; không nên gọi là DiD causal estimator chuẩn nếu không xác định estimator và assumptions phù hợp với distribution/clustered data.

### 21.4. Điều cần kiểm tra thêm

- Pre-trends trong 8 tuần có song song không?
- API enablement có trùng provider capacity upgrade?
- Team có đổi approver/ownership?
- Request size/tier mix có cân bằng sau rollout?
- Ticket path có được cải tiến cùng lúc?
- Manual assistance được ghi nhận đồng nhất ở hai nhóm?
- Pending requests có bị loại khỏi p90?

## 22. Data model cho baseline và matched cases

Một fact table cho journey có thể là:

~~~yaml
apiVersion: analytics.idp.example/v1
kind: DeliveryJourneyFact
metadata:
  id: journey-db-0042
spec:
  treatment:
    capability: database-self-service
    exposure: adopted
    enabledAt: "2026-10-01T00:00:00Z"
    firstUseAt: "2026-10-03T09:00:00Z"
  context:
    teamId: team-rentals
    serviceClass: standard-api
    environment: development
    region: region-a
    riskClass: low
    databaseTier: standard
    requestSize: small
    approvalPath: auto-approved
    teamMaturityAtBaseline: medium
  metric:
    contractVersion: database-usable-v2
    startAt: "2026-10-03T09:00:00Z"
    endAt: "2026-10-03T09:19:00Z"
    durationSeconds: 1140
  outcome:
    status: usable
    manualAssistance: false
  analysis:
    cohort: rollout-wave-1
    matchedSetId: match-db-standard-dev-a-07
~~~

### 22.1. Matched set ID

Lưu matchedSetId và matching method/version để tái lập analysis. Không cần lưu propensity score nếu không sử dụng; nếu có, ghi model/version và covariates.

### 22.2. Snapshot baseline characteristics

Team maturity, service class và prior performance cần snapshot trước treatment. Không overwrite bằng giá trị hiện tại.

### 22.3. Stage facts riêng

Một journey có nhiều stage/attempt; lưu stage fact riêng để không làm fan-out journey facts. Aggregate stage metrics trước khi join.

### 22.4. Analysis dataset không thay source of truth

Giữ source references, transformation version và lineage. Khi cần audit, truy ngược được tới authoritative events.

## 23. Query minh họa: xây baseline và matched comparison

Ví dụ SQL giả định có bảng journey_fact đã chuẩn hóa và matched_case chứa pair mapping.

~~~sql
-- Baseline distribution by comparable case class
SELECT
  capability,
  service_class,
  environment,
  region,
  database_tier,
  COUNT(*) AS completed_journeys,
  PERCENTILE_CONT(0.50) WITHIN GROUP (
    ORDER BY duration_seconds
  ) AS p50_seconds,
  PERCENTILE_CONT(0.90) WITHIN GROUP (
    ORDER BY duration_seconds
  ) AS p90_seconds
FROM journey_fact
WHERE eligible = TRUE
  AND outcome_status = 'usable'
  AND start_at >= :baseline_start
  AND start_at < :baseline_end
  AND contract_version = 'database-usable-v2'
GROUP BY
  capability, service_class, environment, region, database_tier;
~~~

Query paired cases:

~~~sql
SELECT
  m.matched_set_id,
  AVG(CASE WHEN j.treatment_group = 'idp'
      THEN j.duration_seconds END) AS idp_duration,
  AVG(CASE WHEN j.treatment_group = 'comparison'
      THEN j.duration_seconds END) AS comparison_duration
FROM matched_case m
JOIN journey_fact j
  ON j.journey_id = m.journey_id
WHERE j.outcome_status = 'usable'
GROUP BY m.matched_set_id;
~~~

Cú pháp percentile và conditional aggregation phụ thuộc warehouse. Ví dụ này minh họa cấu trúc; paired analysis thực tế cần xử lý nhiều cases mỗi set, missing pairs, cluster và phân phối phù hợp.

### 23.1. Không lọc chỉ completed mà quên pending

Query duration trên chỉ mô tả completed usable journeys. Dashboard phải hiển thị eligible count, pending age, failure, denied và unknown theo cùng cohort.

### 23.2. Pair cardinality

Nếu một matched set có nhiều treatment/comparison cases, cần xác định weights và estimand. Không average tùy tiện khi số case mỗi set khác nhau.

### 23.3. Tránh join fan-out

Aggregate stage/support/intervention facts về đúng grain trước khi join. Nếu một journey có nhiều contacts và stages, raw join sẽ nhân bản duration và count.

## 24. Kiểm tra balance và common support

### 24.1. Balance

Sau matching, so sánh baseline characteristics giữa nhóm:
- Team size/maturity.
- Prior lead time/frequency/failure.
- Service class/risk.
- Region/provider.
- Workload volume.
- Toolchain/platform version.

### 24.2. Standardized mean difference

Một diagnostic thường dùng là standardized mean difference (SMD) cho covariates. Giá trị tuyệt đối nhỏ hơn thường gợi ý balance tốt hơn, nhưng ngưỡng tham khảo không phải bảo đảm không còn bias. Chọn tiêu chí trước và giải thích.

### 24.3. Common support

Treatment và comparison cần có vùng covariate/propensity overlap. Nếu không overlap, effect không thể được ước lượng đáng tin cho toàn bộ population bằng matching đó.

### 24.4. Matched sample vs target population

Matching có thể loại cases khó ghép. Kết luận khi đó áp dụng cho matched population, không tự động áp dụng cho mọi team/service. Báo excluded share và đặc điểm của nhóm bị loại.

### 24.5. Weighting và extreme weights

Nếu dùng inverse probability weights, kiểm tra weights cực lớn và effective sample size. Trimming/normalization cần rule định trước và sensitivity analysis.

## 25. Đo outcome với distribution và uncertainty

### 25.1. Không chỉ báo trung bình

TTU/lead time thường skewed. Báo:
- p50/median.
- p75/p90/p95 nếu sample đủ.
- Histogram/buckets.
- Completed count.
- Pending age/count.
- Failure/unknown share.

### 25.2. Rate metrics

Báo numerator/denominator, rate và interval. Ví dụ change failure 4/80 = 5% cần đọc khác 400/8.000 = 5%.

### 25.3. Clustered observations

Nếu nhiều requests từ cùng team, uncertainty nên phản ánh cluster. Bootstrap có thể resample ở team level khi treatment/team assignment ở team; không resample từng request độc lập một cách máy móc.

### 25.4. Practical significance

Một thay đổi nhỏ có thể có ý nghĩa vận hành hoặc không. Xác định trước threshold gắn với developer need, capacity và risk; không chỉ dựa vào statistical significance.

### 25.5. Không average percentiles

Không lấy p90 của từng team rồi average. Tính từ distribution phù hợp hoặc dùng quantile model; giải thích weights/population.

## 26. Sensitivity analysis và negative controls

Một comparison đáng tin cần kiểm tra kết luận có bền vững không.

Có thể thử:
- Thay đổi baseline window trong phạm vi hợp lý.
- Dùng exact match so với coarsened match.
- Phân tích riêng service classes.
- Thử alternate outcome definitions đã xác định trước.
- Kiểm tra các matched cases bị loại.
- Placebo treatment date trước rollout.
- Negative-control outcome không được kỳ vọng bị capability tác động.
- Phân tích có/không có incident period, kèm lý do.
- Thay đổi adoption threshold.
- Kiểm tra effect ở cohort có/không có spillover.

### 26.1. Placebo date

Nếu model báo “tác động” ở một ngày rollout giả trước intervention, có thể tồn tại trend hoặc confounding chưa xử lý.

### 26.2. Negative-control outcome

Chọn outcome hợp lý mà capability không nên ảnh hưởng trực tiếp. Nếu nó cũng thay đổi tương tự, có thể có organization-wide change hoặc measurement artifact.

### 26.3. Không cherry-pick

Ghi protocol và báo checks đã thực hiện, kể cả khi kết quả không thuận lợi. Exploratory analysis cần được đánh dấu là exploratory.

## 27. Bias và giới hạn khi so sánh cases

| Bias/limitation | Biểu hiện | Cách giảm/ghi nhận |
| --- | --- | --- |
| Selection bias | Team tốt tự chọn adopter | Baseline matching, rollout design |
| Survivorship bias | Chỉ giữ completed journeys | Pending/censored analysis |
| Confounding | CI upgrade cùng thời điểm | Change log, comparison, sensitivity |
| Measurement bias | Một nhóm có telemetry tốt hơn | Coverage audit, common contract |
| Case-mix shift | Adopter nhận workload dễ hơn | Stratify/standardize |
| Regression to mean | Pilot được chọn vì đang có metric xấu | Nhiều pre-periods |
| Spillover | Control dùng template chia sẻ | Exposure mapping |
| Attrition | Team rời cohort hoặc reorganize | Effective-dated population |
| Missing not at random | Case khó thiếu event nhiều hơn | Missingness analysis |
| Small sample | Strata ít cases | Pool hợp lý, report uncertainty |

### 27.1. Matching không sửa được mọi bias

Matching chỉ cân bằng biến đã đo và chọn đúng. Nó không xử lý tự động động lực, leadership, kỹ năng hoặc thay đổi không quan sát.

### 27.2. No common support

Nếu treatment group có workload không tồn tại trong comparison, không nên extrapolate mạnh. Thu hẹp estimand hoặc thu thêm comparison cases.

### 27.3. Hạ mức claim khi dữ liệu yếu

Có thể báo descriptive comparison và case evidence thay vì causal estimate. Sự trung thực về uncertainty làm quyết định tốt hơn.

## 28. Operating process: baseline-to-comparison workflow

Một quy trình vận hành:

~~~mermaid
flowchart TD
    Q[Research question] --> C[Metric contract and eligibility]
    C --> B[Baseline and comparison windows]
    B --> D[Data quality and case-mix]
    D --> M[Stratify or match comparable cases]
    M --> A[Estimate outcomes and uncertainty]
    A --> S[Sensitivity checks and qualitative evidence]
    S --> R[Impact report and decision]
    R --> F[Follow-up measurement]
~~~

1. Chốt research question và decision.
2. Chọn treatment/capability và unit of analysis.
3. Định nghĩa metric contract và eligibility.
4. Xác định baseline/comparison windows.
5. Kiểm kê sources và event coverage.
6. Tạo canonical data dictionary.
7. Kiểm tra data quality và missingness.
8. Phân tích case-mix.
9. Chọn stratification/matching method.
10. Kiểm tra balance/common support.
11. Tính outcome và uncertainty.
12. Chạy sensitivity/negative controls.
13. Triangulate với qualitative evidence.
14. Viết findings, limitations và recommendation.
15. Lưu query, dataset version, decision log và owner.
16. Đặt lịch đo lại sau rollout.

### 28.1. Pre-analysis plan

Trước khi xem kết quả cuối, ghi:
- Primary outcome.
- Population/grain.
- Treatment definition.
- Matching covariates.
- Exclusion rules.
- Window.
- Analysis method.
- Guardrails.
- Sensitivity checks.
- Decision threshold.

### 28.2. Peer review

Nhờ domain owner kiểm tra eligibility/case-mix, analytics owner kiểm tra query/model và product owner kiểm tra diễn giải. Với phân tích có tác động quyết định lớn, cân nhắc reviewer thống kê/causal inference.

### 28.3. Reproducibility

Lưu SQL/model version, source snapshot, transformation version, matching parameters, random seed nếu có và report version. Không cần sao chép dữ liệu nhạy cảm sang nơi không được phép.

## 29. Impact report: trình bày baseline và matched comparison

Một report nên có:

- Câu hỏi và quyết định.
- Capability/intervention/version.
- Unit/population/eligibility.
- Baseline window và data quality.
- Comparison group rationale.
- Case-mix dimensions.
- Matching/stratification method.
- Balance/common support.
- Outcome crude và adjusted.
- Pending/failure/unknown.
- Guardrails.
- Sensitivity/negative controls.
- Qualitative evidence.
- Limitations/confidence.
- Decision/next measurement.

### 29.1. Ví dụ cách diễn đạt

“Trong các standard development database requests ở region A có case-mix tương đồng, nhóm dùng self-service API có request-to-usable p50 thấp hơn nhóm ticket trong kỳ quan sát. Baseline trước rollout của hai nhóm khá gần. Sau rollout, queue và manual assistance giảm ở nhóm IDP. Kết quả vẫn có thể chịu ảnh hưởng từ thay đổi provider capacity và việc team tự chọn enablement; do đó evidence hỗ trợ nhận định IDP đóng góp vào cải thiện workflow, chưa đủ để quy toàn bộ chênh lệch cho API.”

### 29.2. Báo crude và matched result

Crude result mô tả toàn bộ population; matched result mô tả nhóm có overlap và tương đồng theo covariates đã chọn. Hai con số có thể khác nhau. Nêu rõ estimand và population cho từng kết quả.

### 29.3. Nêu excluded cases

Nếu 30% treatment cases không có match, nói rõ nhóm đó là ai và vì sao không thể kết luận về họ. Không giấu phần khó ghép.

## 30. Bài thực hành: baseline và matched cases cho Rental App

**Bối cảnh:** Rental App muốn đánh giá golden path service creation. Có 10 team rollout và 10 team chưa rollout. Dữ liệu 6 tuần trước/sau; mỗi team có nhiều service journeys. Team rollout ban đầu lớn hơn và mature hơn. Hai nhóm cùng dùng một SCM, nhưng chỉ một phần team comparison dùng CI runner mới.

Bảng tổng hợp minh họa:

| Dimension | Rollout trước | Comparison trước |
| --- | ---: | ---: |
| Team count | 10 | 10 |
| Median team size | 18 | 11 |
| Mature team share | 80% | 40% |
| Stateless API share | 75% | 45% |
| Median setup lead time | 42 phút | 55 phút |
| Manual setup rate | 28% | 41% |

Sau rollout:

| Metric | Rollout sau | Comparison sau |
| --- | ---: | ---: |
| Median setup lead time | 24 phút | 46 phút |
| Manual setup rate | 12% | 34% |
| First-pass scaffold success | 91% | 82% |
| CI runner new-version share | 90% | 40% |

### 30.1. Nhiệm vụ A — Data contract

1. Chọn unit cho setup lead time và manual setup rate.
2. Định nghĩa start/end event.
3. Xác định eligible service class.
4. Liệt kê dimensions cần snapshot.
5. Quy định pending/failed/unknown.

### 30.2. Nhiệm vụ B — Baseline và comparability

1. Team rollout và comparison có tương đương không?
2. Những case-mix differences nào nổi bật?
3. Chọn matching dimensions.
4. Xác định common support.
5. Quyết định matching ở team hay journey level.
6. Nêu lý do không nên chỉ so median thô.

### 30.3. Nhiệm vụ C — Phân tích

1. Tính crude pre/post changes.
2. Giải thích vai trò của team maturity và stateless share.
3. CI runner version là confounder hay co-intervention trong câu hỏi này?
4. Đề xuất matched/stratified comparison.
5. Nêu sensitivity checks.
6. Xác định guardrails.

### 30.4. Nhiệm vụ D — Báo cáo

1. Viết claim descriptive.
2. Viết claim contribution thận trọng.
3. Nêu giới hạn do team size/maturity và CI runner.
4. Xác định dữ liệu cần bổ sung.
5. Đề xuất quyết định tiếp theo.

### 30.5. Đáp án định hướng

- Unit cho setup lead time là service creation journey; manual setup rate là tỷ lệ journey có ít nhất một qualifying manual intervention.
- Start có thể là first valid create request; end là service-created contract đạt, ví dụ repo/catalog/owner/CI bootstrap pass.
- Baseline cho thấy nhóm rollout lớn hơn, mature hơn và có stateless API share cao hơn; đây là khác biệt nền quan trọng.
- Matching có thể gồm service class, team maturity, baseline lead time, team size band, template/toolchain và CI runner version tại thời điểm phù hợp.
- Nếu runner upgrade xảy ra sau treatment và ảnh hưởng trực tiếp CI setup, cần phân loại là concurrent intervention/co-treatment; nếu baseline runner version đã khác trước, nó có thể là baseline confounder.
- Crude lead time: rollout giảm 18 phút; comparison giảm 9 phút. Chênh lệch thay đổi mô tả là -9 phút, nhưng chưa thể gọi causal nếu thiếu parallel-trend evidence và matching.
- Manual setup rate giảm 16 điểm phần trăm ở rollout và 7 điểm ở comparison; chênh lệch thay đổi -9 điểm phần trăm. Cần kiểm tra manual intervention capture có đồng nhất không.
- Guardrails: owner/metadata correctness, policy compliance, CI/security checks, failed deployment và rework.
- Claim phù hợp: “Nhóm rollout có cải thiện setup lead time và manual setup rate lớn hơn trong dữ liệu quan sát; nhóm cũng khác về maturity, service mix và CI runner exposure. Evidence gợi ý golden path đóng góp vào giảm thao tác cấu hình, nhưng cần matched analysis và kiểm tra runner effect trước khi quy kết.”

## 31. Câu hỏi tự kiểm tra

**Câu 1.** Baseline là gì?  
**Đáp án:** Mức đo trước intervention theo metric contract và population được định nghĩa.

**Câu 2.** Baseline có phải một con số median?  
**Đáp án:** Không. Cần distribution, denominator, context và data quality.

**Câu 3.** Benchmark có đồng nghĩa target?  
**Đáp án:** Không. Benchmark là reference; target cần được xác nhận theo nhu cầu và bối cảnh.

**Câu 4.** Comparison group là counterfactual hoàn hảo?  
**Đáp án:** Không. Nó chỉ giúp ước lượng counterfactual dưới assumptions.

**Câu 5.** Vì sao cần chọn unit of analysis?  
**Đáp án:** Để grain, treatment và outcome khớp nhau.

**Câu 6.** Team không tạo request trong kỳ có phải non-adopter?  
**Đáp án:** Không nếu không có eligible opportunity.

**Câu 7.** Vì sao phải version metric contract?  
**Đáp án:** Để giữ semantics và khả năng so sánh theo thời gian.

**Câu 8.** occurredAt khác ingestedAt thế nào?  
**Đáp án:** Một là lúc event xảy ra, một là lúc analytics nhận.

**Câu 9.** Case-mix là gì?  
**Đáp án:** Các đặc điểm của case ảnh hưởng độ khó và outcome.

**Câu 10.** Matching trên mediator hậu treatment có rủi ro gì?  
**Đáp án:** Có thể loại bỏ một phần tác động của treatment.

**Câu 11.** Exact matching có nhược điểm gì?  
**Đáp án:** Có thể loại nhiều cases khi nhiều dimensions không trùng hoàn toàn.

**Câu 12.** Propensity score có xử lý unobserved confounding?  
**Đáp án:** Không. Nó chỉ cân bằng covariates đã đo/model.

**Câu 13.** Common support là gì?  
**Đáp án:** Vùng covariate/propensity overlap giữa treatment và comparison.

**Câu 14.** Vì sao cần balance diagnostics?  
**Đáp án:** Để kiểm tra nhóm có thực sự cân bằng trên baseline characteristics đã chọn.

**Câu 15.** Có thể average p90 của các strata?  
**Đáp án:** Không. Cần pooled/weighted distribution hoặc quantile method phù hợp.

**Câu 16.** Simpson's paradox cảnh báo điều gì?  
**Đáp án:** Aggregate trend có thể khác trend trong từng subgroup do case-mix.

**Câu 17.** Pending requests có nên biến mất khỏi dashboard?  
**Đáp án:** Không. Báo pending age/count và censoring.

**Câu 18.** Matching làm nghiên cứu thành randomized experiment?  
**Đáp án:** Không. Unobserved bias vẫn có thể tồn tại.

**Câu 19.** Vì sao cần sensitivity checks?  
**Đáp án:** Để xem kết luận có bền vững với assumptions/choices hợp lý không.

**Câu 20.** Impact report cần nêu gì ngoài matched effect?  
**Đáp án:** Population, baseline, method, balance, exclusions, guardrails, limitations và confidence.

## 32. Checklist thiết lập baseline và matched comparison

- [ ] Câu hỏi đánh giá, intervention và decision được xác định.
- [ ] Unit of analysis khớp treatment và outcome.
- [ ] Metric contract có start/end, grain, denominator và version.
- [ ] Eligible population và opportunity được snapshot.
- [ ] Baseline window đủ chu kỳ và sample theo capability.
- [ ] Exceptional periods được annotate.
- [ ] Comparison group có rationale và exposure/spillover được ghi.
- [ ] Data dictionary có canonical IDs và taxonomy versions.
- [ ] Source of truth và correlation IDs được xác định.
- [ ] Completeness, correctness, timeliness và consistency được kiểm tra.
- [ ] Missing, late, duplicate, censored và anomalous records được xử lý minh bạch.
- [ ] Case-mix dimensions được chọn trước analysis.
- [ ] Confounder, mediator, outcome và guardrail được phân biệt.
- [ ] Matching/stratification method có rationale.
- [ ] Common support và balance diagnostics được báo.
- [ ] Matched sample exclusions và target population được công bố.
- [ ] Repeated observations/clustering được xử lý.
- [ ] Crude và adjusted outcomes được trình bày cùng population.
- [ ] Percentile/rate có numerator, denominator và uncertainty.
- [ ] Simpson's paradox và composition shifts được kiểm tra.
- [ ] Sensitivity/negative-control checks được định trước.
- [ ] Qualitative evidence bổ sung giải thích case differences.
- [ ] Impact report nêu assumptions, limitations và confidence.
- [ ] Query, model, dataset và matching versions có thể tái lập.
- [ ] Privacy, access và retention được tuân thủ.
- [ ] STEP 4/readback không đồng nghĩa baseline đã được chạy hoặc QA học thuật.

## 33. Tổng kết

**Thiết lập dữ liệu ban đầu và so sánh theo nhóm trường hợp tương đương** là nền tảng để đánh giá IDP công bằng và có thể tái lập. Baseline cần nhiều hơn một con số: nó cần metric contract, eligible population, opportunity denominator, observation window, case-mix, event quality và context về thay đổi vận hành. Comparison group và matched cases giúp trả lời câu hỏi “so với điều gì?” nhưng chỉ có giá trị khi unit, outcome và điều kiện nền được định nghĩa rõ.

Hãy bắt đầu bằng grain đúng, chọn những dimensions thực sự ảnh hưởng outcome và kiểm tra dữ liệu trước khi matching. Stratification hoặc exact/coarsened matching thường dễ giải thích; propensity score có thể hữu ích khi covariates nhiều và sample đủ, nhưng không loại bỏ unobserved confounding. Không match trên mediator hậu treatment, không ép ghép những case không có common support và không bỏ pending/failed khỏi câu chuyện.

Khi trình bày kết quả, báo cả crude và matched outcomes, denominator, sample size, balance, uncertainty, exclusions, guardrails và sensitivity checks. Kiểm tra case-mix shift và Simpson's paradox; kết hợp qualitative evidence để hiểu khác biệt mà telemetry không giải thích. Nếu dữ liệu chưa đủ, hạ mức claim và nói rõ điều còn chưa biết.

Khi IDP team duy trì metric contracts, event lineage, baseline snapshots và comparison cohorts có thể tái lập, **Internal Developer Platform có thể được đánh giá bằng những so sánh đúng bối cảnh, giúp tổ chức hiểu phần cải thiện nào thực sự gắn với capability và quyết định đầu tư tiếp theo dựa trên bằng chứng đáng tin cậy**.
