# Nhận diện nhu cầu đồng thuận và giới hạn khi mất quorum của hệ thống điều khiển

Trong module `DEVOPS_ORCHESTRATION_FUNDAMENTALS`, người học cần hiểu cách Kubernetes duy trì trạng thái mong muốn của workload trên cluster. Khi hệ thống điều khiển được triển khai thành nhiều node để tăng tính sẵn sàng, các thành phần phải thống nhất về trạng thái cluster trước khi chấp nhận những thay đổi quan trọng. Đây là lý do hệ thống lưu trữ trạng thái như etcd dùng cơ chế đồng thuận và yêu cầu quorum.

Quorum là điều kiện để một nhóm thành viên có thể đưa ra quyết định được đa số chấp nhận. Nếu mất quorum, cluster có thể vẫn còn máy chủ, tiến trình và Pod đang chạy, nhưng hệ thống điều khiển không còn khả năng ghi nhận trạng thái mới một cách an toàn. Hiểu giới hạn này giúp thiết kế control plane có khả năng chịu lỗi, nhận diện sự cố mạng và khôi phục dữ liệu đúng cách.

## 1. Vì sao hệ thống điều khiển cần đồng thuận?

Một cluster có nhiều thành phần cùng quan sát và thay đổi trạng thái. Người vận hành có thể tạo Deployment, controller tạo ReplicaSet và Pod, scheduler gán Pod vào node, kubelet cập nhật trạng thái node và Pod, còn các controller khác cập nhật Service, EndpointSlice hoặc volume. Những thành phần này cần cùng dựa trên một nguồn trạng thái nhất quán.

Nếu mỗi control-plane node tự lưu một bản trạng thái độc lập và tự chấp nhận ghi, hai node có thể đưa ra quyết định trái ngược khi mạng bị chia cắt. Ví dụ, hai phía của cluster có thể cùng tin rằng mình đang giữ quyền điều khiển một tài nguyên. Khi kết nối được khôi phục, việc ghép các thay đổi xung đột có thể làm mất dữ liệu hoặc tạo trạng thái không thể giải thích.

Đồng thuận giải quyết vấn đề này bằng cách yêu cầu các thành viên đạt được thỏa thuận trước khi một thay đổi được xem là đã commit. Trong Kubernetes, etcd là kho key-value phân tán lưu trạng thái quan trọng của API. etcd sử dụng thuật toán Raft để bầu leader và sao chép log tới các thành viên. Một thay đổi chỉ được commit khi leader nhận được xác nhận từ đa số thành viên theo quy tắc của Raft.

Điều này không có nghĩa mọi thành phần Kubernetes đều chạy Raft. etcd dùng Raft để đồng thuận dữ liệu. kube-scheduler và kube-controller-manager thường dùng cơ chế leader election dựa trên Lease object trong Kubernetes API để chọn một instance chủ động trong số nhiều instance dự phòng. Các kube-apiserver có thể chạy nhiều bản sao phía sau load balancer, nhưng những yêu cầu thay đổi trạng thái vẫn phụ thuộc vào khả năng ghi dữ liệu của etcd.

## 2. etcd và quorum

etcd lưu các đối tượng và trạng thái mà Kubernetes API cần truy xuất, chẳng hạn cấu hình workload, thông tin node, Service, Secret và các tài nguyên điều khiển khác. Trong một cụm etcd nhiều thành viên, mỗi member tham gia nhóm Raft. Một member có thể giữ vai trò leader; các member còn lại theo dõi log và tham gia xác nhận thay đổi.

Với nhóm có `N` thành viên, quorum là số phiếu lớn hơn một nửa:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Số thành viên có thể mất mà nhóm vẫn còn quorum là:

\[
F = N - Q = \left\lfloor \frac{N-1}{2} \right\rfloor
\]

| Số member etcd | Quorum cần có | Số member có thể mất mà vẫn còn quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 6 | 4 | 2 |

Ví dụ, cụm ba member cần ít nhất hai member có thể trao đổi và tham gia commit. Nếu một member hỏng, hai member còn lại vẫn có thể duy trì quorum. Nếu hai member cùng hỏng hoặc bị cô lập mạng, member còn lại không đủ đa số và không thể tiếp tục commit thay đổi mới.

