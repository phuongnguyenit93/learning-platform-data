# Quản lý image, log, filesystem và tài nguyên dành cho hệ thống

> **Chương:** Vận hành node
>
> **Phạm vi:** Quản lý tài nguyên cấp node trong Kubernetes: image container, log ứng dụng và thành phần hệ thống, filesystem lưu trữ tạm, cũng như CPU, memory và dung lượng dành cho kubelet, container runtime, hệ điều hành. Nội dung gắn với Pod, Deployment, scheduling, Service, lưu trữ, RBAC, autoscaling và nguyên tắc vận hành theo trạng thái mong muốn.

## 1. Một node khỏe cần những gì?

Kubernetes cố gắng duy trì **trạng thái mong muốn**: ví dụ Deployment có 4 replica thì controller tạo hoặc thay Pod cho đến khi đạt mục tiêu. Nhưng việc đặt và vận hành Pod thành công phụ thuộc vào **node**: container runtime phải tải được image, filesystem còn chỗ, kubelet còn tài nguyên xử lý, log không làm đầy ổ đĩa và ứng dụng không chiếm hết tài nguyên của thành phần hệ thống.

Ba biểu hiện có vẻ giống nhau nhưng cần phân biệt:

- **ImagePullBackOff:** Pod chưa chạy container vì kubelet/runtime không lấy được image, dù node vẫn Ready.
- **DiskPressure / Evicted:** node không đủ tài nguyên lưu trữ hoặc inode, kubelet thu hồi Pod hoặc Pod mới không thể ghi/khởi tạo.
- **Pod Running nhưng dịch vụ lỗi:** container chạy nhưng không ghi được log, không tạo được file tạm, hoặc kubelet/runtime/OS thiếu nguồn lực; nguyên nhân có thể nằm ở ứng dụng hay node.

Một kế hoạch vận hành node hiệu quả phải trả lời được: **image nào đang nằm ở đâu, dữ liệu nào đang tăng, ai chịu trách nhiệm thu hồi, phần tài nguyên nào dành cho hệ thống, và người dùng có đang bị ảnh hưởng không?**

### Sơ đồ trách nhiệm

~~~mermaid
flowchart TD
    A["API Server / trạng thái mong muốn"] --> B["Scheduler: xét requests và điều kiện node"]
    B --> C["Kubelet trên node"]
    C --> D["Container Runtime qua CRI"]
    D --> E["Image store / snapshot / writable layer"]
    C --> F["Pod: container + log stdout/stderr + emptyDir"]
    C --> G["Image GC / container GC / eviction"]
    H["Hệ điều hành, journald, CNI, CSI"] --> I["Node CPU, memory, disk, inode"]
    E --> I
    F --> I
    G --> I
    J["Monitoring / logs"] -. "Quan sát" .-> C
    J -. "Quan sát" .-> I
~~~

**Lưu ý:** đường dẫn lưu image, các snapshot và việc tách ổ đĩa phụ thuộc container runtime, bản phân phối Kubernetes, CNI/CSI và cấu hình node. Không mặc định mọi node đều dùng Docker hay có cấu trúc thư mục giống nhau.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích quy trình **pull, cache, sử dụng và garbage collection** của image trên từng node.
2. Phân biệt **log container**, **log kubelet/runtime**, việc xoay vòng log và thu thập log tập trung.
3. Nhận diện **nodefs, imagefs, containerfs**, dữ liệu ephemeral của Pod và những nguyên nhân gây **DiskPressure**.
4. Đọc **Node Capacity / Allocatable**, hiểu **kubeReserved, systemReserved, eviction thresholds** và tác động tới scheduling.
5. Chẩn đoán **ImagePullBackOff, log bùng nổ, filesystem đầy, inode cạn, Pod Evicted** bằng bằng chứng.
6. Xác minh thay đổi qua SLI dịch vụ, Node Conditions, Pod readiness và trạng thái controller.

## 2. Image container: từ registry tới cache trên node

Một Pod khai báo image, ví dụ **registry.example.org/shop/checkout-api:v1.4.0**. Khi scheduler gán Pod vào node, kubelet yêu cầu container runtime qua **Container Runtime Interface (CRI)** xác nhận image có thể dùng và pull khi cần. Image được lưu cục bộ trên **node thực thi Pod**; image đã có ở node A không bảo đảm node B có cùng image.

~~~mermaid
flowchart LR
    P["PodSpec: image + pull policy"] --> K["Kubelet"]
    K --> R["CRI runtime: containerd / CRI-O / khác"]
    R --> Q{"Có cần kiểm tra / tải image?"}
    Q -->|Có| REG["Registry + credentials + network + TLS"]
    REG --> CACHE["Local image content và snapshots"]
    Q -->|Không| CACHE
    CACHE --> RUN["Tạo container trên node"]
    CACHE -. "image GC khi không còn dùng và đạt điều kiện" .-> GC["Kubelet / runtime garbage collection"]
~~~

### Ba giá trị imagePullPolicy

| Chính sách | Hành vi chủ đạo | Khi nào cần chú ý |
| --- | --- | --- |
| **IfNotPresent** | Nếu image chưa có cục bộ, yêu cầu pull; nếu đã có, có thể dùng bản local | Image tag có thể bị ghi đè trong registry nhưng node vẫn dùng bản cache cũ |
| **Always** | Mỗi lần khởi tạo container, kubelet yêu cầu xác nhận/pull image; runtime có thể tái dùng các layer đã có nếu digest không đổi | Registry/DNS/credentials không khả dụng có thể ngăn lần khởi tạo mới dù có cache |
| **Never** | Chỉ dùng image có sẵn cục bộ, không cố pull | Phù hợp môi trường đặc biệt; Pod mới dễ lỗi nếu node chưa có image |

Khi không khai báo chính sách, Kubernetes chọn **giá trị mặc định lúc đối tượng được tạo** dựa trên tag/digest và cấu hình tương ứng. **Thay đổi image của đối tượng sau đó không đảm bảo trường imagePullPolicy tự được cập nhật**; luôn xem manifest và PodSpec đang chạy.

**Khuyến nghị với production:** dùng **image digest bất biến** để xác định chính xác nội dung được triển khai. Tag vẫn có thể dùng cho bản phát hành, nhưng không nên dựa vào tag có thể bị ghi đè để quyết định image nào thực sự chạy. Ví dụ:

~~~yaml
containers:
  - name: checkout-api
    image: registry.example.org/shop/checkout-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
    imagePullPolicy: IfNotPresent
~~~

Digest ở trên **chỉ là giá trị minh họa**; phải thay bằng digest thực được build, ký/xác nhận và phân phối. Không copy một digest giả vào manifest chạy thật.

### ImagePullBackOff không đồng nghĩa thiếu disk

Khi container chưa kéo được image, Pod có thể hiển thị **ErrImagePull** rồi **ImagePullBackOff** trong thời gian kubelet tăng khoảng nghỉ giữa các lần thử. Đây là **tình trạng chờ thử lại**, cần đọc **Events** để biết nguyên nhân:

| Nhóm nguyên nhân | Dấu hiệu từ Events / runtime | Việc cần kiểm tra |
| --- | --- | --- |
| **Sai tên/tag/digest** | manifest unknown, not found | Tên repository, tag, digest và quyền tồn tại của bản phát hành |
| **Không xác thực/không có quyền** | unauthorized, forbidden, denied | imagePullSecrets, ServiceAccount, token registry, quyền truy cập image |
| **Registry/DNS/network** | timeout, no such host, refused | DNS, route/egress, NetworkPolicy, proxy, registry health |
| **TLS/trust** | x509 hoặc certificate error | CA, trust store, tên host, thời gian node; không tắt TLS validation |
| **Quá giới hạn/quá tải registry** | rate limit, 429, 5xx từ registry | Pull concurrency, mirror/cache registry, quota và backoff |
| **Thiếu disk/inode** | no space left on device khi unpack | nodefs/imagefs/containerfs, inode, runtime snapshots, image GC |
| **Kiến trúc không tương thích** | no matching manifest / unsupported platform | Image multi-platform, kiến trúc CPU của node, OS |

Lệnh chẩn đoán từ Kubernetes:

~~~bash
kubectl -n shop get pods -o wide
kubectl -n shop describe pod CHECKOUT_POD
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl -n shop get pod CHECKOUT_POD -o jsonpath='{.spec.containers[*].image}'
kubectl -n shop get pod CHECKOUT_POD -o jsonpath='{.spec.imagePullSecrets[*].name}'
~~~

Thay **CHECKOUT_POD** bằng tên Pod thật. Nếu Pod sử dụng ServiceAccount để khai báo imagePullSecrets hoặc cơ chế xác thực khác của nền tảng, cần kiểm tra cấu hình đó; output trống ở PodSpec không chứng minh Pod không có cơ chế credentials nào.

### Bảo mật và tính tái lập của image

- Giới hạn quyền registry theo nguyên tắc **ít đặc quyền nhất**; không ghi token vào command/log được chia sẻ.
- Dùng image digest hoặc quy trình release bất biến, quét lỗ hổng và kiểm tra nguồn gốc image theo chính sách tổ chức.
- Cập nhật image thông qua manifest/Helm/GitOps, không thay nội dung image trực tiếp trong runtime trên node.
- Xem xét registry mirror hoặc cache khi có nhiều node đồng loạt pull image sau rollout/scale-up.
- Kiểm tra image đã có ở **từng node dự kiến chạy Pod** khi lập kế hoạch triển khai vào vùng mạng hạn chế.

## 3. Image cache và garbage collection (GC)

Image chiếm disk theo **layer/content**; nhiều image có thể chia sẻ layer. Kích thước hiển thị của từng image **không thể cộng đơn giản** để ra số byte disk có thể giải phóng vì dữ liệu chia sẻ, snapshot và metadata runtime.

Kubelet phối hợp với container runtime để dọn những image không còn được sử dụng, dựa trên điều kiện dung lượng và chính sách image GC của node. Các ngưỡng thường gặp trong **KubeletConfiguration** là:

- **imageGCHighThresholdPercent:** khi tỷ lệ sử dụng image filesystem vượt ngưỡng cao, kubelet có thể bắt đầu image GC.
- **imageGCLowThresholdPercent:** ngưỡng mục tiêu sau GC, nếu có đủ image không còn sử dụng để xóa.
- Các điều kiện về thời gian image tồn tại hoặc mức sử dụng có thể khác theo phiên bản và cấu hình kubelet; cần kiểm tra cấu hình thực tế.

Ví dụ hiểu ngưỡng: nếu **high=85%** và **low=80%**, khi đạt điều kiện GC, kubelet cố thu hồi image đủ để giảm xuống khoảng 80%. Đây **không phải bảo đảm**: image đang được container dùng không thể tùy tiện xóa, image liên tục được pull trở lại hoặc filesystem có dữ liệu không thuộc image có thể khiến node vẫn đầy.

### Trên node containerd/CRI-O cần kiểm tra gì?

Trong môi trường có quyền truy cập node:

~~~bash
# Chỉ đọc, yêu cầu CRI tooling và quyền phù hợp trên host
crictl info
crictl images
crictl ps -a
crictl stats
~~~

**crictl** có thể cần cấu hình runtime endpoint tương ứng với node, ví dụ socket containerd hoặc CRI-O; **không giả định luôn có Docker CLI**. Trong một số môi trường managed Kubernetes, bạn không được vào host; dùng logs/metrics của nền tảng và quy trình nhà cung cấp.

**Không tự chạy lệnh xóa hàng loạt image/snapshot hoặc xóa thư mục runtime trực tiếp** để chữa DiskPressure. Xóa nội dung đang được runtime tham chiếu có thể làm container hiện hữu hỏng, khiến Pod restart thất bại hoặc làm mất khả năng rollback nhanh. Nếu GC không hoạt động, điều tra kubelet/runtime trước; các bước thu hồi thủ công cần runbook đã được phê duyệt và có phương án khôi phục.

### Những trường hợp cache không giải quyết được

1. Image mới bị pull trên mọi node trong rollout lớn, làm bùng traffic mạng và dùng disk cùng lúc.
2. Image tag mutable kết hợp **IfNotPresent** tạo trạng thái **cùng tag nhưng nội dung khác nhau giữa node**.
3. Registry bị lỗi trong khi Pod mới cần image chưa cache; HPA thêm replica nhưng chúng vẫn Pending/ContainerCreating vì pull thất bại.
4. Image GC thu hồi bản cũ, khiến rollback sang digest cũ phải tải lại; cần tính thời gian này trong RTO.
5. Image size lớn và không được dọn vì vẫn còn Pod sử dụng; cần giảm image footprint, thay đổi layout hoặc tăng capacity hợp lệ.

## 4. Log trên node: nhiều nguồn, nhiều chính sách lưu giữ

Khi vận hành Kubernetes, cần phân biệt **log ứng dụng** và **log thành phần hệ thống**.

| Nguồn log | Ví dụ | Nơi xem đầu tiên | Điểm cần nhớ |
| --- | --- | --- | --- |
| **Container stdout/stderr** | HTTP error, stack trace của checkout-api | kubectl logs, collector tập trung | Dữ liệu nằm cục bộ trên node một thời gian, có thể xoay vòng hoặc biến mất |
| **Kubelet** | Pod lifecycle, image pull, eviction, probe failures | journald hoặc service log trên node | Không phải log của ứng dụng |
| **Container runtime** | Pull/unpack image, tạo sandbox/container, snapshot lỗi | log dịch vụ containerd/CRI-O | Giải thích lỗi runtime hoặc image store |
| **Kernel/OS** | OOM killer, filesystem I/O error, disk và driver | kernel journal, OS log | Có thể chỉ nhìn thấy từ node hoặc telemetry host |
| **CNI/CSI agents** | Network drops, mount/attach volume thất bại | logs DaemonSet hoặc thành phần cloud | Plugin-specific, không mặc định có cùng labels |
| **Control plane** | Scheduler, controller-manager, API server | nền tảng quản lý control plane | Thường không lưu trên worker node |
| **Audit** | Truy cập API, thao tác quản trị | audit pipeline theo cấu hình cluster | Khác với kubectl logs và không mặc định bật |

