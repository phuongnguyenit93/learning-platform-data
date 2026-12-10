# Phạm vi lỗi theo tiến trình, host, vùng hoặc khu vực

Một dịch vụ có thể chạy trên nhiều process, nhiều host, nhiều availability zone và thậm chí nhiều region. Việc phân tán workload giúp hệ thống tiếp tục phục vụ khi một phần hạ tầng gặp sự cố, nhưng mức bảo vệ phụ thuộc vào phạm vi mà một lỗi có thể tác động. Nếu nhiều replica cùng nằm trên một host, một sự cố host có thể làm mất tất cả. Nếu các host ở nhiều zone nhưng cùng phụ thuộc vào một database hoặc control plane duy nhất, lỗi dependency đó vẫn có thể làm dịch vụ ngừng trên toàn bộ các zone.

Khi thiết kế và kiểm thử độ tin cậy, cần hiểu **failure scope (phạm vi lỗi)**: tập hợp thành phần, tài nguyên, người dùng hoặc chức năng có thể bị ảnh hưởng bởi một sự kiện. Phạm vi thường được phân tích từ nhỏ đến lớn: process, container hoặc workload, host/node, rack hoặc cụm hạ tầng, availability zone, region và khu vực địa lý hoặc nhà cung cấp. Các ranh giới này không tự động bảo đảm cô lập; phải xác minh bằng kiến trúc, cấu hình, dependency và thử nghiệm.

Bài học này thuộc chương **Kiến trúc và dependency** của module **kiểm thử độ tin cậy**. Mục tiêu là xác định phạm vi ảnh hưởng theo từng lớp, thiết kế kịch bản kiểm thử từ lỗi cục bộ đến lỗi diện rộng, và thu thập bằng chứng cho failover, tính nhất quán dữ liệu cùng khả năng khôi phục.

## 1. Failure scope, failure domain và blast radius

Ba khái niệm liên quan nhưng trả lời những câu hỏi khác nhau:

- **Failure scope (phạm vi lỗi):** phạm vi thành phần hoặc chức năng bị tác động trong một sự cố cụ thể hoặc trong một kịch bản giả định.
- **Failure domain (miền lỗi):** tập hợp tài nguyên có thể cùng bị ảnh hưởng bởi một loại sự kiện hoặc một điểm phụ thuộc chung. Ví dụ, các process chạy trên cùng một host có thể thuộc cùng miền lỗi host.
- **Blast radius (phạm vi lan truyền/tác động):** mức độ rộng của ảnh hưởng thực tế, chẳng hạn số instance, service, tenant, request, người dùng, vùng hoặc dữ liệu bị tác động.

Ví dụ, một process bị crash là failure scope nhỏ ở cấp process. Nếu process đó là replica duy nhất đang phục vụ một tenant, blast radius đối với tenant đó có thể lớn. Ngược lại, một sự cố region có thể có failure scope hạ tầng rất rộng nhưng chỉ tác động một phần chức năng nếu hệ thống có kiến trúc multi-region và chuyển traffic thành công.

Một failure domain được cô lập tốt khi một sự cố trong miền đó không lan sang miền dự phòng theo cách làm mất chức năng chung. Cô lập không chỉ là đặt hai máy ở hai vị trí khác nhau. Cần xem xét cả nguồn điện, mạng, storage, DNS, identity, control plane, cấu hình, quy trình triển khai và quyền vận hành.

Khi mô tả một failure scope, hãy ghi ít nhất:

1. **Đối tượng:** process, container, host, node, rack, zone, region hay nhà cung cấp.
2. **Sự kiện:** crash, reboot, mất mạng, mất điện, storage failure, lỗi cấu hình, dependency outage hoặc sự cố diện rộng.
3. **Phạm vi trực tiếp:** tài nguyên nào mất khả năng phục vụ?
4. **Phạm vi gián tiếp:** service hoặc hành trình nào bị ảnh hưởng qua dependency, retry, backlog hoặc failover?
5. **Thời lượng và điều kiện:** lỗi kéo dài bao lâu, xảy ra dưới tải nào và trong trạng thái nào?
6. **Cơ chế dự phòng:** thành phần nào tiếp nhận traffic hoặc dữ liệu khi miền lỗi mất?
7. **Tiêu chí phục hồi:** SLI/SLO, RTO/RPO và invariant dữ liệu nào cần đạt?

