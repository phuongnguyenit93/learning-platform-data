# Lựa chọn một hay nhiều container trong cùng Pod

> **Chương:** Pod và container  
> **Bối cảnh:** Kubernetes điều phối workload theo **trạng thái mong muốn**. Pod là đơn vị được scheduler đặt lên node và kubelet quản lý; mỗi Pod có thể chứa **một** hoặc **nhiều** container. Chọn số container phù hợp không chỉ là cách sắp xếp image: quyết định này ảnh hưởng trực tiếp đến vòng đời triển khai, mạng, lưu trữ, scheduling, autoscaling, bảo mật, giám sát và khắc phục sự cố trên cluster.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích Pod khác container như thế nào và những tài nguyên nào các container trong cùng Pod **chia sẻ**, những gì vẫn **tách biệt**.
2. Xác định trường hợp chỉ cần một container ứng dụng; trường hợp đáng dùng nhiều container vì có quan hệ phụ thuộc chặt chẽ.
3. Phân biệt **app container**, **init container**, **sidecar thông thường**, **sidecar theo cơ chế restartable init container** và **ephemeral container** dành cho debug.
4. Thiết kế manifest với nhiều container, volume chia sẻ, probe và resource requests/limits phù hợp.
5. Hiểu tác động của nhiều container tới Pod readiness, thất bại từng container, rolling update, scheduling và HPA.
6. Sử dụng `kubectl get`, `describe`, `logs -c`, `exec -c`, `rollout status` để quan sát và khoanh vùng lỗi đúng container.
7. Đưa ra quyết định dựa trên vòng đời, khả năng scale độc lập, mức cô lập, chi phí tài nguyên và mức độ gắn kết của các tiến trình.

---

## 1. Pod mới là đơn vị điều phối, container là tiến trình thực thi

Trong Kubernetes, **container** đóng gói tiến trình, môi trường chạy và dependencies của một thành phần phần mềm. **Pod** là một nhóm gồm một hoặc nhiều container được quản lý như **một đơn vị triển khai và scheduling**. Thông thường, một Pod có một container chính; nhưng Kubernetes cho phép bổ sung các container phối hợp chặt chẽ.

Ví dụ:

```text
Deployment/web
  └── ReplicaSet
       ├── Pod web-abc (Node A)
       │    └── Container: nginx
       └── Pod web-def (Node B)
            └── Container: nginx
```

Hoặc:

```text
Deployment/web
  └── ReplicaSet
       ├── Pod web-abc (Node A)
       │    ├── Container: application
       │    └── Container: local-proxy
       └── Pod web-def (Node B)
            ├── Container: application
            └── Container: local-proxy
```

Trong ví dụ thứ hai, **hai container của mỗi Pod phải chạy cùng node**. Scheduler không chọn Node A cho `application` rồi Node B cho `local-proxy` của **cùng một Pod**. Khi Deployment scale từ hai lên ba replica, một Pod mới được tạo và bản sao đó thường chứa **đầy đủ các container** theo Pod template.

### 1.1. Ai chịu trách nhiệm về điều gì?

| Lớp | Trách nhiệm chính | Liên hệ với nhiều container |
| --- | --- | --- |
| **Deployment / ReplicaSet controller** | Duy trì số Pod và Pod template mong muốn | Tạo Pod chứa toàn bộ danh sách container đã khai báo |
| **Scheduler** | Chọn node cho **Pod** dựa trên requests, ràng buộc, volume và chính sách | Tính tài nguyên Pod, không đặt từng app container lên các node khác nhau |
| **Kubelet** | Quản lý các container của Pod đã được gán cho node | Chuẩn bị volume, chạy init, quản lý container chính, probe và restart |
| **Container runtime (CRI)** | Tạo sandbox và thực thi container | Chạy từng container trong môi trường Pod |
| **CNI/network plugin** | Thiết lập mạng cho Pod | Các container dùng chung network namespace theo mô hình Pod thông thường |
| **CSI/volume layer** | Chuẩn bị và gắn/mount volume | Container chỉ thấy volume khi được khai báo `volumeMounts` phù hợp |
| **Ứng dụng** | Cung cấp logic nghiệp vụ, health endpoint, dữ liệu và giao thức | Các container phối hợp phải có hợp đồng giao tiếp, lỗi và shutdown rõ ràng |

Pod chạy được **không có nghĩa** nghiệp vụ hoạt động đúng. Một container proxy khỏe không đảm bảo container ứng dụng khỏe; một container chạy nền lỗi có thể làm hệ thống sai dù HTTP endpoint vẫn trả 200. Phải quan sát trạng thái **từng container** và các kết quả end-to-end.

### 1.2. Tài nguyên thường được chia sẻ và tách biệt

| Thuộc tính | Container trong cùng Pod |
| --- | --- |
| **Node / scheduling** | Cùng node; Pod được đặt như một đơn vị |
| **Pod IP và network namespace** | Thường dùng chung một Pod IP, không gian cổng và `localhost` |
| **Volume** | Có thể dùng chung **nếu** container khai báo mount volume phù hợp |
| **Root filesystem của image** | Mỗi container có filesystem riêng; không tự động nhìn thấy file trong image của container khác |
| **Process/PID namespace** | Mặc định không chia sẻ toàn bộ PID namespace; có thể cấu hình `shareProcessNamespace: true` nếu cần và được hỗ trợ |
| **CPU và memory** | Cùng sử dụng tài nguyên node, nhưng có requests/limits và accounting ở cấp container; Pod có tổng nhu cầu tài nguyên |
| **Image, command, env, probes** | Cấu hình riêng cho từng container |
| **ServiceAccount** | Pod sử dụng một danh tính ServiceAccount; việc mount token/credential vào container có thể cấu hình thêm |
| **Lifecycle do controller quản lý** | Pod được tạo/thay thế như một đơn vị, dù kubelet có thể restart từng container |
| **NetworkPolicy** | Chính sách mạng thường chọn **Pod**, không phân biệt hai container cùng chia sẻ Pod IP |

Do đó, Kubernetes không yêu cầu mô hình **“mỗi Pod đúng một container”**. Hướng thiết kế thực tế là: **chỉ ghép những tiến trình cần chung vị trí và vòng đời, còn lại ưu tiên tách để dễ mở rộng, nâng cấp và cô lập lỗi.**

---

## 2. Khi nào một container trong một Pod là đủ?

Một Pod có **một container ứng dụng** là lựa chọn khởi đầu phù hợp cho phần lớn dịch vụ web, REST API, frontend, consumer, worker hoặc tác vụ theo lô đã được đóng gói tốt.

Ví dụ: API `orders` gồm một tiến trình HTTP. API này gọi Redis, PostgreSQL và các service khác qua mạng. Không cần đặt Redis hay PostgreSQL vào cùng Pod chỉ vì API phụ thuộc vào chúng.

```mermaid
flowchart LR
    C["Client"] --> S["Service orders"]
    S --> A["Pod orders-1: API"]
    S --> B["Pod orders-2: API"]
    A --> DB["Database Service / managed DB"]
    B --> DB
    A --> Q["Message Broker"]
    B --> Q
```

Với mô hình này:

- Deployment `orders` scale độc lập theo traffic API.
- Database và message broker có khả năng cấp tài nguyên, sao lưu và tính sẵn sàng theo vòng đời riêng.
- Triển khai phiên bản API mới không buộc thay thế Pod database.
- Chỉ cần xem log/trạng thái của một container cho phần lớn lỗi nội bộ API.
- Mỗi bản sao Pod mang ít container hơn, tiết kiệm overhead nếu không cần agent đi kèm.

### 2.1. Ưu điểm của thiết kế một container

**Đơn giản hơn khi vận hành.** Một image, một entrypoint và tập probe rõ ràng giúp chẩn đoán nhanh các trạng thái `ImagePullBackOff`, `CrashLoopBackOff`, `OOMKilled` hoặc readiness fail.

**Scale rõ ràng.** Khi HPA đổi số replica, mỗi Pod mới bổ sung một bản sao ứng dụng. Không tự nhân số lượng sidecar/agent không cần thiết theo số Pod.

**Ít phụ thuộc startup.** Container không cần chờ một companion chạy cùng Pod, trừ những dependency bên ngoài vốn cần được xử lý bằng timeout/retry/readiness.

**Giảm bề mặt rủi ro.** Ít image, tiến trình, cổng và volume chung hơn; giảm việc một companion đọc dữ liệu của ứng dụng hoặc chiếm tài nguyên.

