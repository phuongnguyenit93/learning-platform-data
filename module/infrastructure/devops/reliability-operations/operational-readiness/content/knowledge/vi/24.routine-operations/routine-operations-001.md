# Lập lịch bảo trì và phân công người sở hữu từng tác vụ

Dịch vụ production cần những hoạt động bảo trì lặp lại như kiểm tra backup, rà soát certificate, cập nhật hệ điều hành, vá lỗ hổng, kiểm tra dung lượng, xác minh alert, diễn tập restore và dọn dẹp tài nguyên. Nếu các hoạt động này chỉ tồn tại trong trí nhớ của một vài thành viên, chúng dễ bị bỏ lỡ, thực hiện trùng hoặc diễn ra vào thời điểm gây ảnh hưởng lớn. Một lịch bảo trì không có người chịu trách nhiệm rõ ràng cũng không bảo đảm tác vụ được hoàn thành và kết quả được kiểm chứng.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đánh giá mức sẵn sàng vận hành bao gồm quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. Lập lịch bảo trì và phân công người sở hữu từng tác vụ giúp duy trì các kiểm soát cần thiết, phối hợp thay đổi có rủi ro và bảo đảm luôn có người chịu trách nhiệm theo dõi tới khi kết quả được xác nhận.

Bài học này hướng dẫn cách lập danh mục tác vụ, phân loại theo chu kỳ và mức rủi ro, xây dựng lịch bảo trì, chọn maintenance window, xác định owner/executor/reviewer/approver, xử lý phụ thuộc và xung đột lịch, chuẩn bị thông báo, thực hiện và xác minh công việc, xử lý tác vụ quá hạn và cung cấp bằng chứng cho Operational Readiness Review (ORR).

## 1. Phân biệt vận hành thường nhật và bảo trì có kế hoạch

Vận hành thường nhật bao gồm các hoạt động duy trì trạng thái ổn định của dịch vụ. Một số hoạt động diễn ra liên tục hoặc theo lịch cố định; một số khác cần change window, phê duyệt hoặc phối hợp với người dùng.

### Routine operation

Routine operation là tác vụ lặp lại theo quy trình đã được chuẩn hóa, có thể thực hiện thường xuyên và có rủi ro được hiểu rõ. Ví dụ:

- Kiểm tra health dashboard và alert backlog.
- Xem dung lượng disk, database, queue và storage.
- Kiểm tra kết quả backup gần nhất.
- Xác minh certificate sắp hết hạn.
- Rà soát ticket vận hành và incident follow-up.
- Kiểm tra trạng thái replication và consumer lag.
- Đối chiếu tài nguyên với inventory hoặc quota.
- Kiểm tra alert routing và lịch trực.

Tác vụ routine vẫn cần owner, tần suất, tiêu chí hoàn tất và bằng chứng. “Làm hàng ngày” không phải là một định nghĩa đủ để giao việc.

### Planned maintenance

Planned maintenance là hoạt động được lên lịch trước vì có thể cần thay đổi hệ thống, tạo gián đoạn, tiêu thụ capacity hoặc cần phối hợp nhiều nhóm. Ví dụ:

- Nâng cấp OS, runtime, database engine hoặc cluster.
- Vá bảo mật và thay đổi kernel.
- Rotate certificate, key hoặc secret.
- Nâng cấp broker, proxy, service mesh hoặc agent.
- Bảo trì storage, network và load balancer.
- Diễn tập failover, restore hoặc disaster recovery.
- Reindex, partition maintenance hoặc schema migration.
- Thay đổi firewall, DNS, routing và policy.

Planned maintenance thường cần change record, đánh giá rủi ro, cửa sổ thực hiện, thông báo, kế hoạch rollback hoặc recovery và xác minh sau thay đổi.

### Phân biệt task, change và maintenance window

- **Task:** một đơn vị công việc có owner, thời hạn, trạng thái và tiêu chí hoàn tất.
- **Change:** một thay đổi có kiểm soát tới hệ thống, cấu hình, dữ liệu hoặc quy trình.
- **Maintenance window:** khoảng thời gian được phê duyệt để thực hiện hoạt động có khả năng ảnh hưởng dịch vụ.
- **Maintenance event:** một lần thực hiện cụ thể, có lịch, người tham gia và kết quả.

Một maintenance event có thể gồm nhiều task và change. Ngược lại, một task kiểm tra backup định kỳ có thể không cần maintenance window nếu không tạo thay đổi production.

## 2. Lập danh mục tác vụ bảo trì

Lịch chỉ đáng tin cậy khi tổ chức biết cần thực hiện những công việc nào. Hãy bắt đầu từ service inventory, architecture, risk register, incident history, security requirements và nhà cung cấp.

### Nguồn tạo tác vụ

- Service owner và operational runbook.
- Vendor maintenance/deprecation notice.
- Security vulnerability và patch policy.
- Backup/restore và disaster recovery requirement.
- SLI/SLO, capacity forecast và trend.
- Incident, postmortem và corrective action.
- Certificate, key và secret inventory.
- Cloud/platform lifecycle và end-of-support date.
- Compliance, audit và policy nội bộ.
- License, contract, quota và support entitlement.
- Kết quả health check, drift detection và configuration review.

Không chỉ lấy danh sách từ lịch cũ. Lịch cũ có thể đã bỏ sót dependency mới hoặc vẫn chứa tác vụ không còn cần thiết.

