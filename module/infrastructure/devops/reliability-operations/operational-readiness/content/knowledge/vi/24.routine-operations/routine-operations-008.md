# Theo dõi chi phí cùng cảnh báo tài nguyên tăng bất thường

Một dịch vụ có thể đáp ứng SLO nhưng chi phí hạ tầng tăng nhanh hơn sản lượng nghiệp vụ. Một deployment mới có thể tạo thêm node không được sử dụng, log volume tăng đột biến, egress bị tính phí ngoài dự kiến hoặc autoscaler liên tục mở rộng do một workload bị kẹt. Ngược lại, một cảnh báo chi phí thấp có thể che giấu việc hệ thống thiếu capacity vì workload đã bị throttling hoặc request bị từ chối. Nếu đội chỉ xem hóa đơn cuối tháng, nguyên nhân thường đã tồn tại nhiều ngày và cơ hội xử lý sớm đã mất.

**Theo dõi chi phí cùng cảnh báo tài nguyên tăng bất thường** là hoạt động liên kết dữ liệu billing với telemetry về tài nguyên, workload và kết quả nghiệp vụ để phát hiện thay đổi bất thường, giải thích cost driver và điều chỉnh an toàn. Hoạt động này không chỉ tìm khoản chi tăng; nó cần phân biệt tăng trưởng hợp lý do traffic, thay đổi giá, thay đổi kiến trúc, sai cấu hình, lãng phí tài nguyên và hành vi bất thường.

Trong module DevOps Reliability Operations, cost monitoring là một phần của vận hành thường nhật và readiness. Đội cần biết chi phí thuộc service nào, ai chịu trách nhiệm, tài nguyên nào tạo ra chi phí, mức tăng nào cần cảnh báo và hành động nào có thể thực hiện mà không làm giảm độ tin cậy. Operational Readiness Review (ORR) cần xác nhận có cost owner, baseline, budget/forecast, cảnh báo, dashboard và runbook đủ để phát hiện cũng như xử lý biến động chi phí.

## 1. Phân biệt chi phí, mức sử dụng và hiệu quả tài nguyên

Ba nhóm dữ liệu có liên quan nhưng không thay thế cho nhau:

- **Cost/spend:** số tiền được ghi nhận hoặc phân bổ cho việc sử dụng dịch vụ, tài nguyên và hợp đồng.
- **Usage:** lượng tài nguyên được tiêu thụ, như vCPU-hour, GB-month, request, operation, I/O, network byte hoặc log ingestion.
- **Utilization:** mức tài nguyên thực sự được workload sử dụng so với năng lực được cấp.
- **Efficiency:** lượng kết quả nghiệp vụ tạo ra trên một đơn vị chi phí hoặc tài nguyên.
- **Waste:** phần chi phí không tạo ra giá trị cần thiết, ví dụ tài nguyên idle, storage không còn dùng hoặc log dư thừa.
- **Anomaly:** thay đổi khác đáng kể so với baseline hoặc mô hình kỳ vọng; không nhất thiết là lỗi.
- **Budget:** giới hạn chi tiêu được phê duyệt trong một khoảng thời gian.
- **Forecast:** ước lượng chi phí cuối kỳ hoặc tương lai dựa trên usage, giá và giả định.
- **Cost allocation:** quy tắc gán chi phí cho service, team, environment, product hoặc business unit.

Chi phí tăng không luôn đồng nghĩa tài nguyên tăng. Giá dịch vụ, currency conversion, discount, tax, commitment utilization hoặc thay đổi billing model có thể làm số tiền thay đổi trong khi usage tương tự. Ngược lại, usage tăng có thể chưa xuất hiện ngay trong billing export do độ trễ dữ liệu.

### Ví dụ phân biệt

| Tín hiệu | Có thể có nghĩa | Cần kiểm tra |
|---|---|---|
| CPU utilization tăng, cost tăng | Workload tăng tải hoặc scale-out | Request rate, replica/node count, CPU throttling |
| CPU utilization thấp, cost không giảm | Tài nguyên được cấp quá lớn hoặc commitment cố định | Requests/limits, idle node, billing model |
| Storage usage tăng, cost tăng | Dữ liệu, snapshot hoặc log tăng | Growth rate, retention, orphaned volume |
| Network egress tăng, cost tăng | Nhiều dữ liệu rời region/provider | Egress bytes, destination, replication, CDN |
| Cost tăng, usage ổn định | Giá, SKU, discount, tax hoặc billing adjustment thay đổi | Rate card, invoice line item, commitment |
| Usage tăng, cost chưa tăng | Billing data chưa cập nhật hoặc dùng commitment | Export freshness, covered usage, forecast |
| Cost giảm, error rate tăng | Scale-down hoặc throttling làm giảm phục vụ | SLO, rejected requests, queue age, saturation |

Đội vận hành cần xem đồng thời tiền, usage, utilization và outcome. Tối ưu chi phí mà không kiểm tra SLO có thể biến một khoản tiết kiệm thành outage.

## 2. Xác định phạm vi theo dõi và đơn vị chịu trách nhiệm

Cost monitoring cần bắt đầu từ ranh giới quản lý rõ ràng. Nếu mọi tài nguyên đều nằm trong một cloud account hoặc subscription dùng chung, đội sẽ khó biết service nào tạo chi phí và ai phải xử lý.

### Phạm vi cần kiểm kê

- Cloud account, subscription, project hoặc billing account.
- Region, zone và network boundary.
- Cluster, node pool, namespace và workload.
- Compute instance, container, serverless function và managed runtime.
- Database, cache, storage, snapshot và backup.
- Network gateway, load balancer, NAT, CDN và data transfer.
- Message broker, event stream, scheduler và queue.
- Observability platform, log ingestion, metrics và tracing.
- License, support plan, SaaS và marketplace service.
- Shared platform, security tooling và management plane.
- Development, test, staging, production và temporary environment.

Mỗi phạm vi cần có owner và cách liên kết billing resource với service catalog hoặc inventory vận hành.

### Các chiều phân tích

Một dashboard hữu ích có thể phân tích cost theo:
- Service hoặc product.
- Team hoặc cost center.
- Environment.
- Account/project/subscription.
- Region và availability zone.
- Resource type/SKU.
- Application version hoặc deployment.
- Customer/tenant nếu mô hình phân bổ và quyền riêng tư cho phép.
- Business capability hoặc transaction type.
- Shared versus dedicated resource.

