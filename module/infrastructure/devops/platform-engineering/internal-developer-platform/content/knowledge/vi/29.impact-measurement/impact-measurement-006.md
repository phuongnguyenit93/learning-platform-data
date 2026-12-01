# Đánh giá tác động đến phân phối phần mềm mà không gán mọi thay đổi cho IDP

## Đo tác động cần tách kết quả quan sát khỏi phần đóng góp của nền tảng

Internal Developer Platform (IDP) được xây dựng để giúp developer tạo service, cấp tài nguyên, triển khai và vận hành theo những lộ trình có thể lặp lại. Sau khi đưa nền tảng vào sử dụng, tổ chức thường muốn biết lead time có giảm không, deployment có thường xuyên hơn không, incident có ít hơn không và developer có dành ít thời gian chờ đợi hơn không.

Những kết quả này chịu ảnh hưởng của nhiều yếu tố: năng lực đội ngũ, độ phức tạp sản phẩm, kiến trúc hệ thống, thay đổi quy trình review, chất lượng test, nhu cầu khách hàng, nhân sự, chính sách release, hạ tầng cloud và các sáng kiến cải tiến khác. Nếu một chỉ số tốt lên sau khi IDP ra mắt, điều đó chưa chứng minh IDP là nguyên nhân duy nhất. Nếu chỉ số xấu đi, điều đó cũng chưa chứng minh IDP không có giá trị.

Đánh giá tác động (impact evaluation) cần xác định kết quả nào thay đổi, nhóm nào thực sự sử dụng năng lực IDP, thời điểm thay đổi bắt đầu, những yếu tố khác cùng tác động và kết quả có khác so với điều có thể đã xảy ra nếu không có IDP hay không. Mục tiêu là ước lượng phần đóng góp hợp lý của nền tảng, đồng thời thể hiện mức độ chắc chắn và giới hạn của kết luận.

Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, cần phân biệt ba câu hỏi:

- **Adoption:** team và developer có sử dụng capability của IDP không?
- **Outcome:** hoạt động phân phối phần mềm và trải nghiệm developer có thay đổi không?
- **Attribution:** có bằng chứng nào cho thấy thay đổi đó liên quan tới IDP, và phần nào có thể quy cho các yếu tố khác?

Một dashboard chỉ hiển thị số deployment tăng hoặc lead time giảm mới trả lời được một phần câu hỏi outcome. Để đánh giá tác động, cần thêm baseline, cohort, comparison group, timeline, dữ liệu adoption, phân tích thay đổi đồng thời và phương pháp ước lượng counterfactual.

## Xây dựng logic đo lường từ capability đến kết quả

### Phân biệt đầu vào, hoạt động, đầu ra và tác động

Một mô hình logic giúp tránh nhầm lẫn giữa việc nền tảng được triển khai với giá trị mà nó tạo ra:

| Lớp | Câu hỏi | Ví dụ trong IDP |
|---|---|---|
| Input | Đã đầu tư những gì? | Nhân lực Platform, ngân sách, cloud capacity, thời gian migration |
| Capability | Nền tảng cung cấp khả năng nào? | Service catalog, template, self-service API, golden path |
| Adoption/activity | Ai sử dụng và sử dụng bao nhiêu? | Tỷ lệ service dùng template chuẩn, số provisioning request |
| Output | Công việc trực tiếp được hoàn tất ra sao? | Thời gian tạo workspace, số pipeline được khởi tạo thành công |
| Outcome | Cách phân phối và vận hành thay đổi thế nào? | Lead time, deployment frequency, recovery time, developer waiting time |
| Impact | Giá trị dài hạn đối với tổ chức và người dùng là gì? | Năng lực phát hành tính năng, độ tin cậy, chi phí vận hành và thời gian cho công việc tạo giá trị |

Các lớp này có quan hệ nhưng không thay thế nhau. Số lượng template được tạo là output; số service dùng template là adoption; thời gian từ commit tới production là outcome. Không thể dùng số template làm bằng chứng trực tiếp cho việc tốc độ phân phối đã cải thiện.

### Viết giả thuyết tác động trước khi chọn metric

Một giả thuyết tốt mô tả capability, cơ chế tác động, nhóm hưởng lợi và kết quả dự kiến. Ví dụ:

> Khi team tạo service mới bằng golden path có sẵn pipeline, policy và observability, họ giảm thời gian tự tích hợp các công cụ nền tảng. Điều này có thể rút ngắn thời gian từ yêu cầu service tới deployment đầu tiên và giảm lỗi cấu hình ban đầu.

Giả thuyết này dẫn tới các phép đo:

- Adoption của golden path trong cohort service mới.
- Thời gian từ request tới service được tạo.
- Thời gian tới deployment đầu tiên.
- Tỷ lệ pipeline thành công ở lần chạy đầu.
- Số lỗi cấu hình hoặc ticket hỗ trợ onboarding.
- So sánh với team/service tương tự chưa dùng golden path.

Một giả thuyết khác có thể là self-service provisioning giảm ticket cấp tài nguyên. Khi đó cần đo số ticket trên mỗi provisioning request, thời gian chờ phê duyệt, tỷ lệ request tự hoàn tất và workload chuyển sang kênh khác. Ticket giảm không nhất thiết là tác động tích cực nếu developer phải tự xử lý thủ công hoặc bỏ qua quy trình.

### Xác định đơn vị phân tích

Đơn vị đo có thể là:

- Developer: thời gian chờ, số lần chuyển ngữ cảnh, mức hài lòng.
- Team: adoption, deployment frequency, lead time, incident.
- Service: release, change failure, reliability, cost.
- Deployment/change: thời gian và kết quả của từng lần thay đổi.
- Provisioning operation: thời gian và tỷ lệ hoàn tất request.
- Product hoặc value stream: kết quả tổng hợp trên nhiều team.

