# Hiển thị ước lượng và giới hạn trước khi người dùng yêu cầu tài nguyên

Khi developer chọn một profile database, runtime hoặc môi trường triển khai trong Internal Developer Platform (IDP), họ cần biết trước tài nguyên đó có thể tốn bao nhiêu và có đủ năng lực để cấp phát hay không. Nếu chi phí chỉ xuất hiện sau khi resource được tạo, nhóm có thể gặp hóa đơn vượt dự kiến. Nếu quota hoặc capacity chỉ được kiểm tra ở bước cuối, developer có thể mất thời gian cấu hình một request vốn không thể được đáp ứng.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Vì vậy, thông tin chi phí và giới hạn cần xuất hiện ngay trong bước chọn capability/profile và trước khi gửi request. Bài viết trình bày cách xây dựng cost estimate có giả định rõ ràng, phân biệt quota với capacity và budget, hiển thị giới hạn theo scope, kiểm tra tính khả dụng, thiết kế API/UI preflight, xử lý approval/reservation và đối chiếu estimate với chi phí thực tế sau khi cấp phát.

## 1. Vì sao phải hiển thị chi phí và giới hạn trước request?

IDP biến hạ tầng thành capability có thể tự phục vụ. Developer thường chọn một profile theo nhu cầu kỹ thuật: database nhỏ hay lớn, cluster namespace tiêu chuẩn hay hiệu năng cao, storage có backup hay không, hoặc môi trường staging/production. Những lựa chọn đó có tác động đến chi phí, quota, capacity và thời gian cấp phát.

Hiển thị trước giúp developer đưa ra quyết định phù hợp trước khi tạo tài nguyên. Nó cũng giảm request thất bại muộn, hạn chế tài nguyên dư thừa và giúp platform team điều tiết capacity theo kế hoạch.

### 1.1. Bốn câu hỏi cần trả lời trước khi gửi request

1. **Chi phí dự kiến là bao nhiêu?** Hiển thị đơn vị tiền tệ, chu kỳ, các thành phần tính phí và giả định sử dụng.
2. **Giới hạn nào áp dụng?** Cho biết quota, budget, policy limit và giới hạn theo project/team/environment.
3. **Tài nguyên có thể cấp ngay không?** Phân biệt quota còn nhưng provider/cluster không có capacity với trường hợp capacity có nhưng quota đã hết.
4. **Cần bước phê duyệt hoặc thay đổi nào?** Nêu rõ approval, tăng quota, chọn profile khác hoặc thời điểm có thể thử lại.

### 1.2. Lợi ích cho developer và platform team

| Đối tượng | Giá trị nhận được |
|---|---|
| Developer | So sánh profile, hiểu cost impact, tránh request không khả thi |
| Service owner | Dự báo chi phí theo service và environment, quản lý budget |
| Platform team | Điều tiết quota/capacity, giảm request lỗi và tài nguyên dư thừa |
| Finance/FinOps | Có cost allocation theo owner, service, project và tag |
| Security/governance | Kiểm soát tài nguyên nhạy cảm, region, tier và approval |

### 1.3. Thời điểm hiển thị

Thông tin nên xuất hiện ở ba điểm:

- **Khi khám phá capability:** cost range và các giới hạn cơ bản của từng profile.
- **Khi cấu hình request:** estimate được tính theo lựa chọn cụ thể, environment, region, retention và usage assumptions.
- **Ngay trước submit:** preflight kiểm tra lại quota/capacity, giá và policy freshness, rồi cho biết request có thể tiếp tục hay cần approval.

Estimate trước request là dữ liệu hỗ trợ quyết định. Nó không tự động là báo giá ràng buộc hoặc cam kết rằng provider chắc chắn cấp được tài nguyên.

## 2. Phân biệt cost estimate, quote và actual cost

Một giao diện đáng tin cần dùng đúng thuật ngữ. Nếu estimate bị trình bày như một mức giá chắc chắn, người dùng có thể hiểu sai trách nhiệm tài chính.

### 2.1. Ba loại số liệu

| Loại | Ý nghĩa | Độ chắc chắn |
|---|---|---|
| Estimate | Ước lượng dựa trên profile, pricing data và giả định usage tại thời điểm tính | Có sai số; không mặc định là cam kết giá |
| Quote/approved allocation | Mức giá hoặc allocation được xác nhận theo quy trình/hợp đồng cụ thể | Chỉ có hiệu lực theo điều kiện, thời hạn và phạm vi đã ghi |
| Actual cost | Chi phí được ghi nhận từ billing/usage data sau khi resource hoạt động | Có thể đến trễ và được điều chỉnh theo chu kỳ billing |

### 2.2. Estimate không phải actual cost

Estimate có thể dựa trên số giờ dự kiến, mức sử dụng trung bình, dung lượng storage, retention, network egress và các giả định khác. Actual cost phụ thuộc vào usage thật, thời gian tồn tại, discount, commitment, thuế, region và các khoản phí phát sinh.

