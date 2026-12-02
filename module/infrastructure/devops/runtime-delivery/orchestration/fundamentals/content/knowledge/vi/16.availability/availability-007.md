# Giới hạn gián đoạn đồng thời khi di chuyển hoặc cập nhật workload

Khi bảo trì node, nâng cấp cluster hoặc di chuyển workload, Kubernetes có thể cần kết thúc Pod trên node cũ để tạo lại hoặc chạy Pod ở vị trí khác. Nếu nhiều Pod quan trọng bị dừng cùng lúc, ứng dụng có thể mất khả năng phục vụ dù Deployment vẫn khai báo đủ replica. **PodDisruptionBudget (PDB)** giúp đặt giới hạn cho số Pod khỏe có thể bị gián đoạn thông qua các thao tác eviction tự nguyện, từ đó phối hợp bảo trì với yêu cầu sẵn sàng của ứng dụng.

PDB đặc biệt hữu ích khi dùng `kubectl drain`, khi công cụ quản lý node thực hiện scale-down hoặc khi nền tảng cần di chuyển workload theo quy trình tôn trọng Eviction API. PDB không thay thế nhiều replica, readiness probe, phân bố Pod qua failure domain hay chiến lược rollout. Nó chỉ kiểm soát một phần các cách Pod có thể bị gián đoạn; sự cố node và thao tác xóa trực tiếp vẫn có thể làm số Pod khỏe giảm dưới ngân sách.

## Gián đoạn tự nguyện và gián đoạn ngoài ý muốn

Kubernetes phân biệt hai nhóm gián đoạn:

- **Gián đoạn tự nguyện (voluntary disruption):** do người vận hành hoặc controller chủ động yêu cầu, ví dụ drain node để bảo trì, di chuyển workload hoặc scale down node pool thông qua cơ chế eviction.
- **Gián đoạn ngoài ý muốn (involuntary disruption):** do sự cố không được lên kế hoạch, ví dụ node mất điện, kernel panic, lỗi phần cứng, mạng bị phân vùng hoặc tiến trình bị OOM kill.

PDB được dùng để kiểm soát eviction tự nguyện. Nó không thể ngăn node hỏng hoặc bảo đảm Pod luôn chạy. Tuy vậy, Pod bị mất do sự cố ngoài ý muốn vẫn làm giảm số Pod khỏe thực tế và có thể khiến ngân sách không còn cho phép eviction tự nguyện tiếp theo.

| Tình huống | PDB có ngăn được không? | Tác động vận hành |
|---|---|---|
| `kubectl drain` dùng Eviction API | Có thể chặn eviction nếu vượt ngân sách. | Drain có thể chờ cho đến khi có Pod thay thế khỏe hoặc ngân sách tăng. |
| Node pool scale-down qua cơ chế tôn trọng eviction | Thường có thể bị PDB trì hoãn. | Autoscaler có thể giữ node lại nếu không thể evict Pod an toàn. |
| Node đột ngột mất điện | Không. | Pod trên node mất khả năng phục vụ; controller sẽ tạo Pod thay thế nếu còn khả năng. |
| Container bị OOM kill hoặc liveness restart | Không phải eviction do PDB kiểm soát. | Pod có thể mất Ready hoặc container restart dù ngân sách còn. |
| Xóa Pod trực tiếp bằng API `DELETE` | Không nên kỳ vọng PDB bảo vệ. | Xóa trực tiếp có thể bỏ qua Eviction API. |
| Deployment rolling update | PDB không điều khiển trực tiếp. | Dùng `maxUnavailable` và `maxSurge` trong Deployment để điều khiển rollout. |

Một thao tác có thể làm Pod ngừng phục vụ mà không đi qua Eviction API. Vì vậy, cần xác định công cụ đang dùng cơ chế nào trước khi dựa vào PDB như hàng rào bảo vệ.

## PDB hoạt động như thế nào?

PDB là tài nguyên thuộc API group `policy/v1`, xác định một tập Pod bằng label selector và mô tả mức sẵn sàng tối thiểu cần duy trì khi xảy ra voluntary eviction. Kubernetes theo dõi số Pod dự kiến, số Pod khỏe và số lần gián đoạn đang được chấp nhận.

