# Kiểm tra sức chứa, hạn mức và khả năng tạo bản sao bổ sung

## 1. Vì sao phải kiểm tra capacity trước khi triển khai?

Một lần triển khai có thể cần chạy đồng thời phiên bản cũ và phiên bản mới. Trong rolling deployment, hệ thống thường tạo bản sao mới trước khi dừng bản sao cũ để duy trì khả năng phục vụ. Vì vậy, tài nguyên cần thiết trong thời gian chuyển tiếp có thể lớn hơn mức sử dụng ổn định sau khi rollout kết thúc.

Kiểm tra sức chứa (capacity check) là quá trình xác định môi trường có đủ tài nguyên để thực hiện thay đổi theo kế hoạch hay không. Kiểm tra hạn mức (quota check) xác định tài nguyên được phép sử dụng theo chính sách của cụm, namespace, tài khoản cloud hoặc dịch vụ. Kiểm tra khả năng tạo bản sao bổ sung (scale-out readiness check) xác minh nền tảng thực sự có thể tạo, lập lịch, khởi chạy và đưa thêm replica vào phục vụ.

Ba việc này liên quan nhưng trả lời những câu hỏi khác nhau:

- **Capacity:** hệ thống còn bao nhiêu CPU, bộ nhớ, lưu trữ, địa chỉ mạng và năng lực xử lý?
- **Quota:** phạm vi triển khai được phép dùng tối đa bao nhiêu tài nguyên hoặc đối tượng?
- **Scale-out readiness:** khi yêu cầu thêm replica, tài nguyên có thể được cấp ở đúng nơi, đúng thời điểm và đáp ứng các ràng buộc vận hành không?

Ví dụ, một API đang chạy 12 replica và dự kiến triển khai phiên bản mới với tối đa 3 replica bổ sung trong giai đoạn rolling update. Tổng số replica tạm thời có thể đạt 15. Nếu cụm chỉ đủ tài nguyên cho 12 replica, rollout có thể bị kẹt dù hệ thống hiện tại vẫn khỏe. Nếu cụm còn CPU và RAM nhưng namespace đã hết quota, yêu cầu tạo Pod vẫn có thể bị từ chối. Nếu quota còn nhưng không node nào có đủ tài nguyên phù hợp hoặc subnet hết địa chỉ IP, replica mới vẫn không thể khởi chạy.

Kiểm tra trước triển khai cần đánh giá cả trạng thái hiện tại, nhu cầu phát sinh trong lúc chuyển tiếp và mức dự phòng sau khi thay đổi. Mục tiêu là phát hiện giới hạn trước khi bắt đầu thay đổi production, tránh tình trạng một phần phiên bản mới đã được tạo nhưng không đủ năng lực để hoàn tất rollout.

## 2. Phân biệt mức sử dụng, tài nguyên khả dụng và headroom

Không nên đánh giá capacity chỉ bằng cách nhìn phần trăm CPU hoặc RAM đang sử dụng. Các nền tảng có thể cấp phát tài nguyên theo request, reservation, quota hoặc giới hạn cứng. Một máy chủ có CPU còn nhàn rỗi vẫn có thể không nhận thêm workload nếu phần tài nguyên được khai báo hoặc phân bổ đã hết.

Các khái niệm cần phân biệt:

| Khái niệm | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| Usage | Tài nguyên đang được workload sử dụng tại thời điểm đo | CPU/RAM thực tế đang tiêu thụ bao nhiêu? |
| Requested/reserved | Tài nguyên workload yêu cầu hoặc đã được giữ chỗ | Nền tảng đã cam kết bao nhiêu tài nguyên? |
| Allocatable | Phần tài nguyên host/cụm có thể cấp cho workload sau khi trừ phần dành cho hệ thống | Có thể lập lịch thêm workload trên các node nào? |
| Limit | Mức sử dụng tối đa được áp dụng cho workload hoặc nhóm workload | Workload có thể dùng tối đa bao nhiêu? |
| Quota | Tổng mức tài nguyên hoặc số đối tượng được phép dùng trong một phạm vi | Namespace hoặc tài khoản còn quyền tạo thêm bao nhiêu? |
| Headroom | Phần năng lực còn dư sau khi tính nhu cầu hiện tại và các nghĩa vụ đã cam kết | Còn đủ khoảng trống cho rollout và biến động tải không? |

