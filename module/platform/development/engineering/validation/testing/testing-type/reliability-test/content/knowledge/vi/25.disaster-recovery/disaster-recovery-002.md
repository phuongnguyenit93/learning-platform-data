# Mất host, vùng hoặc khu vực theo phạm vi kiến trúc

Một dịch vụ có thể được triển khai trên nhiều máy nhưng vẫn có một điểm lỗi duy nhất: các máy cùng nằm trên một host vật lý, dùng chung một rack, cùng phụ thuộc một availability zone hoặc cùng kết nối qua một vùng mạng. Khi một failure domain mất khả năng hoạt động, nhiều thành phần tưởng như độc lập có thể cùng ngừng phục vụ. Vì vậy, kiểm thử khôi phục thảm họa cần xác định rõ phạm vi kiến trúc bị mất: một host, một vùng khả dụng (availability zone) hay cả một khu vực địa lý (region).

Ba phạm vi này có mức ảnh hưởng, cơ chế phát hiện và cách phục hồi khác nhau. Mất host thường là lỗi cục bộ trong một failure domain nhỏ; mất zone có thể làm mất đồng thời nhiều host, mạng và dịch vụ nền tảng; mất region có thể làm gián đoạn toàn bộ hạ tầng ứng dụng, dữ liệu và các dependency đặt trong khu vực đó. Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào cách đọc kiến trúc, xây kịch bản mất host/zone/region, kiểm tra failover và xác minh dữ liệu cùng RTO/RPO.

## 1. Failure domain quyết định phạm vi của sự cố

**Failure domain** là phạm vi tài nguyên có thể cùng bị ảnh hưởng bởi một nguyên nhân hoặc sự kiện. Một kiến trúc có nhiều instance chỉ giảm rủi ro khi các instance không cùng phụ thuộc vào một failure domain duy nhất.

Ví dụ, ba instance ứng dụng có thể trông như ba bản sao độc lập, nhưng nếu cả ba chạy trên cùng một host thì host failure có thể làm mất cả ba. Tương tự, nhiều host ở cùng một zone vẫn có thể cùng mất kết nối do lỗi mạng, nguồn điện hoặc control plane của zone. Hai zone khác nhau trong cùng region có thể vẫn dùng chung dịch vụ định danh, storage control plane hoặc một dependency regional.

| Phạm vi | Ví dụ tài nguyên bị ảnh hưởng | Câu hỏi kiến trúc chính |
|---|---|---|
| Host | Một máy vật lý/VM host, hypervisor hoặc node cụ thể | Replica có được đặt trên host khác và traffic có được chuyển đi không? |
| Rack/cluster (nếu kiến trúc có phân tầng này) | Một rack, nhóm node hoặc cụm mạng dùng chung | Các node có thật sự tách biệt về nguồn điện, switch và failure domain không? |
| Availability zone (AZ) | Nhiều host, mạng và dịch vụ hạ tầng trong một vùng khả dụng | Workload, quorum và dữ liệu có tiếp tục hoạt động khi mất toàn bộ zone không? |
| Region | Nhiều AZ và các dịch vụ regional trong một khu vực địa lý | Có thể chuyển hành trình và dữ liệu sang region khác khi region chính không dùng được không? |

Các tên gọi và ranh giới cụ thể phụ thuộc nhà cung cấp và kiến trúc triển khai. Không nên mặc định mọi cloud provider định nghĩa AZ hoặc region giống nhau. Hãy dùng topology thực tế và failure domain được cam kết trong thiết kế của hệ thống.

## 2. Mất host: lỗi cục bộ nhưng có thể gây tác động rộng

Host failure xảy ra khi một máy chủ hoặc host ảo hóa không còn cung cấp tài nguyên cho workload. Nguyên nhân có thể là phần cứng, hypervisor, kernel panic, mất nguồn, lỗi storage cục bộ hoặc host bị cô lập khỏi mạng.

Nếu replica được phân bố đúng, bộ điều phối có thể phát hiện node không khỏe và tạo workload thay thế trên host khác. Load balancer hoặc service discovery sau đó ngừng gửi traffic đến instance đã mất. Tuy nhiên, vẫn cần kiểm tra các tình huống sau:

- Nhiều replica có vô tình được đặt trên cùng host hoặc cùng nhóm tài nguyên không?
- Health check phát hiện host mất trong bao lâu; có false positive khi chỉ mạng chập chờn không?
- Scheduler có đủ capacity ở host khác để khởi động replica thay thế không?
- Persistent volume có thể được gắn lại an toàn và đúng thứ tự không?
- Request đang xử lý có timeout; client retry có tạo giao dịch trùng không?
- Instance mới có đủ cache/config/secret và có thể phục vụ trước khi readiness đạt không?

Mất host thường có thể được xử lý bằng rescheduling hoặc restart trong cùng zone. Nhưng nếu host chứa local state duy nhất, local disk chưa replicate hoặc có một dependency gắn cứng với node, phạm vi tác động có thể vượt khỏi dự kiến.

**Ví dụ:** một worker xử lý event bị dừng cùng host. Broker vẫn giữ message chưa ACK và phân phối lại cho worker khác. Bài test cần xác minh worker mới có thể tiếp tục, idempotency ngăn tác dụng nghiệp vụ trùng và queue không mất event. Nếu worker ACK trước khi commit dữ liệu, host failure có thể làm mất công việc dù broker vẫn khỏe.

## 3. Mất availability zone: nhiều thành phần có thể cùng biến mất

Một AZ thường bao gồm nhiều host và các thành phần hạ tầng có phạm vi lỗi chung. Mất zone có thể làm mất đồng thời ứng dụng, database replica, cache, broker node, load balancer endpoint hoặc đường mạng.

Kịch bản AZ failure cần kiểm tra nhiều hơn việc một instance khởi động lại:

- Workload còn đủ replica ở các AZ còn lại không?
- Load balancer và service discovery có loại endpoint của AZ lỗi không?
- Database còn đủ quorum hoặc có thể bầu primary mới không?
- Replica còn lại có đủ capacity để nhận traffic và xử lý backlog không?
- Message broker có đủ replica/partition leader để tiếp tục nhận và phát message không?
- Storage có bản sao ngoài AZ lỗi và có thể truy cập từ AZ khác không?
- Các dependency dùng chung có thực sự nằm ngoài AZ bị mất không?

Một hệ thống có ba AZ không đồng nghĩa có thể chịu mất bất kỳ một AZ. Nếu quorum cần hai node nhưng hai node cùng nằm trong một AZ, hoặc database chỉ có một bản ghi mới nhất trong AZ đó, thiết kế vẫn có thể mất khả năng ghi hoặc mất dữ liệu khi zone biến mất.

Sau khi chuyển traffic, cần đánh giá tải dồn vào các AZ còn lại. Hệ thống có thể vẫn hoạt động nhưng p99 tăng, connection pool cạn hoặc autoscaler không kịp mở rộng. Availability chỉ là một phần của kết quả; cần đo SLI/SLO và tính nhất quán dưới capacity suy giảm.

## 4. Mất region: kịch bản disaster recovery ở cấp địa lý

Region failure có phạm vi rộng hơn AZ failure. Một region có thể mất kết nối, control plane hoặc nhiều dịch vụ regional; ứng dụng, database, object storage, key management, queue và các endpoint có thể đồng thời không truy cập được.

Khôi phục ở cấp region thường cần một region dự phòng đã được chuẩn bị trước hoặc một quy trình dựng lại từ backup. Các kiến trúc phổ biến gồm:

- **Pilot light:** giữ một tập thành phần dữ liệu/dịch vụ tối thiểu ở region dự phòng; mở rộng khi cần phục hồi.
- **Warm standby:** duy trì bản sao ứng dụng và dữ liệu ở trạng thái gần sẵn sàng, nhưng có thể chưa nhận toàn bộ traffic.
- **Active-passive:** một region phục vụ chính, region khác sẵn sàng tiếp quản theo quy trình failover.
- **Active-active:** nhiều region cùng phục vụ traffic; cần xử lý routing, ghi dữ liệu đa vùng, xung đột và tính nhất quán.
- **Backup-and-restore:** phục hồi từ backup và log sang region khác khi không có môi trường dự phòng sẵn sàng.

Mỗi mô hình có trade-off về chi phí, độ phức tạp, RTO và RPO. Active-active không tự động có RPO bằng không; kết quả phụ thuộc replication semantics, conflict resolution và nguồn dữ liệu chuẩn. Backup-and-restore cũng không thể đạt RTO ngắn nếu dung lượng dữ liệu lớn, storage xa hoặc quy trình khởi tạo ứng dụng mất nhiều thời gian.

