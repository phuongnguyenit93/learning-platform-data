# Điều chỉnh ưu tiên sản phẩm theo kết quả và chi phí duy trì

Internal Developer Platform (IDP) là một sản phẩm nội bộ có người dùng, mục tiêu, chi phí và vòng đời riêng. Developer sử dụng service catalog, template, self-service API, golden path và runtime capability để hoàn thành công việc. Platform team phải quyết định nên cải tiến trải nghiệm nào trước, capability nào cần bổ sung, hệ thống nào cần ổn định và thành phần nào nên ngừng hỗ trợ. Nếu ưu tiên dựa chủ yếu vào số lượng yêu cầu, độ mới của công nghệ hoặc áp lực từ nhóm có tiếng nói lớn, roadmap dễ phình to trong khi những vấn đề làm developer mất thời gian vẫn tồn tại.

**Điều chỉnh ưu tiên sản phẩm theo kết quả và chi phí duy trì** là quá trình liên tục so sánh giá trị mà một thay đổi có thể tạo ra với tổng chi phí và rủi ro trong suốt vòng đời của nó. Đội platform cần xem xét outcome cho developer và tổ chức, bằng chứng về nhu cầu, chi phí triển khai, chi phí vận hành, tác động tới độ tin cậy, khả năng tái sử dụng và phần việc khác phải trì hoãn.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, quyết định ưu tiên cần kết nối Developer Experience với độ tin cậy, bảo mật, hiệu quả vận hành và FinOps. Một capability tạo service nhanh hơn có thể có giá trị lớn, nhưng nếu làm tăng support burden, số lượng biến thể hoặc chi phí nâng cấp, lợi ích thực tế có thể thấp hơn kỳ vọng. Ngược lại, đầu tư vào giảm lỗi pipeline hoặc tự động hóa nâng cấp có thể không tạo ra màn hình mới nhưng cải thiện kết quả cho nhiều team cùng lúc.

## Vì sao roadmap cần dựa trên outcome?

Một platform team thường nhận nhiều loại yêu cầu:

- Developer muốn thêm runtime, template hoặc lựa chọn cấu hình.
- Service owner cần giảm thời gian provision database hoặc deploy.
- Security yêu cầu cập nhật policy, identity và secret handling.
- Operations cần giảm incident, toil và số bước can thiệp thủ công.
- Finance muốn kiểm soát chi phí shared infrastructure.
- Platform team cần nâng cấp dependency, API, controller và provider adapter.
- Leadership muốn thấy adoption, năng suất và tác động của đầu tư nền tảng.

Nếu mỗi yêu cầu được chuyển thẳng thành một feature, roadmap sẽ phản ánh danh sách mong muốn hơn là kết quả cần đạt. Hai yêu cầu khác nhau có thể giải quyết cùng một vấn đề; một capability được nhiều người yêu cầu chưa chắc là nguyên nhân quan trọng nhất của friction.

Ví dụ, developer đề nghị thêm nút “Deploy again”. Nhưng dữ liệu có thể cho thấy họ phải deploy lại vì pipeline thường dùng sai cấu hình mặc định. Thêm nút chỉ giảm một thao tác, còn sửa template và validation có thể loại bỏ cả nguyên nhân gây retry.

Ưu tiên theo outcome bắt đầu bằng câu hỏi: người dùng đang cố hoàn thành công việc gì, điều gì đang cản trở họ, và thay đổi nào có bằng chứng tốt nhất rằng nó sẽ cải thiện kết quả?

### Output và outcome

| Khái niệm | Ý nghĩa | Ví dụ trong IDP |
|---|---|---|
| Output | Thứ đội platform bàn giao | Thêm một template cho Go service |
| Adoption | Mức độ người dùng sử dụng output | 30 team tạo service từ template mới |
| Outcome | Thay đổi trong khả năng hoàn thành công việc | p75 time-to-first-service giảm từ 2 ngày xuống 6 giờ |
| Impact | Kết quả rộng hơn đối với tổ chức | Team phát hành nhanh hơn mà không tăng incident hoặc support |

Output cần thiết để tạo outcome, nhưng không chứng minh outcome đã xảy ra. Một template có thể được phát hành nhưng không ai dùng; một portal feature có thể có nhiều lượt truy cập nhưng không giảm thời gian hoàn thành task.

Roadmap nên ghi outcome mong đợi cùng với output dự kiến. Sau khi release, team cần kiểm tra adoption và kết quả thực tế để quyết định tiếp tục đầu tư, điều chỉnh hoặc dừng.

## Xây dựng cây mục tiêu từ chiến lược đến công việc

Ưu tiên có ý nghĩa khi từng công việc liên kết được với một mục tiêu. Có thể tổ chức mục tiêu theo bốn tầng:

1. **Strategic objective:** kết quả tổ chức muốn đạt, ví dụ tăng tốc độ giao phần mềm an toàn.
2. **Platform outcome:** thay đổi mà IDP chịu trách nhiệm đóng góp, ví dụ giảm thời gian tạo và đưa service mới vào vận hành.
3. **Product metric:** chỉ số thể hiện outcome, ví dụ TTFS-Ready p75, tỷ lệ self-service completion và deployment failure rate.
4. **Initiative/work item:** thay đổi cụ thể, ví dụ cải thiện template, tự động cấp quyền hoặc giảm thời gian provision.

~~~mermaid
flowchart TD
    A["Strategic objective: deliver software safely and faster"] --> B["Platform outcome: reduce developer friction"]
    A --> C["Platform outcome: improve reliability and cost efficiency"]
    B --> D["TTFS, completion, self-service rate"]
    C --> E["Change failure, support toil, unit cost"]
    D --> F["Improve golden path and access workflow"]
    E --> G["Fix flaky CI and automate upgrades"]
    F --> H["Measure adoption and outcome"]
    G --> H
~~~

Mỗi initiative nên có một giả thuyết rõ:

- Nhóm người dùng nào đang gặp vấn đề?
- Họ cần hoàn thành công việc gì?
- Bằng chứng nào cho thấy vấn đề đáng ưu tiên?
- Thay đổi dự kiến tác động lên metric nào?
- Những điều kiện nào có thể khiến giả thuyết sai?
- Chi phí triển khai và duy trì là bao nhiêu?
- Làm sao biết thay đổi đã tạo kết quả?

Nếu một work item không liên kết được với outcome, obligation hoặc rủi ro có owner, cần xem lại lý do tồn tại của nó.

## Chọn outcome phù hợp với IDP

IDP có nhiều nhóm outcome và không nên gom tất cả thành một chỉ số duy nhất. Một roadmap cân bằng cần nhìn vào tốc độ, chất lượng, độ tin cậy, bảo mật, chi phí và trải nghiệm developer.

| Outcome area | Câu hỏi | Chỉ số gợi ý |
|---|---|---|
| Developer flow | Developer hoàn thành task nhanh đến đâu? | TTFS, lead time, time waiting for approval |
| Self-service | Có thể tự hoàn thành mà cần hỗ trợ bao nhiêu? | Self-service completion, manual intervention |
| Reliability | Platform có hoạt động ổn định không? | Availability, latency, operation success rate |
| Delivery quality | Tốc độ có làm tăng lỗi không? | Change failure rate, rollback, escaped defect |
| Security and compliance | Guardrails có được tuân thủ? | Policy pass rate, critical findings, exception age |
| Cost efficiency | Chi phí trên một đơn vị giá trị ra sao? | Cost per service, cost per deployment, idle spend |
| Supportability | Platform có dễ vận hành và hỗ trợ? | Support tickets, toil hours, MTTR |
| Adoption and satisfaction | Developer có chọn dùng và tin tưởng platform? | Active teams, repeat usage, satisfaction |

Metric phải có định nghĩa, owner, nguồn dữ liệu và cửa sổ đo. Ví dụ, “self-service rate” cần nêu denominator là tất cả request đủ điều kiện hay chỉ request đã bắt đầu qua portal. Nếu chỉ đo request thành công, các request bị bỏ dở hoặc chuyển sang ticket có thể biến mất khỏi báo cáo.

### North-star metric và guardrails

Một north-star metric thể hiện giá trị cốt lõi mà platform muốn tăng. Ví dụ, số service đạt Ready qua golden path mỗi tháng có thể phản ánh adoption và throughput. Tuy nhiên, số lượng service Ready tăng chưa chắc tốt nếu service không có owner, monitoring hoặc chi phí hợp lý.

Cần đi cùng guardrails:

- Deployment success và change failure không xấu đi.
- Security baseline được giữ.
- Service có owner, runbook và telemetry.
- Cost per service nằm trong envelope hợp lý.
- Support burden không tăng bất thường.
- Platform SLO được duy trì.

Không nên tối ưu một metric duy nhất đến mức tạo hành vi sai. North-star giúp định hướng; guardrails giữ cho cách đạt mục tiêu có chất lượng.

## Đánh giá giá trị của một initiative

Giá trị của một initiative nên được mô tả bằng lợi ích có thể quan sát hoặc bằng rủi ro mà nó giảm. Có thể xem xét các chiều:

- **Reach:** số developer, team, service hoặc workflow được hưởng lợi.
- **Impact:** mức thay đổi đối với từng người dùng hoặc outcome.
- **Frequency:** vấn đề xảy ra thường xuyên đến đâu.
- **Urgency:** thời điểm nào cần giải quyết và điều gì xảy ra nếu trì hoãn.
- **Confidence:** độ tin cậy của dữ liệu và giả thuyết.
- **Strategic fit:** mức liên quan đến mục tiêu sản phẩm và tổ chức.
- **Risk reduction:** mức giảm rủi ro bảo mật, reliability hoặc compliance.
- **Enablement:** khả năng mở đường cho những capability khác.

