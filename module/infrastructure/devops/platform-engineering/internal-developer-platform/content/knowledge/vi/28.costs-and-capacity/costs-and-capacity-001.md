# Liên kết chi phí hạ tầng với dịch vụ, môi trường và chủ sở hữu

## Chi phí chỉ hữu ích khi biết dịch vụ nào tạo ra và ai chịu trách nhiệm

Internal Developer Platform (IDP) giúp nhiều nhóm tự tạo service, workspace, database, queue, storage, pipeline và môi trường triển khai. Khi số lượng workload tăng, hóa đơn cloud hoặc Kubernetes thường chỉ cho biết chi phí theo account, project, cluster hay loại tài nguyên. Các con số đó chưa trả lời được câu hỏi mà product owner và engineering manager cần: dịch vụ nào đang tiêu thụ chi phí, chi phí thuộc môi trường nào, nhóm nào chịu trách nhiệm và đơn vị nghiệp vụ nhận được giá trị gì?

Liên kết chi phí hạ tầng (infrastructure cost attribution) là quá trình gắn chi phí phát sinh với service, environment, tenant, product và owner theo quy tắc nhất quán. Kết quả giúp Platform và các nhóm phát triển hiểu mức tiêu thụ, lập ngân sách, phát hiện lãng phí, dự báo capacity và lựa chọn cách tối ưu phù hợp.

Một hóa đơn được phân bổ sai có thể dẫn tới quyết định sai. Nếu toàn bộ chi phí cluster dùng chung bị tính cho một team, team đó có thể thu hẹp workload cần thiết. Nếu chi phí không có owner, tài nguyên bị bỏ quên có thể tồn tại lâu dài. Nếu môi trường preview không được gắn nhãn và tự động hết hạn, chi phí thử nghiệm có thể tăng mà không ai nhận ra.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, service catalog cung cấp service identity và ownership; resource inventory cho biết tài nguyên thực tế; cloud billing và Kubernetes usage cung cấp dữ liệu tiêu thụ; cost allocation engine áp dụng quy tắc phân bổ; Portal hiển thị showback hoặc chargeback. Các hệ thống cần dùng chung định danh và mốc thời gian để tạo ra số liệu có thể đối chiếu.

Một mô hình cost attribution cần trả lời:

- Chi phí nào có thể gắn trực tiếp với service và chi phí nào phải phân bổ?
- Service chạy trong nhiều environment được tách chi phí ra sao?
- Resource dùng chung được chia theo usage, capacity hay quy tắc cố định?
- Ai là owner của service, tenant, product và cost center?
- Chi phí được tính theo giá niêm yết, giá thực trả hay giá sau discount/commitment?
- Làm thế nào xử lý tài nguyên thiếu metadata, shared cost và idle capacity?
- Số liệu có thể đối chiếu với hóa đơn gốc và được truy vết về nguồn không?

## Phân biệt cost attribution, showback và chargeback

Ba khái niệm thường được sử dụng cùng nhau nhưng có mục đích khác nhau:

| Khái niệm | Ý nghĩa | Kết quả |
|---|---|---|
| Cost attribution | Xác định chi phí phát sinh liên quan tới service, environment, tenant hoặc owner nào | Dữ liệu chi phí đã được gắn chiều phân tích |
| Showback | Hiển thị chi phí cho nhóm sử dụng để họ hiểu và quản lý tiêu thụ | Báo cáo minh bạch, không nhất thiết chuyển ngân sách |
| Chargeback | Phân bổ chi phí vào ngân sách, cost center hoặc đơn vị tài chính chịu trách nhiệm | Số liệu phục vụ hạch toán nội bộ |

Cost attribution là nền tảng dữ liệu. Showback và chargeback là cách tổ chức sử dụng dữ liệu đó. Một tổ chức có thể bắt đầu bằng showback để cải thiện chất lượng metadata và thói quen theo dõi trước khi áp dụng chargeback.

### Không đồng nhất owner kỹ thuật với cost owner

Service owner chịu trách nhiệm về độ tin cậy, thay đổi và vận hành service. Cost owner chịu trách nhiệm về ngân sách hoặc phân bổ chi phí. Hai vai trò có thể cùng thuộc một team nhưng không phải lúc nào cũng vậy.

Ví dụ, team-orders sở hữu orders-api, product-commerce chịu ngân sách sản phẩm, còn Platform chịu chi phí cluster và observability dùng chung. Cost report cần thể hiện rõ các vai trò này thay vì gán mọi khoản cho một owner duy nhất.

Các thuộc tính nên được phân biệt:

- Service ID: định danh dịch vụ.
- Environment: development, test, staging, production hoặc preview.
- Tenant ID: phạm vi quản lý và chính sách tenancy.
- Product ID: sản phẩm hoặc miền nghiệp vụ.
- Owner team ID: nhóm chịu trách nhiệm kỹ thuật.
- Cost center hoặc budget owner: đơn vị tài chính chịu trách nhiệm.
- Resource ID: tài nguyên thực tế phát sinh chi phí.

### Chi phí không đồng nghĩa với usage

Usage mô tả mức tiêu thụ như vCPU-hour, GB-month, request hoặc network bytes. Cost là giá trị tiền tệ sau khi áp dụng đơn giá, discount, commitment, credit, thuế hoặc quy tắc phân bổ.

