# Sử dụng logs, exec, attach, port-forward và cp với quyền phù hợp

## 1. Mục tiêu và bối cảnh

Trong Kubernetes, Pod và container thường không có giao diện quản trị trực tiếp như một máy chủ truyền thống. Khi một Deployment không phục vụ được HTTP, Pod liên tục khởi động lại hoặc ứng dụng cần kiểm tra kết nối nội bộ, người vận hành thường dùng **`kubectl logs`, `exec`, `attach`, `port-forward` và `cp`** để lấy bằng chứng hoặc chẩn đoán.

Những lệnh này không có mức độ rủi ro như nhau:

- **`logs`** đọc luồng đầu ra của container, hữu ích khi kiểm tra khởi động, lỗi và yêu cầu đến ứng dụng; log có thể chứa dữ liệu nhạy cảm.
- **`exec`** khởi chạy một tiến trình mới **bên trong container đang chạy**, có thể làm thay đổi tệp, kết nối và trạng thái ứng dụng.
- **`attach`** kết nối với luồng stdin/stdout/stderr của **tiến trình đang chạy** trong container; nếu stdin được mở, thao tác nhập có thể tác động trực tiếp lên tiến trình đó.
- **`port-forward`** tạo kết nối chuyển tiếp tạm thời từ máy của người vận hành đến cổng trong một Pod; có thể làm lộ dịch vụ nội bộ trên máy người vận hành nếu bind sai địa chỉ.
- **`cp`** sao chép tệp giữa máy cục bộ và container; thường sử dụng cơ chế `exec` và chương trình `tar` bên trong container.

Bài này thuộc chương **kubectl và kubeconfig** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, phục vụ mục tiêu triển khai, cập nhật, giám sát và khắc phục sự cố workload Kubernetes theo trạng thái mong muốn và nguyên tắc vận hành an toàn. Sau bài học, bạn cần phân biệt rõ công dụng, cách dùng, quyền RBAC cần thiết và giới hạn của năm lệnh; thực hiện một lab có thể dọn sạch trên cluster thử nghiệm; và tránh dùng nhầm cluster, namespace hoặc danh tính.

## 2. Trước mọi lệnh: xác định context, namespace, Pod và container

`kubectl` gửi yêu cầu đến Kubernetes API server bằng thông tin trong **kubeconfig**: `cluster` (địa chỉ API server và cấu hình TLS), `user` (cơ chế xác thực), `context` (kết hợp cluster, user và namespace mặc định). Kubeconfig quyết định **đang gửi lệnh tới đâu và dùng danh tính nào**, còn RBAC quyết định danh tính đó có được thao tác hay không.

```mermaid
flowchart LR
    A["Máy vận hành<br/>kubectl + kubeconfig"] -->|"TLS + xác thực"| B["Kubernetes API server"]
    B --> C{"RBAC cho phép?"}
    C -->|"Không"| D["403 Forbidden"]
    C -->|"Có"| E["Pod/subresource hoặc luồng streaming"]
    E --> F["Kubelet và container"]
```

Kiểm tra trước:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT get namespaces
kubectl --context LAB_CONTEXT -n kubectl-lab get pods -o wide
```

Trong toàn bộ bài, **`LAB_CONTEXT` là tên giả định**: thay bằng context cluster lab mà bạn đã tự xác minh. `kubectl-lab` là namespace riêng sẽ được tạo ở mục 9. Trước khi tạo namespace, lệnh cuối có thể báo `NotFound`; đó là điều bình thường. Không dùng những ví dụ có thao tác ghi vào cluster production nếu chưa có quy trình và quyền được phê duyệt.

Để xem container trong một Pod nhiều container:

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab get pods
kubectl --context LAB_CONTEXT -n kubectl-lab get pod WEB_POD_NAME -o jsonpath='{.spec.containers[*].name}'
```

Thay `WEB_POD_NAME` bằng tên Pod thực tế sau khi liệt kê. Tùy thao tác, có thể chỉ rõ `-c nginx` (container đích). Nếu không nêu `-c`, `kubectl` có thể dùng container được chọn theo annotation `kubectl.kubernetes.io/default-container` hoặc container đầu tiên; vì vậy trên Pod nhiều container nên luôn chỉ rõ.

