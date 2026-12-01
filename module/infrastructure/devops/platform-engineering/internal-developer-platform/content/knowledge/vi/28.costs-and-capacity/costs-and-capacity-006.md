# Cung cấp dữ liệu phân bổ chi phí và giải thích phương pháp tính

Internal Developer Platform (IDP) giúp các nhóm tự tạo service, cấp database, queue, workspace, cluster namespace và triển khai ứng dụng. Mỗi thao tác tạo ra mức tiêu thụ tài nguyên và chi phí ở một hoặc nhiều hệ thống: cloud provider, Kubernetes, database platform, artifact registry, observability, network, license và dịch vụ dùng chung. Nếu chỉ hiển thị tổng hóa đơn theo cloud account, developer khó biết service nào tạo ra chi phí, khoản nào được chia sẻ, vì sao số tiền được phân bổ và ai chịu trách nhiệm tối ưu.

Phân bổ chi phí (cost allocation) là quá trình kết nối dữ liệu billing và usage với service, team, project, environment hoặc cost center theo một phương pháp có thể giải thích và đối soát. Dữ liệu phân bổ tốt cho phép tổ chức thực hiện showback để cung cấp minh bạch mức tiêu thụ, hoặc chargeback để chuyển chi phí theo quy tắc tài chính đã được phê duyệt. Dù dùng mô hình nào, kết quả cần truy ngược được về nguồn billing, resource, usage, owner và phiên bản chính sách phân bổ.

Bài viết trình bày kiến trúc dữ liệu chi phí trong IDP, các chiều phân bổ, cách xử lý chi phí trực tiếp và dùng chung, lựa chọn allocation driver, tính toán showback/chargeback, xử lý discount/credit/commitment, đối soát tổng tiền, đo unit economics và giải thích từng khoản phí. Ví dụ xuyên suốt sử dụng nhóm `payments-platform` vận hành `ledger-api` cùng các tài nguyên dùng chung như Kubernetes cluster, network egress và observability platform.

## Cost allocation phục vụ quyết định nào?

Cost allocation trả lời ba câu hỏi:

- **Ai tiêu thụ?** Service, team, project, environment hoặc business unit nào sử dụng tài nguyên?
- **Tiêu thụ bao nhiêu?** Lượng compute, storage, request, data transfer, license seat hoặc capacity đã sử dụng trong kỳ?
- **Vì sao được tính khoản tiền này?** Giá niêm yết, discount, commitment, shared-cost driver và policy nào tạo ra số tiền cuối cùng?

IDP nên cung cấp dữ liệu chi phí ở nơi developer ra quyết định: service catalog, project overview, resource detail, deployment workflow hoặc cost dashboard. Người dùng có thể nhìn thấy xu hướng và driver mà không cần tải toàn bộ hóa đơn thô hoặc tự kết hợp nhiều nguồn dữ liệu.

### Showback và chargeback

| Mô hình | Mục đích | Cách sử dụng | Yêu cầu quản trị |
| --- | --- | --- | --- |
| Showback | Hiển thị chi phí để tăng nhận thức và hỗ trợ tối ưu | Team xem mức tiêu thụ được quy về service/project của mình | Định nghĩa rõ phương pháp, độ chính xác và trạng thái dữ liệu |
| Chargeback | Ghi nhận hoặc chuyển chi phí cho đơn vị chịu ngân sách | Finance phân bổ khoản chi theo cost center hoặc business unit | Chính sách được phê duyệt, kỳ chốt, quy tắc làm tròn và quy trình tranh chấp |
| Hybrid | Kết hợp hiển thị usage chi tiết với chargeback ở cấp tổng hợp | Developer xem chi tiết; Finance chốt theo cost center | Phân biệt số ước tính, số đã đối soát và số tài chính chính thức |

Showback không nhất thiết phải chính xác đến từng đồng như sổ cái tài chính, nhưng phải công khai sai số, độ trễ và cách tính. Chargeback cần quy trình kiểm soát chặt hơn vì kết quả có thể ảnh hưởng ngân sách, báo cáo tài chính nội bộ hoặc quyết định kinh doanh.

### Không đồng nhất usage với cost

Usage là lượng tài nguyên tiêu thụ, ví dụ 120 vCPU-hour, 800 GB-month hoặc 2 TB data transfer. Cost là giá trị tiền tệ được tính từ usage, pricing dimension, discount, commitment và các điều chỉnh khác. Hai service dùng cùng lượng CPU có thể có cost khác nhau do region, instance family, discount hoặc license tier.

IDP nên lưu cả usage quantity và monetary amount. Nếu chỉ lưu cost, người dùng khó biết tăng giá do tiêu thụ nhiều hơn hay do thay đổi đơn giá. Nếu chỉ lưu usage, Finance không thể đối chiếu với billing.

## Kiến trúc dữ liệu phân bổ chi phí

Một pipeline cost allocation điển hình gồm dữ liệu billing/usage, chuẩn hóa, ánh xạ resource, áp dụng policy, phân bổ shared cost, đối soát và xuất read model cho IDP.

