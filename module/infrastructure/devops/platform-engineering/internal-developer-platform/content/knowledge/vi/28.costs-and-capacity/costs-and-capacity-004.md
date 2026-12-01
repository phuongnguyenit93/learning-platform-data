# Thiết lập ngân sách, cảnh báo và quota theo nhóm

Một tổ chức có mười nhóm backend cùng sử dụng Internal Developer Platform (IDP). Mỗi nhóm có nhiều services, environments và workloads. Finance đặt ngân sách cloud theo cost center; platform team giới hạn CPU, memory, database tiers và số preview đồng thời; engineering managers cần dự báo chi phí trước release. Tuy nhiên, developer chỉ nhìn thấy một con số budget tổng của cả công ty. Team A tiêu thụ phần lớn GPU capacity, Team B tạo nhiều preview environments tồn tại lâu, còn Team C gần chạm budget do log ingestion tăng sau một lần release. Khi hóa đơn đến, không ai biết cảnh báo đã gửi cho ai, quota nào đã được reserve và request nào được phép vượt giới hạn.

Đây là bài toán **budget governance, alerting và team quota**. Ngân sách giúp tổ chức kiểm soát chi tiêu theo kế hoạch tài chính; cảnh báo giúp phát hiện xu hướng hoặc sự kiện cần hành động; quota giới hạn lượng tài nguyên hoặc mức tiêu thụ được phép trong một scope. Ba cơ chế có quan hệ nhưng không thể thay thế nhau.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như **một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các golden paths. Service catalog, templates, self-service API, policy guardrails, vận hành nền tảng và đo trải nghiệm developer cần phối hợp để mỗi team biết **được phép tiêu thụ bao nhiêu, đang dùng bao nhiêu, có thể sẽ chi bao nhiêu, ai chịu trách nhiệm và cần làm gì khi chạm ngưỡng**.

Nguyên tắc cốt lõi:

> **Budget là cam kết tài chính theo kỳ; quota là giới hạn tiêu thụ theo scope; capacity là khả năng kỹ thuật thực tế. Mỗi giới hạn phải có owner, phạm vi, đơn vị, thời hạn, nguồn dữ liệu, hành vi khi vượt và quy trình exception rõ ràng.**

## 1. Vì sao cần ngân sách và quota theo nhóm?

Nếu chỉ có budget cấp công ty, nhóm engineering khó chủ động quản lý nhu cầu của mình. Nếu chỉ có quota kỹ thuật, tổ chức không biết mức chi tiêu dự kiến và tác động tài chính. Nếu chỉ gửi cảnh báo khi hóa đơn đã tăng, cơ hội can thiệp sớm có thể đã qua.

Budget, alert và quota theo nhóm giúp:

- Phân bổ trách nhiệm tài chính tới team/service có owner.
- Cho developer biết giới hạn trước khi tạo resource.
- Ngăn một team chiếm toàn bộ shared capacity.
- Dự báo chi phí theo release, seasonality và workload growth.
- Phát hiện spend spike, idle resources và resource leakage.
- Tạo exception path cho nhu cầu hợp lệ nhưng vượt mặc định.
- Kết nối cost decisions với reliability, SLO và developer experience.

Mục tiêu là để team có thể tự quản lý trong phạm vi được giao, còn platform và finance có cơ chế bảo vệ toàn tổ chức.

## 2. Phân biệt budget, quota, capacity và reservation

| Khái niệm | Bản chất | Ví dụ | Owner thường gặp |
| --- | --- | --- | --- |
| **Budget** | Mức chi tiêu được duyệt trong một kỳ. | 20.000 USD/tháng cho team-checkout. | Finance/cost owner và team lead. |
| **Quota** | Hạn mức được phép tiêu thụ theo scope và đơn vị. | 120 vCPU requests cho team. | Platform policy owner và team owner. |
| **Capacity** | Năng lực kỹ thuật có thể cấp tại thời điểm kiểm tra. | 40 vCPU allocatable trong region A. | Platform/SRE/provider. |
| **Reservation** | Phần quota hoặc capacity đã giữ cho request. | 8 vCPU pending cho migration window. | Request owner và scheduler/controller. |
| **Forecast** | Dự báo chi tiêu trong tương lai. | Dự kiến cuối tháng đạt 92% budget. | FinOps và service owner. |
| **Limit** | Điều kiện cưỡng chế hoặc cảnh báo. | Không cho preview vượt 8 vCPU. | Policy owner. |

Một team có thể còn budget nhưng hết quota GPU; còn quota CPU nhưng region không có capacity; còn capacity nhưng không có quyền dùng. UI và API phải biểu diễn các trạng thái riêng.

## 3. Mô hình quản trị theo nhiều cấp

Budget và quota thường có hierarchy:

~~~mermaid
flowchart TB
    ORG["Organization budget / policy"]
    DOMAIN["Business domain budget"]
    TEAM["Team budget and quotas"]
    SERVICE["Service budget / quotas"]
    ENV["Environment limits"]
    REQUEST["Individual request"]
    ORG --> DOMAIN --> TEAM --> SERVICE --> ENV --> REQUEST
~~~

Ví dụ:

- Organization đặt cloud spend plan và global GPU quota.
- Domain phân bổ ngân sách cho commerce.
- Team checkout có budget và quota riêng.
- orders-api có giới hạn preview concurrency và database tier.
- Mỗi preview có CPU/memory, storage và TTL caps.

Hierarchy không có nghĩa các mức đều được cộng lại. Parent budget là tổng scope; child budgets là phần được phân bổ từ parent hoặc sub-budgets. Cần định nghĩa rõ **allocation, inheritance và shared pool** để không tính trùng.

## 4. Ai sở hữu budget, quota và capacity?

Không nên mặc định một người/team chịu trách nhiệm cho cả ba.

| Vai trò | Trách nhiệm |
| --- | --- |
| **Finance budget owner** | Duyệt budget, cost center, financial period và chargeback policy. |
| **Team budget owner** | Theo dõi spend/forecast, giải thích variance và đề xuất điều chỉnh. |
| **Service owner** | Quản lý cost drivers, resource profile và nhu cầu service. |
| **Platform policy owner** | Định nghĩa quota, limits, tiers và exception rules. |
| **Capacity owner** | Quản lý shared pools, headroom, reservations và provider constraints. |
| **FinOps** | Phân tích spend, forecast, allocation và anomaly. |
| **Approver** | Phê duyệt exception trong phạm vi được ủy quyền. |
| **Developer/requester** | Chọn profile, purpose, lifetime và theo dõi request của mình. |

Một team lead có thể chịu trách nhiệm budget nhưng không có quyền thay đổi global GPU capacity. Platform operator có thể tăng cluster capacity nhưng không tự ý tăng budget của team.

## 5. Budget scope và cost basis

Trước khi đặt con số, phải định nghĩa budget bao gồm khoản nào:

- Direct application resource costs.
- Shared application resource allocations.
- Platform variable allocations.
- Central-funded platform baseline.
- Organization shared infrastructure.
- Commitments, reservations, discounts và credits.
- Taxes, support fees hoặc account-level charges.
- Retained snapshots, backups và logs.

Budget cần nêu **cost basis**:

- Gross/on-demand equivalent.
- Net billed cost sau discounts/credits.
- Amortized cost phân bổ commitments theo thời gian.
- Fully loaded cost gồm shared allocations.

Không so sánh actual theo net invoice với budget theo gross list price mà không giải thích. Dashboard phải hiển thị currency, billing period, timezone và cost basis.

## 6. Chọn kỳ ngân sách và cách phân bổ

Budget có thể theo:

- Tháng tài chính hoặc tháng lịch.
- Quý/năm.
- Project hoặc release window.
- Experiment có ngày bắt đầu/kết thúc.
- Rolling 30/90 ngày cho spend controls.

Một budget record nên chứa:

- Budget ID và version.
- Scope type/ID: organization, domain, team, service, project.
- Cost center và finance owner.
- Currency và cost basis.
- Amount, effectiveFrom/effectiveTo.
- Included cost pools.
- Thresholds và escalation policy.
- Approvers và review cadence.

### Budget không phải số tiền được tiêu hết

Budget là giới hạn/kế hoạch để lập kế hoạch và quản trị. Một team chi thấp hơn budget có thể là hiệu quả hoặc do trì hoãn release; một team vượt budget có thể do tăng trưởng hợp lệ hoặc lãng phí. Cần xem outcome, reliability và business demand cùng số tiền.

## 7. Baseline, seasonality và forecast

Đặt budget chỉ bằng cách lấy tháng trước cộng 10% có thể bỏ qua thay đổi sản phẩm hoặc mùa vụ.

Forecast nên xem:

- Historical actual theo service/team.
- Traffic và transaction volume.
- Release calendar và planned launches.
- Preview/build/test activity.
- Capacity reservations và commitments.
- Pricing/discount changes.
- Data retention và backup growth.
- Planned migrations hoặc decommission.

### Ví dụ forecast

Team có actual spend 12.000 USD sau 20 ngày của kỳ 30 ngày. Nếu tốc độ chi tiêu giữ nguyên:

\[
\text{Run-rate forecast}
=12{,}000\times\frac{30}{20}
=18{,}000\text{ USD}
\]

Đây là forecast tuyến tính đơn giản. Nếu cuối tháng có release lớn, traffic seasonality hoặc commitment credit, cần model khác. Ghi rõ assumptions thay vì xem run-rate như kết quả chắc chắn.

## 8. Thiết kế budget theo team và service

Một team có thể sở hữu nhiều services với cost profiles khác nhau. Chỉ đặt budget team mà không có service breakdown sẽ khó tìm nguyên nhân vượt.

Ví dụ:

| Scope | Budget tháng | Owner |
| --- | ---: | --- |
| team-checkout | 20.000 USD | Checkout engineering lead |
| orders-api | 9.000 USD | Orders service owner |
| checkout-worker | 5.000 USD | Worker owner |
| checkout-shared-tests | 2.000 USD | Team QA/platform liaison |
| Team reserve/unassigned | 4.000 USD | Team budget owner |

