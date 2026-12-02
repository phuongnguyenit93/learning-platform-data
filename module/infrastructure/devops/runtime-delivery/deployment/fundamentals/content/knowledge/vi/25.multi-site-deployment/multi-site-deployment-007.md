# Kiểm chứng phương án phục hồi khi một miền lỗi không hoạt động

Hệ thống triển khai nhiều địa điểm thường được thiết kế để tiếp tục phục vụ khi một phần hạ tầng gặp sự cố. Tuy nhiên, việc có nhiều region, data center hoặc edge site không tự động bảo đảm khả năng phục hồi. Site dự phòng có thể thiếu capacity, dữ liệu có thể chưa đồng bộ, phiên bản ứng dụng có thể không tương thích hoặc routing có thể vẫn đưa request tới miền lỗi. Một kế hoạch chỉ liệt kê thao tác chuyển traffic mà chưa kiểm chứng dữ liệu, dependency và khả năng vận hành có thể thất bại đúng lúc cần dùng.

**Failure domain** là phạm vi hạ tầng hoặc thành phần có thể bị ảnh hưởng bởi cùng một nguyên nhân, ví dụ availability zone, region, data center, cluster, network segment hoặc một hệ thống dùng chung. **Recovery plan** mô tả cách duy trì hoặc khôi phục dịch vụ khi failure domain không còn hoạt động. Kiểm chứng recovery plan là quá trình chứng minh bằng thử nghiệm và bằng chứng rằng tổ chức có thể phát hiện sự cố, cô lập miền lỗi, chuyển hoặc khôi phục workload, bảo toàn dữ liệu và đưa dịch vụ về trạng thái ổn định trong các mục tiêu đã cam kết.

## 1. Xác định failure domain và phạm vi sự cố

Không phải mọi lỗi đều cần chuyển toàn bộ hệ thống sang site dự phòng. Trước tiên cần xác định miền lỗi nào không hoạt động và những thành phần nào thực sự bị ảnh hưởng.

Các failure domain thường gặp:

- **Process/container:** một process hoặc nhóm replica bị crash, nhưng node và network vẫn hoạt động.
- **Node/host:** máy chủ, hypervisor hoặc node pool không còn phục vụ workload.
- **Availability zone:** nhiều node, storage hoặc network trong cùng zone bị ảnh hưởng.
- **Region/data center:** control plane, network, storage hoặc dịch vụ nền tảng của cả vùng không khả dụng.
- **Network domain:** kết nối WAN, private link, DNS, routing hoặc firewall giữa các site bị gián đoạn.
- **Shared dependency:** identity provider, registry, database, broker, KMS hoặc control plane dùng chung gặp sự cố.
- **Administrative/security domain:** credential, policy hoặc tài khoản quản trị bị xâm phạm khiến một miền phải bị cô lập.

Phạm vi sự cố cần được ghi rõ theo service, region, cluster, tenant, luồng nghiệp vụ và dependency. Ví dụ, một region mất kết nối tới control plane nhưng workload vẫn chạy có thể cần quy trình vận hành độc lập; nó không giống tình huống toàn bộ region mất điện và không còn phục vụ request.

## 2. Phân biệt degraded operation, failover và disaster recovery

Ba trạng thái này có mục tiêu khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Degraded operation | Dịch vụ tiếp tục hoạt động với một phần chức năng hoặc capacity bị giảm | Một zone mất, các zone còn lại tiếp tục phục vụ với capacity thấp hơn |
| Failover | Chuyển vai trò hoặc traffic từ thành phần/site đang lỗi sang thành phần/site dự phòng | Chuyển primary database sang replica đã được promote |
| Disaster recovery (DR) | Khôi phục dịch vụ và dữ liệu sau sự cố lớn làm mất hoặc không thể sử dụng một miền | Khôi phục workload tại region khác sau khi region chính không thể hoạt động |

Failover có thể là một bước trong DR nhưng không phải lúc nào cũng đủ. Nếu chỉ chuyển traffic mà dữ liệu ở site dự phòng đã lỗi thời, dịch vụ có thể hoạt động nhưng trả về dữ liệu thiếu. Nếu site dự phòng không đủ capacity, failover thành công ở control plane nhưng vẫn gây quá tải ngay sau đó.