## 2. Các lớp phạm vi lỗi từ nhỏ đến lớn

Các lớp sau là cách phân tích phổ biến. Tên gọi và ranh giới thực tế phụ thuộc nền tảng triển khai; ví dụ, một nhà cung cấp cloud có thể dùng thuật ngữ zone, cluster hoặc region theo cách riêng.

| Lớp | Đối tượng có thể gặp lỗi | Ảnh hưởng trực tiếp thường gặp | Câu hỏi về dự phòng |
|---|---|---|---|
| Process | Một tiến trình ứng dụng, worker hoặc agent | Một instance ngừng xử lý, request đang chạy bị lỗi | Process khác có tiếp nhận được công việc không? |
| Container/workload | Container, pod hoặc task | Workload bị dừng, bị evict hoặc không thể khởi động | Scheduler có tạo workload thay thế ở nơi độc lập không? |
| Host/node | VM, máy vật lý hoặc node cluster | Nhiều process/container trên host cùng mất | Workload có được phân bố sang host khác không? |
| Rack/cluster | Rack, cụm compute, storage hoặc mạng | Nhiều host hoặc node cùng bị tác động | Có cụm dự phòng độc lập và đường kết nối riêng không? |
| Availability zone | Một vùng hạ tầng có failure domain riêng theo thiết kế nhà cung cấp | Nhiều rack, node hoặc dịch vụ trong zone có thể mất hoặc bị cô lập | Zone khác có đủ capacity, dữ liệu và dependency để phục vụ không? |
| Region | Một khu vực cloud hoặc trung tâm dữ liệu địa lý | Nhiều zone và dịch vụ trong region có thể không sử dụng được | Có region khác, dữ liệu được sao chép và cơ chế chuyển traffic không? |
| Khu vực địa lý/nhà cung cấp | Nhiều region, mạng diện rộng, nhà cung cấp hoặc hạ tầng dùng chung | Sự cố rộng, pháp lý, mạng, danh tính hoặc nhà cung cấp có thể ảnh hưởng nhiều region | Có chiến lược đa khu vực/đa nhà cung cấp khả thi và đã diễn tập không? |

Không phải mọi hệ thống đều cần dự phòng ở tất cả các lớp. Lựa chọn phải dựa trên yêu cầu nghiệp vụ, mức độ quan trọng, RTO/RPO, chi phí và các failure mode cần chống chịu. Tuy nhiên, nếu thiết kế tuyên bố chịu được một lớp lỗi thì cần có bằng chứng kiểm thử ở chính lớp đó hoặc một mô hình thử nghiệm tương đương có giới hạn được ghi rõ.

## 3. Lỗi ở cấp process

Process là một đơn vị thực thi riêng của hệ điều hành, ví dụ process API, worker hoặc tiến trình xử lý hàng đợi. Lỗi process có thể là crash, deadlock, memory exhaustion, unhandled exception, thread pool bị kẹt hoặc tiến trình bị kill do vượt giới hạn tài nguyên.

### 3.1. Hành vi cần kiểm tra

- Process có được health check phát hiện và đánh dấu unhealthy không?
- Orchestrator hoặc process supervisor có khởi động lại đúng cách không?
- Load balancer có ngừng gửi request đến process lỗi không?
- Request đang xử lý có timeout hoặc trả trạng thái rõ ràng không?
- Message đang xử lý có bị mất, xử lý trùng hoặc bị ack sai thời điểm không?
- Process mới có khởi động đủ nhanh và nạp cấu hình/secret thành công không?
- Việc khởi động lại có tạo retry storm hoặc làm dependency quá tải không?
- Các process còn lại có đủ capacity để tiếp nhận traffic không?

Một process restart thành công chưa chứng minh dịch vụ đã phục hồi. Cần kiểm tra request mới, công việc đang xử lý, trạng thái dữ liệu và backlog sau khi restart.

