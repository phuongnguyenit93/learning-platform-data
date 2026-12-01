# Liên kết chi phí hạ tầng với dịch vụ, môi trường và chủ sở hữu

Một tổ chức nhận hóa đơn cloud hàng tháng với tổng chi phí tăng 28%. Dashboard cho thấy compute, database, storage và network đều tăng, nhưng không trả lời được câu hỏi quan trọng: service nào tạo ra mức tăng, team nào chịu trách nhiệm, môi trường nào đang tiêu tốn tiền và đâu là phần chi phí dùng chung? Một database cluster phục vụ nhiều service, Kubernetes cluster chứa workloads của nhiều team, còn log platform và NAT gateway được cả tổ chức sử dụng. Nếu chỉ nhìn theo cloud account hoặc resource type, kỹ sư và quản lý không biết nên tối ưu ở đâu.

Đây là bài toán **cost attribution**: liên kết khoản chi phí hạ tầng với service, environment, team và owner có trách nhiệm. Trong một Internal Developer Platform (IDP), cost attribution cần xuất hiện xuyên suốt từ lúc developer chọn template, tạo môi trường, cấp tài nguyên, deploy và vận hành, cho tới lúc xem usage, nhận cảnh báo và kết thúc môi trường.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như **một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các golden paths. Service catalog, software templates, self-service API, guardrails, vận hành nền tảng và đo trải nghiệm developer phải kết nối với FinOps để trả lời: **chi phí này thuộc service nào, environment nào, team nào và ai chịu trách nhiệm hành động?**

Nguyên tắc cốt lõi:

> **Mỗi khoản chi phí cần có một đường truy nguyên tới resource, service hoặc nhóm tiêu thụ, môi trường, owner và quy tắc phân bổ. Phần chưa thể xác định phải được hiển thị là unallocated/shared với lý do và kế hoạch xử lý, không được âm thầm chia tùy ý.**

## 1. Vì sao cần liên kết chi phí với service và owner?

Cloud billing thường tổ chức theo account, subscription, project, region, SKU, resource ID và usage type. Cách nhóm này hữu ích cho kế toán và nhà cung cấp, nhưng chưa đủ để một team quyết định tối ưu ứng dụng.

Developer thường nghĩ theo:

- **Service:** orders-api, checkout-worker, customer-profile.
- **Environment:** development, preview, integration, staging, production.
- **Owner:** team-checkout hoặc team-customer-platform.
- **Workload:** API, worker, database, scheduled job, batch.
- **Mục đích:** review PR, kiểm thử migration, load test, release candidate.

Finance thường cần:

- Cost center, legal entity, project code và budget owner.
- Currency, billing period, invoice, tax và credits.
- Actual, committed spend, forecast và variance.
- Chargeback/showback và quy tắc phân bổ.

FinOps kết nối hai góc nhìn để tổ chức có thể:

1. Xác định service/team tạo ra chi phí và mức thay đổi theo thời gian.
2. So sánh chi phí giữa preview, staging và production.
3. Phát hiện resource không có owner hoặc không gắn được với workload.
4. Phân bổ shared platform costs minh bạch.
5. Đánh giá unit economics và hiệu quả tối ưu.
6. Đặt budget/quota theo service hoặc team có trách nhiệm.
7. Đưa cost signals vào quyết định template, capacity và architecture.

**Tổng chi phí cloud giảm không tự động có nghĩa sản phẩm hiệu quả hơn.** Một tối ưu có thể giảm compute nhưng tăng network egress, latency hoặc toil của developer. Cost attribution cần đi cùng reliability, performance, security và developer experience.

## 2. Phân biệt cost allocation, attribution, showback và chargeback

Các khái niệm liên quan nhưng không giống nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Cost attribution** | Gắn chi phí với đối tượng tiêu thụ/owner dựa trên evidence. | Resource DB thuộc orders-api, staging, team-checkout. |
| **Cost allocation** | Phân chia khoản chi phí giữa nhiều đối tượng theo một quy tắc. | Chi phí cluster chia theo CPU/memory usage của workloads. |
| **Showback** | Hiển thị chi phí cho team để họ hiểu và tối ưu. | Dashboard team-checkout xem chi phí preview và production. |
| **Chargeback** | Ghi nhận hoặc tính chi phí vào cost center/budget của đơn vị. | Chi phí service được hạch toán cho cost center checkout. |
| **Unit economics** | Đo chi phí trên một đơn vị đầu ra/nghiệp vụ. | USD trên 1.000 đơn hàng hoặc một lần build. |
| **FinOps** | Hoạt động phối hợp giữa engineering, finance và business để tạo giá trị từ cloud spend. | Forecast, tối ưu, governance và đo kết quả. |

Attribution trả lời **chi phí liên quan tới ai/cái gì**. Allocation xử lý phần không thể gắn trực tiếp. Showback/chargeback là cách trình bày hoặc ghi nhận kết quả cho tổ chức.

Một khoản chi phí có thể được attribution chính xác tới shared platform nhưng allocation xuống service consumers chỉ là ước tính. Dashboard nên thể hiện nguồn và độ tin cậy thay vì biến một phép chia ước lượng thành con số có vẻ tuyệt đối.

## 3. Mô hình quan hệ: resource → environment → service → team → cost center

Một mô hình đơn giản:

~~~mermaid
flowchart TB
    RESOURCE["Cloud / Kubernetes resource"]
    ENV["Environment"]
    SERVICE["Service / workload"]
    TEAM["Owning team"]
    COST["Cost center / budget"]
    RESOURCE -->|"owned by or consumed by"| ENV
    ENV -->|"belongs to"| SERVICE
    SERVICE -->|"owned by"| TEAM
    TEAM -->|"accountable through"| COST
~~~

Trong thực tế quan hệ có thể nhiều-nhiều:

- Một service có nhiều environments.
- Một environment có nhiều resources.
- Một resource shared có nhiều consumer services.
- Một service có thể do nhiều teams cùng vận hành theo ownership model.
- Một team có thể phục vụ nhiều cost centers.
- Một resource có thể được chuyển owner trong kỳ billing.

Vì vậy đừng thiết kế một cột owner duy nhất trên cloud resource rồi giả định mọi quan hệ đều một-một. Nên có **resource inventory và relationship records** với thời gian hiệu lực.

### Các thực thể chính

| Thực thể | Định danh nên ổn định | Metadata quan trọng |
| --- | --- | --- |
| Service | serviceId | name, domain, ownerTeamId, criticality, lifecycle |
| Environment | environmentId | serviceId, class, purpose, owner, lease |
| Incarnation | incarnationId | environmentId, generation, createdAt, deletedAt |
| Resource | provider + account + region + providerResourceId | resourceType, SKU, region, tags, createdAt |
| Workload | workloadId | serviceId, environmentId, runtime, deployment |
| Team | teamId | manager, contact, costCenter, active status |
| Cost center | costCenterId | finance owner, legal entity, currency |
| Allocation rule | ruleId + version | driver, scope, effective dates, fallback |
| Billing line item | provider billing identifier | usage, rate, amount, period, currency |

Resource name hoặc tag có thể thay đổi. Dùng stable IDs và lưu alias/history để tránh mất liên kết khi rename, move account hoặc recreate resource.

## 4. Một khoản chi phí cần những chiều dữ liệu nào?

Một cost record hữu ích thường có nhiều dimensions:

- **Provider/billing:** provider, account, subscription, invoice, billing period, SKU, usage type.
- **Resource:** resource ID, resource type, region, zone, project/account.
- **Product:** service ID, workload ID, environment ID/class, incarnation.
- **Ownership:** team ID, resource owner, cost center, business unit.
- **Lifecycle:** createdAt, expiresAt, deletedAt, retainedUntil.
- **Usage:** quantity, unit, metering interval, utilization/consumption driver.
- **Financial:** gross cost, discounts, credits, amortized cost, currency.
- **Allocation:** direct/shared/unallocated, allocation rule/version, confidence.
- **Governance:** source, observedAt, mapping status, exception and approval.

Không phải billing provider nào cũng cung cấp tất cả dimensions. IDP cần kết hợp billing exports với registry, deployment, IaC, Kubernetes, identity và finance mapping.

### Ví dụ một record đã được enrich

~~~json
{
  "billingLineItemId": "line-2026-12-001",
  "billingPeriod": "2026-12",
  "provider": "cloud-provider",
  "accountId": "sandbox-account-a",
  "resourceId": "db-628",
  "resourceType": "managed-database",
  "region": "region-a",
  "usageType": "db-instance-hours",
  "quantity": 720,
  "unit": "hours",
  "currency": "USD",
  "cost": 86.40,
  "serviceId": "orders-api",
  "environmentId": "orders-staging",
  "environmentClass": "staging",
  "ownerTeamId": "team-checkout",
  "costCenterId": "CC-042",
  "allocationType": "direct",
  "mappingStatus": "verified",
  "source": "billing-export-plus-resource-registry"
}
~~~

Đây là dữ liệu minh họa. Không nên coi tên service, team hoặc cost center do resource tag tự khai là nguồn có thẩm quyền nếu chưa đối chiếu registry.

## 5. Service catalog là điểm nối quan trọng

Service catalog giúp IDP hiểu resource đang phục vụ sản phẩm nào và ai chịu trách nhiệm. Catalog nên lưu:

- Stable service ID và tên hiển thị.
- Owner team và contact/escalation.
- Domain/product capability.
- Criticality và lifecycle.
- Environment profiles và resource bindings.
- Cost center/budget mapping.
- Shared dependencies và platform services.
- Runbooks, SLOs và links tới cost dashboards.

Catalog không cần lưu mọi billing line item. Nó cung cấp **metadata và relationships** để cost pipeline enrich billing records. Billing platform vẫn là nguồn số liệu chi phí; provider inventory là nguồn resource state; catalog là nguồn service ownership.

### Owner phải có hiệu lực theo thời gian

Nếu service chuyển từ team A sang team B vào ngày 15, chi phí trước ngày 15 không nên tự động bị gán lại cho B. Lưu effectiveFrom/effectiveTo của ownership mapping và áp dụng theo thời điểm usage hoặc quy tắc finance đã thống nhất.

## 6. Tagging và labeling: đưa context vào resource từ lúc tạo

Tags/labels là một cơ chế phổ biến để đưa metadata tới cloud billing và inventory.

### Bộ tags gợi ý cho IDP

~~~yaml
platform.service-id: orders-api
platform.environment-id: orders-staging
platform.incarnation-id: run-04
platform.owner-team: team-checkout
platform.cost-center: CC-042
platform.environment-class: staging
platform.lifecycle: temporary
platform.created-by: idp-controller
platform.managed-by: platform
platform.expires-at: "2026-12-08T09:00:00Z"
~~~

Tên keys chỉ là quy ước minh họa; tổ chức cần chuẩn hóa theo giới hạn của provider. Không đưa secrets, PII hoặc dữ liệu nhạy cảm vào tags.

### Tagging phải được enforce

1. Template/blueprint sinh metadata từ service registry và actor context.
2. Self-service API kiểm tra service/team/environment hợp lệ.
3. Provisioning controller gắn tags vào resources.
4. Admission/policy kiểm tra resource thiếu tags hoặc tag sai.
5. Inventory scanner phát hiện resource ngoài IDP hoặc tag drift.
6. Cost pipeline enrich lại bằng authoritative mapping.

Tag do người dùng tự nhập có thể sai hoặc bị sửa. **Tag là tín hiệu liên kết, không phải bằng chứng duy nhất của ownership hay deletion authority.**

### Required và optional tags

Required cho resource có thể quản lý:

- service ID hoặc platform service reference.
- owner team.
- environment class/ID nếu resource thuộc environment.
- cost center hoặc allocation scope.
- managed-by/source.

Optional theo resource:

- purpose, project/ticket/PR reference.
- expiry/retention.
- data classification.
- workload/component.
- shared-service flag.

Nếu resource không thể gắn tag, cần một binding record hoặc inventory mapping thay thế.

## 7. Nguồn dữ liệu và hệ thống có thẩm quyền

Không nên lấy mọi field từ cùng một nơi. Mỗi loại thông tin cần source of truth rõ:

| Thông tin | Nguồn phù hợp | Vai trò trong cost attribution |
| --- | --- | --- |
| Actual billed amount/usage | Provider billing export/API | Số liệu chi phí gốc. |
| Provider resource ID/state | Cloud inventory/API | Xác nhận resource tồn tại và thuộc account/region nào. |
| Resource provisioning source | IaC state/IDP provisioning records | Liên kết resource với request/run. |
| Service owner | Service catalog | Team chịu trách nhiệm service. |
| Environment/incarnation | Environment registry | Phân loại environment và vòng đời. |
| Workload usage | Kubernetes/runtime/observability | Driver cho shared allocation. |
| Team membership | Identity/team directory | Xác thực owner và contact. |
| Cost center/legal entity | Finance system | Hạch toán và chargeback. |
| Allocation rules | FinOps governance/config | Cách chia shared costs. |
| Budget/forecast | Finance/FinOps planning | Đánh giá actual so với kế hoạch. |

Nếu nguồn mâu thuẫn, cần ghi mapping status là conflict/unknown và đưa vào reconciliation queue. Không tự chọn field nào có vẻ hợp lý nhất.

## 8. Cost attribution pipeline

Một pipeline phổ biến:

~~~mermaid
flowchart LR
    BILL["Provider billing exports"]
    INV["Cloud / Kubernetes inventory"]
    IDP["IDP registry + service catalog"]
    IAC["IaC / provisioning records"]
    FIN["Finance: teams + cost centers"]
    NORM["Normalize and validate"]
    ENRICH["Enrich resource/service/environment/owner"]
    ALLOC["Direct attribution + shared allocation"]
    QA["Quality checks / unknown queue"]
    MART["Cost data mart / API"]
    UI["Service catalog / team dashboards"]
    BILL --> NORM
    INV --> ENRICH
    IDP --> ENRICH
    IAC --> ENRICH
    FIN --> ENRICH
    NORM --> ENRICH --> ALLOC --> QA --> MART --> UI
~~~

### Các bước pipeline

1. Ingest billing records và provider usage.
2. Chuẩn hóa timestamps, currency, resource identifiers và units.
3. Deduplicate line items, xử lý corrections/credits.
4. Join với provider inventory và resource metadata.
5. Resolve service/environment/owner bằng registry và provisioning history.
6. Tính direct costs.
7. Phân bổ shared costs bằng rules có version.
8. Ghi unallocated/unknown costs và lý do.
9. Chạy quality checks, reconciliation và anomaly detection.
10. Publish aggregates/API cho catalog, dashboard và finance.

