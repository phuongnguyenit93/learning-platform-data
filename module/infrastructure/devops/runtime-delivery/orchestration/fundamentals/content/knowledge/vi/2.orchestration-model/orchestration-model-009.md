# Liên hệ điều phối với các bài toán phân tán: lỗi một phần và mất kết nối

Một cluster Kubernetes là một hệ phân tán: control plane, các node, container runtime, mạng, lưu trữ và ứng dụng chạy ở nhiều tiến trình hoặc máy khác nhau. Chúng phối hợp bằng cách trao đổi thông điệp qua mạng và duy trì những phần trạng thái riêng. Vì vậy, cluster có thể gặp tình huống một thành phần vẫn hoạt động trong khi thành phần khác đã lỗi hoặc không thể liên lạc với nó.

Đây là **lỗi một phần (partial failure)**. Một node mất kết nối với API server không nhất thiết đã tắt; một Pod có thể vẫn chạy dù control plane không nhận được heartbeat; API server có thể tạm thời không ghi được trạng thái dù các container hiện có vẫn phục vụ. Những tình huống như vậy khiến trạng thái quan sát được ở mỗi nơi có thể khác nhau trong một khoảng thời gian.

Hiểu đặc tính này giúp người vận hành đọc đúng trạng thái cluster, thiết kế rollout và tự phục hồi an toàn, xử lý discovery và lưu trữ khi kết nối gián đoạn, đồng thời tránh tạo ra hai bản sao cùng ghi vào một dữ liệu khi hệ thống đang phân vùng mạng.

## 1. Cluster điều phối là một hệ phân tán

Trong một cluster, không có một tiến trình duy nhất trực tiếp nhìn thấy và điều khiển mọi hoạt động ở mọi node. Mỗi thành phần làm việc với một phần trách nhiệm và trao đổi trạng thái qua API hoặc các giao thức chuyên biệt.

| Thành phần | Vai trò trong hệ phân tán | Khi mất kết nối hoặc gặp lỗi |
| --- | --- | --- |
| API server | Cổng truy cập và cập nhật đối tượng Kubernetes | Client, controller hoặc kubelet không thể đọc/ghi trạng thái qua API trong thời gian gián đoạn |
| etcd | Lưu trữ trạng thái bền vững của control plane | Mất quorum làm các thao tác cần ghi trạng thái không thể tiếp tục an toàn |
| Scheduler | Chọn node cho Pod chưa được gán node | Pod mới có thể chờ nếu scheduler hoặc API server không hoạt động |
| Workload controller | Đối chiếu trạng thái thực tế với trạng thái mong muốn | Việc tạo, thay thế hoặc cập nhật workload có thể bị chậm hoặc tạm dừng |
| Kubelet | Thực thi và giám sát Pod trên một node | Pod tại node có thể tiếp tục chạy, nhưng trạng thái và lệnh điều khiển có thể không đồng bộ với control plane |
| Container runtime | Quản lý container và tiến trình tại node | Container hiện có có thể tiếp tục chạy; thao tác tạo hoặc khởi động lại container có thể thất bại nếu runtime lỗi |
| CNI và dataplane mạng | Cấp mạng Pod và chuyển tiếp lưu lượng | Một phần Pod hoặc node có thể không liên lạc được dù các Pod vẫn ở trạng thái `Running` |
| CSI và hệ thống lưu trữ | Cấp, gắn và quản lý volume | Pod có thể chờ mount, detach hoặc attach; dữ liệu có thể không truy cập được |

Các thành phần này hoạt động bất đồng bộ. Một controller đọc trạng thái ở thời điểm này, tính toán hành động, rồi gửi yêu cầu qua API server. Trong lúc đó, node hoặc ứng dụng có thể đã thay đổi. Thông điệp cũng có thể đến trễ, được thử lại hoặc không đến nơi.

Do đó, trạng thái hiển thị trong API là thông tin được các thành phần báo cáo và tổng hợp, không phải phép đo tức thời tuyệt đối về mọi tiến trình trong cluster.

## 2. Lỗi một phần khác với lỗi toàn hệ thống