Các trường trạng thái quan trọng:

| Trường status | Ý nghĩa |
|---|---|
| `currentHealthy` | Số Pod hiện được xem là khỏe theo điều kiện Ready. |
| `desiredHealthy` | Số Pod khỏe tối thiểu cần có theo cấu hình PDB và quy mô workload. |
| `disruptionsAllowed` | Số Pod có thể bị eviction thêm ở thời điểm hiện tại. |
| `expectedPods` | Số Pod mà PDB kỳ vọng từ workload được chọn. |
| `disruptedPods` | Pod đã được chấp nhận disruption nhưng chưa hoàn tất cập nhật trạng thái. |

Khi một yêu cầu eviction đến, control plane kiểm tra PDB tương ứng. Nếu `disruptionsAllowed` lớn hơn 0, eviction có thể được chấp nhận và ngân sách giảm. Nếu ngân sách bằng 0, API có thể trả về lỗi cho biết disruption budget đang bị vượt; công cụ drain thường thử lại sau khi trạng thái workload thay đổi.

```mermaid
flowchart TD
    A[Người vận hành hoặc controller yêu cầu eviction] --> B[Eviction API xác định Pod và PDB áp dụng]
    B --> C[Đọc currentHealthy, desiredHealthy và disruptionsAllowed]
    C --> D{Còn ngân sách?}
    D -->|Có| E[Chấp nhận eviction]
    E --> F[Pod kết thúc theo termination grace]
    F --> G[Workload controller tạo hoặc duy trì Pod thay thế]
    G --> H[Pod mới đạt Ready]
    H --> I[PDB cập nhật trạng thái và ngân sách]
    D -->|Không| J[Từ chối hoặc trì hoãn eviction]
    J --> K[Chờ Pod khỏe trở lại hoặc thay đổi kế hoạch]
    K --> C
```

PDB không tự tạo Pod thay thế. Deployment, ReplicaSet, StatefulSet hoặc controller phù hợp chịu trách nhiệm duy trì replica mong muốn. PDB chỉ quyết định một eviction tự nguyện có được phép thực hiện ngay hay không.

## Chọn `minAvailable` hoặc `maxUnavailable`

PDB có hai cách diễn đạt mức gián đoạn:

- `minAvailable`: số Pod tối thiểu phải tiếp tục khỏe sau disruption.
- `maxUnavailable`: số Pod tối đa được phép không khả dụng trong nhóm workload được chọn.

Chỉ khai báo một trong hai trường trong cùng PDB. Giá trị có thể là số nguyên hoặc phần trăm dạng chuỗi. Khi dùng phần trăm, Kubernetes làm tròn lên để tính số Pod.

Ví dụ workload có 5 replica:

| Cấu hình | Số Pod khỏe tối thiểu hoặc số Pod không khả dụng tối đa | Ý nghĩa |
|---|---:|---|
| `minAvailable: 4` | Ít nhất 4 Pod khỏe | Cho phép tối đa 1 Pod bị gián đoạn nếu cả 5 Pod ban đầu đều khỏe. |
| `maxUnavailable: 1` | Tối đa 1 Pod không khả dụng | Tương đương mức trên khi workload có 5 replica và không có Pod lỗi khác. |
| `minAvailable: "80%"` | Ít nhất 4 Pod khỏe | 80% của 5 là 4. |
| `maxUnavailable: "20%"` | Tối đa 1 Pod không khả dụng | 20% của 5 là 1. |

Với 3 replica, `minAvailable: "80%"` được làm tròn lên thành 3 Pod khỏe. Điều này không cho phép eviction tự nguyện nào khi cả ba Pod đang khỏe. Trong khi đó, `maxUnavailable: "30%"` được làm tròn lên thành 1 Pod không khả dụng.

### Ví dụ dùng minAvailable