Pipeline cần hỗ trợ billing corrections đến muộn, resource rename/move, owner changes và allocation-rule revisions. Mỗi kết quả nên giữ **lineage tới source record và rule version**.

## 9. Direct cost: gắn chi phí khi resource có owner rõ

Direct cost là chi phí có thể liên kết đáng tin cậy với một service/environment/consumer cụ thể.

Ví dụ:

- Database instance được cấp riêng cho orders-staging.
- Bucket riêng của checkout performance test.
- Compute pool chuyên dụng cho một workload.
- Public IP hoặc load balancer chỉ phục vụ một preview.
- CI runner dedicated cho một team/project.

Direct attribution nên dùng resource ID và binding từ provisioning/registry. Nếu chỉ dựa trên tên hoặc tag không xác minh, ghi confidence thấp hoặc cần review.

### Công thức direct cost

\[
\text{Direct cost}_{s,e,p}
=\sum_{r\in R(s,e)}\text{Billed cost}_{r,p}
\]

Trong đó:

- \(s\): service.
- \(e\): environment.
- \(p\): billing period.
- \(R(s,e)\): tập resource được xác minh thuộc service/environment.

Nếu resource được tạo giữa kỳ, billing line item theo giờ/giây vẫn được gán theo thời gian sử dụng, không nhất thiết toàn bộ tháng cho environment mới.

## 10. Shared cost: khi một resource phục vụ nhiều services

Một số chi phí không thể gắn trực tiếp cho một consumer:

- Kubernetes control plane và node pools dùng chung.
- Database cluster/managed instance chứa nhiều databases.
- Shared messaging broker, cache hoặc API gateway.
- NAT gateway, transit network và egress services.
- Observability/logging platform.
- CI runners, artifact registry và build cache.
- Platform control plane, developer portal và policy services.

Không nên bỏ shared costs khỏi service economics. Nếu không phân bổ, các service tiêu thụ platform nhiều có thể trông rẻ giả tạo, còn platform team phải chịu toàn bộ chi phí dù đang phục vụ nhiều consumers.

### Các phương pháp allocation

| Phương pháp | Driver | Khi phù hợp | Giới hạn |
| --- | --- | --- | --- |
| **Measured usage** | CPU-seconds, GB-hours, requests, bytes, DB I/O. | Có telemetry đủ tin cậy. | Đo usage không phải lúc nào cũng tương ứng cost driver. |
| **Reserved capacity** | Requested CPU/memory, provisioned storage, reserved throughput. | Capacity được giữ sẵn cho workload. | Có thể phạt over-request hoặc không phản ánh actual use. |
| **Equal split** | Chia đều giữa consumers. | Chi phí nhỏ, consumers tương đương. | Sai lệch nếu mức dùng khác nhau. |
| **Fixed percentage** | Tỷ lệ được duyệt theo business/engineering model. | Chưa có telemetry tốt hoặc thỏa thuận rõ. | Cần review và tránh giữ tỷ lệ tùy tiện. |
| **Transaction/request volume** | Số requests, messages hoặc jobs. | Chi phí tăng theo volume. | Request có thể có cost khác nhau. |
| **Hybrid** | Kết hợp base fee và variable usage. | Shared service có fixed capacity + usage. | Cần giải thích và version hóa rule. |

### Ví dụ measured allocation

Giả sử shared cache có chi phí 300 USD trong tháng. Ba services có mức sử dụng đo được lần lượt 50%, 30% và 20%.

\[
\text{Allocated cost}_i
=300\times\text{Usage share}_i
\]

| Service | Usage share | Allocated cost |
| --- | ---: | ---: |
| orders-api | 50% | 150 USD |
| catalog-api | 30% | 90 USD |
| profile-api | 20% | 60 USD |
| **Tổng** | **100%** | **300 USD** |

Ví dụ giả định. Cần xác định usage driver có phù hợp với cost driver của cache không; nếu service có nhiều memory footprint nhưng ít requests, request count có thể chia sai.

## 11. Shared platform costs và trách nhiệm của platform team

IDP itself là một platform service có cost riêng:

- Developer portal, catalog API và control plane.
- Provisioning controllers và automation workers.
- Policy engine, secrets integrations và identity federation.
- Shared Kubernetes clusters, databases, brokers và observability.
- Build runners, artifact storage và cache.
- On-call, support tooling và platform operations.

Có thể phân nhóm:

1. **Platform baseline:** chi phí tối thiểu để cung cấp nền tảng.
2. **Consumer-driven variable cost:** tăng theo số service, deployment, request hoặc resource.
3. **Dedicated tenant cost:** một team/service sử dụng riêng.
4. **Enablement/governance cost:** security, compliance, audit và shared guardrails.

Platform team nên hiển thị chi phí theo capability (build, deploy, catalog, environment provisioning, observability), không chỉ theo một account tổng. Điều này giúp biết capability nào đang đắt và team nào hưởng lợi.

### Phân bổ platform baseline

Tùy mô hình tổ chức, baseline có thể được:

- Giữ ở central platform budget.
- Chia theo số services/teams được hỗ trợ.
- Chia theo mức sử dụng hoặc tier.
- Kết hợp central funding cho baseline và allocation theo usage cho variable costs.

Không có một công thức bắt buộc. Rule cần được finance và platform owners đồng thuận, công bố và review định kỳ.

## 12. Kubernetes cost allocation

Kubernetes tạo ra khoảng cách giữa billing resource và workload consumer:

- Cloud bill có thể tính node/instance hours.
- Nhiều pods của nhiều teams cùng chạy trên một node.
- Requests/limits, actual usage và idle capacity khác nhau.
- DaemonSets, system pods và control-plane overhead cần được tính.
- Persistent volumes và load balancers có thể nằm ngoài compute allocation.

### Những cách phân bổ phổ biến

| Driver | Ý nghĩa | Hạn chế |
| --- | --- | --- |
| CPU request | Capacity đã reserve cho pod. | Over-request làm team bị charge cao dù không dùng. |
| CPU usage | CPU thực tế tiêu thụ. | Không phản ánh reserved capacity và burst headroom. |
| Memory request | Memory capacity được khai báo. | Memory usage có thể thấp hơn nhiều. |
| Memory usage | Memory thực tế. | Peak/working set và eviction risk cần xem xét. |
| Node allocation | Chia node cost theo resource allocation. | Cần xử lý system overhead và idle capacity. |
| Pod-hours | Thời gian workload tồn tại. | Pod nhỏ/lớn bị tính như nhau nếu không có weight. |

### Ví dụ node cost

Một node có chi phí 100 USD/ngày. Trong ngày, workloads chiếm 70% capacity theo một allocation model đã thống nhất; phần còn lại là platform/system overhead và idle capacity.

- Nếu phân bổ toàn bộ 100 USD theo CPU/memory requests, workloads có thể nhận 70 USD và platform overhead 30 USD.
- Nếu actual usage thấp hơn requests, có thể báo thêm idle/reserved capacity để team nhận ra over-request.
- Không được tính cả node cost và pod usage cost như hai khoản độc lập rồi cộng lại; pod usage chỉ là driver phân bổ node bill, không phải một invoice thứ hai.

Điểm quan trọng: **allocation phải bảo toàn tổng chi phí**. Tổng phần phân bổ cho consumers cộng phần platform/unallocated phải bằng tổng chi phí nguồn trong cùng scope và period.

