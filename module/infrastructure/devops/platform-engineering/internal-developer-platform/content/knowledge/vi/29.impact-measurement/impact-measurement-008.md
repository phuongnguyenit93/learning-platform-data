# Thiết lập dữ liệu ban đầu và so sánh theo nhóm trường hợp tương đương

Để biết Internal Developer Platform (IDP) có cải thiện cách developer xây dựng và vận hành service hay không, tổ chức cần một điểm xuất phát đáng tin cậy và cách so sánh công bằng. Nếu chỉ đo số lượng project được tạo sau khi ra mắt portal, chưa thể kết luận nền tảng làm developer nhanh hơn. Số liệu có thể tăng vì số team tăng, loại ứng dụng thay đổi, workload mùa vụ, nhân sự có kinh nghiệm hơn hoặc một chương trình migration diễn ra đồng thời.

Baseline (dữ liệu ban đầu) mô tả hiệu suất, chất lượng và trải nghiệm trước khi một capability hoặc golden path được áp dụng. Cohort (nhóm trường hợp) gom các service, team hoặc workflow có đặc điểm đủ tương đồng để so sánh. Khi thiết kế đúng, tổ chức có thể quan sát thay đổi theo thời gian, so sánh nhóm đã dùng IDP với nhóm chưa dùng, và giải thích giới hạn của kết luận.

Bài viết hướng dẫn xác định câu hỏi đo lường, xây baseline, định nghĩa metric và denominator, thiết kế cohort tương đương, chọn cửa sổ thời gian, kiểm soát yếu tố gây nhiễu, so sánh trước–sau và giữa các nhóm, dùng difference-in-differences khi phù hợp, kiểm tra chất lượng dữ liệu và trình bày kết quả có ngữ cảnh. Ví dụ xuyên suốt là đánh giá golden path tạo service mới cho `ledger-api` và các service cùng loại trong nhóm payments.

## Vì sao cần baseline và nhóm so sánh tương đương?

Một metric sau khi IDP được triển khai chỉ cho biết trạng thái ở một thời điểm. Muốn biết có cải thiện hay không, cần biết trạng thái trước đó và điều gì có thể đã thay đổi ngoài tác động của IDP.

Ví dụ, thời gian tạo service trung vị giảm từ 5 ngày xuống 2 ngày sau khi ra mắt self-service template. Đây là tín hiệu tích cực, nhưng có thể do:

- các service mới đơn giản hơn những service trước đó;
- team triển khai đã có kinh nghiệm với cùng template;
- một bước approval được thay đổi đồng thời;
- nhóm được đo đã được ưu tiên nhân lực;
- giai đoạn sau có ít yêu cầu production phức tạp;
- cách tính thời gian bắt đầu/kết thúc được thay đổi.

Baseline và cohort giúp tách một phần những khác biệt này. Chúng không tự động chứng minh quan hệ nhân quả, nhưng tạo nền tảng để đánh giá có trách nhiệm hơn.

### Baseline trả lời điều gì?

- Trước khi dùng capability, workflow mất bao lâu?
- Bao nhiêu bước phải làm thủ công hoặc cần ticket/approval?
- Tỷ lệ workflow hoàn tất, thất bại, retry hoặc cần hỗ trợ là bao nhiêu?
- Chất lượng release và độ ổn định vận hành ra sao?
- Developer mất bao nhiêu thời gian chờ và thời gian thao tác?
- Mức độ phân tán giữa các team/service có lớn không?

### Cohort trả lời điều gì?

- Những service nào có độ phức tạp và điều kiện vận hành tương đồng?
- Nhóm nào đã dùng IDP và nhóm nào chưa dùng trong cùng giai đoạn?
- Kết quả có khác nhau theo ngôn ngữ, environment, criticality hoặc kinh nghiệm team không?
- Có thể so sánh các nhóm mà không trộn workload hoàn toàn khác nhau không?

### Phân biệt ba loại kết quả

| Loại kết quả | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Descriptive | Mô tả điều đã quan sát | Median provisioning time tháng 11 là 2,1 ngày |
| Comparative | So sánh các nhóm/cửa sổ | Nhóm dùng golden path giảm 30% so với baseline |
| Causal estimate | Ước lượng thay đổi do can thiệp gây ra, với giả định rõ | Difference-in-differences ước lượng giảm thêm 0,8 ngày so với nhóm đối chứng |

Không nên gọi một kết quả descriptive hoặc comparative là causal impact nếu thiết kế không hỗ trợ kết luận nhân quả.

## Bắt đầu từ câu hỏi đo lường và phạm vi can thiệp

Trước khi thu thập dữ liệu, cần mô tả chính xác điều gì đang được đánh giá. “IDP có hiệu quả không?” quá rộng để chọn metric và cohort.

Một câu hỏi cụ thể có thể là: “Golden path tạo service Go mới có giảm thời gian từ lúc team gửi yêu cầu hợp lệ tới lúc service có deployment staging đã được xác minh, so với các service Go mới có độ phức tạp tương đương chưa dùng golden path hay không?”

