# Quản lý thứ tự nâng cấp khi dịch vụ có vai trò leader hoặc quorum

> **Chương: Máy ảo và máy chủ.** Trong module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này tập trung vào dịch vụ stateful chạy trên VM/máy chủ có leader, follower và quorum: xác định thứ tự nâng cấp, chuyển quyền leader có kiểm soát, duy trì đa số thành viên và tránh split-brain hoặc mất dữ liệu.

## 1. Vì sao thứ tự nâng cấp quan trọng?

Với ứng dụng stateless, có thể thay nhiều instance nếu load balancer còn đủ backend khỏe. Với một cụm database, consensus service hoặc hệ thống lưu trữ phân tán, mỗi node có thể giữ một phần dữ liệu, tham gia bầu leader hoặc bỏ phiếu để xác nhận commit. Dừng nhầm node hoặc nâng cấp đồng thời quá nhiều thành viên có thể làm cụm mất quorum.

Ví dụ một cụm có ba voter:

- Một node đang giữ vai trò leader.
- Hai node còn lại là follower và giữ bản sao dữ liệu.
- Cụm cần ít nhất hai voter hoạt động để duy trì đa số.

Nếu dừng một follower để nâng cấp, hai voter còn lại vẫn có quorum. Nếu trong lúc đó dừng tiếp leader hoặc follower còn lại, cụm chỉ còn một voter và không thể tiếp tục các thao tác cần quorum. Một thao tác “restart nhanh” trên từng máy vì vậy có thể biến thành outage toàn cụm nếu không kiểm soát thứ tự và thời điểm.

Mục tiêu của nâng cấp theo thứ tự là:

- Duy trì quorum trong suốt quá trình.
- Chỉ có số thành viên không sẵn sàng nằm trong giới hạn chịu lỗi.
- Giữ ít nhất một leader hợp lệ và có khả năng commit khi cụm yêu cầu.
- Đảm bảo node quay lại đã bắt kịp dữ liệu trước khi dừng node tiếp theo.
- Không để hai leader cùng ghi vào một miền dữ liệu.
- Giữ tương thích phiên bản trong thời gian cụm chạy hỗn hợp.
- Có đường phục hồi được kiểm chứng nếu nâng cấp thất bại.

## 2. Phân biệt leader, follower, voter và quorum

Các hệ thống có cách gọi khác nhau, nhưng thường có những vai trò sau:

| Thành phần | Vai trò | Ý nghĩa khi nâng cấp |
| --- | --- | --- |
| Leader/Primary | Điều phối ghi, replication hoặc quyết định trạng thái | Cần chuyển quyền có kiểm soát trước khi bảo trì node đang giữ vai trò này |
| Follower/Replica | Nhận bản sao log/dữ liệu từ leader và có thể phục vụ đọc | Thường được nâng cấp trước leader hiện tại nếu mixed-version được hỗ trợ |
| Voter | Thành viên có phiếu trong thuật toán consensus | Phải duy trì đủ phiếu để đạt đa số |
| Non-voting replica | Giữ bản sao nhưng không tham gia quorum | Có thể nâng cấp độc lập hơn, nhưng vẫn cần kiểm tra replication/capacity |
| Witness | Thành viên bỏ phiếu hoặc cung cấp phiếu theo thiết kế của sản phẩm | Chỉ tính vào quorum nếu giao thức cấu hình nó là voter; witness có thể không giữ bản sao dữ liệu đầy đủ |
| Observer/learner | Theo dõi hoặc đồng bộ nhưng chưa bỏ phiếu | Không được tính vào số voter cần thiết trừ khi được promote theo quy trình chính thức |

Leader thường cũng là một voter, nhưng không phải mọi hệ thống đều dùng cùng mô hình. Không suy luận quorum chỉ từ số máy đang chạy hoặc số replica hiển thị trong dashboard. Phải xác định membership và voting configuration thực tế của sản phẩm.

### 2.1. Quorum là gì?

Trong một cụm consensus dùng đa số đơn giản, nếu có \(N\) voter thì số phiếu tối thiểu để đạt quorum là:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Số voter có thể mất mà vẫn còn đa số:

\[
F = N - Q = \left\lfloor \frac{N-1}{2} \right\rfloor
\]

Ví dụ:

| Voter đang cấu hình | Quorum cần | Voter có thể unavailable | Nhận xét |
| ---: | ---: | ---: | --- |
| 2 | 2 | 0 | Mất một voter là mất quorum |
| 3 | 2 | 1 | Chịu được một voter lỗi |
| 4 | 3 | 1 | Thêm một voter so với cụm 3 nhưng không tăng số lỗi chịu được |
| 5 | 3 | 2 | Chịu được hai voter lỗi |
| 6 | 4 | 2 | Chịu được hai voter lỗi |

Quorum chỉ là điều kiện về số phiếu trong cấu hình membership; nó không tự đảm bảo node còn lại đủ CPU, disk, network hoặc bản sao dữ liệu để phục vụ tải. Một cụm còn quorum nhưng quá tải vẫn có thể không đáp ứng SLA.

