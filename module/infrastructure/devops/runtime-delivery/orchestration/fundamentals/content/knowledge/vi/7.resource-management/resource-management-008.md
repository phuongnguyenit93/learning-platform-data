# Đặt mức dự phòng cho tải tăng và hoạt động cập nhật

Một cluster có thể đủ tài nguyên để chạy ứng dụng ở mức tải thông thường nhưng vẫn thiếu chỗ khi lưu lượng tăng đột ngột, một node gặp sự cố hoặc đội ngũ phát hành phiên bản mới. Các tình huống này thường xuất hiện đúng lúc workload cần thêm Pod: Horizontal Pod Autoscaler muốn mở rộng, Deployment tạo Pod mới trong rollout, hoặc scheduler phải chuyển workload khỏi node đang bảo trì.

Vì vậy, lập kế hoạch tài nguyên không dừng ở việc cộng requests của các Pod hiện tại. Người vận hành cần giữ một phần năng lực chưa phân bổ để hấp thụ biến động và bảo đảm các thao tác vận hành có thể hoàn tất. Phần năng lực này thường được gọi là **capacity headroom** hay mức dự phòng tài nguyên.

Trong module **DevOps Orchestration Fundamentals**, người học cần hiểu cách cluster điều phối workload theo trạng thái mong muốn, scheduling, tự phục hồi và autoscaling. Bài học này giải thích cách ước lượng phần dự phòng cho tải tăng, cập nhật phiên bản, bảo trì node và lỗi hạ tầng; đồng thời chỉ ra cách cân bằng giữa khả năng sẵn sàng và chi phí tài nguyên.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt tài nguyên chưa được đặt chỗ với phần dự phòng được giữ lại theo chính sách vận hành.
- Ước lượng nhu cầu tài nguyên khi HPA tăng replica và khi Deployment thực hiện rolling update.
- Tính phần headroom cần thiết dựa trên requests, maxReplicas, maxSurge và mục tiêu chịu lỗi.
- Giải thích vì sao autoscaler cần thời gian để bổ sung node và khi nào nên giữ node dự phòng sẵn sàng.
- Thiết kế cách kiểm tra headroom theo CPU, memory, storage, quota và topology trước khi cập nhật hoặc bảo trì.

## 1. Capacity headroom là gì?

**Capacity headroom** là phần năng lực của cluster hoặc node pool còn có thể cấp cho workload sau khi đã tính tài nguyên được đặt chỗ và phần dành riêng cho hệ thống. Headroom giúp cluster có khoảng trống để tiếp nhận Pod mới, xử lý biến động tải và thay thế workload khi có sự cố.

Khi tính headroom, cần phân biệt ba khái niệm:

- **Allocatable:** ngân sách CPU, memory, ephemeral storage và các tài nguyên khác mà node công bố cho Pod sau khi trừ phần dành riêng cho hệ thống.
- **Requests đã đặt chỗ:** tổng yêu cầu tài nguyên của các Pod đã được scheduler phân công trên node hoặc trong cluster.
- **Headroom theo requests:** phần Allocatable chưa bị requests hiện tại chiếm dụng. Đây là khoảng trống scheduler có thể xem xét cho Pod mới, trước khi tính các ràng buộc placement khác.

Với một loại tài nguyên trên toàn node pool, có thể ước lượng:

\[
\text{Headroom} = \sum \text{Allocatable} - \sum \text{Pod Requests}
\]

Đây là phép tính tổng hợp. Một cluster có thể còn đủ CPU và memory trên toàn bộ node nhưng vẫn không đặt được Pod nếu từng node không có đủ tài nguyên phù hợp, Pod có node affinity/taint constraints, volume không thể attach ở vùng đó hoặc giới hạn số Pod đã đạt. Vì thế, headroom tổng không thay thế việc kiểm tra khả năng placement trên từng node và từng failure domain.

Headroom cũng không đồng nghĩa với tài nguyên đang nhàn rỗi theo `kubectl top`. Scheduler chủ yếu dựa trên requests khi quyết định đặt Pod. Một node có CPU usage thấp nhưng requests đã chiếm gần hết Allocatable vẫn có thể từ chối Pod mới.