Không nên trộn các đơn vị trong cùng một phép tính. Ví dụ, số deployment theo team không thể so trực tiếp với số incident theo service nếu một team sở hữu nhiều service và mức criticality khác nhau.

## Chọn bộ chỉ số phân phối phần mềm phù hợp

### Dùng DORA metrics như nhóm chỉ số kết quả

Các chỉ số DORA thường được dùng để đánh giá hiệu quả phân phối phần mềm. Bộ chỉ số hiện đại thường bao gồm:

- Deployment frequency: tần suất triển khai thay đổi tới môi trường production.
- Lead time for changes: thời gian từ khi thay đổi được commit tới khi chạy thành công trong production.
- Change failure rate: tỷ lệ deployment gây ra lỗi cần remediation, rollback, hotfix hoặc can thiệp phục hồi theo định nghĩa đã thống nhất.
- Failed deployment recovery time: thời gian khôi phục dịch vụ sau deployment thất bại.
- Deployment rework rate: tỷ lệ deployment ngoài kế hoạch được thực hiện để sửa lỗi production hoặc khôi phục dịch vụ.

Tổ chức có thể vẫn dùng các định nghĩa DORA cũ hoặc bộ metric nội bộ. Điều quan trọng là ghi rõ công thức, phạm vi deployment, môi trường, thời điểm bắt đầu/kết thúc và loại sự cố được tính.

Không nên xem DORA metrics là điểm số duy nhất của IDP. Chúng phản ánh kết quả của toàn bộ hệ thống phân phối, trong đó IDP chỉ là một yếu tố. Cũng không nên dùng một ngưỡng benchmark chung để kết luận team tốt hay kém khi kiến trúc, quy mô batch, criticality và quy trình release khác nhau.

### Định nghĩa metric nhất quán

Ví dụ:

| Metric | Định nghĩa vận hành cần thống nhất | Rủi ro diễn giải |
|---|---|---|
| Deployment frequency | Số deployment production thành công trong kỳ, theo service hoặc team | Có thể tăng do chia nhỏ deployment mà không tăng giá trị |
| Lead time for changes | Thời gian từ commit được chọn theo quy tắc tới production success | Dễ lệch nếu chọn thời điểm bắt đầu khác nhau |
| Change failure rate | Deployment gây ra remediation / tổng deployment thuộc phạm vi | Phụ thuộc cách gắn incident với deployment |
| Recovery time | Thời gian từ khi phát hiện/ghi nhận failure tới khi service phục hồi | Phụ thuộc timestamp và định nghĩa phục hồi |
| Rework rate | Deployment ngoài kế hoạch để sửa lỗi / tổng deployment | Cần phân biệt hotfix, routine change và planned maintenance |

Với lead time, cần quyết định có tính cả thời gian chờ review, test, approval và release window hay không. Với recovery time, cần xác định dùng detection time, incident start hay deployment failure time làm mốc đầu. Một thay đổi định nghĩa có thể làm metric cải thiện giả tạo mà hoạt động thực tế không đổi.

### Bổ sung chỉ số gần với capability IDP

DORA cho biết kết quả phân phối tổng thể. Để hiểu cơ chế IDP tác động, cần các chỉ số gần với capability:

| Capability | Metric adoption/output | Outcome liên quan |
|---|---|---|
| Project template | Tỷ lệ service mới dùng template được duy trì | Thời gian tới deployment đầu tiên, lỗi cấu hình |
| Self-service provisioning | Tỷ lệ request hoàn tất không cần ticket thủ công | Provisioning lead time, developer waiting time |
| Golden path | Tỷ lệ workload đi qua workflow chuẩn | Pipeline success, change failure, compliance effort |
| Service catalog | Tỷ lệ service có owner/dependency đầy đủ | MTTR, routing accuracy, ownership gaps |
| Policy automation | Tỷ lệ policy pass tự động, số exception | Thời gian approval, policy violation |
| Observability defaults | Tỷ lệ service có telemetry chuẩn | Time to detect, time to diagnose |
| Runtime platform | Tỷ lệ workload chạy trên platform profile chuẩn | Reliability, deployment effort, unit cost |

Không nên chọn metric chỉ vì dễ thu thập. Mỗi metric cần liên hệ tới giả thuyết tác động và có người chịu trách nhiệm diễn giải.

### Đo chất lượng thay vì chỉ đếm số lượng

Số lượng deployment hoặc template có thể tăng nhưng chất lượng giảm. Có thể kết hợp:

- Deployment frequency với change failure rate.
- Lead time với rollback/hotfix rate.
- Provisioning speed với tỷ lệ request phải sửa hoặc bị hủy.
- Golden path adoption với mức độ cập nhật template và policy.
- Ticket reduction với developer satisfaction và số lần tự xử lý ngoài quy trình.

Khi một chỉ số tốc độ cải thiện nhưng reliability giảm, không nên kết luận IDP đã tạo ra tác động tích cực toàn diện.

## Đo trải nghiệm developer và thời gian chờ

### Developer experience là kết quả cần quan sát

IDP có thể giảm cognitive load, giảm thời gian tìm tài liệu, giảm số bước phải phối hợp và tăng khả năng tự phục vụ. Những thay đổi này không phải lúc nào cũng thể hiện ngay trong deployment metrics.

Các chỉ số có thể gồm:

- Time to first successful deployment của service mới.
- Thời gian chờ cấp môi trường, database, secret hoặc quyền.
- Số handoff giữa developer và Platform/Operations.
- Số ticket hỗ trợ trên mỗi service onboarding.
- Tỷ lệ self-service completion.
- Tỷ lệ request phải làm lại hoặc escalated.
- Developer satisfaction theo task cụ thể.
- Mức độ rõ ràng của tài liệu và thông báo lỗi.

### Phân biệt active time và waiting time

Tổng lead time của một task có thể gồm thời gian developer thực sự thao tác và thời gian chờ:

    Total Lead Time = Active Work Time + Waiting Time

Ví dụ, developer chỉ cần 45 phút cấu hình service nhưng phải chờ 2 ngày để được cấp database và approval. IDP có thể giảm waiting time xuống 20 phút mà không làm thay đổi active work time.

Nếu chỉ đo thời gian thực thi pipeline, tác động của self-service provisioning có thể bị bỏ qua. Nên ghi các timestamp theo stage và phân loại thời gian:

- Developer action.
- Automated processing.
- Queue wait.
- Human approval.
- External dependency wait.
- Retry/rework.

Không nên suy ra active time từ khoảng thời gian không có event nếu instrumentation chưa đủ. Có thể dùng survey, task diary hoặc sampling để bổ sung.

### Survey cần hỏi về task và bối cảnh

Một câu hỏi chung như “Bạn có thích IDP không?” khó giúp xác định điểm nghẽn. Nên hỏi sau một task cụ thể:

- Bạn đã tạo service hoặc môi trường nào?
- Mất bao lâu từ lúc bắt đầu tới khi hoàn thành?
- Bước nào phải chờ lâu nhất?
- Có cần nhờ người khác can thiệp không?
- Thông báo lỗi có giúp bạn tự xử lý không?
- Bạn có tin tưởng kết quả provisioning/deployment không?
- Nếu không có IDP, bạn sẽ thực hiện task bằng cách nào?

Survey định lượng nên kết hợp câu hỏi mở để hiểu nguyên nhân. Không nên chỉ gửi survey cho người dùng tích cực hoặc người thường xuyên truy cập Portal; nhóm bỏ cuộc vì trải nghiệm tệ cũng cần được lấy ý kiến.

## Thiết lập baseline trước khi đánh giá

### Baseline phải đại diện cho trạng thái trước can thiệp

Baseline là khoảng thời gian hoặc tập quan sát dùng làm mốc so sánh. Nên thu thập trước khi team bắt đầu sử dụng capability IDP, hoặc tái dựng từ dữ liệu lịch sử nếu instrumentation đã tồn tại.

Khi chọn baseline, cần xem:

- Độ dài đủ để phản ánh chu kỳ release và mùa vụ.
- Số lượng deployment/change đủ để metric ổn định.
- Có incident lớn hoặc freeze đặc biệt không.
- Team có thay đổi sản phẩm, nhân sự hoặc kiến trúc không.
- Quy trình ghi nhận metric có thay đổi giữa các kỳ không.
- Baseline có bao gồm cùng loại service/environment với giai đoạn sau không.

Một tuần trước và một tuần sau có thể quá ngắn nếu team release theo chu kỳ hai tuần hoặc có seasonal traffic. Có thể dùng nhiều tháng nếu dữ liệu đủ nhất quán, nhưng cần đánh dấu thay đổi lớn.

### Không dùng baseline đã bị thay đổi bởi chính can thiệp

Nếu team bắt đầu dùng template hoặc pipeline mới trước khi mốc baseline được ghi nhận, dữ liệu đó đã chịu tác động một phần. Hãy xác định adoption start date và thời điểm thực sự bắt đầu exposure.

Một team có thể rollout từng service. Không nên dùng cùng một ngày onboarding team làm mốc cho mọi service nếu mỗi service bắt đầu sử dụng IDP vào thời điểm khác nhau.

### Kiểm tra chất lượng dữ liệu baseline

Trước khi tính phần trăm thay đổi:

- Kiểm tra missing event và duplicate event.
- Kiểm tra timestamp timezone và clock skew.
- Chuẩn hóa service/team mapping.
- Xác minh deployment success/failure classification.
- Kiểm tra metric denominator.
- Xác định service mới, service archived và ownership transfer.
- Ghi lại thay đổi instrumentation.

Nếu dữ liệu trước và sau được thu thập bằng hai hệ thống khác nhau, cần chứng minh định nghĩa tương đương hoặc giới hạn kết luận.

## Chọn cohort và nhóm so sánh

### Cohort là nhóm có điều kiện exposure tương tự

Cohort có thể được xác định theo:

- Thời điểm bắt đầu sử dụng IDP.
- Capability được sử dụng.
- Loại service và runtime.
- Quy mô team.
- Mức độ criticality.
- Mức độ trưởng thành CI/CD trước rollout.
- Product hoặc domain.

Ví dụ, nhóm “service mới tạo bằng golden path v2 trong quý 4” có thể là cohort rõ hơn “mọi service trong tổ chức”. Cần ghi rõ một service được xem là exposed khi nào: tạo bằng template, có deployment qua workflow chuẩn, hay chỉ có record trong catalog.

### Nhóm so sánh

Nhóm so sánh giúp ước lượng điều gì có thể xảy ra nếu nhóm được can thiệp không dùng capability mới. Có thể dùng:

- Team chưa được rollout.
- Service tương tự nhưng vẫn dùng quy trình cũ.
- Nhóm triển khai ở giai đoạn sau.
- Cohort lịch sử có điều kiện tương đồng.

Nhóm so sánh cần đủ giống về quy mô, loại workload, release cadence, criticality và baseline performance. Nếu team tiên phong được chọn vì họ vốn đã có năng lực tốt, so sánh thô có thể phóng đại lợi ích IDP.