```mermaid
flowchart LR
    BILL[Cloud/provider billing exports] --> ING[Ingestion and validation]
    USAGE[Metering and utilization] --> ING
    CAT[Service catalog and ownership] --> MAP[Resource and owner mapping]
    INV[Cloud/Kubernetes inventory] --> MAP
    ING --> NORM[Normalize SKU, currency, period]
    NORM --> MAP
    MAP --> ALLOC[Allocation engine]
    POLICY[Versioned allocation policies] --> ALLOC
    ALLOC --> REC[Reconciliation and cost ledger]
    REC --> API[Cost allocation API]
    API --> PORTAL[Service catalog / team dashboard]
    REC --> FIN[FinOps and finance export]
    REC --> AUDIT[Lineage, audit and allocation explanations]
```

### Các lớp dữ liệu

| Lớp | Nội dung | Kiểm soát cần có |
| --- | --- | --- |
| Source billing | Invoice line, usage record, SKU, region, rate, discount, tax/credit theo provider | Source reference, ingestion timestamp, completeness |
| Usage/metering | CPU, memory, storage, request, bytes, seat, capacity-hour | Unit, sampling interval, aggregation semantics |
| Resource inventory | Resource ID, account, cluster, namespace, labels, lifecycle | Stable identity, owner mapping, orphan detection |
| Catalog metadata | Service ID, owner team, project, environment, cost center | Field authority, effective date, change history |
| Normalized cost | Currency, normalized SKU, quantity, rate, gross/net amount | Pricing semantics, conversion rate, sign convention |
| Allocation result | Direct/shared/unallocated amount, driver, recipient, policy version | Reproducible calculation and no double count |
| Cost ledger/read model | Daily/monthly amount by dimension and source | Reconciliation, immutable close snapshot where needed |
| Explanation/lineage | Source line, resource, driver, formula, adjustment | Traceability and access control |

Không nên ghi đè billing source khi chuẩn hóa. Giữ source record hoặc reference bất biến để có thể tính lại khi mapping/policy thay đổi. Allocation result là dữ liệu suy ra; cần biết phiên bản nguồn và policy đã dùng.

### Grain và khóa dữ liệu

Grain là mức chi tiết của một record. Nếu grain không rõ, các hệ thống có thể cộng trùng hoặc chia sai. Một normalized cost line có thể có grain:

`provider + billing_account + invoice_period + source_line_id + resource_id + usage_dimension`.

Một allocation line có thể có grain:

`cost_line_id + allocation_policy_version + recipient_type + recipient_id`.

Các khóa cần ổn định và không phụ thuộc display name. Dùng `service_id`, `team_id`, `resource_id` hoặc provider resource ID; lưu alias khi resource được rename. Nếu chỉ nối theo tên hiển thị, rename hoặc trùng tên giữa môi trường có thể làm phân bổ sai.

## Xác định các chiều phân bổ

Chiều phân bổ (allocation dimension) là thuộc tính dùng để nhóm, lọc và gán chi phí. Không phải mọi chiều đều có thể suy ra trực tiếp từ billing provider.

| Chiều | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Organization/business unit | Đơn vị kinh doanh chịu trách nhiệm | Digital Payments |
| Cost center | Mã ngân sách hoặc kế toán nội bộ | `CC-4201` |
| Team/owner | Nhóm sở hữu hoặc vận hành | `payments-platform` |
| Project/product | Nhóm sản phẩm hoặc initiative | `payments` |
| Service | Đơn vị phần mềm tiêu thụ tài nguyên | `ledger-api` |
| Environment | Môi trường triển khai | development, staging, production |
| Resource | Tài nguyên cụ thể | database, namespace, load balancer |
| Region/zone | Vị trí triển khai | region-a, zone-2 |
| Capability/platform product | Năng lực nền tảng được dùng | managed PostgreSQL, CI runner |
| Charge category | Nhóm khoản phí | compute, storage, network, license |
| Allocation class | Cách gán chi phí | direct, shared, unallocated, adjustment |

### Resource tagging và catalog mapping

Tag/label giúp nối resource với project, service, environment và owner. IDP có thể áp dụng tag mặc định khi provision qua template hoặc self-service API. Tuy nhiên, tag do người dùng tự nhập có thể sai, bị bỏ trống hoặc bị thay đổi ngoài luồng.

Một bộ metadata tối thiểu có thể gồm:

```yaml
metadata:
  serviceId: ledger-api
  projectId: payments
  ownerTeam: payments-platform
  costCenter: CC-4201
  environment: production
  managedBy: internal-developer-platform
```

Đây là ví dụ minh họa. Các trường phải được validate ở server-side và liên kết tới catalog identity có thẩm quyền. `ownerTeam` không nên là free text nếu nó được dùng cho chargeback. Resource shared cần có owner platform riêng và allocation policy tới consumer.

### Effective date và lịch sử ownership

