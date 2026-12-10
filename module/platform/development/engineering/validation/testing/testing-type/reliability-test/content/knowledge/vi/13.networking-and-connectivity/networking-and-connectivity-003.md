# Phân vùng mạng một chiều hoặc hai chiều

## Mục tiêu bài học

Phân vùng mạng xảy ra khi các thành phần của hệ thống không thể trao đổi dữ liệu qua một hoặc nhiều đường mạng, dù từng máy hoặc process vẫn đang chạy. Phân vùng có thể bất đối xứng: A gửi được tới B nhưng B không gửi được tới A. Nó cũng có thể đối xứng: cả hai chiều giữa hai nhóm đều bị gián đoạn. Hai dạng lỗi này tạo ra hành vi khác nhau ở TCP, RPC, heartbeat, replication, quorum và cơ chế failover.

Một hệ thống có thể vẫn trả health check cục bộ thành công trong khi không thể hoàn tất request đầu-cuối. Nếu mỗi node tự suy ra rằng peer đã chết chỉ từ timeout, các node có thể cùng nhận quyền ghi, tạo split-brain hoặc xử lý dữ liệu không nhất quán. Kiểm thử độ tin cậy cần chủ động tạo phân vùng theo hướng, phạm vi, giao thức và thời lượng, rồi xác minh hệ thống duy trì invariant và phục hồi đúng khi kết nối trở lại.

Sau bài học, bạn có thể:

- Phân biệt phân vùng một chiều, hai chiều, phân vùng một phần và mất kết nối hoàn toàn.
- Giải thích tác động của đường đi và đường về đối với TCP, RPC và heartbeat.
- Thiết kế kịch bản fault injection theo hướng, cổng, nhóm node và thời lượng.
- Phân tích timeout, retry, failure detector, quorum, leader election và split-brain.
- Xác minh consistency, replication lag, fencing và quyền ghi khi network partition.
- Đo goodput, latency, error rate, recovery time và dữ liệu bị mất hoặc trùng.
- Thu thập bằng chứng mạng và ứng dụng trước, trong và sau phân vùng.

## 1. Network partition là gì?

Network partition là trạng thái một phần của hệ thống không thể trao đổi thông tin với phần còn lại qua đường truyền cần thiết. Các process có thể vẫn sống, CPU vẫn hoạt động và một số dependency vẫn truy cập được. Vì vậy, phân vùng mạng là lỗi về khả năng liên lạc giữa các thành phần, không nhất thiết là lỗi process hoặc toàn bộ host.

### 1.1. Phân vùng một chiều

Phân vùng một chiều (one-way hoặc asymmetric partition) xảy ra khi khả năng truyền dữ liệu khác nhau theo hướng. Ví dụ:

- A gửi packet đến B được, nhưng packet từ B đến A bị chặn.
- A có thể mở kết nối tới B, nhưng response từ B không quay về được.
- Heartbeat từ leader tới follower đến được, nhưng ACK hoặc heartbeat từ follower tới leader bị mất.
- Một subnet gửi được tới database, nhưng database không thể trả response tới subnet đó.

Điều quan trọng là “A gửi được tới B” có thể chỉ nói về một loại packet hoặc một chiều của luồng. Một kết nối TCP thông thường cần trao đổi hai chiều để thiết lập và truyền dữ liệu. Vì vậy, việc chỉ cho phép SYN đi một chiều mà chặn SYN-ACK chiều ngược lại thường không tạo ra một kết nối TCP hoạt động hoàn chỉnh.

Một số hệ thống có thể vẫn quan sát được dữ liệu một chiều, chẳng hạn UDP telemetry, stream một chiều hoặc luồng replication được thiết kế theo hướng cố định. Tuy nhiên, nếu giao thức cần ACK, response hoặc control message ngược chiều, luồng có thể bị treo hoặc timeout.

### 1.2. Phân vùng hai chiều

Phân vùng hai chiều (two-way hoặc symmetric partition) xảy ra khi cả hai hướng liên lạc giữa hai nhóm đều bị gián đoạn. A không gửi được tới B và B cũng không gửi được tới A.

Ví dụ:

- Firewall drop traffic theo cả hai chiều giữa hai subnet.
- Network route giữa hai availability zone bị mất.
- ACL chặn cả request và response giữa hai node.
- Hai nhóm node bị tách khỏi nhau nhưng mỗi nhóm vẫn truy cập được một số dependency riêng.

Phân vùng hai chiều không có nghĩa toàn bộ mạng đều ngừng hoạt động. A và B vẫn có thể phục vụ client hoặc truy cập các node khác. Chính việc mỗi nhóm tiếp tục hoạt động độc lập làm phát sinh rủi ro split-brain và ghi dữ liệu phân kỳ.

### 1.3. Phân vùng một phần

Một phân vùng có thể chỉ ảnh hưởng:

- Một số node hoặc subnet.
- Một cổng hoặc giao thức, ví dụ chỉ chặn database port nhưng vẫn cho health endpoint.
- Một chiều của một kết nối.
- Một availability zone hoặc region.
- Một nhóm request theo source/destination IP.
- Một số packet, gây mất gói hoặc latency cao thay vì drop toàn bộ.

Kịch bản một phần thường gần với sự cố thực tế hơn việc ngắt toàn bộ network interface. Cần mô tả chính xác phạm vi fault để kết quả có thể tái hiện.

### 1.4. Phân biệt partition với các lỗi mạng khác

| Loại lỗi | Biểu hiện | Câu hỏi điều tra |
|---|---|---|
| One-way partition | Một hướng truyền bị chặn hoặc suy giảm | Chiều request và response nào còn hoạt động? |
| Two-way partition | Hai nhóm không liên lạc được theo cả hai hướng | Các nhóm còn truy cập dependency nào? |
| Packet loss | Một phần packet bị mất | Tỷ lệ mất có làm retransmission hoặc timeout tăng không? |
| High latency | Packet đến muộn | Deadline và failure detector có phân biệt chậm với chết không? |
| DNS failure | Không phân giải được tên hoặc nhận record sai | Kết nối bằng IP có hoạt động không? |
| Route blackhole | Packet bị gửi vào đường không có đích | Route thay đổi có được quan sát và hội tụ không? |
| Connection reset | Kết nối đang mở bị reset | Client có reconnect và retry an toàn không? |
| Host/process failure | Node hoặc process dừng | Phân biệt được node chết với node bị cô lập không? |

Không kết luận network partition chỉ từ một timeout. Cần đối chiếu telemetry ở hai đầu, route, packet direction và trạng thái process.

## 2. Đường đi và đường về của một kết nối

Một request mạng có đường đi (forward path) từ client tới server và đường về (return path) từ server về client. Hai đường có thể đi qua route, firewall, NAT, proxy hoặc security group khác nhau.

### 2.1. TCP cần trao đổi hai chiều

Thiết lập TCP thường bắt đầu bằng handshake:

1. Client gửi SYN.
2. Server trả SYN-ACK.
3. Client gửi ACK.

Nếu SYN đến server nhưng SYN-ACK bị chặn trên đường về, client không thể hoàn tất handshake. Nếu handshake đã hoàn tất nhưng response packet bị chặn sau đó, client có thể chờ, retransmit hoặc timeout tùy trạng thái kết nối và cấu hình.

Một kết nối đã thiết lập không đảm bảo đường truyền tiếp tục hoạt động. Route hoặc firewall có thể thay đổi sau handshake; stateful firewall có thể hết state; NAT mapping có thể mất; một chiều có thể bị drop sau khi kết nối đã mở.

### 2.2. Request đi được nhưng response không về

Đây là tình huống dễ gây hiểu nhầm:

- Client gửi request và server nhận được.
- Server có thể đã thực hiện side effect hoặc commit transaction.
- Response bị mất trên đường về.
- Client timeout và không biết operation đã hoàn tất hay chưa.

Nếu client retry một operation không idempotent, có thể tạo side effect trùng. Vì vậy, network partition một chiều có thể gây vấn đề dữ liệu ngay cả khi server đã xử lý thành công.

### 2.3. Response đi được nhưng request mới bị chặn

Với một luồng đã tồn tại, một số response hoặc dữ liệu đang truyền có thể tiếp tục đến nơi trong khi kết nối mới không thể được thiết lập. Điều này có thể tạo ra biểu hiện không đồng nhất giữa connection pool cũ và request mới.

Test cần tách:

- Kết nối mới.
- Kết nối đã thiết lập.
- Request mới trên kết nối cũ.
- Response của operation đã bắt đầu trước khi fault.
- Reconnect sau khi fault được gỡ.

### 2.4. UDP và giao thức một chiều

UDP không có handshake và không bảo đảm delivery, ordering hoặc retransmission ở tầng transport. Một luồng telemetry có thể gửi một chiều mà không cần response. Tuy nhiên, ứng dụng cần biết packet loss có được chấp nhận không và có cơ chế sequence number hoặc acknowledgement riêng không.

Không suy ra rằng UDP một chiều luôn hoạt động an toàn. Nếu dữ liệu cần được xác nhận hoặc có thứ tự, ứng dụng phải cung cấp cơ chế tương ứng.

## 3. Tác động đến RPC, heartbeat và health check

### 3.1. RPC timeout không chứng minh server đã chết

RPC timeout chỉ cho biết caller không nhận được kết quả trong deadline. Nguyên nhân có thể là:

- Request chưa đến server.
- Server đã nhận nhưng đang xử lý chậm.
- Server đã commit nhưng response bị mất.
- Return path bị chặn.
- Proxy hoặc load balancer timeout trước ứng dụng.
- Caller thread hoặc event loop bị nghẽn.

Khi timeout, trạng thái operation có thể chưa xác định. Với operation có side effect, dùng idempotency key hoặc status lookup để tránh retry tạo duplicate.

### 3.2. Heartbeat bất đối xứng

Nếu node A gửi heartbeat tới B nhưng heartbeat/ACK chiều ngược lại bị chặn, A và B có thể có nhận định khác nhau về trạng thái của nhau. Một node có thể nghĩ peer vẫn sống; node kia có thể đánh dấu peer unreachable.

Failure detector dựa trên timeout có thể nghi ngờ một node khi network chậm hoặc bất đối xứng. Nghi ngờ không đồng nghĩa bằng chứng node đã dừng.

### 3.3. Health check có thể gây kết luận sai

Một health endpoint cục bộ có thể trả OK dù node không thể giao tiếp với quorum, database hoặc peer. Ngược lại, một readiness probe phụ thuộc vào một endpoint xa có thể báo fail trong khi một số chức năng độc lập vẫn hoạt động.

Thiết kế health signal theo mục đích:

- Liveness: process có cần restart không?
- Readiness: instance có nên nhận request mới không?
- Dependency health: đường tới dependency có hoạt động theo hướng cần thiết không?
- Quorum/leadership health: node có quyền thực hiện thao tác yêu cầu consensus không?
- Business health: logical operation có hoàn tất đúng không?

Không gộp tất cả vào một boolean “healthy” nếu hành động vận hành cần phân biệt các trạng thái này.

### 3.4. Quan sát hai đầu

Để xác định phân vùng một chiều, thu thập bằng chứng từ cả source và destination:

- Kết quả connect/send ở phía source.
- Packet receive hoặc application log ở phía destination.
- Response/ACK send ở destination.
- Response receive ở source.
- Route, ACL, firewall counter và proxy log.
- Timestamp và correlation ID cho cùng operation.

Nếu chỉ quan sát một đầu, khó xác định packet mất trước khi đến hay trên đường trở về.

## 4. Quorum, consensus và split-brain

Phân vùng mạng đặc biệt nguy hiểm với hệ thống có nhiều node cùng có khả năng điều phối hoặc ghi dữ liệu.

### 4.1. Quorum

Quorum là số phiếu hoặc thành viên tối thiểu cần thiết để một quyết định được xem là hợp lệ theo thuật toán của hệ thống. Trong một cụm có N thành viên biểu quyết ngang nhau, quorum đa số thường là:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Ví dụ, cụm 5 node cần 3 phiếu để đạt majority quorum. Nếu phân vùng tạo thành nhóm 3 node và nhóm 2 node, nhóm 3 có thể tiếp tục quyết định theo quorum; nhóm 2 không đủ quyền commit quyết định mới theo majority.

Đây chỉ là mô hình minh họa cho majority quorum. Hệ thống thực tế có thể dùng weighted quorum, witness, joint consensus hoặc quy tắc membership khác.

### 4.2. Split-brain

Split-brain xảy ra khi nhiều nhóm node cùng hành xử như nhóm có quyền điều phối hoặc ghi dữ liệu độc lập, dẫn đến hai lịch sử cập nhật phân kỳ.

Một kịch bản nguy hiểm:

1. Cluster bị chia thành hai nhóm.
2. Mỗi nhóm không nhận được heartbeat từ leader hoặc peer.
3. Cả hai nhóm tự bầu leader hoặc tiếp tục ghi theo policy không an toàn.
4. Mỗi nhóm nhận write khác nhau.
5. Khi network hồi phục, dữ liệu xung đột và không thể hợp nhất tự động.

Không phải mọi hệ thống đều phải dừng hoàn toàn trong partition. Hệ thống có thể tiếp tục một số read hoặc write nếu có quy tắc ownership, quorum và consistency phù hợp. Test cần xác minh đúng policy của hệ thống.

### 4.3. Fencing token và lease

Lease có thời hạn có thể giới hạn quyền leader. Tuy nhiên, node cũ có thể tiếp tục chạy sau khi lease hết hạn nếu nó không nhận được thông báo hoặc clock/network có vấn đề.

Fencing token là giá trị tăng đơn điệu gắn với quyền sở hữu. Storage hoặc downstream từ chối thao tác từ owner có token cũ hơn. Điều này giúp ngăn stale leader tiếp tục ghi sau khi quyền đã chuyển.

Kiểm tra:

- Token mới luôn lớn hơn token cũ theo contract.
- Storage kiểm tra token tại điểm commit.
- Node cũ không thể ghi chỉ vì process vẫn sống.
- Clock skew hoặc pause dài không làm lease được gia hạn sai.

### 4.4. Consensus và quyền commit