Không phải mọi dimension đều có sẵn trong billing export. Cần ghi rõ nguồn, độ tin cậy và khoảng chi phí chưa phân bổ.

### Owner tối thiểu

| Vai trò | Trách nhiệm |
|---|---|
| Service owner | Chịu trách nhiệm chi phí dịch vụ và trade-off với SLO |
| Engineering owner | Điều tra resource usage và thay đổi cấu hình |
| FinOps/cost analyst | Quản lý billing data, allocation, forecast và anomaly review |
| Platform/cloud team | Quản lý shared infrastructure, quota và pricing context |
| Product/business owner | Xác nhận giá trị nghiệp vụ, growth và unit economics |
| Finance/procurement | Xác minh invoice, contract, commitment và chargeback |
| Incident commander/on-call | Điều phối khi cost anomaly tạo rủi ro vận hành hoặc bảo mật |

Một tài nguyên production không có owner hoặc không thể liên kết với một service cần được đưa vào danh sách cần phân loại.

## 3. Gắn metadata để phân bổ chi phí

Tag, label và resource metadata là cơ sở để nhóm chi phí. Nếu thiếu hoặc không nhất quán, dashboard sẽ có phần unallocated lớn và khó xác định owner.

### Bộ tag khuyến nghị

| Tag/label | Mục đích | Ví dụ |
|---|---|---|
| service | Service chịu trách nhiệm | order-api |
| team | Đội sở hữu | commerce-platform |
| environment | Môi trường | production |
| cost-center | Đơn vị tài chính | CC-1042 |
| product | Sản phẩm/capability | checkout |
| owner | Contact hoặc group chịu trách nhiệm | team alias |
| criticality | Mức quan trọng | critical |
| data-classification | Mức phân loại nếu policy cho phép | confidential |
| lifecycle | Vòng đời | active, temporary, retired |
| expiry-date | Ngày hết hạn tài nguyên tạm | YYYY-MM-DD |
| managed-by | Công cụ quản lý | terraform |
| workload | Workload cụ thể | order-worker |

Tên tag cần theo convention thống nhất, có schema validation và được áp dụng tự động qua IaC hoặc provisioning pipeline khi có thể.

### Kiểm soát tag quality

Theo dõi:
- Tỷ lệ cost có tag hợp lệ.
- Tỷ lệ tài nguyên production có owner.
- Tỷ lệ cost unallocated.
- Tag value không nằm trong danh mục.
- Resource thiếu environment hoặc service.
- Tag cũ sau khi service đổi owner.
- Resource tạm đã quá expiry-date.

Không nên coi tag là bằng chứng duy nhất về owner. Tag có thể sai hoặc bị sửa; cần đối chiếu resource inventory, IaC state và service catalog.

### Shared cost

Một số chi phí không thể gán trực tiếp:
- Cluster control plane.
- Network transit, NAT hoặc shared gateway.
- Observability backend.
- Security tooling.
- CI/CD platform.
- Shared database hoặc cache.
- Support plan và enterprise commitment.

Có thể phân bổ theo driver phù hợp như CPU request, memory allocation, storage, request count, data volume, team headcount hoặc tỷ lệ sử dụng đo được. Phương pháp cần được công bố, nhất quán và không tạo động cơ sai. Nếu không có driver đáng tin cậy, giữ phần đó là shared cost thay vì giả vờ phân bổ chính xác.

## 4. Đọc và chuẩn hóa dữ liệu billing

Billing data thường đến từ provider export, invoice, cost API hoặc marketplace statement. Cần hiểu semantics trước khi xây dashboard và cảnh báo.

### Nguồn dữ liệu

- Cost and usage export của cloud provider.
- Billing API và cost explorer.
- Invoice và credit memo.
- Marketplace/SaaS billing.
- License usage report.
- Internal cost allocation table.
- Resource inventory và usage telemetry.
- Contract, rate card và commitment utilization report.

Mỗi nguồn cần owner, refresh cadence, timezone, currency, granularity và giới hạn dữ liệu.

### Các khái niệm cost cần phân biệt

Tùy provider, báo cáo có thể cung cấp:
- **Unblended/on-demand cost:** giá usage theo cách ghi nhận trước hoặc không phân bổ đầy đủ discount.
- **Amortized cost:** phân bổ chi phí trả trước hoặc commitment theo thời gian sử dụng.
- **Net cost:** số tiền sau một số discount/credit theo semantics của provider.
- **List/public rate:** giá niêm yết hoặc rate tham chiếu.
- **Effective rate:** chi phí hiệu dụng sau commitment/discount theo cách tính được chọn.
- **Invoice amount:** số tiền trên hóa đơn, có thể gồm tax, credit, adjustment hoặc khoản ngoài usage.
- **Usage quantity:** lượng sử dụng theo đơn vị SKU.

Tên và định nghĩa field khác nhau giữa provider. Không cộng các loại cost khác semantics vào cùng một tổng mà không chuẩn hóa.

### Quy tắc chuẩn hóa

- Giữ nguyên currency gốc và ghi currency chuẩn khi quy đổi.
- Ghi exchange rate source và ngày áp dụng nếu cần chuyển đổi.
- Chuẩn hóa timezone và billing period.
- Tách usage charge, tax, credit, refund và adjustment.
- Ghi cost model và version của allocation rule.
- Theo dõi export freshness và late-arriving records.
- Lưu raw billing data hoặc nguồn tham chiếu để đối soát.
- Phân biệt cost đã invoice với estimate chưa finalized.

### Độ trễ dữ liệu

Billing export có thể trễ hàng giờ hoặc nhiều hơn tùy dịch vụ và provider. Dashboard cần hiển thị thời điểm dữ liệu mới nhất. Cảnh báo cost spike phải kiểm tra freshness trước khi kết luận, vì export chưa đủ dữ liệu có thể tạo chênh lệch giả.

Không dùng invoice cuối tháng làm hệ thống cảnh báo duy nhất. Kết hợp near-real-time usage signals với billing data khi cần phát hiện nhanh.

## 5. Xây baseline chi phí và mô hình kỳ vọng

Anomaly detection cần biết mức bình thường. Baseline không nên chỉ là số tiền trung bình của tháng trước vì traffic có mùa vụ, ngày trong tuần, chiến dịch hoặc chu kỳ batch.

### Các loại baseline