### Phân biệt selection bias

Selection bias xảy ra khi nhóm dùng IDP khác có hệ thống với nhóm chưa dùng. Ví dụ:

- Team trưởng thành hơn tự nguyện áp dụng trước.
- Service mới được tạo bằng template còn service legacy khó migrate.
- Team có manager ủng hộ được ưu tiên onboarding.
- Nhóm có nhiều incident được yêu cầu dùng golden path để khắc phục.

Những khác biệt này ảnh hưởng tới kết quả ngay cả khi không có IDP. Cần ghi lý do chọn cohort và so sánh baseline trước khi đưa ra kết luận.

### Tránh so sánh service không tương đồng

Một API CRUD nội bộ với batch data pipeline, mobile backend và hệ thống thanh toán có đặc tính phân phối khác nhau. So deployment frequency hoặc lead time trực tiếp có thể không công bằng.

Có thể phân tầng theo:

- Service type và architecture.
- Production criticality.
- Deployment strategy.
- Release approval requirements.
- Team size và ownership model.
- Mức độ phụ thuộc shared platform.

Nếu không có nhóm tương đồng, hãy dùng phân tích trong cùng service theo thời gian và nêu rõ giới hạn.

## Ước lượng phần đóng góp của IDP

### So sánh trước/sau chỉ là điểm bắt đầu

Giả sử lead time trung vị của một cohort giảm từ 5 ngày xuống 3 ngày sau khi dùng IDP. Mức thay đổi quan sát được là giảm 2 ngày, tương đương 40%.

Tuy nhiên, trong cùng kỳ, tổ chức có thể:

- Rút ngắn quy trình security review.
- Tăng số reviewer.
- Chuyển sang trunk-based development.
- Giảm kích thước change.
- Đổi release policy.
- Nâng cấp CI runner.

Vì vậy, không thể nói IDP tạo ra toàn bộ mức giảm 40%. Trước/sau giúp mô tả biến động, còn attribution cần phương pháp mạnh hơn.

### Difference-in-differences

Difference-in-differences (DiD) so sánh thay đổi của nhóm được rollout với thay đổi của nhóm so sánh trong cùng khoảng thời gian.

Ví dụ:

| Nhóm | Baseline lead time | Sau rollout | Thay đổi |
|---|---:|---:|---:|
| Nhóm dùng IDP | 5 ngày | 3 ngày | -2 ngày |
| Nhóm chưa dùng IDP | 4 ngày | 3,5 ngày | -0,5 ngày |

Ước lượng DiD = thay đổi nhóm IDP - thay đổi nhóm so sánh.

    DiD = (-2.0) - (-0.5) = -1.5 ngày

Trong ví dụ này, nhóm IDP cải thiện thêm 1,5 ngày so với xu hướng của nhóm so sánh. Đây là ước lượng tác động tương đối theo giả định DiD, không phải bằng chứng tuyệt đối rằng IDP gây ra đúng 1,5 ngày cải thiện.

Giả định quan trọng là parallel trends: nếu không có rollout, hai nhóm sẽ có xu hướng thay đổi tương tự. Cần xem dữ liệu nhiều kỳ trước rollout để kiểm tra xu hướng. Nếu nhóm đã có xu hướng cải thiện nhanh hơn từ trước, DiD đơn giản có thể sai lệch.

### Interrupted time series

Interrupted time series (ITS) dùng chuỗi dữ liệu theo thời gian để đánh giá liệu thời điểm can thiệp có liên quan tới thay đổi về mức hoặc xu hướng của metric hay không.

Có thể mô hình hóa:

- Trend trước can thiệp.
- Thay đổi mức ngay sau rollout.
- Thay đổi độ dốc sau rollout.
- Seasonality và các biến giải thích khác.

ITS hữu ích khi không có nhóm so sánh phù hợp nhưng có đủ điểm dữ liệu trước và sau. Tuy nhiên, một thay đổi lớn khác xảy ra cùng thời điểm có thể bị nhầm với tác động IDP.

### Matched cohort và stratification

Có thể ghép team/service sử dụng IDP với nhóm tương đồng theo baseline metrics, service type, team size, criticality và release process. Sau đó so sánh kết quả trong cùng kỳ.

Matching giúp giảm khác biệt quan sát được nhưng không loại bỏ yếu tố không đo được. Cần báo cáo tiêu chí ghép và số mẫu bị loại.

### Rollout theo giai đoạn

Nếu rollout theo từng đợt, có thể dùng các cohort chưa được rollout làm nhóm so sánh tạm thời. Thiết kế này hữu ích khi tổ chức không thể triển khai đồng thời cho mọi team.

Cần lưu ngày rollout theo capability và team, đồng thời kiểm tra hiệu ứng lan tỏa. Team chưa được rollout có thể đã hưởng lợi từ shared pipeline, documentation hoặc Platform support do nhóm khác triển khai.

### Kết hợp định lượng và định tính

Metrics cho biết điều gì thay đổi; phỏng vấn, ticket review và task observation giúp giải thích vì sao.

Nguồn định tính:

- Developer interview theo task cụ thể.
- Incident/postmortem review.
- Support ticket categorization.
- Quan sát onboarding và provisioning.
- Review workflow exception.
- Feedback từ service owner và Platform engineer.

Không dùng vài lời khen làm bằng chứng định lượng cho tác động toàn tổ chức. Ngược lại, không bỏ qua feedback định tính khi metric aggregate che giấu trải nghiệm tệ của một nhóm nhỏ.

## Kiểm soát yếu tố gây nhiễu

### Lập danh sách thay đổi đồng thời