### Log container đi qua đâu?

Trên nhiều cluster Linux dùng CRI, kubelet yêu cầu runtime xuất log theo định dạng CRI vào đường dẫn pod logs trên node, thường là thư mục dưới **/var/log/pods**, với symlink dưới **/var/log/containers** phục vụ công cụ thu thập. Tuy nhiên chi tiết path, filesystem và cơ chế lưu giữ **phụ thuộc runtime/kubelet/OS**.

~~~mermaid
flowchart LR
    APP["Ứng dụng ghi stdout / stderr"] --> R["CRI runtime ghi log trên node"]
    R --> FILE["File log container được kubelet quản lý"]
    FILE --> KLOG["kubectl logs qua kubelet"]
    FILE --> AG["Agent: Fluent Bit / Vector / OpenTelemetry Collector"]
    AG --> STORE["Log backend: retention + search + alert"]
    OS["Kubelet / runtime / kernel log"] --> HOST["journal / host log"]
    HOST --> AG
~~~

**kubectl logs không phải kho lưu giữ dài hạn.** Log có thể bị xoay vòng, Pod bị xóa, node bị thay thế hoặc collector gặp sự cố. Để điều tra sự cố lịch sử, cần log tập trung với retention, truy cập và bảo vệ dữ liệu phù hợp.

### Lệnh đọc log ứng dụng

~~~bash
kubectl -n shop logs deployment/checkout-api \
  --all-containers=true --since=15m --timestamps=true

kubectl -n shop logs CHECKOUT_POD \
  -c checkout-api --previous --tail=200 --timestamps=true
~~~

- Với Deployment có nhiều replica, hành vi lựa chọn Pod có thể phụ thuộc phiên bản kubectl và cách chỉ định selector; nếu cần bằng chứng chính xác, **chọn Pod và container cụ thể**.
- **--previous** truy xuất instance trước của container **trong Pod tương ứng** nếu runtime vẫn còn dữ liệu. Không thể kỳ vọng lấy mọi lịch sử restart; nếu file đã xoay vòng hoặc Pod cũ bị xóa, log có thể mất.
- **kubectl logs** thông thường chỉ cung cấp file log hiện hành gần nhất của container theo cơ chế kubelet; không coi đây là API truy vấn mọi file log đã rotate.
- **--follow** hữu ích khi tái hiện lỗi nhưng cần thoát sau khi thu đủ bằng chứng để tránh kéo log vô hạn.

### Log kubelet và runtime trên Linux có systemd

~~~bash
# Trên node, bằng quyền read-only hoặc quyền vận hành phù hợp
journalctl -u kubelet --since "30 minutes ago" --no-pager
journalctl -u containerd --since "30 minutes ago" --no-pager
journalctl -k --since "30 minutes ago" --no-pager
~~~

Tên service runtime có thể là **containerd**, **crio** hoặc khác; một số node managed dùng hệ thống log riêng. **Không mặc định truy cập journal nếu RBAC/host policy không cho phép**. Cần lưu dấu thời gian và node, vì một sự kiện Pod được reschedule sang node khác có thể tạo log ở nhiều host.

## 5. Log rotation, retention và disk pressure

Nếu ứng dụng ghi **10 MB/phút**, sau một giờ nó có thể tạo khoảng **600 MB log**, chưa kể các container khác. Ở node có nhiều Pod, việc log tăng đột biến dễ chiếm đầy **nodefs** trước khi metrics CPU/memory có dấu hiệu bất thường.

Kubelet thường hỗ trợ các cấu hình:

- **containerLogMaxSize:** kích thước tối đa mục tiêu của một file log container trước khi rotation.
- **containerLogMaxFiles:** số file log giữ lại cho mỗi container theo cấu hình kubelet.

Ví dụ **containerLogMaxSize=10Mi** và **containerLogMaxFiles=5** biểu thị chính sách giữ log theo file và số lượng file; không coi tích 50Mi là **mức tối đa tuyệt đối của mọi byte log tại mọi thời điểm**, vì cơ chế rotation/đồng bộ, runtime, container đồng thời và log hệ thống cũng dùng disk.

**Rotation khác retention tập trung:**

| Cơ chế | Mục tiêu | Không thay thế được |
| --- | --- | --- |
| **Kubelet log rotation** | Giới hạn lượng log container lưu cục bộ | Search dài hạn hoặc đảm bảo log được gửi trước khi rotate |
| **Host journald rotation** | Giới hạn journal của hệ điều hành và dịch vụ | Lưu log container trong backend tập trung |
| **Log collector** | Đọc, parse, gắn nhãn và gửi log đi | Không bảo đảm an toàn khi backend mất nếu không có buffer/giám sát |
| **Backend retention** | Giữ dữ liệu theo thời gian, phân quyền truy cập | Dung lượng node hoặc sức khỏe collector |

**Giảm log tại nguồn** thường hiệu quả hơn tăng disk vô hạn. Không ghi mỗi request thành nhiều dòng debug ở production nếu không cần; tránh đưa access token, thông tin cá nhân, secrets hoặc payload nhạy cảm vào logs. Khi bật debug tạm thời, quy định thời hạn và tiêu chí tắt.

### Khi log quá lớn

1. Đối chiếu log rate theo **namespace/service/container** và mốc rollout hoặc thay đổi log level.
2. Xem nodefs còn bao nhiêu byte/inode; xác định log container hay OS journal đang dùng disk.
3. Kiểm tra collector có backlog, bị drop hoặc bị lỗi kết nối backend không.
4. Giảm nguồn tạo log hoặc điều chỉnh retention/rotation theo runbook; không xóa trực tiếp file log đang được runtime quản lý.
5. Xác minh 5xx/latency, Pod Evicted và DiskPressure đã phục hồi; theo dõi log rate sau thay đổi.

Một file đã bị xóa nhưng **process vẫn giữ file descriptor mở** có thể còn chiếm dung lượng cho tới khi descriptor đóng; lúc đó **du** không thấy file trong cây thư mục nhưng **df** vẫn báo dung lượng đang dùng. Cần phân tích bằng công cụ hệ điều hành có quyền phù hợp, không lặp lại xóa file để “cố giải phóng”.

## 6. Phân biệt nodefs, imagefs và containerfs

Kubelet đo và quản lý nhiều nhóm dữ liệu lưu trữ cục bộ. Các tên **nodefs**, **imagefs**, **containerfs** mô tả các filesystem / nhóm lưu trữ mà kubelet nhận biết; **không bảo đảm mỗi nhóm nằm trên một ổ vật lý riêng**.

| Nhóm | Thường chứa gì | Rủi ro vận hành |
| --- | --- | --- |
| **nodefs** | Không gian kubelet dùng cho Pod logs, local Pod volumes và một phần dữ liệu runtime/OS tùy layout | Log/emptyDir đột biến, journal, filesystem host đầy |
| **imagefs** | Image content và có thể một phần writable layer tùy layout | Pull/unpack thất bại, image GC, ImagePullBackOff |
| **containerfs** | Có thể là filesystem riêng cho writable layers và dữ liệu container trên runtime hỗ trợ | Writable layer tăng dù image store còn dư dung lượng |