Owner, cost center và service mapping có thể thay đổi giữa kỳ. Nếu team A sở hữu resource từ ngày 1 đến ngày 15 và team B tiếp nhận từ ngày 16, toàn bộ tháng không nên tự động gán cho owner mới. Mapping cần có `valid_from` và `valid_to` để tính theo thời gian hiệu lực.

Khi không có lịch sử effective-dated, việc tính lại hóa đơn cũ có thể dùng nhầm owner hiện tại. Nên lưu snapshot mapping hoặc event lịch sử để có thể giải thích số liệu tại kỳ đã chốt.

## Phân biệt direct cost, shared cost và unallocated cost

Không phải mọi khoản phí đều gắn trực tiếp với một service. Phân loại đúng giúp tránh phân bổ tùy tiện và cho biết phần dữ liệu chưa đủ.

### Direct cost

Direct cost có thể gắn với một service hoặc consumer cụ thể bằng resource ID, tag, meter hoặc contract. Ví dụ:

- database riêng của `ledger-api`;
- object storage bucket chỉ phục vụ một service;
- dedicated load balancer hoặc reserved IP;
- CI runner pool riêng cho một team;
- license seat được gán cho một người hoặc team;
- log ingestion có label service đáng tin cậy.

Direct cost thường được phân bổ 100% cho recipient đã xác định, sau khi áp dụng các điều chỉnh/discount theo policy. Nếu resource dùng cho nhiều service, không nên gọi là direct chỉ vì nó có tag của một team.

### Shared cost

Shared cost phục vụ nhiều consumer hoặc toàn nền tảng. Ví dụ:

- Kubernetes control plane hoặc node pool dùng chung;
- shared database cluster, cache, message broker;
- network egress, NAT gateway, load balancer dùng chung;
- observability ingestion, metrics storage và log indexing;
- CI/CD control plane, artifact registry và runner fleet;
- platform engineering support, license hoặc subscription dùng chung.

Shared cost cần allocation driver có lý do. Driver tốt phản ánh quan hệ tiêu thụ hoặc lợi ích nhận được, không chỉ dễ tính.

### Unallocated cost

Unallocated cost là khoản chưa thể gán đáng tin cậy do thiếu tag, resource mapping, usage hoặc policy. Nên giữ thành một bucket có owner xử lý, tuổi tồn đọng và nguyên nhân. Không tự động chia đều mọi khoản chưa biết cho các team; cách đó che giấu chất lượng dữ liệu và có thể phạt sai consumer.

Một số khoản có thể được finance chủ động giữ ở central cost center, ví dụ khoản đầu tư nền tảng hoặc chi phí nghiên cứu chưa có consumer. Cần phân biệt `unallocated` do thiếu dữ liệu với `centrally funded` do quyết định ngân sách.

### Adjustment và non-usage charge

Credit, tax, support fee, one-time setup, refund, commitment fee hoặc marketplace charge có thể không có usage quantity tương ứng. Chúng cần loại khoản phí riêng và allocation rule rõ. Không ép tất cả line item vào công thức cost-per-unit nếu không có driver hợp lý.

## Chọn allocation driver cho shared cost

Allocation driver là thước đo dùng để chia shared cost giữa các consumer. Chọn driver dựa trên quan hệ giữa chi phí và tiêu thụ, khả năng đo, độ công bằng, độ ổn định và chi phí vận hành của việc đo lường.

### Các driver thường dùng

| Driver | Phù hợp với | Ví dụ đo lường | Hạn chế |
| --- | --- | --- | --- |
| Metered consumption | Resource có usage meter đáng tin | CPU core-hour, GB-month, request count | Cần meter đủ chính xác và chống double count |
| Peak usage | Capacity phải giữ để đáp ứng peak | Peak memory, max concurrent connection | Có thể phạt consumer có spike ngắn |
| Reserved capacity | Capacity được dành riêng cho consumer | Reserved vCPU hoặc database capacity | Cần quản lý unused reservation |
| Request/transaction volume | Shared service phục vụ request | API calls, messages, transactions | Request có cost khác nhau; cần weighted units nếu cần |
| Data volume | Storage, backup, log hoặc network | GB stored, GB ingested, GB transferred | Retention và compression làm thay đổi chi phí |
| Active seats/users | SaaS hoặc license theo user | Active seat-day hoặc named seat | Active usage khác license commitment |
| Resource count | Tài nguyên có cost tương đối đồng đều | Số namespace, database instance | Không phù hợp nếu size/tier khác nhau |
| Fixed percentage | Central/shared service chưa có meter tốt | 60/25/15 theo agreement | Dễ lỗi thời, cần review và rationale |
| Equal split | Chi phí nhỏ, consumer hưởng lợi tương đương | Chia đều theo số team | Thường không phản ánh tiêu thụ thực tế |

Ưu tiên driver có quan hệ nhân quả hoặc phản ánh capacity được dành riêng. Nếu phải dùng proxy như request count hoặc fixed percentage, hãy công bố đây là phương pháp ước tính và có lịch review.

