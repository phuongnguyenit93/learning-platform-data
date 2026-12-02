# Phân biệt gián đoạn có kế hoạch với sự cố ngoài dự kiến

Một dịch vụ có thể ngừng phục vụ vì đội vận hành chủ động bảo trì node, nâng cấp cluster hoặc triển khai phiên bản mới. Dịch vụ cũng có thể bị gián đoạn do mất điện, lỗi phần cứng, node mất kết nối, tiến trình crash hoặc một phụ thuộc quan trọng gặp sự cố. Hai nhóm tình huống này cần cách chuẩn bị và xử lý khác nhau.

**Gián đoạn có kế hoạch** là thay đổi chủ động mà đội vận hành có thể sắp xếp thời điểm, kiểm tra điều kiện trước khi thực hiện và giới hạn số workload bị ảnh hưởng. **Sự cố ngoài dự kiến** xảy ra khi một thành phần mất khả năng hoạt động mà không có quy trình chuyển đổi được chuẩn bị đầy đủ. Kubernetes cung cấp một số cơ chế giảm tác động của cả hai nhóm, nhưng không thể bảo đảm dịch vụ luôn sẵn sàng chỉ bằng cách khai báo nhiều replica.

Để thiết kế tính sẵn sàng, cần kết hợp số replica, phân bố qua failure domain, readiness, PodDisruptionBudget, chiến lược rollout, khả năng chịu lỗi của ứng dụng và năng lực phục hồi dữ liệu.

## 1. Availability và các loại gián đoạn

Availability (tính sẵn sàng) mô tả tỷ lệ thời gian hoặc tỷ lệ yêu cầu mà dịch vụ có thể đáp ứng theo tiêu chí đã xác định. Một Pod `Running` chưa đủ để kết luận dịch vụ sẵn sàng; người dùng cần truy cập được endpoint và hoàn tất chức năng quan trọng.

Một cách tính đơn giản theo thời gian:

\[
Availability = \frac{T_{total} - T_{downtime}}{T_{total}} \times 100\%
\]

Trong vận hành thực tế, SLI có thể dựa trên tỷ lệ request thành công, latency hoặc một hành trình nghiệp vụ, thay vì chỉ đo thời gian Pod tồn tại.

| Nhóm gián đoạn | Ví dụ | Khả năng chuẩn bị trước | Cơ chế kiểm soát chính |
| --- | --- | --- | --- |
| Có kế hoạch (voluntary) | Drain node để bảo trì, nâng cấp node, eviction có chủ đích | Có thể chọn thời điểm, kiểm tra capacity và giới hạn số Pod bị gián đoạn | PodDisruptionBudget, cordon/drain, replica, topology spread, quy trình bảo trì |
| Ngoài dự kiến (involuntary) | Mất điện, lỗi phần cứng, kernel panic, node/network failure, process crash | Không thể chọn thời điểm hoặc bảo đảm thời gian cảnh báo | Redundancy, failure-domain spread, replication, health checks, failover và backup |

Một số thao tác có chủ đích như thay đổi Deployment template tạo ra rollout do controller quản lý. Đây là gián đoạn được điều phối theo chiến lược của workload; PDB không phải cơ chế điều khiển rollout của Deployment hoặc StatefulSet. Các controller dùng cấu hình rollout riêng của chúng.

## 2. Gián đoạn có kế hoạch (voluntary disruption)

Gián đoạn có kế hoạch thường xuất phát từ một hành động vận hành hoặc thay đổi hệ thống. Vì có thể dự đoán, đội vận hành có thể kiểm tra trạng thái dịch vụ, bảo đảm đủ replica thay thế và dừng thao tác khi điều kiện an toàn không còn.

Các tình huống thường gặp:

- Bảo trì hoặc thay thế worker node.
- Nâng cấp hệ điều hành, kernel hoặc container runtime trên node.
- Nâng cấp Kubernetes hoặc thành phần mạng/lưu trữ.
- Di chuyển workload khỏi node cần bảo trì.
- Evict Pod để cân bằng lại workload theo một policy.
- Một số thao tác quản trị dùng Kubernetes Eviction API.