**Lỗi toàn hệ thống** là khi toàn bộ hệ thống hoặc dịch vụ không còn khả năng thực hiện chức năng chính. **Lỗi một phần** xảy ra khi chỉ một số thành phần, đường truyền hoặc chức năng bị ảnh hưởng. Phần còn lại có thể tiếp tục hoạt động và đôi khi vẫn phục vụ một số yêu cầu.

Ví dụ trong cluster:

- Một worker node mất điện: các Pod trên node đó ngừng chạy, nhưng các node khác và control plane có thể vẫn hoạt động.
- Worker node vẫn chạy nhưng mất đường mạng đến control plane: ứng dụng trên node có thể tiếp tục xử lý lưu lượng cục bộ, trong khi kubelet không gửi được heartbeat và không nhận được thay đổi từ API server.
- Một tuyến mạng giữa hai vùng bị lỗi: Pod trong cùng vùng vẫn liên lạc được, còn lưu lượng liên vùng thất bại hoặc tăng độ trễ.
- Registry không truy cập được: container đang chạy có thể tiếp tục phục vụ, nhưng Pod mới hoặc lần khởi động lại cần tải image có thể không khởi động được.
- Hệ thống lưu trữ bị gián đoạn: tiến trình có thể còn sống nhưng thao tác đọc/ghi volume bị treo hoặc thất bại.
- API server không ghi được vào etcd do mất quorum: control plane không thể cập nhật trạng thái bền vững; các workload đang chạy trên node có thể tiếp tục nếu những phụ thuộc tại node vẫn sẵn sàng.

Một lỗi cục bộ có thể lan thành sự cố rộng hơn. Ví dụ, một lần mất kết nối cơ sở dữ liệu làm readiness probe của nhiều Pod thất bại; Service loại các Pod khỏi endpoint; lưu lượng dồn sang số Pod còn lại; các Pod còn lại quá tải và tiếp tục trở nên không sẵn sàng. Đây là lý do cần xem cả phạm vi lỗi ban đầu lẫn phản ứng dây chuyền.

## 3. Mất kết nối mạng và sự không chắc chắn khi phát hiện lỗi

**Phân vùng mạng (network partition)** xảy ra khi một nhóm thành phần không thể trao đổi thông điệp với một nhóm khác, trong khi mỗi nhóm có thể vẫn chạy. Nguyên nhân có thể là lỗi router, firewall, CNI, cáp mạng, cấu hình định tuyến, DNS hoặc sự cố ở một đường truyền.

Một điểm quan trọng của hệ phân tán là: khi không nhận được phản hồi, bên gửi thường không thể kết luận ngay bên kia đã chết. Có thể tiến trình đã dừng, máy đã tắt, gói tin bị mất, mạng bị phân vùng hoặc phản hồi chỉ đang đến chậm. Timeout là cơ chế đặt giới hạn chờ, không phải bằng chứng chắc chắn về nguyên nhân.

Kubernetes dùng heartbeat và các mốc thời gian để phát hiện node không còn cập nhật trạng thái. Kubelet cập nhật trạng thái Node và gia hạn đối tượng Lease trong namespace `kube-node-lease`. Node controller theo dõi các cập nhật này; khi không nhận được heartbeat trong khoảng thời gian quy định, node có thể bị đánh dấu `Unknown` hoặc `NotReady` và được gắn taint như `node.kubernetes.io/unreachable` hoặc `node.kubernetes.io/not-ready`.

Đây là kết luận vận hành dựa trên việc thiếu tín hiệu trong một khoảng thời gian. Nó cho biết control plane không xác nhận được tình trạng node, chứ không chứng minh mọi tiến trình trên node đã dừng.

### Kịch bản: worker mất kết nối với control plane

Giả sử Pod `api-0` đang chạy trên worker A. Worker A mất đường mạng đến API server nhưng vẫn có điện, runtime còn hoạt động và một số client vẫn truy cập được Pod qua đường mạng khác.