### 2.2. Không phải replica nào cũng là voter

Một database có thể có một primary và nhiều asynchronous replica. Một hệ thống Raft có voter, learner và member. Một cụm có witness có thể đạt quorum với số data-bearing node ít hơn. Cần dùng đúng thuật ngữ và công cụ của sản phẩm để xác định:

- Ai có quyền bỏ phiếu?
- Ai đang giữ leader?
- Replica nào đã bắt kịp log?
- Node nào có thể được promote?
- Có joint-consensus hoặc reconfiguration đang diễn ra không?

Không tự cộng tất cả VM đang chạy vào số quorum member.

## 3. Quy tắc nền tảng khi nâng cấp cụm có quorum

1. Xác minh cluster khỏe và quorum ổn định trước khi bắt đầu.
2. Kiểm tra version-skew policy của sản phẩm.
3. Chỉ bảo trì một voter tại một thời điểm, trừ khi tài liệu sản phẩm và thiết kế fault domain chứng minh một cách khác an toàn.
4. Chờ node quay lại membership, đồng bộ dữ liệu và đạt trạng thái healthy trước khi chuyển sang node tiếp theo.
5. Không nâng cấp leader đang phục vụ trước khi thực hiện graceful leadership transfer hoặc quy trình failover được hỗ trợ.
6. Không ép một node cũ hoặc node đã mất liên lạc trở thành leader bằng thao tác thủ công tùy tiện.
7. Không xóa member, thay voting configuration hoặc bootstrap cluster mới nếu chưa có quy trình cụ thể.
8. Giữ khả năng rollback phần mềm trong thời gian schema/on-disk format vẫn tương thích.

Đây là nguyên tắc vận hành chung, không phải thứ tự bắt buộc cho mọi sản phẩm. Một số sản phẩm yêu cầu nâng cấp leader trước, nâng cấp control plane theo thứ tự riêng hoặc có quy trình rolling upgrade đặc thù. Hướng dẫn của nhà cung cấp cho đúng phiên bản và topology luôn là điều kiện bắt buộc.

## 4. Lập bản đồ cụm trước khi chọn thứ tự

Trước maintenance, lập inventory cho từng node:

| Trường | Nội dung cần biết |
| --- | --- |
| Node identity | Hostname, VM ID, IP, rack/zone/region |
| Cluster role | Leader, follower, voter, learner, witness, observer |
| Software version | OS, runtime, cluster software, database engine |
| Data state | Log index/term, replication position, lag, snapshot state |
| Capacity | CPU, memory, disk, IOPS, network, connection pool |
| Dependencies | Storage, DNS, load balancer, KMS, broker, monitoring |
| Maintenance method | Live migration, drain, service stop, reboot, package upgrade |
| Recovery | Snapshot/backup, rejoin procedure, rebuild procedure, fencing |

Sơ đồ topology cần thể hiện cả failure domain. Ba voter cùng nằm trên một host hoặc cùng một rack có thể mất đồng thời dù về logic chúng là ba node riêng. Phân bố theo host/rack/zone và kiểm tra anti-affinity giúp quorum có ý nghĩa khi xảy ra sự cố hạ tầng.

### 4.1. Xác định leader và membership tại thời điểm thực hiện

Leader có thể thay đổi ngay trước maintenance do election hoặc failover. Không dùng một sơ đồ cũ để quyết định node nào cần nâng cấp. Ghi nhận:

- Leader hiện tại và term/epoch/lease nếu sản phẩm cung cấp.
- Danh sách voter đang tham gia.
- Quorum requirement hiện tại.
- Node đang lag, degraded hoặc đang recovery.
- Thành viên đang join/leave hoặc reconfiguration.

Nếu cụm đang degraded, có member mất kết nối hoặc replication lag bất thường, hoãn nâng cấp thường an toàn hơn việc tiếp tục theo lịch.

## 5. Kiểm tra version compatibility trước khi rolling upgrade

Trong quá trình nâng cấp tuần tự, cụm có thể chạy đồng thời phiên bản cũ và mới. Điều này chỉ an toàn nếu sản phẩm hỗ trợ version skew đó.

Kiểm tra:

- Phiên bản cũ có thể giao tiếp với phiên bản mới không?
- Giao thức replication/consensus có tương thích hai chiều không?
- Node mới có thể đọc log hoặc snapshot do node cũ tạo không?
- Node cũ có thể đọc format dữ liệu do node mới ghi không?
- Có yêu cầu nâng cấp tối đa một minor version mỗi lần không?
- Có phiên bản trung gian bắt buộc không?
- Có feature flag hoặc protocol feature phải bật sau khi mọi node được nâng cấp không?
- Có migration on-disk/schema không thể downgrade không?

### 5.1. Ma trận tương thích minh họa

