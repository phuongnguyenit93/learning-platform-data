# Đặt điều kiện kết thúc hỗ trợ tăng cường

Sau khi một dịch vụ go-live, nhóm triển khai và nhóm vận hành thường duy trì một giai đoạn hỗ trợ tăng cường (hypercare) để theo dõi sát, xử lý nhanh vấn đề mới và giúp nhóm tiếp nhận làm quen với release. Giai đoạn này không nên kết thúc chỉ vì đã hết một hoặc hai tuần theo lịch. Dịch vụ có thể vẫn còn lỗi lặp lại, alert chưa được tinh chỉnh, nhóm trực chưa xử lý độc lập được một tình huống quan trọng hoặc các action sau go-live chưa có người chịu trách nhiệm. Ngược lại, kéo dài hypercare vô thời hạn cũng làm mờ trách nhiệm, giữ nhóm triển khai ở trạng thái hỗ trợ liên tục và trì hoãn việc chuyển sang mô hình vận hành bình thường.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, việc kết thúc hypercare cần dựa trên các điều kiện đo được và được những người có thẩm quyền xác nhận. Nhóm phải chứng minh dịch vụ vận hành ổn định trong khoảng quan sát phù hợp, monitoring và escalation hoạt động, các vấn đề còn mở có owner và mức rủi ro được chấp nhận, nhóm tiếp nhận có thể thực hiện công việc thường nhật, còn hỗ trợ chuyên sâu được chuyển về mô hình L2/L3 đã thống nhất. Quyết định exit phải có evidence, thời điểm hiệu lực, người phê duyệt và trigger để mở lại hỗ trợ tăng cường nếu tình hình xấu đi.

## Hypercare exit là một quyết định vận hành

Hypercare là khoảng thời gian sau go-live trong đó mức phối hợp, khả năng huy động specialist và tần suất theo dõi thường cao hơn Business as Usual (BAU). Mục tiêu là phát hiện và xử lý sớm các vấn đề do release, migration, thay đổi traffic hoặc chuyển giao vận hành.

Kết thúc hypercare không có nghĩa:

- Dịch vụ sẽ không bao giờ có incident nữa.
- Mọi defect nhỏ hoặc backlog đều đã được xử lý.
- Nhóm phát triển không còn trách nhiệm hỗ trợ.
- Service owner được miễn trách nhiệm sau khi operations nhận monitoring.
- Tất cả risk đã biến mất.

Exit có nghĩa là mức hỗ trợ tăng cường không còn cần thiết theo tiêu chí đã phê duyệt; dịch vụ có thể hoạt động theo support model bình thường; các nghĩa vụ còn mở đã được chuyển giao rõ ràng; nhóm nhận có đủ năng lực, quyền và thông tin để tiếp tục vận hành.

### Phân biệt các mốc liên quan

| Mốc | Câu hỏi được trả lời | Điều cần xác nhận |
|---|---|---|
| Deployment complete | Release đã được triển khai chưa? | Target, artifact và trạng thái rollout |
| Business go-live | Người dùng được phép sử dụng chưa? | Business acceptance và phạm vi mở traffic |
| Monitoring handover | Ai chịu trách nhiệm nhận alert và triage? | Roster, alert route, runbook và effective time |
| Hypercare exit | Có thể dừng mức hỗ trợ tăng cường chưa? | Stability, operational capability, residual risk và exit approval |
| BAU support | Mô hình hỗ trợ thường nhật nào có hiệu lực? | L1/L2/L3, on-call, escalation và service ownership |

Các mốc có thể diễn ra cùng ngày nhưng không thay thế lẫn nhau. Một dịch vụ có thể đã được operations nhận monitoring nhưng vẫn ở trong hypercare. Hypercare có thể kết thúc trong khi một số defect mức thấp vẫn nằm trong backlog, miễn là đã có owner, priority, deadline và risk disposition phù hợp.

## Thiết lập tiêu chí exit trước khi bắt đầu hypercare

Không đợi đến ngày dự kiến kết thúc mới tranh luận về tiêu chí. Trước go-live hoặc trước khi hypercare bắt đầu, service owner, release owner và operations lead phải thống nhất:

- Phạm vi service, component, environment, region và cohort được đánh giá.
- Thời điểm bắt đầu hypercare và thời điểm review dự kiến.
- Các metric và business outcome cần đạt.
- Khoảng quan sát tối thiểu và điều kiện reset cửa sổ quan sát.
- Mức incident/defect có thể còn mở khi exit.
- Yêu cầu về alert, runbook, access và on-call competency.
- Trạng thái của risk, exception và action item.
- Người cung cấp evidence, người xác minh và decision authority.
- Điều kiện exit có điều kiện, gia hạn, partial exit hoặc re-entry.
- Trigger khiến quyết định exit mất hiệu lực.

