# Cung cấp dữ liệu phân bổ chi phí và giải thích phương pháp tính

Một service owner mở dashboard và thấy orders-api được phân bổ 2.430 USD trong tháng. Con số tổng có vẻ hợp lý, nhưng owner cần trả lời nhiều câu hỏi trước khi chấp nhận: khoản nào đến từ database riêng, khoản nào là shared Kubernetes, tại sao observability tăng 18%, driver nào được dùng để chia network gateway, dữ liệu usage lấy từ ngày nào và rule có thay đổi giữa tháng không? Finance cần tái tạo con số khi đóng kỳ; platform team cần tìm lỗi mapping; application team muốn phản hồi khi driver không phản ánh mức tiêu thụ thực tế.

Một con số tổng không đủ để giải thích chi phí. IDP cần cung cấp **dữ liệu phân bổ có lineage và phép tính có thể kiểm tra**, từ billing source và usage observations đến cost pool, allocation rule, consumer share và kết quả cuối cùng.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) được thiết kế như **một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các golden paths. Service catalog, templates, self-service APIs, guardrails, vận hành nền tảng và đo trải nghiệm developer cần kết nối với FinOps để người dùng hiểu chi phí của service/environment, còn finance và platform có thể tái lập và đối soát kết quả.

Nguyên tắc cốt lõi:

> **Mỗi khoản được phân bổ phải giải thích được nguồn chi phí, phạm vi, consumer, driver, mẫu số, rule version, khoảng thời gian và phép tính. Kết quả phải bảo toàn source cost, lưu dấu vết và có thể tái tạo khi dữ liệu hoặc rule được điều chỉnh.**

## 1. Vì sao cần dữ liệu phân bổ có thể giải thích?

Cost attribution trả lời khoản chi phí thuộc service/team nào. Cost allocation chia một cost pool cho nhiều consumers theo một quy tắc. Khi hiển thị kết quả, người dùng cần biết không chỉ số tiền mà cả cách số tiền được tạo ra.

Nếu dashboard chỉ đưa ra tổng:

- Service owner không biết yếu tố nào làm cost tăng.
- Finance không thể xác minh cách chia shared services.
- Platform team không phát hiện được driver bị thiếu hoặc sai.
- Team khó khiếu nại một khoản phân bổ không hợp lý.
- Báo cáo lịch sử không thể tái tạo sau khi rule thay đổi.
- Một khoản có thể bị tính hai lần hoặc bị bỏ sót mà không ai nhận ra.

Một allocation data product tốt cần hỗ trợ:

1. Drill down từ service total tới từng cost entry.
2. Truy nguyên cost entry về billing line item hoặc source pool.
3. Xem usage driver và denominator dùng trong phép tính.
4. Xem rule ID/version và khoảng thời gian hiệu lực.
5. Kiểm tra consumer set và tỷ lệ phân bổ.
6. Giải thích rounding, credits, adjustments và phần dư.
7. Tái lập kết quả của một allocation run đã đóng.
8. So sánh kết quả trước và sau khi rule/data được sửa.

## 2. Phân biệt source cost, attribution và allocation result

Các lớp dữ liệu không nên bị gộp thành một record không rõ nguồn gốc:

| Lớp | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Source cost** | Khoản chi phí do provider/finance ghi nhận. | Billing line item 1.200 USD cho shared cache. |
| **Normalized cost** | Source record đã chuẩn hóa currency, period, SKU và identity. | 1.200 USD net cost trong kỳ tháng 12. |
| **Attributed cost** | Khoản được liên kết trực tiếp với resource/service/owner. | Dedicated DB thuộc orders-api. |
| **Cost pool** | Nhóm source costs được xử lý chung. | Shared cache pool của commerce. |
| **Driver observation** | Dữ liệu đo mức tiêu thụ hoặc capacity share. | Memory GB-hours theo service. |
| **Allocation result** | Phần cost pool được gán cho consumer. | orders-api nhận 360 USD. |
| **Adjustment** | Điều chỉnh có lý do và audit. | Credit hoặc correction từ provider. |

Giữ các lớp riêng giúp biết số nào đến từ hóa đơn, số nào là kết quả tính toán và số nào là điều chỉnh nội bộ.

## 3. Mô hình dữ liệu tổng thể

Một mô hình tham khảo:

~~~mermaid
flowchart TB
    BILL["Billing line items"]
    INV["Resource inventory"]
    CAT["Service catalog / ownership"]
    USAGE["Usage and capacity observations"]
    FIN["Finance dimensions"]
    NORM["Normalized cost records"]
    POOL["Cost pools"]
    RULE["Versioned allocation rules"]
    RUN["Allocation run"]
    ENTRY["Allocation entries and explanations"]
    MART["Cost data product / API"]
    UI["Service, team and finance views"]
    BILL --> NORM
    INV --> NORM
    CAT --> POOL
    FIN --> NORM
    USAGE --> RUN
    NORM --> POOL
    POOL --> RUN
    RULE --> RUN
    RUN --> ENTRY --> MART --> UI
~~~

Các nguồn dữ liệu có authority khác nhau:

- Billing provider/finance export là nguồn billed cost.
- Provider inventory là nguồn resource identity/state.
- Service catalog là nguồn service ownership.
- Environment registry là nguồn environment/incarnation/lifecycle.
- Telemetry hoặc metering là nguồn usage driver.
- Finance system là nguồn cost center/legal entity.
- Allocation governance là nguồn rule và approval.

Không để dashboard tự tính lại bằng logic riêng. Nên có một allocation engine/data pipeline chuẩn, sau đó publish cùng kết quả cho portal, finance export và API.

## 4. Các thực thể cần có