- Baseline theo giờ/ngày/tuần.
- Baseline theo ngày trong tuần và thời điểm trong ngày.
- Baseline theo workload volume.
- Baseline theo transaction, user hoặc tenant.
- Baseline theo deployment/version.
- Baseline theo resource class/SKU.
- Baseline theo mùa vụ hoặc business calendar.
- Baseline theo budget và forecast.

### Baseline tuyệt đối và chuẩn hóa

Cost tuyệt đối trả lời “đã tiêu bao nhiêu”. Cost chuẩn hóa trả lời “mỗi đơn vị kết quả tốn bao nhiêu”.

Ví dụ:
- Cost trên 1.000 đơn hàng hoàn tất.
- Cost trên 1.000 API request thành công.
- Cost trên một GB dữ liệu lưu trữ trung bình.
- Cost trên một giờ xử lý video.
- Cost trên một tenant hoạt động.
- Cost trên một báo cáo được tạo thành công.

Nếu traffic tăng gấp đôi và cost tăng 80%, cost efficiency có thể đã cải thiện. Nếu cost giữ nguyên nhưng số giao dịch giảm mạnh, efficiency đang xấu đi.

### Công thức unit cost

\[
\text{Unit Cost} =
\frac{\text{Cost trong kỳ}}{\text{Số đơn vị nghiệp vụ hoàn tất trong kỳ}}
\]

Ví dụ, chi phí hạ tầng tháng là 12.000 USD và có 4 triệu giao dịch hoàn tất:

\[
\text{Cost/transaction} =
\frac{12.000}{4.000.000}
= 0,003\ \text{USD}
\]

Con số này chỉ có ý nghĩa khi numerator và denominator cùng phạm vi, cùng kỳ và cùng quy tắc allocation. Không đưa request thất bại hoặc traffic test vào denominator nếu mục tiêu là cost trên giao dịch nghiệp vụ thành công.

### Baseline cần có owner

Ghi:
- Nguồn và thời gian dữ liệu.
- Phạm vi service/environment.
- Các giả định về growth.
- Những đợt campaign hoặc seasonal peak.
- Các thay đổi kiến trúc đã biết.
- Ngày tạo và review.
- Người phê duyệt baseline.
- Điều kiện cần recalibrate.

Không tự động học baseline mới từ một giai đoạn bất thường; nếu hệ thống đang bị runaway cost, anomaly có thể dần trở thành “bình thường” trong mô hình.

## 6. Thiết lập budget và forecast

Budget là giới hạn hoặc mục tiêu tài chính; forecast là dự báo. Chúng phục vụ các quyết định khác nhau.

### Budget

Budget có thể được đặt theo:
- Billing account hoặc business unit.
- Service/product.
- Environment.
- Project/initiative.
- Cost center.
- Resource category.
- Monthly/quarterly/annual period.

Cần xác định budget là hard cap, target hay planning envelope. Một budget alert thường chỉ thông báo; nó không tự động ngăn chi tiêu trừ khi có cơ chế quota hoặc policy riêng.

### Forecast

Forecast nên xét:
- Chi phí đã phát sinh trong kỳ.
- Run rate hiện tại.
- Growth traffic và workload.
- Scheduled/batch events.
- Contractual commitment.
- Discount/credit/renewal.
- Seasonal variation.
- Resource changes đã được phê duyệt.
- Confidence range và giả định.

Một phép ngoại suy đơn giản:

\[
\text{Forecast}_{\text{month}} =
\text{Spend-to-date} +
\text{Expected daily run rate} \times
\text{Remaining days}
\]

Cách tính này phù hợp để ước lượng sơ bộ nhưng có thể sai nếu usage biến động theo ngày, campaign hoặc batch. Với workload có mùa vụ, dùng mô hình theo ngày trong tuần và lịch nghiệp vụ.

### Budget threshold

Có thể đặt ngưỡng cảnh báo ở các mức như:
- 50% budget: theo dõi xu hướng.
- 75%: kiểm tra forecast và driver.
- 90%: owner xác nhận kế hoạch.
- 100%: budget breached, escalation theo policy.
- Forecast vượt budget trước cuối kỳ: cảnh báo sớm.

Các ngưỡng chỉ là ví dụ. Cần điều chỉnh theo criticality, độ trễ billing và khả năng can thiệp. Không đợi tới 100% mới cảnh báo nếu forecast đã cho thấy sẽ vượt.

### Phân biệt budget alert và anomaly alert

Budget alert trả lời: “Tổng chi có đang tiến gần giới hạn không?”

Anomaly alert trả lời: “Mức chi hoặc usage có thay đổi bất thường so với kỳ vọng không?”

Một service có thể vượt budget hợp lý do chiến dịch được phê duyệt; cũng có thể có anomaly lớn dù tổng chi vẫn dưới budget. Cần cả hai loại.

## 7. Phát hiện chi phí tăng bất thường

Anomaly detection có thể dùng rule, statistical baseline hoặc mô hình chuyên dụng. Không có một thuật toán phù hợp cho mọi cost series.

### Rule-based detection

Ví dụ:
- Cost theo giờ tăng hơn X% so với cùng khung giờ các tuần trước.
- Daily spend vượt ngưỡng tuyệt đối.
- Resource count tăng vượt mức change dự kiến.
- Một SKU mới xuất hiện ngoài allowlist.
- Cost của service tăng nhưng transaction volume không tăng tương ứng.
- Egress hoặc log ingestion vượt baseline.
- Forecast vượt budget trước cuối kỳ.

Rule dễ giải thích nhưng cần tránh ngưỡng cứng gây false positive khi có mùa vụ.

### Statistical detection

Có thể dùng:
- Moving average và moving standard deviation.
- Median và median absolute deviation để giảm ảnh hưởng outlier.
- Seasonal decomposition theo giờ/ngày/tuần.
- Exponential smoothing.
- Change-point detection.
- Forecast residual.
- Percentile band theo workload cohort.

Ví dụ z-score:

\[
z = \frac{x - \mu}{\sigma}
\]

Trong đó \(x\) là giá trị hiện tại, \(\mu\) là trung bình baseline và \(\sigma\) là độ lệch chuẩn. Z-score cao có thể là tín hiệu bất thường, nhưng không nên dùng một ngưỡng duy nhất nếu dữ liệu có seasonality, phân phối lệch hoặc variance thay đổi theo traffic.