Trong mỗi giai đoạn đo, ghi nhận những thay đổi khác có thể ảnh hưởng kết quả:

- CI/CD tool hoặc runner thay đổi.
- Quy trình code review hoặc approval.
- Test coverage và test automation.
- Release freeze hoặc lịch phát hành.
- Team size, seniority hoặc ownership.
- Product demand và traffic.
- Architecture migration hoặc decomposition.
- Cloud region, cluster hoặc database change.
- Security/compliance requirement.
- Incident lớn hoặc outage dependency.

Không phải yếu tố nào cũng đo được bằng một biến. Nhưng timeline change log giúp người phân tích biết metric có thể bị ảnh hưởng bởi điều gì.

### Phân biệt mediator và confounder

Một số thay đổi là cơ chế IDP tạo ra, không nên loại bỏ khỏi tác động tổng thể. Ví dụ, golden path giúp tăng test automation; test automation làm giảm change failure. Test automation ở đây có thể là mediator.

Một thay đổi độc lập diễn ra cùng thời điểm như tổ chức tăng reviewer có thể là confounder.

Nếu mục tiêu là ước lượng total effect của IDP, không nên kiểm soát một mediator theo cách loại bỏ chính cơ chế mà IDP tạo ra. Nếu muốn hiểu cơ chế, có thể phân tích direct effect và mediated effect riêng, nhưng cần dữ liệu và giả định phù hợp.

### Không điều chỉnh quá mức theo biến hậu can thiệp

Ví dụ, IDP làm tăng deployment frequency; sau đó số incident thay đổi. Nếu đưa deployment frequency sau rollout vào mô hình như một biến kiểm soát, có thể loại bỏ một phần con đường tác động của IDP.

Trước khi thêm biến vào mô hình, cần xác định biến đó là yếu tố nền, yếu tố đồng thời hay kết quả trung gian. Phân tích nhân quả cần sơ đồ giả thuyết rõ, không chỉ thêm càng nhiều biến càng tốt.

## Đọc metric đúng cách và tránh Goodhart's law

### Metric có thể bị tối ưu sai

Goodhart's law nhắc rằng khi một chỉ số trở thành mục tiêu, nó có thể mất giá trị đại diện. Ví dụ:

- Tăng deployment frequency bằng cách triển khai thay đổi không có giá trị.
- Giảm lead time bằng cách bỏ qua test hoặc approval cần thiết.
- Giảm ticket bằng cách khiến developer tự xử lý trong im lặng.
- Tăng golden path adoption bằng cách ép mọi service vào template không phù hợp.
- Giảm recovery time bằng cách đóng incident trước khi người dùng thực sự phục hồi.

Không dùng một metric đơn lẻ để đánh giá hiệu quả team hoặc cá nhân. Hãy ghép speed, stability, developer experience, cost và policy outcome.

### Phân biệt average, median và percentile

Lead time thường có phân phối lệch: phần lớn thay đổi hoàn tất nhanh nhưng một số thay đổi chờ nhiều ngày hoặc tuần. Average có thể bị kéo lên bởi outlier. Median cho biết điểm giữa; p75/p90 cho thấy trải nghiệm của các trường hợp chậm.

Nên báo cáo nhiều thống kê phù hợp:

- Median lead time.
- p75 hoặc p90 lead time.
- Số lượng change/deployment làm mẫu.
- Tỷ lệ dữ liệu thiếu.
- Phân bố theo service/team.

Không chỉ báo median nếu tail latency rất lớn. Một cải thiện trung vị có thể che giấu nhóm service có thời gian chờ cực dài.

### Phân biệt tỷ lệ và số tuyệt đối

Change failure rate có thể giảm từ 10% xuống 5%, nhưng nếu deployment count tăng gấp đôi thì số deployment lỗi có thể không giảm. Cần hiển thị cả numerator, denominator và rate.

Tương tự, ticket giảm 30% có thể do request volume giảm 40%. Nên dùng rate trên số task hoặc service phù hợp và giữ số tuyệt đối để hiểu quy mô.

### Phân tầng để tránh Simpson's paradox

Kết quả tổng hợp có thể đảo chiều khi tỷ trọng cohort thay đổi. Ví dụ, sau rollout có nhiều service mới đơn giản tham gia, làm lead time trung bình toàn tổ chức giảm dù các service legacy không cải thiện.

Hãy xem metric:

- Toàn bộ tổ chức.
- Theo team/product.
- Theo service type và criticality.
- Theo cohort adoption.
- Theo environment hoặc release type.

Kết luận aggregate cần đi kèm phân tích phân tầng.

## Thiết kế instrumentation và dữ liệu đáng tin cậy

### Liên kết event xuyên suốt software delivery

Để tính lead time và outcome, cần liên kết:

- Source commit/change ID.
- Pull request hoặc review ID.
- Build/pipeline ID.
- Artifact digest.
- Deployment ID và environment.
- Service ID, team ID, tenant ID.
- Incident/change failure reference.
- Operation ID từ IDP.

Các ID này giúp xác định một thay đổi đã đi qua những bước nào và capability IDP nào đã tham gia. Không nên chỉ dựa vào tên service hoặc timestamp gần nhau để nối event.

### Ghi nhận exposure và adoption

Một service chỉ được xem là exposed với capability cụ thể khi có evidence. Ví dụ:

- Dùng project template version nào.
- Provisioning request đi qua self-service API hay xử lý thủ công.
- Deployment có dùng golden path pipeline không.
- Policy/observability defaults đã được áp dụng chưa.
- Team bắt đầu sử dụng capability từ ngày nào.