| Thực thể | Định danh | Vai trò |
| --- | --- | --- |
| Billing line item | Provider invoice/line item ID + revision | Giữ source cost. |
| Normalized cost record | Cost record ID | Chuẩn hóa source fields. |
| Resource | Provider + account + region + resource ID | Liên kết chi phí với hạ tầng. |
| Consumer | Service/environment/team ID | Đối tượng nhận allocation. |
| Cost pool | Pool ID + period | Nhóm chi phí cần phân bổ. |
| Driver observation | Metric + consumer + interval + source | Lượng tiêu thụ hoặc capacity share. |
| Allocation rule | Rule ID + version | Định nghĩa công thức và scope. |
| Allocation run | Run ID + input snapshot | Một lần chạy tính toán có thể tái lập. |
| Allocation entry | Run ID + pool + consumer | Số tiền được phân bổ. |
| Adjustment | Adjustment ID + reason + approval | Điều chỉnh sau tính toán. |
| Explanation record | Entry ID + lineage | Giải thích cách tính cho người dùng. |

Mỗi entity cần stable IDs. Tên service, tên team hoặc tag có thể thay đổi; lịch sử mapping và effective dates cần được lưu để báo cáo kỳ trước không bị đổi ngoài ý muốn.

## 5. Dữ liệu nguồn của một cost record

Một normalized cost record có thể giữ:

- Source provider, account/subscription/project và invoice ID.
- Billing line item ID, revision và ingestion batch.
- Provider resource ID/type, SKU và usage type.
- Region/zone và service scope.
- Usage start/end, billing period và ingestion timestamp.
- Quantity, unit, unit rate và source amount.
- Currency, discount, credit, tax và net amount.
- Cost basis và financial treatment.
- Resource/service/environment/team/cost center mappings.
- Mapping status, confidence và provenance.

Không được xóa source identifiers sau khi enrich. Nếu một service owner hỏi về một khoản, hệ thống phải truy ngược tới record nguồn và revision cụ thể.

### Ví dụ normalized record

~~~json
{
  "costRecordId": "cost-2026-12-0042",
  "source": {
    "provider": "cloud-provider",
    "invoiceId": "inv-2026-12",
    "lineItemId": "line-8831",
    "revision": 2
  },
  "resource": {
    "providerResourceId": "cache-pool-01",
    "resourceType": "managed-cache",
    "region": "region-a"
  },
  "period": {
    "usageStart": "2026-12-01T00:00:00Z",
    "usageEnd": "2027-01-01T00:00:00Z",
    "billingPeriod": "2026-12"
  },
  "quantity": 720,
  "unit": "instance-hours",
  "currency": "USD",
  "costBasis": "net-amortized",
  "amount": 1200.00,
  "mappingStatus": "verified-shared"
}
~~~

Đây là record minh họa. Thực tế có thể cần nhiều amounts song song như gross, net, amortized và tax; field amount phải đi cùng cost basis rõ ràng.

## 6. Chuẩn hóa trước khi tính

Billing exports từ nhiều providers thường khác nhau về:

- Timestamp/timezone và billing period.
- Currency và precision.
- Resource ID format.
- SKU và usage type.
- Discounts, credits và refunds.
- Upfront/recurring commitment charges.
- Tax, support và account-level fees.
- Corrections đến muộn.

Pipeline nên chuẩn hóa:

1. Parse source fields và giữ nguyên raw reference.
2. Normalize IDs, units, timestamps và currency.
3. Deduplicate theo provider identifiers/revisions.
4. Xử lý corrections, refunds và credits.
5. Enrich resource/service/team mappings.
6. Gắn cost basis và inclusion policy.
7. Đưa records lỗi vào quarantine/reconciliation queue.

Không tự sửa source data để làm tổng khớp. Mọi transformation phải có version, logs và lineage.

## 7. Cost basis và currency phải hiển thị rõ

Một allocation run cần cố định:

- Gross/unblended hay net billed cost.
- Amortized hay cash/invoice view.
- Discounts/credits đã được trừ chưa.
- Tax/support fees được đưa vào hay loại ra.
- Currency báo cáo.
- FX source, rate và conversion date.
- Billing period và timezone.

Nếu một dashboard dùng net cost, một dashboard dùng amortized cost thì hai con số có thể khác nhau hợp lệ. UI cần ghi nhãn ngay cạnh tổng và trong export/API.

### Ví dụ

| View | Amount | Cách hiểu |
| --- | ---: | --- |
| Gross usage | 1.500 USD | Giá usage trước discounts. |
| Discounts/credits | -200 USD | Benefit được áp dụng. |
| Net billed | 1.300 USD | Khoản net theo billing source. |
| Amortized allocation basis | 1.250 USD | View phân bổ commitment theo kỳ. |

Các số giả định. Không cộng gross, discount và net như ba khoản chi phí độc lập. Mỗi view là một cách biểu diễn financial treatment của cùng usage.

## 8. Attribution trước allocation

Trước khi phân bổ, xác định phần nào có thể gắn trực tiếp:

- Dedicated resource có provider ID và binding được xác minh: direct attribution.
- Shared resource có nhiều consumers: đưa vào pool.
- Account-level fee chưa có driver: unallocated/central pool.
- Credit/tax/support: áp dụng finance policy riêng.
- Resource mapping conflict: quarantine hoặc unresolved.

Không đưa một resource đã được gán direct vào shared pool lần nữa. Mỗi source cost record cần một accounting treatment trong một run.

## 9. Cost pool: phạm vi phải rõ

Cost pool nên định nghĩa:

- Pool ID và owner.
- Provider/account/region/resource selector.
- Resource classes và source records included.
- Direct exclusions và shared scope.
- Billing period/cost basis.
- Consumer eligibility.
- Driver requirement.
- Fallback khi driver thiếu.
- Effective dates và rule version.