| Thành phần | Cũ đọc dữ liệu mới | Mới đọc dữ liệu cũ | Cũ và mới giao tiếp trong cluster |
| --- | --- | --- | --- |
| Binary/protocol | Phải xác minh | Phải xác minh | Phải xác minh theo version-skew policy |
| Database schema | Cần kiểm tra field/type/enum | Cần kiểm tra backward compatibility | Có thể cùng ghi trong migration window |
| Replication log | Kiểm tra record format và feature marker | Kiểm tra log cũ | Kiểm tra protocol và capability negotiation |
| Snapshot/backup | Kiểm tra restore bằng binary cũ | Kiểm tra restore bằng binary mới | Không giả định snapshot format tương thích |
| Client/API | Client cũ có hiểu response mới không? | Client mới có dùng API cũ được không? | Kiểm tra mixed-client support |

Nếu version mới tự động nâng cấp format lưu trữ theo cách binary cũ không đọc được, giữ image cũ không đồng nghĩa có thể rollback. Cần trì hoãn bước irreversible cho tới khi rollback window kết thúc hoặc có kế hoạch restore/forward-fix.

## 6. Chuẩn bị trước maintenance

### 6.1. Điều kiện đầu vào

- [ ] Cluster healthy và quorum có đủ số voter hoạt động.
- [ ] Leader ổn định, không có election loop.
- [ ] Replication lag nằm trong ngưỡng cho phép.
- [ ] Không có node đang rebuild, rebalance hoặc recovery.
- [ ] Disk còn đủ chỗ cho log, snapshot, package và rollback.
- [ ] Capacity còn đủ khi một node vắng mặt.
- [ ] Không có incident hoặc thay đổi lớn trùng lịch.
- [ ] Version-skew và upgrade path đã được xác nhận.
- [ ] Backup/PITR đã hoàn tất và restore test có bằng chứng.
- [ ] Có người vận hành, người phê duyệt và kênh liên lạc.

### 6.2. Backup và recovery point

Với stateful service, backup cần nhất quán theo cơ chế của sản phẩm:

- Database: backup vật lý/logical và point-in-time recovery nếu hỗ trợ.
- Consensus store: snapshot theo công cụ được hỗ trợ và bảo vệ membership metadata.
- File/object data: snapshot/versioning và checksum.
- VM: snapshot disk nhất quán với application nếu sản phẩm yêu cầu quiesce hoặc flush.

Snapshot VM đơn thuần không luôn tương đương backup application-consistent. Một snapshot của từng node trong cụm ở các thời điểm khác nhau có thể tạo ra trạng thái không thể khởi động nếu restore đồng loạt. Không restore một member snapshot vào cụm đang hoạt động nếu tài liệu sản phẩm không hướng dẫn.

### 6.3. Kế hoạch bảo trì

Release plan cần ghi:

- Node order và lý do chọn thứ tự.
- Leader transfer target.
- Người theo dõi quorum/replication.
- Thời gian timeout cho stop/start/rejoin/catch-up.
- Điều kiện dừng giữa các node.
- Hành động nếu leader không thể chuyển.
- Rollback package và giới hạn downgrade.
- Điều kiện tiếp tục hoặc hủy maintenance.

## 7. Thứ tự phổ biến: nâng cấp follower trước, leader sau

Khi sản phẩm hỗ trợ mixed-version và follower có thể nâng cấp trước, một mẫu rolling upgrade phổ biến là:

1. Nâng cấp một follower.
2. Chờ follower rejoin, bắt kịp replication và healthy.
3. Nâng cấp follower tiếp theo theo cùng quy trình.
4. Chọn một follower đã nâng cấp, đồng bộ đầy đủ làm target leadership transfer.
5. Chuyển leader một cách graceful sang target đó.
6. Xác minh term/leader mới, quorum và read/write path.
7. Nâng cấp node trước đây là leader (hiện đã thành follower).
8. Hoàn tất các thành viên còn lại theo quy tắc của sản phẩm.
9. Kiểm tra toàn cụm và chỉ bật protocol/schema feature mới ở thời điểm được hỗ trợ.

Mẫu này tránh restart trực tiếp leader đang xử lý ghi. Tuy nhiên, một số sản phẩm yêu cầu thứ tự khác; không áp dụng máy móc nếu upgrade guide chỉ định leader hoặc control-plane node trước.

### 7.1. Sơ đồ thứ tự

~~~text
Initial:
  Node A = LEADER (old)
  Node B = FOLLOWER (old)
  Node C = FOLLOWER (old)

Step 1: Upgrade B
  A = LEADER (old)
  B = FOLLOWER (new, caught up)
  C = FOLLOWER (old)

Step 2: Upgrade C
  A = LEADER (old)
  B = FOLLOWER (new, caught up)
  C = FOLLOWER (new, caught up)

Step 3: Graceful transfer to B
  A = FOLLOWER (old)
  B = LEADER (new)
  C = FOLLOWER (new)

Step 4: Upgrade A
  A = FOLLOWER (new, caught up)
  B = LEADER (new)
  C = FOLLOWER (new)

Final:
  All members upgraded; quorum and business checks pass.
~~~

