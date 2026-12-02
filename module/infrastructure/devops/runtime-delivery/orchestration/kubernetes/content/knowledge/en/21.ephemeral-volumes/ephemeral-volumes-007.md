# Rủi ro hostPath, dữ liệu cục bộ và tiêu chí lựa chọn kiểu volume

Một Pod có thể cần thư mục để giải nén file, lưu cache, chia sẻ dữ liệu giữa init container và container chính, ghi file tạm hoặc giữ trạng thái của một cơ sở dữ liệu. Tuy nhiên, **“được mount vào Pod” không có nghĩa dữ liệu có cùng vòng đời, độ bền hoặc ranh giới bảo mật**. Dữ liệu trong `emptyDir` thường tồn tại trong vòng đời **một Pod trên node**; `hostPath` lại cho container nhìn thấy **đường dẫn thực của máy node**; PersistentVolume và PVC có mô hình cấp phát, gắn kết và quản lý vòng đời khác nữa.

Một lựa chọn sai có thể gây hai nhóm sự cố nghiêm trọng:

- **Mất dữ liệu hoặc sai lệch trạng thái:** Pod bị thay thế hoặc chạy sang node khác, thư mục cache/trạng thái không còn, hoặc một `hostPath` cùng tên dẫn đến **nội dung khác trên node khác**.
- **Vượt ranh giới tin cậy:** người có quyền tạo Pod chứa `hostPath` có thể khiến process trong container tiếp xúc file, socket và dữ liệu hệ thống của node. Một số đường dẫn đặc biệt có thể tạo khả năng điều khiển runtime/node vượt xa phạm vi một Pod.

Bài học thuộc chương **Volume tạm thời** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, kết nối trực tiếp tới Pod, Deployment, DaemonSet, StatefulSet, scheduling, RBAC, networking, lưu trữ, autoscaling, quan sát và khắc phục sự cố workload Kubernetes theo nguyên tắc **trạng thái mong muốn và vận hành an toàn**.

**Mục tiêu học tập:**

1. Phân biệt `emptyDir`, `emptyDir.medium: Memory`, `hostPath`, `configMap`/`secret`/`projected`, generic ephemeral volume, CSI ephemeral volume và PVC/PV.
2. Nêu được rủi ro bảo mật, tính toàn vẹn, dữ liệu tồn lưu và phụ thuộc node khi sử dụng `hostPath`.
3. Phân biệt **local ephemeral storage** với **local PersistentVolume** và dữ liệu bền vững trên storage độc lập khỏi node.
4. Hiểu tác động của Pod restart, Pod replacement, rescheduling, node failure, eviction và rollout tới từng loại volume.
5. Chọn kiểu volume theo **vòng đời cần giữ dữ liệu, quyền truy cập, mức cách ly, vị trí node, dung lượng/hiệu năng và nhu cầu phục hồi**.
6. Thực hành an toàn với `emptyDir` để quan sát việc chia sẻ file, container restart và tái tạo Pod mà **không cấp quyền `hostPath`**.
7. Đọc các dấu hiệu `DiskPressure`, `Evicted`, lỗi mount, quyền filesystem và tài nguyên `ephemeral-storage` để chẩn đoán đúng nguyên nhân.

## 1. Phân loại volume theo vòng đời, vị trí và ranh giới truy cập

Nên bắt đầu từ câu hỏi **dữ liệu phải tồn tại đến khi nào**, thay vì chọn loại volume theo tên quen thuộc.

| Kiểu lưu trữ | Dữ liệu nằm ở đâu? | Vòng đời thường gặp | Cách dùng phù hợp |
| --- | --- | --- | --- |
| `emptyDir` mặc định | Storage cục bộ của node do kubelet quản lý | **Trong vòng đời Pod**; giữ qua container restart, bị xóa khi Pod bị loại bỏ | Cache, scratch, dữ liệu trao đổi giữa container cùng Pod |
| `emptyDir.medium: Memory` | `tmpfs` sử dụng bộ nhớ | Theo **vòng đời Pod**, dùng ngân sách memory | File tạm nhỏ, cần truy cập nhanh, không yêu cầu durability |
| `hostPath` | **Đường dẫn filesystem/socket/thiết bị của node** | Gắn với **node/path**, không do vòng đời Pod tự xóa | Tác vụ nền tảng đặc biệt, đã review bảo mật |
| `configMap`, `secret`, `downwardAPI`, `projected` | Dữ liệu khai báo được kubelet trình bày thành file | Theo Pod mount; nguồn dữ liệu có vòng đời riêng | Cấu hình, credential, metadata; **không phải scratch ghi tùy ý** |
| Generic ephemeral volume | PVC được tạo theo Pod từ `volumeClaimTemplate` | PVC/volume có vòng đời gắn với Pod | Scratch cần StorageClass/CSI, tính năng/đặc tính storage động |
| CSI ephemeral inline volume | Driver CSI được hỗ trợ trình bày volume trực tiếp cho Pod | Theo Pod, tùy driver | Dữ liệu/volume tạm do CSI driver chuyên biệt quản lý |
| PVC tới PV thông thường | Volume do storage system cấp phát/quản lý | **Có thể vượt vòng đời Pod**, tùy PVC/PV/reclaim | Dữ liệu ứng dụng cần giữ qua Pod replacement |
| `local` PersistentVolume | Đĩa/thư mục của **một node**, nhưng qua PV/PVC | Vòng đời PV/PVC; **không tự di chuyển khi node hỏng** | Storage node-local có quản lý node affinity/scheduling |

**Điểm mấu chốt:** “ephemeral” là tính chất **vòng đời**, còn “local” mô tả **vị trí**. Hai khái niệm không đồng nghĩa. Một `emptyDir` trên đĩa node là **vừa tạm thời vừa local**; một `local` PV có thể **duy trì qua Pod replacement nhưng vẫn phụ thuộc một node**.

### 1.1. Container filesystem cũng có dữ liệu tạm

Ngay cả khi không khai báo volume, container có thể ghi vào **writable layer** của filesystem (nếu không bị khóa bởi `readOnlyRootFilesystem`), và kubelet/runtime còn ghi container logs. Những dữ liệu này thường là một phần **local ephemeral storage** của node.

Không nên đặt dữ liệu nghiệp vụ cần khôi phục vào writable layer của container: khi container được tạo lại, lớp ghi cũ không phải nơi lưu trữ bền vững. Với ứng dụng ghi file tạm cần chia sẻ hoặc giữ qua container restart trong cùng Pod, `emptyDir` là lựa chọn rõ ràng hơn.

### 1.2. Vòng đời container và vòng đời Pod là hai việc khác nhau

```mermaid
flowchart TD
    P["Pod được tạo"] --> E["Kubelet tạo emptyDir của Pod"]
    E --> I["Init container ghi file"]
    I --> A["App container đọc/ghi file"]
    A --> R{"Container restart?"}
    R -- "Có, vẫn cùng Pod" --> A
    R -- "Pod bị xóa/thay thế" --> D["emptyDir của Pod cũ được dọn"]
    D --> N["Pod mới: emptyDir mới, có thể trên node khác"]
    H["hostPath: đường dẫn thực của node"] -. "Không tự xóa theo Pod" .-> D
```

**Container restart không đồng nghĩa Pod replacement**. Một container trong Pod có thể bị restart vì lỗi tiến trình hoặc liveness probe, nhưng `emptyDir` vẫn thuộc cùng Pod. Ngược lại, Deployment thường tạo **Pod mới** khi rollout, và mỗi Pod mới nhận một `emptyDir` mới.

## 2. `emptyDir`: lựa chọn mặc định cho scratch trong một Pod