### Nhóm tác vụ thường gặp

| Nhóm | Ví dụ | Bằng chứng đầu ra |
|---|---|---|
| Availability/health | Kiểm tra service health, alert và dependency | Checklist, dashboard snapshot/reference |
| Backup/recovery | Kiểm tra backup, restore sample, DR exercise | Backup report, restore evidence |
| Security | Patch, vulnerability review, key/certificate rotation | Scan result, change record, audit event |
| Capacity/performance | Review utilization, quota, queue và headroom | Capacity report, forecast, action |
| Data/platform | Index maintenance, partition, replication check | Job result, consistency check |
| Network/connectivity | Review DNS, firewall, route và certificate chain | Configuration diff, probe result |
| Release/lifecycle | Nâng cấp runtime, OS, database và agent | Version inventory, rollout evidence |
| Access/governance | Review quyền, account, service identity | Access review, approval record |
| Observability | Test alert, dashboard, log/trace pipeline | Alert exercise, telemetry check |
| Documentation | Review runbook, contact và owner | Verification record, document version |

### Trường thông tin của maintenance task

Mỗi tác vụ nên có:

- Task ID ổn định và tiêu đề hành động.
- Service, component, environment và region áp dụng.
- Loại tác vụ và risk tier.
- Tần suất hoặc trigger.
- Owner accountable và executor.
- Reviewer/approver nếu cần.
- Prerequisite và dependency.
- Estimated duration và maintenance window nếu có.
- Runbook và change reference.
- Acceptance criteria và evidence required.
- Last completed, next due và trạng thái.
- Phương án xử lý khi thất bại hoặc quá hạn.

### Không tạo lịch chỉ từ tên tác vụ

Tên “kiểm tra backup” chưa đủ. Cần mô tả kiểm tra backup nào, phạm vi dữ liệu, cách xác minh tính toàn vẹn, tiêu chí thành công, người chịu trách nhiệm và nơi lưu evidence. Nếu task chỉ kiểm tra rằng job đã chạy mà không xác minh khả năng restore, không nên diễn giải kết quả là đã chứng minh phục hồi được.

## 3. Phân loại tần suất và trigger

Tần suất cần dựa trên rủi ro, tốc độ thay đổi và thời gian có thể phát hiện vấn đề. Một số tác vụ theo lịch cố định; một số cần kích hoạt bởi sự kiện.

### Các loại lịch

- Hourly/daily: kiểm tra thường xuyên hoặc tác vụ vận hành tự động.
- Weekly: rà soát queue, ticket, capacity trend hoặc operational hygiene.
- Monthly: review quyền, chi phí, quota, certificate horizon hoặc patch status.
- Quarterly: restore/DR exercise, access recertification hoặc runbook rehearsal.
- Semiannual/annual: review chiến lược, lifecycle, continuity và vendor dependency.
- Event-driven: sau release, migration, incident, policy change hoặc vendor notice.
- Threshold-driven: khi disk, quota, certificate expiry hoặc backlog vượt ngưỡng.

Các chu kỳ trên chỉ là nhóm ví dụ. Tần suất chính thức phải theo risk assessment, policy, vendor requirement và bằng chứng vận hành.

### Trigger-based maintenance

Không chờ đến ngày lịch nếu có trigger quan trọng:

- Certificate còn dưới thời gian cảnh báo.
- Security patch đạt mức ưu tiên cần xử lý ngay.
- Database/storage sắp chạm capacity.
- Backup job thất bại hoặc restore test không đạt.
- Vendor thông báo end-of-life hoặc breaking change.
- Incident phát hiện một control gap.
- SLI/SLO hoặc error budget cho thấy xu hướng suy giảm.
- Workload/traffic thay đổi vượt giả định thiết kế.

### Tránh lịch quá dày hoặc quá thưa

Lịch quá dày làm tăng toil, tạo thay đổi không cần thiết và tiêu thụ capacity. Lịch quá thưa làm tăng thời gian tồn tại của lỗ hổng hoặc nguy cơ không phát hiện drift. Với mỗi task, ghi lý do chọn tần suất và xem xét lại khi risk hoặc workload thay đổi.

### Recurrence và ngày đến hạn

Định nghĩa rõ:

- Mốc tính chu kỳ: ngày hoàn thành gần nhất hay ngày cố định trong lịch.
- Cách xử lý khi due date rơi vào ngày nghỉ.
- Có cho phép thực hiện sớm và giữ nguyên lịch gốc không.
- Cách xử lý khi tác vụ bị hoãn.
- Tác vụ có cần hoàn thành trong một cửa sổ thời gian hay chỉ trước hạn.
- Trigger nào có thể tạo một lần chạy ngoài lịch.

Không âm thầm đẩy due date khi task quá hạn. Ghi ngày dự kiến ban đầu, lý do thay đổi, người phê duyệt và rủi ro trong thời gian trì hoãn.

## 4. Chọn maintenance window phù hợp

Maintenance window là khoảng thời gian được chọn để giảm tác động tới người dùng và bảo đảm có đủ người, công cụ và điều kiện phục hồi.

### Tiêu chí lựa chọn