Tiêu chí phải phản ánh criticality, SLO/SLA, mức thay đổi, dữ liệu, dependency và khả năng phục hồi của service. Không sao chép một checklist giống nhau cho tất cả dịch vụ. Một service xử lý thanh toán hoặc dữ liệu quan trọng có thể cần bằng chứng transaction correctness và reconciliation sâu hơn một dịch vụ nội bộ ít critical.

### Nhóm tiêu chí exit

Một bộ tiêu chí thường bao gồm:

1. **Service stability:** SLI, SLO, error budget và business metric nằm trong ngưỡng.
2. **Incident and defect control:** không còn vấn đề nghiêm trọng chưa được kiểm soát.
3. **Monitoring and alerting:** tín hiệu, dashboard, routing và escalation hoạt động.
4. **Operational capability:** nhóm tiếp nhận có thể triage, xử lý và handover độc lập.
5. **Runbook and knowledge:** tài liệu đúng phiên bản, đã được kiểm tra và dễ truy cập.
6. **Capacity and dependency:** hệ thống đủ headroom và dependency không có suy giảm chưa được xử lý.
7. **Recovery readiness:** backup, restore, rollback hoặc failover có bằng chứng phù hợp.
8. **Ownership and support:** L1/L2/L3, vendor, on-call và decision rights rõ ràng.
9. **Open work and risk:** mọi mục còn mở có owner, deadline và disposition.
10. **Stakeholder acceptance:** service owner, business owner và operations xác nhận theo vai trò.

Không nên dùng một điểm tổng duy nhất để che khuất một điều kiện critical chưa đạt. Một số tiêu chí là hard gate; các tiêu chí khác có thể được chấp nhận có điều kiện nếu risk authority đồng ý.

## Đánh giá độ ổn định của dịch vụ

Ổn định cần được đánh giá từ góc nhìn người dùng, nghiệp vụ và hệ thống. CPU thấp hoặc pod Ready không đủ để chứng minh service đã ổn định nếu request thất bại, giao dịch bị trùng hoặc queue không xử lý kịp.

### SLI/SLO trong cửa sổ quan sát

Chọn các SLI đại diện cho trải nghiệm và chức năng trọng yếu:

- Availability hoặc request success rate.
- Latency theo percentile phù hợp, thường p95/p99.
- Tỷ lệ lỗi theo loại request hoặc business journey.
- Tỷ lệ hoàn tất giao dịch nghiệp vụ.
- Queue age, backlog và processing delay.
- Data correctness, duplicate, lost transaction hoặc reconciliation gap.
- Saturation của CPU, memory, disk, network, connection pool và worker.
- Replication lag, database health và storage performance.
- Error budget burn rate.

Đối chiếu với SLO đã được phê duyệt và baseline trước release. Nếu SLO chưa được định nghĩa, không tự tạo một ngưỡng tùy ý vào ngày exit; cần service owner và business owner xác định mục tiêu, hoặc ghi nhận đây là readiness gap.

### Chọn observation window phù hợp

Khoảng quan sát cần đủ dài để bao phủ các chu kỳ tải và hành vi quan trọng. Cân nhắc:

- Chu kỳ cao điểm/thấp điểm trong ngày hoặc tuần.
- Batch, settlement, billing, report hoặc scheduled job.
- Chu kỳ backup, replication và data retention.
- Sự kiện cuối tháng, cuối quý hoặc mùa vụ nếu liên quan.
- Tần suất giao dịch hiếm nhưng có tác động lớn.
- Thời gian cần để queue drain và retry hoàn tất.

Ví dụ, quan sát 24 giờ có thể đủ cho API có tải liên tục và chu kỳ rõ; một quy trình settlement theo tuần có thể cần quan sát qua ít nhất một chu kỳ nghiệp vụ. Đây là quyết định theo đặc điểm service, không phải một quy tắc chung.

### Reset hoặc kéo dài observation window

Xác định trước sự kiện nào làm cửa sổ quan sát phải bắt đầu lại hoặc cần kéo dài:

- Incident severity cao hoặc SLO burn vượt ngưỡng.
- Regression liên quan release mới.
- Data integrity issue hoặc reconciliation chưa hoàn tất.
- Thay đổi cấu hình/feature flag làm thay đổi hành vi đáng kể.
- Traffic chưa đạt mức đại diện.
- Không có đủ telemetry trong một phần cửa sổ.
- Một batch, region hoặc cohort chưa được kiểm chứng.

Không reset cửa sổ chỉ vì metric xấu rồi bỏ dữ liệu cũ. Giữ lại lịch sử, giải thích nguyên nhân và ghi rõ thời điểm bắt đầu cửa sổ mới. Nếu metric thiếu dữ liệu, đánh dấu inconclusive thay vì coi là pass.

### Phân tích xu hướng thay vì một snapshot

Một ảnh chụp dashboard tại thời điểm review có thể bỏ qua lỗi gián đoạn hoặc xu hướng suy giảm. Xem:

- Time series trước, trong và sau go-live.
- So sánh theo giờ, region, tenant hoặc request type.
- Số lượng và mức độ incident theo thời gian.
- Tốc độ tăng queue backlog và thời gian drain.
- Tần suất restart, autoscaling, failover và retry.
- SLO burn rate theo cửa sổ ngắn và dài.
- So sánh với baseline và release trước nếu có thể.

