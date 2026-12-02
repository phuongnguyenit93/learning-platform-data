# Chuẩn bị hồ sơ sự cố và thu thập góc nhìn từ người tham gia

**Chuẩn bị hồ sơ sự cố** là quá trình thu thập, bảo toàn, tổ chức và đánh giá bằng chứng từ các nguồn liên quan. **Thu thập góc nhìn từ người tham gia** là quá trình tìm hiểu họ đã quan sát, hiểu, quyết định và hành động như thế nào trong bối cảnh thực tế. Hai phần bổ trợ nhau: evidence giúp kiểm tra điều gì đã xảy ra; góc nhìn con người giúp hiểu tại sao một lựa chọn có vẻ hợp lý vào thời điểm đó, điều gì khó khăn và tín hiệu nào đã thiếu.

Bài **“Chuẩn bị hồ sơ sự cố và thu thập góc nhìn từ người tham gia”** thuộc chương **Phân tích sau sự cố**, module **DEVOPS_INCIDENT_MANAGEMENT**. Bài hướng dẫn xác định phạm vi hồ sơ, bảo toàn log/metric/trace/audit, tái dựng timeline và impact, phỏng vấn theo vai trò, xử lý khác biệt giữa lời kể và telemetry, quản lý dữ liệu nhạy cảm, chuẩn bị buổi review và biến evidence thành báo cáo có thể kiểm chứng.

> **Nguyên tắc:** Thu thập đủ bằng chứng để trả lời câu hỏi quan trọng, bảo toàn nguồn gốc và giới hạn truy cập; lắng nghe người tham gia để hiểu bối cảnh chứ không dùng lời kể để quy lỗi. Phân biệt rõ fact, recollection, inference và unknown.

Các ví dụ, thời gian và vai trò trong bài là minh họa. Quy trình lưu trữ, retention, quyền truy cập và xử lý evidence thực tế phải tuân theo chính sách của tổ chức, đặc biệt với security incident, PII, dữ liệu thanh toán và nghĩa vụ pháp lý.

## 1. Kết quả học tập

Sau bài này, bạn có thể:
- Xác định mục tiêu, phạm vi và thành phần của incident evidence dossier.
- Lập danh mục nguồn dữ liệu cần thu thập theo câu hỏi điều tra.
- Bảo toàn log, metric, trace, audit, deployment records, chat và customer evidence đúng cách.
- Ghi provenance, timestamp, timezone, query, scope, freshness và confidence.
- Tái dựng timeline bằng nhiều nguồn, đồng thời giữ lại khoảng bất định.
- Định lượng customer/business/data impact với mẫu số và giới hạn rõ.
- Lập bản đồ người tham gia và thu thập góc nhìn theo vai trò.
- Chuẩn bị câu hỏi phỏng vấn mở, không dẫn dắt và không đổ lỗi.
- Phân biệt điều người tham gia nhớ, điều họ suy luận và điều evidence xác nhận.
- Xử lý bất đồng, ký ức không đầy đủ và thông tin mâu thuẫn.
- Tổ chức buổi review hiệu quả, bảo vệ dữ liệu nhạy cảm và duy trì psychological safety.
- Tạo hồ sơ có thể truy vết, cập nhật được và hỗ trợ action items sau postmortem.
## 2. Hồ sơ sự cố là gì?

Incident dossier là tập hợp có tổ chức các bản ghi và liên kết evidence cần thiết để hiểu incident. Nó không phải bản sao toàn bộ log hoặc toàn bộ cuộc trò chuyện. Một hồ sơ tốt có cấu trúc, nguồn, phạm vi, thời gian và mục đích của từng thành phần.

### 2.1. Các lớp thông tin

| Lớp | Nội dung | Câu hỏi được hỗ trợ |
|---|---|---|
| **Incident context** | ID, service, severity, scope, owner, trạng thái | Đang xem xét sự kiện nào? |
| **Impact evidence** | SLI, traffic, user/tenant, transaction, support | Ai hoặc điều gì bị ảnh hưởng? |
| **Event evidence** | Logs, metrics, traces, alerts, audit | Hệ thống đã làm gì và khi nào? |
| **Change evidence** | Commit, artifact, config, deploy, flag, routing | Điều gì thay đổi trong cửa sổ incident? |
| **Decision evidence** | Decision log, approvals, bridge notes | Đội biết gì và quyết định gì lúc đó? |
| **Human perspectives** | Phỏng vấn responders, support, owner, vendor | Bối cảnh và giới hạn nào ảnh hưởng quyết định? |
| **Recovery evidence** | Rollback, failover, reconciliation, validation | Điều gì xác nhận dịch vụ/dữ liệu đã phục hồi? |
| **Residual work** | Pending transactions, customer cases, follow-up | Điều gì vẫn còn tồn và ai sở hữu? |

### 2.2. Dossier cần trả lời câu hỏi, không phải tích lũy dữ liệu

Trước khi tải một lượng lớn log, hãy hỏi:
- Câu hỏi nào cần được trả lời?
- Nguồn nào có thể xác minh?
- Khoảng thời gian và phạm vi nào cần?
- Ai được phép truy cập?
- Dữ liệu có thể tự hết hạn hoặc bị xoay vòng không?
- Có cần snapshot/export trước khi mất?
- Kết quả sẽ được liên kết vào report ra sao?

Nếu không có mục đích rõ, dữ liệu thừa làm tăng chi phí, rủi ro riêng tư và khó tìm evidence quan trọng.

## 3. Mục tiêu và phạm vi hồ sơ

### 3.1. Bắt đầu bằng incident scope

Ghi:
- Incident ID và tiêu đề.
- Service, environment, region, tenant/cohort.
- Severity và các lần thay đổi severity.
- Impact window ước tính.
- Detection, mitigation, restoration và resolution timestamps.
- Incident Commander, technical lead, scribe và workstreams.
- Related changes, deployments, dependencies và external providers.
- Residual work tại thời điểm lập hồ sơ.

### 3.2. Chọn cửa sổ thời gian có căn cứ

Không chỉ lấy khoảng từ alert fired tới incident closed. Có thể cần:
- Baseline trước thay đổi hoặc trước symptom.
- Last known good.
- Khoảng propagation/cache/retry.
- Batch/queue cycle.
- Customer report xuất hiện trước alert.
- Thời gian data reconciliation sau khi dịch vụ đã restored.

Mở rộng cửa sổ theo failure mode và retention. Ghi rõ tại sao chọn khoảng đó.

### 3.3. Phạm vi phải theo user journey và dependency

Một incident ở checkout có thể liên quan identity, payment provider, database, queue, routing và client. Hồ sơ cần phản ánh các thành phần có quan hệ tới tác động. Tuy nhiên, không kéo mọi hệ thống liên quan vào scope nếu không có câu hỏi hoặc bằng chứng phù hợp.

### 3.4. Ghi rõ điều chưa nằm trong phạm vi

Ví dụ:
- Security investigation đang ở kho restricted.
- Provider chưa cung cấp audit details.
- Customer impact theo tenant chưa định lượng được.
- Một số log đã hết retention trước khi snapshot.

Nêu giới hạn để người đọc không hiểu nhầm rằng dossier bao quát mọi thứ.

## 4. Lập evidence collection plan

Evidence collection plan giúp tránh thu thập ngẫu nhiên và đảm bảo nguồn quan trọng không bị bỏ sót.

### 4.1. Ma trận câu hỏi – nguồn – owner

| Câu hỏi | Nguồn tiềm năng | Owner thu thập |
|---|---|---|
| Impact bắt đầu khi nào? | Business SLI, synthetic, access log, support ticket | SRE/Support |
| Bản deploy nào đang chạy? | CI/CD, registry, orchestrator, audit | Release/Platform |
| Config nào effective? | Config service, runtime inventory, process telemetry | Platform/Service |
| Dependency có suy giảm? | Provider status, traces, network metrics | Dependency owner |
| Giao dịch nào chưa rõ? | Ledger, provider reconciliation, queue/event store | Data/Domain |
| Alert có hoạt động? | Alert history, paging, silence/route config | Observability |
| Đội đã quyết định gì? | Incident timeline, bridge notes, decision log | IC/Scribe |
| Khách hàng báo gì? | Support/CRM/customer communications | Support/Business |
| Mitigation có hiệu quả? | Change ledger và post-action metrics | Technical Lead |
| Còn rủi ro gì? | Residual register, security/data follow-up | Service/Security/Data |

