# Sử dụng `kubectl logs` với nhiều container và phiên container trước

## Mục tiêu

Trong Kubernetes, một Pod có thể chứa container ứng dụng, sidecar và init container. Khi một container lỗi rồi được kubelet khởi động lại, log hiện tại và log của lần chạy đã kết thúc cung cấp hai góc nhìn khác nhau. Sau bài này, bạn có thể:

- Xác định đúng Pod, namespace và tên container trước khi xem log.
- Đọc log riêng từng container hoặc nhiều container, kèm tên nguồn và thời gian.
- Dùng `--previous` để truy vết **lần chạy container ngay trước đó** sau khi restart.
- Phân biệt restart container trong cùng Pod với việc Deployment thay thế Pod.
- Khoanh vùng lỗi như `CrashLoopBackOff` và biết giới hạn của `kubectl logs` khi vận hành cluster.

Nội dung thuộc chương **Quan sát hệ thống**, phục vụ mục tiêu triển khai, giám sát và khắc phục sự cố workload Kubernetes theo nguyên tắc trạng thái mong muốn và vận hành an toàn.

## 1. `kubectl logs` lấy dữ liệu từ đâu?

Ứng dụng trong container thường ghi log ra **standard output (stdout)** và **standard error (stderr)**. Container runtime ghi các luồng này thành log trên node; kubelet cung cấp chúng qua Kubernetes API để `kubectl logs` truy xuất.

```mermaid
flowchart LR
    A["Ứng dụng trong container<br/>stdout / stderr"] --> B["Container runtime<br/>log trên node"]
    B --> C["kubelet"]
    C --> D["Kubernetes API server"]
    D --> E["kubectl logs"]
```

Lệnh cơ bản:

```bash
kubectl logs -n <namespace> <pod-name> -c <container-name>
```

Trong đó:

| Thành phần | Ý nghĩa |
| --- | --- |
| `-n <namespace>` | Chọn namespace chứa Pod, tránh xem nhầm workload cùng tên. |
| `<pod-name>` | Tên Pod thực tế, không phải tên container hoặc tên Deployment. |
| `-c`, `--container` | Chọn container cụ thể trong Pod. |
| `-p`, `--previous` | Xem log của **phiên container đã kết thúc ngay trước phiên hiện tại** trong cùng Pod, nếu còn được lưu. |

**Phạm vi dữ liệu:** `kubectl logs` đọc log stdout/stderr mà runtime quản lý. Lệnh này không tự đọc file log nằm tùy ý trong filesystem của container, không truy vấn dữ liệu lịch sử của hệ thống tập trung log, và không mặc định gom log của mọi Pod thuộc một Deployment.

Khi cần dữ liệu bền vững qua việc xóa Pod, thay node hoặc luân chuyển log, cluster cần cơ chế thu thập và lưu trữ log tập trung.

## 2. Xác định Pod và container trước khi xem log

Bước đầu tiên là kiểm tra context và namespace, nhất là trong môi trường có nhiều cluster:

```bash
kubectl config current-context
kubectl get pods -n <namespace>
kubectl get pods -n <namespace> -l app=<app-label> -o wide
```

Xem danh sách container ứng dụng và init container trong Pod:

```bash
kubectl get pod <pod-name> -n <namespace> \
  -o jsonpath='{.spec.containers[*].name}{"\n"}'

kubectl get pod <pod-name> -n <namespace> \
  -o jsonpath='{.spec.initContainers[*].name}{"\n"}'
```

