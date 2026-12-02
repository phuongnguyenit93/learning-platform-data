# Quan hệ giữa số bản sao, mức sẵn sàng và mức gián đoạn cho phép

Số bản sao (replicas), mức sẵn sàng (availability) và mức gián đoạn cho phép (disruption budget) quyết định một ứng dụng có thể tiếp tục phục vụ khi một instance bị lỗi hoặc khi nhóm vận hành cần triển khai, bảo trì và thay thế hạ tầng. Ba yếu tố này liên quan chặt chẽ nhưng không thể thay thế cho nhau. Có nhiều replica không tự bảo đảm dịch vụ luôn sẵn sàng; một replica được đánh dấu Ready cũng chưa chắc đủ năng lực xử lý tải; và một disruption budget hợp lý chỉ phát huy tác dụng khi hệ thống có đủ tài nguyên dự phòng.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nội dung này giúp xác định số instance cần chạy, số instance có thể tạm thời mất đi trong một đợt thay đổi và cách giới hạn gián đoạn trong quá trình rollout. Thiết kế cần xét đồng thời năng lực xử lý, phân bố failure domain, readiness, chiến lược cập nhật, quorum của hệ thống có trạng thái và tốc độ bổ sung tài nguyên.

## 1. Phân biệt desired replicas, running replicas và available replicas

Replica là một bản thực thi của workload, chẳng hạn một pod, container, VM hoặc process. Trong hệ thống điều phối, cần phân biệt các trạng thái:

- **Desired replicas:** số bản sao mà cấu hình mong muốn yêu cầu.
- **Current/running replicas:** số bản sao đã được tạo và đang chạy.
- **Ready replicas:** số bản sao vượt qua readiness check và có thể nhận công việc mới.
- **Available replicas:** số bản sao được bộ điều phối xem là sẵn sàng theo điều kiện availability của workload; một số nền tảng còn yêu cầu Ready liên tục trong một khoảng thời gian.
- **Serving capacity:** năng lực thực tế mà các bản sao sẵn sàng có thể cung cấp dưới tải hiện tại.

Ví dụ, Deployment mong muốn có 5 replica. Bộ điều phối đã tạo đủ 5 pod, nhưng một pod đang khởi động và một pod chưa vượt qua readiness. Khi đó số pod đang chạy có thể là 5, nhưng chỉ có 3 pod sẵn sàng nhận traffic.

Không nên dùng trạng thái Running làm đại diện cho availability. Một process có thể đang chạy nhưng chưa kết nối được database, chưa nạp cấu hình hoặc đang trong giai đoạn drain. Readiness là tín hiệu quan trọng để định tuyến, còn số replica available cho biết mức dự phòng hiện có theo cách bộ điều phối đánh giá.

## 2. Số replica ảnh hưởng đến khả năng chịu lỗi như thế nào?

Với một dịch vụ stateless, nhiều replica có thể cùng xử lý yêu cầu. Khi một replica lỗi hoặc được đưa ra khỏi lưu lượng để bảo trì, các replica còn lại tiếp tục phục vụ. Tuy nhiên, số replica cần thiết phụ thuộc vào tải và năng lực của từng replica.

Một mô hình đơn giản:

- \(N\): số replica mong muốn.
- \(f\): số replica tạm thời không sẵn sàng.
- \(C\): năng lực xử lý an toàn của một replica.
- \(L\): tổng tải cần phục vụ.

Năng lực còn lại có thể ước lượng là:

\[
C_{\text{remaining}} = (N-f)\times C
\]

Để giữ dư địa vận hành, tải thực tế nên thấp hơn năng lực còn lại một khoảng phù hợp. Nếu hệ thống chỉ vừa đủ xử lý tải khi tất cả replica đều hoạt động, việc mất một replica có thể làm các replica còn lại quá tải, tăng latency và gây lỗi dây chuyền.

Ví dụ: dịch vụ có 5 replica, mỗi replica có năng lực an toàn khoảng 80 request/giây. Khi một replica tạm ngừng, năng lực còn lại ước tính là 320 request/giây. Nếu tải đỉnh là 250 request/giây, hệ thống vẫn còn dư địa. Nếu tải đỉnh là 310 request/giây, hệ thống gần giới hạn và cần kiểm tra thêm biến động tải, CPU, bộ nhớ, kết nối database và độ trễ.