Một service có usage cao chưa chắc có cost cao nếu dùng loại tài nguyên rẻ hoặc được hưởng commitment discount. Một service có usage thấp có thể vẫn có cost đáng kể do database provisioned, load balancer, IP, license hoặc minimum capacity.

Vì vậy, nên lưu cả usage và cost, cùng đơn vị đo, giá áp dụng và nguồn dữ liệu.

## Xây dựng mô hình định danh chi phí

### Dùng service catalog làm nguồn ownership

Service catalog cần có định danh ổn định và metadata đủ để liên kết với resource inventory:

- Service ID không phụ thuộc tên hiển thị.
- Owner team và owner contact.
- Product, system và tenant.
- Lifecycle: active, experimental, retiring hoặc archived.
- Environment được hỗ trợ.
- Cost center hoặc budget owner.
- Criticality và data classification nếu cần áp dụng policy chi phí.

Tên service có thể đổi; service ID nên ổn định để lịch sử chi phí không bị chia thành nhiều service giả. Nếu service được chuyển owner, cần giữ lịch sử hiệu lực theo thời gian để báo cáo tháng trước vẫn thuộc owner tại thời điểm phát sinh.

### Chuẩn hóa resource metadata

Resource được tạo qua IDP nên nhận metadata từ service catalog hoặc provisioning context. Một tập thuộc tính tham khảo:

| Thuộc tính | Mục đích |
|---|---|
| service_id | Liên kết resource với service |
| environment | Tách chi phí theo môi trường |
| tenant_id | Xác định phạm vi tenant |
| product_id | Tổng hợp theo sản phẩm |
| owner_team_id | Định tuyến trách nhiệm kỹ thuật |
| cost_center | Phân bổ tài chính |
| managed_by | Xác định Platform, team hay controller quản lý |
| resource_kind | Phân loại database, compute, storage, network |
| lifecycle | Phân biệt tài nguyên lâu dài và tạm thời |
| expires_at | Hỗ trợ quản lý preview hoặc workspace có thời hạn |

Tên key và định dạng cần thống nhất giữa Kubernetes labels, cloud tags, billing export, catalog và cost pipeline. Tránh dùng nhiều cách viết cho cùng một chiều như team, owner, owner_team và team_name nếu không có mapping rõ ràng.

### Tagging và labeling

Cloud provider thường hỗ trợ tags; Kubernetes dùng labels và annotations. Có thể dùng:

~~~yaml
metadata:
  labels:
    platform.example.io/service-id: svc-commerce-orders-api
    platform.example.io/environment: production
    platform.example.io/tenant-id: tenant-commerce
    platform.example.io/owner-team-id: team-orders
    platform.example.io/cost-center: CC-420
~~~

Đây là ví dụ minh họa. Cần tuân thủ giới hạn ký tự, số lượng tag và quy tắc naming của từng nền tảng. Với Kubernetes label, giá trị phải đáp ứng cú pháp label; dữ liệu dài hoặc giàu cấu trúc có thể nằm trong annotation hoặc catalog reference.

Không nên để developer tự do nhập cost center hoặc tenant ID trên form mà không xác minh. Provisioner nên lấy giá trị từ catalog và policy, sau đó gắn vào resource. Nếu metadata bị thay đổi thủ công, inventory reconciliation cần phát hiện drift.

### Phân biệt metadata bắt buộc và metadata suy ra

Một số thuộc tính có thể được suy ra từ quan hệ:

- Resource nằm trong namespace thuộc service nào.
- Namespace thuộc tenant nào.
- Cluster hoặc cloud project thuộc environment nào.
- Workload identity gắn với service nào.

Metadata suy ra có thể giúp bổ sung dữ liệu thiếu, nhưng cần lưu nguồn và độ tin cậy. Nếu một namespace chứa workload của nhiều service, không thể gán toàn bộ chi phí namespace cho service đầu tiên tìm thấy.

### Quản lý lịch sử owner

Cost report cần phản ánh ai chịu trách nhiệm tại thời điểm phát sinh chi phí. Nếu owner thay đổi giữa tháng, có thể phân bổ theo ngày hiệu lực hoặc theo resource lifecycle event.

Nên lưu:

- Giá trị owner cũ và mới.
- Thời điểm bắt đầu/kết thúc hiệu lực.
- Actor hoặc quy trình thực hiện thay đổi.
- Ticket hoặc lý do chuyển giao.
- Service/resource scope bị ảnh hưởng.

Không nên ghi đè owner hiện tại rồi dùng giá trị đó cho toàn bộ lịch sử. Điều này sẽ làm sai báo cáo và gây tranh cãi khi đối soát ngân sách.

## Nguồn dữ liệu chi phí và quy trình xử lý

### Các nguồn chính

Một pipeline cost attribution thường thu thập:

- Cloud billing export hoặc cost and usage report.
- Kubernetes node, pod và container usage.
- Resource inventory từ cloud API và cluster.
- Service catalog và tenant registry.
- Storage, network, database và managed service metrics.
- Commitment, reservation, discount và credit.
- Exchange rate hoặc quy tắc quy đổi tiền tệ nếu cần.