Một yêu cầu từ một team có thể có reach thấp nhưng impact rất cao nếu nó chặn một hệ thống quan trọng. Một cải tiến nhỏ có thể có reach rộng nhưng impact thấp. Vì vậy, không nên dùng số người yêu cầu làm đại diện duy nhất cho giá trị.

### RICE như một công cụ thảo luận

RICE thường được dùng để so sánh các cơ hội:

\[
RICE = \frac{Reach \times Impact \times Confidence}{Effort}
\]

Reach là số người dùng hoặc đơn vị bị ảnh hưởng trong một khoảng thời gian; Impact là mức tác động theo thang đã thống nhất; Confidence phản ánh độ chắc chắn của ước lượng; Effort là công sức triển khai. Với IDP, có thể mở rộng bảng đánh giá bằng lifecycle cost và risk để tránh xem effort ban đầu là toàn bộ chi phí.

RICE không phải máy quyết định. Điểm số phụ thuộc giả định và cách scale. Nếu Reach được tính bằng số developer còn Impact là thang 1–5, cần ghi rõ đơn vị và quy ước để không tạo độ chính xác giả.

### Cost of Delay và WSJF

Cost of Delay mô tả tổn thất hoặc cơ hội bị mất khi trì hoãn một thay đổi. Nó có thể gồm:

- User/business value đang bị mất mỗi tuần.
- Time criticality, ví dụ deadline compliance hoặc launch.
- Risk reduction nếu xử lý sớm.
- Opportunity enablement cho các initiative phụ thuộc.

Weighted Shortest Job First (WSJF) so sánh Cost of Delay với kích thước công việc:

\[
WSJF = \frac{Cost\ of\ Delay}{Job\ Size}
\]

WSJF hữu ích khi nhiều công việc cạnh tranh cùng capacity và việc trì hoãn có chi phí khác nhau. Tuy nhiên, một initiative an toàn bắt buộc hoặc incident remediation không nên bị loại chỉ vì điểm số thấp. Những yêu cầu có deadline hoặc risk threshold có thể là constraint trước khi xếp hạng các cơ hội còn lại.

## Tính đầy đủ chi phí duy trì

Chi phí của một capability không kết thúc khi merge code hoặc hoàn thành launch. Platform team cần tính chi phí trong suốt vòng đời, bao gồm xây dựng, vận hành, hỗ trợ, nâng cấp và loại bỏ.

### Các thành phần Total Cost of Ownership

| Thành phần | Nội dung | Ví dụ IDP |
|---|---|---|
| Build cost | Thiết kế, implementation và test ban đầu | Xây dựng adapter mới |
| Infrastructure cost | Compute, storage, network và license | Chạy controller và database |
| Operations cost | Monitoring, on-call, incident và capacity | Trực vận hành integration |
| Support cost | Hướng dẫn, xử lý ticket và onboarding | Hỗ trợ team dùng template |
| Security/compliance cost | Review, audit, patch và evidence | Duy trì policy pack |
| Upgrade cost | Nâng dependency, API và runtime | Theo dõi provider API version |
| Compatibility cost | Giữ nhiều version và migration | Hỗ trợ template cũ |
| Cognitive cost | Số khái niệm, lựa chọn và ngoại lệ cần hiểu | Duy trì nhiều golden path |
| Retirement cost | Migration, decommission và cleanup | Loại bỏ plugin cũ |

Một mô hình TCO theo thời hạn:

\[
TCO_H = C_{build} + \sum_{t=1}^{H}(C_{run,t}+C_{support,t}+C_{security,t}+C_{upgrade,t}) + C_{retire}
\]

H là số kỳ đánh giá. Các khoản chi có thể là nhân công, hạ tầng, license hoặc chi phí cơ hội. Cần dùng cùng đơn vị và horizon khi so sánh các lựa chọn.

### Chi phí duy trì ẩn

Một capability có thể có hạ tầng rẻ nhưng tạo nhiều support ticket. Một template có thể dễ tạo nhưng cần cập nhật riêng cho mỗi runtime version. Một plugin có thể chỉ mất vài ngày để viết nhưng buộc platform team duy trì compatibility với nhiều provider.

Các chi phí thường bị bỏ sót:

- Nhiều cấu hình gần giống nhau nhưng không thể dùng chung.
- Hỗ trợ version cũ vì consumer chưa migration.
- Manual approval hoặc manual recovery.
- Flaky test và pipeline retry.
- Tài liệu, training và troubleshooting.
- Security patch và dependency scanning.
- Incident do integration hoặc provider drift.
- Coordination giữa nhiều owner.
- Thời gian giải thích ngoại lệ cho team mới.

Đội platform nên ước lượng cả chi phí trực tiếp lẫn phần toil mà capability tạo ra cho consumer và operator.

## Maintenance burden và technical debt

Technical debt không chỉ là code khó đọc. Trong IDP, nó có thể xuất hiện dưới dạng contract cũ, template fork, adapter không được nâng cấp, policy trùng lặp, dashboard thiếu owner hoặc workflow phụ thuộc một cá nhân.