| Thành phần | Ví dụ trong bài | Ý nghĩa |
| --- | --- | --- |
| Context | `LAB_CONTEXT` | Đích cluster và danh tính trong kubeconfig |
| Namespace | `kubectl-lab` | Phạm vi của Pod/Deployment/Service |
| Pod | `WEB_POD_NAME` | Bản thể workload đang chạy, không nhất thiết ổn định khi rollout |
| Container | `nginx` hoặc `shell` | Đích cụ thể khi Pod có nhiều container |
| `--context` / `-n` / `-c` | Các cờ dùng cùng lệnh | Giảm rủi ro chạy nhầm cluster, namespace và container |

> Cẩn trọng với kubeconfig: không chia sẻ tệp chứa token, client certificate hoặc cấu hình truy cập nhạy cảm. Khi đang chẩn đoán production, ưu tiên lệnh chỉ đọc và kiểm tra danh tính trước khi bật phiên tương tác.

## 3. `kubectl logs` — đọc stdout/stderr và dấu vết restart

### 3.1. Mục đích và cách dùng

`kubectl logs` lấy log mà runtime/kubelet ghi nhận từ **stdout/stderr** của container. Nó không mặc định đọc mọi file log trong filesystem của container, không thay thế hệ thống lưu log tập trung và không bảo đảm giữ được log sau khi Pod bị xóa hoặc vượt giới hạn xoay vòng log trên node.

```bash
# Đọc 100 dòng gần nhất của container nginx trong Pod
kubectl --context LAB_CONTEXT -n kubectl-lab logs pod/WEB_POD_NAME -c nginx --tail=100

# Theo dõi log mới, có timestamp; Ctrl+C để dừng client
kubectl --context LAB_CONTEXT -n kubectl-lab logs pod/WEB_POD_NAME -c nginx --follow --timestamps

# Chỉ lấy log gần đây
kubectl --context LAB_CONTEXT -n kubectl-lab logs pod/WEB_POD_NAME -c nginx --since=10m

# Xem log của lần container trước nếu container đã restart
kubectl --context LAB_CONTEXT -n kubectl-lab logs pod/WEB_POD_NAME -c nginx --previous
```

Trong các lệnh trên:

| Tùy chọn | Dùng khi nào | Giới hạn |
| --- | --- | --- |
| `--tail=100` | Muốn bắt đầu với phạm vi nhỏ, tránh ngập terminal | Có thể bỏ sót lỗi cũ hơn |
| `--follow` / `-f` | Theo dõi sự kiện mới khi tái hiện lỗi | Không bảo đảm ứng dụng vẫn ghi log sau khi Pod bị thay thế |
| `--timestamps` | Cần so khớp thời gian với Events, rollout, metric | Đồng bộ giờ trên hệ thống vẫn quan trọng |
| `--since=10m` / `--since-time=...` | Khoanh vùng một khoảng thời gian | Phụ thuộc dữ liệu log còn lưu trên node |
| `--previous` / `-p` | Container vừa crash/restart trong **cùng Pod** | Không truy xuất “Pod trước” do Deployment thay thế; nếu không có instance trước có thể báo lỗi |
| `--all-containers=true` | Xem log các container trong cùng Pod | Có thể trộn nguồn; nên thêm tên/prefix hoặc đọc từng container |

Với Deployment, cách tiện lợi là:

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab logs deployment/web --tail=50
kubectl --context LAB_CONTEXT -n kubectl-lab logs -l app=web --all-containers=true --prefix=true --tail=30
```

Khi có nhiều Pod, lệnh nhắm `deployment/web` có thể chỉ chọn một Pod phù hợp; cách dùng selector `-l` sẽ có yêu cầu quyền liệt kê Pod và có thể cần cấu hình số request song song khi theo dõi nhiều nguồn. Nếu lỗi `CrashLoopBackOff`, hãy kết hợp `logs --previous` với `describe pod` và Events để biết nguyên nhân kết thúc tiến trình.

### 3.2. Phạm vi bảo mật của log

Tài khoản chỉ có quyền đọc Deployment chưa chắc có quyền đọc log: API dùng **subresource `pods/log`**. Việc cấp quyền xem log có thể làm lộ bearer token, chuỗi kết nối, dữ liệu người dùng hoặc thông tin nội bộ nếu ứng dụng ghi chúng ra stdout/stderr. Không chép nguyên log nhạy cảm vào ticket, chat hoặc kho mã; cần lọc/che dữ liệu theo quy định hệ thống.

## 4. `kubectl exec` — khởi chạy lệnh mới trong container

### 4.1. Cú pháp

```bash
# Một lệnh không tương tác
kubectl --context LAB_CONTEXT -n kubectl-lab exec pod/WEB_POD_NAME -c nginx -- ls /tmp