**containerfs** là khả năng phụ thuộc runtime, phiên bản Kubernetes và triển khai cụ thể; không phải mọi cluster đều expose nó thành filesystem tách biệt. Khi node có **một ổ gốc dùng chung**, logs, image, writable layers và dữ liệu OS có thể cạnh tranh cùng một filesystem. Khi dùng nhiều ổ, cần xác định **mountpoint nào thực sự đầy** thay vì nhìn mỗi dung lượng ổ gốc.

### Dữ liệu ephemeral của Pod gồm những gì?

Kubernetes có resource **ephemeral-storage** cho local ephemeral storage. Những thành phần thường tham gia phép tính sử dụng local ephemeral storage của Pod gồm:

- Dữ liệu ghi vào **container writable layer**.
- Nội dung **emptyDir** loại lưu trên disk.
- **Log container** do runtime/kubelet quản lý theo cơ chế hỗ trợ.

Các phần lưu trữ khác trên node, như image cache, OS journal hoặc hostPath, **không nên mặc định được tính vào limit ephemeral-storage của một Pod**. Khả năng đo/áp dụng giới hạn còn phụ thuộc layout filesystem, kubelet, chế độ đo bằng quét thư mục hay project quota và phiên bản nền tảng.

### Ví dụ giới hạn local ephemeral storage

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      containers:
        - name: worker
          image: registry.example.org/shop/report-worker:v3
          resources:
            requests:
              cpu: "200m"
              memory: "256Mi"
              ephemeral-storage: "1Gi"
            limits:
              memory: "512Mi"
              ephemeral-storage: "2Gi"
          volumeMounts:
            - name: scratch
              mountPath: /work
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: "1Gi"
~~~

**Phân biệt ba ý:**

1. **ephemeral-storage request: 1Gi** là thông tin scheduler dùng khi xét khả năng đặt Pod, không phải một vùng disk được cấp riêng hay một quota ghi tuyệt đối ở cấp OS.
2. **ephemeral-storage limit: 2Gi** là ngưỡng dùng để kubelet đánh giá sử dụng local ephemeral storage của Pod/container và có thể **evict Pod** khi vượt theo cách tính được hỗ trợ; nó không bảo đảm mọi thao tác ghi sẽ bị kernel chặn chính xác ở 2Gi.
3. **emptyDir.sizeLimit: 1Gi** giới hạn dữ liệu trong emptyDir theo cơ chế hỗ trợ; không thay thế giới hạn ephemeral-storage của toàn Pod, vì logs và writable layer cũng tiêu thụ tài nguyên.

Với **emptyDir medium: Memory**, dữ liệu nằm trên **tmpfs** và được tính vào **memory** của container ghi dữ liệu, không phải local ephemeral-storage dạng disk. Dùng tmpfs không có nghĩa được cấp memory miễn phí; ứng dụng có thể chịu memory pressure/OOMKilled.

### local ephemeral storage khác PersistentVolume

Một **PersistentVolume (PV/PVC)** có lifecycle, topology, quota và cơ chế lưu trữ riêng. Không nên chuyển dữ liệu nghiệp vụ bắt buộc phải bền vững vào **emptyDir** hoặc writable layer của container: dữ liệu ephemeral có thể mất khi Pod bị xóa hoặc tái tạo trên node khác.

Filesystem của volume do CSI mount có thể đầy dù **nodefs còn trống**, và ngược lại. Khi một Pod báo lỗi **no space left on device**, cần xác định **đường dẫn và mountpoint đích** thay vì lập tức tăng ephemeral-storage request.

## 7. DiskPressure, inode exhaustion và eviction

Kubelet theo dõi tín hiệu còn lại về **dung lượng** và **inode**, cùng các loại pressure khác như **MemoryPressure** hoặc **PIDPressure**. Nếu ngưỡng eviction đạt, node có thể được đánh dấu **DiskPressure** và kubelet tiến hành garbage collection hoặc evict Pod theo cơ chế ưu tiên của nó.

~~~mermaid
flowchart TD
    A["Image / log / emptyDir / writable layer / OS data tăng"] --> B{"Filesystem hoặc inode chạm ngưỡng?"}
    B -->|Không| C["Node vận hành bình thường; tiếp tục đo"]
    B -->|Có| D["Kubelet phát hiện DiskPressure"]
    D --> E["Thử thu hồi dữ liệu có thể GC"]
    E --> F{"Đã đủ khoảng trống?"}
    F -->|Có| G["Theo dõi sau GC"]
    F -->|Không| H["Kubelet có thể evict Pod"]
    H --> I["Controller tạo Pod thay thế nếu còn mong muốn"]
    I --> J{"Node phù hợp còn đủ capacity?"}
    J -->|Có| K["Pod mới được schedule và khởi động"]
    J -->|Không| L["Pending / có thể mất backend phục vụ"]
~~~

Điểm cần nhớ:

- **DiskPressure** có thể liên quan **bytes available** hoặc **inodes free**; **df -h** tốt nhưng chưa đủ, cần **df -i**.
- Kubelet có các ngưỡng **evictionHard**, **evictionSoft** và điều kiện chuyển Node Condition; giá trị mặc định, grace period và cách áp dụng khác theo cấu hình/phiên bản.
- **Evicted** là trạng thái Pod bị thu hồi. Nếu workload được Deployment quản lý, controller có thể tạo Pod mới, nhưng scheduler có thể gặp **node taint, thiếu capacity, topology constraint** hoặc Pod mới pull image thất bại.
- Pod có **ephemeral-storage limit** thấp hơn mức sử dụng hợp lệ có thể bị evict ngay cả khi node chưa DiskPressure.
- Kubelet cố GC image/container khi thích hợp, nhưng dữ liệu đang dùng hoặc nhiều writer liên tục có thể làm việc thu hồi không đủ.

### Kiểm tra DiskPressure ở tầng Kubernetes

~~~bash
kubectl get nodes
kubectl describe node NODE_NAME
kubectl get pods -A -o wide --field-selector spec.nodeName=NODE_NAME
kubectl get events -A --sort-by=.lastTimestamp
kubectl top node NODE_NAME
~~~

**kubectl top** thường cho CPU/memory, **không phải phép đo đầy đủ disk/inode**. Lệnh describe node hiển thị Conditions, Capacity/Allocatable và các event được ghi lại; để hiểu **filesystem nào đầy**, cần host metrics, runtime metrics hoặc quyền kiểm tra node.

### Kiểm tra filesystem ở host Linux

~~~bash
# Trên node theo quyền vận hành được cấp
df -hT
df -i
lsblk -f
findmnt
du -x -h -d 1 /var/log
du -x -h -d 1 /var/lib
~~~

