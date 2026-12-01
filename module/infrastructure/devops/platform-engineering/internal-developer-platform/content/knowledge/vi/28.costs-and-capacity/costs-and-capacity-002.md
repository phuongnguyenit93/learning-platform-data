# Phân biệt chi phí nền tảng dùng chung với chi phí tài nguyên ứng dụng

Trong một Internal Developer Platform (IDP), nhiều nhóm phát triển cùng sử dụng portal, service catalog, pipeline runner, cluster, network, artifact registry, secrets manager và hệ thống quan sát. Bên cạnh đó, mỗi ứng dụng còn tiêu thụ tài nguyên riêng như database, compute, storage, queue, load balancer và traffic. Nếu tất cả chi phí được gộp vào một khoản chung, tổ chức khó biết ứng dụng nào tiêu thụ nhiều, nền tảng tốn bao nhiêu để phục vụ các nhóm và khoản đầu tư nào đang tạo ra giá trị.

Phân biệt chi phí nền tảng dùng chung với chi phí tài nguyên ứng dụng giúp tổ chức minh bạch hóa trách nhiệm và đưa ra quyết định tốt hơn. Chi phí nền tảng phản ánh năng lực chung cần thiết để cung cấp trải nghiệm tự phục vụ; chi phí ứng dụng phản ánh tài nguyên mà một dịch vụ hoặc workload trực tiếp sử dụng. Một số khoản có thể được đo trực tiếp, một số cần phân bổ theo cost driver và một số nên được giữ ở cấp tổ chức vì không có cơ sở phân bổ đáng tin cậy.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, việc phân loại cần gắn với service catalog, owner, environment, cost center và dữ liệu usage. Bài học này trình bày cách xây dựng cost pool, chọn phương pháp phân bổ, triển khai showback/chargeback, tính unit economics và tránh tính trùng khi một ứng dụng sử dụng hạ tầng dùng chung.

## 1. Vì sao cần tách chi phí nền tảng và chi phí ứng dụng?

Một tổ chức có thể nhận một hóa đơn cloud tổng cộng, nhưng hóa đơn đó không trả lời được các câu hỏi quản trị quan trọng:

- Chi phí nào duy trì IDP và những dịch vụ dùng chung?
- Chi phí nào phát sinh trực tiếp từ `invoice-api`, `catalog-worker` hoặc một workload cụ thể?
- Team nào đang tiêu thụ nhiều compute, storage, network hoặc telemetry?
- Mức đầu tư vào platform engineering có giảm chi phí lặp lại ở các nhóm không?
- Chi phí cluster dùng chung nên được chia theo CPU, memory, request hay một tiêu chí khác?
- Tài nguyên nào đang nhàn rỗi, vượt cấu hình hoặc không còn owner?
- Chi phí cho một lần tạo service hoặc một lần deployment đang tăng hay giảm?

Nếu không tách các khoản này, platform team có thể bị quy trách nhiệm cho chi phí do ứng dụng tạo ra; ngược lại, nhóm phát triển có thể không nhìn thấy phần chi phí hạ tầng chung mà dịch vụ của họ đang sử dụng. Điều đó làm sai lệch quyết định tối ưu và gây tranh luận khi lập ngân sách.

Mục tiêu không phải là phân bổ mọi đồng chi phí tới từng service bằng mọi giá. Mục tiêu là tạo cách nhìn đủ chính xác, nhất quán và có thể giải thích để các owner hiểu chi phí, quản lý năng lực và cải thiện hiệu quả sử dụng.

## 2. Phân biệt các nhóm chi phí

Có thể chia chi phí thành bốn nhóm lớn: chi phí vận hành nền tảng dùng chung, chi phí tài nguyên ứng dụng, chi phí dùng chung bên ngoài và chi phí một lần/chi phí hỗ trợ.

| Nhóm chi phí | Ví dụ | Owner thường gặp |
|---|---|---|
| Platform shared cost | Portal, catalog, control plane, shared CI runners, cluster nền tảng, registry, observability backend | Platform engineering |
| Application direct cost | Database riêng, compute riêng, bucket, queue, load balancer và traffic của service | Service owner / application team |
| Shared external service | Network gateway, DNS, identity provider, security scanning, logging SaaS dùng chung | Platform, security hoặc infrastructure owner |
| One-time / enablement cost | Migration, onboarding, thiết lập nền tảng, dự án nâng cấp hoặc tư vấn | Project owner / central budget |

Ranh giới cụ thể phụ thuộc kiến trúc. Ví dụ, một cluster có thể là nền tảng dùng chung nếu nhiều team triển khai workload trên đó; nhưng một cluster chuyên biệt cho một sản phẩm có thể được xem là chi phí ứng dụng hoặc chi phí shared của một business unit.

### 2.1. Chi phí nền tảng dùng chung

Đây là chi phí để xây dựng và vận hành các capability mà nhiều nhóm cùng sử dụng. Có thể gồm:

- Portal, API gateway và service catalog.
- Template engine, workflow orchestrator và provisioning control plane.
- Shared Kubernetes control plane, worker pool hoặc runtime service.
- CI/CD controller, runner pool và artifact cache.
- Artifact registry, package proxy và image mirror.
- Identity integration, secrets broker và policy engine.
- Observability backend, log ingestion, metrics và tracing.
- Network gateway, DNS, certificate service và shared load balancer.
- Backup, security scanning, audit và các dịch vụ nền tảng khác.

