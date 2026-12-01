# Hiển thị ước lượng và giới hạn trước khi người dùng yêu cầu tài nguyên

Một developer mở Internal Developer Platform (IDP), chọn template cho một service mới và nhấn tạo môi trường staging. Form chỉ hỏi tên service và region. Vài phút sau, một database lớn, hai load balancers, storage và một node pool được cấp. Developer không biết môi trường dự kiến tốn bao nhiêu mỗi giờ, quota còn lại của team là bao nhiêu, capacity trong region có đủ không hoặc tài nguyên sẽ tồn tại tới khi nào. Cuối tháng, team nhận khoản chi phí cao ngoài dự kiến. Platform team cũng gặp tình trạng một nhóm tạo quá nhiều previews làm shared cluster hết capacity, ảnh hưởng những teams khác.

Đây là vấn đề **cost và capacity transparency trước khi provisioning**. IDP cần cho người dùng biết lựa chọn của họ có ý nghĩa gì về chi phí, quota, capacity, thời hạn và giới hạn chính sách trước khi họ gửi request. Ước lượng tốt giúp developer chọn đúng profile; giới hạn rõ giúp platform bảo vệ shared capacity, budget và reliability.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như **một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những golden paths. Service catalog, templates, self-service APIs, guardrails, vận hành nền tảng và đo trải nghiệm developer cần phối hợp để mỗi request có thể được đánh giá trước: **tài nguyên nào sẽ được tạo, chi phí ước tính bao nhiêu, giới hạn nào áp dụng, capacity có sẵn không và cần approval nào?**

Nguyên tắc cốt lõi:

> **Hiển thị estimate, quota và capacity trước khi người dùng xác nhận. Phải giải thích giả định, nguồn dữ liệu, độ mới và điều kiện giới hạn; request chỉ được chấp nhận khi backend kiểm tra lại policy và observed capacity.**

## 1. Vì sao phải hiển thị trước khi provisioning?

Nếu người dùng chỉ biết chi phí sau khi resource đã chạy, họ khó chọn profile phù hợp và khó chịu trách nhiệm cho quyết định tiêu thụ.

Một pre-request view tốt giúp:

- Chọn đúng CPU, memory, database tier, storage và retention.
- So sánh cost giữa profiles và environment classes.
- Biết quota/team budget còn lại và mức sử dụng hiện tại.
- Biết shared pool/region có đủ capacity hay không.
- Hiểu request cần approval hoặc vượt giới hạn nào.
- Hiểu TTL, expiry, autoscaling và chi phí khi giữ resource lâu hơn.
- Giảm request sai, ticket thủ công và provisioning thất bại.
- Giúp platform lập kế hoạch capacity và tránh noisy neighbors.

Đây là một phần của developer experience. Người dùng nên có thể trả lời câu hỏi "Nếu chọn profile này và giữ trong bảy ngày thì tôi đang yêu cầu điều gì?" trước khi xác nhận.

## 2. Phân biệt estimate, actual, forecast, quota và capacity

Các khái niệm này cần được đặt tên rõ trong UI và API:

| Khái niệm | Ý nghĩa | Câu hỏi trả lời |
| --- | --- | --- |
| **Estimate** | Dự kiến chi phí cho cấu hình và thời gian giả định. | Nếu tạo theo cấu hình này, có thể tốn bao nhiêu? |
| **Actual** | Chi phí đã được billing/usage source ghi nhận. | Đến hiện tại đã phát sinh bao nhiêu? |
| **Forecast** | Dự báo chi phí tương lai dựa trên usage và giả định. | Cuối kỳ có thể tốn bao nhiêu? |
| **Quota** | Hạn mức được cấp cho một scope/user/team/service. | Scope này được phép yêu cầu tối đa bao nhiêu? |
| **Budget** | Kế hoạch chi tiêu tài chính trong một kỳ. | Mức chi dự kiến/được duyệt là bao nhiêu? |
| **Capacity** | Năng lực kỹ thuật khả dụng của pool/region/provider. | Hệ thống có thể cấp tài nguyên ngay không? |
| **Reservation** | Phần capacity hoặc quota đã được giữ cho request/consumer. | Phần nào đã được cam kết cho ai? |
| **Limit** | Ràng buộc tối đa hoặc điều kiện chặn. | Khi nào request bị từ chối hoặc cần approval? |

Quota còn trống không đảm bảo capacity còn trống. Budget còn tiền không đảm bảo provider có GPU ở region đó. Capacity còn không có nghĩa user có quyền dùng. UI cần hiển thị riêng từng trạng thái.

## 3. Mô hình trải nghiệm trước request

Một flow tham khảo:

~~~mermaid
flowchart TD
    START["Developer selects service / template"]
    PROFILE["Choose environment and resource profile"]
    EST["Calculate cost estimate and assumptions"]
    LIMIT["Check quota, budget, policy and capacity"]
    VIEW["Show estimate, limits, availability and TTL"]
    DECIDE{"User decision"}
    EDIT["Change profile, region, size or lifetime"]
    APPROVE["Request approval / exception"]
    SUBMIT["Submit request"]
    RECHECK["Backend revalidates current state"]
    CREATE["Provision resources"]
    RESULT["Publish actual usage and status"]
    START --> PROFILE --> EST --> LIMIT --> VIEW --> DECIDE
    DECIDE -->|"Adjust"| EDIT --> EST
    DECIDE -->|"Needs approval"| APPROVE --> SUBMIT
    DECIDE -->|"Confirm"| SUBMIT
    SUBMIT --> RECHECK --> CREATE --> RESULT