# Thử tiến trình shell mới trong container có /bin/sh
kubectl --context LAB_CONTEXT -n kubectl-lab exec -it pod/WEB_POD_NAME -c nginx -- /bin/sh
```

Dấu phân cách **`--`** đánh dấu phần bắt đầu lệnh chạy **trong container**; các cờ ở trước dấu này do `kubectl` xử lý. `-i` giữ stdin mở; `-t` xin cấp terminal (TTY). Với pipeline, automation hoặc môi trường không có TTY, thường bỏ `-t`. Thoát shell bằng `exit`.

`exec` không SSH vào node và không khởi tạo Pod mới. Tiến trình chạy trong môi trường runtime/container được chỉ định, với quyền OS, filesystem, network namespace và giới hạn bảo mật của container đó. Một image kiểu *distroless* hoặc *scratch* có thể không chứa `sh`, `bash`, `ls` hay `tar`; lỗi `executable file not found` không có nghĩa cluster hỏng.

Vì có khả năng đọc Secret đã mount, sửa file hoặc gọi API nội bộ, quyền `exec` **mạnh hơn quyền chỉ đọc log**. Khi cần điều tra:

1. Dùng `logs`, `describe`, Events và metrics trước để thu thập bằng chứng.
2. Chỉ `exec` khi có lý do kỹ thuật cụ thể; ưu tiên lệnh ít tác động như `id`, `pwd`, `ls`.
3. Tránh cài package, sửa cấu hình hay cập nhật dữ liệu ứng dụng trực tiếp trong container đang chạy; những thay đổi này có thể bị mất khi Pod được tạo lại và đi ngược cơ chế trạng thái mong muốn.
4. Nếu image không có công cụ debug, cân nhắc quy trình debug Pod/ephemeral container đã được cho phép. Cơ chế đó có RBAC và chính sách admission riêng, không được coi là quyền mặc định của `exec`.

## 5. `kubectl attach` — gắn vào tiến trình chính đang chạy

`attach` kết nối vào **stdin/stdout/stderr của container hiện hữu**; nó không tạo một shell mới. Điều này khác với `exec`:

| Điểm so sánh | `exec` | `attach` |
| --- | --- | --- |
| Tiến trình đích | Khởi chạy **tiến trình mới** trong container | Gắn vào **tiến trình đang tồn tại** trong container |
| Tương tác | Có thể mở `sh` khi image cung cấp | Chỉ nhập lệnh nếu tiến trình hiện hữu xử lý stdin tương tác |
| Trường hợp phù hợp | Chạy lệnh chẩn đoán, kiểm tra file, network | Tiếp tục phiên ứng dụng/REPL/shell đã tạo với stdin + TTY |
| Rủi ro | Lệnh có thể sửa hệ thống/file/dữ liệu | Có thể gửi input trực tiếp làm thay đổi hoặc kết thúc tiến trình chính |
| Quyền API | Thường `create` trên `pods/exec` | Thường `create` trên `pods/attach` |

Ví dụ lab ở mục 9 tạo Pod `shell-demo` với tiến trình chính `/bin/sh` và `stdin: true`, `tty: true`:

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab attach -it pod/shell-demo -c shell
```

Khi đã kết nối, thử `pwd` hoặc `echo attached`. Lệnh `exit` sẽ kết thúc **shell đang là tiến trình chính của container**; trong ví dụ lab, Pod `shell-demo` có `restartPolicy: Never` nên có thể chuyển sang `Completed`. Với container production, việc gắn vào stdin có thể ảnh hưởng trực tiếp tiến trình ứng dụng; thường không cần `attach` để chỉ xem log.

Nếu container không có stdin/TTY hoặc ứng dụng không đọc stdin, `attach -it` không biến nó thành terminal tương tác. Khi chỉ cần đọc output, `logs --follow` thường rõ ràng hơn.