Trong hệ thống consensus, chỉ leader/term/epoch hợp lệ theo giao thức mới được phép commit. Network partition có thể làm leader cũ mất quorum. Leader mới cần được bầu theo quy tắc và các write chưa commit cần được xử lý đúng.

Không kiểm tra chỉ bằng việc “có leader”. Cần xác minh term/epoch, commit index, quorum membership và khả năng từ chối write từ leader cũ.

## 5. Tính nhất quán dữ liệu trong phân vùng

Phân vùng có thể khiến dữ liệu ở các replica khác nhau trong một khoảng thời gian hoặc tạo xung đột nếu nhiều nhóm nhận write.

### 5.1. Replication lag

Nếu replication một chiều bị gián đoạn, primary có thể tiếp tục ghi trong khi replica không nhận được log. Khi đường truyền trở lại, replica cần bắt kịp theo cơ chế replication.

Theo dõi:

- Replication lag theo thời gian hoặc log position.
- Write acknowledged và write durable.
- Replica state và recovery state.
- Số record cần replay.
- Thời điểm replica đủ điều kiện phục vụ read hoặc promote.

Không promote replica chỉ vì nó reachable. Phải xác minh mức dữ liệu đã nhận và RPO của failover.

### 5.2. Read từ replica bị cô lập

Client có thể đọc từ replica không nhận được update mới. Kết quả là stale read hoặc read-your-writes violation. Nếu ứng dụng yêu cầu read-your-writes, có thể cần route read về leader hoặc dùng version/consistency token.

### 5.3. Hai nhóm cùng nhận write

Nếu cả hai nhóm đều cho phép write, cần một mô hình merge hoặc conflict resolution được thiết kế trước. Với dữ liệu không thể merge an toàn như số dư, inventory hoặc trạng thái thanh toán, việc cho phép hai phía ghi độc lập có thể không phù hợp.

Test cần xác minh:

- Nhóm nào có quyền write trong partition.
- Write bị từ chối có trả lỗi rõ ràng không.
- Có fencing hoặc version check không.
- Khi heal, conflict được phát hiện và xử lý ra sao.
- Không có dữ liệu bị ghi đè âm thầm.

### 5.4. RPO và RTO

RPO là lượng dữ liệu tối đa có thể mất theo mục tiêu phục hồi; RTO là thời gian mục tiêu để khôi phục dịch vụ. Trong partition test, ghi rõ:

- Write nào đã được client xác nhận.
- Write nào đã commit trên primary.
- Write nào đã được replica nhận.
- Replica nào đủ điều kiện promote.
- Thời gian từ fault đến khi service có thể phục vụ an toàn.

Một hệ thống có RTO thấp nhưng mất write vượt RPO vẫn không đạt recovery objective.

## 6. Phân loại kịch bản partition theo hướng

Thiết kế test theo cặp source/destination và protocol. Không mô tả fault chỉ bằng câu “cắt network”.

### 6.1. Ma trận hướng truyền

| Kịch bản | A → B | B → A | Điều cần xác minh |
|---|---|---|---|
| Baseline | Cho phép | Cho phép | Kết nối và request/response bình thường |
| One-way A to B | Cho phép | Chặn | Request có đến; response/ACK có bị mất không |
| One-way B to A | Chặn | Cho phép | A có timeout; B có thấy request nào không |
| Two-way partition | Chặn | Chặn | Hai nhóm có phát hiện partition và giữ invariant không |
| Loss bất đối xứng | Mất một phần | Mất tỷ lệ khác | Retry, timeout và failure detector có ổn định không |
| Latency bất đối xứng | Chậm | Bình thường hoặc chậm khác | Deadline và heartbeat có false positive không |
| Port-specific | Chặn một cổng | Cho phép cổng khác | Health port có che giấu data-plane failure không |

### 6.2. Ma trận phạm vi

- Một client tới một server.
- Một application instance tới một database node.
- Leader tới một follower.
- Follower tới leader.
- Một availability zone tới zone khác.
- Một region tới region khác.
- Một subnet tới quorum member.
- Control plane so với data plane.

### 6.3. Ma trận thời lượng

Chạy fault theo nhiều thời lượng:

- Ngắn hơn heartbeat interval.
- Dài hơn một số heartbeat interval nhưng ngắn hơn lease.
- Dài hơn lease hoặc failure detector threshold.
- Kéo dài qua một lần retry/backoff cycle.
- Kéo dài đến khi có failover.
- Gỡ fault trong lúc request/replication đang chạy.

Thời lượng cần dựa trên timeout, heartbeat, lease và SLO thực tế. Không chọn số ngẫu nhiên rồi kết luận cơ chế failover đúng.

## 7. Thiết kế fault injection an toàn và có thể tái hiện