~~~

Estimate và pre-check được thực hiện khi người dùng cấu hình. Backend vẫn phải tính lại lúc submit vì giá, quota, capacity, membership và policy có thể thay đổi giữa hai thời điểm.

## 4. Các chiều cần hiển thị trước khi request

Một màn hình hữu ích nên nhóm thông tin theo quyết định:

1. **Configuration:** profile, resource sizes, region, replicas, storage, retention, autoscaling.
2. **Estimated cost:** hourly/daily/monthly hoặc lifetime estimate.
3. **Quota:** current usage, pending reservations, remaining quota và limit.
4. **Budget:** actual/forecast so với budget, nếu người dùng có quyền xem.
5. **Capacity:** pool/region availability, headroom và reservation status.
6. **Policy:** approval, TTL, data class, network/security restrictions.
7. **Uncertainty:** price freshness, capacity freshness, assumptions và excluded items.

Không nên đưa mọi metric nội bộ vào form. Chọn thông tin ảnh hưởng trực tiếp tới quyết định và cung cấp đường dẫn tới breakdown chi tiết.

## 5. Ước lượng chi phí bắt đầu từ resource profile

Template hoặc service catalog có thể cung cấp profiles đã được platform team chuẩn hóa:

| Profile | Ví dụ cấu hình | Use case |
| --- | --- | --- |
| **XS** | 0.25 vCPU, 512 MiB, minimal storage | Demo, smoke test, small preview |
| **Small** | 0.5 vCPU, 1 GiB, basic storage | Development, light integration |
| **Medium** | 1 vCPU, 2 GiB, standard storage | Shared QA, typical staging |
| **Large** | 2 vCPU, 4 GiB, higher IOPS | Load test, migration validation |
| **Custom** | Theo request và policy | Workload đặc thù có owner |

Đây là ví dụ profile, không phải cấu hình chuẩn cho mọi nền tảng. Profile nên mô tả workload suitability, limits, autoscaling, data profile và TTL, không chỉ CPU/memory.

### Profile phải là sản phẩm có owner

Mỗi profile cần:

- Profile ID/version và owner team.
- Resource requests/limits và maximum scale.
- Database/storage/network defaults.
- TTL/maximum lifetime.
- Data classification/secret/network constraints.
- Pricing assumptions và supported regions.
- SLO/capacity class nếu có.
- Ngày review và deprecation policy.

Khi profile đổi, estimate history cần giữ version để có thể giải thích request đã được duyệt theo cấu hình nào.

## 6. Cost estimate: mô hình tính cơ bản

Một estimate có thể tổng hợp resource costs:

\[
\text{Estimated cost}
=\sum_{r=1}^{n}
\left(\text{estimated usage}_r
\times\text{unit price}_r\right)
+\text{allocated shared costs}
\]

Ví dụ, một preview chạy 72 giờ có:

- Compute: 0.08 USD/giờ.
- Database: 0.05 USD/giờ.
- Storage: 0.01 USD/giờ.
- Shared gateway/observability allocation: 0.02 USD/giờ.

\[
\text{Estimate}=72\times(0.08+0.05+0.01+0.02)
=11.52\text{ USD}
\]

Đây là phép tính minh họa. Thực tế cần tính egress, backups, snapshots, requests, minimum billing increments, discounts, taxes và provider-specific pricing nếu nằm trong scope.

### Hiển thị breakdown

| Thành phần | Đơn giá giả định | 72 giờ |
| --- | ---: | ---: |
| Compute | 0.08 USD/giờ | 5.76 USD |
| Database | 0.05 USD/giờ | 3.60 USD |
| Storage | 0.01 USD/giờ | 0.72 USD |
| Shared allocation | 0.02 USD/giờ | 1.44 USD |
| **Tổng estimate** | **0.16 USD/giờ** | **11.52 USD** |

Breakdown giúp developer thấy lựa chọn nào ảnh hưởng chi phí. Không chỉ hiển thị một con số tổng không giải thích được.

## 7. Ước lượng theo thời gian và lifecycle

Temporary environments có TTL; staging có thể tồn tại lâu hơn; database snapshots có thể tiếp tục tính phí sau khi workload dừng.

Estimate nên phân biệt:

- **Provisioned runtime:** compute/database/volume khi environment chạy.
- **Scale-to-zero/sleep:** chi phí còn lại khi workload dừng.
- **Storage retention:** disk, object storage, snapshots, backups.
- **Network:** public IP, NAT, load balancer và egress.
- **Cleanup/retention tail:** chi phí sau khi environment kết thúc.
- **Shared baseline:** phần central-funded hoặc allocated theo policy.

### Ví dụ lifecycle estimate

Một preview dự kiến chạy 24 giờ và giữ test report thêm 7 ngày. Estimate có thể gồm:

1. 24 giờ compute/database.
2. 24 giờ gateway/traffic estimate.
3. 7 ngày object storage cho report.
4. Snapshot nếu policy yêu cầu.

Nếu chỉ tính runtime, người dùng sẽ không thấy chi phí giữ data sau khi preview bị xóa.

## 8. Estimate cần nói rõ cost basis

Provider pricing và finance reports có thể khác nhau:

- On-demand/list price.
- Net price sau discounts/credits.
- Amortized cost sau khi phân bổ commitments.
- Reserved capacity price.
- Currency conversion và tax.

UI phải ghi rõ estimate dùng cost basis nào. Không so sánh một profile bằng list price với profile khác bằng amortized price.