Mục tiêu không phải là cấm mọi gián đoạn. Mục tiêu là giới hạn số replica bị ảnh hưởng tại cùng thời điểm và giữ đủ năng lực phục vụ trong khi thao tác diễn ra.

### 2.1. Cordon: ngăn Pod mới được lập lịch lên node

`kubectl cordon` đánh dấu node là không schedulable. Scheduler sẽ không chọn node đó cho Pod mới, nhưng các Pod đang chạy vẫn tiếp tục hoạt động.

```bash
kubectl cordon worker-01
kubectl get nodes
```

Cordon là bước chuẩn bị cho bảo trì. Nó không tự di chuyển hoặc kết thúc Pod hiện có, cũng không bảo đảm node còn lại đủ tài nguyên để nhận workload.

### 2.2. Drain: evict workload khỏi node

`kubectl drain` yêu cầu đưa các Pod phù hợp ra khỏi node để node có thể được bảo trì. Drain thường cordon node và dùng Eviction API để evict Pod, nhờ vậy PodDisruptionBudget có thể kiểm soát số gián đoạn tự nguyện được phép.

```bash
kubectl drain worker-01 --ignore-daemonsets
```

Lệnh trên chỉ là ví dụ; trước khi chạy cần kiểm tra Pod trên node, DaemonSet, Pod không thuộc controller, local storage, PDB và capacity của các node còn lại. `--ignore-daemonsets` bỏ qua Pod do DaemonSet quản lý vì drain không xóa các Pod này theo cách thông thường.

Khi Pod thuộc Deployment hoặc StatefulSet bị evict, controller có thể tạo Pod thay thế. Pod mới được scheduler đặt lên node phù hợp và phải đạt readiness trước khi nhận traffic. Với StatefulSet, volume attach, ordinal, replication và quorum có thể làm quá trình thay thế lâu hơn.

### 2.3. PodDisruptionBudget bảo vệ điều gì?

PodDisruptionBudget (PDB) đặt giới hạn số Pod được phép bị gián đoạn tự nguyện trong một nhóm Pod. PDB thường được Eviction API kiểm tra khi thao tác như drain yêu cầu evict Pod.

PDB có thể khai báo bằng `minAvailable` hoặc `maxUnavailable`:

- `minAvailable`: số lượng hoặc tỷ lệ Pod tối thiểu cần duy trì ở trạng thái healthy.
- `maxUnavailable`: số lượng hoặc tỷ lệ Pod tối đa được phép không healthy do disruption.

Ví dụ một dịch vụ có ba replica, cần giữ ít nhất hai Pod healthy trong quá trình bảo trì:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: order-api-pdb
  namespace: production
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: order-api
```

PDB này cho phép tối đa một Pod bị voluntary disruption tại một thời điểm khi cả ba Pod đều healthy. Nếu chỉ còn hai Pod healthy, ngân sách disruption có thể về 0 và drain phải chờ cho tới khi có Pod phục hồi hoặc người vận hành thay đổi kế hoạch.

Có thể biểu diễn theo `maxUnavailable`:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: worker-pdb
  namespace: production
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: worker
```

Không khai báo đồng thời `minAvailable` và `maxUnavailable` trong cùng một PDB. Selector phải khớp đúng tập Pod cần bảo vệ; selector sai hoặc quá rộng có thể làm PDB không bảo vệ workload dự kiến hoặc vô tình gộp nhiều nhóm ứng dụng.

### 2.4. PDB không phải cam kết không downtime

PDB chỉ giới hạn một số gián đoạn tự nguyện qua Eviction API. Nó không ngăn:

- Node mất điện hoặc phần cứng hỏng.
- Kernel panic hoặc network partition.
- Container tự crash hoặc bị OOM kill.
- Node-pressure eviction do kubelet để bảo vệ node.
- Pod bị xóa trực tiếp bằng thao tác không dùng Eviction API.
- Controller thực hiện rolling update theo chiến lược rollout riêng.