Ví dụ, shared Kubernetes node pool không nên gom cả control plane, load balancers, persistent volumes và egress nếu các khoản đó có cost drivers và ownership khác nhau. Có thể tạo các sub-pools để giải thích tốt hơn.

## 10. Driver observation: dữ liệu giải thích mức tiêu thụ

Driver là metric dùng để xác định tỷ lệ phân bổ:

| Cost pool | Driver thường dùng |
| --- | --- |
| Kubernetes nodes | CPU/memory requests, usage hoặc weighted allocation |
| Database | CPU/IO, storage GB-month, connections hoặc provisioned tier |
| Object storage | GB-month, requests, retrieval hoặc replication |
| Network egress | Bytes theo source/destination/service |
| Logs | Ingested/indexed GB và retention |
| Metrics | Active series, samples và retention |
| CI runners | Weighted runner minutes |
| Artifact registry | Stored GB, pulls và replication |
| Shared gateway | Requests, bytes, connections hoặc throughput |

Driver observation cần ghi:

- Metric name và unit.
- Consumer ID.
- Start/end interval.
- Value và aggregation method.
- Source system/query reference.
- Collection timestamp và freshness.
- Missing-data status.
- Quality/confidence.

Chỉ lưu một con số cuối cùng mà không có khoảng thời gian hoặc nguồn sẽ không đủ để giải thích allocation.

## 11. Denominator: mẫu số quyết định tỷ lệ

Với proportional allocation:

\[
\text{Share}_i=\frac{\text{Driver}_i}{\sum_j\text{Driver}_j}
\]

Mẫu số là tổng driver của toàn bộ consumers đủ điều kiện trong cùng pool, period và unit. Phải giải thích:

- Consumer nào được đưa vào mẫu số?
- Consumer nào bị loại và vì sao?
- Có consumer không có usage nhưng vẫn giữ reserved capacity không?
- Driver bị thiếu được xem là zero, unknown hay fallback?
- Có minimum floor hoặc cap không?
- Consumer mới/rời pool giữa kỳ được xử lý thế nào?

Sai denominator có thể làm mọi consumer bị phân bổ sai dù từng driver value đúng.

## 12. Ví dụ phân bổ theo usage

Shared cache pool có 1.200 USD net amortized cost trong tháng. Driver là memory GB-hours:

| Consumer | Memory GB-hours | Share |
| --- | ---: | ---: |
| orders-api | 300 | 30% |
| catalog-api | 500 | 50% |
| profile-api | 200 | 20% |
| **Tổng** | **1.000** | **100%** |

Công thức:

\[
\text{Allocated cost}_i
=1{,}200\times\frac{\text{GB-hours}_i}{1{,}000}
\]

| Consumer | Phép tính | Allocation |
| --- | --- | ---: |
| orders-api | 1.200 × 300 / 1.000 | 360 USD |
| catalog-api | 1.200 × 500 / 1.000 | 600 USD |
| profile-api | 1.200 × 200 / 1.000 | 240 USD |
| **Tổng** | | **1.200 USD** |

Người dùng cần thấy metric, value, denominator, share và source pool amount. Nếu chỉ hiển thị 360 USD thì không thể kiểm tra phép tính.

## 13. Fixed plus variable allocation

Một số shared services có baseline cost và variable consumption:

\[
\text{Consumer allocation}_i
=\text{Base allocation}_i
+\text{Variable allocation}_i
\]

Ví dụ gateway có baseline 300 USD chia đều cho ba services và variable cost 900 USD theo traffic share 50/30/20:

| Consumer | Base | Variable | Total |
| --- | ---: | ---: | ---: |
| orders-api | 100 | 450 | 550 USD |
| catalog-api | 100 | 270 | 370 USD |
| profile-api | 100 | 180 | 280 USD |
| **Tổng** | **300** | **900** | **1.200 USD** |

Explanation phải tách hai phần vì base allocation và variable allocation dùng drivers khác nhau. Không ghi một tỷ lệ 45.8% chung mà không nói nó hình thành từ đâu.

## 14. Multi-driver allocation

Một pool có thể phụ thuộc nhiều dimensions. Ví dụ shared database có:

- Compute/IO cost phân bổ theo CPU/IO usage.
- Storage cost phân bổ theo GB-month.
- Backup cost phân bổ theo protected data size.
- Fixed cluster baseline chia theo reserved capacity.

Có thể tạo sub-pools theo cost drivers, thường dễ giải thích hơn việc trộn mọi metric vào một score.

Nếu bắt buộc dùng weighted composite:

\[
\text{Weight}_i
=\alpha\cdot\text{CPU share}_i
+\beta\cdot\text{Memory share}_i
+\gamma\cdot\text{IO share}_i
\]

Trong đó các hệ số không âm và tổng bằng 1. Rule phải giải thích vì sao chọn weights, nguồn dữ liệu của từng dimension và cách xử lý missing metrics. Không dùng weights tùy ý chỉ để làm tổng chia đều theo mong muốn.

## 15. Reserved capacity và actual usage

Requests/allocations và actual usage phản ánh hai khía cạnh khác nhau:

- Reserved capacity cho biết platform phải giữ năng lực cho consumer.
- Actual usage cho biết consumer thực sự dùng bao nhiêu.
- Idle capacity cho biết phần đã trả tiền nhưng chưa được tiêu thụ.

Một mô hình hybrid có thể:

\[
\text{Allocation}_i
=\text{Reserved share}_i\times\text{Base pool}
+\text{Actual usage share}_i\times\text{Variable pool}
\]