Một backlog nợ kỹ thuật hữu ích cần mô tả:

- Phần nào đang tạo chi phí.
- Ai bị ảnh hưởng và tần suất.
- Chi phí lãi phát sinh theo thời gian.
- Rủi ro nếu không xử lý.
- Cách giảm hoặc loại bỏ nợ.
- Bằng chứng xác nhận đã cải thiện.

Ví dụ, một adapter cũ cần 6 giờ vận hành mỗi tháng và gây hai lần incident nhỏ mỗi quý. Nâng cấp adapter có thể mất 3 tuần, nhưng giảm toil, rủi ro outage và thời gian xử lý lỗi. Nếu chỉ so sánh effort ban đầu, initiative này có vẻ đắt; nếu tính maintenance interest trong một năm, đầu tư có thể hợp lý.

### Đo maintenance burden

Các metric gợi ý:

| Metric | Cách diễn giải |
|---|---|
| Toil hours | Giờ công lặp lại để vận hành hoặc hỗ trợ |
| Support tickets per capability | Số yêu cầu trợ giúp theo capability |
| Incident frequency | Số incident liên quan đến thành phần |
| Upgrade lag | Thời gian chậm nâng cấp sau bản stable |
| Version skew | Số phiên bản đang được duy trì |
| Exception count and age | Số lượng và tuổi ngoại lệ |
| Manual step count | Số bước cần con người trong workflow |
| Flaky test rate | Tỷ lệ test không ổn định |
| Change failure rate | Tỷ lệ thay đổi gây lỗi |
| Cost per consumer | Chi phí duy trì trên mỗi team/service |
| Dependency exposure | Mức độ phụ thuộc vào component hoặc owner đơn lẻ |

Một capability có adoption cao nhưng support tickets và toil tăng nhanh cần được điều tra. Có thể cần cải thiện docs, default, observability hoặc API contract trước khi mở rộng thêm tính năng.

## So sánh build, buy, reuse và retire

Một yêu cầu mới không nhất thiết cần một implementation mới. Có thể lựa chọn giữa:

- **Reuse:** dùng capability đã có hoặc mở rộng nó.
- **Configure:** thêm variation point được kiểm soát.
- **Compose:** kết hợp nhiều capability hiện hữu.
- **Build:** tự phát triển khi có lợi thế hoặc yêu cầu riêng.
- **Buy/Adopt:** dùng sản phẩm hoặc dịch vụ có sẵn.
- **Partner:** tích hợp với một team sở hữu capability phù hợp.
- **Retire:** ngừng một capability có giá trị thấp hoặc chi phí quá cao.

| Lựa chọn | Lợi ích | Chi phí/rủi ro cần tính |
|---|---|---|
| Reuse | Tăng tính nhất quán, ít code mới | Có thể cần điều chỉnh capability chung |
| Configure | Nhanh, dễ kiểm soát | Schema và số biến thể có thể phình |
| Compose | Tái sử dụng các thành phần nhỏ | Dependency và lifecycle phức tạp |
| Build | Kiểm soát semantics và roadmap | Build, run, support và upgrade |
| Buy/Adopt | Có thể rút ngắn time-to-capability | License, lock-in, integration và vendor lifecycle |
| Partner | Chia sẻ ownership và chuyên môn | Coordination, SLA và dependency |
| Retire | Giảm support và maintenance | Migration, decommission và disruption |

So sánh phải dùng cùng một horizon và cùng assumptions. Một sản phẩm mua ngoài có thể có license thấp nhưng integration cost cao; một giải pháp nội bộ có thể tốn build ban đầu nhưng phù hợp hơn với policy và runtime hiện tại.

### Điều kiện để retire

Không nên giữ capability chỉ vì đã đầu tư nhiều vào nó. Một capability có thể được đề xuất retire khi:

- Adoption thấp trong nhiều kỳ.
- Có lựa chọn thay thế tốt hơn.
- Chi phí hỗ trợ vượt giá trị tạo ra.
- Không còn owner hoặc provider đã ngừng hỗ trợ.
- Security risk không thể xử lý hợp lý.
- Duy trì capability cản trở nâng cấp platform core.

Retirement cần inventory consumer, migration path, communication, deadline, decommission và xác nhận không còn dependency. Không xóa một integration chỉ dựa trên số lần gọi thấp nếu nó phục vụ workload hiếm nhưng critical.

## Tính cost of delay và chi phí cơ hội

Khi chọn initiative A, team có thể phải trì hoãn B hoặc C. Chi phí cơ hội là outcome bị mất do capacity đã dùng cho lựa chọn khác.

Ví dụ:

- Thêm một runtime mới giúp một nhóm nhỏ tạo service.
- Sửa pipeline flaky giúp hàng chục nhóm giảm retry và support.
- Nâng adapter cũ giảm rủi ro provider API bị deprecate.
- Cải thiện access workflow rút ngắn onboarding của mọi thành viên mới.