## 3. Xác định mục tiêu RTO và RPO

Recovery plan cần có mục tiêu đo được. Hai chỉ số thường dùng là:

- **Recovery Time Objective (RTO):** khoảng thời gian mục tiêu để khôi phục một dịch vụ hoặc luồng nghiệp vụ về mức hoạt động đã xác định sau sự cố.
- **Recovery Point Objective (RPO):** mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian dữ liệu có thể bị mất tính đến thời điểm sự cố.

Ví dụ, RTO 30 phút có nghĩa mục tiêu là khôi phục dịch vụ trong vòng 30 phút theo định nghĩa đã thống nhất. RPO 5 phút nghĩa là tổ chức chấp nhận tối đa khoảng 5 phút dữ liệu gần nhất có thể không được phục hồi trong kịch bản đã xét. Đây là mục tiêu cần được kiểm chứng, không phải cam kết tự động do nhà cung cấp hoặc kiến trúc nhiều region tạo ra.

RTO/RPO có thể khác nhau theo service và dữ liệu. Một trang thông tin tĩnh có thể chấp nhận RTO dài hơn hệ thống thanh toán. Cache có thể tái tạo và có RPO khác database giao dịch. Cần xác định rõ phạm vi đo: API, toàn bộ journey nghiệp vụ, khả năng đọc, khả năng ghi hay cả xử lý batch.

## 4. Lập bản đồ dependency và đường phục hồi

Một site dự phòng chỉ có thể phục vụ nếu toàn bộ dependency thiết yếu cũng sẵn sàng hoặc có cách thay thế. Hãy lập dependency map theo luồng nghiệp vụ, không chỉ theo danh sách hạ tầng.

Các thành phần cần kiểm tra:

- Application workload, worker, scheduler và background job.
- Database primary/replica, transaction log, backup và cơ chế promote.
- Message broker, topic/queue, consumer offset và dead-letter queue.
- DNS, load balancer, ingress, gateway, service discovery và network policy.
- Identity provider, certificate authority, KMS/HSM và secret manager.
- Container/package registry, artifact mirror và hệ thống phân phối gói.
- Cache, search index, object storage và shared file system.
- Monitoring, alerting, log/trace pipeline và kênh liên lạc incident.
- Hệ thống bên ngoài như payment provider, email, webhook hoặc đối tác.

Với mỗi dependency, ghi site đặt ở đâu, failure domain nào có thể ảnh hưởng, có bản dự phòng hay không, dữ liệu đồng bộ theo cách nào, quyền truy cập được cấp ra sao và recovery step phụ thuộc vào thành phần nào. Đặc biệt, không đặt toàn bộ công cụ DR trong cùng failure domain với hệ thống cần khôi phục.

## 5. Chọn mô hình phục hồi phù hợp

Kiến trúc dự phòng quyết định mức độ tự động, độ phức tạp và chi phí của recovery.

| Mô hình | Đặc điểm | Điều cần kiểm chứng |
|---|---|---|
| Backup and restore | Khôi phục từ backup/snapshot sang hạ tầng mới | Backup có thể restore, thời gian khôi phục và khả năng replay dữ liệu |
| Pilot light | Giữ các thành phần cốt lõi tối thiểu ở site dự phòng | Có thể mở rộng dependency và capacity trong RTO không |
| Warm standby | Site dự phòng chạy sẵn với capacity giảm | Scale-up, promote dữ liệu và chuyển traffic có đạt RTO/RPO không |
| Hot standby | Site dự phòng gần như sẵn sàng nhận tải | Replication, fencing, capacity và đồng bộ trạng thái |
| Active-passive | Một site phục vụ chính, site khác chờ nhận vai trò | Failover/failback và bảo vệ single-writer |
| Active-active | Nhiều site cùng phục vụ traffic | Conflict resolution, consistency, routing và khả năng cô lập site lỗi |

Không có mô hình tốt nhất cho mọi hệ thống. Chọn theo RTO/RPO, mức độ quan trọng của dữ liệu, topology, chi phí và khả năng vận hành. Một kiến trúc active-active vẫn có thể mất dữ liệu hoặc ngừng phục vụ nếu dependency dùng chung gặp lỗi.