Lưu ý: Ký tự `\` cuối dòng trong ví dụ là cách xuống dòng của shell Bash. Với PowerShell, có thể đặt toàn bộ lệnh trên một dòng.

Ngoài ra, `kubectl describe pod` cho biết danh sách container, trạng thái, số lần khởi động lại và sự kiện có liên quan:

```bash
kubectl describe pod <pod-name> -n <namespace>
```

Một Pod thông thường có thể gồm:

| Loại container | Vai trò ví dụ | Cách lấy log |
| --- | --- | --- |
| Container ứng dụng | Xử lý HTTP request | `kubectl logs <pod> -c web` |
| Sidecar | Proxy hoặc thu thập log | `kubectl logs <pod> -c proxy` |
| Init container | Chuẩn bị cấu hình trước khi ứng dụng chạy | `kubectl logs <pod> -c init-config` |
| Ephemeral container | Container chẩn đoán được thêm lúc chạy | Chỉ định tên với `-c` khi container đó có log khả dụng. |

Khi Pod có nhiều container, **nên luôn truyền `-c`** nếu cần xem một nguồn cụ thể. Tùy cấu hình và phiên bản `kubectl`, việc bỏ `-c` có thể chọn container mặc định, chọn container đầu tiên hoặc yêu cầu chỉ rõ tên container. Annotation `kubectl.kubernetes.io/default-container` có thể được dùng để chỉ định container mặc định; tuy nhiên, câu lệnh chẩn đoán rõ `-c` dễ kiểm chứng và ít gây nhầm lẫn hơn.

## 3. Xem log riêng từng container và nhiều container

Ví dụ Pod `checkout-api-7d8f6b8ddc-abc12` có container `api` (ứng dụng) và `envoy` (proxy):

```bash
# Chỉ xem log của ứng dụng
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 -c api

# Chỉ xem log của proxy
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 -c envoy

# Xem tất cả container mà kubectl hỗ trợ lấy log trong Pod
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 \
  --all-containers=true --prefix=true --timestamps=true --tail=100
```

Hai cờ đặc biệt hữu ích khi gom log:

- `--all-containers=true`: lấy log nhiều container thay vì chọn duy nhất một container. Khi cần đối chiếu chính xác với init container hoặc một container đặc biệt, vẫn có thể lấy riêng bằng `-c`.
- `--prefix=true`: thêm thông tin Pod/container vào đầu dòng để nhận biết nguồn. `--timestamps=true`: hiển thị timestamp của từng dòng để tiện đối chiếu.

**Không nên giả định rằng các dòng từ nhiều container đã được sắp xếp thành một trục thời gian tuyệt đối.** Các nguồn có thể được đọc và trả về riêng; hãy dựa vào timestamp và thông tin nguồn để phân tích tương quan.

Để giảm lượng log trả về và tập trung vào thời điểm sự cố:

```bash
# 80 dòng cuối của container api
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 -c api --tail=80

# Log phát sinh trong 15 phút gần đây
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 -c api --since=15m

# Log từ mốc thời gian RFC3339 cụ thể
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 -c api \
  --since-time=2026-11-29T01:00:00Z --timestamps=true

# Giới hạn dung lượng dữ liệu trả về
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 -c api --limit-bytes=1048576

# Theo dõi log mới; Ctrl+C để dừng
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 \
  -c api -f --since=5m --tail=50 --timestamps=true
```

`--since` dùng khoảng thời gian tương đối, còn `--since-time` dùng thời điểm tuyệt đối; **chọn một trong hai**. Timestamp thường ở dạng RFC3339 có múi giờ, ví dụ hậu tố `Z` chỉ UTC. `--tail` giới hạn số dòng gần nhất; `--limit-bytes` giới hạn số byte log được trả về. Các giới hạn giúp tránh lấy toàn bộ log của một workload có lưu lượng lớn.

### Nhiều Pod cùng thuộc một workload

Một Deployment có thể sở hữu nhiều replica với tên Pod khác nhau. Dùng label selector để xem log từ các Pod đang khớp nhãn:

```bash
kubectl get pods -n shop -l app=checkout-api

kubectl logs -n shop -l app=checkout-api \
  --all-containers=true --prefix=true --timestamps=true --tail=50

# Theo dõi nhiều Pod/container; điều chỉnh mức đồng thời khi thực sự cần
kubectl logs -n shop -l app=checkout-api \
  --all-containers=true --prefix=true --follow=true \
  --tail=20 --max-log-requests=10