## 13. Database và storage: allocation theo capacity lẫn usage

Database costs có thể gồm:

- Instance/vCPU/RAM hours.
- Storage provisioned/used.
- IOPS/throughput.
- Backup/snapshot storage.
- Replication/cross-region.
- License và support tiers.

Nếu mỗi service có database riêng, direct attribution tương đối rõ. Nếu dùng shared database cluster, có thể kết hợp:

- Database/schema storage size.
- CPU/IO/query usage theo tenant.
- Connection count hoặc workload metrics.
- Reserved capacity hoặc minimum share.
- Backup/snapshot footprint.

Không dùng query count đơn lẻ nếu các query có cost khác nhau rất lớn. Cần chọn driver phản ánh tốt tài nguyên thực tế.

Storage có thể phát sinh chi phí từ object versions, lifecycle archive, replication, retrieval và egress. Một bucket shared nên phân bổ theo bytes/GB-month hoặc request/transfer metrics phù hợp, đồng thời giữ phần bucket baseline nếu có.

## 14. Network và data transfer costs

Network costs thường khó gắn với service vì bill có thể xuất hiện ở NAT, gateway, inter-zone, inter-region, peering hoặc egress resources.

Các chiều cần đo:

- Bytes sent/received theo service/workload.
- Source/destination account, region, zone hoặc endpoint.
- NAT gateway/egress path.
- Cross-zone/cross-region transfer.
- CDN/cache hit ratio và origin traffic.
- Public internet egress.

### Allocation model

Nếu gateway shared phục vụ nhiều services, có thể dùng bytes theo source workload hoặc flow logs đã được map. Nếu telemetry không đủ, ghi shared network pool với rule rõ và confidence phù hợp.

Không nên phân bổ theo số pod nếu chi phí chủ yếu do bytes transfer. **Chọn driver gần với nguyên nhân tạo cost nhất**, và ghi rõ giới hạn dữ liệu.

## 15. Observability, logs và build infrastructure

Các platform capabilities dùng chung thường bị bỏ sót trong service cost:

| Capability | Cost drivers có thể dùng |
| --- | --- |
| Logs | Ingested GB, indexed GB, retention days, query volume. |
| Metrics | Active series, samples, retention, query load. |
| Traces | Spans, sampled bytes, retention, ingestion volume. |
| CI/build | Runner minutes, vCPU minutes, cache/storage, artifact size. |
| Registry | Stored GB, pulls, retention, replication. |
| Developer portal | Request volume, tenant count, baseline capacity. |
| Policy/identity | Request volume, active workload identities, baseline service cost. |

Một team log quá nhiều có thể làm shared observability bill tăng. Cost attribution giúp service owner thấy ingest volume và retention, từ đó giảm debug noise hoặc điều chỉnh sampling.

Tuy nhiên, không được khuyến khích giảm logs/traces đến mức mất khả năng điều tra hoặc vi phạm SLO. Cost cần được tối ưu trong ràng buộc observability và reliability.

## 16. Preview và temporary environments: chi phí theo vòng đời

Preview environments có đặc điểm:

- Số lượng biến động theo PR.
- Lifetime ngắn nhưng có thể tạo nhiều resource.
- Có thể giữ database, IP, DNS, snapshots và logs sau khi workload dừng.
- Nhiều PR có thể chạy đồng thời.

Mỗi preview nên có:

- Service/team/PR reference.
- Environment ID và incarnation.
- CreatedAt, expiresAt, TTL và owner.
- Resource inventory và cost attribution tags.
- Resource profile/size.
- Cleanup policy và status.

### Cost per preview

\[
\text{Preview cost}
=\sum \text{direct resource costs}
+\text{allocated shared costs}
\]

Có thể hiển thị:

- Cost theo ngày/giờ.
- Cost tích lũy của PR.
- Chi phí database/storage còn lại sau khi workload stop.
- Estimated cost tới expiry.
- Chi phí cleanup/retained artifacts.

Điều này giúp developer chọn profile vừa đủ, dùng scale-to-zero và cleanup đúng lúc.

## 17. Chi phí idle, orphan và resource leakage

Một resource không có traffic vẫn có thể tính phí. Các ví dụ:

- Database provisioned nhưng không có active connections.
- Persistent volume còn sau khi PVC/namespace bị xóa.
- Load balancer/public IP không còn target.
- Snapshot/backup tồn tại sau decommission.
- NAT gateway hoặc disk snapshot giữ chi phí nền.
- IAM role/secret không trực tiếp tạo bill lớn nhưng vẫn tăng security risk.

### Phân loại tín hiệu

| Tín hiệu | Cách diễn giải |
| --- | --- |
| Resource không có owner mapping | Unallocated ownership; điều tra. |
| Owner hợp lệ, no usage, TTL còn | Idle candidate. |
| TTL hết, không consumer, cleanup được xác minh | Có thể decommission theo policy. |
| Metrics missing/stale | Unknown; không kết luận idle. |
| Resource retained theo hold | Chi phí có chủ đích, cần owner/cost center. |
| Shared resource còn consumers | Không được xóa vì một environment đã hết hạn. |

Cost pipeline có thể phát hiện idle spend, nhưng lifecycle controller cần xác minh ownership, retention và dependency trước khi xóa.

## 18. Discounts, commitments và credits

Cloud bill có thể gồm on-demand charges, reservations/commitments, savings plans, negotiated discounts, credits, taxes và support fees. Nếu chỉ phân bổ gross usage hoặc chỉ net invoice total, team có thể không hiểu chi phí thật.

### Cần thống nhất financial view

- **Gross/on-demand equivalent:** giá trước discounts hoặc commitment benefit theo định nghĩa báo cáo.
- **Net billed cost:** số tiền sau discounts/credits theo invoice.
- **Amortized cost:** phân bổ upfront/commitment cost qua thời gian sử dụng theo phương pháp được chọn.
- **Effective cost:** chi phí được phân bổ cho workload sau benefit/commitment.
- **Shared discount benefit:** cách phân bổ phần tiết kiệm do commitment mua tập trung.

Không có một metric cost duy nhất đúng cho mọi câu hỏi. Dashboard nên ghi rõ đang dùng net, amortized hay unblended cost và tránh trộn các cách tính trong cùng một phép so sánh.

### Ví dụ commitment

Một team mua commitment một năm để giảm giá compute. Hóa đơn có thể thu upfront hoặc theo lịch, nhưng workload sử dụng capacity hàng tháng. Với showback, có thể dùng amortized cost để phản ánh usage theo thời gian. Với finance reconciliation, vẫn cần đối chiếu invoice cash flow và commitment balance.

Nếu shared commitment benefit được chia cho nhiều teams, rule cần công khai để tránh một team chịu toàn bộ upfront cost trong khi nhiều teams hưởng discount.

## 19. Currency, billing period và thời điểm ghi nhận

Cost data cần nhất quán:

- Currency nguồn và currency báo cáo.
- FX rate source, rate date và conversion method.
- Billing period/timezone.
- Usage timestamp và invoice timestamp.
- Corrections, refunds, credits và late-arriving usage.
- Tax/support fees có đưa vào service allocation hay không.

Một resource có thể được tạo cuối tháng nhưng invoice record đến kỳ sau. Không dùng thời điểm ingest record làm thời điểm tiêu thụ. Giữ cả **usage time, billing time và ingestion time**.

