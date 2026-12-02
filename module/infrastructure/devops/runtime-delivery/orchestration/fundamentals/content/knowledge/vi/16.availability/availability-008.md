# Đánh giá phân vùng mạng và yêu cầu nhất quán của ứng dụng có trạng thái

## 1. Vì sao phân vùng mạng là rủi ro đặc biệt với ứng dụng có trạng thái?

Ứng dụng không trạng thái thường có thể tạo thêm Pod thay thế khi một Pod mất kết nối. Nếu request được gửi lại tới replica khác, ứng dụng vẫn có thể tiếp tục phục vụ mà không cần khôi phục dữ liệu cục bộ của Pod.

Ứng dụng có trạng thái (stateful) giữ hoặc cập nhật dữ liệu cần được chia sẻ nhất quán giữa nhiều tiến trình, ví dụ database, hệ thống hàng đợi, cache có dữ liệu ghi, object metadata service hoặc ứng dụng lưu file. Khi các node không còn liên lạc được với nhau, mỗi phía có thể nhìn thấy một tập thành viên và trạng thái khác nhau. Nếu cả hai phía cùng nhận ghi, dữ liệu có thể phân nhánh hoặc bị ghi đè.

Trong Kubernetes, controller có thể tạo Pod thay thế khi thấy Pod cũ không còn hoạt động. Nhưng phân vùng mạng không luôn đồng nghĩa tiến trình cũ đã dừng. Node bị cô lập có thể vẫn chạy container và tiếp tục truy cập volume hoặc backend mà nó còn kết nối được. Nếu Pod mới được khởi động ở node khác trong khi tiến trình cũ vẫn có quyền ghi, hệ thống có nguy cơ **split-brain**: hai tiến trình cùng tin rằng mình là chủ sở hữu hợp lệ của cùng một dữ liệu.

Vì vậy, đánh giá khả năng sẵn sàng của stateful workload cần xác định:

- Phân vùng mạng ảnh hưởng những thành phần nào: Pod-to-Pod, node-to-control-plane, client-to-database, replica-to-replica hay storage path?
- Ứng dụng yêu cầu mức nhất quán nào khi các thành viên không liên lạc được?
- Nhóm node nào còn quorum và có quyền nhận ghi?
- Tiến trình cũ đã bị dừng hoặc bị fencing trước khi tiến trình thay thế được phép ghi chưa?
- Sau khi mạng phục hồi, dữ liệu phân nhánh sẽ được hợp nhất, loại bỏ hay khôi phục từ nguồn có thẩm quyền?

Tự phục hồi đúng nghĩa phải giữ được tính đúng đắn của dữ liệu trong cả thời gian phân vùng và giai đoạn phục hồi.

## 2. Phân vùng mạng là gì?

Phân vùng mạng (network partition) xảy ra khi một nhóm thành phần không thể trao đổi thông điệp với một nhóm khác trong thời gian đủ dài để ảnh hưởng tới quyết định của hệ thống. Các tiến trình có thể vẫn đang chạy; chỉ đường liên lạc giữa chúng bị gián đoạn hoặc suy giảm.

Một số dạng thường gặp:

- **Node-to-control-plane partition:** worker node không liên lạc được với API server hoặc control plane.
- **Pod-to-Pod partition:** các replica không thể trao đổi heartbeat, replication log hoặc transaction.
- **Cross-zone partition:** mạng giữa các availability zone bị lỗi nhưng các node trong từng zone vẫn liên lạc nội bộ được.
- **Client-to-service partition:** client không tới được một số endpoint hoặc chỉ tới được một phía của hệ thống.
- **Storage partition:** ứng dụng vẫn chạy nhưng mất đường truy cập tới volume, storage controller hoặc database backend.
- **Partial partition:** một số giao thức/port hoạt động, số khác bị chặn; một phía có thể truy cập API nhưng không truy cập được replication port.

Cần phân biệt phân vùng mạng với tiến trình chết:

| Tình trạng | Điều gì xảy ra | Rủi ro chính |
|---|---|---|
| Process crash | Process kết thúc | Mất tiến trình; controller/runtime có thể khởi động lại hoặc thay thế |
| Node power-off | Máy không còn chạy | Các Pod trên node mất khả năng thực thi |
| Network partition | Process/node vẫn chạy nhưng một số đường liên lạc bị mất | Nhiều phía có thể cùng tin rằng phía kia đã chết |
| Network latency cao | Thông điệp tới chậm hoặc timeout | Timeout giả, retry, bầu chọn leader không cần thiết |
| Packet loss/chập chờn | Thông điệp thất lạc không ổn định | Replication lag, heartbeat không đều, failover lặp lại |

Một timeout không chứng minh node hoặc leader đã chết. Nó chỉ cho biết caller chưa nhận được phản hồi trong thời hạn đã đặt. Hệ thống phân tán phải thiết kế cho tình huống không thể phân biệt chắc chắn process đã chết với process chỉ đang bị cô lập.

## 3. Nhất quán của dữ liệu có nhiều mức

Từ “consistency” có thể chỉ nhiều khái niệm. Khi thiết kế stateful workload, cần xác định chính xác ứng dụng yêu cầu điều gì.