### 2.2. Một container không có nghĩa chỉ được chạy một thread

Một tiến trình web có thể dùng nhiều thread, worker pool hoặc process con trong **cùng container**, tùy phần mềm. Mục đích của Kubernetes không phải ép mỗi thread/process thành một container.

Tuy nhiên, nếu image cố nhồi nhiều dịch vụ **độc lập** vào một container bằng script `start-everything.sh`, bạn sẽ khó áp dụng probe, giới hạn tài nguyên, logging và vòng đời riêng. Khi các phần mềm thật sự cần quản lý độc lập, nên tách thành **container hoặc Pod phù hợp**, chứ không mặc định đặt mọi thứ vào một image.

### 2.3. Quy tắc ưu tiên

Bắt đầu bằng một container. Chỉ bổ sung container khác khi bạn mô tả rõ:

1. Nó thực hiện **chức năng hỗ trợ** nào mà ứng dụng chính không cần nhúng trực tiếp?
2. Vì sao chức năng đó cần **cùng Pod**, thay vì Service riêng, DaemonSet, Job hoặc dịch vụ managed?
3. Nếu container hỗ trợ lỗi, ứng dụng còn nên được xem là `Ready` không?
4. Nó có cần **scale theo số Pod ứng dụng** không?
5. Nó phải chia sẻ **`localhost`, volume hay thứ tự startup** cụ thể nào?

Không trả lời được các câu trên thường là dấu hiệu chưa cần kiến trúc nhiều container.

---

## 3. Cùng Pod thật sự chia sẻ những gì?

### 3.1. Mạng: chung IP, chung cổng, dùng `localhost`

Các app container trong cùng Pod chia sẻ network namespace theo mô hình Pod thông thường. Giả sử ứng dụng lắng nghe `127.0.0.1:8080` và một proxy cùng Pod lắng nghe `0.0.0.0:15000`.

Proxy có thể gọi:

```text
http://127.0.0.1:8080
```

mà **không cần Kubernetes Service** riêng cho ứng dụng bên trong cùng Pod.

```mermaid
flowchart TB
    EXT["Client / Service bên ngoài"] --> P
    subgraph POD["Một Pod, một Pod IP"]
        P["Container proxy :15000"]
        A["Container application :8080"]
        P -->|"localhost:8080"| A
    end
```

Các hệ quả:

- **Không thể có hai tiến trình cùng bind một tổ hợp địa chỉ/giao thức/cổng** trong cùng network namespace. Hai container cùng cố lắng nghe `0.0.0.0:8080/TCP` sẽ xung đột cổng.
- `containerPort` trong manifest chủ yếu là mô tả metadata và giúp tham chiếu cổng; khai báo nó **không tự khiến ứng dụng mở cổng**, cũng không cô lập không gian cổng giữa các container.
- Một Service chọn **Pod** làm backend. `targetPort` cần trỏ đến cổng mà một tiến trình trong Pod thực sự lắng nghe; Service không tạo mạng riêng cho từng container.
- NetworkPolicy thường áp dụng theo Pod IP. Nếu cần chính sách ingress/egress khác biệt mạnh giữa hai phần mềm, chúng có thể phù hợp hơn khi nằm ở **hai Pod**.

### 3.2. Volume: chia sẻ có chủ đích, không tự chia sẻ mọi file

Các container có root filesystem khác nhau. File `/app/config.json` có trong image A **không tự động xuất hiện** ở đường dẫn tương tự của container B.

Muốn trao đổi file, khai báo volume cấp Pod và mount vào các container cần dùng:

```yaml
spec:
  containers:
    - name: app
      image: nginx:stable-alpine
      volumeMounts:
        - name: shared
          mountPath: /usr/share/nginx/html
          readOnly: true
    - name: writer
      image: busybox:1.36
      command: ["sh", "-c", "echo hello > /site/index.html; sleep 3600"]
      volumeMounts:
        - name: shared
          mountPath: /site
  volumes:
    - name: shared
      emptyDir: {}
```

Ở đây `writer` ghi file `/site/index.html`, `app` thấy cùng dữ liệu qua `/usr/share/nginx/html/index.html`, dù đường dẫn mount khác.

**Vòng đời `emptyDir`:** được tạo khi Pod được gán vào node, còn tồn tại trong vòng đời Pod, có thể sống qua restart **một container**; dữ liệu không được bảo đảm tồn tại khi **Pod bị xóa/thay thế** hoặc node gặp sự cố mất dữ liệu. Nếu cần dữ liệu bền vững, hãy thiết kế PersistentVolumeClaim/CSI hoặc kho dữ liệu ngoài cluster.

Ngay cả volume chung cũng không tự giải quyết đồng bộ dữ liệu: hai tiến trình cùng ghi một file có thể gây race condition. Cần quy ước owner, atomic write/rename, file locking hoặc protocol phù hợp.

### 3.3. Process namespace và IPC không tự đồng nhất

Mặc định, mỗi container thường có PID namespace riêng dù chia sẻ Pod network namespace. Điều này có nghĩa `ps` ở container A không nhất thiết hiển thị process của container B.

Bạn có thể bật:

```yaml
spec:
  shareProcessNamespace: true
```

khi cần hai container quan sát process nhau và môi trường/runtime hỗ trợ. Tuy nhiên, điều này tăng bề mặt tương tác và rủi ro bảo mật; không nên bật chỉ vì hai container cùng Pod.

Các cơ chế IPC/shared memory cũng phụ thuộc cấu hình namespace, volume và runtime. **Không suy ra “cùng Pod” nghĩa là tự động chia sẻ mọi PID, IPC và filesystem.**

### 3.4. Một Pod, một ServiceAccount

`spec.serviceAccountName` được chọn ở **cấp Pod**, không có một ServiceAccount Kubernetes độc lập cho từng app container trong cùng Pod. Việc container nào được mount projected token/secret có thể cấu hình riêng, nhưng danh tính ServiceAccount của workload vẫn thuộc Pod.

Nếu hai tiến trình yêu cầu mức quyền Kubernetes API rất khác nhau, hoặc một tiến trình không đáng tin bằng tiến trình còn lại, cần cân nhắc **tách Pod** để có danh tính và ranh giới bảo mật rõ hơn.

---

## 4. Khi nào nhiều container trong cùng Pod có giá trị?

Nhiều container phát huy tác dụng khi các tiến trình tạo thành **một đơn vị chức năng khó tách rời**, cần chung node/Pod IP/volume và thường nên triển khai, thay thế hoặc scale cùng nhau.

| Tình huống | Một hay nhiều container? | Lý do |
| --- | --- | --- |
| HTTP API độc lập, gọi database qua Service | **Một container API** | DB có vòng đời và scale riêng |
| API cần proxy cục bộ trên `localhost` cho mọi request | **Có thể dùng sidecar** | Proxy và app cần cùng Pod IP/vòng đời |
| Ứng dụng cần init file cấu hình trước khi chạy | **Init container + app** | Bước chuẩn bị chạy trước app; không cần tiến trình thường trực |
| Web server đọc file do helper cập nhật liên tục trong cùng volume | **Hai container trong Pod** nếu coupling thật sự cần | Chung volume, cùng nơi phục vụ file |
| Agent thu log dùng chung cho mọi Pod trên node | **Ưu tiên xem DaemonSet/stack quan sát** | Không nhất thiết nhân agent cho từng Pod |
| Frontend và backend có traffic/scale khác nhau | **Hai Deployment/Pod độc lập** | Scale, release, bảo mật, failure độc lập |
| Worker queue và API HTTP | **Thường là hai Deployment** | Workload, tài nguyên và chính sách autoscaling khác |
| Database và API cùng ứng dụng | **Thường tách** | Storage, HA, backup, lifecycle khác nhau |
| Debug tạm thời image thiếu shell | **Ephemeral container** nếu hỗ trợ | Phục vụ chẩn đoán, không phải thành phần production |
| Job cần helper log/proxy trong suốt tác vụ | **Cân nhắc native sidecar** | Lifecycle Job cần helper dừng đúng khi main hoàn thành |

### 4.1. Bốn tiêu chí quyết định

**Gắn kết vòng đời:** Hai tiến trình có cần được tạo, thay thế và nâng cấp như một đơn vị không? Nếu chúng có lịch phát hành khác nhau, tách Pod thường hợp lý hơn.

**Gắn kết vị trí và dữ liệu:** Có thật sự cần `localhost` hoặc file dùng chung trên node không? Nếu chỉ gọi API qua mạng, Service riêng thường đủ.