## 6. Kiểm chứng replication và tính nhất quán dữ liệu

Chuyển traffic sang site dự phòng chỉ an toàn khi dữ liệu ở đó đáp ứng yêu cầu nghiệp vụ. Replication có thể đồng bộ, bất đồng bộ hoặc dựa trên event/CDC; mỗi mô hình có giới hạn riêng.

Trước khi failover, cần biết:

- Replication lag theo thời gian, transaction hoặc offset.
- Commit cuối cùng đã được xác nhận tại site chính.
- Transaction đang chạy hoặc chưa được xác nhận khi site mất kết nối.
- Consumer lag, message backlog và event chưa được áp dụng.
- Schema/migration version ở site dự phòng.
- Tỷ lệ lỗi replication, conflict và dữ liệu chưa backfill.
- Khả năng đối soát row count, checksum và business invariant.

Với replication bất đồng bộ, một số transaction đã commit ở primary có thể chưa tới standby tại thời điểm sự cố. RPO thực tế phụ thuộc replication lag và điểm dữ liệu cuối có thể phục hồi. Không nên tuyên bố RPO bằng 0 nếu kiến trúc và bằng chứng không chứng minh điều đó.

Sau khi chuyển đổi, cần xác minh dữ liệu bằng các invariant nghiệp vụ quan trọng như số dư, tổng đơn hàng, trạng thái thanh toán, quan hệ khóa và tính duy nhất. Chỉ kiểm tra database process đã khởi động là chưa đủ.

## 7. Ngăn split-brain và bảo vệ quyền ghi

Split-brain xảy ra khi hai site cùng tin rằng mình là primary hoặc cùng nhận quyền ghi cho một dữ liệu logic. Điều này có thể tạo xung đột, ghi đè hoặc hai luồng giao dịch độc lập.

Recovery plan cần xác định:

- Cơ chế bầu chọn leader/quorum hoặc quyền promote primary.
- Cách fencing site cũ trước khi cấp quyền ghi cho site mới.
- Lease, epoch, generation hoặc fencing token để từ chối writer cũ.
- Quy tắc xử lý khi các site không liên lạc được với nhau.
- Writer ownership theo database, shard, tenant hoặc partition.
- Cách phát hiện hai writer cùng hoạt động.
- Quy trình xử lý dữ liệu xung đột nếu split-brain đã xảy ra.

Không nên promote standby chỉ dựa trên việc không nhận được heartbeat từ primary. Mất liên lạc có thể do network partition trong khi primary vẫn chạy và nhận ghi. Cần một cơ chế fencing đáng tin cậy, ví dụ thu hồi quyền ghi, cách ly network hoặc fencing token được storage/database thực thi.

## 8. Kiểm tra capacity của site dự phòng

Site dự phòng có thể healthy khi tải thấp nhưng không đủ năng lực khi phải nhận toàn bộ traffic. Kiểm chứng capacity cần dùng tải dự kiến và cả tình huống các dependency khác cũng bị chuyển tải.

Đánh giá:

- CPU, memory, disk IOPS, network bandwidth và connection limit.
- Số replica tối đa, node quota, autoscaler và thời gian scale-up.
- Database connection, write throughput, read replica và storage capacity.
- Broker throughput, partition, consumer concurrency và backlog drain rate.
- Load balancer, NAT, firewall, gateway và API rate limit.
- Cache warm-up, search capacity và object storage request limit.
- Capacity dự phòng khi một site còn lại tiếp tục phục vụ traffic bình thường.
- Headroom cho retry storm, traffic surge và recovery jobs.

Thử nghiệm nên mô phỏng traffic thật hoặc tải đại diện, bao gồm peak, burst và request mix. Nếu failover buộc site còn lại gánh tải gấp đôi nhưng quota chỉ đủ cho một phần, cần giảm traffic, ưu tiên luồng nghiệp vụ hoặc bổ sung capacity trước khi xem kế hoạch là đạt.

## 9. Chuẩn bị artifact, cấu hình và secret cho phục hồi