Các con số minh họa. Nếu service budgets là child allocations của team budget, tổng child allocations và reserve không được vượt parent budget nếu policy yêu cầu strict allocation. Phần reserve phải được ghi nhận rõ, không bị tính như một khoản spend thứ hai.

### Team budget envelope

Một envelope có thể gồm:

- Monthly target.
- Warning threshold.
- Forecast threshold.
- Hard spend-control threshold (nếu có).
- Reserved funds cho release/incident.
- Shared cost allocation.
- Unallocated cost treatment.

Budget envelope giúp team thấy cả actual và committed forecast, thay vì chỉ thấy invoice đã đến.

## 9. Budget theo environment class

Chi phí development, preview, staging và production có mục đích khác nhau:

| Environment | Budget/guardrail gợi ý |
| --- | --- |
| Development | Quota nhỏ, TTL và scale-to-zero. |
| Preview | Per-PR cost cap, concurrency limit và expiry. |
| Integration/QA | Team pool, schedule và storage retention. |
| Staging | Budget service/team, release windows và reserved capacity. |
| Performance test | Booking, cost estimate và approval theo thời gian. |
| Production | Forecast/SLO/capacity governance; không auto-stop chỉ vì threshold. |

Đây là gợi ý thiết kế. Production thường cần financial alerts và approval process riêng, còn resource actions phải tuân theo incident/change policy.

## 10. Threshold: cảnh báo trước khi vượt budget

Threshold là mốc kích hoạt hành động. Một mô hình ví dụ:

| Ngưỡng | Loại | Hành động |
| --- | --- | --- |
| 50% | Informational | Hiển thị usage và forecast. |
| 75% | Warning | Thông báo owner, kiểm tra top drivers. |
| 90% | Critical warning | Gửi team lead/FinOps, xem forecast và reservations. |
| 100% | Budget reached | Áp dụng policy đã công bố; có thể yêu cầu approval. |
| Forecast vượt 100% | Predictive alert | Cảnh báo sớm trước khi actual vượt. |

Ngưỡng thực tế tùy risk appetite và độ trễ billing. Không nên chờ actual đạt 100% nếu dữ liệu billing trễ vài ngày.

### Actual threshold và forecast threshold

- **Actual threshold:** spend đã được ghi nhận vượt mốc.
- **Forecast threshold:** dự báo cuối kỳ có thể vượt mốc.
- **Commitment threshold:** actual cộng approved reservations/commitments.
- **Anomaly threshold:** spend tăng bất thường so với baseline.

Một team có actual 70% nhưng forecast 115% cần cảnh báo ngay cả khi chưa chạm 90% actual threshold.

## 11. Forecast-aware budget alert

Một alert hữu ích nên kết hợp:

- Actual spend-to-date.
- Days elapsed/remaining.
- Committed spend/reservations.
- Forecast cuối kỳ.
- Budget remaining.
- Recent growth rate.
- Known launches/maintenance windows.

### Ví dụ

Budget team là 20.000 USD. Actual đến ngày 15 là 11.000 USD; committed forecast còn lại 7.000 USD; dự kiến một load test thêm 3.000 USD.

\[
\text{Projected total}=11{,}000+7{,}000+3{,}000=21{,}000
\]

Forecast vượt budget 1.000 USD (5%). Đây là tín hiệu để review profile/load test hoặc xin budget exception trước khi phát sinh spend.

## 12. Anomaly alerts khác budget alerts

Budget alert trả lời "có sắp vượt kế hoạch không?". Anomaly alert trả lời "mức chi này có bất thường so với baseline không?".

Ví dụ:

- Team còn 60% budget nhưng log ingestion tăng 4 lần trong một ngày.
- Database bill tăng 30% do tier bị thay đổi ngoài dự kiến.
- Một preview tạo load balancer và NAT gateway không được cleanup.
- GPU utilization thấp nhưng reservation giữ cả tuần.

Anomaly detection có thể dùng:

- Absolute amount threshold.
- Percentage change.
- Historical seasonality.
- Per-service baseline.
- Resource/SKU-specific usage.
- Forecast residual.

Không dùng một percentage threshold cho mọi team. Team nhỏ tăng 100 USD có thể là spike lớn; production domain tăng 10% có thể là khoản đáng kể hơn.

## 13. Alert phải có owner, hành động và ngữ cảnh

Một cảnh báo tốt bao gồm:

- Budget ID, team/service/environment và cost center.
- Actual, forecast, threshold và period.
- Cost basis/currency và data freshness.
- Top cost drivers/resource links.
- Thay đổi so với baseline.
- Owner và escalation route.
- Hành động: investigate, rightsizing, cleanup, adjust profile, approve exception.
- Link tới dashboard, catalog và runbook.

Không gửi một thông báo chỉ có câu "Budget exceeded". Người nhận phải biết scope nào vượt, vì sao và bước tiếp theo.

### Ví dụ alert payload

~~~json
{
  "alertId": "budget-alert-042",
  "scope": {"type": "team", "id": "team-checkout"},
  "period": "2026-12",
  "currency": "USD",
  "costBasis": "amortized",
  "actualToDate": 11000,
  "forecastAtPeriodEnd": 21000,
  "budget": 20000,
  "threshold": 0.9,
  "severity": "critical",
  "reason": "FORECAST_OVER_BUDGET",
  "ownerTeamId": "team-checkout",
  "dataFreshness": "2026-12-16T04:00:00Z"
}
~~~