### 4.2. Ưu tiên nguồn có thẩm quyền

Ví dụ:
- Deployment audit là nguồn tốt cho thời điểm pipeline ghi nhận deploy.
- Runtime inventory giúp xác minh artifact thực tế đang chạy.
- Git commit cho biết desired source state, không tự chứng minh effective state.
- Ledger/provider record có thể có thẩm quyền hơn HTTP log cho kết quả thanh toán.
- Paging history cho biết alert đã gửi/acknowledge, không nhất thiết chứng minh người trực đã hiểu symptom.

Không có một nguồn duy nhất là chân lý cho mọi câu hỏi.

### 4.3. Thu thập theo thứ tự ưu tiên

1. Evidence dễ mất: ephemeral logs, trace samples, in-memory state, chat/bridge notes theo retention.
2. Audit và change records có thể truy vết.
3. Metrics, SLI, dashboard snapshots và query definitions.
4. Data/customer impact và reconciliation.
5. Interviews và recollections.
6. External/provider evidence.
7. Các tài liệu nền cần thiết để giải thích hệ thống.

Thứ tự cụ thể phụ thuộc retention và security requirements. Không trì hoãn ứng phó để thu thập evidence.

## 5. Bảo toàn evidence và provenance

Một bản ghi chỉ hữu ích khi biết nó đến từ đâu, được lấy lúc nào, đã bị biến đổi ra sao và có thể tin đến mức nào.

### 5.1. Metadata tối thiểu

Mỗi evidence item nên ghi:
- Evidence ID.
- Tên/mô tả ngắn.
- Nguồn hệ thống hoặc người cung cấp.
- Owner thu thập.
- Event time và collection time.
- Timezone/clock source.
- Query/filter/scope.
- Environment/service/region/cohort.
- Freshness/retention.
- Original location hoặc secure reference.
- Transform/redaction đã thực hiện.
- Confidence/known limitations.

### 5.2. Event time và collection time

Hai mốc này khác nhau:
- **Event time:** sự kiện xảy ra theo đồng hồ nguồn.
- **Collection time:** thời điểm evidence được truy xuất hoặc export.

Một log có thể đến muộn do ingestion lag. Một người có thể kể lại sự kiện lúc 10:00 nhưng chỉ được phỏng vấn hai ngày sau. Ghi riêng các mốc để tránh nhầm thứ tự.

### 5.3. Clock skew và timezone

- Ghi timezone rõ, ưu tiên UTC trong timeline tổng hợp.
- Giữ timestamp gốc khi export.
- Ghi nguồn đồng hồ và độ chính xác nếu biết.
- Xem xét clock skew giữa host, provider, browser và client.
- Không tự điều chỉnh timestamp gốc; nếu chuẩn hóa, lưu giá trị gốc và phương pháp chuyển đổi.

### 5.4. Không làm thay đổi evidence gốc

- Giữ bản gốc ở kho được kiểm soát.
- Tạo bản redacted/normalized riêng cho phân tích.
- Ghi query và transform.
- Không chỉnh sửa audit record.
- Nếu thêm annotation, lưu riêng và liên kết tới bản gốc.
- Dùng hash/checksum nếu quy trình evidence integrity yêu cầu.
- Kiểm soát quyền đọc/tải/xuất.

### 5.5. Chain of custody khi cần

Với security/legal/forensic investigation, có thể cần chain of custody nghiêm ngặt:
- Ai thu thập?
- Thu thập từ thiết bị/hệ thống nào?
- Khi nào và bằng công cụ gì?
- Ai đã truy cập/chuyển giao?
- Bản gốc được lưu ở đâu?
- Hash/checksum và audit trail?
- Có redaction hoặc transform nào?

## 6. Danh mục nguồn evidence kỹ thuật

### 6.1. Logs

Có thể thu thập:
- Application/service logs.
- Access/error logs.
- Database audit/slow query logs.
- Worker/queue/consumer logs.
- Load balancer/API gateway logs.
- Authentication/authorization logs.
- Provider/client SDK logs.
- Deployment/controller logs.

Ghi rõ sampling, retention, redaction, clock source và query. Log bị sample không đại diện toàn bộ traffic.

### 6.2. Metrics và SLI

- Request/transaction volume.
- Good events, failed events và eligible events.
- Error rate theo loại lỗi.
- Latency p50/p95/p99.
- Saturation, CPU/memory/connection pool.
- Queue age, backlog, retry, DLQ.
- Provider latency/error.
- Data invariant/duplicate/missing counts.
- SLI theo region, tenant, client version và release.

Ghi cả metric definition, denominator, labels, aggregation window và missing data.

### 6.3. Traces và dependency maps

- Trace ID/span ID.
- Parent/child dependency.
- Timing và retries.
- Provider response.
- Sampling rate và dropped spans.
- Correlation IDs có thể liên kết tới transaction ID đã mask.

Trace sampling có thể bỏ lỡ request lỗi hiếm. Không kết luận không có lỗi chỉ vì không tìm thấy trace.

### 6.4. Deployment và configuration

- Commit/build/artifact digest.
- Pipeline stage và approval.
- Deployment start/finish/partial apply.
- Runtime version theo instance.
- Config revision và effective value.
- Feature flag targeting/effective exposure.
- Routing/DNS/WAF/IAM change.
- GitOps/IaC controller status và drift.

### 6.5. Data và messaging

- Transaction state và ledger.
- Database audit/checkpoint.
- Queue offset, message ID, DLQ.
- Retry/replay history.
- Idempotency keys đã mask.
- Replication lag/failover.
- Schema version và migration status.
- Reconciliation result và business invariants.

Không sao chép raw payment details hoặc PII vào dossier phổ thông. Dùng aggregate, masked identifiers và secure reference.

### 6.6. Alerting và communication

- Alert rule/version, threshold, silence.
- Fired/acknowledged/resolved events.
- Paging delivery và escalation.
- Incident bridge/chat timestamps.
- Status page/customer update.
- Internal stakeholder updates.
- Vendor/provider ticket references.

Chat không phải audit source hoàn hảo; người dùng có thể edit/delete, đồng hồ và thread context có thể khác. Ghi link và metadata, không chỉ paste đoạn trích.

## 7. Thu thập customer và business impact

Impact evidence cần cho biết điều gì xảy ra với người dùng và hoạt động nghiệp vụ, không chỉ trạng thái server.

### 7.1. Định lượng đúng

Ghi:
- Eligible requests/transactions.
- Good events.
- Failed/abandoned events.
- Unknown/pending outcomes.
- Affected users/tenants/cohorts.
- Region/client versions.
- Thời lượng và khoảng bất định.
- Support tickets/customer reports.
- Refund/compensation hoặc remediation.

Ví dụ 10.000 lỗi không đủ nếu không biết tổng số request là bao nhiêu, có duplicate không và một user có thể tạo nhiều request hay không.

### 7.2. Phân biệt symptom và business outcome

HTTP 200 không đảm bảo thanh toán chỉ bị tính một lần. HTTP 500 không chứng minh giao dịch chưa commit. Cần đối chiếu business source of truth, transaction state và external side effects.

### 7.3. Ghi impact theo cohort

Một global SLI tốt có thể che một tenant hoặc region bị lỗi toàn bộ. Dùng segmentation phù hợp nhưng tránh đưa danh tính khách hàng vào report phổ thông.

### 7.4. Ghi residual impact

