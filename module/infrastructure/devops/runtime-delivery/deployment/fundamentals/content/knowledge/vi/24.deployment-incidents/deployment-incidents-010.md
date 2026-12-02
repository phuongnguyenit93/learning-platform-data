# Điều tra sau sự cố và chuyển phát hiện thành kiểm tra phòng ngừa

Khi dịch vụ đã phục hồi sau một lần triển khai lỗi, công việc chưa kết thúc. Nếu nhóm chỉ khôi phục phiên bản cũ hoặc phát hành bản sửa nóng mà không tìm hiểu vì sao sự cố xảy ra, cùng một kiểu lỗi có thể quay lại trong lần release tiếp theo. Điều tra sau sự cố giúp dựng lại diễn biến, xác định tác động, hiểu các điều kiện kỹ thuật và tổ chức đã góp phần tạo ra sự cố, rồi chuyển những phát hiện quan trọng thành thay đổi có thể kiểm chứng.

Một buổi review có giá trị không dừng ở việc ghi “developer quên kiểm tra” hoặc “cần cẩn thận hơn”. Nó cần chỉ ra cơ chế khiến lỗi vượt qua các lớp kiểm soát: contract test thiếu một consumer cũ, migration không có checkpoint, canary không phân tách theo phiên bản, quyền deploy quá rộng, hoặc alert không có owner. Mỗi phát hiện cần dẫn đến một hành động cụ thể như thêm test, policy gate, telemetry, runbook, guardrail hoặc cải thiện quy trình phê duyệt.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, bài học này tập trung vào điều tra sau sự cố triển khai và chuyển phát hiện thành kiểm tra phòng ngừa. Nội dung bao gồm bảo toàn bằng chứng, dựng timeline, phân tích nguyên nhân và yếu tố góp phần, review không đổ lỗi, xây dựng corrective action, tích hợp kiểm tra vào CI/CD và xác minh rằng biện pháp mới thực sự giảm nguy cơ tái diễn.

## 1. Mục tiêu của post-incident investigation

Post-incident investigation là quá trình xem xét một sự cố sau khi tác động đã được kiểm soát hoặc dịch vụ đã phục hồi. Mục tiêu là hiểu hệ thống đã vận hành như thế nào, vì sao các biện pháp hiện có không ngăn hoặc phát hiện sự cố sớm hơn, và cần thay đổi điều gì để giảm khả năng hoặc mức độ nghiêm trọng của sự cố tương tự.

Một cuộc điều tra tốt cần trả lời:

- Điều gì đã xảy ra và xảy ra trong khoảng thời gian nào?
- Người dùng, giao dịch, dữ liệu và dependency nào bị ảnh hưởng?
- Thay đổi nào liên quan đến sự cố?
- Hệ thống đã phát hiện và phản ứng ra sao?
- Điều kiện kỹ thuật, dữ liệu, quy trình hoặc tổ chức nào góp phần?
- Những biện pháp nào đã giúp giới hạn tác động?
- Kiểm soát nào còn thiếu hoặc không hoạt động như kỳ vọng?
- Hành động nào có thể ngăn sự cố tương tự hoặc phát hiện sớm hơn?
- Ai chịu trách nhiệm, thời hạn và bằng chứng hoàn thành là gì?

Mục tiêu không phải tìm một cá nhân để quy trách nhiệm. Mục tiêu là cải thiện hệ thống làm việc, công cụ, kiến trúc và quy trình để một sai sót đơn lẻ khó trở thành sự cố lớn.

### 1.1. Phân biệt phục hồi và học hỏi

| Hoạt động | Mục tiêu | Kết quả |
|---|---|---|
| Incident response | Giảm tác động và khôi phục dịch vụ | Service ổn định, người dùng được bảo vệ |
| Root-cause investigation | Hiểu cơ chế tạo ra sự cố | Timeline, causal analysis và contributing factors |
| Corrective action | Sửa điều kiện gây lỗi hoặc giảm khả năng tái diễn | Code, test, policy, telemetry hoặc runbook được cải thiện |
| Effectiveness review | Xác minh thay đổi có hiệu quả không | Bằng chứng và chỉ số sau khi áp dụng |

Khôi phục thành công không tự chứng minh nguyên nhân đã được giải quyết. Một rollback có thể đưa service về trạng thái tốt trong khi lỗ hổng trong pipeline vẫn còn nguyên.

### 1.2. Phạm vi điều tra

Không phải mọi incident đều cần một báo cáo dài. Phạm vi nên tương xứng với tác động, độ phức tạp và khả năng học hỏi:

- Sự cố nghiêm trọng, mất dữ liệu hoặc ảnh hưởng bảo mật cần điều tra sâu và review chính thức.
- Sự cố lặp lại cần tìm nguyên nhân chung xuyên qua nhiều release.
- Near miss (suýt gây sự cố) cũng đáng xem xét nếu một guardrail tình cờ ngăn được lỗi.
- Sự cố nhỏ, dễ hiểu có thể dùng review ngắn, miễn là ghi lại phát hiện và hành động cần thiết.

## 2. Bảo toàn bằng chứng trước khi thay đổi trạng thái