Nên hiển thị nhãn `ước lượng`, thời điểm tính, khoảng thời gian và giả định. Khi actual data về, dashboard có thể so sánh estimate với actual và giải thích variance.

### 2.3. Khi nào cần quote chính thức?

Nếu tổ chức có price book nội bộ, hợp đồng committed spend hoặc chargeback rate được phê duyệt, IDP có thể hiển thị allocation rate theo chính sách. Nhưng cần phân biệt rate nội bộ với hóa đơn provider. Với yêu cầu mua sắm hoặc hợp đồng, quy trình quote/approval riêng có thể cần thiết.

### 2.4. Không tạo độ chính xác giả

Không nên hiển thị `$123.4567/tháng` khi dữ liệu chỉ là dự báo usage thô. Có thể hiển thị `khoảng 120–150 đơn vị tiền tệ/tháng` hoặc `ước lượng 135/tháng, chưa gồm egress vượt ngưỡng`, tùy độ tin cậy. Độ chi tiết phải tương xứng với chất lượng dữ liệu.

## 3. Xác định các thành phần tạo nên chi phí

Chi phí cloud/platform hiếm khi chỉ là giá của một instance. Một request có thể tạo nhiều resource và các khoản phí liên quan.

### 3.1. Nhóm chi phí phổ biến

| Nhóm | Ví dụ yếu tố tính phí |
|---|---|
| Compute | vCPU-hour, memory GiB-hour, node-hour, serverless invocation/duration |
| Storage | GB-month, IOPS, throughput, snapshot, backup retention |
| Database | Instance size, storage, I/O, replica, license, backup, connection tier |
| Network | Egress, inter-zone/inter-region traffic, NAT, load balancer, IP address |
| Platform services | Log ingestion, metrics cardinality, trace volume, queue requests |
| Security | KMS operations, secret versions, certificate issuance, scanning volume |
| Support/operations | Premium support, managed service tier, reserved capacity |
| One-time charges | Provisioning, migration, data transfer hoặc setup nếu provider áp dụng |

### 3.2. Fixed, variable và usage-based cost

- **Fixed/committed:** khoản phí theo tháng hoặc theo hợp đồng dù usage thấp.
- **Variable:** tăng theo thời gian chạy, dung lượng hoặc số lượng instance.
- **Usage-based:** phụ thuộc request, transaction, data processed, egress hoặc log volume.
- **One-time:** phát sinh khi tạo, chuyển dữ liệu hoặc thực hiện một hoạt động cụ thể.

Giao diện cần chỉ ra loại phí nào đã nằm trong estimate và loại nào phụ thuộc usage thực tế.

### 3.3. Shared cost và chi phí phân bổ

Một cluster hoặc platform service có thể phục vụ nhiều team. Chi phí shared có thể được phân bổ theo CPU/memory request, actual usage, số service, số request hoặc quy tắc nội bộ. IDP cần nêu phương pháp phân bổ để developer hiểu con số hiển thị.

Không nên cộng toàn bộ shared platform cost vào từng service như thể mỗi service sử dụng toàn bộ khoản đó. Có thể hiển thị `direct cost` và `allocated shared cost` riêng.

### 3.4. Chi phí theo vòng đời

Một resource có thể phát sinh phí sau khi workload dừng: disk, snapshot, IP, backup, reserved capacity hoặc log retention. Estimate cần xét cả thời gian tồn tại và cleanup policy, không chỉ thời điểm tạo resource.

### 3.5. Region, currency và tax

Giá có thể khác theo region, currency, billing account và thuế. Mọi estimate cần nêu currency và region. Nếu quy đổi tiền tệ, cần ghi nguồn/timestamp tỷ giá và tránh làm người dùng hiểu số quy đổi là giá billing chính thức.

## 4. Công thức ước lượng và giả định sử dụng

Một cost model cần minh bạch để có thể giải thích và kiểm tra. Ví dụ đơn giản:

\[
\text{Monthly estimate} = \sum_i (\text{unit rate}_i \times \text{estimated quantity}_i)
\]

Với compute tính theo giờ:

\[
\text{Compute cost} = \text{hourly rate} \times \text{instance count} \times \text{estimated hours}
\]

### 4.1. Ví dụ minh họa

Giả sử một profile database có các rate nội bộ giả định:

| Thành phần | Giả định | Rate giả định | Estimate tháng |
|---|---:|---:|---:|
| Database compute | 1 instance × 730 giờ | 0,12/instance-hour | 87,60 |
| Storage | 100 GB-month | 0,10/GB-month | 10,00 |
| Backup | 100 GB-month | 0,02/GB-month | 2,00 |
| Monitoring | 10 GB log ingestion | 0,50/GB | 5,00 |
| **Tổng** | | | **104,60** |