Dịch vụ có thể restored cho giao dịch mới nhưng còn:
- Pending/UNKNOWN transactions.
- Duplicate/missing records.
- Queue backlog.
- Customer support cases.
- Security follow-up.
- Data repair hoặc reconciliation.

Mỗi residual item cần owner, trạng thái, nguồn sự thật và checkpoint.

## 8. Bản đồ người tham gia và góc nhìn cần thu thập

Không phải ai cũng thấy cùng một incident. Lập stakeholder map để biết cần hỏi ai về phần nào.

| Nhóm/role | Góc nhìn quan trọng |
|---|---|
| Incident Commander | Severity, decision points, coordination, escalation |
| Scribe | Timeline, decision/change log, thông tin được ghi nhận |
| Primary on-call | Alert, symptom, công cụ và lựa chọn đầu tiên |
| Technical responders | Logs/traces, giả thuyết, mitigation, side effects |
| Service owner | Kiến trúc, dependency, SLO và residual risk |
| Platform/release | Deploy, config, pipeline, runtime state |
| SRE/Observability | Alert quality, SLI, telemetry và detection |
| Data/domain owner | Transaction, ledger, migration, queue, invariants |
| Security/privacy | Access, exposure, evidence restrictions |
| Support/customer success | User reports, affected cohorts, communication |
| Business/product | Business process, priority và customer impact |
| Vendor/provider | External service events, status và evidence |

### 8.1. Mời theo knowledge gap

Nếu câu hỏi là khi nào config thực sự effective, cần platform/config owner. Nếu câu hỏi là giao dịch đã commit chưa, cần data/domain owner. Không mời mọi người vào mọi interview.

### 8.2. Bao gồm người trực tiếp thực hiện và người nhận tác động

Quản lý có thể biết quyết định được phê duyệt; người trực tiếp thao tác biết giao diện hiển thị gì. Support có thể biết khách hàng trải nghiệm khác với SLI. Thu thập cả góc nhìn để tránh chỉ nghe người có chức danh cao.

### 8.3. Xác định người không nên tham gia phiên chung

Với security investigation, HR matter hoặc thông tin restricted, có thể cần phỏng vấn riêng, nhóm nhỏ và quyền hạn đặc biệt. Không ép chia sẻ nội dung không được phép vào buổi postmortem chung.

## 9. Phân biệt các loại thông tin từ người tham gia

Khi ghi phỏng vấn, hãy phân loại:

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| **Observation** | Điều người đó trực tiếp thấy/nghe | Dashboard hiển thị retry count tăng |
| **Action** | Việc người đó đã làm | Tôi pause promotion lúc 09:18 |
| **Expectation** | Điều họ dự đoán sẽ xảy ra | Tôi kỳ vọng traffic ngừng vào canary |
| **Interpretation** | Cách họ hiểu sự kiện | Tôi nghĩ provider đang lỗi |
| **Recollection** | Điều họ nhớ lại sau đó | Tôi nhớ alert đến trước support call |
| **Inference** | Kết luận suy ra từ nhiều thông tin | Có thể config chưa propagate |
| **Unknown** | Điều chưa biết hoặc không nhớ | Tôi không biết transaction đã commit chưa |

Không ghi một inference như fact. Nếu người tham gia nói provider outage gây incident, hãy hỏi evidence nào họ có lúc đó và ghi rõ đây là interpretation cho tới khi xác minh.

## 10. Chuẩn bị và tiến hành interview

### 10.1. Chọn hình thức

- **1:1 interview:** hữu ích khi cần hiểu bối cảnh cá nhân hoặc chủ đề nhạy cảm.
- **Small-group walkthrough:** phù hợp để tái dựng một workstream có nhiều người phối hợp.
- **Timeline workshop:** mọi người cùng đối chiếu mốc và evidence.
- **Written reflection:** giúp người tham gia ở nhiều múi giờ chuẩn bị trước.
- **Domain review:** làm rõ dữ liệu, security, provider hoặc platform-specific details.

Có thể kết hợp các hình thức. Tránh để người có chức danh cao định hình câu chuyện trước khi người trực tiếp thao tác được chia sẻ.

### 10.2. Gửi lời mời phỏng vấn

Nêu:
- Mục đích học hỏi.
- Incident và khoảng thời gian liên quan.
- Vì sao cần góc nhìn của người đó.
- Thời lượng và hình thức.
- Cách dùng ghi chú/recording.
- Quyền truy cập và giới hạn chia sẻ.
- Người liên hệ nếu có nội dung nhạy cảm.
- Không cần chuẩn bị câu trả lời hoàn hảo.

### 10.3. Bắt đầu bằng câu hỏi mở

- Bạn có thể kể lại phần sự kiện bạn trực tiếp tham gia?
- Điều gì là tín hiệu đầu tiên bạn nhận thấy?
- Bạn đang nhìn vào công cụ hoặc thông tin nào?
- Bạn nghĩ hệ thống đang ở trạng thái gì lúc đó?
- Bạn đã cân nhắc lựa chọn nào?
- Điều gì khiến bạn chọn hành động đó?
- Bạn kỳ vọng điều gì sẽ xảy ra?
- Kết quả quan sát được là gì?
- Điều gì khó nhất hoặc thiếu nhất?
- Có điều gì chúng tôi chưa hỏi nhưng cần hiểu?

### 10.4. Tránh câu hỏi dẫn dắt

Thay vì hỏi bạn biết rollback sẽ gây mất dữ liệu đúng không, hỏi:
- Lúc đó bạn hiểu trạng thái schema/data như thế nào?
- Bạn có thông tin gì về rollback compatibility?
- Những lựa chọn nào có sẵn?
- Điều gì khiến rollback được cân nhắc hoặc loại bỏ?

Thay vì hỏi tại sao bạn không gọi Security, hỏi:
- Khi nào bạn nhận thấy vấn đề có thể liên quan security?
- Kênh escalation nào bạn biết và có thể truy cập?
- Điều gì cản trở hoặc thúc đẩy việc liên hệ?

### 10.5. Hỏi theo thời điểm

Đặt câu hỏi bạn biết gì lúc đó trước khi chia sẻ thông tin phát hiện sau incident. Điều này giảm hindsight bias và giúp hiểu quyết định trong bối cảnh thật.
## 11. Phỏng vấn theo vai trò

### 11.1. Incident Commander

- Khi nào bạn nhận ra đây là incident?
- Severity được chọn dựa trên tín hiệu nào?
- Ai được chỉ định làm technical lead, scribe và workstream owner?
- Những quyết định quan trọng nhất là gì?
- Có thời điểm nào thông tin giữa các nhóm mâu thuẫn?
- Bạn biết gì về impact và residual risk ở từng checkpoint?
- Có quyết định nào bị trì hoãn vì thiếu authority hoặc evidence?
- Handoff/closure được xác nhận ra sao?

### 11.2. On-call và technical responders

- Alert đầu tiên xuất hiện ở đâu và hiển thị nội dung gì?
- Dashboard/log/trace nào được mở đầu tiên?
- Giả thuyết ban đầu là gì, vì sao?
- Những thao tác nào đã thực hiện, theo thứ tự nào?
- Có lệnh hoặc thay đổi nào apply một phần?
- Sau mỗi thao tác, bạn kiểm tra tín hiệu nào?
- Điều gì làm bạn thay đổi giả thuyết?
- Công cụ/runbook nào hữu ích hoặc gây khó?

### 11.3. Platform và release owner

- Artifact/config nào được deploy và ở scope nào?
- Desired, observed và effective state có khác nhau?
- Pipeline có queued/partial jobs không?
- Approval và change ledger thể hiện điều gì?
- Rollback hoặc GitOps reconcile có rủi ro gì?
- Có manual override, feature flag hoặc routing change nào?
- Làm sao xác nhận mọi instance đã nhận trạng thái mong muốn?

### 11.4. SRE và observability