Sau khi rollback, restart hoặc deploy bản sửa, trạng thái ban đầu có thể biến mất. Log có thể bị rotate, Pod cũ bị xóa, metric label hết retention, queue được drain hoặc migration ledger bị cập nhật. Vì vậy, cần bảo toàn bằng chứng quan trọng trong khi vẫn ưu tiên phục hồi dịch vụ.

### 2.1. Những bằng chứng cần thu thập

- Incident ID, release ID, deployment ID và thời gian phát hiện.
- Artifact digest, source revision, build ID và config revision.
- Pipeline run, approval record, gate result và deployment event.
- Desired state và runtime-observed state trước/sau hành động.
- Metric theo version, environment, region và traffic cohort.
- Log, trace, request correlation ID và error sample đã được kiểm soát.
- Migration ledger, checkpoint, schema state và audit record.
- Feature flag, routing rule, traffic weight và autoscaling event.
- Dependency health, queue depth, retry và dead-letter statistics.
- Quyết định, người thực hiện, thời gian và kết quả xác minh.

Không cần sao chép toàn bộ dữ liệu production vào báo cáo. Chỉ giữ dữ liệu tối thiểu đủ để dựng lại diễn biến và bảo vệ quyền riêng tư.

### 2.2. Giữ nguyên danh tính artifact và cấu hình

Ghi lại digest thay vì chỉ ghi tag. Tag có thể bị thay đổi sau release; digest xác định nội dung artifact đã chạy. Tương tự, cần lưu config/manifest revision và feature flag state vì cùng một image có thể hành xử khác khi cấu hình thay đổi.

Nếu runtime đã thay đổi sau rollback, hãy lưu release record và event log trước khi dọn các resource còn lại. Khi cần, xuất metadata từ deployment controller hoặc registry theo quy trình có quyền phù hợp.

### 2.3. Timestamp và đồng bộ thời gian

Timeline chỉ đáng tin khi các hệ thống có thời gian có thể đối chiếu. Ghi rõ timezone, ưu tiên timestamp UTC trong bản tổng hợp, và lưu nguồn timestamp. Nếu clock skew giữa runner, cluster và database đáng kể, ghi nhận độ lệch thay vì giả định mọi event có thứ tự chính xác.

### 2.4. Bảo vệ dữ liệu nhạy cảm

- Redact token, password, private key và cookie.
- Không đưa payload chứa thông tin cá nhân vào tài liệu review nếu không cần.
- Giới hạn quyền truy cập log/trace và bản export.
- Áp dụng retention theo chính sách.
- Ghi nguồn và checksum của evidence quan trọng khi cần bảo đảm tính toàn vẹn.

## 3. Dựng timeline sự cố

Timeline là chuỗi sự kiện theo thời gian, từ thay đổi đầu tiên có liên quan đến lúc service được xác minh phục hồi. Nó giúp phân biệt correlation với causation và làm rõ điểm nào trong quy trình đã tạo cơ hội cho lỗi lan rộng.

### 3.1. Mốc thời gian nên có

1. Commit hoặc thay đổi cấu hình được tạo.
2. CI bắt đầu build và kết thúc build.
3. Test, scan và policy gate chạy.
4. Artifact được publish và digest được ghi nhận.
5. Approval và promotion bắt đầu.
6. Deployment bắt đầu ở từng environment/region.
7. Candidate bắt đầu nhận traffic.
8. Metric hoặc business signal đầu tiên thay đổi.
9. Alert được phát và người trực nhận alert.
10. Incident được mở, severity được xác định.
11. Rollout bị pause, traffic được chuyển hoặc feature flag được tắt.
12. Rollback/roll-forward bắt đầu và hoàn tất.
13. Runtime, SLI/SLO và business flow được xác minh.
14. Incident được hạ mức hoặc đóng.

### 3.2. Ví dụ timeline

| Thời điểm UTC | Sự kiện | Nguồn bằng chứng |
|---|---|---|
| 09:00 | Release 6.4.0 được approve | Release record |
| 09:04 | Canary nhận 5% traffic | Routing event |
| 09:07 | Error rate candidate tăng | Metrics |
| 09:09 | Alert được phát | Alert history |
| 09:12 | On-call acknowledge | Incident timeline |
| 09:15 | Rollout pause | Deployment controller |
| 09:19 | Traffic chuyển về stable | Routing event |
| 09:27 | Business smoke test đạt | Verification record |
| 09:35 | Service được xác nhận phục hồi | SLI và business metrics |

Các thời điểm trong bảng chỉ là ví dụ. Timeline thực tế cần phân biệt thời gian sự kiện xảy ra, thời gian hệ thống ghi nhận và thời gian người vận hành phát hiện.

### 3.3. Phân biệt thời điểm bắt đầu và thời điểm phát hiện

Sự cố có thể bắt đầu trước khi alert phát. Ví dụ, một nhóm request bị lỗi từ 09:04 nhưng alert chỉ phát lúc 09:09 vì cửa sổ đánh giá cần đủ mẫu. Cần ghi riêng:

- Time to impact: từ thay đổi đến lúc người dùng đầu tiên bị ảnh hưởng.
- Time to detect: từ lúc sự cố bắt đầu đến lúc hệ thống/nhóm phát hiện.
- Time to acknowledge: từ alert đến lúc có người nhận.
- Time to mitigate: từ phát hiện đến lúc tác động được giảm.
- Time to recover: từ phát hiện đến lúc service và nghiệp vụ trở lại ngưỡng.

Các khoảng thời gian này chỉ có ý nghĩa khi cách tính và điểm bắt đầu/kết thúc được định nghĩa nhất quán.

## 4. Xác định phạm vi và tác động

Điều tra cần xác định chính xác điều gì bị ảnh hưởng, tránh kết luận dựa trên metric tổng hoặc số lượng alert.

### 4.1. Tác động đến người dùng và nghiệp vụ

- Số người dùng/tenant bị ảnh hưởng.
- Số request hoặc giao dịch thất bại.
- Loại giao dịch bị ảnh hưởng và mức độ quan trọng.
- Thời gian người dùng không thể hoàn thành tác vụ.
- Có giao dịch trùng, thiếu, sai trạng thái hoặc bị xử lý muộn không?
- Có dữ liệu bị lộ hoặc quyền truy cập vượt phạm vi không?

### 4.2. Tác động đến dữ liệu

Kiểm tra:

- Số bản ghi được tạo, cập nhật, bỏ sót hoặc xử lý trùng.
- Migration đã commit đến batch/checkpoint nào.
- Có dữ liệu không thể đọc bởi phiên bản hiện tại không.
- Có message bị mất, retry hoặc chuyển dead-letter không.
- Có side effect bên ngoài như payment, email hoặc webhook không.
- Invariant nghiệp vụ trước và sau sự cố có được bảo toàn không.

Nếu dữ liệu có thể sai, cần Data Owner xác định cách đối soát và repair. Không dùng việc service đã trả HTTP 200 làm bằng chứng rằng dữ liệu nghiệp vụ đúng.

### 4.3. Phân tách theo version và cohort

So sánh metric theo:

- Version/artifact digest.
- Environment và region.
- Stable, canary, shadow hoặc control/treatment cohort.
- Route, client type và operation class.
- Dependency hoặc data partition liên quan.

Hiển thị denominator cùng tỷ lệ. Một nhóm có ít request có thể tạo tỷ lệ dao động lớn; cần ghi mức độ bất định và không suy diễn quá mức từ vài mẫu.

## 5. Phân tích nguyên nhân và yếu tố góp phần

Root cause không nên được xem là một câu duy nhất. Sự cố thường hình thành từ nhiều điều kiện kết hợp: thay đổi code, dữ liệu đặc thù, kiểm thử thiếu, quyền rộng, telemetry yếu và phản ứng chậm.

Nên phân biệt:

- **Triggering event:** sự kiện trực tiếp làm lỗi xuất hiện, ví dụ release mới bắt đầu nhận traffic.
- **Technical mechanism:** cơ chế kỹ thuật gây lỗi, ví dụ parser không xử lý enum mới.
- **Contributing factors:** điều kiện làm lỗi dễ xảy ra hoặc tăng tác động, ví dụ consumer cũ còn hoạt động, contract test thiếu enum case, canary không phân tách theo version.
- **Detection gap:** lý do kiểm soát hoặc cảnh báo không phát hiện lỗi sớm.
- **Recovery gap:** điều kiện khiến phục hồi chậm hoặc rủi ro hơn.

### 5.1. Dùng 5 Whys có giới hạn

5 Whys giúp đi từ triệu chứng đến các điều kiện sâu hơn bằng cách hỏi “vì sao?”. Tuy nhiên, không nên ép mọi sự cố vào đúng năm câu hỏi hoặc dừng ở câu trả lời mang tính cá nhân.

Ví dụ:

1. Vì sao request của mobile client thất bại? Provider trả enum value mới mà client cũ không xử lý.
2. Vì sao provider phát enum mới khi client cũ còn hoạt động? Release không kiểm tra compatibility với các client version đang active.
3. Vì sao compatibility không được kiểm tra? Pipeline chỉ chạy contract của consumer mới.
4. Vì sao pipeline thiếu consumer cũ? Contract registry không phản ánh client mobile còn được hỗ trợ.
5. Vì sao registry không cập nhật? Quy trình deprecation không có owner và adoption evidence.

Kết quả không phải “developer quên kiểm tra”. Các điều kiện hệ thống cần sửa gồm contract coverage, registry metadata và deprecation gate.

### 5.2. Fishbone/cause-and-effect

Có thể nhóm yếu tố góp phần theo các nhánh:

- **Code/artifact:** logic, dependency, build toolchain, image digest.
- **Data/schema:** migration, backfill, compatibility, dữ liệu biên.
- **Configuration:** feature flag, endpoint, secret, resource limit.
- **Deployment process:** rollout order, traffic split, approval, rollback readiness.
- **Observability:** labels, alert threshold, missing telemetry, dashboard.
- **People/process:** ownership, handoff, documentation, workload và thời gian.
- **External dependency:** API provider, network, DNS, identity service.