Nếu lưu lượng trong hypercare thấp hơn nhiều so với tải dự kiến, cần bổ sung load validation hoặc giới hạn phạm vi exit. Không kết luận ổn định dưới tải production chỉ từ một giai đoạn ít traffic.

## Đánh giá incident, defect và vấn đề tồn đọng

Hypercare thường phát hiện các vấn đề chưa xuất hiện trong staging. Exit review cần xem cả severity, tần suất, xu hướng, impact và khả năng xử lý độc lập.

### Incident criteria

Xác minh:

- Không có incident Critical/Sev-1 đang mở.
- Incident High/Sev-2 đã được giải quyết hoặc có mitigation được chấp thuận, owner và review date.
- Không có incident lặp lại với cùng nguyên nhân mà chưa có action xử lý.
- Các incident trong hypercare có timeline, impact, decision và post-incident action.
- Alert noise hoặc false positive đã được phân tích.
- Không có incident đang bị giữ ở trạng thái resolved nhưng chưa xác minh phục hồi nghiệp vụ.

Severity label phải theo incident policy của tổ chức. Không dùng số lượng incident đơn thuần: một incident data corruption có thể quan trọng hơn nhiều incident alert noise.

### Phân loại defect còn mở

| Loại | Ví dụ | Điều kiện xử lý trước exit |
|---|---|---|
| Critical | Mất dữ liệu, lỗi thanh toán, security exposure nghiêm trọng | Block exit cho đến khi được khắc phục và xác minh hoặc có quyết định đặc biệt đúng thẩm quyền |
| High | Chức năng trọng yếu không ổn định, workaround khó thực hiện | Mitigation đã kiểm chứng, risk owner và deadline rõ; xem xét hard gate theo service |
| Medium | Lỗi chức năng ít dùng, có workaround an toàn | Có owner, priority, due date và hướng dẫn hỗ trợ |
| Low | Vấn đề giao diện hoặc cải thiện không ảnh hưởng vận hành | Có backlog owner và kế hoạch xử lý theo BAU |

Mức phân loại cần dựa trên impact thực tế và policy. Không hạ severity chỉ để đạt exit. Với defect còn mở, ghi rõ ảnh hưởng đến user, cohort, region và khả năng xảy ra lại.

### Đánh giá xu hướng incident

Ngay cả khi không còn incident mở, số incident mới có thể tăng hoặc cùng một triệu chứng lặp lại. Xem:

- Incident theo severity và component.
- Mean time to detect/acknowledge/mitigate nếu tổ chức theo dõi.
- Số lần rollback hoặc hotfix.
- Alert-to-incident conversion và alert noise.
- Số issue tái phát sau khi đã đóng.
- Tỷ lệ incident được phát hiện bởi người dùng thay vì monitoring.
- Action sau incident có được hoàn thành và xác minh không.

Exit nên dựa trên xu hướng đủ ổn định trong observation window, không chỉ trạng thái ticket tại thời điểm họp.

## Xác nhận monitoring, alert và on-call readiness

Nhóm tiếp nhận phải chứng minh có thể nhận biết sự cố và bắt đầu phản ứng mà không phụ thuộc thường trực vào nhóm triển khai.

### Monitoring

- Dashboard có service, version, environment, region và cohort đúng.
- Metric trọng yếu có dữ liệu đầy đủ và timestamp đáng tin cậy.
- Logs/traces có thể truy cập với quyền vận hành.
- Synthetic check hoặc business transaction test hoạt động.
- Dashboard thể hiện dependency và các tín hiệu saturation cần thiết.
- Alert rule được bật và có owner.
- Không còn maintenance silence hoặc suppression không có expiry.

### Alert routing và escalation

- Test page đến đúng primary và secondary roster.
- ACK được ghi nhận và escalation khi không ACK hoạt động.
- Severity và paging policy phản ánh impact.
- Alert có runbook link và hướng dẫn bước đầu.
- Vendor/specialist escalation có contact và support tier hợp lệ.
- Kênh liên lạc khẩn cấp hoạt động.
- Không có alert critical chỉ gửi đến cá nhân đã rời nhóm hoặc hết coverage.

### Chất lượng alert

Trong hypercare, theo dõi:

- Alert có actionable hay chỉ tạo noise.
- Tín hiệu có phát hiện trước khi người dùng bị ảnh hưởng không.
- Alert có phân biệt symptom và cause không.
- Threshold có phù hợp với SLO và business impact không.
- Có alert storm khi dependency chậm hoặc retry tăng không.
- Có thiếu cảnh báo cho failure mode mới sau release không.

Alert chưa hoàn hảo không nhất thiết block mọi exit, nhưng gap critical phải có mitigation, owner và deadline. Không tắt alert gây phiền mà không đánh giá nguy cơ mất detection.

## Xác minh năng lực của nhóm vận hành