Với cụm ba voter, khi một node đang offline, hai voter còn lại vừa đủ quorum. Trong khoảng này cụm không chịu thêm được lỗi voter nào. Vì vậy phải chờ node quay lại và bắt kịp trước khi nâng cấp node kế tiếp.

## 8. Nâng cấp một follower theo từng bước

### Bước 1 — Chọn follower phù hợp

Chọn node:

- Đang healthy và replication lag thấp.
- Không phải leader.
- Không đang chạy backup, rebalance hoặc tác vụ bảo trì khác.
- Có thể rời cluster tạm thời mà vẫn duy trì quorum.
- Có đủ capacity và đường mạng để rejoin.

Không chọn follower duy nhất có bản sao đầy đủ/đã đồng bộ nếu các node khác chưa có dữ liệu tương đương.

### Bước 2 — Drain hoặc đưa vào maintenance mode

Hành động tùy loại workload:

- Ngừng nhận kết nối đọc mới qua load balancer nếu node phục vụ read traffic.
- Chờ request đang chạy hoàn tất hoặc timeout theo policy.
- Pause consumer/job nếu node đang xử lý queue.
- Bật maintenance mode theo cơ chế của database/cluster manager.
- Xác nhận node không còn là target của scheduler hoặc health-based routing.

Drain traffic ứng dụng không thay thế việc giữ quorum. Node vẫn có thể cần tham gia voting cho tới lúc dừng; kiểm tra trạng thái membership trước khi stop process.

### Bước 3 — Dừng và nâng cấp node

Thực hiện theo upgrade guide của sản phẩm:

- Dừng service theo thứ tự dependency được tài liệu hóa.
- Nâng package/runtime/OS hoặc cluster software trong phạm vi đã duyệt.
- Giữ nguyên data directory và permission nếu quy trình yêu cầu.
- Không xóa WAL, Raft log, transaction log hoặc member metadata để “làm sạch”.
- Kiểm tra cấu hình, certificate, file owner và disk mount.

Với VM, nếu cần reboot host hoặc guest, xác nhận node khác còn đủ quorum và capacity trước khi khởi động lại.

### Bước 4 — Rejoin và catch up

Sau khi start:

- Node phải xuất hiện đúng identity/member ID.
- Node phải được nhận là follower/replica hoặc learner đúng trạng thái.
- Replication lag/commit index phải bắt kịp trong ngưỡng.
- Không có lỗi format, permission, disk, certificate hoặc network.
- Readiness và health check đạt liên tục trong thời gian quan sát.

Không bắt đầu node tiếp theo chỉ vì service process đã chạy. Một follower đang replay log hoặc snapshot có thể chưa đủ điều kiện chịu tải hay bỏ phiếu.

### Bước 5 — Đưa node trở lại phục vụ

Khi đã bắt kịp:

- Cho phép node nhận read traffic nếu vai trò hỗ trợ.
- Resume consumer/scheduler theo ownership policy.
- Xác nhận request, replication và error rate ổn định.
- Ghi version thực tế và thời điểm hoàn tất.

Chỉ sau đó mới tiến hành node tiếp theo.

## 9. Chuyển leader có kiểm soát

Leader transfer (graceful switchover) chủ động chuyển vai trò leader sang một member phù hợp. Nó khác với việc tắt đột ngột leader và chờ election.

### 9.1. Điều kiện chọn target

Target nên:

- Là voter/member hợp lệ theo giao thức.
- Đã đồng bộ tới log/commit position cần thiết.
- Có phiên bản tương thích và được phép trở thành leader.
- Có capacity, disk và network tốt.
- Không nằm trong maintenance window kế tiếp.
- Không có lỗi replication hoặc health.

Một follower lag nhiều không nên được promote chỉ vì nó vừa nâng cấp xong.

### 9.2. Trình tự transfer

1. Kiểm tra quorum và trạng thái target.
2. Đảm bảo target đã bắt kịp dữ liệu theo yêu cầu.
3. Dùng cơ chế switchover/election chính thức của sản phẩm.
4. Chờ leader mới được bầu và term/epoch/lease thay đổi hợp lệ.
5. Xác minh node cũ đã hạ vai trò và không còn quyền ghi.
6. Kiểm tra client endpoint, connection pool và write transaction.
7. Theo dõi election stability trước khi bảo trì node cũ.

Không tự sửa metadata để ép target thành leader nếu giao thức chưa xác nhận transfer. Leader mới phải được quorum công nhận.

### 9.3. Fencing và split-brain

Trong network partition, node cũ có thể nghĩ mình vẫn là leader trong khi phần còn lại đã bầu leader mới. Nếu cả hai cùng nhận ghi, có nguy cơ split-brain.

Fencing là cơ chế ngăn node cũ tiếp tục ghi sau khi mất quyền sở hữu:

- Lease/term/epoch được kiểm tra trước thao tác ghi.
- Storage reservation hoặc fencing token nếu sản phẩm hỗ trợ.
- Power fencing/STONITH trong cluster manager phù hợp.
- Thu hồi network/storage access của node cũ khi cần.
- Đảm bảo client chỉ ghi vào endpoint/leader hợp lệ.