## 6. `kubectl port-forward` — mở đường truy cập tạm đến cổng Pod

`port-forward` thiết lập luồng qua Kubernetes API để chuyển tiếp cổng từ máy đang chạy `kubectl` đến một Pod. Lệnh thường dùng để kiểm tra một ứng dụng hoặc API chỉ lắng nghe trong cluster, **không cấp IP public, không tạo Ingress và không thay thế Service/LoadBalancer**.

```bash
# Ánh xạ cổng localhost:8080 đến cổng 80 của Pod được Service web chọn
kubectl --context LAB_CONTEXT -n kubectl-lab port-forward service/web 8080:80 --address 127.0.0.1
```

Lệnh giữ terminal ở trạng thái mở; dùng terminal khác truy cập `http://127.0.0.1:8080` bằng trình duyệt hoặc HTTP client, sau đó nhấn `Ctrl+C` để dừng phiên. Với Service, `kubectl` chọn một Pod phù hợp để chuyển tiếp; đây **không phải cơ chế cân bằng tải production** và phiên có thể đứt khi Pod được thay thế/khởi động lại.

Có thể nhắm trực tiếp Pod:

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab port-forward pod/WEB_POD_NAME 8080:80 --address 127.0.0.1
```

Một số điểm vận hành cần nhớ:

- Mặc định `kubectl port-forward` thường bind localhost; viết rõ `--address 127.0.0.1` để chủ đích chỉ cho máy hiện tại truy cập. Tránh `--address 0.0.0.0` trên máy chia sẻ hoặc có mạng không tin cậy nếu chưa có bảo vệ bổ sung.
- Đường truyền giữa `kubectl` và API server dùng cấu hình xác thực/TLS của kubeconfig; **dịch vụ HTTP local** trên cổng chuyển tiếp có thể không có xác thực riêng. Ai được phép truy cập địa chỉ bind có thể dùng đường hầm đó.
- Khi lỗi `address already in use`, cổng `8080` đã có tiến trình sử dụng: chọn một cổng local khác như `18080:80`.
- Nếu Pod chưa `Running` hoặc port đích không lắng nghe, phiên chuyển tiếp không hoạt động như mong đợi. Kiểm tra readiness, port container, endpoint và log ứng dụng.
- Quyền truy cập `port-forward` có thể cho người dùng vượt qua ranh giới truy cập mạng thông thường của ứng dụng trong cluster; chỉ cấp cho vai trò cần chẩn đoán thật sự.

## 7. `kubectl cp` — chuyển tệp có giới hạn và có chủ đích

`kubectl cp` hỗ trợ sao chép giữa file/directory local và container:

```bash
# Sao chép file local vào /tmp trong container nginx
kubectl --context LAB_CONTEXT -n kubectl-lab cp ./note.txt WEB_POD_NAME:/tmp/note.txt -c nginx