### Linearizability (nhất quán tuyến tính)

Mỗi thao tác đọc/ghi có thể được xem như xảy ra tại một thời điểm duy nhất giữa lúc gọi và lúc trả kết quả, và thứ tự đó phù hợp với thứ tự thực tế của các thao tác đã hoàn tất. Một client đọc sau khi ghi thành công phải nhìn thấy giá trị mới nhất theo thứ tự toàn cục.

Đây là mức mạnh thường cần cho số dư tài khoản, cấp phát tài nguyên duy nhất, khóa phân tán hoặc metadata quan trọng.

### Sequential consistency

Mọi client quan sát cùng một thứ tự thao tác, nhưng thứ tự đó không nhất thiết phải trùng với thứ tự thời gian thực giữa các client khác nhau. Mức này yếu hơn linearizability.

### Causal consistency

Các thao tác có quan hệ nhân quả phải được quan sát theo đúng thứ tự. Những thao tác không liên quan có thể được quan sát theo thứ tự khác nhau ở các replica.

### Eventual consistency

Nếu không còn cập nhật mới và việc truyền dữ liệu cuối cùng thành công, các replica sẽ hội tụ về cùng một trạng thái. Trong thời gian hội tụ, client có thể đọc dữ liệu cũ hoặc thấy các giá trị khác nhau tùy replica.

Eventual consistency có thể phù hợp với feed, số liệu tổng hợp hoặc dữ liệu có thể hòa giải. Nó không tự động phù hợp với mọi nghiệp vụ; ứng dụng cần định nghĩa cách giải quyết xung đột và chấp nhận dữ liệu tạm thời cũ.

### Consistency trong ACID và consistency trong hệ phân tán

Consistency trong ACID nói về việc transaction đưa database từ một trạng thái hợp lệ sang trạng thái hợp lệ khác theo các invariant/constraint đã định nghĩa. Consistency trong CAP hoặc mô hình replication nói về việc nhiều node/client nhìn thấy các thao tác theo thứ tự nào. Hai khái niệm liên quan nhưng không đồng nghĩa.

| Yêu cầu nghiệp vụ | Mức thường cần cân nhắc |
|---|---|
| Số dư không được chi tiêu hai lần | Linearizability hoặc transaction/serialization mạnh |
| Chỉ một leader được phép ghi metadata | Consensus, lease kèm fencing hoặc cơ chế single-writer được bảo vệ |
| Feed cập nhật chậm vài giây vẫn chấp nhận được | Eventual hoặc causal consistency |
| Cache có thể dựng lại từ database chính | Staleness có giới hạn, invalidation hoặc rebuild |
| Hàng đợi cần tránh xử lý trùng gây side effect | Delivery semantics kết hợp idempotency và transaction |

Không chọn mô hình nhất quán chỉ dựa trên tên database hoặc loại Kubernetes workload. Phải bắt đầu từ invariant của dữ liệu và hành vi mà client được phép nhìn thấy.

## 4. CAP: điều gì xảy ra khi mạng bị phân vùng?

CAP mô tả một giới hạn trong hệ thống dữ liệu phân tán: khi xảy ra network partition, một hệ thống không thể đồng thời đảm bảo cả:

- **Consistency (C):** mọi thao tác đọc được chấp nhận đều quan sát một thứ tự nhất quán mạnh, thường được diễn giải bằng linearizability.
- **Availability (A):** mọi request tới node không bị lỗi đều nhận được phản hồi thành công trong thời gian hữu hạn.
- **Partition tolerance (P):** hệ thống tiếp tục vận hành trong khi thông điệp giữa các nhóm node bị mất hoặc không thể truyền qua mạng.

Trong một hệ thống phân tán qua mạng, partition là tình huống cần tính đến. Khi partition xảy ra, hệ thống phải quyết định có tiếp tục nhận request ở mọi phía hay từ chối/đợi ở phía không thể xác nhận trạng thái mới nhất.

- Hệ thống ưu tiên consistency mạnh có thể chỉ cho phía còn quorum tiếp tục ghi; phía thiểu số từ chối hoặc timeout.
- Hệ thống ưu tiên availability có thể tiếp tục nhận ghi ở nhiều phía, sau đó cần hòa giải xung đột và có thể không cung cấp linearizability.

CAP không có nghĩa hệ thống luôn chỉ được chọn hai chữ cái cố định trong mọi tình huống. Trade-off quan trọng xuất hiện khi partition xảy ra; khi mạng bình thường, hệ thống vẫn có thể đạt cả consistency và availability theo thiết kế của nó. CAP cũng không thay thế việc đánh giá latency, durability, replication lag hoặc các mức consistency cụ thể.

Ví dụ, một database có ba voter ở ba zone. Nếu một zone bị cô lập và hai voter còn lại vẫn liên lạc được, nhóm hai node có majority có thể tiếp tục commit. Node ở zone cô lập không có quorum nên phải ngừng nhận ghi có tính authoritative. Nếu cả ba node vẫn nhận ghi độc lập, hệ thống có thể tạo hai lịch sử khác nhau và cần conflict resolution.