### Xác định intervention

Intervention là capability hoặc thay đổi đang được đánh giá. Ghi rõ:

- tên capability: project template, self-service API, managed database, pipeline hoặc golden path;
- phiên bản và ngày bắt đầu cung cấp;
- nhóm đủ điều kiện sử dụng;
- nhóm thực sự sử dụng và mức độ sử dụng;
- các thay đổi đi kèm như policy, approval hoặc staffing;
- phạm vi environment/service được bao phủ;
- ngày bắt đầu adoption và cách xác định treatment.

Nếu template, pipeline và policy được triển khai cùng lúc, kết quả phản ánh gói thay đổi đó. Không nên quy toàn bộ tác động cho riêng template nếu không có cách tách riêng các thành phần.

### Định nghĩa đơn vị phân tích

Đơn vị phân tích có thể là:

| Đơn vị | Khi phù hợp | Hạn chế |
| --- | --- | --- |
| Workflow/journey | Đo thời gian và tỷ lệ hoàn tất một lần tạo service | Một team có thể tạo nhiều workflow tương quan |
| Service | Đo adoption, deployment và reliability theo service | Service khác nhau về quy mô/criticality |
| Team | Đo trải nghiệm, toil và năng suất ở cấp nhóm | Team size và workload thay đổi theo thời gian |
| Developer | Đo thời gian thao tác và trải nghiệm cá nhân | Cần bảo vệ privacy; hành vi trong cùng team không độc lập |
| Service-month/team-week | Theo dõi xu hướng panel theo thời gian | Cần xử lý dữ liệu lặp và thay đổi membership |

Đơn vị phải nhất quán giữa baseline và post-intervention. Nếu trước đây đếm ticket, sau đó đếm operation, cần định nghĩa mapping hoặc không so sánh trực tiếp.

### Xác định trigger và terminal state

Mỗi workflow cần event bắt đầu và kết thúc rõ ràng. Ví dụ journey tạo service:

- Trigger: request hợp lệ được platform chấp nhận hoặc workflow bắt đầu sau khi đủ thông tin.
- Intermediate states: validation, approval, repository creation, resource provisioning, pipeline setup, first deployment.
- Terminal success: service có repository, required resources và deployment staging được xác minh.
- Terminal failure: workflow dừng không thể tiếp tục theo policy.
- Abandoned/cancelled: người dùng hủy hoặc không tiếp tục trong khoảng thời gian được định nghĩa.

Không lấy thời điểm developer mở portal làm trigger nếu phần lớn thời gian chờ approval xảy ra trước khi họ gửi request. Không lấy HTTP `202 Accepted` làm terminal success nếu operation còn chạy.

## Thiết lập baseline đáng tin cậy

Baseline cần đại diện cho quy trình trước can thiệp và có dữ liệu đủ để đo biến thiên. Một khoảng thời gian dài hơn không luôn tốt hơn; quan trọng là bao phủ các chu kỳ và loại workflow phù hợp.

### Chọn cửa sổ baseline

Các yếu tố cần cân nhắc:

- độ dài workflow và tần suất phát sinh;
- mùa vụ, release freeze, peak period hoặc campaign;
- chu kỳ tuyển dụng, thay đổi team và migration;
- số lượng observation cần thiết;
- thay đổi lớn trong hệ thống đo lường;
- thời điểm platform capability đã bắt đầu được thử nghiệm.

Với workflow tạo service không diễn ra hàng ngày, có thể cần nhiều tháng để có đủ trường hợp tương đương. Với deployment event có tần suất cao, cửa sổ ngắn hơn có thể đủ nhưng cần xem seasonality và clustering theo service/team.

### Không dùng baseline bị nhiễm can thiệp

Nếu một số team đã thử template trong giai đoạn được coi là baseline, dữ liệu đó không còn đại diện hoàn toàn cho trạng thái trước can thiệp. Cần xác định adoption date theo service/team và phân loại pilot/early adopter riêng.

Các trường hợp có thể cần loại khỏi baseline hoặc đánh dấu:

- migration đặc biệt có hỗ trợ thủ công;
- incident lớn làm gián đoạn quy trình;
- service được tạo bằng workflow khác;
- thời gian dữ liệu thiếu hoặc instrumentation thay đổi;
- workflow bị hủy do nguyên nhân ngoài phạm vi;
- lần chạy test/demo không phải production journey.

Không loại observation chỉ vì nó làm kết quả xấu hơn. Quy tắc loại trừ phải được định nghĩa trước, có reason code và được áp dụng nhất quán cho mọi nhóm.

### Baseline phải lưu cả phân phối

Không chỉ lưu average. Với thời gian provisioning, lưu median, percentile 75/90, min/max hợp lý và phân phối theo nhóm. Một số ít workflow rất lâu có thể làm mean tăng mạnh; median mô tả trường hợp điển hình nhưng có thể che tail latency.

Ví dụ baseline minh họa:

| Metric | Giá trị baseline | Diễn giải |
| --- | ---: | --- |
| Journey completion time median | 4,8 ngày | Trường hợp điển hình |
| P90 completion time | 11,2 ngày | 10% workflow lâu hơn mức này |
| First-pass completion rate | 68% | Không cần retry hoặc can thiệp sửa lỗi |
| Manual touchpoints median | 5 | Số bước cần người khác xử lý |
| Human active effort median | 145 phút | Thời gian thao tác thực tế, không gồm chờ |
| Support tickets per 10 journeys | 3,4 | Tỷ lệ yêu cầu hỗ trợ |

Các con số chỉ là ví dụ, không phải benchmark ngành. Tổ chức cần tính từ dữ liệu của mình và công bố định nghĩa.

### Baseline cho metric có seasonality

Deployment frequency, incident rate và cloud cost có thể thay đổi theo traffic, release calendar hoặc campaign. Nên so sánh cùng kỳ tương đương hoặc đưa biến mùa vụ vào phân tích. Ví dụ, so sánh tháng có peak sale với tháng bình thường mà không điều chỉnh workload sẽ tạo kết luận sai.

## Định nghĩa metric, numerator và denominator

Metric chỉ có thể so sánh nếu công thức, scope, đơn vị và eligibility không thay đổi. Một tên metric giống nhau nhưng denominator khác nhau có thể dẫn đến kết luận trái ngược.

### Metric dictionary

Mỗi metric cần có:

- tên và mục đích;
- công thức tử số/mẫu số;
- đơn vị và aggregation window;
- event/source of truth;
- eligibility/exclusion rule;
- grain và segmentation dimensions;
- cách xử lý retry, duplicate và cancellation;
- data freshness và quality threshold;
- owner và version định nghĩa.

Ví dụ:

| Metric | Công thức | Lưu ý |
| --- | --- | --- |
| Journey completion rate | Completed eligible journeys / Started eligible journeys | Cần định nghĩa cohort và timeout cho abandoned |
| Median time to first deployment | Median(verified deployment time - accepted request time) | Chỉ tính deployment đạt postcondition |
| First-pass success rate | Journeys hoàn tất không retry/manual repair / eligible journeys | Phải định nghĩa retry ở cấp nào |
| Manual touchpoints | Tổng số human intervention / completed journeys | Không đếm bot action là human touch |
| Support rate | Tickets liên quan / eligible journeys × 100 | Ticket cần được liên kết đúng journey |
| Deployment frequency | Production deployments / service / time window | Phân biệt deployment với release/rollback |
| Change failure rate | Deployments gây rollback/hotfix/incident theo rule / eligible deployments | Có cửa sổ quan sát và severity rule |

### Định nghĩa denominator trước khi xem kết quả

Denominator phải phản ánh đúng population có cơ hội chịu tác động. Ví dụ journey completion rate không nên lấy tổng request bao gồm cả request test, duplicate hoặc request bị policy từ chối trước khi workflow bắt đầu, trừ khi mục tiêu là đo chất lượng toàn bộ intake.

Nên công bố số lượng observation cùng metric. `90% completion` từ 10 journey có độ bất định lớn hơn 90% từ 1.000 journey. Không hiển thị tỷ lệ mà không có sample size.

### Giữ semantics ổn định qua thời gian

Nếu đổi từ “first deployment accepted” sang “first deployment verified”, metric sau thay đổi không còn so sánh trực tiếp với baseline. Có ba cách:

1. Tính lại baseline từ raw event nếu đủ dữ liệu.
2. Chạy song song định nghĩa cũ và mới trong một khoảng để bridge.
3. Bắt đầu chuỗi metric mới và đánh dấu break in series.

Không nối hai chuỗi thành một đường liên tục mà không chú thích thay đổi định nghĩa.

## Thiết kế cohort tương đương

Cohort là nhóm đơn vị có đặc điểm quan trọng tương đồng. Mục tiêu không phải làm mọi service giống nhau, mà giảm khác biệt có thể ảnh hưởng kết quả ngoài intervention.

### Các dimension cần cân nhắc

| Dimension | Vì sao quan trọng | Ví dụ phân nhóm |
| --- | --- | --- |
| Workload type | Workflow khác nhau về yêu cầu hạ tầng | API, worker, batch, event consumer |
| Language/runtime | Toolchain và build time khác nhau | Go, Java, Node.js, Python |
| Environment | Approval và control khác nhau | Development, staging, production |
| Criticality | Gate, review và SLO khác nhau | Tier 1, Tier 2, internal utility |
| Architecture complexity | Dependency và topology ảnh hưởng thời gian | Stateless, database-backed, multi-region |
| Data classification | Security review và control khác nhau | Public/internal, confidential, regulated |
| Team size | Năng lực và phân công khác nhau | Small, medium, large team |
| Team experience | Familiarity ảnh hưởng learning curve | New-to-platform, experienced |
| Lifecycle stage | Service mới khác service migration | Greenfield, modernization, migration |
| Traffic/capacity | Load ảnh hưởng performance và cost | Low, medium, high traffic |
| Existing automation | Baseline maturity khác nhau | Manual, partially automated, automated |