### Corrections và restatements

Billing provider có thể cập nhật lại line items. Pipeline cần upsert/deduplicate theo provider identifiers và lưu lịch sử revision để dashboard tháng trước không thay đổi âm thầm mà không có dấu vết.

## 20. Unallocated cost: hiển thị phần chưa biết

Không phải mọi khoản chi phí đều map được ngay. Những nguyên nhân phổ biến:

- Resource thiếu tags hoặc tags sai.
- Provider resource ID không có trong registry.
- Shared cost chưa có driver.
- Team/service ownership thay đổi nhưng mapping chưa cập nhật.
- Billing line item không chứa resource ID.
- Credit/tax/support fee cấp account-level.
- Provider billing export đến trước inventory snapshot.

### Trạng thái mapping

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| **Verified** | Mapping được xác nhận từ nguồn có thẩm quyền. | Dùng cho showback/chargeback theo policy. |
| **Inferred** | Suy ra từ tag/relationship có confidence nhất định. | Hiển thị mức confidence và review. |
| **SharedAllocated** | Được chia theo allocation rule. | Hiển thị driver và rule version. |
| **Unallocated** | Chưa xác định được consumer/owner. | Đưa vào queue điều tra. |
| **Conflict** | Nhiều nguồn mâu thuẫn. | Reconcile, không tự chọn. |
| **Excluded** | Được loại theo policy có lý do. | Lưu exclusion reason và approver. |

**Unallocated không phải một cost center mặc định để giấu vấn đề.** Nên có owner xử lý, age, amount và SLA. Phần unallocated giảm dần khi provisioning metadata và inventory được cải thiện.

## 21. Allocation rules phải minh bạch và có version

Một allocation rule nên nêu:

- Rule ID/version.
- Scope: provider/account/resource class/cost pool.
- Driver và nguồn telemetry.
- Consumer set và cách xử lý consumer mới/rời đi.
- Effective dates.
- Rounding/remainder policy.
- Fallback khi driver thiếu.
- Owner/approver và review cadence.
- Confidence/limitations.

### Ví dụ rule

~~~yaml
allocationRule:
  id: shared-cache-by-memory
  version: 3
  scope:
    resourcePool: shared-cache-prod
    billingPeriod: monthly
  driver:
    metric: memory-gb-hours
    source: workload-telemetry
  fallback:
    mode: unallocated
    reason: missing-consumer-usage
  effectiveFrom: "2026-12-01"
  ownerTeamId: team-platform
  reviewEveryDays: 90
~~~

Ví dụ minh họa. Nếu driver bị thiếu, fallback sang unallocated có thể trung thực hơn chia đều tùy tiện. Rule version giúp tái tạo báo cáo lịch sử.

### Bảo toàn tổng chi phí

Với một cost pool:

\[
\text{Source cost}
=\sum_i\text{Allocated cost}_i+\text{Unallocated remainder}
\]

Rounding phải có quy tắc để không tạo hoặc làm mất tiền. Có thể giữ precision nội bộ rồi làm tròn khi hiển thị/invoice.

## 22. Allocation theo thời gian và thay đổi owner

Một resource có thể đổi team, environment hoặc account trong kỳ:

- Service chuyển owner.
- Database được migrate sang cluster khác.
- Environment được recreate với incarnation mới.
- Resource được chuyển từ dedicated sang shared.
- Team split/merge hoặc cost center đổi.

Lưu effective-dated mappings:

| Resource | Service | Owner team | Hiệu lực |
| --- | --- | --- | --- |
| db-628 | orders-api | team-checkout | 01–14 Dec |
| db-628 | orders-api | team-commerce | 15–31 Dec |

Ví dụ minh họa. Billing usage theo ngày/giờ có thể được phân bổ theo khoảng hiệu lực. Nếu line item chỉ có tổng tháng, cần quy tắc finance để phân chia; không tự gán toàn tháng cho owner hiện tại.

## 23. Cost allocation trong Kubernetes và shared clusters

Đối với shared cluster, nên tách:

1. **Workload costs:** CPU/memory requests hoặc usage, pod runtime, GPU.
2. **Storage/network costs:** PVC, disk, load balancer, egress.
3. **Cluster overhead:** system pods, daemonsets, control plane, monitoring agents.
4. **Idle/unallocated capacity:** capacity không được workload sử dụng.
5. **Platform services:** ingress, service mesh, policy agents và shared controllers.

Một cách phân bổ có thể:

\[
\text{Workload allocation}
=\text{Node cost}\times
\frac{\text{Workload weighted usage}}
{\text{Total weighted workload usage}}
\]

Sau đó phần cluster overhead/idle được phân bổ theo một rule khác hoặc giữ ở platform cost pool.

### Requests hay usage?

- Dùng **requests** nếu muốn charge capacity mà team đã yêu cầu và platform phải giữ.
- Dùng **actual usage** nếu muốn charge consumption thực tế.
- Dùng **hybrid** nếu có fixed reservation cộng variable usage.

Hiển thị cả requests và usage giúp team nhận ra over-provisioning. Không nên chỉ charge usage nếu team có thể giữ capacity lớn nhưng không dùng, khiến platform phải trả chi phí idle.

## 24. Unit economics: chi phí trên một đơn vị giá trị

Cost per service cho biết service tốn bao nhiêu, nhưng chưa cho biết hiệu quả theo sản lượng.

Một số unit metrics:

- Cost trên 1.000 API requests.
- Cost trên một đơn hàng hoàn tất.
- Cost trên một user active.
- Cost trên một GB dữ liệu được xử lý.
- Cost trên một CI build/deployment.
- Cost trên một preview environment-hour.
- Cost trên một lần tạo service thành công qua IDP.

### Ví dụ cost per order

Giả sử orders-api có direct + allocated cost là 1.200 USD trong tháng và xử lý 240.000 đơn hàng hoàn tất.

\[
\text{Cost per order}
=\frac{1{,}200}{240{,}000}
=0.005\text{ USD}
\]

Tức khoảng 0,5 cent mỗi đơn. Đây là ví dụ giả định; cần xác định cost scope có gồm database, queue, network và shared platform chưa. Nếu service xử lý nhiều request lỗi hoặc retry, nên xem cost per successful order cùng reliability/quality.

### Unit cost cần giữ đúng denominator

Không so sánh cost per request giữa hai service nếu một bên tính tất cả requests, bên kia chỉ tính successful requests. Không so sánh tháng có traffic thấp với tháng cao mà không xem seasonality, data volume và workload mix.

## 25. Budget, forecast và quota

Budget là kế hoạch tài chính; quota là giới hạn sử dụng tài nguyên hoặc chi tiêu theo policy. Chúng liên quan nhưng không thay thế nhau.

### Budget dimensions

- Team/cost center.
- Service/domain.
- Environment class.
- Provider/account/region.
- Shared platform pool.
- Project/experiment.

### Forecast

Forecast có thể kết hợp:

- Historical usage và seasonality.
- Planned launches/migrations.
- Expected preview/build volume.
- Capacity commitments.
- Pricing/discount changes.
- Known cleanup/optimization initiatives.

### Quota và guardrails

IDP có thể giới hạn:

- Số preview đồng thời/team.
- Maximum database size hoặc instance tier.
- CPU/memory/GPU request.
- Storage retention và artifact size.
- TTL/maximum lifetime.
- Estimated cost per environment hoặc monthly budget threshold.