# Sao chép lại từ container về máy hiện tại
kubectl --context LAB_CONTEXT -n kubectl-lab cp WEB_POD_NAME:/tmp/note.txt ./note-from-pod.txt -c nginx
```

Hai lệnh trên yêu cầu file `./note.txt` tồn tại và biến giả `WEB_POD_NAME` đã được thay bằng tên Pod. Dùng `-n` hoặc dạng `namespace/pod:path` để tránh nhầm namespace, nhưng không cần nhập cả hai nếu đã xác định namespace bằng cờ.

Các giới hạn quan trọng:

- `kubectl cp` dựa trên việc thực thi `tar` trong container. Nếu image thiếu `tar`, lệnh có thể thất bại; có thể dùng các luồng `kubectl exec` phù hợp hoặc cơ chế thu thập artifact được chuẩn hóa của hệ thống. Không tự cài công cụ vào container production chỉ để chép file.
- **Không có một RBAC subresource `pods/cp` riêng:** người dùng cần khả năng gọi `pods/exec` (cùng những quyền đọc Pod liên quan) để truyền dữ liệu.
- Việc copy phụ thuộc quyền filesystem của user trong container. `Forbidden` từ API khác `Permission denied` từ filesystem.
- Dữ liệu trong Pod có thể biến mất khi container/Pod được thay thế; `cp` không phải cơ chế backup của PersistentVolume.
- Không tải Secret, token, khóa riêng hoặc dữ liệu cá nhân về máy trạm nếu chưa có mục đích, quyền và nơi lưu an toàn. Khi copy từ Pod không tin cậy, thận trọng với đường dẫn, symbolic link và nội dung tệp.

Nếu phải thu thập lượng lớn log/tệp hoặc lưu dữ liệu dài hạn, ưu tiên logging tập trung, artifact storage, object storage hoặc quy trình backup có kiểm soát thay cho `kubectl cp` thủ công.

## 8. RBAC tối thiểu: các lệnh tương ứng subresource nào?

Kubernetes RBAC phân quyền theo bộ **API group + resource/subresource + verb + phạm vi**. Việc người dùng có quyền `get pods` **không có nghĩa** họ có quyền `exec`, `attach` hay `port-forward` vào Pod.

| Thao tác | Resource/subresource thường cần | Verb RBAC thông dụng | Quyền phụ trợ hay gặp |
| --- | --- | --- | --- |
| Liệt kê và chọn Pod | `pods` | `get`, `list` (thêm `watch` nếu theo dõi) | Không áp dụng |
| `kubectl logs pod/...` | `pods/log` | `get` | `get pods` khi cần tra cứu container; `list pods` nếu dùng label selector |
| `kubectl exec` | `pods/exec` | `create` | Thường `get pods`; luồng vận chuyển/client có thể khác theo phiên bản |
| `kubectl attach` | `pods/attach` | `create` | Thường `get pods` |
| `kubectl port-forward pod/...` | `pods/portforward` | `create` | Thường `get pods` |
| `kubectl port-forward service/...` | `pods/portforward` | `create` | `get services`, `list/get pods` để chọn Pod backend |
| `kubectl cp` | `pods/exec` | `create` | Thường `get pods` và thực thi `tar` trong container |

**Lưu ý:** Ở một số phiên bản client/đường truyền streaming, cách ánh xạ verb của yêu cầu HTTP có thể khác; nếu gặp `Forbidden`, đối chiếu log/audit của API server và client thực tế trước khi thay đổi Role. Không cấp bừa cả `*` chỉ để qua lỗi.

### 8.1. Ví dụ Role/RoleBinding cho một namespace lab

Ví dụ cấp riêng quyền chẩn đoán trong namespace `kubectl-lab` cho ServiceAccount `debugger`. **Không áp dụng tự động trên production**; người tạo Role/RoleBinding phải có quyền hợp lệ và tuân theo chính sách phân quyền hiện có.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: debugger
  namespace: kubectl-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: workload-debugger
  namespace: kubectl-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
  - apiGroups: [""]
    resources: ["pods/exec", "pods/attach", "pods/portforward"]
    verbs: ["create"]
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: debugger-access
  namespace: kubectl-lab
subjects:
  - kind: ServiceAccount
    name: debugger
    namespace: kubectl-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: workload-debugger
```

Role trên **không** cho phép sửa Deployment, Secret hoặc xóa Pod; nhưng nó vẫn cấp khả năng thực thi mã trong container qua `exec`, có thể đọc file/dữ liệu mà container được quyền truy cập và can thiệp tiến trình. Đây là một quyền đáng tin cậy, không thể xem là “chỉ đọc” theo nghĩa bảo mật.

Để dùng mẫu, lưu thành `debugger-rbac.yaml`, rồi chỉ khi được phép quản trị RBAC trong cluster lab:

```bash
kubectl --context LAB_CONTEXT apply -f debugger-rbac.yaml
```

RoleBinding chỉ cấp quyền cho **ServiceAccount `debugger`**; nó **không tự cấp quyền** cho người đăng nhập trong kubeconfig hiện tại. Trong hệ thống thực, RoleBinding có thể liên kết với user/group từ nhà cung cấp danh tính phù hợp. Không cần tạo token ServiceAccount lâu hạn để kiểm tra Role này.

### 8.2. Kiểm tra quyền trước khi dùng

```bash
kubectl --context LAB_CONTEXT auth can-i get pods -n kubectl-lab
kubectl --context LAB_CONTEXT auth can-i get pods/log -n kubectl-lab
kubectl --context LAB_CONTEXT auth can-i create pods/exec -n kubectl-lab
kubectl --context LAB_CONTEXT auth can-i create pods/attach -n kubectl-lab
kubectl --context LAB_CONTEXT auth can-i create pods/portforward -n kubectl-lab
kubectl --context LAB_CONTEXT auth can-i get services -n kubectl-lab
```

