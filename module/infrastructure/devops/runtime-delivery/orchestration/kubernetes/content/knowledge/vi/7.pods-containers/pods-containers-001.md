# Pod là đơn vị triển khai nhỏ nhất và cách các container chia sẻ tài nguyên

> **Chương:** Pod và container  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Trọng tâm:** Hiểu Pod như một đơn vị được Kubernetes triển khai, lên lịch và quản lý; xác định ranh giới tài nguyên giữa các container trong cùng Pod để triển khai, cập nhật, giám sát và xử lý sự cố an toàn.

Kubernetes điều phối ứng dụng theo **trạng thái mong muốn**. Khi khai báo một workload, bạn không chỉ nói "hãy chạy một image" mà mô tả các **Pod** chứa những container cần hoạt động cùng nhau. Kubernetes quyết định đặt Pod lên node, kubelet trên node tạo các container và theo dõi vòng đời của chúng. Hiểu đúng Pod giúp bạn lý giải vì sao hai container có thể gọi nhau bằng `localhost` nhưng lại không tự nhìn thấy file, vì sao tăng replica tạo thêm **Pod** và vì sao thay một Pod có thể làm mất dữ liệu tạm.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **Pod**, thay vì container, là đơn vị triển khai và lên lịch nhỏ nhất trong mô hình Kubernetes thông thường.
2. Phân biệt **container image → container → Pod → node → cluster** mà không nhầm các lớp với nhau.
3. Chỉ ra những tài nguyên **dùng chung** và **tách biệt** giữa container trong cùng Pod: IP/port, network namespace, IPC, volume, root filesystem, tiến trình, biến môi trường và CPU/RAM.
4. Xác định lúc nào nên dùng **một Pod nhiều container**, **init container**, **sidecar**, hoặc tách ứng dụng thành nhiều Pod.
5. Đọc manifest Pod có hai container sử dụng chung `emptyDir`, khai báo resource requests/limits và readiness probe.
6. Giải thích các trạng thái Pod/container, trường hợp khởi động lại container, thay thế Pod, thay đổi Pod IP và sự phụ thuộc vào scheduler/node.
7. Dùng `kubectl` quan sát từng container, xác minh kết nối qua `localhost` và volume chia sẻ, từ đó chẩn đoán lỗi ở đúng lớp.

## 1. Pod là gì?

Theo mô hình Kubernetes, **Pod là đơn vị triển khai nhỏ nhất có thể được tạo và quản lý**. Một Pod là một **đối tượng API** mô tả một hoặc nhiều container phối hợp chặt, cùng môi trường thực thi trên **một node**. Pod cũng mang metadata, cấu hình mạng, volume, chính sách restart, danh tính ServiceAccount, tài nguyên và các điều kiện trạng thái.

Một container là **lần thực thi** của một image, còn Pod là **nhóm container được triển khai cùng nhau**. Kubernetes lập lịch **Pod lên node**, không tự tách từng container của Pod để đặt lên nhiều node.

~~~text
Cluster Kubernetes
├── Control plane: API server, scheduler, các controller
├── Worker node A
│   ├── Pod web-1
│   │   ├── container nginx  ← image nginx
│   │   └── container writer ← image busybox
│   └── Pod api-1
│       └── container api
└── Worker node B
    └── Pod web-2
        ├── container nginx
        └── container writer
~~~

Trong ví dụ, **Pod `web-1` có hai container cùng node A**, còn `web-2` là một Pod khác với môi trường mạng và vòng đời độc lập. Dù `web-1` và `web-2` dùng cùng image, chúng **không chia sẻ** Pod IP, bộ nhớ tiến trình hoặc `emptyDir` của nhau.

### 1.1. Vì sao Kubernetes không triển khai trực tiếp từng container?

Một ứng dụng đôi khi cần thêm một tiến trình hỗ trợ chạy sát bên: proxy cục bộ, bộ chuyển đổi cấu hình, bộ thu thập dữ liệu hoặc tác nhân cập nhật file dùng chung. Các tiến trình này cần **cùng vị trí**, giao tiếp nhanh qua `localhost`, chia sẻ một số volume và cùng được xem là **một đơn vị triển khai**.

Nếu scheduler được phép đưa proxy lên node A còn ứng dụng lên node B, lời gọi `localhost` sẽ không hoạt động như mong muốn; một volume cục bộ cũng không thể tùy ý trải qua hai node. Pod bảo đảm nhóm container đó được đặt **cùng node** và chia sẻ những phần môi trường đã được định nghĩa.

**Điểm cần tránh:** "Pod là đơn vị nhỏ nhất" **không có nghĩa** mỗi Pod chỉ được chứa một container, cũng không có nghĩa bạn phải tạo Pod trực tiếp cho mọi ứng dụng. Trong thực tế, **Deployment, StatefulSet, Job, CronJob hoặc DaemonSet** thường là controller sở hữu các Pod và duy trì vòng đời của chúng.

### 1.2. Phân biệt theo từng lớp

| Khái niệm | Bản chất | Câu hỏi nó trả lời |
| --- | --- | --- |
| **Image** | Gói mã nguồn đã build, thư viện và cấu hình chạy | *Chạy phần mềm nào?* |
| **Container** | Một lần thực thi tiến trình dựa trên image | *Tiến trình nào đang chạy?* |
| **Pod** | Một đơn vị Kubernetes chứa container, mạng, volume và cấu hình chung | *Những tiến trình nào phải triển khai cùng nhau?* |
| **Node** | Máy vật lý/VM chạy kubelet và container runtime | *Pod được chạy trên máy nào?* |
| **Cluster** | Control plane và các node được quản lý thống nhất | *Ai duy trì trạng thái mong muốn và điều phối toàn bộ?* |

Một image có thể tạo nhiều container; một Pod có thể chứa nhiều container; một node có thể chứa nhiều Pod. **Replica của Deployment là số Pod mong muốn**, không phải số container độc lập hay số node được tạo.

## 2. Cấu trúc của một Pod trong Kubernetes API

Những trường chính của đối tượng Pod:

| Thành phần | Ý nghĩa |
| --- | --- |
| `apiVersion: v1`, `kind: Pod` | Khai báo đây là đối tượng Pod của core API |
| `metadata.name`, `namespace`, `labels` | Định danh, phạm vi và cách các đối tượng khác chọn Pod |
| `spec.containers[]` | Các container ứng dụng; mỗi container có `name`, `image`, command, env, port, mount, resources và probes riêng |
| `spec.initContainers[]` | Container khởi tạo, cùng một số cách cấu hình sidecar đặc biệt |
| `spec.volumes[]` | Những volume **có thể được mount** bởi các container trong Pod |
| `spec.restartPolicy` | Cách kubelet khởi động lại container khi kết thúc, tùy loại Pod/workload |
| `spec.serviceAccountName` | Danh tính của Pod khi cần truy cập Kubernetes API |
| `spec.securityContext` | Một số thuộc tính bảo mật dùng ở cấp Pod; có thể có cấu hình riêng cho container |
| `spec.nodeSelector`, `affinity`, `tolerations` | Ràng buộc chọn node khi scheduling |
| `status` | Thông tin quan sát: phase, điều kiện, Pod IP, node, container statuses... do hệ thống cập nhật |

Một bản phác thảo:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: example
  labels:
    app: example
spec:
  restartPolicy: Always
  containers:
    - name: application
      image: example.org/app:v1
    - name: helper
      image: example.org/helper:v1
  volumes: []
~~~

Đây là **minh họa cấu trúc**: các image `example.org/...` chỉ là tên giả định, không dùng để áp dụng trực tiếp. Bài thực hành có manifest chạy được ở phần sau.