Năng lực thực tế không luôn tuyến tính theo số replica. Các bản sao có thể cùng tranh chấp database, cache, network hoặc quota bên ngoài. Tăng replica có thể không làm throughput tăng tương ứng nếu bottleneck nằm ở một dịch vụ dùng chung.

## 3. Availability không chỉ là số lượng replica

Availability mô tả khả năng hệ thống cung cấp chức năng cần thiết trong một khoảng thời gian. Trong vận hành ứng dụng, số replica Ready là một tín hiệu hữu ích, nhưng không phải thước đo duy nhất.

Một dịch vụ có 4 replica Ready vẫn có thể không đáp ứng yêu cầu nếu:

- Tất cả replica cùng mất kết nối đến database.
- Load balancer không định tuyến được traffic đến các endpoint.
- Các replica còn lại không đủ capacity để xử lý tải.
- Một dependency bắt buộc bị lỗi.
- Phiên bản mới trả lỗi nghiệp vụ dù health endpoint vẫn thành công.
- Tất cả replica nằm trong cùng một failure domain và domain đó gặp sự cố.

Nên xác định availability theo mục tiêu dịch vụ (SLO), ví dụ tỷ lệ request thành công, latency trong ngưỡng và khả năng hoàn thành giao dịch quan trọng. Replica availability là một chỉ số vận hành để giải thích và bảo vệ SLO.

Cần phân biệt **instance availability** với **service availability**. Một instance có thể không sẵn sàng trong khi service vẫn hoạt động bình thường nhờ các instance khác. Ngược lại, mọi instance có thể báo Ready nhưng service vẫn không phục vụ được do lỗi định tuyến hoặc dependency chung.

## 4. Xác định mức gián đoạn cho phép

Disruption là sự giảm tạm thời số workload có thể phục vụ hoặc sự gián đoạn một phần năng lực. Một disruption budget quy định mức gián đoạn có thể chấp nhận trong một phạm vi và thời điểm nhất định.

Có thể biểu diễn bằng hai cách phổ biến:

- **minAvailable:** số replica tối thiểu cần tiếp tục available.
- **maxUnavailable:** số replica tối đa được phép unavailable.

Nếu có \(N\) replica và yêu cầu tối thiểu \(M\) replica available, mức unavailable tối đa theo phép tính đơn giản là:

\[
U_{\max}=N-M
\]

Ví dụ, dịch vụ có 6 replica và cần tối thiểu 5 replica available. Mức unavailable cho phép là 1. Nếu hai replica cùng mất, hệ thống đã vượt mức gián đoạn được đặt ra.

Disruption budget nên được chọn dựa trên:

- Tải đỉnh và năng lực còn lại khi mất một hoặc nhiều replica.
- SLO và mức lỗi người dùng có thể chấp nhận.
- Thời gian khởi động và thay thế một replica.
- Mức độ độc lập giữa các replica.
- Phân bố replica trên node và zone.
- Khả năng khôi phục khi một replica không thể thay thế ngay.
- Yêu cầu quorum hoặc consistency của hệ thống có trạng thái.

Không nên chọn budget chỉ dựa trên mong muốn bảo trì nhanh. Cho phép quá nhiều replica unavailable có thể làm dịch vụ mất capacity; cho phép quá ít có thể khiến node drain hoặc nâng cấp cluster bị trì hoãn. Mức phù hợp phải cân bằng tính sẵn sàng với khả năng hoàn tất bảo trì.

## 5. Disruption budget và rolling update là hai cơ chế khác nhau

Trong Kubernetes, Deployment có chiến lược RollingUpdate với hai tham số quan trọng:

- **maxUnavailable:** số pod tối đa có thể unavailable trong quá trình rollout.
- **maxSurge:** số pod có thể được tạo vượt trên desired replicas trong quá trình rollout.

Hai tham số này điều khiển cách Deployment thay pod cũ bằng pod mới. Chúng không đồng nghĩa với PodDisruptionBudget (PDB).

PDB giới hạn một số hành động gây gián đoạn tự nguyện thông qua Eviction API, chẳng hạn thao tác drain node. PDB giúp bảo vệ mức available khi thực hiện các hoạt động bảo trì sử dụng cơ chế eviction.