## 2. Vì sao phải giữ tài nguyên dự phòng?

Mức dự phòng thường phục vụ bốn nhóm tình huống.

### Tải ứng dụng tăng

Khi lưu lượng tăng, HPA có thể tăng số replica để giữ metric gần mục tiêu. Các Pod bổ sung cần CPU, memory và các tài nguyên khác theo requests. Nếu cluster không có headroom, Pod mới có thể ở trạng thái `Pending` trong lúc người dùng vẫn tạo thêm tải.

### Cập nhật phiên bản

Trong rolling update, Deployment có thể tạo Pod phiên bản mới trước khi xóa Pod cũ. Số Pod tạm thời tăng cao hơn số replica mong muốn. Cluster cần đủ tài nguyên cho phần Pod tăng thêm trong giai đoạn chuyển tiếp.

### Bảo trì và thay thế node

Khi drain một node để cập nhật hệ điều hành hoặc thay phần cứng, Pod cần được chuyển sang các node khác. Nếu không còn chỗ, Pod có thể không được schedule và quá trình bảo trì bị kéo dài. Headroom còn giúp cluster duy trì dịch vụ khi một node bất ngờ mất kết nối.

### Autoscaling có độ trễ

HPA chỉ điều chỉnh số Pod. Để các Pod mới chạy được, node pool phải có chỗ trống hoặc cluster autoscaler phải bổ sung node. Việc cấp phát máy ảo, khởi động hệ điều hành, đăng ký node và tải image đều cần thời gian. Nếu chỉ bắt đầu mở rộng node sau khi Pod đã Pending, ứng dụng có thể không đáp ứng ngay đợt tải tăng.

## 3. Xác định mức dự phòng cho tải tăng

Mức dự phòng cho burst nên dựa trên dữ liệu tải, mục tiêu thời gian đáp ứng và tốc độ mở rộng của hệ thống.

### Ước lượng replica cần thiết

Giả sử một dịch vụ hiện chạy 8 replica. Qua kiểm thử, đội ngũ xác định mỗi replica có thể phục vụ ổn định một mức tải nhất định. Khi dự báo tải cao điểm gấp 1,5 lần tải hiện tại, số replica mục tiêu sơ bộ có thể tăng từ 8 lên 12. Con số cuối cùng cần được xác nhận bằng metric, thử tải và giới hạn của dependency như database hoặc API bên ngoài.

Nếu mỗi Pod có requests là 500m CPU và 1 GiB memory, bốn Pod bổ sung để tăng từ 8 lên 12 cần khoảng:

| Tài nguyên | Request mỗi Pod | 4 Pod bổ sung |
|---|---:|---:|
| CPU | 500m | 2 CPU |
| Memory | 1 GiB | 4 GiB |

Đây là phần tài nguyên cần cho replica tăng thêm theo requests. Cần cộng thêm các workload khác cùng mở rộng, Pod phụ trợ, DaemonSet và phần dự phòng cho node failure nếu các mục tiêu đó có thể xảy ra đồng thời.

### HPA cần requests chính xác

Với HPA dùng CPU utilization, tỷ lệ sử dụng được tính tương đối với CPU request của container. Nếu request đặt quá cao, HPA có thể đánh giá mức utilization thấp hơn thực tế tương đối với năng lực được khai báo; nếu container thiếu CPU request, HPA có thể không tính được utilization cho metric đó. Vì vậy, sizing requests và quan sát metric là điều kiện quan trọng để autoscaling phản ứng đúng.

HPA có thể có `minReplicas`, `maxReplicas`, metric mục tiêu và behavior để điều chỉnh tốc độ scale up/scale down. Khi lập kế hoạch headroom, nên dùng `maxReplicas` hoặc mức scale mục tiêu trong tình huống burst nghiêm trọng, thay vì chỉ tính số replica hiện tại.

### Tính đến thời gian phản ứng