`emptyDir` là volume được kubelet chuẩn bị khi Pod được gán node; nhiều container trong **cùng Pod** có thể mount nó tại các đường dẫn khác nhau.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: scratch-example
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo hello > /scratch/message; sleep 3600"]
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 256Mi
```

Manifest này **chỉ minh họa cấu trúc**. Để chạy an toàn, còn cần requests/limits, security context, Pod Security policy, namespace và các guardrails của cluster.

### 2.1. `emptyDir` tồn tại qua những sự kiện nào?

| Sự kiện | Dữ liệu `emptyDir` |
| --- | --- |
| App container bị crash và được kubelet restart trong **cùng Pod** | **Thường còn** |
| Init container tạo file, app container đọc sau đó trong cùng Pod | **Có**, nếu cùng mount volume |
| Hai container trong cùng Pod cùng mount volume | **Có thể chia sẻ file**, phụ thuộc permission và tính nhất quán ứng dụng |
| Deployment thay Pod do rollout | **Không chuyển** sang Pod mới |
| Pod bị xóa và sau đó tạo lại cùng tên | Volume của Pod cũ bị dọn; Pod mới có `emptyDir` mới |
| Node chết hoặc Pod phải chạy ở node khác | Không có cơ chế tự sao chép `emptyDir` sang node mới |
| Node bị `DiskPressure` và Pod bị eviction | Volume bị mất khi Pod bị loại khỏi node |
| StatefulSet tạo lại thành viên cùng ordinal | `emptyDir` của Pod cũ **không trở thành dữ liệu bền vững** của ordinal |

Không gọi `emptyDir` là “persistent storage” chỉ vì dữ liệu vẫn còn sau container restart. **Giới hạn của nó là Pod**, không phải tên Deployment, replica hay Service.

### 2.2. Các trường hợp nên dùng

- Giải nén/cắt ghép file tạm trong một Job.
- Chia sẻ artifact từ init container sang application container.
- Cache ứng dụng **có thể tái tạo** từ nguồn khác.
- File tạm phục vụ xử lý request hoặc batch, không có cam kết phục hồi sau Pod loss.
- Thư mục ghi cho ứng dụng có `readOnlyRootFilesystem: true`, nếu volume thực sự chỉ chứa dữ liệu không cần giữ.

### 2.3. Các trường hợp không nên dùng

- Dữ liệu chính của database cần phục hồi sau node failure.
- Hàng đợi công việc chưa được xác nhận xử lý, nếu mất file là mất công việc.
- Dữ liệu upload của người dùng chưa được đồng bộ về object storage/PVC bền vững.
- Một cache có chi phí warm-up rất lớn, không chấp nhận thời gian khôi phục.
- Dữ liệu cần chia sẻ **giữa nhiều Pod khác nhau**; `emptyDir` chỉ chia sẻ trong cùng một Pod.

Nếu workload có nhiều replica, **mỗi replica có một `emptyDir` độc lập**. Việc scale từ 2 lên 4 Pod không biến nó thành shared filesystem.

## 3. `emptyDir.medium: Memory`: nhanh nhưng tiêu tốn ngân sách RAM

Khai báo:

```yaml
volumes:
  - name: fast-scratch
    emptyDir:
      medium: Memory
      sizeLimit: 32Mi
```

Trong trường hợp này kubelet dùng **tmpfs** thay cho vùng scratch trên đĩa node thông thường.

### 3.1. Ưu điểm

- Truy cập file tạm nhanh hơn trong một số workload, tránh I/O tới đĩa.
- Không sử dụng cùng cơ chế tính local disk ephemeral storage như `emptyDir` trên filesystem node.
- Vẫn dùng được để chia sẻ file giữa init container và app container trong cùng Pod.

### 3.2. Đánh đổi

- Các trang tmpfs **được tính vào memory usage/limit tương ứng**, nên tạo file lớn có thể dẫn đến **OOMKilled** hoặc memory pressure.
- `sizeLimit` giúp giới hạn kích thước volume, nhưng **không bổ sung RAM vật lý** cho Pod.
- Không có độ bền khi Pod bị xóa/node mất điện; tmpfs càng không phải phương tiện lưu trữ bền vững.
- Ứng dụng có thể cạnh tranh bộ nhớ giữa heap/runtime, cache và tmpfs; nếu JVM dùng gần hết memory limit, thêm tmpfs có thể làm OOM xuất hiện bất ngờ.

Ví dụ:

```yaml
resources:
  requests:
    memory: 64Mi
  limits:
    memory: 128Mi
volumes:
  - name: fast-scratch
    emptyDir:
      medium: Memory
      sizeLimit: 64Mi
```

Đây là **hai mảnh spec ở cấp khác nhau**, không phải YAML có thể apply nguyên trạng. Giới hạn volume 64Mi **không phải** 64Mi RAM “bổ sung”: nếu process đã dùng 100Mi, việc ghi thêm dữ liệu vào tmpfs có thể vượt memory limit của container/Pod theo cách tài nguyên được tính.

### 3.3. Chọn giữa disk-backed và memory-backed

| Nhu cầu | `emptyDir` trên node disk | `emptyDir.medium: Memory` |
| --- | --- | --- |
| File tạm lớn | Thường phù hợp hơn nếu node disk/ephemeral budget đủ | Có nguy cơ ăn nhiều RAM/OOM |
| Latency truy cập | Phụ thuộc storage của node | Có thể nhanh hơn cho small hot files |
| Theo dõi tài nguyên | Local ephemeral-storage/disk usage | Memory usage/pressure |
| Dữ liệu có giữ qua container restart? | Có, trong cùng Pod | Có, trong cùng Pod |
| Dữ liệu có giữ qua Pod replacement? | Không | Không |
| Rủi ro chính | DiskPressure, eviction, I/O contention | MemoryPressure, OOM, cạnh tranh RAM |

**Không tối ưu chỉ bằng tên `Memory`**. Hãy đo peak, latency và SLO ở tải thực để chọn.

## 4. `hostPath` là gì và vì sao nó nguy hiểm?

`hostPath` mount một **file, thư mục, socket hoặc loại đường dẫn khác từ filesystem của node** vào container.

```yaml
# Ví dụ minh họa rủi ro; KHÔNG áp dụng trong cluster dùng chung.
volumes:
  - name: node-data
    hostPath:
      path: /var/lib/application-cache
      type: DirectoryOrCreate
containers:
  - name: app
    image: busybox:1.36
    volumeMounts:
      - name: node-data
        mountPath: /cache
```

Ví dụ trên chỉ là **mảnh Pod spec** và không nên biến thành lab. Dòng `path` luôn được hiểu **trên node mà Pod chạy**, không phải trên máy laptop chạy `kubectl` hay trong filesystem của image.

### 4.1. Rủi ro 1 — Phơi lộ dữ liệu và đặc quyền của node

Nếu người dùng được tạo Pod chứa `hostPath` tùy ý, họ có thể khiến container truy cập những đường dẫn node chứa:

- Cấu hình runtime, dữ liệu hệ thống hoặc file log của node.
- Dữ liệu của workload khác hiện diện trên node.
- Socket quản lý container runtime hoặc các dịch vụ cục bộ có đặc quyền.
- Credential, key hoặc metadata nhạy cảm mà node giữ.

**Mount socket quản lý runtime là rủi ro đặc biệt cao:** quyền nói chuyện với daemon qua Unix socket có thể cho phép thao tác với runtime/node theo quyền của daemon. Không xem mount read-only của một socket là lá chắn bảo mật đủ: socket có semantics giao tiếp riêng, và nếu process được kết nối với daemon thì mức quyền thực tế phụ thuộc daemon/API và kiểm soát socket.

Đây là lý do **quyền tạo Pod tùy ý có `hostPath` không nên được cấp cho tenant không tin cậy**. HostPath có thể phá vỡ giả định “container chỉ thấy filesystem của chính nó”.

### 4.2. Rủi ro 2 — Ghi sửa file host và ảnh hưởng nhiều workload

Một mount `hostPath` có quyền ghi có thể cho process:

- Ghi đè hoặc xóa dữ liệu host mà quyền hệ điều hành cho phép.
- Làm hỏng cấu hình/log/công cụ quản trị.
- Gây lỗi cho các Pod khác dùng cùng file/path.
- Làm đầy partition của node hoặc gây I/O contention.

`readOnlyRootFilesystem: true` chỉ khóa **root filesystem của container**, không tự biến mọi mounted volume thành read-only. Tương tự, `volumeMounts[].readOnly: true` giảm đường ghi từ container nhưng **không xóa rủi ro đọc dữ liệu host nhạy cảm** và không thay một thiết kế cách ly đúng.

### 4.3. Rủi ro 3 — Node affinity ngầm và dữ liệu không nhất quán

```text
Node A: /var/lib/application-cache = dữ liệu phiên bản A
Node B: /var/lib/application-cache = thư mục trống hoặc dữ liệu phiên bản B