Các Pod bị mất do gián đoạn ngoài dự kiến vẫn được tính vào trạng thái healthy hiện tại và có thể làm giảm `disruptionsAllowed`. PDB không thể ngăn sự cố đó, nhưng phần ngân sách còn lại có thể khiến những lần eviction tự nguyện tiếp theo bị chặn cho tới khi workload phục hồi.

PDB cũng không tạo thêm replica, không bảo đảm Pod thay thế sẽ schedule thành công và không kiểm tra dữ liệu ứng dụng có nhất quán hay không. Nó là một giới hạn gián đoạn tự nguyện, không phải hệ thống HA hoàn chỉnh.

## 3. Sự cố ngoài dự kiến (involuntary disruption)

Sự cố ngoài dự kiến xảy ra khi một thành phần ngừng hoạt động hoặc mất kết nối mà đội vận hành không thể chuẩn bị theo một trình tự bảo trì bình thường.

Ví dụ:

- Máy chủ vật lý mất nguồn hoặc hỏng ổ đĩa.
- Kernel panic khiến node dừng đột ngột.
- Network partition khiến control plane không liên lạc được với node.
- Container crash do lỗi ứng dụng.
- Node thiếu memory hoặc disk và kubelet evict Pod.
- Storage backend không truy cập được hoặc volume lỗi.
- Một zone hoặc dịch vụ phụ thuộc quan trọng bị gián đoạn.

PDB không thể ngăn các sự kiện này. Để chịu được chúng, hệ thống cần có đủ replica ở các failure domain độc lập, ứng dụng chịu được mất một thành viên, dữ liệu được replicate/backup phù hợp và client có retry/failover an toàn.

### 3.1. Node failure không giống drain

Trong drain, kubelet/control plane có thể phối hợp kết thúc Pod và workload controller tạo Pod thay thế. Khi node mất điện hoặc mất mạng đột ngột, Pod trên node có thể không kết thúc sạch. Control plane cần thời gian phát hiện node không còn Ready và áp dụng các chính sách xử lý tương ứng.

Với workload stateless, controller thường có thể tạo Pod thay thế sau khi Kubernetes xác định Pod cũ không còn hoạt động theo trạng thái cluster. Với workload stateful, volume attach/detach, access mode, storage topology và fencing cần được xem xét trước khi cho một tiến trình mới ghi cùng dữ liệu.

Không nên force delete Pod stateful trên node mất kết nối khi chưa xác minh tiến trình cũ đã dừng. Nếu node cũ vẫn chạy và volume vẫn được ghi, tạo writer mới có thể gây split-brain hoặc corruption.

### 3.2. Node pressure là gián đoạn ngoài kế hoạch

Khi memory hoặc disk trên node xuống dưới ngưỡng eviction, kubelet có thể chủ động evict Pod để bảo vệ node. Đây là hành động do hệ thống thực hiện nhằm giảm áp lực tài nguyên, không phải voluntary disruption được PDB bảo vệ.

Pod bị evict có thể được controller tạo lại ở node khác. Tuy nhiên, nếu cluster thiếu capacity hoặc requests quá cao, Pod thay thế có thể `Pending`. Cần kiểm tra `MemoryPressure`, `DiskPressure`, resource requests, node allocatable và event trước khi kết luận cơ chế tự phục hồi đã hoàn tất.

## 4. Redundancy và failure domain

Chạy nhiều replica chỉ cải thiện availability khi các replica không cùng phụ thuộc vào một điểm lỗi duy nhất. Nếu ba Pod cùng nằm trên một node và node đó mất điện, cả ba replica đều mất cùng lúc.

Các failure domain thường cần xem xét:

- **Process/container:** lỗi tiến trình hoặc runtime của một container.
- **Node:** máy worker, kernel, nguồn điện hoặc network của một máy.
- **Rack/zone:** nhóm node cùng phụ thuộc nguồn điện, switch hoặc vùng hạ tầng.
- **Region:** vùng địa lý hoặc hạ tầng cloud lớn hơn.
- **Shared dependency:** database, DNS, identity provider, message broker hoặc storage dùng chung.