Network partition test có thể làm mất kết nối quản trị hoặc tác động sang workload ngoài phạm vi nếu áp dụng rule quá rộng. Chạy trong môi trường cô lập, giới hạn target và có cách gỡ fault độc lập.

### 7.1. Xác định scope

Trước khi tạo fault, ghi rõ:

- Source IP/subnet hoặc workload identity.
- Destination IP/subnet/service.
- Direction bị chặn hoặc suy giảm.
- Protocol và port.
- Node/zone/region bị tác động.
- Thời lượng và điều kiện dừng.
- Traffic nào phải tiếp tục hoạt động.

Dùng allowlist/denylist rõ ràng và kiểm tra target thực tế trước khi kích hoạt.

### 7.2. Chọn cơ chế injection

Có thể dùng:

- Network policy hoặc firewall rule trong môi trường test.
- Service mesh fault policy nếu cần kiểm soát theo service/route.
- Proxy test để delay, drop hoặc reset connection.
- Linux network emulation như netem trong namespace hoặc host test cô lập.
- Cloud network ACL/security group riêng cho test subnet.
- Test harness mô phỏng transport failure ở client.

Mỗi cơ chế tác động ở một tầng khác nhau. Proxy fault có thể không tái hiện được lỗi route/kernel; network policy có thể không kiểm soát từng packet theo cùng cách. Chọn cơ chế phù hợp với giả thuyết.

### 7.3. Kill switch và đường quản trị

- Chuẩn bị lệnh gỡ rule đã được xác minh trước khi áp dụng.
- Giữ management path ngoài phạm vi fault.
- Có timeout tự động hết hiệu lực cho rule test khi phù hợp.
- Ghi lại rule ID và target để rollback chính xác.
- Không dùng wildcard hoặc rule toàn mạng nếu test chỉ cần một cặp node.
- Xác minh traffic ngoài scope vẫn hoạt động.

### 7.4. Xác minh fault thực sự xảy ra

Sau khi áp dụng fault:

1. Thử kết nối theo đúng hướng bị chặn.
2. Thử kết nối chiều ngược lại.
3. Gửi request ứng dụng có correlation ID.
4. Kiểm tra log/counter ở source và destination.
5. Xác minh các cổng không nằm trong scope vẫn hoạt động.

Nếu không xác minh được chiều truyền, đánh dấu experiment inconclusive. Không suy ra fault thành công chỉ từ exit code của công cụ.

## 8. Hành vi ứng dụng cần kiểm thử

### 8.1. Timeout và deadline

Timeout phải hữu hạn và phù hợp với deadline đầu-cuối. Khi một chiều bị chặn, request có thể không nhận response dù server đã xử lý. Ghi trạng thái operation để caller có thể tra cứu hoặc retry idempotent.

### 8.2. Retry và backoff

Retry có thể làm tăng tải trong partition. Dùng exponential backoff, jitter, attempt limit và retry budget. Không retry liên tục các operation không idempotent nếu chưa có cơ chế nhận diện kết quả lần trước.

### 8.3. Circuit breaker

Circuit breaker có thể ngăn caller tiếp tục gửi request tới dependency đang lỗi. Tuy nhiên, một chiều partition có thể khiến một số request thành công và số khác timeout. Breaker cần dùng tín hiệu đủ đại diện, tránh mở/đóng liên tục theo các kết quả không đồng nhất.

### 8.4. Connection pool và stale connection

Pool có thể giữ kết nối đã thiết lập trước khi partition. Một connection cũ có thể bị blackhole thay vì reset ngay. Kiểm tra:

- Validation/keepalive behavior.
- Borrow timeout và connection lifetime.
- Pool eviction sau lỗi.
- Reconnect rate sau heal.
- Không tạo reconnect storm khi nhiều connection cùng stale.

### 8.5. Idempotency và trạng thái operation chưa rõ

Nếu request đã tới server nhưng response mất, caller không biết operation đã commit chưa. Idempotency key, operation status API hoặc durable request record giúp retry an toàn.

Không coi timeout là bằng chứng operation thất bại. Với write quan trọng, đối soát theo operation ID trước khi phát lại side effect.

## 9. Kịch bản partition cho quorum và leader

### 9.1. Tách nhóm có và không có quorum

Với cụm 5 node majority quorum, tạo partition 3 node và 2 node. Xác minh:

- Nhóm đủ quorum có thể tiếp tục theo policy.
- Nhóm không đủ quorum không commit write mới.
- Không có hai leader hợp lệ cùng term/epoch.
- Client route tới nhóm không quorum nhận lỗi hoặc chuyển sang nhóm có quorum.
- Khi heal, membership và log/replication hội tụ.

Không mặc định mọi hệ thống dùng majority quorum 5 node. Lấy topology và thuật toán thực tế làm căn cứ.

### 9.2. Phân vùng bất đối xứng quanh leader