Cloud billing thường là nguồn chính thức cho số tiền bị tính. Kubernetes metrics giải thích workload tiêu thụ tài nguyên trong cluster, nhưng không thay thế hóa đơn. Catalog và inventory cung cấp quan hệ ownership, không tự xác định đơn giá.

### Pipeline cost data

Một luồng tham khảo:

1. Ingest billing export và usage telemetry.
2. Chuẩn hóa currency, timestamp, SKU, account, project và resource ID.
3. Enrich bằng cloud inventory và service catalog.
4. Map resource tới service, environment, tenant và cost center.
5. Tính direct cost, shared cost và unallocated cost.
6. Áp dụng discount, commitment và allocation policy.
7. Reconcile tổng phân bổ với nguồn billing.
8. Lưu dữ liệu chi tiết và aggregate theo ngày/tháng.
9. Xuất dashboard, budget report và alert.

~~~mermaid
flowchart LR
    Billing[Cloud billing export] --> Normalize[Normalize and validate]
    Usage[Kubernetes and service usage] --> Normalize
    Inventory[Resource inventory] --> Enrich[Enrich ownership metadata]
    Catalog[Service catalog and tenant registry] --> Enrich
    Normalize --> Enrich
    Enrich --> Attribute[Direct and shared cost attribution]
    Policy[Allocation and discount policy] --> Attribute
    Attribute --> Reconcile[Reconcile totals and exceptions]
    Reconcile --> Store[Cost data store]
    Store --> Portal[Showback and chargeback views]
    Store --> Alert[Budget and anomaly alerts]
~~~

Mỗi bước cần có batch ID, source timestamp, ingestion time và trạng thái xử lý. Khi dữ liệu billing đến muộn hoặc được điều chỉnh, pipeline phải có khả năng cập nhật kỳ đã mở theo quy tắc rõ ràng.

### Chuẩn hóa thời gian và kỳ tính phí

Billing record có thể sử dụng UTC, timezone của account hoặc ngày chốt theo provider. Cần xác định:

- Thời điểm usage xảy ra.
- Thời điểm provider ghi nhận hoặc điều chỉnh.
- Kỳ billing được áp dụng.
- Timezone dùng cho báo cáo nội bộ.
- Cách xử lý record đến muộn và credit hồi tố.

Không nên nhóm dữ liệu theo ngày local trước khi chuẩn hóa timestamp. Điều này có thể làm lệch usage gần nửa đêm hoặc khi có daylight saving ở region khác.

### Resource ID và mapping khi resource không có ID ổn định

Một số chi phí được ghi theo SKU, account hoặc cluster mà không có resource ID cụ thể. Khi đó cần mapping theo project, namespace, node pool, label hoặc usage window.

Mapping phải ghi phương pháp và độ tin cậy. Ví dụ:

- Exact resource ID: độ tin cậy cao.
- Kubernetes namespace/pod usage: dựa trên allocation model.
- Project-level charge: cần phân bổ xuống service.
- Shared network egress: dùng usage share hoặc driver được công bố.
- Unknown resource: đưa vào unallocated queue.

Không nên giả vờ có độ chính xác resource-level nếu nguồn billing chỉ cung cấp số liệu account-level.

## Phân biệt direct cost, shared cost và unallocated cost

### Direct cost

Direct cost có thể gắn trực tiếp với một service hoặc environment thông qua resource ID hoặc metadata:

- Database riêng của service.
- Bucket riêng.
- Load balancer riêng.
- Dedicated node pool hoặc cloud project.
- Managed queue/topic chỉ phục vụ service.
- License hoặc SaaS seat được gán cho team cụ thể.

Nếu resource chỉ phục vụ một service và ownership được xác minh, có thể phân bổ trực tiếp. Tuy nhiên, vẫn cần xử lý discount, shared support fee hoặc chi phí nền tảng nếu hóa đơn gộp.

### Shared cost

Shared cost phát sinh từ tài nguyên phục vụ nhiều service hoặc tenant:

- Kubernetes control plane và worker node dùng chung.
- Observability backend.
- Shared ingress, NAT gateway hoặc network gateway.
- Artifact registry và CI runners.
- Service mesh control plane.
- Platform database, queue hoặc cache dùng chung.
- Chi phí hỗ trợ, license hoặc subscription cấp tổ chức.

Không có một công thức chia phù hợp cho mọi loại shared cost. Driver phân bổ nên phản ánh yếu tố tạo ra chi phí hoặc mức sử dụng tương đối.

### Unallocated cost

Unallocated cost là khoản chưa xác định được service, owner hoặc driver đủ tin cậy. Ví dụ resource thiếu tag, billing record không có resource ID hoặc inventory chưa đồng bộ.

Unallocated không nên bị âm thầm chia đều cho các team. Cần hiển thị riêng, phân loại nguyên nhân và giao owner khắc phục metadata hoặc mapping. Có thể tạm giữ ở cost center Platform theo chính sách, nhưng phải ghi rõ đó là quyết định phân bổ tạm thời.

### Bảng phân loại