Ứng dụng có 4 replica và cần duy trì ít nhất 3 Pod Ready trong lúc node được bảo trì:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: catalog-api-pdb
  namespace: production
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: catalog-api
```

Selector chọn Pod có label `app: catalog-api` trong namespace `production`. Khi cả bốn Pod đều Ready, một eviction tự nguyện có thể được chấp nhận. Khi chỉ còn ba Pod Ready, ngân sách bằng 0 và yêu cầu eviction tiếp theo phải chờ.

### Ví dụ dùng maxUnavailable

Với một Deployment có 6 replica, có thể cho phép tối đa 1 Pod không khả dụng trong nhóm:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: payments-pdb
  namespace: production
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: payments
```

`maxUnavailable` gắn với quy mô workload được chọn. Cách này thuận tiện khi số replica thay đổi vì mức không khả dụng được tính theo trạng thái scale của workload. Trường này cần một workload controller có scale subresource để PDB xác định số replica mong muốn; hãy dùng với một workload có thể scale như Deployment hoặc StatefulSet và bảo đảm selector chọn đúng tập Pod của workload đó.

## Chọn selector chính xác

PDB chỉ áp dụng cho Pod mà selector của nó chọn. Selector quá rộng có thể gom nhiều ứng dụng độc lập vào cùng ngân sách; selector quá hẹp hoặc sai label có thể khiến PDB không bảo vệ Pod cần thiết.

Ví dụ, nếu Deployment có Pod template:

```yaml
template:
  metadata:
    labels:
      app: catalog-api
      tier: backend
```

PDB có thể dùng:

```yaml
selector:
  matchLabels:
    app: catalog-api
```

Các cặp key/value trong `matchLabels` được kết hợp theo AND. PDB hỗ trợ `matchExpressions` nếu cần biểu thức tập hợp. Nên chọn label ổn định mô tả workload và kiểm tra tập Pod thực tế trước khi triển khai PDB.

Một số lưu ý:

- PDB và Pod phải ở cùng namespace.
- Selector không chọn Pod ở namespace khác.
- Selector cần khớp với label thực tế trên Pod, không phải chỉ label trên object Deployment.
- Nếu workload dùng nhiều thành phần như API, worker và migration job, nên có selector riêng cho nhóm Pod cần cùng một ngân sách.
- Với Pod độc lập không do controller quản lý, cần hiểu rõ `expectedPods` và khả năng duy trì Pod thay thế trước khi dùng PDB.

Kiểm tra label và số Pod được chọn:

```bash
kubectl get pods -n production --show-labels

kubectl get pods -n production \
  -l app=catalog-api \
  -o wide
```

Không nên tạo PDB với selector khớp tất cả Pod trong namespace chỉ để “bảo vệ toàn namespace”. Ngân sách của nhiều workload không liên quan khi gộp lại sẽ khó diễn giải và có thể chặn bảo trì ngoài dự kiến.

## Hiểu ngân sách qua ví dụ số lượng Pod

Giả sử Deployment có 4 replica và PDB đặt `minAvailable: 3`:

| Thời điểm | Pod Ready | Pod không Ready/đã gián đoạn | `disruptionsAllowed` dự kiến |
|---|---:|---:|---:|
| Ban đầu, tất cả khỏe | 4 | 0 | 1 |
| Một Pod được eviction | 3 | 1 | 0 |
| Pod thay thế đang khởi động | 3 | 1 | 0 |
| Pod thay thế đã Ready | 4 | 0 | 1 |

Trong ví dụ, node drain có thể tiếp tục sau khi Pod mới đạt Ready và ngân sách được phục hồi. Nếu Pod thay thế không thể lập lịch vì thiếu tài nguyên, selector/affinity không phù hợp hoặc PVC không attach được, drain có thể chờ lâu vì ngân sách không tăng.

Điều này cho thấy PDB có liên hệ chặt với scheduling và capacity. Để bảo trì nhanh, cluster cần đủ node dự phòng để Pod thay thế được lập lịch, đồng thời các ràng buộc topology và storage phải cho phép Pod chạy ở vị trí mới.

## Pod khỏe được xác định như thế nào?