Pod chạy trên Node A → nhìn thấy A
Pod được tạo lại trên Node B → nhìn thấy B, hoặc lỗi mount
```

Cùng một YAML `hostPath.path` **không đồng nghĩa cùng một dữ liệu trên mọi node**. Scheduler mặc định không hiểu **nội dung, dung lượng cần thiết và tính sẵn có của đường dẫn hostPath** như một claim storage có node affinity.

Với `type: DirectoryOrCreate`, kubelet có thể tạo thư mục còn thiếu trên node mới, khiến ứng dụng **chạy với dữ liệu trống** thay vì báo lỗi “không tìm thấy dữ liệu cũ”. Điều này đặc biệt nguy hiểm nếu thư mục chứa database hoặc queue chưa xử lý.

### 4.4. Rủi ro 4 — Dữ liệu còn lại sau khi Pod bị xóa

**hostPath không tự xóa nội dung đường dẫn host theo vòng đời Pod.** Khi Pod A kết thúc, một Pod B về sau có thể nhìn thấy dữ liệu cũ nếu được mount cùng path và có quyền filesystem thích hợp.

Những hậu quả có thể gồm:

- Cache cũ gây sai dữ liệu.
- File tạm chứa dữ liệu nhạy cảm lưu lại không kiểm soát.
- File owner/group của ứng dụng cũ không khớp process mới.
- Nhiều release dùng chung thư mục và ghi đè lên nhau.

**“Còn dữ liệu sau khi xóa Pod” không đồng nghĩa “durable”**: dữ liệu hostPath vẫn có thể biến mất khi node bị thay/format, đĩa hỏng hoặc hệ thống quản lý node dọn đường dẫn.

### 4.5. Rủi ro 5 — Vượt phạm vi đo lường ephemeral-storage

Kubelet có các cơ chế đo local ephemeral storage cho container log, writable layer và `emptyDir` trên node disk. **Việc sử dụng storage qua `hostPath` không được quản lý/đếm như ephemeral storage của Pod theo cùng cơ chế**, nên requests/limits `ephemeral-storage` không tạo ra trần đáng tin cậy cho lượng dữ liệu ghi vào một hostPath.

Một process ghi lớn qua hostPath có thể làm đầy node partition mà **không bị chặn đúng như bạn kỳ vọng từ limit ephemeral-storage của container**. Cần quản trị filesystem/quotas ở cấp host và quan sát node nếu một platform component bắt buộc dùng hostPath.

## 5. `hostPath.type` không phải cơ chế phân quyền

Kubernetes có các giá trị `hostPath.type` thường gặp:

| `type` | Ý nghĩa kiểm tra/tạo đường dẫn | Rủi ro cần lưu ý |
| --- | --- | --- |
| Bỏ trống | Không kiểm tra loại đường dẫn theo cơ chế type này | Không tự tạo ranh giới bảo mật |
| `DirectoryOrCreate` | Nếu chưa có thì tạo thư mục trên node | Có thể âm thầm tạo thư mục trống trên node khác |
| `Directory` | Yêu cầu đường dẫn là thư mục đã tồn tại | Vẫn có thể đọc/ghi nội dung host |
| `FileOrCreate` | Nếu chưa có thì tạo file trên node | Không tự tạo thư mục cha còn thiếu; rủi ro file owner/quyền |
| `File` | Yêu cầu file đã tồn tại | Không kiểm tra nội dung có an toàn hay không |
| `Socket` | Yêu cầu Unix socket | Socket đặc quyền là bề mặt tấn công nghiêm trọng |
| `CharDevice` | Yêu cầu character device | Thiết bị host nhạy cảm |
| `BlockDevice` | Yêu cầu block device | Có thể ảnh hưởng trực tiếp dữ liệu/thiết bị |

Với `DirectoryOrCreate` và `FileOrCreate`, đường dẫn mới thường được kubelet tạo bằng quyền/owner phù hợp với tiến trình kubelet, thường là **root** và mode mặc định tương ứng; ứng dụng **non-root có thể không ghi được**. `FileOrCreate` **không tự tạo tất cả thư mục cha**.

**Một kiểm tra `type: Directory` chỉ xác nhận đó là thư mục**, không nói thư mục thuộc ứng dụng, chứa dữ liệu được phép truy cập, có quota hay có mã hóa. Tên `type` không thay thế Pod Security, RBAC hoặc admission.

### 5.1. Vì sao `readOnly: true` vẫn chưa đủ?

```yaml
# Chỉ là mảnh mount minh họa; không phải cách cho phép hostPath tự do.
volumeMounts:
  - name: host-logs
    mountPath: /host-logs
    readOnly: true
```

Read-only làm giảm khả năng ghi qua mount này, nhưng:

1. File/metadata nhạy cảm vẫn có thể bị **đọc**.
2. Không ngăn người có quyền tạo Pod tùy ý **tạo manifest khác** với mount rộng hơn nếu admission không chặn.
3. Không giải quyết data-locality, phiên bản dữ liệu trên node hay node failure.
4. Không thay kiểm soát đối với socket, thiết bị đặc biệt và cấu hình runtime.
5. Không bảo vệ khỏi các lỗ hổng khác khi Pod được cấp `privileged` hoặc quyền host không cần thiết.

**Khuyến nghị mặc định:** nếu bài toán chỉ là scratch, cache, config hoặc PVC, **không dùng hostPath**.

## 6. Pod Security, RBAC và admission cho hostPath

Kubernetes Pod Security Standards phân loại nhiều hành vi nhạy cảm. Trong chính sách **Baseline** và **Restricted**, **hostPath volume bị cấm**. Do đó một namespace dùng Pod Security Admission với mức enforce phù hợp có thể từ chối Pod khai báo hostPath ngay từ khi tạo.

### 6.1. Ai có thể làm gì?

| Cơ chế | Kiểm soát gì? | Có đủ nếu dùng một mình? |
| --- | --- | --- |
| RBAC `create pods` / sửa Deployment Pod template | Ai được tạo/sửa workload | **Chưa đủ** nếu Pod spec cho phép hostPath tùy ý |
| Pod Security Admission Baseline/Restricted | Chặn các thuộc tính Pod nguy hiểm, gồm hostPath | Không thay chính sách dữ liệu/PVC, host firewall hoặc quyền Secret |
| Validating admission policy/webhook | Giới hạn loại volume, path, namespace, image, security context theo quy định | Cần triển khai, test và quản lý ngoại lệ |
| CNI NetworkPolicy | Kiểm soát traffic mạng Pod theo implementation | Không chặn process đọc file đã mount từ host |
| `securityContext` non-root/seccomp/capabilities | Giảm đặc quyền runtime | Không làm hostPath trở thành một nguồn dữ liệu tin cậy |
| RBAC storage/PV/PVC | Ai được tạo/cấp phát tài nguyên storage | Không thay kiểm soát mount hostPath trong Pod |

**Điểm đặc biệt quan trọng:** người dùng có quyền tạo Deployment/Job/DaemonSet tùy ý cũng có thể **tạo Pod gián tiếp** với Pod template dùng hostPath, nếu không có admission áp dụng khi Pod được tạo. Đừng chỉ kiểm tra verb `create pods` rồi bỏ qua các controller sinh Pod.

### 6.2. Ví dụ namespace thử nghiệm dùng Restricted

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: ephemeral-volumes-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

Đây là **manifest minh họa chính sách**. Không áp dụng để thay nhãn một namespace đang chứa workload người khác. Trong môi trường lab mới, Restricted giúp ngăn nhiều cấu hình nguy hiểm, gồm hostPath; manifest app phải đáp ứng các yêu cầu security context tương ứng.

### 6.3. Khi nền tảng bắt buộc dùng hostPath

Một số thành phần hạ tầng như log collector, node agent, network/storage component hoặc driver cần đọc một phần thông tin node. Khi đó:

1. Để **đơn vị nền tảng** sở hữu DaemonSet/Pod, không mở quyền tùy ý cho nhóm ứng dụng.
2. Chỉ mount **đường dẫn tối thiểu** thực sự cần dùng; hạn chế mount toàn bộ root filesystem.
3. Dùng read-only khi có thể, không mount socket runtime nếu không có lý do đã được đánh giá riêng.
4. Giới hạn ServiceAccount/RBAC, Linux capabilities, privilege escalation, host namespace và network egress.
5. Quản lý ngoại lệ bằng admission/namespace chuyên dụng, review, audit và thời hạn sử dụng.
6. Theo dõi node disk usage/permission và rủi ro với dữ liệu của workload khác.
7. Kiểm tra Pod trên **nhiều loại node/node pool**, vì đường dẫn host không phải lúc nào cũng đồng nhất.

Đừng tắt toàn bộ Pod Security Admission cho cluster chỉ để một agent hoạt động; hãy thiết kế ngoại lệ hẹp theo chính sách nền tảng.

## 7. Local ephemeral storage và tài nguyên `ephemeral-storage`

Kubernetes dùng các khai báo `requests.ephemeral-storage` và `limits.ephemeral-storage` để quản lý **một phần dung lượng local ephemeral storage** của Pod/container.

```yaml
resources:
  requests:
    cpu: 20m
    memory: 32Mi
    ephemeral-storage: 32Mi
  limits:
    cpu: 200m
    memory: 128Mi
    ephemeral-storage: 256Mi