Đây là lý do cụm etcd thường dùng số member lẻ như ba hoặc năm. Thêm member thứ tư vào cụm ba không tăng số lỗi có thể chịu: cả cụm ba và bốn member đều cần hai hoặc ba phiếu tương ứng, nhưng đều chỉ chịu được một member mất. Cụm năm tăng khả năng chịu lỗi lên hai member, đổi lại cần thêm tài nguyên và lưu lượng sao chép. Số member lớn hơn cũng làm tăng chi phí vận hành và không tự động cải thiện độ trễ.

Quorum là số member có thể tham gia cùng một nhóm Raft, không chỉ là số máy còn bật nguồn. Member còn sống nhưng mất kết nối tới phần còn lại, ổ đĩa không thể ghi hoặc bị quá tải có thể không đóng góp được vào quorum đúng hạn.

## 3. Raft đạt đồng thuận như thế nào?

Ở mức khái niệm, Raft tổ chức nhóm member quanh một leader được bầu trong một nhiệm kỳ (term). Leader nhận yêu cầu ghi, thêm thay đổi vào log và sao chép log tới follower. Khi thay đổi được xác nhận bởi đa số member theo quy tắc commit, leader có thể đánh dấu mục log đã commit và áp dụng thay đổi vào trạng thái của mình. Các follower cập nhật trạng thái khi nhận được thông tin commit.

```mermaid
flowchart TD
    C[Client gửi yêu cầu thay đổi] --> L[Leader etcd nhận yêu cầu]
    L --> W[Leader ghi mục log]
    W --> F1[Sao chép tới follower 1]
    W --> F2[Sao chép tới follower 2]
    F1 --> Q{Đã có xác nhận từ quorum?}
    F2 --> Q
    Q -->|Có| K[Commit mục log]
    Q -->|Chưa| P[Chưa thể commit]
    K --> A[Áp dụng trạng thái và phản hồi]
```

Với ba member, leader và một follower đã tạo thành đa số hai phiếu. Member thứ ba có thể tạm thời không phản hồi mà cụm vẫn commit được. Nếu leader hỏng nhưng hai member còn lại liên lạc được, chúng có thể bầu leader mới sau thời gian phát hiện và bầu cử. Trong khoảng chuyển giao, một số yêu cầu có thể thất bại hoặc phải thử lại.

Raft cần ngăn hai nhóm thiểu số tự nhận mình có thể commit độc lập. Khi mạng bị phân vùng, phía có đa số có thể tiếp tục bầu leader và commit; phía thiểu số không thể đạt quorum nên phải ngừng commit. Cách xử lý này ưu tiên tính nhất quán của dữ liệu đã commit và tránh hai phía cùng ghi vào một lịch sử trạng thái độc lập.

## 4. Phân vùng mạng và ví dụ mất quorum

Giả sử etcd có ba member A, B và C. Ban đầu cả ba liên lạc bình thường. Sau đó, kết nối mạng chia cụm thành hai phần: A và B vẫn liên lạc được, còn C bị cô lập.

```mermaid
flowchart LR
    subgraph MAJ[Phía có đa số]
        A[Member A]
        B[Member B]
        A <--> B
    end
    subgraph MIN[Phía thiểu số]
        C[Member C]
    end
    A -.-|Mạng bị chia cắt| C
    B -.-|Mạng bị chia cắt| C
```

Phía A và B có hai trong ba phiếu nên có thể duy trì quorum. Phía C chỉ có một phiếu, không thể commit thay đổi. C có thể vẫn chạy tiến trình etcd và giữ dữ liệu cục bộ, nhưng không được xem là một cụm độc lập có quyền tiếp tục ghi.

Nếu phân vùng theo cách A ở một phía, B và C ở phía còn lại, phía B và C có đa số. Quy tắc không phụ thuộc tên member hay node nào được xem là quan trọng; điều quyết định là phía nào có thể đạt đa số của cùng một nhóm member. Khi kết nối phục hồi, Raft đưa các member trở lại cùng lịch sử đã commit theo quy trình đồng bộ của thuật toán.

Một tình huống khác là ba member đều đang bật nhưng đường truyền giữa chúng bị mất gói hoặc độ trễ quá cao. Trên màn hình, người vận hành có thể thấy ba tiến trình vẫn chạy, nhưng nếu chúng không trao đổi đủ nhanh để bầu leader hoặc xác nhận log thì cụm vẫn không hoạt động bình thường. Do đó, giám sát mạng giữa các member và độ trễ ổ đĩa là một phần của vận hành quorum.