Những chi phí này thường phục vụ nhiều team. Một phần có thể đo theo usage; phần còn lại là chi phí duy trì năng lực cơ bản, bất kể mức sử dụng ngắn hạn.

### 2.2. Chi phí tài nguyên ứng dụng

Đây là chi phí có thể gắn trực tiếp với một service hoặc workload:

- VM, container capacity hoặc serverless execution riêng.
- Database instance, storage volume và backup riêng.
- Object storage bucket hoặc data warehouse workload.
- Queue/topic hoặc managed messaging instance riêng.
- Load balancer, public IP, private endpoint và network egress.
- License hoặc SaaS seat chỉ dành cho một ứng dụng.
- Tài nguyên preview, test hoặc staging do service tạo ra.

Nếu tài nguyên được provision cho một service và có usage/cost record rõ ràng, nên ưu tiên attribution trực tiếp thay vì đưa vào pool dùng chung.

### 2.3. Chi phí shared external service

Một số dịch vụ do nhà cung cấp bên ngoài cung cấp nhưng được nhiều team sử dụng. Ví dụ, observability SaaS tính theo GB ingest hoặc identity SaaS tính theo số active user. Đây là chi phí dùng chung dù không do platform team tự vận hành.

Có thể đưa chúng vào shared cost pool nếu nền tảng quản lý hợp đồng và phân phối dịch vụ. Nếu một ứng dụng dùng một tenant hoặc license riêng, khoản đó có thể được tính trực tiếp cho ứng dụng.

### 2.4. Chi phí một lần và chi phí định kỳ

Migration, onboarding hoặc thiết lập ban đầu không nên tự động trộn với chi phí vận hành hàng tháng. Có thể ghi nhận riêng như project cost, capitalized cost hoặc one-time enablement theo quy tắc tài chính của tổ chức. Khi cần phân bổ, phải nêu rõ kỳ phân bổ và cách xử lý khi service kết thúc sớm.

## 3. Phân biệt người vận hành, người sở hữu và người hưởng lợi

Một tài nguyên có thể do platform team vận hành, thuộc ngân sách infrastructure và được nhiều application team hưởng lợi. Ba vai trò này không nhất thiết là một.

| Vai trò | Câu hỏi | Ví dụ |
|---|---|---|
| Operator | Ai chịu trách nhiệm vận hành và độ tin cậy? | Platform team vận hành shared Kubernetes cluster |
| Cost owner | Ngân sách nào ghi nhận hóa đơn? | Central infrastructure budget |
| Beneficiary / consumer | Nhóm nào sử dụng năng lực? | Team Finance và Team Catalog triển khai workload |
| Resource owner | Ai chịu trách nhiệm cho tài nguyên cụ thể? | `invoice-api` owner chịu trách nhiệm database của service |

Không nên mặc định operator phải chịu toàn bộ chi phí hoặc beneficiary phải vận hành tài nguyên. Cost allocation là cách phân bổ trách nhiệm tài chính; ownership vận hành và quyền kỹ thuật vẫn cần được định nghĩa riêng.

### 3.1. Chi phí thuộc platform team

Những khoản duy trì control plane, template service, pipeline orchestration và hỗ trợ developer thường thuộc platform shared cost. Chúng có thể được tài trợ tập trung vì tạo giá trị chung và không có cost driver trực tiếp đáng tin cậy.

### 3.2. Chi phí thuộc application team

Những khoản tăng theo quy mô hoặc đặc điểm của workload nên được gắn với application team khi đo được. Ví dụ, database instance riêng của `invoice-api` có thể được tính trực tiếp cho Team Finance.

### 3.3. Chi phí thuộc central/security/network

Một số dịch vụ chung có owner chuyên môn riêng. Có thể giữ ngân sách ở central team và phân bổ phần tiêu thụ cho các team, hoặc chỉ showback để các nhóm nhìn thấy chi phí. Điều quan trọng là công bố mô hình và tránh chuyển trách nhiệm qua lại.

## 4. Xây dựng cost pool

Cost pool là tập hợp chi phí có đặc điểm tương tự và được phân bổ theo một hoặc nhiều cost driver. Tách pool giúp tránh dùng một công thức duy nhất cho mọi loại dịch vụ.

Ví dụ:

| Cost pool | Thành phần | Cost driver có thể dùng |
|---|---|---|
| Shared compute | Worker node, shared VM, runtime capacity | CPU-hours, memory GiB-hours, weighted requests |
| Shared storage | Shared volume, backup, artifact cache | GiB-month, backup GiB-month, retained artifact bytes |
| Observability | Log, metrics, traces, alert backend | Ingested GB, retained GB-days, trace spans |
| CI/CD | Shared runners, controller, cache | Runner minutes, CPU minutes, concurrent job share |
| Network | NAT, gateway, shared load balancer, transit | Bytes, connection-hours, request count hoặc fixed allocation |
| Identity/security | SSO, secret broker, scanning, policy service | Active identities, scan count, secret operations hoặc fixed allocation |
| Platform control plane | Portal, catalog, orchestrator và support | Active service count, active developer seats hoặc central funding |

### 4.1. Pool cần có ranh giới rõ

Một cost pool nên có:

- Tên, mục đích và owner.
- Các account, project, SKU hoặc invoice line được đưa vào.
- Khoảng thời gian và currency.
- Chi phí cố định và biến đổi.
- Cost driver, đơn vị và nguồn dữ liệu.
- Quy tắc phân bổ và phần không phân bổ được.
- Cách xử lý credit, discount, tax và commitment.
- Version của công thức và ngày hiệu lực.

### 4.2. Không trộn các khoản có driver khác nhau

Chi phí log ingest tăng theo GB dữ liệu; chi phí portal có thể tăng theo số developer; chi phí worker pool phụ thuộc CPU/memory và thời gian chạy. Nếu gộp chúng rồi chia theo headcount, kết quả có thể rất xa mức sử dụng thực tế.

### 4.3. Shared base cost và marginal cost

Shared base cost là chi phí duy trì năng lực tối thiểu, ví dụ control plane hoặc cluster capacity luôn phải sẵn sàng. Marginal cost là phần tăng thêm khi có thêm consumer hoặc workload. Có thể phân bổ base cost theo một tỷ lệ ổn định và marginal cost theo usage để vừa minh bạch vừa tránh biến động quá lớn.

## 5. Chọn cost driver phù hợp

Cost driver là đại lượng dùng để giải thích vì sao một nhóm nhận một phần chi phí. Driver tốt cần liên quan tới nguyên nhân phát sinh chi phí, đo được, ổn định và dễ giải thích.

### 5.1. Driver theo mức sử dụng

Ví dụ:

- CPU-hours hoặc vCPU-hours cho compute.
- Memory GiB-hours cho workload giữ memory.
- Storage GiB-month cho disk/object storage.
- GB ingest hoặc retained GB-days cho observability.
- Runner minutes hoặc compute minutes cho CI.
- Network bytes hoặc egress GB cho data transfer.
- Request units, transaction count hoặc message count cho managed service.

Driver theo usage phù hợp khi metering đủ chính xác và chi phí thay đổi theo consumption.

### 5.2. Driver theo năng lực được giữ chỗ

Một team có thể không dùng hết CPU nhưng đã request/limit hoặc reserve capacity khiến platform không thể cấp phần đó cho nhóm khác. Trong trường hợp này, allocation theo reserved capacity có thể phản ánh chi phí cơ hội tốt hơn mức CPU thực tế.

Ví dụ, workload giữ 8 vCPU request nhưng trung bình chỉ dùng 2 vCPU. Nếu cluster được sizing theo requests, cost allocation chỉ theo usage có thể che khuất phần capacity mà workload đã chiếm giữ.

### 5.3. Driver theo số lượng consumer

Một số dịch vụ có chi phí cơ bản theo số user, service hoặc tenant. Có thể dùng active developer seats, active service count hoặc số pipeline. Cần định nghĩa active là gì và loại trừ account máy/test ra sao.

### 5.4. Driver theo tỷ lệ cố định hoặc tier

Khi không có metering đáng tin cậy, có thể phân bổ theo tỷ trọng cố định đã được thống nhất hoặc tier dịch vụ. Ví dụ, mỗi team trả một phần fixed fee cho quyền sử dụng shared platform. Cần review định kỳ vì tỷ lệ cố định có thể lỗi thời khi usage thay đổi.

### 5.5. Tránh proxy không liên quan

Headcount có thể là proxy dễ thu thập nhưng không phải lúc nào cũng liên quan tới chi phí. Một team 5 người có thể vận hành workload rất lớn; team 30 người có thể chỉ có vài service nhẹ. Chỉ dùng headcount khi nó thực sự phản ánh driver, ví dụ license theo seat.

## 6. Các phương pháp phân bổ chi phí

Có thể dùng một phương pháp hoặc kết hợp nhiều phương pháp theo cost pool.

| Phương pháp | Cách làm | Phù hợp khi |
|---|---|---|
| Direct attribution | Gắn invoice/resource trực tiếp với team hoặc service | Resource riêng, tag đầy đủ |
| Metered usage | Chia pool theo usage đo được | Có telemetry/metering đáng tin cậy |
| Reserved capacity | Chia theo capacity được giữ chỗ | Capacity reservation ảnh hưởng khả năng cấp cho người khác |
| Proportional allocation | Chia theo tỷ trọng đã thống nhất | Không có meter tốt nhưng có proxy ổn định |
| Fixed fee / tier | Thu phí cố định theo tier hoặc consumer | Shared capability có chi phí nền ổn định |
| Central funding | Giữ chi phí ở ngân sách chung | Cost driver không rõ hoặc năng lực là hạ tầng tổ chức |
| Hybrid | Kết hợp base allocation và usage allocation | Có cả chi phí cố định và biến đổi |

### 6.1. Công thức phân bổ theo usage

Với một cost pool có tổng chi phí (C), phần phân bổ cho team (i) theo usage là:

\[
Allocation_i=C\times\frac{Usage_i}{\sum_j Usage_j}
\]

Ví dụ, shared observability pool có chi phí 3.000 USD/tháng. Team Finance tạo 50% ingest, Team Catalog 30%, Team Identity 20%. Phần phân bổ lần lượt là 1.500 USD, 900 USD và 600 USD.

### 6.2. Công thức hybrid

Nếu pool có phần base (C_b) và phần biến đổi (C_v), có thể phân bổ:

\[
Allocation_i=\frac{C_b}{N}+C_v\times\frac{Usage_i}{\sum_j Usage_j}
\]