### 3.2. Ví dụ

Một service có ba process API. Khi process A bị crash, load balancer cần ngừng gửi request đến A, hai process còn lại tiếp tục phục vụ và scheduler tạo process thay thế. Kịch bản đạt khi tỷ lệ thành công và latency vẫn nằm trong ngưỡng đã định, không tạo giao dịch trùng, và process thay thế trở lại trạng thái healthy trong thời gian mục tiêu.

Cũng cần kiểm tra trường hợp process không crash mà bị treo (hung) hoặc phản hồi rất chậm. Health check chỉ kiểm tra cổng TCP có thể vẫn thành công trong khi chức năng nghiệp vụ không hoạt động. Readiness/liveness probe cần phù hợp với loại lỗi và tránh restart hàng loạt khi dependency dùng chung tạm thời bị chậm.

## 4. Lỗi ở cấp container hoặc workload

Container thường đóng gói ứng dụng và dependency runtime, còn workload có thể được scheduler quản lý như pod, task hoặc service replica. Container có thể dừng vì process crash, vượt memory limit, image lỗi, volume mount thất bại hoặc bị hệ thống điều phối thay thế.

Container không nhất thiết là một failure domain độc lập với host. Nhiều container trên cùng node có thể cùng chịu ảnh hưởng khi node mất, kernel lỗi, disk đầy hoặc network của node gặp sự cố.

Cần kiểm tra:

- Container restart có giữ được dữ liệu cần thiết không, hay dữ liệu tạm bị mất theo vòng đời container?
- Persistent volume có được mount lại đúng cách khi workload được chuyển node không?
- Scheduler có đặt replica thay thế lên host/zone khác theo policy không?
- Image registry, secret store và control plane có sẵn khi workload cần khởi động lại không?
- Liveness, readiness và startup probe có phân biệt process chậm khởi động với process thực sự lỗi không?
- Giới hạn CPU/memory có gây throttling hoặc OOM kill dây chuyền không?

Một deployment khai báo ba replica không đồng nghĩa ba replica ở ba host khác nhau. Cần kiểm tra placement, anti-affinity, topology spread constraint hoặc cơ chế tương đương, sau đó xác minh bằng dữ liệu triển khai thực tế.

## 5. Lỗi ở cấp host hoặc node

Host là máy vật lý hoặc máy ảo chạy workload. Node là đơn vị tham gia cụm điều phối; trong nhiều hệ thống, node tương ứng với một host nhưng khái niệm không luôn đồng nhất. Host có thể mất nguồn, reboot, lỗi kernel, hỏng disk, mất network interface, đầy filesystem hoặc bị hypervisor/nhà cung cấp thu hồi.

Một host có thể chạy nhiều process và container. Vì vậy, lỗi host thường làm mất đồng thời nhiều workload, kể cả khi từng process không có lỗi riêng.

### 5.1. Rủi ro khi replica cùng host

Giả sử service có hai replica A và B nhưng cả hai được scheduler đặt trên cùng một host. Kiểm thử dừng A có thể thành công vì B vẫn chạy. Nhưng nếu host mất, cả A và B cùng biến mất.

Đây là lỗi thiết kế phân bố replica. Để giảm rủi ro:

- Phân bố replica trên các host khác nhau.
- Xác minh placement thực tế sau mỗi lần deploy hoặc scale.
- Dùng anti-affinity hoặc topology spread phù hợp.
- Duy trì capacity dự phòng để host còn lại tiếp nhận workload.
- Kiểm tra storage và network có dùng chung điểm lỗi hay không.
- Xác minh scheduler có thể tạo lại workload khi host bị đánh dấu unavailable.

### 5.2. Kịch bản kiểm thử host failure

Một kịch bản có thể cô lập hoặc mô phỏng mất một node trong môi trường phù hợp. Quan sát:

- Số replica còn healthy và thời gian phát hiện node mất.
- Thời gian scheduler thay thế workload.
- Traffic được phân phối lại và latency/error rate.
- CPU, memory, network, queue depth trên host còn lại.
- Request hoặc message đang xử lý tại thời điểm host mất.
- Volume, replica dữ liệu và trạng thái giao dịch sau khi workload chuyển node.
- Thời gian hệ thống trở lại baseline và có vượt RTO không.