**Gắn kết khả năng mở rộng:** Nếu API cần 10 replica nhưng worker chỉ cần 2, đặt chúng cùng Pod khiến mỗi lần scale API cũng nhân worker theo; thường lãng phí hoặc gây tác dụng phụ.

**Gắn kết rủi ro:** Nếu helper hỏng, bạn có muốn coi toàn bộ Pod không sẵn sàng không? Nếu một container không đáng tin có thể truy cập cùng Pod IP/volume/credential, rủi ro có chấp nhận được không?

### 4.2. Sơ đồ lựa chọn

```mermaid
flowchart TD
    A["Có thành phần hỗ trợ ngoài ứng dụng chính?"] -->|Không| ONE["Một container trong Pod"]
    A -->|Có| B{"Chỉ chạy để chuẩn bị rồi kết thúc?"}
    B -->|Có| INIT["Init container"]
    B -->|Không| C{"Cần chung Pod IP, volume hoặc lifecycle?"}
    C -->|Không| SEP["Deployment/Job/Service/DaemonSet riêng"]
    C -->|Có| D{"Cần scale hoặc quản lý bảo mật độc lập?"}
    D -->|Có| SEP
    D -->|Không| SIDE["Container phụ trợ trong cùng Pod"]
    SIDE --> E{"Cần chạy trước main hoặc kết thúc đúng với Job?"}
    E -->|Có| NATIVE["Xem native sidecar nếu cluster hỗ trợ"]
    E -->|Không| REG["Sidecar thông thường"]
```

Đây là hướng phân tích, không phải luật bắt buộc. Mỗi ứng dụng cần đánh đổi giữa chi phí, thời gian khởi động, rủi ro và công cụ đã có trong cluster.

---

## 5. Các kiểu container thường gặp trong Pod

### 5.1. App container: làm công việc chính

Khai báo trong `spec.containers[]`. Container chính có thể là HTTP server, message consumer, compiler, batch processor hoặc database process. Mỗi container có cấu hình riêng:

- `image`, `command`, `args`, `env`, `ports`.
- `resources.requests`, `resources.limits`.
- `volumeMounts`, `securityContext`.
- `startupProbe`, `readinessProbe`, `livenessProbe` khi thích hợp.
- `lifecycle`, log và trạng thái chạy.

Một Pod có nhiều app container trong `spec.containers` **không mặc nhiên có khái niệm một container “quan trọng nhất”** trong Kubernetes API. “Main” và “helper” là vai trò do kiến trúc phần mềm quyết định; nếu muốn Kubernetes phản ánh sự phụ thuộc, bạn phải thiết kế probe và vòng đời phù hợp.

### 5.2. Init container: hoàn tất chuẩn bị trước khi app chạy

**Init container thông thường** nằm trong `spec.initContainers[]`, chạy **tuần tự**; từng init phải hoàn thành thành công rồi kubelet mới chuyển sang init tiếp theo và cuối cùng là app containers.

Ứng dụng phù hợp:

- Tạo file cấu hình ban đầu hoặc nạp template vào volume chung.
- Kiểm tra điều kiện môi trường cục bộ, chuẩn bị dữ liệu tạm.
- Thực hiện tác vụ setup riêng để image app gọn và hạn chế tool không cần thiết.

Ví dụ:

```yaml
spec:
  initContainers:
    - name: prepare-web-content
      image: busybox:1.36
      command: ["sh", "-c"]
      args:
        - |
          printf '%s\n' '<h1>Page initialized</h1>' > /shared/index.html
      volumeMounts:
        - name: page
          mountPath: /shared
  containers:
    - name: nginx
      image: nginx:stable-alpine
      volumeMounts:
        - name: page
          mountPath: /usr/share/nginx/html
  volumes:
    - name: page
      emptyDir: {}
```

**Lưu ý:** “Init chạy một lần” nên hiểu là **mỗi lần một Pod được khởi tạo thành công**, không phải chỉ chạy một lần cho toàn hệ thống. Pod bị thay thế hoặc init container retry có thể khiến thao tác lặp lại. Vì thế **không dùng init container trong mỗi replica để thực hiện database migration không idempotent**. Với migration một lần mỗi phiên bản, nên dùng Job hoặc quy trình release có lock và quản lý trạng thái tương ứng.

### 5.3. Sidecar thông thường: hỗ trợ liên tục trong Pod

Sidecar thông thường là một **container chạy cùng app** trong `spec.containers[]`. Hai container khởi động theo tiến trình được kubelet quản lý; không có đảm bảo thứ tự chặt chẽ kiểu “app chỉ start khi sidecar xong” nếu không bổ sung cơ chế phối hợp.

Ví dụ:

```yaml
spec:
  containers:
    - name: app
      image: example.invalid/my-app:1.0
    - name: proxy
      image: example.invalid/local-proxy:1.0
```

Đây chỉ là **đoạn minh họa cấu trúc**, sử dụng image giả `example.invalid` không dành để chạy. Trong production, cần image có nguồn kiểm soát, khai báo cổng, probes, tài nguyên và cấu hình proxy thích hợp.

Các use case:

- Proxy cạnh app để xử lý một luồng giao tiếp cục bộ.
- Adapter chuyển đổi định dạng log/metric theo yêu cầu đặc thù.
- Helper cập nhật file hoặc dữ liệu cục bộ cần thiết xuyên suốt vòng đời Pod.
- Một số giải pháp service mesh tự động thêm proxy sidecar bằng admission/injection.

**Không phải mọi Pod đều cần sidecar log.** Nếu ứng dụng đã ghi log ra `stdout`/`stderr`, hệ thống logging cấp node có thể thu thập mà không cần thêm một container sidecar cho từng Pod.

### 5.4. Native sidecar: restartable init container

Kubernetes hỗ trợ cơ chế **sidecar containers** với một container trong `initContainers` có:

```yaml
restartPolicy: Always
```

Điểm khác với init container thông thường:

- Đây là **restartable init container**, được kubelet khởi động theo thứ tự init.
- Nó **tiếp tục chạy** trong khi app container thực hiện công việc chính.
- Có thể dùng `startupProbe` để điều khiển khi nào sidecar được xem là đã khởi động và những bước khởi động tiếp theo được phép tiếp diễn.
- Có thể dùng `readinessProbe`; trạng thái readiness của sidecar được tính đến khi xác định readiness của Pod.
- Khi app container hoàn tất, sidecar kiểu này có ngữ nghĩa kết thúc khác container thông thường, đặc biệt hữu ích với **Job** cần hoàn thành sau khi công việc chính xong.

Ví dụ sau **chỉ minh họa cấu hình sidecar**; cần cluster hỗ trợ tính năng theo phiên bản và kiểm tra schema trước khi áp dụng:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sidecar-job-style-demo
  namespace: pod-layout-lab
spec:
  restartPolicy: Never
  initContainers:
    - name: helper
      image: busybox:1.36
      restartPolicy: Always
      command: ["sh", "-c"]
      args:
        - |
          echo ready > /shared/helper-ready
          while true; do date -u >> /shared/heartbeat.log; sleep 5; done
      startupProbe:
        exec:
          command: ["sh", "-c", "test -s /shared/helper-ready"]
        periodSeconds: 1
        failureThreshold: 10
      volumeMounts:
        - name: shared
          mountPath: /shared
  containers:
    - name: report
      image: busybox:1.36
      command: ["sh", "-c"]
      args:
        - |
          cat /shared/helper-ready
          sleep 6
          cat /shared/heartbeat.log
      volumeMounts:
        - name: shared
          mountPath: /shared
  volumes:
    - name: shared
      emptyDir: {}