Một handover chỉ có giá trị khi nhóm nhận có thể thực hiện nhiệm vụ của mình. Việc đã gửi slide hoặc tổ chức buổi walkthrough không chứng minh người trực hiểu cách xử lý.

### Năng lực tối thiểu

Operations/on-call cần biết:

- Xác định service, release và phạm vi impact.
- Đọc dashboard, logs, traces và alert context.
- Thực hiện triage ban đầu theo runbook.
- Phân biệt incident với cảnh báo không cần escalation.
- Gọi đúng service owner, engineering specialist và vendor.
- Mở incident, cập nhật timeline và thông báo stakeholder.
- Thực hiện thao tác an toàn trong quyền được cấp.
- Biết điều kiện dừng, rollback và recovery escalation.
- Bàn giao giữa ca trực và lưu lại trạng thái công việc.

### Cách kiểm chứng

- Tabletop một kịch bản incident thực tế của service.
- Shadow/reverse-shadow ca trực.
- Test page và kiểm tra ACK/escalation.
- Thực hiện một tác vụ read-only hoặc thao tác an toàn theo runbook.
- Kiểm tra quyền truy cập bằng principal của nhóm nhận.
- Yêu cầu người trực tìm được dashboard, runbook và contact từ alert.

Không yêu cầu người trực tự thực hiện một thao tác nguy hiểm chỉ để chứng minh năng lực. Có thể dùng staging hoặc simulation; điều quan trọng là xác nhận họ biết điều kiện, quyền và quy trình cần tuân thủ.

### Giảm phụ thuộc vào nhóm triển khai

Trong các checkpoint cuối hypercare, quan sát nhóm operations tự điều phối trước; engineering tham gia như specialist khi được gọi. Nếu mọi cảnh báo đều được release engineer xử lý trước khi operations có cơ hội triage, nhóm chưa chứng minh được readiness độc lập.

Không có nghĩa engineering phải rút khỏi support. Mô hình BAU vẫn có thể bao gồm L3 engineering, nhưng việc gọi L3 phải theo escalation path thay vì phụ thuộc vào một kênh chat riêng hoặc một cá nhân luôn trực.

## Runbook, kiến thức và tài liệu vận hành

Trước exit, kiểm tra tài liệu đã phản ánh release hiện tại:

- Service overview và dependency map.
- Dashboard và alert definition.
- Triage, incident response và escalation runbook.
- Restart, failover, rollback và recovery procedure.
- Backup/restore và data validation.
- Known issue, workaround và giới hạn hiện tại.
- Contact matrix, on-call roster và vendor support.
- Capacity, quota và maintenance information.
- Access procedure và emergency access.
- Release note và change history.

Mỗi tài liệu cần owner, version, effective date và review date. Link từ alert hoặc service catalog phải dẫn đúng record. Các lệnh trong runbook phải được kiểm tra theo môi trường thực tế; không giữ lệnh cũ trỏ vào resource đã thay thế.

### Kiểm tra khả năng sử dụng

Yêu cầu người trực tìm thông tin từ một tình huống cụ thể:

1. Alert báo error rate tăng.
2. Người trực xác định dashboard và component liên quan.
3. Runbook hướng dẫn kiểm tra dependency và log.
4. Escalation chỉ rõ khi nào gọi engineering hoặc vendor.
5. Incident template có trường cần ghi.
6. Sau xử lý, người trực biết cập nhật timeline và action.

Nếu phải hỏi người viết tài liệu để hiểu mỗi bước, runbook chưa đủ rõ. Ghi nhận gap và cập nhật trước khi kết thúc hypercare nếu nó ảnh hưởng đến incident critical.

## Xác nhận capacity và dependency readiness

Một dịch vụ có thể ổn định ở tải hiện tại nhưng suy giảm khi traffic tăng, batch chạy hoặc dependency đạt giới hạn.

### Capacity

Kiểm tra:

- CPU, memory, disk và network headroom.
- Autoscaling trigger, cooldown và max capacity.
- Database connection, IOPS, storage và query performance.
- Queue throughput, backlog và worker concurrency.
- Quota, license, rate limit và cloud service limit.
- Capacity sau khi mất một node/zone nếu yêu cầu availability.
- Chi phí hoặc resource growth bất thường sau release.

So sánh với dự báo tải và stress/load test. Nếu chưa quan sát được peak, ghi rõ assumption và giới hạn traffic hoặc cohort cho đến khi có evidence.

### Dependency

- Dependency critical có health signal và owner.
- Timeout, retry, circuit breaker và fallback hoạt động theo thiết kế.
- Vendor support contact và escalation tier hợp lệ.
- Rate limit, quota và certificate không sắp hết hạn.
- Data flow và integration được xác minh sau release.
- Không có dependency mới chưa được đưa vào monitoring.

Nếu một dependency còn degraded nhưng service vẫn hoạt động nhờ workaround, cần ghi rõ risk, điều kiện sử dụng workaround và ai theo dõi. Không gọi đó là ổn định hoàn toàn nếu workaround chưa được kiểm chứng.