Không nên gán toàn bộ kết quả của một team cho IDP chỉ vì team có record trong service catalog. Adoption có thể khác nhau theo service và theo capability.

### Data quality và lineage

Mỗi metric nên có:

- Tên và mô tả.
- Công thức và đơn vị.
- Source system.
- Event schema/version.
- Transformation logic.
- Owner dữ liệu.
- Freshness và completeness.
- Quy tắc loại trừ.
- Thời điểm định nghĩa thay đổi.

Nếu định nghĩa metric thay đổi, cần version hóa metric hoặc ghi rõ ngày áp dụng. Không nên nối chuỗi dữ liệu trước/sau khi công thức thay đổi mà không chuẩn hóa.

### Privacy và quyền truy cập

Developer experience data có thể chứa thông tin về hành vi cá nhân. Ưu tiên phân tích theo team/service/cohort, giới hạn quyền xem dữ liệu cấp cá nhân và chỉ thu thập dữ liệu cần thiết. Không dùng telemetry để giám sát năng suất cá nhân nếu mục tiêu là đánh giá capability nền tảng.

Survey và interview cần thông báo mục đích, phạm vi sử dụng và cách bảo vệ câu trả lời. Dashboard nên tránh hiển thị nhóm quá nhỏ khiến cá nhân có thể bị nhận diện.

## Đánh giá tác động theo từng capability

### Project templates và golden paths

Giả thuyết: template chuẩn giảm thời gian bootstrap service và giảm lỗi cấu hình.

Nên đo:

- Tỷ lệ service mới dùng template.
- Time to first successful build/deployment.
- Số bước thủ công sau scaffolding.
- Tỷ lệ build/deployment thành công lần đầu.
- Số lỗi policy/configuration trong 30 ngày đầu.
- Tỷ lệ template được cập nhật theo phiên bản hiện hành.

So sánh service tương đồng được tạo trước và sau template hoặc cohort chưa dùng template. Cần kiểm soát độ phức tạp service và mức độ kinh nghiệm của team.

### Self-service provisioning

Giả thuyết: developer tự cấp tài nguyên theo policy giúp giảm thời gian chờ Platform.

Nên đo:

- Request volume và tỷ lệ self-service completion.
- Median/p90 provisioning lead time.
- Human handoff và ticket trên mỗi request.
- Tỷ lệ request bị từ chối hoặc phải sửa.
- Tỷ lệ resource phải cleanup hoặc reconcile.
- Cost và quota utilization.

Nếu request nhanh hơn nhưng tạo nhiều resource sai hoặc vượt budget, tác động tổng thể chưa chắc tích cực.

### Service catalog

Giả thuyết: ownership và dependency metadata đầy đủ giúp định tuyến incident và thay đổi nhanh hơn.

Nên đo:

- Tỷ lệ service có owner hợp lệ.
- Tỷ lệ dependency được khai báo và cập nhật.
- Thời gian tìm đúng owner khi incident.
- Tỷ lệ alert/ticket định tuyến sai.
- Thời gian hoàn tất access review hoặc change approval.

Catalog completeness là adoption/data quality, còn routing time và incident coordination là outcome. Không dùng số record catalog làm đại diện duy nhất cho giá trị.

### Policy automation và compliance guardrails

Giả thuyết: policy-as-code giảm thời gian review thủ công và tăng tính nhất quán.

Nên đo:

- Tỷ lệ request được policy đánh giá tự động.
- Thời gian từ request tới decision.
- Tỷ lệ exception và tuổi exception.
- Policy violation được ngăn trước deployment.
- False positive/false negative theo review.
- Thời gian remediation sau policy failure.

Số lần policy deny tăng có thể là do enforcement tốt hơn, hoặc do policy sai. Cần phân tích loại deny, kết quả review và hành vi sau đó.

### Observability defaults

Giả thuyết: telemetry mặc định giúp phát hiện và chẩn đoán vấn đề nhanh hơn.

Nên đo:

- Tỷ lệ service có log/metric/trace chuẩn.
- Coverage của SLI/SLO.
- Time to detect.
- Time to diagnose.
- Alert noise và actionable alert ratio.
- Incident duration và recovery time.

MTTD/MTTR có thể thay đổi do incident mix và độ nghiêm trọng. Nên phân tầng theo severity, service criticality và incident type.

## Tính toán và diễn giải tác động

### Ví dụ thay đổi trước/sau

Giả sử 8 service dùng golden path có median lead time giảm từ 4,8 ngày xuống 3,0 ngày sau rollout. Deployment frequency tăng 20%, nhưng change failure rate không đổi. Đây là bằng chứng mô tả rằng cohort cải thiện tốc độ, chưa đủ để quy toàn bộ cải thiện cho IDP.

Nếu nhóm so sánh có lead time giảm từ 4,2 xuống 3,9 ngày trong cùng kỳ, DiD ước lượng là:

    (3.0 - 4.8) - (3.9 - 4.2)
    = (-1.8) - (-0.3)
    = -1.5 ngày

Diễn giải: cohort dùng golden path cải thiện thêm khoảng 1,5 ngày so với thay đổi của nhóm so sánh, nếu giả định xu hướng song song hợp lý và không có khác biệt đồng thời quan trọng.

Không nên nói “IDP giảm lead time 1,5 ngày” như một sự thật chắc chắn nếu mẫu nhỏ, cohort khác biệt hoặc parallel trends chưa được kiểm tra. Nên ghi “ước lượng liên quan tới rollout trong cohort và giai đoạn được phân tích”.

### Báo cáo mức độ tin cậy

Kết luận có thể được phân loại:

- **Mô tả:** dữ liệu cho thấy metric thay đổi sau rollout.
- **Liên hệ:** thay đổi có tương quan với adoption/capability.
- **Ước lượng có đối chứng:** phương pháp so sánh hỗ trợ ước lượng phần thay đổi vượt xu hướng chung.
- **Bằng chứng mạnh hơn:** nhiều cohort, thời gian dài, giả định được kiểm tra và kết quả lặp lại.

Phân loại này không phải thang điểm tuyệt đối. Mục đích là tránh diễn giải một phép so sánh đơn giản như kết luận nhân quả.

### Báo cáo uncertainty và giới hạn

Một báo cáo tốt cần nêu:

- Kích thước mẫu và số deployment/change.
- Khoảng thời gian baseline và post-rollout.
- Mức adoption thực tế.
- Nhóm so sánh và tiêu chí chọn.
- Các thay đổi đồng thời đã biết.
- Missing data và metric definition changes.
- Khoảng tin cậy hoặc độ biến động nếu có mô hình thống kê.
- Giới hạn khái quát hóa sang team/service khác.

Nếu dữ liệu không đủ, hãy nói rằng chưa thể kết luận. Có thể vẫn đưa ra tín hiệu định tính hoặc mô tả, nhưng không biến nó thành claim nhân quả.

## Thiết kế dashboard và review tác động

### Dashboard theo ba lớp

Một dashboard IDP impact có thể gồm:

**Adoption và exposure**

- Active teams/services theo capability.
- Golden path usage và template version.
- Self-service request completion.
- Tỷ lệ service có ownership/observability metadata.

**Delivery và developer outcomes**

- Deployment frequency.
- Lead time for changes.
- Change failure rate.
- Failed deployment recovery time.
- Deployment rework rate.
- Provisioning lead time và developer waiting time.
- Developer satisfaction theo task.

**Guardrails và bối cảnh**

- SLO/error budget.
- Incident severity và volume.
- Cost per service/deployment.
- Policy exceptions và violations.
- Resource utilization.
- Cohort size, data freshness và missing data.

Không nên đặt adoption ở cùng tầng ý nghĩa với outcome. Dashboard cần giúp người xem biết capability được dùng đến đâu và kết quả thay đổi ra sao.

### Review theo chu kỳ

Một nhịp review có thể gồm:

- Hàng tuần: kiểm tra data quality, adoption, pipeline health và metric anomalies.
- Hàng tháng: review outcome theo cohort, service type và capability.
- Hàng quý: đánh giá impact hypothesis, comparison group, chi phí và ưu tiên đầu tư.
- Sau rollout lớn: thực hiện evaluation riêng với baseline, timeline và post-rollout window.

Nhịp review cần phù hợp với tốc độ tích lũy dữ liệu. Không nên kết luận tác động lead time từ vài deployment hoặc thay đổi policy chỉ sau một ngày.

### Quyết định dựa trên bằng chứng

Kết quả đánh giá có thể dẫn tới:

- Mở rộng capability khi adoption và outcome đều tốt, guardrail ổn định.
- Cải thiện UX hoặc documentation khi adoption thấp nhưng outcome tiềm năng rõ.
- Sửa template/policy khi adoption cao nhưng lỗi hoặc rework tăng.
- Tập trung vào một cohort cụ thể khi tác động chỉ xuất hiện ở một loại service.
- Thu hẹp hoặc dừng capability nếu cost/complexity lớn hơn giá trị.
- Thu thập thêm dữ liệu nếu attribution chưa đủ chắc chắn.

Không nên coi mọi metric xấu là lý do loại bỏ IDP. Có thể vấn đề nằm ở capability cụ thể, rollout quality hoặc nhóm so sánh. Cũng không nên bảo vệ một capability chỉ vì adoption cao nếu kết quả không cải thiện.

## Ví dụ xuyên suốt: đánh giá golden path cho nhóm Commerce

Tổ chức triển khai golden path mới cho service Node.js. Template cung cấp cấu trúc repository, pipeline CI/CD, policy, deployment manifest và observability defaults. Tám service thuộc Commerce áp dụng trong hai đợt; sáu service tương đồng ở product khác chưa được rollout trong cùng kỳ.

**1. Giả thuyết:** Golden path giảm thời gian bootstrap và deployment đầu tiên, đồng thời không làm tăng change failure rate.

**2. Baseline:** Thu thập 12 tuần trước rollout. Ghi median/p90 lead time, deployment frequency, change failure, recovery time, số ticket onboarding và thời gian cấp môi trường.

**3. Exposure:** Một service được coi là exposed khi pipeline production chạy qua golden path và template version được ghi nhận. Chỉ có catalog entry chưa đủ.

**4. Comparison:** Chọn sáu service cùng ngôn ngữ, loại workload, criticality và release cadence. Kiểm tra xu hướng lead time trước rollout để đánh giá parallel trends.

**5. Theo dõi thay đổi khác:** Trong giai đoạn này, tổ chức cũng nâng cấp CI runner. Ghi lại ngày runner upgrade và xác định service nào nhận thay đổi, vì đây là yếu tố có thể ảnh hưởng build duration.

**6. Kết quả mô tả:** Cohort Commerce giảm median lead time 1,8 ngày, tăng deployment frequency 20%, change failure rate gần như không đổi. Ticket onboarding giảm, nhưng p90 provisioning time vẫn cao do database approval.

**7. Attribution:** Nhóm so sánh cũng cải thiện lead time 0,3 ngày. DiD ước lượng phần cải thiện tương đối của cohort golden path là 1,5 ngày. Tuy nhiên, CI runner upgrade và khác biệt adoption giữa hai đợt cần được phân tích thêm.

