# Hiểu vai trò của leader, quorum và cơ chế bầu chọn ở cấp ứng dụng

Trong module `DEVOPS_ORCHESTRATION_FUNDAMENTALS`, workload có trạng thái thường gồm nhiều replica cùng duy trì một tập dữ liệu hoặc phối hợp xử lý một luồng công việc. Để tránh các replica đưa ra quyết định mâu thuẫn, nhiều hệ thống phân tán sử dụng vai trò leader, các follower, cơ chế bầu chọn và quorum. Những cơ chế này giúp các thành viên thống nhất ai có quyền điều phối thao tác ghi, thứ tự thay đổi và thời điểm một thay đổi được xem là đã commit.

Leader không đơn giản là Pod đang chạy khỏe nhất. Đó là thành viên được nhóm chấp nhận có quyền điều phối theo một nhiệm kỳ hoặc epoch. Quorum là số thành viên đủ để nhóm đưa ra quyết định an toàn, thường là đa số trong tập thành viên có quyền biểu quyết. Cơ chế bầu chọn giúp nhóm thay leader khi leader hiện tại không còn liên lạc được; replication và quy tắc commit giúp leader mới tiếp tục từ trạng thái nhất quán. Nếu thiết kế thiếu quorum hoặc fencing, hai phía của một phân vùng mạng có thể cùng tin rằng mình là leader và gây split-brain.

## 1. Vì sao ứng dụng có trạng thái cần leader?

Một ứng dụng stateless có thể xử lý từng request tương đối độc lập. Khi một Pod lỗi, request tiếp theo có thể được gửi tới Pod khác mà không cần khôi phục trạng thái nội bộ của Pod cũ. Với ứng dụng có trạng thái, các replica thường cần phối hợp để cập nhật dữ liệu, cấp số thứ tự, phân công shard hoặc thực hiện một thao tác chỉ được phép có một thành viên điều phối tại một thời điểm.

Ví dụ, một cụm database có ba replica. Nếu cả ba cùng tự nhận quyền ghi và tự quyết định thứ tự giao dịch, hai replica có thể ghi các giá trị khác nhau cho cùng một bản ghi khi mạng bị chia cắt. Hệ thống cần một quy tắc xác định ai được điều phối và những thay đổi nào đã được đa số chấp nhận.

Leader thường đảm nhiệm một hoặc nhiều vai trò:

- Nhận yêu cầu ghi từ client và quyết định thứ tự áp dụng.
- Phân phối log hoặc thay đổi trạng thái tới follower.
- Điều phối tác vụ nền chỉ nên có một bản thực thi, như phân công partition hoặc chạy một công việc định kỳ.
- Công bố trạng thái leader để client hoặc thành viên khác biết nơi gửi yêu cầu.
- Khởi tạo chuyển giao vai trò hoặc phối hợp failover khi thành viên gặp sự cố.

Follower nhận heartbeat, sao chép dữ liệu hoặc theo dõi trạng thái từ leader. Trong một số giao thức, follower có thể phục vụ một số thao tác đọc; trong giao thức khác, đọc phải đi qua leader hoặc cần xác minh thêm để bảo đảm tính nhất quán. Không nên mặc định follower luôn có dữ liệu mới nhất.

## 2. Leader, follower, candidate và nhiệm kỳ

Trong một nhóm có cơ chế bầu chọn kiểu Raft, mỗi thành viên có thể ở một trong các trạng thái:

- **Follower:** theo dõi leader hiện tại, nhận heartbeat và log replication. Đây là trạng thái thông thường của thành viên không giữ quyền leader.
- **Candidate:** bắt đầu một cuộc bầu chọn khi không nhận heartbeat hợp lệ trong khoảng election timeout; tăng term và xin phiếu từ các thành viên khác.
- **Leader:** thành viên nhận đủ phiếu theo quy tắc quorum trong một term và điều phối việc sao chép log, xử lý yêu cầu.

`Term` (nhiệm kỳ) là số thứ tự tăng đơn điệu trong Raft. Nó giúp thành viên nhận biết thông tin từ một nhiệm kỳ cũ. Khi nhận thông điệp có term cao hơn, một thành viên cập nhật term và trở về follower. Trong hệ thống khác, khái niệm tương tự có thể được gọi là epoch, generation hoặc ballot.