## Recovery và continuity readiness sau go-live

Hypercare exit cần xác nhận service có thể phục hồi theo support model đã cam kết. Tùy criticality, bằng chứng có thể gồm:

- Backup job thành công và retention đúng.
- Restore test hoặc recovery exercise gần đây.
- Runbook phục hồi phản ánh topology hiện tại.
- RTO/RPO có kết quả đo và định nghĩa mốc rõ.
- Replication lag, failover health và data integrity đạt.
- Người trực biết khi nào kích hoạt DR hoặc business continuity.
- Quyền truy cập recovery và vendor escalation sẵn sàng.

Nếu không thể thực hiện một full DR exercise trong hypercare, có thể dựa trên evidence đã được kiểm chứng trước đó nếu kiến trúc và dữ liệu không thay đổi. Ghi rõ giới hạn và trigger cần test lại.

Không coi việc backup job xanh là bằng chứng restore được. Nếu release có thay đổi schema, storage, encryption hoặc data flow, cần đánh giá xem evidence restore trước đó còn đại diện không.

## Quản lý risk và action còn mở

Không phải mọi action phải đóng trước exit. Điều kiện là từng mục phải có disposition phù hợp và không che giấu một blocker.

### Phân loại open item

- **Must close before exit:** thiếu hụt ảnh hưởng trực tiếp đến safety, data integrity, security, critical SLO hoặc khả năng on-call.
- **Accepted for BAU:** có risk owner, treatment plan, deadline và người chấp nhận theo policy.
- **Transferred to L2/L3:** cần engineering hoặc vendor xử lý theo support agreement; operations có cách phát hiện và escalation.
- **Deferred improvement:** cải tiến không ảnh hưởng điều kiện vận hành, có backlog owner và priority.
- **Cancelled/superseded:** không còn cần thiết, có lý do và approver.

### Điều kiện tối thiểu của action được chuyển sang BAU

- ID và mô tả rõ.
- Impact, priority và risk liên quan.
- Owner cụ thể và team chịu trách nhiệm.
- Due date hoặc review date.
- Workaround và hướng dẫn hỗ trợ nếu có.
- Evidence cần để đóng.
- Người xác minh kết quả.
- Nơi theo dõi sau khi hypercare kết thúc.

Không chuyển một incident đang mở sang backlog thường nhật nếu chưa có decision về severity, mitigation và ownership. Ticket được chuyển queue không đồng nghĩa trách nhiệm đã được nhận.

### Risk acceptance

Nếu exit có risk còn lại, record phải nêu:

- Risk statement và residual level.
- Tại sao chưa thể xử lý trước exit.
- Compensating control đang hoạt động.
- Người có thẩm quyền chấp nhận.
- Phạm vi service/cohort chịu ảnh hưởng.
- Expiry, review date và trigger.
- Owner theo dõi và action remediation.

Không dùng “đã biết và sẽ theo dõi” làm risk acceptance nếu không có người, tín hiệu và ngưỡng cụ thể.

## Quyết định exit, gia hạn hoặc partial exit

Kết quả review cần rõ ràng và có thể hành động.

### Các kết quả phổ biến

| Kết quả | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Exit approved | Tất cả hard gate đạt, risk còn lại nằm trong ngưỡng | Chuyển BAU tại effective time |
| Exit with conditions | Có gap được phép chấp nhận theo policy | Chuyển theo scope/guardrail, owner và expiry rõ |
| Extend hypercare | Chưa đủ evidence hoặc điều kiện chưa đạt | Giữ support tăng cường đến checkpoint mới |
| Partial exit | Một số cohort/component đã ổn định, phần còn lại cần hỗ trợ | Chuyển scope đã đạt, giữ scope còn lại trong hypercare |
| Re-entry | Sau exit xuất hiện trigger nghiêm trọng | Kích hoạt lại hỗ trợ tăng cường theo decision |
| No exit | Có blocker critical hoặc risk vượt authority | Tiếp tục hypercare hoặc áp dụng mitigation/go-no-go |

### Hard gate và conditional criterion

Hard gate thường gồm:

- Không có người chịu trách nhiệm monitoring/on-call.
- Alert critical không đến được roster.
- Không thể xử lý incident hoặc gọi escalation.
- Có data integrity/security issue chưa được kiểm soát.
- Service không đáp ứng mức SLO/impact đã thỏa thuận.
- Không có phương án phục hồi phù hợp cho dữ liệu hoặc chức năng critical.

Một số tiêu chí có thể được chấp nhận có điều kiện, ví dụ dashboard cải thiện usability, defect giao diện ít ảnh hưởng hoặc một báo cáo vận hành chưa tự động hóa, miễn là không làm mất khả năng phát hiện/ứng phó và có owner/deadline.

Decision authority phải theo governance. Operations lead có thể xác nhận khả năng tiếp nhận; service owner chịu trách nhiệm sức khỏe service; business owner chấp nhận impact nghiệp vụ; risk authority chấp nhận residual risk trong phạm vi được giao.