Không chỉ dựa vào việc “đã đổi DNS” hoặc “đã stop service” nếu node cũ có thể khởi động lại hoặc còn đường ghi tới storage. Khi chưa chứng minh được node cũ đã bị fence, không đưa node mới vào trạng thái ghi có thể gây xung đột.

## 10. Nâng cấp node trước đây là leader

Sau khi leader transfer thành công, node cũ đã trở thành follower. Lúc này:

1. Xác nhận leader mới ổn định và quorum đầy đủ.
2. Drain read/client traffic nếu node cũ còn nhận.
3. Kiểm tra replication lag của node cũ.
4. Dừng và nâng cấp node theo upgrade guide.
5. Khởi động lại với membership/identity hiện có.
6. Chờ node rejoin và catch up.
7. Xác nhận node không tự trở thành leader trái với kế hoạch hoặc gây election loop.

Nếu node cũ khởi động với data directory stale hoặc member ID không khớp, không tự xóa dữ liệu rồi add lại. Xác định quy trình rejoin/rebuild chính thức trước khi thay đổi state.

## 11. Nâng cấp witness, learner và non-voting replica

Các vai trò không bỏ phiếu có thể không ảnh hưởng trực tiếp đến quorum khi dừng, nhưng vẫn có thể quan trọng cho recovery, read capacity hoặc replication.

- **Learner:** nâng cấp theo quy trình cho phép learner theo kịp và promote; không promote khi lag.
- **Witness:** xác minh có thuộc voting configuration và ảnh hưởng quorum thế nào trước khi dừng.
- **Non-voting replica:** kiểm tra có đang phục vụ read traffic, backup hoặc failover target không.
- **Observer:** có thể dùng để xác minh version/protocol, nhưng không coi nó là voter thay thế nếu chưa được promote chính thức.

Không nâng cấp tất cả non-voting replica cùng lúc nếu chúng là bản sao phục hồi duy nhất hoặc cần để duy trì read capacity.

## 12. Nâng cấp OS hoặc hypervisor trên VM/server cluster

Nâng cấp OS/kernel/hypervisor có thể làm node reboot hoặc mất network/storage trong một khoảng thời gian. Với cluster có leader/quorum, xử lý role trước khi bảo trì host:

1. Xác định VM/service trên host và vai trò của chúng.
2. Nếu node đang là leader, transfer leadership trước.
3. Kiểm tra voter khác đủ quorum và capacity.
4. Drain workload/traffic theo cơ chế của ứng dụng.
5. Live-migrate VM nếu nền tảng hỗ trợ và ứng dụng cho phép.
6. Patch/reboot host theo từng host, không reboot đồng thời nhiều failure domain.
7. Xác minh VM, network, storage path và service membership sau khi host trở lại.
8. Chờ replication catch-up và health ổn định.
9. Chuyển sang host tiếp theo.

Live migration có thể giảm thời gian dừng VM nhưng không thay thế kiểm tra quorum. Một VM vẫn có thể bị mất network, storage path hoặc clock synchronization trong lúc chuyển host. Với stateful database, cần theo dõi replication và fencing như khi reboot bình thường.

### 12.1. Không bảo trì theo thứ tự rack một cách máy móc

Nếu hai voter nằm trên cùng rack/zone, reboot rack đó có thể làm mất quorum dù mỗi host riêng lẻ có thể nâng cấp. Lập lịch theo failure domain và membership, không chỉ theo danh sách hostname.

## 13. Thứ tự nâng cấp phụ thuộc loại dịch vụ

| Loại dịch vụ | Thành phần cần quan tâm | Thứ tự thường gặp khi sản phẩm hỗ trợ |
| --- | --- | --- |
| Raft/consensus store | Voter, learner, leader, log/term | Một follower/voter mỗi lần; chờ catch-up; transfer leader; nâng cấp node leader cũ |
| Primary/replica database | Primary, synchronous/asynchronous replica, replication lag | Replica trước; switchover primary; nâng cấp primary cũ; kiểm tra replication mode |
| Message broker cluster | Controller/broker, partition leader, replica ISR/quorum | Theo rolling-upgrade guide; đảm bảo replica đủ và partition quorum trước mỗi broker |
| Distributed storage | Metadata leader, monitor/voter, data node | Metadata/quorum member theo hướng dẫn; data node theo rebalance/capacity |
| Hypervisor/VM host cluster | Host, VM placement, HA manager | Drain/migrate một host; patch/reboot; xác minh workload; tiếp tục host khác |
| Active-passive service | Active node, standby, shared storage | Kiểm tra standby; switchover; nâng cấp node passive; failback theo kế hoạch |

Đây là các mẫu để lập kế hoạch, không phải lệnh nâng cấp chung. Tên role, quorum và thứ tự bắt buộc thay đổi theo sản phẩm, phiên bản và topology.

## 14. Những việc không nên làm trong rolling upgrade có quorum