```mermaid
stateDiagram-v2
    [*] --> Follower
    Follower --> Candidate: Hết election timeout
    Candidate --> Leader: Nhận đủ phiếu quorum
    Candidate --> Follower: Nhận leader có term mới hơn
    Candidate --> Candidate: Bầu chọn thất bại / timeout
    Leader --> Follower: Nhận term mới hơn
    Leader --> Follower: Mất vai trò theo giao thức
```

Sơ đồ chỉ mô tả các chuyển trạng thái chính. Chi tiết xử lý khi có nhiều candidate, hai candidate nhận số phiếu bằng nhau hoặc membership thay đổi phụ thuộc giao thức đồng thuận và phiên bản triển khai.

## 3. Heartbeat và election timeout

Leader gửi heartbeat định kỳ để các follower biết leader vẫn hoạt động. Heartbeat cũng có thể mang thông tin về term, commit index hoặc metadata cần thiết cho follower. Nếu follower không nhận heartbeat hợp lệ trong khoảng thời gian quy định, nó có thể nghi ngờ leader đã lỗi hoặc bị cô lập và bắt đầu bầu chọn.

Election timeout cần được chọn đủ lớn để tránh bầu chọn liên tục khi mạng có độ trễ hoặc node bị tải cao. Trong Raft, timeout của các thành viên thường được ngẫu nhiên hóa trong một khoảng để giảm khả năng nhiều follower cùng trở thành candidate và xin phiếu đồng thời. Heartbeat interval thường ngắn hơn election timeout để follower không nhầm leader khỏe mạnh là đã mất.

Nếu timeout quá ngắn, một đợt GC pause, CPU throttling hoặc jitter mạng có thể gây nhiều lần đổi leader. Nếu timeout quá dài, failover chậm khi leader thật sự hỏng. Cần đo thời gian phản hồi thực tế, độ trễ liên node, thời gian pause của runtime và yêu cầu phục hồi của ứng dụng trước khi chọn giá trị.

Heartbeat không phải bằng chứng tuyệt đối rằng leader có thể xử lý ghi. Một node có thể gửi heartbeat nhưng ổ đĩa đã quá chậm, không thể commit log hoặc không còn truy cập được dependency cần thiết. Hệ thống cần giám sát cả sức khỏe tiến trình, replication lag, khả năng commit và độ trễ lưu trữ.

## 4. Quorum là gì?

Quorum là số thành viên tối thiểu cần tham gia để nhóm đưa ra một quyết định theo quy tắc của giao thức. Với nhóm có `N` thành viên biểu quyết và dùng majority quorum, số phiếu cần có là:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Số thành viên có thể mất mà nhóm vẫn còn majority quorum là:

\[
F = N - Q = \left\lfloor \frac{N-1}{2} \right\rfloor
\]

| Thành viên biểu quyết | Quorum cần có | Số thành viên có thể mất mà vẫn còn quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 6 | 4 | 2 |
| 7 | 4 | 3 |

Ví dụ, cụm ba thành viên cần ít nhất hai phiếu. Nếu một thành viên dừng, hai thành viên còn lại vẫn có thể bầu leader và commit theo giao thức. Nếu hai thành viên mất liên lạc, thành viên còn lại không đủ quorum nên không thể tự quyết định thay mặt cả nhóm.

Quorum được tính trên tập thành viên có quyền biểu quyết, không đơn giản là số Pod đang ở trạng thái `Running`. Một Pod đang chạy nhưng không thể trao đổi với các thành viên khác, không thể ghi log hoặc đã bị loại khỏi membership có thể không đóng góp phiếu hợp lệ.

## 5. Vì sao nhóm thường dùng số thành viên lẻ?

Nhóm có ba thành viên chịu được một thành viên lỗi. Nhóm bốn thành viên vẫn chỉ chịu được một thành viên lỗi vì cần ba phiếu để tạo đa số. Nhóm năm thành viên chịu được hai thành viên lỗi. Vì vậy, thêm một thành viên để chuyển từ ba lên bốn thường không tăng số lỗi có thể chịu, nhưng vẫn tăng chi phí replication và vận hành.