Với nền tảng điều phối container, scheduler thường dựa trên resource request và allocatable của node để quyết định có thể đặt Pod hay không. CPU và RAM thực tế đang dùng thấp hơn request không nhất thiết làm Pod mới được lập lịch nếu tổng request đã chiếm hết allocatable. Ngược lại, nếu khai báo request quá thấp so với nhu cầu thực tế, scheduler có thể xếp quá nhiều workload lên cùng node; sau đó các workload cạnh tranh tài nguyên và gây throttling, memory pressure hoặc eviction.

Headroom cần được tính cho đúng phạm vi. Có thể xem xét theo từng node, pool, cluster, namespace, vùng triển khai và từng loại tài nguyên. Tổng capacity của cả cụm có thể đủ nhưng capacity tại một node pool cụ thể lại thiếu. Một workload cần GPU hoặc đĩa nhanh không thể sử dụng phần CPU/RAM trống ở node không có loại tài nguyên đó.

### Công thức ước lượng nhu cầu

Với một workload có N replica, mỗi replica yêu cầu R đơn vị tài nguyên, nhu cầu khai báo cơ bản là:

\[
D_{\text{base}} = N \times R
\]

Nếu rollout có thể tạo thêm S replica đồng thời, nhu cầu tạm thời là:

\[
D_{\text{rollout}} = (N + S) \times R
\]

Headroom sau khi tính các workload khác có thể ước lượng:

\[
H = C_{\text{allocatable}} - D_{\text{current}} - D_{\text{rollout-extra}}
\]

Trong đó, C là capacity có thể cấp phát, Dcurrent là tổng request hoặc reservation hiện tại trong phạm vi đang xét, còn Drollout-extra là phần tài nguyên tăng thêm do rollout. Với nhiều loại tài nguyên, phải tính riêng CPU, RAM, storage, IP và các quota liên quan.

Công thức này là phép sàng lọc ban đầu. Nó không chứng minh việc lập lịch sẽ thành công, vì còn phụ thuộc phân bố tài nguyên theo node, affinity, topology, thiết bị đặc biệt và các ràng buộc khác.

## 3. Tính nhu cầu trong thời gian rollout

Nhu cầu triển khai không chỉ bằng số replica cuối cùng. Cần đọc chiến lược rollout và tính số bản sao cũ, mới có thể cùng tồn tại.

Với rolling update, các tham số như số replica tối đa được tạo thêm (max surge) và số replica có thể tạm thời không sẵn sàng (max unavailable) quyết định hình dạng chuyển tiếp. Nếu cấu hình cho phép tạo thêm 25% trên 12 replica, nền tảng có thể cần chỗ cho 3 replica mới ngoài 12 replica hiện tại. Nếu chiến lược yêu cầu tạo toàn bộ nhóm mới trước khi loại bỏ nhóm cũ, nhu cầu tạm thời có thể gần gấp đôi.

| Chiến lược | Nhu cầu capacity thường gặp | Điểm cần kiểm tra |
|---|---|---|
| Rolling update | Cũ và mới cùng tồn tại theo max surge và max unavailable | Số replica tăng tối đa, readiness và khả năng lập lịch từng batch |
| Blue-green | Hai nhóm môi trường hoặc phiên bản có thể cùng chạy | Capacity cho nhóm xanh mới trong khi nhóm xanh cũ vẫn phục vụ |
| Canary | Một nhóm nhỏ phiên bản mới chạy song song với nhóm ổn định | Capacity cho canary, traffic thử và khả năng tăng tỷ lệ |
| Recreate | Dừng nhóm cũ rồi tạo nhóm mới | Có thể cần ít capacity đồng thời hơn nhưng có khoảng gián đoạn |
| Scale-out trước rollout | Tăng năng lực hạ tầng hoặc replica nền trước khi phát hành | Thời gian cấp node, quota cloud và thời gian warm-up |