Trong sự cố lớn, registry hoặc hệ thống quản lý cấu hình ở site chính có thể không truy cập được. Site dự phòng cần có khả năng lấy đúng artifact và cấu hình đã được phê duyệt.

Recovery package nên xác định:

- Artifact digest, signature và provenance.
- Phiên bản manifest, Helm chart hoặc deployment bundle.
- Config revision và secret reference/version phù hợp với site đích.
- Schema migration và compatibility window.
- Phiên bản agent, runtime, gateway và toolchain cần thiết.
- Policy, certificate chain và danh tính workload.
- Dependency endpoint và routing configuration của site dự phòng.
- Hướng dẫn kiểm tra integrity trước khi áp dụng.

Không sao chép secret value vào bundle thông thường. Secret cần được cấp qua secret manager/KMS của site đích hoặc cơ chế phục hồi được bảo vệ. Kiểm tra trước rằng key có thể được truy cập ở site dự phòng; một database backup đã mã hóa nhưng không còn key giải mã không phải là phương án phục hồi dùng được.

## 10. Phát hiện failure domain và quyết định kích hoạt DR

Tự động phát hiện có thể dùng health check, heartbeat, synthetic transaction, metric và tín hiệu control plane. Tuy nhiên, quyết định failover phải tránh false positive và split-brain.

Một quy trình phát hiện có thể gồm:

1. Xác nhận nhiều tín hiệu độc lập cho thấy site không hoạt động.
2. Phân biệt lỗi ứng dụng cục bộ với mất toàn site hoặc network partition.
3. Kiểm tra health của dependency và site dự phòng.
4. Xác định phạm vi người dùng, tenant và luồng nghiệp vụ bị ảnh hưởng.
5. Xác nhận quyền quyết định/approval theo mức độ sự cố.
6. Ghi thời điểm, bằng chứng, incident ID và người/automation kích hoạt.
7. Thực hiện fencing/containment trước khi cấp quyền ghi hoặc chuyển traffic nếu cần.

Với sự cố nghiêm trọng, có thể có hành động tự động đã được phê duyệt trước. Nhưng automation phải có điều kiện rõ, idempotency, audit và cơ chế dừng khi trạng thái không xác định. Nếu không thể chứng minh site chính đã bị fencing, không tự động cấp quyền ghi cho site dự phòng.

## 11. Quy trình failover có kiểm soát

Một quy trình failover tham khảo cho mô hình active-passive:

1. **Declare incident:** xác nhận failure domain và mở incident record.
2. **Freeze changes:** dừng rollout, migration và các thay đổi không cần thiết.
3. **Fence primary:** ngăn site chính tiếp tục ghi hoặc phục vụ luồng gây xung đột.
4. **Assess data:** xác định replication position, transaction cuối và RPO thực tế.
5. **Promote standby:** cấp quyền primary theo cơ chế quorum/fencing đã thiết kế.
6. **Start/scale workloads:** khởi động đúng artifact/config tại site dự phòng.
7. **Verify dependencies:** database, broker, identity, storage, DNS và network.
8. **Switch traffic:** cập nhật routing/DNS/load balancer theo thứ tự và TTL đã tính.
9. **Run verification:** health check, smoke test, business transaction và data invariant.
10. **Observe:** theo dõi metric, log, trace, backlog và error budget qua cửa sổ xác minh.
11. **Communicate:** cập nhật trạng thái, phạm vi ảnh hưởng và các giới hạn còn lại.

Trình tự cụ thể có thể khác nếu dùng active-active hoặc nền tảng tự động điều phối. Điều quan trọng là mỗi bước có điều kiện vào/ra, owner, timeout và bằng chứng. Không đánh dấu failover hoàn tất khi traffic đã chuyển nhưng data verification hoặc business check chưa đạt.

## 12. Điều phối DNS và traffic khi chuyển site

Traffic có thể được chuyển bằng DNS, global load balancer, anycast, service mesh hoặc routing control plane. Mỗi cách có thời gian propagation và hành vi cache khác nhau.

Trước khi thực hiện:

- Xác định TTL DNS và thời gian resolver/client có thể giữ cache cũ.
- Kiểm tra health check và target group của site dự phòng.
- Xác định connection draining, long-lived connection và session affinity.
- Kiểm tra TLS certificate, hostname, SNI và trust chain ở site đích.
- Xác minh route, firewall, WAF, rate limit và network policy.
- Có phương án giảm tải hoặc ưu tiên endpoint quan trọng nếu capacity hạn chế.
- Theo dõi tỷ lệ request thực tế tới từng site sau cutover.

Không nên chỉ dựa vào DNS record đã đổi để kết luận traffic đã chuyển. Cần kiểm tra từ góc nhìn client, gateway và backend, đồng thời theo dõi request vẫn đi tới site cũ. Với connection dài hạn, traffic có thể tiếp tục sử dụng kết nối đã mở trước khi cutover.

## 13. Khôi phục các dịch vụ nền và job bất đồng bộ

API có thể hoạt động sau failover trong khi worker và scheduler vẫn bị dừng hoặc xử lý sai backlog. Recovery plan cần bao gồm toàn bộ luồng bất đồng bộ.

Kiểm tra:

- Producer có phát event tới broker đúng site/cluster không?
- Consumer offset đã được phục hồi tới đâu?
- Message đang xử lý dở có bị redeliver không?
- Job định kỳ có chạy trùng ở cả hai site không?
- Scheduler/leader election có bảo đảm chỉ một nơi chạy job độc quyền không?
- Dead-letter queue và retry queue có được bảo toàn không?
- Side effect như email, thanh toán, webhook có idempotency key không?
- Backlog có thể được drain mà không gây quá tải dependency không?

Trước khi bật worker tại site dự phòng, xác định quyền sở hữu job và checkpoint. Nếu cả site cũ và mới cùng chạy scheduler không có fencing, một tác vụ có thể được thực hiện hai lần. Với message chưa rõ đã xử lý hay chưa, dùng operation ID và reconciliation trước khi replay.

## 14. Bảo vệ identity, certificate và key management

Một site dự phòng có thể có workload nhưng không thể phục vụ nếu thiếu identity hoặc key cần thiết. Đây là dependency thường bị bỏ sót khi diễn tập chỉ tập trung vào application/database.

Recovery test cần xác minh:

- Workload identity có thể lấy token và có đúng audience/scope không.
- Service account/role ở site dự phòng có quyền tối thiểu cần thiết.
- Certificate còn hiệu lực, đúng hostname và có CA chain tin cậy.
- KMS/HSM có key cần thiết và quyền decrypt/sign phù hợp.
- Secret manager có secret reference/version và audit.
- Token/certificate rotation không phụ thuộc hoàn toàn vào site đã mất.
- Quy trình thu hồi credential của site bị xâm phạm vẫn hoạt động.

Không nên dùng credential quản trị toàn quyền làm giải pháp DR mặc định. Nếu có break-glass identity, phải có kiểm soát truy cập, thời hạn, approval, audit và quy trình thu hồi sau sự cố.

## 15. Recovery khi control plane hoặc công cụ vận hành bị ảnh hưởng

Nếu control plane, CI/CD, registry hoặc observability nằm cùng region với site chính, chúng cũng có thể không truy cập được trong sự cố. Recovery plan cần xác định cách thao tác khi công cụ trung tâm không sẵn sàng.

Chuẩn bị:

- Runbook và recovery package có thể truy cập độc lập với failure domain.
- Bản sao cấu hình/manifest và artifact đã ký ở registry mirror hoặc kho dự phòng.
- Danh sách endpoint, quyền và quy trình kết nối tới site dự phòng.
- Kênh liên lạc incident không phụ thuộc hạ tầng bị lỗi.
- Cách xác minh trạng thái trực tiếp từ site hoặc control plane dự phòng.
- Quy trình thao tác thủ công có kiểm soát nếu automation không hoạt động.
- Log/audit được chuyển tới nơi độc lập hoặc có buffer cục bộ.

Runbook ngoại tuyến cần có version, owner, ngày kiểm tra và checksum/signature. Bản hướng dẫn cũ có thể gây hại nếu endpoint, command hoặc thứ tự migration đã thay đổi.

## 16. Kiểm chứng RTO và RPO bằng diễn tập