| Loại chi phí | Ví dụ | Cách xử lý |
|---|---|---|
| Direct | Database riêng của orders-api | Gán trực tiếp cho service/environment |
| Shared measurable | Node CPU/memory, network egress | Phân bổ theo usage hoặc driver phù hợp |
| Shared fixed | Control plane, base license | Phân bổ theo capacity, tenant count hoặc giữ ở Platform |
| Unallocated | Resource thiếu ownership | Đưa vào exception queue và xử lý |
| Credit/discount | Commitment discount, cloud credit | Phân bổ theo policy nhất quán và đối soát |

## Phương pháp phân bổ shared cost

### Theo usage

Phân bổ theo usage phù hợp khi đo được mức tiêu thụ có liên quan trực tiếp tới chi phí:

- CPU core-seconds hoặc vCPU-hours.
- Memory GB-hours.
- Storage GB-month.
- Network bytes hoặc egress volume.
- Request count hoặc transaction volume.
- Build minutes hoặc runner execution time.

Ví dụ, nếu một shared service có tổng chi phí 1.000 đơn vị tiền tệ và orders-api chiếm 30% usage được chọn, phần phân bổ theo usage là 300. Công thức:

    Allocated Cost(i) = Shared Cost * Usage(i) / Sum(Usage of all consumers)

Usage driver phải phù hợp với cấu trúc chi phí. Chia chi phí database theo request count có thể không phản ánh storage hoặc memory. Chia chi phí network gateway theo CPU usage thường không hợp lý nếu chi phí chủ yếu theo bytes.

### Theo capacity reservation

Nếu team được giữ capacity riêng, có thể phân bổ theo reserved capacity thay vì usage thực tế. Ví dụ, một tenant được giữ 20% node pool dù chỉ dùng 5%; phần capacity nhàn rỗi vẫn có thể được tính vào tenant vì tổ chức đã dành tài nguyên cho họ.

Reservation attribution phù hợp khi:

- Capacity được giữ độc quyền.
- Có SLA hoặc yêu cầu bảo đảm headroom.
- Một team yêu cầu node pool hoặc database size riêng.
- Chi phí phát sinh do lựa chọn overprovision của owner.

Cần phân biệt reserved capacity với actual consumption để developer hiểu vì sao chi phí phân bổ cao hơn usage.

### Theo driver cố định

Một số chi phí shared khó đo usage chính xác. Có thể dùng driver cố định:

- Số service active.
- Số tenant.
- Số developer seat.
- Số môi trường production.
- Tỷ lệ ngân sách đã thỏa thuận.

Driver cần được công bố và review định kỳ. Không nên giữ công thức cố định mãi khi usage hoặc cấu trúc tổ chức thay đổi đáng kể.

### Theo mô hình kết hợp

Một khoản shared cost có thể gồm phần cố định và phần biến đổi. Ví dụ, chi phí observability backend có thể chia:

- Phần nền tảng cố định được giữ ở Platform.
- Phần storage theo GB-day được phân bổ theo log/metric/trace volume.
- Phần query hoặc ingestion vượt ngưỡng được tính theo usage.

Mô hình kết hợp phản ánh thực tế tốt hơn khi chi phí có nhiều driver. Tuy nhiên, cần tránh công thức quá phức tạp khiến team không thể giải thích hoặc kiểm tra kết quả.

### Xử lý idle capacity và headroom

Hệ thống cần dự phòng capacity để xử lý spike, failover hoặc tăng trưởng. Idle capacity không tự động là lãng phí; nó có thể là một phần của SLO hoặc resilience design.

Cần quyết định ai chịu chi phí headroom:

- Platform chịu phần capacity dự phòng toàn cluster.
- Product chịu phần capacity được reserve riêng.
- Service owner chịu phần overprovision do cấu hình service.
- Chi phí unused shared pool được giữ ở cost center chung.

Không nên phân bổ toàn bộ idle capacity cho service có usage lớn nhất nếu service đó không tạo ra nhu cầu dự phòng.

## Chi phí Kubernetes và tài nguyên dùng chung

### Phân bổ node cost xuống workload

Kubernetes node thường chạy nhiều pod từ nhiều service. Billing ghi chi phí node/instance, trong khi usage được đo ở pod/container. Cost allocation cần một mô hình để chia node cost.

Các yếu tố có thể gồm:

- CPU request và CPU usage.
- Memory request và memory usage.
- Storage request/actual storage.
- GPU request/usage.
- Pod overhead và system daemon.
- Node idle capacity.
- Node pool hoặc taint dành riêng.

CPU/memory request phản ánh capacity được scheduler bảo đảm hoặc giữ chỗ; usage phản ánh tiêu thụ thực tế. Hai chỉ số phục vụ câu hỏi khác nhau. Nếu chỉ dùng usage, workload khai báo request lớn nhưng dùng ít có thể không chịu phần chi phí capacity mà nó chiếm. Nếu chỉ dùng request, workload có request quá thấp nhưng sử dụng thực tế cao có thể bị đánh giá thấp.

Có thể hiển thị hai góc nhìn:

- Allocated/reserved cost theo request hoặc capacity reservation.
- Usage-based cost theo mức tiêu thụ thực tế.

### Chi phí system và platform overhead

Node còn chạy kubelet, CNI, CSI, ingress agent, service mesh sidecar, log/metric collector và daemonset. Những thành phần này không thuộc riêng một application service.