**df** đo dữ liệu filesystem; **du** cộng các file nhìn thấy theo cây thư mục và có thể khác df vì open-deleted files, snapshot/layer metadata, reserved blocks hoặc mountpoint. **-x** tránh đi xuyên filesystem khác khi dùng du, nhưng vẫn cần biết host layout để chọn thư mục. Đừng kết luận **/var/lib** chắc chắn chứa mọi image hoặc volume; đường runtime và mountpoint khác nhau giữa cluster.

Nếu gặp inode cạn mà vẫn còn nhiều byte trống, hãy tìm nguồn tạo **rất nhiều file nhỏ** như cache, temp files hoặc logs phân mảnh. Không dùng một lệnh xóa theo wildcard trên host production trước khi xác định owner, mountpoint và dữ liệu còn được runtime tham chiếu.

### Node-pressure eviction khác OOMKilled

| Tiêu chí | Pod Evicted do node pressure | Container OOMKilled |
| --- | --- | --- |
| **Ai tác động?** | Kubelet chọn Pod cần thu hồi do pressure | Kernel OOM killer chọn tiến trình khi không cấp phát đủ memory theo cgroup/node |
| **Đơn vị bị ảnh hưởng** | Pod bị đánh dấu Failed/Evicted | Container có thể restart trong cùng Pod theo restartPolicy |
| **Bằng chứng** | Pod reason/message, kubelet events, Node Conditions, disk/memory metrics | Container lastState.terminated.reason, restart count, kernel/runtime logs |
| **Hướng khắc phục** | Đúng tài nguyên node đang pressure, reservations, cleanup policy, capacity, scheduling | Phân tích memory footprint, cgroup limit, leaks, node memory pressure |

Có thể tồn tại liên hệ giữa hai sự cố nhưng không nên đánh đồng. Ví dụ nodefs đầy gây DiskPressure không phải lý do trực tiếp để nói ứng dụng đã OOMKilled.

## 8. Tài nguyên dành cho hệ thống: Capacity và Allocatable

**Node Capacity** là tổng tài nguyên node khai báo. **Node Allocatable** là phần kubelet công bố có thể dành cho Pod theo chính sách reservation/eviction. Scheduler nhìn vào requests của các Pod để xét bố trí và so với khả năng còn lại; nó không cấp một CPU core riêng cho mỗi Pod theo cách vật lý chỉ vì Pod có request.

Các thành phần cần phân biệt:

| Thành phần | Chủ yếu dành cho | Tác động |
| --- | --- | --- |
| **systemReserved** | OS daemons như journald, sshd, time sync và các thành phần hệ thống không do Kubernetes quản lý | Giảm phần tài nguyên công bố cho Pod, giảm khả năng hệ thống bị cạn kiệt |
| **kubeReserved** | kubelet, container runtime, một số Kubernetes node daemons theo cách triển khai | Dự phòng tài nguyên để node tiếp tục quản lý workload |
| **evictionHard / eviction thresholds** | Biên an toàn cho tài nguyên trước khi node không thể hoạt động | Điều khiển áp lực và eviction; một phần ngưỡng được tính vào Allocatable theo tài nguyên |
| **Pod requests** | Phần cần cho workload, gồm Pod thường và DaemonSet có yêu cầu tài nguyên | Scheduler trừ requests khi đánh giá khả năng đặt Pod |
| **Pod limits** | Giới hạn tại runtime hoặc cơ chế đo/evict của kubelet | Không phải công thức trực tiếp để scheduler tính tổng tài nguyên node |

### Ví dụ tính toán đơn giản

Giả sử một node có:

- **8 CPU**, **32Gi memory** làm Capacity được báo.
- **kubeReserved = 0,5 CPU, 1Gi memory**.
- **systemReserved = 0,5 CPU, 1Gi memory**.
- Ngưỡng bảo vệ cho eviction làm giảm thêm khoảng **1Gi memory** được công bố cho Pod.

Khi đó có thể ước lượng:

~~~text
CPU Allocatable ≈ 8 - 0,5 - 0,5 = 7 CPU
Memory Allocatable ≈ 32Gi - 1Gi - 1Gi - 1Gi = 29Gi
~~~

Đây là **ví dụ minh họa**, không phải giá trị bắt buộc trên mọi node: các tài nguyên tính trong Allocatable, đơn vị, overhead và eviction reservation phải kiểm tra từ kubelet thực tế. Không suy ra **số byte/CPU thực dùng còn trống** từ Allocatable: scheduler dùng **requests đã đăng ký**, còn usage thực có thể cao/thấp hơn.

### Vì sao phải dự phòng cho node daemons?

Khi node chạy nhiều container:

- **Kubelet** cần CPU/memory để quản lý Pod lifecycle, probe, volume mounts, image GC và eviction.
- **Container runtime** cần CPU, memory và I/O để pull/unpack image, giữ container/snapshot metadata.
- **CNI/CSI, logging/monitoring agents** cần tài nguyên và đôi khi chạy dưới dạng DaemonSet; các Pod DaemonSet có requests riêng phải được tính trong ngân sách scheduler.
- **Hệ điều hành** còn có page cache, kernel memory, journald và các dịch vụ host.
- **Rollover traffic, image pull burst, restart storm, log spike** có thể tạo đỉnh tải cùng lúc trên nhiều node.

Nếu mọi tài nguyên đều được hứa cho application Pod và không còn headroom, node có thể bị chậm hoặc NotReady đúng lúc cần khôi phục sự cố.

### Ví dụ KubeletConfiguration để thảo luận

~~~yaml
apiVersion: kubelet.config.k8s.io/v1beta1
kind: KubeletConfiguration
kubeReserved:
  cpu: "300m"
  memory: "512Mi"
  ephemeral-storage: "1Gi"
systemReserved:
  cpu: "300m"
  memory: "512Mi"
  ephemeral-storage: "1Gi"
imageGCHighThresholdPercent: 85
imageGCLowThresholdPercent: 80
containerLogMaxSize: "10Mi"
containerLogMaxFiles: 5
evictionHard:
  memory.available: "500Mi"
  nodefs.available: "10%"
  imagefs.available: "15%"
~~~

**Chỉ dùng để đọc hiểu:** áp dụng kubelet config là thay đổi hệ thống, có thể yêu cầu kubelet restart hoặc quy trình quản lý node group của nhà cung cấp. Một cấu hình evictionHard chỉ khai báo một số tín hiệu có thể ảnh hưởng **các default eviction signal còn lại**, tùy chế độ merge/cấu hình; không copy đoạn này như một file cấu hình kubelet production hoàn chỉnh. Hãy kiểm tra phiên bản Kubernetes, runtime, tất cả tín hiệu eviction (gồm inode/containerfs nếu hỗ trợ), cơ chế node provisioning và hướng dẫn của platform.

Việc khai báo **kubeReserved/systemReserved** không đồng nghĩa kernel sẽ cưỡng chế CPU/memory quota tương ứng cho mọi daemon. Chế độ **enforceNodeAllocatable**, việc cấu hình cgroup cho hệ thống/kubelet và khả năng hệ điều hành quyết định cơ chế enforcement. Điều quan trọng là **Node Allocatable báo đúng** và quá trình kiểm soát resource pressure hiệu quả trong thực tế.

