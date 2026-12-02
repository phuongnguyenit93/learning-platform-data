# Dung lượng dự phòng cho các bản sao mới và phiên bản cũ

Trong một lần triển khai rolling update, phiên bản mới thường được tạo trước khi phiên bản cũ bị dừng. Trong một khoảng thời gian, cả hai phiên bản cùng tồn tại và cùng tiêu thụ CPU, bộ nhớ, kết nối mạng, dung lượng lưu trữ hoặc quota của nền tảng. Nếu cụm chỉ đủ tài nguyên cho số bản sao đang chạy bình thường, bộ điều phối có thể không tạo được bản sao mới; nếu dừng bản sao cũ quá sớm để lấy chỗ, dịch vụ có thể thiếu năng lực phục vụ.

Vì vậy, triển khai cần có kế hoạch sức chứa (capacity) cho toàn bộ giai đoạn chuyển tiếp. Nhóm phải tính tài nguyên của phiên bản cũ và mới khi chúng chồng lấn, giữ phần dự phòng cho tải tăng hoặc node lỗi, và xác định điều kiện để tăng, giữ hoặc giảm số bản sao. Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, đây là một phần của việc chọn chiến lược rollout và bảo đảm phiên bản mới có thể thay thế phiên bản cũ mà không làm suy giảm dịch vụ.

## 1. Vì sao rollout cần tài nguyên dự phòng?

Một dịch vụ có bốn bản sao đang phục vụ. Khi rolling update bắt đầu, bộ điều phối tạo một bản sao mới. Trong lúc bản sao mới khởi động và chờ readiness, bốn bản sao cũ vẫn có thể đang phục vụ. Khi bản sao mới sẵn sàng, một bản sao cũ mới được dừng. Vì thế, số bản sao và tài nguyên tiêu thụ có thể cao hơn trạng thái bình thường.

Nếu không có dung lượng dự phòng, có thể xảy ra:

- Pod hoặc instance mới ở trạng thái Pending vì không node nào còn đủ CPU hoặc memory theo yêu cầu.
- Bộ điều phối phải dừng instance cũ trước khi instance mới sẵn sàng, làm giảm capacity phục vụ.
- HPA muốn tăng replica khi tải tăng nhưng cluster không còn chỗ để schedule.
- Phiên bản mới có mức tiêu thụ tài nguyên cao hơn và làm các workload lân cận bị tranh chấp.
- Blue-Green cần chạy hai môi trường cùng lúc nhưng quota hoặc ngân sách không đáp ứng.
- Node lỗi trong thời gian rollout khiến phần dự phòng biến mất đúng lúc hệ thống cần nó nhất.

Capacity planning cho rollout không chỉ là tính số replica. Cần tính cả tài nguyên mỗi replica, tài nguyên hệ thống, quota, giới hạn topology, tải thực tế và thời gian mà hai phiên bản cùng hoạt động.

## 2. Phân biệt capacity bình thường và capacity trong giai đoạn chuyển tiếp

Giả sử dịch vụ có \(N\) replica ở trạng thái ổn định. Mỗi replica yêu cầu \(R\) CPU và \(M\) memory. Nếu triển khai theo cách tạo tối đa \(S\) replica mới trước khi loại replica cũ, nhu cầu tài nguyên tạm thời có thể gần bằng:

\[
CPU_{rollout} \approx (N+S)\times R
\]

\[
Memory_{rollout} \approx (N+S)\times M
\]

Đây là mô hình đơn giản khi mọi replica có cùng request tài nguyên. Thực tế cần cộng thêm tài nguyên của các workload khác, DaemonSet, hệ thống giám sát, sidecar, tiến trình nền và phần overhead của node.

Ví dụ, dịch vụ có 6 replica, mỗi replica request 500 millicore CPU và 768 MiB memory. Nếu rollout cho phép tạo thêm 2 replica, nhu cầu theo request trong giai đoạn chồng lấn là:

- CPU: \(8 \times 0.5 = 4\) CPU.
- Memory: \(8 \times 768 = 6144\) MiB, tương đương 6 GiB.

Đây chỉ là tài nguyên cho dịch vụ đó. Cluster còn phải có đủ allocatable capacity sau khi trừ tài nguyên hệ thống và các workload khác. Nếu phiên bản mới yêu cầu nhiều memory hơn phiên bản cũ, phải tính riêng từng nhóm thay vì nhân một giá trị chung.