### Những khoản có thể chưa bao gồm

- Tax, support plan hoặc account-level fees.
- Egress, cross-region transfer và request charges chưa biết.
- Discounts/credits/commitment benefits chưa được áp dụng.
- Shared costs chưa có allocation driver.
- Retained backups hoặc provider minimum charges.

Nếu chưa thể ước lượng, ghi "chưa bao gồm" hoặc hiển thị range; không mặc định bằng 0.

## 9. Estimate là khoảng giá có giả định, không phải lời hứa

Một số usage chưa biết trước:

- Traffic và request volume.
- Autoscaling replicas.
- Database I/O và storage growth.
- Log/trace ingestion.
- Egress và cross-zone traffic.
- Backup frequency và retention.

Có thể hiển thị:

- **Base estimate:** mức sử dụng dự kiến theo profile.
- **Expected range:** khoảng thấp/cao theo assumptions.
- **Maximum exposure:** chi phí nếu chạm configured maximum trong thời hạn.

Ví dụ:

~~~text
Estimated cost for 72 hours
Base estimate:                    14 USD
Expected range:                   12-18 USD
Maximum configured exposure:      26 USD
Pricing snapshot:                 refreshed 20 minutes ago
~~~

Range cần có phương pháp tính và không được gọi là guaranteed cap nếu platform không enforce hard limit.

## 10. Estimate confidence và freshness

Một estimate có thể dùng pricing snapshot cũ hoặc historical usage không đại diện workload hiện tại.

Thông tin nên đi kèm:

- Pricing source và last updated timestamp.
- Billing currency và cost basis.
- Profile version và assumptions.
- Historical usage window.
- Capacity snapshot timestamp.
- Allocation rule version.
- Confidence level hoặc known exclusions.

### Trạng thái dữ liệu

| Trạng thái | Ý nghĩa | Cách hiển thị |
| --- | --- | --- |
| **Fresh** | Nguồn được cập nhật trong freshness window. | Estimate/capacity bình thường. |
| **Stale** | Dữ liệu cũ hơn ngưỡng. | Cảnh báo và thời điểm cập nhật cuối. |
| **Estimated** | Dựa trên model/historical usage. | Hiển thị assumptions/range. |
| **Unavailable** | Không lấy được dữ liệu. | Nêu rõ phần chưa kiểm tra. |
| **Unknown** | Nguồn mâu thuẫn hoặc thiếu mapping. | Không giả định bằng 0 hoặc available. |

Với resource high-cost hoặc scarce capacity, dữ liệu quá stale có thể yêu cầu recheck/approval trước khi submit.

## 11. Quota: giới hạn tiêu thụ theo scope

Quota là mức sử dụng tối đa được phép trong một scope. Có thể áp dụng:

- Per user.
- Per team.
- Per service.
- Per environment.
- Per namespace/project.
- Per account/region.
- Per resource class.
- Per billing period hoặc rolling window.

Ví dụ:

| Scope | Quota | Đơn vị |
| --- | ---: | --- |
| Team checkout | 120 | vCPU requests |
| Team checkout | 256 | GiB memory requests |
| orders-api previews | 10 | Concurrent environments |
| Team checkout | 5,000 | USD monthly budget guardrail |
| One preview | 8 | vCPU maximum |
| One preview | 7 | Days maximum lifetime |

Các giá trị chỉ minh họa. Quota cần gắn với policy version, owner và effective period.

## 12. Quota khác budget và capacity

| Tình huống | Quota | Budget | Capacity | Kết quả |
| --- | --- | --- | --- | --- |
| Team còn quota, provider hết GPU | Available | Available | Unavailable | Chờ hoặc chọn region/profile khác. |
| Team hết quota nhưng cluster còn node | Exhausted | Available | Available | Request bị giới hạn hoặc cần exception. |
| Budget vượt ngưỡng nhưng quota còn | Available | Warning/exceeded | Available | Cảnh báo/approval theo policy. |
| Capacity và quota còn nhưng user không có role | Available | Available | Available | Authorization denied. |
| Shared pool có headroom nhưng environment chạm TTL max | Available | Available | Available | Renewal/exception theo lifecycle policy. |

Quota là policy allowance; capacity là khả năng kỹ thuật; budget là ràng buộc tài chính. Một request chỉ được cấp khi tất cả điều kiện cần thiết đều đạt.

## 13. Hard limits, soft limits và warning thresholds

Không phải mọi ngưỡng đều có cùng hành vi:

- **Hard limit:** vượt ngưỡng thì backend từ chối request hoặc scale action.
- **Soft limit:** có thể vượt sau approval/exception hoặc policy override.
- **Warning threshold:** thông báo trước khi chạm limit.
- **Target:** mức vận hành mong muốn, không phải giới hạn cưỡng chế.
- **Safety reserve:** capacity giữ lại cho failover/burst; không được coi là available.

### Ví dụ quota thresholds

| Mức sử dụng | Hành vi |
| --- | --- |
| Dưới 70% | Hiển thị usage bình thường. |
| 70–85% | Cảnh báo và gợi ý cleanup/rightsizing. |
| 85–100% | Cảnh báo rõ, kiểm tra pending reservations. |
| Vượt 100% | Chặn request mới hoặc yêu cầu exception theo policy. |

Các ngưỡng là ví dụ. Không dùng màu cảnh báo thay cho reason code và hành động rõ ràng.

## 14. Hierarchical quota và quota inheritance

