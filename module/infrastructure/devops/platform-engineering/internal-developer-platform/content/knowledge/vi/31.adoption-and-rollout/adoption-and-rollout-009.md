# Đánh giá giả thuyết giá trị trước khi bổ sung khả năng mới

Internal Developer Platform (IDP) thường nhận được nhiều đề xuất bổ sung capability: thêm template, hỗ trợ runtime mới, tự động cấp database, mở rộng service catalog, tích hợp secrets manager, tạo preview environment hoặc bổ sung một bước vào pipeline. Mỗi đề xuất có thể giải quyết một vấn đề có thật, nhưng cũng tiêu tốn thời gian xây dựng, vận hành, hỗ trợ và duy trì tương thích. Nếu quyết định chỉ dựa trên số lượng yêu cầu hoặc mức độ cấp thiết của một nhóm, platform team có thể xây thêm chức năng ít người dùng trong khi những điểm nghẽn có tác động lớn vẫn còn.

Trước khi bổ sung khả năng mới, cần viết và kiểm chứng một giả thuyết giá trị (value hypothesis). Giả thuyết mô tả ai đang gặp vấn đề, vấn đề xảy ra trong hoàn cảnh nào, kết quả nào cần được cải thiện, vì sao capability đề xuất có thể tạo ra kết quả đó và bằng chứng nào sẽ cho biết giả thuyết đúng hay sai. Cách làm này giúp đội nền tảng phân biệt nhu cầu thật với giải pháp được đề xuất, so sánh các lựa chọn và quyết định có nên đầu tư hay không.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, capability chỉ tạo giá trị khi giúp developer hoàn thành công việc tốt hơn, đồng thời duy trì độ tin cậy, bảo mật, khả năng vận hành và chi phí hợp lý. Bài học này trình bày cách đánh giá value hypothesis trước khi xây dựng, cách đo baseline, thử nghiệm với nhóm nhỏ, đặt decision gate và theo dõi kết quả sau khi rollout.

## 1. Vì sao cần kiểm chứng giả thuyết giá trị?

Một yêu cầu tính năng thường mô tả giải pháp trước khi chứng minh vấn đề. Ví dụ: “Cần thêm một nút tạo database trong portal.” Yêu cầu này chưa cho biết developer đang bị chặn ở bước nào, bao nhiêu người gặp vấn đề, tần suất ra sao, quy trình hiện tại mất bao lâu và liệu nút mới có giải quyết được nguyên nhân hay không.

Nếu xây dựng ngay, có thể xảy ra những tình huống:

- Capability chỉ phục vụ một trường hợp hiếm nhưng cần chi phí vận hành liên tục.
- Vấn đề thật nằm ở quyền truy cập hoặc policy, trong khi team lại xây thêm một form.
- Developer đã có cách tự phục vụ nhưng không tìm thấy tài liệu hoặc template hiện tại.
- Tự động hóa một bước làm tăng lỗi ở bước sau hoặc chuyển effort sang operator.
- Capability được phát hành nhưng ít người biết, ít người dùng hoặc không tạo ra kết quả tốt hơn.
- Một tích hợp mới làm tăng lock-in, bề mặt tấn công hoặc chi phí support.
- Platform team duy trì nhiều biến thể gần giống nhau thay vì cải thiện một golden path chung.

Value hypothesis giúp làm rõ chuỗi nguyên nhân: vấn đề → thay đổi hành vi → kết quả người dùng → kết quả tổ chức. Khi chuỗi này chưa có bằng chứng, quyết định phù hợp có thể là nghiên cứu thêm, thử nghiệm nhỏ, cải thiện capability hiện có hoặc chưa đầu tư.

## 2. Phân biệt yêu cầu, giải pháp và giả thuyết giá trị

Ba nội dung này thường bị trộn lẫn nhưng cần được tách ra.

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| User request | Người dùng đang yêu cầu điều gì? | Thêm nút tạo database trong portal |
| Problem statement | Công việc nào đang khó và vì sao? | Developer phải mở ticket, chờ nhiều nhóm và nhập lại thông tin để có database staging |
| Proposed solution | Có thể thay đổi điều gì? | Self-service database provisioning có policy và quota chuẩn |
| Value hypothesis | Nếu thay đổi được áp dụng, kết quả nào sẽ tốt hơn và vì sao? | Với service team thường xuyên cần staging database, workflow tự phục vụ sẽ giảm thời gian chờ và manual handoff vì nó tự kiểm tra entitlement, áp dụng policy và cấp tài nguyên theo template chuẩn |
| Evidence/experiment | Làm thế nào kiểm tra giả thuyết? | Đo baseline trên các request hiện tại, thử workflow với hai team và so sánh effort, lead time, success rate cùng cost |

Một yêu cầu có thể chứa nhiều giả định. “Cần nút tạo database” có thể ngầm giả định portal là nơi người dùng muốn bắt đầu, database là điểm nghẽn chính và việc tạo tài nguyên là phần tốn thời gian nhất. Những giả định này cần được kiểm tra riêng.

### 2.1. Không nhầm solution với outcome

“Có thêm template”, “có thêm API” hoặc “có thêm integration” là output của đội nền tảng. Outcome là thay đổi có ý nghĩa đối với người dùng hoặc tổ chức, ví dụ giảm thời gian từ ý tưởng tới môi trường chạy được, giảm số lần nhờ hỗ trợ, tăng tỷ lệ first-build success hoặc giảm chi phí cho mỗi lần provisioning.

### 2.2. Một vấn đề có thể có nhiều giải pháp

Nếu developer không tìm thấy database provisioning guide, có thể cần cải thiện catalog và tài liệu. Nếu workflow hiện tại có đủ API nhưng thiếu entitlement, có thể sửa access model. Nếu nhiều nhóm phải lặp lại cùng thao tác, automation mới có thể phù hợp. Chỉ nên chọn giải pháp sau khi hiểu nguyên nhân.

### 2.3. Một capability có thể tạo nhiều outcome

Ví dụ, template service mới có thể giảm thời gian khởi tạo repository, tăng tỷ lệ pipeline đạt chuẩn và cải thiện security defaults. Tuy vậy, cần xác định outcome chính để tránh một danh sách lợi ích dài nhưng không có cách đo rõ.

## 3. Viết problem statement có thể kiểm chứng

Problem statement cần mô tả người dùng, công việc, bối cảnh, khó khăn và tác động. Một cấu trúc hữu ích:

> [Nhóm người dùng] cần [hoàn thành công việc] trong [bối cảnh], nhưng hiện gặp [điểm nghẽn], dẫn tới [tác động quan sát được].

Ví dụ:

> Các nhóm phát triển cần tạo database staging cho mỗi đợt kiểm thử tích hợp, nhưng quy trình hiện tại yêu cầu gửi ticket cho platform và network team, dẫn tới thời gian chờ trung vị 1,5 ngày và nhiều lần nhập lại cấu hình.

Problem statement không nên kết luận sẵn giải pháp. Cần nêu rõ tác động quan sát được và những điều chưa biết.

### 3.1. Xác định user và job-to-be-done

Đừng chỉ ghi “developer”. Có thể phân biệt:

- Developer mới tham gia tổ chức cần khởi tạo service đầu tiên.
- Team sở hữu API cần tạo môi trường tích hợp.
- SRE/on-call cần khôi phục hoặc kiểm tra workload.
- Tech lead cần chuẩn hóa runtime và policy cho nhiều service.
- Platform operator cần xử lý request lặp lại hoặc điều tra lỗi.
- Security/FinOps cần kiểm soát quyền, rủi ro và chi phí.

Mỗi nhóm có mục tiêu, mức hiểu biết và quyền khác nhau. Capability phục vụ một nhóm có thể tạo thêm việc cho nhóm khác; cần xem cả hai phía.

### 3.2. Xác định tần suất và phạm vi

Một vấn đề có thể nghiêm trọng nhưng rất hiếm, hoặc tương đối nhỏ nhưng xảy ra hàng trăm lần mỗi tháng. Ghi nhận số team, số người, số journey, tần suất và loại environment bị ảnh hưởng.

### 3.3. Nêu hậu quả hiện tại

Hậu quả có thể là thời gian chờ, effort thủ công, rework, lỗi cấu hình, rủi ro security, chi phí cloud, deployment failure hoặc trì hoãn release. Ưu tiên hậu quả có bằng chứng thay vì chỉ dùng cảm nhận chung.

## 4. Thu thập bằng chứng trước khi chọn giải pháp

Một giả thuyết tốt bắt đầu từ bằng chứng đa nguồn. Không nhất thiết phải có telemetry hoàn hảo; có thể bắt đầu bằng mẫu quan sát nhỏ và ghi rõ giới hạn.

| Nguồn bằng chứng | Có thể phát hiện | Cần lưu ý |
|---|---|---|
| Support ticket/helpdesk | Câu hỏi lặp lại, yêu cầu thủ công, thời gian xử lý | Không bao gồm chat hoặc hỗ trợ không chính thức |
| Portal/API analytics | Journey bắt đầu, form abandon, lỗi validation, request volume | Không thấy các bước ngoài portal |
| Workflow logs | Approval wait, retry, failure, stuck state | Chỉ phản ánh phần đã được instrument |
| CI/CD telemetry | Build failure, pipeline wait, deployment retry | Cần liên kết với template/service version |
| Service catalog | Số service, owner, runtime, dependency và adoption | Metadata có thể thiếu hoặc cũ |
| Interviews | Động cơ, workaround, kỳ vọng và rào cản | Có thể bị ảnh hưởng bởi trí nhớ hoặc ý kiến cá nhân |
| Observation/shadowing | Hành vi thực tế và bước ngoài quy trình | Cần tôn trọng privacy và phạm vi quan sát |
| Developer survey | Mức hài lòng, effort cảm nhận, nhu cầu chưa được đáp ứng | Có response bias và self-report error |
| Cost/usage data | Chi phí, quota, capacity và mức sử dụng | Phải hiểu cách billing/metering được tính |
| Incident/postmortem | Rủi ro, failure mode và tác động tới reliability | Incident hiếm không đại diện cho mọi journey |

### 4.1. Phỏng vấn theo sự kiện gần nhất

Hỏi developer kể lại lần gần nhất họ thực hiện công việc: bắt đầu từ đâu, đã làm gì, phải chờ ai, gặp lỗi gì và kết quả cuối cùng ra sao. Cách hỏi theo sự kiện cụ thể thường hữu ích hơn câu hỏi chung như “Bạn có muốn tính năng này không?”.

### 4.2. Quan sát công việc thực tế

Quan sát một số journey từ đầu tới cuối để phát hiện bước không có trong tài liệu: sao chép lệnh từ chat, xin quyền qua DM, tự sửa manifest hoặc chạy console command. Những bước này có thể không xuất hiện trong workflow telemetry.

### 4.3. Kiểm tra mẫu số

Không chỉ đếm số ticket. Chuẩn hóa theo số journey hoặc request đủ điều kiện. Ví dụ, 40 ticket trên 100 request có ý nghĩa khác 40 ticket trên 5.000 request.

### 4.4. Ghi nhận độ tin cậy của bằng chứng

Có thể đánh dấu evidence là:

- `observed`: đo trực tiếp hoặc quan sát được.
- `reported`: người dùng tự mô tả.
- `inferred`: suy ra từ dữ liệu liên quan.
- `assumed`: giả định chưa được kiểm chứng.

Một quyết định đầu tư lớn không nên dựa chủ yếu vào các giả định chưa được kiểm tra. Nếu dữ liệu còn yếu, bước tiếp theo nên giảm uncertainty thay vì lập tức xây đầy đủ capability.

## 5. Xây dựng value hypothesis

Một value hypothesis nên ngắn, cụ thể và có thể bác bỏ. Có thể dùng cấu trúc:

> Chúng tôi tin rằng [capability/thay đổi] dành cho [nhóm người dùng] sẽ giúp [hành vi hoặc công việc] đạt [outcome đo được], vì [insight/bằng chứng]. Chúng tôi sẽ kiểm chứng bằng [metric và phương pháp] trong [thời gian/phạm vi]. Giả thuyết được xem là đạt nếu [ngưỡng thành công] mà không vi phạm [guardrail].

Ví dụ:

> Chúng tôi tin rằng self-service database provisioning cho các nhóm API thường xuyên tạo môi trường staging sẽ giảm thời gian từ request tới kết nối đầu tiên và giảm manual handoff, vì phần lớn thời gian hiện tại nằm ở việc nhập lại cấu hình và chờ platform operator. Chúng tôi sẽ thử với hai team trong bốn tuần, đo p50/p90 lead time, manual touchpoints, first-connection success và cost per provision. Giả thuyết đạt nếu p50 lead time giảm ít nhất 50%, ít nhất 80% request đủ điều kiện hoàn tất mà không cần can thiệp ngoài approval chuẩn, đồng thời không tăng policy violation hoặc database incident.

Ngưỡng trong ví dụ chỉ để minh họa. Mỗi tổ chức cần chọn target dựa trên baseline, nhu cầu người dùng, chi phí và rủi ro.

### 5.1. Giả thuyết phải có đối tượng cụ thể

Tránh viết “mọi developer sẽ làm việc nhanh hơn”. Nêu rõ nhóm đầu tiên, loại service và environment. Scope hẹp giúp thiết kế thử nghiệm và diễn giải kết quả chính xác hơn.