### Quy trình exit review

~~~mermaid
flowchart TD
    A[Thu thập evidence trong hypercare] --> B[Đối chiếu exit criteria]
    B --> C[Review SLI, incident và business outcome]
    C --> D[Review monitoring, runbook và on-call capability]
    D --> E[Phân loại open risk/action]
    E --> F{Hard gate đạt?}
    F -- Không --> G[Extend hoặc No exit]
    F -- Có --> H{Residual risk được chấp nhận?}
    H -- Không --> G
    H -- Có --> I[Decision authority phê duyệt]
    I --> J[Chốt effective time và BAU ownership]
    J --> K[Theo dõi trigger sau exit]
    K --> L{Re-entry trigger?}
    L -- Có --> M[Kích hoạt hỗ trợ tăng cường]
    L -- Không --> N[BAU]
~~~

### Điều kiện cho partial exit

Partial exit phù hợp khi service triển khai theo region, tenant, feature hoặc component và các phần có thể được quản lý độc lập. Record phải nêu:

- Scope đã đạt và scope chưa đạt.
- Traffic/tenant/region được phép chuyển BAU.
- Dependency dùng chung có thể tạo ảnh hưởng chéo.
- Owner cho từng scope.
- Alert và dashboard phân biệt được cohort.
- Cách tránh một incident ở scope hypercare ảnh hưởng nhầm đến BAU scope.
- Điều kiện mở rộng partial exit.

Không partial exit nếu các phần phụ thuộc chặt đến mức không thể giới hạn blast radius hoặc phân định trách nhiệm.

## Re-entry và trigger mở lại hypercare

Exit không phải điểm kết thúc vĩnh viễn. Một thay đổi hoặc incident mới có thể làm giả định ổn định mất hiệu lực.

Trigger re-entry có thể gồm:

- Incident Critical/Sev-1 hoặc incident High lặp lại liên quan release.
- SLO burn rate vượt ngưỡng trong cửa sổ đã định.
- Data corruption, duplicate/lost transaction hoặc reconciliation gap.
- Rollback/hotfix khẩn cấp hoặc release mới làm thay đổi failure mode.
- Alert routing hoặc on-call coverage không hoạt động.
- Dependency/vendor outage ảnh hưởng chức năng trọng yếu.
- Capacity không đủ ở peak hoặc khi mất redundancy.
- Phát hiện security vulnerability hoặc access issue nghiêm trọng.
- Operations không thể xử lý độc lập một sự cố quan trọng.

Quy trình re-entry:

1. Incident commander hoặc service owner xác định trigger và impact.
2. Gọi release/engineering specialist theo escalation.
3. Quyết định phạm vi và thời gian hỗ trợ tăng cường.
4. Ghi re-entry decision, owner và effective time.
5. Xác định exit criteria mới dựa trên failure mode.
6. Chỉ kết thúc lại khi có evidence và approval tương ứng.

Không tự động mở lại hypercare cho mọi incident nhỏ. Dựa vào severity, mối liên hệ với release, độ phức tạp và nhu cầu specialist. Tuy nhiên, không trì hoãn escalation nếu có dấu hiệu ảnh hưởng nghiêm trọng.

## Ví dụ: kết thúc hypercare cho orders-api

Một release orders-api được mở cho toàn bộ traffic sau giai đoạn canary. Hypercare kéo dài dự kiến bảy ngày. Trước exit review, nhóm đã thu thập:

- Availability và request success rate đạt SLO trong observation window.
- p95 latency ổn định, không có xu hướng tăng.
- Queue age và database replication lag nằm trong giới hạn.
- Không có incident Critical/High đang mở.
- Một defect giao diện mức Low còn mở, có product owner và deadline.
- Test page đã đến primary/secondary và ACK được xác nhận.
- Operations đã hoàn thành reverse-shadow một ca trực và triage thành công một alert test.
- Runbook, dashboard và dependency map đã cập nhật.
- Restore test gần đây vẫn đại diện cho topology và schema sau release.

### Đánh giá

Service owner xác nhận SLI và business journey; operations lead xác nhận roster, runbook và khả năng triage; engineering xác nhận defect còn lại không ảnh hưởng chức năng critical; business owner chấp nhận việc xử lý defect Low theo backlog thường nhật. Risk register ghi rõ defect, owner và due date.

Decision authority phê duyệt exit tại một effective timestamp. Từ thời điểm đó, operations nhận monitoring theo BAU, engineering tiếp tục hỗ trợ L3 theo support agreement. Hypercare channel được đóng sau khi các open item đã được chuyển vào hệ thống theo dõi chính thức.

### Trường hợp không đạt

Nếu trong ngày cuối có một incident High do queue backlog tăng và transaction bị xử lý trễ, nhóm không nên exit chỉ vì các metric trước đó đạt. Điều tra nguyên nhân, xác minh backlog đã drain, kiểm tra duplicate/retry và cập nhật runbook. Nếu cần specialist liên tục, gia hạn hypercare và đặt checkpoint mới. Giữ lại evidence của cửa sổ cũ, không xóa lịch sử để bắt đầu lại.