Nếu host còn lại bị quá tải khi tiếp nhận toàn bộ traffic, lỗi một host đã tạo ra lỗi thứ hai. Vì vậy, kiểm thử cần chạy ở tải đại diện hoặc tải cao điểm, không chỉ khi hệ thống nhàn rỗi.

## 6. Lỗi ở cấp rack hoặc cụm hạ tầng

Một rack có thể chứa nhiều host, switch top-of-rack, nguồn điện và thiết bị kết nối chung. Một sự cố nguồn, làm mát, switch hoặc storage trong rack có thể làm nhiều host cùng mất khả năng phục vụ.

Một cluster cũng có thể là miền lỗi nếu nhiều node phụ thuộc vào cùng control plane, storage backend, quorum hoặc mạng cluster. Ranh giới cluster logic không đảm bảo độc lập vật lý.

Cần xác định:

- Các node có cùng rack, nguồn, switch hoặc storage array không?
- Cluster quorum cần bao nhiêu node và có chịu được mất một miền lỗi không?
- Control plane hoặc metadata store có điểm lỗi duy nhất không?
- Khi mất một rack, cluster có đủ node và capacity để tiếp tục không?
- Replica dữ liệu có phân bố theo failure domain hay chỉ theo node logic?
- Việc tái cân bằng sau sự cố có làm storage/network quá tải không?

Nếu không thể chủ động gây sự cố rack vật lý, có thể dùng fault injection ở cấp mạng hoặc mô phỏng việc mất một nhóm node. Kết luận phải ghi rõ mô phỏng đã bao phủ điều gì và chưa đại diện cho điều gì, chẳng hạn chưa kiểm tra nguồn điện hoặc storage vật lý chung.

## 7. Lỗi ở cấp availability zone

Availability zone (AZ) thường là một vùng hạ tầng riêng biệt trong một region, được thiết kế để giảm một số loại lỗi chung giữa các zone. Mỗi nhà cung cấp có cách định nghĩa và mức cô lập riêng; không nên mặc định zone luôn độc lập hoàn toàn về mạng, dịch vụ quản trị hoặc nhà cung cấp.

Lỗi zone có thể biểu hiện dưới nhiều dạng:

- Toàn bộ workload trong zone mất khả năng phục vụ.
- Zone vẫn chạy nhưng bị cô lập mạng với các zone khác.
- Một số dịch vụ managed trong zone bị suy giảm.
- Latency liên zone tăng mạnh hoặc packet loss làm replication và request timeout.
- Control plane không thể tạo tài nguyên mới trong zone.
- Storage hoặc database trong zone mất quorum hoặc chuyển sang replica ở zone khác.

### 7.1. Yêu cầu đối với kiến trúc multi-zone

Để chịu được lỗi zone, thường cần:

- Replica ứng dụng được phân bố trên nhiều zone.
- Load balancer hoặc routing có thể loại bỏ zone lỗi.
- Database, cache, queue và storage có cơ chế dự phòng phù hợp.
- Quorum và replication được thiết kế theo topology zone.
- Zone còn lại có đủ compute, connection và throughput để nhận tải.
- Dependency quan trọng không chỉ tồn tại trong zone có thể mất.
- Giám sát phân biệt lỗi ứng dụng với lỗi kết nối liên zone.

Đặt hai replica ở hai AZ chỉ giải quyết phần compute. Nếu database primary, NAT gateway, DNS resolver, identity service hoặc queue endpoint có dependency tập trung ở một AZ, dịch vụ vẫn có thể bị gián đoạn.

### 7.2. Kịch bản zone failure

Một bài kiểm thử có thể giả lập zone A không còn nhận traffic hoặc mất kết nối với các zone khác. Tiêu chí đánh giá gồm:

- Traffic có được chuyển sang zone B/C không?
- Request đang xử lý có lỗi hoặc retry an toàn không?
- Zone còn lại có đủ capacity khi nhận tải tăng không?
- Database failover có giữ được tính nhất quán và RPO không?
- Queue và worker có tiếp tục xử lý mà không tạo message trùng hoặc mất message không?
- Các dependency managed có còn truy cập được không?
- Khi zone phục hồi, failback có an toàn và không tạo split-brain không?