### 5.2. Outcome phải quan sát được

“Trải nghiệm tốt hơn” cần được chuyển thành chỉ số hoặc bằng chứng cụ thể: thời gian, effort, tỷ lệ hoàn tất, số lần handoff, số lỗi, mức adoption hoặc feedback định tính có cấu trúc.

### 5.3. Giải thích cơ chế tạo giá trị

Nêu vì sao capability được kỳ vọng cải thiện outcome. Ví dụ, policy-aware provisioning giảm việc trao đổi vì workflow tự kiểm tra quyền và quota. Nếu không có cơ chế rõ, giải pháp có thể chỉ thêm một lớp UI mà không xử lý bottleneck.

### 5.4. Đặt điều kiện bác bỏ

Giả thuyết cần nêu điều gì sẽ khiến team kết luận không nên tiếp tục. Ví dụ, nếu phần lớn thời gian chờ đến từ approval bắt buộc hoặc provider provisioning, thêm portal form sẽ không giải quyết nguyên nhân chính.

## 6. Xác định loại giá trị cần tạo ra

Capability IDP có thể tạo giá trị cho nhiều đối tượng. Nên phân biệt lợi ích trực tiếp với lợi ích gián tiếp.

| Loại giá trị | Người hưởng lợi | Ví dụ kết quả |
|---|---|---|
| Developer productivity | Developer/team | Giảm thời gian khởi tạo service, giảm thao tác lặp lại |
| Flow efficiency | Product engineering | Giảm lead time, queue wait và handoff |
| Reliability | Developer và người dùng sản phẩm | Giảm lỗi provisioning, tăng first-build success |
| Security/governance | Security, platform và business | Policy được áp dụng mặc định, giảm cấu hình sai |
| Cost efficiency | FinOps, platform và application owner | Giảm idle resource, giảm support effort, tăng utilization |
| Reuse/consistency | Nhiều team | Dùng chung template, API, workflow và operational pattern |
| Learning/enablement | Developer mới và platform team | Rút ngắn onboarding, giảm câu hỏi lặp lại |

### 6.1. Không đếm cùng một lợi ích nhiều lần

Nếu giảm 30 phút developer effort và giảm 20 phút support effort, có thể ghi nhận cả hai vì đó là hai nguồn effort khác nhau. Nhưng nếu “giảm lead time” đã bao gồm thời gian chờ support, không cộng toàn bộ lead time saving như một lợi ích độc lập lần nữa.

### 6.2. Giá trị cho platform team cũng quan trọng

Một capability có thể không thay đổi nhiều thời gian của developer nhưng giảm đáng kể công việc vận hành lặp lại. Ví dụ, tự động cleanup preview environment giảm toil của platform operator và chi phí tài nguyên. Cần ghi nhận đúng beneficiary và outcome.

### 6.3. Giá trị bảo mật không chỉ là số ticket

Một capability như workload identity có thể giảm việc dùng token cá nhân và tăng khả năng audit. Lợi ích này có thể thể hiện qua coverage, số credential long-lived, policy compliance và khả năng thu hồi, thay vì chỉ đếm số request.

## 7. Chọn metric và baseline

Mỗi giả thuyết nên có một metric outcome chính, một số metric giải thích và các guardrail. Baseline phải được đo trước khi thay đổi để biết điểm xuất phát.

### 7.1. Metric outcome chính

Chọn metric gần với vấn đề nhất. Ví dụ:

- Thời gian từ request tới first successful use.
- Tỷ lệ self-service completion.
- Manual steps trên mỗi journey.
- Support cases trên 100 request đủ điều kiện.
- First-build success rate.
- Deployment lead time.
- Tỷ lệ resource đạt ready state đúng hạn.

### 7.2. Leading và lagging indicators

Leading indicator phản ánh sớm hành vi hoặc mức sử dụng, ví dụ số team kích hoạt template mới. Lagging indicator phản ánh outcome sau một thời gian, ví dụ lead time giảm hoặc support effort giảm. Adoption tăng không tự chứng minh giá trị đã được tạo ra.

### 7.3. Guardrail metrics

Guardrail giúp tránh cải thiện một metric bằng cách làm xấu metric khác. Ví dụ:

- Reliability: SLO, provisioning failure, deployment failure.
- Security: policy violation, secret exposure, privilege scope.
- Cost: cost per provision, idle resource, egress và support cost.
- Operations: toil, on-call load, cleanup failure.
- Experience: abandonment, satisfaction và rework.

### 7.4. Chọn cửa sổ đo

Thời gian đo phải đủ dài để bao phủ chu kỳ sử dụng và biến động thông thường. Một capability chỉ được dùng trong release cycle hàng tháng có thể cần pilot dài hơn một workflow được dùng mỗi ngày.

### 7.5. Đo phân phối

Báo cáo median, p75/p90 và tỷ lệ đạt mục tiêu, không chỉ average. Một số request phức tạp có thể kéo trung bình lên cao; phân phối cho thấy trải nghiệm của phần lớn người dùng và nhóm ngoại lệ.

## 8. Định lượng quy mô cơ hội

Ước lượng định lượng không cần chính xác tuyệt đối ở giai đoạn đầu, nhưng phải minh bạch giả định và tránh tạo cảm giác chắc chắn giả.

Một phép tính effort saving đơn giản:

\[
Annual\ Effort\ Saved = N \times F \times A \times (E_{before}-E_{after})
\]

Trong đó:

- `N`: số đối tượng hoặc team đủ điều kiện, tùy cách mô hình hóa.
- `F`: số lần thực hiện trung bình trên một đối tượng trong năm.
- `A`: tỷ lệ adoption dự kiến.
- `E_before`: effort hiện tại cho một lần thực hiện.
- `E_after`: effort còn lại sau capability.

Đảm bảo các đại lượng cùng đơn vị, ví dụ phút/lần, sau đó đổi sang giờ hoặc person-day. Nếu có nhiều vai trò, tính riêng developer effort và operator/support effort để không cộng nhầm.

### 8.1. Ví dụ tính effort saving

Giả sử có 120 request staging database mỗi tháng. Mỗi request hiện cần 45 phút developer effort và 30 phút operator effort. Capability mới dự kiến giảm còn 15 phút developer effort và 8 phút operator effort. Dự kiến 70% request đủ điều kiện sẽ dùng workflow mới.

Developer effort saving mỗi tháng:

\[
120 \times 0.7 \times (45-15)=2.520\text{ phút}=42\text{ giờ}
\]

Operator effort saving mỗi tháng:

\[
120 \times 0.7 \times (30-8)=1.848\text{ phút}=30,8\text{ giờ}
\]