Các lệnh này kiểm tra **danh tính trong context hiện tại**, không nhất thiết là ServiceAccount `debugger`. Nếu người thực hiện có quyền impersonate, có thể thêm `--as=system:serviceaccount:kubectl-lab:debugger` để kiểm tra quyền của ServiceAccount đó. Nếu không được quyền impersonate, API server sẽ từ chối yêu cầu; đừng kết luận Role bị sai.

**Nguyên tắc quyền phù hợp:** xác định đúng namespace, cấp `pods/log` cho nhu cầu đọc log; chỉ mở `pods/exec`, `pods/attach`, `pods/portforward` cho nhóm vận hành thực sự cần; kiểm soát qua RoleBinding, cơ chế audit, định kỳ thu hồi quyền và chính sách admission. RBAC không thay thế bảo mật mạng, secret management hay quyền hệ điều hành bên trong container.

## 9. Lab: thực hành đủ năm lệnh trên cluster thử nghiệm

Lab này dùng một Deployment nginx, Service `ClusterIP` và một Pod BusyBox có shell tương tác. Chỉ tạo resource trong namespace `kubectl-lab` trên **cluster thử nghiệm**. Điều kiện: đã cài `kubectl`, có quyền tạo namespace, Deployment, Service, Pod trên cluster lab và có quyền gọi các subresource cần dùng. Nếu bị từ chối quyền, chuyển cho người quản trị môi trường lab theo quy trình có sẵn; không tự mở rộng quyền trên cluster khác.

### Bước 1 — Tạo namespace và workload

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT create namespace kubectl-lab
```

Lưu nội dung sau thành `kubectl-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: kubectl-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: kubectl-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
---
apiVersion: v1
kind: Pod
metadata:
  name: shell-demo
  namespace: kubectl-lab
spec:
  restartPolicy: Never
  containers:
    - name: shell
      image: busybox:1.36
      command: ["/bin/sh"]
      stdin: true
      tty: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

```bash
kubectl --context LAB_CONTEXT apply -f kubectl-demo.yaml
kubectl --context LAB_CONTEXT -n kubectl-lab rollout status deployment/web
kubectl --context LAB_CONTEXT -n kubectl-lab get pods -o wide
kubectl --context LAB_CONTEXT -n kubectl-lab get services
```

Kỳ vọng: Deployment có một Pod nginx `Running`/`Ready`, `shell-demo` có thể vào `Running` khi shell đang đợi input, và Service `web` có `ClusterIP`. Ghi lại tên Pod nginx ở kết quả `get pods` và dùng tên đó thay `WEB_POD_NAME` ở các bước tiếp.

> Trong bài lab, tag image giúp ví dụ dễ chạy. Trong môi trường cần tái lập nghiêm ngặt, hãy cố định phiên bản hoặc digest image đã kiểm chứng để tránh thay đổi không dự đoán được.

### Bước 2 — Đọc log

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab logs pod/WEB_POD_NAME -c nginx --tail=30
kubectl --context LAB_CONTEXT -n kubectl-lab describe pod WEB_POD_NAME
```

Đọc log nginx khi mới khởi động; ghi nhận tình trạng container, image và Events. Nếu chưa có HTTP request, access log chưa có dòng yêu cầu mới. Giữ bước này làm mốc để so sánh sau khi port-forward.

### Bước 3 — `exec` và `cp`

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab exec pod/WEB_POD_NAME -c nginx -- id
kubectl --context LAB_CONTEXT -n kubectl-lab exec pod/WEB_POD_NAME -c nginx -- ls /tmp
```

Tạo file `note.txt` trong thư mục đang làm việc. Ví dụ với Bash:

```bash
printf 'Kubernetes kubectl lab\n' > note.txt
```

Hoặc với PowerShell:

```powershell
Set-Content -Path .\note.txt -Value "Kubernetes kubectl lab"
```