## 5. Kiến trúc control plane có tính sẵn sàng cao

Một control plane Kubernetes có thể gồm nhiều kube-apiserver, nhiều instance kube-scheduler và kube-controller-manager, cùng cụm etcd có số member phù hợp. Load balancer phân phối yêu cầu API tới các kube-apiserver khỏe mạnh. Các instance scheduler và controller manager thường tham gia leader election để một instance giữ vai trò active trong một thời điểm, còn instance khác ở trạng thái dự phòng.

```mermaid
flowchart TB
    U[kubectl, automation, clients] --> LB[Load balancer]
    LB --> API[Pool kube-apiserver replicas]
    API --> E[etcd cluster: API servers kết nối tới các endpoint đã cấu hình]
    subgraph RAFT[Nhóm etcd dùng Raft]
        E1[Member 1]
        E2[Member 2]
        E3[Member 3]
        E1 <--> E2
        E2 <--> E3
        E1 <--> E3
    end
    E -. gồm các member .-> E1
    E -. gồm các member .-> E2
    E -. gồm các member .-> E3
    S1[kube-scheduler instances] -->|Lease election qua Kubernetes API| API
    C1[kube-controller-manager instances] -->|Lease election qua Kubernetes API| API
```

Sơ đồ là mô hình khái niệm; cách đặt tiến trình và đường kết nối tùy theo bản phân phối Kubernetes. Hai kiểu triển khai etcd thường gặp:

- **Stacked etcd:** mỗi control-plane node đồng thời chạy một member etcd. Cách này đơn giản hơn về hạ tầng nhưng một node control plane mang cả tải API/control plane và tải lưu trữ etcd. Mất node ảnh hưởng đồng thời hai vai trò.
- **External etcd:** các member etcd chạy trên nhóm máy riêng, tách khỏi nhóm kube-apiserver. Cách này tách biệt vòng đời và tài nguyên, nhưng cần vận hành thêm nhóm máy, kết nối mạng, chứng thư và giám sát riêng.

Trong cả hai kiểu, cần phân bố member etcd qua các miền lỗi độc lập nếu hạ tầng hỗ trợ. Đặt ba member trên ba máy ảo nhưng cùng một host vật lý, cùng một rack điện hoặc cùng một vùng mạng có thể khiến một sự cố chung làm mất nhiều phiếu cùng lúc. Phân bố theo zone cũng cần cân nhắc độ trễ giữa các zone vì Raft phải trao đổi log qua mạng.

## 6. Điều gì xảy ra khi etcd mất quorum?

Mất quorum không đồng nghĩa toàn bộ cluster lập tức tắt. Nó có nghĩa nhóm etcd không còn đủ đa số để commit thay đổi mới. Tác động lan tới control plane vì Kubernetes API dựa vào etcd để lưu trạng thái.

| Hoạt động | Ảnh hưởng thường gặp khi etcd không có quorum |
|---|---|
| Đọc và ghi qua Kubernetes API | Các thao tác cần truy cập trạng thái có thể lỗi, timeout hoặc không sẵn sàng; đặc biệt các thay đổi không thể được commit bền vững. |
| Tạo hoặc cập nhật Deployment, Service, Secret | Không thể bảo đảm ghi trạng thái mới vào etcd; thao tác thường thất bại hoặc chờ timeout. |
| Scheduler | Không thể tin cậy việc đọc và ghi trạng thái Pod/Binding qua API; Pod chưa được gán node có thể tiếp tục Pending. |
| Controller | Các vòng lặp reconciliation cần đọc/ghi API có thể bị đình trệ; replica, endpoint và tài nguyên khác không được điều chỉnh kịp thời. |
| Leader election | Việc gia hạn hoặc giành Lease qua API có thể thất bại; hoạt động điều khiển có thể bị gián đoạn hoặc đổi leader sau khi dịch vụ phục hồi. |
| Pod và container đang chạy | Kubelet và container runtime trên node vẫn có thể tiếp tục chạy workload hiện có. |
| Service và lưu lượng hiện hữu | Đường chuyển tiếp đã được cấu hình có thể tiếp tục hoạt động; thay đổi endpoint, policy hoặc cấu hình mới có thể không được cập nhật. |
| Trạng thái node | Kubelet có thể không ghi được heartbeat/status mới; sau thời gian theo dõi, control plane có thể xem thông tin node là cũ hoặc không xác định. |