~~~mermaid
flowchart TB
    ORG["Organization quota"]
    DOMAIN["Domain quota"]
    TEAM["Team quota"]
    SERVICE["Service quota"]
    ENV["Environment quota"]
    ORG --> DOMAIN --> TEAM --> SERVICE --> ENV
~~~

Một request cần kiểm tra tất cả scope liên quan. Nếu team quota còn 20 vCPU nhưng organization quota còn 8 vCPU, request 12 vCPU không thể được cấp.

### Quy tắc cần định nghĩa

- Quota parent có được chia thành child reservations không?
- Child quota có thể lớn hơn parent không?
- Quota unused của team có được chia sẻ lại không?
- Team transfer thì reservation chuyển theo ai?
- Resource shared được tính vào scope nào?
- Pending requests có giữ quota tạm thời không?

Không cộng quota của child scopes để suy ra parent capacity nếu chúng có overlap hoặc không phải allocations độc lập.

## 15. Quota reservations và concurrent requests

Nếu hai users đồng thời nhìn thấy quota còn 10 vCPU rồi mỗi người submit 8 vCPU, hệ thống có thể cấp tổng 16 vCPU dù limit chỉ 10.

Giải pháp:

1. Tạo reservation nguyên tử tại submit.
2. Tính cả committed usage và pending reservations.
3. Gắn reservation với request ID, owner, TTL và scope.
4. Chuyển reservation thành usage khi provisioning thành công.
5. Release reservation khi request fail/cancel/expire.
6. Reconcile với provider actual resources.

### Available quota

\[
\text{Available quota}
=\text{Limit}
-\text{Committed usage}
-\text{Pending reservations}
\]

Nếu quota có nhiều dimensions (CPU, memory, storage, count), phải kiểm tra tất cả trong cùng transaction hoặc có cơ chế bù trừ khi một bước thất bại.

## 16. Capacity: available không đồng nghĩa allocatable

Capacity cần trừ đi:

- Đã provision/allocated.
- Reservations đã cam kết.
- System workloads và control plane overhead.
- Safety headroom cho failure/rolling upgrade.
- Node fragmentation hoặc scheduling constraints.
- Region/zone/instance availability.
- Provider service quotas.
- Storage IOPS/network bandwidth constraints.

### Capacity model

\[
\text{Allocatable capacity}
=\text{Physical/provisioned capacity}
-\text{System reserve}
-\text{Safety headroom}
-\text{Committed allocations}
\]

Một cluster có 100 vCPU tổng nhưng chỉ 65 vCPU allocatable cho workloads. UI nên hiển thị allocatable hoặc requestable capacity theo policy, không hiển thị số node thô khiến user hiểu nhầm.

## 17. Capacity check theo constraints

Một request có thể thất bại dù tổng CPU/memory còn:

- GPU model không phù hợp.
- Region/zone không có instance type.
- Storage class không đủ IOPS.
- Node affinity/taints không khớp.
- Quota provider hết.
- IP/subnet address pool cạn.
- Network bandwidth hoặc load balancer quota chạm giới hạn.
- Data residency/policy không cho phép region.

Vì vậy capacity check cần theo **resource class, region, zone và constraints**, không chỉ một tổng số.

### Availability states

| Trạng thái | Ý nghĩa |
| --- | --- |
| Available | Capacity và constraints hiện tại cho phép. |
| Limited | Có thể cấp nhưng chỉ một số profile/zone. |
| Waitlisted | Chưa có capacity ngay; có thể chờ theo policy. |
| Unavailable | Không thể cấp trong scope đã chọn. |
| Unknown | Không lấy được trạng thái đủ mới. |

Không biến Unknown thành Available.

## 18. Fairness và noisy-neighbor protection

Quota giúp tránh một team tiêu thụ toàn bộ shared pool:

- Per-team concurrent environment limits.
- Per-service CPU/memory/GPU quotas.
- Per-user creation rate.
- Per-team build minutes hoặc runner concurrency.
- Storage/retention limits.
- Priority classes và reservation tiers.
- Burst allowance có thời hạn.

Fairness không nhất thiết chia đều mọi thứ. Production-critical services có thể có reserved capacity cao hơn; preview workloads có thể dùng lower priority hoặc preemptible capacity. Policy phải giải thích tiêu chí và không ưu tiên dựa trên danh tính cá nhân tùy tiện.

## 19. Budget checks trước khi request

Budget check có thể xem:

- Actual spend trong kỳ.
- Open reservations và approved commitments.
- Forecast đến cuối kỳ.
- Budget threshold và owner.
- Estimated cost của request mới.
- Cost center và service allocation.

Một cách đơn giản:

\[
\text{Projected spend after request}
=\text{Actual to date}
+\text{Committed forecast}
+\text{New request estimate}
\]

So sánh với budget và threshold theo policy. Đây là guardrail/forecast, không phải hóa đơn cuối cùng; actual billing có thể đến muộn hoặc có corrections.

### Budget outcomes

- Within budget: cho phép theo các policy khác.
- Near threshold: cảnh báo hoặc yêu cầu owner xác nhận.
- Over threshold: approval, giảm profile hoặc chặn theo policy.
- Budget unavailable/stale: xử lý theo risk tier; không giả định còn tiền.

## 20. Approval và exception workflow

Một số request hợp lệ nhưng vượt default limits:

- Load test ngắn hạn cần nhiều replicas.
- Migration cần DB tier lớn trong vài giờ.
- GPU experiment cần scarce capacity.
- Staging giữ lâu để release certification.
- Service critical cần reserved headroom.

Exception record nên có:

- Requester và team/service.
- Resource scope và amount.
- Purpose/ticket/experiment.
- Estimated incremental cost.
- Duration/expiry.
- Capacity impact và SLO risk.
- Budget/cost owner.
- Approver và policy reference.
- Cleanup/rollback plan.

Approval không nên là quyền vượt mọi guardrails. Security, data residency và provider hard limits vẫn phải được enforce.

## 21. Hiển thị lý do bị giới hạn

Một request bị chặn nên trả reason code và cách xử lý:

| Reason code | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| QUOTA_TEAM_CPU_EXCEEDED | Team CPU quota không đủ. | Giảm profile hoặc xin quota review. |
| BUDGET_THRESHOLD_REACHED | Forecast vượt threshold. | Xem cost breakdown và request approval. |
| CAPACITY_REGION_UNAVAILABLE | Region không đủ capacity. | Chọn region/profile được phép hoặc waitlist. |
| GPU_CLASS_UNAVAILABLE | GPU type không sẵn có. | Chọn loại GPU khác hoặc đặt lịch. |
| TTL_MAX_EXCEEDED | Lifetime vượt policy. | Renew/exception theo owner approval. |
| MISSING_COST_OWNER | Không có cost center/owner mapping. | Cập nhật service catalog ownership. |
| PRICE_DATA_STALE | Pricing snapshot quá cũ. | Refresh estimate hoặc chuyển review. |
| CAPACITY_STATE_UNKNOWN | Không xác minh được capacity. | Retry/review theo resource risk. |

Không chỉ trả "Request failed". Reason code nên có correlation ID, policy reference và thông tin an toàn để người dùng biết bước tiếp theo.

## 22. Profile comparison trong catalog

Catalog có thể hiển thị bảng so sánh:

| Thuộc tính | Preview XS | Preview Small | Preview Medium |
| --- | ---: | ---: | ---: |
| CPU request | 0.25 vCPU | 0.5 vCPU | 1 vCPU |
| Memory request | 512 MiB | 1 GiB | 2 GiB |
| Max replicas | 1 | 2 | 3 |
| Default TTL | 24 giờ | 48 giờ | 72 giờ |
| Storage | 2 GiB | 5 GiB | 10 GiB |
| Estimate/giờ | 0.04 USD | 0.07 USD | 0.13 USD |
| Team quota units | 1 | 2 | 4 |

Số liệu minh họa. So sánh cần dùng cùng currency, pricing basis, region, assumptions và shared allocation treatment.

### Đừng chỉ xếp profile theo giá

Nên nêu workload fit, performance expectations, data profile, supported integrations và constraints. Profile rẻ nhưng không đủ memory có thể gây retry, build/test kéo dài và tổng cost cao hơn.

## 23. UI pattern: estimate và limits có thể kiểm tra được

Một request review card có thể trông như sau:

~~~text
PREVIEW ENVIRONMENT
Profile: Medium | Region: A | TTL: 72 hours

Estimated cost:                 0.13 USD/hour
Estimated lifetime cost:         9.36 USD
Team CPU quota:                  18 / 32 vCPU
After this request:              19 / 32 vCPU
Region capacity:                 Available
Budget forecast:                 82% of monthly budget

Includes compute, database, storage and estimated shared gateway.
Excludes unknown egress and taxes.
Pricing refreshed 20 minutes ago.
~~~

Đây là mẫu trình bày với số liệu giả định. Production UI cần bind vào dữ liệu thật và quyền xem tương ứng; không hiển thị team budget hoặc cost center cho người không được phép.

## 24. API contract cho estimate và preflight

Nên tách endpoint tính estimate/preflight với endpoint tạo request:

- **POST** /resource-estimates: tính cost range cho cấu hình.
- **POST** /capacity-checks: kiểm tra constraints/capacity snapshot.
- **GET** /quotas: đọc quota theo scope mà actor được phép xem.
- **POST** /provisioning-requests: submit request và revalidate.
- **GET** /provisioning-requests/{id}: xem trạng thái.

### Ví dụ request estimate

~~~json
{
  "serviceId": "orders-api",
  "environmentClass": "preview",
  "profileId": "preview-medium",
  "profileVersion": 4,
  "region": "region-a",
  "requestedLifetimeHours": 72,
  "replicas": 2,
  "storageGiB": 10
}
~~~

### Ví dụ response

~~~json
{
  "estimateId": "est-217",
  "currency": "USD",
  "costBasis": "amortized-estimate",
  "hourlyRange": {"low": 0.11, "expected": 0.13, "high": 0.18},
  "lifetimeExpected": 9.36,
  "included": ["compute", "database", "storage", "shared-gateway"],
  "excluded": ["unknown-egress", "tax"],
  "pricingSnapshotAt": "2026-12-01T09:00:00Z",
  "profileVersion": 4,
  "expiresAt": "2026-12-01T09:15:00Z"
}
~~~

Response minh họa. Estimate có expiry; submit phải tính lại nếu snapshot hết hạn hoặc policy/resource state thay đổi.

## 25. Backend admission check

Frontend không có quyền quyết định request được cấp hay không. Backend phải kiểm tra:

1. Actor authentication và team membership.
2. Service ownership và environment scope.
3. Profile/version còn active.
4. Resource limits và region policy.
5. Quota ở mọi cấp.
6. Budget threshold và exception.
7. Current capacity/provider quotas.
8. Pending reservations và concurrent requests.
9. TTL/retention/data/security constraints.
10. Approval state và idempotency.