PDB sử dụng trạng thái Pod Ready để xác định số Pod khỏe. Readiness probe vì vậy ảnh hưởng trực tiếp đến ngân sách disruption. Pod có container đang chạy nhưng readiness thất bại không được tính là Pod khỏe.

Readiness probe cần phản ánh khả năng phục vụ thực tế:

- Với HTTP API, endpoint readiness nên xác nhận instance có thể nhận request.
- Với worker, readiness có thể phản ánh khả năng nhận thêm job.
- Với database, cần phân biệt tiến trình đã chạy với thành viên đã đồng bộ và đủ điều kiện nhận truy vấn.
- Không nên để readiness phụ thuộc vào mọi hệ thống phụ tùy chọn, vì điều đó có thể làm toàn bộ Pod cùng mất Ready do một dependency không thiết yếu.

PDB không tự đánh giá chất lượng response, replication lag hoặc quorum của database. Nếu readiness báo thành công quá sớm, PDB có thể cho phép thêm eviction dù ứng dụng chưa thật sự đủ năng lực phục vụ. Nếu readiness quá khắt khe, PDB có thể chặn bảo trì lâu hơn cần thiết.

## Xử lý Pod không khỏe khi drain

Trong một số tình huống, Pod đã không Ready và khiến PDB không còn ngân sách. Người vận hành cần phân biệt việc bảo vệ các Pod khỏe với việc cho phép loại bỏ Pod đã hỏng.

Trường `unhealthyPodEvictionPolicy` cho phép chọn cách xử lý Pod không khỏe khi có eviction:

| Giá trị | Hành vi khái quát |
|---|---|
| `IfHealthyBudget` | Hành vi mặc định: việc eviction Pod không khỏe vẫn xét trạng thái ngân sách; nếu workload đang không đáp ứng mức khỏe mong muốn, eviction có thể bị chặn. |
| `AlwaysAllow` | Cho phép eviction Pod không khỏe ngay cả khi ngân sách không được đáp ứng, giúp drain node không bị kẹt chỉ vì Pod vốn đã hỏng. |

Ví dụ:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: catalog-api-pdb
  namespace: production
spec:
  minAvailable: 3
  unhealthyPodEvictionPolicy: AlwaysAllow
  selector:
    matchLabels:
      app: catalog-api
```

`AlwaysAllow` không có nghĩa mọi Pod khỏe đều được phép eviction vượt ngân sách. Nó điều chỉnh cách xử lý Pod không khỏe. Hãy xác minh phiên bản Kubernetes và API server hỗ trợ trường này trước khi dùng. Với workload stateful, cần cân nhắc liệu Pod không Ready có thể vẫn đang thực hiện ghi hoặc giữ trạng thái quan trọng hay không.

## PDB và Deployment rolling update là hai cơ chế khác nhau

Deployment có chiến lược RollingUpdate với `maxUnavailable` và `maxSurge`. Hai trường này điều khiển cách Deployment thay Pod khi Pod template thay đổi. PDB điều khiển voluntary eviction qua Eviction API. Chúng không thay thế lẫn nhau.

| Cơ chế | Phạm vi | Ví dụ thao tác |
|---|---|---|
| PDB `minAvailable` / `maxUnavailable` | Eviction tự nguyện được gửi qua Eviction API. | `kubectl drain`, một số node autoscaler và công cụ bảo trì tôn trọng eviction. |
| Deployment `maxUnavailable` / `maxSurge` | Rollout do Deployment controller thực hiện. | Thay image, sửa Pod template hoặc cập nhật cấu hình Deployment. |
| StatefulSet `updateStrategy` | Cập nhật Pod theo ordinal và revision của StatefulSet. | RollingUpdate với partition hoặc OnDelete. |
| Readiness probe | Trạng thái phục vụ của từng Pod. | Đưa Pod ra khỏi backend Ready khi ứng dụng chưa thể nhận traffic. |

Ví dụ Deployment:

```yaml
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 1
```

Deployment có thể thay tối đa một Pod không khả dụng trong quá trình rollout và tạo thêm tối đa một Pod vượt replica count theo chiến lược. PDB không làm Deployment dừng rollout khi `disruptionsAllowed` bằng 0. Nếu cần kiểm soát rollout, phải đặt `maxUnavailable`, `maxSurge`, readiness và các chính sách cập nhật phù hợp.

PDB vẫn hữu ích đồng thời với Deployment vì node drain có thể diễn ra trong khi workload đang chạy bình thường. Cần tránh hai hoạt động cạnh tranh cùng lúc: rollout làm giảm số Pod khỏe trong khi drain cũng cần tiêu ngân sách. Nên phối hợp lịch phát hành và lịch bảo trì.

## PDB và node drain

`kubectl drain` chuẩn bị một node cho bảo trì bằng cách đánh dấu node không còn nhận Pod mới, sau đó yêu cầu di chuyển hoặc kết thúc các Pod phù hợp. Drain thông thường dùng Eviction API để tôn trọng PDB. Nếu ngân sách không cho phép, lệnh có thể chờ hoặc báo lỗi tùy thời gian chờ và trạng thái cluster.

Quy trình drain cơ bản:

1. Kiểm tra workload, Pod, PDB và tài nguyên dự phòng.
2. Cordon node để ngừng lập lịch Pod mới lên node đó.
3. Drain node bằng Eviction API, chờ các Pod được phép rời đi.
4. Xác nhận Pod thay thế đã được lập lịch và Ready trên node khác.
5. Bảo trì node.
6. Uncordon node sau khi bảo trì nếu node tiếp tục được sử dụng.

Ví dụ lệnh cho một đợt bảo trì đã được phê duyệt:

```bash
# Xem Pod và PDB trước khi bảo trì
kubectl get pods -A -o wide
kubectl get pdb -A