Các biểu hiện cụ thể phụ thuộc phiên bản Kubernetes, cách triển khai API server, trạng thái cache, network plugin và thành phần data plane. Không nên kết luận rằng mọi request hiện hữu chắc chắn dừng ngay, cũng không nên cho rằng ứng dụng vẫn được bảo đảm hoạt động đầy đủ. Điều quan trọng là control plane không còn khả năng điều phối đáng tin cậy cho các thay đổi cần lưu vào etcd.

Ví dụ, ba Pod web đang chạy và Service đã có endpoint. Khi etcd mất quorum, các Pod có thể tiếp tục xử lý request theo cấu hình mạng hiện tại. Nếu một Pod bị xóa, Deployment có thể không tạo được Pod thay thế vì controller không thể ghi trạng thái. Nếu cần phát hành phiên bản mới, thao tác cập nhật Deployment không thể hoàn tất một cách đáng tin cậy. Nếu tải tăng, HPA có thể không đọc/ghi được trạng thái để điều chỉnh replica. Dịch vụ có thể còn phản hồi trong một thời gian nhưng khả năng tự phục hồi và thay đổi cấu hình bị suy giảm.

## 7. Phân biệt quorum control plane với số replica của ứng dụng

Một nhầm lẫn thường gặp là nghĩ rằng có ba Pod ứng dụng thì hệ thống đã có quorum. Số replica của Deployment và số member etcd là hai nhóm độc lập:

- Replica ứng dụng nhằm tăng năng lực phục vụ và khả năng chịu lỗi ở tầng workload.
- Member etcd tham gia đồng thuận để lưu trạng thái control plane.
- Kube-apiserver có thể chạy nhiều instance để tăng khả năng tiếp nhận API, nhưng các instance vẫn cần kho trạng thái hoạt động.
- Scheduler/controller-manager có thể có nhiều instance dự phòng, nhưng leader election và reconciliation vẫn phụ thuộc Kubernetes API.

Ba Pod web có thể vẫn chạy khi etcd mất quorum, nhưng chúng không thể thay thế các member etcd. Ngược lại, một etcd cluster khỏe mạnh không bảo đảm ứng dụng có đủ replica, database không lỗi hoặc đường mạng tới người dùng luôn hoạt động. Tính sẵn sàng của control plane và tính sẵn sàng của workload phải được thiết kế, giám sát riêng rồi kết hợp trong kiến trúc tổng thể.

## 8. Thiết kế để giảm nguy cơ mất quorum

Khi thiết kế cụm etcd, cần cân bằng số member, miền lỗi, độ trễ và chi phí vận hành.

- **Chọn số member phù hợp:** ba member là cấu hình phổ biến cho cluster nhỏ và vừa; năm member có thể chịu mất hai member nếu các member còn lại liên lạc được. Tránh tăng member mà không có nhu cầu chịu lỗi và năng lực vận hành tương ứng.
- **Phân bố độc lập:** đặt member trên các node và miền lỗi riêng. Tránh để một sự cố host, rack, nguồn điện hoặc switch làm mất đa số cùng lúc.
- **Giữ mạng ổn định:** bảo đảm kết nối hai chiều, độ trễ thấp và băng thông đủ giữa các member. Kiểm tra firewall và routing cho các cổng client/peer theo cấu hình triển khai; mặc định etcd thường dùng 2379 cho client và 2380 cho peer, nhưng hệ thống có thể cấu hình khác.
- **Dành tài nguyên riêng:** etcd nhạy với độ trễ ghi ổ đĩa. Dùng storage có hiệu năng ổn định, theo dõi dung lượng và tránh để tác vụ nặng làm cạn CPU, RAM hoặc I/O.
- **Giám sát sức khỏe quorum:** theo dõi endpoint health, leader changes, proposal backlog, độ trễ peer, fsync latency, dung lượng đĩa và các cảnh báo của etcd.
- **Sao lưu và thử khôi phục:** tạo snapshot định kỳ, bảo vệ bản sao lưu khỏi lỗi của chính cluster và diễn tập restore theo tài liệu của nền tảng đang dùng.
- **Bảo vệ truy cập:** giới hạn quyền client và peer, dùng TLS cho kết nối etcd, quản lý chứng thư và kiểm soát ai được phép thay đổi membership.