Quota phải được hiển thị trước khi developer tạo environment, có reason code khi bị từ chối và đường request exception. Không đặt quota chỉ theo budget nếu workload có SLO/capacity requirement riêng.

## 26. Cost signals trong self-service flow

Chi phí nên được hiển thị ngay lúc developer chọn profile:

1. Chọn service và environment class.
2. Chọn resource profile (small/medium/large).
3. IDP ước lượng cost range theo assumptions.
4. Hiển thị budget/quota còn lại và TTL.
5. Developer xác nhận purpose/owner.
6. Controller tạo resource với tags/bindings.
7. Cost pipeline cập nhật actual usage sau khi billing data đến.
8. Catalog hiển thị actual, estimate, shared allocation và freshness.

### Estimate khác actual

Estimate dựa trên profile, expected lifetime và pricing snapshot. Actual dựa trên billing/usage đã ghi nhận. UI cần phân biệt:

- Estimated hourly/daily/monthly cost.
- Actual cost-to-date.
- Forecast tới expiry.
- Shared allocation và confidence.
- Billing data last updated.

Không hiển thị estimate như hóa đơn cuối cùng. Resource usage, discounts, egress và billing lag có thể làm actual khác đáng kể.

## 27. API và data contract cho cost attribution

IDP có thể cung cấp:

- Service cost summary.
- Environment cost detail.
- Resource inventory/cost mapping.
- Shared allocation breakdown.
- Budget/forecast/quota status.
- Unallocated cost queue.
- Cost trend và unit economics.

### Ví dụ API response

~~~json
{
  "serviceId": "orders-api",
  "period": "2026-12",
  "currency": "USD",
  "cost": {
    "direct": 820.00,
    "sharedAllocated": 210.00,
    "unallocated": 15.00,
    "totalAttributed": 1045.00
  },
  "environments": [
    {"environmentId": "orders-staging", "cost": 310.00},
    {"environmentId": "orders-production", "cost": 735.00}
  ],
  "quality": {
    "verifiedShare": 0.91,
    "sharedRuleVersion": 3,
    "lastUpdatedAt": "2026-12-02T04:00:00Z"
  }
}
~~~

Response minh họa. Cần định nghĩa rõ unallocated có nằm trong total hay không. Trong ví dụ, totalAttributed là tổng direct + sharedAllocated; unallocated được hiển thị riêng để tránh giả định nó đã thuộc service.

### Contract cần quy định

- Currency và cost basis (net, amortized, gross).
- Billing period/timezone.
- Direct/shared/unallocated semantics.
- Mapping confidence/status.
- Rule version và source lineage.
- Data freshness và correction policy.
- Rounding/reconciliation.

## 28. Showback và chargeback: chọn cách phù hợp với maturity

### Showback

Phù hợp khi tổ chức mới xây cost visibility:

- Hiển thị service/team cost.
- Giải thích direct/shared/unallocated.
- Chỉ ra top cost drivers và trends.
- Đưa khuyến nghị tối ưu có owner.
- Cho team phản hồi mapping sai.

### Chargeback

Khi muốn hạch toán:

- Finance phê duyệt cost center mapping.
- Allocation rules và cost basis được version hóa.
- Billing corrections và close process rõ.
- Shared costs có policy công khai.
- Disputes có quy trình và thời hạn.

Nên bắt đầu bằng showback có chất lượng tốt, sau đó tiến tới chargeback khi mapping, ownership và reconciliation đủ trưởng thành. Chargeback trên dữ liệu không đáng tin dễ làm giảm niềm tin giữa engineering và finance.

## 29. Cost governance và policy-as-code

Cost governance có thể tích hợp vào golden paths:

- Resource bắt buộc có owner/service/environment/cost center.
- Profile có size tiers và estimated cost.
- Temporary environment bắt buộc TTL và cleanup policy.
- Resource không tag được phải có binding record.
- Shared resource cần allocation rule hoặc central cost owner.
- High-cost resource cần approval/quota.
- Budget threshold tạo cảnh báo hoặc hạn chế theo policy.
- Unallocated resources được đưa vào remediation queue.

### Guardrails không chỉ là deny

Một policy tốt có thể:

- **Inform:** hiển thị estimate và cost driver.
- **Warn:** cảnh báo vượt budget hoặc resource size lớn.
- **Require approval:** với GPU/DB tier lớn hoặc retention dài.
- **Constrain:** giới hạn profile/TTL/region.
- **Deny:** khi không có owner, quota hoặc policy authority.

Không nên tự động scale down production chỉ vì budget threshold vượt nếu chưa đánh giá SLO, incident và business impact. Cost guardrails phải có context vận hành.

## 30. Phát hiện cost anomalies và spend spikes

Anomaly detection tìm biến động bất thường:

- Database instance tier tăng ngoài kế hoạch.
- Egress tăng do cache miss hoặc loop.
- Log ingestion tăng sau release.
- Preview count tăng mạnh.
- Snapshot/volume không được cleanup.
- GPU/compute workload chạy lâu hơn dự kiến.
- Shared platform costs tăng nhưng không có consumer mapping.

### Một cảnh báo hữu ích

Alert nên có:

- Service/team/environment.
- Cost driver thay đổi.
- Baseline và actual/forecast.
- Resource IDs hoặc billing line items liên quan.
- Confidence và data freshness.
- Owner và hành động đề xuất.

Không gửi alert chỉ vì tổng bill tăng theo seasonality. Kết hợp expected usage, release calendar, budget và historical patterns để giảm noise.

## 31. Reconciliation và chất lượng dữ liệu attribution

Cost attribution chỉ đáng tin khi dữ liệu được đối chiếu:

- Billing total với invoice/provider exports.
- Resource inventory với registry bindings.
- Tags với service catalog ownership.
- Kubernetes allocation với node/provider cost.
- Allocation outputs với source cost pools.
- Cost center mappings với finance records.
- Deleted resources với residual billing/inventory.

### Quality checks

1. Tổng line items khớp provider billing scope sau khi xử lý credits/tax theo basis.
2. Resource IDs được normalize đúng account/region/provider.
3. Không có resource mapping đồng thời tới hai owners không tương thích.
4. Ownership effective dates không overlap hoặc gap ngoài policy.
5. Shared allocation bảo toàn tổng source cost.
6. Unallocated amount được ghi nhận và có queue owner.
7. Cost basis/currency/period nhất quán trong dashboard.
8. Late corrections có audit/revision.

### Confidence score

Có thể phân loại:

- **High:** provider ID + verified provisioning binding + active registry mapping.
- **Medium:** tags/labels nhất quán và owner mapping hợp lệ.
- **Low:** inferred từ tên, account hoặc resource type.
- **Unknown:** nguồn thiếu/mâu thuẫn.

Không dùng confidence score để tự động chargeback nếu finance policy yêu cầu verified mapping.

## 32. Cost ownership khi service hoặc team thay đổi

Khi service transfer owner:

1. Cập nhật service catalog và effective date.
2. Xác định resource nào chuyển owner cùng service.
3. Xác định resource shared/dedicated và bindings hiện hành.
4. Cập nhật cost center theo finance approval.
5. Recompute future allocations theo effective date.
6. Giữ lịch sử mapping cho báo cáo kỳ trước.
7. Thông báo team cũ/mới và xử lý disputes.

Nếu một resource dùng chung giữa team cũ và team mới, cần consumer-level allocation thay vì chuyển toàn bộ cost sang owner mới.