## 3. Tính tài nguyên của hai phiên bản cùng tồn tại

Trong giai đoạn rollout, phiên bản cũ và mới có thể có request hoặc mức sử dụng khác nhau. Gọi:

- \(N_o\): số replica cũ còn chạy.
- \(R_o\): CPU request của một replica cũ.
- \(M_o\): memory request của một replica cũ.
- \(N_n\): số replica mới đã được tạo.
- \(R_n\): CPU request của một replica mới.
- \(M_n\): memory request của một replica mới.

Nhu cầu tài nguyên theo request trong giai đoạn chồng lấn:

\[
CPU_{overlap}=N_oR_o+N_nR_n
\]

\[
Memory_{overlap}=N_oM_o+N_nM_n
\]

Ví dụ, sáu replica cũ request 400m CPU và 700 MiB memory; hai replica mới request 600m CPU và 900 MiB memory:

| Nhóm | Số replica | CPU mỗi replica | Memory mỗi replica |
|---|---:|---:|---:|
| Phiên bản cũ | 6 | 400m | 700 MiB |
| Phiên bản mới | 2 | 600m | 900 MiB |
| Tổng trong giai đoạn chồng lấn | 8 | 3.6 CPU | 6.0 GiB |

Tổng CPU là \(6\times0.4+2\times0.6=3.6\) CPU. Tổng memory là \(6\times700+2\times900=6000\) MiB, xấp xỉ 5.86 GiB (có thể làm tròn khoảng 6 GiB).

Nhu cầu thực tế còn có thể cao hơn nếu hai phiên bản cùng tạo cache, tải model, mở connection pool hoặc chạy tác vụ migration. Một số workload tăng mức dùng memory trong startup trước khi ổn định. Cần đo đỉnh sử dụng khi khởi động và khi nhận traffic, không chỉ dựa trên mức trung bình lúc nhàn rỗi.

## 4. Request, limit và tài nguyên thực sự có thể dùng

Trong Kubernetes, CPU và memory request giúp scheduler quyết định Pod có thể được đặt lên node nào. CPU limit và memory limit đặt giới hạn sử dụng ở runtime theo cơ chế của container.

- **Request:** lượng tài nguyên được khai báo để scheduler tính khả năng đặt Pod và để một số cơ chế điều phối phân bổ tài nguyên.
- **Limit:** ngưỡng tối đa được áp dụng cho container. CPU có thể bị throttling khi vượt limit; memory vượt giới hạn có thể khiến container bị OOMKilled.
- **Usage:** lượng tài nguyên thực tế mà workload đang sử dụng tại một thời điểm.
- **Allocatable:** lượng tài nguyên node có thể cấp cho Pod sau khi trừ phần dành cho hệ điều hành, kubelet và các thành phần hệ thống.

Không nên cộng usage tức thời rồi kết luận cluster đủ sức chứa. Scheduler thường dựa trên request, trong khi runtime có thể bị áp lực do usage cao. Một node còn CPU usage thấp nhưng request đã chiếm hết allocatable có thể vẫn không nhận thêm Pod. Ngược lại, request quá thấp làm scheduler đặt quá nhiều Pod lên node, dẫn đến tranh chấp khi tải tăng.

Khi tính capacity rollout, cần kiểm tra cả hai phía:

1. Tổng request của Pod mới có thể được scheduler đặt vào cluster không?
2. Mức usage thực tế trong lúc startup và phục vụ có nằm trong năng lực CPU, memory, network và storage không?

Sidecar proxy, agent quan sát, init container và ephemeral storage cũng tiêu thụ tài nguyên. Cần tính theo cấu hình Pod thực tế thay vì chỉ nhìn container ứng dụng chính.

## 5. Capacity của cluster khác với tổng tài nguyên danh nghĩa

Một cluster có thể có tổng cộng 64 CPU và 128 GiB memory trên các node nhưng không thể đặt một Pod cần 8 CPU và 16 GiB nếu không node nào có đủ phần tài nguyên liên tục theo yêu cầu. Tổng tài nguyên danh nghĩa không phản ánh đầy đủ khả năng schedule.