Sau đó tạo reservation nguyên tử và workflow provisioning. Nếu một bước thất bại, cần release reservations hoặc thực hiện compensation.

## 26. Estimate và capacity có thể thay đổi giữa preview và submit

Người dùng xem estimate lúc 09:00; đến 09:05, team khác đã reserve GPU cuối cùng. Một pricing update cũng có thể thay đổi unit price.

Giải pháp:

- Estimate có expiresAt và source timestamps.
- Capacity check có snapshot/version và có thể chỉ mang tính advisory.
- Submit rechecks current quota, budget, capacity và policy.
- Reservation được tạo atomically khi request được nhận.
- Nếu estimate thay đổi vượt threshold, yêu cầu user xác nhận lại.
- Nếu capacity unavailable, trả reason code và lựa chọn khác.

Không nên hứa giữ capacity chỉ bằng cách hiển thị Available. Nếu cần guarantee, phải tạo reservation thật với TTL và ownership.

## 27. Reservation, waitlist và scheduled provisioning

Với scarce capacity, IDP có thể hỗ trợ:

- **Immediate allocation:** cấp ngay khi capacity và quota đủ.
- **Reservation:** giữ capacity trong một khoảng thời gian.
- **Waitlist:** xếp hàng khi chưa có capacity ngay.
- **Scheduled start:** đặt giờ bắt đầu cho load test/experiment.
- **Preemptible tier:** dùng capacity có thể bị thu hồi theo policy.

Reservation cần:

- Owner/request ID.
- Resource class, region/zone và quantity.
- Start/end time.
- TTL và cancellation behavior.
- Quota/budget reservation.
- Priority và policy.

Reservation không được giữ vô thời hạn. Khi người dùng không sử dụng đúng window, controller release capacity và quota.

## 28. TTL, autoscaling và maximum exposure

Chi phí phụ thuộc thời gian và scale:

- Default TTL và maximum lifetime.
- Idle timeout.
- Min/max replicas.
- Scale-to-zero behavior.
- Persistent storage retention.
- Backup/snapshot lifecycle.
- Renewal policy.

### Maximum configured exposure

\[
\text{Configured exposure}
=\text{Max hourly resource cost}
\times\text{Maximum lifetime}
+\text{Known retained costs}
\]

Đây chỉ là bound nếu mọi cost driver nằm trong giới hạn đã cấu hình. Usage-based egress, provider fees hoặc unknown charges có thể nằm ngoài. UI phải nêu rõ giới hạn nào được enforce và khoản nào chưa được cap.

## 29. Khi nào cần approval?

Approval có thể được kích hoạt bởi:

- Request vượt per-team quota.
- Cost estimate vượt threshold.
- GPU/large DB/expensive profile.
- Region hoặc data residency exception.
- TTL vượt maximum default.
- Long retention hoặc backup requirement.
- Capacity reservation ảnh hưởng consumers khác.
- Production-like staging hoặc load test.

Không nên yêu cầu approval cho mọi request nhỏ; điều đó làm mất lợi ích self-service. Approval phải theo risk/cost/capacity tier, có approver rõ và SLA.

## 30. Budget và quota exceptions

Exception có thể hợp lệ khi có lý do cụ thể:

- Release window có deadline.
- Migration cần chạy song song.
- Incident mitigation cần capacity tạm thời.
- Load test có booking.
- Data restore hoặc recovery exercise.

Record cần purpose, scope, amount, duration, incremental estimate, approver, cost center, capacity impact và cleanup plan. Exception tự hết hạn và không tự động được gia hạn nếu thiếu review.

## 31. Security và privacy của cost/capacity view

Thông tin chi phí cũng có thể nhạy cảm:

- Team budgets và cost centers.
- Spend của service hoặc project chưa công bố.
- Capacity và reserved resources.
- Internal pricing/discount terms.
- Workload metadata và usage patterns.

UI/API phải áp dụng RBAC/ABAC:

- Developer xem estimate cho request của mình.
- Team member xem quota/usage của team theo policy.
- Service owner xem service breakdown.
- Finance xem cost center/invoice details.
- Platform operator xem shared pool/capacity.

Không để client query team khác chỉ bằng cách thay teamId. Backend phải xác thực scope từ identity và registry.

## 32. Capacity and cost observability

Platform cần theo dõi:

- Quota utilization và pending reservations.
- Allocatable capacity theo pool/region/resource class.
- Headroom, fragmentation và scheduling failures.
- Price snapshot freshness.
- Estimate-to-actual variance.
- Approval queue và provisioning rejection reasons.
- Waitlist age và reservation utilization.
- TTL expiry và cleanup status.

### Estimate-to-actual variance

\[
\text{Estimate variance \%}
=\frac{\text{Actual}-\text{Estimate}}{\text{Estimate}}\times100\%
\]

Phân loại variance theo nguyên nhân: usage cao hơn dự kiến, profile mismatch, price change, shared allocation update, billing correction hoặc missing cost component. Không chỉ đo sai số trung bình; cần percentile và breakdown theo profile/service.

## 33. Metrics đo hiệu quả và DX