## Mẫu hypercare exit record

Có thể quản lý kết quả bằng YAML hoặc công cụ governance:

~~~yaml
hypercare_exit:
  id: HCE-ORDERS-2026-004
  service_id: svc-orders-prod
  release_id: orders-api-2.8.0
  change_id: CHG-2026-118
  scope:
    environments:
      - production
    regions:
      - ap-southeast-1
    cohorts:
      - all-production-traffic
  hypercare:
    started_at: "2026-12-01T11:00:00+07:00"
    planned_exit_review: "2026-12-08T11:00:00+07:00"
    actual_exit_at: null
  observation:
    from: "2026-12-04T00:00:00Z"
    to: "2026-12-08T00:00:00Z"
    timezone: UTC
    representative_traffic: true
    evidence:
      - EVD-ORDERS-SLO-2026-1208
      - EVD-ORDERS-INCIDENTS-2026-1208
      - EVD-ORDERS-ONCALL-TEST-2026-1207
  criteria:
    - id: stability
      result: pass
      owner: orders-service-owner
    - id: incident_control
      result: pass
      owner: incident-manager
    - id: monitoring_and_paging
      result: pass
      owner: operations-lead
    - id: runbook_and_access
      result: pass
      owner: operations-lead
    - id: open_actions_disposition
      result: conditional
      owner: orders-service-owner
  open_items:
    - id: DEF-ORDERS-208
      severity: low
      owner: product-owner
      due_date: "2026-12-20"
      disposition: transferred_to_bau
  decision:
    outcome: pending
    authority: production-operations-authority
    conditions:
      - "Track DEF-ORDERS-208 in the BAU backlog"
    review_trigger:
      - critical_incident
      - slo_burn_threshold_exceeded
      - data_integrity_issue
  ownership:
    monitoring_team: order-reliability
    service_owner: orders-service-owner
    engineering_l3: commerce-engineering
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc. Trạng thái, tên metric và record ID phải khớp với công cụ thực tế. Chỉ điền actual_exit_at và outcome sau khi decision authority đã phê duyệt; không ghi trước như thể quyết định đã xảy ra.

## Mẫu bảng đánh giá exit criteria

| Tiêu chí | Bằng chứng | Người xác minh | Kết quả | Ghi chú/điều kiện |
|---|---|---|---|---|
| SLI/SLO ổn định | Dashboard và SLO report | Service owner/SRE | Pass/Fail/Inconclusive | Cửa sổ và traffic đại diện |
| Incident được kiểm soát | Incident list và trend | Incident manager | Pass/Fail | Severity và recurrence |
| Business flow đúng | Transaction/synthetic evidence | Business owner | Pass/Fail | Duplicate/loss/reconciliation |
| Alert routing | Test page và ACK | Operations lead | Pass/Fail | Primary/secondary |
| Runbook usable | Reverse-shadow/tabletop | Operations lead | Pass/Fail | Version và access |
| Capacity/dependency | Capacity và dependency metrics | Platform owner | Pass/Fail | Peak và failure headroom |
| Recovery readiness | Restore/failover evidence | Recovery owner | Pass/Fail/Conditional | RTO/RPO và data integrity |
| Open risk/action | Risk/action register | Risk owner | Accepted/Blocked | Owner, deadline, expiry |
| Support ownership | Handover acceptance | Service/operations owner | Accepted/Rejected | L1/L2/L3 và effective time |

Không để một tiêu chí quan trọng ở trạng thái trống. Dùng Inconclusive khi evidence chưa đủ, Blocked khi có dependency chưa sẵn sàng và N/A khi có lý do rõ ràng.

## Lưu trữ evidence và quyết định exit

Hypercare exit record cần liên kết:

- Service catalog và ownership record.
- Release/change record và deployment timeline.
- SLI/SLO dashboard và business validation.
- Incident list, postmortem và defect backlog.
- Alert test, paging route và on-call roster.
- Runbook revision và training/reverse-shadow record.
- Capacity, dependency và recovery evidence.
- Risk acceptance, exception và action disposition.
- Exit decision, approver và effective timestamp.

Evidence phải có source, timestamp, scope và version. Snapshot dùng cho quyết định lịch sử không thay thế nguồn chuẩn hiện tại. Giữ lại record theo retention policy để có thể giải thích tại sao hypercare kết thúc và điều kiện nào đã được xác nhận.

### Bảo vệ dữ liệu

- Không đưa secret, token, private key hoặc password vào exit record.
- Dùng link có kiểm soát quyền đến incident, dashboard và evidence.
- Chỉ chia sẻ contact và thông tin hạ tầng cho người cần biết.
- Giữ audit trail cho thay đổi outcome, effective time và approver.
- Không xóa incident hoặc action cũ để làm báo cáo exit đẹp hơn.
- Thu hồi quyền tạm thời của nhóm triển khai theo transition plan, nhưng giữ L3 access theo support agreement.