Số thành viên lẻ thường hiệu quả hơn khi dùng majority quorum, nhưng số lượng cuối cùng cần dựa trên độ trễ, tài nguyên, miền lỗi và yêu cầu availability. Nhóm năm thành viên cần nhiều trao đổi và tài nguyên hơn nhóm ba; nó có thể chịu thêm lỗi thành viên, nhưng không tự động có độ trễ thấp hơn.

Phải phân bố các thành viên qua các miền lỗi độc lập. Ba Pod đặt trên ba node khác nhau nhưng cùng một host vật lý hoặc cùng một vùng mạng có thể cùng mất khi hạ tầng chung gặp sự cố. Ngược lại, đặt replica ở các vùng quá xa có thể làm tăng độ trễ quorum. Thiết kế placement cần cân bằng giữa độc lập lỗi và thời gian truyền thông.

## 6. Bầu chọn leader và ghi nhận thay đổi

Trong giao thức đồng thuận như Raft, bầu leader và commit dữ liệu là hai phần liên quan nhưng có mục đích riêng. Bầu chọn xác định thành viên có quyền điều phối trong một term. Replication và quy tắc commit xác định thay đổi nào được nhóm chấp nhận.

Luồng đơn giản khi leader nhận một yêu cầu ghi:

1. Client gửi yêu cầu tới leader.
2. Leader thêm thay đổi vào log cục bộ.
3. Leader gửi log entry tới follower.
4. Các follower ghi nhận log và phản hồi xác nhận.
5. Khi đạt điều kiện quorum của giao thức, entry được commit.
6. Leader và follower áp dụng entry đã commit vào state machine theo thứ tự.
7. Leader phản hồi client theo ngữ nghĩa xác nhận của ứng dụng.

```mermaid
sequenceDiagram
    participant Client
    participant Leader
    participant F1 as Follower 1
    participant F2 as Follower 2
    Client->>Leader: Yêu cầu ghi
    Leader->>Leader: Thêm entry vào log
    Leader->>F1: AppendEntries
    Leader->>F2: AppendEntries
    F1-->>Leader: Xác nhận log
    F2-->>Leader: Xác nhận log
    Note over Leader: Đạt quorum theo giao thức
    Leader->>Leader: Đánh dấu commit và áp dụng
    Leader-->>Client: Phản hồi thành công
```

Trong nhóm ba thành viên, leader và một follower tạo thành hai phiếu. Nếu follower còn lại không phản hồi, nhóm vẫn có thể commit khi điều kiện của giao thức được thỏa mãn. Tuy nhiên, follower bị chậm có thể có replication lag và cần bắt kịp log sau khi kết nối phục hồi.

Một chi tiết quan trọng: trong Raft, quy tắc commit có điều kiện theo term; leader không chỉ đếm đa số cho mọi log entry cũ một cách tùy ý. Quy tắc này góp phần bảo đảm leader mới có log phù hợp với những thay đổi đã commit. Khi triển khai thực tế, nên dùng thư viện hoặc database đã triển khai giao thức chuẩn thay vì tự viết thuật toán đồng thuận từ các bước mô tả đơn giản.

## 7. Quorum bảo vệ hệ thống khi mạng bị phân vùng

Giả sử nhóm ba thành viên A, B và C bị phân vùng mạng thành hai phía: A và B vẫn liên lạc được, còn C bị cô lập. Phía A-B có hai phiếu nên có thể duy trì quorum. C chỉ có một phiếu, không thể bầu leader mới hoặc commit thay đổi theo majority quorum.

```mermaid
flowchart LR
    subgraph Majority[Phía có quorum]
        A[Member A]
        B[Member B]
        A <--> B
    end
    subgraph Minority[Phía không có quorum]
        C[Member C]
    end
    A -.-|Mạng bị chia cắt| C
    B -.-|Mạng bị chia cắt| C
```