Không thể xác nhận RTO/RPO chỉ bằng việc đọc kiến trúc hoặc cấu hình replication. Cần đo thời gian và điểm dữ liệu thực tế trong các bài diễn tập có kiểm soát.

Đo RTO qua các mốc:

- Thời điểm sự cố bắt đầu hoặc được mô phỏng.
- Thời điểm phát hiện và declare incident.
- Thời điểm fencing/containment hoàn tất.
- Thời điểm database và dependency sẵn sàng.
- Thời điểm workload healthy.
- Thời điểm traffic được chuyển.
- Thời điểm luồng nghiệp vụ đạt và dịch vụ được tuyên bố phục hồi.

Đo RPO bằng cách:

- Ghi các transaction/event có ID và timestamp trước diễn tập.
- Xác định commit/offset cuối cùng có mặt tại site phục hồi.
- So sánh dữ liệu phục hồi với tập giao dịch đã xác nhận.
- Đối soát dữ liệu thiếu, trùng, sai thứ tự và side effect.
- Tính khoảng dữ liệu có thể mất theo định nghĩa RPO của service.

Không lấy thời điểm Pod Ready làm mốc RTO cuối nếu người dùng vẫn chưa thể hoàn tất giao dịch. RTO cần đo theo mức dịch vụ mà tổ chức cam kết, chẳng hạn khả năng hoàn tất hành trình nghiệp vụ trọng yếu.

## 17. Các cấp độ diễn tập phục hồi

Có thể tăng dần độ thực tế và phạm vi tác động:

| Hình thức | Cách thực hiện | Điều chứng minh |
|---|---|---|
| Tabletop exercise | Nhóm đi qua kịch bản và quyết định dựa trên runbook | Vai trò, liên lạc, thứ tự quyết định và thiếu sót trong kế hoạch |
| Restore test | Restore backup vào môi trường cô lập | Backup, key, dữ liệu và quy trình restore sử dụng được |
| Component failover | Chuyển một database, broker hoặc service sang standby | Một dependency có thể chuyển vai trò và phục hồi |
| Site/zone failover drill | Mô phỏng mất một zone/site trong môi trường kiểm soát | Phụ thuộc, routing, capacity và RTO/RPO của một miền |
| Regional disaster exercise | Diễn tập mất toàn region theo phạm vi đã phê duyệt | Khả năng phục hồi đầu-cuối và phối hợp nhiều nhóm |
| Game day/chaos experiment | Tạo lỗi có giới hạn và quan sát phản ứng hệ thống | Cơ chế phát hiện, containment và resilience thực tế |

Chỉ tăng mức độ khi đã có phạm vi, owner, rollback/stop condition và kế hoạch liên lạc. Không bắt đầu bằng việc tắt toàn bộ production region nếu chưa có bằng chứng từ các cấp diễn tập nhỏ hơn và phê duyệt phù hợp.

## 18. Tiêu chí pass/fail cho recovery exercise

Một diễn tập cần có tiêu chí đo được trước khi bắt đầu. Ví dụ:

- Failure domain được phát hiện trong thời gian mục tiêu.
- Người có trách nhiệm nhận thông báo và kích hoạt đúng runbook.
- Site chính được fencing trước khi site mới nhận quyền ghi.
- Artifact/config được lấy và xác minh từ nguồn dự phòng.
- Data loss nằm trong RPO đã định và được đối soát.
- Dịch vụ đạt RTO theo định nghĩa nghiệp vụ.
- Capacity tại site phục hồi đủ cho tải mục tiêu.
- DNS/routing/traffic switch hoàn tất và không còn traffic ngoài ý muốn tới site lỗi.
- Worker, scheduler và message backlog hoạt động đúng, không có side effect trùng.
- Security identity, certificate và key hoạt động theo least privilege.
- Metric, log, trace, alert và communication channel sẵn sàng.
- Runbook, contact list và evidence được cập nhật sau diễn tập.

Phân loại kết quả `pass`, `pass_with_deviation` hoặc `fail` theo policy. Một bài diễn tập vượt RTO nhưng vẫn phục hồi thành công không nên được báo cáo là pass hoàn toàn. Ghi deviation, mức độ và owner xử lý.

## 19. Failback: quay lại site ban đầu