**`spec` và `status` khác nhau:** người triển khai thường khai báo `spec`; scheduler, kubelet và các controller cập nhật `status`. Khi Pod `Pending`, việc sửa tay trường `status.phase` không phải cách xử lý. Cần đọc **Events** và nguyên nhân khiến trạng thái thực chưa đạt yêu cầu.

## 3. Các container trong Pod chia sẻ những gì?

Hình dung Pod như một **máy chủ logic rất nhỏ**, nhưng không đồng nghĩa mọi container hòa thành một tiến trình hoặc một filesystem.

| Tài nguyên/thuộc tính | Dùng chung mặc định? | Giải thích thực tế |
| --- | --- | --- |
| **Pod IP và network namespace** | **Có**, trong mô hình Pod Linux thông thường | Các container cùng Pod IP, loopback/`localhost` và không gian cổng TCP/UDP |
| **IPC namespace** | Thường **có** trong cùng môi trường Linux Pod | Cho phép một số cơ chế liên lạc liên tiến trình qua IPC; khác với việc tự dùng chung biến RAM |
| **Filesystem gốc từ image** | **Không** | Mỗi container có root filesystem riêng theo image/layer của nó |
| **Volume** | **Có điều kiện** | Container nào có `volumeMounts` tới cùng `volumes` thì cùng truy cập dữ liệu theo quyền và chế độ mount |
| **PID/process namespace** | **Không** theo mặc định | Có thể bật `shareProcessNamespace: true` khi có lý do và đã cân nhắc bảo mật |
| **Biến môi trường và command** | **Không** | `env`/`envFrom`/`command`/`args` được khai báo cho từng container |
| **CPU/RAM cgroup của từng container** | **Không hoàn toàn** | Requests/limits thường áp dụng theo container; các container cùng tiêu thụ tài nguyên node và nhu cầu của cả Pod được tính khi scheduling |
| **Pod metadata và node đích** | **Có** ở cấp Pod | Cùng Pod name/UID, namespace, node và các thuộc tính Pod-level |
| **ServiceAccount của Pod** | Danh tính được cấu hình ở **cấp Pod** | Việc mount token, quyền API và ứng dụng thực tế vẫn phải kiểm soát |
| **Logs, trạng thái restart và probes** | **Không** | Mỗi container có logs, trạng thái và probe riêng |
| **Vòng đời Pod** | **Có** | Các container cùng chịu việc Pod bị xóa, bị thay thế hoặc node gặp sự cố |

### 3.1. Chia sẻ network namespace: cùng IP, cùng `localhost`

Giả sử Pod `orders` có:

- Container `api` lắng nghe TCP port `8080`.
- Container `proxy` lắng nghe TCP port `15000`.

~~~text
                    Pod orders
               Pod IP: 10.244.2.19
           ┌────────────────────────┐
Client ───►│ API:   0.0.0.0:8080   │
           │ Proxy: 0.0.0.0:15000  │
           │                        │
           │ Proxy → localhost:8080 │
           └────────────────────────┘
                Một network namespace
~~~

Container `proxy` có thể gọi `http://127.0.0.1:8080` tới `api` nếu `api` đang lắng nghe địa chỉ/cổng tương ứng. **`localhost` ở đây là của Pod**, nên đường kết nối không phải đi qua Service DNS hay kube-proxy.

Ngược lại, `127.0.0.1` từ **một Pod khác** trỏ về chính Pod khác đó, dù chúng dùng cùng image hoặc cùng node.

#### Cổng không thuộc độc quyền container

Vì chia sẻ network namespace, các container **chia sẻ không gian port**. Nếu container A đã bind `0.0.0.0:8080` thì container B không thể bind trùng cùng địa chỉ/protocol/port theo cách xung đột; một container có thể báo `Address already in use`.

Trường `containerPort: 8080` trong YAML chủ yếu là metadata khai báo cổng; nó **không tự khởi động server**, không bảo đảm tiến trình thực sự listen và không tạo "đường hầm" riêng giữa các container. Chính tiến trình ứng dụng phải bind cổng phù hợp.

#### Pod IP không phải Service IP

Pod có IP riêng, còn **Service** có thể cung cấp một địa chỉ logic (`ClusterIP`) và DNS ổn định để client tìm Pod backend. Khi Pod bị thay bằng Pod mới, Pod IP có thể đổi; Service/EndpointSlice được cập nhật theo nhãn và readiness.

**Ngoại lệ cần biết:** Pod cấu hình `hostNetwork: true` dùng network namespace của **node** thay vì mạng Pod thông thường; khi đó địa chỉ, cổng và rủi ro xung đột/bảo mật khác đi. Không suy luận mọi Pod đều có IP riêng tách biệt với node nếu dùng cấu hình đặc biệt này.

### 3.2. IPC: chia sẻ cơ chế giao tiếp chứ không chia sẻ mọi bộ nhớ

Trong Linux, IPC namespace liên quan đến các đối tượng như System V shared memory, semaphore và message queue. Việc hai container trong cùng Pod chia sẻ IPC namespace **không có nghĩa** chúng tự động truy cập được heap hoặc biến của nhau. Ứng dụng phải chủ động dùng giao thức/cơ chế IPC và quyền phù hợp.

Với đa số microservice, **giao tiếp qua `localhost` hoặc một volume chia sẻ** dễ hiểu và dễ vận hành hơn. Cấu hình `hostIPC` hoặc chia sẻ tài nguyên node ở phạm vi rộng hơn chỉ nên dùng khi thật cần và đã phân tích tác động bảo mật.

### 3.3. PID/process namespace: mặc định tách biệt

Thông thường mỗi container có **process namespace riêng**. Lệnh `ps` trong container A sẽ không mặc nhiên liệt kê đầy đủ tiến trình của container B. Kubernetes có tùy chọn ở **Pod spec**:

~~~yaml
spec:
  shareProcessNamespace: true
~~~

Khi bật, các container trong Pod có thể quan sát tiến trình của nhau tốt hơn và một số công cụ debug hoạt động dễ hơn. Tuy nhiên, điều này cũng làm tăng khả năng quan sát hoặc tác động lên tiến trình khác trong Pod; cần cân nhắc chính sách bảo mật, user ID và quyền hệ điều hành. Bật tùy chọn này **không biến các container thành một container duy nhất**.

### 3.4. Root filesystem và biến môi trường vẫn riêng

Ví dụ container A dùng image nginx, container B dùng BusyBox:

~~~text
Pod sample
├── container A (image nginx)
│   └── rootfs A: /etc/nginx, /usr/share/nginx/html, ...
├── container B (image busybox)
│   └── rootfs B: /bin/sh, /tmp, ...
└── volume shared-data
    ├── A mount tại /usr/share/nginx/html
    └── B mount tại /site
~~~

Hai container có thể dùng **đường mount khác nhau** để trỏ vào **cùng volume**. Nhưng khi B ghi `/tmp/a.txt` trong root filesystem của B, A **không thấy** `/tmp/a.txt` trừ khi có volume chung gắn vào vị trí đó.

Tương tự, cấu hình `env: [{name: FEATURE_FLAG, value: "true"}]` của A không tự xuất hiện trong B. Các container có thể cùng tham chiếu ConfigMap/Secret, nhưng **mỗi container phải khai báo cách đọc**, và quyền truy cập phải phù hợp.

## 4. Volume: cơ chế chia sẻ filesystem giữa container

Trong Kubernetes, volume được khai báo tại **`spec.volumes[]`** của Pod, còn mỗi container **tự khai báo `volumeMounts[]`** để truy cập nó.