## 5. Quorum: quyết định nhóm nào có quyền tiến hành

Quorum là số phiếu tối thiểu để một nhóm replica đưa ra quyết định có thẩm quyền. Trong hệ thống consensus dùng majority, quorum thường là:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Trong đó \(N\) là tổng số voter.

| Số voter \(N\) | Majority quorum \(Q\) | Số voter có thể mất mà vẫn còn quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Với ba voter, một node có thể hỏng mà hai node còn lại vẫn đạt quorum. Nếu ba voter phân bố một node mỗi zone, mất một zone vẫn có thể giữ quorum. Nếu hai voter nằm trong cùng zone, mất zone đó có thể làm mất majority dù cluster còn node ở zone khác.

Quorum chỉ có ý nghĩa khi các voter thuộc cùng một cấu hình membership và giao thức consensus có khả năng đảm bảo an toàn. Không được tự suy ra quorum bằng cách đếm Pod đang Ready hoặc số replica của Deployment.

Một số lưu ý:

- **Voter và replica đọc không nhất thiết giống nhau.** Một read replica có thể không có quyền bỏ phiếu trong consensus.
- **Không được tự ý khởi động thêm voter ngoài membership.** Tăng số thành viên không đúng quy trình có thể làm mất quorum hoặc tạo cấu hình không hợp lệ.
- **Quorum không tự đảm bảo ứng dụng đã fencing node cũ.** Cần cơ chế ngăn phía mất kết nối tiếp tục ghi vào tài nguyên dùng chung.
- **Đặt voter theo failure domain.** Phân bố theo zone/rack giúp tránh một sự cố hạ tầng làm mất đa số voter.
- **Tính cả latency.** Majority nằm ở nhiều zone có thể tăng thời gian commit do cần chờ trao đổi liên vùng.

Ví dụ ba node etcd dùng majority quorum hai. Khi một node mất kết nối, hai node còn lại có thể duy trì consensus. Nếu chỉ còn một node, hệ thống không được phép tự coi node đó là majority và nhận ghi tùy ý, vì sẽ phá vỡ an toàn của consensus.

## 6. Các mô hình replication và hành vi khi partition

### Single leader / primary-replica

Một node leader nhận ghi và truyền log sang follower. Nếu leader mất khả năng phục vụ, nhóm replica thực hiện failover theo giao thức bầu chọn.

Ưu điểm là đường ghi rõ ràng và dễ giữ thứ tự. Rủi ro xuất hiện khi hai phía cùng tin rằng mình là leader. Leader mới chỉ an toàn khi cơ chế bầu chọn và fencing ngăn leader cũ tiếp tục commit.

### Multi-leader

Nhiều node có thể nhận ghi. Mô hình này tăng khả năng ghi cục bộ khi liên kết giữa vùng bị đứt, nhưng xung đột có thể phát sinh khi hai phía sửa cùng bản ghi hoặc cùng invariant.

Cần có quy tắc conflict resolution: last-write-wins, version vector, CRDT, nghiệp vụ merge hoặc từ chối một số thao tác. Last-write-wins có thể làm mất cập nhật hợp lệ nếu timestamp không phản ánh đúng quan hệ nhân quả hoặc nếu hai thay đổi không thể thay thế cho nhau.

### Leaderless / quorum read-write

Client gửi thao tác tới nhiều replica và áp dụng ngưỡng read/write quorum theo mô hình của hệ thống. Có thể tăng khả năng đọc/ghi khi một số replica không sẵn sàng, nhưng mức nhất quán phụ thuộc giao thức, cấu hình quorum, read repair, hinted handoff và cách xử lý concurrent writes.

Không nên giả định chỉ cần \(R + W > N\) là mọi hệ thống đều linearizable; công thức đó là một điều kiện giao nhau trong một số mô hình quorum, còn tính nhất quán thực tế phụ thuộc giao thức và cách xử lý version/concurrency.

### Event log và consumer

Một log phân vùng có leader/replica và offset. Khi partition, producer hoặc consumer có thể bị giới hạn theo leader/quorum. Consumer cần xử lý việc giao lại message, replay và side effect trùng. Idempotency key hoặc transaction/outbox pattern giúp bảo vệ invariant nghiệp vụ.

## 7. Kubernetes phát hiện node mất liên lạc như thế nào?

Kubernetes có thể phát hiện node không cập nhật heartbeat hoặc Lease trong thời gian mong đợi. Node controller sau đó cập nhật Node condition và có thể thêm taint như `node.kubernetes.io/unreachable` hoặc `node.kubernetes.io/not-ready`. Pod có toleration tương ứng có thể tiếp tục tồn tại trong một khoảng thời gian trước khi bị evict; thời gian và hành vi cụ thể phụ thuộc cấu hình controller, toleration và phiên bản cluster.

Điểm quan trọng là **control plane không thể luôn biết process trên node cô lập đã dừng hay chưa**. Node có thể mất đường tới API server nhưng vẫn chạy container, còn CPU, RAM, disk và kết nối tới một số hệ thống khác.

Do đó:

- Node `NotReady` không chứng minh process đã chết.
- Pod bị đánh dấu terminating hoặc bị xóa khỏi API không nhất thiết chứng minh process cũ đã ngừng thực thi ngay lập tức.
- Tạo Pod thay thế ở node khác không tự động thu hồi quyền ghi của process cũ.
- Service endpoint/readiness có thể ngừng gửi request mới tới Pod không Ready, nhưng không ngăn process cũ tiếp tục ghi vào database hoặc volume.
- Force-delete Pod object chỉ xóa trạng thái API; nó không phải bằng chứng rằng node hoặc process đã được fencing.

Kubernetes quản lý desired state và placement. Tính an toàn của dữ liệu cần được bảo vệ bởi database/consensus protocol, storage fencing và cơ chế ownership của ứng dụng.

## 8. StatefulSet và PVC giữ danh tính, không tự giải quyết split-brain

StatefulSet cung cấp ordinal ổn định, tên Pod ổn định và claim riêng theo `volumeClaimTemplates`. Khi Pod `database-0` được tạo lại, StatefulSet có thể gắn lại PVC gắn với ordinal đó. Điều này hữu ích để khôi phục identity và dữ liệu của replica.

Tuy nhiên, StatefulSet không tự xác nhận rằng process cũ trên node partition đã dừng. Nếu control plane xóa Pod object cũ và tạo Pod mới ở node khác, tiến trình cũ có thể vẫn tồn tại trong khi Pod mới gắn cùng claim hoặc được cấu hình truy cập cùng database.

Một số cơ chế cần hiểu rõ:

- `ReadWriteOnce` giới hạn mount read-write theo một node, không phải cơ chế khóa một process duy nhất trên toàn cluster.
- `ReadWriteOncePod` giới hạn claim được mount read-write bởi một Pod theo hỗ trợ của CSI và Kubernetes; nó vẫn không thay thế cơ chế fencing vật lý hoặc xác nhận tiến trình cũ đã dừng trong mọi loại lỗi.
- Volume attach/detach có thể giúp kiểm soát việc gắn volume giữa các node, nhưng hành vi an toàn phụ thuộc CSI driver, cloud provider và khả năng fence node cũ.
- PV node affinity có thể giới hạn volume ở một zone. Nó không tự sao chép dữ liệu sang zone khác.
- PVC riêng cho từng replica giúp cô lập dữ liệu; nó không tự tạo replication hay consensus giữa các replica.

Với database, thường nên để database engine quản lý replication, election và consistency; Kubernetes cung cấp vòng đời Pod, placement, volume và network. Không tự viết một controller chỉ dựa trên Pod Ready để quyết định primary nếu không có giao thức bảo vệ ghi.

## 9. Readiness, liveness và PDB không phải cơ chế chống split-brain

Các cơ chế health của Kubernetes giải quyết những vấn đề khác nhau:

| Cơ chế | Tác dụng | Không đảm bảo điều gì? |
|---|---|---|
| Readiness probe | Cho biết Pod có đủ điều kiện nhận traffic mới hay không | Không dừng process hoặc thu hồi quyền ghi |
| Liveness probe | Yêu cầu kubelet restart container khi probe thất bại | Không xác nhận replica khác đã có quyền ghi an toàn |
| Startup probe | Cho ứng dụng thời gian khởi động trước khi áp dụng liveness/readiness | Không giải quyết membership hoặc quorum |
| PodDisruptionBudget | Giới hạn một số voluntary eviction qua Eviction API | Không ngăn node chết, network partition hoặc involuntary disruption |
| StatefulSet | Giữ ordinal và liên kết claim theo Pod | Không tự bầu primary hoặc fence node cũ |
| Service/EndpointSlice | Chọn endpoint phù hợp để nhận traffic | Không chặn truy cập trực tiếp hoặc ghi từ process bị cô lập |

Không dùng liveness probe để tự động restart database chỉ vì node không thể liên lạc với peer. Nếu cả hai phía cùng phản ứng với timeout bằng cách restart hoặc bầu leader, có thể làm sự cố lan rộng. Health check cần phân biệt lỗi process nội bộ với lỗi dependency/network bên ngoài.

## 10. Split-brain hình thành ra sao?

Giả sử database có một primary và một standby. Cả hai node liên lạc qua heartbeat. Một partition làm hai node không thể trao đổi:

1. Primary vẫn chạy và tiếp tục nhận ghi từ client ở phía A.
2. Standby không nhận heartbeat, cho rằng primary đã chết.
3. Standby được promote thành primary ở phía B.
4. Client ở cả hai phía tiếp tục ghi.
5. Hai lịch sử dữ liệu phát triển độc lập.

Khi mạng phục hồi, hai node không thể chỉ đơn giản đồng bộ theo kiểu “node mới nhất thắng” nếu cả hai đã commit transaction hợp lệ. Cần một cơ chế xác định lịch sử authoritative và hòa giải hoặc loại bỏ các transaction ở nhánh còn lại.

Sơ đồ:

```mermaid
flowchart TB
    subgraph A["Phân vùng A"]
      PA[Primary cũ]
      CA[Client A]
      CA --> PA
      PA --> DA[(Lịch sử dữ liệu A)]
    end
    subgraph B["Phân vùng B"]
      PB[Standby được promote]
      CB[Client B]
      CB --> PB
      PB --> DB[(Lịch sử dữ liệu B)]
    end
    PA <-. "Heartbeat bị đứt" .-> PB
    A -. "Network partition" .- B
    DA --> REC[Phục hồi và đối chiếu]
    DB --> REC
    REC --> DEC{Xác định lịch sử authoritative}
    DEC -->|Theo consensus / fencing| SAFE[Tiếp tục một writer hợp lệ]
    DEC -->|Không thể hòa giải tự động| MANUAL[Khôi phục có kiểm soát]
```

Split-brain có thể gây:

- Lost update: một nhánh bị ghi đè khi hợp nhất.
- Double spending: cùng số dư được sử dụng ở hai phía.
- Duplicate identity: hai tiến trình cùng cấp một ID hoặc giữ cùng lease logic.
- Divergent schema/metadata: hai phía áp dụng thay đổi cấu trúc khác nhau.
- Corrupt filesystem: nhiều writer thao tác trên filesystem không hỗ trợ multi-writer.
- Inconsistent side effects: gửi thanh toán, email hoặc message hai lần.

Không phải mọi partition đều dẫn tới split-brain. Giao thức consensus, quorum và fencing đúng có thể làm phía không có quyền ghi chuyển sang read-only hoặc ngừng phục vụ thao tác cần consistency mạnh.

## 11. Leader election cần đi cùng fencing

Leader election chọn tiến trình được xem là leader theo một giao thức. Kubernetes Lease thường được dùng để phối hợp leader election cho controller hoặc ứng dụng. Lease chứa thông tin holder identity và thời hạn renew; client cập nhật object qua API server.

Lease có ích để chọn một leader logic, nhưng chỉ dựa vào lease chưa đủ bảo vệ dữ liệu khi network partition:

- Node cũ có thể bị cô lập khỏi API server nhưng vẫn truy cập database.
- Lease hết hạn và leader mới được chọn.
- Process cũ có thể không biết lease đã mất và vẫn tiếp tục gửi ghi.
- Clock skew, pause dài hoặc network delay có thể làm thời gian quan sát khác nhau.

**Fencing token** bổ sung một lớp bảo vệ: mỗi lần cấp quyền sở hữu mới, hệ thống tăng một token đơn điệu. Data store chỉ chấp nhận thao tác từ token mới nhất; thao tác của leader cũ mang token thấp hơn bị từ chối.

Ví dụ khái niệm:

```text
Leader A nhận token 41
Leader A bị partition
Lease hết hạn, Leader B nhận token 42
Storage ghi nhận token hiện tại = 42
Leader A gửi write với token 41 -> bị từ chối
Leader B gửi write với token 42 -> được chấp nhận
```

Fencing chỉ hiệu quả khi thành phần bảo vệ dữ liệu thực sự kiểm tra token một cách nguyên tử trước hoặc trong thao tác ghi. Nếu token chỉ được ghi vào log hoặc kiểm tra ở ứng dụng nhưng storage không enforce, leader cũ vẫn có thể ghi.

Với database, có thể triển khai fencing thông qua epoch/term, generation number, transaction condition, advisory lock có token hoặc cơ chế native của database/consensus system. Cách cụ thể phải phù hợp với storage engine và bảo đảm mọi write path đều được kiểm soát.

## 12. Quyết định phục vụ theo quorum và yêu cầu nghiệp vụ

Khi một phần cluster bị cô lập, ứng dụng có thể áp dụng các chế độ:

- **Read-write ở phía có quorum:** chỉ phía có majority/leader hợp lệ nhận thao tác cần consistency mạnh.
- **Read-only ở phía thiểu số:** cho phép đọc dữ liệu đã biết là an toàn, nhưng phải công bố độ cũ có thể có.
- **Reject/timeout thao tác quan trọng:** từ chối giao dịch nếu không thể xác nhận quyền commit.
- **Degraded mode:** cho phép tính năng không phụ thuộc dữ liệu authoritative, ví dụ đọc catalog cache, nhưng tạm ngừng thanh toán hoặc cấp phát ID.
- **Local write với reconciliation:** chỉ phù hợp nếu nghiệp vụ cho phép xung đột và có quy tắc merge được định nghĩa rõ.

Phải phân loại thao tác theo invariant. Ví dụ:

| Thao tác | Có thể cho phép ở minority partition? | Lý do |
|---|---|---|
| Xem catalog cache | Có thể, nếu chấp nhận dữ liệu cũ | Không làm thay đổi trạng thái authoritative |
| Xem số dư tài khoản | Có thể trả dữ liệu có nhãn staleness hoặc từ chối | Đọc cũ có thể gây quyết định sai |
| Chuyển tiền | Thường từ chối nếu không thể xác nhận commit/quorum | Tránh double spending |
| Ghi audit event cục bộ | Có thể nếu có ID duy nhất và reconcile | Cần bảo đảm không mất/trùng khi đồng bộ |
| Cấp ID duy nhất toàn cục | Cần allocator/consensus hoặc dải ID không trùng | Hai phía không được cấp cùng định danh |
| Cập nhật hồ sơ người dùng | Có thể dùng version/merge nếu nghiệp vụ chấp nhận | Xung đột có thể được giải quyết theo trường |