Trong đó (N) là số consumer đủ điều kiện. Nếu các team có tier khác nhau, base share có thể dùng weight thay vì chia đều. Cần nêu rõ cách xác định consumer đủ điều kiện và xử lý team mới/rời hệ thống giữa kỳ.

### 6.3. Phần không phân bổ được

Không phải toàn bộ invoice đều có thể gán chính xác. Có thể giữ phần không phân bổ được ở central cost pool với lý do rõ ràng, ví dụ chi phí control plane tối thiểu, shared discount hoặc khoản điều chỉnh billing chưa có usage mapping.

Không nên ép phân bổ phần không rõ driver bằng một tỷ lệ tùy tiện chỉ để tổng team cost bằng invoice. Tính minh bạch về phần chưa phân bổ tốt hơn một con số có vẻ chính xác nhưng không có cơ sở.

## 7. Phân biệt chi phí trực tiếp với chi phí được phân bổ

Một báo cáo tốt cần cho người xem biết khoản nào gắn trực tiếp và khoản nào được phân bổ.

| Khoản mục | Cách ghi nhận | Ví dụ |
|---|---|---|
| Direct application cost | Gắn theo resource/service ID | Database riêng của `invoice-api` |
| Shared platform allocation | Phân bổ từ cost pool | Phần cluster dùng chung của Team Finance |
| Central/unallocated cost | Giữ ở ngân sách chung | Control plane tối thiểu không có driver đáng tin |
| One-time project cost | Ghi riêng theo dự án/kỳ | Migration một lần hoặc onboarding đặc biệt |
| Credit/discount adjustment | Phân bổ theo quy tắc tài chính | Commitment discount hoặc provider credit |

Tổng chi phí quy trách nhiệm cho một team có thể được mô tả:

\[
TeamCost_i=DirectCost_i+SharedAllocation_i+OneTimeAllocation_i+Adjustments_i
\]

Phải tránh đưa cùng một resource vào cả direct cost và shared pool. Ví dụ, nếu worker node của shared cluster đã được tính trong shared compute pool thì không được cộng thêm toàn bộ node cost vào từng ứng dụng chạy trên cluster.

## 8. Cost attribution cần metadata đáng tin cậy

Để gắn chi phí vào đúng owner, IDP cần metadata nhất quán khi tạo tài nguyên và cập nhật metadata khi ownership thay đổi.

Các trường thường dùng:

- `service_id`: định danh dịch vụ trong catalog.
- `owner_team`: nhóm chịu trách nhiệm.
- `business_unit`: đơn vị quản lý ngân sách.
- `environment`: development, staging, production hoặc preview.
- `cost_center`: mã trung tâm chi phí.
- `resource_type`: loại tài nguyên.
- `managed_by`: IDP, platform team hoặc công cụ khác.
- `lifecycle`: active, temporary, shared hoặc retired.
- `created_by`: requester hoặc workflow đã tạo resource.
- `expires_at`: thời điểm hết hạn với tài nguyên tạm.

### 8.1. Gắn tag ở thời điểm provisioning

IDP nên lấy owner và service ID từ service catalog hoặc identity context, sau đó tự gắn tag vào resource. Không nên chỉ dựa vào người dùng nhập thủ công. Policy có thể từ chối provisioning nếu thiếu metadata bắt buộc.

### 8.2. Shared resource cần tag riêng

Tài nguyên dùng chung nên có `cost_pool`, `platform_capability` hoặc metadata tương đương để không bị gán nhầm cho một application team. Consumer relationship được lưu riêng trong inventory hoặc metering record.

### 8.3. Ownership thay đổi

Khi service chuyển team, cần quy định ngày hiệu lực của owner mới và cách phân bổ chi phí trong kỳ. Không nên ghi đè lịch sử tag khiến chi phí tháng trước bị chuyển sang team mới. Có thể dùng effective-dated ownership record.

### 8.4. Xử lý resource không có owner

Resource không có owner cần được đưa vào orphan inventory, có cảnh báo và thời hạn xử lý. Không tự động gán tất cả orphan vào team platform nếu chưa xác minh; cần truy vết requester, service ID, account và dependency.

## 9. Phân bổ chi phí cho các capability của IDP

Một số ví dụ giúp xác định khoản nào thuộc shared platform và driver nào phù hợp.

| Capability | Chi phí nền tảng dùng chung | Chi phí ứng dụng có thể phát sinh |
|---|---|---|
| Service catalog | Portal, metadata database, search backend | Tài nguyên được tạo từ service request |
| Template engine | Template service, runner kiểm thử template, artifact cache | Build/deploy workload do dự án mới tạo |
| CI/CD | Controller, shared runner base capacity, cache | Runner minutes hoặc dedicated runner theo service |
| Kubernetes platform | Control plane, shared node pool, cluster add-on | Dedicated node pool, workload capacity, persistent volume riêng |
| Artifact registry | Registry service, replication base, metadata storage | Image/package storage và egress theo repository |
| Observability | Backend, collector, shared dashboard service | Log/metric/trace ingest và retention theo service |
| Identity/secrets | SSO integration, policy engine, broker base | Dedicated secret volume, API operation hoặc license theo consumer |
| Network | Shared gateway, DNS và routing base | Egress, dedicated load balancer, public IP hoặc private endpoint |

Một capability có thể chứa cả hai loại chi phí. Ví dụ, registry service là shared platform; dung lượng image và egress của từng repository có thể được tính trực tiếp nếu provider cung cấp metering đủ tốt.