### Tiêu chí chọn driver

Một driver nên được đánh giá theo:

- **Causality:** driver có liên quan tới cost pool không?
- **Measurability:** có đo được ổn định và truy vết nguồn không?
- **Fairness:** consumer có trả theo mức tiêu thụ/lợi ích hợp lý không?
- **Stability:** driver có ít bị dao động bất thường do noise không?
- **Gaming resistance:** consumer có thể thao túng meter để giảm phần chi phí không?
- **Operational cost:** chi phí thu thập và duy trì driver có xứng đáng không?
- **Explainability:** team có thể hiểu vì sao driver quyết định số tiền không?

Nếu hai driver đều hợp lý, có thể dùng weighted allocation nhưng phải tránh trộn các đơn vị không tương thích. Ví dụ chia 70% theo CPU-hour và 30% theo request count cần giải thích vì sao tỷ trọng đó đại diện cho cấu trúc cost pool.

## Công thức phân bổ và ví dụ tính toán

Với một shared cost pool có tổng chi phí `C`, consumer `i` có driver quantity `q_i`, tỷ lệ phân bổ có thể tính:

`share_i = q_i / sum(q_all_consumers)`

`allocated_cost_i = C * share_i`

Tổng tỷ lệ cần bằng 1 (trước khi xử lý rounding). Tổng chi phí phân bổ phải bằng cost pool theo quy tắc đã công bố.

### Ví dụ chia chi phí node pool theo CPU-hour

Một node pool dùng chung có net cost 1.200 USD trong kỳ. Meter ghi nhận:

| Consumer | CPU-hour | Tỷ lệ | Chi phí phân bổ |
| --- | ---: | ---: | ---: |
| `ledger-api` | 4.000 | 40% | 480 USD |
| `payment-gateway` | 3.500 | 35% | 420 USD |
| `risk-engine` | 2.500 | 25% | 300 USD |
| **Tổng** | **10.000** | **100%** | **1.200 USD** |

Tỷ lệ của `ledger-api` là `4.000 / 10.000 = 0,40`; phần chi phí là `1.200 * 0,40 = 480 USD`. Bảng cần giữ cả quantity, tỷ lệ, pool amount và kết quả để người dùng có thể tự kiểm tra phép tính.

### Ví dụ chia shared observability theo GB ingest

Chi phí ingest và indexing log của nền tảng là 600 USD. Usage của ba service lần lượt là 120 GB, 60 GB và 20 GB. Tổng 200 GB; tỷ lệ lần lượt 60%, 30% và 10%. Phần chi phí là 360 USD, 180 USD và 60 USD.

Nếu log retention của service khác nhau đáng kể, GB ingest có thể chưa phản ánh đầy đủ storage/indexing cost. Có thể tách cost pool theo ingest, retention storage và query workload để dùng driver phù hợp hơn.

### Fixed allocation và minimum charge

Một shared service có thể có fixed base cost để duy trì capacity, cộng với variable cost theo usage. Có thể tách:

- base cost chia theo reserved capacity hoặc số consumer được phục vụ;
- variable cost chia theo metered consumption;
- dedicated capacity gán trực tiếp cho consumer đã yêu cầu.

Nếu áp dụng minimum charge, cần ghi rõ điều kiện và mục tiêu. Không nên cộng minimum charge sau phân bổ mà không cập nhật reconciliation total vì có thể tạo double count.

### Rounding và currency

Tính toán nên giữ precision đủ cao ở bước trung gian, chỉ làm tròn ở cấp báo cáo/kỳ theo policy. Nếu mỗi consumer được làm tròn độc lập, tổng có thể lệch một vài cent so với pool. Cần quy tắc residual assignment có thể giải thích, ví dụ phân bổ phần chênh cho dòng có fractional remainder lớn nhất hoặc giữ một rounding adjustment line.

Không cộng USD và VND trực tiếp. Lưu currency gốc, currency báo cáo, tỷ giá, nguồn tỷ giá và ngày áp dụng. Với chargeback, Finance cần phê duyệt convention tỷ giá và thời điểm chuyển đổi.

## Xử lý giá niêm yết, discount, credit và commitment

Billing provider có thể cung cấp nhiều khái niệm cost: list/on-demand cost, unblended cost, blended cost, amortized cost, net cost hoặc effective cost. Các khái niệm này không thể thay thế nhau trong mọi báo cáo.

### Chọn cost basis và công bố rõ

| Cost basis | Ý nghĩa khái quát | Khi hữu ích |
| --- | --- | --- |
| List/on-demand cost | Giá niêm yết trước discount hoặc commitment | So sánh mức sử dụng với giá tham chiếu |
| Unblended cost | Chi phí theo line item/usage với pricing được provider ghi nhận trước một số phân bổ blended | Phân tích invoice detail |
| Blended cost | Giá trung bình theo account/commitment arrangement tùy provider | Báo cáo tổng hợp theo mô hình blended |
| Amortized cost | Phân bổ upfront/recurring commitment theo thời gian sử dụng | Phân tích kinh tế của workload theo kỳ |
| Net/effective cost | Chi phí sau các discount/credit được tính theo định nghĩa provider hoặc policy nội bộ | Showback/chargeback theo chi phí thực tế được chọn |