Không nên chọn batch size chỉ dựa trên số replica. Một batch nhỏ có thể vẫn cần nhiều RAM nếu mỗi replica nặng; một batch lớn có thể tạo áp lực lên registry, mạng, database và hệ thống khởi tạo. Ngoài tài nguyên ứng dụng, cần tính tải phát sinh khi nhiều replica cùng tải image, khởi tạo cache, chạy migration hoặc mở connection pool.

### Ví dụ tính toán

Một dịch vụ có 12 replica. Mỗi replica khai báo request 500 millicore CPU và 1 GiB RAM. Cấu hình rolling update cho phép thêm tối đa 3 replica trong thời gian chuyển tiếp.

| Thành phần | CPU request | RAM request |
|---|---:|---:|
| 12 replica hiện tại | 6 CPU | 12 GiB |
| 3 replica surge | 1,5 CPU | 3 GiB |
| Tổng nhu cầu ứng dụng trong rollout | 7,5 CPU | 15 GiB |

Giả sử sau khi trừ các workload khác, node pool còn 9 CPU và 18 GiB allocatable. Về tổng lượng, rollout có thể có headroom khoảng 1,5 CPU và 3 GiB. Tuy nhiên, nhóm vẫn phải kiểm tra từng node có thể nhận các Pod theo kích thước request, topology và giới hạn Pod hay không. Nếu bốn node còn trống lần lượt 0,3 CPU, 0,35 CPU, 0,4 CPU và 0,45 CPU, tổng CPU là 1,5 nhưng không node nào đủ request 0,5 CPU cho một replica. Tương tự, RAM có thể bị phân mảnh theo node.

Ví dụ cho thấy tổng capacity là điều kiện cần, còn khả năng đặt workload theo từng node là điều kiện thực tế để tạo replica.

## 4. Kiểm tra CPU, bộ nhớ và tài nguyên hệ thống

### CPU

CPU cần được xem ở cả mức usage và mức request/reservation. Kiểm tra:

- Tổng CPU allocatable của node pool và phần đã được request.
- CPU usage, throttling và thời gian chờ CPU trong giờ cao điểm.
- Nhu cầu CPU khi ứng dụng khởi động, tải cache hoặc chạy tác vụ nền.
- CPU dành cho hệ điều hành, daemon, agent bảo mật và agent giám sát.
- Các ràng buộc CPU architecture hoặc instruction set nếu workload có yêu cầu đặc biệt.

Một replica mới có thể dùng CPU cao hơn bình thường trong vài phút đầu do JIT compilation, warm-up, tải dữ liệu hoặc tạo cache. Nếu chỉ dựa vào mức usage trung bình thấp, nhóm có thể đánh giá thiếu nhu cầu khởi động.

### Bộ nhớ

RAM cần được đánh giá theo working set, request, limit và đỉnh sử dụng. Kiểm tra:

- Tổng memory request/reservation và allocatable.
- Peak memory, xu hướng tăng theo thời gian và giới hạn container/VM.
- Memory pressure, swap, OOM kill và eviction.
- Bộ nhớ tạm thời trong giai đoạn startup hoặc migration.
- Phần bộ nhớ dành cho hệ điều hành và các daemon trên node.

Nếu limit quá thấp, replica mới có thể bị OOM kill trong lúc warm-up. Nếu request quá thấp, scheduler có thể đặt quá nhiều replica lên một node dù tổng RAM thực tế có vẻ đủ ở thời điểm đo. Nên dùng dữ liệu peak trong khoảng thời gian đại diện, thay vì chỉ lấy một snapshot.

### Disk và I/O

Dung lượng đĩa trống không phản ánh đầy đủ khả năng lưu trữ. Cần kiểm tra:

- Dung lượng filesystem, volume và ephemeral storage.
- IOPS, throughput, latency và giới hạn của storage class.
- Dung lượng image cache, log, file tạm và dữ liệu khởi tạo.
- Số volume có thể attach trên mỗi node hoặc mỗi vùng.
- Khả năng mở rộng volume và thời gian cấp phát.
- Dung lượng cần cho snapshot, backup hoặc dữ liệu tạm trong migration.