| Nhóm | Metric | Ý nghĩa |
| --- | --- | --- |
| **Estimate coverage** | Tỷ lệ profiles có estimate/breakdown hợp lệ. | Độ phủ cost transparency. |
| **Estimate accuracy** | Sai lệch estimate so với actual theo profile/period. | Chất lượng model. |
| **Price freshness** | Tuổi pricing snapshot khi submit. | Mức cập nhật giá. |
| **Quota visibility** | Tỷ lệ request có quota state rõ. | Người dùng hiểu giới hạn. |
| **Capacity check accuracy** | Tỷ lệ preflight result phù hợp với admission outcome. | Chất lượng capacity signals. |
| **Admission rejection rate** | Tỷ lệ request bị từ chối theo reason code. | Tìm policy/capacity bottlenecks. |
| **Reservation utilization** | Phần reservation thực sự được dùng. | Tránh giữ capacity vô ích. |
| **Waitlist time** | Thời gian chờ capacity. | Trải nghiệm với scarce pools. |
| **Approval latency** | Thời gian từ request tới quyết định. | Đo friction. |
| **Budget variance** | Actual/forecast so với budget. | Kiểm soát tài chính. |
| **DX decision success** | Tỷ lệ developer chọn profile phù hợp ngay lần đầu. | Chất lượng catalog guidance. |
| **Provisioning task success** | Tỷ lệ request hoàn tất không cần ticket. | Mức self-service. |

### Không tối ưu bằng cách làm quota rộng vô hạn

Rejection rate thấp có thể là dấu hiệu tốt, nhưng cũng có thể do limits quá lỏng. Cần xem utilization, saturation, incidents, cost variance và fairness cùng nhau.

## 34. Tình huống thực tế: chọn profile staging và xin GPU capacity

Một tổ chức có 10 application teams dùng chung hai Kubernetes regions và một GPU pool. IDP cung cấp preview, integration, staging và performance-test profiles. Tháng này:

- Team checkout có quota 40 vCPU, đã dùng 30 và có 4 vCPU pending reservation.
- Shared region A có 100 vCPU allocatable, nhưng 12 vCPU safety headroom chưa thể cấp.
- Một developer yêu cầu staging profile 12 vCPU, 24 GiB memory trong 7 ngày.
- Estimate dùng pricing snapshot cập nhật 3 ngày trước.
- Budget team còn 900 USD nhưng forecast hiện tại đã đạt 88%.
- Performance test cần 2 GPU cùng model trong một cửa sổ 4 giờ; GPU pool chỉ còn 1.
- Hai request được submit đồng thời từ cùng team.
- Staging profile có database snapshot retention 14 ngày.
- Developer không thấy phần storage/retention trong cost preview.

### Nhiệm vụ

1. Tính available team CPU quota và xác định request 12 vCPU có thể qua quota không.
2. Tách allocatable capacity khỏi physical capacity và safety headroom.
3. Xác định pricing snapshot stale cần refresh hoặc re-confirm ở ngưỡng nào.
4. Đánh giá budget threshold và estimate lifetime, bao gồm 14 ngày snapshot.
5. Thiết kế atomic reservations cho hai concurrent requests.
6. Xử lý GPU request khi pool chỉ còn một GPU.
7. Chọn waitlist/schedule/alternative profile phù hợp.
8. Cập nhật UI để hiển thị storage/retention costs và assumptions.
9. Xác định approval/exception và approver theo cost/capacity policy.
10. Chọn metrics về estimate accuracy, admission accuracy, waitlist và DX.

### Một hướng giải quyết tham khảo

Team còn 6 vCPU quota sau khi trừ 30 vCPU committed và 4 vCPU pending khỏi limit 40; request 12 vCPU vượt quota 6 vCPU và cần giảm profile hoặc exception. Region A có 100 vCPU allocatable đã loại 12 vCPU headroom; không được tính headroom là available. Pricing snapshot 3 ngày cần đối chiếu freshness policy và refresh trước submit nếu vượt ngưỡng. Budget còn 900 USD nhưng forecast 88% cần xem threshold và estimate mới, không tự suy ra request chắc chắn bị chặn. Hai request phải reserve quota nguyên tử để không cùng tiêu thụ một phần allowance. GPU request cần waitlist/schedule hoặc profile khác; không báo Available khi chỉ còn một GPU. Cost preview phải cộng runtime và 14 ngày snapshot, nêu assumptions. Backend rechecks tất cả điều kiện và trả reason code.

## 35. Lộ trình triển khai

### Giai đoạn 1 — Chuẩn hóa profiles và pricing inputs

- Service/environment profiles có owner và version.
- Resource inventory và pricing catalog.
- Cost basis, currency, TTL và assumptions.
- Estimate breakdown cho resource classes phổ biến.

### Giai đoạn 2 — Quota và budget visibility

- Hierarchical quotas.
- Actual, pending reservations và remaining quota.
- Budget/forecast thresholds.
- Reason codes và user/team scopes.

### Giai đoạn 3 — Capacity preflight

- Allocatable capacity theo region/zone/resource class.
- Safety headroom, provider quotas và constraints.
- Freshness timestamps và unknown state.
- Waitlist/reservation nếu cần.

### Giai đoạn 4 — Backend admission và atomic reservation

- Recheck identity, policy, budget, quota và capacity.
- Atomic reservations và idempotency.
- Approval/exception workflow.
- Compensation/release khi provisioning fail.

### Giai đoạn 5 — Developer UX và continuous improvement

- Estimate/limits trước request.
- Profile comparison và cost breakdown.
- Estimate-to-actual feedback.
- Metrics về accuracy, fairness, provisioning success và DX.