Không cần match mọi dimension. Chọn các yếu tố có quan hệ hợp lý với outcome và có thể đo trước intervention. Tránh dùng biến được tạo ra bởi chính intervention làm tiêu chí match nếu điều đó loại bỏ một phần tác động cần đo.

### Exact matching và stratification

Exact matching ghép các trường hợp có cùng giá trị ở một số dimension quan trọng, ví dụ cùng language, workload type, environment và criticality. Cách này dễ giải thích nhưng có thể loại nhiều observation nếu population đa dạng.

Stratification chia dữ liệu thành các tầng tương đồng rồi so sánh trong từng tầng. Ví dụ so sánh service Go API tier 2 riêng, Java worker tier 1 riêng. Sau đó có thể tổng hợp bằng trọng số population đã chọn.

### Matching theo khoảng hoặc propensity score

Khi có nhiều biến, có thể ghép các service có độ tương đồng về team size, prior deployment frequency, complexity, traffic và automation maturity. Một phương pháp thống kê như propensity score matching có thể hỗ trợ cân bằng covariates, nhưng cần năng lực phân tích phù hợp, kiểm tra overlap và công bố assumptions.

Không dùng propensity score như một con số thần kỳ. Nếu nhóm treatment và comparison không có vùng common support, kết quả không thể được ngoại suy đáng tin cậy cho toàn population.

### Treatment cohort và comparison cohort

- **Treatment cohort:** service/team đủ điều kiện và đã sử dụng capability theo định nghĩa.
- **Comparison cohort:** service/team tương đồng nhưng chưa sử dụng trong cùng thời kỳ hoặc sử dụng sau.
- **Pilot cohort:** nhóm thử nghiệm sớm, có thể nhận thêm hỗ trợ và feedback đặc biệt.
- **Excluded cohort:** trường hợp không phù hợp để so sánh, có lý do được ghi nhận.

Phải phân biệt “được cung cấp” với “thực sự sử dụng”. Nếu team được quyền dùng template nhưng vẫn làm thủ công, intention-to-treat và as-treated sẽ cho câu trả lời khác nhau. Nên ghi cả eligibility, offer date, adoption date và mức độ sử dụng.

## Chọn nhóm đối chứng và thiết kế rollout

Nhóm đối chứng giúp ước lượng điều gì có thể đã xảy ra nếu nhóm treatment chưa nhận intervention. Trong môi trường nội bộ, randomization có thể khó vì team tự chọn sử dụng hoặc platform rollout theo thứ tự ưu tiên. Vẫn có thể thiết kế comparison tốt hơn bằng rollout theo wave, matched cohort hoặc phased adoption.

### Các thiết kế thường gặp

| Thiết kế | Cách thực hiện | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| Before-after | So cùng nhóm trước và sau | Dễ triển khai | Không tách được trend và thay đổi đồng thời |
| Concurrent comparison | So treatment với nhóm chưa dùng trong cùng thời gian | Giảm ảnh hưởng mùa vụ chung | Hai nhóm có thể khác nhau từ đầu |
| Matched cohort | Ghép các trường hợp tương đồng | Tăng comparability | Chỉ cân bằng được biến quan sát |
| Staggered rollout | Triển khai theo wave, nhóm chưa tới lượt làm comparison tạm thời | Tạo nhiều điểm quan sát | Cần kiểm soát spillover và thời điểm adoption |
| Randomized rollout | Phân bổ ngẫu nhiên khi khả thi | Hỗ trợ suy luận nhân quả | Có thể khó về fairness, capacity hoặc governance |
| Difference-in-differences | So thay đổi treatment với thay đổi comparison | Kiểm soát trend chung theo giả định | Cần kiểm tra parallel trends và composition |

### Chọn rollout theo wave

Nếu không thể randomize, có thể chia wave theo readiness hoặc capacity nhưng cần ghi rõ lý do. Nếu wave đầu chỉ gồm team giỏi nhất, kết quả ban đầu có thể cao hơn khi rollout cho toàn tổ chức. Cần giữ một nhóm chưa triển khai trong cùng thời gian nếu có thể và theo dõi selection bias.

### Tránh contamination và spillover

Comparison cohort có thể bị ảnh hưởng gián tiếp: team chưa dùng template nhưng dùng pipeline mới; developer chuyển từ team treatment sang control; tài liệu và training được chia sẻ; platform capacity cải thiện cho tất cả team. Ghi lại các exposure này và xác định unit of assignment phù hợp.

Nếu spillover không thể tránh, kết quả cần được mô tả là tác động của rollout ở mức tổ chức hoặc mức exposure, không phải tác động riêng của một team.

## So sánh trước–sau một cách nhất quán

So sánh trước–sau hữu ích để mô tả thay đổi trong cùng một cohort. Cần giữ cùng metric definition, scope, window và eligibility.

### Absolute change và relative change

Giả sử median time to first deployment giảm từ 5 ngày xuống 3,5 ngày:

- Absolute change: `3,5 - 5 = -1,5 ngày`.
- Relative change: `(3,5 - 5) / 5 = -30%`.