Đây là con số giả định để minh họa cách tính, không phải bảng giá của một cloud provider. Nếu workload chạy 24/7 và giữ database cả tháng, compute estimate dùng 730 giờ. Nếu chỉ chạy theo giờ làm việc, cần giả định khác và tính cả thời gian resource chưa được stop.

### 4.2. Hiển thị assumptions

Mỗi estimate nên cho biết:

- Số instance/replica và resource profile.
- Thời gian hoạt động dự kiến mỗi ngày/tháng.
- Storage provisioned và retention/backup.
- Request/transaction hoặc log volume giả định.
- Network egress hoặc data transfer assumptions.
- Region, currency và pricing catalog version.
- Discount/commitment đã tính hay chưa.
- Các khoản phí chưa bao gồm hoặc có thể biến động.

### 4.3. Dùng khoảng ước lượng khi usage chưa rõ

Nếu chưa biết traffic hoặc data volume, có thể tính low/base/high scenarios. Ví dụ, storage 50/100/250 GB hoặc log ingestion 5/10/30 GB. Khoảng ước lượng giúp người dùng thấy yếu tố nào tác động lớn nhất và chọn profile phù hợp.

### 4.4. Confidence và freshness

Estimate có thể gắn mức confidence dựa trên độ mới của pricing data, chất lượng usage history và độ đầy đủ của request parameters. Nếu price catalog cũ hoặc thiếu usage assumptions, giao diện nên báo `estimate stale` hoặc `low confidence` và yêu cầu tính lại.

## 5. Phân biệt quota, budget, capacity và policy limit

Những khái niệm này liên quan nhưng trả lời các câu hỏi khác nhau. Dùng chung một thông báo “đã hết giới hạn” sẽ khiến developer khó biết cần làm gì.

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Quota | Team/project được phép sử dụng tối đa bao nhiêu? | 20 vCPU, 2 database, 500 GB storage |
| Budget | Mức chi tiêu được phân bổ hoặc ngưỡng cảnh báo là bao nhiêu? | 1.000 đơn vị tiền tệ/tháng |
| Capacity | Hệ thống/provider hiện có đủ tài nguyên để cấp không? | Cluster còn 8 vCPU allocatable |
| Policy limit | Quy tắc nào giới hạn request? | Production database phải bật backup, region được phép |
| Rate limit | Request được gửi với tốc độ nào? | 10 provisioning requests/phút |
| Reservation | Năng lực nào đã được giữ trước cho một consumer? | 4 vCPU dành cho team A trong cửa sổ triển khai |

### 5.1. Quota không bảo đảm capacity

Team có thể còn quota 4 vCPU nhưng cluster không còn node capacity. Khi đó request vẫn không thể cấp ngay. Ngược lại, cluster còn capacity nhưng team đã dùng hết quota thì request cũng bị từ chối.

### 5.2. Budget không phải quota kỹ thuật

Budget có thể là ngưỡng tài chính mềm hoặc hard cap theo policy. Một request có thể nằm trong quota CPU nhưng vượt budget dự kiến. IDP cần cho biết budget còn bao nhiêu, estimate mới ảnh hưởng thế nào và có cần approval hay không.

### 5.3. Policy limit có thể không liên quan đến tiền

Ví dụ production resource bắt buộc có backup, encryption, region allowlist hoặc minimum redundancy. Request có thể đủ quota và capacity nhưng vẫn không hợp lệ theo policy.

### 5.4. Hiển thị từng lý do riêng

Thay vì `Request rejected: limit exceeded`, hãy trả về loại giới hạn, scope, mức hiện tại, mức yêu cầu, mức còn lại và hành động có thể thực hiện. Không tiết lộ dữ liệu quota của team khác.

## 6. Mô hình hóa quota và scope

Quota phải có owner, scope, đơn vị, thời điểm reset và cơ chế cấp thêm. Một con số không có scope sẽ gây hiểu nhầm.

### 6.1. Các scope thường gặp

- Organization/account.
- Business unit hoặc department.
- Team/owner group.
- Project/product.
- Service.
- Environment (development/staging/production).
- Region/zone/cluster.
- Resource type/profile.

### 6.2. Ví dụ quota record

```yaml
apiVersion: platform.example.io/v1
kind: ResourceQuota
metadata:
  quotaId: team-order-prod
  owner: team-order-platform
spec:
  scope:
    project: commerce
    environment: production
    region: ap-southeast-1
  limits:
    cpu: 40
    memoryGiB: 160
    databaseInstances: 4
    storageGiB: 2000
    monthlyBudget: 2500
  usage:
    cpu: 28
    memoryGiB: 112
    databaseInstances: 3
    storageGiB: 1450
    forecastMonthlyCost: 1980
  resetPolicy:
    budgetPeriod: calendar-month
```

Ví dụ chỉ minh họa cấu trúc. Quota kỹ thuật và budget tài chính có thể được quản lý bởi các hệ thống khác nhau; không nên giả định mọi trường được reset cùng lúc.