Phân loại này giúp nhóm không tập trung quá mức vào code trong khi nguyên nhân nằm ở cấu hình hoặc quy trình.

### 5.3. Causal graph

Với sự cố phức tạp, vẽ quan hệ nhân quả giúp thấy nhiều điều kiện cần cùng xuất hiện:

~~~mermaid
flowchart TD
    A["Provider phát enum value mới"] --> B["Client cũ không xử lý unknown value"]
    C["Client cũ vẫn còn active"] --> B
    D["Contract matrix thiếu client cũ"] --> E["Breaking change vượt qua CI"]
    E --> A
    B --> F["Request lỗi trên nhóm mobile"]
    G["Dashboard chỉ xem metric tổng"] --> H["Regression bị che khuất"]
    F --> H
    H --> I["Canary tiếp tục nhận traffic"]
    I --> J["Phạm vi ảnh hưởng tăng"]
~~~

Sơ đồ là giả thuyết làm việc. Mỗi mũi tên cần được hỗ trợ bởi evidence hoặc được đánh dấu là giả định chưa xác minh. Không nên trình bày một sơ đồ suy luận như sự thật đã được chứng minh.

### 5.4. Kiểm tra giả thuyết thay vì chọn nguyên nhân thuận tiện

Với mỗi giả thuyết, ghi:

- Bằng chứng ủng hộ.
- Bằng chứng phản bác.
- Dữ liệu còn thiếu.
- Cách kiểm tra tiếp theo.
- Mức độ tin cậy.

Ví dụ, nếu lỗi xuất hiện sau deploy, release có thể liên quan nhưng dependency outage đồng thời cũng có thể là nguyên nhân. Đối chiếu trace, version segmentation và timeline trước khi kết luận.

## 6. Review không đổ lỗi (blameless review)

Blameless review tập trung vào điều kiện mà người tham gia đã làm việc trong đó: thông tin họ có, công cụ họ sử dụng, quy trình được định nghĩa và áp lực thời gian. Nó không loại bỏ trách nhiệm hoặc tiêu chuẩn nghề nghiệp; nó tránh kết thúc điều tra bằng cách quy toàn bộ sự cố cho một cá nhân.

### 6.1. Câu hỏi hữu ích

- Người thực hiện biết gì tại thời điểm đó?
- Họ kỳ vọng hệ thống sẽ phản ứng như thế nào?
- Công cụ hoặc tài liệu đã cung cấp thông tin gì?
- Có áp lực deadline, thiếu người hoặc handoff không đầy đủ không?
- Quy trình hiện tại có khuyến khích hành động đó không?
- Guardrail nào có thể ngăn lỗi dù người thực hiện mắc sai sót?
- Vì sao tín hiệu cảnh báo không đủ rõ hoặc không đến đúng người?

### 6.2. Tránh ngôn ngữ kết tội

| Cách ghi chưa hữu ích | Cách ghi tập trung vào hệ thống |
|---|---|
| Developer bất cẩn | Pipeline không có test cho trường hợp dữ liệu này |
| Operator deploy sai | Runbook không nêu precondition và không có validation trước thao tác |
| On-call phản ứng chậm | Alert không có owner rõ và escalation path không được diễn tập |
| QA bỏ sót lỗi | Test environment không đại diện cho traffic và client version production |
| Team quên rollback | Artifact cũ và config revision không được lưu theo release |

Nếu có hành vi cố ý vi phạm chính sách hoặc bỏ qua kiểm soát đã biết, tổ chức vẫn xử lý theo quy trình phù hợp. Tuy nhiên, việc xem xét hành vi cá nhân không thay thế phân tích điều kiện kỹ thuật và tổ chức đã cho phép sự cố xảy ra.

### 6.3. Tạo môi trường để chia sẻ thông tin

- Thông báo rõ mục tiêu là học hỏi và cải thiện hệ thống.
- Mời những người trực tiếp tham gia cùng cung cấp góc nhìn.
- Không biến review thành buổi đánh giá hiệu suất cá nhân.
- Phân biệt sự thật, giả thuyết và ý kiến.
- Cho phép người tham gia sửa timeline nếu có bằng chứng mới.
- Chia sẻ kết quả và hành động với nhóm liên quan.

## 7. Từ phát hiện thành corrective action

Phát hiện chỉ tạo giá trị khi dẫn đến thay đổi có thể thực hiện và xác minh. Một action item tốt mô tả điều kiện cần thay đổi, kết quả mong đợi, owner, deadline và bằng chứng hoàn thành.

### 7.1. Các loại hành động

| Loại | Mục tiêu | Ví dụ |
|---|---|---|
| Corrective fix | Sửa lỗi đã gây incident | Sửa parser xử lý enum mới |
| Preventive control | Giảm khả năng lỗi tương tự lọt qua | Contract test với client version cũ |
| Detection improvement | Phát hiện sớm hơn | Alert error rate theo version/cohort |
| Containment improvement | Giảm phạm vi tác động | Canary auto-pause và giới hạn traffic |
| Recovery improvement | Phục hồi nhanh và an toàn | Runbook rollback có compatibility precheck |
| Process/ownership improvement | Làm rõ trách nhiệm và thời hạn | Gán owner cho deprecation review |
| Architecture improvement | Loại bỏ điểm yếu cấu trúc | Reader tolerant với unknown enum value |