### Dữ liệu từ NodeStatus

~~~bash
kubectl get node NODE_NAME -o jsonpath='{.status.capacity}'
kubectl get node NODE_NAME -o jsonpath='{.status.allocatable}'
kubectl describe node NODE_NAME
kubectl get node NODE_NAME -o jsonpath='{.status.conditions}'
~~~

Đọc phần **Allocated resources** trong **describe node** để so tổng **Pod requests** với Allocatable (phụ thuộc vào dữ liệu kubelet/scheduler). Phần trăm requests trong bảng đó **không phải % CPU/memory usage**. Nếu node có DaemonSet requests rất nhỏ nhưng tiến trình thực dùng nhiều tài nguyên, cần xem metrics để phát hiện lệch so với dự phòng.

## 9. Quan sát hệ thống: metric nào hữu ích?

Một dashboard dành cho node nên kết nối tình trạng OS/runtime với khả năng phục vụ của workload, thay vì chỉ hiển thị CPU/memory tổng.

| Lớp | Tín hiệu | Câu hỏi vận hành |
| --- | --- | --- |
| **Dịch vụ** | HTTP/gRPC error rate, latency, số Pod Ready, synthetic probe | Người dùng có bị ảnh hưởng vì node không? |
| **Node conditions** | Ready, DiskPressure, MemoryPressure, PIDPressure | Node có còn nhận workload và xử lý ổn định? |
| **Capacity / scheduling** | Capacity, Allocatable, tổng requests, Pending/FailedScheduling | Có đủ chỗ cho rollout, HPA và thay thế Pod không? |
| **Filesystem** | Bytes available/used, inode free, I/O latency, mountpoint | Filesystem nào sắp đầy và có phải do inode? |
| **Runtime/image** | Image pull failures/duration, image store usage, GC failures | Pod mới khởi động được không? |
| **Logs** | Bytes/sec theo service, collector backlog/drops, host journal size | Log có tạo pressure hoặc mất dữ liệu không? |
| **Pod ephemeral** | Writable layer, disk-backed emptyDir, container logs, Evicted events | Workload nào vượt thiết kế local storage? |
| **Kubelet/runtime** | errors, health, restart, eviction events | Chính thành phần quản lý node có đang thiếu tài nguyên? |

### PromQL minh họa

Giả sử dùng **Prometheus**, **node-exporter** và **kube-state-metrics**. Tên metric và nhãn có thể khác giữa phiên bản hoặc nền tảng.

**Node đang có DiskPressure:**

~~~promql
kube_node_status_condition{
  condition="DiskPressure",status="true"
} == 1
~~~

**Node không Ready** (một trong các phép đo hữu ích):

~~~promql
kube_node_status_condition{
  condition="Ready",status="true"
} == 0
~~~

**CPU Allocatable theo core:**

~~~promql
kube_node_status_allocatable{
  resource="cpu",unit="core"
}
~~~

**Memory Allocatable theo bytes:**

~~~promql
kube_node_status_allocatable{
  resource="memory",unit="byte"
}
~~~

**Disk available trên một mountpoint cụ thể** (thay mountpoint bằng layout node đã xác minh):

~~~promql
node_filesystem_avail_bytes{
  mountpoint="/",fstype!~"tmpfs|overlay"
}
~~~

**Số inode còn trống**, theo mountpoint:

~~~promql
node_filesystem_files_free{
  mountpoint="/",fstype!~"tmpfs|overlay"
}
~~~

Dùng **mountpoint="/"** chỉ cho biết filesystem root nếu root là mountpoint phù hợp; imagefs hoặc Pod logs có thể nằm trên filesystem khác. Cần dựng dashboard theo **node + device + mountpoint**, tránh cộng trùng các mount và so sánh cả bytes lẫn inodes. Nếu thiếu dữ liệu do exporter lỗi, hiển thị **No data** và có cảnh báo giám sát riêng, không coi node khỏe.

### Cảnh báo phải gắn với tác động và hành động

- **Page:** node mất Ready hoặc DiskPressure kéo dài làm giảm replica Ready/SLI dưới ngưỡng; image pulls thất bại rộng khiến rollout không thể khôi phục dịch vụ.
- **Ticket/sớm điều tra:** disk hoặc inode tiến tới ngưỡng, image GC thất bại, log rate tăng, collector buffer sắp đầy, Allocatable không đủ cho capacity N−1.
- **Thông báo sự kiện:** Pod Evicted vì ephemeral-storage limit hoặc một image pull thất bại riêng lẻ, có link đến owner và runbook.

Đừng chỉ đánh page theo “disk 80%” cố định: ngưỡng còn phụ thuộc dung lượng, tốc độ tăng, inode, khả năng GC và SLO. Một node có filesystem lớn sử dụng 80% nhưng còn nhiều headroom khác với node nhỏ sẽ đầy trong vài phút.

## 10. Runbook theo triệu chứng

### Trường hợp A — Pod bị ImagePullBackOff

**Bối cảnh:** Deployment vừa rollout, Pod mới ở trạng thái **ImagePullBackOff**, replicas available giảm.

1. Xem **describe Pod → Events** để phân loại lỗi tag, quyền registry, network, TLS hay disk.
2. Kiểm tra **image và imagePullPolicy** của Pod cùng imagePullSecrets/ServiceAccount và node nơi Pod đang được gán.
3. So sánh lỗi có xảy ra ở **mọi node** hay chỉ node/zone mới; kiểm tra DNS/egress/proxy và registry reachability theo chính sách.
4. Nếu báo **no space left on device**, chuyển sang quy trình DiskPressure; kiểm tra filesystem, inode và image GC trên node tương ứng.
5. Khắc phục bằng sửa reference/credential/network hoặc capacity trong pipeline hợp lệ. Nếu cần rollback, xác nhận digest bản cũ có thể pull và dependency vẫn tương thích.
6. Theo dõi Pod mới chạy, readiness, available replicas và SLI dịch vụ; không kết luận hồi phục chỉ vì image pull hoàn tất.

**Lệnh đầu tiên:**

~~~bash
kubectl -n shop describe deployment checkout-api
kubectl -n shop get pods -l app=checkout-api -o wide
kubectl -n shop describe pod CHECKOUT_POD
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl describe node NODE_NAME
~~~

### Trường hợp B — Node DiskPressure, Pod Evicted

**Bối cảnh:** một node báo DiskPressure, nhiều Pod bị **Evicted**, các replica mới Pending hoặc chậm Ready.

1. Từ **describe node**, ghi Node Conditions, events và thời điểm pressure bắt đầu.
2. Từ **describe Pod bị Evicted**, đọc reason/message để biết thiếu loại tài nguyên nào; đừng tự mặc định là filesystem root hết byte.
3. Kiểm tra **df -hT và df -i trên đúng node**, tìm mountpoint đầy; xác định nó là nodefs, imagefs hay containerfs theo layout thực tế.
4. Đối chiếu tốc độ tăng log, runtime image store, writable layer, emptyDir, host journal và các writer khác.
5. Xác minh image/container GC và log rotation đang hoạt động, cùng các giới hạn ephemeral-storage của workload; ưu tiên giảm nguồn ghi log/file tạm hoặc sửa workload gây tăng vô hạn.
6. Với pressure kéo dài, quyết định bổ sung/tái phân bổ disk hoặc thay node theo quy trình platform. **Không xóa trực tiếp thư mục kubelet/runtime, volume hay file log đang được quản lý**.
7. Xác nhận Node Conditions hồi phục, không còn Evicted mới, Pod được schedule/Ready và lỗi phía Service giảm.