Tên và semantics cụ thể phụ thuộc provider. Không nên đổi nhãn một cách tùy ý; hãy giữ field gốc và ghi rõ mapping sang normalized cost model.

### Commitment và reserved capacity

Savings plan, reserved instance hoặc committed-use discount có thể tạo khoản trả trước/recurring commitment. Có hai góc nhìn khác nhau:

- chi phí cash/invoice trong kỳ;
- chi phí kinh tế phân bổ cho consumer theo thời gian hoặc usage được hưởng lợi.

Một báo cáo FinOps có thể hiển thị amortized cost để so sánh workload; báo cáo Finance có thể cần invoice amount. Cả hai cần cùng source reference và tên basis rõ ràng.

Nếu commitment chưa được sử dụng hết, cần xác định phần unused commitment do central platform chịu hay phân bổ cho nhóm đã reserve capacity. Không tự động chia phần unused cho mọi consumer nếu họ không có quyền quyết định reservation.

### Credit, refund và adjustment

Credit có thể áp dụng cho một service, account hoặc toàn tổ chức. Cần ghi:

- source line và credit type;
- kỳ hiệu lực;
- phạm vi áp dụng;
- cost pool được giảm;
- cách phân bổ lợi ích credit;
- xử lý refund hoặc điều chỉnh hồi tố.

Nếu credit áp dụng toàn account, có thể phân bổ theo tỷ trọng eligible spend hoặc giữ ở central cost center theo chính sách. Cách nào cũng phải công bố để các team không so sánh hai báo cáo có basis khác nhau.

## Xây dựng cost ledger và đối soát tổng tiền

Cost ledger là tập hợp record normalized và allocation result có lineage. Nó giúp truy vấn chi tiết theo service/team và đối soát với invoice/provider export.

### Nguyên tắc bảo toàn tổng

Với một cost pool trong kỳ:

`source_total = direct_allocated + shared_allocated + unallocated + approved_adjustments`

Đẳng thức này chỉ đúng khi các thành phần được định nghĩa không chồng lấn và cùng cost basis/currency/period. Nếu discount đã trừ trong source total thì không được trừ lần nữa ở adjustments. Nếu tax không thuộc phạm vi phân bổ, cần hiển thị ngoài tổng thay vì âm thầm bỏ qua.

### Reconciliation theo từng lớp

1. **Ingestion completeness:** số line item, period, account và source export đã nhận đủ chưa?
2. **Normalization:** SKU, unit, currency và sign convention đã chuẩn hóa đúng chưa?
3. **Resource mapping:** line item có resource ID hoặc mapping fallback hợp lệ không?
4. **Allocation:** tổng tỷ lệ của mỗi pool có bằng 100% theo policy không?
5. **Recipient mapping:** service/team/cost center còn active trong kỳ không?
6. **Ledger balance:** tổng direct + shared + unallocated + adjustment có khớp source basis không?
7. **Finance reconciliation:** kết quả có khớp invoice hoặc finance export trong tolerance đã thống nhất không?

### Unallocated bucket cần có tuổi và owner

Unallocated không nên chỉ là một số tổng. Mỗi khoản cần có reason code như `MISSING_TAG`, `UNKNOWN_RESOURCE`, `NO_OWNER_MAPPING`, `SHARED_DRIVER_MISSING`, `LATE_BILLING_LINE` hoặc `POLICY_GAP`. Có owner, created date, last reviewed date và remediation target.

Một dashboard nên cho biết tỷ lệ unallocated theo account, provider, service class và tuổi tồn đọng. Nếu unallocated tăng đột ngột, có thể do resource mới không được gắn tag, inventory sync lỗi hoặc provider đổi schema billing.

### Reprocessing và backfill

Billing data có thể đến muộn hoặc bị điều chỉnh. Pipeline cần hỗ trợ reprocess một period khi có source correction, tag mapping hoặc allocation policy mới. Mỗi lần tính lại cần tạo allocation run/version mới, giữ kết quả trước và giải thích delta.

Không sửa âm thầm số liệu kỳ đã chốt. Nếu chargeback đã được Finance đóng, thay đổi hồi tố cần adjustment entry hoặc quy trình reopen period có phê duyệt.

## Giải thích từng khoản chi phí

Một developer không chỉ cần biết service có chi phí 1.500 USD; họ cần biết số tiền đến từ đâu và cách tính. Explanation nên cho phép drill-down từ tổng hợp tới source line và policy.

### Thành phần của một cost explanation

Mỗi allocation line nên có:

- amount và currency;
- cost basis và billing period;
- source provider/account/invoice line reference;
- resource ID và service/team recipient;
- direct/shared/unallocated/adjustment class;
- usage quantity, unit và rate nếu có;
- allocation driver và consumer quantity;
- cost pool total và tỷ lệ phân bổ;
- discount/credit/commitment treatment;
- allocation policy ID/version;
- mapping version và effective date;
- thời điểm tính, run ID và reconciliation status.