Không thể chỉ so sánh effort. Cần hỏi điều gì xảy ra nếu chờ một quý, một release hoặc một tháng? Một yêu cầu có deadline bảo mật có thể có Cost of Delay rất cao; một feature tiện ích có thể chờ mà không gây tổn thất đáng kể.

### Không đếm trùng lợi ích

Một initiative có thể tác động nhiều metric: TTFS giảm, support giảm và satisfaction tăng. Nếu cộng toàn bộ lợi ích mà các metric phản ánh cùng một nguyên nhân, score sẽ bị phóng đại.

Nên xây dựng impact model:

1. Xác định một thay đổi trực tiếp trong hành vi hoặc quy trình.
2. Xác định outcome gần nhất mà thay đổi tác động.
3. Xác định metric dẫn xuất và metric guardrail.
4. Ghi rõ quan hệ nhân quả giả định.
5. Tránh cộng các metric tương quan như những lợi ích độc lập.
6. Kiểm tra kết quả thực tế sau rollout.

## Tạo scorecard ưu tiên minh bạch

Scorecard giúp nhiều stakeholder thảo luận trên cùng một bộ tiêu chí. Nó không thay thế judgment, nhưng làm rõ vì sao một việc được chọn.

Ví dụ scorecard:

| Tiêu chí | Câu hỏi | Thang đánh giá |
|---|---|---|
| Outcome impact | Mức cải thiện outcome dự kiến? | 1–5 |
| Reach | Bao nhiêu team/service được hưởng lợi? | 1–5 |
| Confidence | Bằng chứng mạnh đến đâu? | 1–5 |
| Urgency | Trì hoãn gây tổn thất gì? | 1–5 |
| Risk reduction | Giảm rủi ro vận hành/security ra sao? | 1–5 |
| Build effort | Công sức để triển khai? | Person-weeks |
| Run cost | Chi phí vận hành định kỳ? | Person-hours/month + infrastructure |
| Support burden | Công sức hỗ trợ dự kiến? | Tickets/month hoặc hours/month |
| Compatibility burden | Số version/consumer phải duy trì? | Số version và migration scope |
| Reversibility | Có thể rollback hoặc retire dễ không? | Low/Medium/High |

Có thể dùng công thức điểm tham khảo:

\[
PriorityIndex = \frac{Impact \times Reach \times Confidence \times Urgency}{BuildEffort + LifecycleCost}
\]

Công thức chỉ là heuristic. Các yếu tố phải được chuẩn hóa trước khi tính; không nên cộng person-weeks với USD hoặc person-hours mà không quy đổi. Có thể giữ build effort, run cost và support burden ở các cột riêng rồi dùng scorecard để thảo luận thay vì ép tất cả thành một số.

### Tách constraint khỏi score

Một số việc là bắt buộc:

- Khắc phục lỗ hổng nghiêm trọng.
- Đáp ứng deadline compliance.
- Xử lý incident hoặc reliability risk vượt ngưỡng.
- Nâng cấp dependency đã hết hỗ trợ.
- Giảm rủi ro mất dữ liệu hoặc quyền truy cập.

Những việc này nên được đánh dấu là constraint hoặc mandatory work trước khi xếp hạng feature tùy chọn. Nếu đưa tất cả vào cùng một bảng điểm, initiative compliance có thể bị đánh giá thấp vì reach nhỏ.

## Phân bổ capacity cho toàn bộ portfolio

Nếu 100% capacity được dành cho feature mới, nợ vận hành sẽ tích tụ. Nếu tất cả capacity dành cho maintenance, platform có thể không cải thiện developer experience. Cần phân bổ portfolio theo mục tiêu và điều chỉnh dựa trên dữ liệu.

Một cách chia tham khảo:

| Nhóm công việc | Phần capacity minh họa | Mục tiêu |
|---|---:|---|
| Developer outcomes và capability mới | 35% | Cải thiện journey và mở rộng golden path |
| Reliability và security | 25% | Duy trì SLO và giảm rủi ro |
| Maintenance và technical debt | 20% | Giảm toil, upgrade lag và version skew |
| Enablement và supportability | 10% | Tài liệu, observability và onboarding |
| Discovery/contingency | 10% | Nghiên cứu và xử lý việc phát sinh |

Tỷ lệ không phải chuẩn chung. Team đang có incident hoặc platform SLO vi phạm có thể cần tăng phần reliability. Một platform mới triển khai có thể cần đầu tư nhiều hơn vào onboarding và capability nền tảng.

### Capacity không chỉ là số người

Capacity thực tế bị giới hạn bởi:

- Kỹ năng chuyên môn và số người có thể review.
- On-call rotation và incident load.
- Dependency với security, networking, identity và finance.
- Release windows và migration constraints.
- Test environment và provider quota.
- Công việc hỗ trợ ngoài kế hoạch.
- Thời gian dành cho discovery, documentation và rollout.