Có thể:

- Giữ overhead ở cost center Platform.
- Phân bổ theo tỷ lệ workload usage.
- Tính vào từng node pool hoặc tenant theo quy tắc đã công bố.

Không nên bỏ qua system overhead vì tổng phân bổ service sẽ thấp hơn hóa đơn thực tế. Cũng không nên phân bổ hai lần nếu overhead đã nằm trong node cost được chia theo tỷ lệ.

### Namespace không phải lúc nào cũng là đơn vị service

Một namespace có thể chứa nhiều service hoặc workload dùng chung. Một service cũng có thể chạy trên nhiều namespace. Namespace label chỉ là một nguồn mapping.

Nên ưu tiên:

1. Workload label có service ID hợp lệ.
2. Owner metadata từ catalog và workload inventory.
3. Namespace-to-service mapping đã được xác nhận.
4. Unallocated khi không đủ bằng chứng.

Nếu pod thiếu label, có thể suy ra từ controller owner reference hoặc deployment metadata, nhưng cần lưu phương pháp và kết quả kiểm tra.

### Persistent volume và storage

Storage cost có thể tiếp tục phát sinh sau khi Pod bị xóa. Persistent Volume, snapshot, backup và object storage có vòng đời riêng. Cost attribution cần gắn volume với service và environment, đồng thời phát hiện volume không còn workload tham chiếu.

Các thành phần cần xem xét:

- Provisioned capacity và actual used bytes.
- Storage class và performance tier.
- Snapshot/backup retention.
- Replication và cross-region copy.
- IOPS/throughput provisioned.
- Volume unattached hoặc orphaned.

Không nên chỉ tính theo dung lượng dữ liệu đang dùng nếu provider tính tiền theo dung lượng đã provision.

### Network và egress

Network cost thường khó gắn trực tiếp với service vì flow đi qua NAT, gateway, load balancer hoặc shared network. Có thể dùng flow logs, gateway metrics hoặc request telemetry để ước lượng usage theo tenant/service.

Nếu dữ liệu chỉ có ở cấp VPC/project, hãy công bố phần nào là direct và phần nào là shared allocation. Network egress tới Internet, cross-zone và cross-region có thể có đơn giá khác nhau; cần giữ dimension location và SKU trong dữ liệu cost.

## Tách chi phí theo environment

### Environment là một chiều phân tích quan trọng

Một service thường chạy trong nhiều môi trường:

- Development: phục vụ phát triển hàng ngày.
- Test/QA: phục vụ kiểm thử.
- Staging: gần production để xác nhận release.
- Production: phục vụ người dùng thực.
- Preview: môi trường tạm theo pull request hoặc branch.

Cost report nên tách environment để nhóm biết chi phí production, non-production và temporary environment. Tuy nhiên, không nên mặc định mọi non-production đều có thể tắt hoặc dùng cấu hình nhỏ nhất; một số staging cần capacity đủ để kiểm tra hiệu năng hoặc tương thích.

### Chuẩn hóa environment name

Các tên như prod, prd, live và production có thể chỉ cùng một môi trường. Cần canonical value trong catalog và provisioning API. Resource tagging phải dùng cùng quy tắc.

Nếu không chuẩn hóa, báo cáo có thể chia một service thành nhiều nhóm giả và bỏ sót chi phí.

### Chi phí preview và workspace tạm thời

Preview environment thường được tạo tự động và có số lượng biến động. Cần gắn:

- Service/repository và pull request ID.
- Tenant và owner team.
- Environment type là preview.
- CreatedAt và expiresAt.
- TTL policy.
- Operation ID hoặc resource group.

Khi PR đóng hoặc TTL hết hạn, controller có thể dọn tài nguyên theo policy. Cost report nên hiển thị chi phí theo preview/workspace và tuổi tài nguyên để tìm môi trường bị bỏ quên.

### Shared non-production

Một test cluster có thể phục vụ nhiều service. Chi phí node, control plane, test data và observability cần phân bổ theo usage hoặc giữ ở cost center QA/Platform. Không nên gán toàn bộ chi phí cluster cho service được triển khai gần nhất.

## Tính giá thực tế, discount và commitment

### List price và effective cost

Cloud billing có thể chứa list price, negotiated price, savings plan/reservation discount, credit, tax và adjustment. Cần quyết định dashboard đang hiển thị:

- List cost: chi phí theo giá niêm yết.
- Amortized cost: phân bổ chi phí commitment theo thời gian sử dụng.
- Effective cost: chi phí thực tế được phân bổ sau discount/credit theo phương pháp xác định.
- Billed cost: số tiền provider tính trên hóa đơn kỳ đó.

Các cách nhìn này trả lời câu hỏi khác nhau. List cost giúp so sánh mức tiêu thụ trước discount; effective cost gần với chi phí kinh tế của workload; billed cost phục vụ đối soát hóa đơn.

### Reservation và commitment discount

Nếu tổ chức mua reservation hoặc savings commitment, discount có thể được phân bổ theo mức sử dụng đủ điều kiện hoặc theo quy tắc tài chính nội bộ. Cần tránh:

- Tính list cost cho service rồi cộng thêm toàn bộ commitment fee.
- Phân bổ discount cho workload không đủ điều kiện.
- Ghi nhận commitment ở cost center Platform nhưng không giải thích benefit xuống service.
- Đếm cùng discount ở nhiều lớp.

Nên lưu cả gross cost, discount/credit allocation và net/effective cost để có thể giải thích phép tính.

### Credit, refund và điều chỉnh hồi tố

Cloud provider có thể phát credit hoặc điều chỉnh hóa đơn ở kỳ sau. Chính sách cần xác định credit được phân bổ theo service đã tạo usage, giữ ở Platform hoặc phân bổ theo tỷ lệ. Khi billing record cũ được điều chỉnh, báo cáo kỳ trước có thể thay đổi.

Hãy lưu billing source version và thời điểm ingest để có thể tái tạo báo cáo trước/sau điều chỉnh. Không ghi đè dữ liệu gốc mà không giữ lineage.

## Đối soát và xử lý metadata thiếu

### Reconcile với hóa đơn gốc

Tổng chi phí sau phân bổ cần đối chiếu với tổng nguồn billing trong cùng scope, currency, kỳ và cách tính. Công thức kiểm tra:

    Billing Total = Direct Allocated + Shared Allocated + Unallocated + Adjustments

Các khoản có thể được giữ ngoài phạm vi, ví dụ thuế hoặc support fee, nhưng cần được phân loại rõ. Không được bỏ chúng khỏi tổng mà không ghi nhận.

### Unallocated queue

Khi resource thiếu service ID hoặc owner, pipeline nên tạo exception record:

- Resource hoặc billing line reference.
- Account/project/cluster.
- Amount và currency.
- Usage period.
- Metadata thiếu hoặc xung đột.
- Nguồn mapping đã thử.
- Owner cần xử lý.
- Trạng thái và thời hạn khắc phục.

Exception có thể được gán cho Platform FinOps hoặc resource owner. Khi metadata được sửa, pipeline có thể reprocess kỳ liên quan theo policy.

### Phát hiện orphaned resource

Orphaned resource là tài nguyên vẫn phát sinh chi phí nhưng không còn service, owner hoặc workload hợp lệ. Ví dụ:

- Persistent volume không còn Pod tham chiếu.
- Load balancer không còn backend.
- Snapshot cũ không còn retention owner.
- Public IP hoặc NAT gateway không còn consumer.
- Database thử nghiệm không còn service catalog record.
- Preview namespace đã quá TTL.

Không nên tự động xóa chỉ dựa vào chi phí hoặc thiếu tag. Cần xác minh owner, dependency, backup và retention trước khi cleanup.

### Xung đột ownership

Nếu catalog nói owner là team A nhưng resource tag nói team B, pipeline không nên tự chọn một giá trị. Có thể ưu tiên catalog cho owner service và dùng resource tag để phát hiện drift, nhưng phải ghi rõ precedence và tạo exception.

Với lịch sử, cần biết conflict bắt đầu từ lúc nào. Một thay đổi tag thủ công giữa tháng không nên tự động chuyển toàn bộ chi phí tháng đó sang owner mới.

## Hiển thị chi phí trong Developer Portal

### Service cost view

Một trang service cost có thể hiển thị:

- Tổng chi phí theo ngày/tháng.
- Chi phí theo environment.
- Direct/shared/unallocated breakdown.
- Compute, memory, storage, network và managed services.
- Usage, reserved capacity và idle allocation.
- Gross, discount, credit và effective cost.
- Cost trend và forecast.
- Cost per request hoặc per transaction nếu có mẫu số đáng tin cậy.
- Owner, budget và liên kết tới resource inventory.

Số liệu cần có timestamp cập nhật và billing period. Nếu billing export có độ trễ, Portal phải hiển thị data freshness để người dùng không hiểu số liệu tạm thời là hóa đơn cuối cùng.

### Team, product và tenant view

Team view tổng hợp service thuộc team. Product view tổng hợp nhiều team và shared service liên quan. Tenant view có thể tổng hợp chi phí theo ranh giới quản lý và budget.

Các tổng số cần tránh double counting. Nếu product view cộng cả service cost và shared cost đã được phân bổ xuống service, không cộng thêm toàn bộ shared pool lần nữa.

### Cost per unit

Cost per unit giúp liên hệ chi phí với giá trị hoặc hoạt động:

- Cost per request.
- Cost per transaction.
- Cost per active user.
- Cost per build.
- Cost per deployment.
- Cost per GB stored.

Ví dụ:

    Cost per Request = Service Cost in Period / Successful Requests in Period

Chỉ số này cần cùng kỳ, cùng phạm vi service và mẫu số đáng tin cậy. Nếu request count không bao gồm background job hoặc retry, cost per request có thể gây hiểu lầm. Không nên dùng cost per unit để xếp hạng service nếu workload hoặc SLA khác nhau đáng kể.

### Budget và cảnh báo

Portal có thể hiển thị:

- Budget kỳ hiện tại.
- Actual cost tới thời điểm báo cáo.
- Forecast cuối kỳ.
- Reserved/committed cost.
- Variance so với kỳ trước.
- Alert khi vượt ngưỡng hoặc tốc độ tiêu thụ bất thường.