### 6.3. Effective quota khi có nhiều cấp

Một service có thể chịu giới hạn đồng thời từ organization, team, project và environment. Effective limit thường là giới hạn chặt nhất trong các scope áp dụng, có thể cộng thêm ngoại lệ được phê duyệt. API cần giải thích giới hạn nào đang chặn request.

### 6.4. Quota burst và reset

Một số quota có thể được dùng theo burst, một số reset theo ngày/tháng, một số là tổng resource đang tồn tại. Cần nêu rõ `period`, `resetAt`, `hard/soft` và cách tính usage. Không hiển thị “còn 10” nếu người dùng không biết đó là 10 request/phút hay 10 instance đang tồn tại.

## 7. Đánh giá capacity và khả năng cấp phát

Capacity là năng lực thực tế có thể cấp trong failure domain và thời điểm cụ thể. Nó thay đổi theo workload, autoscaling, maintenance, reservation và provider availability.

### 7.1. Capacity dimensions

- CPU allocatable/requestable.
- Memory allocatable/requestable.
- Storage class, throughput và IOPS.
- IP address, subnet và network bandwidth.
- Database instance slots, connection limits và replica capacity.
- GPU/accelerator hoặc loại node chuyên biệt.
- Provider regional quota/service limit.
- Queue/worker capacity cho control-plane operation.
- Availability zone và redundancy requirement.

### 7.2. Requested, allocatable và available

Trong cluster, tổng CPU node không đồng nghĩa CPU còn có thể cấp. Cần trừ system reservation, daemon overhead, existing requests và safety headroom. Tương tự storage, cần phân biệt raw capacity, provisioned capacity và free capacity.

### 7.3. Headroom và overcommit

Platform team có thể overcommit CPU theo workload profile nhưng thường phải thận trọng hơn với memory và storage. Headroom là phần capacity giữ lại để hấp thụ burst, failover hoặc node maintenance. Estimate nên tính theo resource request/limit và policy thực tế, không dựa vào con số tài nguyên vật lý thô.

### 7.4. Capacity theo failure domain

Một request yêu cầu replica ở ba zone có thể không khả thi dù tổng cluster capacity đủ, vì một zone không còn chỗ. Preflight cần xét placement constraints, anti-affinity, topology spread và redundancy requirement.

### 7.5. Capacity là snapshot có thời hạn

Kết quả capacity check tại thời điểm T có thể không còn đúng khi request khác được cấp trước. Nếu muốn cam kết slot, cần reservation/lease. Nếu chỉ là estimate, hãy nêu `checkedAt` và kiểm tra lại lúc submit.

## 8. Thiết kế resource profile để developer dễ so sánh

Resource profile đóng gói cấu hình kỹ thuật, guardrail và cost model thành lựa chọn dễ hiểu. Profile tốt giúp developer chọn theo workload thay vì tự nhập từng thông số khó đánh giá.

### 8.1. Ví dụ profile

| Profile | Use case | Resource envelope | Cost class | Giới hạn/đặc tính |
|---|---|---|---|---|
| `dev-small` | Local/integration, tải thấp | 1 vCPU, 2 GiB RAM, 20 GiB storage | Low | Không HA, TTL mặc định |
| `staging-standard` | Kiểm thử gần production | 2 vCPU, 4 GiB RAM, 100 GiB storage | Medium | Backup theo lịch, quota team |
| `production-ha` | Dịch vụ quan trọng | 4 vCPU, 16 GiB RAM, 200 GiB storage, multi-zone | High | HA, backup, monitoring và approval |

Các thông số chỉ minh họa. Profile thực tế phải dựa trên benchmark, capacity, provider price và policy nội bộ.

### 8.2. Profile cần version

Khi thay CPU, memory, backup retention hoặc cost assumptions, profile mới nên có version. Request cũ cần giữ reference đến version đã chọn để audit và đối chiếu estimate.

### 8.3. Hiển thị sự khác biệt có ý nghĩa

UI nên nêu điểm khác biệt: redundancy, backup, retention, performance tier, expected cost range, quota consumption và approval requirement. Không bắt developer phải đọc YAML để hiểu vì sao `production-ha` đắt hơn `dev-small`.

### 8.4. Khuyến nghị profile dựa trên workload

IDP có thể gợi ý profile dựa trên traffic, data volume, latency target và criticality. Gợi ý phải giải thích input và giả định, đồng thời cho phép developer xem lại lựa chọn. Không tự động nâng lên profile đắt hơn mà không thông báo.

## 9. Preflight estimate trước khi gửi request

Preflight là bước tính toán và kiểm tra request trước khi tạo external side effect. Nó kết hợp cost model, quota, capacity và policy để trả lời developer có thể tiếp tục không.

### 9.1. Đầu vào preflight