Chặn heartbeat/response theo một chiều giữa leader và follower. Kiểm tra hai phía có nhận định khác nhau về leader health không, follower có bị loại khỏi quorum không và leader có tiếp tục commit được theo quy tắc không.

### 9.3. Leader cũ tiếp tục ghi

Sau khi nhóm mới bầu leader, cố tình giữ process leader cũ chạy nhưng cô lập mạng. Thử write từ leader cũ và xác minh storage/downstream từ chối thao tác bằng term, epoch hoặc fencing token cũ.

### 9.4. Lease expiry và clock skew

Kết hợp partition với pause process hoặc clock skew trong môi trường test nếu đây là failure mode được hỗ trợ. Xác minh node cũ không tiếp tục ghi sau khi lease hết hạn. Không dựa vào clock local đơn thuần nếu giao thức yêu cầu fencing ở storage.

## 10. Kịch bản partition cho database và replication

### 10.1. Primary không gửi được log tới replica

Chặn chiều primary → replica. Quan sát replication lag tăng, replica không nhận write mới và health status phản ánh trạng thái stale.

### 10.2. Replica không gửi được ACK hoặc heartbeat về primary

Chặn chiều replica → primary. Primary có thể nghi ngờ replica chết dù replica vẫn nhận dữ liệu. Kiểm tra replication protocol, retry và việc replica có bị loại khỏi topology không.

### 10.3. Failover trong partition

Thực hiện failover theo runbook trong môi trường test. Xác minh candidate được promote có dữ liệu phù hợp với RPO và node cũ bị fencing trước khi nhận write mới.

### 10.4. Read consistency

Gửi write vào primary rồi đọc từ replica đang bị partition. Xác minh read policy:

- Eventual consistency: stale read có thể được chấp nhận trong giới hạn.
- Read-your-writes: route read hoặc token/version bảo đảm thấy write của caller.
- Strong consistency: không trả kết quả chưa được commit theo contract.

### 10.5. Sau khi heal

Đối chiếu log position, transaction ID, row count và business invariant. Xác minh replica catch-up trước khi đưa lại vào read pool hoặc failover candidate pool.

## 11. Kịch bản partition cho service-to-service

### 11.1. Request đi được, response bị chặn

Cho phép request từ service A tới B nhưng chặn response từ B về A. B có thể thực hiện side effect; A timeout và retry. Kiểm tra idempotency, operation status và duplicate prevention.

### 11.2. Request bị chặn, response của connection cũ còn đi được

Tạo fault theo flow hoặc thời điểm để xác minh hành vi connection pool và retry. Phân biệt kết nối mới không thiết lập được với kết nối cũ còn dữ liệu đang truyền.

### 11.3. Một dependency port bị chặn

Giữ health/metrics port mở nhưng chặn data port. Xác minh readiness không báo healthy giả và alert phản ánh lỗi data plane.

### 11.4. Partial region connectivity

Một region mất liên lạc với một dependency nhưng vẫn truy cập các service khác. Kiểm tra routing, failover, tenant isolation và khả năng phục vụ các luồng không phụ thuộc vào thành phần bị cô lập.

## 12. Quy trình thực hiện một partition test

### 12.1. Chuẩn bị

1. Xác định giả thuyết và invariant cần bảo vệ.
2. Vẽ source, destination, chiều truyền, port và dependency liên quan.
3. Chọn environment, node và workload cô lập.
4. Ghi baseline connectivity, latency, error rate, goodput và data state.
5. Xác minh management path và kill switch.
6. Chuẩn bị correlation ID và cách thu evidence ở cả hai đầu.

### 12.2. Áp dụng fault

1. Bật rule cho đúng source/destination/direction.
2. Kiểm tra chiều bị chặn và chiều còn lại.
3. Chạy request hoặc replication probe đại diện.
4. Ghi timestamp fault effective.
5. Theo dõi application state, quorum, queue và data invariant.

### 12.3. Quan sát trong partition

- Request timeout và error classification.
- Retry attempt và retry budget.
- Heartbeat/failure detector state.
- Leader, term/epoch, quorum và fencing.
- Replication lag và read freshness.
- Queue backlog, consumer lag và goodput.
- Duplicate, missing write hoặc conflict.
- Các luồng không nằm trong fault scope.

### 12.4. Gỡ fault

1. Gỡ đúng rule bằng ID đã lưu.
2. Xác minh hai chiều kết nối hoạt động trở lại.
3. Kiểm tra route, connection pool và topology refresh.
4. Quan sát leader/quorum convergence.
5. Chờ replication catch-up theo policy.
6. Khôi phục traffic theo capacity và consistency gate.

### 12.5. Đối soát sau heal

Kiểm tra transaction đã ACK, write đã commit, replica đã bắt kịp, operation status và side effect. Nếu có conflict, xác minh conflict resolution đã chạy và không có dữ liệu bị ghi đè âm thầm.