Nhiều replica mới cùng tải image lớn hoặc cùng khởi tạo dữ liệu có thể tạo đợt I/O burst. Một volume có đủ dung lượng nhưng đạt giới hạn IOPS vẫn khiến startup và readiness chậm.

### Tài nguyên khác

Một số workload phụ thuộc tài nguyên không thể quy đổi thành CPU/RAM:

- GPU, FPGA hoặc thiết bị chuyên dụng.
- Huge pages, local SSD hoặc loại storage cụ thể.
- Số file descriptor, process/thread và giới hạn kernel.
- Băng thông mạng, connection tracking hoặc số socket.
- License seat hoặc số phiên đồng thời của phần mềm thương mại.

Cần xác định các tài nguyên đặc thù này từ yêu cầu ứng dụng và cấu hình nền tảng. Nếu một replica cần thiết bị chuyên dụng, phải xác minh còn thiết bị có thể cấp ở đúng node pool.

## 5. Kiểm tra quota và hạn mức

Quota là giới hạn được áp dụng theo một phạm vi quản lý. Quota có thể được đặt ở namespace, project, tài khoản cloud, subscription, region, cluster hoặc dịch vụ cụ thể. Quota thường có hai dạng:

- **Quota tài nguyên:** CPU, RAM, storage, số IP, số volume, số load balancer hoặc số node.
- **Quota số lượng:** số Pod, VM, service, volume, public IP, request API hoặc tài nguyên có thể tạo.

Trong Kubernetes, ResourceQuota có thể giới hạn tổng requests/limits hoặc số lượng đối tượng trong namespace. LimitRange có thể đặt mặc định hay giới hạn request và limit cho từng container hoặc Pod. ResourceQuota và LimitRange có vai trò khác nhau: một bên giới hạn tổng mức sử dụng trong phạm vi, bên kia quy định giá trị hoặc khoảng cho từng đối tượng. Việc còn quota không bảo đảm Pod được scheduler đặt thành công; node vẫn cần có allocatable và đáp ứng ràng buộc.

Ở cloud, quota có thể giới hạn số VM theo loại máy, số vCPU, dung lượng volume, số địa chỉ IP hoặc số load balancer trong một region. Một tài khoản có thể còn quota tổng nhưng hết quota cho một loại instance cụ thể. Một dịch vụ quản lý có thể còn capacity nhưng quota API hoặc rate limit của tài khoản lại chặn yêu cầu tạo mới.

### Quy trình kiểm tra quota

1. Xác định mọi phạm vi quota liên quan: account, project, region, cluster, namespace và dịch vụ phụ thuộc.
2. Lấy giá trị quota hiện tại và mức đã sử dụng từ API hoặc bảng điều khiển của nền tảng.
3. Tính phần tăng thêm theo số replica, cấu hình tài nguyên và chiến lược rollout.
4. Cộng thêm nhu cầu của các thay đổi đã được phê duyệt hoặc đang chờ thực hiện trong cùng thời gian.
5. Kiểm tra giới hạn cứng, rate limit, quota theo loại tài nguyên và chính sách tổ chức.
6. Xác nhận quota đủ cho cả rollout và hoạt động vận hành bình thường sau đó.
7. Nếu thiếu, yêu cầu tăng quota hoặc điều chỉnh kế hoạch trước khi bắt đầu.

Không nên chỉ kiểm tra quota vào thời điểm lập kế hoạch rồi giả định nó sẽ giữ nguyên. Một nhóm khác có thể tạo tài nguyên trong cùng project trước khi pipeline triển khai chạy. Với thay đổi quan trọng, nên kiểm tra lại ngay trước khi cấp phát và xử lý xung đột bằng lock hoặc reservation nếu nền tảng hỗ trợ.

## 6. Kiểm tra khả năng lập lịch và phân bố replica

Có đủ tổng CPU và RAM vẫn chưa chắc có thể tạo replica. Scheduler cần tìm node đáp ứng tất cả ràng buộc của Pod hoặc workload.

Các yếu tố thường ảnh hưởng:

- **Node selector và affinity:** Pod chỉ được đặt trên node có nhãn hoặc thuộc nhóm phù hợp.
- **Taint và toleration:** node có thể từ chối workload không có toleration tương ứng.
- **Pod anti-affinity:** replica cần được phân tán, có thể không đặt thêm được nếu các node phù hợp đã có bản sao khác.
- **Topology spread constraints:** yêu cầu phân bố đều qua zone, rack hoặc hostname.
- **Pod capacity:** node có thể đã đạt giới hạn số Pod dù CPU và RAM còn trống.
- **Thiết bị đặc biệt:** GPU, local storage hoặc kiến trúc CPU cụ thể có thể chỉ có ở một số node.
- **Persistent volume:** volume cần được cấp phát, attach và tương thích topology của node.
- **Node health:** node NotReady, cordoned hoặc đang bảo trì không thể nhận workload như bình thường.

Cần kiểm tra capacity theo từng pool và miền lỗi. Nếu ứng dụng yêu cầu ít nhất một replica ở mỗi zone, việc một zone hết tài nguyên có thể khiến rollout không đạt chính sách phân bố. Nếu tất cả node phù hợp đã bị cordon để bảo trì, tổng capacity toàn cụm không còn ý nghĩa với workload đó.

### Pod disruption và rollout

PodDisruptionBudget (PDB) giúp giới hạn số Pod có thể bị gián đoạn đồng thời trong một số hoạt động disruption tự nguyện. PDB không tạo thêm capacity và không bảo đảm rollout có thể hoàn tất. Cần xem PDB cùng với max surge, max unavailable, số replica sẵn sàng và tài nguyên thực tế. Cấu hình quá chặt có thể làm thao tác drain hoặc thay node bị chặn; cấu hình quá lỏng có thể làm giảm số bản sao sẵn sàng trong lúc bảo trì.

Với VM hoặc máy vật lý, các khái niệm tương đương gồm host placement policy, anti-affinity, fault domain, reservation, maintenance mode và giới hạn số VM trên host. Nhóm cần kiểm tra nơi đặt tài nguyên mới và khả năng phân tán qua miền lỗi, thay vì chỉ nhìn tổng số CPU của cụm.

## 7. Capacity của mạng, IP và dịch vụ phụ thuộc

Replica mới cần nhiều hơn một vị trí chạy. Chúng có thể cần địa chỉ IP, DNS, kết nối load balancer, quyền truy cập registry và kết nối tới database hoặc message broker.

Các điểm cần kiểm tra:

- Dải IP hoặc Pod CIDR còn đủ địa chỉ cho số replica dự kiến và nhu cầu tăng trưởng.
- Subnet còn địa chỉ IP khả dụng sau khi trừ địa chỉ dành riêng.
- CNI, overlay network, route table và security policy cho phép tạo endpoint mới.
- Load balancer hoặc ingress còn quota backend/target và khả năng đăng ký endpoint.
- DNS có thể cập nhật record hoặc service discovery khi số endpoint thay đổi.
- Network policy, firewall và connection tracking không chặn luồng từ replica mới.
- Băng thông và số kết nối đồng thời đủ cho tải sau khi scale-out.

Ngoài mạng, cần tính capacity của dependency. Nếu tăng từ 12 lên 15 replica, mỗi replica mở tối đa 40 kết nối database, connection pool tiềm năng tăng từ 480 lên 600. Database có thể hết giới hạn connection trước khi CPU hoặc RAM của cluster đạt ngưỡng. Message broker, cache, API bên ngoài, license server và hệ thống xác thực cũng có thể có quota hoặc giới hạn kết nối.

Scale-out chỉ tăng năng lực của tầng ứng dụng nếu các tầng phụ thuộc có thể tiếp nhận tải tăng thêm. Một ứng dụng có thể tạo thêm replica thành công nhưng làm database quá tải do tất cả replica mở connection đồng thời. Vì vậy, capacity check cần tính tải lan truyền đến dependency, connection pool, rate limit và giới hạn dịch vụ bên ngoài.

## 8. Autoscaling và thời gian để có capacity mới