Phía thiểu số có thể vẫn còn tiến trình và dữ liệu cục bộ, nhưng không được tự nhận quyền ghi. Đây là đặc tính quan trọng để tránh hai lịch sử dữ liệu độc lập cùng được xem là hợp lệ. Khi mạng phục hồi, thành viên thiểu số đồng bộ lại theo quy tắc log của giao thức.

Nếu mạng chia thành ba phía riêng biệt, mỗi phía có một thành viên thì không phía nào có quorum. Nhóm sẽ ngừng commit thay đổi mới cho tới khi đủ thành viên liên lạc trở lại. Đây là đánh đổi giữa consistency và availability trong một hệ thống cần đồng thuận: khi không thể hình thành đa số, hệ thống ưu tiên không tạo ra hai lịch sử ghi mâu thuẫn.

## 8. Split-brain và vì sao chỉ dùng heartbeat là chưa đủ

Split-brain xảy ra khi hai thành viên hoặc hai phía của hệ thống cùng hành xử như leader có quyền ghi. Tình huống có thể xảy ra nếu hệ thống chỉ dựa vào timeout cục bộ: node A không nhận heartbeat từ B nên tự nhận leader; B cũng không nhận heartbeat từ A nên cũng tự nhận leader. Nếu không có quorum, term/epoch hoặc cơ chế fencing, cả hai có thể cùng ghi vào tài nguyên dùng chung.

Ví dụ một database primary bị cô lập khỏi các replica nhưng vẫn còn kết nối tới storage và client cũ. Một replica khác được một bộ điều khiển thiếu an toàn thăng cấp thành primary mới. Nếu primary cũ vẫn ghi được, hai primary có thể cập nhật cùng dữ liệu theo hai lịch sử khác nhau.

Để ngăn split-brain, hệ thống cần nhiều lớp bảo vệ:

- **Quorum:** chỉ phía có đủ thành viên biểu quyết mới được phép đưa ra quyết định theo giao thức.
- **Term/epoch tăng đơn điệu:** thành viên nhận biết leader thuộc nhiệm kỳ cũ và từ chối thông điệp stale.
- **Fencing token:** mỗi lần cấp quyền leader tạo một token tăng dần; storage hoặc hệ thống nhận ghi từ chối token cũ.
- **Single-writer enforcement:** tầng dữ liệu xác minh quyền ghi thay vì chỉ tin tuyên bố của tiến trình.
- **Membership được quản lý an toàn:** thêm/bớt thành viên theo quy trình của giao thức, tránh hai nhóm membership cùng tồn tại.

Fencing đặc biệt quan trọng khi leader cũ có thể tiếp tục chạy sau khi mất liên lạc. Hết lease hoặc timeout ở phía client không tự động dừng được tiến trình cũ. Một storage system có thể yêu cầu fencing token mới hơn trước khi chấp nhận thao tác ghi, qua đó ngăn leader cũ tiếp tục ghi bằng token đã hết hiệu lực.

## 9. Lease, term và fencing token khác nhau thế nào?

Ba khái niệm này thường xuất hiện cùng nhau nhưng không thay thế nhau:

| Cơ chế | Vai trò | Giới hạn cần hiểu |
|---|---|---|
| Lease | Quyền giữ vai trò trong một khoảng thời gian; cần gia hạn để tiếp tục | Hết hạn theo quan sát cục bộ không tự dừng được tiến trình cũ; phụ thuộc giả định thời gian và mạng |
| Term/epoch | Phiên bản tăng dần của quyền lãnh đạo hoặc cấu hình | Các thành viên và nơi nhận thao tác phải kiểm tra term để loại thông điệp cũ |
| Fencing token | Token có thứ tự tăng dần được kiểm tra tại tài nguyên cần bảo vệ | Chỉ hiệu quả khi storage hoặc hệ thống đích thực sự từ chối token cũ |

Một hệ thống có thể dùng lease để phát hiện leader đã ngừng gia hạn, term để xác định nhiệm kỳ mới và fencing token để ngăn leader cũ ghi vào storage. Nếu chỉ có lease nhưng không có cơ chế ngăn tiến trình cũ tiếp tục thao tác, split-brain vẫn có thể xảy ra khi mạng bị phân vùng hoặc máy bị pause lâu.