Một lần test chỉ loại zone khỏi load balancer không tương đương mất toàn bộ zone. Cần ghi rõ loại fault injection: traffic drain, network partition, resource outage hay mô phỏng mất zone.

## 8. Lỗi ở cấp region

Region là một khu vực hạ tầng địa lý có thể chứa nhiều zone và nhiều dịch vụ. Sự cố region có thể do mất kết nối diện rộng, lỗi nền tảng, sự cố dịch vụ managed, vấn đề DNS, control plane, mạng hoặc sự cố vận hành ảnh hưởng đến nhiều zone.

Multi-region thường có chi phí và độ phức tạp cao hơn multi-zone. Việc sao chép dữ liệu giữa region có thể có độ trễ; failover có thể cần thay đổi DNS, routing, endpoint, quyền truy cập và cấu hình. Không nên tuyên bố “chịu được mất region” nếu chỉ có bản sao dữ liệu nhưng chưa kiểm tra ứng dụng, dependency và quy trình chuyển traffic.

### 8.1. Các mô hình triển khai phổ biến

| Mô hình | Cách hoạt động | Điểm cần kiểm thử |
|---|---|---|
| Active-passive | Region chính phục vụ; region dự phòng chờ tiếp nhận khi có sự cố | Thời gian phát hiện, promote dữ liệu, chuyển traffic, capacity và failback |
| Active-active | Nhiều region cùng phục vụ traffic | Routing, consistency, conflict resolution, phân vùng người dùng và lỗi đồng thời |
| Pilot light | Một phần nền tảng ở region dự phòng luôn sẵn sàng; scale thêm khi cần | Thời gian provision, quota, dependency, khởi động và khôi phục |
| Warm standby | Region dự phòng chạy ở quy mô nhỏ hơn, có thể mở rộng khi cần | Thời gian scale, capacity thực tế, dữ liệu và cấu hình |
| Backup/restore | Phục hồi dịch vụ từ backup và hạ tầng được tạo lại | Khả năng restore, thứ tự khôi phục, RTO/RPO và đối soát dữ liệu |

### 8.2. Kịch bản region failure

Một bài diễn tập có thể giả lập region chính không còn khả năng phục vụ. Cần xác minh:

1. Hệ thống phát hiện sự cố region dựa trên tín hiệu nào?
2. Quyết định failover tự động hay thủ công và ai có quyền thực hiện?
3. Region dự phòng có đủ quota, capacity, secret, certificate, network và dependency không?
4. Dữ liệu mới nhất có được replicate và có thể promote không?
5. DNS, routing, endpoint, callback và tích hợp bên ngoài có chuyển sang region dự phòng không?
6. Người dùng có tiếp tục hoàn tất hành trình quan trọng không?
7. RTO và RPO thực tế có đạt mục tiêu?
8. Khi region chính phục hồi, dữ liệu hai phía được đối soát và failback như thế nào?

Đừng đo RTO chỉ đến lúc DNS đổi hoặc VM khởi động. Mốc kết thúc phải là khi hành trình nghiệp vụ hoạt động ổn định và dữ liệu được xác minh theo yêu cầu.

## 9. Lỗi ở cấp khu vực địa lý hoặc nhà cung cấp

Một khu vực địa lý có thể bao gồm nhiều region. Sự kiện như mất kết nối viễn thông diện rộng, thiên tai, sự cố nguồn cung, quy định pháp lý hoặc sự cố nhà cung cấp có thể ảnh hưởng nhiều region trong cùng khu vực. Một hệ thống multi-region nhưng mọi region đều dùng chung nhà cung cấp, identity provider, DNS, CI/CD hoặc dịch vụ SaaS vẫn có thể có nguyên nhân chung.

Các câu hỏi cần đặt ra:

- Các region có cùng nhà cung cấp cloud hoặc cùng control plane không?
- Có dùng chung DNS, identity provider, certificate authority, KMS hoặc kho secret không?
- Kênh quản trị và pipeline triển khai có phụ thuộc cùng khu vực không?
- Dữ liệu có thể được truy cập và khôi phục ở khu vực khác không?
- Có yêu cầu residency, chủ quyền dữ liệu hoặc quy định pháp lý hạn chế chuyển vùng không?
- Nhà cung cấp dự phòng có đủ quota, capacity, network và khả năng tương thích không?
- Đội vận hành có thể truy cập và thực hiện quy trình khi khu vực chính mất kết nối không?

Multi-cloud hoặc đa nhà cung cấp không tự động làm tăng độ tin cậy. Nó có thể giảm một số điểm lỗi chung nhưng tăng độ phức tạp về dữ liệu, bảo mật, vận hành, kỹ năng và đồng bộ. Cần kiểm thử đường đi thực tế và xác minh dependency vẫn có thể hoạt động trong điều kiện mất một nhà cung cấp.

## 10. Phân biệt phạm vi lỗi với phạm vi tác động của dependency

Một lỗi có thể bắt đầu ở phạm vi nhỏ nhưng lan rộng qua dependency hoặc cơ chế phục hồi.

Ví dụ, một process xử lý request bị treo. Load balancer loại process đó và chuyển traffic sang replica khác. Replica còn lại nhận tải cao, cạn connection pool, bắt đầu timeout database. Client retry, làm tăng tải database và queue. Một lỗi process ban đầu đã tạo ra ảnh hưởng ở cấp service và dependency dùng chung.

Có thể mô tả chuỗi lan truyền:

~~~mermaid
flowchart TD
    A[Process A bị treo] --> B[Traffic chuyển sang replica B]
    B --> C[Replica B quá tải]
    C --> D[Database timeout]
    D --> E[Client và worker retry]
    E --> F[Queue và database tăng tải]
    F --> G[Hành trình người dùng suy giảm]
~~~

Sơ đồ là ví dụ về cascading failure. Trong kiểm thử, hãy quan sát cả điểm bắt đầu, đường lan truyền và cơ chế ngăn chặn:

- Timeout và deadline có giới hạn theo ngân sách request đầu cuối không?
- Retry có bounded, backoff và jitter không?
- Circuit breaker có cô lập dependency lỗi không?
- Backpressure và load shedding có bảo vệ chức năng cốt lõi không?
- Replica dự phòng có đủ capacity để tiếp nhận tải không?
- Queue có giới hạn và có thể xử lý backlog sau khi phục hồi không?

Không nên chỉ kiểm tra thành phần trực tiếp bị lỗi. Phải đo cả service phụ thuộc, các thành phần dùng chung và hành trình người dùng cuối.

## 11. Ma trận phạm vi lỗi và bằng chứng cần thu thập

Ma trận dưới đây có thể dùng để lập kế hoạch kiểm thử. Các tiêu chí cần điều chỉnh theo kiến trúc và cam kết dịch vụ.

| Phạm vi | Cách mô phỏng hoặc kiểm tra | Tín hiệu quan sát | Bằng chứng phục hồi |
|---|---|---|---|
| Process | Kill/crash một process, tạo deadlock hoặc hung process trong môi trường thử | Process health, restart, request error, queue | Request thành công trở lại, công việc được xử lý/đối soát |
| Container/workload | Dừng hoặc evict một container/pod/task | Scheduler event, readiness, restart count, placement | Workload thay thế healthy và traffic ổn định |
| Host/node | Cô lập hoặc mô phỏng mất một host/node | Node status, replica count, resource saturation | Replica được đặt ở node khác, SLI phục hồi |
| Rack/cluster | Cô lập nhóm node hoặc mô phỏng lỗi storage/network chung | Quorum, storage latency, node reachability | Cluster đạt quorum, dữ liệu và workload ổn định |
| Availability zone | Chặn traffic hoặc mô phỏng mất một zone theo kế hoạch | Routing, cross-zone latency, replica placement | Zone khác nhận tải, dependency và dữ liệu sẵn sàng |
| Region | Diễn tập failover sang region dự phòng | Replication lag, DNS/routing, capacity, RTO/RPO | Hành trình nghiệp vụ hoạt động và dữ liệu được đối soát |
| Khu vực/nhà cung cấp | Kiểm tra kịch bản mất nhiều region hoặc dependency/provider chung | Đường kết nối, identity, DNS, control plane, quota | Quy trình dự phòng ngoài phạm vi ảnh hưởng được xác minh |