- Không dừng hai voter cùng lúc trong cụm ba voter.
- Không dừng leader và follower khác trong cùng khoảng mà không tính quorum.
- Không nâng cấp tiếp khi node vừa trở lại nhưng còn replication lag.
- Không force election liên tục để “thử cho chạy”.
- Không bootstrap một cluster mới từ node cũ trong khi cluster cũ vẫn có thể hoạt động.
- Không xóa log/snapshot/member metadata để sửa lỗi join nếu chưa hiểu nguyên nhân.
- Không thay đổi voting membership đồng thời với nâng cấp binary nếu chưa có kế hoạch riêng.
- Không cho hai node cùng dùng một identity/member ID.
- Không bỏ qua fencing khi node cũ có thể vẫn ghi.
- Không downgrade binary sau khi on-disk format hoặc protocol đã vượt giới hạn tương thích.

## 15. Quan sát trong suốt quá trình

Dashboard và alert cần thể hiện ít nhất:

| Chỉ báo | Cần theo dõi | Dấu hiệu phải dừng |
| --- | --- | --- |
| Voter availability | Số voter healthy so với quorum cần | Voter healthy chạm ngưỡng quorum hoặc thấp hơn |
| Leader stability | Leader ID, term/epoch, election count | Leader thay đổi liên tục hoặc không có leader hợp lệ |
| Replication | Lag, log index, commit index, replay rate | Lag tăng hoặc node không bắt kịp |
| Write availability | Commit success, rejected write, transaction latency | Write fail hoặc commit timeout tăng mạnh |
| Network | RTT, packet loss, partition, DNS | Node mất liên lạc hoặc heartbeat không ổn định |
| Storage | Disk free, IOPS, fsync latency, queue depth | Disk gần đầy hoặc write latency tăng |
| Host | CPU, memory, steal, kernel error | Host quá tải hoặc reboot loop |
| Client | Connection reset, retry, p95/p99 | Retry storm hoặc client ghi sai endpoint |
| Data integrity | Checksum, transaction consistency, invariant | Có mismatch hoặc record không hợp lệ |

Tách metric theo node, role, version và failure domain. Một dashboard tổng “cluster healthy” có thể che một follower đang lag hoặc một voter sắp mất khả năng bỏ phiếu.

### 15.1. Gate trước khi nâng cấp node tiếp theo

Chỉ tiếp tục khi tất cả điều kiện cần đều đạt:

- Quorum đủ và không có reconfiguration chưa hoàn tất.
- Leader ổn định.
- Node vừa nâng cấp đã rejoin đúng membership.
- Replication/log catch-up hoàn tất theo ngưỡng.
- Request/transaction và data invariant đạt.
- Resource headroom đủ cho lần bảo trì tiếp theo.
- Không có alert nghiêm trọng chưa giải quyết.

Đặt thời gian ổn định tối thiểu phù hợp với workload. Một node vừa xuất hiện trong membership không có nghĩa đã an toàn để tiếp tục.

## 16. Xử lý khi một bước nâng cấp thất bại

### 16.1. Follower không rejoin

- Dừng kế hoạch nâng cấp node tiếp theo.
- Kiểm tra version, config, certificate, network, disk và member identity.
- Xem log/replication position và snapshot state.
- Xác minh quorum hiện tại còn đủ.
- Dùng quy trình rollback/rejoin chính thức cho đúng sản phẩm.
- Nếu cần rebuild replica, lấy dữ liệu từ leader/quorum hợp lệ và xác minh trước khi promote.

Không force-add node với state cũ nếu có thể tạo member duplicate hoặc log conflict.

### 16.2. Leader transfer thất bại

- Giữ nguyên leader hiện tại nếu nó vẫn khỏe.
- Không dừng node leader để ép election.
- Kiểm tra target lag, voting membership, version compatibility và network.
- Chọn target khác chỉ khi đủ điều kiện và được giao thức hỗ trợ.
- Nếu không thể transfer an toàn, dừng nâng cấp leader và xin cửa sổ bảo trì/upgrade path khác.

### 16.3. Quorum bị mất

- Dừng mọi thao tác nâng cấp và restart.
- Không khởi động đồng loạt tất cả node bằng cấu hình mới.
- Không force bootstrap một cluster mới hoặc xóa member metadata.
- Bảo toàn data directory, log và snapshot.
- Xác định partition, node có state mới nhất và fencing status.
- Thực hiện quy trình disaster recovery/restore do sản phẩm hỗ trợ.

Khôi phục quorum là thao tác stateful có rủi ro cao. Phải xác định nguồn dữ liệu có thẩm quyền và ngăn node cũ tiếp tục ghi trước khi khôi phục membership.

### 16.4. Phát hiện split-brain

- Cô lập hoặc fence node không còn quyền leader.
- Chặn client và writer đi tới endpoint không hợp lệ.
- Xác định term/epoch/lease và log commit của các phía.
- Không tự merge hai lịch sử ghi nếu không có quy trình conflict resolution.
- Đối soát dữ liệu và downstream side effect.
- Chỉ đưa một leader hợp lệ trở lại phục vụ sau khi có quyết định recovery.