- Service/project/team và environment.
- Resource type/profile/version.
- Region/zone và redundancy requirement.
- Usage assumptions: hours, storage, requests, egress, retention.
- Existing usage và quota scope.
- Current budget/forecast.
- Provider/cluster capacity snapshot.
- Pricing catalog và policy version.

### 9.2. Đầu ra preflight

- Cost estimate và breakdown theo component.
- Currency, period, assumptions và exclusions.
- Quota usage before/after và remaining.
- Capacity result và failure domain constraints.
- Budget impact và approval requirement.
- Policy decision và reason codes.
- Estimate ID, `checkedAt`, `expiresAt` và data version.
- Alternatives hoặc hành động tiếp theo.

### 9.3. API minh họa

```http
POST /api/v1/resource-estimates
Content-Type: application/json
```

```json
{
  "serviceId": "orders-api",
  "ownerTeam": "team-order-platform",
  "environment": "production",
  "region": "ap-southeast-1",
  "profile": {
    "id": "database-ha",
    "version": "2.3.0"
  },
  "usage": {
    "hoursPerMonth": 730,
    "storageGiB": 200,
    "backupRetentionDays": 14,
    "estimatedMonthlyEgressGiB": 50
  }
}
```

Response minh họa:

```json
{
  "estimateId": "est-2026-1042",
  "status": "requires_approval",
  "cost": {
    "currency": "USD",
    "period": "monthly",
    "low": 180,
    "expected": 220,
    "high": 290,
    "pricingVersion": "2026-12-01"
  },
  "quota": {
    "requested": {"databaseInstances": 1, "storageGiB": 200},
    "remainingAfterRequest": {"databaseInstances": 0, "storageGiB": 350}
  },
  "capacity": {
    "status": "available_with_constraints",
    "checkedAt": "2026-12-01T08:00:00Z"
  },
  "approval": {
    "required": true,
    "reason": "monthly_budget_threshold"
  },
  "expiresAt": "2026-12-01T08:10:00Z"
}
```

Các giá trị chỉ là ví dụ, không phải giá thực tế. Response cần giải thích estimate range và constraint; client không được tự suy ra approval đã hoàn tất từ `requires_approval`.

### 9.4. Estimate ID và revalidation

Khi user submit, server cần kiểm tra estimate ID còn hiệu lực, request payload có khớp, policy/pricing version còn phù hợp và quota/capacity chưa thay đổi đáng kể. Nếu đã stale, trả estimate mới và yêu cầu user xác nhận lại khi cost hoặc constraint thay đổi quan trọng.

## 10. Hiển thị kết quả trong giao diện self-service

UI cần giúp người dùng hiểu chi phí và giới hạn mà không phải rời khỏi luồng tạo resource.

### 10.1. Thông tin trên thẻ profile

Mỗi profile có thể hiển thị:

- Cost range theo tháng hoặc theo giờ.
- Cost class nếu chưa đủ dữ liệu để đưa ra số cụ thể.
- CPU, memory, storage và redundancy.
- Quota consumption dự kiến.
- Capacity availability và thời điểm kiểm tra.
- Approval requirement.
- Những phí chưa bao gồm.

### 10.2. Breakdown và assumptions

Người dùng nên mở rộng được breakdown compute, storage, backup, network và platform charges. Các giả định cần hiển thị gần estimate, không giấu trong tài liệu riêng.

### 10.3. Hiển thị giới hạn còn lại

Ví dụ:

```text
Production database quota
Đang dùng: 3 / 4 instances
Request này: +1 instance
Sau request: 4 / 4 instances
Trạng thái: Đạt quota, không còn slot cho request tiếp theo
```

Nếu capacity không đủ:

```text
Cluster capacity
Request cần: 4 vCPU và 16 GiB RAM
Capacity khả dụng tại thời điểm kiểm tra: 2 vCPU và 8 GiB RAM
Trạng thái: Chưa thể cấp phát
Gợi ý: Chọn profile nhỏ hơn hoặc thử lại sau khi capacity được bổ sung
```

### 10.4. Không hiển thị thông tin của team khác

UI chỉ nên hiển thị quota/budget trong scope mà actor được phép xem. Thông tin tổng capacity của cluster hoặc quota của nhóm khác có thể nhạy cảm. Có thể trả thông báo tổng quát về availability mà không tiết lộ tenant data.

### 10.5. Accessibility và đơn vị

Ghi rõ currency, thời gian, đơn vị CPU, memory, storage và reset period. Không dùng màu sắc làm tín hiệu duy nhất; cần text như `đủ`, `sắp chạm ngưỡng`, `cần approval` hoặc `không khả dụng`.

## 11. Approval, budget threshold và quota increase

Không phải request nào cũng cần approval. Policy có thể tự động cho phép request trong quota/budget, yêu cầu approval khi vượt ngưỡng mềm hoặc từ chối khi vi phạm hard limit.

### 11.1. Các loại ngưỡng