Dashboard nên hiển thị cả reserved và actual values. Nếu chỉ dùng actual usage, team có thể giữ capacity lớn nhưng không chịu phần cost của reservation; nếu chỉ dùng requests, team có thể bị tính cao dù usage thấp. Chọn phương pháp theo cost causation và capacity policy.

## 16. Phân bổ theo thời gian và partial period

Resource hoặc consumer có thể chỉ tồn tại một phần kỳ:

- Environment tạo ngày 10 và hết hạn ngày 13.
- Service chuyển owner giữa tháng.
- Resource được migrate sang pool khác.
- Driver telemetry mất một khoảng thời gian.
- Allocation rule đổi effective date.

Phải xác định time grain:

- Hourly/daily usage aggregation.
- Billing line item interval.
- Calendar month hoặc fiscal period.
- Effective date của ownership và rule.

Nếu chỉ có monthly total không có usage timestamps, không được giả vờ phân bổ chính xác theo ngày. Dùng phương pháp đã được finance duyệt, đánh dấu estimate và giải thích limitation.

## 17. Rule version và effective dates

Allocation rule cần có:

- Rule ID/version.
- Pool scope.
- Driver và denominator definition.
- Consumer eligibility.
- Formula và weights.
- Fallback/missing data behavior.
- Rounding/remainder policy.
- EffectiveFrom/effectiveTo.
- Owner/approver và review date.

Khi rule thay đổi, run mới sử dụng version mới theo effective date. Báo cáo lịch sử phải giữ version đã dùng; không âm thầm áp dụng rule mới cho kỳ đã đóng.

### Ví dụ rule

~~~yaml
allocationRule:
  id: shared-cache-memory
  version: 3
  poolId: cache-pool-commerce
  driver:
    metric: memory-gb-hours
    source: workload-metering
    aggregation: sum-over-billing-period
  formula: proportional
  denominator: eligible-consumer-driver-sum
  fallback:
    mode: unallocated
    reason: missing-or-stale-driver
  rounding:
    precision: 2
    remainder: largest-remainder
  effectiveFrom: "2026-12-01T00:00:00Z"
  ownerTeamId: team-platform
~~~

Đây là cấu hình minh họa. Rule engine phải validate schema và quyền phê duyệt; người dùng không được tự sửa rule khi xem dashboard.

## 18. Missing driver và fallback

Driver có thể bị thiếu do collector lỗi, consumer mới, account không gửi metrics hoặc provider không expose đủ dữ liệu.

Fallback cần được định nghĩa trước:

| Fallback | Khi dùng | Hạn chế |
| --- | --- | --- |
| Unallocated | Không đủ bằng chứng để chia. | Tạo backlog cần xử lý. |
| Equal split | Consumers tương đương và pool nhỏ. | Có thể không phản ánh usage. |
| Reserved capacity | Có reliable reservation data. | Không đo actual consumption. |
| Historical estimate | Có baseline phù hợp. | Là estimate, không phải measured fact. |
| Central-funded | Finance policy giữ pool ở central owner. | App TCO có thể không fully loaded. |

Không tự động coi missing metric là zero. Zero phải là observation có bằng chứng; missing là trạng thái dữ liệu khác.

## 19. Unallocated remainder và bảo toàn tổng cost

Với mỗi pool:

\[
\text{Source pool cost}
=\sum_i\text{Consumer allocations}_i
+\text{Unallocated remainder}
+\text{Explicitly retained amount}
\]

Nếu tất cả cost được phân bổ, remainder có thể bằng zero. Nếu driver thiếu, phần chưa chia phải được hiển thị là unallocated hoặc retained theo policy.

Không ép phần dư về một service chỉ để dashboard khớp tổng. Mỗi khoản remainder cần reason code, owner và remediation plan.

## 20. Rounding và precision

Ví dụ 10 USD chia đều cho ba consumers:

- Raw share mỗi bên là 3.333333...
- Làm tròn hai chữ số có thể cho 3.33 + 3.33 + 3.33 = 9.99 USD.
- Phần 0.01 USD phải được xử lý theo policy.

Một phương pháp là largest remainder: tính precision cao, làm tròn xuống, sau đó phân bổ các cent còn lại cho consumers có phần thập phân lớn nhất theo tie-breaker ổn định.

Phải lưu:

- Raw amount.
- Display amount.
- Currency minor unit/precision.
- Rounding method.
- Remainder amount và recipient/reason.

Không để thứ tự records ngẫu nhiên quyết định ai nhận phần cent cuối cùng.

## 21. Credits, discounts, taxes và adjustments

Không phải line item nào cũng là positive usage:

- Credits/refunds có thể là negative amounts.
- Commitment benefits có thể giảm net cost.
- Tax/support fees có thể không gắn với resource cụ thể.
- Provider correction có thể sửa kỳ trước.
- Internal adjustment có thể được finance phê duyệt.

Mỗi loại cần financial treatment:

1. Gắn trực tiếp với consumer nếu source có evidence.
2. Phân bổ theo cùng base nếu finance policy cho phép.
3. Giữ trong central/account pool.
4. Hiển thị riêng nếu không thể chia công bằng.

Không phân bổ tax/credit bằng cách dùng driver usage nếu finance policy yêu cầu treatment khác. Adjustment nội bộ cần reason, approver, effective period và reference tới source/run bị ảnh hưởng.

## 22. Allocation run và snapshot đầu vào

Một allocation run nên giữ:

- Run ID và status.
- Billing period/cost basis/currency.
- Source batch IDs và revisions.
- Inventory/catalog snapshot IDs.
- Driver observation snapshot IDs.
- Rule IDs/versions.
- Engine version/configuration.
- Run timestamp và effective time.
- Reconciliation totals.
- Warnings/errors/exclusions.