1. Kubelet không thể gia hạn Lease hoặc cập nhật trạng thái Node.
2. Control plane không nhận được heartbeat trong khoảng thời gian phát hiện lỗi, rồi đánh dấu node không sẵn sàng.
3. Pod trên node có thể bị xem là không còn khả dụng. Sau thời gian chờ và theo toleration/chính sách áp dụng, controller có thể xóa hoặc thay thế Pod do workload quản lý.
4. ReplicaSet có thể tạo Pod thay thế; scheduler chọn worker B và kubelet trên B khởi chạy Pod mới.
5. Trong khi đó, `api-0` cũ trên worker A có thể vẫn chạy nếu node chưa tắt và runtime chưa dừng container. Nếu ứng dụng vẫn có đường tới một số phụ thuộc hoặc client, bản cũ có thể tiếp tục xử lý yêu cầu.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant C as Control plane
    participant R as ReplicaSet controller
    participant S as Scheduler
    participant B as Worker B
    A->>C: Gia hạn Node Lease / heartbeat
    Note over A,C: Đường mạng bị phân vùng
    A--xC: Heartbeat và cập nhật trạng thái không tới nơi
    Note over A: Pod cũ có thể vẫn đang chạy
    C->>C: Đánh dấu node không sẵn sàng sau timeout
    C->>R: Pod được xác định không còn khả dụng
    R->>C: Tạo Pod thay thế
    C->>S: Pod mới chưa được gán node
    S->>C: Gán Pod mới vào worker B
    C->>B: Kubelet nhận Pod mới
    Note over A,B: Có thể tồn tại hai tiến trình ứng dụng cùng lúc