Đây là ví dụ schema. Production payload cần correlation ID, rule version, deduplication key và access-controlled links.

## 14. Alert routing, deduplication và escalation

Một budget alert có thể lặp lại mỗi lần pipeline chạy. Nếu gửi hàng chục thông báo giống nhau, team sẽ bỏ qua.

Thiết kế nên có:

1. **Deduplication:** cùng scope/rule/period chỉ tạo một alert đang mở.
2. **State transitions:** open, acknowledged, investigating, resolved, suppressed.
3. **Cooldown:** giới hạn nhắc lại trong khoảng thời gian.
4. **Escalation:** nếu chưa acknowledge sau SLA, gửi owner/manager/FinOps.
5. **Recovery notification:** thông báo khi forecast trở lại dưới threshold hoặc alert được resolve.
6. **Audit:** ai acknowledge, thay đổi budget hay đóng alert và vì sao.

Routing có thể theo team directory/service catalog. Nếu owner không còn hợp lệ, alert chuyển sang escalation queue thay vì gửi tới một email cũ.

## 15. Alert fatigue và severity

Severity nên phản ánh tác động và thời gian cần hành động:

| Severity | Ví dụ | Kênh |
| --- | --- | --- |
| Info | 50% budget, forecast ổn định. | Dashboard/digest. |
| Warning | 75% actual hoặc forecast tăng nhanh. | Team channel/email digest. |
| High | Forecast vượt budget hoặc anomaly lớn. | Team owner + FinOps. |
| Critical | Spend spike có thể tiếp tục nhanh, resource runaway. | On-call/platform + owner theo policy. |

Không đánh dấu mọi budget threshold là production incident. Một cảnh báo tài chính cần được xử lý theo SLA phù hợp; chỉ escalation như incident khi có nguy cơ vận hành/bảo mật thực sự.

## 16. Quota theo nhóm: các chiều cần quản lý

Quota nên có nhiều dimensions:

- CPU requests/cores.
- Memory requests.
- GPU model/count/hours.
- Persistent storage và snapshot capacity.
- Database instances/cores/storage/IOPS.
- Load balancers/public IPs.
- Concurrent environments/previews.
- CI runner concurrency/minutes.
- Network egress hoặc throughput nếu đo được.
- Retention days/artifact storage.

Không dùng một quota tổng duy nhất cho mọi resource. Một team có thể còn CPU nhưng hết storage hoặc GPU.

### Quota record

Một record nên có:

- Quota ID/version.
- Scope type/ID.
- Resource dimension và unit.
- Limit, current committed usage và pending reservations.
- Effective period/reset rule.
- Parent quota reference.
- Hard/soft/warning behavior.
- Owner, approver và exception policy.

## 17. Hierarchical quotas và inheritance

Quota có thể được phân bổ từ organization xuống domain, team, service và environment. Cần định nghĩa rõ:

- Parent quota có được chia thành child reservations không?
- Child quotas có được điều chỉnh trong kỳ không?
- Team unused quota có thể cho team khác mượn không?
- Shared resources tính vào team nào?
- Service chuyển owner thì quota/reservations chuyển ra sao?
- Parent limit thay đổi có làm child vượt giới hạn không?

### Ví dụ

Organization có 500 vCPU quota cho non-production. Domain commerce được cấp 180 vCPU. Team checkout có 80 vCPU, team catalog 60 vCPU và domain reserve 40 vCPU.

Tổng allocations là 180 vCPU, khớp domain quota. Nếu checkout xin thêm 20 vCPU, phải kiểm tra cả team limit lẫn domain/organization availability. Không chỉ xem quota riêng của checkout.

## 18. Hard quota, soft quota và burst allowance

- **Hard quota:** backend từ chối request vượt limit.
- **Soft quota:** cho phép vượt sau approval/exception.
- **Warning threshold:** cảnh báo trước khi chạm limit.
- **Burst allowance:** cho phép dùng tạm thời phần capacity bổ sung.
- **Reserved quota:** phần đã giữ cho workload hoặc event.
- **Shared pool:** quota/capacity được quản lý tập trung cho nhiều consumers.

Burst cần expiry và priority. Nếu không, mọi team sẽ xem burst như quota mặc định và shared pool mất khả năng dự báo.

### Không phải mọi quota đều nên hard

Preview concurrency có thể hard để tránh noisy neighbor. Production CPU requests có thể soft với approval/capacity review. Data residency/security constraints vẫn hard nếu policy bắt buộc.

## 19. Quota theo resource profiles

Profile có thể tiêu thụ quota units khác nhau:

| Profile | CPU units | Memory units | Preview slots |
| --- | ---: | ---: | ---: |
| XS | 1 | 1 | 1 |
| Small | 2 | 2 | 1 |
| Medium | 4 | 4 | 1 |
| Large | 8 | 8 | 1 |

Đây là unit model minh họa. Backend cần map units về actual resources và kiểm tra mọi dimension. Nếu một profile Medium tiêu thụ 1 vCPU và 2 GiB, unit weights phải phản ánh điều đó và được version hóa.