Snapshot giúp tái tạo kết quả. Nếu chỉ lưu tổng cuối cùng, sau vài tháng có thể không biết lúc đó consumer set, usage và rule ra sao.

### Idempotency

Chạy lại cùng input snapshot, rule version và engine version phải cho cùng kết quả. Nếu kết quả thay đổi, cần chỉ rõ input hoặc engine component nào đã thay đổi.

## 23. Allocation ledger: ghi nhận từng entry

Một allocation ledger là danh sách entries bất biến theo run/revision:

- Source cost record hoặc pool ID.
- Consumer ID và scope.
- Driver numerator/denominator.
- Share/weight.
- Raw allocated amount.
- Rounded amount.
- Rule ID/version.
- Allocation run ID.
- Mapping/confidence status.
- Explanation reference.

Nếu cần restate, tạo run/revision mới và liên kết với bản cũ. Không ghi đè lịch sử để người dùng có thể so sánh trước/sau.

## 24. Explainability: một entry phải trả lời điều gì?

Một explanation tốt trả lời:

1. **What:** Bao nhiêu tiền được phân bổ?
2. **From where:** Đến từ invoice, resource hoặc cost pool nào?
3. **To whom:** Consumer/service/team nào nhận?
4. **Why:** Vì sao consumer nằm trong pool?
5. **How:** Driver, numerator, denominator và formula là gì?
6. **When:** Period và effective dates nào được dùng?
7. **Which rule:** Rule ID/version nào áp dụng?
8. **How reliable:** Data freshness, confidence và warnings?
9. **What changed:** Khác kỳ trước hoặc run trước ở đâu?
10. **What can be challenged:** Owner nào xử lý dispute?

Nếu một trường không có dữ liệu, ghi rõ unknown/not available và nguyên nhân. Không tạo explanation text suy đoán sau khi tính.

## 25. Ví dụ explanation cho một allocation entry

~~~text
Consumer: orders-api
Period: 2026-12
Cost pool: cache-pool-commerce
Source amount: 1,200.00 USD (net amortized)
Driver: memory GB-hours
Consumer driver: 300 GB-hours
Eligible consumer total: 1,000 GB-hours
Share: 300 / 1,000 = 30%
Formula: pool amount x consumer share
Calculation: 1,200.00 x 0.30 = 360.00 USD
Rule: shared-cache-memory v3
Allocation run: alloc-2026-12-r1
Driver source: workload-metering snapshot usage-2027-01-02
Mapping status: verified-shared
Warnings: none
~~~

Người dùng có thể tự kiểm tra phép tính mà không cần đọc source code của allocation engine.

## 26. Giải thích thay đổi giữa hai kỳ

Cost tăng không nhất thiết do giá tăng. Có thể do:

- Source pool amount tăng.
- Consumer usage tăng.
- Consumer set thay đổi.
- Driver/denominator thay đổi.
- Allocation rule version thay đổi.
- Service ownership đổi.
- Billing correction hoặc discount thay đổi.
- Một phần trước đây unallocated nay được phân bổ.

Một variance explanation nên tách:

| Thành phần thay đổi | Ví dụ |
| --- | --- |
| Pool cost variance | Shared cache bill tăng 100 USD. |
| Usage share variance | orders-api share tăng 5 điểm %. |
| Consumer set variance | Một service mới tham gia pool. |
| Rule variance | Rule chuyển từ equal split sang memory GB-hours. |
| Adjustment variance | Credit kỳ trước được restate. |

Không gộp mọi nguyên nhân thành câu "usage tăng". Cần chỉ ra dữ liệu hỗ trợ.

## 27. Waterfall và variance decomposition

Có thể giải thích allocation change bằng một chuỗi:

1. Source pool amount ở kỳ trước.
2. Thay đổi do pricing/usage source.
3. Thay đổi do consumer set.
4. Thay đổi do driver share.
5. Thay đổi do rule/weights.
6. Credits/adjustments.
7. Kết quả kỳ hiện tại.

Nếu các yếu tố tương tác, thứ tự decomposition có thể làm thay đổi attribution của variance. Cần cố định phương pháp (ví dụ sequential bridge hoặc Shapley-style decomposition) và công bố assumptions. Không trình bày một waterfall như phân tích nhân quả tuyệt đối nếu nó chỉ là cách phân rã kế toán.

## 28. Data lineage và audit trail

Lineage phải nối được:

~~~mermaid
flowchart TD
    SRC["Provider invoice line item"]
    NORM["Normalized cost record"]
    RES["Provider resource / inventory"]
    POOL["Cost pool membership"]
    DRIVER["Driver observation"]
    RULE["Rule version and approval"]
    RUN["Allocation run snapshot"]
    ENTRY["Consumer allocation entry"]
    EXPL["Explanation and audit"]
    SRC --> NORM --> POOL
    RES --> POOL
    DRIVER --> RUN
    RULE --> RUN
    POOL --> RUN --> ENTRY --> EXPL
~~~

Audit cần lưu:

- Ai tạo/sửa/approve rule.
- Ai thay đổi cost center/ownership mapping.
- Source batch/revision được ingest.
- Run nào đã được publish/closed.
- Ai tạo adjustment hoặc restatement.
- Ai xem/đưa dispute và cách xử lý.

Không ghi secrets hoặc dữ liệu nhạy cảm vào explanation. Link tới source phải được access-control theo persona.

## 29. API contract cho allocation data

API nên tách summary, entries, rule metadata và explanations:

- GET /costs/services/{serviceId}/summary
- GET /cost-allocations/{entryId}
- GET /cost-pools/{poolId}/rules
- GET /allocation-runs/{runId}
- GET /allocation-runs/{runId}/reconciliation
- POST /allocation-disputes
- GET /allocation-disputes/{disputeId}

### Ví dụ allocation entry response

~~~json
{
  "entryId": "entry-884",
  "allocationRunId": "alloc-2026-12-r1",
  "period": "2026-12",
  "consumer": {
    "serviceId": "orders-api",
    "environmentId": null,
    "ownerTeamId": "team-checkout"
  },
  "pool": {
    "poolId": "cache-pool-commerce",
    "sourceCost": 1200.00,
    "currency": "USD",
    "costBasis": "net-amortized"
  },
  "calculation": {
    "driver": "memory-gb-hours",
    "numerator": 300,
    "denominator": 1000,
    "share": 0.30,
    "rawAmount": 360.00,
    "roundedAmount": 360.00
  },
  "rule": {"id": "shared-cache-memory", "version": 3},
  "mappingStatus": "verified-shared",
  "explanationId": "explain-884"
}
~~~

Response minh họa. API cần pagination, stable sorting, currency precision, access control và schema versioning.

## 30. UI: từ tổng chi phí tới phép tính

Một service cost page nên có các lớp:

### Summary

- Direct cost.
- Shared allocations.
- Central-funded/shared retained cost (nếu hiển thị).
- Unallocated amount.
- Total theo cost basis.

### Breakdown

- Theo resource/cost pool.
- Theo environment.
- Theo platform capability.
- Theo usage driver.
- Theo period và trend.

### Explanation

- Source amount.
- Consumer set.
- Driver value và denominator.
- Share/formula.
- Rule version.
- Data freshness/confidence.

### Actions

- Xem source record nếu được phép.
- Xem rule và policy.
- Báo mapping/driver sai.
- Tạo allocation dispute.
- Xuất dữ liệu.

Không bắt developer mở raw billing export để hiểu một con số; UI nên trình bày phép tính theo ngôn ngữ của service catalog.

## 31. Export và data contract cho Finance

Finance thường cần:

- Cost center/legal entity.
- Period, currency, cost basis.
- Source invoice/line item.
- Consumer/team/service.
- Direct/shared/unallocated classification.
- Allocation rule/version.
- Amount và adjustment references.
- Reconciliation status.

Export cần stable column names, schema version, encoding, timezone và rounding rules. Một export đã đóng kỳ nên có checksum/run ID để xác định chính xác phiên bản dữ liệu đã gửi.

## 32. Reconciliation và quality gates

Allocation run cần các kiểm tra:

1. Source totals khớp billing scope theo cost basis.
2. Mỗi source record có đúng một accounting treatment.
3. Direct records không xuất hiện lần nữa trong shared pools.
4. Driver numerator và denominator dùng cùng unit/period.
5. Consumer set khớp eligibility rule.
6. Share weights có tổng đúng theo policy.
7. Allocation + remainder + retained amount bằng pool source cost.
8. Rounding không làm mất hoặc tạo tiền.
9. Currency/FX và precision nhất quán.
10. Rule effective date và owner mapping không bị overlap sai.
11. Source revisions và late corrections được nhận diện.
12. Unknown/conflict records có queue và owner.

Nếu quality gate critical fail, không publish run như finalized. Có thể publish provisional view với warning nếu policy cho phép, nhưng phải phân biệt rõ.

## 33. Freshness, late data và restatement

Billing, usage và inventory có độ trễ khác nhau:

- Billing export có thể đến sau usage vài giờ/ngày.
- Provider có thể restate line items.
- Telemetry có gaps hoặc late-arriving samples.
- Service owner có thể thay đổi effective date hồi tố.
- Allocation rule có thể được sửa sau khi phát hiện lỗi.

Data product nên phân biệt:

- Provisional.
- Reconciled.
- Finalized/closed.
- Restated.

Khi restate:

1. Tạo run/revision mới.
2. Ghi source/rule/driver changes.
3. Tính delta theo consumer.
4. Phát hành adjustment hoặc replacement export theo finance policy.
5. Giữ run cũ và audit.

Không cập nhật lịch sử một cách âm thầm.

## 34. Dispute và correction workflow

Service owner có thể khiếu nại:

- Owner/team mapping sai.
- Resource bị gán nhầm service.
- Driver không phản ánh cost causation.
- Consumer bị bỏ sót hoặc đưa nhầm vào denominator.
- Rule version áp dụng sai thời gian.
- Source line item/credit bị thiếu.

Một dispute record nên có:

- Entry/run ID.
- Requester và consumer scope.
- Reason code.
- Evidence/links.
- Amount in dispute.
- Requested correction.
- Reviewer/approver.
- Resolution, effective period và audit.

Nếu dispute làm thay đổi rule chung, không chỉ sửa một entry riêng lẻ. Cần review impact trên tất cả consumers trong pool và tạo restated run khi cần.

## 35. Security và quyền truy cập

Cost allocation data có thể tiết lộ:

- Spend và growth của service/team.
- Internal pricing và discount arrangements.
- Business project names.
- Resource topology và workload patterns.
- Cost center/legal entity details.

RBAC/ABAC nên phân biệt:

- Developer: cost của request/environment/service được phép xem.
- Service owner: entries và drivers của service.
- Team lead: team budget/allocation.
- Platform operator: shared pools và technical usage.
- FinOps: cross-team allocations và rules.
- Finance: invoice, cost center và finalized exports.
- Auditor: read-only lineage và approvals theo scope.

Backend phải xác thực scope. Không tin serviceId/teamId từ query string nếu actor không có quyền.

## 36. Explainability cho shared resources và central funding

Một khoản shared cost có thể không được charge xuống consumers:

- Platform baseline được central-funded.
- Unallocated remainder do thiếu driver.
- Shared pool được giữ theo policy.
- Security/compliance cost được finance giữ ở central cost center.

Dashboard vẫn nên giải thích:

- Pool source amount.
- Consumers được phục vụ.
- Allocation amount bằng zero hay không được phân bổ.
- Lý do central-funded/retained/unallocated.
- Ai là pool owner.
- Policy và review date.

Zero allocation không đồng nghĩa zero benefit hoặc zero cost. Cần phân biệt "không charge consumer" với "không phát sinh cost".

## 37. Metrics đo chất lượng allocation data product

| Nhóm | Metric | Ý nghĩa |
| --- | --- | --- |
| **Lineage coverage** | Tỷ lệ allocation entries có source references đầy đủ. | Khả năng truy nguyên. |
| **Explanation coverage** | Tỷ lệ entries có driver/formula/rule explanation. | Khả năng giải thích. |
| **Reconciliation variance** | Chênh lệch allocation outputs với source pool. | Tính toàn vẹn tổng. |
| **Driver freshness** | Tuổi dữ liệu driver tại allocation time. | Độ mới của usage. |
| **Mapping confidence** | Tỷ lệ verified/inferred/unknown. | Chất lượng ownership. |
| **Unallocated share** | Phần cost chưa có consumer allocation. | Backlog governance. |
| **Restatement rate** | Tỷ lệ runs phải điều chỉnh sau publish. | Độ ổn định dữ liệu. |
| **Dispute rate** | Tỷ lệ entries bị khiếu nại. | Mức tin cậy của consumers. |
| **Dispute resolution time** | Thời gian xử lý dispute. | Hiệu quả governance. |
| **Reproducibility rate** | Tỷ lệ runs có thể tái lập từ snapshots. | Audit readiness. |
| **API freshness/latency** | Độ trễ và độ mới của cost views. | Trải nghiệm tích hợp. |
| **Consumer comprehension** | Tỷ lệ người dùng hiểu được allocation explanation. | DX và trust. |

Không chỉ tối ưu reconciliation variance về zero nếu phải ép dữ liệu unknown vào consumers. Một run có unallocated remainder được giải thích trung thực tốt hơn một run khớp tổng bằng phép chia tùy tiện.

## 38. Tình huống thực tế: service owner phản đối shared cost allocation

Một công ty dùng shared Kubernetes, cache, database, ingress và observability. orders-api dashboard hiển thị 2.430 USD cho tháng 12, tăng 22% so với tháng trước. Owner phản hồi:

- Dedicated database chỉ tăng 3%.
- Shared cache allocation tăng 40%, nhưng cache telemetry bị mất 6 giờ.
- Kubernetes allocation dùng CPU requests, trong khi service đã giảm requests giữa tháng.
- Ingress pool chuyển rule từ request count sang bytes giữa kỳ.
- Một service mới được thêm vào consumer set từ ngày 15.
- Provider gửi credit 120 USD sau khi allocation run đầu tiên đã publish.
- Một billing line item không có resource ID.
- Finance cần close kỳ và yêu cầu export có thể audit.

### Nhiệm vụ

1. Drill down 2.430 USD theo direct/shared/central/unallocated.
2. Truy nguồn từng cost record tới invoice/resource.
3. Xác định cache driver gap và fallback policy.
4. Xử lý CPU request change theo time-effective driver.
5. Tính ingress allocation theo rule version và effective date.
6. Xác định consumer set trước/sau ngày 15.
7. Xử lý credit 120 USD và quyết định restatement.
8. Đưa line item thiếu resource ID vào unallocated/review queue.
9. Tạo explanation và dispute workflow cho orders-api.
10. Đối soát export với billing source trước finance close.

### Một hướng giải quyết tham khảo

Tách 2.430 USD thành các allocation entries có source lineage. Cache usage thiếu 6 giờ phải được đánh dấu incomplete; áp dụng fallback đã duyệt hoặc giữ phần tương ứng unallocated, không coi missing telemetry là zero. Kubernetes driver cần time-sliced observations để phản ánh requests trước/sau thay đổi. Ingress pool phải tách hai rule windows: request-count rule tới ngày 14 và bytes rule từ ngày 15, với consumer set tương ứng. Credit 120 USD cần được xác định thuộc line item/pool nào và finance policy quyết định restate kỳ hay ghi adjustment kỳ hiện tại. Line item thiếu resource ID đi vào unallocated queue có owner. Export cuối kỳ giữ run ID, source revisions, rule versions, reconciliation totals và explanation links.

## 39. Lộ trình triển khai allocation data product

### Giai đoạn 1 — Chuẩn hóa dữ liệu nguồn

- Stable source, resource, service, team và cost center IDs.
- Normalize billing periods, currency, units và revisions.
- Giữ raw references và provenance.
- Phân biệt direct, shared, retained và unallocated.

### Giai đoạn 2 — Cost pools và driver observations

- Định nghĩa pool scope/owner/consumer eligibility.
- Chọn driver theo cost causation.
- Lưu numerator, denominator, interval và freshness.
- Xác định fallback/missing-data policy.

### Giai đoạn 3 — Allocation engine và ledger

- Versioned rules/effective dates.
- Snapshot input và reproducible allocation runs.
- Rounding/remainder handling.
- Immutable entries và adjustment lineage.

### Giai đoạn 4 — Explanation API và user experience

- Summary → pool → entry → source drilldown.
- Hiển thị formula, driver, denominator và rule.
- Finance export và audit.
- Dispute/correction workflow.

### Giai đoạn 5 — Quality và governance