- Alert nào fire, alert nào không fire?
- Metric có sample, denominator và label phù hợp?
- Dashboard có stale/missing telemetry không?
- Synthetic check có đi qua hành trình thật?
- Detection delay được ước tính ra sao?
- Có silence/threshold thay đổi trong incident?
- Điều gì giúp phân biệt symptom với business impact?

### 11.5. Data/domain owner

- Transaction nào đã commit, pending hoặc UNKNOWN?
- Nguồn sự thật cho từng trạng thái là gì?
- Queue/replay/retry có thể tạo duplicate side effect?
- Có migration/checkpoint hoặc partial write?
- Business invariants nào bị vi phạm?
- Data repair đã được kiểm chứng bằng cách nào?
- Residual records còn ai sở hữu?

### 11.6. Support và business liaison

- Khách hàng báo triệu chứng gì và vào thời điểm nào?
- Có nhóm user/tenant nào bị ảnh hưởng khác biệt?
- Thông báo nội bộ/khách hàng có rõ ràng?
- Câu hỏi nào support không thể trả lời?
- Hướng dẫn workaround có gây side effect?
- Còn case nào cần follow-up?

### 11.7. Security và privacy

- Tín hiệu đầu tiên nào khiến incident được xem là security-related?
- Quyền truy cập và audit có đủ không?
- Có exception hoặc break-glass access?
- Evidence nào bị hạn chế chia sẻ?
- Có nghĩa vụ notification hoặc retention?
- Kiểm soát nào cần phục hồi hoặc xác minh?

## 12. Ghi nhận interview và xác minh lời kể

### 12.1. Mẫu interview note

| Trường | Nội dung |
|---|---|
| Interview ID | Mã tham chiếu |
| Người/role | Người tham gia và vai trò trong incident |
| Interviewer | Facilitator/người ghi nhận |
| Thời gian | Ngày, giờ, timezone |
| Scope | Workstream và khoảng thời gian |
| Observation | Điều người đó trực tiếp thấy |
| Action | Điều người đó thực hiện |
| Expectation | Điều họ dự kiến |
| Interpretation | Cách họ hiểu lúc đó |
| Evidence links | Nguồn có thể xác minh |
| Unknowns | Điều chưa nhớ/chưa biết |
| Follow-up | Câu hỏi, owner và hạn xác minh |
| Sharing level | Quyền truy cập/giới hạn sử dụng |

### 12.2. Ghi lời kể bằng ngôn ngữ trung tính

Ví dụ ghi nhận:
- Responder cho biết dashboard hiển thị retry count tăng tại thời điểm họ nhận alert.
- Responder nhớ đã pause promotion sau khi trao đổi với Release Owner; timestamp cần đối chiếu pipeline audit.
- Người tham gia suy đoán provider latency là yếu tố góp phần; chưa có evidence xác nhận quan hệ nhân quả.

Tránh viết responder đã hiểu sai nếu evidence chỉ cho thấy họ có một giả thuyết khác.

### 12.3. Không ghi âm mặc định

Nếu muốn ghi âm:
- Thông báo mục đích và xin consent theo policy.
- Xác định ai được truy cập.
- Ghi thời hạn lưu và cách xóa.
- Không ghi nội dung restricted nếu chưa được phép.
- Cho phép người tham gia đề nghị ghi chú thay vì recording khi policy cho phép.

### 12.4. Xác minh ghi chú

Có thể gửi bản tóm tắt cho người tham gia xác nhận tính chính xác của phần họ cung cấp. Mục đích là sửa sai về fact/recollection, không trao quyền phủ quyết kết luận dựa trên evidence khác. Ghi lại điểm bất đồng thay vì âm thầm sửa.

## 13. Xử lý thông tin mâu thuẫn và bất đồng

### 13.1. Các nguồn có thể khác nhau mà không nguồn nào cố ý sai

- Dashboard tổng hợp theo event time, log theo ingestion time.
- Người trực nhớ lúc nhận alert, paging system ghi lúc gửi.
- Git ghi desired state, runtime inventory ghi observed state.
- Customer report mô tả symptom, ledger ghi transaction outcome.
- Hai responders nhìn hai region hoặc hai cohort khác nhau.

Trước khi kết luận, xác định scope, clock, aggregation và semantics của từng nguồn.

### 13.2. Bảng đối chiếu bất đồng

| Câu hỏi | Nguồn A | Nguồn B | Cách xác minh |
|---|---|---|---|
| Alert lúc nào? | On-call nhớ 09:05 | Paging audit 09:07 | Phân biệt fired, delivered và acknowledged |
| Config đã đổi chưa? | Git commit mới | Runtime vẫn revision cũ | Đối chiếu controller và effective value |
| Giao dịch thành công? | HTTP 200 | Ledger UNKNOWN | Xác minh provider/ledger source of truth |
| Traffic đã shift? | Bridge note nói hoàn tất | Router audit chỉ 70% | Kiểm tra route theo region/instance |

### 13.3. Ghi bất đồng có cấu trúc

Ghi:
- Câu hỏi đang bất đồng.
- Mỗi nguồn và phạm vi.
- Độ tin cậy/giới hạn.
- Bằng chứng cần thêm.
- Người chịu trách nhiệm xác minh.
- Thời điểm cập nhật.

### 13.4. Không ép đồng thuận

Nếu chưa thể giải quyết:
- Ghi cả hai giả thuyết.
- Nêu điều kiện có thể phân biệt.
- Đánh giá ảnh hưởng tới kết luận/action.
- Đặt owner cho investigation bổ sung.
- Cập nhật report khi có evidence mới.

Facilitator không cần chọn một lời kể chỉ vì người nói có chức danh cao hơn.

## 14. Hạn chế thiên lệch khi thu thập góc nhìn

### 14.1. Hindsight bias

Sau khi biết kết quả, một quyết định trước đó có thể trông hiển nhiên là sai. Hỏi người tham gia đã biết gì tại thời điểm đó, không đưa thông tin phát hiện sau này vào câu hỏi đầu tiên.

### 14.2. Availability bias

Sự kiện nổi bật hoặc người nói nhiều dễ chiếm ưu thế. Dùng timeline, audit và interview theo vai trò để cân bằng.

### 14.3. Authority bias

Người có chức danh cao có thể làm người khác ngại phản biện. Facilitator nên mời responders chia sẻ trước, ghi bất đồng và hỏi evidence.

### 14.4. Confirmation bias

Khi đã có giả thuyết ban đầu, nhóm dễ chỉ tìm dữ liệu ủng hộ. Với mỗi giả thuyết, hỏi:
- Evidence nào ủng hộ?
- Evidence nào phản bác?
- Điều gì sẽ khiến giả thuyết này sai?
- Có cách giải thích khác không?

### 14.5. Memory reconstruction

Ký ức thay đổi khi người tham gia đọc chat, nghe người khác kể hoặc xem dashboard sau incident. Ghi rõ lời kể được đưa ra trước hay sau khi họ xem evidence chung.

## 15. Bảo mật, riêng tư và quyền truy cập dossier

- Không đưa secret, password, token, session cookie hoặc private key vào report.
- Không sao chép PII/payment details nếu aggregate hoặc masked identifier đủ dùng.
- Dùng secure links có phân quyền thay vì đính kèm raw exports.
- Tách evidence security-restricted khỏi dossier phổ thông.
- Ghi ai được phép truy cập, tải hoặc redaction.
- Lưu trữ theo retention/legal hold policy.
- Không chia sẻ recording/interview notes ra ngoài mục đích đã thông báo.
- Nếu phát hiện secret bị lộ trong evidence, xử lý theo security procedure và đánh giá rotation/revocation.
- Không tự ý xóa evidence cần bảo toàn; phối hợp owner/security/legal theo policy.

### 15.1. Phân tầng tài liệu

| Tầng | Nội dung | Quyền truy cập |
|---|---|---|
| **General learning** | Summary, lessons, actions đã redact | Nhóm kỹ thuật liên quan |
| **Incident working dossier** | Timeline, query, technical evidence links | Responders, service owners, facilitator |
| **Restricted evidence** | Security logs, PII, payment detail, forensic material | Người được ủy quyền |
| **External summary** | Customer-facing impact và remediation | Theo approval/comms policy |
## 16. Đối chiếu và tam giác hóa evidence