## 20. Atomic reservations và concurrent requests

Nếu hai developers cùng đọc quota còn 10 vCPU và mỗi người gửi request 8 vCPU, cả hai có thể được chấp nhận nếu check và update không nguyên tử.

### Công thức available quota

\[
\text{Available quota}
=\text{Limit}
-\text{Committed usage}
-\text{Pending reservations}
\]

### Reservation lifecycle

1. Validate identity, scope và policy.
2. Atomically reserve quota trong transaction/locking model phù hợp.
3. Tạo request ID và reservation TTL.
4. Provision resource.
5. Khi thành công, chuyển pending reservation thành committed usage.
6. Khi fail/cancel/expire, release reservation.
7. Reconcile định kỳ với provider inventory.

Idempotency key ngăn retry tạo reservation trùng. Reservation phải có fencing/version để worker cũ không release hoặc consume reservation của request mới.

## 21. Quota và actual provider usage

Quota có thể dựa trên:

- Requested capacity.
- Allocated/provisioned capacity.
- Actual usage.
- Billing consumption.

Chọn metric nào tùy mục tiêu:

| Cách tính | Phù hợp | Rủi ro |
| --- | --- | --- |
| Requests | Capacity reservation và scheduling. | Over-request làm giảm quota dù usage thấp. |
| Provisioned | Giới hạn tài nguyên thực được tạo. | Có thể không phản ánh peak/usage. |
| Actual usage | Metering/chargeback theo consumption. | Không đủ bảo vệ capacity nếu usage burst. |
| Billing | Financial guardrails. | Billing lag và corrections. |

Có thể cần hai loại quota: **capacity quota** dựa trên requests/provisioned và **spend budget** dựa trên forecast/actual. Không dùng actual CPU thấp để cho phép tạo thêm workload nếu requested capacity đã chiếm hết cluster.

## 22. Quota cho shared resources

Một database cluster, broker hoặc observability platform có thể phục vụ nhiều teams. Quota cần gắn với tenant/consumer scope:

- Database count, storage, connections, IOPS.
- Queue/topic count, throughput và backlog.
- Logs ingest GB/ngày và retention.
- Metrics active series.
- CI runner minutes/concurrency.
- Object storage GB-month.

Platform cần bảo vệ global service limits và từng tenant limits. Team quota không được vượt shared pool capacity; shared pool cũng cần headroom cho failure và growth.

## 23. Fairness và ưu tiên giữa các nhóm

Quota không chỉ là phép chia đều. Cần xem:

- Criticality và SLO.
- Business priority/release windows.
- Historical utilization.
- Reserved capacity commitments.
- Noisy-neighbor impact.
- Workload class: production, staging, preview, batch.
- Preemptibility và khả năng retry.

Một policy có thể ưu tiên production workloads, sau đó staging, rồi preview/batch. Nhưng phải công bố tiêu chí và bảo đảm preview không bị starvation vô thời hạn nếu có nhu cầu hợp lệ.

## 24. Budget alert không tự động là lệnh dừng service

Một budget threshold vượt có thể do:

- Traffic tăng và business đang tăng trưởng.
- Incident mitigation cần thêm capacity.
- Billing correction đến muộn.
- Price/discount thay đổi.
- Resource leak hoặc runaway workload.

Hành động tự động phải phù hợp risk:

- Gửi cảnh báo và mở review.
- Chặn tạo non-production resources mới.
- Yêu cầu approval cho profile đắt.
- Scale down preview/temporary workloads theo lifecycle policy.
- Giới hạn variable workloads có thể preempt.
- Giữ production running và chuyển decision tới owner/incident/change process.

**Không tự động stop production chỉ vì budget chạm ngưỡng**, trừ khi có policy business/operational được phê duyệt cụ thể và cơ chế xử lý an toàn.

## 25. Guardrails theo risk tier

| Tier | Ví dụ | Guardrail |
| --- | --- | --- |
| Low | Preview XS, synthetic data, TTL ngắn. | Auto-approve trong team quota. |
| Medium | Staging DB, shared cluster allocation. | Warning/owner confirmation. |
| High | Large DB, GPU, long retention, load test. | Cost/capacity owner approval. |
| Critical | Production capacity, shared control plane. | Change/incident governance riêng. |

Risk tier không chỉ dựa vào giá. Data classification, blast radius, scarcity, SLO và reversibility đều quan trọng.

## 26. Exception workflow và budget reallocation

Exception hợp lệ cần:

- Scope: team/service/resource dimension.
- Amount: incremental budget/quota/capacity.
- Purpose: release, migration, experiment, incident.
- Duration/expiry.
- Estimated cost và capacity impact.
- Funding source hoặc team reserve.
- Approver và policy reference.
- Cleanup/rollback plan.

### Reallocation giữa teams

Nếu Team A không dùng hết budget và Team B cần thêm, không tự động chuyển phần còn lại. Cần:

1. Xác nhận budget owner và finance rules.
2. Kiểm tra forecast của Team A.
3. Xác định amount và effective date.
4. Cập nhật parent/child budget records.
5. Giữ audit và historical mapping.
6. Thông báo cả hai teams.