### Ví dụ explanation

```text
Service: ledger-api / production
Period: 2026-11
Cost basis: amortized net cost (USD)

Direct database cost:                  $320.00
Shared Kubernetes node pool:          $480.00
  Pool total:                         $1,200.00
  Driver: CPU-hour
  ledger-api usage:                   4,000 / 10,000 CPU-hour
  Allocation share:                   40%
Shared observability ingestion:        $180.00
  Pool total:                           $600.00
  Driver: log ingest GB
  ledger-api usage:                    60 / 200 GB
  Allocation share:                   30%
Unallocated:                            $12.00
Total displayed allocation:           $992.00
```

Ví dụ số liệu minh họa. Explanation phải cho phép mở source reference, xem công thức và biết vì sao có 12 USD unallocated. Nếu amount là ước tính hoặc chưa đối soát, UI phải đánh dấu rõ.

### Explainable allocation API

Một API có thể cung cấp tổng hợp và drill-down:

```http
GET /v1/cost-allocations?serviceId=ledger-api&period=2026-11&basis=amortized-net
```

Response khái niệm:

```json
{
  "serviceId": "ledger-api",
  "period": "2026-11",
  "currency": "USD",
  "costBasis": "amortized-net",
  "allocationRunId": "alloc-2026-11-r3",
  "reconciliationStatus": "RECONCILED",
  "totals": {
    "direct": 320.00,
    "shared": 660.00,
    "unallocated": 12.00,
    "adjustments": 0.00,
    "total": 992.00
  },
  "explanationsUrl": "/v1/cost-allocations/alloc-2026-11-r3/lines?serviceId=ledger-api"
}
```

API cần có authorization theo service/team/cost center; source invoice detail có thể nhạy cảm và chỉ dành cho Finance/FinOps. Không trả toàn bộ account billing data cho mọi developer chỉ vì họ có quyền xem service cost.

## Unit economics và dữ liệu capacity

Cost allocation có giá trị hơn khi kết nối chi phí với sản lượng hoặc capability mà service cung cấp. Unit economics giúp so sánh cost theo đơn vị business/technical có ý nghĩa.

Ví dụ:

- cost per successful transaction;
- cost per active user;
- cost per API request;
- cost per GB-month stored;
- cost per build minute;
- cost per developer workspace-day;
- cost per message processed.

Không nên chọn mẫu số chỉ vì dễ lấy. `Cost per request` cần xác định request thành công hay tất cả request, có loại trừ health check không và lấy traffic từ nguồn nào. `Cost per transaction` cần thống nhất định nghĩa transaction nghiệp vụ, retry và duplicate.

### Công thức unit cost

`unit_cost = allocated_cost_for_scope / eligible_units_in_same_period`

Tử số và mẫu số phải cùng scope, period, currency và service boundary. Nếu cost tháng 11 được chia cho số transaction tháng 12, chỉ số sẽ sai. Nếu cost bao gồm shared platform nhưng transaction count chỉ đo một API endpoint, cần công bố phạm vi.

### Gắn cost với capacity

Cost data có thể kết hợp CPU/memory utilization, peak concurrency, storage growth, queue backlog và quota để giải thích:

- chi phí tăng vì usage tăng;
- chi phí tăng vì đơn giá hoặc region thay đổi;
- chi phí tăng vì capacity được reserve nhưng chưa dùng;
- chi phí tăng do retry, log volume hoặc data retention;
- cost per unit tăng dù traffic không đổi do efficiency giảm.

Capacity metric và billing metric không luôn cùng grain. CPU request trong Kubernetes không phải CPU usage thực tế; node-hour billing không bằng tổng CPU-hour của pod. Cần nêu cách chuyển từ resource meter sang allocation driver.

## Chính sách phân bổ và governance

Allocation policy là một phần của quản trị tài chính và platform product. Nó cần owner, version, effective date, approval, test và quy trình thay đổi.

### Nội dung của một policy

- cost pool và nguồn billing được áp dụng;
- recipient eligibility và exclusion;
- allocation dimension;
- driver, unit và source meter;
- cách xử lý missing data;
- cách tính discount, credit, commitment và adjustment;
- currency conversion và rounding;
- effective period;
- approval owner và review cadence;
- reconciliation tolerance;
- exception và dispute process.

### Ví dụ policy dạng YAML

```yaml
apiVersion: finops.platform.example/v1
kind: AllocationPolicy
metadata:
  id: shared-kubernetes-node-pool
  version: 3
spec:
  costPool:
    category: kubernetes-node-compute
    costBasis: amortized-net
    currency: USD
  recipients:
    dimensions: [serviceId, environment, ownerTeam]
    eligible: lifecycle == "active"
  driver:
    type: metered-consumption
    metric: cpu_core_hours
    source: cluster-usage-meter
  missingDriver:
    action: unallocated
    reasonCode: MISSING_USAGE_METER
  rounding:
    precision: 4
    residual: largest-fractional-remainder
  governance:
    owner: team:platform-finops
    effectiveFrom: "2026-11-01"
```