~~~text
Pod.spec.volumes:
  name: shared-site
      │
      ├── web.volumeMounts:
      │     mountPath: /usr/share/nginx/html
      │     readOnly: true
      │
      └── writer.volumeMounts:
            mountPath: /site
            readOnly: false
~~~

Như vậy, việc "Pod có volume" **chưa đủ** để container thấy dữ liệu; container phải mount volume đó và có quyền filesystem tương ứng.

### 4.1. `emptyDir`: chia sẻ dữ liệu tạm trong vòng đời Pod

`emptyDir` được tạo khi Pod được gán cho node và volume được chuẩn bị, ban đầu là thư mục rỗng. Nó phù hợp cho:

- File tạm được tiến trình khởi tạo tạo ra rồi app đọc.
- Dữ liệu trung gian giữa app và sidecar.
- Cache hoặc bản sao có thể tạo lại.
- File ứng dụng do một container ghi và container khác phục vụ.

**Điểm quyết định về vòng đời:**

| Tình huống | `emptyDir` có còn dữ liệu không? |
| --- | --- |
| Một container trong cùng Pod restart | Thường **còn**, vì volume thuộc Pod và node vẫn tồn tại |
| Một container khác trong Pod đọc cùng volume đã mount | **Có**, nếu quyền/mount cho phép |
| Pod bị xóa và được tạo lại | **Không**; Pod mới nhận `emptyDir` mới |
| Pod bị evict hoặc không thể tiếp tục trên node cũ | Không bảo đảm giữ được dữ liệu; không dùng `emptyDir` cho dữ liệu bền vững |
| Hai Pod khác nhau cùng khai báo `emptyDir` với tên giống nhau | **Không** dùng chung dữ liệu; mỗi Pod có volume riêng |

`emptyDir.medium: Memory` sử dụng tmpfs, dữ liệu nằm trong RAM theo giới hạn/năng lực node và được tính vào bộ nhớ phù hợp; có thể làm tăng nguy cơ áp lực memory. Với kiểu lưu trữ mặc định trên node, `emptyDir` tiêu thụ **ephemeral storage** và có thể góp phần gây disk pressure/eviction.

### 4.2. PersistentVolumeClaim (PVC) để giữ dữ liệu lâu hơn Pod

Nếu ứng dụng cần giữ dữ liệu sau khi Pod bị thay thế, có thể dùng **PVC** để yêu cầu storage backend. Container mount PVC qua volume trong Pod:

~~~yaml
# Trích đoạn cấu trúc; đòi hỏi PVC tên data-claim đã tồn tại.
spec:
  containers:
    - name: app
      image: example.org/app:v1
      volumeMounts:
        - name: data
          mountPath: /var/lib/app
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: data-claim
~~~

Khác `emptyDir`, PVC có vòng đời tương đối độc lập với Pod, nhưng **không phải bảo đảm tuyệt đối dữ liệu bền vững/HA**. Tính sẵn sàng, quyền gắn đồng thời, topology, `accessModes`, reclaim policy và khả năng snapshot/backup phụ thuộc storage driver, cấu hình và ứng dụng.

Hai Pod **không được tự ý cùng ghi một volume** nếu ứng dụng/filesystem và `accessModes` không hỗ trợ. Đặc biệt, `ReadWriteOnce` là ràng buộc ở **mức node** theo ngữ nghĩa Kubernetes, không có nghĩa "một PVC chỉ được dùng bởi một Pod"; việc chia sẻ giữa nhiều Pod trên cùng node vẫn có thể xảy ra. Nếu cần giới hạn một Pod, hãy tìm hiểu `ReadWriteOncePod` và điều kiện hỗ trợ của CSI.

### 4.3. ConfigMap, Secret và projected volume

Một Pod cũng có thể mount các nguồn cấu hình/danh tính vào filesystem:

- **ConfigMap**: cấu hình không bí mật.
- **Secret**: thông tin nhạy cảm; cần RBAC, cách mount phù hợp và không đưa dữ liệu vào log.
- **Projected volume**: gộp nhiều nguồn như ServiceAccount token, ConfigMap, Secret, Downward API trong điều kiện hỗ trợ.

Các container **không tự động có quyền đọc mọi Secret** chỉ vì ở cùng Pod; việc khai báo mount/env và quyền của tiến trình vẫn quan trọng. Tuy nhiên, container có mức tin cậy thấp ở cùng Pod có thể tăng bề mặt rủi ro: không nên gộp các thành phần có ranh giới bảo mật hoàn toàn khác nhau nếu không cần.

## 5. Một Pod nhiều container: chọn khi nào?

**Mẫu thường gặp nhất vẫn là một container ứng dụng trong một Pod**. Dùng nhiều container khi các thành phần cần đi cùng nhau cả về vòng đời lẫn vị trí và chia sẻ network/volume.

### 5.1. Sidecar

**Sidecar** là container hỗ trợ ứng dụng chính: ví dụ ghi cấu hình vào volume, chuyển đổi log/metric, proxy hoặc hỗ trợ chứng chỉ. Sidecar thường chạy trong cùng Pod, giao tiếp qua `localhost` hoặc volume.

~~~text
Pod application
├── app: xử lý request HTTP
└── sidecar: cung cấp cấu hình/proxy/log
     └── cùng vị trí và vòng đời Pod
~~~

Lợi ích là giảm chi phí đi qua mạng giữa hai thành phần và giữ chúng triển khai cùng nhau. Đổi lại:

- Sidecar dùng chung nguồn lực node với app, có thể khiến Pod khó schedule.
- Lỗi sidecar có thể làm ứng dụng mất một chức năng cần thiết.
- Không thể tăng một replica sidecar mà giữ nguyên số Pod app khi chúng gắn chung Pod.
- Quy trình startup, shutdown, readiness và bảo mật cần xét **tất cả container**, không chỉ app.

Trong Kubernetes hiện đại, sidecar còn có thể được biểu diễn bằng **restartable init container** (`initContainers` với `restartPolicy: Always`) trên phiên bản có hỗ trợ, nhằm điều khiển thứ tự startup/termination phù hợp. Bài thực hành dùng kiểu **hai container thông thường** để tập trung vào khái niệm chia sẻ tài nguyên; không cần phụ thuộc tính năng sidecar đặc biệt.

### 5.2. Init container

**Init container** thực hiện công việc chuẩn bị trước khi các container ứng dụng chạy, chẳng hạn tạo file cấu hình hoặc chờ điều kiện phụ thuộc. Với init container thông thường, các bước init được chạy theo thứ tự và **phải hoàn thành thành công** trước khi app bắt đầu.

~~~text
Pod bắt đầu
  ├── init-1: tạo file vào volume → hoàn thành
  ├── init-2: kiểm tra điều kiện   → hoàn thành
  └── app container                → bắt đầu chạy
~~~

Init container có image, command và resources riêng; nó có thể mount cùng volume để ghi dữ liệu cho app dùng về sau. **Đừng dùng init container để chạy mãi mãi** nếu bạn chỉ khai báo init thông thường, vì app có thể chờ mãi; restartable init-sidecar là cơ chế khác và có điều kiện phiên bản.

### 5.3. Ephemeral container để debug

Kubernetes còn hỗ trợ **ephemeral container** được thêm vào một Pod đang tồn tại bằng cơ chế debug (ví dụ `kubectl debug`) khi quyền và cluster cho phép. Nó hữu ích khi image ứng dụng tối giản, không có shell hoặc công cụ mạng. Ephemeral container **không phải giải pháp triển khai sidecar lâu dài** và có những giới hạn cấu hình khác container thường.

Khi debug Pod production, cần xác minh quyền, quy trình thay đổi và dữ liệu có thể thấy được trong môi trường Pod. Việc có thể vào Pod để debug **không đồng nghĩa** được quyền chạy lệnh thay đổi dữ liệu ứng dụng.