Median absolute deviation (MAD) có thể ổn định hơn khi series có một số outlier. Cần hiệu chỉnh theo loại metric và thời gian quan sát.

### Phát hiện kết hợp

Một anomaly đáng điều tra hơn khi nhiều tín hiệu đồng thời thay đổi:
- Cost tăng.
- Usage tăng.
- Resource count tăng.
- Request/transaction volume không tăng tương ứng.
- CPU utilization thấp hoặc workload không có traffic.
- Error/retry rate tăng.
- Deployment hoặc config change vừa diễn ra.
- Một destination hoặc SKU mới xuất hiện.

Cost spike đơn lẻ có thể là adjustment; cost spike đi cùng số lượng instance tăng và traffic ổn định có thể là runaway autoscaling.

### Ngưỡng tối thiểu và độ bền

Cần có:
- Minimum absolute delta để bỏ qua biến động quá nhỏ.
- Relative change threshold.
- Duration/persistence để tránh spike ngắn.
- Cooldown hoặc deduplication.
- Severity theo mức tiền và tốc độ tăng.
- Suppression window có kiểm soát cho change đã lên lịch.
- Owner và runbook.

Một khoản tăng 500% từ nền rất nhỏ có thể ít quan trọng hơn mức tăng 15% ở service chi phí lớn. Kết hợp absolute amount, relative change và business criticality.

## 8. Phát hiện tài nguyên tăng bất thường

Resource anomaly không phải lúc nào cũng xuất hiện trước cost anomaly. Cần theo dõi inventory và usage của từng loại tài nguyên.

### Compute

- Instance/VM/node count.
- Pod replica và pending pod.
- CPU/memory request so với utilization.
- CPU throttling, memory pressure và OOM.
- Autoscaler desired/current/maximum replicas.
- GPU count/utilization.
- Serverless invocation, duration và concurrency.
- Orphaned instance hoặc unattached node.
- Resource tồn tại ngoài IaC hoặc change record.

### Storage và database

- Volume count và size.
- Used/free capacity và growth rate.
- Snapshot/backup count và retention.
- IOPS, throughput và latency.
- Database instance size và replica count.
- Connection count, cache size và storage growth.
- Unused database, volume hoặc snapshot.
- Log/archive retention và object lifecycle.

### Network

- Egress bytes theo destination/region.
- NAT gateway bytes và connection count.
- Load balancer hours/rules/LCU hoặc metric tương đương.
- CDN origin fetch và cache hit ratio.
- Cross-zone/cross-region transfer.
- Public IP và gateway count.
- Retransmit, retry hoặc replication traffic.

### Platform và observability

- Log ingestion bytes và indexed storage.
- Metrics series/cardinality.
- Trace sampling và span volume.
- Retention period.
- CI runner minutes và build artifact storage.
- Queue/topic storage và message throughput.
- License seat và usage.
- Security scan hoặc backup workload.

### Resource anomaly cần gắn với owner

Một node mới có thể là scale-out hợp lệ. Một bucket lớn có thể do retention requirement. Cảnh báo cần đối chiếu:
- Resource tags/owner.
- Provisioning event và IaC change.
- Deployment timeline.
- Autoscaling event.
- Workload traffic.
- Budget/forecast.
- Approved maintenance hoặc campaign.

Không tự động xóa tài nguyên chỉ vì nó chưa có traffic trong một khoảng ngắn. Có thể là standby, recovery replica, reserved capacity hoặc resource được giữ cho compliance.

## 9. Theo dõi hiệu quả sử dụng và lãng phí

Cost optimization cần xác định tài nguyên đang cấp nhiều hơn nhu cầu hay đang thiếu năng lực. Utilization thấp kéo dài có thể gợi ý rightsizing, nhưng không phải lúc nào cũng là waste.

### Dấu hiệu cần điều tra

- VM/instance utilization thấp trong nhiều chu kỳ.
- Kubernetes request cao hơn nhiều so với working set.
- Node pool có nhiều node rỗng.
- Volume không attach hoặc không có read/write.
- Snapshot cũ ngoài retention policy.
- Load balancer hoặc public IP không còn owner.
- Database replica không có consumer.
- Storage tier đắt nhưng access hiếm.
- Log retention dài hơn yêu cầu.
- Overprovisioned license/seat.
- Non-production environment chạy 24/7 dù chỉ cần theo giờ làm việc.

### Phân biệt idle với standby

Tài nguyên DR, failover, backup, security monitoring hoặc capacity reserve có thể có utilization thấp nhưng mang lại giá trị resilience. Cần gắn purpose/lifecycle/criticality và kiểm tra recovery objective trước khi đề xuất giảm.

### Rightsizing

Rightsizing là điều chỉnh resource request, limit, instance size hoặc storage tier theo workload. Trước khi thay đổi:
- Xem percentile usage trong chu kỳ đủ dài.
- Xem peak và burst.
- Kiểm tra CPU throttling, memory pressure và latency.
- Kiểm tra failover/DR headroom.
- Đánh giá startup và scale-up time.
- Kiểm tra SLO/error budget.
- Thử ở staging/canary.
- Có rollback và owner.

Không rightsizing dựa trên average utilization đơn lẻ. P99 hoặc peak load có thể quan trọng hơn mức trung bình.

## 10. Liên kết cost với hiệu năng và độ tin cậy

Tối ưu chi phí phải giữ service outcome trong ngưỡng chấp nhận. Một thay đổi giảm instance count có thể làm p99 latency tăng, queue backlog tích tụ hoặc failover không còn capacity.

### Cost-performance trade-off

| Thay đổi | Lợi ích chi phí có thể có | Rủi ro cần đo |
|---|---|---|
| Giảm instance size | Giảm compute spend | CPU throttling, memory pressure, latency |
| Giảm replica | Giảm compute và license | Availability, rollout, failover capacity |
| Tăng cache TTL | Giảm database read | Stale data và invalidation |
| Giảm log volume | Giảm ingestion/storage | Mất evidence khi incident |
| Giảm trace sampling | Giảm observability cost | Khó điều tra tail latency |
| Chuyển storage tier | Giảm storage cost | Retrieval latency và restore time |
| Tăng batch size | Giảm overhead per item | Memory, latency và retry blast radius |
| Tắt non-prod ngoài giờ | Giảm spend | Mất khả năng test hoặc shared dependency |
| Dùng commitment | Giảm effective rate | Underutilization và lock-in |