Không nên lên roadmap bằng cách cộng tổng person-days rồi giả định mọi công việc có thể chạy song song. Một reviewer duy nhất hoặc một môi trường staging dùng chung có thể là bottleneck.

### Giới hạn Work in Progress

WIP quá cao làm nhiều initiative cùng kéo dài, tăng context switching và khiến feedback đến muộn. Nên giới hạn số initiative active, hoàn thành và đo outcome trước khi mở thêm khi phù hợp.

Roadmap nên thể hiện:

- Initiative đã commit.
- Initiative đang discovery.
- Dependency và owner.
- Capacity dự phòng.
- Decision gate và outcome review date.
- Công việc bắt buộc do incident/compliance.

## Quy trình điều chỉnh ưu tiên theo chu kỳ

Prioritization không phải một workshop đầu quý rồi giữ nguyên cả năm. Dữ liệu mới, incident, thay đổi provider hoặc adoption thực tế có thể làm thứ tự thay đổi.

Một chu kỳ thực tế:

1. **Collect signals:** yêu cầu developer, support tickets, telemetry, SLO, cost data và audit findings.
2. **Define problem:** mô tả user/job-to-be-done và tác động hiện tại.
3. **Validate evidence:** kiểm tra baseline, cohort, frequency và data quality.
4. **Explore options:** reuse, configure, compose, build, buy, partner hoặc retire.
5. **Estimate lifecycle cost:** build, run, support, security, upgrade và retirement.
6. **Assess risk and urgency:** deadline, failure impact, compliance và cost of delay.
7. **Score and discuss:** dùng scorecard, ghi assumptions và confidence.
8. **Allocate capacity:** xét WIP, dependencies và mandatory work.
9. **Commit with outcome:** ghi owner, expected result, metric và review date.
10. **Measure after release:** so sánh với baseline và guardrails.
11. **Reprioritize:** tiếp tục, mở rộng, sửa, dừng hoặc retire dựa trên evidence.

~~~mermaid
flowchart TD
    A["Signals: users, telemetry, cost, risk"] --> B["Define problem and target outcome"]
    B --> C["Validate baseline and evidence"]
    C --> D["Explore reuse, build, buy or retire"]
    D --> E["Estimate lifecycle cost and risk"]
    E --> F["Score and review portfolio"]
    F --> G["Allocate capacity and commit"]
    G --> H["Deliver and measure"]
    H --> I{"Outcome and guardrails met?"}
    I -->|Yes| J["Scale or maintain"]
    I -->|Partial| K["Adjust solution or assumptions"]
    I -->|No| L["Stop, replace or retire"]
    J --> A
    K --> A
    L --> A
~~~

### Tần suất review

Có thể dùng ba nhịp:

- **Weekly/biweekly:** xử lý blocker, incident, capacity và thay đổi ngắn hạn.
- **Monthly:** review outcome, support burden, cost và initiative đang triển khai.
- **Quarterly:** xem lại chiến lược, portfolio balance, capability retirement và ngân sách.

Một thay đổi khẩn cấp có thể làm reprioritize ngay, nhưng cần ghi lại công việc bị đẩy lùi và lý do. Nếu mọi yêu cầu đều được coi là urgent, roadmap mất khả năng dự báo.

## Decision record cho mỗi quyết định lớn

Một decision record ngắn giúp giải thích vì sao team chọn một initiative và vì sao lựa chọn khác phải chờ.

Nội dung nên gồm:

- Problem statement và affected personas.
- Outcome mục tiêu và baseline.
- Bằng chứng định lượng/định tính.
- Các phương án đã xem xét.
- Ước lượng build cost và lifecycle cost.
- Security, reliability và compatibility risks.
- Cost of delay và dependency.
- Lựa chọn được quyết định và lý do.
- Owner, capacity và milestone.
- Success metric, guardrails và review date.
- Điều kiện xem xét lại hoặc retire.

Ví dụ record:

~~~yaml
decision:
  id: platform-initiative-042
  title: Reduce flaky CI failures
  problem: Teams rerun pipelines because shared runners fail intermittently
  targetOutcome:
    metric: pipeline.first_attempt_success_rate
    baseline: 0.82
    target: 0.95
  evidence:
    affectedTeams: 18
    monthlySupportHours: 42
    confidence: medium
  options:
    - reuseExistingRunnerPool
    - buildNewRunnerService
  selected: reuseExistingRunnerPool
  lifecycle:
    buildEffortPersonWeeks: 3
    runCostPersonHoursPerMonth: 8
    supportHoursPerMonthTarget: 12
  guardrails:
    - pipelineLatencyP95
    - runnerSecurityBaseline
  owner: developer-platform
  reviewAfterDays: 60
~~~

Các giá trị chỉ minh họa. Record cần có link tới nguồn dữ liệu và assumptions thực tế; không biến con số estimate thành cam kết khi chưa được xác minh.