- Traffic pattern và giờ cao điểm/thấp điểm.
- Business calendar, chu kỳ chốt sổ và thời hạn nghiệp vụ.
- SLI/SLO và error budget hiện tại.
- Trạng thái các dependency và vendor maintenance.
- Khả năng sẵn sàng của primary, backup và specialist.
- Thời gian thực hiện, validation và rollback.
- RTO/RPO và thời gian khôi phục tối đa.
- Quy định thông báo khách hàng và hợp đồng.
- Múi giờ của người dùng và các nhóm hỗ trợ.

Không mặc định “ngoài giờ hành chính” luôn ít rủi ro. Batch job, đối soát hoặc traffic từ khu vực khác có thể đạt đỉnh vào thời điểm đó.

### Window có buffer

Một window cần bao gồm:

- Pre-check và xác nhận điều kiện bắt đầu.
- Thời gian thực hiện.
- Thời gian validation.
- Buffer cho retry, rollback hoặc recovery.
- Thời gian quan sát sau thay đổi.
- Thời điểm kết thúc và cập nhật stakeholder.

Không lên lịch sát thời điểm hết window nếu chưa tính thời gian rollback. Nếu tác vụ vượt thời gian cho phép, cần có quyết định tiếp tục, dừng hoặc khôi phục theo tiêu chí đã phê duyệt.

### Timezone và daylight saving

Lịch dùng cho nhiều khu vực cần lưu timezone rõ ràng, ưu tiên lưu timestamp chuẩn UTC và hiển thị theo timezone của nhóm/người nhận. Với khu vực có daylight saving, kiểm tra giờ bị nhảy hoặc lặp khi chuyển mùa.

Không ghi đơn thuần “02:00 sáng Chủ nhật” mà thiếu timezone, ngày và region. Với lịch recurring, ghi timezone gốc để tránh lịch tự dịch ngoài ý muốn.

### Blackout window và freeze

Một số khoảng thời gian không cho phép thay đổi vì nhu cầu nghiệp vụ, peak season, audit hoặc sự kiện quan trọng. Ghi:

- Phạm vi freeze: toàn bộ production hay một service/region.
- Loại change bị cấm và ngoại lệ được phép.
- Người có thẩm quyền phê duyệt ngoại lệ.
- Thời điểm bắt đầu/kết thúc.
- Quy trình emergency change.

Freeze không có nghĩa dừng mọi hoạt động bảo mật hoặc phục hồi bắt buộc. Cần xác định cách xử lý vulnerability critical và incident trong thời gian freeze.

## 5. Phân công người sở hữu từng tác vụ

Một task có thể có nhiều người tham gia nhưng phải có một owner chịu trách nhiệm cuối cùng về kết quả. Owner cần theo dõi từ lúc task được lên lịch tới khi evidence được chấp nhận.

### Các vai trò

- **Accountable owner:** chịu trách nhiệm task được thực hiện đúng hạn, đúng phạm vi và đạt tiêu chí.
- **Executor/operator:** thực hiện các bước theo runbook và ghi kết quả.
- **Reviewer/verifier:** kiểm tra kết quả, evidence và trạng thái hệ thống sau tác vụ.
- **Approver:** phê duyệt change/window hoặc rủi ro theo policy.
- **Service owner:** chịu trách nhiệm tổng thể về dịch vụ và ưu tiên.
- **Dependency/vendor owner:** phối hợp khi task liên quan hệ thống phụ thuộc.
- **Scheduler/coordinator:** quản lý lịch, xung đột và thông báo.

Với task đơn giản, owner và executor có thể là cùng một người. Với thao tác rủi ro cao, nên tách người thực hiện và người xác minh hoặc phê duyệt để có kiểm soát độc lập.

### RACI tham khảo

| Hoạt động | Accountable owner | Executor | Reviewer | Approver |
|---|---|---|---|---|
| Kiểm tra backup định kỳ | Backup/service owner | Operations | Data/platform reviewer | Theo policy |
| Patch production | Service owner | Platform/operations | Technical reviewer | Change authority |
| Rotate certificate | Service/security owner | Platform operator | Application owner | Theo risk tier |
| Restore exercise | Service owner | Recovery team | Data owner | Exercise/change approver |
| Review quyền | System owner | Access administrator | Security reviewer | Access authority |
| Kiểm tra alert | Service owner | On-call/SRE | Monitoring owner | Thường không cần nếu không đổi rule |

RACI phải chỉ rõ một vai trò accountable cho mỗi task. Không để cột Responsible hoặc Accountable có quá nhiều nhóm mà không rõ ai đưa công việc tới đích.

### Owner phải có khả năng hoàn thành trách nhiệm

Trước khi giao task, kiểm tra owner:

- Có chuyên môn và quyền phù hợp không?
- Có thời gian trong lịch làm việc không?
- Có backup khi vắng mặt không?
- Có biết runbook và tiêu chí thành công không?
- Có thể gọi specialist hoặc vendor không?
- Có quyền dừng hoặc escalation khi điều kiện không an toàn không?

Không giao task production cho người chỉ có tên trong danh sách nhưng chưa được đào tạo hoặc chưa có quyền cần thiết.

## 6. Phân công backup và kiểm soát phụ thuộc cá nhân

Task critical không nên phụ thuộc vào một cá nhân duy nhất. Backup cần có đủ kiến thức, quyền và bằng chứng đã thực hành.

### Backup owner

Backup owner tiếp quản khi owner chính vắng mặt, nghỉ phép hoặc không thể thực hiện. Cần xác định:

- Người/nhóm thay thế.
- Phạm vi có thể tự quyết.
- Cách nhận task và evidence.
- Người escalation nếu backup cũng không sẵn sàng.
- Quyền truy cập tạm thời và cách thu hồi.

### Skill coverage

Ma trận kỹ năng có thể ghi:

| Task | Owner chính | Backup đã thực hành | Backup đang đào tạo |
|---|---|---|---|
| Database patch | DBA owner | Platform DBA | Operations engineer |
| Certificate rotation | Security/platform | SRE backup | Application engineer |
| Restore validation | Data owner | Recovery specialist | Service operator |
| Network change | Network owner | Network on-call | Platform engineer |

Chỉ đánh dấu backup “ready” khi có bằng chứng đào tạo hoặc thực hành gần đây phù hợp với mức rủi ro. Việc đã đọc tài liệu không tự động chứng minh có thể thực hiện độc lập.

### Không chia sẻ credential để thay thế người

Nếu backup thiếu quyền, dùng quy trình cấp quyền có kiểm soát, MFA, approval, thời hạn và audit. Không chia sẻ tài khoản cá nhân hoặc token của owner để hoàn thành lịch.

## 7. Xác định prerequisite, dependency và điều kiện dừng

Một task bảo trì có thể phụ thuộc vào nhiều điều kiện. Lập lịch mà không kiểm tra prerequisite dễ khiến người thực hiện bắt đầu trong trạng thái không an toàn.

### Prerequisite

- Change được phê duyệt.
- Backup/snapshot hoặc recovery point hợp lệ nếu cần.
- Version và artifact đã được xác nhận.
- Quyền và công cụ truy cập hoạt động.
- Runbook đúng phiên bản.
- Monitoring và alert hoạt động.
- Owner, executor, reviewer và escalation sẵn sàng.
- Vendor hoặc dependency đã xác nhận window nếu cần.
- Có đủ capacity và headroom.
- Stakeholder đã được thông báo.

### Dependency giữa các task

Ví dụ, trước khi nâng database engine có thể cần:

1. Xác nhận backup và restore point.
2. Kiểm tra application compatibility.
3. Hoàn tất schema migration prerequisite.
4. Kiểm tra replica lag và failover readiness.
5. Thực hiện maintenance.
6. Chạy integrity và application validation.

Không xếp task phụ thuộc vào kết quả chưa có. Lịch nên biểu diễn quan hệ predecessor/successor và điều kiện để bước sau được phép bắt đầu.

### Go/no-go và stop conditions

Trước khi bắt đầu, xác định:

- SLI/SLO đang ở trạng thái cho phép không?
- Có incident hoặc change conflict đang mở không?
- Dependency có khỏe và đủ capacity không?
- Backup và rollback path có sẵn không?
- Đúng người và đúng quyền đã có mặt không?
- Có đủ thời gian hoàn thành và phục hồi không?

Điều kiện dừng có thể gồm error rate tăng, replication lag vượt ngưỡng, health check thất bại, backup không hợp lệ, thiếu approver hoặc hết maintenance window. Người thực hiện cần có quyền dừng và escalation mà không bị áp lực hoàn thành bằng mọi giá.

## 8. Quản lý xung đột lịch và thay đổi đồng thời

Nhiều tác vụ có thể cùng sử dụng một dependency hoặc cùng làm giảm capacity. Hai thay đổi riêng lẻ an toàn có thể tạo rủi ro khi thực hiện đồng thời.

### Các xung đột cần phát hiện

- Hai task cùng thay đổi một database, cluster hoặc network path.
- Patch và release diễn ra đồng thời.
- Backup/restore exercise trùng với batch hoặc data migration.
- Vendor maintenance trùng với internal maintenance.
- Nhiều task cùng cần một specialist hoặc approver.
- Hai change cùng tiêu thụ error budget hoặc capacity headroom.
- Một task làm mất monitoring cần cho task khác.

### Lịch tổng hợp

Duy trì một calendar hoặc hệ thống change schedule làm nguồn chuẩn. Mỗi event nên có:

- Change/maintenance ID.
- Service và resource bị ảnh hưởng.
- Start/end time, timezone và buffer.
- Owner, executor, reviewer và approver.
- Risk tier và impact.
- Dependency/conflict.
- Communication status.
- Go/no-go status và rollback plan.

Không dựa vào lịch cá nhân hoặc tin nhắn rời rạc để quản lý thay đổi có blast radius lớn.

### Quy tắc giải quyết xung đột

1. Xác định thay đổi nào có thể ảnh hưởng cùng failure domain.
2. Ưu tiên theo rủi ro, deadline bảo mật và yêu cầu nghiệp vụ.
3. Tách window nếu không thể thực hiện an toàn đồng thời.
4. Đảm bảo đủ người và quyền cho từng event.
5. Xác nhận monitoring không bị gián đoạn.
6. Ghi quyết định và người phê duyệt.

Nếu hai task độc lập thực sự, vẫn cần xác nhận chúng không tranh chấp capacity hoặc nhân lực.

## 9. Ước lượng thời gian và capacity cho lịch bảo trì

Lịch cần phản ánh thời gian thực hiện và nguồn lực cần thiết, không chỉ là ngày bắt đầu.

### Thành phần thời gian