Mỗi thay đổi cần đánh giá:
- Cost trước/sau.
- Workload volume.
- SLI/SLO.
- Error budget.
- Resource saturation.
- Recovery/DR objective.
- Security/compliance requirement.
- Rollback criteria.

### Unit economics và SLO

Có thể theo dõi cost trên giao dịch thành công cùng availability/latency. Nếu cost giảm nhưng success rate giảm, cost per successful transaction có thể còn tăng. Đặt cost efficiency trong cùng dashboard với outcome giúp tránh tối ưu sai mục tiêu.

### Error budget và cost budget

Error budget và financial budget là hai giới hạn khác nhau. Không nên dùng một loại để thay thế loại kia. Khi service tiêu thụ error budget nhanh, đội có thể cần đầu tư capacity hoặc reliability dù chi phí tăng. Khi cost budget bị đe dọa, cần tìm waste hoặc điều chỉnh workload mà không phá SLO.

## 11. Thiết kế dashboard chi phí và tài nguyên

Dashboard cần giúp người trực đi từ anomaly đến resource, deployment, owner và business outcome.

### Cost overview

- Spend theo ngày/tuần/tháng.
- Actual versus budget.
- Forecast cuối kỳ.
- Cost theo service/team/environment/region.
- Cost theo SKU/resource type.
- Unallocated/shared cost.
- Credits, discounts và commitment utilization.
- Data freshness và billing period.

### Resource overview

- Compute count và utilization.
- Node/pod desired/current/ready.
- CPU/memory requests và actual usage.
- Storage size/growth/IOPS.
- Database size/connections/replicas.
- Network egress và cross-region transfer.
- Log/metric/trace ingestion.
- Autoscaling events và quota headroom.

### Efficiency and reliability

- Cost per request/transaction/success.
- Cost per active tenant hoặc workload unit.
- SLI/SLO và error budget.
- Latency p95/p99 và error rate.
- Queue age/backlog.
- Saturation và rejected requests.
- Cost anomaly timeline với deployment/change overlay.

### Dashboard cần context

Mỗi biểu đồ cần:
- Currency và cost model.
- Timezone và billing period.
- Scope/filter mặc định.
- Thời điểm dữ liệu mới nhất.
- Allocation method.
- Link tới resource inventory.
- Link tới owner/runbook.
- Change/deployment annotation.

Không đặt biểu đồ “cost” cạnh “CPU” mà không giải thích dimension hoặc time alignment. Billing data có thể trễ hơn telemetry; dashboard cần thể hiện điều đó.

## 12. Thiết kế cảnh báo có thể hành động

Cảnh báo tốt giúp owner xác định khoản chi hoặc tài nguyên bất thường, tác động và bước đầu tiên. Không gửi alert cho mọi biến động nhỏ.

### Nhóm alert

| Nhóm | Điều kiện ví dụ | Hành động |
|---|---|---|
| Budget | Actual hoặc forecast vượt ngưỡng | Xác minh budget owner và forecast |
| Cost anomaly | Spend tăng bất thường theo baseline | Drill-down service/SKU/resource |
| Resource growth | Instance/pod/storage count tăng ngoài dự kiến | Kiểm tra autoscaler, deployment và IaC |
| Utilization | Tài nguyên idle hoặc saturation kéo dài | Đánh giá rightsizing hoặc capacity |
| Data quality | Billing export stale hoặc tag coverage giảm | Kiểm tra pipeline và allocation |
| Egress | Network transfer tăng đột biến | Xác minh destination và data flow |
| Observability | Log/metric/trace ingestion tăng | Kiểm tra cardinality, sampling và loop |
| Commitment | Coverage/utilization lệch kế hoạch | Review forecast và commitment |
| Quota | Quota gần giới hạn | Chủ động xin tăng hoặc điều chỉnh workload |

### Nội dung alert

Mỗi alert nên nêu:
- Service, owner, account/project và environment.
- Cost/resource metric và đơn vị.
- Giá trị hiện tại, baseline và delta tuyệt đối/tương đối.
- Cửa sổ quan sát và data freshness.
- Resource/SKU/destination liên quan.
- Deployment/change gần nhất.
- Severity và điều kiện escalation.
- Dashboard, runbook và action owner.

### Severity của cost alert

Có thể phân loại:
- **Info:** thay đổi hợp lý hoặc cần quan sát.
- **Warning:** anomaly có khả năng vượt budget hoặc tạo waste đáng kể.
- **High:** spend runaway, resource leak hoặc forecast vượt budget đáng kể.
- **Critical:** cost anomaly đi kèm dấu hiệu compromise, cryptomining, data exfiltration hoặc nguy cơ làm cạn quota khiến dịch vụ trọng yếu gián đoạn.

Cost alert có thể trở thành security incident nếu có dấu hiệu account compromise hoặc workload bất thường. Cần kích hoạt security response thay vì chỉ tạo ticket tiết kiệm chi phí.

### Giảm nhiễu

- Dùng persistence window.
- Deduplicate theo service/resource/anomaly key.
- Cooldown sau khi alert đã mở.
- Gộp nhiều resource thuộc cùng một deployment.
- Suppress có thời hạn cho change đã duyệt.
- Phân biệt data delay với anomaly.
- Chỉ paging ngoài giờ cho mức có tác động đủ lớn.
- Có owner và escalation rõ.

Không suppress vô thời hạn chỉ vì alert thường xuyên xuất hiện. Nếu baseline đã thay đổi hợp lệ, cập nhật model và ngưỡng có review.

## 13. Runbook điều tra cost spike

Runbook cần giúp người trực xác minh anomaly trước khi thay đổi tài nguyên.

### Bước 1: Xác minh dữ liệu

- Kiểm tra billing export freshness.
- Xác định cost model và billing period.
- Kiểm tra currency, tax, credit và adjustment.
- Xác định delta tuyệt đối và tương đối.
- So sánh cùng khung thời gian trước đó.
- Kiểm tra thay đổi giá hoặc SKU.

### Bước 2: Khoanh vùng

- Account/project/region/service.
- Resource type/SKU.
- Team/environment/tag.
- Deployment hoặc IaC change.
- Workload traffic và business volume.
- Shared cost và allocation rule.
- Egress destination hoặc log source.

### Bước 3: Tìm nguyên nhân