Quota reallocation cũng cần kiểm tra global capacity và pending reservations; budget transfer không tự tạo capacity kỹ thuật.

## 27. Budget và quota APIs

IDP có thể cung cấp các API:

- GET /budgets: budget theo scope được phép xem.
- GET /budgets/{id}/forecast: actual/forecast/thresholds.
- GET /quotas: limits, committed usage, reservations.
- POST /quota-reservations: giữ quota cho request.
- POST /budget-exceptions: yêu cầu exception.
- POST /quota-adjustments: đề xuất điều chỉnh quota.
- GET /alerts: trạng thái cảnh báo.

### Ví dụ budget response

~~~json
{
  "budgetId": "budget-team-checkout-2026-12",
  "scope": {"type": "team", "id": "team-checkout"},
  "period": "2026-12",
  "currency": "USD",
  "costBasis": "amortized",
  "budget": 20000,
  "actualToDate": 11000,
  "committedForecast": 7000,
  "projectedTotal": 21000,
  "thresholds": [0.75, 0.9, 1.0],
  "status": "forecast-over-budget",
  "ownerTeamId": "team-checkout"
}
~~~

### Ví dụ quota response

~~~json
{
  "scope": {"type": "team", "id": "team-checkout"},
  "dimension": "cpu-requests",
  "unit": "vCPU",
  "limit": 80,
  "committed": 54,
  "pendingReservations": 8,
  "available": 18,
  "policyVersion": 5,
  "effectiveUntil": "2026-12-31T23:59:59Z"
}
~~~

Các response minh họa. Backend phải tính scope từ authenticated identity, không tin team ID tùy ý từ client.

## 28. Service catalog và dashboard cho team

Team view nên trả lời:

- Budget tháng/quý là bao nhiêu?
- Actual, forecast và committed spend hiện tại?
- Top services/resources đang tiêu thụ?
- Shared allocation và unallocated cost là bao nhiêu?
- Quota từng dimension còn lại?
- Pending reservations nào đang giữ quota?
- Alerts nào đang mở, ai đang xử lý?
- Exception nào sắp hết hạn?
- Có resource idle/retained nào cần review?

Service view nên drill down tới environments và resource details. Developer chỉ cần thấy scope mình được phép truy cập; finance có thể xem cost center totals và invoice detail.

## 29. Policy-as-code cho budget và quota

Policy nên được quản lý như code/config có version:

- Scope và selector.
- Limit/threshold/unit.
- Effective dates.
- Hard/soft/warning behavior.
- Exemptions và approver.
- Alert routing/escalation.
- Reservation semantics.
- Enforcement action.
- Audit requirements.

### Ví dụ policy

~~~yaml
policy:
  id: team-preview-guardrails
  version: 4
  scope:
    teamLabel: platform.owner-team
    environmentClass: preview
  quotas:
    concurrentEnvironments: 10
    cpuRequests: 32
    maxLifetimeHours: 72
  budget:
    monthlyForecastWarning: 0.75
    monthlyForecastCritical: 0.90
  enforcement:
    onQuotaExceeded: deny-with-remediation
    onBudgetCritical: require-owner-review
  ownerTeamId: team-platform
~~~

Ví dụ minh họa. Policy engine phải validate schema, authority, effective dates và interaction với parent quotas. Client không được gửi policy overrides trong provisioning request.

## 30. Reconciliation và xử lý dữ liệu trễ

Budget/alert/quota dựa trên nhiều nguồn có độ trễ khác nhau:

- Billing exports có thể trễ giờ/ngày và được restate.
- Provider inventory có thể cập nhật chậm.
- Kubernetes metrics có thể thiếu hoặc stale.
- Team directory thay đổi ownership.
- Reservation controller có thể crash giữa workflow.

Cần reconciliation:

1. Billing actual với invoice/provider source.
2. Resource inventory với registry và quota committed usage.
3. Pending reservations với request/provisioning status.
4. Team/service ownership với directory/catalog.
5. Alert state với current budget/forecast.
6. Exceptions với expiry và approval records.

Khi data stale, UI phải cho biết thời điểm cập nhật cuối và không giả định usage bằng 0. Quota kỹ thuật nên dựa trên provider/registry state đủ mới; budget alert có thể hiển thị provisional forecast cho tới khi billing close.

## 31. Metrics đo hiệu quả governance

| Nhóm | Metric | Ý nghĩa |
| --- | --- | --- |
| **Budget variance** | Actual/forecast so với budget. | Độ chính xác kế hoạch và khả năng kiểm soát. |
| **Forecast accuracy** | Sai số forecast theo team/service/kỳ. | Chất lượng dự báo. |
| **Alert action rate** | Tỷ lệ alert được acknowledge và có hành động. | Alert hữu ích đến đâu. |
| **Alert noise rate** | Tỷ lệ alert trùng/false positive. | Nguy cơ alert fatigue. |
| **Quota utilization** | Committed/pending usage so với limit. | Phân bổ quota có phù hợp không. |
| **Quota rejection rate** | Request bị chặn theo reason code. | Tìm bottlenecks hoặc quota sai. |
| **Reservation utilization** | Phần reservation thực sự được dùng. | Capacity bị giữ nhưng không dùng. |
| **Exception rate** | Tỷ lệ requests cần vượt default policy. | Profile/quota có phù hợp không. |
| **Unallocated spend** | Spend chưa gắn owner. | Data governance. |
| **Idle/orphan spend** | Cost của resource không còn mục đích. | Lifecycle effectiveness. |
| **Team fairness** | Chênh lệch access/utilization giữa teams có nhu cầu tương đương. | Phát hiện noisy neighbor/starvation. |
| **Developer task success** | Tỷ lệ request/estimate hoàn tất self-service. | DX và adoption. |