## 10. Capacity và cost có quan hệ nhưng không đồng nhất

Chi phí thường được tạo ra bởi capacity đã mua hoặc tiêu thụ, nhưng hai đại lượng không giống nhau.

- **Provisioned capacity:** năng lực được cấp hoặc giữ chỗ.
- **Consumed usage:** mức sử dụng thực tế.
- **Billable usage:** đại lượng provider dùng để tính phí.
- **Available capacity:** phần năng lực còn có thể cấp.
- **Headroom:** phần dự phòng để hấp thụ burst hoặc sự cố.
- **Utilization:** tỷ lệ sử dụng so với capacity được cấp.

Một cluster có CPU utilization 30% nhưng vẫn có thể có chi phí cao vì node đã được mua và phải luôn sẵn sàng. Ngược lại, serverless workload có thể không giữ capacity cố định nhưng chi phí tăng theo request và duration.

### 10.1. Requests và limits

Trong Kubernetes, CPU/memory requests có thể ảnh hưởng scheduling và capacity planning; limits giới hạn mức sử dụng. Nếu cost allocation chỉ theo CPU usage thực tế, workload có requests quá cao nhưng sử dụng thấp có thể chiếm capacity mà không chịu phần chi phí cơ hội tương ứng.

Có thể báo cáo cả hai góc nhìn: usage-based cost để phản ánh tiêu thụ thực tế và reserved-capacity cost để phản ánh năng lực đã giữ chỗ. Cần tránh cộng hai cách tính thành hai khoản phí độc lập nếu chúng chỉ là hai cách nhìn cùng một cost pool.

### 10.2. Idle và stranded capacity

Node hoặc resource đã mua nhưng ít được sử dụng tạo ra idle cost. Nếu capacity không thể tái phân bổ do affinity, zone, GPU type hoặc yêu cầu isolation, đó có thể là stranded capacity. Nên theo dõi theo pool và owner để quyết định rightsizing, consolidation hoặc thay đổi quota.

### 10.3. Headroom cho reliability

Không nên xem toàn bộ capacity chưa dùng là lãng phí. Một phần headroom cần thiết cho autoscaling, failover, rolling deployment và incident. Báo cáo cần phân biệt planned resilience capacity với idle capacity không có mục đích.

## 11. Amortization và chi phí cam kết

Cloud provider có thể cung cấp savings plan, reserved instance hoặc commitment discount. Hóa đơn cash-based và chi phí amortized có thể khác nhau.

- **Cash/invoice view:** số tiền thực tế được tính hoặc thanh toán trong kỳ.
- **Amortized view:** phân bổ chi phí commitment theo thời gian sử dụng hoặc kỳ cam kết.
- **Effective rate:** đơn giá hiệu dụng sau discount/commitment.
- **Unused commitment:** phần cam kết không được sử dụng.

Khi showback cho application team, cần chọn cách nhìn nhất quán. Nếu team thấy chi phí amortized, dashboard cần ghi rõ; nếu xem invoice cost, không nên so trực tiếp với số liệu usage đã phân bổ theo effective rate mà không giải thích.

### 11.1. Phân bổ discount

Discount có thể phân bổ theo usage đủ điều kiện, theo account hoặc theo quy tắc tài chính. Không nên gán toàn bộ discount cho team platform nếu commitment được mua để phục vụ nhiều workload. Ghi rõ công thức và cách xử lý phần unused commitment.

### 11.2. Chi phí one-time và amortization nội bộ

Chi phí xây dựng nền tảng có thể được theo dõi như project investment hoặc phân bổ nội bộ theo thời gian. Đây là quy tắc quản trị/tài chính của tổ chức, cần tách khỏi cloud usage charge để tránh hiểu nhầm một khoản đầu tư ban đầu là chi phí tiêu thụ hàng tháng.

## 12. Showback và chargeback

Showback và chargeback là hai cách sử dụng dữ liệu cost allocation.

| Mô hình | Cách hoạt động | Mục đích |
|---|---|---|
| Showback | Hiển thị chi phí cho team nhưng ngân sách vẫn do central team chi trả | Tăng minh bạch và thúc đẩy tối ưu |
| Chargeback | Ghi nhận chi phí vào budget/cost center của team hoặc business unit | Tạo trách nhiệm ngân sách và hỗ trợ kế hoạch tài chính |
| Hybrid | Một số pool showback, một số pool chargeback | Cân bằng chi phí chung và mức tiêu thụ trực tiếp |

### 12.1. Bắt đầu với showback

Showback thường phù hợp khi metering chưa hoàn thiện hoặc tổ chức đang xây dựng niềm tin vào phương pháp phân bổ. Team có thể xem direct cost, shared allocation và phần central cost mà không bị thay đổi ngân sách ngay.

### 12.2. Chuyển sang chargeback

Trước khi chargeback, cần:

- Owner và metadata có độ bao phủ cao.
- Cost pool và cost driver được công bố.
- Reconciliation với invoice đạt mức chấp nhận.
- Quy trình dispute và điều chỉnh rõ.
- Quy tắc xử lý shared/central/unallocated cost.
- Thời điểm áp dụng và kỳ đối soát được thông báo.

Nếu dữ liệu chưa đáng tin, chargeback có thể tạo tranh chấp thay vì cải thiện hành vi.

### 12.3. Không dùng cost allocation như hình phạt