Tổng effort saving ước tính là 72,8 giờ/tháng, tương đương 873,6 giờ/năm nếu volume và adoption giữ ổn định. Đây là gross effort saving, chưa trừ thời gian xây dựng, vận hành, support, training và chi phí tài nguyên mới.

### 8.2. Phân tích độ nhạy

Thử nhiều giả định adoption, volume và effort saving. Nếu giá trị chỉ dương khi adoption đạt 100% hoặc volume tăng gấp đôi, giả thuyết có thể quá mong manh. Dùng kịch bản conservative/base/optimistic và ghi rõ giả định.

### 8.3. Không quy đổi mọi giá trị thành tiền

Security posture, reliability, giảm rủi ro incident hoặc tăng khả năng audit có thể khó quy đổi thành tiền chính xác. Có thể đánh giá theo mức độ giảm rủi ro, coverage và yêu cầu bắt buộc, đồng thời tách khỏi phép tính tiết kiệm effort.

## 9. Tính toàn bộ chi phí sở hữu của capability

Giá trị không chỉ là effort tiết kiệm. Cần tính chi phí xây dựng và duy trì trong suốt vòng đời.

Các khoản cần xem xét:

- Discovery, thiết kế và phát triển ban đầu.
- Tích hợp với API/provider hoặc hệ thống hiện hữu.
- Hạ tầng chạy control plane, worker, storage và network.
- Security review, threat modeling và compliance.
- Testing, release và migration.
- On-call, monitoring, incident và support.
- Documentation, onboarding và training.
- Compatibility với runtime/API/template version.
- Quản lý policy, exception và audit.
- Nâng cấp dependency và xử lý deprecation.
- Chi phí decommission nếu capability bị thay thế.

### 9.1. Build cost và run cost

Một capability có thể mất ít effort để xây nhưng tạo nhiều việc vận hành. Ví dụ, thêm một integration mới có thể cần duy trì credential, retry, quota, support contract và provider API compatibility. Ước lượng run cost trước khi quyết định.

### 9.2. Chi phí cơ hội

Thời gian platform team dùng để xây capability mới không thể dùng cho reliability, security, technical debt hoặc các nhu cầu khác. So sánh đề xuất với công việc tốt nhất khác có thể làm trong cùng capacity.

### 9.3. Cost of delay

Nếu trì hoãn, tổ chức tiếp tục chịu chi phí hiện tại hoặc bỏ lỡ một cơ hội. Với vấn đề có deadline, cost of delay có thể cao; với capability ít người dùng, chi phí trì hoãn có thể thấp. Cần nêu rõ tác động của việc chờ.

### 9.4. Reuse và marginal cost

Capability dùng chung cho nhiều team có thể có giá trị lớn hơn tích hợp riêng cho một ứng dụng. Tuy nhiên, cần ước lượng chi phí mở rộng, hỗ trợ nhiều pattern và giữ backward compatibility. Reuse chỉ có giá trị khi các use case thực sự tương đồng.

## 10. So sánh với các phương án thay thế

Trước khi xây mới, hãy so sánh ít nhất một số lựa chọn có thể giải quyết cùng vấn đề.

| Phương án | Khi phù hợp | Rủi ro/giới hạn |
|---|---|---|
| Improve documentation/discoverability | Capability đã có nhưng khó tìm hoặc khó hiểu | Không giải quyết thiếu automation thật sự |
| Fix existing workflow | Quy trình hiện tại có lỗi hoặc thiếu bước | Có thể không hỗ trợ use case mới |
| Configure existing platform | Có tính năng sẵn nhưng chưa bật hoặc chưa chuẩn hóa | Có thể cần thay đổi policy hoặc license |
| Automate a manual step | Một bước lặp lại tạo phần lớn effort | Cần bảo đảm error handling và ownership |
| Extend existing template/API | Use case gần với capability đang có | Có nguy cơ làm interface phức tạp |
| Integrate a provider/tool | Provider đã giải quyết tốt bài toán | Vendor dependency, cost và operational ownership |
| Build a new capability | Nhu cầu đủ rộng, khác biệt và có giá trị lâu dài | Build/run/maintenance cost cao |
| Defer or decline | Bằng chứng yếu, giá trị thấp hoặc rủi ro cao | Người dùng tiếp tục workaround hiện tại |

### 10.1. Sửa nguyên nhân gốc trước

Nếu support ticket tăng vì tài liệu không rõ, thêm một API mới có thể làm bề mặt sản phẩm lớn hơn mà không giảm nhu cầu hỗ trợ. Nếu request bị chặn vì entitlement chưa được cấu hình, cải thiện access workflow có thể tạo giá trị nhanh hơn một capability provisioning hoàn toàn mới.

### 10.2. Tìm cơ hội tái sử dụng

Kiểm tra service catalog, template và workflow hiện tại để xác định capability gần nhất. Nếu có thể mở rộng bằng một extension nhỏ hoặc cấu hình chuẩn, chi phí lifecycle có thể thấp hơn nhiều so với xây hệ thống mới.

### 10.3. Đánh giá build, buy hoặc partner

Với nhu cầu như preview environment, secrets broker hoặc artifact scanning, cân nhắc tự xây, dùng dịch vụ sẵn có hoặc tích hợp với capability chung của tổ chức. So sánh security, portability, cost, support model và mức độ phù hợp với platform architecture.

## 11. Ưu tiên đề xuất theo giá trị và độ tin cậy của bằng chứng

Không có một công thức điểm số phù hợp cho mọi tổ chức. Có thể dùng scorecard để làm rõ các yếu tố, nhưng quyết định cuối cùng vẫn cần xét các ràng buộc bắt buộc.

Các chiều đánh giá gợi ý:

| Chiều | Câu hỏi |
|---|---|
| User impact | Vấn đề nghiêm trọng tới mức nào? |
| Reach | Bao nhiêu team/journey bị ảnh hưởng? |
| Frequency | Vấn đề xảy ra thường xuyên ra sao? |
| Outcome potential | Có thể cải thiện kết quả nào và bao nhiêu? |
| Evidence confidence | Bằng chứng trực tiếp hay chủ yếu là giả định? |
| Strategic fit | Capability có phù hợp với hướng đi của IDP không? |
| Reusability | Bao nhiêu use case có thể dùng chung? |
| Feasibility | Có thể triển khai trong giới hạn kỹ thuật và vận hành không? |
| Lifecycle cost | Build/run/support/upgrade cost là bao nhiêu? |
| Risk | Có tác động security, reliability, compliance hoặc lock-in không? |
| Time to learn | Có thể kiểm chứng nhanh bằng prototype/pilot không? |

### 11.1. Tách điểm số khỏi hard gate

Một capability có giá trị cao vẫn không được triển khai nếu vi phạm ranh giới security hoặc compliance. Các điều kiện bắt buộc cần là hard gate, không nên bù trừ bằng điểm số adoption hoặc productivity.