Các yếu tố ảnh hưởng:

- **Allocatable trên từng node:** tài nguyên dành cho hệ điều hành và thành phần nền tảng đã bị trừ.
- **Phân mảnh:** tài nguyên còn lại nằm rải rác trên nhiều node, không đủ cho Pod lớn.
- **Taints và tolerations:** Pod không được phép chạy trên một số node.
- **Node selector và affinity:** Pod chỉ được đặt trên nhóm node phù hợp.
- **Topology spread và anti-affinity:** Pod cần phân tán theo node hoặc zone, làm giảm tập node có thể nhận Pod.
- **Persistent volume:** Pod có thể chờ volume hoặc bị ràng buộc với một zone.
- **Quota và limit range:** namespace hoặc project có thể hết quota dù cluster còn tài nguyên.
- **Priority và preemption:** Pod ưu tiên thấp có thể bị thu hồi để dành chỗ cho Pod ưu tiên cao nếu chính sách cho phép.

Do đó, capacity check cần kiểm tra cả tổng tài nguyên lẫn điều kiện placement. Một rollout có thể bị kẹt do thiếu memory trên node phù hợp dù dashboard tổng thể cho thấy còn nhiều memory ở nơi khác.

## 6. Rolling update: maxSurge và maxUnavailable

Trong Kubernetes Deployment, hai tham số thường dùng để kiểm soát rolling update là:

- **maxSurge:** số Pod bổ sung tối đa có thể tạo vượt số replica mong muốn trong quá trình cập nhật.
- **maxUnavailable:** số Pod tối đa được phép không sẵn sàng trong quá trình cập nhật so với số replica mong muốn.

Hai tham số này tạo ra sự cân bằng giữa tốc độ, capacity và mức độ sẵn sàng. Tăng maxSurge thường cần thêm tài nguyên tạm thời nhưng giúp giữ nhiều replica cũ phục vụ trong lúc bản mới khởi động. Tăng maxUnavailable có thể giảm nhu cầu chạy đồng thời hai phiên bản, nhưng làm giảm số replica sẵn sàng trong quá trình rollout.

Ví dụ với 6 replica:

| Cấu hình | Ý nghĩa vận hành |
|---|---|
| maxSurge = 2, maxUnavailable = 0 | Có thể tạo thêm tối đa 2 Pod mới; không chủ động giảm số Pod sẵn sàng dưới 6 trong điều kiện rollout bình thường |
| maxSurge = 1, maxUnavailable = 1 | Cho phép thêm 1 Pod và tối đa 1 Pod không sẵn sàng; cân bằng giữa tài nguyên bổ sung và capacity phục vụ |
| maxSurge = 0, maxUnavailable = 2 | Không tạo Pod vượt replica mong muốn; có thể dừng tối đa 2 Pod trong quá trình cập nhật, tiết kiệm tài nguyên nhưng giảm capacity |

Giá trị phần trăm được làm tròn theo quy tắc của Kubernetes: maxSurge làm tròn lên, maxUnavailable làm tròn xuống. Cần xem số Pod thực tế và hành vi controller khi cấu hình phần trăm.

Hai tham số không thể thay thế kiểm tra capacity. Nếu maxSurge yêu cầu thêm Pod nhưng không có node phù hợp, Pod mới sẽ Pending và rollout có thể đứng lại. Nếu maxUnavailable quá lớn, ứng dụng có thể thiếu capacity khi một số Pod còn lại gặp lỗi hoặc tải tăng.

## 7. PodDisruptionBudget và giới hạn gián đoạn

PodDisruptionBudget (PDB) quy định số Pod tối thiểu phải sẵn sàng hoặc số Pod tối đa có thể bị gián đoạn bởi các voluntary disruption thông qua Eviction API, chẳng hạn một số thao tác drain node.

PDB hữu ích khi bảo trì node hoặc thực hiện thao tác có chủ đích làm gián đoạn Pod. Tuy nhiên, cần phân biệt PDB với chiến lược rolling update của Deployment. Deployment controller sử dụng maxSurge và maxUnavailable để điều khiển rollout; PDB không phải cơ chế thay thế các tham số này và không trực tiếp giới hạn mọi lần thay Pod do workload controller thực hiện.