Triangulation là kiểm tra một sự kiện bằng nhiều nguồn độc lập hoặc có semantics khác nhau. Mục tiêu là tăng độ tin cậy và phát hiện giới hạn của từng nguồn.

### 16.1. Quy trình đối chiếu

1. Viết câu hỏi cụ thể, ví dụ config đã effective ở bao nhiêu instance lúc 09:20?
2. Xác định nguồn có thẩm quyền cho desired, observed và effective state.
3. Chuẩn hóa timezone và khoảng thời gian mà không sửa timestamp gốc.
4. Đối chiếu scope: service, region, tenant, version và instance.
5. Kiểm tra sampling, ingestion lag, missing labels và retention.
6. Ghi kết quả, mức confidence và phần còn unknown.
7. Giao owner cho khoảng trống cần xác minh.

### 16.2. Ví dụ tam giác hóa

| Câu hỏi | Nguồn 1 | Nguồn 2 | Nguồn 3 | Kết luận tạm |
|---|---|---|---|---|
| Release bắt đầu lúc nào? | CI/CD audit | Orchestrator event | Runtime version inventory | Ghi riêng start, rollout và effective time |
| Alert tới on-call khi nào? | Alert event | Paging delivery | Responder recollection | Phân biệt fired, delivered, acknowledged và noticed |
| Traffic đã shift chưa? | Router config | Load balancer metrics | Region SLI | Xác minh effective exposure theo vùng |
| Payment đã commit? | API response | Ledger | Provider reconciliation | Ledger/provider authoritative theo semantics |

### 16.3. Đánh giá độ tin cậy

Có thể dùng nhãn đơn giản:
- **High:** nguồn có thẩm quyền, scope rõ, timestamp đáng tin và được xác minh độc lập.
- **Medium:** nguồn phù hợp nhưng có sampling, lag hoặc giới hạn phạm vi.
- **Low:** lời kể nhớ lại, dashboard tổng hợp thiếu phân đoạn hoặc dữ liệu không đầy đủ.
- **Unknown:** chưa đủ evidence để đưa ra kết luận.

Không biến confidence thành một con số chính xác giả tạo. Ghi lý do tại sao đánh giá như vậy.

## 17. Tái dựng timeline từ hồ sơ

### 17.1. Các mốc nên có

- Last known good.
- First observed symptom.
- Impact start ước tính.
- Alert fired, delivered và acknowledged.
- Human recognition.
- Incident declared và severity assigned.
- Incident Commander/technical lead assigned.
- Hypothesis và decision points.
- Change requested, approved, applied và effective.
- Mitigation verified.
- Impact reduced.
- Service restored theo từng scope.
- Data reconciliation/residual work.
- Communication và customer update.
- Incident downgraded/closed.

### 17.2. Mẫu timeline

| Thời gian UTC | Sự kiện | Nguồn | Confidence |
|---|---|---|---|
| 08:57 | Config revision 47 được apply | Deployment audit | High |
| 09:02 | Provider latency bắt đầu tăng | Metrics | Medium |
| 09:04 | Checkout success giảm ở region A | Business SLI | High |
| 09:06 | Alert được gửi | Alert history | High |
| 09:09 | On-call acknowledge | Paging system | High |
| 09:13 | Incident SEV2 được khai báo | Incident record | High |
| 09:18 | Retry policy được revert | Change ledger | High |
| 09:22 | Runtime nhận revision cũ ở 90% Pod | Runtime inventory | Medium |
| 09:31 | SLI bắt đầu phục hồi | Dashboard | High |
| 09:44 | Giao dịch mới ổn định, pending còn 74 | Domain reconciliation | High |

Các mốc chỉ minh họa.

### 17.3. Không gộp các mốc khác semantics

Deploy start không đồng nghĩa toàn bộ instance đã nhận bản mới. Alert fired không đồng nghĩa người trực đã nhìn thấy. Rollback requested không đồng nghĩa runtime đã quay về. Service restored không đồng nghĩa mọi giao dịch đã được đối soát.

### 17.4. Giữ khoảng bất định

Nếu chỉ biết impact bắt đầu trong khoảng 09:00–09:05, ghi khoảng đó và nguồn suy ra. Không tự chọn một timestamp chính xác chỉ để timeline gọn hơn.

## 18. Chất lượng và giới hạn evidence

### 18.1. Những câu hỏi cần đặt cho từng nguồn

- Nguồn có đo đúng điều ta đang hỏi không?
- Timestamp là event time hay ingestion time?
- Có sampling, aggregation hoặc dropped events?
- Có đủ denominator và labels không?
- Có khoảng trống do retention hoặc rotation?
- Query có thể được tái chạy không?
- Dữ liệu có bị transform/redact?
- Ai kiểm soát nguồn và quyền truy cập?

### 18.2. Dashboard không phải lúc nào cũng là bằng chứng gốc

Dashboard thường tổng hợp và có thể thay đổi query, timezone hoặc retention. Lưu query/definition và link tới metric/log gốc nếu có. Ghi rõ snapshot chỉ phản ánh trạng thái ở thời điểm chụp.

### 18.3. Missing data không có nghĩa không có sự kiện

Trace không có span có thể do sampling. Alert không có event có thể do route lỗi. Không có support ticket không chứng minh user không bị ảnh hưởng. Hãy ghi missing telemetry như một giới hạn hoặc control gap.

### 18.4. Evidence mới có thể thay đổi kết luận

Khi có provider report hoặc reconciliation mới:
- Ghi nguồn và ngày nhận.
- Đánh giá nó thay đổi kết luận nào.
- Giữ phiên bản trước để truy vết.
- Cập nhật causal model/action items nếu cần.
- Thông báo cho owner của report.
## 19. Điều phối timeline workshop

Timeline workshop phù hợp khi nhiều nhóm cùng tham gia và sự kiện có tương tác giữa deployment, data, dependency và response.

### 19.1. Trước workshop

- Facilitator gửi timeline sơ bộ và evidence links.
- Người tham gia kiểm tra phần thuộc phạm vi của mình.
- Đánh dấu điểm chưa rõ, mốc mâu thuẫn và giả thuyết.
- Không gửi một causal conclusion đã định sẵn.
- Xác định phần security/data restricted cần xử lý riêng.

### 19.2. Trong workshop

1. Bắt đầu bằng impact window và last known good.
2. Đặt các sự kiện theo event time, ghi timezone và confidence.
3. Tách system event, human observation, decision và action.
4. Đối chiếu từng mốc với nguồn.
5. Ghi bất đồng thay vì xóa một lời kể.
6. Gắn câu hỏi chưa giải quyết với owner.
7. Chốt các khoảng thời gian/impact đã đủ tin cậy.

### 19.3. Sau workshop

- Scribe cập nhật timeline và evidence index.
- Facilitator gửi phần ghi nhận liên quan để kiểm tra fact.
- Owner xác minh các unknowns.
- Report owner cập nhật causal analysis và residual work.
- Không thay đổi audit source hoặc xóa lời kể khác biệt.

## 20. Tổ chức hồ sơ để người khác có thể dùng

Một cấu trúc dossier đơn giản:

~~~text
INC-2026-042/
  README.md                 # scope, owner, access, index
  incident-record.md        # metadata and state changes
  impact/
    sli-summary.md
    customer-impact.md
    data-reconciliation.md
  timeline/
    timeline.csv
    decision-log.md
    change-ledger.md
  evidence-index.yml
  technical/
    deployment-links.md
    observability-links.md
    dependency-status.md
  interviews/
    interview-index.md
    restricted/             # access-controlled, if permitted
  analysis/
    hypotheses.md
    open-questions.md
  residuals/
    follow-up-register.md
  report/
    postmortem.md
~~~