## 10. Đọc từ follower và tính nhất quán

Không phải mọi request đọc đều phải tới leader, nhưng đọc từ follower có thể trả về dữ liệu cũ nếu follower chưa nhận hoặc chưa áp dụng log mới. Ứng dụng cần xác định ngữ nghĩa đọc:

- **Linearizable read:** kết quả phải phản ánh một thứ tự toàn cục hợp lệ và không bỏ qua các ghi đã hoàn tất trước đó theo định nghĩa giao thức. Thường cần phối hợp với leader/quorum hoặc cơ chế xác minh quyền leader.
- **Read-after-write:** client đọc lại dữ liệu vừa ghi phải thấy thay đổi đó. Có thể định tuyến đọc tới leader hoặc dùng token/version để chờ follower bắt kịp.
- **Eventual consistency:** follower có thể trả dữ liệu cũ trong một khoảng thời gian, nhưng các replica sẽ hội tụ nếu không có ghi mới và replication phục hồi.

Việc cho follower phục vụ read có thể tăng throughput, nhưng phải phù hợp yêu cầu nghiệp vụ. Dashboard chấp nhận dữ liệu chậm vài giây có thể đọc follower; kiểm tra số dư hoặc trạng thái giao dịch vừa xác nhận có thể cần ngữ nghĩa mạnh hơn.

## 11. Leader election ở cấp ứng dụng và Kubernetes Lease

Kubernetes có cơ chế Lease object và thư viện leader election, thường dùng để chọn một instance active trong nhóm controller hoặc operator chạy nhiều replica. Các instance cạnh tranh gia hạn Lease trong Kubernetes API; instance giữ Lease thực hiện công việc điều khiển, các instance khác chờ hoặc ở trạng thái standby.

Điều này khác với leader election của một database hoặc hệ thống consensus ở cấp ứng dụng:

- **Kubernetes Lease election** giúp chọn một instance thực hiện tác vụ điều khiển, ví dụ một operator chỉ nên reconcile một số tác vụ singleton tại một thời điểm.
- **Application consensus** điều phối dữ liệu và quyết định của các replica ứng dụng, thường bao gồm membership, log replication, quorum và quy tắc commit.
- **etcd control plane** dùng Raft để lưu trạng thái Kubernetes; kube-controller-manager và kube-scheduler cũng có thể dùng Lease để chọn instance active.

Lease object không tự sao chép dữ liệu database của ứng dụng, không thay thế Raft/Paxos và không bảo đảm một hệ thống nhiều writer trở thành single-writer an toàn nếu ứng dụng không kiểm tra quyền. Một operator có thể dùng Kubernetes Lease để chọn leader điều khiển backup, nhưng database mà operator quản lý vẫn cần cơ chế replication và consistency riêng.

Khi dùng Kubernetes Lease, cần cấu hình thời hạn lease, renew deadline và retry period phù hợp với độ trễ API. Logic của leader cần dừng công việc nếu không gia hạn được quyền. Với tác vụ ghi có rủi ro, vẫn cần fencing hoặc cơ chế idempotency ở hệ thống đích để xử lý trường hợp leader cũ tiếp tục chạy sau một pause hoặc network partition.

## 12. StatefulSet hỗ trợ định danh ổn định, không tự cung cấp đồng thuận

StatefulSet phù hợp với ứng dụng cần tên Pod ổn định, thứ tự triển khai và volume riêng cho từng replica. Kết hợp với headless Service, mỗi Pod có thể được khám phá bằng DNS ổn định theo ordinal. PVC từ `volumeClaimTemplates` giúp mỗi replica có volume riêng qua vòng đời Pod.