```

Đây là **mảnh cấu hình container**, không phải manifest hoàn chỉnh. Nó giúp scheduler và kubelet đánh giá dung lượng storage tạm của container/Pod theo cơ chế hỗ trợ.

### 7.1. Những nguồn nào thường được tính?

Trong cấu hình node/runtime tiêu chuẩn có hỗ trợ đo:

- **Writable container layer**: phần file system container thay đổi sau khi khởi chạy.
- **Container logs**: log lưu tại node theo cơ chế kubelet/runtime.
- **Disk-backed `emptyDir`**: dữ liệu trong volume tạm trên filesystem node.

Phạm vi và độ chính xác của việc đo phụ thuộc **filesystem layout**, kubelet accounting mode, runtime, có dùng project quotas hay không và phiên bản cluster. Không lấy một metric duy nhất làm cam kết đo được mọi byte của mọi mount.

### 7.2. Khác biệt request và limit

| Thuộc tính | Tác dụng chính | Không đảm bảo |
| --- | --- | --- |
| `requests.ephemeral-storage` | Scheduler dùng để xét ngân sách storage cục bộ được công bố của node | Không dự trữ một phân vùng disk vật lý riêng cho Pod |
| `limits.ephemeral-storage` | Kubelet có thể đánh giá mức dùng và **evict Pod** nếu vượt ngưỡng theo điều kiện hỗ trợ | Không phải hard quota cho mọi đường ghi, nhất là hostPath |
| `emptyDir.sizeLimit` | Giới hạn kích thước của volume emptyDir theo cơ chế thực thi | Không bảo đảm dữ liệu bền vững, không thay requests/limits |
| Node allocatable ephemeral storage | Ngân sách scheduler công bố | Không phản ánh toàn bộ I/O throughput hoặc bảo đảm không bao giờ DiskPressure |

Các limit local ephemeral storage **không tương đương hard disk quota tức thời** trong mọi cấu hình; kubelet có thể theo dõi theo chu kỳ và eviction xảy ra sau khi mức dùng đã vượt. Cần kiểm tra khả năng enforcement của hạ tầng.

### 7.3. DiskPressure và eviction

Nếu node thiếu dung lượng trên những filesystem kubelet theo dõi, Node condition `DiskPressure` có thể trở thành True. Kubelet có thể reclaim image/container và evict Pod theo quy tắc để bảo vệ node.

Các dấu hiệu:

```bash
kubectl get nodes -o wide
kubectl describe node
kubectl -n ephemeral-volumes-lab get pods -o wide
kubectl -n ephemeral-volumes-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Hãy kiểm tra Events/Pod reason `Evicted` và thông điệp local ephemeral storage, thay vì chỉ nhìn CPU/memory từ `kubectl top`. **`kubectl top pod` không phải nguồn đo trực tiếp đầy đủ cho ephemeral-storage**.

### 7.4. Dung lượng không phải hiệu năng I/O

Một Pod có request 1Gi ephemeral storage nhưng chạy trên node với disk IOPS thấp vẫn có thể chậm khi ghi log hoặc file tạm. Nếu ứng dụng cần throughput/latency ổn định, hãy đo IOPS, queue depth và các tác vụ đọc/ghi thật; có thể cần StorageClass/CSI volume phù hợp thay vì tăng `ephemeral-storage`.

## 8. Local PersistentVolume: có PV nhưng vẫn phụ thuộc node

Khi dữ liệu cần giữ qua Pod replacement nhưng yêu cầu dùng đĩa địa phương của một node, Kubernetes có `local` PersistentVolume. Nó khác hostPath ở chỗ:

- Có **PV/PVC** để khai báo tài nguyên và binding.
- Có **nodeAffinity** để scheduler biết volume gắn với node nào.
- Có StorageClass, reclaim policy và vòng đời PV/PVC rõ ràng hơn.
- Có thể phối hợp với `WaitForFirstConsumer` để chọn vị trí node khi scheduling.

Tuy nhiên **local PV không tự sao chép dữ liệu sang node khác** và không giải quyết node mất vĩnh viễn. Cần backup/replication ở tầng ứng dụng hoặc hạ tầng.

### 8.1. Ví dụ cấu trúc local PV cho người vận hành nền tảng

```yaml
# Ví dụ kiến trúc, KHÔNG apply nguyên trạng.
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: local-manual
provisioner: kubernetes.io/no-provisioner
volumeBindingMode: WaitForFirstConsumer
---
apiVersion: v1
kind: PersistentVolume
metadata:
  name: local-pv-example
spec:
  capacity:
    storage: 20Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: local-manual
  local:
    path: /mnt/disks/example-data
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/hostname
              operator: In
              values:
                - node-a
```

Trong ví dụ:

- `node-a` là tên node **giả định**; local PV chỉ có thể gắn đúng node tương ứng.
- `/mnt/disks/example-data` phải được **quản trị viên node chuẩn bị**, không được PV tự tạo và sao chép dữ liệu.
- `WaitForFirstConsumer` giúp binding tính đến nhu cầu Pod khi scheduler xét PV/node.
- `Retain` giữ lại dữ liệu sau khi claim bị xóa và đòi quy trình thu hồi/dọn dữ liệu của quản trị viên; nó **không đồng nghĩa có backup**.

### 8.2. Khi nào local PV hợp lý?

- Workload có replication ở tầng ứng dụng và chấp nhận thay thành viên khi node hỏng.
- Hiệu năng local disk quan trọng và tổ chức quản lý node pool/đĩa chủ động.
- Scheduler phải biết dữ liệu gắn node nào, khác với hostPath tùy tiện.

Nếu một database **chỉ có một bản dữ liệu** và không chấp nhận mất node, dùng local PV mà không có kế hoạch backup/replication vẫn có **rủi ro mất dữ liệu cao**. Với yêu cầu tính sẵn sàng/migration giữa node, thường cần volume được hệ thống lưu trữ hỗ trợ attach lại hoặc object storage/replication phù hợp.

## 9. Generic ephemeral volume và CSI ephemeral volume

Các dạng ephemeral volume khác `emptyDir` hữu ích khi cần **đặc tính storage do CSI/StorageClass cung cấp** trong vòng đời Pod.

### 9.1. Generic ephemeral volume tạo PVC gắn với Pod

```yaml
# Chỉ là mảnh Pod.spec; cần StorageClass 'fast-scratch' có thật mới dùng được.
volumes:
  - name: scratch
    ephemeral:
      volumeClaimTemplate:
        spec:
          accessModes:
            - ReadWriteOnce
          storageClassName: fast-scratch
          resources:
            requests:
              storage: 1Gi
```

Hành vi chính:

1. Kubernetes tạo PVC cho Pod từ `volumeClaimTemplate`, thường đặt tên gắn với **Pod name và volume name**.
2. PVC có vòng đời **thuộc Pod**, được dùng để cấp phát volume thông qua StorageClass.
3. Container có thể mount volume từ PVC được tạo.
4. Khi Pod bị xóa, PVC thuộc Pod được dọn theo cơ chế garbage collection; volume vật lý được xử lý tiếp theo bởi **reclaim policy/provisioner**.

**Đừng nhầm chữ PVC với cam kết dữ liệu sẽ sống lâu hơn Pod.** Trong trường hợp này PVC được tạo **để phục vụ một Pod** và thường bị xóa theo vòng đời Pod, nên không dùng làm nơi duy nhất lưu dữ liệu nghiệp vụ cần phục hồi sau Pod loss.

### 9.2. Request `storage` khác request `ephemeral-storage`

```text
volumeClaimTemplate.resources.requests.storage: 1Gi
    → yêu cầu dung lượng volume từ StorageClass/CSI

container.resources.requests.ephemeral-storage: 64Mi
    → yêu cầu local ephemeral storage mà scheduler/kubelet quản lý
```

Hai khai báo này **không thể thay cho nhau**. Việc CSI volume yêu cầu 1Gi không tự làm tăng ngân sách local ephemeral storage của writable layer/logs, và ngược lại.