Mỗi lần chạy cần lưu ít nhất: thời điểm bắt đầu fault, thời điểm phát hiện, thời điểm chuyển đổi, thời điểm hành trình phục hồi, phạm vi traffic bị ảnh hưởng, dữ liệu thiếu hoặc sai lệch, cấu hình và phiên bản hệ thống. Nếu có RTO/RPO, phải đo thực tế từ timestamp và kiểm tra dữ liệu sau phục hồi.

## 12. Thiết kế kiểm thử theo mức độ mở rộng của failure scope

Một cách tiếp cận an toàn là bắt đầu ở phạm vi nhỏ, xác minh cơ chế, sau đó mới mở rộng đến miền lỗi lớn hơn khi môi trường và điều kiện cho phép.

1. **Process:** dừng một process và xác minh restart, routing, request đang chạy.
2. **Workload:** xóa hoặc evict một workload và xác minh scheduler tạo bản thay thế.
3. **Host/node:** mô phỏng node unavailable và kiểm tra placement, capacity, volume.
4. **Zone:** cô lập một zone trong môi trường diễn tập để kiểm tra failover và dependency liên zone.
5. **Region:** chạy bài diễn tập chuyển traffic và dữ liệu sang region dự phòng.
6. **Khu vực/nhà cung cấp:** tabletop exercise hoặc diễn tập có phạm vi giới hạn để xác minh các dependency ngoài khu vực chính.

Mỗi bước cần có giả thuyết, điều kiện ban đầu, tải, SLI/SLO, điều kiện dừng và phương án khôi phục. Không mở rộng mức fault injection khi bước trước còn lỗi dữ liệu, không có quan sát đầy đủ hoặc chưa chứng minh được khả năng phục hồi.

Một số lỗi cấp region hoặc địa lý không thể mô phỏng hoàn toàn trong môi trường thử. Khi đó, kết hợp fault injection cho các thành phần đại diện, diễn tập quy trình vận hành, kiểm tra cấu hình dự phòng và đánh giá dependency. Ghi rõ mức độ mô phỏng để tránh kết luận vượt quá bằng chứng.

## 13. Ví dụ đặc tả một bài kiểm thử host failure

Ví dụ sau giả định service có ba replica trên ba host riêng biệt. Mục tiêu là xác minh mất một host không làm hành trình đặt đơn vi phạm mục tiêu đã thống nhất.

~~~yaml
scenario: order-service-host-failure
objective: Verify order flow remains available after one host is lost
failure_scope:
  level: host
  target: one-test-node
preconditions:
  - Three replicas are healthy
  - Replicas are placed on separate hosts
  - Baseline SLI and representative load are recorded
  - Test traffic is isolated from unrelated tenants
injection:
  fault: host-unavailable
  duration: controlled-test-window
observations:
  - healthy_replica_count
  - order_success_rate
  - order_latency_p95
  - cpu_and_memory_per_host
  - connection_pool_usage
  - queue_depth
  - scheduler_replacement_events
acceptance:
  - Remaining replicas continue serving the critical order journey
  - Error rate and latency remain within the approved objective
  - No duplicate or missing order is detected
  - Replacement workload becomes healthy within the recovery target
  - Service returns to stable baseline after the host is restored
stop_conditions:
  - Critical SLI exceeds the agreed safety threshold
  - Data inconsistency or duplicate order is detected
  - Remaining hosts approach unsafe saturation
recovery:
  - Stop fault injection and restore node availability
  - Verify replica placement and health
  - Reconcile in-flight requests and order records
evidence:
  - Metrics, logs, traces, scheduler events, timestamps, reconciliation
~~~