### 5.4. Khi nào nên tách thành hai Pod?

Nên cân nhắc **hai Pod độc lập** nếu hai thành phần:

- Cần **scale độc lập** (ví dụ một frontend và một worker xử lý queue).
- Có **chu kỳ cập nhật, quyền truy cập hoặc mức tin cậy khác nhau**.
- Không cần gọi `localhost` hoặc share filesystem tạm.
- Cần **scheduling/availability** khác nhau hoặc ở những node/zone khác nhau.
- Muốn có ranh giới lỗi rõ: container hỗ trợ chết không làm cả nhóm workload bị ảnh hưởng.

Trong trường hợp đó, dùng Service, message broker, API hoặc storage thích hợp để kết nối các Pod. **Một Pod không nên chứa cả một hệ microservice chỉ vì các thành phần có liên quan nghiệp vụ.**

## 6. Scheduling: cả Pod được đặt lên một node

Khi bạn tạo Pod mà chưa chỉ định node:

1. **API server** nhận và lưu đối tượng Pod.
2. **Scheduler** chọn node có điều kiện đáp ứng toàn bộ yêu cầu của Pod, gồm tài nguyên và các quy tắc lựa chọn node.
3. **Kubelet** trên node được chọn nhận cấu hình Pod và phối hợp container runtime, CNI, volume plugin.
4. Runtime tạo **từng container** trong môi trường Pod; trạng thái container được cập nhật.
5. Khi ứng dụng sẵn sàng, điều kiện **Ready** của Pod có thể trở thành `True`; Service tương ứng có thể nhận endpoint phù hợp.

~~~mermaid
flowchart TD
    D["Pod spec: 2 containers, shared volume, requests"] --> API["API server: trạng thái mong muốn"]
    API --> SCH["Scheduler chọn MỘT node cho Pod"]
    SCH --> K["Kubelet trên node được chọn"]
    K --> R["Container runtime + CNI + volume setup"]
    R --> C1["Container web"]
    R --> C2["Container writer"]
    C1 --> P["Cùng Pod IP & volume được mount"]
    C2 --> P
    P --> ST["Pod/container status, readiness, events"]
~~~

**Tất cả container của Pod nằm trên cùng node.** Scheduler không được đưa `web` sang node A và `writer` sang node B. Nếu một container cần 4 GiB RAM còn container khác cần 2 GiB RAM, node được chọn phải đáp ứng **nhu cầu của cả Pod**, theo thuật toán tính tài nguyên và các điều kiện scheduling.

### 6.1. Điều gì làm Pod không thể schedule?

| Triệu chứng | Nguyên nhân thường gặp | Cách điều tra |
| --- | --- | --- |
| Pod `Pending`, cột `NODE` trống | Thiếu CPU/RAM yêu cầu, nodeSelector/affinity không khớp, taint không được toleration | `kubectl describe pod`, Events `FailedScheduling` |
| Pod đã có node nhưng container chờ tạo | Image pull, mount volume, cấu hình runtime/CNI hoặc dependency khác | `kubectl describe pod` và Events |
| Một container liên tục restart | App lỗi, OOM, probe hoặc config/command sai | `kubectl logs -c ... --previous`, `containerStatuses` |
| Pod bị evict vì áp lực tài nguyên | Node memory/disk/ephemeral storage pressure; chính sách eviction | `kubectl describe pod` và `kubectl describe node` |

Các Pod thuộc cùng Deployment **có thể nằm trên cùng một node** nếu không có ràng buộc phân tán và đủ tài nguyên; nhiều replica không đồng nghĩa nhiều node. Cần topology spread constraints, anti-affinity, tài nguyên dự phòng và cơ chế autoscaling phù hợp nếu muốn tăng khả năng chịu lỗi.

### 6.2. Pod không "di chuyển nguyên vẹn" sang node khác

Khi một node không còn khả dụng, controller quản lý workload (nếu có) có thể tạo **Pod thay thế** ở node khác. Pod mới có thể có UID/IP khác và dữ liệu `emptyDir` mới. Một Pod đã được gán node không được Kubernetes "live migrate" như VM theo cách giữ nguyên toàn bộ tiến trình và RAM.

Vì vậy:

- **Ứng dụng stateless** nên chịu được Pod bị thay thế và dùng Service/DNS để truy cập.
- **Ứng dụng stateful** cần thiết kế PVC/backend, phục hồi, replication/backup và controller phù hợp.
- **Ứng dụng batch** dùng Job/logic checkpoint/idempotency khi phải chạy lại.

## 7. CPU, RAM và giới hạn: chia sẻ node, khai báo theo container

Trong Pod nhiều container, mỗi container có thể có **`resources.requests` và `resources.limits`** riêng:

- **Request CPU/RAM** góp vào yêu cầu tài nguyên của Pod khi scheduler tìm node. Đây là đầu vào scheduling, không phải báo cáo CPU/RAM luôn đang dùng ở thời điểm đo.
- **CPU limit** có thể dẫn đến throttling khi container cố dùng vượt giới hạn theo cgroup/runtime.
- **Memory limit** giới hạn bộ nhớ mà container được phép dùng; khi vượt, tiến trình có thể bị OOM kill và kubelet có thể restart container theo chính sách.
- Các container cùng tiêu thụ năng lực CPU/RAM/disk thực của **một node**. Sidecar dùng quá nhiều tài nguyên có thể ảnh hưởng độ trễ ứng dụng.

### 7.1. Ví dụ cộng tài nguyên cho một Pod

Giả sử:

| Container | CPU request | Memory request | CPU limit | Memory limit |
| --- | ---: | ---: | ---: | ---: |
| `web` | `100m` | `64Mi` | `200m` | `128Mi` |
| `writer` | `50m` | `32Mi` | `100m` | `64Mi` |
| **Tổng của hai container thường** | **`150m`** | **`96Mi`** | **`300m`** | **`192Mi`** |

Đây là cách cộng cơ bản cho **các container thường chạy đồng thời**. Với **init container**, **restartable init-sidecar**, `PodOverhead` hoặc cơ chế tài nguyên cấp Pod trên những phiên bản hỗ trợ, phép tính scheduling có quy tắc bổ sung; không nên chỉ cộng một bảng đơn giản rồi coi đó là toàn bộ thuật toán Kubernetes.

Ví dụ, trong một Job có init container dùng nhiều RAM để giải nén dữ liệu nhưng thoát trước khi app chạy, scheduler vẫn phải xét đỉnh tài nguyên ở giai đoạn init. Với restartable init-sidecar, một số container tiếp tục chạy cùng app nên phép tính phải phản ánh thời gian tồn tại chồng lấn của chúng.

### 7.2. QoS của Pod

Kubernetes phân loại Pod vào các lớp **QoS** dựa trên request/limit CPU và memory, điển hình:

| Lớp | Điều kiện khái quát | Gợi ý |
| --- | --- | --- |
| **Guaranteed** | Với các container có liên quan, CPU/memory request **bằng** limit và đều được khai báo theo quy tắc Kubernetes | Phù hợp workload cần dự đoán phân bổ; vẫn có thể bị lỗi/eviction trong một số tình huống |
| **Burstable** | Có request/limit tài nguyên nhưng không đạt điều kiện Guaranteed | Linh hoạt, thường gặp trong workload thực tế |
| **BestEffort** | Không có CPU/memory request và limit | Dễ chịu ảnh hưởng khi node quá tải, không nên chọn bừa cho workload quan trọng |