Sau đó chạy `cp` và dùng `exec` xác minh:

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab cp ./note.txt WEB_POD_NAME:/tmp/note.txt -c nginx
kubectl --context LAB_CONTEXT -n kubectl-lab exec pod/WEB_POD_NAME -c nginx -- cat /tmp/note.txt
kubectl --context LAB_CONTEXT -n kubectl-lab cp WEB_POD_NAME:/tmp/note.txt ./note-from-pod.txt -c nginx
```

Kỳ vọng: `cat` in ra nội dung vừa copy; file `note-from-pod.txt` được tạo trên máy local. Nếu `cp` báo thiếu `tar`, kiểm tra image; nếu `Permission denied`, kiểm tra đường dẫn và quyền user/container.

### Bước 4 — `port-forward` và theo dõi log của HTTP request

Ở terminal thứ nhất:

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab port-forward service/web 8080:80 --address 127.0.0.1
```

Ở terminal thứ hai, mở `http://127.0.0.1:8080` bằng trình duyệt hoặc HTTP client. Với PowerShell:

```powershell
Invoke-WebRequest http://127.0.0.1:8080
```

Sau khi nhận trang chào nginx, kiểm tra access log:

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab logs pod/WEB_POD_NAME -c nginx --since=5m --tail=30
```

Kỳ vọng: có thêm dòng request HTTP, thường kèm mã trạng thái 200. Dừng port-forward bằng `Ctrl+C` tại terminal thứ nhất. Nếu cổng 8080 bị chiếm, thay bằng `18080:80` và truy cập `http://127.0.0.1:18080`.

### Bước 5 — `attach` vào shell có sẵn

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab attach -it pod/shell-demo -c shell
```

Trong shell đã gắn vào, thử:

```sh
pwd
echo "attach reached the main shell"
exit
```

`exit` kết thúc shell chính và Pod `shell-demo` có thể chuyển sang `Completed`; kiểm tra:

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab get pod shell-demo -o wide
```

Đây là hành vi có chủ đích để phân biệt `attach` với `exec`. Không thử `attach -it` và gửi `exit` vào container ứng dụng quan trọng.

### Bước 6 — Dọn tài nguyên

Nếu không dùng namespace cho bài khác, dọn đúng cluster lab:

```bash
kubectl --context LAB_CONTEXT delete namespace kubectl-lab --wait=false
kubectl --context LAB_CONTEXT get namespace kubectl-lab
```

Lệnh `get` có thể tạm trả namespace đang `Terminating` trước khi bị xóa hẳn. Nếu namespace còn sử dụng hoặc có resource không phải do bài lab tạo, không xóa namespace; thay vào đó chỉ xóa tài nguyên do mình tạo và xác nhận đích trước khi thực thi. File `note.txt` và `note-from-pod.txt` là file local: xóa riêng khi không còn cần đối chiếu.

## 10. Gặp lỗi thì kiểm tra theo thứ tự nào?

| Triệu chứng | Khả năng thường gặp | Cách xác minh và hướng xử lý |
| --- | --- | --- |
| `The connection to the server ... was refused`, timeout hoặc lỗi TLS | Sai context, cluster tắt, mạng/VPN, kubeconfig không hợp lệ | `config get-contexts`, `cluster-info`, kiểm tra kết nối và chứng chỉ |
| `Error from server (Forbidden)` | Thiếu quyền RBAC trên resource/subresource hoặc sai danh tính | `auth can-i` theo đúng verb/resource, kiểm tra RoleBinding và API audit; xin cấp quyền tối thiểu |
| `NotFound` khi `logs`/`exec` | Nhầm Pod/namespace hoặc Pod đã bị thay thế khi rollout | `get pods -o wide` và `get rs`, dùng tên Pod mới |
| `container not found`, không xác định container | Sai `-c` hoặc container chưa tồn tại | Xem `spec.containers`, `status.containerStatuses` bằng `get pod -o yaml` |
| `logs --previous` không có log | Container chưa restart trong cùng Pod, log đã bị dọn hoặc chưa có dữ liệu | Xem restart count, Pod Events, logging tập trung nếu có |
| `exec` báo thiếu `sh`/`bash` | Image tối giản không có shell | Chạy binary sẵn có hoặc dùng quy trình debug/ephemeral container được cấp phép |
| `attach` không tương tác | Process không đọc stdin hoặc Pod không cấu hình stdin/TTY | Kiểm tra Pod spec, dùng `exec -it` nếu cần shell mới |
| `port-forward` không kết nối hoặc reset | Port sai, Pod chưa Ready/Running, app không lắng nghe, Pod bị restart | `get svc/pod`, `describe`, kiểm tra targetPort và app logs |
| `port-forward` báo `address already in use` | Port local đã bị chiếm | Chọn port local khác, không bind ra toàn mạng tùy tiện |
| `cp` lỗi `tar not found` | Image thiếu chương trình tar | Dùng cơ chế khác được phê duyệt hoặc image debug phù hợp |
| `cp` lỗi `Permission denied` | User/container không có quyền filesystem | Kiểm tra `id`, `ls -ld` của đích; không tự nâng quyền container |
| Có log nhưng không biết Pod nào phục vụ request | Có nhiều replica, Service chọn Pod khác | Dùng `-l` khi đọc log nhiều Pod, `--prefix`, theo dõi EndpointSlice và routing |