Một incident có thể cần nhiều loại hành động. Sửa code không đủ nếu pipeline vẫn cho phép thay đổi tương tự lọt qua.

### 7.2. Viết action item có thể kiểm chứng

Một action item nên có:

- **Finding:** phát hiện được hỗ trợ bởi evidence.
- **Change:** thay đổi cụ thể sẽ thực hiện.
- **Expected effect:** rủi ro hoặc thời gian phục hồi nào sẽ giảm.
- **Owner:** một người hoặc vai trò chịu trách nhiệm.
- **Due date:** thời hạn hoàn thành.
- **Priority:** mức ưu tiên dựa trên risk và impact.
- **Verification:** test, policy, metric hoặc diễn tập chứng minh kết quả.
- **Status:** open, in_progress, blocked, done hoặc accepted_risk.

Ví dụ:

~~~yaml
finding: "Provider release can break supported mobile clients"
action: "Run provider verification against every active mobile contract"
expected_effect: "Block incompatible API changes before production promotion"
owner: "customer-api-owner"
due_date: "2026-12-16"
priority: "high"
verification:
  - "CI matrix includes supported mobile contract versions"
  - "A deliberately incompatible fixture is rejected"
status: "open"
~~~

Đây là ví dụ minh họa. Ngày, owner và trạng thái cần được thay bằng thông tin được giao trong hệ thống theo dõi công việc.

### 7.3. Ưu tiên theo rủi ro

Có thể ưu tiên action theo:

- Mức độ nghiêm trọng của hậu quả nếu lặp lại.
- Khả năng tái diễn.
- Phạm vi người dùng và service bị ảnh hưởng.
- Mức độ dễ triển khai biện pháp.
- Thời gian cần để giảm rủi ro.
- Phụ thuộc vào team hoặc thay đổi kiến trúc khác.

Hành động ngăn mất dữ liệu hoặc lỗi bảo mật thường được ưu tiên cao hơn cải thiện dashboard ít ảnh hưởng. Với action lớn cần nhiều tuần, có thể thêm mitigation ngắn hạn trong khi chờ giải pháp bền vững.

## 8. Chuyển phát hiện thành kiểm tra trong CI/CD

Một trong những cách hiệu quả nhất để ngăn sự cố tái diễn là đưa phát hiện vào đúng điểm kiểm soát của vòng đời triển khai. Kiểm tra nên chạy ở nơi có đủ thông tin và trước thời điểm thay đổi trở nên khó đảo ngược.

### 8.1. Source và build checks

Có thể bổ sung:

- Lint hoặc static analysis cho mẫu lỗi đã phát hiện.
- Dependency policy và version pinning.
- Secret scanning.
- Build reproducibility hoặc toolchain verification.
- SBOM và provenance requirement.
- Unit test cho input/edge case đã gây lỗi.

### 8.2. Contract và integration checks

- Contract matrix giữa consumer/provider version đang active.
- Schema compatibility cho event/message.
- Integration test với dependency có hành vi liên quan.
- Test error response, timeout và retry.
- Test backward/forward compatibility khi rolling deployment.
- Test idempotency và duplicate handling.

### 8.3. Pre-deployment checks

- Artifact digest và signature hợp lệ.
- Config schema và required setting.
- Secret reference đúng môi trường.
- Database migration precondition.
- Backup/snapshot readiness nếu thay đổi dữ liệu có rủi ro.
- Capacity, quota và dependency readiness.
- Approval gắn với artifact và target.
- Rollback compatibility và artifact availability.

### 8.4. Progressive delivery gates

- Canary traffic có giới hạn và có thể pause.
- Metric phân tách theo version, environment và cohort.
- Alert kiểm tra error ratio, latency và business outcome.
- Thiếu telemetry được xem là inconclusive.
- Gate có điều kiện pause/rollback rõ.
- Tăng traffic theo từng bước sau khi đủ mẫu.

### 8.5. Post-deployment verification

- Runtime digest khớp release record.
- Health/readiness và smoke test đạt.
- Business invariant và data reconciliation đạt.
- Queue backlog, retry và dependency ổn định.
- SLI/SLO không có regression đáng kể.
- Có thể truy vết log/trace theo release ID.

### 8.6. Kiểm tra đúng tầng

Không nên đặt mọi test vào một pipeline stage duy nhất. Ví dụ, schema compatibility nên được kiểm tra trước khi publish hoặc promote artifact; runtime identity chỉ có thể xác minh sau deploy; business transaction cần môi trường có dependency phù hợp.

Mỗi action item cần chỉ rõ check chạy ở đâu, khi nào, trên dữ liệu nào và ai nhận kết quả khi fail.

## 9. Thiết kế test phòng ngừa từ incident

Test phòng ngừa nên tái hiện điều kiện gây incident, không chỉ kiểm tra implementation mới theo cách quá hẹp.

### 9.1. Regression test

Tạo test tái hiện lỗi trước khi sửa, xác nhận test fail với behavior cũ và pass sau khi sửa. Test cần đủ nhỏ để chạy ổn định trong CI, đồng thời giữ đúng điều kiện biên đã gây sự cố.