```

Bản demo này cho thấy helper chạy trước, tạo tín hiệu startup và tiếp tục hoạt động khi `report` chạy. Container `report` hoàn thành là kết quả chính của Pod; cơ chế native sidecar được thiết kế để helper không ngăn Job hoàn thành khi app chính đã xong, trong các phiên bản hỗ trợ.

**Không nhầm ba thứ:**

| Loại | Nơi khai báo | Khi nào kết thúc? |
| --- | --- | --- |
| Init container thông thường | `initContainers[]`, không đặt `restartPolicy: Always` | Phải kết thúc thành công trước khi chuyển bước |
| Sidecar thông thường | `containers[]` | Có vòng đời như app container; có thể giữ Pod/Job hoạt động |
| Native sidecar | `initContainers[]`, `restartPolicy: Always` | Tiếp tục chạy cùng app, có ngữ nghĩa shutdown theo lifecycle Pod/Job |

Khi dùng Job với sidecar thông thường chạy `while true`, Job có thể **không bao giờ đạt hoàn thành** vì container helper không kết thúc. Native sidecar giải quyết một phần ràng buộc lifecycle này; vẫn cần kiểm tra cluster hỗ trợ và hệ thống log/proxy có flush dữ liệu lúc shutdown hay không.

### 5.5. Ephemeral container: hỗ trợ debug, không phải kiến trúc runtime

Ephemeral container được thêm vào Pod đang tồn tại thông qua API đặc biệt, thường bằng `kubectl debug`. Mục tiêu là chẩn đoán khi image ứng dụng nhỏ, không có shell, `curl`, `ps` hoặc công cụ mạng.

Ví dụ minh họa:

```bash
kubectl -n pod-layout-lab debug -it pod/TEN_POD \
  --image=busybox:1.36 --target=nginx -- sh
```

Thay `TEN_POD` bằng tên Pod thật. Khả năng chia sẻ process để xem tiến trình đích phụ thuộc runtime, namespace và cách debug được cấu hình.

Ephemeral container **không phải** cách chạy agent production dài hạn; nó có hạn chế khác app container như không hỗ trợ một số trường cấu hình và không dùng probes để tham gia trạng thái readiness. Không chèn debug container tùy tiện vào workload chứa dữ liệu nhạy cảm.

---

## 6. Bài thực hành: so sánh Pod một container và Pod nhiều container

Thí nghiệm gồm hai Deployment:

- `web-single`: mỗi Pod có đúng một container NGINX phục vụ trang mặc định.
- `web-multi`: mỗi Pod có **hai app container** là `nginx` và `updater`, cộng một init container `seed-page`. `nginx` đọc file từ volume chung, `updater` liên tục cập nhật file.

Cả hai đều có Service riêng để người học nhìn thấy **Service chọn Pod**, không chọn “một container” bằng tên.

> Chỉ thực hiện trên **cluster thử nghiệm**. Ví dụ sử dụng namespace riêng `pod-layout-lab`; cần quyền tạo Namespace, Deployment và Service. Kiểm tra `kubectl config current-context` trước khi chạy. Không dùng dữ liệu quan trọng.

### 6.1. Manifest đầy đủ

Lưu thành `pod-layout-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: pod-layout-lab
  labels:
    purpose: kubernetes-pod-composition-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-single
  namespace: pod-layout-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web-single
  template:
    metadata:
      labels:
        app: web-single
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: web-single
  namespace: pod-layout-lab
spec:
  type: ClusterIP
  selector:
    app: web-single
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-multi
  namespace: pod-layout-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web-multi
  template:
    metadata:
      labels:
        app: web-multi
    spec:
      terminationGracePeriodSeconds: 30
      initContainers:
        - name: seed-page
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              printf '%s\n' '<html><body><h1>Ready from init</h1></body></html>' > /site/index.html
          volumeMounts:
            - name: site-content
              mountPath: /site
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
          volumeMounts:
            - name: site-content
              mountPath: /usr/share/nginx/html
              readOnly: true
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
        - name: updater
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              while true; do
                printf '<html><body><h1>Multi-container Pod</h1><p>%s</p></body></html>\n' "$(date -u)" > /site/index.html.tmp
                mv /site/index.html.tmp /site/index.html
                echo "updated at $(date -u)"
                sleep 10
              done
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 64Mi
          volumeMounts:
            - name: site-content
              mountPath: /site
          readinessProbe:
            exec:
              command: ["sh", "-c", "test -s /site/index.html"]
            periodSeconds: 5
      volumes:
        - name: site-content
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: web-multi
  namespace: pod-layout-lab
spec:
  type: ClusterIP
  selector:
    app: web-multi
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Giải thích chi tiết:**

1. `web-single` có một app container trong `spec.containers`.
2. `web-multi` có hai app containers trong `spec.containers` **và** một init container trong `spec.initContainers`.
3. `seed-page` ghi trang ban đầu để NGINX có nội dung trước khi `updater` bắt đầu vòng lặp.
4. `updater` ghi file tạm rồi đổi tên trong cùng volume. Việc `mv` trên cùng filesystem giúp giảm khả năng NGINX đọc file đang viết dở trong ví dụ này.
5. `nginx` mount volume ở chế độ `readOnly: true`, `updater` mount để ghi. Hai container không phải dùng chung đường dẫn mount.
6. `nginx` có HTTP readiness; `updater` có readiness đơn giản kiểm tra file không rỗng. **Probe này không phát hiện file đã quá cũ** nếu updater bị treo mà không thoát; production cần tín hiệu kiểm tra freshness thật sự.
7. Hai Service chọn các Pod bằng selector khác nhau. Không có dịch vụ `updater` riêng vì nó không phục vụ kết nối ngoài qua network.
8. Mọi volume `emptyDir` là riêng theo **từng Pod**; không có shared filesystem giữa các replica.

Các image và tag trong ví dụ phục vụ học tập. Production nên dùng image đã kiểm thử, nguồn tin cậy, kiểm soát phiên bản và cân nhắc pin bằng digest.

### 6.2. Kiểm tra context, áp dụng manifest và quan sát Pod

```bash
kubectl config current-context
kubectl apply -f pod-layout-demo.yaml

kubectl -n pod-layout-lab rollout status deployment/web-single
kubectl -n pod-layout-lab rollout status deployment/web-multi

kubectl -n pod-layout-lab get deployments,pods,services -o wide
kubectl -n pod-layout-lab get pods -l app=web-single
kubectl -n pod-layout-lab get pods -l app=web-multi
```

Kết quả dự kiến khi cluster đủ tài nguyên và tải image thành công:

- Pod của `web-single` có **một app container** đang chạy.
- Pod của `web-multi` có **hai app container** đang chạy, Pod ở trạng thái `Ready` khi điều kiện của cả hai đáp ứng.
- `seed-page` đã hoàn thành nhưng không phải container chạy liên tục.
- Pod nhận một địa chỉ IP; cả hai app container của `web-multi` chia sẻ địa chỉ đó.
- Deployment/ReplicaSet theo dõi Pod template, không tạo hai Pod riêng cho `nginx` và `updater`.

Để kiểm tra toàn bộ trạng thái từng container, xem `kubectl describe` hoặc JSON/YAML của Pod thay vì suy từ cột `STATUS` chung:

```bash
kubectl -n pod-layout-lab get pods -l app=web-multi -o wide
kubectl -n pod-layout-lab get pods -l app=web-multi -o yaml
```

### 6.3. Đọc log đúng container

Một Pod nhiều container cần chỉ rõ container muốn xem:

```bash
kubectl -n pod-layout-lab logs deployment/web-multi -c updater --tail=20
kubectl -n pod-layout-lab logs deployment/web-multi -c nginx --tail=20
kubectl -n pod-layout-lab logs deployment/web-multi -c seed-page
```

`updater` sẽ in các dòng tương tự `updated at ...`. NGINX ghi access/error logs theo cấu hình image. `seed-page` là init container nên thường chỉ có log khởi tạo, và trong ví dụ này có thể không in gì.

Lệnh:

```bash
kubectl -n pod-layout-lab logs deployment/web-multi --all-containers=true --prefix=true --tail=20
```

có thể gom log các container của Pod được chọn theo khả năng của phiên bản `kubectl`; khi cần chẩn đoán chính xác, **chỉ rõ `-c`** để không nhầm nguồn log. Nếu Deployment có nhiều replica, lấy **tên Pod cụ thể** để bảo đảm đang xem đúng replica.

### 6.4. Chứng minh hai container thấy cùng dữ liệu

```bash
kubectl -n pod-layout-lab exec deployment/web-multi \
  -c updater -- cat /site/index.html

kubectl -n pod-layout-lab exec deployment/web-multi \
  -c nginx -- cat /usr/share/nginx/html/index.html
```

Hai đường dẫn khác nhau nhưng đọc cùng file từ `site-content`. Đợi một vài giây rồi thử lại; thời gian trong trang có thể thay đổi do `updater` ghi mỗi 10 giây.

Không có lệnh tương đương để đọc filesystem của `updater` từ `web-single`, vì chúng thuộc **hai Pod độc lập** và không chia sẻ `emptyDir`.

### 6.5. Truy cập từng Service

Mở **hai terminal riêng** và giữ mỗi lệnh chạy trong một terminal:

```bash
kubectl -n pod-layout-lab port-forward service/web-single 8080:80
```

```bash
kubectl -n pod-layout-lab port-forward service/web-multi 8081:80
```

Tại terminal khác trên cùng máy:

```bash
curl -fsS http://127.0.0.1:8080/
curl -fsS http://127.0.0.1:8081/
```

Trang thứ nhất là nội dung mặc định NGINX; trang thứ hai do `updater` ghi vào volume. `kubectl port-forward` chọn backend để thiết lập đường kết nối thử từ máy thao tác; ví dụ **không chứng minh** Ingress, external LoadBalancer hoặc DNS public đã hoạt động. Dừng từng port-forward bằng `Ctrl+C`.

### 6.6. Scale để thấy cả nhóm container cùng nhân bản

Trong phòng lab:

```bash
kubectl -n pod-layout-lab scale deployment/web-multi --replicas=3
kubectl -n pod-layout-lab rollout status deployment/web-multi
kubectl -n pod-layout-lab get pods -l app=web-multi -o wide
```

Bây giờ Deployment cố duy trì **ba Pod**, mỗi Pod có `nginx`, `updater`, init container đã chạy và **một `emptyDir` riêng**. Điều đó tương đương ba tiến trình NGINX và ba tiến trình updater ở trạng thái hoạt động bình thường, không phải một updater chung.

Nếu mỗi Pod cần một writer, mô hình này hợp lý. Nếu updater thực hiện một tác vụ toàn cluster như gửi email định kỳ, ba updater có thể tạo **công việc trùng**. Khi đó nên thiết kế một Job/CronJob/controller hoặc cơ chế leader/lock phù hợp, thay vì chạy sidecar theo mỗi replica.

Kết thúc thử nghiệm scale, đưa về một replica để dễ quan sát:

```bash
kubectl -n pod-layout-lab scale deployment/web-multi --replicas=1
```

Lưu ý thay replica bằng lệnh trực tiếp sẽ tạo khác biệt so với manifest trong thời gian thử nghiệm. Với quy trình production/GitOps, cập nhật nguồn khai báo phù hợp và xác định ai sở hữu trường replica.

---

## 7. Scheduling, tài nguyên và HPA khi có nhiều container

### 7.1. Scheduler phải đặt toàn bộ Pod

Giả sử một Pod có hai app container:

| Container | CPU request | Memory request |
| --- | ---: | ---: |
| `api` | `300m` | `256Mi` |
| `proxy` | `100m` | `64Mi` |
| **Tổng các app container** | **`400m`** | **`320Mi`** |

Khi xét scheduling, Kubernetes tính toán nhu cầu hiệu dụng của Pod từ requests của container, các yêu cầu init và overhead nếu áp dụng. Trong ví dụ **chỉ xét hai app container**, Pod cần khoảng `400m` CPU và `320Mi` memory requests; các quy tắc tính thực tế có thể thêm init container, native sidecar và pod overhead.

Nếu Deployment có 5 Pod giống nhau, chỉ riêng **requests của app containers** đã là:

```text
CPU    = 5 × 400m  = 2000m = 2 CPU
Memory = 5 × 320Mi = 1600Mi
```

Điều này cho thấy sidecar có overhead **nhân theo số replica**. Nếu cần 20 Pod mà mỗi proxy tiêu thụ 100m CPU request, bạn đã yêu cầu thêm khoảng 2 CPU riêng cho proxy, chưa tính những thành phần khác.

### 7.2. Init container cũng ảnh hưởng capacity

Init container thông thường không chạy đồng thời với app containers trong suốt vòng đời, nhưng yêu cầu tài nguyên trong giai đoạn init vẫn ảnh hưởng scheduling. Cách Kubernetes tính **effective Pod requests/limits** phụ thuộc tổng requests app container, yêu cầu init lớn nhất theo quy tắc tương ứng, và đặc tính của restartable init/native sidecar.

Không tính tài nguyên Pod bằng cách **chỉ nhìn container `app`**, cũng không luôn cộng mọi init container như thể chúng cùng chạy với app. Dùng manifest thật, thông tin Pod và tài liệu tương ứng với version cluster để tính capacity.

Ví dụ: một init cần `2Gi` memory để giải nén dữ liệu, còn app chỉ cần `128Mi`. Scheduler vẫn phải tìm node đáp ứng giai đoạn init. Nếu capacity không đủ, Pod `Pending` dù app container rất nhẹ.

### 7.3. Limits và cạnh tranh tài nguyên

`resources.requests` chủ yếu hỗ trợ scheduling và phân phối tài nguyên; `resources.limits` giới hạn hành vi tại runtime theo khả năng kernel/cgroup.

- Sidecar ăn CPU có thể làm chậm app, đặc biệt khi node quá tải.
- CPU limit có thể gây throttling; memory vượt giới hạn có thể khiến container bị `OOMKilled`.
- Một container lỗi memory không nhất thiết làm mọi container restart ngay, nhưng có thể làm readiness Pod giảm hoặc tạo áp lực node.
- Giới hạn `ephemeral-storage`, filesystem tạm và dữ liệu `emptyDir` có thể trở thành nút thắt cần quan sát.

**Đừng đặt requests cho sidecar bằng 0 theo thói quen** nếu nó thật sự tiêu thụ tài nguyên đáng kể. Requests quá thấp khiến nhiều Pod được đặt lên node hơn mức tải thực tế có thể chịu được.

### 7.4. HPA scale Pod, không scale riêng một container

Horizontal Pod Autoscaler (HPA) điều chỉnh số **replica của workload** phù hợp dựa trên metrics. Nếu Deployment có hai container, tăng từ 3 lên 6 replica nghĩa là tạo thêm ba Pod, mỗi Pod gồm cả hai container.

Những hệ quả:

1. Không thể nói “chỉ scale container `updater` từ 3 lên 6 nhưng giữ `nginx` là 3” trong **cùng một Deployment/Pod template**.
2. Với CPU utilization, HPA dựa trên metrics và requests theo quy tắc cấu hình; sidecar có thể ảnh hưởng tổng metrics hoặc chính sách scaling. Các metric theo container (nếu được hỗ trợ) cần cấu hình đúng container được theo dõi.
3. HPA quyết định replicas; scheduler vẫn cần node đủ capacity; node autoscaler, nếu có, là cơ chế khác.
4. Ngay cả khi thêm Pod thành công, ứng dụng còn phụ thuộc database/queue và các giới hạn nghiệp vụ.

Nếu hai thành phần cần **số bản sao khác nhau**, thường nên tách thành hai Deployment và kết nối qua Service hoặc broker.

### 7.5. Cập nhật image và rollout

Trong Deployment nhiều container, một thay đổi ở `spec.template` của **bất kỳ container nào** cũng có thể tạo revision mới và rollout các **Pod** mới. Ví dụ nâng image của sidecar sẽ khiến Pod template thay đổi, kéo theo thay Pod đang chạy ứng dụng chính.

Vì vậy:

- Không nên ghép phần mềm có chu kỳ phát hành hoàn toàn độc lập nếu việc restart toàn Pod không chấp nhận được.
- Cần phối hợp version giữa app và sidecar; kiểm thử trong rolling update khi Pod cũ và mới cùng hoạt động.
- `readinessProbe`, `terminationGracePeriodSeconds` và xử lý SIGTERM của ứng dụng phải phù hợp với lưu lượng đang xử lý.
- `kubectl rollout undo` xử lý revision Deployment theo lịch sử còn có, không tự khôi phục database schema hay tài nguyên khác.

---

## 8. Readiness, liveness, khởi động và thất bại từng container

### 8.1. Trạng thái Pod khác trạng thái container

Một Pod có thể có các container ở trạng thái khác nhau:

```text
Pod web-multi-abc:
  nginx:   Running, Ready
  updater: Waiting, reason=CrashLoopBackOff
```

Với sidecar thông thường trong `spec.containers`, Pod thường không được coi là `Ready` khi một app container chưa ở trạng thái ready. Nhưng cần phân biệt:

- **Pod phase `Running`** cho biết Pod đã được gán node và các container có thể đang chạy/đang khởi tạo/khởi động lại theo ngữ nghĩa phase; không đồng nghĩa tất cả container `Ready`.
- **Readiness** dựa vào trạng thái container, readiness probes (nếu có) và các điều kiện/gates liên quan.
- Nếu không khai báo readiness probe, một container đang chạy có thể được coi là ready dù chức năng nghiệp vụ bên trong đang hỏng.
- **`CrashLoopBackOff`** là lý do trạng thái chờ của container, không phải một `Pod.phase` độc lập.