Autoscaling có thể bổ sung replica hoặc node khi nhu cầu tăng, nhưng không phải lúc nào cũng đáp ứng ngay. Cần phân biệt:

- **Horizontal Pod Autoscaler (HPA):** thay đổi số replica dựa trên metric như CPU, memory hoặc metric tùy chỉnh.
- **Vertical Pod Autoscaler (VPA):** đề xuất hoặc điều chỉnh request/limit của container theo cấu hình và chế độ hỗ trợ.
- **Cluster/node autoscaler:** bổ sung hoặc thu nhỏ node để đáp ứng workload chưa thể lập lịch.
- **Cloud autoscaling group:** tạo hoặc loại bỏ VM theo chính sách của nhóm máy.

Autoscaler có thể cần thời gian để phát hiện tải, gọi API cloud, cấp máy, boot hệ điều hành, cài agent, kết nối cluster, tải image và đạt trạng thái Ready. Nếu quota cloud đã hết hoặc region thiếu loại máy phù hợp, node autoscaler không thể tạo thêm capacity.

Trước triển khai, cần xác minh:

- Autoscaler đang bật và theo dõi đúng node pool.
- Min/max replica và min/max node không chặn quy mô dự kiến.
- Metric source hoạt động và không bị trễ hoặc thiếu dữ liệu.
- Node template có đúng loại máy, disk, network và service identity.
- Quota cloud đủ cho node mới và các tài nguyên liên quan.
- Thời gian cấp node ngắn hơn hoặc được tính vào rollout timeout.
- Có capacity dự phòng sẵn nếu rollout không thể chờ autoscaler.
- Scale-down không xóa node đang giữ workload quan trọng hoặc volume cần thiết.

Không nên dùng autoscaling như một lời hứa rằng capacity sẽ luôn có sẵn. Với một lần phát hành có thời hạn chặt, nên có headroom sẵn hoặc thực hiện bước scale-up trước, chờ node Ready và xác minh rồi mới bắt đầu rollout.

## 9. Diễn tập scale-out và xác minh thực tế

Báo cáo quota và metric là cần thiết nhưng có thể không phát hiện mọi ràng buộc. Một phép thử tạo replica có kiểm soát giúp xác minh toàn bộ chuỗi từ API đến runtime.

Có thể thực hiện diễn tập ở staging hoặc trên một workload thử nghiệm tương đương:

1. Dùng cùng class tài nguyên, affinity, toleration, volume và network policy như workload production.
2. Yêu cầu tạo thêm số replica tương đương batch hoặc surge dự kiến.
3. Xác minh scheduler đặt được replica lên các node/zone phù hợp.
4. Kiểm tra image pull, secret mount, volume attach, IP assignment và đăng ký với service discovery.
5. Chờ startup và readiness, kiểm tra kết nối đến dependency.
6. Tạo tải thử phù hợp để xác nhận CPU, RAM, I/O và connection pool có headroom.
7. Đo thời gian từ lúc yêu cầu scale-out đến lúc replica sẵn sàng.
8. Thu thập sự kiện scheduler, log, metric và lỗi quota.
9. Thu hồi workload thử và xác minh tài nguyên được giải phóng theo dự kiến.

Nếu không thể tạo thử trên production, có thể dùng dry-run, policy validation, mô phỏng scheduler hoặc staging tương đương. Tuy nhiên, dry-run chỉ xác minh được những điều mà công cụ có thể kiểm tra tĩnh; nó không chứng minh quota thực tế, capacity theo node hay khả năng kéo image và kết nối dependency tại thời điểm phát hành.

Không nên tạo tải hoặc replica thử nghiệm vượt quá phạm vi đã phê duyệt. Mục đích là xác minh khả năng cấp phát, không gây áp lực lên dịch vụ thật. Kết quả diễn tập cần được ghi cùng thời điểm, môi trường, cấu hình và số lượng replica để người đánh giá biết điều kiện nào đã được thử.

## 10. Tiêu chí chặn triển khai và phương án xử lý

Một capacity check cần đưa ra quyết định rõ ràng: đủ điều kiện, đủ điều kiện có giới hạn, hoặc không đủ điều kiện.