Điểm cần nhớ: PDB không phải cơ chế giới hạn RollingUpdate của Deployment hoặc StatefulSet. Bộ điều khiển workload dùng chiến lược rollout riêng của nó. Vì vậy, cần cấu hình cả rollout strategy và PDB nếu muốn quản lý đồng thời việc cập nhật ứng dụng và bảo trì node.

Một ví dụ:

- Deployment có 6 replica.
- RollingUpdate đặt maxUnavailable là 1 và maxSurge là 1.
- Trong rollout, controller có thể tạo thêm tối đa một pod vượt số mong muốn và giảm tối đa một pod unavailable theo chiến lược.
- PDB có thể đặt minAvailable là 5 để giới hạn eviction tự nguyện khi node được drain.

Các giá trị thực tế còn phụ thuộc readiness, thời gian khởi động, minReadySeconds, quota và năng lực scheduler. Cần xem trạng thái rollout và PDB sau khi áp dụng, không chỉ dựa vào con số trong manifest.

## 6. PDB bảo vệ các gián đoạn tự nguyện

PodDisruptionBudget là tài nguyên Kubernetes dùng để chỉ định số pod tối thiểu cần available hoặc số pod tối đa có thể bị gián đoạn do các hành động tự nguyện được quản lý qua Eviction API.

Ví dụ:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: api-pdb
spec:
  minAvailable: 5
  selector:
    matchLabels:
      app: api
~~~

Nếu PDB chọn đúng nhóm pod của một ứng dụng có 6 replica và minAvailable bằng 5, một eviction tự nguyện thường chỉ được chấp nhận khi vẫn giữ đủ số pod available theo budget. Khi một pod khác đang lỗi hoặc chưa Ready, thao tác drain có thể bị chặn cho đến khi availability phục hồi.

PDB không ngăn được mọi sự cố:

- Node hoặc máy chủ có thể hỏng đột ngột.
- Zone có thể mất kết nối hoặc mất điện.
- Process có thể crash.
- Pod có thể bị OOMKilled.
- Network partition có thể làm replica không thể phục vụ.
- Một thao tác xóa cưỡng bức hoặc cơ chế không dùng Eviction API có thể không tuân theo budget.

Các sự cố ngoài ý muốn vẫn làm giảm availability và được tính vào trạng thái budget, nhưng PDB không thể ngăn chúng xảy ra. Vì vậy, PDB là cơ chế bảo vệ cho một số thao tác tự nguyện, không phải bảo đảm uptime.

Cần bảo đảm selector của PDB chỉ chọn đúng workload dự định. Selector quá rộng có thể làm bảo trì nhiều dịch vụ bị chặn; selector quá hẹp có thể bỏ sót pod cần bảo vệ.

## 7. Phân bố replica trên node và zone

Sáu replica không tạo ra sáu đơn vị dự phòng độc lập nếu tất cả cùng chạy trên một node hoặc một zone. Khi node hoặc zone đó gặp sự cố, nhiều replica có thể mất cùng lúc.

Cần phân bố workload theo failure domain:

- **Node:** tránh đặt mọi replica trên cùng một máy.
- **Availability zone:** phân bố replica qua nhiều zone nếu kiến trúc và dữ liệu cho phép.
- **Rack hoặc fault domain:** với hạ tầng tại chỗ, xem xét nguồn điện, switch và rack.
- **Region:** chỉ dùng nhiều region khi yêu cầu phục hồi và consistency hỗ trợ mô hình đó.

Kubernetes cung cấp topology spread constraints và pod anti-affinity để hướng scheduler phân bố pod. Ví dụ cấu hình cần chọn topology key, selector và whenUnsatisfiable phù hợp với số node/zone hiện có. Nếu cluster chỉ có một zone, khai báo spread theo zone không tạo ra dự phòng zone thật.

Phân bố đều cũng cần đi cùng capacity. Nếu một zone mất, các zone còn lại phải đủ tài nguyên để chạy replica cần thiết. Không nên đặt tất cả replica đúng bằng capacity tối đa của từng zone rồi giả định hệ thống có thể dồn workload sang zone khác khi xảy ra sự cố.