## 33. Dashboard cho developer, team lead và finance

Không nên hiển thị cùng một dashboard cho mọi persona.

| Persona | Cần xem | Câu hỏi họ muốn trả lời |
| --- | --- | --- |
| Developer | Cost của preview/build/environment hiện tại, TTL, resource profile. | Môi trường này đang tốn bao nhiêu và khi nào hết hạn? |
| Service owner | Cost trend theo environment/resource/workload, anomalies, unit cost. | Service tăng chi phí ở đâu và có tối ưu được không? |
| Team lead | Team spend, budget, shared allocation, top services. | Team đang ở đâu so với budget và ai cần hành động? |
| Platform team | Shared platform cost, cluster utilization, allocation quality. | Platform capability nào đắt và consumers nào sử dụng? |
| Finance | Cost center, invoice reconciliation, amortization, forecast. | Actual/forecast và chargeback có khớp chính sách? |
| Engineering leadership | Cost per business outcome, reliability, adoption. | Chi phí có tạo giá trị tương xứng? |

### Một thẻ service cost hữu ích

~~~text
Service: orders-api
Owner: team-checkout
Cost center: CC-042
Period: 2026-12 (USD, amortized)
Direct cost: 820 USD
Shared allocation: 210 USD
Unallocated: 15 USD (not included in attributed total)
Total attributed: 1,030 USD
Environments:
  preview: 85 USD
  staging: 210 USD
  production: 735 USD
Top drivers: database, compute, network egress
Data freshness: updated 04:00 UTC
Mapping quality: 91% verified
Actions: inspect resources | review forecast | view allocation rules
~~~

Các con số chỉ minh họa. UI cần giải thích cost basis, period, source freshness và phần unallocated.

## 34. Metrics để đo FinOps và trải nghiệm developer

| Nhóm | Metric | Ý nghĩa |
| --- | --- | --- |
| **Attribution coverage** | Tỷ lệ cost được map tới service/environment/owner. | Đo khả năng truy nguyên. |
| **Verified mapping share** | Tỷ lệ spend có mapping verified. | Đo chất lượng evidence. |
| **Unallocated spend** | Giá trị/tỷ lệ cost chưa có owner/consumer. | Theo dõi backlog governance. |
| **Shared allocation coverage** | Tỷ lệ shared pool có driver/rule được duyệt. | Tránh cost bị bỏ sót. |
| **Reconciliation variance** | Chênh lệch giữa source billing và cost mart. | Đo chất lượng pipeline. |
| **Cost per environment-hour** | Chi phí trên giờ environment hoạt động. | So sánh profile/lifecycle. |
| **Cost per successful build/deploy** | Chi phí CI/CD trên một outcome thành công. | Tìm build waste. |
| **Cost per business unit** | Cost per order/request/user/GB. | Đo unit economics. |
| **Budget variance** | Actual/forecast so với budget. | Quản lý kế hoạch. |
| **Idle/orphan spend** | Chi phí resource idle/orphan đã xác minh. | Tìm waste có thể hành động. |
| **Cost anomaly MTTR** | Thời gian phát hiện tới xử lý spend spike. | Đo khả năng vận hành. |
| **DX cost task success** | Developer xem/hiểu/kiểm soát chi phí self-service thành công. | Đo usability và adoption. |

### Ví dụ attribution coverage

Giả sử tổng cloud spend trong kỳ là 50.000 USD. Trong đó:

- 42.000 USD có mapping verified tới service/environment/owner.
- 5.000 USD được phân bổ shared theo rule đã duyệt.
- 3.000 USD chưa xác định được owner/consumer.

\[
\text{Attribution coverage}
=\frac{42{,}000+5{,}000}{50{,}000}\times100\%=94\%
\]

Trong báo cáo nên hiển thị riêng 84% verified direct và 10% shared allocated, cùng 6% unallocated. Không gộp allocation ước lượng vào verified direct.

## 35. Tình huống thực tế: chi phí cloud tăng nhưng không rõ team nào chịu trách nhiệm

Một công ty có mười nhóm backend và một IDP dùng chung Kubernetes, database, messaging và observability platforms. Tháng này bill tăng 25%:

- Compute tăng vì preview environments được tạo nhiều hơn sau khi mở CI parallelism.
- Một số preview đã hết PR nhưng database và load balancer vẫn tồn tại.
- Shared Kubernetes cluster chỉ gắn tag cluster-level; pod không có service/environment metadata nhất quán.
- Shared database cluster có nhiều databases nhưng không có usage mapping theo service.
- Log ingestion tăng gấp đôi sau khi một service bật debug logging.
- NAT gateway và cross-zone traffic tăng nhưng billing chỉ gắn account/region.
- Team checkout vừa chuyển cost center, nhưng catalog vẫn giữ mapping cũ.
- Một commitment compute được mua tập trung; finance phân bổ upfront cost cho platform team.
- Có 2.500 USD billing line items không map được resource ID.
- Developer không xem được cost estimate khi chọn preview profile.

### Nhiệm vụ

1. Xây mô hình service/environment/team/cost-center với stable IDs và effective dates.
2. Xác định nguồn có thẩm quyền cho billing, inventory, ownership, usage và finance.
3. Thiết kế tag/label contract và policy enforcement trong provisioning path.
4. Phân bổ Kubernetes node costs theo requests/usage/overhead; bảo toàn tổng chi phí.
5. Chọn driver cho shared DB, broker, NAT, network egress và observability.
6. Phân biệt direct, shared allocated và unallocated costs.
7. Xử lý preview idle/orphan resources bằng lifecycle inventory trước khi xóa.
8. Định nghĩa cách phân bổ commitment/discount/credits.
9. Cập nhật cost center checkout theo effective date, giữ lịch sử kỳ trước.
10. Xây unallocated queue cho 2.500 USD và quy trình owner resolution.
11. Thiết kế cost estimate, actual, forecast và budget signals trong portal.
12. Chọn metrics về attribution coverage, reconciliation, unit economics, idle spend và DX.

### Một hướng giải quyết tham khảo

Giữ provider billing export làm nguồn billed cost; join resource inventory với IDP provisioning records và service catalog bằng provider IDs, environment/incarnation IDs. Bắt buộc tags/labels từ template, nhưng xác minh owner/team/cost center qua registry và finance mappings. Kubernetes node bill được phân bổ theo workload requests hoặc usage cộng phần platform overhead/idle minh bạch; shared DB/NAT/logging dùng drivers gần cost drivers nhất, ghi version và confidence. Direct cost gắn với dedicated resource; shared allocation hiển thị riêng; 2.500 USD chưa map đi vào unallocated queue có owner/SLA. Preview hết hạn được đối chiếu resource graph trước cleanup. Commitment được amortize theo finance policy và chia benefit minh bạch. Team checkout mapping mới có effective date; historical spend không bị rewrite. Portal hiển thị estimate trước khi tạo, actual sau billing ingestion và freshness.

**Không thể giải quyết bill tăng chỉ bằng cách gắn thêm tag sau khi resource đã tồn tại.** Cần liên kết provisioning, ownership, usage, lifecycle và finance ngay từ đầu.

## 36. Lộ trình triển khai cost attribution trong IDP

### Giai đoạn 1 — Chuẩn hóa identity và metadata