Ví dụ PDB yêu cầu tối thiểu 4 Pod sẵn sàng:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: order-api
spec:
  minAvailable: 4
  selector:
    matchLabels:
      app: order-api
~~~

Đây là cấu hình minh họa. Selector cần khớp chính xác Pod thuộc workload. Nếu số replica hiện tại chỉ là 4, PDB minAvailable bằng 4 có thể chặn thao tác eviction tự nguyện cho đến khi có Pod thay thế sẵn sàng. Điều đó bảo vệ capacity nhưng cũng có thể làm bảo trì node bị kẹt nếu cluster không có chỗ tạo Pod mới.

PDB không tạo thêm tài nguyên. Nó chỉ giới hạn một số loại gián đoạn; cluster vẫn cần capacity để tạo replica thay thế khi cần.

## 8. Headroom cho tải tăng và sự cố node

Phần tài nguyên chưa được phân bổ được gọi là headroom hoặc capacity headroom. Đây là phần dự phòng cho các tình huống như:

- Tạo replica mới trong rolling update.
- Tăng replica khi HPA phát hiện tải tăng.
- Một node hoặc zone bị lỗi.
- Workload tăng usage trong giờ cao điểm.
- Job định kỳ hoặc batch chạy trùng thời gian phát hành.
- Sidecar, agent hoặc thành phần nền tảng cần thêm tài nguyên.

Không nên dùng toàn bộ allocatable capacity cho workload ở trạng thái bình thường. Nếu cluster luôn ở sát giới hạn, chỉ một node lỗi hoặc một rollout nhỏ cũng có thể làm Pod không schedule được.

Một cách lập kế hoạch đơn giản:

\[
Capacity_{required}=Capacity_{steady}+Capacity_{surge}+Capacity_{failure}+Margin
\]

Trong đó:

- \(Capacity_{steady}\): tài nguyên cho workload đang chạy bình thường.
- \(Capacity_{surge}\): tài nguyên bổ sung trong rollout hoặc autoscaling.
- \(Capacity_{failure}\): phần cần thiết để chịu được số node hoặc zone lỗi theo mục tiêu.
- \(Margin\): dự phòng cho sai số đo, biến động tải và overhead.

Các thành phần phải được tính theo cùng đơn vị và theo từng loại tài nguyên. Không thể dùng CPU dư để bù memory thiếu; quota số Pod, IP hoặc volume cũng có thể trở thành giới hạn độc lập.

## 9. HPA và rollout có thể cùng cần tài nguyên

Horizontal Pod Autoscaler (HPA) điều chỉnh số replica theo metrics như CPU utilization hoặc custom metrics. Trong khi rollout đang tạo Pod mới, HPA có thể tăng desired replicas vì tải tăng. Khi đó, số Pod cần schedule có thể lớn hơn mức surge dự kiến ban đầu.

Ví dụ, dịch vụ đang có 6 replica. Rollout tạo thêm 2 Pod mới; đồng thời HPA tăng desired replicas lên 10 vì lưu lượng tăng. Bộ điều phối có thể phải quản lý nhiều Pod hơn con số 8 của kịch bản rollout tĩnh. Cần xem xét sự tương tác giữa desired replicas, maxSurge, autoscaling và capacity cluster.

Một số điểm cần kiểm tra:

- HPA dựa trên CPU utilization so với request; request sai lệch có thể làm quyết định scale không phù hợp.
- Startup CPU spike có thể khiến HPA tăng replica nếu metrics được tính ngay khi Pod mới khởi động.
- HPA có thể tiếp tục scale trong khi rollout đang diễn ra.
- Cluster Autoscaler có thể cần thời gian để thêm node; thời gian cấp node phải nằm trong cửa sổ rollout.
- Quota cloud, IP subnet hoặc giới hạn node pool có thể ngăn autoscaler mở rộng.

Nên kiểm thử kịch bản tải tăng đồng thời với rollout. Nếu capacity chỉ đủ khi HPA đứng yên, hệ thống vẫn có thể thiếu tài nguyên trong một đợt phát hành thực tế.

## 10. Blue-Green cần tính gần như hai môi trường