Điều đó có nghĩa **đặt nhiều container cùng Pod không tự bảo đảm các container có health semantics đúng**. Cần định nghĩa rõ điều kiện nào khiến Pod có thể nhận traffic.

### 8.2. Liveness và readiness có mục đích khác nhau

| Cơ chế | Câu hỏi | Hành động liên quan |
| --- | --- | --- |
| `startupProbe` | Container đã khởi động xong chưa? | Trì hoãn liveness/readiness theo cơ chế của probe; thất bại quá ngưỡng có thể dẫn tới restart |
| `livenessProbe` | Container có cần được restart để phục hồi không? | Kubelet restart container khi vượt ngưỡng thất bại |
| `readinessProbe` | Container đủ khả năng nhận công việc/traffic chưa? | Ảnh hưởng readiness của Pod và khả năng được sử dụng làm endpoint |
| App-level synthetic test | Người dùng có thực hiện nghiệp vụ thành công không? | Cần monitoring và hành động ngoài probe của kubelet |

Ví dụ `updater` trong lab có readiness `test -s /site/index.html`. Nếu updater dừng cập nhật mà file cũ vẫn còn, phép thử này có thể tiếp tục báo đúng. Trong hệ thống thật, hãy bổ sung **heartbeat/freshness timestamp** hoặc một endpoint health có ý nghĩa, tránh dùng sự tồn tại của file như bằng chứng cho năng lực làm việc hiện tại.

### 8.3. Container hỏng thì điều gì bị restart?

Với Pod do Deployment quản lý, `restartPolicy` của Pod là `Always`. Khi một container thường thoát hoặc liveness fail, kubelet có thể restart **container đó** theo restart/backoff policy; không nhất thiết lập tức tạo Pod mới hay restart toàn bộ container khác.

Tuy nhiên:

- Pod bị xóa, bị evict, mất node hoặc Pod template thay đổi → controller có thể tạo **Pod thay thế**, gồm **toàn bộ container**.
- Container hỗ trợ đang `CrashLoopBackOff` → có thể khiến Pod chưa `Ready`, và Service không gửi traffic như kỳ vọng.
- Một helper không có health check phù hợp vẫn có thể tạo lỗi nghiệp vụ dù Pod xuất hiện bình thường.
- Init container không hoàn thành → app containers thông thường chưa được khởi chạy.
- Nếu Pod dùng volume tạm, **restart container** và **thay thế Pod** có tác động dữ liệu khác nhau.

### 8.4. Thứ tự startup cần được thiết kế, không dựa vào may mắn

Hai container trong `spec.containers[]` có thể khởi động gần như đồng thời. Nếu app cần proxy sẵn sàng trước khi mở cổng, có thể:

- Thiết kế app retry kết nối với backoff và timeout.
- Cấu hình readiness của app chỉ thành công khi luồng nội bộ thật sự sẵn sàng.
- Dùng native sidecar/`startupProbe` nếu cần thứ tự khởi động cấp Pod và cluster hỗ trợ.
- Với bước setup kết thúc rồi app mới chạy, dùng init container thông thường.

Tránh pattern “sleep 30” cố định để chờ dependency: trên node nhanh sẽ lãng phí; node chậm vẫn có thể chưa đủ. **Probe và retry theo điều kiện** phản ánh trạng thái thực tốt hơn.

### 8.5. Graceful shutdown và Job

Khi Pod bị terminate, Kubernetes có quy trình yêu cầu các container dừng trong khoảng `terminationGracePeriodSeconds`; ứng dụng cần xử lý `SIGTERM`, dừng nhận request mới, hoàn thành/ghi nhận công việc dang dở và giải phóng tài nguyên.

Với nhiều container, nên xác định thứ tự phụ thuộc: ví dụ app cần proxy còn sống để flush dữ liệu trước khi kết thúc. Sidecar dạng restartable init container có ngữ nghĩa shutdown đặc biệt; sidecar thông thường có thể bị dừng gần cùng giai đoạn với app tùy trường hợp. **Không phụ thuộc vào thứ tự tùy ý** nếu có nguy cơ mất dữ liệu; kiểm thử trên cluster đích.

Đặc biệt với Job: helper chạy vô hạn như app container thông thường có thể khiến Pod không hoàn thành dù công việc chính đã xong. Hãy cân nhắc native sidecar hoặc cơ chế helper có điều kiện kết thúc rõ ràng.

---

## 9. Bảo mật và cô lập khi ghép nhiều container

Một Pod nhiều container thuận tiện chia sẻ, nhưng cũng làm tăng **phạm vi tương tác** giữa các tiến trình.

### 9.1. Danh tính và quyền API

Pod có ServiceAccount chung. Một container không đáng tin có thể gây nguy cơ nếu được truy cập token, volume bí mật hoặc socket có quyền cao. Nên:

- Áp dụng **đặc quyền tối thiểu** cho ServiceAccount.
- Tắt tự mount ServiceAccount token khi workload không cần gọi Kubernetes API, hoặc kiểm soát mount theo nhu cầu.
- Chỉ mount Secret vào container thực sự cần sử dụng.
- Tránh gắn hostPath/socket runtime của node vào sidecar nếu không có lý do được kiểm soát.

Các container có thể có `securityContext` riêng, nhưng chúng vẫn chia sẻ Pod IP và có thể chung volume/danh tính. Nếu hai thành phần phải có ranh giới tin cậy mạnh, **tách Pod** thường hợp lý hơn.

### 9.2. Quyền filesystem và shared volume

Nếu container A chạy non-root UID 1000 và B ghi file dưới UID khác, volume chung có thể phát sinh lỗi `Permission denied`.

Những hướng cần xem:

- `runAsUser`, `runAsGroup`, `fsGroup` khi phù hợp.
- Permission và ownership của thư mục volume; có thể cần init container chuẩn bị.
- `readOnly` trên volumeMount của consumer.
- Cấu hình `readOnlyRootFilesystem` và thư mục ghi tạm của từng container.
- Policy/SELinux/AppArmor/seccomp của môi trường nếu có.

**Đừng sửa mọi lỗi permission bằng `chmod 777` hoặc chạy root lâu dài.** Cần điều chỉnh owner/group và quyền tối thiểu để cả producer/consumer hoạt động an toàn.

### 9.3. Giới hạn mạng

Các container cùng Pod IP có thể giao tiếp qua `localhost`. NetworkPolicy thường lọc ở cấp Pod; không thể dùng selector NetworkPolicy thông thường để chặn container A gọi container B qua loopback như khi chúng nằm ở hai Pod.

Nếu cần chính sách egress khác nhau hoặc service identity độc lập, đặt chúng trong Pod riêng cho phép kiểm soát và quan sát chi tiết hơn. Có thể cân nhắc cơ chế proxy/mesh hoặc network isolation nâng cao nếu nền tảng cung cấp, nhưng không giả định tất cả cluster giống nhau.

### 9.4. Chuỗi cung ứng và số lượng image

Mỗi container thêm một image, dependencies, phiên bản, lỗ hổng tiềm ẩn và chi phí pull/cache. Đối với platform, sidecar injection tự động có thể làm thay đổi resource requests và container count dù manifest ứng dụng ban đầu chỉ định một container.

Cần có inventory image, policy provenance/signature nếu tổ chức áp dụng, quy trình cập nhật phiên bản và giám sát lỗ hổng cho **toàn bộ container**, không chỉ image chính.

---

## 10. Quan sát và troubleshooting nhiều container

### 10.1. Đọc đúng tầng trạng thái

Khi Pod nhiều container bị lỗi, bắt đầu theo thứ tự sau:

1. **Pod có được schedule chưa?** Xem `NODE`, `Pending` và Events `FailedScheduling`.
2. **Init đã chạy xong chưa?** Xem `Init:...`, `initContainerStatuses`, log init.
3. **Container nào lỗi?** Xem `containerStatuses`, `lastState`, restartCount, `Waiting.reason`.
4. **Probe nào thất bại?** Xem `kubectl describe pod` và Events của container cụ thể.
5. **Giao tiếp nội Pod có đúng không?** Kiểm tra port `localhost`, file mount/permission, config.
6. **Service có backend `Ready` không?** Kiểm tra selector, EndpointSlice và network.
7. **Người dùng gặp lỗi nghiệp vụ gì?** Xem metrics, traces, log app và dependency.