- **Warning threshold:** thông báo khi forecast hoặc usage tiến gần budget.
- **Approval threshold:** cần owner/manager phê duyệt trước khi tạo.
- **Hard limit:** không được vượt nếu chưa có quota/budget change hợp lệ.
- **Emergency exception:** quy trình đặc biệt có owner, lý do, thời hạn và audit.

### 11.2. Quy trình approval

1. Preflight xác định request vượt threshold.
2. IDP tạo approval request kèm estimate, breakdown, scope và impact.
3. Approver xác thực và kiểm tra quyền.
4. Approver chấp nhận, từ chối hoặc yêu cầu profile/usage khác.
5. Approval được gắn với request, estimate version và expiry.
6. Khi submit, hệ thống revalidate quota/capacity và approval validity.

### 11.3. Quota increase

Nếu quota không đủ, IDP có thể cung cấp workflow yêu cầu tăng quota. Request cần nêu resource type, scope, mức hiện tại, mức mong muốn, lý do, duration và cost impact. Tăng quota không đồng nghĩa provider capacity đã sẵn sàng.

### 11.4. Approval không đóng băng giá hoặc capacity

Giá và capacity có thể thay đổi trong lúc chờ approval. Khi approval hoàn tất, IDP cần tính lại estimate và capacity. Nếu thay đổi vượt ngưỡng được chấp nhận, yêu cầu xác nhận lại hoặc xin approval mới.

## 12. Reservation và race condition giữa estimate với provisioning

Preflight chỉ quan sát snapshot. Hai developer có thể cùng thấy còn một database slot và cùng submit. Nếu không có reservation hoặc atomic quota check, cả hai request có thể vượt giới hạn.

### 12.1. Kiểm tra lại khi submit

Ngay trước khi tạo external resource, server phải thực hiện quota/capacity validation theo cơ chế có tính nhất quán. Không tin kết quả preflight từ client hoặc chỉ kiểm tra UI.

### 12.2. Reservation/lease

Với capacity khan hiếm hoặc operation kéo dài, IDP có thể tạo reservation có TTL. Reservation giữ một phần quota/capacity trong khoảng thời gian ngắn để request hoàn tất. Nếu user không submit hoặc operation thất bại, reservation được giải phóng.

### 12.3. Reservation state

Các trạng thái có thể gồm `held`, `consumed`, `expired`, `released` và `failed`. Mỗi reservation cần owner, scope, quantity, createdAt, expiresAt và liên kết với operation.

### 12.4. Atomicity và idempotency

Quota consumption cần được ghi nhận một cách atomic hoặc có cơ chế reconcile. Request retry với cùng idempotency key không được consume quota hai lần. Khi provider tạo resource thành công nhưng catalog update thất bại, quota usage phải được đối chiếu với resource thực tế.

### 12.5. Không giữ reservation quá lâu

Reservation có thể làm capacity bị giữ dù người dùng không còn nhu cầu. TTL, auto-release và cảnh báo cần phù hợp với thời gian approval/provisioning. Với resource đắt hoặc khan hiếm, có thể cần revalidate khi lease gần hết hạn.

## 13. Forecast, scenario và capacity planning

Estimate tại thời điểm request giúp chọn resource. Forecast giúp team và platform owner lập kế hoạch theo thời gian.

### 13.1. Forecast theo service/team

Forecast có thể tổng hợp:

- Existing resources và actual usage.
- Planned requests và approved reservations.
- Expected growth theo traffic/data.
- Scheduled scale events.
- Resource retirement và TTL cleanup.
- Shared platform cost allocation.
- Pricing change và commitment expiry.

### 13.2. Scenario planning

Có thể cho phép so sánh:

- Base: usage dự kiến hiện tại.
- Growth: traffic hoặc storage tăng theo tỷ lệ giả định.
- Peak: tải cao theo mùa hoặc campaign.
- Efficiency: rightsizing, autoscaling hoặc giảm retention.

Mỗi scenario cần lưu giả định và thời điểm dữ liệu. Không cộng đồng thời các scenario loại trừ lẫn nhau vào cùng một forecast.

### 13.3. Headroom planning

Platform team cần xác định headroom theo cluster, region, database tier, IP pool và worker capacity. Nếu capacity gần ngưỡng, IDP có thể hiển thị `limited` và đề xuất region/profile khác đã được policy cho phép.

### 13.4. Forecast không thay thế quota enforcement

Forecast là dự báo; quota là giới hạn thực thi. Dù forecast còn thấp, request vẫn phải qua quota/policy check. Ngược lại, budget có thể được điều chỉnh theo forecast nhưng cần approval.

## 14. Theo dõi actual cost và variance sau provisioning

Sau khi resource được tạo, IDP nên liên kết estimate với actual usage/billing để cải thiện cost model và cung cấp feedback cho service owner.

### 14.1. Cost allocation tags

Resource nên có tags/labels như:

- `serviceId`
- `ownerTeam`
- `project`
- `environment`
- `costCenter`
- `resourceProfile`
- `managedBy=idp`

Tag schema cần thống nhất và được provider adapter áp dụng nhất quán. Nếu resource không hỗ trợ tag, cần mapping thay thế trong catalog hoặc billing integration.

### 14.2. So sánh estimate và actual

Variance có thể tính:

\[
\text{Variance} = \text{Actual cost} - \text{Estimated cost}
\]

\[
\text{Variance \%} = \frac{\text{Actual} - \text{Estimate}}{\text{Estimate}} \times 100\%
\]

Nên so sánh cùng kỳ và cùng phạm vi. Actual billing có thể trễ hoặc điều chỉnh; cần hiển thị billing data timestamp và trạng thái provisional/final.

### 14.3. Giải thích variance

Các nguyên nhân thường gặp:

- Resource chạy lâu hơn giả định.
- Storage/backup/log volume tăng.
- Egress hoặc inter-region traffic cao.
- Autoscaling tạo thêm instance.
- Discount/commitment chưa được tính hoặc thay đổi.
- Resource phụ trợ không được gắn tag.
- Shared cost allocation khác giả định.

### 14.4. Feedback vào estimate model

Platform/FinOps team có thể dùng actual usage để cải thiện default assumptions và profile recommendation. Cần tránh tự động thay đổi estimate model mà không version hóa; nếu thay đổi rate hoặc methodology, giữ lịch sử để giải thích estimate cũ.

## 15. Alert và hành động khi gần chạm giới hạn

Thông tin pre-request nên tiếp tục có giá trị sau khi resource được tạo. Khi usage tăng, IDP cần cảnh báo và đề xuất hành động phù hợp.

### 15.1. Alert theo quota/budget/capacity

- Budget forecast vượt warning threshold.
- Actual spend gần hard cap.
- CPU/memory/storage quota gần đầy.
- Regional capacity hoặc provider quota sắp chạm giới hạn.
- Reservation hết hạn nhưng chưa được consume.
- Resource không có owner/cost tags.
- Idle resource kéo dài hoặc vượt TTL.

### 15.2. Hành động đề xuất

- Rightsize profile.
- Tăng quota qua approval.
- Chọn region hoặc tier khác.
- Bật autoscaling với giới hạn rõ.
- Giảm retention hoặc log volume nếu policy cho phép.
- Tắt hoặc decommission resource không còn dùng.
- Điều chỉnh budget/forecast theo owner.

Không tự động giảm capacity production chỉ vì budget threshold nếu hành động đó có thể vi phạm SLO hoặc gây mất dữ liệu. Cost optimization cần guardrail và owner approval phù hợp.

### 15.3. Alert phải nêu scope và next action

Alert `budget high` cần cho biết service/team, period, actual, forecast, threshold, data freshness và người chịu trách nhiệm. Alert capacity cần nêu resource type, region/cluster, request bị ảnh hưởng và alternative được phép.

## 16. Ví dụ end-to-end: ước lượng PostgreSQL trước khi tạo orders-api

Giả sử developer muốn tạo PostgreSQL cho `orders-api` ở production. Họ chọn profile `database-ha`, region cụ thể, 200 GiB storage, backup retention 14 ngày và dự kiến chạy liên tục.

### 16.1. Hiển thị profile và cost estimate

IDP hiển thị estimate theo tháng gồm compute, storage, backup, monitoring và network assumptions. Giao diện cho biết estimate range, currency, pricing version, giờ hoạt động giả định và phí chưa bao gồm.

### 16.2. Kiểm tra quota

Team có quota bốn production database instances và hiện đang dùng ba. Request này tiêu thụ slot cuối cùng. Storage quota còn 350 GiB; request cần 200 GiB. IDP cho biết quota đạt nhưng sau request sẽ không còn slot database.

### 16.3. Kiểm tra capacity

Provider/cluster capacity hiện đáp ứng profile multi-zone. Kết quả được đánh dấu theo snapshot timestamp và có thời hạn ngắn. Nếu một zone mất capacity trước khi submit, preflight phải chạy lại.

### 16.4. Kiểm tra budget và approval

Forecast monthly cost của team đang gần approval threshold. Estimate mới vượt ngưỡng nên IDP tạo approval request cho service owner/cost owner. Request hiển thị breakdown, expected/high estimate và alternatives như profile nhỏ hơn.

### 16.5. Submit và reservation

Sau approval, IDP revalidate pricing, quota, capacity và policy. Nếu vẫn hợp lệ, hệ thống tạo reservation ngắn hạn hoặc consume quota atomic, sau đó tạo operation provisioning. Nếu estimate tăng đáng kể hoặc capacity đã hết, developer được yêu cầu xác nhận lại hoặc chọn phương án khác.

### 16.6. Provisioning và actual cost