Với metric càng thấp càng tốt, có thể mô tả “giảm 1,5 ngày, tương đương 30%”. Với completion rate tăng từ 60% lên 75%, absolute change là +15 percentage points; relative change là +25%. Không gọi +15 điểm phần trăm là +15% nếu ý nghĩa là thay đổi tỷ lệ tương đối.

### So sánh distribution, không chỉ average

Nên xem median và tail percentile, tỷ lệ hoàn tất, failed/abandoned và phân phối theo cohort. Một quy trình có median giảm nhưng P90 tăng có thể đang cải thiện cho đa số nhưng làm một nhóm trường hợp phức tạp tệ hơn.

Với sample nhỏ, trình bày raw count và individual observations khi phù hợp, đồng thời tránh tạo kết luận mạnh từ một vài trường hợp.

### Chọn cùng kỳ quan sát

So sánh cùng số tuần/tháng hoặc cùng số workflow. Với metric có lag, cần chờ đủ follow-up window. Ví dụ change failure rate cần cửa sổ để phát hiện rollback/incident sau deployment; nếu nhóm sau chỉ mới chạy một ngày, tỷ lệ có thể thấp giả tạo.

## Difference-in-differences khi có nhóm so sánh

Difference-in-differences (DiD) so sánh mức thay đổi của treatment cohort với mức thay đổi của comparison cohort trong cùng khoảng thời gian.

Giả sử outcome là median/mean time to provision (đơn vị ngày) và thấp hơn là tốt hơn:

| Nhóm | Trước | Sau | Thay đổi |
| --- | ---: | ---: | ---: |
| Treatment: dùng golden path | 5,0 | 3,2 | -1,8 |
| Comparison: chưa dùng | 4,8 | 4,2 | -0,6 |

Ước lượng DiD:

\[
DiD = (3.2 - 5.0) - (4.2 - 4.8) = -1.2\text{ ngày}
\]

Trong ví dụ này, treatment giảm thêm 1,2 ngày so với thay đổi của comparison. Đây là ước lượng minh họa; không thể kết luận causal nếu các giả định quan trọng không hợp lý.

### Giả định parallel trends

DiD thường dựa trên giả định rằng nếu không có intervention, treatment và comparison sẽ có xu hướng thay đổi tương tự. Nên kiểm tra nhiều kỳ trước intervention để xem trend có tương đồng không. Nếu nhóm treatment đã cải thiện nhanh hơn từ trước, kết quả DiD có thể bị lệch.

### Các rủi ro khác

- composition của cohort thay đổi sau intervention;
- nhóm comparison nhận một capability khác;
- rollout timing phụ thuộc vào readiness hoặc performance;
- metric definition thay đổi giữa kỳ;
- spillover giữa team;
- sự kiện lớn chỉ tác động tới một nhóm;
- sample size nhỏ hoặc observation phụ thuộc trong cùng team.

Với rollout theo nhiều wave và thời điểm adoption khác nhau, phân tích DiD cần phương pháp phù hợp với staggered treatment; không nên áp dụng công thức hai nhóm đơn giản một cách máy móc.

## Ví dụ thiết kế baseline và cohort cho golden path

Platform team muốn đánh giá golden path tạo service Go API mới. Phạm vi là các service nội bộ mới, không bao gồm migration legacy và workload batch.

### Câu hỏi và outcome

“Trong các service Go API tier 2 mới, golden path có giảm thời gian từ request hợp lệ tới deployment staging đã xác minh và giảm số lần cần hỗ trợ thủ công hay không?”

Primary outcome:

- median accepted-to-verified-staging time;
- first-pass completion rate.

Secondary outcome:

- human active effort;
- manual touchpoints;
- support tickets per journey;
- failure/retry rate;
- change failure rate sau khi bắt đầu production deployment.

Guardrails:

- security policy violations;
- deployment health/SLO;
- cost per service;
- P90 provisioning time.

### Xây cohort

| Thuộc tính | Treatment | Comparison |
| --- | --- | --- |
| Workload | Go HTTP API | Go HTTP API |
| Lifecycle | Greenfield service | Greenfield service |
| Criticality | Tier 2 | Tier 2 |
| Environment target | Staging trước, production sau | Staging trước, production sau |
| Architecture | Stateless + managed database | Stateless + managed database |
| Team experience | Có phân tầng new/experienced | Cùng phân tầng |
| Automation maturity | Baseline tương đương | Baseline tương đương |
| Adoption | Golden path version 2.4 | Quy trình hiện tại, chưa dùng golden path |

Không ghép một service production multi-region với một utility service chỉ vì cả hai dùng Go. Nếu cohort nhỏ, cần báo rõ và giảm mức độ khẳng định.

### Baseline và observation window

- Baseline: 12 tuần trước ngày rollout, sau khi loại pilot và test journey theo rule đã định trước.
- Post period: 8 tuần sau khi cohort đủ điều kiện sử dụng golden path.
- Comparison: nhóm chưa tới wave rollout trong cùng 8 tuần.
- Follow-up: thêm 14 ngày để ghi nhận failure/rollback sau deployment.