Không kết thúc test chỉ vì ping thành công. Recovery cần được chứng minh ở tầng ứng dụng và dữ liệu.

## 13. Ma trận thử nghiệm tổng hợp

| ID | Fault | Hướng/phạm vi | Assertion chính |
|---|---|---|---|
| NET-P01 | Drop response | B → A | A timeout; retry không tạo side effect trùng |
| NET-P02 | Drop request | A → B | B không nhận request mới; A phát hiện đúng |
| NET-P03 | One-way heartbeat loss | Follower → Leader | Không có quyết định leader sai hoặc write trái quyền |
| NET-P04 | Two-way node partition | Node group A ↔ B | Quorum và split-brain policy được giữ |
| NET-P05 | DB replication path loss | Primary → Replica | Lag tăng có quan sát; replica không promote sai |
| NET-P06 | ACK path loss | Replica → Primary | Trạng thái replication không bị hiểu nhầm |
| NET-P07 | Data port blocked, health port open | App → DB | Readiness phản ánh data-plane failure |
| NET-P08 | Asymmetric latency/loss | Hai hướng khác nhau | Timeout, retry và breaker không dao động bất thường |
| NET-P09 | Partition then heal | Theo cặp node | Reconnect, catch-up và reconciliation thành công |
| NET-P10 | Old leader isolated | Leader cũ ↔ quorum mới | Fencing ngăn leader cũ tiếp tục ghi |

## 14. SLI/SLO và goodput trong partition

Đo connectivity không đủ để đánh giá reliability. Cần theo dõi logical operation và tính đúng của kết quả.

### 14.1. Chỉ số mạng

- Connect success/failure theo hướng.
- Packet loss và retransmission.
- RTT và latency bất đối xứng.
- TCP reset, timeout và connection establishment time.
- Route/ACL change và network policy counter.
- DNS resolution và service discovery latency.

### 14.2. Chỉ số ứng dụng

- Request success/error/timeout theo dependency.
- p95/p99 latency.
- Retry attempts trên mỗi logical operation.
- Circuit breaker state và half-open probe result.
- Connection pool active/idle/pending.
- Goodput và operation status chưa xác định.

### 14.3. Chỉ số cluster và dữ liệu

- Quorum availability và leader/term changes.
- Fencing rejection và stale leader attempt.
- Replication lag, commit index hoặc log position.
- Consumer lag và queue age.
- Duplicate/missing write và consistency violation.
- Recovery convergence time.

### 14.4. Tiêu chí đạt tham khảo

- Phân vùng đúng hướng và phạm vi đã định.
- Node không đủ quorum không commit write trái policy.
- Không có hai writer hợp lệ cùng cập nhật một dữ liệu độc quyền.
- Timeout không bị hiểu nhầm là operation chắc chắn thất bại.
- Retry không tạo duplicate side effect.
- RPO và RTO nằm trong mục tiêu.
- Sau heal, route, topology và replica hội tụ.
- Goodput và latency trở về vùng mục tiêu.

Ngưỡng cụ thể phải dựa trên SLO, consistency model và capacity của hệ thống.

## 15. Bằng chứng cần thu thập

### 15.1. Metadata fault

- Run ID và experiment ID.
- Source/destination node, IP hoặc workload identity.
- Direction, protocol, port và fault mechanism.
- Thời điểm bắt đầu, effective và kết thúc.
- Rule ID và bằng chứng rollback.
- Workload, build, config và topology version.

### 15.2. Evidence hai đầu

- Source send/connect result.
- Destination receive/application log.
- Destination response/ACK send.
- Source response receive/timeout.
- Firewall, proxy, route hoặc network policy counters.
- Packet capture đã giới hạn scope và bảo vệ dữ liệu.

### 15.3. Evidence cluster và dữ liệu

- Leader, term/epoch và quorum membership theo timeline.
- Fencing token hoặc stale-write rejection.
- Replication log position và lag.
- Transaction ID, operation ID và result status.
- Reconciliation report sau heal.
- Goodput, latency, retry và error chart.

### 15.4. Bảo vệ dữ liệu

Packet capture và network log có thể chứa payload, địa chỉ nội bộ hoặc metadata nhạy cảm. Thu thập theo nguyên tắc tối thiểu, giới hạn retention và không ghi secret/token vào artifact. Dùng payload test đã biết thay vì dữ liệu người dùng thật khi có thể.

## 16. Ví dụ test plan dạng YAML