## 17. Rollback phần mềm và giới hạn downgrade

Rollback một node về binary cũ có thể không an toàn nếu:

- Node mới đã nâng cấp on-disk format.
- Protocol feature mới đã được bật trong cluster.
- Log/snapshot mới không đọc được bởi binary cũ.
- Schema đã bỏ field hoặc đổi semantics.
- Membership metadata đã thay đổi.

Trước khi nâng cấp, phải xác định downgrade support và thời điểm không thể quay lại. Nếu không thể downgrade, kế hoạch phục hồi cần dùng forward-fix, restore có kiểm soát hoặc rebuild node theo hướng dẫn.

### 17.1. Rollback một node khác với rollback cả cụm

Nếu một follower mới lỗi nhưng quorum còn khỏe, có thể rebuild hoặc đưa node đó về phiên bản hỗ trợ theo quy trình. Không tự động downgrade leader hoặc tất cả node cùng lúc. Nếu một protocol upgrade đã được commit ở cấp cluster, một node cũ có thể không được phép rejoin.

### 17.2. Không phục hồi data directory từ snapshot tùy tiện

Snapshot VM/disk có thể chứa term, log position và membership metadata cũ. Khởi động snapshot cũ như một member đang hoạt động có thể gây xung đột hoặc split-brain. Dùng restore/rejoin flow chính thức; nếu phải restore toàn cụm, cô lập các node cũ và thực hiện theo quy trình disaster recovery.

## 18. Kết hợp với Recreate, Rolling Update, Blue-Green và Canary

Với dịch vụ có quorum, deployment strategy ở lớp ứng dụng không tự giải quyết thứ tự nâng cấp thành viên stateful.

| Chiến lược | Cách dùng với leader/quorum service | Rủi ro chính |
| --- | --- | --- |
| Recreate | Chỉ dùng khi chấp nhận dừng toàn cụm và có quy trình offline recovery/maintenance rõ | Mất quorum và downtime toàn dịch vụ |
| Rolling Update | Nâng cấp một member tại một thời điểm, chờ catch-up trước member tiếp theo | Vượt giới hạn unavailable voter hoặc version skew không hợp lệ |
| Blue-Green | Có thể dựng cluster độc lập, đồng bộ dữ liệu và chuyển client endpoint có kiểm soát | Không để hai cluster cùng ghi một logical dataset; cần fencing và replication/cutover plan |
| Canary | Có thể canary lớp API/client hoặc non-voting replica; chỉ đưa voter version mới vào quorum khi skew được hỗ trợ | Mixed-version consensus/protocol hoặc canary tạo side effect ngoài dự kiến |

### 18.1. Blue-Green không có nghĩa nhân đôi leader trong cùng cluster

Không tạo hai leader độc lập cùng ghi một database hoặc shared storage rồi gọi đó là Blue-Green. Nếu cần hai cluster song song, chúng phải có identity/membership riêng và cơ chế replication/cutover rõ. Tại thời điểm chuyển ghi, phải xác định một phía có quyền writer và fence phía còn lại.

### 18.2. Canary voter cần thận trọng

Canary một API stateless có thể giới hạn traffic theo cohort. Canary một voter trong consensus cluster lại thay đổi thành phần tham gia giao thức. Chỉ thực hiện nếu nhà cung cấp hỗ trợ version skew và quy trình nâng cấp từng voter; không dùng tỷ lệ traffic HTTP làm thước đo an toàn quorum.

## 19. Bài thực hành: nâng cấp cụm ba voter trên VM

### Bối cảnh

Một dịch vụ metadata chạy trên ba VM:

| VM | Vai trò | Phiên bản | Trạng thái |
| --- | --- | --- | --- |
| vm-a | Leader, voter | 4.8 | Healthy |
| vm-b | Follower, voter | 4.8 | Healthy |
| vm-c | Follower, voter | 4.8 | Healthy |

Quorum cần hai phiếu. Nhóm muốn nâng cấp lên 4.9. Tài liệu release xác nhận phiên bản 4.8 và 4.9 có thể cùng tồn tại trong một rolling upgrade; node 4.9 có thể đọc log 4.8; rollback binary chỉ được hỗ trợ trước khi bật protocol feature mới.

### Nhiệm vụ

1. Tính số voter tối thiểu cần hoạt động và số voter có thể dừng cùng lúc.
2. Chọn thứ tự nâng cấp ba VM.
3. Xác định điều kiện trước khi nâng cấp vm-b và vm-c.
4. Chọn target để chuyển leader khỏi vm-a.
5. Xác định lúc nào được nâng cấp vm-a.
6. Nêu các metric và business check cần quan sát.
7. Xác định điều kiện khiến rollback binary không còn an toàn.

### Gợi ý lời giải