Khi test region failure, phải xác định cả những dependency tưởng như ngoài ứng dụng: DNS, identity provider, secrets/key management, certificate authority, artifact registry, observability backend, control plane, message broker và hệ thống thanh toán bên ngoài. Nếu region dự phòng vẫn phụ thuộc vào một dịch vụ chỉ có ở region chính, failover có thể không hoàn tất.

## 5. Phân tích blast radius và dependency theo từng phạm vi

Trước khi tiêm lỗi, lập sơ đồ dependency và đánh dấu nơi đặt từng thành phần. Một ma trận đơn giản giúp phát hiện các điểm phụ thuộc chung:

| Thành phần | Host A | AZ 1 | AZ 2 | Region 1 | Region 2 | Cần kiểm tra |
|---|---|---|---|---|---|---|
| API instances | Có | Có | Có | Có | Có | Replica placement và routing |
| Database primary/replica | Primary | Primary | Replica | Có | Replica/standby | Quorum, replication và quyền ghi |
| Message broker | Node 1 | Node 1 | Node 2 | Có | Có/không tùy thiết kế | Partition replication và leader election |
| Object storage | Không gắn host | Regional | Regional | Có | Có/replicated | Durability và khả năng đọc cross-region |
| DNS/identity/secrets | Tùy dịch vụ | Có thể dùng chung | Có thể dùng chung | Có thể regional | Có thể regional | Dependency ngoài failure domain |

Đây là ví dụ cách lập ma trận, không phải topology mặc định. Hãy thay bằng vị trí và quan hệ thực tế của từng thành phần.

**Blast radius** là phạm vi người dùng, tenant, service hoặc dữ liệu chịu tác động. Một failure có thể được giới hạn ở một host nếu replica và routing đúng; có thể ảnh hưởng cả AZ nếu tài nguyên dùng chung; hoặc ảnh hưởng toàn bộ hành trình khi một regional dependency duy nhất mất.

Đánh giá blast radius bằng các chiều:

- Số lượng và tỷ lệ request/transaction bị ảnh hưởng.
- Tenant, vùng, endpoint và nhóm người dùng bị ảnh hưởng.
- Service và dependency nào cùng suy giảm.
- Dữ liệu hoặc event có nguy cơ mất, trùng hoặc bị stale.
- Chức năng nào vẫn có thể chạy ở chế độ degraded.
- Thời gian từ failure đến phát hiện, mitigation và phục hồi.

## 6. Failover: chuyển traffic và quyền ghi an toàn

Failover là quá trình chuyển workload từ thành phần hoặc failure domain bị lỗi sang thành phần dự phòng. Một quy trình failover đáng tin cậy cần xử lý nhiều bước:

1. Phát hiện failure bằng health check, heartbeat, quorum hoặc tín hiệu độc lập.
2. Xác định phạm vi và quyết định failover theo policy.
3. Ngừng hoặc fencing thành phần cũ nếu có nguy cơ vẫn tiếp tục ghi.
4. Chọn replica/region đủ dữ liệu và đủ capacity.
5. Chuyển routing, DNS, load balancer hoặc service discovery.
6. Mở traffic theo từng bước, theo dõi SLI và trạng thái dependency.
7. Đối soát dữ liệu và xác nhận hành trình người dùng.

Một rủi ro lớn là **split-brain**: hai node hoặc hai region cùng tin rằng mình là primary và cùng nhận ghi. Cần có quorum, lease, fencing token hoặc cơ chế tương đương để bảo đảm chỉ một phía có quyền ghi theo mô hình dữ liệu. Chỉ đổi DNS hoặc route không tự bảo đảm node cũ ngừng ghi.

Với active-active, có thể cho phép ghi ở nhiều region nhưng phải định nghĩa cách xử lý xung đột và consistency. Không được giả định mọi loại dữ liệu đều có thể merge an toàn. Ví dụ số dư tài khoản, tồn kho hoặc trạng thái thanh toán thường cần invariant nghiệp vụ nghiêm ngặt.

## 7. Replication và tính nhất quán dữ liệu khi mất phạm vi

Failover có thể làm thay đổi nơi đọc/ghi và điểm dữ liệu mới nhất có thể truy cập. Cần hiểu replication mode:

- **Synchronous replication:** xác nhận ghi có thể chờ replica nhận hoặc commit theo policy. Có thể giảm nguy cơ mất dữ liệu nhưng tăng latency và phụ thuộc khả năng liên lạc giữa các failure domain.
- **Asynchronous replication:** primary có thể xác nhận ghi trước khi replica nhận đủ dữ liệu. Failover sang replica có thể mất các ghi gần nhất; RPO phụ thuộc replication lag và điểm dữ liệu nhất quán.
- **Quorum-based replication:** số node xác nhận đọc/ghi ảnh hưởng đến availability và consistency khi một phần topology mất. Cần hiểu quorum theo hệ thống cụ thể.
- **Log/event replication:** cần kiểm tra sequence, checkpoint, consumer offset và khả năng replay khi một node hoặc region mất.

Các bằng chứng cần thu:

- Replication lag và log sequence trước, trong và sau fault.
- Transaction ID hoặc event ID của các thao tác đã ACK.
- Điểm dữ liệu nhất quán cuối cùng ở region/replica dự phòng.
- Số bản ghi thiếu, trùng hoặc sai thứ tự sau failover.
- Kết quả reconciliation với nguồn chuẩn độc lập.
- Thời điểm replica bắt kịp và trạng thái read-after-write/freshness.

Không dùng riêng replication lag để kết luận RPO đạt. Cần đối chiếu thao tác đã xác nhận và dữ liệu thực tế sau phục hồi. Với event processing, kiểm tra cả message chưa ACK, retry, dead-letter và tác dụng nghiệp vụ có bị lặp hay không.

## 8. RTO và RPO theo host, AZ và region

RTO và RPO cần được định nghĩa cho từng hành trình và failure scope. Mất host có thể có mục tiêu phục hồi ngắn vì workload được reschedule trong cùng AZ; mất AZ có thể cần bầu leader và chuyển traffic; mất region có thể cần kích hoạt standby hoặc restore dữ liệu.

- **RTO (Recovery Time Objective):** thời gian tối đa để hành trình hoặc dịch vụ trở lại mức hoạt động được chấp nhận. Đo từ mốc failure đã thống nhất đến khi SLI/SLO thực sự phục hồi, không chỉ đến khi instance/region báo healthy.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận. Đo bằng điểm dữ liệu nhất quán cuối cùng sau phục hồi so với các ghi đã xác nhận trước sự cố.

Ví dụ một ma trận mục tiêu (các giá trị phải được chủ dịch vụ phê duyệt):

| Failure scope | Cơ chế phục hồi có thể dùng | Bằng chứng RTO | Bằng chứng RPO |
|---|---|---|---|
| Host | Restart/reschedule trên host khác | Thời gian phát hiện, schedule, readiness và SLI phục hồi | Ghi đã ACK còn tồn tại sau restart/reattach |
| AZ | Chuyển traffic sang AZ khác, failover database/broker | Thời gian routing, leader election và hành trình đạt SLO | Reconciliation với replica/log ở AZ còn lại |
| Region | Kích hoạt standby hoặc restore ở region khác | Thời gian DNS/routing, ứng dụng và dependency sẵn sàng | Điểm phục hồi dữ liệu, log replay và giao dịch thiếu/trùng |

Không nên gán một RTO/RPO chung cho toàn hệ thống nếu các hành trình có mức quan trọng khác nhau. Checkout, đọc catalog, báo cáo và notification có thể có mục tiêu phục hồi khác nhau. Phải nêu rõ dịch vụ nào cần phục hồi trước và chức năng nào có thể chạy degraded.

## 9. Thiết kế thí nghiệm theo phạm vi kiến trúc

Một bài DR test cần giả thuyết riêng cho mỗi phạm vi. Không nên suy ra khả năng chịu mất region từ một lần dừng host.

**Mất host:**

1. Chọn một host chứa workload có replica dự phòng ở host khác.
2. Chạy workload đại diện và ghi baseline.
3. Dừng hoặc cô lập host theo cơ chế được phê duyệt.
4. Xác minh instance bị loại khỏi routing, replica thay thế sẵn sàng và hành trình tiếp tục.
5. Đối soát request đang xử lý, transaction đã ACK và dữ liệu sau restart.