Budget alert cần có owner, mức độ, ngưỡng và hành động đề xuất. Một alert không nên tự động scale down production hoặc xóa resource trừ khi có policy riêng đã được phê duyệt.

## Governance và trách nhiệm chi phí

### FinOps là trách nhiệm chung

Platform team cung cấp dữ liệu, chuẩn metadata và công cụ. Service team tối ưu workload và xử lý tài nguyên không cần thiết. Product owner quản lý trade-off chi phí với mục tiêu sản phẩm. Finance xác nhận quy tắc chargeback và kỳ kế toán. Security/compliance có thể đặt guardrail về region, retention hoặc loại dịch vụ.

Một mô hình trách nhiệm rõ ràng có thể là:

| Vai trò | Trách nhiệm |
|---|---|
| Platform Engineering | Resource tagging, inventory, cost pipeline, shared cost model |
| Service owner | Kiểm tra usage, sizing, orphaned resource và cost anomaly |
| Product owner | Budget, forecast và trade-off giữa cost, performance, reliability |
| FinOps/Finance | Billing reconciliation, discount policy, chargeback và reporting |
| Tenant owner | Quota, membership và phân bổ chi phí trong tenant |
| Procurement/Cloud admin | Commitment, account structure và negotiated pricing |

### Policy bắt buộc metadata

IDP có thể yêu cầu các trường cost attribution khi tạo resource:

- Service ID hợp lệ.
- Environment canonical.
- Owner team.
- Tenant/product.
- Cost center nếu áp dụng.
- Expiration cho resource tạm thời.

Policy có thể chặn provisioning nếu thiếu metadata bắt buộc hoặc tạo resource vào trạng thái pending review. Với resource do cloud provider tự sinh hoặc hệ thống legacy, cần có quy trình enrichment thay vì giả định mọi resource đều được tạo qua IDP.

### Review định kỳ

Cost owner và service owner có thể review:

- Service có cost tăng bất thường.
- Resource không có owner.
- Preview/workspace quá hạn.
- Capacity request vượt usage dài hạn.
- Shared cost driver không còn phản ánh usage.
- Commitment utilization thấp.
- Budget forecast vượt ngưỡng.
- Chi phí không được reconcile.

Review nên tạo action có owner và thời hạn. Ví dụ, giảm request CPU, chuyển storage tier, đặt TTL cho preview, thay đổi retention hoặc phân bổ lại shared pool.

## Ví dụ xuyên suốt: phân bổ chi phí cho Commerce

Product Commerce có ba service: orders-api, payment-api và checkout-web. Các service chạy development, staging và production trên một Kubernetes cluster dùng chung. Platform cũng cung cấp observability backend và CI runner.

**1. Định danh:** Service catalog lưu service ID, owner team, product Commerce, tenant-commerce và cost center CC-420. Provisioner gắn metadata lên namespace, workload và cloud resource.

**2. Thu thập:** Billing export cung cấp node, storage, network và managed database cost. Kubernetes usage cung cấp CPU/memory request và usage theo pod. Catalog và inventory bổ sung service/environment ownership.

**3. Direct cost:** Database riêng của payment-api và load balancer riêng của orders-api được gán trực tiếp cho service cùng environment. Persistent volume của staging được tách khỏi production.

**4. Shared cost:** Node pool có tổng chi phí 4.500 đơn vị tiền tệ trong kỳ. Trong đó, 600 đơn vị system overhead được giữ ở Platform; phần workload cost còn lại được phân bổ theo mô hình request/usage đã công bố. Observability cost được chia theo ingestion volume; CI runner cost theo build minutes.

**5. Non-production:** Preview environment của checkout-web được gắn PR ID và expiresAt. Dashboard phát hiện một preview đã quá TTL nhưng vẫn có volume và load balancer. Owner xác nhận không còn dependency trước khi cleanup.

**6. Reconcile:** Tổng direct, shared, unallocated và adjustment được đối chiếu với billing export. Một resource thiếu service ID được đưa vào unallocated queue, không chia đều cho ba team.

**7. Showback:** Portal hiển thị cost theo service/environment, usage, discount và budget. Team-orders thấy production database/load balancer cost; product owner thấy tổng Commerce và phần shared allocation.

Ví dụ bảng phân bổ minh họa:

| Khoản chi | Orders | Payments | Checkout | Platform/unallocated |
|---|---:|---:|---:|---:|
| Direct resource | 1.200 | 1.800 | 700 | 0 |
| Shared compute allocation | 1.600 | 1.400 | 900 | 600 |
| Observability allocation | 350 | 420 | 230 | 200 |
| CI runner allocation | 180 | 260 | 310 | 50 |
| Unallocated exception | 0 | 0 | 0 | 120 |
| Tổng minh họa | 3.330 | 3.880 | 2.140 | 970 |

Các con số chỉ minh họa cách trình bày. Trong thực tế, tổng các dòng phải khớp với billing scope và allocation policy; phần unallocated cần có owner xử lý.