Trong ví dụ bảng trên, Pod thuộc nhóm **Burstable** vì request khác limit. QoS ảnh hưởng một số quyết định xử lý khi node chịu áp lực; nó **không thay thế** readiness, HA, PodDisruptionBudget hoặc chiến lược phục hồi dữ liệu.

### 7.3. Quan sát tài nguyên thực tế

~~~bash
# Yêu cầu Metrics Server hoặc nguồn metrics phù hợp đã có trên cluster.
kubectl -n demo top pod shared-demo --containers

# Kiểm tra request/limit đã khai báo và trạng thái container.
kubectl -n demo describe pod shared-demo
kubectl -n demo get pod shared-demo -o yaml
~~~

`kubectl top` có thể báo lỗi nếu metrics API chưa được cài; khi đó đây là **khả năng quan sát chưa sẵn sàng**, không chứng minh CPU/RAM bằng 0. Xem `describe node`, events hoặc hệ thống metrics của cluster để mở rộng điều tra nếu cần.

## 8. Vòng đời Pod khác vòng đời container

Pod có **UID** và trạng thái riêng, trong khi từng container có **container ID**, các trạng thái và số lần restart riêng. Kubelet có thể **khởi động lại một container bên trong Pod đang tồn tại** theo `restartPolicy` mà **không tạo Pod mới**.

### 8.1. Phân biệt trạng thái thường thấy

| Quan sát | Ý nghĩa |
| --- | --- |
| Pod phase `Pending` | Pod được chấp nhận nhưng chưa hoàn tất quá trình chuẩn bị/chạy; có thể đang chờ scheduling, image, volume hoặc init |
| Pod phase `Running` | Pod đã được gán node, container đã được tạo và có container đang chạy hoặc đang trong quá trình bắt đầu/restart; **chưa chắc Ready** |
| Pod phase `Succeeded` | Các container cần hoàn thành đã kết thúc thành công và sẽ không restart trong Pod đó |
| Pod phase `Failed` | Ít nhất một container kết thúc lỗi khiến Pod kết thúc không thành công theo semantics của Pod |
| Pod phase `Unknown` | API không xác định được trạng thái Pod, thường do khó liên lạc với node |
| `CrashLoopBackOff` | Lý do chờ/backoff của **container** sau những lần khởi động thất bại; **không phải Pod phase** |
| `ImagePullBackOff` | Đang chờ retry kéo image sau lỗi |
| `Ready=True` | Pod đáp ứng các điều kiện sẵn sàng hiện tại theo cấu hình; không bảo đảm mọi nghiệp vụ đã đúng |

Kết quả `kubectl get pods` có cột `STATUS` hiển thị lý do dễ đọc, nhưng nó có thể **khác** `status.phase` trong YAML. Khi xử lý lỗi, hãy xem **`status.containerStatuses[]`**, `kubectl describe` và Events.

### 8.2. `restartPolicy` hoạt động ở cấp Pod

Các giá trị chính:

- `Always`: kubelet có thể restart container ứng dụng khi kết thúc; thường là mặc định cho Pod dịch vụ/Deployment.
- `OnFailure`: restart khi container kết thúc không thành công.
- `Never`: không restart container theo chính sách đó.

Những controller khác nhau có yêu cầu riêng: ví dụ **Job** thường dùng `Never` hoặc `OnFailure`, còn Deployment yêu cầu cách chạy liên tục. Tùy cơ chế sidecar/init đặc biệt, semantics restart còn có các quy tắc riêng.

Nếu container `writer` crash nhưng `web` vẫn đang chạy, một Pod có thể **vẫn tồn tại với cùng UID/IP** trong khi kubelet thử restart `writer`. Điều này không đồng nghĩa **web** và **writer** có trạng thái sức khỏe giống nhau.

### 8.3. Readiness, liveness và startup probe

| Probe | Câu hỏi | Khi thất bại |
| --- | --- | --- |
| **Readiness** | Container đã có thể nhận lưu lượng chưa? | Container bị đánh dấu NotReady; Pod readiness/Service endpoint có thể bị ảnh hưởng |
| **Liveness** | Container có cần được khởi động lại vì không còn tự hồi phục không? | Kubelet có thể restart container sau ngưỡng thất bại |
| **Startup** | Container đã khởi động xong chưa? | Chặn việc liveness/readiness được đánh giá quá sớm theo semantics của startup probe; khi thất bại kéo dài, có thể restart container |

**Không nên dùng liveness để kiểm tra một dependency ngoài cluster có thể tạm thời lỗi** nếu làm vậy khiến toàn bộ Pod restart liên tục. Readiness thường phù hợp hơn để tạm ngừng nhận traffic; chọn probe theo hợp đồng phục vụ của ứng dụng.

### 8.4. Graceful termination

Khi Pod bị xóa, kubelet thông thường bắt đầu quy trình kết thúc có thời hạn, có thể gọi `preStop` hook theo cấu hình và gửi tín hiệu kết thúc phù hợp cho tiến trình container. Application cần xử lý SIGTERM/đóng kết nối/gửi nốt dữ liệu có kiểm soát.

Với Pod nhiều container, **thứ tự dừng** có thể quan trọng nếu một thành phần còn phụ thuộc sidecar. Cơ chế sidecar đặc biệt có hỗ trợ lifecycle/termination tương ứng, nhưng container thường không mặc định được dừng theo trật tự bạn kỳ vọng. Service readiness và endpoint draining cũng có độ trễ hội tụ, nên cần thiết kế client retry/idempotency khi thích hợp.

## 9. Thực hành: một Pod hai container chia sẻ network và volume

Lab này minh họa trực tiếp:

1. Container `web` chạy nginx và phục vụ `/index.html` trên cổng 80.
2. Container `writer` chạy BusyBox, định kỳ ghi `index.html` vào một `emptyDir`.
3. Hai container mount **cùng volume** ở **đường dẫn khác nhau**.
4. `writer` gọi `http://127.0.0.1/index.html` để đến nginx **bên trong cùng Pod**.
5. Service `shared-demo` có thể chọn Pod Ready bằng nhãn; khi xóa Pod và tạo lại, `emptyDir` mới bắt đầu rỗng.

### 9.1. Điều kiện và giới hạn của lab

Bạn cần có cluster Kubernetes lab hoạt động, kubeconfig đúng context, quyền tạo Pod và Service trong namespace được phép dùng, cùng khả năng kéo image nginx/BusyBox. Các lệnh dưới đây chỉ dành cho **namespace `demo` trong cluster thực hành**. Nếu namespace `demo` đã thuộc nhóm khác, hãy dùng namespace riêng được cấp.

Lab dùng image public theo tag để minh họa; môi trường production nên pin image bằng digest/bản đã kiểm thử, áp dụng Pod Security Standards, quyền tối thiểu, resource policy và giám sát thích hợp.

### 9.2. Manifest hoàn chỉnh

Lưu đoạn sau thành file `shared-demo.yaml` trong thư mục lab của bạn:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: shared-demo
  namespace: demo
  labels:
    app: shared-demo
spec:
  restartPolicy: Always
  terminationGracePeriodSeconds: 20
  containers:
    - name: web
      image: nginx:stable-alpine
      ports:
        - name: http
          containerPort: 80
      volumeMounts:
        - name: shared-site
          mountPath: /usr/share/nginx/html
          readOnly: true
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 200m
          memory: 128Mi
      readinessProbe:
        httpGet:
          path: /index.html
          port: http
        periodSeconds: 3
        failureThreshold: 3
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          while true; do
            printf 'Generated by Pod %s at %s\n' "$POD_NAME" "$(date -u)" > /site/index.html.tmp
            mv /site/index.html.tmp /site/index.html
            echo "Updated /site/index.html"
            sleep 10
          done
      env:
        - name: POD_NAME
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
      volumeMounts:
        - name: shared-site
          mountPath: /site
      resources:
        requests:
          cpu: 50m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 64Mi
  volumes:
    - name: shared-site
      emptyDir:
        sizeLimit: 20Mi