## Ví dụ: chọn ưu tiên cho roadmap IDP

Giả sử platform team có bốn đề xuất và chỉ đủ capacity để làm hai initiative lớn trong quý.

| Initiative | Outcome dự kiến | Reach | Build effort | Lifecycle concern |
|---|---|---:|---:|---|
| A. Thêm runtime profile mới | Hỗ trợ một nhóm workload chưa có golden path | 2 team | 4 tuần | Thêm một runtime cần patch và support |
| B. Sửa flaky CI runner | Giảm retry và thời gian build cho nhiều team | 18 team | 3 tuần | Giảm support nếu dùng runner pool hiện tại |
| C. Tự động hóa access package | Giảm thời gian chờ onboarding và ticket cấp quyền | 12 team | 5 tuần | Cần phối hợp identity owner, duy trì mapping |
| D. Nâng cấp provider adapter cũ | Giảm rủi ro API deprecation và incident | 9 service | 2 tuần | Chi phí ngắn hạn, giảm compatibility burden |

Platform team kiểm tra dữ liệu:

- CI runner có first-attempt success 82%, gây 42 giờ support mỗi tháng.
- Access package có p90 wait 2,5 ngày và 22% journey cần can thiệp thủ công.
- Runtime profile mới chỉ được hai team yêu cầu; họ có workaround tạm thời.
- Adapter cũ sẽ hết hỗ trợ trong quý tới, tạo deadline và risk rõ ràng.

Một quyết định hợp lý có thể chọn B và D trước: B tạo tác động rộng và giảm toil hàng tháng; D có deadline rõ và giảm rủi ro tương thích. C được đưa vào discovery để xác minh khả năng tự động hóa và quyền của identity owner; A tiếp tục ở backlog vì nhu cầu hiện có workaround và reach thấp hơn.

Đây không phải thứ tự phổ quát. Nếu onboarding là mục tiêu chiến lược cấp bách hoặc access policy đang gây rủi ro, C có thể vượt lên. Điều quan trọng là quyết định dựa trên outcome, lifecycle cost, urgency và evidence, đồng thời ghi rõ initiative nào bị trì hoãn.

### Đánh giá sau release

Sau khi triển khai B, team đo trong 60 ngày:

- First-attempt pipeline success tăng từ 82% lên 94%.
- Support time liên quan runner giảm từ 42 xuống 16 giờ/tháng.
- Pipeline p95 latency không tăng quá guardrail.
- Security baseline của runner vẫn đạt.

Nếu success rate tăng nhưng latency tăng mạnh hoặc security bị suy giảm, initiative chưa đạt toàn bộ outcome. Sau khi nâng adapter D, team kiểm tra lỗi API, version support, thời gian vận hành và khả năng bỏ compatibility shim cũ.

## Quản trị roadmap và quyền ra quyết định

Một quy trình ưu tiên cần phân biệt ai đề xuất, ai đánh giá, ai quyết định và ai chịu trách nhiệm về kết quả.

| Vai trò | Trách nhiệm |
|---|---|
| Developer/team | Mô tả vấn đề, tần suất và tác động |
| Product/platform manager | Quản lý outcome, portfolio và roadmap |
| Platform engineering | Ước lượng build/run/maintenance và tính khả thi |
| SRE/operations | Đánh giá reliability, toil, capacity và incident risk |
| Security/compliance | Xác định guardrails và nghĩa vụ bắt buộc |
| Finance/FinOps | Cung cấp cost basis, budget và allocation |
| Service owner | Xác nhận adoption, lifecycle và support impact |
| Leadership | Quyết định trade-off chiến lược và capacity lớn |

Không phải mọi quyết định đều cần hội đồng. Team có thể tự chọn các cải tiến nhỏ trong guardrails đã thống nhất. Những thay đổi ảnh hưởng nhiều tenant, security boundary, budget lớn hoặc deprecation cần review đúng owner.

### Quản lý ngoại lệ

Một team có thể yêu cầu ưu tiên riêng vì deadline kinh doanh. Ngoại lệ cần ghi:

- Người yêu cầu và owner chịu trách nhiệm.
- Lý do và deadline.
- Initiative khác bị trì hoãn.
- Chi phí hỗ trợ và maintenance phát sinh.
- Scope, thời hạn và điều kiện kết thúc.
- Người phê duyệt.

Nếu ngoại lệ tồn tại lâu dài, cần xem lại có nên trở thành capability chung hoặc service riêng hay không. Không để roadmap bị chi phối bởi những cam kết miệng không có decision record.

## Theo dõi outcome và chi phí sau khi phát hành

Một initiative không kết thúc khi code được deploy. Cần có review date để kiểm tra kết quả và chi phí thực tế.

### Outcome review

So sánh actual với baseline và target:

- Outcome có thay đổi như giả thuyết không?
- Adoption có đạt mức cần thiết không?
- Kết quả có bền sau khi rollout rộng không?
- Nhóm nào được hưởng lợi và nhóm nào không?
- Guardrails có bị vi phạm không?
- Có tác động ngoài dự kiến không?