**Đối chiếu trạng thái Pod trên node:**

~~~bash
kubectl get pods -A -o wide --field-selector spec.nodeName=NODE_NAME
kubectl describe node NODE_NAME
kubectl get events -A --sort-by=.lastTimestamp
kubectl top node NODE_NAME
~~~

### Trường hợp C — Log tăng đột biến, API logs không đủ lịch sử

**Bối cảnh:** service phát sinh nhiều exception, log collector rớt bản ghi, disk sử dụng tăng nhanh.

1. Xác định application version, log level, traffic và error rate có đổi đồng thời không.
2. So sánh **kubectl logs hiện hành**, **--previous**, collector throughput, queue/backpressure và backend ingestion.
3. Đọc cấu hình **containerLogMaxSize/containerLogMaxFiles** ở node và retention ở hệ thống log tập trung.
4. Kiểm tra host filesystem thực tế, journal và file descriptors mở; nếu log bị rotate nhanh hơn collector đọc, có nguy cơ mất log.
5. Giảm log noise tại ứng dụng, điều chỉnh collector capacity/rotation có kiểm soát, đồng thời bảo đảm bảo mật nội dung log.
6. Sau thay đổi, đo log rate, collector drops, disk/inode và khả năng truy xuất log của một request mẫu.

### Trường hợp D — Pod Pending dù CPU đang dùng thấp

**Bối cảnh:** HPA yêu cầu thêm Pod nhưng scheduler trả **Insufficient cpu** hoặc **Insufficient ephemeral-storage**.

1. Xem **Allocated resources / Allocatable** trên node; hiểu requests đã chiếm phần có thể schedule.
2. Kiểm tra **Pod requests**, DaemonSet overhead, kube/system reservations, topology spread, taint/toleration và quota namespace.
3. Phân biệt **CPU/memory actual usage** với **requests**; usage thấp không chứng minh scheduler còn chỗ.
4. Đánh giá node pool capacity, autoscaler, khả năng tăng node, resource request hợp lý và giới hạn failure domain.
5. Xác minh sau thay đổi: Pod Pending giảm, rollout hoàn tất, không gây DiskPressure/MemoryPressure hoặc làm xấu SLI.

## 11. Bài lab thực hành trong namespace riêng

**Môi trường:** cluster lab/staging có quyền tạo namespace/Pod, có metric server nếu muốn dùng kubectl top. Không chạy phép thử làm đầy filesystem hay xóa cache trên node dùng chung. Chọn image từ registry được phép và namespace chưa có tài nguyên thuộc người khác.

### Bài A — Quan sát image pull và cache

Tạo namespace:

~~~bash
kubectl create namespace nodeops-lab
kubectl get nodes -o wide
~~~

Lưu thành **image-demo.yml** trên máy thực hành:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: image-demo
  namespace: nodeops-lab
spec:
  restartPolicy: Never
  containers:
    - name: app
      image: busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-c"]
      args: ["echo 'image ready'; sleep 120"]
      resources:
        requests:
          cpu: "20m"
          memory: "16Mi"
          ephemeral-storage: "16Mi"
        limits:
          memory: "64Mi"
          ephemeral-storage: "64Mi"
~~~

~~~bash
kubectl apply -f image-demo.yml
kubectl -n nodeops-lab get pod image-demo -o wide
kubectl -n nodeops-lab describe pod image-demo
kubectl -n nodeops-lab logs image-demo
~~~

Trong Events, ghi nhận kubelet có kéo image mới hay dùng image sẵn trên node. Kết quả phụ thuộc node thực tế và cache đang có. Không suy luận mọi node đều đã cache image chỉ vì Pod này khởi động thành công.

**Tùy chọn tái hiện ImagePullBackOff:** dùng một **tag cố ý không tồn tại** trong namespace lab (ví dụ sửa image của Pod thử nghiệm thành tag bất hợp lệ rồi tạo lại Pod) và đọc Events; không cần thao tác với registry credentials thật. Nếu image registry bị chặn trong môi trường, ghi nhận đó là giới hạn của lab thay vì suy đoán do sai tag.

### Bài B — Quan sát ephemeral-storage và log trong phạm vi nhỏ

Lưu thành **disk-demo.yml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: disk-demo
  namespace: nodeops-lab
spec:
  restartPolicy: Never
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "starting bounded write"
          dd if=/dev/zero of=/scratch/sample.bin bs=1M count=8
          ls -lh /scratch
          echo "bounded write complete"
          sleep 120
      resources:
        requests:
          cpu: "20m"
          memory: "16Mi"
          ephemeral-storage: "16Mi"
        limits:
          memory: "64Mi"
          ephemeral-storage: "64Mi"
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: "32Mi"
~~~

Ứng dụng chỉ ghi **8Mi**, thấp hơn giới hạn emptyDir và ephemeral-storage được khai báo; mục tiêu là quan sát chứ không gây DiskPressure.

~~~bash
kubectl apply -f disk-demo.yml
kubectl -n nodeops-lab logs disk-demo
kubectl -n nodeops-lab describe pod disk-demo
kubectl -n nodeops-lab get pods -o wide
~~~

Ghi nhận Pod được schedule ở node nào, số byte file tạo ra, log xuất hiện thế nào và **ephemeral-storage request** trong PodSpec. Nếu có công cụ observability, so sánh writable layer/emptyDir/log usage với nodefs free trước và sau. Không cố tăng dd cho tới khi node đầy; nếu muốn thử eviction phải dùng môi trường cô lập và giới hạn rõ ràng do nhóm platform phê duyệt.

### Bài C — Phân tích Capacity và Allocatable không thay cấu hình node

~~~bash
kubectl get nodes
kubectl describe node NODE_NAME
kubectl get node NODE_NAME -o jsonpath='{.status.capacity}'
kubectl get node NODE_NAME -o jsonpath='{.status.allocatable}'
kubectl get pods -A -o wide --field-selector spec.nodeName=NODE_NAME
~~~

Lập bảng ngắn từ output:

| Tài nguyên | Capacity | Allocatable | Ý nghĩa chênh lệch |
| --- | --- | --- | --- |
| CPU | Giá trị thực từ NodeStatus | Giá trị thực từ NodeStatus | Phần được dự phòng cho hệ thống theo policy |
| Memory | Giá trị thực | Giá trị thực | Reservations và eviction headroom |
| Ephemeral storage | Giá trị thực | Giá trị thực | Dự phòng disk và cách node báo tài nguyên |
| Pods | Số Pod tối đa node công bố | Số Pod allocatable | Giới hạn khả năng đặt Pod trên node |