## 8. Quorum của hệ thống có trạng thái

Với database phân tán, consensus cluster hoặc hệ thống lưu trữ có replication, số replica cần xét thêm quorum. Quorum là số thành viên tối thiểu cần tham gia để một thao tác hoặc quyết định được chấp nhận theo giao thức.

Trong mô hình majority quorum đơn giản với \(N\) thành viên, số phiếu cần thiết thường là:

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

Ví dụ:

| Số thành viên | Majority quorum | Số thành viên có thể mất mà vẫn còn majority |
|---:|---:|---:|
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Đây là mô hình majority đơn giản; từng hệ thống có quy tắc voting, learner, witness, read quorum và write quorum riêng. Số replica đang chạy cũng không đồng nghĩa số thành viên có quyền bỏ phiếu.

Khi bảo trì một cluster có quorum, không được dừng nhiều thành viên đến mức phần còn lại không thể đạt quorum. Nếu cluster 3 thành viên cần 2 phiếu, việc dừng đồng thời 2 thành viên có thể làm mất khả năng commit. Sau khi một thành viên đã rời cluster, cần xác minh thành viên thay thế đã đồng bộ và tham gia quorum trước khi tiếp tục dừng thành viên tiếp theo.

Đối với hệ thống có leader, cần xem xét thêm quá trình bầu leader, thời gian failover, replication lag và nguy cơ split-brain. Không áp dụng công thức majority một cách máy móc cho mọi database hoặc hệ thống phân tán.

## 9. Capacity headroom khi rollout và bảo trì

Để thay một replica mà vẫn giữ availability, hệ thống thường cần tài nguyên trống để khởi chạy bản thay thế trước khi dừng bản cũ. Đây là capacity headroom.

Ví dụ, Deployment có 6 replica và maxSurge là 1. Scheduler cần có đủ CPU, memory, quota và network capacity để tạo pod thứ bảy trong giai đoạn chuyển tiếp. Nếu cluster đã hết tài nguyên, pod mới có thể Pending; rollout không tiến triển dù image và cấu hình hợp lệ.

Cần tính đến:

- CPU và memory requests/limits.
- Số pod tối đa trên node và quota của namespace.
- IP address, volume và storage quota.
- Giới hạn kết nối đến database và dịch vụ phụ trợ.
- Load balancer target hoặc endpoint quota.
- Tốc độ scale của node autoscaler.
- Thời gian pull image và khởi động.
- Tài nguyên cần thiết khi chạy song song hai phiên bản.

Autoscaler có thể bổ sung node, nhưng quá trình cấp máy, khởi tạo node và đăng ký vào cluster cần thời gian. Nếu rollout deadline ngắn hơn thời gian scale, controller có thể báo không tiến triển. Nên giữ headroom hoặc đặt lịch rollout theo khả năng cấp tài nguyên thực tế.

## 10. Ví dụ tính số replica và disruption budget

Giả sử một API có các yêu cầu:

- Tải đỉnh cần 300 request/giây.
- Một replica có năng lực an toàn 75 request/giây.
- Hệ thống cần tiếp tục phục vụ khi mất một replica.
- Nhóm muốn rollout với tối đa một replica unavailable.

Bốn replica chỉ cung cấp năng lực danh nghĩa 300 request/giây khi tất cả đều khỏe. Khi mất một replica, năng lực còn lại chỉ khoảng 225 request/giây, thấp hơn tải đỉnh. Vì vậy, bốn replica không đáp ứng yêu cầu chịu mất một replica trong điều kiện tải đã nêu.

Năm replica có năng lực danh nghĩa 375 request/giây. Khi mất một replica, năng lực còn lại 300 request/giây. Đây là mức vừa đủ theo giả định, chưa có nhiều dư địa cho biến động tải hoặc bottleneck chung. Nhóm có thể chọn 6 replica để có thêm headroom và đặt mức available tối thiểu là 5 trong giai đoạn bảo trì.

Cần tiếp tục xác minh:

1. Sáu replica có được phân bố qua các node và zone độc lập không?
2. Database và các dependency có chịu được tải tăng trên năm replica còn lại không?
3. maxUnavailable và maxSurge có cho rollout tiến triển trong quota hiện tại không?
4. PDB có cho phép node drain theo lịch bảo trì không?
5. Readiness có loại instance chưa khởi tạo xong khỏi traffic không?
6. Sau khi thay thế một replica, replica mới có đồng bộ dữ liệu hoặc tham gia quorum nếu cần không?

Kết quả tính capacity là điểm khởi đầu. Kiểm thử tải và diễn tập mất một node/zone mới cho thấy hệ thống có thực sự duy trì được mức phục vụ yêu cầu hay không.

## 11. Phối hợp rollout, node drain và bảo trì

Rollout ứng dụng và bảo trì hạ tầng có thể diễn ra đồng thời. Nếu cả hai cùng làm giảm replica available, tổng mức gián đoạn có thể vượt budget dù từng thao tác riêng lẻ có vẻ an toàn.

Một lịch bảo trì nên:

- Tránh chạy rollout lớn cùng lúc với node drain hoặc nâng cấp cluster.
- Giới hạn số node được drain đồng thời.
- Chờ pod mới Ready và available trước khi tiếp tục.
- Kiểm tra PDB trước khi bắt đầu bảo trì.
- Xác minh capacity ở các node/zone còn lại.
- Dừng thao tác nếu availability giảm dưới ngưỡng hoặc latency/error rate tăng.
- Có kế hoạch khôi phục node hoặc hoãn bảo trì nếu budget không cho phép eviction.

Nếu PDB làm drain bị chặn, không nên tùy tiện hạ minAvailable chỉ để ép bảo trì hoàn tất. Trước tiên xác định pod nào chưa Ready, selector có đúng không, workload có đủ replica không và cluster có đủ capacity không. Thay đổi budget cần dựa trên đánh giá tác động và thời điểm có thể chấp nhận gián đoạn.

## 12. Autoscaling không thay thế replica floor và disruption budget

Horizontal Pod Autoscaler (HPA) có thể tăng hoặc giảm số replica theo CPU, memory hoặc metric tùy chỉnh. Tuy nhiên, autoscaling phản ứng theo metric và chu kỳ quan sát; nó không bảo đảm bổ sung replica đủ nhanh để thay thế một instance vừa mất.

Cần thiết lập:

- minReplicas đủ để duy trì baseline và mức chịu lỗi mong muốn.
- maxReplicas phù hợp quota và capacity của cluster.
- Scaling behavior để tránh scale up/down dao động.
- Resource requests phản ánh đúng nhu cầu để HPA tính toán.
- Headroom và node autoscaler đủ nhanh để cấp tài nguyên.
- Disruption budget dựa trên số replica thực tế và yêu cầu dịch vụ.

Nếu HPA giảm replica trong lúc node drain, hai hoạt động có thể cùng làm giảm capacity. Cần kiểm soát scale down behavior và tránh lịch bảo trì trùng thời điểm giảm tải hoặc rollout. PDB có thể hạn chế một số eviction tự nguyện, nhưng không thay thế việc thiết kế minReplicas và rollout strategy.

## 13. Những tình huống cấu hình sai thường gặp

**Đặt maxUnavailable quá cao:** rollout có thể đồng thời loại quá nhiều replica, khiến capacity không đủ hoặc mất quorum.

**Đặt maxUnavailable bằng 0 nhưng không có maxSurge:** rollout có thể không tiến triển nếu không có cách tạo replica mới trước khi dừng replica cũ, tùy strategy và tài nguyên.

**Đặt PDB minAvailable bằng desired replicas:** không có pod nào có thể bị eviction tự nguyện trong điều kiện bình thường. Node drain có thể bị chặn cho đến khi budget hoặc replica count thay đổi.

**Đặt PDB maxUnavailable quá lớn:** node drain có thể evict nhiều pod hơn mức dịch vụ chịu được.

**Tập trung replica vào một zone:** số lượng replica nhìn có vẻ đủ nhưng một sự cố zone có thể làm mất toàn bộ năng lực.

**Không có capacity cho maxSurge:** pod mới Pending, rollout kéo dài và node drain không hoàn tất.

**Readiness quá dễ:** pod chưa thực sự phục vụ được vẫn được tính available và có thể nhận traffic.