Topology spread constraints và Pod anti-affinity giúp phân bố Pod qua các hostname hoặc zone. Nhưng chúng chỉ điều khiển vị trí Pod; không tạo ra độ độc lập nếu các node vẫn dùng chung một storage backend hoặc một network gateway duy nhất.

Ví dụ Pod topology spread qua zone:

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: order-api
```

Ràng buộc này yêu cầu scheduler cố giữ độ lệch số Pod giữa các zone trong giới hạn `maxSkew`. Cần bảo đảm node có nhãn zone, đủ tài nguyên và có chiến lược phù hợp khi một zone không khả dụng. Với `DoNotSchedule`, Pod mới có thể Pending nếu không thể thỏa mãn ràng buộc; chọn `ScheduleAnyway` sẽ ưu tiên phân bố nhưng có thể chấp nhận lệch.

## 5. Readiness và Service giúp giảm tác động khi Pod lỗi

Khi readiness probe thất bại, Pod không được xem là Ready. EndpointSlice phản ánh trạng thái endpoint và Service thường không gửi kết nối mới tới endpoint không sẵn sàng.

Điều này giúp client tránh một Pod không thể phục vụ, nhưng không bảo đảm không có request lỗi:

- Request đang xử lý trên Pod có thể bị ngắt khi Pod bị dừng.
- Kết nối TCP đã thiết lập có thể còn tồn tại trong một khoảng thời gian.
- Gateway/load balancer có thể có health-check interval và thời gian cập nhật riêng.
- Client cần timeout, retry và idempotency phù hợp.
- Nếu tất cả replica cùng NotReady, Service không còn backend healthy.

Khi triển khai hoặc bảo trì, ứng dụng nên hỗ trợ graceful shutdown: ngừng nhận request mới, chờ request đang xử lý hoàn tất trong giới hạn thời gian, đóng kết nối và thoát trước khi hết termination grace period.

## 6. Rolling update là gián đoạn có điều phối

Khi Pod template của Deployment thay đổi, Deployment tạo ReplicaSet mới và thay Pod theo chiến lược rollout. Các trường `maxSurge` và `maxUnavailable` điều khiển số Pod có thể được tạo thêm hoặc không sẵn sàng trong quá trình cập nhật.

Ví dụ:

```yaml
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
```

Với bốn replica, cấu hình này cho phép controller tạo thêm tối đa một Pod vượt số replica mong muốn và có thể để tối đa một Pod không khả dụng theo quy tắc rollout. Các giá trị thực tế có thể là số nguyên hoặc phần trăm; cần xem cách làm tròn theo phiên bản và quy mô replica.

PDB không điều khiển rollout do Deployment/StatefulSet controller thực hiện. Muốn kiểm soát gián đoạn trong rollout, hãy cấu hình chiến lược rollout, readiness probe, `minReadySeconds`, progress deadline và kiểm tra sức khỏe phiên bản mới.

Với StatefulSet, update strategy và thứ tự ordinal có ý nghĩa riêng. Cần kiểm tra replication, quorum, leader và tương thích schema trước khi thay từng thành viên.

## 7. Kế hoạch bảo trì node an toàn

Một quy trình bảo trì node có thể thực hiện theo trình tự:

1. **Xác định phạm vi:** node nào cần bảo trì, workload nào đang chạy và dịch vụ nào bị ảnh hưởng.
2. **Kiểm tra sức khỏe:** số replica Ready, endpoint, error rate, latency, queue backlog và trạng thái database.
3. **Kiểm tra disruption budget:** PDB có cho phép eviction không; selector có khớp đúng workload không; `disruptionsAllowed` hiện tại là bao nhiêu.
4. **Kiểm tra capacity:** các node còn lại có đủ CPU, memory, storage và topology phù hợp cho Pod thay thế không.
5. **Kiểm tra lưu trữ:** PVC/PV có thể attach ở node khác không; có local PV hoặc dữ liệu local cần xử lý không.
6. **Cordon node:** ngăn scheduler đặt Pod mới lên node cần bảo trì.
7. **Drain node:** evict workload phù hợp và chờ Pod thay thế đạt Ready.
8. **Thực hiện bảo trì:** nâng cấp hoặc sửa node sau khi xác nhận workload đã được chuyển an toàn.
9. **Uncordon node:** cho phép scheduler sử dụng lại node sau khi kiểm tra node healthy.
10. **Xác minh dịch vụ:** kiểm tra replica, endpoint, latency, error rate và dữ liệu sau bảo trì.

Ví dụ lệnh:

```bash
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-01
kubectl get pdb -A
kubectl cordon worker-01
kubectl drain worker-01 --ignore-daemonsets
# Thực hiện bảo trì theo runbook
kubectl uncordon worker-01
```

Không tiếp tục drain nếu PDB chặn eviction hoặc Pod thay thế không thể Ready. Cần tìm nguyên nhân như replica không đủ, selector sai, node thiếu capacity, volume không attach được hoặc Pod đang lỗi. Không dùng thao tác bỏ qua eviction budget chỉ để làm drain hoàn tất nhanh hơn nếu chưa đánh giá tác động.

## 8. PDB và các trường hợp đặc biệt

### 8.1. Chọn minAvailable hay maxUnavailable

`minAvailable` thường dễ hiểu khi dịch vụ cần giữ một số replica healthy tối thiểu. `maxUnavailable` thường thuận tiện khi muốn giới hạn số replica bị gián đoạn.

| Replica mong muốn | PDB | Hệ quả khi tất cả replica healthy |
| ---: | --- | --- |
| 1 | `minAvailable: 1` | Không cho phép voluntary eviction làm mất Pod healthy duy nhất; drain có thể bị chặn |
| 2 | `minAvailable: 1` | Cho phép một Pod bị gián đoạn tự nguyện |
| 3 | `minAvailable: 2` | Cho phép tối đa một Pod bị gián đoạn tự nguyện |
| 5 | `maxUnavailable: 1` | Chỉ cho phép một Pod không healthy do disruption |
| 5 | `maxUnavailable: 20%` | Tỷ lệ được chuyển thành số Pod theo quy tắc làm tròn của Kubernetes; cần kiểm tra giá trị status thực tế |

PDB với một replica và `minAvailable: 1` có thể khiến bảo trì node bị chặn cho tới khi có phương án khác. Đừng đặt PDB chỉ để có một con số đẹp; hãy chọn dựa trên mức chịu gián đoạn và khả năng thay thế thực tế.

### 8.2. PDB và Pod không healthy

PDB tính trạng thái healthy chủ yếu dựa trên điều kiện Ready của Pod. Một Pod đang NotReady có thể khiến disruption budget không còn cho phép evict Pod healthy khác. Điều này bảo vệ phần năng lực còn lại, nhưng có thể khiến drain bị kẹt nếu Pod không khỏe vẫn tồn tại.

Một số phiên bản Kubernetes hỗ trợ `unhealthyPodEvictionPolicy` để điều chỉnh cách Eviction API xử lý Pod không healthy, ví dụ `IfHealthyBudget` hoặc `AlwaysAllow`. Khả năng và mặc định phụ thuộc phiên bản cluster. Trước khi dùng, hãy kiểm tra API version và hành vi của cluster; chính sách cho phép evict Pod không healthy không thay thế việc điều tra nguyên nhân Pod lỗi.

### 8.3. PDB không kiểm soát scale down hoặc mọi lệnh xóa

PDB được kiểm tra bởi Eviction API. Các thao tác xóa trực tiếp Pod, xóa controller hoặc scale workload có thể không tuân theo PDB theo cách tương tự. Deployment/StatefulSet controller dùng chiến lược rollout hoặc scale của chính workload.

Vì vậy, PDB không phải rào chắn cho mọi thao tác quản trị. Quy trình vận hành vẫn cần RBAC, review thay đổi, automation guardrail và giới hạn quyền xóa.

## 9. Sự cố ngoài dự kiến: phản ứng và phục hồi

Khi xảy ra sự cố ngoài dự kiến, thứ tự ưu tiên thường là bảo vệ người dùng và dữ liệu, xác định failure domain, khôi phục năng lực phục vụ rồi tìm nguyên nhân gốc.

### 9.1. Phát hiện và khoanh vùng

Kiểm tra:

- Node condition: `Ready`, `NotReady`, `MemoryPressure`, `DiskPressure`.
- Pod phase, readiness, restart count, exit code và event.
- EndpointSlice và số backend healthy.
- Metrics request rate, error rate, latency và resource usage.
- Trạng thái database, queue, storage, DNS và các dependency.
- Phạm vi ảnh hưởng theo node, zone, namespace, version hoặc một nhóm người dùng.

Không nên chỉ dựa vào một dashboard CPU. Một dịch vụ có thể lỗi vì connection pool, DNS, storage latency hoặc quota dù CPU còn thấp.

### 9.2. Giảm tác động

Tùy sự cố, có thể:

- Ngừng rollout hoặc rollback phiên bản nếu lỗi bắt đầu sau thay đổi và schema tương thích.
- Tắt feature gây lỗi bằng feature flag.
- Chuyển traffic khỏi zone/backend lỗi nếu còn failure domain healthy.
- Giảm concurrency hoặc rate để bảo vệ dependency.
- Dùng degraded mode cho chức năng không thiết yếu.
- Failover database khi quorum, fencing và replication state cho phép.
- Tạo Pod thay thế hoặc mở rộng node capacity khi thiếu tài nguyên.

Không thực hiện failover hoặc force delete stateful workload khi chưa xác minh trạng thái writer cũ, volume và quorum. Một hành động nhanh nhưng sai có thể biến lỗi availability thành mất hoặc hỏng dữ liệu.

### 9.3. Khôi phục và xác minh

Sau khi năng lực chạy được khôi phục, kiểm tra:

- Pod thay thế đã Ready và endpoint đã cập nhật chưa?
- Client có thể hoàn tất request và nghiệp vụ quan trọng không?
- Database có đủ replica/quorum và replication lag có trong giới hạn không?
- Queue backlog có đang giảm không?
- Có transaction hoặc dữ liệu cần đối soát không?
- SLO và error budget có trở lại mức mục tiêu không?

Pod `Running` hoặc số replica đủ không phải tiêu chí duy nhất để đóng incident.

## 10. Availability, SLO và error budget

Availability thường được đo theo SLI và mục tiêu SLO. Ví dụ một dịch vụ đặt mục tiêu 99,9% request thành công trong cửa sổ 30 ngày. Với cửa sổ 30 ngày có 43.200 phút, ngân sách downtime tương đương 0,1% là 43,2 phút nếu dùng phép đo theo thời gian liên tục.

| Mục tiêu availability | Downtime tương đương trong 30 ngày |
| ---: | ---: |
| 99% | 7 giờ 12 phút |
| 99,9% | 43 phút 12 giây |
| 99,95% | 21 phút 36 giây |
| 99,99% | 4 phút 19,2 giây |
| 99,999% | 25,92 giây |

Đây là quy đổi minh họa theo thời gian; nếu SLI đo tỷ lệ request thành công, downtime thực tế phụ thuộc lưu lượng và cách phân loại request. Error budget là phần lỗi/gián đoạn có thể chấp nhận trong kỳ SLO. Khi tiêu thụ budget nhanh, đội ngũ có thể giảm tốc độ thay đổi rủi ro và ưu tiên reliability work.

SLO giúp trả lời “dịch vụ có đáp ứng mức tin cậy đã cam kết không?”. PDB chỉ giúp điều tiết một số thao tác voluntary. Một PDB chặt không tự tạo ra SLO tốt nếu ứng dụng có bug, database là điểm lỗi duy nhất hoặc traffic không được phân bố qua failure domain.

## 11. Các giới hạn cần đánh giá trước khi tuyên bố HA

- **Replica cùng node:** một node failure có thể làm mất tất cả replica.
- **Replica qua nhiều node nhưng cùng zone:** một sự cố zone có thể làm mất cả nhóm.
- **Database đơn:** nhiều API Pod vẫn phụ thuộc một database không có failover.
- **Storage dùng chung:** backend storage hoặc network storage lỗi có thể làm mọi replica mất dữ liệu.
- **DNS/identity/payment provider đơn:** dependency bên ngoài có thể trở thành single point of failure.
- **Không đủ capacity dự phòng:** Pod thay thế được tạo nhưng không có node để schedule.
- **PDB quá chặt:** bảo trì không thể tiến hành dù ứng dụng cần được nâng cấp.
- **PDB quá lỏng:** drain có thể làm mất phần lớn replica healthy cùng lúc.
- **Readiness không chính xác:** Pod không thể phục vụ vẫn nhận traffic hoặc Pod khỏe bị loại nhầm.
- **Không có backup/restore:** replica vẫn hoạt động nhưng dữ liệu bị xóa hoặc corruption không thể phục hồi.
- **Không có graceful shutdown:** request đang chạy bị ngắt khi Pod bị drain hoặc rollout.

## 12. Ma trận lựa chọn cơ chế

| Tình huống | Cơ chế phù hợp | Cần xác minh |
| --- | --- | --- |
| Bảo trì một node | Cordon + drain, PDB, capacity dự phòng | Pod thay thế Ready, volume attach và PDB cho phép |
| Rolling update ứng dụng | Deployment `maxSurge`/`maxUnavailable`, readiness, canary nếu cần | Phiên bản mới khỏe và tương thích dữ liệu |
| Node mất điện | Replica spread, controller replacement, scheduler, failover | Node cũ đã dừng, volume/fencing an toàn, quorum và endpoint |
| Zone outage | Replica ở nhiều zone, topology spread, dependency đa zone | Zone còn lại có đủ capacity và dữ liệu đồng bộ |
| Container crash | Restart policy, liveness nếu phù hợp, log/metrics | Lỗi gốc đã được xử lý; restart không tạo crash loop |
| Memory/disk pressure | Resource requests/limits, node capacity, eviction handling | Pod bị evict có thể schedule ở node khác và dữ liệu tạm được xử lý |
| Database primary failure | Cơ chế failover của database/operator | Quorum, fencing, replication lag và consistency |
| Xóa nhầm dữ liệu | Backup/PITR và quy trình restore | Điểm phục hồi, tính nhất quán và đối soát nghiệp vụ |

## 13. Chẩn đoán và lệnh vận hành

### 13.1. Kiểm tra node và workload

```bash
kubectl get nodes
kubectl describe node <node-name>
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.lastTimestamp
```

### 13.2. Kiểm tra PDB

```bash
kubectl get pdb -A
kubectl describe pdb <pdb-name> -n <namespace>
```

Chú ý `CURRENT`, `DESIRED`, `MIN AVAILABLE` và `ALLOWED DISRUPTIONS` trong output. Nếu `ALLOWED DISRUPTIONS` bằng 0, eviction có thể bị chặn. Kiểm tra selector và Pod Ready trước khi thay đổi PDB.

### 13.3. Kiểm tra rollout

```bash
kubectl rollout status deployment/<deployment-name> -n <namespace>
kubectl rollout history deployment/<deployment-name> -n <namespace>
kubectl get replicasets -n <namespace>
```

Nếu rollout không tiến triển, kiểm tra readiness, image pull, resource capacity, admission policy, quota và event. Không mặc định tăng `maxUnavailable` là cách sửa an toàn; thay đổi này có thể làm giảm số replica phục vụ.

### 13.4. Kiểm tra endpoint và khả năng phục vụ

```bash
kubectl get service,endpointslice -n <namespace>
kubectl get pods -n <namespace> -l app=<app-label> -o wide
```

Đối chiếu endpoint với Pod Ready, sau đó kiểm tra từ góc nhìn client hoặc synthetic monitor. Endpoint có trong API không đảm bảo backend xử lý nghiệp vụ đúng.

## 14. Bài thực hành

### Bài 1: Bảo trì node có PDB

Trong namespace lab, triển khai một Deployment ba replica và PDB `minAvailable: 2`. Cordon một node, drain node đó và quan sát eviction budget, Pod replacement và trạng thái Ready. Thử drain thêm node khi chỉ còn hai Pod healthy.

Trả lời: Vì sao lần drain thứ hai có thể bị chặn? Điều kiện nào giúp disruption budget được phục hồi?

### Bài 2: So sánh PDB và rollout strategy

Tạo Deployment có `maxSurge: 1`, `maxUnavailable: 1` cùng PDB `minAvailable: 2`. Thay image hoặc Pod template và quan sát quá trình rollout. So sánh hành vi controller rollout với eviction qua drain.

Trả lời: Thành phần nào kiểm soát rollout? PDB kiểm soát loại thao tác nào?

### Bài 3: Mô phỏng sự cố node

Trong cluster thử nghiệm, mô phỏng node mất khả năng phục vụ theo phương thức được môi trường lab hỗ trợ. Quan sát node condition, Pod cũ, Pod replacement và thời gian để endpoint phục hồi. Không force delete Pod stateful nếu chưa kiểm tra fencing và volume.

Trả lời: Vì sao sự cố node có thể phục hồi chậm hơn drain có kế hoạch?

### Bài 4: Đánh giá failure domain

Vẽ sơ đồ ba replica qua node và zone. Đánh dấu các điểm dùng chung như database, DNS, storage và load balancer. Xác định sự cố nào vẫn làm toàn bộ dịch vụ ngừng dù có ba replica API.

### Bài 5: Tính error budget

Với SLO 99,9% trong 30 ngày, tính downtime tương đương. So sánh với 99,95% và nêu cách error budget ảnh hưởng đến quyết định triển khai thay đổi rủi ro.

## 15. Checklist trước gián đoạn có kế hoạch

- [ ] Xác định rõ node, workload, zone và dependency nằm trong phạm vi bảo trì.
- [ ] Số replica Ready đủ để duy trì chức năng khi một nhóm Pod bị gián đoạn.
- [ ] PDB selector đúng và `disruptionsAllowed` phù hợp.
- [ ] Node còn lại đủ CPU, memory, storage và topology để nhận Pod thay thế.
- [ ] Volume có thể detach/attach an toàn; local storage đã được xử lý.
- [ ] Ứng dụng có readiness và graceful shutdown đúng.
- [ ] Rollout strategy và PDB được hiểu đúng phạm vi tác động.
- [ ] Có bước dừng thao tác nếu Pod replacement không Ready hoặc SLO xấu đi.
- [ ] Có cách xác minh endpoint và nghiệp vụ sau bảo trì.

## 16. Checklist khi có sự cố ngoài dự kiến

- [ ] Xác định failure domain: process, container, node, zone, storage hay dependency.
- [ ] Xác định số replica thực sự healthy và endpoint còn phục vụ.
- [ ] Kiểm tra node condition, Pod events, exit code và restart count.
- [ ] Kiểm tra Pod replacement có schedule được không.
- [ ] Với stateful workload, xác minh volume, fencing, quorum và replication state.
- [ ] Bảo vệ dữ liệu và tránh thao tác force delete hoặc failover thiếu căn cứ.
- [ ] Giảm tác động bằng traffic shift, degraded mode hoặc rollback nếu phù hợp.
- [ ] Xác minh chức năng nghiệp vụ sau khi Pod/endpoint phục hồi.
- [ ] Kiểm tra SLO, error budget, backlog và transaction cần đối soát.
- [ ] Ghi nhận nguyên nhân gốc và cập nhật runbook sau incident.

Người học nắm vững chủ đề khi có thể phân biệt voluntary disruption với involuntary failure, giải thích vai trò và giới hạn của PDB, thực hiện kế hoạch cordon/drain có kiểm soát và thiết kế redundancy qua các failure domain. Quan trọng hơn, người học biết rằng số Pod còn chạy không tự chứng minh dịch vụ vẫn sẵn sàng; cần xác minh endpoint, dependency, dữ liệu và kết quả nghiệp vụ sau mỗi lần gián đoạn.