# Đánh dấu node không nhận Pod mới
kubectl cordon worker-03

# Drain và để Eviction API tôn trọng PDB
kubectl drain worker-03 --ignore-daemonsets

# Sau khi bảo trì xong, cho phép node nhận Pod mới
kubectl uncordon worker-03
```

Các lệnh trên là ví dụ thao tác, không phải lệnh cần chạy ngay trên cluster. `--ignore-daemonsets` bỏ qua Pod do DaemonSet quản lý vì chúng thường được tạo lại theo node; drain không tự xóa DaemonSet. Nếu node có Pod dùng `emptyDir`, drain có thể yêu cầu thêm `--delete-emptydir-data`; tùy chọn này cho phép xóa dữ liệu ephemeral trên node và cần được đánh giá trước khi dùng.

Không dùng `--disable-eviction` như cách thông thường để vượt qua PDB. Tùy chọn này bỏ qua Eviction API và có thể làm gián đoạn nhiều Pod hơn mức ngân sách cho phép. Tương tự, thao tác xóa Pod trực tiếp hoặc xóa node cưỡng bức có thể vượt qua bảo vệ của PDB.

## Vì sao drain bị kẹt?

Một node drain có thể không tiến triển vì nhiều nguyên nhân:

- `disruptionsAllowed` bằng 0 do số Pod Ready đã chạm `desiredHealthy`.
- Pod thay thế không lập lịch được vì thiếu CPU, memory hoặc node phù hợp.
- Pod dùng PVC không thể attach sang node mới hoặc bị giới hạn topology.
- Readiness probe thất bại khiến Pod mới không được tính là khỏe.
- Pod có finalizer hoặc thời gian termination dài.
- Pod unmanaged hoặc Pod do DaemonSet quản lý cần xử lý theo quy tắc riêng.
- Một rollout hoặc sự cố khác đang làm giảm số Pod khỏe cùng lúc.

Không nên lập tức giảm `minAvailable` chỉ để lệnh drain hoàn tất. Trước hết cần xác định workload có đủ replica khỏe và có thể thay thế ở node khác hay không. Nếu cluster thiếu capacity, hãy bổ sung node hoặc di chuyển workload ít quan trọng trước khi tiếp tục.

## PDB với autoscaler và bảo trì node pool

Cluster Autoscaler hoặc công cụ quản lý node pool có thể cần scale down node ít sử dụng. Khi chọn node để xóa, công cụ thường kiểm tra khả năng di chuyển Pod và có thể tôn trọng PDB thông qua Eviction API. Nếu PDB không cho phép eviction, node có thể không được scale down.

PDB quá chặt có thể làm node pool không giảm được dù workload có nhiều replica. PDB quá lỏng có thể cho phép nhiều Pod cùng rời node và làm giảm năng lực phục vụ. Cần thiết kế ngân sách dựa trên:

- Số replica tối thiểu để phục vụ tải bình thường và tải đỉnh.
- Số Pod có thể mất mà vẫn duy trì latency/error rate trong SLO.
- Khả năng phân bố replica trên các node và zone.
- Thời gian để Pod thay thế được lập lịch, mount volume và đạt Ready.
- Tốc độ bảo trì hoặc scale-down dự kiến của node pool.
- Tài nguyên dự phòng sau khi một node bị loại.

PDB không tự tạo capacity. Nếu workload có 3 replica và tất cả đang nằm trên cùng một node, đặt `minAvailable: 2` không thể bảo đảm ứng dụng tiếp tục phục vụ khi chính node đó bị hỏng. Cần dùng topology spread hoặc anti-affinity để phân tán Pod qua node/zone, đồng thời duy trì đủ capacity dự phòng.

## Thiết kế PDB cho workload có ít replica

Với workload ít replica, mỗi Pod có ảnh hưởng lớn đến ngân sách:

| Replica | PDB | Hệ quả |
|---:|---|---|
| 1 | `minAvailable: 1` | Không cho phép voluntary eviction khi Pod đang khỏe; bảo trì node có thể bị chặn. |
| 1 | `maxUnavailable: 1` | Cho phép Pod duy nhất bị gián đoạn; dịch vụ có thể ngừng hoàn toàn trong thời gian thay thế. |
| 2 | `minAvailable: 1` | Cho phép một Pod rời đi nếu Pod còn lại khỏe. |
| 2 | `minAvailable: 2` | Không cho phép voluntary eviction khi cả hai Pod khỏe. |
| 3 | `minAvailable: 2` | Cho phép một Pod rời đi tại một thời điểm khi cả ba Pod khỏe. |

PDB không thể tạo tính sẵn sàng cho ứng dụng chỉ có một replica. Nếu yêu cầu bảo trì không gián đoạn, cần tăng replica, kiểm tra khả năng chia sẻ dữ liệu và phân bố chúng qua các failure domain. Với database, cần hiểu quorum và replication trước khi chọn mức disruption; giữ một Pod Ready không đồng nghĩa database vẫn có thể nhận ghi.

## Phối hợp PDB với topology và tài nguyên

PDB kiểm soát số Pod khỏe, còn topology spread và pod anti-affinity quyết định các Pod được đặt ở đâu. Hai nhóm cấu hình cần phối hợp:

- `topologySpreadConstraints` giúp phân bố replica giữa các zone hoặc node.
- `podAntiAffinity` có thể yêu cầu các replica tránh cùng một node.
- `nodeAffinity` và taint/toleration giới hạn tập node có thể chạy workload.
- Resource requests giúp scheduler tìm đủ capacity cho Pod thay thế.
- Storage topology và CSI driver quyết định volume có thể gắn ở vị trí mới không.

Nếu tất cả node còn lại không đủ resource hoặc volume không thể chuyển zone, Pod thay thế không Ready và PDB không phục hồi ngân sách. Trước khi bảo trì, nên mô phỏng khả năng chạy workload khi mất một node hoặc một zone.

## Quan sát PDB bằng kubectl

Kiểm tra PDB trong namespace:

```bash
kubectl get pdb -n production
kubectl describe pdb catalog-api-pdb -n production
```

`kubectl describe pdb` cho biết selector, mức min/max, số Pod khỏe, số Pod dự kiến và số disruption còn được phép. Khi `ALLOWED DISRUPTIONS` bằng 0, cần kiểm tra `currentHealthy`, `desiredHealthy` và các Pod chưa Ready.

Kiểm tra Pod và sự kiện:

```bash
kubectl get pods -n production \
  -l app=catalog-api \
  -o wide