Ví dụ một StatefulSet ba replica:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: ledger-peers
spec:
  clusterIP: None
  selector:
    app: ledger
  ports:
    - name: peer
      port: 7000
      targetPort: peer
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger
spec:
  serviceName: ledger-peers
  replicas: 3
  selector:
    matchLabels:
      app: ledger
  template:
    metadata:
      labels:
        app: ledger
    spec:
      containers:
        - name: ledger
          image: ghcr.io/example/ledger:1.0.0
          ports:
            - name: peer
              containerPort: 7000
          volumeMounts:
            - name: data
              mountPath: /var/lib/ledger
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: 20Gi
```

Các Pod có tên như `ledger-0`, `ledger-1`, `ledger-2`; DNS dạng `ledger-0.ledger-peers.<namespace>.svc` có thể được dùng để khám phá peer khi Service và DNS được cấu hình phù hợp. Mỗi Pod có PVC riêng, giúp dữ liệu không bị gắn với writable layer của container.

StatefulSet không tự bầu leader, không tự đồng thuận log và không tự bảo đảm database nhất quán. Những chức năng đó do phần mềm chạy bên trong container hoặc operator chuyên dụng thực hiện. StatefulSet cung cấp identity, volume và quy tắc vòng đời để ứng dụng có nền tảng triển khai phù hợp.

## 13. Quorum khi thành viên khởi động lại hoặc thay đổi membership

Khi một thành viên restart, nó cần tái gia nhập đúng nhóm và đồng bộ trạng thái theo giao thức. Không nên tạo một member mới với identity tùy tiện rồi cho rằng nó có thể thay thế member cũ chỉ vì cùng tên Pod. Nhiều hệ thống lưu member ID, cluster ID, term và log metadata trên volume; việc giữ hoặc xóa PVC có thể ảnh hưởng trực tiếp khả năng phục hồi.

Thêm hoặc loại thành viên khỏi nhóm consensus là thao tác thay đổi membership. Với giao thức hỗ trợ dynamic membership, phải dùng quy trình an toàn của giao thức, có thể gồm joint consensus hoặc các bước chuyển tiếp để tránh hai nhóm quorum không giao nhau. Không thay đổi đồng thời nhiều member tùy tiện vì có thể làm mất quorum.

Với cụm ba thành viên, nếu một thành viên hỏng, nhóm còn lại hai thành viên có thể vẫn hoạt động nhưng không còn dư địa chịu thêm lỗi. Cần khôi phục thành viên thứ ba trước khi thực hiện nâng cấp hoặc bảo trì tiếp theo. Nếu chỉ còn một thành viên, không nên tự tạo nhóm mới từ dữ liệu cũ mà chưa xác định trạng thái commit và quy trình restore được hỗ trợ.

## 14. Thiết kế placement và vận hành trên Kubernetes

Để một nhóm consensus có thể duy trì quorum khi một node hoặc zone gặp lỗi, các replica cần được phân bố qua các miền lỗi phù hợp. Có thể dùng Pod anti-affinity hoặc topology spread constraints để tránh đặt mọi thành viên trên cùng node/zone. Tuy nhiên, placement policy chỉ có tác dụng nếu cluster có đủ node và capacity.

Một số nguyên tắc:

- Đặt số replica khớp membership của ứng dụng; không tăng StatefulSet replicas nếu phần mềm chưa hỗ trợ thêm member.
- Dùng stable network identity và PVC riêng cho từng member khi phần mềm yêu cầu.
- Phân tán member qua node/zone độc lập, cân nhắc độ trễ liên vùng.
- Đặt requests/limits đủ để CPU throttling hoặc memory pressure không gây election liên tục.
- Dùng readiness để chỉ công bố endpoint phục vụ phù hợp; không dùng liveness như phép kiểm tra quorum đơn giản.
- Bảo đảm graceful shutdown và thời gian drain phù hợp trước khi thay Pod.
- Thực hiện nâng cấp theo thứ tự và chính sách disruption mà ứng dụng consensus hỗ trợ.

PDB có thể giới hạn voluntary disruption trong một số thao tác như drain node, nhưng không ngăn lỗi node, OOM kill hoặc mọi kiểu xóa Pod. PDB cũng không thay thế yêu cầu quorum: cụm ba replica có PDB `minAvailable: 2` vẫn có thể mất quorum do phân vùng mạng dù cả ba Pod đều đang chạy.

## 15. Readiness, liveness và leader status

Probe cần phản ánh đúng trạng thái mà Kubernetes cần biết:

- **Liveness:** tiến trình có còn hoạt động theo tiêu chí nội tại hay cần restart không? Không nên để liveness thất bại chỉ vì node tạm thời mất liên lạc với quorum; restart hàng loạt có thể làm tình hình tệ hơn.
- **Readiness:** Pod có thể nhận traffic mà endpoint của nó phục vụ không? Một follower có thể khỏe để nhận peer traffic nhưng không đủ điều kiện nhận request ghi. Readiness là điều kiện ở cấp Pod và thường tác động tới endpoint của các Service chọn Pod đó; nếu cần tách peer traffic khỏi client write, phải thiết kế selector/endpoint hoặc routing ở tầng ứng dụng phù hợp, không giả định một probe duy nhất tự phân loại từng Service.
- **Startup:** ứng dụng đã khởi tạo xong chưa, bao gồm phục hồi log hoặc kiểm tra volume trước khi probe khác bắt đầu?

Một ứng dụng có thể tách Service cho peer communication và client traffic. Headless Service phục vụ khám phá các peer; Service client có thể chọn endpoint leader thông qua nhãn được cập nhật bởi controller đáng tin cậy hoặc routing logic của ứng dụng. Khi leader thay đổi, cần cập nhật trạng thái routing có kiểm soát và bảo vệ khỏi thông tin stale. Không nên chỉ gắn nhãn `role=leader` dựa trên heartbeat cục bộ mà không có cơ chế bảo vệ quyền ghi.

## 16. Quan sát leader, quorum và replication

Để biết cụm có đang khỏe mạnh, chỉ xem Pod `Running` là chưa đủ. Cần theo dõi tín hiệu của giao thức và ứng dụng:

| Tín hiệu | Câu hỏi cần trả lời |
|---|---|
| Leader identity và term/epoch | Có đúng một leader được nhóm chấp nhận không? Term có tăng bất thường không? |
| Election count và election duration | Có bầu chọn liên tục hoặc failover quá chậm không? |
| Quorum availability | Bao nhiêu thành viên biểu quyết đang liên lạc được? Nhóm còn đủ majority không? |
| Heartbeat latency/missed heartbeat | Mạng, CPU hoặc scheduling có làm heartbeat trễ không? |
| Replication lag | Follower chậm bao nhiêu log entry hoặc thời gian so với leader? |
| Commit index/applied index | Log đã commit có được áp dụng trên các thành viên không? |
| Write latency và error rate | Ghi có phải chờ quorum quá lâu hoặc bị từ chối không? |
| Disk fsync/IO latency | Storage có làm chậm commit không? |
| Split-brain/fencing rejection | Có member cũ cố ghi sau khi mất quyền không? |

Các metric cụ thể phụ thuộc phần mềm. Nên log term, member ID, leader ID, commit index và nguyên nhân đổi vai trò; tránh ghi dữ liệu nghiệp vụ nhạy cảm. Alert cần phân biệt “mất một member nhưng còn quorum” với “mất quorum”, vì mức độ ảnh hưởng và cách xử lý khác nhau.

## 17. Chẩn đoán khi không bầu được leader hoặc mất quorum

Khi ứng dụng không có leader hoặc request ghi bị từ chối, hãy xác định nguyên nhân theo từng lớp:

1. **Tiến trình và Pod:** tất cả member có chạy không, có restart/OOM/CPU throttling không?
2. **Mạng peer:** DNS, headless Service, Pod IP, NetworkPolicy và route liên node có cho phép peer traffic hai chiều không?
3. **Membership:** các member có cùng cluster ID và danh sách member biểu quyết không? Có member cũ hoặc ID trùng không?
4. **Heartbeat và timeout:** timeout có quá ngắn so với độ trễ thực tế hoặc thời gian pause của tiến trình không?
5. **Quorum:** có đủ majority member có thể trao đổi không? Có thành viên sống nhưng bị cô lập không?
6. **Replication/storage:** follower có bắt kịp log không? Disk có đầy hoặc fsync quá chậm không?
7. **Fencing và quyền ghi:** leader cũ có thể tiếp tục ghi vào storage sau khi bị thay thế không?

Các lệnh Kubernetes cơ bản:

```bash
# Xem Pod và node của từng member
kubectl get pods -l app=ledger -o wide