Với ba voter, quorum là hai và chỉ một voter có thể unavailable tại một thời điểm. Bắt đầu bằng vm-b: dừng/nâng cấp, chờ rejoin và catch up. Tiếp tục vm-c sau khi vm-b healthy và quorum ổn định. Khi vm-b hoặc vm-c đã nâng cấp, đồng bộ đầy đủ và đủ điều kiện leader, thực hiện graceful transfer từ vm-a sang node đó. Xác minh leader mới và write path trước khi nâng cấp vm-a, lúc này vm-a đã là follower.

Trong mỗi bước, theo dõi voter availability, leader/term, replication lag, commit progress, write success, disk latency, network và data invariant. Không nâng cấp node tiếp theo nếu node trước còn lag hoặc election chưa ổn định. Sau khi cả ba node lên 4.9, xác minh membership, client behavior và backup. Trước khi bật protocol feature mới, giữ nguyên rollback window nếu cần; sau khi feature hoặc on-disk format mới không tương thích được bật, không downgrade binary 4.8 trừ khi release guide xác nhận hỗ trợ.

## 20. Bài thực hành: leader transfer không thành công

### Bối cảnh

Sau khi hai follower được nâng cấp, vm-a vẫn là leader cũ. vm-b đã bắt kịp nhưng vm-c còn lag. Lệnh graceful transfer tới vm-b trả lỗi timeout. Cluster vẫn có quorum và ghi được.

### Nhiệm vụ

1. Có nên stop vm-a để ép vm-b thành leader không?
2. Những điều kiện nào cần kiểm tra trên vm-b?
3. Nên xử lý vm-c đang lag thế nào?
4. Khi nào phải dừng maintenance?

### Gợi ý lời giải

Không stop vm-a chỉ để ép election. Giữ leader hiện tại vì cluster vẫn khỏe và có quorum. Kiểm tra vm-b có đủ commit/log position, đúng voter membership, version tương thích, network ổn định và được phép nhận leadership. Kiểm tra lý do transfer timeout trong log và trạng thái election/term. Xử lý replication lag của vm-c theo runbook, không đồng thời restart nó. Nếu không thể transfer sau khi đã xác minh, hoãn nâng cấp leader và dừng maintenance ở trạng thái ổn định.

## 21. Checklist nâng cấp leader/quorum service

### Trước nâng cấp

- [ ] Đã xác định leader, voter, learner, witness và non-voting replica.
- [ ] Đã tính quorum theo voting configuration thực tế.
- [ ] Đã kiểm tra fault domain, host/rack/zone và capacity.
- [ ] Cluster healthy, leader ổn định, replication lag trong ngưỡng.
- [ ] Đã xác nhận version-skew và upgrade path của sản phẩm.
- [ ] Backup/snapshot/PITR và restore procedure đã được kiểm chứng.
- [ ] Có node order, leader transfer target, timeout và stop condition.
- [ ] Có fencing/recovery plan và owner trực.

### Với mỗi node

- [ ] Node được chọn đúng vai trò và không phải leader cần giữ.
- [ ] Quorum vẫn đủ nếu node unavailable.
- [ ] Traffic/consumer được drain hoặc pause phù hợp.
- [ ] Dừng/nâng cấp theo tài liệu sản phẩm.
- [ ] Node rejoin đúng member identity.
- [ ] Replication/log catch-up hoàn tất.
- [ ] Health, resource và data invariant ổn định.
- [ ] Chỉ sau đó mới bắt đầu node tiếp theo.

### Leader transfer

- [ ] Target là voter hợp lệ và đã bắt kịp dữ liệu.
- [ ] Dùng graceful transfer/election procedure được hỗ trợ.
- [ ] Leader/term/epoch mới được xác minh.
- [ ] Node cũ đã mất quyền ghi và được fence nếu cần.
- [ ] Client endpoint và write transaction hoạt động.

### Hoàn tất và recovery

- [ ] Tất cả node có version mong muốn.
- [ ] Quorum, replication và leader stability đạt.
- [ ] Business transaction, backup và restore path được xác minh.
- [ ] Không còn node cũ hoặc job bảo trì chạy ngoài kế hoạch.
- [ ] Downgrade/rollback boundary được ghi nhận.
- [ ] Release record, audit và maintenance report được lưu.

## Ghi nhớ

Với dịch vụ có leader hoặc quorum, thứ tự nâng cấp là một phần của cơ chế bảo vệ dữ liệu. Xác định đúng voter và quorum, nâng cấp từng member theo version-skew policy, chờ node rejoin/catch-up rồi mới tiếp tục. Nếu sản phẩm hỗ trợ follower-first, hãy nâng cấp follower trước, chuyển leadership có kiểm soát sang một follower đã đồng bộ rồi mới nâng cấp node từng là leader.

Không restart nhiều voter cùng lúc, không force election hoặc bootstrap cluster tùy tiện và không để node cũ tiếp tục ghi sau khi mất quyền leader. Theo dõi quorum, term, replication lag, write success, storage và data integrity ở từng bước. Blue-Green/Canary ở lớp ứng dụng không thay thế quy tắc membership của consensus cluster. Chỉ kết thúc maintenance khi toàn cụm healthy, dữ liệu được đối chiếu và giới hạn rollback/downgrade đã rõ.