Một hệ thống có thể cần thời gian để metric được thu thập, HPA đưa ra quyết định, Pod được tạo, scheduler tìm node và container khởi động. Nếu cluster autoscaler phải cấp node mới, thời gian chờ còn dài hơn. Hãy đo thời gian từ lúc tải tăng đến lúc replica mới Ready, rồi xác định phần tải mà replica hiện tại phải gánh trong khoảng chuyển tiếp.

Nếu yêu cầu phản ứng nhanh, có thể giữ một số node ấm (warm nodes) hoặc cấu hình overprovisioning có kiểm soát. Nếu có thể chấp nhận thời gian chờ lâu hơn, autoscaler có thể cung cấp phần năng lực bổ sung theo nhu cầu để giảm chi phí.

## 4. Dự phòng cho rolling update

Deployment hỗ trợ chiến lược `RollingUpdate` để thay Pod cũ bằng Pod mới theo từng bước. Hai tham số quan trọng là `maxSurge` và `maxUnavailable`.

- `maxSurge` xác định số Pod có thể vượt trên số replica mong muốn trong lúc cập nhật. Giá trị có thể là số nguyên hoặc phần trăm; phần trăm được làm tròn lên.
- `maxUnavailable` xác định số Pod tối đa được phép không sẵn sàng trong quá trình cập nhật so với số replica mong muốn. Phần trăm được làm tròn xuống.

Với Deployment có 8 replica và cấu hình phần trăm mặc định 25%, phép tính minh họa là:

- `maxSurge: 25%` cho phép tạo thêm tối đa 2 Pod.
- `maxUnavailable: 25%` cho phép tối đa 2 Pod không sẵn sàng so với số mong muốn trong tiến trình rollout.

Khi ưu tiên giữ đủ số Pod cũ cho đến khi Pod mới Ready, cluster có thể cần tài nguyên cho 10 Pod thay vì 8 trong một khoảng thời gian. Nếu mỗi Pod yêu cầu 500m CPU và 1 GiB memory, phần surge 2 Pod cần thêm 1 CPU và 2 GiB memory.

Ví dụ khai báo:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 8
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 25%
      maxUnavailable: 25%
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.2.0
          resources:
            requests:
              cpu: 500m
              memory: 1Gi