Số member lẻ không tự tạo ra khả năng chịu lỗi nếu các member cùng chia sẻ một miền lỗi. Ví dụ, ba member trên ba VM nhưng cùng nằm trên một host vật lý vẫn có thể mất cả ba khi host đó hỏng. Ngược lại, phân tán quá xa có thể làm tăng độ trễ Raft. Cần chọn miền lỗi sao cho cân bằng giữa độc lập và thời gian trao đổi.

## 9. Quan sát và chẩn đoán sự cố quorum

Khi API server chậm hoặc không thể cập nhật tài nguyên, không nên mặc định etcd đã mất quorum. Có thể có lỗi chứng thư, DNS, firewall, ổ đĩa đầy, leader election, API server hoặc mạng. Hãy kiểm tra từ nhiều lớp và so sánh kết quả trên các member.

Các lệnh sau minh họa những điểm kiểm tra thường dùng. Chúng cần chạy trong môi trường có endpoint, chứng thư và quyền truy cập etcd đã cấu hình; đường dẫn chứng thư thay đổi theo cách cài đặt.

```bash
# Kiểm tra readiness của API server
kubectl get --raw='/readyz?verbose'

# Xem trạng thái node và sự kiện gần đây
kubectl get nodes -o wide
kubectl get events -A --sort-by=.lastTimestamp

# Xem các Lease dùng cho leader election
kubectl get leases -n kube-system

# Kiểm tra sức khỏe các endpoint etcd
etcdctl --endpoints="$ETCD_ENDPOINTS" endpoint health --cluster

# Xem trạng thái member và leader
etcdctl --endpoints="$ETCD_ENDPOINTS" endpoint status --cluster -w table

# Xem danh sách member
etcdctl --endpoints="$ETCD_ENDPOINTS" member list -w table
```

Khi đọc kết quả, hãy trả lời lần lượt:

1. API server có sẵn sàng không? Nếu readiness báo lỗi etcd, kiểm tra kết nối từ API server tới endpoint etcd và log tương ứng.
2. Có bao nhiêu member thực sự khỏe mạnh và liên lạc được? So sánh số member có thể tham gia với quorum yêu cầu, không chỉ đếm tiến trình đang chạy.
3. Có leader ổn định không? Leader thay đổi liên tục có thể chỉ ra mất gói, độ trễ mạng, tải CPU hoặc I/O chậm.
4. Các member có cùng nhìn thấy membership và trạng thái cụm không? Xác minh member ID, endpoint và cấu hình peer trước khi thay đổi membership.
5. Sự cố nằm ở một node, đường mạng, ổ đĩa hay cả miền lỗi? Xác định phạm vi trước khi khôi phục.

Nếu API server không sẵn sàng, các lệnh `kubectl` có thể cũng thất bại. Khi đó cần truy cập hệ điều hành của control-plane/etcd node qua kênh quản trị được cấp phép để kiểm tra service, log, mạng và dung lượng đĩa. Không dựa vào một lần kiểm tra duy nhất để kết luận quorum đã mất; đối chiếu log và trạng thái trên các member.

## 10. Khôi phục khi mất member hoặc mất quorum

Phương án xử lý phụ thuộc vào việc nhóm etcd còn quorum hay không.

**Nếu vẫn còn quorum:** khôi phục member hỏng theo quy trình được hỗ trợ bởi bản phân phối Kubernetes hoặc tài liệu etcd. Trước khi thay member, xác định member ID, trạng thái dữ liệu, endpoint peer và nguyên nhân hỏng. Không tạo member mới tùy tiện trong khi member cũ vẫn có thể quay lại với dữ liệu hoặc identity cũ.

**Nếu đã mất quorum:** nhóm không thể tự commit để phục hồi chỉ bằng cách khởi động thêm một tiến trình rời rạc. Cần xác định bản sao dữ liệu đáng tin cậy và thực hiện quy trình disaster recovery được hỗ trợ, thường dựa trên snapshot etcd đã sao lưu. Quy trình restore tạo lại một nhóm trạng thái mới; nó phải được thực hiện nhất quán trên các member và theo hướng dẫn của nền tảng đang sử dụng.