Các mốc là ví dụ thiết kế. Thời lượng thật phụ thuộc tần suất tạo service và tốc độ phát sinh đủ observation.

### Metric definitions

| Metric | Trigger | Terminal/denominator |
| --- | --- | --- |
| Provisioning time | Request hợp lệ được accepted | Staging deployment verified |
| First-pass completion | Operation bắt đầu | Hoàn tất không retry/manual repair |
| Human effort | Bắt đầu một human work segment | Tổng phút active effort trên journey |
| Support rate | Journey eligible | Số journey có ticket liên quan / total journey |
| Change failure rate | Production deployment | Deployment gây rollback/hotfix/incident trong follow-up window |

### Kết quả minh họa

| Metric | Treatment baseline | Treatment post | Comparison baseline | Comparison post |
| --- | ---: | ---: | ---: | ---: |
| Median provisioning time | 5,0 ngày | 3,2 ngày | 4,8 ngày | 4,2 ngày |
| First-pass completion | 68% | 88% | 70% | 78% |
| Human effort median | 145 phút | 72 phút | 138 phút | 120 phút |
| Support tickets / 10 journeys | 3,4 | 1,5 | 3,2 | 2,8 |

Các con số hoàn toàn minh họa. Provisioning time DiD là -1,2 ngày; first-pass completion tăng 20 điểm phần trăm ở treatment và 8 điểm ở comparison, nên chênh lệch thay đổi là +12 điểm phần trăm. Human effort giảm 73 phút ở treatment và 18 phút ở comparison, chênh lệch thay đổi là -55 phút.

Kết luận phù hợp: “Trong cohort Go API tier 2 được quan sát, nhóm sử dụng golden path có mức giảm thời gian provisioning và human effort lớn hơn nhóm comparison trong cùng kỳ. Kết quả phù hợp với giả thuyết golden path cải thiện self-service, nhưng cần kiểm tra parallel trends, composition và các thay đổi đồng thời trước khi diễn giải như causal impact.”

## Kiểm soát yếu tố gây nhiễu và selection bias

Nhóm tự nguyện dùng IDP có thể khác nhóm chưa dùng. Early adopter thường có kỹ năng cao, workload chuẩn hóa và động lực cải tiến. Nếu so trực tiếp, kết quả có thể phản ánh khác biệt sẵn có.

### Các yếu tố gây nhiễu thường gặp

- team experience và staffing;
- workload complexity và criticality;
- language/runtime và framework;
- legacy constraint và dependency;
- approval/security requirement;
- traffic, capacity và region;
- release calendar và seasonality;
- incident/change freeze;
- mức độ tự động hóa trước đó;
- thay đổi đồng thời ở CI/CD, cloud policy hoặc organizational process.

### Cách kiểm soát

- thiết kế eligibility và cohort trước khi xem kết quả;
- match/stratify theo các dimension quan trọng;
- dùng comparison cohort cùng thời kỳ;
- theo dõi covariate trước intervention;
- ghi nhận thay đổi đồng thời;
- kiểm tra pre-trend;
- phân tích sensitivity khi thay đổi rule matching/exclusion;
- báo cáo rõ trường hợp không có common support.

Không phải mọi yếu tố gây nhiễu đều đo được. Vì vậy, kết quả quan sát thường cần được diễn giải là association hoặc estimated impact với giả định, thay vì bằng chứng tuyệt đối.

### Tránh Simpson's paradox

Một metric tổng thể có thể cải thiện dù từng nhóm con không cải thiện, hoặc ngược lại, do tỷ trọng cohort thay đổi. Ví dụ sau rollout có nhiều service đơn giản hơn nên average provisioning time giảm, dù trong từng nhóm complexity thời gian không đổi.

Luôn xem kết quả theo strata quan trọng và công bố trọng số khi tổng hợp. Nếu mix workload thay đổi, có thể chuẩn hóa theo population baseline hoặc báo riêng từng cohort.

## Xử lý missing data, outlier và thay đổi instrumentation

Chất lượng dữ liệu có thể ảnh hưởng kết luận nhiều hơn công thức thống kê. Trước khi so sánh, cần đánh giá missingness và độ ổn định của event pipeline.

### Missing data

Phân biệt:

- event không được phát;
- event phát nhưng ingest thất bại;
- journey không có terminal event;
- field không được thu thập ở một phiên bản instrumentation;
- service không thuộc population đủ điều kiện;
- metric thực sự không áp dụng.

Không tự động coi missing terminal event là success hoặc failure. Có thể là abandoned, still running, telemetry gap hoặc journey bị mất trace. Dùng trạng thái riêng và báo tỷ lệ missing.

### Outlier

Một provisioning journey kéo dài 60 ngày có thể là outlier do approval bị bỏ quên, nhưng cũng có thể phản ánh vấn đề thật cần xử lý. Không xóa outlier chỉ để median đẹp hơn. Hãy:

- giữ raw observation;
- xác định rule loại trừ trước;
- báo cáo median và tail percentile;
- phân tích nguyên nhân outlier;
- thực hiện sensitivity analysis có và không có trường hợp được loại hợp lệ.