- Preparation: chuẩn bị artifact, backup, thông báo và quyền.
- Execution: thời gian thực hiện thao tác.
- Validation: kiểm tra kỹ thuật và nghiệp vụ.
- Observation: theo dõi sau thay đổi.
- Rollback/recovery buffer: thời gian dự phòng nếu kết quả không đạt.
- Handoff/closure: cập nhật trạng thái và evidence.

### Ước lượng theo dữ liệu

Ưu tiên dùng kết quả từ lần thực hiện trước, test rehearsal hoặc vendor estimate đã xác minh. Ghi cả mức biến động và yếu tố có thể kéo dài thời gian.

Không dùng thời gian trung bình duy nhất cho task critical. Cân nhắc percentile cao hoặc kịch bản bất lợi để chọn window có buffer phù hợp.

### Capacity con người

Một window có thể cần:

- Executor chính.
- Reviewer độc lập.
- Specialist theo dependency.
- Incident commander/on-call dự phòng.
- Người truyền thông với stakeholder.

Không lên lịch nhiều task critical cùng lúc nếu chúng cần cùng một người. Cũng cần tính thời gian phục hồi sau ca đêm hoặc maintenance kéo dài.

### Capacity hệ thống

Đánh giá:

- Headroom CPU/memory/storage.
- Database connection và replication capacity.
- Network bandwidth.
- Queue backlog và consumer capacity.
- Quota vendor/cloud.
- Khả năng phục vụ khi một node/region bị loại khỏi pool.

Ví dụ, rolling upgrade có thể giảm số node sẵn sàng trong window. Cần chứng minh phần capacity còn lại vẫn đáp ứng traffic và failure scenario.

## 10. Approval và change control

Không phải mọi task routine đều cần CAB hoặc quy trình phê duyệt giống nhau. Cần áp dụng kiểm soát tương xứng với rủi ro và tác động.

### Phân loại change

- Standard change: lặp lại, rủi ro thấp, đã được phê duyệt trước và có quy trình chuẩn.
- Normal change: cần đánh giá tác động, lịch, review và approval theo policy.
- Emergency change: cần xử lý khẩn cấp để giảm tác động hoặc rủi ro; có approval và hậu kiểm theo quy trình emergency.

Tên và tiêu chí cụ thể cần theo change policy của tổ chức.

### Nội dung approval

- Mục tiêu và phạm vi thay đổi.
- Tác động và dependency.
- Risk assessment.
- Maintenance window và stakeholder notice.
- Pre-check và điều kiện go/no-go.
- Runbook và rollback/recovery.
- Người thực hiện, reviewer và escalation.
- Kết quả mong đợi và cách xác minh.

### Separation of duties

Với thay đổi có rủi ro cao, người yêu cầu, người thực hiện và người phê duyệt nên được phân tách theo policy. Người thực hiện không nên tự xác nhận độc lập rằng thay đổi của mình an toàn nếu cần kiểm soát bốn mắt.

Approval phải gắn với đúng version của plan. Nếu scope, window hoặc risk thay đổi đáng kể, cần đánh giá và phê duyệt lại.

## 11. Thông báo và phối hợp với stakeholder

Maintenance có thể ảnh hưởng người dùng, nhóm phụ thuộc, customer support và vendor. Thông báo cần rõ nội dung và hành động cần chuẩn bị.

### Nội dung thông báo

- Service/feature bị ảnh hưởng.
- Ngày, giờ, timezone và thời lượng dự kiến.
- Mức độ ảnh hưởng: outage, degraded, intermittent hoặc không dự kiến có tác động.
- Nhóm người dùng/region/tenant bị ảnh hưởng.
- Việc người dùng cần thực hiện nếu có.
- Kênh cập nhật trạng thái.
- Contact hoặc support path.
- Cách thông báo khi window thay đổi hoặc kéo dài.

Không hứa “không có downtime” nếu chưa có bằng chứng và kiến trúc hỗ trợ. Nếu không thể dự báo chính xác, ghi khoảng thời gian và điều kiện.

### Kênh nội bộ

Thông báo cho:

- Service owner và on-call.
- Platform/security/data/network team.
- Product/business owner.
- Customer support và account team.
- Vendor hoặc đối tác liên quan.
- Incident/change coordinator.

### Thay đổi lịch

Nếu maintenance bị dời, hủy hoặc kéo dài:

- Cập nhật source of truth.
- Thông báo lại cho nhóm đã nhận thông tin.
- Ghi lý do và người phê duyệt.
- Xác nhận window mới và các dependency.
- Không để một calendar ghi lịch cũ trong khi ticket đã thay đổi.

## 12. Thực hiện tác vụ theo runbook và ghi nhận kết quả

Khi đến window, người thực hiện cần xác nhận đúng task, đúng môi trường và đúng điều kiện trước khi thao tác.

### Trước khi bắt đầu

1. Xác nhận task/change ID và window.
2. Kiểm tra owner, executor, reviewer và approver có mặt.
3. Xác nhận scope/resource/version.
4. Chạy pre-check và ghi kết quả.
5. Kiểm tra backup/recovery path nếu cần.
6. Xác nhận alert, dashboard và communication channel hoạt động.
7. Thực hiện go/no-go theo tiêu chí đã duyệt.

### Trong khi thực hiện