```

Lưu ý:

- Label selector chỉ bao phủ **các Pod hiện khớp nhãn và còn tồn tại**, không bao phủ những Pod đã bị xóa.
- `kubectl logs deployment/<deployment-name>` có thể chọn một Pod đại diện; không nên coi đó là truy vấn đầy đủ log của tất cả replica. Hãy kiểm tra Pod và dùng `-l` khi cần nhiều Pod.
- `--max-log-requests` điều chỉnh số luồng yêu cầu log đồng thời khi theo dõi nhiều nguồn; tăng giá trị quá mức có thể tạo tải không cần thiết lên API server và node.

## 4. Đọc log của phiên container trước với `--previous`

Kubernetes quản lý **trạng thái mong muốn**: nếu container phải chạy liên tục nhưng tiến trình thoát và `restartPolicy` cho phép, kubelet có thể khởi động lại container trong cùng Pod. Khi đó:

- `kubectl logs <pod> -c <container>`: log của **phiên container hiện tại**.
- `kubectl logs <pod> -c <container> --previous`: log của **phiên container đã kết thúc gần nhất trước đó**, nếu kubelet/runtime còn giữ bản log.

```bash
# Phiên đang chạy, có thể chưa in ra lỗi gây crash trước đó
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 \
  -c api --tail=100 --timestamps=true

# Phiên đã kết thúc trước lần restart gần nhất
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 \
  -c api --previous --tail=200 --timestamps=true

# Cú pháp viết tắt tương đương
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 -c api -p
```

`--previous` đặc biệt có giá trị khi container rơi vào `CrashLoopBackOff`. Log hiện tại có thể rất ngắn hoặc chưa được tạo vì tiến trình vừa khởi động lại; log của phiên trước thường chứa stack trace, lỗi đọc cấu hình, lỗi kết nối hoặc lý do tiến trình thoát.

### “Previous container” không phải “previous Pod”

Phân biệt ba trường hợp:

| Sự kiện | Log với `--previous` |
| --- | --- |
| Tiến trình trong container `api` thoát, kubelet restart container trong **cùng Pod** | Có thể đọc phiên `api` vừa kết thúc nếu log còn được lưu. |
| Deployment rollout tạo **Pod mới** để thay Pod cũ | `--previous` ở Pod mới **không** truy xuất log của Pod cũ. |
| Pod cũ bị xóa và log chỉ nằm trên node | Không thể dựa vào `kubectl logs` để lấy lại lịch sử của Pod đã xóa. Cần nền tảng log tập trung hoặc nguồn lưu trữ khác. |

`--previous` không phải lịch sử vô hạn: không chọn tùy ý lần restart thứ 2, thứ 3 trong quá khứ, và không bảo đảm dữ liệu còn tồn tại sau xoay vòng log, dọn dẹp container hoặc sự cố node. Nó cũng không trả về “bản Deployment trước” hay “container image trước”.

Không sử dụng `-f` như kỳ vọng sẽ tiếp tục thấy các phiên restart trong tương lai khi đang xem `--previous`. Phiên trước đã kết thúc; sau mỗi lần restart, hãy đọc lại log tương ứng và kiểm tra số lần restart.

## 5. Quy trình chẩn đoán `CrashLoopBackOff`

Giả sử Pod `checkout-api-7d8f6b8ddc-abc12` liên tục restart container `api`. Thực hiện theo trình tự:

**Bước 1 — Xác nhận đúng đối tượng và trạng thái:**

```bash
kubectl config current-context
kubectl get pod checkout-api-7d8f6b8ddc-abc12 -n shop -o wide
kubectl describe pod checkout-api-7d8f6b8ddc-abc12 -n shop
```

Trong phần `Containers` của `describe`, chú ý `State`, `Last State`, `Reason`, `Exit Code` và `Restart Count`. Các sự kiện ở cuối có thể cho biết lỗi probe, không mount được volume, thiếu tài nguyên hoặc lỗi pull image. `CrashLoopBackOff` là trạng thái chờ do cơ chế backoff giữa các lần khởi động lại, không phải tên một lỗi duy nhất.

**Bước 2 — Lấy log trước khi crash:**

```bash
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 \
  -c api --previous --tail=200 --timestamps=true
```

**Bước 3 — So sánh với log hiện tại:**

```bash
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 \
  -c api --tail=100 --timestamps=true
```

**Bước 4 — Đối chiếu với container khác trong cùng Pod:**

```bash
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 \
  -c envoy --since=10m --timestamps=true --tail=100