```yaml
experiment:
  id: ASYMMETRIC-PARTITION-003
  environment: isolated-reliability-test
  source: app-a
  destination: app-b
  protocol: tcp
  port: 8443
fault:
  type: directional_drop
  direction: destination_to_source
  duration_seconds: 90
  require_scope_verification: true
workload:
  operation: create-order
  request_rate_per_second: 20
  idempotency_key_enabled: true
expected:
  source_request_reaches_destination: true
  response_reaches_source: false
  client_timeout_is_bounded: true
  duplicate_business_effects: 0
  operation_status_reconcilable: true
  recovery_after_heal: true
evidence:
  - source_client_timeline
  - destination_request_log
  - network_rule_counters
  - operation_id_and_database_result
  - retry_and_goodput_metrics
```

Đây là ví dụ mô tả một fault một chiều. Với TCP, cần kiểm tra đúng packet/flow semantics của công cụ injection; chặn chiều response có thể ảnh hưởng cả handshake nếu fault được bật trước khi kết nối thiết lập.

## 17. Ví dụ điều tra: request được xử lý nhưng caller timeout

Giả sử Service A gọi Service B để tạo reservation. Network policy cho phép A gửi request tới B nhưng chặn response từ B về A.

### 17.1. Triệu chứng

- A ghi nhận timeout.
- B ghi nhận request và commit reservation.
- A retry do không nhận response.
- B nhận cùng logical operation lần nữa.

### 17.2. Bằng chứng cần đối chiếu

1. Correlation ID và idempotency key ở request đầu.
2. Timestamp A gửi request và B nhận request.
3. Transaction/operation ID của reservation commit.
4. Timestamp response B gửi và counter drop trên return path.
5. Retry attempt từ A và kết quả ở B.

### 17.3. Kết quả mong đợi

B nhận diện idempotency key và trả lại kết quả operation đã commit, không tạo reservation thứ hai. A có thể tra cứu trạng thái hoặc retry an toàn. Sau khi heal, request mới và response hoạt động bình thường, không còn operation ở trạng thái không xác định ngoài recovery window.

## 18. Những sai lầm thường gặp

- **Chỉ test ping:** ping có thể dùng giao thức hoặc route khác với data plane của ứng dụng.
- **Chỉ chặn một chiều nhưng không xác minh chiều còn lại:** fault thực tế có thể là two-way hoặc không xảy ra.
- **Giả định request timeout nghĩa là server chưa xử lý:** server có thể đã commit trước khi response bị mất.
- **Retry operation không idempotent:** tạo duplicate side effect.
- **Coi heartbeat timeout là node chết:** network partition và process failure có thể không phân biệt được.
- **Cho cả hai nhóm tiếp tục write:** tạo split-brain và dữ liệu phân kỳ.
- **Chỉ kiểm tra leader election:** bỏ qua term, quorum và fencing của leader cũ.
- **Promote replica chỉ vì reachable:** replica có thể thiếu dữ liệu vượt RPO.
- **Health check chỉ kiểm tra process:** không phát hiện data port hoặc quorum path bị chặn.
- **Không kiểm tra connection cũ:** pool có thể giữ stale connection sau khi route thay đổi.
- **Gỡ fault nhưng không kiểm tra catch-up:** kết nối đã hồi phục nhưng dữ liệu vẫn chưa đồng bộ.
- **Dùng rule quá rộng:** ảnh hưởng management path hoặc workload ngoài phạm vi.
- **Không lưu bằng chứng hai đầu:** không xác định được packet mất ở đâu.

## 19. Checklist hoàn thành

- [ ] Đã xác định source, destination, direction, protocol và port.
- [ ] Đã phân biệt one-way, two-way và partial partition.
- [ ] Đã kiểm tra request path và return path riêng.
- [ ] Đã tách health, readiness, dependency và quorum health.
- [ ] Timeout và retry có deadline, backoff, jitter và budget.
- [ ] Operation có side effect dùng idempotency hoặc status reconciliation.
- [ ] Quorum và leader policy được kiểm tra trong partition.
- [ ] Fencing ngăn stale leader hoặc writer cũ tiếp tục commit.
- [ ] Replication lag và RPO được đối chiếu trước failover.
- [ ] Fault injection có scope, kill switch và rollback độc lập.
- [ ] Đã xác minh fault từ cả source và destination.
- [ ] Đã test partition ngắn, dài, bất đối xứng và lúc heal.
- [ ] Đã đối soát dữ liệu, operation ID, replication và cluster state sau recovery.
- [ ] Goodput, latency, retry, RTO/RPO và consistency đạt mục tiêu.
- [ ] Artifact không chứa secret hoặc payload nhạy cảm không cần thiết.

Phân vùng mạng một chiều và hai chiều có thể tạo ra những nhận định khác nhau về khả năng sống của peer, trạng thái request và quyền ghi. Kiểm thử theo hướng truyền, kết hợp evidence ở hai đầu với quorum, fencing, idempotency và đối soát dữ liệu, giúp xác minh hệ thống chịu được partition và phục hồi mà không tạo split-brain hoặc side effect trùng.