~~~mermaid
flowchart TD
    Billing[Cloud and Kubernetes cost data] --> Pipeline[Cost attribution pipeline]
    Catalog[Service catalog ownership] --> Pipeline
    Inventory[Resource inventory and labels] --> Pipeline
    Pipeline --> Direct[Direct cost by service and environment]
    Pipeline --> Shared[Shared cost pools]
    Shared --> Drivers[Usage, reservation or fixed drivers]
    Drivers --> Allocation[Allocated cost by tenant/product/team]
    Direct --> Reconcile[Billing reconciliation]
    Allocation --> Reconcile
    Reconcile --> Exceptions[Unallocated and ownership exceptions]
    Reconcile --> Portal[Portal showback and budget views]
~~~

Mô hình này cho phép xem chi phí theo nhiều chiều mà vẫn giữ được khả năng đối chiếu. Service owner chịu trách nhiệm về usage và cấu hình; product owner quản lý ngân sách; Platform giải thích shared overhead; Finance xác nhận số tiền được hạch toán.

## Những sai lầm thường gặp

- **Chỉ xem hóa đơn theo cloud account**: không biết service nào tạo chi phí. Hãy liên kết billing với inventory và service catalog.
- **Dùng tên service làm khóa**: đổi tên làm đứt lịch sử. Hãy dùng service ID ổn định.
- **Gán mọi resource theo namespace**: namespace có thể chứa nhiều service hoặc workload dùng chung. Hãy kiểm tra owner ở cấp workload/resource.
- **Coi service owner là cost owner**: trách nhiệm kỹ thuật và ngân sách có thể khác nhau. Hãy lưu riêng owner team và cost center.
- **Chia đều shared cost cho mọi team**: không phản ánh usage hoặc reservation. Hãy chọn driver có lý do và công bố.
- **Chỉ dùng CPU usage để chia mọi chi phí**: storage và network có driver khác. Hãy chọn usage metric phù hợp với cost source.
- **Bỏ qua system overhead và idle capacity**: tổng phân bổ thấp hơn hóa đơn hoặc đổ chi phí sai. Hãy xác định phần Platform/headroom rõ ràng.
- **Gộp staging và production**: che khuất môi trường tạo ra chi phí. Hãy chuẩn hóa environment.
- **Không gắn TTL cho preview**: resource tạm tồn tại lâu hơn cần thiết. Hãy theo dõi expiresAt và orphaned resource.
- **Dùng list price như số tiền phải trả**: bỏ qua discount, commitment và credit. Hãy phân biệt gross, effective và billed cost.
- **Ghi đè dữ liệu billing cũ**: mất khả năng giải thích điều chỉnh. Hãy giữ source version và lineage.
- **Âm thầm phân bổ unallocated**: che giấu vấn đề metadata. Hãy hiển thị exception và giao owner xử lý.
- **Double count shared cost**: tổng service cộng với shared pool vượt hóa đơn. Hãy xác định quy tắc tổng hợp.
- **Tự động xóa resource chỉ vì cost cao**: có thể ảnh hưởng production hoặc retention. Hãy yêu cầu xác minh owner, dependency và policy.
- **Không hiển thị data freshness**: người dùng hiểu số liệu tạm thời là hóa đơn cuối. Hãy hiển thị thời điểm cập nhật và trạng thái reconcile.

## Checklist liên kết chi phí hạ tầng

- [ ] Service catalog có service ID ổn định, owner team, product, tenant và cost center.
- [ ] Resource được gắn metadata chuẩn khi provisioning.
- [ ] Cloud tags và Kubernetes labels dùng cùng canonical dimensions.
- [ ] Có lịch sử owner và hiệu lực theo thời gian.
- [ ] Billing export là nguồn tiền tệ chính thức; usage telemetry dùng để giải thích phân bổ.
- [ ] Cost pipeline lưu source timestamp, ingestion time và lineage.
- [ ] Direct, shared, unallocated, credit và adjustment được phân loại riêng.
- [ ] Mỗi shared cost pool có allocation driver và owner.
- [ ] Kubernetes node, pod, system overhead, storage và network được tính theo driver phù hợp.
- [ ] Environment được chuẩn hóa và tách non-production, production, preview.
- [ ] Preview/workspace có owner, TTL và expiresAt.
- [ ] List price, effective cost, amortized cost và billed cost được phân biệt.
- [ ] Discount, reservation, commitment và credit không bị tính trùng.
- [ ] Tổng direct/shared/unallocated/adjustment reconcile với billing source.
- [ ] Resource thiếu metadata vào exception queue có owner và deadline.
- [ ] Portal hiển thị cost theo service, environment, team, product và tenant.
- [ ] Budget, forecast và cost per unit có phạm vi và mẫu số rõ ràng.
- [ ] Showback/chargeback có policy được Finance và Platform thống nhất.
- [ ] Cost anomaly và orphaned resource có alert cùng quy trình review.
- [ ] Cost report hiển thị freshness và kỳ dữ liệu.

Liên kết chi phí hạ tầng với dịch vụ, môi trường và chủ sở hữu giúp IDP biến dữ liệu billing thành thông tin có thể hành động. Khi định danh ổn định, resource metadata, allocation driver và reconciliation được thiết kế nhất quán, các nhóm có thể hiểu chi phí của mình, quản lý capacity và tối ưu tài nguyên mà vẫn giữ được trách nhiệm rõ ràng với service và người dùng.