## Những sai lầm thường gặp

- **Exit theo lịch:** kết thúc hypercare vì đã đủ ngày dù tiêu chí chưa đạt.
- **Chỉ xem dashboard snapshot:** bỏ qua xu hướng, peak traffic và chu kỳ nghiệp vụ.
- **Chỉ đo metric hạ tầng:** không xác minh transaction và data correctness.
- **Không định nghĩa hard gate:** tranh luận lại mỗi lần review và chấp nhận thiếu hụt critical.
- **Coi không có incident mở là ổn định:** bỏ qua recurrence và incident đã resolved nhưng chưa xác minh.
- **Chuyển action mà không có owner:** backlog mất người chịu trách nhiệm sau khi channel hypercare đóng.
- **Không kiểm tra on-call độc lập:** mọi việc vẫn do release engineer xử lý.
- **Tắt alert để giảm noise:** làm mất detection thay vì sửa rule.
- **Không xác minh runbook:** tài liệu tồn tại nhưng link, quyền hoặc lệnh đã cũ.
- **Không xem capacity và dependency:** service ổn định ở tải thấp nhưng lỗi khi peak.
- **Risk acceptance không có expiry:** exception tồn tại vô thời hạn.
- **Không có re-entry trigger:** dịch vụ suy giảm sau exit nhưng không ai biết khi nào gọi lại specialist.
- **Đóng hypercare channel quá sớm:** open incident và action chưa được chuyển sang system of record.
- **Không ghi effective time:** operations và engineering hiểu khác nhau về thời điểm đổi trách nhiệm.

## Bằng chứng cần có trong Operational Readiness Review

Người rà soát nên xác minh:

- Hypercare có scope, start time, owner, cadence và planned review.
- Exit criteria được thống nhất trước khi bắt đầu và phản ánh criticality/SLO.
- Observation window đủ đại diện cho traffic và chu kỳ nghiệp vụ.
- SLI/SLO, business outcome, capacity và dependency có evidence theo thời gian.
- Incident/defect được phân loại theo severity, recurrence và residual impact.
- Không có hard blocker chưa được xử lý hoặc chấp nhận đúng thẩm quyền.
- Monitoring, alert routing, test page, ACK và escalation được xác minh.
- Operations chứng minh khả năng triage bằng tabletop, shadow hoặc reverse-shadow.
- Runbook, dashboard, contact, access và dependency map đúng phiên bản.
- Backup/restore/failover evidence còn đại diện cho topology và dữ liệu hiện tại.
- Open risk/action có owner, due date, workaround, verifier và disposition.
- Risk acceptance có authority, compensating control, expiry và review trigger.
- Exit decision nêu rõ outcome, scope, conditions, effective time và approver.
- BAU support model xác định L1/L2/L3, on-call và engineering escalation.
- Có trigger và quy trình re-entry khi incident hoặc SLO suy giảm.
- Evidence index có source, timestamp, scope và version truy xuất được.

Nếu chưa chứng minh được operations có thể nhận alert, xử lý bước đầu hoặc gọi đúng escalation, hypercare chưa đủ điều kiện kết thúc. Nếu service chưa ổn định theo SLO hoặc còn risk critical không có mitigation, cần gia hạn hoặc đưa ra quyết định no-exit theo thẩm quyền.

## Duy trì trách nhiệm sau khi hypercare kết thúc

Service owner tiếp tục accountable về sức khỏe, SLO và lifecycle của service. Operations/on-call chịu trách nhiệm monitoring và incident triage theo support model. Engineering giữ vai trò L3 và xử lý defect theo SLA/escalation đã thỏa thuận. Business owner theo dõi outcome nghiệp vụ và chấp nhận impact thuộc thẩm quyền. Risk owner tiếp tục theo dõi residual risk; action owner hoàn thành các nghĩa vụ đã chuyển sang BAU; operations lead xác nhận roster, runbook và dashboard còn hiệu lực.

Sau exit, review các trigger đã ghi, theo dõi action quá hạn và kiểm tra incident có liên quan release. Khi có thay đổi lớn về kiến trúc, dependency, traffic, SLO, ownership hoặc support model, đánh giá lại exit assumptions. Nếu một trigger re-entry xảy ra, mở incident/escalation và quyết định mức hỗ trợ cần thiết; không mặc định nhóm triển khai cũ vẫn đang theo dõi.

Đặt điều kiện kết thúc hỗ trợ tăng cường giúp hypercare kết thúc dựa trên bằng chứng và trách nhiệm rõ ràng. Khi dịch vụ ổn định trong cửa sổ đại diện, monitoring hoạt động, nhóm vận hành chứng minh được năng lực, risk/action còn mở có disposition và decision authority xác nhận effective time, service có thể chuyển sang BAU mà vẫn giữ được đường escalation và khả năng mở lại hỗ trợ khi điều kiện thay đổi.