- Làm theo runbook đã phê duyệt.
- Ghi timestamp, người thực hiện và kết quả từng bước.
- Theo dõi SLI/SLO và dependency metrics.
- Không mở rộng scope ngoài approval.
- Dừng khi stop condition xuất hiện.
- Escalate khi có sai lệch hoặc không hiểu kết quả.

### Sau khi thực hiện

- Chạy technical health check.
- Xác minh business transaction hoặc data consistency.
- Kiểm tra alert, log, metric và trace.
- Xác minh phiên bản/config thực tế.
- Thu hồi quyền tạm thời và cleanup tài nguyên nếu cần.
- Ghi evidence, thời gian thực tế và issue còn mở.
- Reviewer xác nhận tiêu chí acceptance.
- Đóng change/task theo workflow.

Task không được coi là hoàn tất chỉ vì command trả exit code 0. Cần xác minh trạng thái cuối cùng và tác động nghiệp vụ phù hợp.

## 13. Rollback, recovery và xử lý khi bảo trì thất bại

Mỗi maintenance có khả năng làm thay đổi production cần xác định trước cách dừng hoặc khôi phục.

### Kế hoạch rollback/recovery

- Trigger rollback và người có quyền quyết định.
- Trạng thái cần đưa hệ thống về.
- Cách khôi phục configuration/artifact.
- Cách xử lý schema/data change không thể đảo ngược.
- Tác động tới queue, transaction và external side effect.
- Thời gian cần thiết và giới hạn RTO/RPO.
- Validation sau rollback.
- Communication và escalation.

Không phải mọi change đều có rollback đơn giản. Với data migration hoặc thay đổi không tương thích, có thể cần roll forward, restore, compensation hoặc một recovery plan khác.

### Khi window sắp kết thúc

Định trước:

- Điều kiện tiếp tục trong window.
- Điều kiện dừng và khôi phục.
- Ai quyết định khi còn kết quả chưa rõ.
- Có được phép kéo dài window không và ai phê duyệt.
- Cách thông báo nếu maintenance vượt thời gian.

Không tiếp tục chỉ để “làm xong cho kịp” khi SLI xấu đi hoặc điều kiện an toàn đã mất.

### Ghi nhận thất bại và follow-up

Nếu task thất bại:

- Ghi rõ bước nào thành công/thất bại.
- Bảo toàn log, command output và timeline.
- Đánh giá tác động và trạng thái hiện tại.
- Mở incident/change follow-up nếu cần.
- Giao owner cho corrective action.
- Cập nhật runbook và lịch nếu phát hiện sai giả định.

Không đánh dấu task thành completed khi chỉ mới hủy hoặc rollback; dùng trạng thái phù hợp như Failed, Rolled Back hoặc Rescheduled.

## 14. Quản lý trạng thái, quá hạn và ngoại lệ

Task register cần là nguồn chuẩn để theo dõi toàn bộ tác vụ định kỳ và bảo trì đã lên lịch.

### Trạng thái tham khảo

- Planned: đã được lên lịch, chưa tới hạn.
- Ready: prerequisite và người tham gia đã sẵn sàng.
- In Progress: đang thực hiện.
- Completed: hoàn tất và đạt acceptance criteria.
- Completed with Findings: hoàn tất nhưng có vấn đề cần action riêng.
- Failed: không đạt kết quả.
- Rolled Back: đã thực hiện nhưng phải khôi phục.
- Blocked: không thể bắt đầu/tiếp tục vì dependency.
- Overdue: đã quá hạn mà chưa hoàn tất.
- Rescheduled: đã dời lịch có lý do và approval.
- Cancelled: không còn cần thực hiện, có lý do và người xác nhận.

### Task overdue

Khi task quá hạn:

1. Owner đánh giá rủi ro do trì hoãn.
2. Xác định tác động tới security, availability, capacity hoặc compliance.
3. Chọn mitigation tạm thời nếu cần.
4. Đề xuất lịch mới và nguồn lực.
5. Escalate theo risk tier.
6. Ghi người chấp nhận rủi ro và thời hạn review nếu chưa thể thực hiện.

Không tự động đẩy due date sang kỳ tiếp theo để làm sạch dashboard. Overdue là tín hiệu cần được giải thích và quản lý.

### Ngoại lệ

Ngoại lệ cần có:

- Task/policy được miễn.
- Lý do và phạm vi.
- Rủi ro còn lại.
- Mitigation.
- Người phê duyệt.
- Expiry/review date.
- Bằng chứng liên quan.

Ngoại lệ vĩnh viễn cần được đưa vào policy hoặc thiết kế chính thức; không để exception tạm thời tồn tại vô thời hạn.

## 15. Tự động hóa lịch và kiểm soát task

Tự động hóa có thể tạo task định kỳ, nhắc owner, kiểm tra prerequisite và tổng hợp evidence. Tuy nhiên, automation không tự chịu trách nhiệm về quyết định rủi ro.

### Tác vụ phù hợp để tự động hóa

- Tạo task từ recurrence rule.
- Nhắc owner trước due date.
- Phát hiện task overdue hoặc owner không còn hợp lệ.
- Kiểm tra certificate expiry, quota và capacity threshold.
- Thu thập backup job status và scan result.
- Kiểm tra link/runbook metadata.
- Tạo change request draft hoặc maintenance calendar entry.
- Tổng hợp evidence reference và completion status.

### Kiểm soát automation