Kịch bản phải được chạy trong môi trường được phép và có cách dừng rõ ràng. Nếu không thể làm host unavailable thật, có thể mô phỏng mất node ở lớp điều phối; khi báo cáo, phân biệt rõ mô phỏng node với sự cố vật lý host.

## 14. Những sai lầm thường gặp

- **Đồng nhất container với host:** nhiều container có thể chia sẻ kernel, disk và network của cùng host.
- **Coi node khác nhau là failure domain hoàn toàn độc lập:** các node có thể cùng rack, zone, storage, switch hoặc control plane.
- **Cho rằng nhiều AZ bảo vệ mọi dependency:** database, DNS, identity, secret hoặc endpoint dùng chung có thể vẫn là điểm lỗi chung.
- **Coi multi-region đồng nghĩa với disaster recovery đã sẵn sàng:** dữ liệu, quota, secret, network, routing và runbook cần được kiểm tra.
- **Chỉ thử dừng một process:** không chứng minh được khả năng chịu lỗi host, zone hoặc region.
- **Không chạy tải đại diện:** failover có thể thành công lúc nhàn rỗi nhưng thất bại khi replica còn lại nhận toàn bộ traffic.
- **Chỉ đo health check:** health check xanh không chứng minh hành trình nghiệp vụ hoặc dữ liệu đã phục hồi.
- **Không kiểm tra dependency và control plane:** data plane có thể tiếp tục chạy trong một thời gian nhưng không thể scale, thay thế workload hoặc nhận cấu hình.
- **Không kiểm tra failback:** chuyển sang vùng dự phòng có thể thành công nhưng quay về vùng chính gây split-brain hoặc ghi dữ liệu lệch.
- **Khẳng định kết quả quá rộng:** mô phỏng network block không đại diện đầy đủ cho mất điện, storage hoặc sự cố vật lý của cả zone.

## 15. Checklist đánh giá failure scope

- [ ] Đã xác định process, workload, host/node, rack/cluster, zone, region và các miền địa lý liên quan.
- [ ] Đã phân biệt failure scope, failure domain và blast radius.
- [ ] Đã lập bản đồ placement và xác minh replica nằm ở các miền lỗi dự kiến.
- [ ] Đã liệt kê dependency dùng chung: network, storage, DNS, identity, secret, control plane và nhà cung cấp.
- [ ] Đã xác định lỗi trực tiếp và khả năng lan truyền qua retry, backlog hoặc quá tải.
- [ ] Đã có kịch bản cho từng lớp lỗi phù hợp với yêu cầu dịch vụ.
- [ ] Tải kiểm thử đại diện cho điều kiện vận hành và tải sau failover.
- [ ] Có SLI/SLO, điều kiện dừng và người chịu trách nhiệm.
- [ ] Đã kiểm tra request/message đang xử lý, idempotency và tính nhất quán dữ liệu.
- [ ] Đã đo thời gian phát hiện, failover, phục hồi và RTO/RPO khi áp dụng.
- [ ] Đã xác minh hành trình nghiệp vụ ổn định sau khi fault được loại bỏ.
- [ ] Đã kiểm tra failback hoặc quy trình phục hồi topology khi cần.
- [ ] Kết luận nêu rõ loại mô phỏng, phạm vi đã thử và giới hạn bằng chứng.

## 16. Ghi nhớ

Failure scope mô tả phạm vi thành phần và chức năng bị ảnh hưởng; failure domain mô tả nhóm tài nguyên có thể cùng chịu một loại sự cố; blast radius mô tả mức tác động thực tế. Phân tích từ process đến container, host, rack/cluster, availability zone, region và khu vực/nhà cung cấp giúp phát hiện các điểm lỗi chung mà số lượng replica đơn thuần không thể loại bỏ.

Kiểm thử độ tin cậy cần xác minh từng ranh giới dự phòng bằng kịch bản phù hợp, tải đại diện, quan sát dependency, kiểm tra dữ liệu và bằng chứng phục hồi. Một kết luận chỉ có giá trị trong phạm vi và điều kiện đã được kiểm thử; muốn tuyên bố chịu được lỗi ở lớp lớn hơn, cần có bằng chứng tương ứng về failover, capacity, RTO/RPO và hành trình người dùng.