Nếu outcome không thay đổi, có thể giả thuyết sai, giải pháp chưa đủ, adoption thấp hoặc instrumentation thiếu. Không nên tự động thêm feature để “cứu” initiative trước khi hiểu nguyên nhân.

### Lifecycle review

Đo chi phí sau release:

- Infrastructure cost thực tế so với estimate.
- Toil và support tickets.
- Incident và patch frequency.
- Upgrade lag và version skew.
- Số exception và consumer đặc thù.
- Chi phí đào tạo và tài liệu.
- Chi phí decommission nếu thay thế.

Nếu capability có adoption cao nhưng maintenance cost vượt dự kiến, có thể cần đầu tư self-service diagnostics, docs, automation hoặc consolidation. Nếu adoption thấp và chi phí cao, cần xem xét dừng hoặc thay thế.

## Những sai lầm thường gặp

- **Đếm feature thay vì outcome:** roadmap bận rộn nhưng developer chưa hoàn thành công việc nhanh hơn.
- **Chọn theo người yêu cầu lớn tiếng nhất:** nhu cầu ít phổ biến lấn át vấn đề hệ thống.
- **Chỉ tính build effort:** bỏ qua support, security, upgrade và retirement.
- **Dùng score như chân lý:** giả định thiếu dữ liệu tạo ra thứ hạng giả chính xác.
- **Cộng trùng lợi ích:** cùng một thay đổi được tính nhiều lần qua metric tương quan.
- **Tối ưu adoption bằng mọi giá:** tạo capability dễ dùng nhưng không an toàn hoặc tốn kém.
- **Không dành capacity cho maintenance:** nợ kỹ thuật và toil tích tụ.
- **Chỉ dành capacity cho maintenance:** platform không cải thiện trải nghiệm và không đáp ứng nhu cầu mới.
- **Không ghi công việc bị trì hoãn:** stakeholder không thấy chi phí cơ hội.
- **Giữ capability vì sunk cost:** tiếp tục duy trì dù giá trị hiện tại thấp.
- **Không retire version cũ:** compatibility burden tăng liên tục.
- **Dùng metric cá nhân để xếp hạng team:** tạo động cơ làm đẹp số liệu.
- **Không đo sau release:** không biết initiative có đạt outcome.
- **Bỏ qua guardrails:** tốc độ cải thiện nhưng reliability hoặc security xấu đi.
- **Không có owner:** chi phí duy trì không được ai chịu trách nhiệm.

## Checklist điều chỉnh ưu tiên sản phẩm theo kết quả và chi phí duy trì

| Nhóm | Câu hỏi cần xác nhận |
|---|---|
| Strategy | Initiative liên kết với mục tiêu platform nào? |
| Problem | User/job-to-be-done và friction có được mô tả rõ không? |
| Outcome | Có outcome, baseline, target và owner không? |
| Evidence | Có telemetry, support data, interview hoặc audit evidence không? |
| Reach | Team/service nào được hưởng lợi và tần suất ra sao? |
| Confidence | Assumption nào chưa được kiểm chứng? |
| Urgency | Cost of Delay và deadline có rõ không? |
| Risk | Security, reliability, compliance và capacity impact là gì? |
| Options | Đã xem xét reuse, configure, compose, build, buy, partner và retire chưa? |
| Build cost | Effort, dependency và rollout cost đã được ước lượng chưa? |
| Lifecycle cost | Run, support, security, upgrade, compatibility và retirement cost đã được tính chưa? |
| Technical debt | Initiative có giảm hay tạo maintenance burden? |
| Portfolio | Capacity và WIP có phù hợp với reliability/maintenance reserve không? |
| Decision | Trade-off, owner và công việc bị trì hoãn có được ghi lại không? |
| Delivery | Có milestone và decision gate rõ không? |
| Measurement | Có success metric, guardrails và review date không? |
| Retirement | Có điều kiện deprecation, migration và sunset không? |

## Kết luận

Điều chỉnh ưu tiên sản phẩm theo kết quả và chi phí duy trì giúp IDP đầu tư vào những thay đổi tạo giá trị bền vững cho developer và tổ chức. Một quyết định tốt kết nối vấn đề người dùng với outcome có thể đo, xem xét bằng chứng và urgency, đồng thời tính đủ chi phí build, run, support, security, upgrade và retirement.

Đội platform engineering nên quản lý roadmap như một portfolio được xem xét liên tục. Mỗi initiative cần có owner, giả thuyết, baseline, target, guardrails và lifecycle estimate; sau release phải kiểm tra outcome thực tế và maintenance burden. Khi platform team sẵn sàng tiếp tục, điều chỉnh hoặc retire capability dựa trên dữ liệu, IDP có thể phát triển có chủ đích mà không tích lũy những tính năng đắt đỏ nhưng ít giá trị.