Đây là ví dụ bố cục. Dùng kho và cấu trúc chuẩn của tổ chức nếu đã có; không tạo bản sao dữ liệu nhạy cảm chỉ để khớp cây thư mục.

### 20.1. README/index cần nêu

- Incident ID, service và impact window.
- Facilitator, report owner và evidence custodian.
- Phạm vi và giới hạn.
- Link tới timeline, report và evidence index.
- Access classification và retention.
- Last updated và change history.
- Residual items và người sở hữu.

### 20.2. Đặt tên evidence dễ tìm

Dùng ID ổn định và tên có ý nghĩa, ví dụ EV-014-provider-latency-query. Tránh tên chung chung như final2, screenshot-new hoặc latest-export. Không đưa PII hoặc secret vào filename.

## 21. Mẫu evidence index

~~~yaml
evidence_index:
  incident_id: INC-EXAMPLE-2026
  owner: incident-scribe
  timezone: UTC
  items:
    - id: EV-001
      title: checkout-business-sli
      source: observability
      event_window: 2026-12-01T08:45:00Z/2026-12-01T10:00:00Z
      collected_at: 2026-12-01T11:15:00Z
      scope: checkout/region-a
      query_reference: secure-link-to-query
      confidence: high
      limitations: none-known
      access: internal
    - id: EV-002
      title: runtime-version-inventory
      source: orchestrator-audit
      event_window: 2026-12-01T08:45:00Z/2026-12-01T10:00:00Z
      collected_at: 2026-12-01T11:20:00Z
      scope: checkout/region-a
      query_reference: secure-link-to-inventory
      confidence: medium
      limitations: some-short-lived-instances-had-expired
      access: restricted-internal
~~~

Schema minh họa cần được điều chỉnh theo kho dữ liệu thật. Chỉ lưu secure reference, không nhúng raw logs, token hoặc customer payload vào YAML index.

## 22. Quản lý câu hỏi mở và follow-up evidence

Không phải câu hỏi nào cũng giải quyết được trong buổi review. Dùng open-question register:

| ID | Câu hỏi | Evidence cần | Owner | Due/checkpoint | Trạng thái |
|---|---|---|---|---|---|
| Q-01 | Config effective ở toàn fleet lúc nào? | Runtime inventory và config audit | Platform Owner | 2 ngày | Open |
| Q-02 | Provider đã commit giao dịch UNKNOWN chưa? | Provider reconciliation | Data Owner | 1 ngày | In progress |
| Q-03 | Alert route có delay không? | Paging delivery history | Observability Owner | 3 ngày | Open |

### 22.1. Khi nào đóng câu hỏi?

- Evidence đủ trả lời trong phạm vi.
- Kết luận và confidence được ghi.
- Report/action item đã cập nhật.
- Nếu không thể trả lời, ghi unknown cùng lý do và risk.
- Có owner chấp nhận residual uncertainty nếu cần.

Không để open question tồn tại vô thời hạn mà không có owner hoặc quyết định.

## 23. Từ evidence dossier tới postmortem report

Dossier là nguồn evidence; report là bản tổng hợp có chọn lọc để giải thích incident và bài học.

### 23.1. Quy tắc chuyển đổi

- Chỉ đưa vào report evidence cần thiết cho kết luận.
- Gắn claim quan trọng với source reference.
- Phân biệt fact, recollection, hypothesis và inference.
- Ghi confidence và unknowns.
- Giữ customer/security restricted details trong secure references.
- Không sao chép mọi interview note vào report.
- Ghi rõ khi evidence mới làm thay đổi kết luận.

### 23.2. Ma trận claim – evidence

| Claim trong report | Evidence hỗ trợ | Giới hạn | Confidence |
|---|---|---|---|
| Checkout success giảm tại region A | EV-001 business SLI | Tenant label thiếu ở một cohort | Medium |
| Config revision 47 được apply | EV-004 deployment audit | Apply không chứng minh mọi process đã nhận | High for apply event |
| 74 transaction còn UNKNOWN | EV-008 ledger reconciliation | Provider response pending | High for ledger state |

Không dùng bảng ví dụ này thay cho citation/link thực tế của incident.

### 23.3. Lời kể hỗ trợ bối cảnh, không thay audit

Interview có thể giải thích vì sao responder chọn một hành động, nhưng timestamp và effective state nên được kiểm tra bằng nguồn phù hợp. Ngược lại, audit không giải thích đầy đủ vì sao một lựa chọn được xem là hợp lý trong lúc thiếu thông tin. Kết hợp cả hai để tạo bức tranh.

## 24. Checklist chuẩn bị trước buổi postmortem

- [ ] Incident ID, service, severity và scope rõ.
- [ ] Impact window và last known good có nguồn.
- [ ] Evidence dễ mất đã được bảo toàn.
- [ ] Logs/metrics/traces/audit có query, scope và timezone.
- [ ] Deployment/config/runtime state đã được liên kết.
- [ ] Customer/business/data impact có denominator và residuals.
- [ ] Decision log, change ledger và communication history có sẵn.
- [ ] Evidence index ghi provenance, owner và access level.
- [ ] Người tham gia được map theo workstream/knowledge gap.
- [ ] Interview questions không dẫn dắt, không đổ lỗi.
- [ ] Restricted evidence được tách và phân quyền.
- [ ] Unknowns, mâu thuẫn và giới hạn đã được ghi.
- [ ] Facilitator, scribe và report owner được chỉ định.
- [ ] Agenda và blameless principles đã gửi trước.
- [ ] Open questions có owner và checkpoint.
## 25. Mẫu interview guide

~~~text
POST-INCIDENT INTERVIEW GUIDE

Incident ID:
Interview ID:
Participant / role:
Interviewer:
Date / timezone:
Workstream and time window:

OPENING
- Explain learning purpose and scope.
- Explain confidentiality, recording and note access.
- Remind participant that unknowns are acceptable.

OBSERVATIONS
1. What did you directly observe?
2. What signal or information did you see first?
3. Which tool, dashboard, command or communication channel did you use?

DECISIONS AND ACTIONS
4. What did you believe was happening at that time?
5. What options did you consider?
6. What made the chosen action reasonable then?
7. What did you expect to happen?
8. What happened after the action?

CONTEXT AND GAPS
9. What information or authority was missing?
10. What was difficult or confusing?
11. What helped you respond?
12. What should we verify in another source?

CLOSING
- Capture unknowns and follow-up owners.
- Confirm factual notes and sharing limits.
- Thank the participant and explain next steps.
~~~

Mẫu này là hướng dẫn, không phải kịch bản đọc máy móc. Điều chỉnh theo vai trò, thời lượng và chủ đề nhạy cảm.

## 26. Runbook: chuẩn bị hồ sơ và thu thập góc nhìn

~~~text
RUNBOOK — Prepare incident dossier and gather participant perspectives

PURPOSE
  Build a traceable evidence base and understand decisions in context.

TRIGGER
  A full/lightweight post-incident review has been selected.

1. CONFIRM SCOPE
   - Record incident ID, service, severity, impact window and owners.
   - Define questions the dossier must answer.
   - Identify security/data restrictions and retention constraints.

2. PRESERVE TIME-SENSITIVE EVIDENCE
   - Capture ephemeral logs, traces, runtime state and bridge notes.
   - Preserve audit/change/deployment records.
   - Record original timestamps, timezone and collection time.

3. BUILD EVIDENCE PLAN
   - Map each question to source, scope and owner.
   - Prefer authoritative sources for each state.
   - Record query, labels, sampling, freshness and limitations.

4. MEASURE IMPACT
   - Identify eligible/good/failed/unknown events.
   - Segment by region, tenant, version and user journey.
   - Assign data/customer residuals to owners.

5. MAP PARTICIPANTS
   - Identify IC, scribe, responders, platform, data, SRE, support and security.
   - Invite by knowledge gap and workstream.
   - Plan restricted interviews separately where needed.