### 9.2. Negative test và failure injection

Nếu incident xuất hiện khi dependency timeout, token hết hạn, dữ liệu không hợp lệ hoặc queue redelivery, hãy kiểm tra các tình huống đó có được xử lý an toàn:

- Dependency timeout và retry exhaustion.
- Invalid/missing field hoặc unknown enum.
- Duplicate message và out-of-order event.
- Expired/revoked credential.
- Partial migration và worker restart.
- Insufficient capacity hoặc readiness failure.
- Telemetry missing hoặc stale.

Failure injection cần thực hiện trong môi trường kiểm soát với phạm vi và điều kiện dừng rõ ràng. Không cố tình gây lỗi trên production nếu chưa có chương trình game day được phê duyệt.

### 9.3. Test cho guardrail

Không chỉ test tính năng đúng; cần test rằng policy thực sự chặn trường hợp nguy hiểm.

Ví dụ:

- Cố tình tạo contract breaking change và xác nhận CI fail.
- Dùng image không có signature và xác nhận promotion bị từ chối.
- Tham chiếu secret sai environment và xác nhận preflight fail.
- Tạo manifest dùng privileged container và xác nhận admission policy chặn.
- Làm canary vượt error threshold và xác nhận rollout pause.

Một guardrail chỉ được xem là có hiệu lực khi có test chứng minh cả trường hợp hợp lệ được chấp nhận và trường hợp không hợp lệ bị chặn.

### 9.4. Tránh test mong manh

Test phụ thuộc timestamp, thứ tự ngẫu nhiên hoặc dữ liệu dùng chung có thể fail không ổn định và khiến nhóm bỏ qua gate. Dùng fixture cô lập, clock control, deterministic input và cleanup. Khi một test flaky, cần xử lý nguyên nhân thay vì vô hiệu hóa vô thời hạn.

## 10. Chuyển phát hiện thành telemetry và alert

Một số incident không thể ngăn hoàn toàn bằng test. Detection improvement giúp phát hiện sớm và giảm thời gian tác động.

### 10.1. Chọn tín hiệu gắn với failure mode

| Failure mode | Telemetry hoặc alert cần xem xét |
|---|---|
| Candidate có error cao hơn stable | Error ratio theo version/cohort và denominator |
| Một region bị timeout | Latency/error theo region và dependency |
| Backfill bị kẹt | Checkpoint age, batch throughput và failed record count |
| Message schema không tương thích | Consumer error, retry và dead-letter theo schema version |
| Config drift | Config revision và actual state comparison |
| Runtime chạy sai image | Runtime digest mismatch |
| Credential bị lạm dụng | Secret access anomaly và identity audit |
| Rollback chậm | Time-to-mitigation và rollback step duration |

### 10.2. Alert phải có owner và action

Mỗi alert quan trọng nên chỉ rõ:

- Tín hiệu và ngưỡng.
- Severity hoặc mức ưu tiên.
- Service/team owner.
- Runbook liên quan.
- Hành động ban đầu.
- Escalation path.
- Điều kiện đóng alert.

Alert không có owner hoặc không có hành động rõ thường tạo noise hơn là giúp giảm rủi ro.

### 10.3. Kiểm tra alert bằng diễn tập

Tạo tín hiệu thử nghiệm hoặc game day để xác nhận alert phát đúng, đến đúng người và có đủ thông tin. Đo thời gian acknowledge và mitigation. Không chỉ kiểm tra rule tồn tại trong cấu hình.

## 11. Corrective action tracking và quản lý rủi ro tồn đọng

Sau review, action item cần được theo dõi như công việc kỹ thuật thực tế. Nếu chỉ ghi trong tài liệu rồi không có owner, nó dễ bị quên khi incident đã qua.

### 11.1. Trạng thái action

- **Open:** đã ghi nhận, chưa bắt đầu.
- **In progress:** có người thực hiện.
- **Blocked:** đang chờ dependency hoặc quyết định.
- **Done:** đã triển khai và có evidence xác minh.
- **Accepted risk:** tổ chức chấp nhận rủi ro còn lại với owner và thời hạn review.

Không nên đánh dấu Done chỉ vì code đã merge. Cần kiểm tra policy/test/alert đã được kích hoạt trong pipeline hoặc production như dự kiến.

### 11.2. Không để action item không có owner

Mỗi action cần một owner duy nhất chịu trách nhiệm điều phối, dù nhiều team cùng tham gia. Nếu action liên quan nhiều hệ thống, có thể chia thành các phần nhỏ với owner và deadline riêng.

### 11.3. Escalate action quá hạn

Action có mức ưu tiên cao mà trễ hạn cần được đưa lên service owner hoặc engineering leadership. Có thể:

- Giảm rollout scope cho đến khi kiểm soát được hoàn thành.
- Thêm mitigation tạm thời.
- Ghi accepted risk với người phê duyệt và thời hạn.
- Chuyển nguồn lực để hoàn tất biện pháp.

Không nên để risk acceptance trở thành cách đóng action vô thời hạn.