Không tối ưu một metric đơn lẻ. Quota rejection thấp có thể do limits quá rộng; budget variance thấp có thể do team không dám triển khai. Cần đọc cùng business output, reliability và developer feedback.

## 32. Tình huống thực tế: Team checkout forecast vượt budget và chạm GPU quota

Một tổ chức có bốn domains và mười hai teams. Team checkout có:

- Monthly budget 20.000 USD.
- Actual spend 11.000 USD vào ngày 15.
- Committed forecast còn 7.000 USD.
- Load test dự kiến 3.000 USD.
- Team quota 80 vCPU, committed usage 54 vCPU và pending reservations 8 vCPU.
- GPU quota 4 units, đang dùng 3; performance test cần thêm 2 units.
- Shared cluster có 18 vCPU allocatable nhưng cần giữ 6 vCPU safety headroom.
- Preview alert 90% được gửi hàng ngày, nhưng không có deduplication.
- Team owner chuyển sang nhóm khác, service catalog chưa cập nhật.
- Một exception cho migration đã hết hạn nhưng reservation chưa được release.

### Nhiệm vụ

1. Tính forecast spend sau load test và so với budget.
2. Tính available CPU quota và xác định request mới có vượt limit không.
3. Đánh giá GPU request và capacity headroom.
4. Thiết kế budget alert thresholds và routing.
5. Xử lý duplicate alerts và expired exception.
6. Xác minh owner mới và cost center.
7. Thiết kế reservation release/reconciliation.
8. Quyết định có thể reallocate quota/budget từ team khác hay không.
9. Xây reason codes và approval path.
10. Chọn metrics để đánh giá fairness, forecast accuracy và DX.

### Một hướng giải quyết tham khảo

Forecast sau load test là 11.000 + 7.000 + 3.000 = 21.000 USD, vượt budget 1.000 USD (5%). Đây là forecast alert cần team owner/FinOps review trước khi chạy test. Available CPU quota là 80 - 54 - 8 = 18 vCPU; tuy nhiên cluster chỉ có 18 vCPU allocatable trước khi trừ safety headroom 6, tức tối đa 12 vCPU requestable nếu các constraints khác phù hợp. GPU quota còn 1 unit, trong khi request cần 2; cần giảm scope, chia lịch hoặc xin exception và capacity approval. Alert 90% nên deduplicate theo team/budget/period/rule version, có acknowledge và escalation. Owner transfer phải được cập nhật theo effective date; exception hết hạn cần đối soát và release reservation nếu không còn workload. Không reallocate quota/budget chỉ dựa vào số liệu unused; cần xác minh owner, pending commitments, finance approval và global capacity.

## 33. Lộ trình triển khai

### Giai đoạn 1 — Taxonomy và ownership

- Stable IDs cho organization/domain/team/service/cost center.
- Budget owner, quota owner, capacity owner và approvers.
- Cost basis, period và included cost pools.
- Team directory và effective-dated ownership.

### Giai đoạn 2 — Budget visibility và forecasting

- Actual, committed spend và forecast theo team/service.
- Thresholds và alert payload.
- Cost drivers và unallocated queue.
- Dashboard và routing theo owner.

### Giai đoạn 3 — Quota và reservations

- Multi-dimensional hierarchical quotas.
- Committed usage và pending reservations.
- Atomic reservation/idempotency.
- Fairness, hard/soft limits và burst policy.

### Giai đoạn 4 — Guardrails và exceptions

- Admission checks cho provisioning.
- Budget/capacity approvals theo risk tier.
- Exception expiry/reconciliation.
- Safe enforcement cho non-production và production.

### Giai đoạn 5 — FinOps và DX feedback

- Forecast/alert accuracy.
- Quota fairness và reservation utilization.
- Unit economics và lifecycle spend.
- Showback/chargeback quality.
- Điều chỉnh profiles, policies và capacity plans.

~~~mermaid
flowchart LR
    OWN["Owners + scopes"]
    BUD["Budget + forecast"]
    ALERT["Thresholds + alerts"]
    QUOTA["Hierarchical quotas"]
    RES["Atomic reservations"]
    ADMIT["Policy admission + exceptions"]
    OBS["Reconcile + metrics"]
    OWN --> BUD --> ALERT --> QUOTA --> RES --> ADMIT --> OBS
    OBS -. "review and tune" .-> BUD
~~~