Mục tiêu là tạo trách nhiệm và quyết định tốt hơn. Team cần được cung cấp thông tin đủ để tối ưu: usage, trend, unit cost, quota, cost driver và lựa chọn cấu hình. Nếu chỉ gửi một con số chargeback mà không giải thích, nhóm khó hành động.

## 13. Unit economics của nền tảng

Unit economics giúp đánh giá chi phí tương ứng với một đơn vị dịch vụ hoặc kết quả. Với IDP, có thể đo:

- Chi phí trên mỗi active developer.
- Chi phí trên mỗi active service.
- Chi phí trên mỗi lần provisioning thành công.
- Chi phí trên mỗi deployment.
- Chi phí trên mỗi runner minute hoặc build minute.
- Chi phí trên mỗi GB log/trace được ingest và lưu giữ.
- Chi phí nền tảng trên mỗi workload hoặc business transaction.

### 13.1. Cost per active developer

\[
CostPerDeveloper=\frac{PlatformOperatingCost}{ActiveDeveloperCount}
\]

Định nghĩa active developer cần rõ: người đăng nhập, người sử dụng ít nhất một capability trong kỳ hay người có service đang hoạt động. Chọn mẫu số khác nhau sẽ tạo kết quả khác nhau.

### 13.2. Cost per successful provisioning

\[
CostPerProvision=\frac{PlatformProvisioningCost+AllocatedSharedCost}{SuccessfulProvisionCount}
\]

Chỉ số này hữu ích khi theo dõi automation efficiency. Cần tính cả job thất bại và retry trong cost numerator; nếu chỉ chia cho số job thành công mà bỏ qua chi phí thất bại, hiệu quả có thể bị đánh giá quá cao.

### 13.3. Cost per deployment

Có thể dùng chi phí runner, artifact storage, deployment controller và shared platform allocation chia cho số deployment thành công. Cần phân biệt deployment production với preview/test vì thời gian, mức tài nguyên và yêu cầu reliability khác nhau.

### 13.4. Unit cost cần đi cùng chất lượng

Chi phí trên mỗi deployment giảm không có nghĩa tốt hơn nếu tỷ lệ deployment failure hoặc thời gian phục hồi tăng. Nên kết hợp unit cost với SLO, lead time, first-build success, change failure rate và developer experience.

## 14. Tránh tính trùng chi phí

Double counting thường xảy ra khi cùng một chi phí xuất hiện trong nhiều cost pool hoặc được tính trực tiếp và phân bổ lần nữa.

Các nguyên tắc:

- Mỗi invoice line hoặc resource cost chỉ thuộc một cost pool gốc.
- Nếu shared cluster node cost đã nằm trong shared compute pool, workload chỉ nhận phần allocation từ pool đó.
- Nếu database được tag trực tiếp cho service, không đưa nó vào shared database pool trừ khi đây là database thực sự dùng chung.
- Shared platform cost được phân bổ xuống team phải giảm tương ứng ở central report nếu đang tính tổng cost theo team.
- Không cộng cả invoice cost và amortized cost cho cùng commitment trong cùng một tổng.
- Credit, discount, tax và support fee cần có quy tắc phân bổ riêng.

### 14.1. Reconciliation

Tổng các khoản direct, allocated, central và unallocated cần được đối chiếu với tổng chi phí nguồn theo cùng phạm vi, currency và kỳ. Chênh lệch có thể do timing, discount, tax, exchange rate hoặc dữ liệu thiếu. Cần hiển thị phần chưa đối soát thay vì ép số liệu bằng nhau.

### 14.2. Một nguồn sự thật cho cost record

Nên có cost ledger hoặc dataset hợp nhất với ID duy nhất cho resource/invoice line, cost pool, period, owner, driver và allocation version. Báo cáo team và platform dùng cùng nguồn dữ liệu để tránh các dashboard tính khác nhau.

## 15. Quy trình phân bổ chi phí trong IDP

Một luồng quản lý cost allocation có thể gồm:

```mermaid
flowchart TD
    A[Thu thập invoice và usage data] --> B[Chuẩn hóa currency, period và resource ID]
    B --> C[Enrich metadata từ service catalog/inventory]
    C --> D[Phân loại direct, shared, central và one-time]
    D --> E[Đưa shared cost vào cost pool]
    E --> F[Đo cost driver theo team/service]
    F --> G[Tính allocation theo policy version]
    G --> H[Reconcile với nguồn billing]
    H --> I[Review exception và unallocated cost]
    I --> J[Publish showback/chargeback report]
    J --> K[Owner review và tối ưu capacity]
```

### 15.1. Thu thập dữ liệu

Nguồn có thể gồm cloud billing export, SaaS invoice, cluster metrics, registry usage, CI runner telemetry, observability ingest và resource inventory. Cần thống nhất thời gian, timezone, currency và cách xử lý dữ liệu đến trễ.

### 15.2. Enrichment metadata

Join cost record với resource inventory và service catalog bằng resource ID, account, project, tag hoặc mapping table. Nếu không tìm được owner, gắn trạng thái `unallocated` và tạo việc xử lý.

### 15.3. Tính allocation

Áp dụng cost driver theo từng pool, dùng policy version có hiệu lực trong kỳ. Lưu cả usage gốc, weight, pool total và allocation result để có thể giải thích lại.

### 15.4. Review và publish