Các khả năng thường gặp:
- Autoscaler scale-out liên tục.
- Pod/worker retry storm.
- Resource leak hoặc orphaned resource.
- Log/trace cardinality tăng.
- Data replication hoặc backup chạy lặp.
- Cross-region traffic tăng.
- Public endpoint hoặc bot traffic bất thường.
- Instance type hoặc storage tier thay đổi.
- Tag mất khiến cost bị gán sai.
- Commitment/discount hết hạn.
- Vendor rate hoặc usage pricing thay đổi.
- Credential bị lộ và tạo resource trái phép.

### Bước 4: Chọn mitigation an toàn

- Dừng hoặc giảm workload không thiết yếu đã xác định.
- Sửa autoscaling target hoặc runaway loop sau khi kiểm tra capacity.
- Giới hạn retry hoặc xử lý poison message.
- Tắt log debug quá mức sau khi bảo đảm evidence cần thiết.
- Thu hồi resource orphan sau khi xác minh owner và dependency.
- Chặn traffic bất thường theo security/network process.
- Chuyển storage tier hoặc retention theo policy.
- Đặt quota/rate limit phù hợp.

Không xóa resource, snapshot, log hoặc dữ liệu chỉ vì cost tăng. Có thể là tài nguyên DR, evidence, backup hoặc dependency quan trọng.

### Bước 5: Xác minh và theo dõi

- Kiểm tra cost/usage trend sau mitigation.
- Xác minh service SLI/SLO không suy giảm.
- Theo dõi saturation, queue age và error rate.
- Kiểm tra bill data trễ có cập nhật thêm không.
- Ghi quyết định, owner, thời gian và cost impact.
- Tạo follow-up để xử lý nguyên nhân gốc.

## 14. Runbook cho tài nguyên tăng bất thường

### Compute tăng nhanh

- Xác định resource count và autoscaler event.
- Đối chiếu request rate, queue depth và deployment.
- Kiểm tra scale loop, readiness failure và retry.
- Xác minh node quota và cost impact.
- Nếu không có demand hợp lệ, điều chỉnh theo change process.
- Kiểm tra SLO và rollback.

### Storage tăng nhanh

- Xác định volume/bucket/database và owner.
- Phân loại data, snapshot, backup, log hoặc temporary file.
- Kiểm tra lifecycle, retention và duplicate export.
- Tìm workload tạo dữ liệu.
- Xác minh legal hold/backup policy.
- Chỉ xóa khi owner và policy cho phép.
- Kiểm tra growth sau remediation.

### Network egress tăng

- Nhóm traffic theo destination, region, workload và protocol.
- Kiểm tra replication, backup, CDN, retry và data export.
- Đối chiếu với approved outbound flow.
- Tìm destination mới hoặc bất thường.
- Nếu nghi ngờ exfiltration, kích hoạt security incident.
- Giới hạn egress theo policy và giữ evidence.

### Observability cost tăng

- Kiểm tra log ingestion, trace span và metric cardinality.
- Xác định service/version/label tạo volume.
- Kiểm tra debug logging hoặc retry loop.
- Giảm sampling hoặc retention chỉ khi phù hợp policy.
- Giữ audit/security signals cần thiết.
- Thử thay đổi và xác nhận khả năng điều tra vẫn đủ.

## 15. Các biện pháp tối ưu chi phí có kiểm soát

Cost optimization cần theo quy trình thay đổi và có owner. Các biện pháp thường gặp:

### Compute

- Rightsize instance, node và pod requests/limits.
- Autoscale theo demand thực và metric có ý nghĩa.
- Tắt non-production ngoài giờ nếu không có dependency.
- Dùng spot/preemptible cho workload có thể gián đoạn.
- Tách workload có profile tài nguyên khác nhau.
- Loại bỏ orphaned resource sau xác minh.
- Điều chỉnh batch/concurrency để tăng utilization mà không gây saturation.

### Storage và database

- Chọn storage tier theo access pattern.
- Áp dụng lifecycle/retention.
- Dọn snapshot theo policy.
- Nén hoặc partition dữ liệu khi phù hợp.
- Rightsize database và replica.
- Tách workload read/write nếu có lợi.
- Kiểm tra index hoặc query gây I/O lãng phí.

### Network

- Tối ưu cache/CDN để giảm origin traffic.
- Giảm cross-zone/cross-region transfer không cần thiết.
- Dùng private endpoint khi phù hợp.
- Tối ưu payload compression.
- Kiểm tra retry và replication traffic.

### Observability

- Giảm metric cardinality.
- Dùng sampling có chiến lược.
- Loại log trùng hoặc không có giá trị.
- Điều chỉnh retention theo classification.
- Dùng tier lưu trữ cho dữ liệu ít truy cập.
- Giữ lại audit/security event theo policy.

### Commitments và licensing

- Đánh giá Reserved/Committed Use hoặc savings plan dựa trên steady-state demand.
- Kiểm tra coverage và utilization.
- Tránh cam kết vượt forecast hoặc khóa vào cấu hình sắp thay đổi.
- Review license seat và idle entitlement.
- Ghi owner và ngày hết hạn hợp đồng.

Không mua commitment chỉ vì discount phần trăm cao. Cần mô hình hóa usage tối thiểu, flexibility, term, payment option, risk và kế hoạch thay đổi kiến trúc.

## 16. Budget guardrail và quyền tự động hóa

Một số tổ chức muốn tự động dừng tài nguyên khi vượt budget. Đây là hành động có thể ảnh hưởng production, nên cần guardrail.

### Phân loại hành động

- **Observe:** tạo alert và dashboard annotation.
- **Recommend:** đề xuất resource hoặc service cần review.
- **Throttle:** giới hạn rate hoặc concurrency trong policy đã duyệt.
- **Suspend non-production:** tạm dừng môi trường được xác nhận không phục vụ production.
- **Stop/delete:** hành động có rủi ro cao, cần approval và xác minh dependency.

Không dùng một budget threshold duy nhất để tự động terminate mọi resource. Cost spike có thể do workload critical tăng tải hoặc do billing adjustment; dừng nhầm có thể gây outage.

### Guardrail cần có

- Resource classification và owner.
- Allowlist cho critical/DR/security resources.
- Approval hoặc policy cho destructive action.
- Dry-run và preview.
- Maximum scope và rate of change.
- Rollback/restart procedure.
- Audit log.
- Notification.
- Emergency override có kiểm soát.
- Post-action validation.

### Budget không thay thế quota