---
apiVersion: v1
kind: Service
metadata:
  name: shared-demo
  namespace: demo
spec:
  type: ClusterIP
  selector:
    app: shared-demo
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

**Giải thích từng phần quan trọng:**

| Dòng YAML | Tác dụng |
| --- | --- |
| `spec.containers` có `web` và `writer` | Hai container thường chạy đồng thời, cùng Pod |
| `image` khác nhau | Mỗi container có root filesystem và tiến trình riêng |
| `spec.volumes: shared-site` | Khai báo một `emptyDir` thuộc Pod |
| `web.volumeMounts.mountPath: /usr/share/nginx/html` | Nginx nhìn thấy các tệp do writer tạo trong cùng volume |
| `web.volumeMounts.readOnly: true` | Nginx chỉ đọc volume, giảm nguy cơ ghi nhầm vào nội dung |
| `writer.volumeMounts.mountPath: /site` | Writer ghi vào cùng volume bằng đường dẫn khác |
| `writer.env.POD_NAME` | Downward API chuyển tên Pod vào **riêng container writer** |
| `readinessProbe: /index.html` | Nginx chỉ Ready khi có tệp phục vụ qua HTTP |
| `resources.requests/limits` | Scheduler xem nhu cầu cả Pod; runtime áp dụng giới hạn từng container |
| `Service.selector.app: shared-demo` | Service tìm Pod có nhãn phù hợp và endpoint sẵn sàng |

Tệp được ghi qua đường dẫn `/site/index.html.tmp` rồi đổi tên thành `/site/index.html` trong cùng volume. Việc đổi tên trên cùng filesystem giúp hạn chế trường hợp nginx đọc phải tệp đang được ghi dở, nhưng không thay thế cơ chế khóa/transaction cho ứng dụng ghi dữ liệu phức tạp.

**Giới hạn của ví dụ:** đây là **Pod tạo trực tiếp**, không có Deployment bảo đảm tạo Pod thay thế nếu bạn xóa hẳn Pod. Khi container writer dừng rồi restart, `emptyDir` vẫn có tệp cũ; readiness của nginx chỉ kiểm tra có nội dung HTTP, **không chứng minh writer còn cập nhật được dữ liệu**. Trong sản phẩm thật, cần health contract và controller phù hợp.

### 9.3. Chuẩn bị và áp dụng

~~~bash
# Xác nhận context trước khi tác động.
kubectl config current-context
kubectl cluster-info

# Chỉ chạy nếu bạn được phép tạo namespace demo và nó chưa tồn tại:
# kubectl create namespace demo

# Áp dụng manifest trong namespace đã có.
kubectl apply -f shared-demo.yaml

# Xem hai container nằm trong cùng Pod.
kubectl -n demo get pod shared-demo -o wide
kubectl -n demo describe pod shared-demo
~~~

Chờ cả Pod đạt Ready:

~~~bash
kubectl -n demo wait --for=condition=Ready pod/shared-demo --timeout=120s
kubectl -n demo get pod shared-demo -o wide
kubectl -n demo get service shared-demo
kubectl -n demo get endpointslices -l kubernetes.io/service-name=shared-demo
~~~

Nếu Pod chưa Ready, đừng vội đổi cấu hình. Xem `describe pod`, Events, logs của `web` và `writer`; có thể cluster chưa kéo được image, thiếu tài nguyên hoặc volume chưa mount thành công.

### 9.4. Chứng minh hai container có filesystem gốc khác nhau nhưng cùng volume

~~~bash
# Từ writer: đọc file ở /site.
kubectl -n demo exec shared-demo -c writer -- cat /site/index.html

# Từ web: đọc cùng nội dung qua mount path khác.
kubectl -n demo exec shared-demo -c web -- cat /usr/share/nginx/html/index.html

# Xem log riêng của writer.
kubectl -n demo logs shared-demo -c writer --tail=10
~~~

Hai lệnh `cat` nên cho ra cùng nội dung gần thời điểm kiểm tra. Container `web` không tự có lệnh shell và file của BusyBox trong root filesystem, còn `writer` không tự có cấu hình nginx; chỉ dữ liệu trong **volume được mount chung** là nhìn thấy từ cả hai.

Trong manifest, chỉ `writer` có biến môi trường `POD_NAME` được khai báo. Các biến môi trường không tự động dùng chung chỉ vì hai container ở cùng Pod.

### 9.5. Chứng minh chia sẻ `localhost`

Từ container `writer`, dùng công cụ `wget` của BusyBox gọi nginx đang chạy trong container `web`:

~~~bash
kubectl -n demo exec shared-demo -c writer -- \
  wget -qO- http://127.0.0.1:80/index.html
~~~

Kết quả là nội dung `index.html` mà writer đã ghi. Request đi tới **loopback chung của Pod**. Không cần biết Pod IP, không cần tạo thêm Service và không cần lấy IP của node để hai container này giao tiếp.

Để kiểm tra từ máy có `kubectl`:

~~~bash
# Terminal 1: giữ phiên port-forward chạy.
kubectl -n demo port-forward pod/shared-demo 8080:80

# Terminal 2:
curl http://127.0.0.1:8080/index.html
~~~

`port-forward` là đường truy cập tạm phục vụ kiểm tra, không phải giải pháp public ứng dụng production. Service `shared-demo` là đường truy cập nội bộ cluster; Pod khác trong cùng namespace có thể gọi `http://shared-demo` nếu cluster DNS và network policy cho phép.

### 9.6. Quan sát trạng thái container và tài nguyên

~~~bash
# Một Pod nhưng có hai trạng thái container và hai image.
kubectl -n demo get pod shared-demo -o yaml

# Events, image pull, container ID, mounted volumes và readiness.
kubectl -n demo describe pod shared-demo

# Logs của từng container tách biệt.
kubectl -n demo logs shared-demo -c web --tail=10
kubectl -n demo logs shared-demo -c writer --tail=10

# Nếu Metrics Server đã hoạt động:
kubectl -n demo top pod shared-demo --containers
~~~

Trong `status.containerStatuses[]`, hãy tìm từng `name`, `ready`, `restartCount` và trạng thái `state`. Hai container **không có cùng log hoặc restartCount**. Tên Pod vẫn là `shared-demo`; flag `-c` chỉ rõ container cần quan sát.

### 9.7. Thử vòng đời volume trong cluster lab

Chỉ với Pod demo và khi đã xác nhận không có dữ liệu cần giữ:

~~~bash
# Xóa riêng Pod demo, Service vẫn còn và có thể tạm thời không có endpoint.
kubectl -n demo delete pod shared-demo

# Vì Pod được tạo trực tiếp, muốn có Pod mới cần apply lại.
kubectl apply -f shared-demo.yaml
kubectl -n demo wait --for=condition=Ready pod/shared-demo --timeout=120s
kubectl -n demo exec shared-demo -c writer -- cat /site/index.html
~~~

Pod được tạo lại có UID khác, có thể có IP khác. `emptyDir` của Pod mới bắt đầu trống; writer sẽ tạo file mới. **Dữ liệu cũ của `emptyDir` không được khôi phục.** Trong ví dụ này bạn nhìn thấy nội dung mới vì writer tái tạo dữ liệu, không phải vì Kubernetes giữ nguyên volume cũ.

Khi hoàn tất bài:

~~~bash
# Chỉ xóa đúng hai tài nguyên từ file lab.
kubectl -n demo delete -f shared-demo.yaml
~~~