Blue-Green duy trì hai môi trường hoặc hai nhóm workload: một nhóm đang phục vụ, nhóm còn lại chạy phiên bản mới để kiểm tra trước khi chuyển traffic. Trong giai đoạn chồng lấn, nhu cầu tài nguyên có thể gần gấp đôi nếu hai nhóm có quy mô và cấu hình tương đương.

Ví dụ:

| Nhóm | Replica | CPU request mỗi replica | Memory request mỗi replica |
|---|---:|---:|---:|
| Blue | 8 | 500m | 1 GiB |
| Green | 8 | 500m | 1 GiB |
| Tổng | 16 | 8 CPU | 16 GiB |

Đây là mức request cho hai nhóm ứng dụng, chưa gồm hệ thống nền tảng, database, cache, gateway và phần dự phòng. Nếu Green cần chạy smoke test hoặc tải mô phỏng trước cutover, phải tính thêm usage phát sinh trong giai đoạn đó.

Lợi ích của Blue-Green là có thể chuyển traffic nhanh và giữ nhóm cũ làm đường quay lại. Đổi lại, nhóm cần ngân sách cho cả hai môi trường và phải xử lý dữ liệu dùng chung sao cho hai phiên bản cùng tồn tại an toàn. Nếu database hoặc queue chỉ đủ capacity cho một nhóm, việc nhân đôi application instance có thể chuyển điểm nghẽn sang dependency.

## 11. Canary cũng tạo ra phần tải chồng lấn

Canary chỉ chuyển một tỷ lệ traffic sang phiên bản mới, nhưng phiên bản mới vẫn cần được tạo và duy trì song song với phiên bản ổn định. Số replica canary không nhất thiết tỷ lệ thuận với phần trăm traffic.

Ví dụ, 5% traffic có thể vẫn cần ít nhất một hoặc hai replica để bảo đảm tính sẵn sàng và phân bố qua nhiều node. Một replica duy nhất có thể không đủ nếu request đến dồn dập hoặc instance gặp lỗi.

Khi lập capacity cho canary, cần tính:

- Số replica tối thiểu để canary có khả năng chịu lỗi.
- CPU và memory tăng trong lúc khởi động.
- Traffic thật được chuyển và tải synthetic test.
- Tài nguyên dùng chung như database connection, cache và message broker.
- Dung lượng để mở rộng canary nếu các chỉ số đạt yêu cầu.
- Khả năng giữ phiên bản cũ trong toàn bộ thời gian quan sát.

Không nên giảm capacity của phiên bản cũ ngay khi canary bắt đầu nhận traffic. Nếu phải rollback, nhóm cần đủ tài nguyên để chuyển tải về phiên bản ổn định mà không phải chờ scale-up.

## 12. Tính capacity cho dependency dùng chung

Hai phiên bản ứng dụng có thể cùng chạy nhưng cùng truy cập một database, cache, broker hoặc API bên ngoài. Các dependency này cũng cần headroom cho giai đoạn rollout.

Ví dụ, mỗi replica mở tối đa 20 database connections. Sáu replica cũ và hai replica mới có thể cần tối đa 160 connection, chưa tính job, công cụ quản trị và service khác. Nếu database chỉ cho phép 120 connection, rollout có thể làm cạn connection pool dù CPU và memory của cluster vẫn đủ.

Các tài nguyên dùng chung cần được tính riêng:

- **Database connections:** tổng pool tối đa của tất cả replica, migration và worker.
- **Cache:** memory cho cache mới, key namespace hoặc cache warm-up đồng thời.
- **Message broker:** consumer, channel, partition assignment và lượng message tồn đọng.
- **Network:** băng thông, số kết nối đồng thời, NAT gateway hoặc giới hạn file descriptor.
- **Storage:** volume, snapshot, image pull cache, log và dữ liệu tạm.
- **External API quota:** số request và giới hạn rate khi hai phiên bản cùng gọi.

Nếu version mới tăng kích thước pool hoặc tạo truy vấn nặng hơn, cần kiểm tra capacity dependency trước khi mở rộng traffic. Capacity của ứng dụng không thể tách rời capacity của toàn bộ đường xử lý.

## 13. Phân tán replica và khả năng chịu lỗi

Có đủ tổng CPU và memory vẫn chưa đủ nếu tất cả replica mới được đặt trên cùng một node hoặc zone. Một node lỗi có thể làm mất toàn bộ nhóm canary hoặc phần lớn capacity của dịch vụ.