Budget thường là cơ chế theo dõi và cảnh báo tài chính. Quota giới hạn lượng resource hoặc API usage ở platform. Nếu cần ngăn runaway resource, có thể cần quota, rate limit, admission policy hoặc guardrail ở provisioning pipeline, không chỉ budget alert.

## 17. Quản lý anomaly theo vòng đời

Một anomaly cần được quản lý từ phát hiện đến đóng, có thể liên kết với incident, change hoặc optimization task.

### Trạng thái gợi ý

- Detected: hệ thống phát hiện thay đổi.
- Triaged: đã xác định owner, scope và mức ảnh hưởng.
- Investigating: đang tìm cost/resource driver.
- Mitigating: đang áp dụng biện pháp.
- Monitoring: đã giảm anomaly, đang xác nhận ổn định.
- Resolved: nguyên nhân và tác động đã được xử lý.
- Accepted: biến động hợp lệ đã được phê duyệt và baseline được cập nhật.
- False positive: alert không phản ánh anomaly thực.

### Record cần lưu

- Anomaly ID.
- Service/account/resource.
- First seen và last seen.
- Baseline và observed value.
- Absolute/relative delta.
- Estimated cost impact.
- Data freshness/confidence.
- Deployment/change context.
- Owner và severity.
- Root cause hoặc giả thuyết.
- Mitigation và validation.
- Follow-up action.
- Approval nếu chấp nhận biến động.
- Baseline update reference.

Không đóng anomaly chỉ vì alert tự clear. Cần xác định nguyên nhân hoặc ghi rõ chưa xác định và tạo follow-up.

## 18. Mẫu cost monitoring và resource anomaly record

Mẫu sau minh họa cấu trúc quản lý theo service. Các ngưỡng và field cần điều chỉnh theo provider, billing model và chính sách nội bộ.

~~~yaml
cost_monitoring:
  service: order-api
  owner_team: commerce-platform
  cost_center: CC-1042
  environment: production
  currency: USD

  allocation:
    required_tags:
      - service
      - team
      - environment
      - cost-center
    shared_cost_method: usage-weighted
    unallocated_cost_alert_percent: 5

  budget:
    monthly_target: 18000
    warning_percent: 75
    high_percent: 90
    breached_percent: 100
    forecast_alert_enabled: true

  anomaly_detection:
    baseline_window_days: 56
    compare_by_day_of_week: true
    minimum_absolute_delta: 250
    relative_increase_percent: 35
    persistence_minutes: 60
    cooldown_minutes: 120
    owner: commerce-platform-oncall

  resource_signals:
    compute:
      replica_growth_alert_percent: 40
      idle_window_hours: 72
    storage:
      growth_rate_alert_percent: 25
    network:
      egress_delta_alert_percent: 50
    observability:
      ingestion_delta_alert_percent: 40

  reliability_guardrails:
    slo_dashboard: "dashboard-reference"
    error_budget_alert: true
    block_destructive_automation: true
    protected_resources:
      - production-database
      - dr-replica
      - security-logging

  operations:
    dashboard: "cost-and-resource-dashboard"
    runbook: "cost-anomaly-runbook"
    alert_route: commerce-platform-oncall
    escalation: finops-and-service-owner

  review:
    last_reviewed: "YYYY-MM-DD"
    next_review: "YYYY-MM-DD"
~~~

Các giá trị như budget, delta, persistence và idle window chỉ là ví dụ. Cần dùng dữ liệu lịch sử, quy mô chi phí, độ trễ billing và mức rủi ro để đặt ngưỡng. Danh sách protected resources phải được quản lý theo inventory thật.

## 19. Ví dụ: chi phí compute tăng sau deployment

Một deployment mới của Order API được phát hành vào đầu giờ làm việc. Trong vòng một giờ, compute spend tăng 65%, số pod tăng gấp đôi nhưng số giao dịch thành công chỉ tăng 4%.

### Điều tra

Đội trực đối chiếu:
- Billing export và thời điểm cập nhật gần nhất.
- Replica count, HPA desired/current và node count.
- Request rate, queue age, CPU/memory và throttling.
- Deployment diff và autoscaling configuration.
- Error rate, readiness failure và retry.
- Cost per successful order.

Phân tích cho thấy readiness probe timeout khiến pod bị restart và autoscaler tiếp tục tăng replica do metric queue length bị giữ cao bởi poison message. Worker retry tạo thêm tải database nhưng không tăng throughput.

### Mitigation

Đội:
1. Dừng rollout theo change procedure.
2. Cô lập poison message theo runbook.
3. Khôi phục consumer version ổn định.
4. Điều chỉnh retry/backoff và autoscaling signal.
5. Theo dõi database saturation và queue age.
6. Xác minh replica count trở về mức hợp lý.
7. Kiểm tra cost rate sau khi billing data cập nhật.

Không terminate node hàng loạt chỉ dựa trên cost alert vì có thể làm giảm capacity trong lúc backlog chưa được xử lý.

### Follow-up

Service owner cập nhật autoscaling policy, thêm alert cho retry amplification và cost per successful order. FinOps xác nhận chi phí phát sinh, allocation và forecast. Incident record liên kết deployment, anomaly, mitigation và action owner.

## 20. Ví dụ: network egress tăng bất thường

Một service báo cost tăng ở network transfer. Request volume không đổi nhưng egress từ một region tăng mạnh.

Đội kiểm tra:
- Destination và region của traffic.
- Data transfer metric theo workload.
- Backup/replication schedule.
- CDN cache hit ratio.
- Retry và response payload size.
- Approved outbound data flow.
- Network policy và recent configuration change.

Nếu traffic đến destination đã phê duyệt và do replication tăng theo kế hoạch, anomaly có thể được chấp nhận và forecast cập nhật. Nếu destination mới không nằm trong inventory, cần xác minh trước; khi có dấu hiệu exfiltration, kích hoạt security incident và containment theo policy.

## 21. Duy trì governance và cải tiến FinOps

Cost monitoring cần là quy trình liên tục giữa engineering, operations, finance và business. Không nên chỉ giao cho finance sau khi hóa đơn đến.

### Nhịp vận hành

- Hằng ngày: xem high-severity anomaly, runaway spend, quota và data freshness.
- Hằng tuần: review service cost trend, resource growth, unallocated spend và action items.
- Hằng tháng: đối chiếu invoice, forecast, budget, commitment và unit economics.
- Theo release: xem cost impact của kiến trúc, resource và data volume thay đổi.
- Theo quý hoặc theo policy: review allocation, owner, commitment và savings opportunities.