```

Ví dụ: log `api` phiên trước ghi “configuration file missing” lúc 10:02:11; `envoy` vẫn hoạt động và không có lỗi kết nối trong cùng khoảng thời gian. Dữ liệu này hướng việc kiểm tra sang cấu hình và volume của `api`, thay vì vội quy lỗi cho Service hoặc mạng. Cần đối chiếu thêm `describe` và cấu hình workload trước khi kết luận nguyên nhân.

**Bước 5 — Xác nhận phạm vi ảnh hưởng:** nếu có nhiều replica, xem danh sách Pod theo label và so sánh xem chỉ một Pod/Node bị lỗi hay cả Deployment bị ảnh hưởng. Khi rollout đang diễn ra, cần phân biệt Pod cũ với Pod mới.

## 6. Thực hành trên cluster: nhiều container và log trước restart

Các ví dụ dưới đây sử dụng namespace riêng `log-lab` và image BusyBox. Chỉ triển khai ở cluster học tập hoặc môi trường bạn được phép tạo tài nguyên.

### 6.1. Pod gồm init container, ứng dụng và sidecar

Tạo namespace:

```bash
kubectl create namespace log-lab
```

Lưu manifest sau thành `multi-container-logs.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: multi-container-logs
  namespace: log-lab
  labels:
    app: logs-lab
spec:
  restartPolicy: Always
  initContainers:
    - name: init-config
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo 'init-config: ready'"]
  containers:
    - name: web
      image: busybox:1.36
      command:
        - /bin/sh
        - -c
        - |
          i=0
          while true; do
            echo "web: request=$i"
            i=$((i+1))
            sleep 3
          done
    - name: sidecar
      image: busybox:1.36
      command:
        - /bin/sh
        - -c
        - |
          while true; do
            echo "sidecar: heartbeat"
            sleep 5
          done
```

Triển khai và đọc log:

```bash
kubectl apply -f multi-container-logs.yaml
kubectl get pod multi-container-logs -n log-lab -w

kubectl logs -n log-lab multi-container-logs -c init-config
kubectl logs -n log-lab multi-container-logs -c web --tail=10
kubectl logs -n log-lab multi-container-logs -c sidecar --tail=10

kubectl logs -n log-lab multi-container-logs \
  --all-containers=true --prefix=true --timestamps=true --tail=10
```

Khi cả hai container chạy, log `web` có các dòng `request=...`, còn `sidecar` có `heartbeat`. Log `init-config` được tạo trước khi container ứng dụng khởi động, và có thể lấy riêng bằng `-c init-config` nếu dữ liệu còn được lưu.

### 6.2. Tạo container lỗi có kiểm soát để thử `--previous`

Lưu manifest sau thành `restart-demo.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: restart-demo
  namespace: log-lab
spec:
  restartPolicy: Always
  containers:
    - name: crash
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "crash: starting"
          echo "crash: simulated fatal error" >&2
          sleep 2
          exit 17
```

Sau khi áp dụng, tiến trình cố ý kết thúc với mã lỗi `17`. Kubelet sẽ restart container theo `restartPolicy: Always` và thời gian chờ giữa các lần restart có thể tăng dần:

```bash
kubectl apply -f restart-demo.yaml
kubectl get pod restart-demo -n log-lab
kubectl describe pod restart-demo -n log-lab

# Phiên trước: thường thấy dòng lỗi giả lập và tiến trình thoát
kubectl logs -n log-lab restart-demo -c crash \
  --previous --tail=50 --timestamps=true

# Phiên hiện tại: có thể rất ngắn hoặc đang chờ restart
kubectl logs -n log-lab restart-demo -c crash \
  --tail=50 --timestamps=true
```

Nếu chạy `--previous` trước khi container kịp restart lần đầu, lệnh có thể báo không tìm thấy phiên trước. Đợi đến khi `Restart Count` tăng rồi thử lại. Trong bài tập này, “fatal error” là dữ liệu được cố ý ghi để thực hành, không phải sự cố Kubernetes cần sửa.

Có thể kiểm tra số lần restart của container duy nhất trong Pod `restart-demo`:

```bash
kubectl get pod restart-demo -n log-lab \
  -o jsonpath='{.status.containerStatuses[0].restartCount}{"\n"}'