~~~mermaid
flowchart LR
    PROFILE["Versioned profiles"]
    PRICE["Pricing + usage assumptions"]
    LIMIT["Quota + budget policy"]
    CAP["Capacity inventory + headroom"]
    UX["Pre-request estimate and comparison"]
    ADMIT["Backend admission + reservation"]
    PROV["Provision + publish actual"]
    LEARN["Variance, DX and policy feedback"]
    PROFILE --> PRICE --> UX
    LIMIT --> UX
    CAP --> UX
    UX --> ADMIT --> PROV --> LEARN
    LEARN -. "tune profiles and models" .-> PROFILE
~~~

## 36. Những sai lầm thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| **Chỉ hiển thị giá sau provisioning.** | Developer không thể lựa chọn có thông tin. | Estimate trước request. |
| **Gộp estimate với actual.** | Người dùng hiểu estimate là hóa đơn chắc chắn. | Tách estimate/actual/forecast và freshness. |
| **Không hiển thị assumptions/exclusions.** | Chi phí thực tế khác xa dự kiến. | Breakdown và range rõ. |
| **Quota = capacity.** | Request bị từ chối dù quota còn hoặc ngược lại. | Hiển thị hai trạng thái riêng. |
| **Budget = quota.** | Dùng ngân sách để suy ra quyền cấp resource. | Policy check độc lập. |
| **Physical capacity = allocatable capacity.** | Overcommit và scheduling failure. | Trừ system reserve/headroom/commitments. |
| **Không tính pending reservations.** | Concurrent requests vượt quota. | Atomic reservation. |
| **Capacity check chỉ theo CPU.** | Thiếu GPU, IOPS, IPs hoặc network limits. | Multi-dimensional preflight. |
| **Unknown capacity được coi là available.** | Request rủi ro khi provider state không rõ. | Unknown state và risk-based recheck. |
| **Estimate không tính TTL/storage tail.** | Snapshot/retention tiếp tục phát sinh chi phí. | Lifecycle-based estimate. |
| **Approval cho mọi request.** | Self-service trở thành ticket workflow. | Risk/cost-tiered approvals. |
| **Budget alert tự động stop production.** | Downtime và vi phạm SLO. | Context-aware guardrails. |
| **Không có reason codes.** | Developer không biết cách sửa request. | Reason + remediation path. |
| **Không đo estimate variance.** | Pricing model sai kéo dài. | Reconcile estimate-to-actual. |

## 37. Checklist vận hành

### Estimate và profiles

- [ ] Profile có version, owner, resource sizes, TTL và supported regions.
- [ ] Estimate hiển thị currency, cost basis, range và assumptions.
- [ ] Có breakdown compute/database/storage/network/shared costs.
- [ ] Storage, backup, snapshot và retention tail được xem xét.
- [ ] Pricing/allocation data có source và freshness timestamp.

### Quota, budget và capacity

- [ ] Quota có scope, unit, limit và effective period.
- [ ] Hierarchical quota và pending reservations được tính đúng.
- [ ] Budget/forecast được tách khỏi quota.
- [ ] Capacity hiển thị allocatable/headroom theo region/resource class.
- [ ] Provider quotas, constraints và unknown states được xử lý.
- [ ] Fairness, concurrency và reservation expiry được kiểm tra.

### Admission và developer experience

- [ ] Backend rechecks policy, identity, quota, budget và capacity khi submit.
- [ ] Atomic reservation/idempotency ngăn over-allocation.
- [ ] Approval/exception có owner, reason, scope và expiry.
- [ ] UI có reason codes và hướng xử lý.
- [ ] Estimate, actual, forecast và variance được đo.
- [ ] Portal không tiết lộ budget/capacity metadata ngoài quyền.

## 38. Ghi nhớ

- **Hiển thị cost estimate và limits trước khi provisioning** giúp developer chọn profile có thông tin và giảm request sai.
- **Estimate, actual, forecast, quota, budget, capacity và reservation là những khái niệm khác nhau.** Không gộp thành một trạng thái Available.
- **Estimate phải có breakdown, assumptions, exclusions, cost basis, currency và freshness.** Range hữu ích hơn một con số giả chính xác.
- **Lifecycle estimate cần tính runtime, scale behavior, storage, backups, snapshots và retention tail.**
- **Quota có scope và hierarchy; available quota phải trừ committed usage và pending reservations.**
- **Capacity là allocatable capacity sau system reserve, safety headroom, commitments và provider constraints.**
- **Concurrent requests cần atomic reservations, idempotency và release khi fail/cancel.**
- **Backend phải revalidate policy, budget, quota và capacity khi submit.** Frontend estimate chỉ hỗ trợ quyết định.
- **Approval theo risk/cost/capacity tier** giúp giữ self-service nhanh cho request bình thường.
- **Reason codes, waitlist, alternatives và exception paths** làm cho giới hạn dễ hiểu và có thể hành động.
- **Estimate-to-actual variance, allocation quality, capacity accuracy và DX** cần được đo để cải thiện profiles và pricing models.
- **IDP là sản phẩm nội bộ:** minh bạch chi phí và giới hạn là một phần của golden path, không phải bước bổ sung sau khi tài nguyên đã được cấp.

**Câu hỏi tự ôn tập:** Một developer chọn profile staging, yêu cầu database và compute trong bảy ngày; team quota còn ít, budget gần threshold, region capacity thiếu GPU, pricing snapshot cũ và snapshot retention tiếp tục tính phí sau khi environment kết thúc. Hãy thiết kế **pre-request experience, estimate breakdown/range, quota/budget/capacity checks, pending reservations, approval, waitlist/alternatives, backend admission và estimate-to-actual metrics**. Người dùng cần thấy gì trước khi xác nhận, và hệ thống phải kiểm tra lại điều gì tại thời điểm submit?