Topology spread constraints và pod anti-affinity giúp phân tán replica theo node, zone hoặc miền lỗi. Tuy nhiên, càng nhiều ràng buộc phân tán thì tập node hợp lệ càng hẹp; Pod có thể Pending nếu không đủ node ở từng zone.

Khi thiết kế:

- Xác định số replica tối thiểu cần còn lại sau khi mất một node hoặc zone.
- Bảo đảm node pool ở các zone có đủ allocatable capacity.
- Tính cả Pod mới và cũ khi áp dụng anti-affinity.
- Kiểm tra topology spread khi một zone đã gần đầy.
- Tránh ràng buộc quá chặt khiến rollout không thể đặt Pod dù cluster còn tài nguyên ở nơi khác.

Một kế hoạch capacity nên nêu rõ failure scenario được hỗ trợ. Ví dụ, hệ thống cần tiếp tục phục vụ khi mất một node trong zone bất kỳ; hoặc phải giữ tối thiểu hai replica tại hai zone khác nhau. Không nên tuyên bố chịu lỗi đa vùng nếu cluster không có đủ tài nguyên để duy trì replica ở vùng còn lại.

## 14. Khi không đủ tài nguyên: lựa chọn có kiểm soát

Nếu cluster không đủ headroom, nhóm có thể điều chỉnh chiến lược nhưng cần hiểu đánh đổi:

| Lựa chọn | Lợi ích | Rủi ro hoặc điều kiện |
|---|---|---|
| Tăng node hoặc node pool | Bổ sung capacity trước rollout | Tốn chi phí và có thể cần thời gian cấp node |
| Giảm maxSurge | Giảm tài nguyên chồng lấn | Rollout chậm hơn |
| Tăng maxUnavailable | Giảm số replica phải chạy cùng lúc | Capacity phục vụ thấp hơn trong rollout |
| Triển khai theo nhóm nhỏ | Giới hạn phạm vi tài nguyên và rủi ro | Cần nhiều bước và thời gian quan sát |
| Giảm request đã khai báo | Có thể giúp scheduler đặt Pod | Chỉ làm khi số đo chứng minh request đang bị đặt quá cao; tránh overcommit nguy hiểm |
| Dời batch hoặc workload không thiết yếu | Giải phóng tài nguyên trong cửa sổ triển khai | Cần điều phối lịch và bảo đảm job không bị bỏ sót |
| Dùng node pool riêng | Cô lập workload và capacity | Có thể tạo tài nguyên nhàn rỗi và tăng chi phí |

Không nên giảm request hoặc limit chỉ để rollout vượt qua trạng thái Pending nếu chưa đo usage. Request quá thấp có thể làm nhiều workload bị đặt lên cùng node; limit memory quá thấp có thể gây OOMKilled sau khi nhận traffic.

Nếu phải dùng maxUnavailable lớn hơn, cần xác nhận số replica còn lại vẫn đủ phục vụ tải đỉnh và chịu được lỗi phát sinh. Thời gian rollout ngắn hơn không bù được việc làm dịch vụ thiếu capacity.

## 15. Ví dụ: tính sức chứa cho rolling update của order API

Một dịch vụ order API có 8 replica ổn định. Mỗi replica cũ request 500m CPU và 1 GiB memory. Phiên bản mới request 700m CPU và 1.2 GiB memory. Deployment cho phép maxSurge bằng 2 và maxUnavailable bằng 1.

Trong kịch bản có 8 replica cũ và 2 replica mới cùng tồn tại:

- CPU request: \(8\times0.5 + 2\times0.7 = 5.4\) CPU.
- Memory request: \(8\times1 + 2\times1.2 = 10.4\) GiB.

Nhóm cần xác nhận cluster còn ít nhất phần allocatable tương ứng ở các node phù hợp, sau khi tính các workload khác và overhead. Nếu muốn chịu lỗi một node, cần kiểm tra sau khi trừ capacity node đó vẫn có thể đặt và phục vụ số replica cần thiết.