### 10.2. Các lệnh hữu ích

```bash
kubectl -n pod-layout-lab get pods -o wide
kubectl -n pod-layout-lab get pods -l app=web-multi -o yaml

# Lấy tên Pod thật trước khi dùng tên cụ thể
kubectl -n pod-layout-lab get pods -l app=web-multi

kubectl -n pod-layout-lab describe pod TEN_POD_THUC_TE
kubectl -n pod-layout-lab logs TEN_POD_THUC_TE -c nginx --tail=100
kubectl -n pod-layout-lab logs TEN_POD_THUC_TE -c updater --tail=100
kubectl -n pod-layout-lab logs TEN_POD_THUC_TE -c seed-page
kubectl -n pod-layout-lab get events --sort-by=.lastTimestamp
```

Nếu container từng restart, thử log lần chạy trước:

```bash
kubectl -n pod-layout-lab logs TEN_POD_THUC_TE \
  -c updater --previous --tail=100
```

`--previous` chỉ trả dữ liệu khi có phiên container trước còn log để lấy. Pod bị xóa/thay thế hoặc node mất log có thể khiến dữ liệu không còn; hệ thống production nên có thu thập log tập trung theo yêu cầu vận hành.

### 10.3. Bảng triệu chứng và hướng suy luận

| Triệu chứng | Lớp cần xem trước | Nguyên nhân gợi ý |
| --- | --- | --- |
| `Pending` với `Insufficient memory` | Scheduler, tổng resource requests | App + sidecar + init quá lớn hoặc node thiếu capacity |
| `Init:CrashLoopBackOff` | Init container | Script setup lỗi, thiếu credential, volume permission, dependency |
| `ImagePullBackOff` ở helper | Runtime/registry/image của helper | Sai image/tag, registry không truy cập được, pull secret |
| `nginx` chạy, `updater` `CrashLoopBackOff` | Container updater, shared volume | Script thoát, quyền ghi, file path, OOM |
| Pod `Running` nhưng `READY` chưa đủ | Readiness của từng container | Health check, dependency, container chưa chạy |
| Hai container đều chạy nhưng HTTP 404 | Ứng dụng/config và file trong volume | Sai mountPath, file thiếu, NGINX document root không khớp |
| Port bind lỗi dù mỗi image chạy độc lập được | Network namespace chung | Hai container cùng lắng nghe một địa chỉ/cổng |
| File cập nhật không thấy ở container khác | Volume mount | Không cùng volume, sai đường dẫn, mount readOnly, permission |
| Dữ liệu mất khi Deployment tạo Pod mới | Vòng đời `emptyDir` | Volume tạm thuộc Pod cũ; cần PVC/kho dữ liệu bền vững |
| Scale lên 10 làm CPU tăng mạnh | Sidecar nhân theo Pod | Requests/limits và overhead trên mỗi replica |
| Job mãi không `Complete` | Container chạy nền | Sidecar thông thường không kết thúc; xem native sidecar |
| Service có Pod nhưng trả 503/no endpoints | Pod readiness / Service selector | Một container chưa Ready hoặc selector sai |
| `kubectl logs` cho nhầm thành phần | Chọn container | Thêm `-c <container>` hoặc dùng đúng Pod |

### 10.4. Ví dụ: app phục vụ HTTP nhưng proxy local lỗi

Giả sử request từ client đi qua Service vào proxy container, proxy chuyển tới app qua `127.0.0.1:8080`.

- Nếu proxy chưa lắng nghe cổng đích, Service có thể timeout dù app process vẫn chạy.
- Nếu app chưa lắng nghe `8080`, proxy có thể trả 502/503; cần kiểm tra kết nối nội Pod từ proxy tới app.
- Nếu readiness chỉ kiểm tra app trực tiếp mà không kiểm tra đường proxy thực tế, Pod có thể `Ready` trong khi đường request người dùng bị lỗi.
- Cần thiết kế readiness phản ánh khả năng phục vụ **đường request thực**, và theo dõi metric của cả proxy lẫn app.

Chẩn đoán đúng bắt đầu từ **path của request**, không chỉ tên container nào đang `Running`.

### 10.5. Ví dụ: sidecar làm cả Pod chưa Ready

Giả sử Pod có app và log forwarder. Nếu log forwarder readiness fail, Pod có thể mất readiness dù HTTP app vẫn có khả năng trả request.

Hãy đặt câu hỏi: **Log forwarder có thật sự là điều kiện bắt buộc để phục vụ người dùng?** Nếu là yêu cầu compliance hoặc protocol, Pod chưa Ready có thể là quyết định có chủ đích. Nếu không, bạn có thể cần thay đổi probe, tách agent ra DaemonSet hoặc thiết kế cơ chế buffer log cục bộ.

Không phải mọi helper nên có quyền khiến app rút khỏi traffic, và cũng không phải helper nào nên bị bỏ qua khi lỗi. **Điều kiện readiness là quyết định sản phẩm/vận hành.**

---

## 11. Các anti-pattern phổ biến

### 11.1. Đặt hai microservice độc lập trong một Pod

Ví dụ ghép `catalog-api` và `checkout-api` chỉ vì chúng hay gọi nhau:

```text
Pod
  ├── catalog-api
  └── checkout-api
```

Nếu `catalog-api` cần 10 replica và `checkout-api` cần 3, cấu trúc trên ép số lượng của hai thành phần đi cùng nhau. Một bản release checkout cũng thay Pod catalog; quyền/mạng/container failure khó cô lập.

Giải pháp phổ biến là **hai Deployment**, mỗi bên có Service và cấu hình autoscaling/probe độc lập.

### 11.2. Dùng init container làm migration một lần cho toàn hệ thống

Nếu Deployment có 10 Pod, mỗi Pod có init chạy `ALTER TABLE` không kiểm soát concurrency, bạn có thể tạo 10 lần thực thi, tranh lock hoặc lỗi dữ liệu. Pod bị thay thế có thể chạy init lại.

Migration nên thuộc quy trình triển khai hoặc Job được kiểm soát, có idempotency/lock và rollback plan phù hợp.

### 11.3. Sidecar chỉ để chuyển log `stdout` thành file rồi đẩy đi

Trong nhiều cluster, agent log cấp node đã thu được `stdout`/`stderr` của container. Sidecar đọc file chỉ để forward có thể làm tăng container count, lưu trữ tạm và CPU mà không tăng giá trị.

Tuy nhiên, nếu ứng dụng legacy chỉ ghi file hoặc có yêu cầu định dạng đặc thù, sidecar có thể cần thiết. Quyết định dựa trên **luồng log hiện có**, không theo một mẫu mặc định.

### 11.4. Dùng `localhost` khi hai container ở hai Pod

`localhost` luôn trỏ tới **network namespace hiện tại**. Nếu `api` và `cache` nằm ở hai Pod khác nhau, gọi `http://localhost:6379` từ API sẽ không tự đến cache. Khi tách Pod, dùng Service DNS/address phù hợp.

Ngược lại, nếu hai container thật sự cùng Pod, tạo Service riêng chỉ để proxy gọi app trong chính Pod thường không cần thiết; `localhost` có thể đơn giản và giảm phụ thuộc discovery.

### 11.5. Tưởng container được schedule riêng

Khi một sidecar cần rất nhiều RAM, cả Pod có thể `Pending` dù app chính nhẹ. Không thể yêu cầu scheduler đặt sidecar ở node khác mà vẫn giữ chúng trong cùng Pod. Nếu cần phần cứng/scale khác nhau, hãy tách workload.

### 11.6. Dựa vào `emptyDir` cho dữ liệu nghiệp vụ bền vững

Volume chung trong Pod là phương tiện giao tiếp tiện lợi, nhưng `emptyDir` không phải backup. Mất Pod có thể mất dữ liệu. Nếu file cần sống qua rollout/node failure, chọn PVC, object storage hoặc database với đặc tính durability và consistency phù hợp.

### 11.7. Bỏ qua điều kiện dừng của sidecar trong Job

Với Job, sidecar thông thường chạy mãi có thể khiến Pod không hoàn tất. Native sidecar theo cơ chế restartable init container hoặc helper có cơ chế thoát hợp lệ có thể giải quyết đúng lifecycle. Đừng thiết kế Job với `while true` trong một app container bổ trợ mà không có kế hoạch kết thúc.

---

## 12. Checklist quyết định trước khi dùng multi-container Pod