### 9.3. CSI ephemeral inline volume

Một số CSI driver hỗ trợ khai báo **inline CSI volume** trong Pod:

```yaml
# Dạng cấu trúc, driver chỉ là tên minh họa.
volumes:
  - name: plugin-data
    csi:
      driver: example.csi.driver
      volumeAttributes:
        purpose: scratch
```

Khả năng mount, vòng đời, quota, encryption, topology và tham số hỗ trợ **phụ thuộc driver cụ thể**. Không phải mọi CSI driver hỗ trợ inline ephemeral volume; **không apply mẫu này** nếu chưa có driver/capability đúng và chính sách cấp quyền được duyệt.

### 9.4. Khi nào nên dùng?

Nếu `emptyDir` không đáp ứng yêu cầu về backend storage, dung lượng, QoS, encryption hoặc topology, nhưng dữ liệu vẫn chỉ cần trong vòng đời Pod, hãy đánh giá generic ephemeral/CSI ephemeral. Nếu cần **giữ dữ liệu khi Pod bị thay thế**, dùng **PVC được quản lý độc lập với Pod** và cân nhắc StatefulSet/PVC retention, backup, snapshot theo storage provider.

## 10. ConfigMap, Secret, projected volume: không phải chỗ ghi scratch

Một số volume “xuất hiện cùng Pod” nhưng thực chất dùng để **trình bày dữ liệu khai báo từ Kubernetes API**, không phải cấp đĩa ghi.

| Nguồn volume | Nội dung | Cách dùng đúng |
| --- | --- | --- |
| `configMap` | File cấu hình không bí mật | Mount đọc cấu hình, feature flags, mẫu template |
| `secret` | Credential, key, token, TLS material | Mount theo quyền tối thiểu, tránh log và bản sao không cần thiết |
| `downwardAPI` | Thông tin Pod/container được hỗ trợ | Lấy metadata như namespace, labels, resource info |
| `projected` | Kết hợp một số nguồn như ConfigMap, Secret, Downward API, token ServiceAccount | Trình bày dữ liệu cấu hình/danh tính trong cây file |

Ví dụ:

```yaml
volumes:
  - name: config-files
    configMap:
      name: app-settings
  - name: credentials
    secret:
      secretName: app-credentials
```

Đây là **mảnh Pod spec**, yêu cầu nguồn `app-settings` và `app-credentials` đã tồn tại **trong cùng namespace Pod**, được quyền sử dụng theo cơ chế Kubernetes. Đừng tạo hoặc đọc Secret thật để thực hành bài volume.

### 10.1. Khả năng cập nhật và giới hạn

- ConfigMap/Secret được mount dạng volume có thể phản ánh một số cập nhật nguồn **sau một độ trễ đồng bộ** theo cơ chế kubelet.
- Nếu mount key qua **`subPath`**, các cập nhật tự động của nguồn ConfigMap/Secret **không được phản ánh như mount volume thông thường**.
- Env vars lấy từ ConfigMap/Secret được chốt khi container bắt đầu, **không tự thay đổi trong process đang chạy**.
- Secret volume không phải nơi phù hợp để ứng dụng ghi file tạm, log hoặc cache.
- Chặn quyền `get secrets` trực tiếp qua RBAC **chưa đủ** nếu một principal có thể tạo Pod tùy ý tham chiếu Secret trong cùng namespace; cần kiểm soát Pod spec và ServiceAccount.

**Không copy credential từ Secret vào hostPath để “giữ qua restart”**. Cách đó vừa mở rộng bề mặt lưu trữ bí mật vừa phá vỡ ý định xoay vòng/thu hồi credential.

## 11. Ma trận ra quyết định chọn kiểu volume

Hãy trả lời các câu hỏi theo **thứ tự**, thay vì chọn giải pháp vì dễ viết YAML.

### 11.1. Quy trình lựa chọn

```mermaid
flowchart TD
    A["Ứng dụng cần file/volume?"] --> B{"Dữ liệu là cấu hình, Secret hoặc metadata?"}
    B -- "Có" --> C["ConfigMap / Secret / projected / downwardAPI"]
    B -- "Không" --> D{"Có thể mất khi Pod bị xóa?"}
    D -- "Có" --> E{"Cần CSI/StorageClass đặc thù?"}
    E -- "Không" --> F{"Dữ liệu nhỏ, cần tmpfs và memory budget đủ?"}
    F -- "Có" --> G["emptyDir medium: Memory"]
    F -- "Không" --> H["emptyDir disk + ephemeral-storage budgeting"]
    E -- "Có" --> I["Generic ephemeral PVC / CSI ephemeral"]
    D -- "Không" --> J{"Có cần dùng qua node mới/failure?"}
    J -- "Có" --> K["PVC/PV trên storage hỗ trợ, backup/replication"]
    J -- "Không, node-local có chủ đích" --> L["local PV/PVC + nodeAffinity + recovery"]
    X["hostPath"] -. "Chỉ ngoại lệ nền tảng được review" .-> L
```

### 11.2. So sánh theo tiêu chí cụ thể

| Tiêu chí | `emptyDir` | Memory `emptyDir` | `hostPath` | Generic ephemeral PVC | PVC/PV bền vững | Local PV |
| --- | --- | --- | --- | --- | --- | --- |
| Giữ dữ liệu sau container restart **cùng Pod** | Có | Có | Có trên node | Có trong vòng đời Pod | Có | Có |
| Giữ dữ liệu khi Pod **bị xóa/thay thế** | **Không** | **Không** | Có thể còn ở node, **không đáng tin cậy** | **Không nên kỳ vọng** | **Có thể**, theo PVC/reclaim | Có thể, nếu node/storage còn |
| Tự động dùng dữ liệu trên node khác | Không | Không | Không | Tùy CSI/StorageClass nhưng PVC theo Pod | Tùy storage provider/access mode | Không |
| Dùng RAM thay node disk | Không | **Có** | Tùy host path | Tùy backend | Tùy backend | Không mặc định |
| Phù hợp để chứa dữ liệu chính của database | Không | Không | **Không khuyến nghị** | Không nếu cần giữ khi Pod mất | **Có thể** với backup/HA đúng | Có thể với replication/recovery |
| Rủi ro phơi lộ host | Thấp hơn nếu Pod được sandbox đúng | Thấp hơn nếu Pod được sandbox đúng | **Cao** | Tùy CSI/driver/ACL | Tùy driver/ACL | Node-local nhưng quản lý qua PV |
| Scheduler biết location/capacity ở mức tài nguyên | Qua request local ephemeral | Memory requests; không có PV | **Không biết dữ liệu hostPath cụ thể** | Theo PVC/StorageClass/scheduler integration | Theo PVC/PV/topology | **Qua nodeAffinity/PV binding** |
| Quy trình cleanup | Theo Pod | Theo Pod | **Tự quản lý ở host** | Pod/PVC/CSI/reclaim | PVC/PV/reclaim policy | PV/PVC và quy trình node |

### 11.3. Năm câu hỏi quyết định trước khi duyệt manifest

1. **Data loss budget:** nếu Pod bị xóa ngay bây giờ, mất những file này có gây mất dữ liệu nghiệp vụ không?
2. **Topology:** nếu scheduler tạo Pod mới ở node khác, dữ liệu có cần đi theo không? Ai thực hiện chuyển dữ liệu?
3. **Trust boundary:** người có quyền tạo workload có thể dùng volume để đọc/ghi dữ liệu của workload hoặc node khác không?
4. **Capacity:** dung lượng và IOPS được đo ở đâu, ai tính requests/limits/quota và ai nhận cảnh báo?
5. **Recovery:** khi volume lỗi hoặc node biến mất, ứng dụng phục hồi từ đâu và mất bao lâu?

Nếu câu trả lời liên quan **dữ liệu không được mất**, `hostPath` và `emptyDir` không được chọn chỉ vì cấu hình ngắn hơn một PVC.

## 12. Tình huống thực tế và cách chọn

### 12.1. API stateless cần giải nén file tạm

**Nhu cầu:** nhận file, giải nén, xử lý, upload kết quả lên object storage rồi xóa file trung gian.

**Lựa chọn:** `emptyDir` disk-backed với sizeLimit, requests/limits ephemeral-storage, cleanup của ứng dụng và monitoring dung lượng node. Nếu file nhỏ và nóng có thể xem xét memory-backed, nhưng cần tính RAM.

**Điều kiện:** dữ liệu nguồn có thể gửi lại/retry; chưa ack request thành công trước khi dữ liệu đã được lưu bền vững ở hệ thống đích.