Mỗi replica mở tối đa 15 database connections. Trong giai đoạn chồng lấn, ứng dụng có thể cần \(10\times15=150\) connection. Nếu database có giới hạn 180 connection và các service khác đã dùng 50, cấu hình này không an toàn. Nhóm cần giảm pool, tăng giới hạn database nếu phù hợp, hoặc điều chỉnh cách rollout trước khi phát hành.

Khi rollout bắt đầu, nhóm theo dõi Pod Pending, CPU throttling, memory working set, OOMKilled, database connection usage và request latency. Nếu hai Pod mới không schedule được, pipeline giữ nguyên các Pod cũ và dừng tiến trình rollout theo chính sách. Sau khi bổ sung capacity hoặc điều chỉnh kế hoạch đã được review, rollout mới được tiếp tục.

Ví dụ này cho thấy tài nguyên của ứng dụng và dependency phải được tính đồng thời. Cluster đủ CPU chưa chắc database đủ connection; database còn connection chưa chắc node có đủ memory để chạy replica mới.

## 16. Theo dõi capacity trong suốt rollout

Capacity planning không dừng ở bước lập kế hoạch. Trong khi rollout diễn ra, nhóm cần quan sát xem dự đoán có khớp với thực tế không.

Các tín hiệu nên theo dõi:

- Desired, current, ready và available replica theo từng phiên bản.
- Pod Pending và lý do scheduler không đặt được Pod.
- CPU request, usage và throttling.
- Memory request, working set, limit và OOM event.
- Node allocatable còn lại theo từng node và zone.
- Số lần autoscaler yêu cầu thêm node và thời gian node sẵn sàng.
- Namespace quota, số Pod, IP, volume và giới hạn API.
- Database connection, cache memory, broker consumer và external API quota.
- Request rate, latency và error rate khi số replica cũ giảm dần.

Nếu capacity giảm dưới ngưỡng dự phòng, pipeline có thể tạm dừng rollout để giữ số replica ổn định. Việc tự động tiếp tục chỉ nên xảy ra khi điều kiện capacity và readiness đã được xác nhận lại.

Nên gắn metrics với version hoặc release ID để biết nhóm replica nào tạo ra tải. Nếu chỉ xem tổng CPU toàn cluster, nhóm có thể không nhận ra phiên bản mới đang tiêu thụ nhiều tài nguyên hơn phiên bản cũ.

## 17. Checklist chuẩn bị capacity cho rollout

Trước khi triển khai, nhóm có thể rà soát:

- [ ] Số replica cũ, replica mới và mức surge tối đa đã được tính.
- [ ] CPU, memory, storage và tài nguyên phụ trợ của hai phiên bản đã được cộng trong giai đoạn chồng lấn.
- [ ] Request và limit phản ánh mức sử dụng thực tế, kể cả startup spike.
- [ ] Node allocatable, phân mảnh và điều kiện placement đã được kiểm tra.
- [ ] Namespace quota, IP, volume, registry pull và giới hạn cloud còn đủ.
- [ ] maxSurge và maxUnavailable phù hợp với headroom và yêu cầu sẵn sàng.
- [ ] PDB được cấu hình cho voluntary disruption và không bị nhầm là cơ chế thay thế rollout strategy.
- [ ] HPA, Cluster Autoscaler và tải tăng đồng thời đã được xem xét.
- [ ] Blue-Green hoặc Canary có đủ tài nguyên để giữ phiên bản ổn định trong cửa sổ rollback.
- [ ] Database connections, cache, broker, network và quota của dịch vụ ngoài đủ cho hai phiên bản.
- [ ] Replica được phân tán theo node hoặc zone theo mục tiêu chịu lỗi.
- [ ] Có ngưỡng dừng rollout khi Pod Pending, thiếu headroom hoặc dependency gần cạn tài nguyên.
- [ ] Metrics theo version và release ID sẵn sàng để theo dõi trong quá trình thay thế.

Triển khai an toàn cần đủ sức chứa cho cả trạng thái bình thường lẫn giai đoạn chuyển tiếp. Khi phiên bản cũ và mới cùng chạy, tài nguyên ứng dụng, dependency và hạ tầng đều có thể tăng. Tính trước surge, giữ headroom cho lỗi và tải đột biến, chọn maxSurge/maxUnavailable phù hợp và theo dõi capacity theo từng phiên bản giúp rollout tiến triển mà vẫn duy trì năng lực phục vụ.