```

**Dọn dẹp:** sau khi hoàn thành, xóa hai Pod và namespace thực hành (chỉ khi namespace này được tạo riêng cho bài tập):

```bash
kubectl delete pod multi-container-logs restart-demo -n log-lab
kubectl delete namespace log-lab
```

## 7. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `pods "<name>" not found` | Sai namespace, sai tên hoặc Pod đã bị thay/xóa. | Kiểm tra `kubectl config current-context` và `kubectl get pods -n <ns>`; lấy tên Pod mới. |
| Báo không có container tên `api` trong Pod | Nhầm tên container với tên Pod, image hoặc Deployment. | Xem `kubectl describe pod` hoặc `.spec.containers[*].name`. |
| `--previous` không tìm thấy container/log trước | Container chưa restart, hoặc log phiên trước đã bị dọn. | Xem `Restart Count` và `Last State`; kiểm tra hệ thống log tập trung nếu cần lịch sử. |
| `CrashLoopBackOff` nhưng log hiện tại rỗng | Tiến trình thoát sớm, đang chờ restart hoặc ứng dụng không ghi stdout/stderr. | Thử `--previous`, kiểm tra sự kiện và exit code trong `describe`. |
| `PodInitializing` hoặc ứng dụng chưa có log | Init container chưa xong hoặc đang lỗi. | Xem `kubectl logs <pod> -c <init-container>` và `describe pod`. |
| Chỉ thấy log một replica | Đang nhắm một Pod hoặc `deployment/<name>`. | Liệt kê các Pod bằng label, sau đó dùng `-l` cùng `--prefix`. |
| Log thiếu những dòng cũ | Log bị giới hạn dung lượng, xoay vòng hoặc Pod cũ đã mất. | Thu hẹp thời gian cần kiểm tra; tra kho log tập trung để tìm dữ liệu lịch sử. |
| `kubectl logs` bị ngắt khi node gặp sự cố | Kubelet/node không truy cập được hoặc dữ liệu log không còn trên node. | Kiểm tra trạng thái Pod/Node và sự kiện; dùng hệ thống log tập trung nếu có. |

### Lưu ý khi vận hành thực tế

1. **Chọn đúng cluster, namespace và container.** Trước khi đọc log ở production, xác nhận context và phạm vi Pod/label.
2. **Giới hạn lượng dữ liệu.** Ưu tiên `--since`, `--tail` hoặc `--limit-bytes`, đặc biệt khi lấy log từ nhiều replica.
3. **Bảo vệ thông tin nhạy cảm.** Log có thể chứa token, dữ liệu cá nhân, thông tin request hoặc chi tiết nội bộ. Chỉ chia sẻ trích đoạn đã che dữ liệu nhạy cảm và theo phân quyền của tổ chức.
4. **Dựa vào nhiều tín hiệu.** Kết hợp log, `kubectl describe`, Events, restart count và metrics. Một thông báo lỗi trong log chưa đủ chứng minh nguyên nhân gốc.
5. **Không coi `kubectl logs` là kho lưu trữ dài hạn.** Để điều tra xuyên rollout hoặc sau khi xóa Pod, cần pipeline log tập trung và chính sách lưu giữ phù hợp.

## 8. Ghi nhớ cách chọn lệnh

| Nhu cầu | Câu lệnh mẫu |
| --- | --- |
| Xem log của một container | `kubectl logs -n ns pod -c app` |
| Xem nhiều container trong Pod | `kubectl logs -n ns pod --all-containers=true --prefix=true` |
| Xem log init container | `kubectl logs -n ns pod -c init-config` |
| Xem log trước lần restart mới nhất | `kubectl logs -n ns pod -c app --previous` |
| Theo dõi log mới | `kubectl logs -n ns pod -c app -f --tail=50` |
| Giới hạn thời gian và số dòng | `kubectl logs -n ns pod -c app --since=10m --tail=100` |
| Xem log nhiều replica | `kubectl logs -n ns -l app=my-app --all-containers=true --prefix=true --tail=50` |

Cách suy luận hiệu quả khi xử lý sự cố là xác định **Pod nào**, **container nào**, **phiên hiện tại hay phiên trước**, **khoảng thời gian nào** và **log còn tồn tại ở đâu**. Năm câu hỏi này giúp tránh nhầm log giữa sidecar, ứng dụng, Pod cũ và Pod mới.

### Tài liệu Kubernetes chính thức

- [`kubectl logs` — Command reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/)
- [Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/)
- [Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