Availability phải được đo theo thao tác nghiệp vụ, không chỉ theo việc HTTP endpoint trả 200. Một hệ thống trả 200 nhưng ghi dữ liệu vào nhánh không thể hợp nhất không phải là khả dụng đúng nghĩa.

## 13. Thiết kế phân bố replica và quorum theo failure domain

Để chịu được mất một zone, các voter hoặc replica cần được phân bố sao cho một zone đơn lẻ không chứa đa số quyền quyết định. Có thể dùng node labels và topology spread để định hướng placement.

Ví dụ Pod template cho các replica có thể trải đều theo zone:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger
  namespace: production
spec:
  serviceName: ledger
  replicas: 3
  selector:
    matchLabels:
      app: ledger
  template:
    metadata:
      labels:
        app: ledger
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: ledger
      containers:
        - name: database
          image: example/ledger-db:5.2
          resources:
            requests:
              cpu: "1"
              memory: "2Gi"
```

Đây là ví dụ placement; nó không cấu hình replication, quorum hoặc leader election cho database. Ứng dụng/database phải tự hỗ trợ ba thành viên và cách xử lý majority. Nếu cluster chỉ có hai zone hoặc một zone không đủ capacity, `DoNotSchedule` có thể khiến Pod Pending; cần đánh giá trade-off giữa spread bắt buộc và khả năng phục hồi.

Ngoài topology spread, cần:

- Dùng `podAntiAffinity` hoặc topology constraints phù hợp để tránh các voter cùng node.
- Đảm bảo node pool mỗi zone có đủ CPU/RAM, Pod slots và storage.
- Tính cả DaemonSet, Pod surge và capacity sau khi mất một failure domain.
- Dùng storage có replication/availability phù hợp với database; không nhầm volume zone-local với dữ liệu replicated.
- Đặt quorum membership theo số voter và failure domain, không theo số Pod bất kỳ.
- Theo dõi network latency liên zone để quorum commit không vượt ngân sách latency.

Không đặt mọi replica trong một zone rồi chỉ thêm PodDisruptionBudget để tuyên bố có HA. PDB không phân tán replica và không bảo vệ trước mất zone.

## 14. Quy trình ứng phó khi nghi ngờ network partition

Khi một stateful workload mất liên lạc giữa các replica, tránh promote hoặc force-delete ngay lập tức. Trước hết phải xác định phía nào có quyền authoritative.

### Bước 1: Xác định phạm vi partition

Kiểm tra:

- Node nào Ready, NotReady hoặc Unknown.
- Pod-to-Pod traffic có bị mất giữa zone/node nào không.
- Node còn liên lạc được với API server, database, storage và client nào.
- Lỗi chỉ ở một port/protocol hay mọi đường mạng.
- DNS, CNI, route, firewall/security group, MTU và NetworkPolicy có thay đổi không.

### Bước 2: Xác định membership và quorum

Đọc trạng thái từ chính hệ thống stateful: thành viên hiện tại, leader/term, commit index, replication lag, voter count và quorum status. Không suy ra quorum từ `kubectl get pods`.

### Bước 3: Ngăn hai phía cùng ghi

Xác minh giao thức election có majority và storage có fencing. Nếu không chứng minh được node cũ đã bị fence, không promote writer thứ hai cho cùng dữ liệu. Có thể cần tạm dừng ghi, cô lập network hoặc dùng cơ chế fence của hạ tầng theo runbook.

### Bước 4: Chọn chế độ phục vụ

Chỉ cho phép thao tác cần consistency mạnh ở phía có quyền commit. Phía còn lại có thể read-only, degraded hoặc từ chối request theo chính sách nghiệp vụ.

### Bước 5: Khôi phục đường liên lạc và đối chiếu dữ liệu

Sau khi mạng phục hồi, kiểm tra leader/term, log position, replication lag, checksum, transaction và dữ liệu divergent. Làm theo hướng dẫn recovery của database. Không xóa PVC hoặc khởi động lại toàn bộ replica một cách đồng loạt.

### Bước 6: Xác minh trước khi mở lại ghi

- Membership ổn định và chỉ có một leader hợp lệ.
- Quorum được thiết lập.
- Fencing token/epoch mới được data store chấp nhận.
- Replica đã đồng bộ theo chính sách.
- Read/write test và invariant nghiệp vụ đạt.
- Metrics và logs không còn báo split-brain hoặc replication divergence.

## 15. Lệnh Kubernetes hỗ trợ chẩn đoán

Các lệnh sau cung cấp góc nhìn Kubernetes; cần kết hợp với công cụ quản trị database/consensus để đánh giá dữ liệu:

```bash
# Xem node condition và trạng thái tổng thể
kubectl get nodes -o wide

# Xem node chi tiết, taint và event
kubectl describe node <node-name>

# Xem Pod theo node, IP và trạng thái
kubectl get pods -n production -o wide