| Kết quả | Điều kiện ví dụ | Hành động |
|---|---|---|
| PASS | Headroom và quota đủ; node placement, mạng và dependency đáp ứng | Cho phép bước triển khai tiếp theo |
| PASS WITH LIMITS | Chỉ đủ capacity cho batch nhỏ hơn hoặc một vùng triển khai | Điều chỉnh batch, surge hoặc lịch phát hành và xác minh lại |
| BLOCKED | Hết quota, thiếu node phù hợp, thiếu IP hoặc dependency không thể nhận tải | Dừng trước thay đổi; bổ sung capacity hoặc xử lý giới hạn |
| UNKNOWN | Thiếu dữ liệu, metric cũ, quota API không truy cập được hoặc chưa rõ ràng buộc | Thu thập bằng chứng; không coi UNKNOWN là PASS |

Các ngưỡng chặn nên được định nghĩa trước. Ví dụ, không bắt đầu rollout nếu capacity dự kiến sau surge vượt allocatable, quota còn lại thấp hơn nhu cầu, database connection headroom không đủ hoặc một zone bắt buộc không có vị trí đặt replica.

Khi thiếu capacity, có thể:

- Tăng node pool hoặc VM group sau khi xác minh quota và thời gian cấp phát.
- Yêu cầu tăng quota cloud hoặc quota namespace.
- Giảm batch size hoặc max surge để giảm nhu cầu đồng thời.
- Dời rollout sang thời điểm tải thấp nếu điều kiện nghiệp vụ cho phép.
- Chọn node pool hoặc zone khác nếu kiến trúc và chính sách cho phép.
- Giảm request sai lệch sau khi đo lại workload, qua quy trình review.
- Tối ưu image, startup, connection pool hoặc tài nguyên tiêu thụ.
- Tạm dừng các workload thử nghiệm hoặc tác vụ không thiết yếu theo chính sách.

Không nên hạ request/limit chỉ để vượt qua quota mà không có dữ liệu đo đạc. Request quá thấp làm scheduler đánh giá sai nhu cầu; limit quá thấp có thể gây throttling hoặc OOM. Điều chỉnh tài nguyên phải dựa trên profile thực tế, peak load và yêu cầu hiệu năng.

## 11. Ví dụ kiểm tra trước khi rollout một dịch vụ

Một nhóm chuẩn bị cập nhật dịch vụ inventory-api đang chạy 8 replica. Trong rolling update, số replica đích vẫn là 8 và cấu hình cho phép thêm tối đa 2 replica mới trước khi thay các bản cũ. Mỗi replica yêu cầu 1 CPU và 2 GiB RAM, đồng thời có thể mở tối đa 30 kết nối database.

Nhóm kiểm tra các phạm vi sau:

| Hạng mục | Nhu cầu tăng thêm | Kết quả cần xác minh |
|---|---:|---|
| CPU request | 2 CPU | Node pool còn ít nhất 2 CPU allocatable có thể đặt theo topology |
| RAM request | 4 GiB | Có đủ RAM trên node phù hợp, tính cả overhead |
| Pod count | 2 Pod | Namespace và cluster còn quota Pod |
| Database connections | Tối đa 60 kết nối | Database còn connection headroom sau khi tính workload khác |
| Pod IP | 2 địa chỉ | CNI/subnet còn IP và policy cho phép |
| Load balancer targets | 2 endpoint | Backend quota và health check còn khả năng nhận endpoint |
| Image storage/network | 2 lần pull hoặc cache hit | Node có dung lượng, registry truy cập được và băng thông phù hợp |

Giả sử CPU và RAM tổng của node pool còn đủ nhưng cả hai node có nhãn phù hợp đều đã đạt giới hạn Pod. Kết quả capacity tổng có thể là đủ, nhưng scale-out readiness phải là BLOCKED vì scheduler không có vị trí đặt replica. Nhóm có thể bổ sung node vào pool, điều chỉnh chính sách placement sau review hoặc giảm số replica surge nếu rollout vẫn bảo đảm mức sẵn sàng.