**Readiness quá khắt khe:** replica bị loại khỏi traffic khi một dependency tùy chọn gặp lỗi, làm giảm capacity toàn hệ thống.

**Quorum không được tính đến:** nhiều thành viên bị dừng cùng lúc khiến database hoặc consensus cluster mất khả năng commit.

## 14. Theo dõi availability và disruption trong vận hành

Cần theo dõi cả trạng thái workload, capacity và trải nghiệm người dùng:

- Desired, current, ready và available replicas.
- Số pod unavailable và thời gian ở trạng thái NotReady.
- Số lần restart, OOMKilled và lỗi scheduling.
- PDB disruptions allowed và eviction bị từ chối.
- Deployment progress, rollout duration và số replica surge.
- CPU, memory, network và storage utilization.
- Request rate, error rate, latency p95/p99 và saturation.
- Queue lag hoặc backlog nếu workload xử lý bất đồng bộ.
- Replication lag, quorum membership và leader changes với hệ thống có trạng thái.
- Phân bố replica theo node, zone và failure domain.

Cảnh báo nên tập trung vào tình trạng ảnh hưởng dịch vụ: available replicas dưới ngưỡng, PDB không còn disruption allowed trong thời gian dài, rollout không tiến triển, nhiều pod Pending hoặc latency/error rate vượt SLO. Một lần pod restart đơn lẻ có thể không phải sự cố nghiêm trọng nếu hệ thống tự phục hồi và service availability không bị ảnh hưởng.

## 15. Checklist trước khi rollout hoặc bảo trì

Trước khi thay đổi:

- [ ] Desired replicas đủ để đáp ứng tải bình thường và tải khi mất replica.
- [ ] Đã phân biệt running, Ready, available và serving capacity.
- [ ] Replica được phân bố qua các node/zone phù hợp với yêu cầu chịu lỗi.
- [ ] maxUnavailable và maxSurge phù hợp với chiến lược rollout.
- [ ] PDB bảo vệ đúng workload và đúng mức gián đoạn tự nguyện.
- [ ] Đã xác minh PDB không bị nhầm là cơ chế điều khiển rolling update.
- [ ] Hệ thống có trạng thái đã tính quorum và số thành viên có quyền bỏ phiếu.
- [ ] Cluster còn capacity cho surge, scheduling và thay thế node.
- [ ] HPA min/max và scale down behavior phù hợp với maintenance window.
- [ ] Readiness và startup probes phản ánh đúng khả năng phục vụ.
- [ ] Có lịch tránh rollout đồng thời với node drain hoặc thay đổi hạ tầng lớn.

Trong khi thực hiện:

- [ ] Theo dõi available replicas và capacity còn lại.
- [ ] Chỉ tiếp tục drain khi workload thay thế đã Ready/available.
- [ ] Dừng nếu error rate, latency hoặc queue lag vượt ngưỡng.
- [ ] Không hạ disruption budget chỉ để vượt qua một thao tác bị chặn mà chưa hiểu nguyên nhân.
- [ ] Với cluster quorum, xác minh thành viên thay thế đã đồng bộ trước khi dừng thành viên tiếp theo.

Sau thay đổi:

- [ ] Desired và available replicas trở về trạng thái mong muốn.
- [ ] Traffic được phục vụ bởi đúng revision.
- [ ] PDB và rollout không còn báo trạng thái bất thường.
- [ ] Quorum, replication lag và leader state ổn định.
- [ ] Capacity còn đủ cho tải đỉnh và một failure dự kiến.
- [ ] SLO và các luồng nghiệp vụ quan trọng đã được xác minh.

## Kết luận

Số replica xác định mức thực thi dự phòng, availability cho biết năng lực thực sự sẵn sàng phục vụ, còn disruption budget giới hạn mức gián đoạn có thể chấp nhận trong một số thao tác có kiểm soát. Thiết kế đúng cần tính capacity khi mất replica, phân bố qua failure domain, cấu hình rollout và PDB theo đúng vai trò, giữ quorum cho hệ thống có trạng thái và dự trữ tài nguyên cho surge. Khi phối hợp các yếu tố này với readiness, autoscaling và telemetry, nhóm có thể triển khai và bảo trì mà vẫn duy trì mức phục vụ phù hợp với SLO.