Không xóa namespace `demo` nếu namespace đó chứa tài nguyên của người khác. Không dùng `kubectl delete all --all -A` để "dọn sạch" một bài thực hành.

## 10. Từ Pod trực tiếp đến workload production

Trong lab, tạo `kind: Pod` giúp thấy rõ cấu trúc. Trong production, nên để **controller** quản lý:

| Controller | Khi nào nên dùng | Quan hệ với Pod |
| --- | --- | --- |
| **Deployment** | API/frontend/worker chạy liên tục và các replica có thể thay thế nhau | Quản lý ReplicaSet, tạo/thay Pod và rollout Pod template |
| **StatefulSet** | Replica cần định danh ổn định, thường gắn volume riêng và quy tắc cập nhật phù hợp | Quản lý Pod có ordinal và có thể có PVC riêng |
| **Job** | Tác vụ có điểm kết thúc, cần retry/hoàn thành | Tạo Pod xử lý rồi ghi nhận `Complete` hoặc `Failed` |
| **CronJob** | Tác vụ cần chạy theo lịch | Tạo Job theo lịch; Job tạo Pod |
| **DaemonSet** | Agent cần chạy trên các node phù hợp | Duy trì Pod ở phạm vi node mong muốn |

**Đơn vị Kubernetes đặt lên node vẫn là Pod.** Nếu Deployment cần ba replica của mẫu hai container, kết quả mong muốn thường là **ba Pod**, tổng cộng **sáu container thường**. Scheduler có thể đặt nhiều Pod trên cùng node nếu đủ tài nguyên và không có chính sách phân tán.

### 10.1. Vì sao Service cần thiết?

Pod IP có thể đổi khi rollout, scale, node lỗi hoặc Pod bị thay thế. Service cung cấp endpoint logic ổn định theo selector và tình trạng readiness của Pod. Container trong **cùng Pod** có thể gọi nhau bằng `localhost`; các **Pod khác nhau** thường nên dùng **Service DNS/API**, chứ không hard-code Pod IP.

### 10.2. Thiết kế vòng đời an toàn

- **Readiness** phải phản ánh khả năng phục vụ thật; xác định container hỗ trợ nào là điều kiện bắt buộc.
- **Resources** phải tính cả app và sidecar; một sidecar không giới hạn bộ nhớ có thể gây áp lực node.
- **Storage** phải tương ứng vòng đời dữ liệu: `emptyDir` cho dữ liệu tái tạo, PVC/object storage/database cho dữ liệu cần giữ.
- **Security** nên theo quyền tối thiểu; không mount Secret/hostPath hoặc bật privileged tùy tiện.
- **Observability** cần có log/metric/tracing cho từng container; chỉ nhìn trạng thái Pod có thể che giấu lỗi của một container.
- **Rollout** cần graceful shutdown, khả năng tương thích của các thành phần trong cùng Pod và cơ chế retry phù hợp.

## 11. Xử lý sự cố Pod nhiều container theo từng lớp

### 11.1. Quy trình từ triệu chứng đến nguyên nhân

~~~mermaid
flowchart TD
    A["Pod hoặc ứng dụng có vấn đề"] --> B["kubectl get pod -o wide"]
    B --> C{"Pod có node chưa?"}
    C -->|Chưa| S["kubectl describe pod: scheduling, requests, taints"]
    C -->|Có| D["kubectl describe pod: Events và containerStatuses"]
    D --> E{"Container đã khởi động?"}
    E -->|Chưa| I["Image, volumes, init container, runtime"]
    E -->|Đã| F{"Pod/containers có Ready?"}
    F -->|Không| R["Probes, logs -c, app dependency, shared volume"]
    F -->|Có| N["Kiểm tra localhost, Service, policy và kết quả nghiệp vụ"]
~~~

### 11.2. Bảng tra cứu nhanh

| Biểu hiện | Có thể liên quan | Kiểm tra |
| --- | --- | --- |
| `Pending`, không có node | Requests tổng Pod quá lớn, affinity/taint/selector | `kubectl describe pod`, Events, node allocatable |
| `Init:CrashLoopBackOff` hoặc init chưa xong | Init container lỗi/chưa hoàn thành | `kubectl logs POD -c INIT_NAME`, `describe` |
| `ImagePullBackOff` ở một container | Image/tag, registry credential hoặc mạng node | `describe`, đúng `containers[].image` |
| `CrashLoopBackOff` của web | Command, config, bind port, OOM, probe | `logs POD -c web --previous`, container exit state |
| Web Ready nhưng writer không cập nhật file | Writer crash, sai mount path, quyền filesystem, thiếu dung lượng | `logs -c writer`, `exec -c writer` và `describe` |
| Writer thấy file, web không thấy | Hai container mount khác volume/path, rootfs khác, read permission | Đối chiếu `volumes` và `volumeMounts` của cả hai |
| `Address already in use` | Hai tiến trình bind trùng cổng trong cùng network namespace | Ports/protocol và `ss`/logs nếu image có công cụ |
| Gọi `localhost` từ Pod khác thất bại | `localhost` thuộc namespace của chính Pod đó | Gọi Service DNS/Pod IP phù hợp, kiểm tra policy |
| Container `OOMKilled` | Memory limit hoặc áp lực hệ thống | `describe pod`, resource limits, metrics/events |
| Pod bị xóa rồi mất file | `emptyDir` chỉ tồn tại cùng vòng đời Pod | PVC hoặc external storage nếu cần bền vững |
| Service không chọn Pod | Label selector sai hoặc Pod chưa Ready | `get svc -o yaml`, EndpointSlice, readiness |
| `kubectl logs POD` mơ hồ | Pod có nhiều container | Dùng `-c TEN_CONTAINER` |

### 11.3. Phân biệt vấn đề Pod, container và Service

**Nếu container writer lỗi nhưng nginx vẫn phục vụ nội dung cũ**, Pod có thể vẫn được báo Ready tùy probes. Khi đó cần sửa **cách xác định độ tươi dữ liệu** hoặc monitor writer, không chỉ kiểm tra mã HTTP 200 của nginx.

**Nếu cả hai container không lên do Pod chưa có node**, điều tra scheduler và nhu cầu tài nguyên của **cả Pod**. Restart riêng nginx sẽ không giải quyết ràng buộc scheduling.

**Nếu trong Pod gọi `localhost` được nhưng client từ Pod khác không gọi được**, cần xem Service, selector, Pod Ready, NetworkPolicy hoặc routing qua CNI. Không được suy luận vì `localhost` hoạt động nên mọi đường truy cập ngoài Pod cũng sẽ hoạt động.

**Nếu một container không nhìn thấy file của container kia**, hãy so `spec.volumes`, `volumeMounts`, đường mount, `readOnly` và quyền Linux; mặc định các root filesystems không chia sẻ nội dung.

## 12. Những ngộ nhận thường gặp

**"Pod chỉ là tên khác của container."** Sai. Pod là đối tượng Kubernetes chứa một hay nhiều container, có mạng, volume và vòng đời riêng ở cấp Pod.

**"Trong Pod, mọi container đều dùng chung filesystem."** Sai. Các container có root filesystem riêng; **chỉ những volume được mount chung** mới cung cấp dữ liệu dùng chung.

**"Container trong cùng Pod phải gọi nhau qua Service."** Sai. Chúng có thể giao tiếp bằng `localhost` vì chia sẻ network namespace. Service chủ yếu giúp các **Pod** khác nhau được tìm thấy qua địa chỉ logic.

**"Mỗi container trong Pod có một Pod IP riêng."** Sai trong mô hình mạng Pod thông thường. Các container chia sẻ **Pod IP**, không gian port và loopback.