Team owner hoặc FinOps review các khoản bất thường, shared cost và exception trước khi publish báo cáo cuối kỳ. Nếu chargeback, cần có dispute window và quy trình adjustment.

## 16. Ví dụ tính chi phí cho Team Finance

Giả sử trong một tháng, tổ chức có ba shared cost pool và một số tài nguyên riêng của ứng dụng.

**Shared compute pool:** 6.000 USD/tháng. Phân bổ theo weighted CPU/memory usage: Team Finance 40%, Team Catalog 35%, Team Identity 25%.

**Observability pool:** 3.000 USD/tháng. Phân bổ theo ingest volume: Team Finance 50%, Team Catalog 30%, Team Identity 20%.

**Platform control plane pool:** 3.000 USD/tháng. Phân bổ theo active service count: Team Finance 40%, Team Catalog 35%, Team Identity 25%.

Phần chi phí shared của Team Finance:

| Pool | Tổng pool | Tỷ trọng Finance | Phần Finance |
|---|---:|---:|---:|
| Shared compute | 6.000 USD | 40% | 2.400 USD |
| Observability | 3.000 USD | 50% | 1.500 USD |
| Platform control plane | 3.000 USD | 40% | 1.200 USD |
| **Tổng shared allocation** | **12.000 USD** | — | **5.100 USD** |

Giả sử `invoice-api` có tài nguyên riêng gồm database 2.000 USD, object storage 500 USD, dedicated load balancer 300 USD và network egress 1.700 USD. Tổng direct application cost là 4.500 USD.

Do đó, chi phí được quy trách nhiệm cho Team Finance theo mô hình này là:

\[
5.100+4.500=9.600\text{ USD/tháng}
\]

Con số 9.600 USD gồm 5.100 USD shared allocation và 4.500 USD direct application cost. Không cộng lại shared cluster node cost hoặc observability backend cost vào direct resource của `invoice-api`, vì chúng đã nằm trong shared pool.

Nếu Team Finance có nhiều service, direct cost cần được tách tiếp theo service ID. Shared allocation có thể phân bổ từ team xuống service bằng driver thứ hai, ví dụ CPU/memory share hoặc ingest volume. Cần giữ rõ đây là bước phân bổ nội bộ để tránh cộng hai lần khi tổng hợp lên cấp team.

## 17. Ví dụ metadata và cấu hình allocation

Metadata của một tài nguyên riêng có thể như sau:

```yaml
resource_id: db-invoice-prod-01
service_id: invoice-api
owner_team: team-finance
business_unit: finance
environment: production
cost_center: CC-410
resource_type: managed-database
managed_by: idp
lifecycle: active
```

Một cấu hình cost pool minh họa:

```yaml
cost_pool:
  id: shared-observability
  owner: platform-team
  currency: USD
  period: monthly
  included_services:
    - metrics-backend
    - log-ingestion
    - tracing-backend
  allocation:
    method: metered_usage
    driver: ingested_gib
    source: observability-usage-export
  unallocated_policy: central-platform-budget
```

Đây là cấu trúc minh họa, không phải schema bắt buộc. Cấu hình thực tế cần version, ngày hiệu lực, nguồn dữ liệu, quy tắc credit/discount và kiểm soát quyền thay đổi.

## 18. Dashboard chi phí cho platform và application owner

Dashboard nên cung cấp các góc nhìn phù hợp với từng vai trò.

### 18.1. Platform team

- Tổng chi phí control plane và shared service.
- Chi phí theo cost pool và capability.
- Cost per active developer/service/provisioning.
- Utilization và idle/stranded capacity.
- Shared pool allocation và phần unallocated.
- Chi phí tăng theo tháng và forecast.
- Shared service SLO và cost trend đi cùng nhau.

### 18.2. Application team

- Direct cost theo service và environment.
- Shared allocation theo từng pool.
- Usage, request/reserved capacity và billable usage.
- Chi phí theo database, compute, storage, network và telemetry.
- Resource không có owner hoặc gần hết TTL.
- Cost trend và unit cost theo workload.
- Các đề xuất rightsizing hoặc thay đổi tier.

### 18.3. FinOps và leadership

- Tổng cloud/SaaS cost và đối soát invoice.
- Phân bổ theo business unit/team/cost center.
- Shared platform investment và xu hướng adoption.
- Forecast, commitment utilization và discount.
- Unallocated cost và dispute.
- Cost efficiency cùng reliability/productivity metrics.

Không phải vai trò nào cũng được xem chi tiết chi phí của team khác. Dashboard cần áp dụng quyền theo business unit, cost center và dữ liệu tài chính nhạy cảm.

## 19. Quản trị và vòng đời cost allocation

Phương pháp phân bổ cần được quản lý như một policy có owner và version.

Quy trình nên gồm:

1. Xác định cost pool và owner.
2. Chọn cost driver cùng đơn vị đo.
3. Xác định nguồn dữ liệu và độ trễ.
4. Kiểm tra coverage metadata và chất lượng metering.
5. Chạy thử showback trong một số kỳ.
6. So sánh kết quả với invoice và phản hồi của team.
7. Công bố công thức, ngoại lệ và ngày hiệu lực.
8. Áp dụng chargeback nếu dữ liệu đủ tin cậy và được phê duyệt.
9. Review định kỳ hoặc khi kiến trúc/usage thay đổi.

### 19.1. Dispute và adjustment