## 34. Những sai lầm thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| **Budget = quota.** | Financial plan bị dùng như resource limit. | Quản lý hai policy độc lập. |
| **Quota = capacity.** | Request hợp lệ vẫn fail hoặc overcommit. | Kiểm tra provider capacity riêng. |
| **Chỉ có budget cấp công ty.** | Team không biết trách nhiệm và drivers. | Team/service envelopes và owner. |
| **Chỉ cảnh báo actual cuối kỳ.** | Không có thời gian can thiệp. | Forecast-aware alerts. |
| **Alert lặp mỗi lần pipeline chạy.** | Alert fatigue. | Dedup, cooldown và state machine. |
| **Không có alert owner.** | Cảnh báo không được xử lý. | Routing qua catalog/team directory. |
| **Hard-stop mọi workload khi vượt budget.** | Có thể gây downtime và vi phạm SLO. | Risk-aware guardrails. |
| **Không tính pending reservations.** | Concurrent requests vượt quota. | Atomic reservations. |
| **Quota một chiều CPU.** | Bỏ qua memory, GPU, storage, IOPS. | Multi-dimensional quotas. |
| **Quota unused tự động cho team khác.** | Phá commitments và fairness. | Reallocation có owner/approval. |
| **Exception không expiry.** | Giới hạn tạm thời trở thành mặc định. | Expiry và reconciliation. |
| **Owner mapping stale.** | Alert/budget gửi nhầm người. | Effective-dated ownership. |
| **Không phân biệt forecast với actual.** | Team phản ứng sai với số liệu provisional. | Hiển thị basis và freshness. |
| **Không có reconciliation.** | Reservations, inventory và billing lệch nhau. | Periodic/event-driven reconciliation. |

## 35. Checklist vận hành

### Budget và ownership

- [ ] Budget có scope, period, currency, cost basis và included pools.
- [ ] Finance owner và team budget owner được xác định.
- [ ] Team/service budgets không double-count parent allocations.
- [ ] Forecast gồm actual, commitments và known upcoming demand.
- [ ] Ownership mapping có effective dates và escalation.

### Alerts

- [ ] Actual, forecast, commitment và anomaly thresholds được tách.
- [ ] Alert có owner, scope, reason, amount, freshness và action.
- [ ] Deduplication, cooldown, acknowledge và escalation hoạt động.
- [ ] Recovery/resolve notifications và audit có đầy đủ.
- [ ] Alert severity phản ánh urgency và impact.

### Quota và capacity

- [ ] Quota có scope, dimension, unit, limit và policy version.
- [ ] Hierarchical inheritance và shared pools được định nghĩa.
- [ ] Committed usage và pending reservations được tính.
- [ ] Atomic reservation/idempotency/release được kiểm tra.
- [ ] Provider capacity, safety headroom và constraints được kiểm tra riêng.
- [ ] Hard/soft/burst rules có owner và expiry.

### Governance và DX

- [ ] Exception có purpose, amount, approver và expiry.
- [ ] Budget alerts không tự động dừng production ngoài policy.
- [ ] Service catalog có budget/quota owner và dashboard links.
- [ ] APIs enforce scope từ authenticated identity.
- [ ] Metrics đo forecast, alert noise, quota fairness, reservation utilization và DX.

## 36. Ghi nhớ

- **Budget là kế hoạch tài chính; quota là giới hạn tiêu thụ; capacity là khả năng kỹ thuật.** Phải kiểm tra và hiển thị riêng.
- **Budget và quota cần hierarchy** từ organization/domain/team/service/environment với allocation và inheritance rõ.
- **Budget cần cost basis, period, scope, owner và forecast.** Actual-to-date không đủ để biết cuối kỳ có vượt hay không.
- **Forecast-aware alerts** tạo thời gian để team điều chỉnh trước khi actual vượt budget.
- **Alert phải có owner, context, reason code, deduplication, escalation và hành động.**
- **Quota cần nhiều dimensions** như CPU, memory, GPU, storage, concurrency và runner minutes.
- **Available quota phải trừ committed usage và pending reservations.** Concurrent requests cần atomic reservation.
- **Capacity phải trừ system reserve, safety headroom và provider constraints.**
- **Hard/soft limits, burst và exceptions** cần policy owner, purpose và expiry.
- **Không tự động stop production chỉ vì budget vượt ngưỡng.** Hành động phải xét SLO, incident, business impact và authority.
- **Reconciliation giữa billing, inventory, reservations, team directory và alerts** giữ dữ liệu đáng tin cậy.
- **IDP là sản phẩm nội bộ:** budget, alert và quota cần xuất hiện ngay trong catalog và self-service workflow để developer hiểu giới hạn trước khi tạo tài nguyên.

**Câu hỏi tự ôn tập:** Một team có budget tháng, nhiều services, shared Kubernetes/GPU pools, preview quotas và các reservations đang chờ; forecast dự báo vượt budget, alert gửi trùng, owner vừa chuyển team và một exception hết hạn. Hãy thiết kế **budget hierarchy, forecast model, threshold/routing/dedup, multi-dimensional quota, atomic reservations, capacity headroom, exception/reallocation approval, reconciliation và dashboard**. Làm thế nào để bảo vệ ngân sách và shared capacity mà vẫn giữ được self-service và không gây downtime ngoài ý muốn?