```

Thời gian phát hiện node, taint, eviction và toleration phụ thuộc cấu hình cluster và Pod. Một số workload có toleration riêng; ví dụ Pod do DaemonSet tạo thường có toleration cho các taint node không sẵn sàng. Không nên suy ra thời điểm failover chỉ từ một giá trị timeout mặc định.

### Vì sao có thể xảy ra hai bản sao cùng hoạt động?

Control plane cần tiếp tục khôi phục số lượng Pod theo khai báo. Nhưng khi đường mạng bị phân vùng, control plane không có cách trực tiếp dừng tiến trình cũ trên node A. Nó chỉ có thể cập nhật trạng thái cluster và tạo Pod mới trên node khác. Vì vậy, trong một số tình huống, bản cũ và bản thay thế có thể cùng chạy.

Với dịch vụ stateless, hai bản sao cùng phục vụ thường có thể chấp nhận được nếu ứng dụng được thiết kế để xử lý yêu cầu độc lập và tránh tác dụng phụ trùng lặp. Với workload có trạng thái, hai bản sao cùng nghĩ rằng mình là chủ sở hữu dữ liệu có thể gây ghi đồng thời, mất cập nhật hoặc hỏng dữ liệu. Đây là vấn đề **split-brain (não kép)**.

## 4. Control plane và data plane có thể suy giảm độc lập

Khi phân tích sự cố, cần phân biệt khả năng quản lý cluster với khả năng tiếp tục chuyển tiếp lưu lượng và chạy workload.

| Tình huống | Control plane | Data plane / workload | Hệ quả thường gặp |
| --- | --- | --- | --- |
| API server tạm thời không truy cập được từ client | Client không thể gửi lệnh quản trị qua API | Pod hiện có có thể vẫn chạy và phục vụ | Không tạo hoặc cập nhật được tài nguyên trong thời gian gián đoạn |
| Scheduler dừng | Không lập lịch được Pod mới | Pod đã chạy vẫn có thể phục vụ | Pod mới chờ ở trạng thái chưa được gán node |
| Một worker mất kết nối control plane | Trạng thái node và Pod bị chậm hoặc chuyển sang không sẵn sàng | Container trên worker có thể tiếp tục chạy | Có thể xuất hiện Pod thay thế trong khi Pod cũ chưa dừng |
| CNI hoặc tuyến mạng Pod lỗi | Control plane có thể vẫn khỏe | Một phần lưu lượng Pod-to-Pod hoặc Pod-to-Service bị gián đoạn | Pod `Running` nhưng ứng dụng không liên lạc được |
| etcd mất quorum | API server không thể thực hiện đáng tin cậy các thao tác cần ghi trạng thái | Workload hiện có có thể tiếp tục trên node khỏe | Quản trị, scheduling và reconciliation bị hạn chế |

Control plane của Kubernetes dùng etcd để lưu trạng thái cluster. etcd dựa trên quorum: cụm cần đủ thành viên có thể tham gia đồng thuận để chấp nhận thay đổi. Nếu cụm etcd mất quorum, API server không thể cam kết các cập nhật trạng thái mới; việc khôi phục thường cần đưa quorum trở lại. Điều này không tự động dừng mọi container đang chạy, nhưng làm suy giảm khả năng điều khiển và quan sát cluster.

Ngược lại, control plane có thể khỏe nhưng mạng data plane bị lỗi. Khi đó `kubectl get pods` có thể cho thấy Pod ở `Running`, trong khi người dùng không truy cập được ứng dụng. Trạng thái Pod, trạng thái ứng dụng và khả năng kết nối từ client là các tín hiệu khác nhau.

## 5. Reconciliation giúp phục hồi, nhưng không thay thế khả năng chịu lỗi của ứng dụng

Controller Kubernetes thực hiện vòng lặp đối chiếu trạng thái mong muốn với trạng thái được quan sát. Nếu có sai lệch và control plane còn khả năng xử lý, controller sẽ thử đưa cluster về trạng thái khai báo. Khi API hoặc đường truyền gặp sự cố, hành động có thể bị trì hoãn và được thử lại sau.

Reconciliation có một số đặc tính quan trọng:

- **Bất đồng bộ:** không có bảo đảm mọi thành phần nhìn thấy thay đổi cùng một thời điểm. Một Pod mới có thể đã được tạo trong API nhưng chưa được scheduler gán node.
- **Có thể thử lại:** một yêu cầu cập nhật có thể thất bại tạm thời và được gửi lại. Thành phần xử lý phải chịu được việc quan sát cùng một trạng thái nhiều lần.
- **Hướng tới trạng thái mong muốn:** controller liên tục điều chỉnh, nhưng không thể tự sửa mọi nguyên nhân bên dưới như router hỏng, registry không truy cập được, volume lỗi hoặc ứng dụng không tương thích.
- **Phụ thuộc tín hiệu quan sát:** trạng thái `Ready`, Node Lease, sự kiện và metric có độ trễ và phạm vi khác nhau. Một tín hiệu riêng lẻ không đủ mô tả toàn bộ sức khỏe hệ thống.

Ví dụ, Deployment khai báo ba replica. Nếu một Pod bị xóa và API server hoạt động, ReplicaSet có thể tạo Pod thay thế. Tuy nhiên, nếu các node còn lại hết CPU, scheduler không thể đặt Pod mới. Nếu image registry không truy cập được, kubelet không thể tải image. Nếu CNI lỗi, container có thể khởi chạy nhưng không phục vụ được qua mạng. Việc controller đã tạo Pod không đồng nghĩa dịch vụ đã phục hồi.

### Readiness và liveness trong môi trường phân tán

Readiness probe giúp Kubernetes ngừng gửi lưu lượng mới tới Pod chưa sẵn sàng thông qua các endpoint tương ứng. Nó hữu ích khi ứng dụng chưa khởi động xong hoặc mất một phụ thuộc cần thiết để phục vụ yêu cầu.

Liveness probe quyết định khi nào kubelet nên khởi động lại container. Nếu liveness probe kiểm tra một dịch vụ phụ thuộc bên ngoài, chẳng hạn cơ sở dữ liệu ở xa, một sự cố mạng hoặc database có thể khiến hàng loạt container bị khởi động lại dù tiến trình ứng dụng vẫn khỏe. Điều này tạo thêm tải và có thể kéo dài sự cố.

Nên dùng readiness để biểu đạt khả năng nhận lưu lượng; chỉ dùng liveness để phát hiện tình trạng tiến trình không thể tự phục hồi nếu tiếp tục chạy. Startup probe có thể bảo vệ ứng dụng khởi động lâu khỏi bị liveness kiểm tra quá sớm. Ngưỡng, timeout và chu kỳ probe cần tính đến độ trễ bình thường cũng như các đợt tải cao.

## 6. Discovery và mạng: endpoint có thể thay đổi chậm hơn trạng thái Pod

Service cung cấp địa chỉ truy cập ổn định cho một nhóm Pod. EndpointSlice lưu thông tin các endpoint tương ứng và trạng thái sẵn sàng của chúng; các thành phần mạng trong cluster cập nhật quy tắc chuyển tiếp dựa trên những thay đổi này. DNS thường cung cấp tên Service để client tìm địa chỉ dịch vụ.

Khi Pod bị thay thế hoặc readiness thay đổi, có nhiều bước cập nhật: Pod báo trạng thái, control plane cập nhật EndpointSlice, dataplane trên các node áp dụng thay đổi, và client hoặc resolver có thể còn giữ cache DNS. Các bước này không nhất thiết hoàn tất cùng lúc.

Vì thế, trong một khoảng thời gian ngắn:

- Client có thể còn giữ địa chỉ hoặc kết nối tới Pod cũ.
- EndpointSlice có thể đã thay đổi nhưng dataplane ở một node chưa áp dụng xong.
- Pod `Ready` nhưng một tuyến mạng cụ thể bị lỗi.
- DNS phân giải thành công nhưng kết nối TCP hoặc giao thức ứng dụng vẫn thất bại.

Discovery trả lời câu hỏi “dịch vụ ở đâu”; nó không bảo đảm đường mạng tới dịch vụ đang thông suốt hoặc ứng dụng sẽ xử lý yêu cầu thành công. Ứng dụng client vẫn cần timeout, xử lý lỗi kết nối và khả năng kết nối lại.

## 7. Lưu trữ và nguy cơ split-brain

Với workload có trạng thái, việc tạo Pod thay thế phức tạp hơn tạo một bản sao stateless. PersistentVolume có thể gắn với một vùng hoặc node cụ thể; CSI cần thực hiện attach, mount và detach theo loại volume. Nếu node cũ mất liên lạc nhưng chưa thực sự tắt, hệ thống lưu trữ có thể chưa xác nhận volume đã được giải phóng.

Một Pod mới có thể phải chờ volume detach khỏi node cũ trước khi gắn vào node mới. Đây là hành vi bảo vệ dữ liệu trong một số loại lưu trữ. Không nên cố ép gắn đồng thời một volume có ngữ nghĩa chỉ cho phép một node ghi, vì hai tiến trình có thể cùng cập nhật filesystem hoặc dữ liệu ứng dụng.

Các khái niệm sau cần được phân biệt:

| Cơ chế | Giúp giải quyết điều gì | Giới hạn cần nhớ |
| --- | --- | --- |
| StatefulSet | Định danh Pod ổn định, thứ tự tạo/xóa và liên kết với volume ổn định | Không tự bảo đảm ứng dụng chỉ có một writer hoặc dữ liệu đã được đồng bộ |
| PersistentVolume và CSI | Cấp và gắn lưu trữ theo chính sách của hệ thống lưu trữ | Không tự giải quyết mọi tình huống node cũ còn ghi được khi bị phân vùng |
| Readiness | Ngừng đưa lưu lượng mới đến Pod chưa sẵn sàng | Không dừng một tiến trình cũ đang bị cô lập khỏi control plane |
| Lease hoặc leader election | Giúp các thành viên phối hợp chọn người giữ vai trò lãnh đạo | Lease hết hạn không nhất thiết ngăn tiến trình lãnh đạo cũ tiếp tục ghi vào hệ thống bên ngoài |
| Fencing token hoặc cơ chế khóa ở tầng lưu trữ | Ngăn chủ sở hữu cũ tiếp tục ghi sau khi quyền đã chuyển sang chủ mới | Cần được ứng dụng và hệ thống lưu trữ hỗ trợ đúng cách |

Để tránh split-brain, ứng dụng có trạng thái thường cần cơ chế đảm bảo quyền ghi duy nhất. Một cách là dùng **fencing token**: mỗi lần cấp quyền sở hữu mới có một số thế hệ tăng dần; hệ thống lưu trữ hoặc dịch vụ nhận ghi từ chối token cũ hơn. Nhờ vậy, tiến trình cũ dù vẫn chạy cũng không thể ghi sau khi quyền đã chuyển cho tiến trình mới.

Quorum cũng thường được dùng trong cơ sở dữ liệu phân tán để quyết định nhóm nào có thể tiếp tục nhận ghi. Một phía của phân vùng có thể mất quyền ghi vì không còn đủ quorum. Đây là đánh đổi có chủ đích nhằm bảo vệ tính nhất quán của dữ liệu.

## 8. Thiết kế ứng dụng để chịu được lỗi một phần

Điều phối có thể khởi động lại Pod, thay thế node hoặc điều chỉnh endpoint, nhưng ứng dụng vẫn phải xử lý các lỗi xảy ra trong lúc giao tiếp. Một số nguyên tắc thực tế:

1. **Đặt timeout cho mọi lời gọi qua mạng.** Không chờ vô hạn một dịch vụ không phản hồi. Timeout nên dựa trên ngân sách độ trễ và thời hạn xử lý tổng thể của yêu cầu.
2. **Thử lại có kiểm soát.** Dùng exponential backoff và jitter để tránh nhiều client thử lại cùng lúc. Giới hạn số lần thử và tổng thời gian thử lại; không thử lại vô hạn.
3. **Thiết kế thao tác có tính idempotent.** Nếu một yêu cầu có thể đã được xử lý nhưng phản hồi bị mất, lần gửi lại không nên tạo ra tác dụng phụ trùng lặp. Có thể dùng request ID hoặc idempotency key cho thao tác ghi.
4. **Phân biệt lỗi tạm thời và lỗi vĩnh viễn.** Lỗi timeout hoặc unavailable có thể thử lại; lỗi xác thực, dữ liệu không hợp lệ hoặc cấu hình sai cần được xử lý theo cách khác.
5. **Giới hạn lan truyền sự cố.** Circuit breaker, bulkhead và giới hạn concurrency giúp một phụ thuộc lỗi không làm cạn toàn bộ tài nguyên của ứng dụng.
6. **Xử lý kết nối lại an toàn.** Sau khi mạng phục hồi, client có thể cần thiết lập lại connection, xác thực lại và đồng bộ trạng thái. Không giả định socket hoặc phiên làm việc cũ vẫn hợp lệ.
7. **Bảo vệ quyền ghi với workload có trạng thái.** Dùng quorum, khóa có thời hạn kết hợp fencing, hoặc cơ chế nhất quán của hệ thống lưu trữ; không chỉ dựa vào việc Pod cũ đã bị đánh dấu `NotReady`.
8. **Giữ ứng dụng có thể dừng có trật tự.** Xử lý `SIGTERM`, hoàn tất hoặc từ chối yêu cầu mới, đóng kết nối và flush dữ liệu trong thời gian grace period được cấp.

Các nguyên tắc này phối hợp với retry và reconciliation của Kubernetes. Cả hai phía đều cần thử lại an toàn: controller thử đưa cluster về trạng thái mong muốn, còn ứng dụng thử giao tiếp lại với dịch vụ phụ thuộc.

## 9. Chẩn đoán lỗi một phần trong cluster

Khi một workload gặp sự cố, hãy xác định phạm vi bị ảnh hưởng: một Pod, một node, một vùng mạng, một phụ thuộc hay toàn bộ control plane. Sau đó đối chiếu trạng thái Kubernetes với khả năng kết nối thực tế.

| Dấu hiệu | Khả năng cần xem xét | Cách kiểm tra |
| --- | --- | --- |
| Node chuyển `NotReady` hoặc `Unknown` | Node tắt, kubelet lỗi, hoặc đường mạng tới control plane bị gián đoạn | `kubectl describe node <node>`; kiểm tra Node Lease trong namespace `kube-node-lease` và log kubelet khi truy cập được node |
| Pod cũ vẫn chạy trong khi Pod thay thế xuất hiện | Control plane mất liên lạc với node cũ nhưng tiến trình chưa dừng | So sánh node, UID, thời điểm tạo Pod; xác minh node cũ và quyền truy cập dữ liệu trước khi cho phép hai bản sao ghi |
| Pod `Running` nhưng Service không truy cập được | Readiness, EndpointSlice, CNI, route, NetworkPolicy hoặc ứng dụng | Kiểm tra `kubectl get pods -o wide`, `kubectl get endpointslices`, log ứng dụng và thử kết nối từ các vị trí khác nhau |
| Pod mới chờ attach hoặc mount volume | Volume còn gắn ở node cũ, CSI lỗi hoặc ràng buộc topology | Kiểm tra PVC/PV, sự kiện Pod, VolumeAttachment và log CSI |
| Không tạo được hoặc cập nhật được tài nguyên | API server, etcd, xác thực hoặc mạng tới control plane | Kiểm tra khả năng truy cập API, sự kiện và trạng thái control plane qua công cụ quản trị phù hợp |
| Container khởi động lại hàng loạt khi phụ thuộc chậm | Liveness probe phụ thuộc quá nhiều vào dịch vụ bên ngoài hoặc timeout quá ngắn | Kiểm tra probe, restart count, log ứng dụng và độ trễ của phụ thuộc |

Một nhóm lệnh khởi đầu:

```bash
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl get lease -n kube-node-lease
kubectl get endpointslices -A
kubectl get pvc,pv
kubectl describe pod <pod-name>
```

Các lệnh này cho biết trạng thái được API server quan sát. Nếu node bị cô lập hoặc API server không truy cập được, cần kết hợp log tại node, số liệu mạng, trạng thái CNI/CSI và kiểm tra từ góc nhìn của client. Không thể kết luận đường truyền hoạt động chỉ vì Pod có phase `Running`.

## 10. Tình huống tổng hợp: phân vùng mạng khi chạy workload có trạng thái

Một StatefulSet chạy cơ sở dữ liệu có hai thành viên. Worker đang giữ vai trò primary mất kết nối với control plane nhưng vẫn truy cập được volume và một số client. Control plane đánh dấu node không sẵn sàng; workload được khôi phục ở node khác. Nếu thành viên mới tự nhận primary trong khi thành viên cũ vẫn nhận ghi, dữ liệu có nguy cơ phân kỳ.

Hướng xử lý cần xem xét theo thứ tự:

1. Xác định node cũ thực sự đã tắt hay chỉ mất kết nối với control plane. Không dùng `NotReady` làm bằng chứng duy nhất rằng tiến trình cũ đã dừng.
2. Xác minh cơ chế leader election hoặc quorum của cơ sở dữ liệu đã chuyển quyền ghi an toàn. Nếu không có quorum, có thể cần từ chối ghi để bảo vệ dữ liệu.
3. Xác minh volume đã được giải phóng hoặc detach an toàn trước khi gắn vào node mới theo quy tắc của storage backend.
4. Dùng fencing hoặc cơ chế tương đương để ngăn primary cũ ghi tiếp nếu nó xuất hiện trở lại.
5. Sau khi mạng phục hồi, kiểm tra log, trạng thái replication và tính nhất quán trước khi đưa node cũ trở lại phục vụ.

Kubernetes quản lý vòng đời Pod và việc gắn tài nguyên theo các controller của nó. Tính nhất quán giao dịch và quyền ghi duy nhất vẫn cần được bảo đảm bởi cơ sở dữ liệu, ứng dụng và hệ thống lưu trữ.

## Tự kiểm tra

**Tình huống 1:** Một node chuyển `NotReady`, nhưng người dùng vẫn kết nối được tới ứng dụng đang chạy trên node đó. Hai quan sát này có mâu thuẫn không? Vì sao?

**Tình huống 2:** ReplicaSet tạo Pod thay thế trên node B sau khi node A mất heartbeat. Vì sao cần kiểm tra Pod cũ trên node A trước khi cho cả hai bản sao ghi vào cùng dữ liệu?

**Tình huống 3:** Tất cả Pod đều `Running`, nhưng client ở một vùng mạng không gọi được Service. Những lớp nào cần được kiểm tra?

Gợi ý trả lời:

1. Không mâu thuẫn. `NotReady` thể hiện control plane không nhận được tín hiệu node theo ngưỡng quy định; tiến trình và một số đường mạng trên node vẫn có thể hoạt động.
2. Node A có thể chỉ bị phân vùng mạng và Pod cũ vẫn chạy. Hai bản sao cùng ghi có thể gây split-brain hoặc hỏng dữ liệu; cần xác minh quyền sở hữu, quorum và fencing.
3. Kiểm tra EndpointSlice và readiness, dataplane/CNI, route và NetworkPolicy, DNS nếu tên Service không phân giải, rồi kiểm tra kết nối và log ứng dụng từ đúng vùng client.

Khi vận hành một cluster, hãy xem lỗi một phần và mất kết nối là những trạng thái bình thường cần được dự liệu. Controller có thể khôi phục trạng thái mong muốn khi liên lạc trở lại, nhưng tính đúng đắn của hệ thống còn phụ thuộc vào timeout, retry, discovery, lưu trữ và cách ứng dụng bảo vệ dữ liệu trong lúc các thành phần chỉ nhìn thấy một phần hệ thống.