## 12. Xác minh biện pháp phòng ngừa có hiệu quả

Một corrective action chỉ có giá trị khi nó thay đổi kết quả thực tế. Sau khi triển khai, cần kiểm tra guardrail đã hoạt động và đo xem rủi ro hoặc thời gian tác động có giảm không.

### 12.1. Verification criteria

Ví dụ cho action “thêm contract matrix”:

- CI truy vấn đủ các consumer version còn active.
- Candidate provider được verify với mọi contract bắt buộc.
- Fixture breaking change bị chặn.
- Verification result gắn với artifact digest.
- Promotion gate không thể bị bỏ qua ngoài exemption có audit.

Ví dụ cho action “cải thiện canary alert”:

- Metric được phân tách theo version và cohort.
- Alert phát khi candidate vượt ngưỡng trong test/game day.
- Alert hiển thị denominator và release ID.
- Đúng on-call nhận được alert.
- Runbook hướng dẫn pause hoặc rollback.

### 12.2. Kiểm tra sau một số release

Theo dõi vài lần release tiếp theo để xác minh:

- Guardrail chạy trong mọi pipeline cần thiết.
- Không có bypass không được phê duyệt.
- Test mới bắt được regression tương tự nếu được đưa vào fixture.
- Alert phát hiện đúng tình huống và không tạo quá nhiều false positive.
- Thời gian phát hiện/mitigation có cải thiện.
- Sự cố tương tự có giảm về số lần hoặc phạm vi tác động không.

Không thể kết luận biện pháp thất bại chỉ vì incident chưa lặp lại trong một khoảng ngắn; cũng không thể kết luận thành công chỉ vì chưa thấy incident. Cần kiểm tra cơ chế và bằng chứng thực thi.

### 12.3. Reopen action khi verification fail

Nếu test không chạy, policy không được enforce hoặc alert không đến đúng owner, action chưa hoàn tất. Mở lại action, ghi lý do và điều chỉnh giải pháp. Không hạ mức ưu tiên chỉ vì đã có một pull request.

## 13. Ví dụ: điều tra incident do API contract

Một release của customer-api thêm enum value **pending_review**. Một số mobile client cũ không xử lý unknown enum nên crash khi hiển thị trạng thái khách hàng. Canary ban đầu chỉ nhận traffic web, do đó các metric tổng không thể hiện lỗi. Sau khi mở rộng traffic, tỷ lệ crash mobile tăng.

### 13.1. Phát hiện

- Provider version mới bắt đầu phát enum value.
- Mobile client cũ vẫn nằm trong support window.
- Contract test chỉ chạy với phiên bản mobile mới.
- Dashboard không phân tách theo client type và provider version.
- Alert crash rate mobile đến muộn hơn alert API tổng.

### 13.2. Phân tích

Triggering event là provider phát enum mới. Cơ chế kỹ thuật là client cũ không xử lý unknown value. Các yếu tố góp phần:

- Contract registry thiếu một số mobile version còn active.
- Provider verification không bao phủ contract cũ.
- Rollout cohort ban đầu không đại diện cho mobile traffic.
- Dashboard tổng hợp che khuất nhóm client bị ảnh hưởng.
- Decommission policy không yêu cầu evidence về adoption.

### 13.3. Corrective actions

| Phát hiện | Hành động | Kiểm tra xác minh |
|---|---|---|
| Client cũ không xử lý enum mới | Cập nhật client parser để unknown value có fallback an toàn | Regression test với enum chưa biết |
| Contract registry thiếu version | Đồng bộ danh sách client còn được hỗ trợ | CI fail nếu active consumer chưa có contract |
| Provider test thiếu consumer cũ | Thêm provider verification matrix | Fixture breaking change bị chặn |
| Canary không có mobile cohort | Phân tầng traffic theo client type | Dashboard hiển thị volume/error theo cohort |
| Alert đến muộn | Thêm crash/error alert theo client version | Game day xác nhận alert và routing |
| Deprecation thiếu owner | Gán owner và support end date | Promotion gate kiểm tra consumer retirement evidence |

### 13.4. Xác minh sau thay đổi

Trong các release tiếp theo, nhóm kiểm tra provider candidate với mọi mobile contract còn active, thử fixture enum không nhận diện, quan sát crash rate theo client version và xác nhận alert đến đúng on-call. Chỉ khi các kiểm tra hoạt động và support policy được cập nhật mới xem action tương ứng là hoàn tất.