Đây là schema minh họa, không phải chuẩn bắt buộc. Policy thực tế cần được validate và test với sample data trước khi áp dụng cho kỳ tính phí.

### Version hóa policy

Khi driver thay đổi từ CPU-hour sang reserved capacity, kết quả phân bổ của các team có thể đổi đáng kể dù usage không đổi. Vì vậy:

- policy mới có version và effective date;
- chạy shadow calculation để so sánh kết quả;
- thông báo consumer và Finance;
- giữ policy cũ để tái tạo kỳ đã tính;
- ghi delta và lý do thay đổi;
- không sửa lịch sử đã chốt mà không có adjustment process.

Policy có thể được backtest trên các kỳ trước để đánh giá fairness và biến động. Tuy nhiên, backtest không đồng nghĩa được tự động áp dụng hồi tố.

### Dispute và correction

Team cần có cách đặt câu hỏi hoặc khiếu nại khoản phân bổ. Một dispute tốt gắn với allocation line ID, period, resource, driver, policy version và bằng chứng. FinOps/Platform owner kiểm tra mapping hoặc meter; Finance quyết định adjustment nếu ảnh hưởng kỳ đã chốt.

Không nên sửa số tiền thủ công trực tiếp trên dashboard. Correction cần adjustment record có actor, reason, approval, source reference và effective period.

## Chất lượng dữ liệu, bảo mật và quyền truy cập

Cost data có thể tiết lộ quy mô sản phẩm, hoạt động kinh doanh, mức sử dụng vendor và cấu trúc hạ tầng. Không phải mọi developer đều cần xem hóa đơn chi tiết hoặc chi phí của team khác.

### Data quality checks

- billing export có đủ account, period và line item;
- resource ID map được về inventory hoặc có reason unallocated;
- tag/label có giá trị hợp lệ và owner active;
- usage quantity có unit và không âm bất thường;
- currency và sign convention nhất quán;
- allocation ratio không âm và tổng theo pool bằng 100%;
- không có duplicate source line hoặc allocation line;
- source total và ledger total nằm trong reconciliation tolerance;
- mapping có hiệu lực đúng kỳ;
- dữ liệu trễ được gắn provisional/stale status.

### RBAC cho cost data

| Vai trò | Quyền phù hợp |
| --- | --- |
| Developer | Xem cost và usage của service/project mình có quyền truy cập |
| Service owner | Xem chi tiết allocation, resource và driver của service |
| Team lead | Xem tổng hợp các service thuộc team và budget status |
| Platform FinOps | Xem cross-team allocation, policy, mapping và reconciliation |
| Finance | Xem invoice/source line, cost basis, adjustment và chargeback export |
| Auditor | Read-only evidence, policy version, approval và history theo scope |

Quyền xem cost không tự động cấp quyền xem secret, billing account credential hoặc thông tin thương mại nhạy cảm. Cần field-level/data-scope control và audit export.

## Ví dụ end-to-end: phân bổ chi phí cho ledger-api

Trong kỳ tháng 11, `ledger-api` dùng database riêng, CPU trên Kubernetes node pool dùng chung và log ingestion của observability platform.

1. **Ingestion:** pipeline nhận billing line từ cloud provider, Kubernetes usage meter và observability billing export.
2. **Normalize:** SKU, unit, currency, period và cost basis được chuẩn hóa; source line ID được giữ lại.
3. **Resource mapping:** database resource map trực tiếp tới `ledger-api`; node pool và observability được nhận diện là shared cost pool.
4. **Ownership:** catalog xác nhận `payments-platform` là owner và `CC-4201` là cost center có hiệu lực trong kỳ.
5. **Direct allocation:** database cost 320 USD được gán trực tiếp cho `ledger-api`.
6. **Node pool allocation:** shared pool 1.200 USD được chia theo CPU-hour; `ledger-api` dùng 4.000 trên tổng 10.000 CPU-hour, nhận 480 USD.
7. **Observability allocation:** shared pool 600 USD được chia theo GB ingest; service dùng 60 trên tổng 200 GB, nhận 180 USD.
8. **Unallocated:** 12 USD chưa có resource mapping được giữ trong unallocated bucket với reason `UNKNOWN_RESOURCE`.
9. **Reconciliation:** tổng các allocation line được đối chiếu với normalized billing basis và Finance export; mọi sai lệch nằm trong tolerance đã duyệt.
10. **Publication:** IDP hiển thị tổng 992 USD, cost basis, period, policy version và link giải thích từng dòng.
11. **Optimization:** service owner thấy observability ingest tăng 30% so với kỳ trước và drill-down tới log category gây tăng volume.
12. **Correction:** nếu resource mapping được xác minh muộn, FinOps tạo allocation run mới hoặc adjustment theo quy trình, giữ kết quả cũ để audit.