6. INTERVIEW
   - Explain learning purpose and confidentiality.
   - Ask open, time-anchored, non-leading questions.
   - Separate observation, action, expectation, interpretation and unknown.
   - Record evidence links and follow-up questions.

7. TRIANGULATE
   - Compare interview recollections with audit, telemetry and business records.
   - Resolve timezone, scope and semantics differences.
   - Preserve disagreements and confidence levels.

8. RECONSTRUCT TIMELINE
   - Include impact, detection, declaration, decisions, changes and recovery.
   - Separate requested/applied/effective/verified events.
   - Keep uncertain time ranges explicit.

9. ASSEMBLE DOSSIER
   - Create index, source links, access classification and update history.
   - Redact sensitive content and preserve restricted evidence separately.
   - Assign owners to open questions and residual work.

10. HAND OFF TO POSTMORTEM
   - Provide evidence-backed claims and unresolved questions.
   - Link interview notes with appropriate access.
   - Update dossier when new evidence changes the analysis.
~~~

Runbook không thay thế security/legal evidence handling hoặc quy trình forensic chuyên biệt.

## 27. Mẫu evidence collection request

~~~text
EVIDENCE COLLECTION REQUEST

Incident ID:
Question to answer:
Service / environment / region / cohort:
Time window and timezone:
Required source/system:
Query/filter/scope:
Event time or collection time:
Expected output and format:
Owner collecting:
Retention/expiry risk:
Access classification:
Redaction requirements:
Secure storage/reference:
Known limitations:
Due/checkpoint:
~~~

Yêu cầu cần đủ cụ thể để người thu thập biết chính xác dữ liệu nào cần lấy và vì sao. Không yêu cầu export toàn bộ log khi một query hẹp đã trả lời được câu hỏi.

## 28. Diễn tập: chuẩn bị dossier và thu thập góc nhìn

### 28.1. Tabletop tám lượt

**Lượt 1 — Nhiều timestamp:** dashboard ghi event time 09:02, log ingestion lúc 09:07, on-call nhớ alert 09:05. Người học phân biệt event, ingestion, fired và noticed.

**Lượt 2 — Runtime khác Git:** Git đã merge rollback nhưng một số Pod vẫn chạy revision mới. Người học chọn nguồn cho desired, observed và effective state.

**Lượt 3 — Transaction UNKNOWN:** HTTP response 200 nhưng ledger chưa xác nhận provider. Người học chọn nguồn business authority và owner reconciliation.

**Lượt 4 — Người tham gia bất đồng:** IC nhớ traffic shift hoàn tất; router audit cho thấy chỉ 70%. Người học ghi bất đồng và xác minh scope.

**Lượt 5 — Ký ức sau khi xem dashboard:** responder đã đọc timeline trước interview. Người học ghi nhận memory reconstruction và hỏi về thông tin họ có tại thời điểm đó.

**Lượt 6 — Security evidence restricted:** log chứa token và PII. Người học tách evidence, redaction và quyền truy cập.

**Lượt 7 — Near miss:** canary tự pause trước customer impact. Người học xác định evidence và các góc nhìn cần thu thập.

**Lượt 8 — Causal disagreement:** hai nhóm đưa ra hai giả thuyết khác nhau. Người học lập evidence matrix, unknowns và follow-up owner.

### 28.2. Diễn tập kỹ thuật/evidence

- Cung cấp một bộ logs, metrics, paging events và deployment audit có timezone khác nhau.
- Cố ý tạo một khoảng ingestion lag và một metric thiếu label.
- Cung cấp hai interview notes có recollection khác nhau.
- Thêm một business record ở trạng thái UNKNOWN.
- Yêu cầu học viên tạo evidence index với source, scope, collection time và confidence.
- Yêu cầu tái dựng timeline và giữ lại khoảng bất định.
- Yêu cầu redaction một trường dữ liệu nhạy cảm.
- Kiểm tra một người khác có thể truy vết claim về nguồn hay không.

### 28.3. Tiêu chí đạt

| Năng lực | Bằng chứng |
|---|---|
| Scope | Incident window và service/cohort rõ |
| Evidence plan | Mỗi câu hỏi có source và owner |
| Provenance | Timestamp, timezone, query và collection time |
| Impact | Có denominator, cohort và residuals |
| Interview | Câu hỏi mở, trung tính và theo vai trò |
| Triangulation | Phân biệt fact/recollection/inference |
| Uncertainty | Bất đồng và unknown có owner |
| Privacy | Evidence được phân quyền/redact |
| Timeline | Các mốc có source và confidence |
| Handoff | Dossier index và open questions có thể dùng |
## 29. Bài tập áp dụng có lời giải

### Bài A — Alert fired hay human noticed?

Alert history ghi fired 09:06, paging ghi delivered 09:07, responder nói đã thấy lúc 09:10.

**Câu hỏi:** Ghi một timestamp nào vào timeline?

**Gợi ý:** Ghi cả ba mốc với semantics riêng: fired, delivered và human noticed. Không thay thế chúng bằng một mốc chung gọi là detection time.

### Bài B — Dashboard và log khác nhau

Dashboard cho biết impact bắt đầu 09:00; raw logs cho thấy event đầu tiên lúc 09:04.

**Câu hỏi:** Nguồn nào đúng?

**Gợi ý:** Kiểm tra aggregation window, event/ingestion time, sampling và metric semantics. Có thể dashboard cho thấy khoảng bắt đầu sớm hơn; ghi độ bất định thay vì chọn nguồn theo cảm tính.

### Bài C — Git rollback nhưng Pod chưa đổi

Commit rollback được merge lúc 10:00, runtime inventory cho thấy 3 Pod còn version mới lúc 10:06.

**Câu hỏi:** Service đã rollback lúc nào?

**Gợi ý:** Commit time không phải effective time. Ghi merge, deploy/reconcile, instance rollout và effective coverage riêng.

### Bài D — HTTP 200 nhưng payment UNKNOWN

API log có response 200, ledger chưa có final state và provider reconciliation pending.

**Câu hỏi:** Có thể ghi giao dịch thành công?

**Gợi ý:** Không. Ghi HTTP response là fact riêng; business transaction vẫn UNKNOWN theo source of truth hiện có. Giao Data Owner xác minh.

### Bài E — Hai responder nhớ khác nhau

Responder A nhớ đã pause canary trước khi revert config. Responder B nhớ thứ tự ngược lại.

**Câu hỏi:** Làm gì?

**Gợi ý:** Đối chiếu pipeline audit, flag events và change ledger. Nếu chưa đủ, ghi cả recollections và unknown, không ép một người nhận sai.

### Bài F — Người tham gia không nhớ lệnh

On-call nói không nhớ command chính xác đã chạy.

**Câu hỏi:** Có nên yêu cầu họ đoán?

**Gợi ý:** Không. Dùng audit, shell history theo policy hoặc automation log. Ghi unknown nếu không thể xác minh.
### Bài G — Support report trước alert

Support ticket lúc 08:55, alert fired lúc 09:06.

**Câu hỏi:** Có nghĩa hệ thống bắt đầu lỗi 08:55?

**Gợi ý:** Chưa chắc. Ticket chứng minh khách hàng báo symptom lúc đó; cần kiểm tra impact start bằng SLI/log và ghi support report như human signal.

### Bài H — Trace không có request lỗi

Không tìm thấy trace của một transaction lỗi trong khi access log và customer report xác nhận có request.

**Câu hỏi:** Kết luận gì?

**Gợi ý:** Kiểm tra sampling, trace propagation và dropped spans. Missing trace không chứng minh request không tồn tại.

### Bài I — Chat bridge đã bị xóa

Bridge notes không còn do retention, chỉ còn incident scribe notes.

**Câu hỏi:** Dossier có thất bại?

**Gợi ý:** Không. Ghi giới hạn nguồn, tìm decision/audit records khác, phỏng vấn người tham gia và phân biệt recollection với fact.

### Bài J — Evidence có token

Raw log chứa bearer token được upload vào thư mục report chung.

**Câu hỏi:** Xử lý thế nào?