- Stable service/environment/incarnation/resource/team/cost-center IDs.
- Ownership effective dates và source-of-truth mapping.
- Tag/label schema và required fields.
- Resource inventory và relationship graph.

### Giai đoạn 2 — Xây pipeline direct attribution

- Ingest billing exports và provider inventory.
- Normalize currency, usage, resource IDs và periods.
- Join với IDP/service catalog/IaC provisioning records.
- Tạo direct cost view và unallocated queue.

### Giai đoạn 3 — Shared allocation

- Chọn shared cost pools.
- Chọn drivers có quan hệ với cost causation.
- Version rules và effective dates.
- Reconcile tổng cost và công bố confidence/limitations.

### Giai đoạn 4 — Developer-facing cost experience

- Cost estimate ở profile selection.
- Actual/forecast theo service/environment.
- Budget/quota và lifecycle alerts.
- Links tới resource inventory và allocation explanations.

### Giai đoạn 5 — Governance và tối ưu

- Showback trước, chargeback sau khi data quality đạt yêu cầu.
- Budget ownership, anomaly alerts và approval tiers.
- Unit economics, idle/orphan spend và commitment optimization.
- Đo attribution coverage, reconciliation variance và DX task success.

~~~mermaid
flowchart LR
    META["Stable IDs + tags + ownership"]
    SRC["Billing + inventory + usage + finance"]
    DIRECT["Verified direct attribution"]
    SHARED["Versioned shared allocation"]
    QUALITY["Reconcile + unknown queue"]
    UX["Portal showback + estimate + budgets"]
    ACTION["Optimize resources and platform"]
    META --> SRC --> DIRECT --> SHARED --> QUALITY --> UX --> ACTION
    ACTION -. "feedback to profiles and policies" .-> META
~~~

## 37. Những sai lầm thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| **Chỉ nhóm bill theo cloud account.** | Không biết service/team tạo chi phí. | Join resource ID với catalog và environment registry. |
| **Dùng resource name làm identity.** | Rename/recreate làm mapping sai. | Provider IDs và incarnation/binding records. |
| **Tag do user tự khai là nguồn sự thật.** | Owner/cost center sai hoặc bị sửa. | Resolve qua authoritative registry và finance mapping. |
| **Không có owner effective dates.** | Team mới nhận nhầm chi phí lịch sử. | Temporal ownership mapping. |
| **Bỏ shared costs khỏi service view.** | Unit cost thấp giả tạo. | Shared allocation minh bạch hoặc central pool có chủ đích. |
| **Chia đều mọi shared costs.** | Không phản ánh mức tiêu thụ. | Chọn usage/capacity driver theo cost causation. |
| **Charge cả node bill và pod usage như hai khoản.** | Double-counting. | Pod usage là driver phân bổ node bill, không phải invoice thứ hai. |
| **Không có unallocated bucket.** | Gán tùy tiện hoặc làm mất chi phí. | Unknown queue, owner, age và SLA. |
| **Trộn net, gross và amortized cost.** | So sánh sai giữa teams/kỳ. | Công bố cost basis và giữ financial lineage. |
| **Không xử lý billing corrections.** | Dashboard và invoice lệch. | Upsert/revision và reconciliation. |
| **Chỉ đo CPU cho idle cost.** | Bỏ sót DB, disks, NAT, snapshots và IPs. | Cost theo toàn resource graph. |
| **Estimate được hiển thị như actual.** | Developer hiểu sai bill. | Tách estimate, actual, forecast và freshness. |
| **Budget vượt là auto-stop mọi workload.** | Gây downtime và vi phạm SLO. | Risk-aware guardrails và approval. |
| **Chargeback trước khi mapping đáng tin.** | Mất niềm tin giữa finance và engineering. | Showback, quality gates rồi chargeback. |
| **Không version allocation rules.** | Không tái lập báo cáo lịch sử. | Rule IDs, versions và effective dates. |

## 38. Checklist vận hành

### Metadata và ownership

- [ ] Service, environment, incarnation, resource, team và cost center có stable IDs.
- [ ] Owner/team mapping có effective dates và source of truth.
- [ ] Resource có tags hoặc binding record được xác minh.
- [ ] Shared, dedicated, external và unallocated resources được phân biệt.
- [ ] Service catalog có owner, purpose, cost center và resource links.

### Billing và allocation

- [ ] Billing exports được normalize, deduplicate và reconcile.
- [ ] Cost basis, currency, timezone và billing period được công bố.
- [ ] Direct costs dùng provider resource IDs/provisioning lineage.
- [ ] Shared costs có driver, rule version, owner và fallback.
- [ ] Allocation bảo toàn tổng source cost.
- [ ] Credits, commitments, amortization, taxes và late corrections có policy.
- [ ] Unallocated/conflict costs có queue, SLA và remediation owner.

### Developer experience và governance

- [ ] Profile hiển thị cost estimate, TTL, quota và assumptions.
- [ ] Portal tách estimated, actual, forecast, direct, shared và unallocated.
- [ ] Team/service dashboards có top drivers và anomaly links.
- [ ] Budget/guardrails không tự gây downtime ngoài policy.
- [ ] Showback/chargeback được finance và engineering thống nhất.
- [ ] Metrics gồm coverage, verified share, variance, idle spend, unit cost và DX.

## 39. Ghi nhớ

- **Cost attribution nối billing với ngôn ngữ engineering:** service, environment, workload, team và owner.
- **Service catalog và environment registry cung cấp ownership/context; billing provider cung cấp actual cost; inventory/IaC/runtime cung cấp resource và usage evidence; finance cung cấp cost center.**
- **Stable IDs và effective-dated relationships quan trọng hơn tên resource.** Resource, environment và incarnation cần danh tính riêng.
- **Tagging phải được sinh và enforce từ golden path**, rồi xác minh bằng registry/provider inventory.
- **Direct, shared allocated và unallocated costs cần hiển thị riêng.** Không giấu phần chưa biết bằng một phép chia tùy tiện.
- **Shared allocation phải dùng driver phù hợp với cost causation**, có rule version, owner, fallback và bảo toàn tổng chi phí.
- **Kubernetes, database, network, observability và CI/CD có cost drivers khác nhau.** Không dùng một metric đơn lẻ cho mọi resource.
- **Net, gross, amortized, credits và commitments là các financial views khác nhau.** Dashboard phải nói rõ đang dùng cách nào.
- **Estimate, actual và forecast không giống nhau.** Developer cần thấy cost signals trước khi tạo resource và actual sau khi billing được cập nhật.
- **Cost governance phải cân bằng budget, reliability, security và developer experience.** Tối ưu bill không được tạo downtime hoặc làm mất khả năng vận hành.
- **FinOps trong IDP là vòng lặp liên tục:** metadata → billing/usage → attribution/allocation → showback → hành động → cải thiện template và policy.

**Câu hỏi tự ôn tập:** Một Kubernetes cluster và database platform dùng chung phục vụ nhiều services; preview environments tạo theo PR; cloud bill có resource-level records nhưng tags thiếu; một service chuyển owner giữa tháng; shared network egress tăng; finance muốn chargeback. Hãy thiết kế **mô hình dữ liệu, nguồn có thẩm quyền, tag contract, direct/shared/unallocated allocation rules, effective-dated ownership, cost basis, reconciliation, portal showback và quality gates trước chargeback**. Làm thế nào chứng minh tổng allocated cost khớp billing source và mỗi team hiểu được phần chi phí mình chịu?