Nếu quota database chỉ còn 40 kết nối trong khi nhu cầu tăng tối đa là 60, cần xử lý connection pool hoặc tăng capacity database trước khi rollout. Tạo được Pod không đồng nghĩa dịch vụ mới có thể phục vụ ổn định nếu dependency bị quá tải.

Khi mọi kiểm tra đạt, nhóm triển khai hai replica theo batch, chờ readiness, xác minh API và database, sau đó mới tiếp tục thay các replica cũ. Trong suốt quá trình, dashboard theo dõi số replica, tài nguyên, connection count, lỗi và độ trễ so với baseline.

## 12. Checklist kiểm tra capacity trước triển khai

**Phạm vi và nhu cầu:**

- [ ] Xác định môi trường, cluster, namespace, node pool, region và dependency liên quan.
- [ ] Ghi số replica hiện tại, số replica đích, max surge và max unavailable.
- [ ] Tính nhu cầu CPU, RAM, disk, I/O và tài nguyên đặc thù cho giai đoạn chuyển tiếp.
- [ ] Tính nhu cầu của workload khác và các thay đổi đã được lên lịch trong cùng thời gian.
- [ ] Dùng peak hoặc dữ liệu đại diện cho giờ cao điểm, startup và warm-up.

**Capacity và quota:**

- [ ] Đối chiếu usage, requests/reservations, limits và allocatable.
- [ ] Xác minh capacity theo từng node pool, node, zone hoặc fault domain.
- [ ] Kiểm tra quota tài nguyên và quota số lượng ở mọi phạm vi liên quan.
- [ ] Kiểm tra giới hạn Pod, VM, volume, IP, load balancer và API rate limit.
- [ ] Xác nhận quota còn lại đủ cho nhu cầu tăng thêm và phần dự phòng.

**Khả năng tạo replica:**

- [ ] Node placement đáp ứng selector, affinity, taint/toleration và topology spread.
- [ ] Còn số slot Pod và địa chỉ IP cần thiết.
- [ ] Image registry, secret manager và volume có thể truy cập từ node đích.
- [ ] Storage có đủ dung lượng, IOPS, throughput và khả năng attach.
- [ ] Load balancer, DNS và service discovery có thể nhận endpoint mới.
- [ ] Dependency như database, cache, broker và API ngoài còn connection/rate headroom.

**Autoscaling và diễn tập:**

- [ ] Autoscaler có min/max phù hợp, metric hoạt động và quota cloud còn đủ.
- [ ] Thời gian cấp node và warm-up nằm trong rollout timeout.
- [ ] Có headroom sẵn hoặc kế hoạch scale-up trước khi phát hành.
- [ ] Đã thử tạo replica tương đương ở môi trường phù hợp hoặc ghi rõ giới hạn của phép kiểm tra.
- [ ] Đã thu thập bằng chứng scheduler, quota, metric, readiness và thời gian scale-out.

**Quyết định phát hành:**

- [ ] Có ngưỡng PASS, PASS WITH LIMITS, BLOCKED và UNKNOWN.
- [ ] Có batch size và max surge phù hợp với headroom.
- [ ] Có người chịu trách nhiệm xử lý quota hoặc capacity thiếu.
- [ ] Không hạ request/limit nếu chưa có dữ liệu đo và review.
- [ ] Kết quả kiểm tra được lưu cùng change record và thời điểm đo.
- [ ] Kiểm tra lại capacity và quota ngay trước khi bắt đầu nếu có thể phát sinh thay đổi đồng thời.

Capacity check đáng tin cậy phải chứng minh được cả tài nguyên tổng, hạn mức được cấp và khả năng đặt workload trên hạ tầng thực tế. Khi tính nhu cầu của giai đoạn surge, kiểm tra dependency và diễn tập tạo replica trước khi phát hành, nhóm vận hành có thể phát hiện sớm điểm nghẽn và chọn quy mô rollout phù hợp. Điều này giúp phiên bản mới có đủ chỗ để khởi chạy, đạt readiness và nhận lưu lượng mà không làm cạn tài nguyên của hệ thống đang phục vụ.