**8. Kết luận:** Có bằng chứng ban đầu rằng golden path đóng góp vào việc rút ngắn lead time của cohort Commerce; chưa đủ cơ sở quy toàn bộ cải thiện cho IDP hoặc khái quát sang mọi service. Việc tiếp theo là xử lý bottleneck database approval và tiếp tục đo cohort rollout sau.

~~~mermaid
flowchart TD
    A[Define impact hypothesis] --> B[Choose delivery and DX metrics]
    B --> C[Collect pre-rollout baseline]
    C --> D[Define exposed cohort and comparison group]
    D --> E[Record concurrent changes and confounders]
    E --> F[Roll out golden path]
    F --> G[Measure adoption and outcomes]
    G --> H[Compare trends and cohort differences]
    H --> I[Assess uncertainty and limitations]
    I --> J[Decide expand, improve or gather more evidence]
~~~

Ví dụ này thể hiện cách kết hợp dữ liệu adoption, delivery metrics và nhóm so sánh. Kết luận chỉ giới hạn trong cohort và giai đoạn được đo; không suy rộng thành lời khẳng định IDP cải thiện mọi team.

## Những sai lầm thường gặp

- **Gán mọi cải thiện sau rollout cho IDP**: nhiều thay đổi có thể diễn ra cùng lúc. Hãy ghi change timeline và dùng comparison khi có thể.
- **Chỉ đo adoption**: số user hoặc template usage không chứng minh delivery tốt hơn. Hãy đo outcome và guardrail.
- **Chỉ đo DORA aggregate**: không biết capability nào tạo ra thay đổi. Hãy liên kết exposure và capability-level metrics.
- **So sánh team không tương đồng**: khác biệt baseline tạo selection bias. Hãy matching hoặc phân tầng theo workload và maturity.
- **Chọn baseline quá ngắn**: mùa vụ hoặc release cadence làm méo kết quả. Hãy dùng khoảng thời gian đại diện.
- **Thay định nghĩa metric giữa hai kỳ**: tạo ra cải thiện giả. Hãy version hóa metric và chuẩn hóa event.
- **Bỏ qua nhóm không adoption**: adoption có thể thấp do UX hoặc capability không phù hợp. Hãy đo exposure thật và lý do không dùng.
- **Dùng average cho phân phối lệch**: outlier che khuất trải nghiệm điển hình. Hãy báo median, percentile và sample size.
- **Chỉ báo rate, không báo numerator/denominator**: tỷ lệ có thể tốt lên do mẫu số thay đổi. Hãy hiển thị số tuyệt đối và rate.
- **Điều chỉnh mediator như confounder**: loại bỏ một phần cơ chế tác động của IDP. Hãy xác định causal path trước khi xây mô hình.
- **Tối ưu metric đơn lẻ**: tốc độ có thể tăng trong khi reliability giảm. Hãy ghép speed, stability, cost và DX.
- **Dùng metric cá nhân để đánh giá năng suất**: gây mất niềm tin và bỏ qua yếu tố hệ thống. Hãy ưu tiên cohort/team/service và bảo vệ privacy.
- **Tuyên bố nhân quả khi dữ liệu yếu**: kết luận vượt quá bằng chứng. Hãy nêu mức độ tin cậy và giới hạn.
- **Bỏ qua p90 hoặc nhóm nhỏ bị ảnh hưởng**: aggregate tốt có thể che giấu tail latency. Hãy phân tầng và xem phân phối.

## Checklist đánh giá tác động phân phối phần mềm

- [ ] Viết impact hypothesis gắn capability IDP với cơ chế và outcome cụ thể.
- [ ] Phân biệt input, capability, adoption, output, outcome và impact.
- [ ] Xác định đơn vị phân tích: developer, team, service, change hoặc product.
- [ ] Định nghĩa metric, numerator, denominator, timestamp và phạm vi.
- [ ] Chọn DORA metrics phù hợp và bổ sung developer experience measures.
- [ ] Đo cả tốc độ, ổn định, chất lượng, chi phí và trải nghiệm.
- [ ] Thiết lập baseline đủ dài và kiểm tra data quality.
- [ ] Ghi ngày exposure thực tế theo team/service/capability.
- [ ] Xác định cohort và comparison group có điều kiện tương đồng.
- [ ] Kiểm tra selection bias và xu hướng trước rollout.
- [ ] Ghi nhận các thay đổi đồng thời và yếu tố gây nhiễu.
- [ ] Chọn phương pháp phù hợp: trước/sau, DiD, ITS, matching hoặc mixed methods.
- [ ] Phân biệt confounder, mediator và biến hậu can thiệp.
- [ ] Báo median, percentile, numerator, denominator và sample size.
- [ ] Phân tầng kết quả theo team, service type, criticality và adoption.
- [ ] Liên kết source change, build, artifact, deployment, incident và operation ID.
- [ ] Đảm bảo metric có owner, lineage, freshness và version.
- [ ] Bảo vệ privacy và tránh giám sát năng suất cá nhân ngoài mục đích.
- [ ] Báo cáo uncertainty, giới hạn và mức độ tin cậy của attribution.
- [ ] Chuyển kết quả thành quyết định có owner và lần review tiếp theo.

Đánh giá tác động đến phân phối phần mềm mà không gán mọi thay đổi cho IDP giúp tổ chức đầu tư dựa trên bằng chứng. Khi adoption được tách khỏi outcome, baseline và nhóm so sánh được thiết kế hợp lý, các yếu tố gây nhiễu được ghi nhận và giới hạn được công bố, Platform có thể chỉ ra capability nào đang tạo giá trị, với nhóm nào và mức độ chắc chắn ra sao.