Team cần có cách phản hồi khi allocation sai. Một dispute record nên chứa cost period, resource/pool, số tiền, lý do, bằng chứng và owner xử lý. Adjustment cần có audit và không nên sửa trực tiếp lịch sử mà không để lại version.

### 19.2. Thay đổi driver

Nếu chuyển từ headcount sang metered usage, cần xác định ngày hiệu lực và cách so sánh kỳ trước. Không nên thay đổi driver hồi tố mà không có lý do và thông báo, vì điều đó làm báo cáo mất tính nhất quán.

### 19.3. Review shared pool

Khi một capability chuyển từ shared sang dedicated hoặc ngược lại, cần thay đổi cost pool và mapping resource. Ví dụ, dedicated node pool của một service có thể được chuyển từ shared compute sang direct application cost.

## 20. Những sai lầm thường gặp

**Gộp mọi chi phí vào một khoản platform.** Team không thấy chi phí ứng dụng của mình. Hãy tách direct cost và shared pool.

**Gán mọi chi phí shared cho platform team.** Không phản ánh consumer và mức sử dụng. Hãy showback hoặc phân bổ theo driver phù hợp.

**Dùng một driver cho mọi pool.** Headcount không phản ánh log ingest hoặc compute usage. Hãy chọn driver theo nguyên nhân phát sinh chi phí.

**Phân bổ theo usage nhưng bỏ qua reserved capacity.** Workload có thể chiếm chỗ dù ít dùng. Hãy xem cả consumed và reserved capacity.

**Coi utilization thấp là lãng phí hoàn toàn.** Headroom có thể phục vụ autoscaling và failover. Hãy phân biệt capacity dự phòng có chủ đích với stranded capacity.

**Tính trùng shared node và workload cost.** Tổng chi phí team vượt invoice. Hãy gán mỗi cost record vào một pool gốc và kiểm tra double counting.

**Ép phân bổ toàn bộ khoản chưa rõ.** Con số thiếu cơ sở gây tranh chấp. Hãy giữ unallocated cost có owner và kế hoạch cải thiện dữ liệu.

**Chargeback khi metadata chưa tốt.** Sai owner/tag dẫn tới phân bổ sai. Hãy bắt đầu bằng showback và nâng chất lượng attribution.

**Chỉ báo cáo chi phí mà không có hành động.** Team không biết tối ưu ở đâu. Hãy cung cấp usage, forecast, unit cost và rightsizing suggestions.

**Tối ưu chi phí làm giảm reliability.** Giảm headroom hoặc retention có thể phá SLO. Hãy đánh giá cost cùng availability, latency và recovery.

## 21. Danh sách kiểm tra thiết kế

- [ ] Phân biệt platform shared cost, application direct cost, shared external cost và one-time cost.
- [ ] Xác định operator, cost owner, resource owner và beneficiary.
- [ ] Mỗi cost pool có owner, phạm vi, kỳ, currency và nguồn invoice.
- [ ] Cost driver phản ánh nguyên nhân phát sinh chi phí.
- [ ] Phân biệt base cost, variable cost và marginal cost.
- [ ] Direct resource được gắn service ID, owner team, environment và cost center.
- [ ] Shared resource có cost pool riêng và consumer mapping.
- [ ] Allocation formula có version và ngày hiệu lực.
- [ ] Phân biệt allocated, reserved, consumed, billable và available capacity.
- [ ] Có quy tắc amortization, discount, credit và unallocated cost.
- [ ] Không tính trùng resource giữa direct cost và shared pool.
- [ ] Tổng allocation được reconcile với nguồn billing.
- [ ] Showback được kiểm thử trước khi chargeback.
- [ ] Team có quy trình dispute và adjustment.
- [ ] Dashboard tách direct cost và shared allocation.
- [ ] Unit economics đi cùng reliability và developer experience.
- [ ] Có theo dõi orphan resource, idle capacity và forecast.
- [ ] Cost policy được review khi kiến trúc hoặc usage thay đổi.

## 22. Bài tập áp dụng

Giả sử IDP có shared Kubernetes cluster, observability backend, CI runner pool và portal/catalog. Một ứng dụng `invoice-api` có database, object storage, load balancer và network egress riêng. Hãy phân loại từng khoản thành platform shared cost, application direct cost hoặc central/unallocated cost; xác định operator, cost owner và consumer.

Tiếp theo, chọn cost driver cho từng shared pool và tính allocation cho ba team. So sánh kết quả khi dùng metered usage, reserved capacity và fixed allocation. Giải thích khoản nào nên showback, khoản nào đủ tin cậy để chargeback. Cuối cùng, thiết kế dashboard thể hiện direct cost, shared allocation, cost per service, utilization, forecast và unallocated cost; nêu cách phát hiện double counting.

## Kết luận

Chi phí nền tảng dùng chung phản ánh năng lực mà IDP cung cấp cho nhiều nhóm; chi phí tài nguyên ứng dụng phản ánh consumption gắn với một service hoặc workload cụ thể. Khi tổ chức tách cost pool rõ ràng, chọn cost driver có quan hệ với nguyên nhân phát sinh chi phí, gắn metadata đáng tin cậy và công khai phương pháp allocation, các team có thể hiểu phần chi phí trực tiếp và phần được phân bổ. Showback/chargeback, unit economics và capacity metrics khi được đối chiếu với reliability giúp platform team và application owner tối ưu tài nguyên mà không đánh mất khả năng phục vụ developer.