Trước khi thêm một container, trả lời các câu sau:

| Câu hỏi | Nếu “Có” | Nếu “Không” |
| --- | --- | --- |
| Hai thành phần phải ở **cùng node**? | Multi-container có thể phù hợp | Xem Deployment/Job riêng |
| Cần giao tiếp **qua localhost**? | Một lý do mạnh để cùng Pod | Service độc lập có thể đủ |
| Cần chia sẻ volume cục bộ chặt chẽ? | Cùng Pod có lợi; chú ý dữ liệu/permission | Giao tiếp API/broker/storage ngoài có thể phù hợp |
| Cùng số replica và cùng nhu cầu autoscaling? | Multi-container dễ quản lý hơn | Tách workload để scale độc lập |
| Cùng nhịp release, rollback và downtime? | Có thể chia Pod lifecycle | Tách để giảm coupling |
| Cùng trust boundary và ServiceAccount? | Chia sẻ Pod chấp nhận được hơn | Tách Pod/identity |
| Helper chỉ chạy trước khi app khởi động? | Dùng init container | Xem sidecar/Service |
| Helper cần duy trì suốt vòng đời app? | Sidecar có thể phù hợp | Init/Job riêng |
| Helper cần dừng không chặn Job hoàn thành? | Xem native sidecar và hỗ trợ version | Sidecar thường có thể dùng nếu thoát hợp lệ |
| Có health/probe phản ánh lỗi của cả hệ thống? | Kiểm thử cách Pod Ready/Service endpoint hoạt động | Thiết kế lại readiness trước release |
| Tổng requests/limits phù hợp node và chi phí? | Có thể triển khai | Tối ưu tài nguyên hoặc tách |

### 12.1. Một quy trình ra quyết định ngắn

1. **Bắt đầu từ chức năng:** xác định container phụ trợ có cần thiết không và nó làm gì.
2. **Kiểm tra contract:** cần mạng `localhost`, volume hay startup/shutdown ordering?
3. **Kiểm tra độc lập:** cần số replica, phiên bản, danh tính bảo mật và lịch vận hành khác nhau không?
4. **Chọn kiểu container:** app duy nhất, init, sidecar thường, native sidecar, hay workload riêng.
5. **Thiết kế probes và tài nguyên:** readiness của cả Pod phải phản ánh tính sẵn sàng nhận request; đo requests/limits từng container.
6. **Thử lỗi có chủ đích:** container phụ chết, init lỗi, node bị thay, rollout, scale, data loss, policy.
7. **Vận hành theo desired state:** lưu Pod template trong Deployment/StatefulSet/Job tương ứng; dùng `kubectl` kiểm tra trạng thái từng container và rollback có kiểm soát.

---

## 13. Câu hỏi tự đánh giá

**Câu 1.** Một Pod có hai app container. Scheduler có thể đặt mỗi container lên một node khác nhau không?

**Gợi ý:** Không. Scheduler đặt Pod trên một node; các container thuộc Pod chạy ở node đó. Nếu cần phân bố, phải tách Pod.

**Câu 2.** Hai container trong cùng Pod có thể cùng bind cổng `8080/TCP` trên `0.0.0.0` không?

**Gợi ý:** Không, vì chia sẻ network namespace. Cần dùng cổng khác nhau hoặc thay đổi cách kiến trúc giao tiếp.

**Câu 3.** Vì sao container A không thấy `/config/settings.yaml` của container B dù chúng cùng Pod?

**Gợi ý:** Root filesystem riêng; phải khai báo volume và mount phù hợp, hoặc dùng giao tiếp API.

**Câu 4.** Một Pod có app và updater dùng `emptyDir`. Sau khi app container restart, file có thể còn không? Sau khi Deployment tạo Pod thay thế thì sao?

**Gợi ý:** `emptyDir` thường sống qua restart container trong cùng Pod; không được bảo đảm qua Pod thay thế hoặc sự cố node.

**Câu 5.** API cần 10 replica, worker queue cần 2 replica. Có nên đặt chúng cùng Pod không?

**Gợi ý:** Thường không. Scale Deployment sẽ nhân cả hai container cùng số Pod; tốt hơn tách workload để autoscale độc lập.

**Câu 6.** Init container chạy database migration có bảo đảm migration chỉ thực hiện một lần cho toàn hệ thống không?

**Gợi ý:** Không. Init chạy theo từng Pod, có thể retry hoặc chạy lại khi Pod được thay thế. Cần quy trình migration riêng có concurrency control.

**Câu 7.** Sidecar thường và native sidecar khác gì với Job?

**Gợi ý:** Sidecar thường là app container và có thể giữ Job chưa complete nếu không thoát. Native sidecar là restartable init container có ngữ nghĩa lifecycle đặc thù.

**Câu 8.** Nếu app container chạy ổn nhưng helper `CrashLoopBackOff`, vì sao Service có thể ngừng gửi traffic đến Pod?

**Gợi ý:** Readiness của Pod phụ thuộc trạng thái container/probe và các điều kiện liên quan. Cần kiểm tra readiness cụ thể và thiết kế xem helper có phải điều kiện phục vụ hay không.

**Câu 9.** Khi scale Deployment multi-container từ 2 lên 6, HPA có chỉ nhân một container không?

**Gợi ý:** Không. HPA thay replica của workload; mỗi Pod mới vẫn có danh sách container theo template.

**Câu 10.** Một nhóm cần quyền Kubernetes API khác nhau và chính sách mạng khác nhau cho API và processor. Có lý do tách Pod không?

**Gợi ý:** Có. Pod chia sẻ ServiceAccount và network namespace; hai Pod giúp áp dụng identity/policy và lifecycle khác nhau.

**Câu 11.** Đọc log của container thứ hai trong Pod bằng lệnh nào?

**Gợi ý:** `kubectl logs POD_NAME -c CONTAINER_NAME -n NAMESPACE`. Với init container cũng có thể chỉ định tên qua `-c`.

**Câu 12.** Nếu không dùng được shell trong image distroless, nên thêm helper production vào Pod chỉ để debug không?

**Gợi ý:** Có thể dùng ephemeral container/`kubectl debug` khi cluster hỗ trợ và có quyền; không cần thay đổi kiến trúc production vì một đợt điều tra.

---

## 14. Kết luận và tài liệu đọc thêm

| Lựa chọn | Nên dùng khi | Rủi ro cần kiểm tra |
| --- | --- | --- |
| **Pod một container** | Một ứng dụng hoặc một tác vụ có vòng đời độc lập | App cần tự xử lý dependency, retries, dữ liệu |
| **Pod nhiều app container** | Các tiến trình hỗ trợ phải chung IP/volume và scale/lifecycle | Coupling khi rollout, resource overhead, readiness, bảo mật |
| **Init container** | Setup phải hoàn thành trước app | Init lặp trên Pod mới, có thể chặn startup |
| **Native sidecar** | Helper cần chạy trước/cùng app và có lifecycle đặc thù | Version hỗ trợ, shutdown, probe, tính nhất quán dữ liệu |
| **Ephemeral container** | Debug tạm một Pod đang chạy | Quyền truy cập, giới hạn runtime, bảo mật |
| **Nhiều Pod/Deployment/Job riêng** | Cần độc lập scale, release, identity, failure domain | Phải quản lý giao tiếp qua mạng/broker/storage |

**Ghi nhớ:** Chọn số container theo **mức gắn kết của chức năng**, không theo số image có sẵn. Pod là đơn vị được schedule và thay thế; container là phần mềm chạy bên trong. Multi-container Pod mạnh khi các thành phần cần chung địa chỉ, dữ liệu cục bộ và vòng đời; nó tạo coupling về resource, release và security. Trên Kubernetes, thiết kế tốt phải mô tả chính xác trạng thái mong muốn, định nghĩa probe có ý nghĩa, kiểm tra resource requests và theo dõi từng container để xử lý lỗi an toàn.

### Tài liệu tham khảo

- [Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — Pod, phạm vi chia sẻ và vòng đời.
- [Sidecar Containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/) — Native sidecar/restartable init container.
- [Init Containers](https://kubernetes.io/docs/concepts/workloads/pods/init-containers/) — Init trước app containers.
- [Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — Debug container tạm thời.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — State, restart policy và conditions.
- [Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — Health checks.
- [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — Requests, limits và scheduling.
- [Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — Chia sẻ dữ liệu giữa container trong Pod.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Replica, rollout và Pod template.
- [Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — Troubleshooting và `kubectl debug`.