### 12.2. Init container tạo cấu hình dẫn xuất cho app container

**Nhu cầu:** init container tổng hợp file không nhạy cảm, app container chỉ đọc.

**Lựa chọn:** một `emptyDir` mount writable vào init, read-only vào app nếu workflow cho phép. Dữ liệu tồn tại qua app container restart, nhưng được tái tạo khi Pod mới xuất hiện.

Nếu file có credential, tránh phát tán dữ liệu nhạy cảm qua nhiều đường mount; ưu tiên Secret/projected và nguyên tắc least privilege.

### 12.3. Database một replica có dữ liệu người dùng

**Nhu cầu:** transaction đã xác nhận phải còn khi Pod rolling update, reschedule hoặc node hỏng.

**Lựa chọn:** PVC/PV phù hợp với storage provider, ứng dụng/database có backup và chiến lược recovery. Nếu chọn local PV vì latency, **phải có replication/quorum và thủ tục thay node**; không dùng hostPath vì nghĩ “file còn nằm trên node”.

### 12.4. Agent thu thập log toàn node

**Nhu cầu:** một platform DaemonSet đọc log host hoặc metadata node.

**Lựa chọn:** trước hết dùng **API/telemetry interface ít đặc quyền hơn** nếu có. Khi không thể, xem xét hostPath **read-only, đường dẫn tối thiểu, namespace và ServiceAccount của nền tảng**, admission exception có kiểm soát, audit và review đa nhóm.

**Không** biến ví dụ DaemonSet thành lý do cấp hostPath cho tất cả developer.

### 12.5. Build job cần workspace lớn và tốc độ ổn định

**Nhu cầu:** dùng nhiều file tạm cho một Job, có thể chạy lại khi thất bại.

**Lựa chọn:** `emptyDir` nếu node disk đủ và dữ liệu có thể tạo lại; generic ephemeral PVC/CSI scratch nếu cần storage class đặc thù. Output cần giữ phải được upload ra PVC/object storage trước khi Job hoàn tất.

Đừng để `Job` thành công chỉ vì process thoát 0 trong khi artifact duy nhất còn nằm trên `emptyDir` của Pod sắp bị dọn.

### 12.6. StatefulSet với dữ liệu gắn theo ordinal

**Nhu cầu:** mỗi replica có vùng dữ liệu riêng và tồn tại qua Pod replacement.

**Lựa chọn:** `volumeClaimTemplates` tạo PVC theo ordinal, với policy retention và StorageClass đã đánh giá. `emptyDir` trong StatefulSet **vẫn bị xóa theo Pod**, dù tên Pod/ordinal ổn định. HostPath theo tên Pod không giải quyết được việc node thay thế.

## 13. Lab an toàn: kiểm chứng vòng đời `emptyDir` mà không dùng hostPath

Lab chỉ tạo **namespace riêng và một Pod BusyBox**, không mount filesystem host. Bạn sẽ quan sát:

1. Init container ghi **Pod UID và thời gian tạo file** vào `emptyDir`.
2. App container đọc lại file qua cùng volume.
3. Khi **chỉ app container restart**, dữ liệu trong `emptyDir` vẫn còn.
4. Khi **Pod bị xóa và tạo lại**, Pod có UID mới và nhận `emptyDir` mới.

Không dùng Secret, không phát sinh traffic ra Internet ngoài thao tác pull image và không tạo tải dung lượng lớn. Không xóa Pod/namespace của người khác.

### 13.1. Điều kiện và xác nhận context

Yêu cầu:

- Cluster thực hành và `kubectl` được cấp quyền.
- Có quyền tạo namespace/Pod, xem Pod/Events/logs và tùy chọn `pods/exec`.
- Node pull được `busybox:1.36`.
- Đủ ít nhất khoảng vài chục MiB CPU/memory/ephemeral storage cho lab.

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace ephemeral-volumes-lab

kubectl auth can-i create pods -n ephemeral-volumes-lab
kubectl auth can-i get pods -n ephemeral-volumes-lab
kubectl auth can-i create pods/exec -n ephemeral-volumes-lab
```

Nếu namespace đã tồn tại hoặc do đội khác sở hữu, chọn namespace khác được cấp quyền và thay tên tương ứng trong lệnh. Không tự thêm quyền cluster-admin để chạy bài.

### 13.2. Lưu manifest `emptydir-lab.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: emptydir-demo
  labels:
    app: ephemeral-volume-lab
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  initContainers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          printf '%s\n' "$POD_UID" > /scratch/pod-uid
          date -u > /scratch/created-at
          echo "Init container wrote demo data."
      env:
        - name: POD_UID
          valueFrom:
            fieldRef:
              fieldPath: metadata.uid
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 8Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 96Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          echo "Read data created by init container:"
          cat /scratch/pod-uid /scratch/created-at
          exec sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 8Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 96Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
```

**Tại sao manifest an toàn cho lab hơn hostPath?**

- `emptyDir` được kubelet quản lý theo Pod; **không mount thư mục node tùy ý**.
- Không gắn ServiceAccount API token.
- Container non-root, seccomp RuntimeDefault, drop ALL capabilities, khóa root filesystem; phù hợp nguyên tắc Pod Security Restricted ở những phiên bản/policy hỗ trợ.
- `fsGroup` giúp các container non-root có quyền ghi phù hợp vào volume theo cơ chế filesystem/volume.
- Mỗi container có requests/limits CPU/memory/ephemeral-storage và volume có `sizeLimit` nhỏ.
- Script chỉ ghi **Pod UID và timestamp không nhạy cảm**.

Manifest dùng `restartPolicy: Always` để app container có thể được khởi động lại trong cùng Pod. `exec sleep 3600` giữ một tiến trình đơn giản làm PID 1 để quan sát vòng đời; quá thời gian này tiến trình thoát và với `Always` có thể restart, nên nên dọn lab sau khi hoàn tất.

### 13.3. Dry-run và tạo Pod

```bash
kubectl -n ephemeral-volumes-lab apply --dry-run=server \
  -f emptydir-lab.yaml

kubectl -n ephemeral-volumes-lab apply -f emptydir-lab.yaml
kubectl -n ephemeral-volumes-lab wait \
  --for=condition=Ready pod/emptydir-demo --timeout=120s

kubectl -n ephemeral-volumes-lab get pod emptydir-demo -o wide
kubectl -n ephemeral-volumes-lab describe pod emptydir-demo
```

Nếu bị `Forbidden`, `FailedMount`, `CreateContainerConfigError` hoặc `Pending`, hãy đọc Event và chính sách lab trước khi sửa. Không nới Pod Security chung của cluster để chạy được ví dụ.

### 13.4. Quan sát dữ liệu do init container ghi

```bash
kubectl -n ephemeral-volumes-lab logs pod/emptydir-demo -c writer
kubectl -n ephemeral-volumes-lab logs pod/emptydir-demo -c app

kubectl -n ephemeral-volumes-lab exec pod/emptydir-demo -c app -- \
  cat /scratch/pod-uid /scratch/created-at

kubectl -n ephemeral-volumes-lab get pod emptydir-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'
```

Kỳ vọng:

```text
<UID-của-Pod-vừa-tạo>
<thời-gian-UTC-do-init-container-ghi>
```

Hai dòng trên là **ký hiệu đầu ra**, không phải dữ liệu từ cluster đã chạy. UID ở file phải khớp `metadata.uid` của Pod hiện tại. Điều này chứng minh **init container và app container trong cùng Pod chia sẻ `emptyDir`**.

### 13.5. Tùy chọn: restart **container**, giữ nguyên Pod

**Chỉ thực hiện trong Pod lab này**, không dùng với workload thật. Trong container BusyBox, tiến trình PID 1 là `sleep`; gửi TERM sẽ khiến container kết thúc và kubelet restart theo `restartPolicy: Always`:

```bash
# Lệnh exec có thể báo mất kết nối vì tiến trình PID 1 vừa kết thúc.
kubectl -n ephemeral-volumes-lab exec pod/emptydir-demo -c app -- \
  sh -c 'kill -TERM 1'

# Đọc lại trạng thái/restart count sau khi container lên lại
kubectl -n ephemeral-volumes-lab get pod emptydir-demo -o wide
kubectl -n ephemeral-volumes-lab get pod emptydir-demo \
  -o jsonpath='{.status.containerStatuses[?(@.name=="app")].restartCount}{"\n"}'