Không xóa thư mục dữ liệu etcd, thay đổi membership hoặc khởi tạo một cluster mới theo phỏng đoán. Những hành động đó có thể làm mất dữ liệu đã commit hoặc tạo ra các lịch sử trạng thái không tương thích. Trước khi restore, cần bảo vệ snapshot, xác nhận thời điểm sao lưu, lưu lại cấu hình mã hóa Secret at rest nếu có, chứng thư và các tham số cấu hình liên quan. Sau restore, kiểm tra API server, node, workload, controller và các thành phần phụ thuộc trước khi mở lại hoạt động bình thường.

Snapshot chỉ hữu ích khi có thể khôi phục. Hãy diễn tập khôi phục trong môi trường riêng, đo thời gian khôi phục, xác định lượng dữ liệu có thể mất theo thời điểm snapshot và lưu quy trình liên lạc/vận hành cho người trực sự cố. Cần phân biệt backup etcd với backup dữ liệu của ứng dụng: snapshot etcd lưu trạng thái Kubernetes, không thay thế backup database hoặc volume của workload.

## 11. Tình huống minh họa: cụm ba member

Một cluster sản xuất có ba member etcd đặt trên ba control-plane node ở các miền lỗi khác nhau. Load balancer gửi yêu cầu tới các kube-apiserver. Hai member etcd có thể liên lạc và commit dữ liệu; member còn lại được đồng bộ theo Raft.

Khi node thứ ba hỏng, hai member còn lại vẫn đạt quorum. API có thể tiếp tục hoạt động, nhưng cluster đã mất khả năng chịu thêm một member lỗi. Hệ thống cảnh báo cần được xử lý sớm để khôi phục redundancy, không chờ tới khi member thứ hai hỏng.

Nếu switch hoặc tuyến mạng khiến node thứ nhất bị cô lập còn node thứ hai và thứ ba liên lạc bình thường, phía có hai member vẫn có quorum. Node thứ nhất không thể commit. Nếu sự cố mạng chuyển thành phân vùng khiến cả ba member không thể hình thành một đa số liên lạc được, không phía nào có thể tiếp tục commit an toàn. Các workload hiện hữu có thể vẫn chạy, nhưng hoạt động điều khiển sẽ suy giảm hoặc dừng.

Sau khi khôi phục mạng, kiểm tra endpoint health, trạng thái leader, độ trễ sao chép và readiness của API server. Chỉ tiếp tục rollout hoặc thay đổi cấu hình sau khi control plane ổn định và các thao tác đọc/ghi đã hoạt động trở lại.

## 12. Những điểm cần nắm vững

- Đồng thuận giúp nhiều member duy trì một lịch sử trạng thái nhất quán khi có lỗi node hoặc phân vùng mạng.
- etcd dùng Raft; quorum là đa số member, được tính bằng \(\lfloor N/2 \rfloor + 1\).
- Cụm ba member chịu được một member mất; cụm năm member chịu được hai member mất nếu các member còn lại liên lạc và hoạt động bình thường.
- Mất quorum ngăn etcd commit thay đổi mới. API server và controller vì thế không thể điều phối trạng thái cluster một cách đáng tin cậy.
- Pod và container đang chạy có thể tiếp tục phục vụ bằng trạng thái mạng hiện có, nhưng không được bảo đảm khả năng tự phục hồi, scale hoặc cập nhật.
- Replica ứng dụng, kube-apiserver và member etcd giải quyết các lớp sẵn sàng khác nhau; không thể thay thế lẫn nhau.
- Thiết kế quorum cần phân bố miền lỗi, mạng ổn định, storage có độ trễ thấp, giám sát và snapshot có thể khôi phục.
- Khi mất quorum, phải xác định tình trạng member và dữ liệu trước khi thay đổi membership hoặc restore; thao tác tùy tiện có thể làm mất trạng thái đã commit.

Khi hiểu quorum và giới hạn của nó, người vận hành có thể phân biệt sự cố workload với sự cố control plane, dự đoán những thao tác nào bị ảnh hưởng và chọn cách khôi phục phù hợp mà vẫn bảo vệ trạng thái đã commit của cluster.