```

`maxSurge` lớn giúp cập nhật nhanh hơn vì nhiều Pod mới có thể được tạo cùng lúc, nhưng cần nhiều headroom hơn. `maxUnavailable` lớn cho phép xóa Pod cũ sớm hơn và giảm nhu cầu surge, nhưng làm giảm số Pod sẵn sàng trong thời gian cập nhật. Không thể đặt đồng thời cả `maxSurge` và `maxUnavailable` bằng 0.

Readiness probe và `minReadySeconds` ảnh hưởng đến thời điểm Deployment coi Pod mới đủ điều kiện tiến tới bước tiếp theo. Nếu Pod mới mất nhiều thời gian để Ready, surge capacity có thể bị giữ lâu hơn. Cần tính thời gian khởi động và thời gian xác nhận sức khỏe vào cửa sổ cập nhật.

## 5. Kết hợp tải tăng và cập nhật đồng thời

Một sai lầm thường gặp là lập ngân sách riêng cho HPA và rolling update nhưng không xét khả năng hai hoạt động xảy ra cùng lúc. Trong tình huống đó, nhu cầu tạm thời có thể cao hơn nhiều so với số replica đang chạy bình thường.

Giả sử dịch vụ có:

- 8 replica thông thường.
- HPA `maxReplicas` bằng 14.
- `maxSurge` bằng 25%.
- Mỗi Pod request 500m CPU và 1 GiB memory.

Để lập kế hoạch bảo thủ khi HPA scale đến mức tối đa trong lúc rollout, có thể ước lượng đỉnh tạm thời theo `maxReplicas` cộng surge tính trên mức replica tối đa:

\[
R_{peak} \approx R_{max} + \lceil R_{max} \times S \rceil
\]

Với ví dụ trên, `maxSurge` là 4 Pod vì 25% của 14 được làm tròn lên. Ngân sách tối đa minh họa là 18 Pod, tương đương 9 CPU và 18 GiB memory theo requests. Đây là envelope bảo thủ để lập kế hoạch; số Pod thực tế tại từng thời điểm phụ thuộc thứ tự controller cập nhật desired replicas, rollout và trạng thái Ready.

Nếu chỉ tính 8 replica ban đầu, nhu cầu là 4 CPU và 8 GiB. Phần tăng thêm từ 8 lên 18 Pod có thể cần thêm 5 CPU và 10 GiB. Khi còn cộng nhu cầu của workload khác hoặc yêu cầu chịu lỗi node, cluster phải có headroom tương ứng hoặc điều chỉnh chiến lược cập nhật/scale để tránh Pod Pending.

Không phải mọi hệ thống đều cần dự phòng cho kịch bản cực đại đồng thời. Hãy xác định những sự kiện nào có thể trùng nhau, mức độ ảnh hưởng nếu bị chậm và ngân sách có thể chi trả. Nếu rollout được lên lịch ngoài giờ cao điểm hoặc HPA có thể bị giới hạn trong thời gian phát hành, nhu cầu dự phòng có thể thấp hơn; các ràng buộc này cần được tự động hóa và quan sát, không chỉ ghi trong tài liệu.

## 6. Dự phòng khi bảo trì hoặc mất node

Để chịu được lỗi node, cần tính xem workload quan trọng có thể chạy sau khi mất một node hoặc một failure domain hay không.

### N+1 capacity

Mô hình N+1 giữ thêm năng lực đủ để tiếp nhận workload khi một đơn vị hạ tầng bị mất. Ví dụ, nếu node pool có 5 node giống nhau và workload đang dùng gần hết năng lực của cả 5 node, việc mất một node sẽ khiến các Pod không thể được đặt lại. Nếu mục tiêu là chịu lỗi một node, tổng requests của workload quan trọng phải có thể được đặt trên 4 node còn lại, sau khi tính Allocatable, DaemonSet và ràng buộc placement.

Không nên chỉ tính N+1 bằng tổng CPU và memory. Nếu các Pod cần chạy ở nhiều zone, có local PV hoặc node affinity cố định, năng lực còn lại ở zone khác có thể không dùng được. Hãy kiểm tra khả năng thay thế trong đúng failure domain.

### Phân bố Pod qua node và zone

Pod topology spread constraints hoặc pod anti-affinity giúp phân tán replica để tránh đặt tất cả bản sao trên cùng một node hoặc zone. Tuy nhiên, ràng buộc phân tán nghiêm ngặt có thể làm Pod Pending nếu một zone không còn chỗ. Cần cân bằng mục tiêu phân tán với khả năng tận dụng node pool và dự phòng theo zone.

### Bảo trì node và PodDisruptionBudget

PodDisruptionBudget (PDB) giới hạn số Pod có thể bị gián đoạn đồng thời bởi các thao tác voluntary disruption sử dụng Eviction API, ví dụ một số quy trình drain node. PDB giúp bảo vệ mức sẵn sàng tối thiểu khi bảo trì, nhưng không tạo thêm tài nguyên và không ngăn mọi loại lỗi ngoài ý muốn.

PDB không điều khiển rolling update của Deployment hoặc StatefulSet; các workload controller này sử dụng chiến lược cập nhật riêng như `maxSurge` và `maxUnavailable`. Do đó, cần lập kế hoạch cho cả PDB khi drain node và update strategy khi phát hành ứng dụng. Nếu PDB yêu cầu giữ nhiều Pod Ready nhưng cluster không còn chỗ để dời Pod, thao tác drain có thể bị chặn cho đến khi có thêm năng lực hoặc điều chỉnh kế hoạch bảo trì.

## 7. Node autoscaling và overprovisioning

Cluster autoscaler hoặc cơ chế tương đương có thể bổ sung node khi xuất hiện Pod không thể lập lịch do thiếu tài nguyên. Tuy nhiên, node mới không sẵn sàng ngay lập tức. Thời gian tạo máy, bootstrap, đăng ký vào cluster, tải image và chuẩn bị volume/mạng cần được tính vào mục tiêu đáp ứng tải.

Có ba cách thường được kết hợp:

- **Giữ node dự phòng:** duy trì một số node nhàn rỗi hoặc node pool có thể nhận workload ngay. Cách này phản ứng nhanh nhưng có chi phí duy trì.
- **Autoscaling theo nhu cầu:** để autoscaler tạo node khi cần. Cách này tiết kiệm hơn nhưng chấp nhận thời gian khởi động node và rủi ro thiếu chỗ trong giai đoạn chờ.
- **Overprovisioning bằng Pod ưu tiên thấp:** tạo Pod giữ chỗ với requests phù hợp để autoscaler chuẩn bị năng lực; workload ưu tiên cao có thể preempt Pod giữ chỗ khi xuất hiện. Cần cấu hình PriorityClass, quota và chính sách eviction cẩn thận để không làm workload thật bị ảnh hưởng.

HPA và cluster autoscaler giải quyết hai tầng khác nhau: HPA thay đổi số Pod, còn cluster autoscaler thay đổi số node. Nếu HPA tăng replica nhưng node pool không thể mở rộng do quota cloud, giới hạn node pool hoặc thiếu tài nguyên vùng, Pod vẫn Pending. Headroom phải được kiểm tra cả ở tầng Kubernetes lẫn giới hạn hạ tầng bên ngoài.

## 8. Tính headroom bằng một ví dụ tổng hợp

Giả sử một node pool có tổng Allocatable sau khi đã trừ tài nguyên dành riêng cho hệ thống:

| Tài nguyên | Tổng Allocatable |
|---|---:|
| CPU | 40 CPU |
| Memory | 80 GiB |

Requests hiện tại của các Pod là 30 CPU và 56 GiB memory. Headroom thô là 10 CPU và 24 GiB. Đội ngũ quyết định giữ lại buffer vận hành 6 CPU và 12 GiB cho burst, thay node và các Pod hệ thống phát sinh. Phần có thể lập kế hoạch cho các nhu cầu mới còn khoảng 4 CPU và 12 GiB.

Với dịch vụ `catalog` có 8 replica, mỗi Pod request 500m CPU và 1 GiB:

| Nhu cầu | Pod tăng thêm | CPU cần thêm | Memory cần thêm |
|---|---:|---:|---:|
| HPA tăng từ 8 lên 14 replica | 6 | 3 CPU | 6 GiB |
| Surge 25% tại 14 replica tối đa | 4 | 2 CPU | 4 GiB |
| Tổng envelope đồng thời | 10 | 5 CPU | 10 GiB |

Nhu cầu 5 CPU vượt phần headroom lập kế hoạch 4 CPU. Cluster cần bổ sung ít nhất 1 CPU allocatable cho kịch bản này, giảm mức scale tối đa, giảm `maxSurge`, hoặc tách thời điểm rollout khỏi burst. Memory còn đủ theo ví dụ, nhưng các ràng buộc node-level vẫn phải được kiểm tra.

Ví dụ này chưa cộng thêm phần N+1 cho node failure. Nếu mục tiêu vận hành yêu cầu vừa chịu mất một node vừa xử lý burst và rollout, phải đưa phần capacity mất đi khi hỏng node vào envelope. Không nên dùng cùng một phần headroom để cam kết cho hai tình huống có thể xảy ra đồng thời.

## 9. Những tài nguyên khác cần dự phòng

CPU và memory thường được chú ý đầu tiên, nhưng một rollout hoặc đợt burst có thể bị chặn bởi những giới hạn khác:

- **Ephemeral storage:** image mới, writable layer, log và dữ liệu tạm có thể tăng dung lượng sử dụng trên node.
- **Persistent storage:** PVC mới, snapshot, clone volume hoặc nhiều Pod cùng mount có thể bị giới hạn bởi quota, dung lượng backend, IOPS và throughput.
- **Network:** tải tăng và rollout có thể đồng thời kéo image, tạo kết nối và tăng lưu lượng east-west; cần theo dõi băng thông, connection tracking và giới hạn của load balancer.
- **Pod slots và IP:** node có thể hết số Pod tối đa hoặc subnet không còn địa chỉ IP dù CPU/memory vẫn còn.
- **Quota và giới hạn API:** ResourceQuota, LimitRange, quota cloud, giới hạn instance theo zone hoặc API rate limit có thể ngăn scale.
- **Tài nguyên thiết bị:** GPU hoặc thiết bị mở rộng có thể không phân mảnh linh hoạt như CPU; cần giữ đúng loại thiết bị ở node phù hợp.

Headroom nên được theo dõi theo từng tài nguyên và từng nhóm node. Một giá trị tổng hợp duy nhất có thể che giấu nút thắt thực sự.

## 10. Kiểm tra trước khi scale, rollout hoặc drain

Trước một thay đổi có thể tăng số Pod hoặc di chuyển workload, hãy kiểm tra:

1. Tổng Allocatable và requests đã đặt chỗ trên từng node pool.
2. HPA `minReplicas`, `maxReplicas`, metric mục tiêu và behavior scale up/scale down.
3. Deployment `replicas`, `maxSurge`, `maxUnavailable`, readiness probe và thời gian khởi động.
4. PDB áp dụng cho workload cần drain, số Pod Ready hiện tại và khả năng dời Pod.
5. Node/zone affinity, topology spread, taints/tolerations và volume topology.
6. Quota namespace, giới hạn node pool/cloud, Pod slots, IP, storage và network.
7. Thời gian autoscaler cấp node và thời gian Pod mới đạt Ready.

Một số lệnh hỗ trợ kiểm tra:

```bash
kubectl get nodes
kubectl describe node <node-name>
kubectl get pods -A -o wide
kubectl get hpa -A
kubectl get pdb -A
kubectl get resourcequota -A
kubectl get events -A --sort-by=.lastTimestamp
```

Để quan sát rollout và mức sử dụng:

```bash
kubectl rollout status deployment/catalog
kubectl get deployment catalog
kubectl top nodes
kubectl top pods -A
```

`kubectl top` cần Metrics Server và phản ánh mức sử dụng tại thời điểm đo. Để dự báo burst và xác định buffer, nên dùng chuỗi metric lịch sử về requests, usage, replica, Pending duration, eviction, node provisioning time và rollout duration.

## 11. Nguyên tắc đặt và duy trì mức dự phòng

- **Dùng kịch bản tải có dữ liệu:** xác định tải bình thường, tải đỉnh, tốc độ tăng và thời gian hệ thống cần để mở rộng.
- **Tính cả giai đoạn chuyển tiếp:** HPA tăng replica, Deployment surge, node drain và node bootstrap có thể tạo nhu cầu tạm thời.
- **Dự phòng theo failure domain:** bảo đảm workload quan trọng có thể chạy sau khi mất node hoặc zone theo mục tiêu chịu lỗi.
- **Không đếm trùng buffer:** tách rõ phần dành cho burst, rollout, bảo trì và node failure; xác định tình huống nào có thể xảy ra đồng thời.
- **Theo dõi nhiều loại tài nguyên:** CPU, memory, storage, IOPS, network, Pod slots, IP và quota đều có thể trở thành nút thắt.
- **Hiệu chỉnh theo vận hành thực tế:** xem lại headroom sau mỗi lần tăng tải, rollout, thay node hoặc thay đổi requests.
- **Cân bằng chi phí và thời gian phản ứng:** node dự phòng giúp phản ứng nhanh; autoscaling tiết kiệm chi phí hơn nhưng cần chấp nhận thời gian cấp phát.

Mức dự phòng tốt giúp cluster tiếp nhận Pod mới khi tải tăng, hoàn tất rolling update, duy trì dịch vụ khi bảo trì và phục hồi khi node gặp sự cố. Để đạt được điều đó, hãy lập ngân sách từ Allocatable và requests, tính thêm các Pod tạm thời do autoscaling và rollout tạo ra, rồi kiểm tra khả năng placement theo node, zone và các giới hạn hạ tầng liên quan.