**Gợi ý:** Hạn chế truy cập và xử lý theo security procedure, đánh giá revoke/rotation, tạo bản redacted và giữ secure reference. Không tiếp tục chia sẻ bản gốc.

### Bài K — Interview ghi âm

Facilitator muốn record interview để khỏi ghi chú.

**Câu hỏi:** Cần chuẩn bị gì?

**Gợi ý:** Consent, purpose, access, retention, deletion, restricted topics và phương án ghi chú thay thế theo policy.

### Bài L — Executive kể lại timeline

Executive nói impact bắt đầu sau deploy, nhưng metric cho thấy symptom có trước.

**Câu hỏi:** Xử lý authority bias?

**Gợi ý:** Ghi đây là recollection, đối chiếu metric và audit. Chức danh không làm thay đổi độ tin cậy của evidence.
### Bài M — Evidence được export hai ngày sau

Metric retention vẫn còn nhưng dashboard query đã đổi.

**Câu hỏi:** Dossier cần ghi gì?

**Gợi ý:** Collection time, query version hiện tại, query cũ nếu có, aggregation/retention và giới hạn khi tái dựng.

### Bài N — Impact theo tenant chưa rõ

Global SLI giảm 1%, nhưng label tenant bị thiếu trong một phần logs.

**Câu hỏi:** Ghi impact ra sao?

**Gợi ý:** Ghi global metric và missing label như limitation; không kết luận không có tenant nào bị ảnh hưởng. Giao owner khôi phục/ước tính phân đoạn.

### Bài O — Near miss không có user impact

Policy chặn một lệnh destructive trước khi thực thi.

**Câu hỏi:** Có cần evidence và interview?

**Gợi ý:** Có thể lightweight review. Thu thập policy decision/audit, người đề xuất, bối cảnh và lý do control chặn để kiểm tra cả effectiveness và usability.

### Bài P — Người trực đã đọc postmortem cũ

Responder đã xem một causal theory trước interview.

**Câu hỏi:** Hạn chế confirmation bias?

**Gợi ý:** Ghi rõ họ đã xem tài liệu nào, hỏi phần quan sát trực tiếp trước, yêu cầu evidence ủng hộ và phản bác, không coi recollection sau khi đọc là independent evidence.

### Bài Q — Dossier chứa quá nhiều logs

Nhóm export 40 GB logs nhưng không có index hoặc câu hỏi.

**Câu hỏi:** Cải thiện?

**Gợi ý:** Xác định câu hỏi, query hẹp, scope/time window, owner, retention và secure link. Giữ nguồn gốc, tránh sao chép dữ liệu thừa.

### Bài R — Report claim không có source

Report nói rollback hoàn tất lúc 09:30 nhưng không có evidence link.

**Câu hỏi:** Làm gì trước khi publish?

**Gợi ý:** Tìm runtime/deployment audit và xác minh effective scope. Nếu không có, đổi thành ước tính/recollection, ghi confidence/unknown và giao follow-up.
## 30. Những sai lầm thường gặp khi chuẩn bị dossier

| Sai lầm | Vì sao nguy hiểm | Cách làm phù hợp |
|---|---|---|
| Export toàn bộ logs không có câu hỏi | Tăng chi phí, rủi ro riêng tư và khó tìm | Evidence plan theo câu hỏi và scope |
| Chỉ dùng dashboard screenshot | Thiếu query, denominator, freshness và source | Lưu query/definition và secure source link |
| Gộp event time với collection time | Làm sai timeline | Ghi timestamp gốc và thời điểm export |
| Coi Git là runtime state | Desired state có thể chưa effective | Đối chiếu desired/observed/effective |
| Dựa hoàn toàn vào ký ức | Hindsight và memory reconstruction | Triangulate với audit/telemetry |
| Hỏi câu dẫn dắt | Người tham gia dễ đồng ý hoặc phòng vệ | Dùng câu hỏi mở theo thời điểm |
| Chỉ phỏng vấn quản lý | Bỏ lỡ góc nhìn người trực tiếp thao tác | Mời theo knowledge gap và workstream |
| Ép mọi người đồng thuận | Che giấu uncertainty và evidence mâu thuẫn | Ghi dissent và follow-up |
| Coi missing telemetry là zero | Kết luận sai về impact | Ghi missing data và giới hạn |
| Paste raw secret/PII vào report | Tạo thêm exposure | Redact và dùng secure references |
| Đóng dossier khi còn open question vô chủ | Không ai xác minh residual facts | Owner, checkpoint và trạng thái rõ |
## 31. Checklist cuối: dossier đã sẵn sàng cho postmortem chưa?

- [ ] **Scope:** Incident ID, service, severity, region/cohort và impact window rõ.
- [ ] **Questions:** Dossier được xây quanh các câu hỏi cần trả lời.
- [ ] **Evidence plan:** Mỗi câu hỏi có source, scope và owner.
- [ ] **Preservation:** Evidence dễ mất đã được snapshot theo policy.
- [ ] **Provenance:** Source, event time, collection time, timezone và query được ghi.
- [ ] **Integrity:** Original evidence được giữ; transform/redaction có ghi nhận.
- [ ] **Technical:** Logs, metrics, traces, deployment, config và runtime được liên kết.
- [ ] **Business:** Customer impact có denominator, cohort và residual transactions.
- [ ] **Decision:** Incident timeline, decision log và change ledger sẵn có.
- [ ] **Participants:** IC, responders, platform, data, SRE, support và security được map theo câu hỏi.
- [ ] **Interview:** Câu hỏi mở, không dẫn dắt và theo vai trò.
- [ ] **Perspective:** Observation, action, expectation, interpretation, recollection và unknown được tách.
- [ ] **Triangulation:** Claim quan trọng có nguồn đối chiếu.
- [ ] **Disagreement:** Mâu thuẫn có scope, confidence, owner và checkpoint.
- [ ] **Bias:** Hindsight, authority, confirmation và memory reconstruction được xem xét.
- [ ] **Privacy:** Restricted evidence được tách; không lộ secret/PII.
- [ ] **Index:** Dossier có README/index, secure links và access classification.
- [ ] **Timeline:** Requested/applied/effective/verified được phân biệt.
- [ ] **Open questions:** Unknowns và follow-up evidence có owner.
- [ ] **Handoff:** Report owner/facilitator nhận dossier và biết giới hạn.

Năm câu hỏi nhanh trước khi bắt đầu buổi review:

> **Mỗi kết luận quan trọng có nguồn và giới hạn rõ chưa?**
> **Timeline phân biệt event, delivery, human recognition và effective state chưa?**
> **Người trực tiếp tham gia đã được hỏi trong bối cảnh họ biết lúc đó chưa?**
> **Bất đồng, unknowns và dữ liệu nhạy cảm đã được xử lý đúng chưa?**
> **Ai sở hữu các câu hỏi còn mở và khi nào cần cập nhật hồ sơ?**

## 32. Kết luận thực hành

Hồ sơ sự cố tốt không phải là thư mục chứa nhiều log nhất. Đó là tập hợp evidence vừa đủ, có provenance và được tổ chức theo câu hỏi; đồng thời phản ánh những gì người tham gia thực sự quan sát, hiểu và quyết định trong điều kiện lúc đó.

Hãy bắt đầu từ scope và evidence plan, bảo toàn dữ liệu dễ mất, ghi timestamp và nguồn, định lượng impact, rồi phỏng vấn theo vai trò bằng câu hỏi mở. Đối chiếu lời kể với telemetry, audit và business records; giữ lại bất đồng và unknown thay vì ép một câu chuyện thống nhất. Tách restricted evidence, giao owner cho câu hỏi còn mở và liên kết claim trong report tới nguồn có thể truy vết.

**Một dossier đáng tin cậy giúp nhóm học được từ sự cố mà không phụ thuộc vào trí nhớ của một cá nhân, không che giấu bất định và không làm phát sinh rủi ro dữ liệu mới.**