Failback là quá trình đưa workload hoặc quyền phục vụ trở lại site ban đầu sau khi sự cố đã được khắc phục. Đây là một thay đổi riêng, không nên thực hiện tự động ngay khi site cũ xuất hiện lại.

Trước failback:

1. Xác nhận failure domain cũ đã được sửa và không còn dấu hiệu mất ổn định.
2. Kiểm tra security posture, credential và integrity nếu sự cố liên quan tới bảo mật.
3. Đồng bộ dữ liệu từ site đang phục vụ về site cũ theo hướng đã xác định.
4. Đối soát replication, schema, event backlog và business invariant.
5. Xác nhận phiên bản ứng dụng, config và protocol tương thích.
6. Kiểm tra capacity, network, certificate và dependency ở site cũ.
7. Chọn cửa sổ chuyển traffic, owner và điều kiện dừng.
8. Chuyển traffic/role theo từng bước, theo dõi và giữ khả năng quay lại site đang phục vụ.
9. Chỉ kết thúc failback sau khi business verification và data reconciliation đạt.

Không được cho site cũ tự trở thành primary chỉ vì nó khởi động lại. Nếu site phục hồi có dữ liệu cũ, writer cũ hoặc credential chưa được tin cậy, nó có thể tạo split-brain hoặc ghi đè dữ liệu mới.

## 20. Ví dụ: mất một region trong mô hình active-passive

Giả sử `orders-platform` phục vụ chính ở region A và có warm standby ở region B. Database replicate bất đồng bộ; mục tiêu dịch vụ là RTO 30 phút và RPO 5 phút. Region A mất kết nối diện rộng.

Một recovery exercise có thể kiểm chứng:

1. Synthetic check và health signal xác nhận region A không phục vụ được từ nhiều điểm quan sát.
2. Incident commander declare regional incident và freeze các thay đổi release.
3. Nhóm database xác định replication position cuối cùng tại B và ước lượng RPO thực tế.
4. Cơ chế fencing ngăn A tiếp tục ghi; nếu không xác minh được fencing, chưa promote B.
5. Promote database tại B và xác nhận schema/migration version.
6. Scale application/worker tại B bằng artifact digest đã phê duyệt.
7. Xác minh identity, KMS, broker, cache và object storage.
8. Chuyển traffic qua global load balancer/DNS theo runbook.
9. Chạy smoke test, tạo giao dịch kiểm thử an toàn và đối soát dữ liệu.
10. Theo dõi latency, error rate, queue lag và capacity cho tới khi dịch vụ đạt tiêu chí phục hồi.

Kết quả diễn tập phải ghi thời gian thực tế từng bước, dữ liệu thiếu/trùng nếu có, RTO/RPO đo được và các deviation. Nếu RTO vượt 30 phút hoặc RPO vượt 5 phút, kế hoạch chưa đạt mục tiêu dù cuối cùng site B đã phục vụ được.

## 21. Ví dụ: network partition và nguy cơ split-brain

Trong hệ thống active-active, hai site mất kết nối với nhau nhưng cả hai vẫn truy cập được một phần client hoặc database cục bộ. Nếu cả hai tiếp tục nhận ghi, cùng một đơn hàng hoặc tài khoản có thể được cập nhật theo hai lịch sử khác nhau.

Recovery plan cần kiểm tra:

1. Cơ chế quorum/leader xác định site nào còn quyền ghi.
2. Fencing token hoặc lease hết hạn có được storage thực thi không.
3. Site không có quorum chuyển sang read-only hoặc từ chối thao tác ghi như thiết kế không.
4. Routing có tránh gửi request ghi tới site đã mất quyền không.
5. Khi network phục hồi, dữ liệu divergent được phát hiện và reconcile theo quy tắc nghiệp vụ.
6. Event replay có idempotency và không tạo side effect trùng.

Nếu hai site cùng ghi trong thời gian partition, không nên chọn một bản dữ liệu làm đúng chỉ dựa vào timestamp. Cần conflict resolution theo domain, audit và quy trình xử lý dữ liệu có owner. Một số giao dịch có thể cần compensation hoặc review thủ công.

## 22. Những sai lầm thường gặp