kubectl describe pod <pod-name> -n production

kubectl get events -n production \
  --sort-by=.metadata.creationTimestamp
```

Kiểm tra node và capacity:

```bash
kubectl get nodes
kubectl describe node worker-03
kubectl top nodes
kubectl top pods -n production
```

`kubectl top` cần Metrics Server hoặc nguồn metric tương thích. Resource usage hiện tại không thay thế resource requests khi scheduler đánh giá Pod thay thế; hãy xem cả requests/allocatable và mức sử dụng thực tế.

## Runbook lập kế hoạch bảo trì node

Một quy trình bảo trì an toàn nên chuẩn bị trước khi cordon hoặc drain:

1. Liệt kê Pod sẽ bị ảnh hưởng trên node và xác định workload controller của chúng.
2. Kiểm tra PDB liên quan, selector và `disruptionsAllowed`.
3. Xác nhận replica khỏe hiện tại và số replica tối thiểu theo SLO.
4. Kiểm tra node còn lại có đủ CPU, memory, Pod capacity và tài nguyên mở rộng.
5. Kiểm tra topology, affinity, taint/toleration và PVC/CSI để chắc chắn Pod có thể chuyển.
6. Tránh chạy rollout, scale-down hoặc bảo trì khác trên cùng workload trong cùng thời điểm.
7. Cordon node, drain qua Eviction API và theo dõi Pod thay thế đạt Ready.
8. Nếu drain bị chặn, xác định nguyên nhân trước khi thay đổi PDB hoặc dùng biện pháp cưỡng bức.
9. Bảo trì node, sau đó uncordon hoặc thay node theo kế hoạch.
10. Xác minh Service endpoints, error rate, latency, replica health và PDB status sau bảo trì.

Nếu cần bảo trì nhiều node, thực hiện theo từng đợt nhỏ và chờ ngân sách phục hồi trước khi tiếp tục. Không đồng thời drain nhiều node có thể chứa các replica của cùng một workload nếu topology chưa bảo đảm mức dự phòng.

## Các sai lầm thường gặp

- Cho rằng PDB ngăn được node failure, OOM kill hoặc mọi cách xóa Pod.
- Dùng PDB thay cho Deployment `maxUnavailable` trong rolling update.
- Đặt `minAvailable` bằng tổng replica rồi không thể drain node khi cần bảo trì.
- Đặt `maxUnavailable` quá lớn khiến nhiều replica cùng bị gián đoạn.
- Selector không khớp label Pod hoặc chọn nhầm nhiều workload.
- Dùng một replica nhưng kỳ vọng PDB bảo đảm không gián đoạn.
- Không có capacity dự phòng để Pod thay thế được lập lịch.
- Bỏ qua topology và đặt mọi replica trên cùng node/zone.
- Giảm PDB hoặc dùng `--disable-eviction` mà chưa đánh giá tác động.
- Cho rằng Pod `Running` đồng nghĩa Pod được tính là khỏe; PDB dựa trên trạng thái Ready.
- Không kiểm tra PDB sau khi HPA thay đổi số replica.

## Ghi nhớ

PodDisruptionBudget giới hạn voluntary eviction qua Eviction API bằng cách duy trì số Pod khỏe tối thiểu hoặc giới hạn số Pod không khả dụng. `minAvailable` và `maxUnavailable` diễn đạt hai phía của cùng mục tiêu; phần trăm được làm tròn lên. PDB không chặn sự cố ngoài ý muốn, không thay thế Deployment rolling update strategy và không tự tạo Pod thay thế.

Muốn drain hoặc bảo trì node an toàn, cần selector đúng, readiness có ý nghĩa, replica đủ, topology phân tán và capacity dự phòng để Pod mới đạt Ready. Theo dõi `currentHealthy`, `desiredHealthy` và `disruptionsAllowed`; nếu drain bị chặn, tìm nguyên nhân scheduling, storage hoặc readiness trước khi nới ngân sách. Thực hiện bảo trì theo từng đợt và xác minh SLO sau mỗi lần di chuyển workload.