- Reconciliation gates.
- Freshness, restatement và dispute metrics.
- Rule approvals và periodic review.
- Consumer comprehension và DX feedback.

~~~mermaid
flowchart LR
    SOURCES["Billing + inventory + usage"]
    NORMAL["Normalize and enrich"]
    POOLS["Pools + consumer eligibility"]
    RULES["Drivers + versioned rules"]
    LEDGER["Reproducible runs + ledger"]
    EXPLAIN["Explanation API and drilldown"]
    RECON["Reconcile, dispute and audit"]
    SOURCES --> NORMAL --> POOLS --> RULES --> LEDGER --> EXPLAIN --> RECON
    RECON -. "correct mappings and rules" .-> NORMAL
~~~

## 40. Những sai lầm thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| **Chỉ lưu số tiền cuối cùng.** | Không thể giải thích hoặc tái lập. | Lưu source, driver, rule và run snapshots. |
| **Không lưu denominator.** | Consumer không kiểm tra được share. | Hiển thị numerator, denominator và eligible set. |
| **Dùng tag/name làm source identity.** | Mapping đổi khi rename hoặc tag drift. | Provider IDs và provenance. |
| **Missing driver được xem là zero.** | Allocation sai và che giấu telemetry gaps. | Unknown/fallback rõ ràng. |
| **Thay rule rồi ghi đè lịch sử.** | Finance không tái tạo được kỳ đóng. | Rule version và restated runs. |
| **Không tách gross/net/amortized.** | So sánh và chargeback sai. | Cost basis trong mọi record/view. |
| **Rounding không có policy.** | Tổng allocations lệch source cost. | Precision, largest remainder và audit. |
| **Credits/tax chia theo usage tùy tiện.** | Sai financial treatment. | Finance-approved adjustment rules. |
| **Consumer set không có thời gian hiệu lực.** | Team mới nhận nhầm cost lịch sử. | Effective-dated membership. |
| **Dashboard tự tính mỗi kiểu.** | Portal và finance export không khớp. | Central allocation engine/data product. |
| **Restatement ghi đè run cũ.** | Mất audit history. | Revision/adjustment ledger. |
| **Không có dispute workflow.** | Khiếu nại qua chat/email không có trạng thái. | Entry-linked dispute records. |
| **Khớp tổng bằng cách ép unallocated.** | Con số có vẻ đẹp nhưng không đáng tin. | Hiển thị remainder và remediation. |
| **Explanation không có freshness.** | Dữ liệu cũ bị hiểu là hiện tại. | Source timestamps và quality status. |

## 41. Checklist vận hành

### Source và data model

- [ ] Billing records giữ source IDs, revisions và raw lineage.
- [ ] Resource/service/team/cost center dùng stable IDs.
- [ ] Currency, cost basis, timezone, units và period được chuẩn hóa.
- [ ] Direct/shared/retained/unallocated có accounting treatment rõ.
- [ ] Driver observations có source, interval, unit và freshness.

### Rules và calculation

- [ ] Cost pool có owner, scope và consumer eligibility.
- [ ] Rule có ID/version, formula, denominator và effective dates.
- [ ] Missing data/fallback và zero observation được phân biệt.
- [ ] Reserved capacity và actual usage có semantics rõ.
- [ ] Rounding/remainder và credits/discount/tax có policy.
- [ ] Tổng allocations + retained + unallocated khớp source pool.

### Explainability và governance

- [ ] Mỗi entry truy ngược được tới source, driver và rule.
- [ ] Allocation run lưu input snapshots và engine version.
- [ ] Restatement tạo revision mới, không ghi đè lịch sử.
- [ ] API/exports có schema version và access control.
- [ ] Dispute/correction có evidence, owner, approver và audit.
- [ ] Metrics theo dõi lineage, explanation, reconciliation, freshness và DX.

## 42. Ghi nhớ

- **Một con số phân bổ chỉ đáng tin khi có thể giải thích nguồn, consumer và phép tính.**
- **Source cost, normalized record, cost pool, driver observation và allocation entry là các lớp dữ liệu riêng.**
- **Driver phải có numerator, denominator, unit, interval, source và freshness.** Denominator/consumer set quyết định tỷ lệ không kém numerator.
- **Cost basis, currency, billing period và financial treatment** phải được cố định và hiển thị.
- **Allocation rule cần ID/version, effective dates, formula, fallback, rounding và owner.**
- **Missing telemetry không phải zero usage.** Unallocated remainder minh bạch tốt hơn phép chia tùy tiện.
- **Allocation run cần input snapshots và engine version** để có thể tái lập.
- **Ledger giữ từng entry và adjustment bất biến theo revision.** Không ghi đè lịch sử đã publish/close.
- **Explanation cần trả lời what, from where, to whom, why, how, when và which rule.**
- **Reconciliation bảo toàn source cost**, xử lý rounding, credits, taxes và restatements.
- **Dispute phải gắn với entry/run và evidence**, có reviewer, resolution và audit.
- **IDP là sản phẩm nội bộ:** allocation data product cần được tích hợp vào service catalog, portal, API và finance workflow để developer hiểu và tin vào chi phí.

**Câu hỏi tự ôn tập:** Một shared cost pool được chia cho nhiều services theo usage; một driver bị thiếu dữ liệu vài giờ, consumer mới tham gia giữa tháng, allocation rule đổi effective date và provider gửi credit sau khi run đã publish. Hãy thiết kế **normalized cost model, driver observations, denominator/consumer eligibility, rule versioning, fallback, rounding, immutable allocation ledger, explanation API, restatement và dispute workflow**. Làm thế nào để owner tự tái lập phép tính, finance đối soát được source total và lịch sử không bị thay đổi âm thầm?