Database được tạo, catalog lưu resource ID, owner và cost allocation tags. Billing integration bắt đầu ghi nhận actual cost. Dashboard liên kết estimate ID với resource để so sánh forecast/actual trong kỳ.

### 16.7. Khi decommission

Khi service không còn cần database, workflow kiểm tra retention, backup, dependency và approval trước khi xóa. Sau khi provider xác nhận deletion, quota được giải phóng và forecast cập nhật. Backup hoặc snapshot còn retention vẫn có thể phát sinh chi phí; UI cần thể hiện điều đó.

## 17. Những sai lầm thường gặp

- **Hiển thị một con số không có giả định:** developer hiểu estimate như giá chắc chắn. Nêu period, currency, usage assumptions và exclusions.
- **Coi quota là capacity:** request có quota nhưng không có chỗ cấp. Kiểm tra hai khái niệm riêng.
- **Coi budget là hard limit:** có thể chặn nhầm hoặc cho phép vượt ngoài policy. Phân biệt warning, approval và hard cap.
- **Chỉ tính compute:** bỏ qua storage, backup, egress, logging và shared cost. Dùng cost breakdown theo resource graph.
- **Dùng giá cũ:** estimate không phản ánh rate hiện tại. Version hóa pricing catalog và đặt TTL.
- **Không xét region/failure domain:** tổng capacity đủ nhưng placement không đáp ứng HA. Kiểm tra zone/topology constraints.
- **Không revalidate lúc submit:** preflight snapshot đã stale. Kiểm tra lại quota/capacity/policy trước side effect.
- **Không có reservation hoặc atomic quota consumption:** request đồng thời vượt quota. Dùng reservation/lease hoặc transaction phù hợp.
- **Reservation không có TTL:** capacity bị giữ vô hạn. Auto-release và cảnh báo.
- **Không liên kết estimate với actual:** không học được sai số. Gắn estimate ID với resource và billing data.
- **Không hiển thị phí sau khi xóa resource:** snapshot/backup vẫn phát sinh cost. Mô hình hóa lifecycle cost.
- **Tự động rightsizing không xét SLO:** tiết kiệm chi phí nhưng làm service suy giảm. Có guardrail và owner approval.
- **Tiết lộ quota của team khác:** gây lộ thông tin nội bộ. Enforce authorization theo scope.
- **Không version hóa profile:** không giải thích được request cũ dùng cấu hình nào. Gắn profile version vào operation.

## 18. Checklist hiển thị ước lượng và giới hạn trước request

Trước khi công bố một capability self-service, hãy xác nhận:

- [ ] Estimate được gắn nhãn rõ và phân biệt với quote/actual cost.
- [ ] Currency, billing period, region và pricing catalog version được hiển thị.
- [ ] Cost breakdown gồm compute, storage, backup, network và platform charges liên quan.
- [ ] Assumptions về hours, usage, retention, egress và discount được công bố.
- [ ] Estimate range/confidence phản ánh chất lượng dữ liệu, không tạo độ chính xác giả.
- [ ] Resource profile có version và mô tả khác biệt về cost/capacity/policy.
- [ ] Quota, budget, capacity, policy limit và rate limit được phân biệt.
- [ ] Scope và reset period của từng quota được nêu rõ.
- [ ] Capacity check xét allocatable, headroom, region/zone và placement constraints.
- [ ] Preflight trả estimate ID, timestamp, expiry và data/policy version.
- [ ] UI hiển thị giới hạn còn lại, lý do bị chặn và next action.
- [ ] API kiểm tra authorization; không tiết lộ quota/budget của tenant khác.
- [ ] Approval có risk/cost context, owner, audit và expiry.
- [ ] Submit revalidate estimate, quota, budget, capacity và policy.
- [ ] Reservation/lease có TTL, owner, state và auto-release.
- [ ] Idempotency ngăn retry consume quota hoặc tạo resource hai lần.
- [ ] Resource có cost allocation tags/metadata và liên kết estimate.
- [ ] Actual cost và variance được đối chiếu với estimate theo cùng kỳ.
- [ ] Alert theo budget, quota, capacity, reservation và idle resources có owner.
- [ ] Decommission tính đến backup/snapshot/retention còn phát sinh phí.
- [ ] Metrics đo estimate accuracy, request rejection, capacity utilization và cost variance.

Hiển thị ước lượng và giới hạn trước khi người dùng yêu cầu tài nguyên giúp IDP đưa ra quyết định tự phục vụ có thông tin. Estimate cần nêu giả định và độ mới; quota, budget, capacity và policy limit cần được giải thích riêng; preflight cần kiểm tra lại điều kiện ngay trước khi tạo resource. Khi profile có version, approval có thẩm quyền, reservation có TTL và actual cost được liên kết ngược với estimate, developer hiểu rõ tác động của lựa chọn còn platform team có thể điều tiết năng lực và chi phí mà vẫn bảo vệ trải nghiệm vận hành.