- Service identity riêng và least privilege.
- Log/audit cho task được tạo, sửa, hoàn tất hoặc bỏ qua.
- Idempotency để tránh tạo duplicate task.
- Retry có giới hạn và xử lý lỗi.
- Owner có thể xác nhận hoặc từ chối task không phù hợp.
- Không tự động đánh dấu completed khi thiếu evidence.
- Thay đổi recurrence hoặc owner có change history.

### Không tự động thực hiện thao tác rủi ro cao chỉ vì tới lịch

Automation có thể chuẩn bị, kiểm tra prerequisite và thực hiện tác vụ standard đã được phê duyệt trước. Với thao tác critical hoặc có tác động khó đảo ngược, cần approval, go/no-go và human oversight theo policy.

## 16. Theo dõi hiệu quả của chương trình bảo trì

Lịch bảo trì cần được review định kỳ để biết task có thực sự giảm rủi ro hay chỉ tạo thêm công việc.

### Chỉ số vận hành

- Tỷ lệ task hoàn thành đúng hạn.
- Số task overdue theo risk tier.
- Tỷ lệ task có owner và backup hợp lệ.
- Tỷ lệ maintenance hoàn thành trong window.
- Tỷ lệ change thất bại hoặc phải rollback.
- Số incident phát sinh trong/sau maintenance.
- Tỷ lệ task cần reschedule và nguyên nhân.
- Tỷ lệ evidence đầy đủ và được reviewer chấp nhận.
- Thời gian thực hiện thực tế so với estimate.
- Tỷ lệ task lặp lại có thể tự động hóa.

### Đo hiệu quả thay vì chỉ đếm completion

Một backup job có thể chạy đúng lịch nhưng không thể restore. Một certificate review có thể được đánh dấu complete nhưng không kiểm tra chain hoặc client compatibility. Một patch có thể được cài nhưng chưa xác minh service health.

Vì vậy, kết hợp completion metric với outcome:

- Restore test success và RTO/RPO đạt mục tiêu.
- Vulnerability exposure giảm.
- Capacity headroom đủ.
- Certificate/secret không hết hạn ngoài kế hoạch.
- Alert và runbook hoạt động trong exercise.
- Drift hoặc configuration risk được xử lý.

### Review và cải tiến lịch

Khi review, hỏi:

- Tác vụ nào không còn cần thiết?
- Tác vụ nào quá thường xuyên hoặc quá thưa?
- Tác vụ nào thường bị dời và vì sao?
- Task nào cần owner hoặc backup mới?
- Có dependency hoặc maintenance conflict lặp lại không?
- Có thể tự động hóa mà vẫn giữ kiểm soát không?
- Có task mới phát sinh từ incident hoặc vendor lifecycle không?

## 17. Ví dụ: lập lịch bảo trì cho Order Service

Giả sử Order Service chạy trên Kubernetes, dùng managed database, message broker, payment vendor và certificate cho các endpoint nội bộ. Đội lập một lịch quý gồm kiểm tra backup/restore, review certificate, patch node, kiểm tra queue, rà soát quyền và diễn tập rollback.

### Danh mục và phân công

| Task | Tần suất/trigger | Owner | Executor/reviewer | Bằng chứng |
|---|---|---|---|---|
| Kiểm tra backup job | Hàng ngày | Data owner | Operations / DBA | Job result và alert |
| Restore sample | Hàng quý | Database owner | Recovery team / reviewer | Restore report, RTO/RPO |
| Certificate expiry review | Hàng tuần | Security owner | Platform / service reviewer | Inventory và expiry report |
| Node patching | Theo patch policy | Platform owner | Platform team / SRE | Change record, health check |
| Queue backlog review | Hàng tuần và threshold-triggered | Service owner | On-call / SRE | Lag, oldest age, action |
| Access review | Hàng quý | System owner | IAM admin / security | Approval và access diff |
| Rollback exercise | Trước release lớn hoặc theo chu kỳ | Release owner | Release team / operations | Exercise result |

### Chọn window

Đội kiểm tra traffic pattern và batch calendar, tránh thời điểm đối soát cuối ngày. Node patching được chia theo pool để giữ capacity. Restore exercise dùng môi trường tách biệt. Certificate rotation được kiểm tra client compatibility trước khi thay đổi production.

### Thực hiện và xác minh

Mỗi task có change/reference phù hợp, pre-check, owner, backup và tiêu chí acceptance. Nếu node patch làm queue lag tăng, executor dừng rollout theo stop condition và phối hợp service owner. Reviewer xác minh health, SLI/SLO và backlog trước khi đóng task.

Ví dụ cho thấy lịch bảo trì là sự phối hợp giữa thời gian, người, dependency và điều kiện hệ thống. Chỉ có ngày trên calendar chưa đủ để chứng minh readiness.

## 18. Mẫu task record và maintenance plan

Ví dụ YAML dưới đây minh họa các trường có thể dùng trong task register:

~~~yaml
maintenance_task:
  id: "OPS-ORDER-RESTORE-QUARTERLY"
  title: "Diễn tập restore database Order Service"
  service: "order-service"
  environment: "staging"
  category: "backup-recovery"
  risk_tier: "high"
  recurrence:
    type: "quarterly"
    anchor: "last_verified_at"
  ownership:
    accountable_owner: "database-service-owner"
    executor_team: "recovery-operations"
    backup_owner: "platform-dba"
    reviewer: "service-reliability-reviewer"
    approver_role: "change-authority"
  schedule:
    next_due: "2027-03-15"
    timezone: "Asia/Ho_Chi_Minh"
    estimated_minutes: 180
    buffer_minutes: 60
  prerequisites:
    - "backup-point-validated"
    - "test-environment-ready"
    - "runbook-approved"
  acceptance:
    - "restore completes within target RTO"
    - "data validation passes"
    - "evidence is attached to task"
  references:
    runbook: "RUNBOOK-ORDER-RESTORE"
    change_template: "CHG-RESTORE-EXERCISE"
  status: "planned"
~~~

Các tên role, ngày và reference là ví dụ. Dùng timezone và recurrence rule thống nhất với lịch của tổ chức; với task critical, xác định rõ cách xử lý nếu owner, backup hoặc prerequisite không sẵn sàng.

## 19. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác nhận các tác vụ cần thiết đã được xác định, lên lịch, giao owner và có cách kiểm chứng kết quả.

| Bằng chứng | Điều cần xác nhận |
|---|---|
| Maintenance inventory | Danh sách task theo service, component và risk tier |
| Recurrence/trigger policy | Tần suất, event trigger, due date và rationale |
| Maintenance calendar | Window, timezone, blackout, dependency và conflict |
| Ownership/RACI | Accountable owner, executor, reviewer, approver và backup |
| Skill/access evidence | Người thực hiện có kỹ năng, quyền và backup phù hợp |
| Task/runbook records | Prerequisite, steps, stop condition và acceptance criteria |
| Change/approval records | Approval, risk assessment và rollback/recovery plan |
| Communication plan | Stakeholder, notice, contact và cập nhật lịch |
| Completion/evidence records | Kết quả, reviewer và trạng thái thực tế |
| Overdue/exception register | Task trễ, risk acceptance, mitigation và expiry |
| Automation controls | Recurrence, idempotency, audit và permission |
| Program metrics | On-time rate, failure, rollback, overdue và outcome |

### Câu hỏi ORR

- Các tác vụ bảo trì critical đã được lập danh mục đầy đủ chưa?
- Tần suất dựa trên risk, policy và trigger thực tế chưa?
- Maintenance window có phù hợp traffic, business calendar và dependency không?
- Mỗi task có một accountable owner và backup hợp lệ không?
- Executor có kỹ năng, quyền và runbook phù hợp không?
- Prerequisite, go/no-go và stop condition có rõ không?
- Lịch có phát hiện xung đột với release, vendor maintenance và task khác không?
- Approval, notification và rollback/recovery có được chuẩn bị không?
- Kết quả có evidence và reviewer xác nhận không?
- Task overdue và exception có owner, mitigation và expiry không?
- Automation có tránh duplicate và không tự đóng task thiếu bằng chứng không?

Nếu tác vụ critical chỉ tồn tại dưới dạng nhắc việc cá nhân hoặc không có owner/backup, ORR cần ghi nhận gap và yêu cầu thiết lập kiểm soát trước khi bàn giao.

## 20. Checklist trước khi công bố lịch bảo trì

Trước khi đưa lịch vào vận hành:

- [ ] Inventory bao phủ service, platform, dependency và vendor lifecycle.
- [ ] Mỗi task có ID, mục tiêu, phạm vi và risk tier.
- [ ] Recurrence hoặc trigger có rationale và policy.
- [ ] Due date, timezone và cách xử lý ngày nghỉ được định nghĩa.
- [ ] Maintenance window có pre-check, execution, validation và recovery buffer.
- [ ] Blackout/freeze và emergency exception được ghi rõ.
- [ ] Mỗi task có accountable owner, executor, reviewer/approver phù hợp.
- [ ] Có backup owner và skill/access evidence cho task critical.
- [ ] Prerequisite, dependency, go/no-go và stop condition được xác định.
- [ ] Lịch tổng hợp đã kiểm tra conflict và resource contention.
- [ ] Estimate có tính capacity con người và hệ thống.
- [ ] Change record, approval và rollback/recovery plan sẵn sàng.
- [ ] Stakeholder và vendor được thông báo theo yêu cầu.
- [ ] Runbook có version và đã được kiểm chứng.
- [ ] Completion evidence và acceptance criteria được xác định.
- [ ] Overdue, reschedule và exception có workflow cùng escalation.
- [ ] Automation có audit, idempotency và permission phù hợp.
- [ ] ORR có inventory, calendar, ownership và evidence.

## Kết luận

Lịch bảo trì hiệu quả bắt đầu từ danh mục tác vụ có phạm vi và tiêu chí rõ ràng. Tần suất phải dựa trên rủi ro và trigger; maintenance window phải phù hợp traffic, business calendar, dependency và khả năng phục hồi; mỗi task cần một owner chịu trách nhiệm, người thực hiện có năng lực và reviewer xác minh kết quả.

Khi lịch, change record, runbook, owner, backup, approval và evidence được liên kết, tổ chức có thể phát hiện task quá hạn, tránh xung đột và chứng minh các kiểm soát vận hành được thực hiện đều đặn. ORR nên dựa trên inventory, calendar, RACI, task record và kết quả kiểm chứng để xác nhận dịch vụ có thể được bàn giao với trách nhiệm vận hành rõ ràng.