Chu kỳ cụ thể cần phù hợp với mức chi phí và tốc độ thay đổi. Dịch vụ có spend lớn hoặc khả năng scale nhanh có thể cần giám sát liên tục hơn.

### Cost review cần có quyết định

Một buổi review nên trả lời:
- Chi phí thay đổi ở đâu và vì sao?
- Phần tăng nào do business growth đã được phê duyệt?
- Phần nào là anomaly hoặc waste?
- Unit cost đang tốt lên hay xấu đi?
- SLO, capacity và DR headroom có bị ảnh hưởng?
- Hành động nào có owner và deadline?
- Cần thay baseline, budget hoặc forecast không?
- Có risk hoặc exception cần phê duyệt không?

### Chỉ số FinOps

Có thể theo dõi:
- Cost allocation coverage.
- Unallocated spend.
- Budget variance.
- Forecast accuracy.
- Cost per successful transaction.
- Idle/underutilized resource spend.
- Commitment coverage/utilization.
- Time to detect và time to resolve cost anomaly.
- Savings realized versus estimated.
- Percentage of optimization actions with SLO validation.

Không coi “savings estimated” là tiết kiệm thực tế. Cần đo sau thay đổi, tính cả chi phí chuyển đổi và xác nhận workload vẫn đáp ứng yêu cầu.

## 22. Đưa cost monitoring vào Operational Readiness Review

ORR cần xác nhận service có thể theo dõi chi phí, giải thích biến động và xử lý tài nguyên tăng bất thường mà vẫn bảo vệ SLO, dữ liệu và khả năng phục hồi.

Các câu hỏi cần trả lời:

- Mọi tài nguyên production có service/team owner và cost allocation tag không?
- Shared cost có phương pháp phân bổ minh bạch không?
- Billing data có nguồn, currency, cost model và freshness rõ không?
- Dashboard phân tích được cost theo service, environment, SKU và region không?
- Có baseline phù hợp với seasonality và workload volume không?
- Budget và forecast có owner, ngưỡng và escalation không?
- Anomaly detection có xét absolute delta, relative delta, persistence và data lag không?
- Resource monitoring có compute, storage, network, database và observability không?
- Có unit economics như cost per successful transaction không?
- Cost alert có liên kết deployment, resource inventory, dashboard và runbook không?
- Có quy trình phân biệt anomaly vận hành với security incident không?
- Rightsizing và cost optimization có kiểm tra SLO, DR và headroom không?
- Destructive automation có allowlist, approval, dry-run và rollback không?
- On-call biết cách điều tra cost spike và resource growth không?
- Có owner và deadline cho anomaly/action item không?
- Cost baseline, budget và allocation được review khi kiến trúc hoặc workload thay đổi không?

Có thể dùng ba trạng thái:

| Trạng thái | Điều kiện liên quan đến cost và resource monitoring |
|---|---|
| **Ready** | Owner/allocation, baseline, budget/forecast, dashboard, actionable alert và runbook đã được kiểm chứng; optimization có SLO guardrail |
| **Ready with actions** | Có gap được giới hạn, cost exposure có thể theo dõi, có owner, deadline và biện pháp bù được phê duyệt |
| **Not ready** | Không xác định được owner/cost driver, không phát hiện được spend runaway hoặc biện pháp tiết kiệm có thể phá dịch vụ mà không có guardrail |

ORR nên lưu cost dashboard, allocation policy, budget/forecast, anomaly test, alert route, runbook, recent review và residual risk. Không kết luận readiness chỉ từ việc provider đã bật cost alert mặc định.

## 23. Những sai lầm thường gặp

**Chỉ xem hóa đơn cuối tháng.** Khi phát hiện, chi phí đã tích lũy. Cần kết hợp billing data với usage telemetry và forecast.

**Chỉ cảnh báo theo budget.** Một anomaly có thể xảy ra khi tổng chi vẫn dưới budget. Cần baseline và anomaly detection.

**Không kiểm tra billing data freshness.** Export trễ có thể tạo cảnh báo sai hoặc che giấu spike. Cần hiển thị thời điểm dữ liệu mới nhất.

**Gộp các loại cost khác semantics.** Invoice, net, amortized và unblended cost không nhất thiết cộng được trực tiếp. Cần định nghĩa cost model.

**Không có tag/owner.** Không biết ai phải điều tra. Cần allocation coverage và unallocated spend alert.

**Dùng average utilization để rightsizing.** Peak và tail workload có thể bị bỏ qua. Cần xem percentile, burst và failover capacity.

**Cắt tài nguyên để đạt budget.** Có thể làm latency, availability hoặc recovery xấu đi. Cần SLO guardrail và rollback.

**Xóa snapshot/log để giảm bill.** Có thể vi phạm retention, compliance hoặc mất evidence. Cần owner và policy approval.

**Cam kết dài hạn dựa trên một tháng usage.** Demand có thể thay đổi. Cần forecast, flexibility và utilization analysis.

**Không phân biệt shared cost.** Allocation sai có thể khiến team đưa ra quyết định sai. Cần driver minh bạch hoặc giữ là shared.

**Suppress alert kéo dài.** Anomaly thật có thể bị che. Cần expiry, owner và review.

**Tự động terminate khi vượt budget.** Có thể dừng database, DR hoặc security control. Cần protected resource, approval và dry-run.

## Kết luận

Theo dõi chi phí cùng cảnh báo tài nguyên tăng bất thường cần kết hợp billing, usage, utilization, workload và kết quả nghiệp vụ. Cost allocation có owner, tag và phương pháp shared cost rõ ràng; baseline cần tính đến seasonality và workload; budget/forecast cần tách khỏi anomaly detection; dashboard và alert cần thể hiện data freshness, cost driver và service impact.

Khi xử lý anomaly, đội phải xác minh dữ liệu, khoanh vùng resource, tìm nguyên nhân và chọn mitigation có kiểm soát. Rightsizing, autoscaling, retention, egress và commitment đều cần được đánh giá cùng SLO, capacity, DR và yêu cầu bảo vệ dữ liệu. Với owner, runbook, guardrail và evidence được duy trì, ORR có thể xác nhận dịch vụ kiểm soát được chi phí và phát hiện sớm các thay đổi tài nguyên bất thường mà vẫn giữ độ tin cậy vận hành.