# Xem event của Pod và lý do chưa sẵn sàng
kubectl describe pod <pod-name> -n production

# Xem EndpointSlice của Service
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=ledger -o wide

# Xem StatefulSet, PVC và PV
kubectl get statefulset -n production
kubectl get pvc -n production
kubectl get pv

# Xem event trong namespace
kubectl get events -n production --sort-by=.lastTimestamp
```

Các lệnh này không chứng minh được replica nào có dữ liệu mới nhất hoặc leader nào được phép ghi. Cần dùng công cụ của database để kiểm tra term/epoch, quorum, replication state và commit index.

Khi điều tra network path, kiểm tra theo cặp nguồn/đích cụ thể: Pod IP, node IP, port, protocol và zone. Không kết luận toàn cluster mất mạng chỉ từ một phép thử DNS hoặc một request Service.

## 16. Các chỉ số cần theo dõi

| Nhóm | Chỉ số hoặc trạng thái | Ý nghĩa |
|---|---|---|
| Network | Packet loss, RTT, retransmission, connection reset theo cặp zone/node | Phát hiện partition hoặc suy giảm liên lạc |
| Membership | Số voter reachable, quorum status, leader changes | Xác định nhóm có quyền quyết định |
| Replication | Lag, log/commit index, unapplied entries | Mức độ đồng bộ dữ liệu |
| Consistency | Conflict count, stale read, rejected write, divergent checksum | Tác động tới dữ liệu |
| Fencing | Current epoch/token, stale-token rejection | Xác minh writer cũ bị từ chối |
| Kubernetes | Node Ready, Pod readiness, endpoint count, restart, eviction | Trạng thái hạ tầng và workload |
| Recovery | Failover duration, catch-up duration, RPO/RTO | Khả năng phục hồi theo mục tiêu |

Nên cảnh báo khi quorum mất, leader đổi liên tục, replication lag vượt ngưỡng, stale-token write bị từ chối tăng bất thường hoặc hai node cùng báo primary. Cần phân biệt cảnh báo về hạ tầng với cảnh báo về tính đúng đắn của dữ liệu.

## 17. RPO, RTO và quyết định chấp nhận mất dữ liệu

RPO (Recovery Point Objective) là mức mất dữ liệu tối đa tổ chức chấp nhận khi khôi phục. RTO (Recovery Time Objective) là thời gian mục tiêu để khôi phục dịch vụ.

- Replication đồng bộ thường giảm nguy cơ mất transaction đã xác nhận, nhưng có thể làm tăng latency và giảm khả năng ghi khi mất liên kết/quorum.
- Replication bất đồng bộ thường cải thiện latency và khả năng phục vụ, nhưng có thể mất các write chưa kịp truyền khi failover.
- Snapshot/backup hỗ trợ khôi phục dữ liệu, nhưng không thay thế replication hoặc fencing.
- Một ứng dụng có thể chọn read-only trong thời gian partition để giữ consistency mạnh và chấp nhận RTO cao hơn.
- Ứng dụng khác có thể chấp nhận local write và reconciliation để giữ availability, đổi lại phải có RPO/conflict policy rõ ràng.

Không thể chọn một con số RPO/RTO chung cho mọi stateful workload. Chủ sở hữu dữ liệu cần xác định mục tiêu theo nghiệp vụ, sau đó kiểm thử failover và restore trong điều kiện gần với production.

## 18. Tình huống thực hành: database ba replica bị chia thành hai phía

Một database có ba voter: `db-0` ở zone A, `db-1` ở zone B và `db-2` ở zone C. Một sự cố routing khiến zone C không liên lạc được với A và B, nhưng `db-2` vẫn chạy và còn kết nối với một số client.

Hệ thống dùng majority quorum hai:

1. `db-0` và `db-1` vẫn liên lạc nên giữ quorum và có thể duy trì leader/commit theo giao thức.
2. `db-2` ở phía thiểu số không thể commit write authoritative.
3. Client kết nối tới `db-2` phải được redirect, trả lỗi hoặc dùng read-only theo chính sách; không được để `db-2` tự promote thành writer độc lập.
4. Kubernetes có thể đánh dấu node của `db-2` là NotReady nếu node mất kết nối API server. Tuy nhiên, trạng thái này không chứng minh process database đã dừng.
5. Nếu control plane tạo Pod thay thế, phải bảo đảm storage/consensus protocol đã fence hoặc loại bỏ writer cũ trước khi replica mới được phép hoạt động với cùng identity.
6. Khi mạng phục hồi, `db-2` phải bắt kịp log từ leader hợp lệ. Nếu local state đã diverge, thực hiện recovery theo hướng dẫn database, có thể phải rebuild replica.
7. Chỉ mở lại traffic ghi sau khi membership, quorum, replication và fencing được xác nhận.

Điểm cần quan sát là số voter và quyền commit, không phải chỉ số `READY 2/3` của StatefulSet. Pod Ready là tín hiệu về probe; nó không chứng minh replica có quyền ghi hoặc đã đồng bộ.

## 19. Nguyên tắc thiết kế và vận hành

- Xác định invariant dữ liệu và mức consistency cho từng thao tác trước khi chọn replication model.
- Phân biệt process chết, node mất kết nối và network partition; timeout không chứng minh tiến trình đã dừng.
- Dùng consensus/quorum phù hợp cho metadata và thao tác cần một lịch sử authoritative.
- Không cho minority partition tự nhận quyền ghi nếu ứng dụng yêu cầu linearizability.
- Kết hợp leader election với fencing token được data store enforce.
- Phân bố voter theo zone/rack và tính capacity sau khi mất một failure domain.
- Dùng StatefulSet/PVC cho identity và storage lifecycle, nhưng không xem chúng là giao thức database HA.
- Thiết kế readiness để điều khiển traffic; không dùng readiness/liveness làm cơ chế khóa writer.
- Không force-delete Pod hoặc attach volume ở node mới trước khi xác minh process cũ đã được fence.
- Có runbook cho partition, failover, rejoin, replica rebuild và data reconciliation.
- Kiểm thử partition có kiểm soát, đo RPO/RTO, quorum recovery và side effect trùng.
- Quan sát network, membership, replication, fencing và invariant nghiệp vụ cùng lúc.

## 20. Tự kiểm tra

1. Phân biệt process crash với network partition. Vì sao timeout không chứng minh leader đã chết?
2. Vì sao một Pod bị đánh dấu NotReady vẫn có thể tiếp tục thực thi trên node bị cô lập?
3. CAP mô tả trade-off nào khi partition xảy ra? Consistency trong CAP gần với khái niệm nào?
4. Với ba voter dùng majority quorum, cần bao nhiêu phiếu để commit và có thể mất bao nhiêu voter?
5. Vì sao phân bố ba voter một node mỗi zone có thể chịu mất một zone tốt hơn đặt hai voter trong cùng một zone?
6. Vì sao StatefulSet và PVC không tự ngăn split-brain?
7. ReadWriteOnce khác ReadWriteOncePod như thế nào và vì sao cả hai không thay thế fencing?
8. Readiness probe và PodDisruptionBudget có ngăn process cũ ghi dữ liệu không?
9. Lease leader election có thể thất bại trong tình huống partition nào nếu không có fencing?
10. Fencing token phải được kiểm tra ở đâu để bảo vệ dữ liệu?
11. Khi một phía không có quorum, ứng dụng có thể chọn những chế độ phục vụ nào?
12. Vì sao không nên force-delete Pod và tạo writer mới ngay khi node bị NotReady?
13. Replication đồng bộ và bất đồng bộ có ảnh hưởng gì tới latency, availability và RPO?
14. Khi mạng phục hồi, cần xác minh những gì trước khi mở lại traffic ghi?

**Gợi ý trả lời:**

1. Process crash là tiến trình đã kết thúc; network partition là đường liên lạc bị mất trong khi tiến trình có thể vẫn chạy. Timeout chỉ chứng minh caller chưa nhận phản hồi trong thời hạn, không chứng minh process chết.
2. Node có thể mất đường tới API server nhưng container và process vẫn hoạt động; control plane không quan sát được trạng thái thực trên node ngay lập tức.
3. Khi partition, hệ thống phải cân nhắc consistency mạnh với availability trên mọi phía. Consistency trong CAP thường được diễn giải gần với linearizability.
4. Majority của ba voter là hai phiếu; có thể mất một voter mà vẫn giữ quorum.
5. Mất một zone chỉ làm mất một voter, hai voter còn lại vẫn đạt majority. Nếu hai voter cùng zone, mất zone đó làm mất majority.
6. StatefulSet giữ ordinal và PVC giữ volume; chúng không xác định leader, không thực hiện consensus và không chứng minh process cũ đã dừng.
7. RWO giới hạn mount read-write theo một node; RWOP giới hạn một Pod theo hỗ trợ của CSI/Kubernetes. Cả hai không bảo đảm node/process cũ bị fence trong mọi tình huống partition.
8. Không. Readiness điều khiển traffic mới qua endpoint; PDB giới hạn một số voluntary eviction. Chúng không thu hồi quyền ghi của process đang chạy.
9. Leader cũ bị cô lập khỏi API server có thể không biết Lease đã hết hạn và vẫn gửi write tới storage nếu storage không kiểm tra ownership mới.
10. Data store hoặc lớp ghi có thẩm quyền phải kiểm tra token nguyên tử trước/trong mỗi thao tác ghi và từ chối token cũ.
11. Có thể read-only, reject/timeout thao tác quan trọng, degraded mode hoặc local write kèm reconciliation nếu nghiệp vụ cho phép xung đột.
12. Xóa Pod object không chứng minh process cũ đã dừng. Writer mới có thể chạy đồng thời và gây split-brain hoặc ghi đè dữ liệu.
13. Replication đồng bộ thường giảm nguy cơ mất write đã xác nhận nhưng tăng latency và có thể từ chối ghi khi mất quorum; replication bất đồng bộ giảm latency nhưng có thể mất write chưa truyền khi failover.
14. Xác minh network ổn định, membership/quorum, leader/term, fencing epoch, replication catch-up, conflict/checksum và invariant nghiệp vụ trước khi mở lại traffic ghi.