Thảo luận tại sao một Pod request **1 CPU** có thể Pending khi **kubectl top node** còn báo CPU usage thấp: scheduler dựa trên requests đã đăng ký, cấu hình topology và Allocatable.

### Dọn lab

~~~bash
kubectl -n nodeops-lab delete pod image-demo disk-demo
kubectl delete namespace nodeops-lab
~~~

Chỉ xóa namespace nếu chính bạn tạo riêng cho lab và đã xác minh không chứa tài nguyên khác cần giữ.

## 12. Tình huống tổng hợp: node đầy disk trong đợt rollout

Nhóm checkout-api chuẩn bị cập nhật từ phiên bản v1.3 sang v1.4. Sau rollout, một Pod mới hiện **ImagePullBackOff**, hai Pod cũ tiếp tục chạy nhưng latency tăng. Kubelet node mục tiêu báo **DiskPressure**.

**Bằng chứng thu thập:**

1. **describe Pod** cho thấy runtime không unpack được image mới vì **no space left on device**.
2. **describe node** có Condition DiskPressure; tại host, **df -hT** cho thấy image/runtime mountpoint còn rất ít dung lượng.
3. **du** và runtime inventory cho thấy image cache lớn nhưng nhiều layer còn được Pod dùng; đồng thời log của một DaemonSet tăng nhanh sau thay đổi log level.
4. **kubectl top** vẫn thấy CPU/memory ở mức vừa phải; điều này không bác bỏ disk pressure.
5. Scheduler vẫn có thể đang cố đặt Pod vào node khác tùy constraints; nếu các node khác cũng thiếu image/disk, rollout vẫn bị kẹt.

**Phương án hợp lý:**

- Giữ bằng chứng, ưu tiên giảm log rate bất thường và khôi phục log rotation/collector.
- Đánh giá node filesystem capacity, GC và khả năng thay/scale node; không xóa tùy ý content store của runtime.
- Xác nhận image v1.4 đúng digest, khả năng pull và đủ capacity cho surge; cân nhắc giảm image size trong pipeline.
- Nếu SLI xấu đi, áp dụng mitigation/rollback theo quy trình và kiểm tra image cũ còn có thể pull; không coi rollback luôn lập tức thành công.
- Sau phục hồi, xác nhận Pod mới Ready, Deployment Available đạt yêu cầu, DiskPressure biến mất và 5xx/latency trở lại SLO.

Kết luận nguyên nhân cần nêu rõ **filesystem nào đầy**, dữ liệu nào làm đầy, vì sao GC/rotation chưa đủ và tại sao vấn đề trở thành gián đoạn khi rollout. Đây là các bằng chứng hữu ích hơn câu “node hết tài nguyên”.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm đúng |
| --- | --- | --- |
| Xem ImagePullBackOff là lỗi registry mặc định | Bỏ sót disk, credentials, TLS hoặc architecture | Đọc Pod Events và phân loại trước |
| Dùng tag có thể ghi đè với IfNotPresent mà không quản lý digest | Các node có thể chạy khác nội dung | Pin digest và quản lý release bất biến |
| Xóa trực tiếp thư mục runtime để giải phóng disk | Hỏng snapshot/container, mất khả năng phục hồi | Dùng GC và runbook của runtime/platform |
| Cộng kích thước image như dữ liệu độc lập | Tính sai lượng disk có thể thu hồi | Xem shared layers, snapshot và usage thực |
| Chỉ đo df -h mà bỏ qua inode | Bỏ sót lỗi quá nhiều file nhỏ | Đo cả df -i và mountpoint |
| Coi emptyDir là dữ liệu bền vững | Mất dữ liệu khi Pod bị thay thế | Dùng PV hoặc cơ chế lưu trữ phù hợp |
| Nghĩ emptyDir dùng Memory không tiêu thụ giới hạn RAM | Pod có thể OOMKilled | Tính tmpfs vào memory footprint |
| Coi kubectl logs là lưu trữ lâu dài | Mất log khi rotation/Pod/node biến mất | Log pipeline tập trung với retention |
| Không kiểm tra log rate sau khi bật debug | Nodefs đầy, collector drop | Giới hạn log level/thời gian, theo dõi ingestion |
| Dùng kubectl top để kết luận node không thiếu disk | top chủ yếu đo CPU/memory | Dùng nodefs/imagefs/containerfs và inode metrics |
| Nhầm Capacity với Allocatable | Scheduler Pending dù usage thấp | Kiểm tra reservations và requests thực tế |
| Đặt reservations quá thấp | Kubelet/runtime/OS thiếu tài nguyên khi spike | Dự phòng theo metrics hệ thống và kiểm thử |
| Chỉ tăng disk cho mọi Node DiskPressure | Không sửa log flood, leak hay GC hỏng | Tìm nguồn tăng, chọn cleanup/limit/capacity tương ứng |
| Thấy một Pod Evicted rồi chỉ restart Pod | Sự cố lặp lại khi node vẫn pressure | Chẩn đoán node và tác động tới Deployment/Service |
| Sửa kubelet config trên node đang chạy mà không có quy trình | Tạo cấu hình lệch hoặc downtime | Thực hiện qua node lifecycle/GitOps theo platform |

## 14. Checklist hoàn thành công tác vận hành node

Trước khi kết luận node và workload ổn định, xác minh:

- **Image:** tag/digest đúng, registry/credentials/DNS/egress hoạt động, image GC không lỗi, có kế hoạch image size/cache và rollback.
- **Logs:** stdout/stderr được thu thập, kubelet/runtime/journal có quan sát, rotation và retention rõ ràng, collector không backlog/drop kéo dài.
- **Filesystem:** biết mountpoint nodefs/imagefs/containerfs thực, đo cả bytes và inode, phân biệt image cache với local ephemeral Pod data, PV/CSI và OS journal.
- **Reservations:** CPU/memory/ephemeral-storage Allocatable có giải thích được bằng chính sách; kubelet, runtime, OS và DaemonSet có headroom hợp lý.
- **Scheduling:** các requests, ResourceQuota, topology và số Pod/Node phù hợp cho rollout/HPA và tình huống mất một node.
- **Sự cố:** Node Conditions Ready/DiskPressure/MemoryPressure ổn, không tiếp tục phát sinh Pod Evicted/Pending bất thường.
- **Dịch vụ:** Deployment Available, EndpointSlice có backend khỏe, SLI lỗi/độ trễ và synthetic checks đã về ngưỡng.
- **Quy trình:** thay đổi thuộc manifest/config quản lý tập trung, có review/rollback, incident timeline và owner cập nhật.

**Nguyên tắc cốt lõi:** quản lý image, log, filesystem và tài nguyên hệ thống là một phần của **khả năng khôi phục workload trên Kubernetes**. Node chỉ thật sự sẵn sàng khi có đủ năng lực pull và chạy Pod, ghi/thu hồi dữ liệu tạm, duy trì kubelet/runtime/OS và tiếp tục cung cấp dịch vụ theo trạng thái mong muốn ngay cả lúc tải tăng hoặc có gián đoạn.