### Instrumentation change

Khi thêm event hoặc đổi timestamp semantics, cần version schema và ghi ngày rollout. Nếu có thể, chạy song song old/new event và tính bridge metric. Nếu không thể tái tạo baseline, đánh dấu break in series.

### Data validation

- trigger trước terminal timestamp;
- duration không âm và đơn vị nhất quán;
- operation/service/team ID hợp lệ;
- duplicate event được deduplicate;
- retry không tạo journey mới nếu cùng ý định;
- terminal state không bị ghi đè;
- event late được gắn event time và ingestion time;
- denominator được tính từ eligible population;
- tỷ lệ missing và unmatched được báo cáo.

## Phân tích kết quả theo nhiều lớp

Một con số tổng hợp không đủ để quyết định rollout toàn tổ chức. Cần phân tích tác động theo metric, cohort, distribution và guardrail.

### Leading và lagging indicators

| Loại | Ví dụ | Vai trò |
| --- | --- | --- |
| Leading | Template adoption, self-service completion, manual touchpoints | Cho biết capability có được dùng và workflow có thay đổi không |
| Intermediate | Provisioning time, build duration, deployment lead time | Cho biết delivery flow có nhanh hơn không |
| Lagging | Change failure rate, incident impact, developer retention/satisfaction | Cho biết kết quả vận hành/trải nghiệm về sau |
| Guardrail | Security violation, SLO, cost, P90 latency | Bảo đảm cải thiện không đánh đổi chất lượng quan trọng |

### Phân đoạn theo cohort

Phân tích riêng theo:

- language/runtime;
- workload type;
- environment/criticality;
- team experience;
- architecture complexity;
- greenfield/legacy migration;
- service age và traffic band.

Nếu một nhóm nhỏ có kết quả xấu, cần tìm hiểu trước khi mở rộng. Không nên để kết quả tốt ở nhóm đơn giản che khuất tác động tiêu cực ở workload critical.

### Kiểm tra guardrail

Một golden path có thể giảm provisioning time nhưng tăng change failure rate hoặc security exception. Kết luận không nên chỉ dựa trên speed metric. Xác định trước các guardrail và ngưỡng dừng rollout.

Ví dụ:

- provisioning time giảm ít nhất 20%;
- first-pass completion không giảm;
- security policy violation không tăng vượt ngưỡng;
- change failure rate không tăng đáng kể;
- P90 không xấu đi cho cohort critical;
- cost per successful service không vượt budget guardrail.

Ngưỡng phải do tổ chức xác định theo baseline và risk appetite; không dùng các số ví dụ như chuẩn mặc định.

## Trình bày kết quả và mức độ chắc chắn

Dashboard hoặc report nên cho người xem biết population, period, metric definition, sample size, comparison design và limitation.

### Nội dung của một impact report

- câu hỏi và hypothesis;
- intervention/version và adoption definition;
- baseline window và post window;
- treatment/comparison cohort và matching dimensions;
- metric dictionary và denominator;
- sample size, missingness và exclusion;
- absolute/relative change;
- distribution và segment result;
- guardrail/negative outcome;
- confounders và concurrent changes;
- assumptions, sensitivity và confidence interval nếu có;
- khuyến nghị rollout hoặc điều tra tiếp.

### Cách diễn đạt kết luận

Nên viết:

> Trong 8 tuần quan sát, các service Go API tier 2 dùng golden path có median provisioning time giảm 36% so với baseline. Nhóm comparison giảm 12% trong cùng kỳ; ước lượng difference-in-differences là giảm thêm 1,2 ngày. Kết quả dựa trên 42 journey treatment và 39 journey comparison. Cần thận trọng vì wave đầu có tỷ lệ team giàu kinh nghiệm cao hơn và parallel trend chỉ được quan sát trong ba kỳ trước.

Tránh viết:

> IDP làm developer nhanh hơn 36% trên toàn tổ chức.

Câu đầu nêu population, thời gian, cách so sánh, sample và limitation. Câu sau khái quát vượt quá dữ liệu.

### Sample size và uncertainty

Tỷ lệ và thời gian cần đi kèm sample size. Khi có thể, dùng confidence interval hoặc bootstrap interval phù hợp với phân phối và clustering. Nếu observations lặp trong cùng team/service, cần tính đến correlation; không coi mọi journey là độc lập.

Không nên đưa p-value hoặc confidence interval như trang trí. Nếu thiết kế observational có selection bias lớn, interval hẹp không giải quyết được confounding.

## Data model và event schema cho baseline/cohort

Để tái tạo phân tích, cần lưu sự kiện và thuộc tính cohort ở dạng có version.

### Journey event mẫu