**Mất AZ:**

1. Xác minh topology có workload, dữ liệu và dependency ở nhiều AZ.
2. Đo baseline trên toàn hành trình.
3. Cô lập AZ thử nghiệm theo kế hoạch, bảo đảm chỉ tác động đúng failure domain.
4. Quan sát quorum, database/broker failover, routing và capacity ở AZ còn lại.
5. Đo SLI/SLO, backlog, replication và tính nhất quán; kiểm tra khả năng failback nếu có trong phạm vi.

**Mất region:**

1. Xác định region chính, region dự phòng, replication mode, DNS/routing và các dependency ngoài region.
2. Chuẩn bị dữ liệu test và danh sách transaction ID đã xác nhận.
3. Thực hiện diễn tập cô lập region chính hoặc chạy quy trình DR trong môi trường chuyên biệt.
4. Kích hoạt standby/restore, chuyển traffic và kiểm tra identity, secrets, storage, broker cùng các dependency.
5. Đo RTO/RPO, chạy hành trình người dùng và đối soát dữ liệu ở region dự phòng.
6. Nếu test cả failback, xác định cách đồng bộ dữ liệu ngược, chuyển quyền ghi và tránh split-brain.

Mỗi bài test cần ghi fault scope, thời điểm, workload, cấu hình, topology, điều kiện dừng và nguồn bằng chứng. Nếu chỉ mô phỏng mất region bằng cách chặn một endpoint ứng dụng nhưng các dependency regional vẫn hoạt động, kết luận phải giới hạn theo phạm vi đã mô phỏng.

## 10. Tiếp tục workload trong khi failover

Trong nhiều tình huống thực tế, request và event vẫn đến khi một host, AZ hoặc region bị mất. Vì vậy, nếu mục tiêu là đánh giá hành vi dưới tải, workload cần tiếp tục qua baseline, fault và recovery theo cùng mô hình đã định.

Theo dõi:

- Offered load và achieved throughput để biết hệ thống có xử lý đủ request mới không.
- Error rate, p95/p99 và tỷ lệ transaction hoàn tất theo từng journey.
- Queue depth, retry backlog và thời gian drain sau failover.
- CPU, memory, connection pool và capacity headroom ở failure domain còn lại.
- Số lần đổi leader, reconnect, DNS lookup hoặc routing update.
- Replication lag, event sequence và trạng thái dữ liệu.

Nếu giảm tải trong recovery, queue có thể drain nhanh một cách giả tạo. Cần giữ workload nếu điều kiện an toàn cho phép, đồng thời đặt stop condition để giới hạn blast radius. Với region failover, workload có thể được chuyển dần theo tỷ lệ traffic thay vì chuyển toàn bộ ngay lập tức; phải ghi rõ lịch chuyển và cách tính SLI trong từng giai đoạn.

## 11. Phục hồi về phạm vi cũ và tránh split-brain khi failback

Sau khi host, AZ hoặc region cũ trở lại, không nên tự động chuyển traffic hoặc quyền ghi về ngay. Failure domain cũ có thể chứa dữ liệu cũ, node chưa đồng bộ hoặc cấu hình đã lệch.

Failback cần quy trình riêng:

1. Xác minh failure domain cũ ổn định và không còn fault.
2. Đồng bộ dữ liệu từ phía đang phục vụ về phía quay lại theo đúng replication policy.
3. Xác nhận replica bắt kịp, checksum/invariant đạt và không còn transaction chưa rõ trạng thái.
4. Fencing hoặc chuyển quyền ghi theo trình tự để chỉ có một primary hợp lệ.
5. Chuyển traffic theo từng bước và theo dõi SLI/SLO.
6. Xác nhận queue, event và cache đã hội tụ; lưu timeline và quyết định failback.

Failback có thể được hoãn nếu region dự phòng đang ổn định và việc quay lại làm tăng rủi ro. Mục tiêu là khôi phục kiến trúc mong muốn một cách có kiểm soát, không phải chuyển về ngay bằng mọi giá.

## 12. Bằng chứng và tiêu chí PASS/FAIL/INCONCLUSIVE

Một kết luận DR cần chứng minh cả failure scope lẫn hành vi phục hồi.

**PASS** khi:

- Fault được tiêm đúng host/AZ/region theo giả thuyết và có bằng chứng độc lập.
- Các thành phần dự phòng, quorum và routing hoạt động theo thiết kế.
- Hành trình quan trọng nằm trong SLI/SLO hoặc mức degraded được chấp nhận.
- Blast radius không vượt giới hạn.
- Dữ liệu đã xác nhận được bảo toàn trong RPO; không có mất/trùng giao dịch ngoài chính sách.
- Dịch vụ và dữ liệu phục hồi trong RTO/RPO; queue/replica được xác minh.
- Telemetry và timeline đủ để tái dựng sự kiện.

**FAIL** khi fault hợp lệ và có bằng chứng vi phạm tiêu chí bắt buộc: mất quorum, split-brain, blast radius quá lớn, mất ghi đã ACK, RTO/RPO vượt mục tiêu hoặc hành trình không phục hồi.

**INCONCLUSIVE** khi fault không tác động đúng failure domain, workload/telemetry không hợp lệ, không xác định được topology thực tế hoặc thiếu nguồn chuẩn để đối soát; chưa có vi phạm bắt buộc khác đã xác minh.

Bằng chứng nên bao gồm sơ đồ topology, danh sách node/zone/region, fault event ID, timeline, routing/DNS changes, leader/quorum events, metric, log, trace, transaction ledger, replication status và reconciliation report.

## 13. Điều kiện dừng và giới hạn phạm vi

Mất host, AZ hoặc region có thể tác động đến hệ thống dùng chung. Trước khi chạy, cần xác định phạm vi cô lập, người chịu trách nhiệm, kill switch và ngưỡng dừng.

Các điều kiện dừng có thể gồm:

- Traffic hoặc dữ liệu ngoài môi trường/tenant được phép bị ảnh hưởng.
- Có dấu hiệu split-brain, hai primary cùng ghi hoặc quorum không rõ.
- Phát hiện mất dữ liệu, sai quyền truy cập hoặc vi phạm cách ly tenant.
- Capacity ở failure domain còn lại vượt giới hạn an toàn.
- DNS/routing chuyển traffic ra ngoài phạm vi thử nghiệm.
- Telemetry mất khả năng theo dõi trạng thái quan trọng.
- Thời gian fault hoặc blast radius vượt giới hạn đã phê duyệt.

Khi dừng, ưu tiên loại bỏ fault theo runbook, giữ một phía ghi có thẩm quyền, khôi phục routing an toàn và đối soát dữ liệu. Không tự ý bật lại cả hai phía cùng nhận ghi để “khôi phục nhanh”. Nếu thử nghiệm trên production, phải có quy trình vận hành và phê duyệt tương ứng; nội dung bài test cần giới hạn đúng môi trường và quyền đã được cấp.

## 14. Ví dụ thực hành: mất một AZ của nền tảng đặt hàng

Giả sử nền tảng đặt hàng triển khai API ở ba AZ. Database có primary ở AZ 1, replica ở AZ 2 và AZ 3; message broker phân bố partition replica trên nhiều AZ. Object storage có bản sao theo chính sách của nền tảng. Region dự phòng được duy trì ở trạng thái warm standby.

Nhóm muốn kiểm chứng giả thuyết: khi AZ 1 mất hoàn toàn, hệ thống có thể chuyển quyền ghi sang database replica đủ dữ liệu, tiếp tục nhận đơn trong hai AZ còn lại và giữ dữ liệu đã xác nhận trong RPO.

**Chuẩn bị:** lập manifest topology, xác định quorum, replication mode, routing, dependency ngoài AZ và mục tiêu SLI/SLO/RTO/RPO. Tạo workload đơn hàng với transaction ID và idempotency key riêng; ghi ledger của các giao dịch đã ACK.

**Baseline:** chạy tải đại diện, ghi error rate, p99, throughput, queue, replication lag và trạng thái dữ liệu.

**Fault:** cô lập AZ 1 theo cơ chế test được phê duyệt. Xác minh các node mục tiêu thực sự mất kết nối. Quan sát leader election, fencing, routing và capacity ở AZ 2/3; workload tiếp tục nếu điều kiện an toàn cho phép.

**Recovery:** đo thời điểm database có primary hợp lệ, API phục vụ lại, SLI/SLO đạt ngưỡng và queue bắt đầu drain. Tiếp tục tải để kiểm tra capacity sau khi mất một AZ.