## 14. Những lỗi thường gặp trong post-incident review

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ ghi một root cause đơn giản | Bỏ qua các yếu tố góp phần | Dùng causal chain và evidence |
| Đổ lỗi cho cá nhân | Không cải thiện guardrail và quy trình | Review blameless, tập trung điều kiện làm việc |
| Timeline dựa vào trí nhớ | Sai thứ tự hoặc thiếu mốc quan trọng | Dựng timeline từ log, pipeline và deployment event |
| Không lưu artifact/config identity | Không biết chính xác điều gì đã chạy | Ghi digest và config revision |
| Chỉ xem metric tổng | Bỏ sót cohort hoặc region bị ảnh hưởng | Phân tách theo version, route và traffic cohort |
| Action item viết chung chung | Không thể giao việc hoặc xác minh | Mô tả change, owner, deadline và evidence |
| Chỉ thêm tài liệu hướng dẫn | Không ngăn lỗi tự động | Chuyển phát hiện thành test/policy/alert |
| Đánh dấu done khi merge code | Guardrail có thể chưa được kích hoạt | Xác minh pipeline/runtime thực tế |
| Không theo dõi action quá hạn | Risk tồn tại không ai xử lý | Escalation và accepted-risk review |
| Không diễn tập alert/runbook | Không biết phản ứng có hoạt động | Game day và đo thời gian |
| Chỉ kiểm tra test pass | Không biết test có bắt được lỗi cần ngăn | Negative fixture và mutation/guardrail test |
| Đóng review mà không chia sẻ | Bài học không lan sang team liên quan | Publish findings và cập nhật tiêu chuẩn dùng chung |

## 15. Checklist điều tra và phòng ngừa

### Điều tra

- [ ] Có incident ID, release ID và service owner.
- [ ] Evidence quan trọng được bảo toàn trước khi resource bị xóa.
- [ ] Artifact digest, config revision và runtime identity được ghi nhận.
- [ ] Timeline phân biệt thời điểm xảy ra, phát hiện và mitigation.
- [ ] Tác động đến user, business, data và dependency được định lượng.
- [ ] Metric được phân tách theo version, environment và cohort.
- [ ] Trigger, technical mechanism, contributing factors và detection gap được phân biệt.
- [ ] Giả thuyết có evidence ủng hộ/phản bác và mức độ tin cậy.
- [ ] Review tập trung vào hệ thống và điều kiện làm việc.

### Corrective action

- [ ] Mỗi finding quan trọng có action cụ thể.
- [ ] Action có owner, priority, due date và expected effect.
- [ ] Có test/policy/telemetry/runbook tương ứng với failure mode.
- [ ] Có negative test để xác nhận guardrail chặn trường hợp lỗi.
- [ ] Check được đặt đúng stage trong CI/CD.
- [ ] Action liên team được chia thành đầu việc có owner riêng.
- [ ] Risk còn tồn tại có người chấp nhận và ngày review.

### Xác minh

- [ ] Action được đánh dấu Done sau khi có evidence.
- [ ] Pipeline thực sự chạy test/gate mới.
- [ ] Guardrail được thử với trường hợp hợp lệ và không hợp lệ.
- [ ] Alert được diễn tập và đến đúng owner.
- [ ] Runtime/production telemetry có thể quan sát dimensions cần thiết.
- [ ] Các release tiếp theo được theo dõi để đánh giá hiệu quả.
- [ ] Findings được chia sẻ với team có cùng pattern rủi ro.

## 16. Đo lường hiệu quả học hỏi sau sự cố

Một số chỉ số giúp đánh giá chất lượng vòng lặp học hỏi:

- **Time to publish review:** thời gian từ phục hồi đến khi review được hoàn tất và chia sẻ.
- **Finding-to-action conversion:** tỷ lệ phát hiện có corrective action cụ thể.
- **Action ownership coverage:** tỷ lệ action có owner và deadline.
- **Action closure with evidence:** tỷ lệ action được đóng sau khi verification đạt.
- **Overdue high-risk actions:** số action rủi ro cao quá hạn.
- **Preventive test coverage:** tỷ lệ failure mode quan trọng có regression/negative test.
- **Guardrail effectiveness:** tỷ lệ test fixture nguy hiểm bị policy chặn đúng.
- **Detection time improvement:** thay đổi time-to-detect qua các release.
- **Mitigation time improvement:** thay đổi time-to-mitigate qua các incident tương tự.
- **Repeat incident rate:** tần suất sự cố cùng cơ chế tái diễn.

Không nên đặt mục tiêu bằng cách giảm số incident được báo cáo hoặc đóng action thật nhanh. Điều đó có thể khuyến khích che giấu sự cố và đánh dấu hoàn tất khi chưa có bằng chứng. Cần xem đồng thời chất lượng findings, mức độ thực thi corrective action và tác động vận hành qua thời gian.

## 17. Kết luận

Điều tra sau sự cố triển khai cần dựa trên bằng chứng, timeline và phạm vi ảnh hưởng thực tế. Phân tích nên tách triggering event, technical mechanism, contributing factors, detection gap và recovery gap; review blameless giúp nhóm hiểu điều kiện khiến lỗi vượt qua kiểm soát mà không dừng ở việc quy trách nhiệm cá nhân.

Mỗi phát hiện quan trọng cần được chuyển thành corrective action có owner, deadline, expected effect và verification criteria. Tùy failure mode, biện pháp có thể là regression test, contract matrix, schema gate, policy check, telemetry theo version/cohort, alert, runbook hoặc thay đổi kiến trúc. Chỉ đóng action khi có bằng chứng rằng kiểm tra mới thực sự chạy và chặn hoặc phát hiện tình huống mục tiêu. Theo dõi qua các release tiếp theo giúp xác nhận vòng lặp học hỏi đã cải thiện độ an toàn và khả năng phục hồi của quá trình triển khai.