**"Khai báo `containerPort` sẽ mở cổng ứng dụng."** Sai. Tiến trình vẫn phải listen; metadata không thay thế runtime.

**"Hai container trong Pod có thể chạy ở hai node."** Sai. Pod là đơn vị scheduling; chúng cùng node.

**"`restartPolicy: Always` khiến Pod bị xóa tự động được tạo lại."** Sai. Kubelet có thể restart **container trong Pod đang tồn tại**; để tạo **Pod mới** sau khi Pod bị xóa cần controller như Deployment/StatefulSet.

**"Sidecar không ảnh hưởng tài nguyên ứng dụng."** Sai. Nó tiêu thụ CPU/RAM/disk của node, làm tăng nhu cầu scheduling và có thể ảnh hưởng thời gian đáp ứng của app.

**"Mọi biến môi trường đều được chia sẻ vì dùng chung Pod."** Sai. `env` là cấu hình từng container; thông tin chung phải khai báo rõ bằng volume, ConfigMap/Secret, Downward API hoặc giao thức riêng.

**"Mọi container thấy tiến trình của nhau theo mặc định."** Sai. Process namespace thường tách biệt; `shareProcessNamespace` là cấu hình riêng cần cân nhắc bảo mật.

**"Pod Running đồng nghĩa Service đang gửi traffic đúng."** Sai. Phải kiểm tra readiness, selector, EndpointSlice, cổng và đường mạng.

**"`emptyDir` giữ dữ liệu sau khi Pod bị thay thế."** Sai. Nó tồn tại theo vòng đời Pod; dữ liệu bền vững phải được thiết kế ở storage phù hợp.

## 13. Câu hỏi và bài tập tự kiểm tra

### Bài tập 1 — Đếm đúng Pod và container

Deployment `billing` có `replicas: 4`; Pod template gồm một container API và một container sidecar. Khi đủ bốn Pod Ready, có bao nhiêu Pod và container ứng dụng/sidecar? Có bắt buộc bốn node không?

**Gợi ý đáp án:** **4 Pod**, **8 container** thuộc hai loại đã khai báo. Scheduler có thể đặt chúng trên một hoặc nhiều node tùy tài nguyên và ràng buộc; **không bắt buộc bốn node**.

### Bài tập 2 — `localhost` giữa container và Pod

Trong Pod A, container `proxy` gọi `http://localhost:8080` và nhận phản hồi từ container `api`. Trong Pod B, dùng `localhost:8080` có truy cập được `api` của Pod A không?

**Gợi ý đáp án:** **Không**. `localhost` của Pod B là loopback Pod B. Cần gọi Pod A qua Pod IP hoặc Service DNS phù hợp, tùy quy mô và yêu cầu ổn định.

### Bài tập 3 — File không xuất hiện

Container `writer` ghi `/tmp/report.csv`; container `web` muốn đọc `/tmp/report.csv` nhưng báo file không tồn tại. Cả hai ở cùng Pod. Vì sao?

**Gợi ý đáp án:** Root filesystem tách biệt; `/tmp` của mỗi container không tự dùng chung. Khai báo một volume tại `spec.volumes` và mount vào cả hai container, kiểm tra path/quyền phù hợp.

### Bài tập 4 — Restart container và xóa Pod

Một Pod có `emptyDir` và container app. Container app crash rồi được kubelet restart, file trong `emptyDir` thường còn không? Nếu Pod bị xóa rồi Deployment tạo Pod thay thế, file có còn không?

**Gợi ý đáp án:** Container restart trong **cùng Pod** thường vẫn đọc được dữ liệu `emptyDir`. Pod **thay thế** nhận volume `emptyDir` mới, dữ liệu cũ không đi theo.

### Bài tập 5 — Requests của hai container

Container A cần CPU request `200m`, memory request `128Mi`. Container B cần CPU `100m`, memory `64Mi`. Không có init container hay overhead đặc biệt. Yêu cầu scheduling cơ bản của hai container là gì?

**Gợi ý đáp án:** Tổng request cơ bản là **`300m CPU` và `192Mi memory`**. Scheduler phải tìm node đáp ứng yêu cầu **của Pod**, không đặt hai container lên hai node.

### Bài tập 6 — Mâu thuẫn cổng

Hai container trong cùng Pod cùng cố bind `0.0.0.0:8080/TCP`. Chuyện gì có thể xảy ra và nên xử lý thế nào?

**Gợi ý đáp án:** Vì cùng network namespace, lần bind sau có thể bị từ chối với lỗi **address already in use**. Đổi cổng hoặc địa chỉ bind phù hợp, hay tách thành hai Pod nếu yêu cầu triển khai/lifecycle độc lập.

### Bài tập 7 — Pod Ready nhưng nội dung lỗi thời

Pod `shared-demo` có nginx tiếp tục trả 200 cho `index.html` cũ, trong khi writer đã crash. Vì sao readiness của nginx chưa phát hiện lỗi?

**Gợi ý đáp án:** Probe chỉ kiểm tra endpoint nginx và nội dung còn tồn tại; nó không kiểm tra **độ tươi dữ liệu** hay sức khỏe writer. Cần bổ sung health contract/metric về quá trình ghi hoặc thiết kế readiness phản ánh phụ thuộc quan trọng, tránh dùng liveness restart mù quáng.

### Bài tập 8 — Chọn cấu trúc triển khai

Bạn có API nhận HTTP request và một worker xử lý queue, cần scale độc lập và có quyền truy cập dữ liệu khác nhau. Có nên đặt chúng vào cùng Pod để dùng chung `localhost`?

**Gợi ý đáp án:** Thường **không**. Dùng hai Deployment/Pod riêng, kết nối qua broker/API/Service; chúng có thể scale, rollout và áp quyền độc lập. Multi-container Pod phù hợp hơn cho những thành phần thật sự cần cùng vị trí và vòng đời.

## 14. Ghi nhớ để vận hành Kubernetes an toàn

| Khi quan sát | Câu hỏi nên hỏi |
| --- | --- |
| **Pod** | Pod được giao node nào, phase/Ready ra sao và controller nào đang sở hữu? |
| **Container** | Image, command, logs, restartCount, probe và giới hạn CPU/RAM của **container nào**? |
| **Network** | Container cùng Pod dùng `localhost`, còn Pod khác truy cập qua Service/DNS hay Pod IP? |
| **Storage** | Dữ liệu nằm trong rootfs, `emptyDir`, PVC hay kho ngoài? Nó có sống qua lần thay Pod không? |
| **Scheduling** | Nhu cầu tài nguyên và ràng buộc của **toàn Pod** có phù hợp node không? |
| **Lifecycle** | Container chỉ restart trong Pod hay controller đang tạo Pod mới? |
| **Security** | Container nào thật sự cần volume, Secret, quyền API, capability hay process visibility? |

**Nguyên tắc cốt lõi:** Pod là **đơn vị triển khai và lập lịch**, còn container là **đơn vị thực thi**. Các container trong Pod **chia sẻ địa chỉ mạng, không gian cổng, một số namespace và volume được mount chung**, nhưng **không tự động chia sẻ root filesystem, biến môi trường, trạng thái tiến trình hay giới hạn tài nguyên**. Chúng cùng nằm trên một node và cùng chịu vòng đời của Pod.

Khi đã hiểu ranh giới này, bạn có thể thiết kế sidecar/init container đúng mục đích, tính tổng nhu cầu tài nguyên, chọn nơi lưu dữ liệu bền vững và khắc phục sự cố chính xác trước khi mở rộng tới Deployment, Service, networking, storage, scheduling, RBAC, autoscaling và các quy trình rollout an toàn theo **trạng thái mong muốn**.