**Validation:** đối chiếu ledger với database, kiểm tra không có đơn trùng hoặc ghi đã ACK bị mất ngoài RPO, xác minh message/replica catch-up và kiểm tra quyền ghi duy nhất. Nếu AZ 1 quay lại, thực hiện failback riêng theo runbook và chỉ chuyển traffic sau khi dữ liệu đã hội tụ.

Nếu hệ thống chỉ phục hồi endpoint nhưng chưa có quyền ghi an toàn hoặc dữ liệu chưa được đối soát, chưa thể kết luận DR đạt. Nếu region dự phòng không được kích hoạt trong bài test, không thể dùng kết quả này để khẳng định region-level disaster recovery.

## 15. Mẫu kế hoạch diễn tập mất failure domain

Mẫu sau giúp ghi phạm vi, giả thuyết, fault và bằng chứng. Các giá trị phải thay bằng topology và mục tiêu được phê duyệt.

```yaml
disaster_recovery_experiment:
  experiment_id: order-platform-az-loss-01
  failure_scope:
    level: availability_zone
    target: zone-1
    affected_components:
      - api-nodes
      - database-primary
      - broker-nodes
  hypothesis:
    - traffic_moves_to_surviving_zones
    - one_authoritative_write_primary_remains
    - acknowledged_orders_are_preserved_within_rpo
    - critical_journey_returns_within_rto
  topology:
    application_replica_map: approved-reference
    database_replication_mode: approved-mode
    quorum_policy: approved-policy
    surviving_capacity: approved-capacity
  workload:
    model: approved-load-model
    arrival_rate: approved-rate
    continue_during_fault: true
    continue_during_recovery: true
  fault:
    method: controlled_zone_isolation
    fault_id: az-loss-fault-01
    duration: approved-window
  measurements:
    - journey_success_rate
    - end_to_end_p99
    - failover_duration
    - queue_depth_and_drain
    - replication_lag
    - acknowledged_transaction_reconciliation
  targets:
    rto: approved-rto
    rpo: approved-rpo
  stop_conditions:
    - split_brain_or_ambiguous_write_authority
    - out_of_scope_impact
    - data_integrity_violation
    - surviving_capacity_safety_limit
  evidence:
    - topology_manifest
    - fault_injector_timeline
    - routing_and_quorum_events
    - metrics_logs_traces
    - post_recovery_reconciliation
```

## 16. Những sai lầm thường gặp

- **Coi nhiều instance là nhiều failure domain.** Các instance có thể cùng nằm trên một host hoặc phụ thuộc chung một zone.
- **Dùng host restart để kết luận AZ/region DR đạt.** Phạm vi fault chưa bao phủ kiến trúc lớn hơn.
- **Không lập bản đồ dependency regional.** DNS, identity, secrets, storage hoặc broker có thể vẫn phụ thuộc region chính.
- **Chỉ đo endpoint availability.** Bỏ sót quorum, quyền ghi, queue, dữ liệu và hành trình nghiệp vụ.
- **Không kiểm tra capacity sau failover.** Các zone còn lại có thể nhận traffic nhưng không đủ tài nguyên.
- **Bỏ qua split-brain và fencing.** Hai phía có thể cùng ghi sau network partition hoặc failover sai.
- **Dùng replication lag thay cho RPO.** Cần đối soát các giao dịch đã xác nhận và điểm dữ liệu thực tế.
- **Coi network/DNS restored là service restored.** Ứng dụng và dữ liệu có thể cần thêm thời gian để phục hồi.
- **Failback ngay khi region cũ trở lại.** Dữ liệu có thể chưa hội tụ và quyền ghi chưa được chuyển an toàn.
- **Không giới hạn blast radius.** Một fault test có thể ảnh hưởng hệ thống dùng chung ngoài phạm vi dự kiến.

Kiểm tra mất host, zone và region cần dựa trên failure domain thực tế của kiến trúc. Mỗi cấp độ phải có giả thuyết, cơ chế failover, workload, tiêu chí dữ liệu và bằng chứng riêng. Khi đo được blast radius, SLI/SLO, quyền ghi, replication, RTO/RPO và quá trình failback, nhóm có thể xác định hệ thống thực sự chịu được phạm vi sự cố nào và phần nào vẫn cần cải thiện trước khi dựa vào kế hoạch disaster recovery.