# Xem trạng thái, restart và sự kiện Pod
kubectl describe pod ledger-0

# Xem log từng member theo thời điểm election
kubectl logs ledger-0 --since=15m
kubectl logs ledger-1 --since=15m
kubectl logs ledger-2 --since=15m

# Xem DNS peer và Service
kubectl get service ledger-peers -o yaml
kubectl get endpointslice \
  -l kubernetes.io/service-name=ledger-peers -o yaml

# Xem PVC của từng member
kubectl get pvc -l app=ledger

# Kiểm tra sự kiện trong namespace
kubectl get events --sort-by=.lastTimestamp
```

Lệnh cụ thể để truy vấn leader, term, quorum và replication status phải theo tài liệu của database hoặc consensus engine. Không nên suy luận leader chỉ từ thứ tự Pod, ordinal thấp nhất hoặc Pod Ready.

## 18. Tình huống: leader hỏng trong cụm ba thành viên

Một cụm ledger có ba member: `ledger-0`, `ledger-1` và `ledger-2`. `ledger-0` đang là leader, hai member còn lại là follower. Client gửi giao dịch tới leader; leader sao chép log tới follower và chỉ xác nhận theo quy tắc commit của giao thức khi đạt quorum.

Nếu `ledger-0` bị lỗi node, hai follower vẫn có thể liên lạc. Sau election timeout, một follower chuyển thành candidate, tăng term và xin phiếu. Khi nhận đủ hai phiếu, nó trở thành leader mới. Client cần khám phá hoặc được chuyển hướng tới leader mới; các request đang chờ có thể phải retry bằng idempotency key. Leader mới tiếp tục replication và commit theo log hợp lệ.

Nếu mạng chia thành phía có hai member và phía có một member, phía hai member có thể duy trì quorum. Member đơn lẻ không được nhận quyền ghi độc lập. Nếu cả ba bị chia cắt riêng biệt, không phía nào có quorum và thao tác ghi cần dừng cho tới khi mạng phục hồi.

Sau khi leader cũ quay lại, nó phải nhận biết term mới và chuyển về follower. Fencing hoặc kiểm tra epoch ở tầng ghi ngăn tiến trình cũ tiếp tục thực hiện thao tác stale. Người vận hành cần xác minh log, commit index, replication lag và tình trạng storage trước khi mở lại lưu lượng ghi toàn phần.

## 19. Những điểm cần nắm vững

- Leader điều phối theo một term/epoch; follower sao chép trạng thái và theo dõi leader; candidate khởi tạo bầu chọn khi nghi ngờ leader đã mất.
- Heartbeat phát hiện tình trạng liên lạc; election timeout quyết định khi nào bắt đầu bầu chọn. Timeout cần phù hợp với độ trễ và thời gian pause thực tế.
- Majority quorum của `N` thành viên là `floor(N/2) + 1`; cụm ba chịu được một member mất, cụm năm chịu được hai member mất.
- Bầu chọn leader xác định ai điều phối; replication và quy tắc commit xác định thay đổi nào đã được nhóm chấp nhận.
- Quorum ngăn phía thiểu số tự tiếp tục ghi khi mạng bị phân vùng; điều này giúp tránh hai lịch sử dữ liệu cùng được xem là hợp lệ.
- Term/epoch và fencing token giúp loại bỏ thao tác từ leader cũ; heartbeat hoặc lease đơn lẻ không tự bảo đảm chống split-brain.
- Kubernetes Lease election chọn instance điều khiển active, nhưng không thay thế consensus và replication dữ liệu của ứng dụng.
- StatefulSet cung cấp identity và volume ổn định; phần mềm ứng dụng hoặc operator mới thực hiện leader election và quorum.
- Probe, PDB, placement, storage và observability cần được thiết kế phù hợp với yêu cầu quorum của workload.

Khi hiểu vai trò của leader, quorum và cơ chế bầu chọn ở cấp ứng dụng, người vận hành có thể phân biệt lỗi Pod với lỗi quorum, dự đoán hành vi khi mạng phân vùng và bảo vệ dữ liệu khỏi split-brain trong quá trình failover hoặc bảo trì cluster.