- **Coi có nhiều region là đã có DR:** site dự phòng có thể thiếu dữ liệu, capacity hoặc dependency.
- **Chỉ đo thời gian Pod Ready:** bỏ qua routing, business transaction và RTO thực tế.
- **Giả định replication lag bằng 0:** standby có thể thiếu transaction đã commit ở primary.
- **Promote standby khi chưa fencing primary:** tạo split-brain và hai writer.
- **Không kiểm tra capacity:** site dự phòng quá tải ngay khi nhận traffic thật.
- **Quên identity/KMS/certificate:** workload chạy nhưng không thể truy cập secret hoặc dependency.
- **Đặt runbook và registry cùng region lỗi:** không thể lấy hướng dẫn hoặc artifact khi cần.
- **Bỏ qua worker và scheduler:** API phục hồi nhưng job trùng, queue backlog hoặc giao dịch bị treo.
- **Đánh dấu DR pass mà không đối soát dữ liệu:** mất hoặc sai dữ liệu không được phát hiện.
- **Failback ngay khi site cũ online:** site có thể chứa dữ liệu cũ hoặc còn rủi ro bảo mật.
- **Diễn tập không có tiêu chí pass/fail:** không biết kế hoạch có đáp ứng RTO/RPO hay không.
- **Không cập nhật runbook sau diễn tập:** cùng lỗi thao tác có thể lặp lại ở lần sự cố thật.

## 23. Checklist kiểm chứng recovery plan

**Phạm vi và mục tiêu**

- [ ] Failure domain, service, tenant và luồng nghiệp vụ bị ảnh hưởng đã được xác định.
- [ ] RTO/RPO được định nghĩa theo kết quả người dùng và dữ liệu cụ thể.
- [ ] Mô hình DR phù hợp với mức độ quan trọng và dependency của service.
- [ ] Có dependency map và owner cho từng thành phần thiết yếu.

**Dữ liệu và quyền ghi**

- [ ] Replication lag, transaction/offset và điểm dữ liệu phục hồi được đo.
- [ ] Schema, migration và compatibility window phù hợp với site dự phòng.
- [ ] Có fencing/quorum/lease để ngăn split-brain.
- [ ] Có cách reconcile, replay và compensation cho dữ liệu/event.
- [ ] Backup, encryption key và restore procedure đã được thử nghiệm.

**Hạ tầng và vận hành**

- [ ] Site dự phòng đủ capacity và quota cho tải mục tiêu.
- [ ] Artifact digest, signature, provenance và config bundle có thể truy cập độc lập.
- [ ] Identity, certificate, KMS và secret manager hoạt động tại site phục hồi.
- [ ] DNS, routing, TLS, firewall và connection draining đã được kiểm tra.
- [ ] Worker, scheduler, queue và background job có quy trình phục hồi.
- [ ] Runbook, contact list, incident channel và quyền break-glass được kiểm tra.

**Diễn tập và bằng chứng**

- [ ] Có lịch tabletop, restore test và failover drill theo mức rủi ro.
- [ ] Có tiêu chí pass/fail cho RTO, RPO, capacity và business verification.
- [ ] Đã ghi timeline thực tế, replication position và kết quả data reconciliation.
- [ ] Failback được kiểm thử riêng với điều kiện fencing và đồng bộ dữ liệu.
- [ ] Mọi deviation có owner, deadline và kế hoạch khắc phục.
- [ ] Runbook và recovery package được cập nhật, version hóa và xác minh integrity.

## 24. Kết luận vận hành

Khả năng phục hồi khi một failure domain không hoạt động phải được chứng minh bằng dữ liệu và diễn tập. Hãy xác định phạm vi lỗi, RTO/RPO, dependency và mô hình DR; kiểm tra replication, fencing, capacity, identity, artifact và routing; sau đó đo thời gian phục hồi và đối soát dữ liệu trong bài diễn tập có kiểm soát. Failover chỉ hoàn tất khi luồng nghiệp vụ hoạt động đúng, còn failback cần được quản lý như một thay đổi riêng. Mỗi deviation từ diễn tập phải có owner và được xử lý trước khi recovery plan được xem là đáng tin cậy.