### 11.2. Ưu tiên giả thuyết cần học nhanh

Một thử nghiệm nhỏ có thể giúp loại bỏ uncertainty với chi phí thấp. Nếu hai đề xuất có giá trị tiềm năng tương đương, ưu tiên thử nghiệm cho câu hỏi quan trọng có thể được kiểm chứng nhanh và rẻ.

### 11.3. Không đánh đồng số phiếu với giá trị

Số team yêu cầu là tín hiệu reach nhưng không thay thế phân tích pain, frequency, outcome và lifecycle cost. Một nhóm nhỏ có thể sở hữu workload critical; một yêu cầu phổ biến có thể đã được giải quyết bằng tài liệu hoặc cấu hình.

## 12. Thiết kế thử nghiệm để kiểm chứng giả thuyết

Không phải mọi giả thuyết đều cần xây full capability. Chọn thử nghiệm nhỏ nhất có thể tạo ra bằng chứng đủ tin cậy.

Các loại thử nghiệm:

- **Interview/observation:** xác minh problem và workaround.
- **Prototype:** kiểm tra khả năng hiểu và sử dụng flow.
- **Concierge pilot:** platform operator thực hiện phía sau nhưng mô phỏng trải nghiệm dự kiến để kiểm tra nhu cầu/outcome.
- **Thin-slice automation:** tự động hóa một phần nhỏ của journey.
- **Sandbox integration:** kiểm tra provider/API và security trong môi trường cô lập.
- **Limited beta:** cung cấp cho một số team opt-in với feature flag hoặc allowlist.
- **Shadow mode:** tính toán/quyết định song song nhưng chưa tác động production để so sánh kết quả.

### 12.1. Concierge pilot

Ví dụ, trước khi xây database provisioning workflow hoàn chỉnh, platform team có thể cung cấp form chuẩn và thực hiện provisioning theo cùng một quy trình phía sau. Nếu developer vẫn không sử dụng hoặc thời gian chờ chủ yếu nằm ở approval/provider, vấn đề có thể không cần một UI mới.

### 12.2. Prototype không phải bằng chứng vận hành

Prototype có thể xác nhận flow dễ hiểu nhưng chưa chứng minh reliability, security, cost hoặc khả năng scale. Cần ghi rõ câu hỏi nào được kiểm tra và câu hỏi nào còn mở.

### 12.3. Thử nghiệm cần có tiêu chí dừng

Định nghĩa trước điều kiện dừng nếu có policy violation, dữ liệu sai, cost vượt ngưỡng, reliability giảm hoặc người dùng không đạt kết quả mong muốn. Không tiếp tục pilot chỉ vì đã đầu tư công sức.

## 13. Chọn pilot team và phạm vi thử nghiệm

Pilot team nên đại diện cho nhóm người dùng mục tiêu và có khả năng cung cấp feedback. Không nhất thiết chọn team có ảnh hưởng lớn nhất hoặc team thân thiết nhất với platform.

Tiêu chí lựa chọn:

- Có nhu cầu thực tế và tần suất đủ để quan sát.
- Có owner chịu trách nhiệm và sẵn sàng tham gia.
- Use case nằm trong phạm vi policy cho phép.
- Có thể đo baseline và outcome.
- Mức độ phức tạp đại diện cho nhóm mục tiêu.
- Có khả năng rollback hoặc quay lại quy trình hiện tại.
- Không làm ảnh hưởng workload production ngoài phạm vi.

### 13.1. Chọn phạm vi hẹp

Giới hạn capability theo template, runtime, environment, region hoặc resource type. Scope nhỏ giúp giảm blast radius và dễ hiểu kết quả. Sau khi chứng minh giá trị, có thể mở rộng dần.

### 13.2. Không chọn chỉ người dùng chuyên gia

Nếu pilot chỉ gồm developer đã hiểu sâu platform, kết quả usability có thể quá lạc quan. Nên có cả người dùng mới hoặc nhóm ít quen với capability nếu họ thuộc target audience.

### 13.3. Thống nhất cách hỗ trợ pilot

Ghi rõ support channel, thời gian phản hồi, owner, cách báo lỗi và cách rút khỏi thử nghiệm. Hỗ trợ pilot cần được ghi nhận riêng để không nhầm mức effort cao do concierge với mức effort dự kiến sau khi self-service hoàn chỉnh.

## 14. Đặt decision gate trước khi bắt đầu

Decision gate làm rõ điều kiện để chuyển từ discovery sang experiment, từ pilot sang beta và từ beta sang rollout rộng.

```mermaid
flowchart TD
    A[Problem evidence] --> B[Value hypothesis]
    B --> C[Baseline và metric]
    C --> D[Compare alternatives]
    D --> E[Smallest useful experiment]
    E --> F[Pilot với cohort mục tiêu]
    F --> G[Đo outcome và guardrails]
    G --> H{Đạt success criteria?}
    H -->|Có| I[Readiness review]
    H -->|Chưa, nhưng có tín hiệu| J[Iterate hoặc thu hẹp scope]
    H -->|Không có giá trị / rủi ro cao| K[Stop hoặc chọn phương án khác]
    J --> E
    I --> L[Rollout theo wave]
    L --> M[Post-launch value review]
```

Sơ đồ thể hiện các bước kiểm chứng theo thứ tự. Một nhóm có thể quay lại problem discovery nếu thử nghiệm cho thấy nguyên nhân ban đầu chưa chính xác.

| Gate | Câu hỏi cần trả lời | Bằng chứng tối thiểu |
|---|---|---|
| Problem validated | Vấn đề có thật và đủ quan trọng không? | Interview/observation, baseline, support/usage evidence |
| Solution fit | Capability đề xuất có xử lý nguyên nhân không? | Prototype, alternative analysis, user feedback |
| Feasibility | Có thể xây và vận hành an toàn không? | Architecture review, dependency, cost và risk assessment |
| Pilot ready | Có thể thử nghiệm trong phạm vi kiểm soát không? | Owner, runbook, telemetry, rollback, support model |
| Pilot success | Outcome đạt ngưỡng và guardrail giữ ổn định không? | Kết quả so với baseline, feedback, incident/cost data |
| Rollout ready | Có thể hỗ trợ thêm team và tải lớn hơn không? | Capacity, documentation, support, SLO, adoption plan |
| Continue/retire | Giá trị có duy trì và đáng với lifecycle cost không? | Post-launch review và trend theo thời gian |

### 14.1. Quyết định có thể là nhiều lựa chọn

Sau mỗi gate, kết quả có thể là:

- `proceed`: tiếp tục theo kế hoạch.
- `iterate`: điều chỉnh problem/solution và thử lại.
- `narrow_scope`: chỉ hỗ trợ use case hoặc cohort hẹp hơn.
- `pivot`: chọn giải pháp khác.
- `hold`: chờ dependency hoặc điều kiện chưa sẵn sàng.
- `stop`: không đầu tư thêm vì giả thuyết không đạt.

“Stop” là một kết quả hợp lệ nếu bằng chứng cho thấy capability không tạo đủ giá trị. Quyết định dừng sớm giúp giải phóng capacity cho công việc có tác động lớn hơn.

## 15. Theo dõi adoption mà không nhầm với value

Adoption là tín hiệu cho biết người dùng có thử hoặc tiếp tục sử dụng capability. Nó không tự chứng minh outcome tốt hơn.

Một funnel cơ bản:

1. **Awareness:** target user biết capability tồn tại.
2. **Discovery:** tìm được capability trong catalog/portal.
3. **Activation:** hoàn tất lần sử dụng đầu tiên.
4. **Successful use:** đạt kết quả công việc mong muốn.
5. **Repeat use:** quay lại sử dụng khi có nhu cầu tương tự.
6. **Advocacy/expansion:** giới thiệu hoặc mở rộng sang service/team khác.

Các chỉ số cần phân biệt:

- Eligible users/teams: nhóm có nhu cầu và quyền sử dụng.
- Activated users/teams: đã hoàn thành lần dùng đầu tiên.
- Active users/teams: có sử dụng trong kỳ.
- Successful journeys: hoàn tất kết quả mong muốn.
- Repeat usage: sử dụng lặp lại khi phát sinh nhu cầu.
- Abandonment: bắt đầu nhưng không hoàn tất.
- Assisted usage: cần hỗ trợ ngoài control chuẩn.

### 15.1. Adoption rate cần mẫu số đúng

Không chia số người dùng cho toàn bộ nhân viên nếu chỉ một nhóm có nhu cầu. Xác định eligible cohort và thời gian đo. Một capability ít được dùng có thể vẫn có giá trị nếu phục vụ use case hiếm nhưng critical; cần kết hợp reach, impact và risk.

### 15.2. Repeat use và habit formation

Lần sử dụng đầu tiên có thể được thúc đẩy bởi pilot hoặc training. Repeat use cho biết capability có trở thành một phần của workflow thường ngày hay không. Tuy nhiên, không yêu cầu repeat use ở capability chỉ dùng theo chu kỳ dài.

### 15.3. Adoption không được ép buộc bằng chỉ tiêu hình thức

Ép team dùng capability mới dù chưa phù hợp có thể làm tăng workaround và giảm niềm tin. Rollout nên có mục tiêu adoption nhưng cần phản hồi và đường ngoại lệ có kiểm soát.

## 16. Đo outcome và guardrail trong pilot

Một bảng đo lường cần thể hiện baseline, target, kết quả quan sát, sample size và nguồn dữ liệu.

| Nhóm | Ví dụ metric | Vai trò |
|---|---|---|
| Primary outcome | Lead time tới first successful use | Chứng minh vấn đề chính có được cải thiện không |
| Secondary outcome | Manual steps/journey, support cases/100 requests | Giải thích cơ chế tạo giá trị |
| Adoption | Activation, repeat use, eligible team coverage | Cho biết mức chấp nhận capability |
| Reliability guardrail | Provisioning success, SLO, rollback/failure rate | Đảm bảo độ tin cậy không suy giảm |
| Security guardrail | Policy violations, excessive privilege, secret findings | Đảm bảo capability không mở rộng rủi ro |
| Cost guardrail | Cost per provision, idle resource, support effort | Đảm bảo giá trị không bị triệt tiêu bởi chi phí |
| Experience guardrail | Abandonment, satisfaction, qualitative feedback | Kiểm tra trải nghiệm thực tế |

### 16.1. Định nghĩa success criteria trước pilot

Không đổi target sau khi đã thấy kết quả chỉ để kết luận pilot thành công. Nếu cần thay đổi do phát hiện baseline sai, ghi lý do, version và người phê duyệt; báo cáo cả target ban đầu lẫn target điều chỉnh.

### 16.2. Đủ sample size

Với ít request, tỷ lệ success có thể dao động mạnh. Báo cáo sample size và khoảng tin cậy nếu có phương pháp thống kê phù hợp. Không kết luận chắc chắn từ vài lần chạy.

### 16.3. Định tính bổ sung định lượng

Phỏng vấn sau khi sử dụng giúp hiểu vì sao metric thay đổi. Một workflow có lead time tốt hơn nhưng developer vẫn thấy khó hiểu có thể cần cải thiện UX trước rollout rộng.

## 17. Quản lý rủi ro và giả định phụ thuộc

Capability mới thường phụ thuộc provider, identity, network, policy, CI/CD, catalog hoặc các team khác. Giả thuyết giá trị cần ghi rõ dependency và giả định có thể làm kết quả thất bại.

Ví dụ:

- Provider có API đủ ổn định và quota đáp ứng nhu cầu.
- Team IAM có thể cấp workload identity cho workflow.
- Service catalog có owner và environment metadata chính xác.
- Network policy có thể được áp dụng qua API.
- Team support có năng lực xử lý incident và escalation.
- Cost allocation có thể gắn resource với service/team.
- Data residency và retention đáp ứng yêu cầu.

### 17.1. Risk register

Mỗi rủi ro nên có xác suất, tác động, owner, mitigation, trigger và trạng thái. Rủi ro chưa được giải quyết cần trở thành điều kiện của pilot hoặc rollout gate.

### 17.2. Dependency readiness

Nếu capability phụ thuộc team khác, xác nhận API, SLA nội bộ, quota, support contact và lịch triển khai trước khi cam kết ngày phát hành. Một prototype chạy với mock chưa chứng minh dependency thật đã sẵn sàng.

### 17.3. Security và privacy từ đầu

Thử nghiệm cần dùng dữ liệu giả hoặc sandbox phù hợp, identity giới hạn và audit. Không dùng pilot để bỏ qua policy hoặc tạo đường truy cập production không được duyệt.

## 18. Ghi lại giả thuyết và quyết định

Một hypothesis record giúp giữ lại lý do đầu tư và cho phép so sánh giữa đề xuất.

Thông tin nên có:

- ID, tên và owner của giả thuyết.
- User segment và journey liên quan.
- Problem statement và bằng chứng.
- Proposed capability và alternatives đã xem xét.
- Primary outcome, secondary metrics và guardrails.
- Baseline, target, sample size và measurement window.
- Build/run/support cost estimate.
- Risks, dependencies và assumptions.
- Experiment/pilot scope và owner.
- Decision gate, ngày review và quyết định.
- Kết quả thực tế sau pilot/rollout.

Ví dụ record rút gọn:

```yaml
hypothesis:
  id: VH-DB-SELF-SERVICE-01
  owner_team: platform-data-services
  user_segment: teams-creating-staging-databases
  journey: database-provisioning
  problem: "Manual request and handoffs delay staging database readiness"
  proposed_capability: "Policy-aware self-service provisioning"
  primary_outcome:
    metric: p50_request_to_first_connection_minutes
    baseline: 900
    target: 450
    direction: decrease
  guardrails:
    - metric: provisioning_success_rate
      minimum: 0.98
    - metric: policy_violation_count
      maximum: 0
  pilot:
    teams: 2
    duration_days: 28
  decision_gate: pilot-review
  status: experiment-planned
```

Đây là ví dụ minh họa. Schema thực tế cần quy định đơn vị, cách lấy baseline, sample size, owner của metric và cách xử lý dữ liệu thiếu. Giá trị target phải được thống nhất trước pilot.

### 18.1. Giữ lịch sử quyết định

Ghi lại vì sao chọn capability, phương án nào bị loại và giả định nào còn mở. Nếu quyết định thay đổi sau pilot, ghi kết quả mới thay vì ghi đè lý do ban đầu.

### 18.2. Phân biệt hypothesis owner và delivery owner

Hypothesis owner chịu trách nhiệm chứng minh outcome. Delivery owner chịu trách nhiệm thiết kế và triển khai capability. Hai vai trò có thể cùng một team nhưng không nên mặc định rằng hoàn thành delivery đồng nghĩa giả thuyết đã đạt.

## 19. Ví dụ: đánh giá capability preview environment

Giả sử nhiều team muốn có preview environment cho mỗi pull request để kiểm tra tích hợp trước khi merge.

### 19.1. Problem statement

Developer hiện phải chờ shared staging environment hoặc phối hợp với team khác để đặt lịch kiểm thử. Điều này làm tăng queue wait và khiến các pull request lớn khó được kiểm tra song song.

### 19.2. Evidence

Team thu thập dữ liệu trong bốn tuần:

- 180 pull request có nhu cầu kiểm thử tích hợp.
- 62 lần phải chờ shared staging slot.
- Median waiting time là 5 giờ.
- 28 request cần support để reset hoặc cấu hình lại môi trường.
- Một số preview environment hiện tại bị bỏ quên và tiếp tục tiêu thụ tài nguyên.

Các con số là giả định minh họa. Trong dự án thật, cần lấy từ CI telemetry, ticket, service owner và quan sát developer.

### 19.3. Value hypothesis

Preview environment theo pull request có thể giảm thời gian chờ kiểm thử và tăng số lần kiểm tra tích hợp sớm, vì mỗi pull request có môi trường cô lập được tạo theo template. Giá trị chỉ đạt nếu cleanup theo TTL hoạt động, dữ liệu test an toàn và chi phí tài nguyên được kiểm soát.

### 19.4. Alternatives

- Tăng capacity shared staging.
- Cải thiện scheduling và reset automation.
- Dùng ephemeral namespace trên cluster hiện tại.
- Chỉ tạo preview cho pull request có nhãn hoặc thay đổi thuộc nhóm nhất định.
- Chưa triển khai nếu nhu cầu chủ yếu do test suite chậm.

### 19.5. Pilot

Chọn hai team có workload phù hợp, giới hạn một runtime và một deployment target. Đo waiting time, time to first integration test, preview creation success, cost per preview, cleanup success, security findings và developer feedback.

### 19.6. Decision

Mở rộng nếu waiting time giảm rõ, first integration test sớm hơn, tỷ lệ tạo môi trường đạt mục tiêu, cleanup đạt ngưỡng và cost guardrail không bị vượt. Nếu preview tạo nhanh nhưng chi phí và orphan resource tăng, cần điều chỉnh TTL, quota hoặc eligibility trước khi rollout.

## 20. Ví dụ: đánh giá tích hợp mới vào service catalog

Một đề xuất muốn thêm integration để đồng bộ tự động metadata service từ một hệ thống quản lý danh mục khác.

Trước khi xây connector, cần xác minh:

1. Bao nhiêu service hiện có metadata thiếu hoặc stale?
2. Owner có đang nhập cùng thông tin ở hai nơi không?
3. Hệ thống nguồn có API, event và ownership rõ không?
4. Hệ thống nào là source of truth cho từng field?
5. Có thể giải quyết bằng cải thiện import hiện tại hoặc validation không?
6. Connector cần xử lý conflict, retry, deletion và schema evolution thế nào?
7. Ai chịu trách nhiệm khi dữ liệu hai hệ thống không khớp?

Giả thuyết có thể là: đồng bộ metadata owner, lifecycle và support contact cho nhóm service đủ điều kiện sẽ giảm số record stale và thời gian cập nhật catalog. Metric chính có thể là tỷ lệ record có owner/contact hợp lệ; metric phụ là manual update effort; guardrail là conflict rate và data freshness.

Pilot nên giới hạn một nguồn dữ liệu và một nhóm service. Không nên đồng bộ hai chiều ngay từ đầu nếu chưa có quy tắc ownership cho từng field. Nếu dữ liệu nguồn không đủ tin cậy, connector có thể tự động nhân rộng lỗi thay vì cải thiện catalog.

## 21. Từ pilot tới rollout

Khi giả thuyết đạt ở phạm vi nhỏ, cần kiểm tra khả năng mở rộng trước khi phát hành rộng.

Các bước gợi ý:

1. Tổng hợp kết quả pilot và quyết định proceed/iterate/stop.
2. Xử lý lỗi, rủi ro và feedback còn lại.
3. Xác nhận capacity, SLO, support model và ownership.
4. Hoàn thiện documentation, example, service catalog và runbook.
5. Đặt rollout wave theo team, capability hoặc environment.
6. Theo dõi adoption, outcome và guardrail trong từng wave.
7. Dừng mở rộng nếu metric vượt ngưỡng hoặc phát sinh incident.
8. Review sau rollout và quyết định tiếp tục đầu tư, điều chỉnh hoặc retire.

### 21.1. Rollout theo wave

Có thể bắt đầu với pilot teams, sau đó mở rộng sang early adopters, các team có use case tương tự và cuối cùng là nhóm đủ điều kiện rộng hơn. Mỗi wave cần có readiness criteria và cách rollback.

### 21.2. Enablement

Chuẩn bị quickstart, sample project, migration guide, office hour, support channel và training ngắn. Nếu người dùng không biết capability tồn tại hoặc không hiểu cách bắt đầu, adoption thấp chưa chắc là vấn đề về giá trị cốt lõi.

### 21.3. Không ép rollout khi guardrail chưa đạt