kubectl -n ephemeral-volumes-lab exec pod/emptydir-demo -c app -- \
  cat /scratch/pod-uid /scratch/created-at
```

Kỳ vọng **vẫn là cùng Pod UID** và file còn giữ nguyên nội dung; app restart không xóa `emptyDir`. Nếu lệnh `exec` báo lỗi do container đang restart, xem Pod Events và thử lại sau khi Ready; không áp dụng cách này cho một Pod có lưu lượng thật.

### 13.6. Thay Pod để quan sát volume mới

**Chỉ trên lab namespace do bạn quản lý:**

```bash
kubectl -n ephemeral-volumes-lab delete pod emptydir-demo
kubectl -n ephemeral-volumes-lab apply -f emptydir-lab.yaml
kubectl -n ephemeral-volumes-lab wait \
  --for=condition=Ready pod/emptydir-demo --timeout=120s

kubectl -n ephemeral-volumes-lab get pod emptydir-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n ephemeral-volumes-lab exec pod/emptydir-demo -c app -- \
  cat /scratch/pod-uid /scratch/created-at
```

Kỳ vọng **UID đã đổi** và init container đã tạo file mới trong `emptyDir` mới. Điều này minh họa **dữ liệu không đi theo Pod được tạo lại**, kể cả khi Pod mới cùng tên và có thể được schedule cùng node.

**Lưu ý kỹ thuật:** Kubernetes dọn `emptyDir` của Pod cũ qua vòng đời Pod/node; thử nghiệm này **không phải phép đo xóa an toàn ở mức vật lý/cryptographic erasure**. Không dùng lab để kiểm chứng tiêu chuẩn xóa dữ liệu nhạy cảm.

### 13.7. Xem tài nguyên ephemeral storage của Pod và node

```bash
kubectl -n ephemeral-volumes-lab get pod emptydir-demo \
  -o jsonpath='{.spec.containers[0].resources}{"\n"}'
kubectl -n ephemeral-volumes-lab describe pod emptydir-demo
kubectl -n ephemeral-volumes-lab get events \
  --sort-by=.metadata.creationTimestamp

# Nếu có quyền đọc node:
kubectl get nodes \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.allocatable.ephemeral-storage}{"\n"}{end}'
```

`allocatable.ephemeral-storage` cho biết ngân sách scheduler của node, **không phải dung lượng còn trống tức thời hay đo I/O throughput**. Bài lab chỉ ghi vài byte nên không tạo ra `DiskPressure`; **không cố ghi đến đầy disk để chứng minh eviction**.

### 13.8. Dọn dẹp

```bash
kubectl -n ephemeral-volumes-lab delete -f emptydir-lab.yaml
```

Chỉ xóa namespace nếu **chính bạn đã tạo riêng**, xác nhận không chứa resource của người khác:

```bash
kubectl delete namespace ephemeral-volumes-lab
```

Không xóa đường dẫn trên node, không dùng `hostPath` và không sửa storage driver để dọn lab.

## 14. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Điều tra và hành động phù hợp |
| --- | --- | --- |
| Pod bị từ chối với hostPath | Pod Security Admission Baseline/Restricted, admission policy tổ chức | Đọc lỗi API, đổi sang kiểu volume phù hợp; không tắt policy bừa bãi |
| Pod dùng hostPath chạy ở node A, node B có dữ liệu khác | Path trên node khác nhau, `DirectoryOrCreate` tạo dir trống | Kiểm tra nodeName/path ownership; thay kiến trúc bằng PV/PVC nếu cần durability |
| `Permission denied` khi ghi hostPath | DirectoryOrCreate/FileOrCreate tạo owner root, UID/GID không khớp | Không dùng privileged làm cách chữa mặc định; thiết kế permission/volume đúng |
| `FileOrCreate` báo thiếu parent directory | Tự tạo file nhưng không tự tạo toàn bộ thư mục cha | Nền tảng chuẩn bị đường dẫn; tránh hostPath cho app |
| Dữ liệu `emptyDir` còn sau app crash | Container restart vẫn trong cùng Pod | Bình thường, xác nhận Pod UID |
| Dữ liệu `emptyDir` mất sau rollout | Deployment tạo Pod mới | Thiết kế ứng dụng có thể tái tạo cache hoặc dùng PVC |
| Pod bị `Evicted` với local ephemeral storage | Kubelet phát hiện vượt limit hoặc node DiskPressure | Đọc Pod reason/Events, logs/writable layer/emptyDir, node disk |
| `OOMKilled` khi dùng memory `emptyDir` | Tmpfs pages được tính vào memory, cạnh tranh heap/cache | Đo memory peak, giảm tmpfs, chỉnh memory budget có căn cứ |
| PVC generic ephemeral chưa Bound | StorageClass/CSI không sẵn, provisioning/topology/quota | Đọc PVC/Events, StorageClass, scheduler; không đổi xuống hostPath |
| Local PV khiến Pod Pending | NodeAffinity/PVC binding, node không Ready, tài nguyên thiếu | Đọc PV/PVC/node affinity và `FailedScheduling` |
| Pod chạy nhưng không thấy dữ liệu ConfigMap mới | `subPath` mount hoặc độ trễ cập nhật, app không reload | Kiểm tra cách mount/update và quy trình rollout |
| `hostPath` đầy disk nhưng Pod chưa chạm ephemeral limit | HostPath không được accounting giống emptyDir | Theo dõi filesystem node, host quota/policy; thay storage phù hợp |
| Pod Pending với `Insufficient ephemeral-storage` | Requests của Pod lớn hơn node allocatable còn lại theo scheduler | Xem requests, node allocatable và requests đã gán |
| File trên `emptyDir` không ghi được dù Pod non-root | UID/GID, fsGroup/permission, volumeMount readOnly | Xem securityContext, mount permissions, không bật privileged tùy tiện |
| Pod có Volume Mount error sau đổi image | mountPath, quyền, volume name hoặc app ghi vào read-only root | Kiểm tra Events và Pod spec trước khi nới quyền |
| Node fail làm local PV không truy cập được | Volume gắn với node vật lý, thiếu khả năng attach lại | Phục hồi node hoặc dùng backup/replication theo runbook |

### 14.1. Chẩn đoán theo từng tầng

**Tầng 1 — API/admission:** Pod có được tạo không, Pod Security có chặn loại volume không?

```bash
kubectl -n ephemeral-volumes-lab get pod emptydir-demo -o yaml
kubectl -n ephemeral-volumes-lab describe pod emptydir-demo
```

**Tầng 2 — Scheduling/node:** Pod có nodeName không, node có `DiskPressure` hoặc thiếu ephemeral-storage request?

```bash
kubectl -n ephemeral-volumes-lab get pod emptydir-demo -o wide
kubectl get nodes -o wide
kubectl describe nodes
```

**Tầng 3 — Volume/mount:** Events có `FailedMount` hoặc permission error? Loại volume và mountPath có đúng?

```bash
kubectl -n ephemeral-volumes-lab get pod emptydir-demo \
  -o jsonpath='{.spec.volumes}{"\n"}'
kubectl -n ephemeral-volumes-lab get events \
  --sort-by=.metadata.creationTimestamp
```

**Tầng 4 — Ứng dụng và vòng đời:** Pod UID có đổi không? App container restart count? Dữ liệu có được init viết lại? Có ghi vào writable layer thay vì volume?

```bash
kubectl -n ephemeral-volumes-lab get pod emptydir-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n ephemeral-volumes-lab get pod emptydir-demo \
  -o jsonpath='{.status.containerStatuses[?(@.name=="app")].restartCount}{"\n"}'