```json
{
  "eventId": "evt-01JABC",
  "eventType": "platform.journey.stage.completed",
  "schemaVersion": "1.1",
  "journeyId": "journey-784",
  "operationId": "op-784",
  "serviceId": "ledger-api",
  "teamId": "payments-platform",
  "capability": "go-service-golden-path",
  "capabilityVersion": "2.4.1",
  "cohort": "treatment",
  "stage": "staging-deployment-verified",
  "occurredAt": "2026-12-01T10:42:15Z",
  "ingestedAt": "2026-12-01T10:42:17Z",
  "attributes": {
    "language": "go",
    "workloadType": "http-api",
    "criticality": "tier-2",
    "lifecycle": "greenfield",
    "environment": "staging"
  }
}
```

Đây là event minh họa. `cohort` nên được tính từ assignment/adoption registry có quy tắc, không để client tùy ý tự khai báo treatment. `attributes` cần có nguồn và effective date.

### Cohort snapshot

Một cohort snapshot có thể lưu:

- cohort ID và định nghĩa/version;
- unit ID (service/team/journey);
- eligibility và exclusion reason;
- treatment assignment/offer date/adoption date;
- matching variables trước intervention;
- observation window;
- capability version và exposure level;
- snapshot timestamp và source version.

Lưu snapshot giúp phân tích kỳ cũ không bị thay đổi khi owner, team, criticality hoặc service metadata cập nhật về sau.

### Privacy và access

Đo lường developer không cần thu thập nội dung source code, secret hoặc giám sát cá nhân quá mức. Ưu tiên dữ liệu ở cấp journey/service/team; dùng aggregate khi báo cáo; giới hạn quyền xem dữ liệu cá nhân; có retention và purpose rõ. Không dùng metric năng suất để xếp hạng cá nhân nếu thiết kế chỉ phù hợp cho cải tiến hệ thống/team.

## Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ so trước và sau | Nhầm trend chung thành tác động IDP | Dùng concurrent comparison hoặc rollout theo wave |
| Chọn control khác loại workload | Kết quả bị confounding | Match/stratify theo complexity và criticality |
| Chọn cohort sau khi nhìn kết quả | Selection bias và cherry-picking | Định nghĩa eligibility/matching trước |
| Đổi metric definition giữa kỳ | So sánh không cùng semantics | Version metric, bridge hoặc break series |
| Chỉ báo average | Che tail latency và outlier | Median, P90, distribution và raw count |
| Không công bố denominator | Tỷ lệ gây hiểu lầm | Hiển thị numerator, denominator và sample size |
| Coi request accepted là completion | Đo thấp thời gian và bỏ sót failure | Dùng terminal state đã xác minh |
| Bỏ qua pilot/early adopter | Kết quả bị thiên lệch bởi nhóm có kinh nghiệm | Phân tầng pilot và experience |
| Loại outlier tùy ý | Làm đẹp kết quả | Rule loại trừ trước và sensitivity analysis |
| Bỏ qua spillover | Control bị ảnh hưởng bởi intervention | Theo dõi exposure và contamination |
| Gọi association là causal impact | Khẳng định quá mức | Công bố design, assumptions và limitation |
| Không theo dõi guardrail | Tốc độ tăng nhưng reliability/security giảm | Định nghĩa guardrail trước rollout |
| Không snapshot cohort | Lịch sử thay đổi khi metadata cập nhật | Effective-dated mapping và cohort snapshot |
| Xếp hạng developer cá nhân | Khuyến khích hành vi sai và xâm phạm privacy | Đo ở cấp workflow/team và dùng cho cải tiến |

## Checklist thiết lập baseline và so sánh cohort

Trước khi bắt đầu đánh giá tác động, platform/analytics team nên xác nhận:

- câu hỏi đo lường và intervention được mô tả cụ thể;
- đơn vị phân tích, trigger và terminal state được xác định;
- baseline window đủ observation và đại diện cho population;
- pilot hoặc dữ liệu đã nhiễm intervention được đánh dấu;
- metric dictionary có numerator, denominator, unit, source và version;
- treatment, comparison, eligibility và exclusion rule được định nghĩa trước;
- cohort được match/stratify theo workload, language, criticality, complexity và experience phù hợp;
- rollout date, offer date và adoption date được ghi nhận;
- concurrent changes, seasonality và spillover được theo dõi;
- distribution, sample size, missingness và outlier được báo cáo;
- cùng metric semantics được dùng ở baseline và post period;
- guardrail về reliability, security, cost và quality được thiết lập;
- pre-trend/parallel-trends được kiểm tra nếu dùng DiD;
- sensitivity analysis và limitation được ghi lại;
- cohort snapshot và source lineage có thể tái tạo;
- privacy, access và retention tuân theo mục đích đo lường;
- kết luận phân biệt descriptive, comparative và causal estimate.

Baseline và cohort tương đương biến việc đánh giá IDP từ một phép đếm hoạt động thành một phép so sánh có ngữ cảnh. Khi tổ chức định nghĩa rõ intervention, đo cùng một journey, ghép các trường hợp tương đồng, giữ metric và denominator ổn định, đồng thời công bố yếu tố gây nhiễu và giới hạn suy luận, kết quả sẽ hữu ích hơn cho quyết định mở rộng golden path, cải thiện platform capability và phân bổ đầu tư tiếp theo.