Nếu capability giảm lead time nhưng tạo security violation hoặc tăng incident vượt mức chấp nhận, cần dừng hoặc giới hạn rollout. Outcome chính không thể bù cho việc vi phạm hard gate.

## 22. Post-launch review và vòng đời giá trị

Value hypothesis không kết thúc khi capability được phát hành. Sau rollout cần kiểm tra giá trị có duy trì hay không.

Post-launch review nên xem:

- Adoption theo eligible cohort và repeat usage.
- Outcome chính so với baseline và target.
- Manual effort/support demand còn lại.
- Reliability, security và cost guardrails.
- Các nhóm không sử dụng và lý do.
- Sự khác biệt giữa pilot và rollout rộng.
- Run cost và maintenance burden thực tế so với ước lượng.
- Feedback từ developer, operator và service owner.
- Những giả định đã được xác nhận hoặc bác bỏ.

### 22.1. Giá trị có thể suy giảm

Một capability có thể được dùng nhiều lúc đầu nhưng giảm sau khi novelty qua đi. Cần theo dõi theo thời gian và phân biệt adoption do campaign với nhu cầu sử dụng lặp lại.

### 22.2. Capability có thể cần điều chỉnh hoặc retire

Nếu giá trị không đạt, có thể cải thiện UX, thu hẹp scope, thay provider, hợp nhất với capability khác hoặc retire. Cần có migration/communication plan cho consumer hiện hữu.

### 22.3. Đóng vòng phản hồi

Thông báo cho pilot team kết quả và quyết định. Nếu đề xuất không được tiếp tục, giải thích bằng evidence và hướng thay thế. Việc đóng vòng phản hồi giúp duy trì niềm tin và khuyến khích developer tiếp tục chia sẻ vấn đề.

## 23. Những sai lầm thường gặp

**Bắt đầu từ feature request.** Team xây giải pháp trước khi hiểu vấn đề. Hãy viết problem statement độc lập.

**Dùng số phiếu làm bằng chứng duy nhất.** Nhiều yêu cầu chưa chắc đồng nghĩa với outcome lớn. Hãy đo reach, frequency, impact và workaround.

**Chỉ đo output.** Số API hoặc template được phát hành không chứng minh developer làm việc tốt hơn. Hãy đo outcome.

**Không có baseline.** Không biết tình trạng trước thay đổi. Hãy đo trước pilot với cùng định nghĩa.

**Không đặt điều kiện bác bỏ.** Dự án tiếp tục vì đã đầu tư nhiều. Hãy xác định stop criteria trước khi thử.

**Bỏ qua alternatives.** Xây mới dù chỉ cần sửa docs hoặc workflow. Hãy so sánh các phương án.

**Chỉ tính build cost.** Run/support/security/upgrade cost bị bỏ sót. Hãy tính total lifecycle cost.

**Chọn pilot quá thuận lợi.** Chỉ thử với power user khiến kết quả lạc quan. Hãy chọn cohort đại diện.

**Nhầm adoption với value.** Người dùng thử vì được yêu cầu nhưng không đạt outcome. Hãy theo dõi successful use và repeat use.

**Không có guardrail.** Một metric cải thiện nhưng security/reliability/cost suy giảm. Hãy theo dõi cả outcome và guardrail.

**Thay target sau khi xem kết quả.** Kết luận mất tính tin cậy. Hãy version hóa success criteria và giải thích mọi điều chỉnh.

**Không review sau rollout.** Capability tiếp tục tồn tại dù giá trị đã giảm. Hãy đánh giá lifecycle và sẵn sàng retire.

## 24. Danh sách kiểm tra trước khi bổ sung capability

- [ ] Có problem statement mô tả user, job, context và tác động.
- [ ] Đã phân biệt yêu cầu với giải pháp được đề xuất.
- [ ] Có bằng chứng từ ít nhất hai nguồn phù hợp.
- [ ] Đã xác định target user, eligible cohort và tần suất vấn đề.
- [ ] Có baseline với định nghĩa metric rõ ràng.
- [ ] Value hypothesis nêu capability, outcome, cơ chế tạo giá trị và thời hạn.
- [ ] Có điều kiện thành công và điều kiện bác bỏ.
- [ ] Có primary outcome, secondary metrics và guardrails.
- [ ] Đã tính effort saving và nêu giả định.
- [ ] Đã xem xét build, run, support, security, upgrade và retirement cost.
- [ ] Đã so sánh tài liệu, cấu hình, automation, extension, buy/partner và build mới.
- [ ] Đã xác định dependency, risk và owner.
- [ ] Có phương án thử nghiệm nhỏ nhất để giảm uncertainty.
- [ ] Pilot team và scope đại diện cho target user.
- [ ] Có support model, telemetry, rollback và stop criteria.
- [ ] Success criteria được thống nhất trước pilot.
- [ ] Adoption được phân biệt với successful outcome.
- [ ] Có decision gate cho problem, pilot, rollout và post-launch.
- [ ] Có hypothesis owner và delivery owner.
- [ ] Có kế hoạch post-launch review và retire nếu giá trị không còn.

## 25. Bài tập áp dụng

Giả sử platform team nhận đề xuất bổ sung capability tự động tạo preview environment cho mỗi pull request. Viết problem statement cho developer và xác định bằng chứng cần thu thập từ CI telemetry, ticket, service catalog và phỏng vấn. Tạo một value hypothesis có target user, primary outcome, mechanism, thời hạn và điều kiện bác bỏ.

Tiếp theo, lập baseline và chọn ba metric outcome/secondary cùng ít nhất ba guardrail về reliability, security và cost. So sánh tối thiểu ba phương án: tăng capacity shared staging, cải thiện scheduling/reset automation và xây preview environment ephemeral. Ước lượng build/run/support cost, chọn pilot team và định nghĩa decision gate.

Cuối cùng, mô phỏng kết quả pilot trong đó lead time giảm nhưng cleanup failure và cost per preview tăng. Quyết định proceed, iterate, narrow scope hay stop; giải thích dựa trên success criteria đã đặt trước. Nêu dữ liệu cần theo dõi sau rollout để xác nhận giá trị vẫn duy trì.

## Kết luận

Đánh giá giả thuyết giá trị trước khi bổ sung capability giúp IDP đầu tư vào vấn đề thực sự quan trọng và tránh mở rộng bề mặt sản phẩm mà không cải thiện kết quả. Một giả thuyết tốt xác định rõ người dùng, công việc, bằng chứng, baseline, outcome, cơ chế tạo giá trị, chi phí vòng đời, rủi ro và điều kiện bác bỏ. Khi thử nghiệm được thiết kế nhỏ, có metric và guardrail, quyết định rollout dựa trên kết quả pilot và được review sau phát hành, platform team có thể tập trung capacity vào những capability tạo ra giá trị bền vững cho developer và tổ chức.