Trong ví dụ này, 992 USD là tổng direct, shared và unallocated được hiển thị theo basis đã chọn. Khoản unallocated không được âm thầm chia cho `ledger-api`; người dùng có thể nhìn thấy lý do và trạng thái đối soát.

## Chỉ số đánh giá chất lượng cost allocation

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Coverage | Tỷ lệ cost được gán service/team/cost center | Mức độ bao phủ mapping |
| Unallocated | Amount và tỷ lệ unallocated theo tuổi | Khoản chưa giải thích và thời gian tồn đọng |
| Reconciliation | Chênh lệch ledger với source/finance export | Độ chính xác và khả năng đối soát |
| Freshness | Billing lag và last successful allocation run | Dữ liệu có đủ mới không |
| Driver quality | Tỷ lệ shared cost dùng metered driver so với proxy/fixed split | Mức độ phản ánh tiêu thụ thực tế |
| Explainability | Tỷ lệ allocation line có source, driver và policy version | Khả năng giải thích khoản phí |
| Policy | Số exception, policy age và overdue review | Chất lượng governance |
| Unit economics | Cost per transaction/request/build minute | Hiệu quả chi phí theo sản lượng |
| Forecast | Actual vs budget/forecast variance | Khả năng dự báo |
| Dispute | Số dispute, thời gian xử lý và correction rate | Mức độ tin cậy của consumer |

Không nên chỉ tối ưu tỷ lệ allocated bằng cách ép unallocated về 0. Một khoản được giữ đúng trong unallocated bucket có thể trung thực hơn một khoản được chia theo driver tùy tiện. Mục tiêu là giảm unallocated bằng cải thiện mapping và meter, đồng thời giữ phương pháp công bằng và giải thích được.

## Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ hiển thị tổng hóa đơn theo account | Team không biết service nào tạo chi phí | Resource mapping và allocation dimensions |
| Gán toàn bộ shared cost theo số team | Team nhỏ có thể trả quá nhiều, team lớn trả quá ít | Chọn driver phản ánh consumption hoặc benefit |
| Ép mọi khoản unallocated chia đều | Che giấu dữ liệu thiếu và phân bổ sai | Giữ reason-coded unallocated bucket |
| Dùng owner hiện tại cho toàn bộ lịch sử | Chi phí kỳ cũ bị gán sai team | Effective-dated mapping và history |
| Trộn list, unblended và amortized cost | Báo cáo không thể so sánh | Công bố cost basis và giữ source field |
| Trừ credit hai lần | Tổng phân bổ thấp hơn invoice | Versioned normalization và reconciliation |
| Làm tròn từng line quá sớm | Tổng không khớp cost pool | Giữ precision, residual policy rõ |
| Không tách usage và cost | Không giải thích được biến động giá/tiêu thụ | Lưu quantity, rate và amount |
| Đổi allocation driver âm thầm | Budget team biến động không giải thích | Policy version, effective date và shadow run |
| Không giữ source lineage | Không truy ngược được khoản phí | Source line ID, run ID và explanation |
| Cho mọi developer xem raw invoice | Lộ dữ liệu thương mại của team khác | RBAC và data scope |
| Sửa số liệu trực tiếp trên dashboard | Không có audit và khó tái tạo | Adjustment record có approval |

## Checklist triển khai dữ liệu phân bổ chi phí

Trước khi phát hành cost allocation trong IDP, platform/FinOps team nên xác nhận:

- source billing, usage meter và resource inventory được xác định;
- grain, stable IDs và source references được công bố;
- service, team, project, environment và cost center mapping có owner;
- ownership mapping có effective date và lịch sử;
- direct, shared, unallocated và adjustment được phân loại riêng;
- mỗi shared cost pool có allocation driver và rationale;
- cost basis (list/unblended/blended/amortized/net) được đặt tên rõ;
- discount, credit, commitment, tax, currency và rounding có quy tắc;
- allocation policy có version, effective date, approver và review cadence;
- unallocated bucket có reason code, owner và remediation target;
- ledger total đối soát được với source và Finance trong tolerance;
- reprocessing/backfill giữ lịch sử và ghi delta;
- explanation drill-down tới source line, resource, driver và policy;
- API/dashboard phân biệt provisional, reconciled và finalized data;
- RBAC bảo vệ billing detail và cross-team data;
- unit economics dùng numerator/denominator cùng scope và period;
- dashboard theo dõi coverage, unallocated, freshness, reconciliation và dispute.

Dữ liệu phân bổ chi phí có giá trị khi người dùng hiểu được nguồn, phép tính và trách nhiệm của từng khoản. Khi IDP kết nối billing với resource inventory và service catalog, dùng driver có lý do cho shared cost, giữ riêng unallocated, đối soát tổng và cung cấp lineage tới từng allocation line, developer có thể ra quyết định tối ưu dựa trên bằng chứng còn Finance có thể kiểm tra và tái tạo kết quả theo đúng policy đã áp dụng.