kubectl -n ephemeral-volumes-lab logs pod/emptydir-demo -c app
```

### 14.2. Một số nhầm lẫn cần tránh

**Nhầm lẫn A — “Dùng `hostPath` sẽ giúp database giữ được dữ liệu qua Pod restart.”** Dữ liệu có thể còn trên cùng node, nhưng mất node hoặc chuyển node có thể làm dữ liệu không còn. Hơn nữa, hostPath tạo rủi ro bảo mật và không cung cấp cơ chế PV/PVC/scheduling/backup đúng.

**Nhầm lẫn B — “`emptyDir.sizeLimit: 1Gi` tức Pod được bảo đảm 1Gi đĩa riêng.”** SizeLimit không phải bảo đảm physical reserved disk hay IOPS, và Pod còn có thể bị ảnh hưởng bởi DiskPressure/eviction.

**Nhầm lẫn C — “Local PersistentVolume giống hostPath nhưng an toàn tuyệt đối.”** Local PV quản lý binding/node affinity tốt hơn nhưng vẫn phụ thuộc node; người vận hành phải bảo đảm storage, phân quyền và phục hồi.

**Nhầm lẫn D — “Đã bật `readOnlyRootFilesystem` nên mount hostPath có quyền ghi là an toàn.”** Read-only root filesystem **không khóa volumeMount writable** và không thay bảo mật đường dẫn host.

**Nhầm lẫn E — “`emptyDir.medium: Memory` không dùng disk nên không bị giới hạn tài nguyên.”** Tmpfs vẫn dùng RAM và có thể làm container/Pod chạm giới hạn memory.

## 15. Checklist đánh giá volume trước khi phát hành production

1. **Xác định dữ liệu nào được phép mất:** cache/scratch so với source-of-truth, transaction chưa commit và user uploads.
2. **Ghi rõ vòng đời:** container restart, Pod replacement, node maintenance/failure, Deployment rollout, Job hoàn thành và cleanup.
3. **Tách ephemeral khỏi persistent:** `emptyDir` cho scratch; PVC/PV cho dữ liệu cần giữ; không dùng `hostPath` để né StorageClass.
4. **Xem topology:** có cần Pod dùng dữ liệu trên node khác không? Local PV/hostPath bị giới hạn ra sao?
5. **Hạn chế hostPath:** mặc định từ chối cho app/tenant; chỉ cho platform component được review với đường dẫn tối thiểu và namespace thích hợp.
6. **Áp Pod Security Admission:** Baseline/Restricted theo nhóm workload; không mở `privileged`/hostPath trên toàn cluster.
7. **Giới hạn quyền thay đổi Pod template:** RBAC + admission + GitOps review cho Deployment, Job, CronJob, DaemonSet và các controller khác.
8. **Thiết kế permission đúng:** UID/GID, fsGroup, read-only mounts, seccomp, capabilities và readOnlyRootFilesystem; không dùng root để chữa mọi lỗi.
9. **Khai báo tài nguyên phù hợp:** CPU/memory, `ephemeral-storage` requests/limits và `emptyDir.sizeLimit` nếu cần.
10. **Phân biệt memory-backed và disk-backed:** đo RSS/working set, tmpfs, DiskPressure, I/O throughput và latency.
11. **Quản lý capacity node:** allocatable, DaemonSet logs, image GC, storage filesystem và cảnh báo gần đầy.
12. **Kiểm tra CSI/StorageClass:** supports, accessModes, volumeBindingMode, snapshots, reclaim policy, topology, quota.
13. **Không dùng ConfigMap/Secret làm scratch:** tránh ghi dữ liệu ứng dụng vào volume config/credential hoặc copy Secret vào hostPath.
14. **Thực hiện bài test phục hồi:** Pod delete/recreate, node drain trong staging, PVC restore, kiểm tra data integrity.
15. **Đặt quyền cleanup rõ ràng:** ai xóa PVC/PV/host data, chính sách Retain/Delete, bảo vệ dữ liệu còn sót và backup.
16. **Theo dõi sự cố đúng tầng:** FailedMount, Evicted, OOMKilled, DiskPressure, Pending vì storage/node affinity.
17. **Cân nhắc đa replica:** `emptyDir` không shared giữa Pod; cần object storage/RWX/replication khi dùng chung dữ liệu.
18. **Có runbook xử lý node failure:** local PV, hostPath và emptyDir đều có giới hạn khác nhau; không mặc định dữ liệu tự chuyển.

## 16. Câu hỏi tự kiểm tra

1. `emptyDir` tồn tại qua container restart hay Pod replacement? Giải thích theo vòng đời.
2. Vì sao gọi `emptyDir` là persistent volume chỉ vì file còn sau một container crash là sai?
3. `emptyDir.medium: Memory` tiêu thụ ngân sách tài nguyên nào, và rủi ro khi file lớn là gì?
4. `hostPath.path` được tính trên máy chạy `kubectl` hay node chạy Pod?
5. Nếu Pod hostPath chuyển từ node A sang node B, cùng đường dẫn có bảo đảm cùng dữ liệu không?
6. `type: DirectoryOrCreate` có thể che dấu lỗi topology như thế nào?
7. `hostPath` có tự dọn file cũ khi Pod bị xóa không? Vì sao đây vừa là rủi ro data leakage vừa không phải durability?
8. Vì sao mount một socket host có thể nguy hiểm hơn mount một thư mục cache thông thường?
9. `readOnlyRootFilesystem: true` có tự ngăn ghi lên một volume hostPath mounted writable không?
10. Pod Security Standards ở mức Baseline/Restricted cho phép hostPath mặc định không?
11. Tại sao phải kiểm soát quyền tạo/sửa Deployment/DaemonSet Pod template, không chỉ quyền `create pods`?
12. Những loại dữ liệu local ephemeral storage nào thường được kubelet tính vào `ephemeral-storage`?
13. `requests.ephemeral-storage` có bảo đảm một Pod được cấp phân vùng disk riêng với IOPS cố định không?
14. Dữ liệu ghi qua `hostPath` có được `limits.ephemeral-storage` quản lý giống `emptyDir` trên disk không?
15. `local` PersistentVolume khác `hostPath` ở nodeAffinity, PV/PVC và scheduling ra sao?
16. Khi local PV node bị mất vĩnh viễn, Kubernetes có tự đồng bộ dữ liệu sang node mới không?
17. Generic ephemeral volume có tạo PVC không và PVC đó tồn tại lâu hơn Pod theo hợp đồng mặc định không?
18. `volumeClaimTemplate.resources.requests.storage` khác `resources.requests.ephemeral-storage` thế nào?
19. Secret/ConfigMap/projected volume có nên dùng để ứng dụng ghi cache không? Vì sao?
20. Nếu Pod bị `OOMKilled` sau khi đổi `emptyDir` sang memory-backed, cần kiểm tra điều gì?
21. Nếu Job tạo artifact trong `emptyDir` rồi hoàn thành, cần thêm bước gì để bảo toàn artifact?
22. Tại sao Pod `Ready=True` không chứng minh dữ liệu trên volume đã được backup và khôi phục được?

**Gợi ý đáp án:** (1) Giữ qua container restart cùng Pod, không giữ qua Pod replacement. (2) Vòng đời là Pod, không phải resource PVC/PV. (3) RAM/memory; có thể OOM. (4) Trên node chạy Pod. (5) Không. (6) Có thể tạo thư mục trống thay vì báo thiếu dữ liệu. (7) Không; dữ liệu cũ có thể bị Pod khác đọc, vẫn mất nếu node/đĩa hỏng. (8) Socket có thể cho quyền điều khiển daemon đặc quyền. (9) Không. (10) Không, hostPath bị cấm. (11) Các controller này cũng sinh Pod chứa volume. (12) Writable layer, logs và disk-backed emptyDir theo cơ chế accounting. (13) Không, chỉ là ngân sách scheduling. (14) Không. (15) Local PV có binding và nodeAffinity giúp scheduler biết nơi có volume; hostPath không. (16) Không. (17) Có, PVC gắn vòng đời Pod. (18) Một cái là dung lượng PVC/CSI, cái kia là local ephemeral storage request. (19) Không; chúng là nguồn cấu hình/credential. (20) Tmpfs usage, memory limit, heap/native allocations và OOM reason. (21) Upload/copy sang storage bền vững trước khi xóa Pod. (22) Readiness chỉ phản ánh khả năng phục vụ theo probe/conditions, không phải backup.

**Ghi nhớ:** **Chọn volume theo dữ liệu phải sống bao lâu, nằm ở đâu, ai được quyền đọc/ghi và phục hồi thế nào — không chỉ theo độ ngắn của YAML.** Với scratch có thể mất khi Pod bị xóa, ưu tiên **`emptyDir`** và quản lý `ephemeral-storage`/memory. Với dữ liệu cần giữ, dùng **PVC/PV và chiến lược backup/replication**; nếu là **local PV**, phải chấp nhận ràng buộc node. **`hostPath` không phải lựa chọn lưu trữ ứng dụng mặc định**: nó làm lộ filesystem/socket của host, có thể tạo đường leo thang đặc quyền, không đi theo scheduler khi Pod đổi node và không được quản lý dung lượng như volume tạm thông thường. Chỉ dùng nó cho nhiệm vụ nền tảng đã được đánh giá, với quyền tối thiểu và cơ chế bảo vệ nhiều lớp.