Quy trình quan sát nền tảng, tùy chỉnh tên resource sau khi xác minh:

```bash
kubectl --context LAB_CONTEXT -n kubectl-lab get pods -o wide
kubectl --context LAB_CONTEXT -n kubectl-lab describe pod WEB_POD_NAME
kubectl --context LAB_CONTEXT -n kubectl-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n kubectl-lab logs pod/WEB_POD_NAME -c nginx --tail=100
```

Kết hợp `logs` với Events, readiness, requests/limits, rollout và trạng thái controller giúp phân biệt lỗi ứng dụng, scheduling, networking và cấu hình. Đừng lấy một phiên `exec` sửa file tạm làm lời giải lâu dài cho lỗi Deployment: cần sửa manifest/image/configuration nguồn và triển khai lại theo quy trình quản lý trạng thái mong muốn.

## 11. Tình huống luyện tập và tự kiểm tra

**Tình huống 1:** Một container trong Pod ba container vừa restart và bạn cần biết lý do crash. Bạn chọn `kubectl logs pod/POD -c CONTAINER --previous --tail=100`, kết hợp `describe pod` và Events; không dùng `attach` để đọc log quá khứ.

**Tình huống 2:** Bạn chỉ được cấp `get pods`, chạy `exec` trả `Forbidden`. Bạn cần quyền `create` cho `pods/exec` trong namespace phù hợp, nếu chính sách cho phép; quyền đọc Pod đơn thuần không đủ.

**Tình huống 3:** Một HTTP service chỉ có `ClusterIP`, bạn muốn kiểm tra từ laptop. Bạn có thể dùng `port-forward service/NAME 8080:80 --address 127.0.0.1` nếu có quyền liên quan; không cần đổi Service sang `LoadBalancer`.

**Tình huống 4:** `kubectl cp` thất bại vì image distroless không có `tar`. Bạn chọn phương án thu thập artifact phù hợp hoặc môi trường debug được cấp quyền, thay vì cấp `cluster-admin` hoặc sửa image production vội vàng.

**Tình huống 5:** SRE cần đọc log của một namespace, nhưng không cần shell. Một Role chỉ gồm `get/list pods` và `get pods/log` đáp ứng mục tiêu tốt hơn Role có `create pods/exec`, `pods/attach` và `pods/portforward`.

### Checklist thao tác an toàn

1. Xác minh **context, namespace, Pod, container và danh tính** bằng kubeconfig trước khi gửi lệnh.
2. Chọn **`logs` để đọc**, `exec` để chạy tiến trình mới, `attach` để nối tiến trình hiện hữu, `port-forward` để tạo đường hầm local, `cp` để chuyển tệp có kiểm soát.
3. Kiểm tra **`pods/log`, `pods/exec`, `pods/attach`, `pods/portforward`** và các quyền `get/list` liên quan bằng `kubectl auth can-i` khi cần.
4. Giữ cổng chuyển tiếp trên `127.0.0.1`; xem log/tệp và phiên tương tác là nguồn có khả năng chứa dữ liệu nhạy cảm.
5. Thu thập bằng chứng trước khi thay đổi; sửa trạng thái mong muốn trong manifest/controller cho thay đổi lâu dài và dọn sạch tài nguyên lab sau khi học.

Nắm vững năm lệnh này giúp người vận hành Kubernetes điều tra workload nhanh hơn mà vẫn giữ được nguyên tắc **quyền tối thiểu, tính truy vết và trạng thái mong muốn** trên cluster.
