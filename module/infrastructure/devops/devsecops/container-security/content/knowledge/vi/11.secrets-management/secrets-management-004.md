# Cấp bí mật lúc chạy qua tệp và volume

> **Bối cảnh:** Bài học thuộc chương **Quản lý bí mật** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Mô-đun xây dựng tư duy bảo mật container xuyên suốt thiết kế/build image, quét lỗ hổng, SBOM và bảo vệ registry, đến hạn chế đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Bài này đi sâu vào **cách cung cấp bí mật khi container đã khởi chạy bằng tệp được mount vào volume**, thay vì đóng gói bí mật vào image hoặc chuyển trực tiếp qua Dockerfile.

**Thông điệp chính:** Secret được mount thành tệp **không đồng nghĩa tự động an toàn**. Đây là phương thức tách *nội dung nhạy cảm* khỏi image và nhiều biến môi trường, nhưng quá trình tạo, lưu, truyền, cấp quyền, thay mới, thu hồi và đọc tệp phải được thiết kế trên một ranh giới tin cậy phù hợp. Một tiến trình có quyền đọc secret để làm việc thì nếu bị chiếm quyền, nó vẫn có thể đọc hoặc gửi secret ra ngoài.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **bí mật lúc build**, **bí mật lúc chạy**, **biến môi trường chỉ chứa đường dẫn đến secret**, và **tệp secret được mount**.
2. Mô tả vòng đời của secret từ secret manager/Kubernetes API hoặc runtime store đến node, volume, tiến trình ứng dụng và bước thu hồi.
3. Viết và đọc manifest Kubernetes mount `Secret` qua `volumes`/`volumeMounts`, dùng `items`, `defaultMode` và `readOnly` thích hợp.
4. Giải thích các tương tác giữa UID/GID, `runAsNonRoot`, `fsGroup`, file mode, mount ownership, SELinux/AppArmor và ứng dụng không có quyền root.
5. Phân tích **cập nhật eventual consistency**, `subPath`, immutable Secrets, file descriptor, symlink và nhu cầu reload/restart khi rotation.
6. So sánh **Kubernetes Secret volumes**, **CSI Secrets Store**, **Docker Compose secrets**, **Docker Swarm secrets**, **Podman secrets** và bind mount thông thường.
7. Thiết kế quy trình kiểm tra không lộ dữ liệu, chẩn đoán lỗi file permission/cert rotation và ứng phó khi secret đã bị tiết lộ.

## 2. Tình huống thực tế: mật khẩu database bị thay nhưng ứng dụng vẫn dùng giá trị cũ

Đội DevSecOps vận hành `orders-api` trên Kubernetes. API cần mật khẩu đọc database và chứng chỉ mTLS để giao tiếp với dịch vụ `payments`. Trước đây developer dùng:

~~~dockerfile
# ANTI-PATTERN: KHÔNG bake secret thật vào image.
ENV DATABASE_PASSWORD="replace-with-secret"
COPY client-private.key /app/client-private.key
~~~

Nhóm chuyển sang mount các tệp tại:

~~~text
/run/secrets/orders/db-password
/run/secrets/orders/client.crt
/run/secrets/orders/client.key
~~~

Sau khi cập nhật secret, tệp trên Pod có thể đã đổi nhưng ứng dụng vẫn lỗi xác thực: process chỉ đọc password một lần khi startup và tiếp tục giữ giá trị cũ trong memory. Một Pod khác sử dụng `subPath` hoàn toàn không nhận nội dung mới theo cơ chế cập nhật volume tự động. Pod thứ ba chạy UID không đặc quyền, trong khi file có mode `0400` và owner root nên không đọc được.

**Bốn câu hỏi cần giải:**

1. Secret đi qua những hệ thống nào trước khi đến file?
2. Process nào thực sự có quyền đọc file và có thể lộ nó?
3. Khi secret thay đổi, tệp, file descriptor, kết nối và ứng dụng cập nhật theo cơ chế nào?
4. Bằng chứng nào chứng minh rollout đã dùng giá trị mới mà **không phải in secret ra logs**?

## 3. Phân biệt các cách cấp bí mật

| Cách cấp | Ví dụ | Ưu điểm | Rủi ro/giới hạn |
|---|---|---|---|
| Bake vào image | `COPY credential.json`, Dockerfile `ENV TOKEN=...` | Không có lợi ích bảo mật đáng kể | Secret nằm trong config/layer/cache/registry; rotation phải rebuild |
| Build-time secret mount | BuildKit `RUN --mount=type=secret` | Chỉ cấp cho bước build cần xác thực | Không phải cơ chế tự cấp secret cho ứng dụng khi chạy |
| Runtime environment | `DB_PASSWORD` được runtime inject | Dễ tích hợp app legacy | Có thể lộ qua process environment, debug, inspect, crash/log |
| Runtime **file/volume** | `/run/secrets/orders/db-password` | Không cần ghi secret vào image; tách path khỏi nội dung; có file permissions | Process được cấp quyền vẫn có thể đọc; vấn đề owner, mount và rotation |
| Dynamic identity | Workload identity cấp token ngắn hạn | Có thể không cần lưu password dài hạn | Cần IAM, trust, token rotation và client support |
| Ứng dụng gọi secret manager trực tiếp | API lấy secret khi cần | Quản trị trung tâm, audit và TTL | App cần identity/network/client, cache và fallback policy |

Mô hình thường dùng là **runtime secret file** với ứng dụng nhận **đường dẫn** qua biến môi trường **không chứa bí mật**:

~~~text
DB_PASSWORD_FILE=/run/secrets/orders/db-password
~~~

`DB_PASSWORD_FILE` chỉ là **địa chỉ tệp**; biến này có thể lộ vị trí secret nhưng không phải chính nội dung password. Cần phân loại cả đường dẫn nếu nó tiết lộ cấu trúc nội bộ nhạy cảm.

### 3.1. File mount không đồng nhất với persistent volume

- **Secret volume**: runtime/kubelet quản lý nội dung bí mật; thường có cơ chế lifecycle riêng, không dùng để lưu dữ liệu nghiệp vụ.
- **Bind mount**: ánh xạ file/thư mục host vào container; bảo mật tại host phụ thuộc filesystem và owner, không tự trở thành secret store.
- **PersistentVolume**: thường dùng để lưu dữ liệu bền vững; không nên tùy tiện sử dụng nó làm kho raw secrets lâu dài.
- **`emptyDir.medium: Memory`**: volume tạm dùng bộ nhớ cho nhiều loại dữ liệu; **không tự trở thành một Secret object/secret manager** và có thể cho phép ứng dụng ghi trực tiếp.
- **CSI inline volume**: plugin CSI có thể mount nội dung từ secret provider, với quyền và cập nhật phụ thuộc driver/cấu hình.

## 4. Threat model: bí mật đi qua những ranh giới nào?

~~~mermaid
flowchart LR
    S["Nguồn: secret manager / K8s Secret"] --> A["API hoặc CSI provider"]
    A --> K["Kubelet / runtime trên node"]
    K --> V["Mounted secret volume"]
    V --> P["Process ứng dụng đúng UID/GID"]
    P --> N["DB / API downstream"]
    R["RBAC + IAM + audit"] -. "Quyền truy cập" .-> A
    H["Node security + volume permissions"] -. "Giới hạn truy cập" .-> K
    M["Rotation + reload + revoke"] -. "Vòng đời" .-> V
    M -. "Reconnect" .-> P
~~~

Phải đánh giá cả **mối đe dọa bên ngoài lẫn bên trong**:

| Actor/tình huống | Điều có thể xảy ra | Kiểm soát |
|---|---|---|
| Người có quyền `get/list/watch Secrets` rộng | Đọc nhiều secret qua Kubernetes API | RBAC tối thiểu, namespace boundary, audit |
| Người quản lý node hoặc process có đặc quyền lớn | Có thể xem secret được đưa tới node | Host hardening, node isolation, hạn chế privileged Pod |
| Process ứng dụng bị khai thác | Đọc file secret chính ứng dụng có quyền | Giới hạn quyền/egress, rotation, giảm blast radius |
| Sidecar cùng Pod có volume mount | Đọc cùng nội dung theo quyền được cấp | Chỉ mount vào container cần; không chia sẻ cả thư mục |
| Developer commit Secret YAML thật | Dữ liệu nằm trong Git/history và CI | Secret externalization, Git policy, scanner, rotation |
| CI ghi token vào manifest/log | Lộ qua artifact, review hoặc monitor | Không in secret, tách build/runtime, audit log access |
| Kubelet hoặc CSI driver lỗi update | Secret thay nhưng app giữ giá trị cũ | Health/rotation testing, monitoring, restart plan |
| File mode rộng hoặc chủ sở hữu sai | Container không cần cũng đọc, hoặc app không đọc được | UID/GID, mode, mount scope, least privilege |
| Backup/snapshot không kiểm soát | Nội dung secret được lưu lâu hơn TTL | At-rest encryption, retention, access review |

**Điều không được hứa:** Mount dưới `/run/secrets` không ngăn việc process đã bị xâm phạm đọc nội dung. Rootless engine, read-only rootfs, seccomp hay NetworkPolicy có ích nhưng **không xóa quyền đọc cần thiết của ứng dụng**.

## 5. Kubernetes Secret: nguồn dữ liệu và vòng đời trên node

### 5.1. Secret object lưu dữ liệu gì?

Kubernetes có đối tượng API `Secret` chứa key/value bytes, metadata và type. Ví dụ type `Opaque` dành cho dữ liệu tùy ý; `kubernetes.io/tls` thường sử dụng các key `tls.crt` và `tls.key` cho TLS.

Lưu ý:

- Giá trị ở `data` được biểu diễn base64 trong manifest/API JSON — **base64 là encoding, không phải encryption**.
- `stringData` có thể nhận plaintext khi gửi API nhưng **không phù hợp để commit secret thật vào Git**. Đối với server-side apply có những lưu ý compatibility riêng của Kubernetes.
- Kubernetes Secret có giới hạn kích thước; không nên chứa file dữ liệu lớn hoặc certificate bundle phức tạp ngoài nhu cầu.
- Cần cấu hình **encryption at rest** cho secrets trong etcd theo chính sách cluster, kiểm soát khóa, RBAC, audit và backup.
- Người có quyền tạo Pod trong một namespace có thể có những con đường khiến Pod đọc Secret trong namespace đó; **quyền tạo workload** cũng là phần của threat model.

### 5.2. Secret volume khác việc inject environment

Khi một Pod mount Secret thành volume, kubelet lấy nội dung từ Kubernetes API và tạo file cho các key được yêu cầu. Trên **Linux node**, Kubernetes ghi dữ liệu Secret volume bằng cơ chế **`tmpfs`** để tránh ghi phần này xuống durable storage trong quá trình mount trên node. Điều đó không có nghĩa mọi hệ thống chứa dữ liệu trước đó/sau đó đều là RAM: etcd, backups, audit, app log hoặc secret provider vẫn phải được đánh giá.

Secret environment values thường được lấy **khi container khởi tạo** và **không tự thay đổi trong environment của process đang chạy**. Secret volume có cơ chế cập nhật khác, được nói rõ ở mục rotation. Đừng thay file mount bằng env chỉ vì app không biết reload mà không cân nhắc đánh đổi.

### 5.3. Secret chỉ cấp cho container được mount

Trong cùng Pod, `volumeMounts` nằm ở từng container. Nếu chỉ container `app` có:

~~~yaml
volumeMounts:
  - name: orders-db-credentials
    mountPath: /run/secrets/orders
    readOnly: true
~~~

thì sidecar không tự có mount này chỉ vì cùng Pod. Tuy vậy, **Pod là một ranh giới tin cậy chia sẻ một số namespaces/tài nguyên**: privileged sidecar, mount host hoặc quyền node rộng có thể phá nhiều giả định cách ly. Không chạy sidecar không tin cậy trong cùng trust domain với một Pod giữ credential quan trọng.

## 6. Cung cấp Secret từ nguồn an toàn trước khi mount

### 6.1. Nguồn nội dung nên đến từ đâu?

Ưu tiên:

1. Secret manager hoặc hệ cấp identity có API/audit và rotation phù hợp.
2. Một Kubernetes Secret đã được controller có thẩm quyền tạo trong namespace đúng.
3. Một cơ chế provisioning được phê duyệt, có xác thực, quyền tối thiểu và pipeline không in plaintext.

**Không đặt password thật** trong Dockerfile `ARG`/`ENV`, Git Secret YAML, ConfigMap, Pod annotation hay Helm values không được bảo vệ.

### 6.2. CLI tạo Secret từ file (chỉ lab có quyền)

Khi đã có **tệp secret giả** được cấp cho VM lab và không commit:

~~~bash
# Chỉ minh họa: file đầu vào phải tồn tại sẵn và chỉ chứa giá trị giả.
# Lệnh này TẠO đối tượng Kubernetes thật trong namespace demo.
kubectl -n demo create secret generic orders-db-credentials \
  --from-file=db-password=/path/to/lab/db-password.txt
~~~

Không dùng lệnh này trên cluster thật khi không được phép. `/path/to/lab/db-password.txt` là placeholder, không phải đường dẫn hệ thống của người học. Nếu chạy `kubectl create secret ... --dry-run=client -o yaml`, output vẫn có thể chứa **base64 của secret thật**, không nên đăng vào logs/ticket.

### 6.3. Kiểm tra metadata mà không in giá trị

~~~bash
kubectl -n demo get secret orders-db-credentials \
  -o custom-columns=NAME:.metadata.name,TYPE:.type,CREATED:.metadata.creationTimestamp
~~~

Nếu yêu cầu xem key names, sử dụng công cụ được tổ chức cho phép, tránh in `.data` hoặc giải mã base64. `kubectl get secret -o yaml`, `kubectl describe` và các biểu thức JSONPath có thể lộ metadata hoặc nội dung theo cách khác nhau; **không sao chép output nguyên văn vào hệ không được phân quyền**.

### 6.4. Secret thiếu hoặc sai key

Kubernetes yêu cầu Secret phải tồn tại nếu `optional` không bật. Khi một key trong `items` được chỉ định mà Secret không chứa key đó, volume có thể không setup và Pod không chạy như mong đợi. Việc fail startup **an toàn hơn** âm thầm dùng một fallback password tĩnh, nhưng cần monitoring và runbook để tránh kéo dài outage.

Chỉ dùng `optional: true` khi ứng dụng thật sự hỗ trợ thiếu secret mà không chuyển sang chế độ kém an toàn.

## 7. Manifest đầy đủ: ứng dụng non-root đọc secret file

Ví dụ Deployment `orders-api` chỉ nhận đường dẫn mật khẩu qua environment, còn dữ liệu được mount từ Secret object đã tồn tại:

~~~yaml
# DEMO: thay image digest bằng digest thật, kiểm tra quyền và volume.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 20001
        fsGroup: 20001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_REAL_DIGEST
          env:
            - name: DB_PASSWORD_FILE
              value: /run/secrets/orders/db-password
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: db-credentials
              mountPath: /run/secrets/orders
              readOnly: true
      volumes:
        - name: db-credentials
          secret:
            secretName: orders-db-credentials
            optional: false
            defaultMode: 0440
            items:
              - key: db-password
                path: db-password
~~~

**Phân tích:**

- `secretName` trỏ tới đối tượng Secret trong cùng namespace Pod. Không nhúng mật khẩu vào YAML.
- `items` chỉ project key `db-password` thành file cùng tên, tránh cấp những key khác nếu ứng dụng không cần.
- `readOnly: true` mô tả mount chỉ đọc; Secret volume vốn không dành cho sửa từ trong container.
- `DB_PASSWORD_FILE` chứa đường dẫn, không chứa secret.
- UID 10001/GID 20001 và `fsGroup` là **lựa chọn minh họa** để có thể đọc file với mode `0440` khi kubelet/runtime/volume ownership được thiết lập đúng. **Phải kiểm tra trên distro/CSI/runtime thật**, không suy ra `fsGroup` luôn cấp quyền cho mọi driver.
- `defaultMode: 0440` trong YAML Kubernetes dùng biểu diễn octal theo ngữ cảnh YAML được hỗ trợ; với **JSON**, cần dùng số thập phân tương ứng (ví dụ 288 cho 0440).
- `automountServiceAccountToken: false` phù hợp nếu ứng dụng không cần gọi Kubernetes API; nó không ngăn mount Secret volume được khai báo.
- `readOnlyRootFilesystem` bảo vệ phần root filesystem mà ứng dụng không cần ghi; không thay thế kiểm soát các volume được mount.
- Tham chiếu image digest chỉ là placeholder; cần thay bằng digest hợp lệ, bổ sung probes, resources, TLS, NetworkPolicy và các phần của Deployment theo ứng dụng thực.

**Tại sao không đặt `subPath` trong ví dụ?** Vì mục tiêu còn có **rotation tự động cập nhật nội dung Secret volume**. Mount từng file bằng `subPath` có thể chặn cơ chế cập nhật theo tài liệu Kubernetes.

## 8. Nguyên tắc mount path và scope

### 8.1. Chỉ cung cấp key cần thiết

Một Secret object có ba key nhưng container chỉ cần một key: dùng `items` để giảm dữ liệu được project vào volume. Tốt hơn nữa, cân nhắc **tách các secret có owner/chu kỳ rotation/scope khác nhau** thành đối tượng riêng. Một Pod không cần phải nhận tất cả credential của cả nhóm chỉ vì chúng cùng namespace.

### 8.2. Mount thư mục riêng tránh đè file ứng dụng

Mount Secret vào `/run/secrets/orders` là cách thường rõ ràng. Mount đè một thư mục chứa sẵn file ứng dụng có thể làm những file khác bị che khuất do semantics của mount. Đừng mount cả Secret vào `/etc` hoặc `/app` rồi gây lỗi app do filesystem path bị che.

### 8.3. Tên key, path và quyền truy cập

Trong Secret volume, `items.path` là đường dẫn **tương đối** bên trong mount theo validation của Kubernetes. Không dùng đường dẫn tuyệt đối hoặc traversal `../` để cố truy cập file khác; API có ràng buộc validation. Tên file nên ổn định để ứng dụng đọc, nhưng **đừng dùng tên mang nội dung secret**.

### 8.4. Mount một thư mục thay vì một file qua `subPath`

Với nhiều key cần cập nhật đồng bộ, mount cả thư mục secret, sau đó ứng dụng đọc các đường dẫn bên dưới nó. Một Pod có thể có nhiều Secret volumes nếu cần quyền/scope khác nhau. Mount bằng `subPath` vào đích file có vẻ tiện, nhưng tài liệu Kubernetes nêu rõ rằng **container dùng Secret như `subPath` volume mount không nhận automatic Secret updates**.

Khi nhất thiết phải dùng một đường dẫn file cố định, cân nhắc sửa cấu hình ứng dụng đọc đường dẫn trong thư mục mount, hoặc dùng một cơ chế deployment/restart được thiết kế rõ ràng thay vì mặc định `subPath` tự rotate.

## 9. Quyền đọc tệp: UID, GID, mode và chính sách hệ thống

### 9.1. Vì sao non-root container dễ gặp `Permission denied`?

Trên Linux, truy cập tệp chịu ảnh hưởng của **UID/GID thực của tiến trình**, owner/group và mode của tệp, ACL, quyền execute/search trên thư mục cha, mount options và chính sách LSM (AppArmor/SELinux). Khi chạy non-root UID 10001 mà tệp secret là `root:root`, mode `0400`, ứng dụng có thể bị từ chối đọc mặc dù Pod đã mount volume thành công.

Không “sửa nhanh” bằng `chmod 777` hoặc `runAsUser: 0`. Cần thiết kế access path:

1. User/GID thật của tiến trình.
2. UID/GID và mode của tệp (gồm nội dung được project, symlinks và thư mục).
3. `fsGroup` hoặc phương thức ownership do driver hỗ trợ nếu thích hợp.
4. Mount scope và quyền của các container khác trong Pod.
5. SELinux/AppArmor/Pod Security settings khi áp dụng.

### 9.2. Mode file và nhóm

| Mode | Ý nghĩa trên Linux | Nhận xét cho secret |
|---|---|---|
| `0400` | Owner chỉ được đọc | Hữu ích khi owner chính là UID ứng dụng; thường lỗi với non-root nếu owner root |
| `0440` | Owner và group được đọc | Phù hợp nếu group ownership được cấu hình và xác nhận |
| `0444` | Mọi user trong filesystem có thể đọc | Là mặc định phổ biến của Kubernetes Secret volume; không nên dựa vào như least privilege mạnh |
| `0600` | Owner đọc/ghi | Chế độ file host tự quản lý; secret volume mount có thể read-only bất kể mode |
| `0644` | Owner đọc/ghi, user khác đọc | Dễ tương thích, nhưng quyền đọc rộng hơn yêu cầu |
| `0777` | Mọi user đọc/ghi/thực thi | **Không phù hợp cho secret**, dù đôi khi được dùng để che lỗi permissions |

**Không mặc định `0440` luôn bảo vệ khỏi mọi container khác.** Một container trong cùng Pod có mount và GID tương ứng có thể đọc; privileged container hoặc actor kiểm soát node còn có con đường khác. Quyền file là **một** lớp, không thay identity/network/access policies.

### 9.3. `fsGroup` cần được kiểm nghiệm, không suy đoán

Kubernetes hỗ trợ Pod `securityContext.fsGroup` để định hướng quyền truy cập một số volume. Đối với CSI, fsGroup handling có thể phụ thuộc `fsGroupPolicy` và hành vi driver; khi driver hỗ trợ mount group, kubelet có thể ủy quyền cách áp dụng cho CSI driver.

Với example `runAsUser: 10001`, `runAsGroup: 20001`, `fsGroup: 20001` và `defaultMode: 0440`, cần thử thực tế trên node/driver. Có thể quan sát metadata bằng lệnh **không đọc nội dung**:

~~~bash
# Chỉ chạy nếu image lab có shell/coreutils và được cấp quyền exec.
id
stat -c 'owner=%u group=%g mode=%a path=%n' \
  /run/secrets/orders/db-password
test -r /run/secrets/orders/db-password
~~~

Lệnh `test -r` có mã thoát 0 khi process có thể đọc theo ngữ nghĩa của môi trường chạy, **không in nội dung**. Image distroless/scratch có thể thiếu shell/`stat`; khi đó dùng startup check/log chỉ mã trạng thái hoặc debug image được duyệt, không cài thêm tool vào production container.

### 9.4. Vì sao `chmod`/`chown` trong container thường không phải cách sửa?

Kubernetes Secret volume được hệ thống mount/quan lý và **không phải volume ứng dụng có thể ghi bình thường**; lệnh `chmod/chown` bên trong Pod có thể bị từ chối, bị reset khi update hoặc làm thay đổi trust boundary nếu dùng init container có đặc quyền. Thay đổi tại **khai báo volume/Pod/CSI provider** đúng phạm vi; không mở `privileged` để né lỗi `EACCES`.

### 9.5. Mount path cần bảo vệ cả cha mẹ

Ngay cả khi file có mode chặt, nếu ứng dụng đọc qua một thư mục do user không tin cậy được phép ghi, có rủi ro thay file/symlink trong một số kiến trúc. Dùng thư mục mount chuyên biệt, không cho job không tin cậy ghi vào parent path; xem lại các mount chồng lấn. Kubernetes Secret volume có cơ chế symlink update riêng, vì thế không tùy tiện “sửa” symlink của kubelet từ container.

## 10. Rotation: cập nhật Secret không đồng nghĩa ứng dụng đã dùng bản mới

### 10.1. Kubernetes cập nhật Secret volumes theo eventual consistency

Với **mutable Kubernetes Secret** được mount thành volume thông thường, kubelet theo dõi thay đổi và cập nhật nội dung volume theo mô hình **eventual consistency**, không phải cập nhật tức thời đồng thời trên mọi Pod/node.

Thời gian truyền thay đổi phụ thuộc chu kỳ sync của kubelet và cơ chế nhận thay đổi (watch/cache TTL/polling) được cấu hình. Không xây SLO “mọi Pod đọc secret mới ngay sau API update thành công” nếu chưa đo và kiểm soát.

~~~mermaid
flowchart LR
    A["Secret provider / Kubernetes API cập nhật version B"] --> B["Kubelet nhận thay đổi"]
    B --> C["Volume projection trên node"]
    C --> D{"Ứng dụng có reopen/reload?"}
    D -->|"Có"| E["Kết nối mới dùng version B"]
    D -->|"Không"| F["Process giữ version A trong RAM/fd"]
    F --> G["Restart / reload có kiểm soát"]
    G --> E
~~~

**Ba trạng thái độc lập cần theo dõi:**

1. Secret source/Kubernetes API đã là **version B**.
2. File ở mount trong **Pod cụ thể** đã được project thành **version B**.
3. Process/app đã thật sự **sử dụng B** khi xác thực kết nối mới.

Một dashboard báo “Kubernetes Secret đã update” mới xác nhận tầng (1), **chưa chứng minh** tầng (3).

### 10.2. Cơ chế symlink và file descriptor

Kubernetes thường triển khai projected volume updates qua các thư mục dữ liệu theo version và symlink (ví dụ đường `..data`) để thay nội dung tệp theo lô. Đây là **chi tiết triển khai có thể thay đổi**, không phải API file system mà ứng dụng nên viết code phụ thuộc cứng vào tên thư mục nội bộ.

Ứng dụng đã **mở file descriptor cũ** có thể tiếp tục đọc nội dung cũ cho tới khi đóng/mở lại. Một file watcher theo sự kiện `IN_MODIFY` trên chính inode cũ có thể bỏ lỡ lần thay symlink/replace; với một số framework nên quan sát thư mục cha hoặc dùng polling/periodic reopen đã được thử nghiệm.

**Gợi ý ứng dụng:** Đọc lại secret theo chu kỳ có kiểm soát hoặc sự kiện được thiết kế; xác nhận phiên bản thay đổi bằng metadata không nhạy cảm; khởi tạo kết nối mới, giữ grace period khi phía nhận cho phép cả token cũ/mới; không log giá trị bí mật.

### 10.3. `subPath` ngăn cập nhật tự động

Kubernetes nêu rõ một container mount Secret bằng `subPath` **không nhận automated Secret updates** như mount Secret directory bình thường. Việc bind vào một file cụ thể có thể giữ nội dung/inode cũ.

| Cách tiêu thụ | Kỳ vọng khi Secret đổi | Việc của ứng dụng/vận hành |
|---|---|---|
| Secret volume mount cả thư mục | Kubelet cập nhật eventual consistency | App reopen/reload hoặc restart nếu cần |
| Secret volume mount một file qua `subPath` | Không có update tự động cho mount đó | Tránh subPath hoặc rollout Pod mới |
| Secret qua environment variable | Environment của process đang chạy không tự đổi | Tạo lại/restart container/Pod theo chính sách |
| `immutable: true` Secret | Không sửa nội dung object tại chỗ | Tạo Secret mới, đổi reference/rollout và quản lý vòng đời |
| Secrets Store CSI Driver | Phụ thuộc rotation feature/driver/provider | Bật và test cơ chế được hỗ trợ; app vẫn cần reload |

### 10.4. Immutable Secret dùng cho trường hợp nào?

Kubernetes hỗ trợ `immutable: true` cho Secret. Nó giúp ngăn sửa nhầm một đối tượng đã phát hành và có thể giảm chi phí theo dõi khi số Secret lớn. Tuy nhiên **không thể thay data của cùng object** sau khi immutable; muốn đổi nội dung phải tạo đối tượng mới và cập nhật workload thích hợp.

Ví dụ cách đặt tên version theo **mục đích**, không chứa giá trị:

~~~text
orders-db-password-v4
orders-db-password-v5
~~~

Khi thay sang v5, update Pod spec tham chiếu object mới rồi rollout có kiểm soát; giữ v4 trong giai đoạn overlap nếu backend còn chấp nhận, sau đó revoke và retire v4. Không đổi tên liên tục nếu điều đó gây nhiều Pod restart ngoài SLO — cần chính sách theo loại secret.

### 10.5. Rotation không giải quyết được khi backend chỉ chấp nhận giá trị cũ

Với database password, client và server phải phối hợp:

1. Chuẩn bị credential mới và quyền tối thiểu.
2. Cho backend chấp nhận credential mới (hoặc có cơ chế song song tạm thời).
3. Cập nhật nguồn secret và volume/Pod.
4. Xác minh **kết nối mới** sử dụng giá trị mới trên tất cả workload.
5. Thu hồi credential cũ sau grace period được chấp thuận.

Nếu backend chỉ chấp nhận một password duy nhất, cần thiết kế rollout giảm downtime; chỉ update file trên Pod có thể tạo hàng loạt lỗi auth. Một số loại secret không thể overlap tự nhiên, khi đó yêu cầu quản lý chuyển đổi/rollback đặc biệt.

## 11. Ứng dụng đọc file: phải có contract rõ ràng

### 11.1. Định nghĩa đường dẫn và phương thức đọc

Một contract tốt có thể là:

~~~text
DB_PASSWORD_FILE=/run/secrets/orders/db-password
TLS_CERT_FILE=/run/secrets/orders/tls.crt
TLS_KEY_FILE=/run/secrets/orders/tls.key
~~~

Chúng chỉ chứa **đường dẫn file**. Ứng dụng cần kiểm tra file tồn tại, quyền đọc, định dạng, thời hạn certificate và chính sách reload.

**Không có đường dẫn nghĩa là secret không được cấp**, không nên tự chuyển sang password mặc định “changeme” hoặc cho phép truy cập không xác thực.

### 11.2. Ví dụ Python đọc file mà không in bí mật

~~~python
import os
from pathlib import Path

path = Path(
    os.environ.get(
        "DB_PASSWORD_FILE",
        "/run/secrets/orders/db-password",
    )
)

def load_password() -> bytes:
    # File cần được cấp quyền đúng bởi runtime/volume.
    try:
        data = path.read_bytes()
    except (FileNotFoundError, PermissionError, OSError) as exc:
        # Chỉ ghi loại lỗi và đường dẫn đã được policy cho phép.
        raise RuntimeError("Cannot load DB credential file") from exc

    if not data:
        raise RuntimeError("DB credential file is empty")
    return data

# Caller chuyển data tới client DB an toàn và không log nội dung.
~~~

**Lưu ý:** Password và private key không phải luôn là chuỗi UTF-8. Không tự `strip()`/`rstrip()` dữ liệu bí mật vì newline có thể là một phần giá trị hợp lệ. Chỉ chuẩn hóa format theo contract với secret issuer (ví dụ token text được quy định có newline cuối dòng). `bytes` trả về tồn tại trong RAM; không coi việc đóng file đã xóa hết secret khỏi bộ nhớ ứng dụng.

### 11.3. Startup và readiness

Ứng dụng có thể fail startup hoặc không sẵn sàng nếu thiếu file, file không đọc được, định dạng sai hoặc backend xác thực thất bại. Health/readiness phải phản ánh kết nối/khả năng thực hiện nghiệp vụ theo nhu cầu, nhưng **không tiết lộ secret** qua thông báo lỗi, trace hoặc endpoint.

Nếu startup luôn fail vì permission hoặc Secret không tồn tại, restart loop sẽ không tự sửa nguồn lỗi; cần alert kèm owner và runbook.

### 11.4. Hai chiến lược reload

| Chiến lược | Phù hợp khi | Đổi lại |
|---|---|---|
| **In-process reload/reopen** | Client/SDK hỗ trợ thay credential và tái kết nối an toàn | Cần xử lý race, old/new connections, watcher đáng tin |
| **Rolling restart Pod** | App đọc secret một lần hoặc TLS context không reload được | Cần rolling capacity, PDB, readiness, graceful termination và overlap credential |

Không có một chiến lược thắng mọi nơi. **Phải thử rotation** trước khi ghi SLO và trước khi cho rằng secret mount đã giải quyết bài toán thay khóa.

## 12. TLS certificate và private key: hai file phải khớp

### 12.1. Ví dụ Kubernetes TLS Secret

Một Kubernetes Secret type `kubernetes.io/tls` có thể chứa `tls.crt` và `tls.key`. Có thể project chúng vào cùng một volume:

~~~yaml
volumes:
  - name: client-tls
    secret:
      secretName: orders-client-tls
      defaultMode: 0440
      items:
        - key: tls.crt
          path: tls.crt
        - key: tls.key
          path: tls.key
containers:
  - name: app
    image: registry.example.invalid/team/orders@sha256:REPLACE_WITH_REAL_DIGEST
    volumeMounts:
      - name: client-tls
        mountPath: /run/secrets/tls
        readOnly: true
~~~

Đoạn YAML chỉ là **trích đoạn nội dung logic Pod** để đọc, không phải manifest hoàn chỉnh có thể apply. Khi triển khai cần đặt `volumes` và `containers` đúng cấp trong `spec`, chọn UID/GID/mode phù hợp và xác thực nguồn certificate.

### 12.2. Rotation cert/key phải tránh cặp không tương thích

Nếu cert và private key được thay độc lập hoặc ứng dụng đọc ở hai thời điểm khác nhau, app có thể ghép **cert mới + key cũ** hoặc ngược lại. Secret volume Kubernetes có cơ chế cập nhật tập dữ liệu, nhưng logic của ứng dụng khi đọc nhiều file vẫn phải thiết kế để lấy một **snapshot nhất quán** (hoặc retry/reload có kiểm soát) và xác minh chúng thực sự khớp.

Các kiểm tra:

1. Certificate có đúng subject/SAN, issuer, chain và thời hạn?
2. Private key có khớp public key của certificate?
3. App có reload TLS context khi file đổi không hay chỉ đọc lúc startup?
4. Existing connections và new handshakes có được xử lý khác nhau không?
5. Có monitoring certificate expiry, error rate và rollback?

Không xuất nội dung private key vào logs/CI để debug. Khi kiểm tra có thể sử dụng fingerprint **của certificate công khai** hoặc metadata phiên bản do secret manager cấp; fingerprint trực tiếp của secret giá trị nhỏ cần thận trọng vì có thể trở thành kênh đoán offline.

## 13. Secrets Store CSI Driver và các nhà cung cấp bên ngoài

### 13.1. Mục tiêu của CSI secret volume

**Secrets Store CSI Driver** có thể kết nối Kubernetes với secret store bên ngoài thông qua provider để mount secrets, keys và certificates vào Pod. Tùy tích hợp, identity có thể xuất phát từ cloud workload identity/ServiceAccount hoặc cơ chế xác thực provider, với phạm vi quyền cần được kiểm soát.

Ví dụ đoạn volume (yêu cầu CSI driver và `SecretProviderClass` đã được cài/định nghĩa):

~~~yaml
volumes:
  - name: external-credentials
    csi:
      driver: secrets-store.csi.k8s.io
      readOnly: true
      volumeAttributes:
        secretProviderClass: orders-prod-credentials
~~~

Container mount volume này tại một thư mục riêng như `/run/secrets/orders`. **Đây là trích đoạn Pod**, không thể apply riêng; nó không chứa định nghĩa provider/identity và không nêu chi tiết data của từng secret.

### 13.2. Không đánh đồng CSI với việc tạo Kubernetes Secret

Hai cách khác nhau:

1. **Mount trực tiếp CSI volume**: ứng dụng đọc từ mounted files; dữ liệu không bắt buộc phải tạo thành Kubernetes Secret API object.
2. **Đồng bộ thành Kubernetes Secret**: tùy tính năng và cấu hình driver/provider, có thể tạo đối tượng Secret để workload dùng theo cơ chế native.

Nếu chọn đồng bộ native Secret, phải xét **RBAC, encryption at rest trong etcd, quản lý tên/owner, lifecycle và quyền namespace**. Không đồng bộ chỉ để tiện nếu mục tiêu bảo mật là tránh tạo thêm bản sao trong Kubernetes API.

### 13.3. Rotation CSI không tự xảy ra ở mọi bản cài

Theo tài liệu Secrets Store CSI Driver, auto rotation là khả năng phụ thuộc phiên bản/cấu hình và provider, **không được mặc định là bật**. Ở các bản mới hỗ trợ, cơ chế có thể dựa trên CSI `RequiresRepublish` và cấu hình `--enable-secret-rotation`; chi tiết/chu kỳ/độ trễ phụ thuộc version và kubelet.

**Quan trọng:** Driver có thể cập nhật file/Secret đã đồng bộ nhưng **không tự bảo đảm ứng dụng reload**. Nếu app dùng env từ synchronized Secret thì Pod thường cần restart; nếu app đọc file thì phải watch/reopen hoặc rolling restart theo contract.

### 13.4. External Secrets Operator khác CSI mount

Một mô hình khác là controller đồng bộ secret từ provider ngoài thành **Kubernetes Secret object**. Khi Pod mount Secret ấy, cơ chế volume/update là **Kubernetes Secret volume native** như mục 5 và 10, không tự mang semantics của CSI direct mount.

Lựa chọn cần dựa trên nhu cầu:

| Tiêu chí | Native Kubernetes Secret | CSI direct mount | Controller sync từ external store |
|---|---|---|---|
| Nguồn dữ liệu chính | Kubernetes API object | External provider qua CSI | External provider → Kubernetes Secret |
| Secret tồn tại trong Kubernetes API/etcd? | Có | Không bắt buộc nếu không sync | Thường có |
| Credential để gọi provider | Không trong luồng mount native | Cần provider identity/trust | Cần controller/provider identity |
| Rotation của file | Kubelet eventual consistency, tùy `subPath` | Driver/provider rotation đã bật và test | Controller update Secret → kubelet update |
| App reload | Vẫn cần | Vẫn cần | Vẫn cần |
| Quyền và vận hành | Kubernetes RBAC/etcd | CSI/node/provider RBAC/IAM | Controller RBAC, API object permissions |

Không gán một tính năng cụ thể cho “mọi CSI driver” hoặc “mọi External Secrets controller”; luôn kiểm tra version, feature gates, IAM và audit của giải pháp được chọn.

## 14. Docker Compose secrets: file được bind mount vào service

### 14.1. Ví dụ Compose Linux

~~~yaml
# compose.yaml - ví dụ học tập, không chứa nội dung secret.
services:
  orders-api:
    image: registry.example.invalid/team/orders-api:lab
    user: "10001:10001"
    read_only: true
    environment:
      DB_PASSWORD_FILE: /run/secrets/orders_db_password
    secrets:
      - orders_db_password

secrets:
  orders_db_password:
    file: ./secrets/orders_db_password.txt
~~~

Compose cấp cho service được khai báo một secret qua file `/run/secrets/orders_db_password`. File nguồn `./secrets/orders_db_password.txt` **nằm trên host** trong ví dụ, vì vậy cần chủ sở hữu/quyền đúng, không commit vào Git và bảo vệ host backup. Không suy ra secret tự động được mã hóa at rest trên host chỉ vì khai báo là Compose secret.

Theo tài liệu Compose hiện hành, đường cấp file secret cho Linux container sử dụng **bind mount của một file**; cơ chế bảo mật/UID/GID/mode trong Compose **khác** Docker Swarm secrets và Kubernetes tmpfs Secret volumes.

### 14.2. Quyền file thực tế

Một file host mode `0600` owner root có thể không đọc được từ container chạy user 10001. Cần kiểm tra:

- Host file owner/mode/ACL và đường dẫn cha.
- User namespace/rootless UID mapping nếu có.
- Cách Compose version/backend mount file và hỗ trợ `uid`/`gid`/`mode`; với secret nguồn là file bind, các trường đó có thể **không được thực thi như kỳ vọng** ở một số bản.
- SELinux labels và các cơ chế host nếu áp dụng.

Không chmod `0644` hoặc `0777` vô điều kiện để sửa lỗi. Có thể dùng secret provisioning, service user/group hợp lệ hoặc một runtime secret manager có hỗ trợ permission tốt hơn.

### 14.3. `_FILE` là convention của ứng dụng/image

Một số ứng dụng hoặc Docker Official Images hỗ trợ biến như `MYSQL_ROOT_PASSWORD_FILE` để đọc giá trị từ tệp. **Không phải mọi ứng dụng** tự hiểu hậu tố `_FILE`; ví dụ `DB_PASSWORD_FILE` chỉ có tác dụng nếu `orders-api` được lập trình đọc file ấy.

### 14.4. Rotation và restart của Compose phải được kiểm chứng

Compose không nên được xem như bản sao của Kubernetes kubelet hoặc Swarm. Vì secret nguồn là file bind mount trong ví dụ, thay nội dung host file có thể tạo các tình huống khác nhau tùy cách ghi đè/truncate/atomic replace và mount của container; app vẫn có thể giữ file descriptor/cache cũ. Hãy **test trên Compose/runtime version thật** và có quy trình recreate/restart service khi cần.

## 15. Docker Swarm secrets: semantics khác Compose

Trong **Docker Swarm mode**, secret được quản lý như đối tượng của Swarm và có thể được cấp cho **service tasks** thông qua mount dạng file. Theo tài liệu Docker, dữ liệu secret được xử lý qua hệ quản lý Swarm và truyền/cấp phát cho các task được phép; trên Linux Swarm dùng cơ chế in-memory mount cho secrets, khác với Compose file bind nguồn host.

### 15.1. Ví dụ cú pháp (chỉ Swarm lab)

~~~bash
# File giả đã được tạo trong lab và chỉ admin lab được đọc.
docker secret create orders_db_v1 /path/to/lab/orders_db_v1.txt

# Chỉ ví dụ thao tác Swarm service, không chạy trên production.
docker service create \
  --name orders-api-lab \
  --secret source=orders_db_v1,target=db_password \
  registry.example.invalid/team/orders-api:lab
~~~

Service task có thể đọc secret file ở đường dẫn như `/run/secrets/db_password` trên Linux. **Lệnh thực sự thay đổi Swarm**, chỉ dùng khi cụm lab và quyền đã được chuẩn bị; image `example.invalid` trong ví dụ chưa thể pull.

### 15.2. Rotation bằng phiên bản/đối tượng mới

Không coi nội dung Swarm secret đang được task dùng là file thường để sửa tại chỗ. Quy trình thường là:

1. Tạo `orders_db_v2`.
2. Cập nhật service reference sang secret mới, có thời gian overlap phù hợp.
3. Kiểm tra task mới, readiness và backend đã chấp nhận credential mới.
4. Thu hồi quyền của v1, bỏ reference cũ và xóa secret cũ khi không còn cần.

Chi tiết thao tác `docker service update --secret-add/--secret-rm` và rollouts phải được thử với Docker Engine/Swarm version. **Không nhầm** quy trình này với sửa file của Compose hoặc update Kubernetes Secret mutable.

### 15.3. Secret scope theo service

Chỉ cấp secret cho những service cần đọc; không đưa một secret admin database vào mọi worker nếu từng worker chỉ cần token read-only. Quản lý quyền manager nodes, backup Raft, mạng, registry access và quyền chạy service. Một task được cấp secret vẫn có thể đọc/tiết lộ nó nếu process bị chiếm quyền.

## 16. Podman secrets và bind mount runtime

### 16.1. Podman secret store

Podman có lệnh `podman secret` để quản lý các bí mật mà container được cấp lúc chạy, tùy storage driver/backend được cấu hình. Theo tài liệu Podman hiện hành, `podman run --secret` có kiểu `mount` và `env`; `mount` là mặc định, đường dẫn Linux mặc định dưới `/run/secrets/<name>`. Có tùy chọn `uid`, `gid`, `mode` cho secret mount, và hành vi cập nhật bí mật có **khác biệt giữa các phiên bản**.

Ví dụ chỉ dùng lab:

~~~bash
# File chứa token GIẢ đã được provisioning; không in giá trị.
podman secret create orders_db_password /path/to/lab/db-password.txt

# Ví dụ quyền file chỉ owner UID 10001 đọc, theo runtime support.
podman run --rm --pull=never \
  --user 10001:10001 \
  --secret orders_db_password,type=mount,target=orders_db_password,uid=10001,gid=10001,mode=0400 \
  orders:lab /app/check-secret-file
~~~

Lệnh không chạy nguyên văn nếu chưa có image `orders:lab` và executable `/app/check-secret-file`; trên rootless Podman, hãy xác nhận UID/GID mapping và file permissions thực. Mặc định mode của Podman secret mount theo tài liệu có thể rộng hơn kỳ vọng (ví dụ `0444`), vì vậy **đặt mode phù hợp và kiểm chứng** thay vì tin vào mặc định.

### 16.2. Rootless Podman không xóa trách nhiệm quản lý secret

Rootless engine giảm đặc quyền host của quá trình vận hành runtime trong nhiều trường hợp, **không bảo đảm** người có quyền gọi Podman dưới cùng tài khoản host không đọc được các secret được quản lý. Tách service accounts/trust domains, bảo vệ user storage, Unix socket và quyền truy cập container.

### 16.3. Bind mount file secret thủ công

Nếu runtime không hỗ trợ secret store phù hợp, một hệ thống có thể dùng file host được provision an toàn rồi **bind mount read-only**:

~~~bash
# Chỉ minh họa, đường dẫn file host phải được cấp quyền đúng.
docker run --rm --pull=never \
  --mount type=bind,src=/path/to/secure/db-password,dst=/run/secrets/db-password,readonly \
  orders:lab /app/check-secret-file
~~~

**Khác với managed secret:** File gốc có thể nằm trên ổ đĩa host, được backup, chứa trong snapshot hoặc bị các process có quyền host đọc. Docker/Podman bind mount không tự xử lý rotation, encryption at rest, audit hoặc việc app dùng giá trị mới.

Khi host policy dùng SELinux, mount labels và access controls cần được xử lý qua phương thức được distro/runtime hỗ trợ; không vô hiệu hóa SELinux hoặc gắn nhãn chia sẻ rộng cho secret chỉ để tránh lỗi đọc.

### 16.4. Không dùng `hostPath` để tiện hoá secret trên Kubernetes

Một Pod dùng `hostPath` mount file credential host tạo phụ thuộc vào node, mở rộng rủi ro khi cluster có nhiều tenant và khó quản lý rollout/rotation. Với Kubernetes, ưu tiên native Secret volume hoặc CSI/secret provider tích hợp phù hợp, không mount hàng loạt thư mục `/etc` của node vào container.

## 17. Bảo mật nguồn, đường truyền, node và dữ liệu sau khi đọc

### 17.1. Bốn ranh giới cần bảo vệ

| Ranh giới | Kiểm soát cần thiết | Cảnh báo |
|---|---|---|
| **Secret source** | Secret manager/Kubernetes RBAC, IAM, at-rest encryption, audit, TTL | Base64 không mã hóa; backup/snapshot cũng cần bảo vệ |
| **Phân phối** | API/CSI transport identity, TLS/mTLS được hỗ trợ, kubelet/provider authorization | Không dùng một token admin chung cho mọi Pod |
| **Node/mount** | Node isolation, Pod Security, file mode/owner, container-level volumeMounts | Root/privileged actor có thể vượt giới hạn file mode |
| **Ứng dụng** | Non-root, least privilege, egress, no debug leaks, rotation/revocation | App có quyền đọc secret vẫn có thể tiết lộ khi bị chiếm |

Đừng chỉ mã hóa secret ở nguồn rồi cho rằng không thể lộ tại runtime. Tại thời điểm ứng dụng dùng, bí mật **phải trở thành dữ liệu có thể đọc** bởi process hoặc thư viện liên quan; cơ chế truy cập ấy là bề mặt tấn công quan trọng.

### 17.2. RBAC với Kubernetes Secrets

Quyền `get` Secret có thể đọc giá trị; `list`/`watch` trên tài nguyên này cũng rất nhạy cảm vì có thể trả về nội dung nhiều đối tượng. Không trao quyền đọc tất cả Secrets trong namespace cho service account chỉ cần gọi API nghiệp vụ.

~~~bash
# Chỉ quan sát quyền của tài khoản hiện tại;
# không trả về giá trị Secret.
kubectl auth can-i get secrets -n demo
kubectl auth can-i list secrets -n demo
kubectl auth can-i create pods -n demo
~~~

**Điểm dễ bỏ sót:** Actor có quyền tạo/cập nhật Pod trong namespace có thể tổ chức một workload mount Secret mà họ không được phép `get` trực tiếp, tùy admission/RBAC/policy. Phải quản lý cả **quyền chỉnh workload** lẫn quyền API Secret.

### 17.3. Pod Security và quyền node

Giảm mức quyền runtime:

- `runAsNonRoot`, UID/GID phù hợp, `allowPrivilegeEscalation: false`.
- Drop capabilities không cần, `seccompProfile: RuntimeDefault` khi được hỗ trợ.
- Tránh privileged, hostPath nhạy cảm, hostPID/hostNetwork không cần.
- Hạn chế egress đến backend hợp lệ, bảo vệ service account và workload identity.
- Không cấp debug/exec quyền rộng cho người không cần truy cập credential.

**Lưu ý:** Một compromised node/privileged workload có thể là mối đe dọa vượt xa file permission của container bình thường. Có thể cần node pool riêng, sandbox runtime hoặc ranh giới tenant mạnh hơn cho dữ liệu giá trị cao.

### 17.4. Read-only rootfs không tự bảo vệ mọi mount

`readOnlyRootFilesystem: true` làm root filesystem container chỉ đọc theo phạm vi security context, nhưng **không đồng nghĩa mọi volume đều chỉ đọc**. Secret volume nên khai báo read-only và không thêm writable overlay khiến app tự ghi secret vào disk. Writable `/tmp` hoặc data volume có thể vẫn cần, nhưng không nên copy credential từ secret mount sang đó.

### 17.5. Không để lại bản sao ngoài ý muốn

Các thói quen cần tránh:

- `print(secret)`, `logger.debug(config)` hoặc dump toàn bộ process environment.
- Copy file secret vào `/tmp`, persistent volume, app cache hoặc crash dump không được bảo vệ.
- Trả nội dung secret trong HTTP error, /debug, /metrics, healthcheck response.
- Chuyển private key qua command-line arguments hoặc URI có token (có thể bị quan sát).
- Gắn raw secret vào OpenTelemetry spans, exception reports hoặc alert payload.
- Bật remote debugging/JMX/heap dumps không được phân quyền cho process đang giữ secrets.

Khi cần kiểm tra rotation, dùng **phiên bản/ID không bí mật từ secret manager** hoặc thử xác thực một request giả lập; đừng xuất secret, giá trị hash của token entropy thấp hoặc nhiều prefix/substring để làm metric.

## 18. Lựa chọn giữa file, env, CSI và identity động

### 18.1. Ma trận quyết định

| Yêu cầu | File Secret volume | Runtime env | CSI external mount | Workload identity/API trực tiếp |
|---|---|---|---|---|
| Không bake vào image | Có | Có nếu inject runtime | Có | Có |
| App chỉ hỗ trợ env | Cần adapter hoặc sửa app | Phù hợp | Cần adapter/sync+env | Cần SDK/config tương ứng |
| Cập nhật không tạo lại Pod | Có điều kiện; app reload | Thường không | Có điều kiện; feature + app reload | Phụ thuộc SDK/token lifecycle |
| Quyền theo file mode | Có | Không như file POSIX | Tùy driver/provider | Không phải file mount |
| Giảm bản sao trong K8s API | Không nếu dùng native Secret | Không nếu dùng native Secret | Có thể nếu direct CSI không sync | Có thể |
| Hỗ trợ TLS cert/key | Tốt nếu app đọc file | Không thuận tiện cho binary/key | Tốt nếu provider/driver hỗ trợ | Phụ thuộc client/TLS library |
| Quản trị người đọc | RBAC + volumeMounts + UID/GID | RBAC + process env | IAM/provider + CSI + file mode | IAM/service identity |
| Dễ test/rollback | Khá rõ nếu có versioning | Cần restart | Cần test driver/rotation | Cần test TTL/retry/refresh |

**Quy tắc thực hành:** Nếu ứng dụng biết đọc file, secret volume là phương thức phổ biến để tránh lưu giá trị trong image và giảm một số đường lộ qua env. Nhưng khi hệ thống có thể dùng **dynamic workload identity** thay password dài hạn, nên đánh giá phương án đó trước vì nó có thể giảm nhu cầu lưu credential tĩnh.

### 18.2. Chọn theo tính chất credential

- **Database password:** File hoặc identity động; cân nhắc dual credential và quản lý connection pool khi rotate.
- **Client TLS private key:** File mount/CSI phù hợp, quyền mode chặt, theo dõi expiration và reload TLS context.
- **Registry pull credential:** Thường thuộc image pull/ServiceAccount/registry auth, **không phải** secret mà app phải đọc từ `/run/secrets`.
- **Cloud access:** Ưu tiên workload identity khi hạ tầng hỗ trợ thay vì mount long-lived access key.
- **One-time bootstrap key:** Dùng luồng bootstrap giới hạn TTL; sau khi hoàn thành không giữ secret vĩnh viễn trong volume.
- **Signing private key:** Cân nhắc KMS/HSM/remote signing hơn là mount private signing key vào một workload có quyền rộng.

### 18.3. Đặt SLA cho cấp phát và rotation

Không chỉ hỏi “file có tồn tại?”. Cần SLO:

1. Secret source có sẵn khi Pod được tạo không?
2. Sau khi rotate ở nguồn, bao lâu thì mỗi Pod/driver có nội dung mới?
3. App mất bao lâu để dùng secret mới cho **kết nối mới**?
4. Có overlap credential trong bao lâu trước khi revoke cũ?
5. Nếu provider API tạm lỗi, app có dùng cache cũ trong một khoảng cho phép không?
6. Nếu secret hết hạn, cơ chế fail closed, alert và khôi phục là gì?

**Không hard-code mục tiêu “cập nhật trong 1 giây”** khi hạ tầng dùng eventual consistency hoặc driver có chu kỳ refresh lớn hơn.

## 19. Quan sát và kiểm toán mà không làm lộ secret

### 19.1. Những tín hiệu có giá trị

| Tín hiệu | Nguồn có thể thu | Điều cần phân biệt |
|---|---|---|
| Pod Pending/ContainerCreating vì volume | Kubernetes events, Pod status | Secret thiếu/key sai vs CSI/provider unavailable |
| Permission denied lúc startup | App logs được redacted, Pod security context | UID/GID/mode/LSM vs lỗi ứng dụng |
| Secret version đã thay ở nguồn | Secret manager/provider metadata | Không chứng minh Pod/app đã sử dụng bản mới |
| Mounted version/rotation status | Driver status/metadata hoặc test xác thực | Không in secret trực tiếp để đo |
| App auth failures tăng sau rotation | Metrics client/DB/API | Trước/sau update, rejected old credential, reconnect bug |
| TLS cert gần hết hạn | Certificate public metadata, expiry alerts | Cert hết hạn vs private key mismatch |
| Đọc Secret API ngoài dự kiến | Kubernetes API audit, provider audit | ServiceAccount hợp lệ hay credential lạm dụng |
| Exec/debug vào Pod giữ secret | Kubernetes API audit, access log | Hoạt động vận hành được phép hoặc nghi vấn |
| Restart loops | Pod/container status và journal/runtime events | Secret missing, malformed, permission hoặc app bug |

### 19.2. Kubernetes lệnh kiểm tra chỉ đọc

~~~bash
# Chỉ xem metadata trạng thái và events.
kubectl -n demo get pods -l app=orders-api -o wide
kubectl -n demo describe pod orders-api-example

# Tập trung xem logs ứng dụng đã có redaction; có thể chứa dữ liệu nhạy cảm.
kubectl -n demo logs orders-api-example -c app --tail=100
~~~

`orders-api-example` là placeholder; lấy tên Pod thực từ lệnh đầu. `describe`/logs có thể chứa thông tin nhạy cảm do người khai báo ứng dụng đưa vào metadata hoặc error; chỉ xem trong môi trường được cấp quyền, không đăng raw output lên kênh công khai.

### 19.3. Không lấy raw Secret làm metric

Khi điều tra “Pod nào vẫn giữ version cũ”, **không dùng** lệnh như `kubectl get secret ... -o jsonpath='{.data.db-password}'` rồi giải mã và in ra terminal. Thay thế bằng:

- Truy vết version ID từ secret issuer/CSI status khi có.
- Quan sát “new connection authenticated successfully” theo server audit.
- Ứng dụng xuất Boolean trạng thái/last reload timestamp, **không xuất credential**.
- Đối chiếu rollout revision/Pod creation time và secret rotation event.

Nếu cần xác minh trực tiếp bytes cho kiểm toán đặc biệt, dùng một quy trình có quyền và kênh báo cáo bí mật riêng, không dùng lab hoặc ticket bình thường.

## 20. Bảng chẩn đoán sự cố

| Triệu chứng | Nguyên nhân có thể | Kiểm tra ít rủi ro | Hướng khắc phục |
|---|---|---|---|
| Pod không khởi động, FailedMount | Secret chưa tồn tại hoặc thiếu key bắt buộc | `kubectl describe pod`, kiểm tra tên/key không in values | Provision đúng object/key và RBAC, giữ fail closed |
| App báo `ENOENT` | Sai path/mount, secret optional, image thiếu directory | Pod spec, app path config, mount list | Sửa đường dẫn và key mapping |
| App báo `EACCES` | File owner/mode/`fsGroup`/user namespace/LSM | `id`, `stat`, `test -r` trong lab | Sửa Pod/driver permission, không chmod rộng |
| Secret API đã đổi nhưng Pod vẫn tệp cũ | `subPath`, immutable object, propagation delay | Pod spec, Secret version/timestamp, kubelet status | Mount directory, tạo Pod mới hoặc chờ đúng cơ chế |
| Tệp đã đổi nhưng app auth vẫn lỗi | App cache/fd cũ, pool chưa reconnect | Reload events, app metrics, backend audit | App reopen hoặc rolling restart có overlap |
| Cert/key mismatch | Rotation không đồng bộ, đọc hai lần khác version | Cert public metadata, reload timeline | Snapshot/retry cả cặp cert/key, test TLS |
| TLS cert hết hạn | Không alert TTL/rotation bị lỗi | Cert expiry metadata, driver logs | Tạo/cấp cert mới, triển khai và xác minh |
| Compose file đọc được trên máy A nhưng không trên B | Host file ownership, bind behavior, rootless mapping | Host `stat`, runtime version, service UID | Provision file/mode/owner theo host và test |
| CSI volume mount fail | Provider/IAM/driver/`SecretProviderClass` | Pod events, driver logs redacted, identity permissions | Sửa provider identity/driver cấu hình có kiểm soát |
| CSI secret mới không vào app | Rotation disabled, subPath-like usage, app không reload | Feature status, mounted version, app timestamp | Bật rotation theo version và test app reload |
| Podman secret mount không đọc được | UID/GID/mode/mapping sai | `podman secret ls` (metadata), `stat` trong lab | Sửa `--secret uid/gid/mode` đúng runtime |
| Secret lộ vào logs | App/debug/trace in payload | Redacted log audit, nguồn log | Tắt đường log, rotate/revoke, incident response |
| Secret có trong container image | Dockerfile `ARG/ENV/COPY` hoặc builder artifact | Image/layer scanner và build review | Revoke, rebuild và bỏ secret khỏi build |
| Có quyền Pod edit nhưng không `get Secrets` | Workload có thể mount Secret theo namespace/policy | RBAC/admission review | Giới hạn Pod edit, admission và namespaces |

### 20.1. Điều tra theo 5 lớp

1. **Source:** Phiên bản Secret ở provider/API, owner và thẩm quyền thay đổi.
2. **Mount:** Pod spec/CSI config, volume health, mount path và projected keys.
3. **Identity:** UID/GID/mode/LSM và container nào được mount.
4. **Process:** Startup/reload logic, cache/FD, TLS context hoặc DB connection pool.
5. **Backend:** Credential cũ/mới được chấp nhận, auth failures và khoảng overlap.

Đừng nhảy trực tiếp từ lỗi `EACCES` sang `privileged: true` hoặc `runAsUser: 0` trước khi giải thích năm lớp.

## 21. Ứng phó khi bí mật bị lộ hoặc cấp sai phạm vi

### 21.1. Tình huống giả định

Một Pod debug ngoài dự kiến được mount chung secret database của production và đã ghi nội dung token vào logs. Người quản trị nhìn thấy việc đó sau khi log đã được đưa đến hệ thống tập trung và sao chép sang ticket.

**Việc cần làm:**

1. **Xác định loại và phạm vi credential:** Read-only hay admin, hết hạn lúc nào, có thể truy cập những hệ thống nào?
2. **Thu hồi/rotate** theo playbook và thiết kế overlap cho dịch vụ không bị mất availability ngoài mức được chấp thuận.
3. **Khoanh vùng:** Hạn chế Pod/debug workload và log access, ngừng phát tán thêm; không phá hủy chứng cứ khi chưa được phép.
4. **Tìm bản sao:** Kubernetes/CSI source, node mount, log collector, alert, APM, ticket, backups, CI artifacts, screenshot.
5. **Điều tra lạm dụng:** API/DB audit, identity hoạt động bất thường, egress, workload events và thời điểm bắt đầu rủi ro.
6. **Khắc phục gốc:** Giảm số container được mount, tách Secret theo scope, quyền admission/RBAC và cấm log secret.
7. **Re-issue secret:** Cấp credential mới, xác minh app dùng bản mới, revoke bản cũ và dọn bản sao theo retention policy.
8. **Hậu kiểm:** Bổ sung monitoring, rotation drill, owner/responsibility và điều kiện đóng incident.

**Không coi “đã xóa file khỏi Pod” là đủ**, vì credential có thể đã được lưu vào log, memory dump, backup hoặc được attacker sử dụng. Cần revoke/rotate, audit và kiểm soát sự phát tán.

### 21.2. Thu thập chứng cứ an toàn

Thu timeline, Pod UID/node, Secret name/namespace/key names, metadata version, IAM principal, log access events, provider audit và request patterns. **Không** dán raw secret, private key, full kubeconfig hay screenshot có token lên báo cáo chung. Ghi rõ điều chưa chắc chắn và nguồn chứng cứ để tránh khẳng định “không ai đọc” chỉ vì không thấy log.

## 22. Case thực hành thiết kế: API rootless với database và mTLS

### 22.1. Yêu cầu nghiệp vụ

`orders-api` chạy 3 replicas trên Kubernetes Linux, dùng non-root UID, gọi database và downstream mTLS. Mục tiêu:

- Password và private key **không nằm trong image, Dockerfile, ENV config cố định hoặc Git**.
- Mỗi Pod chỉ nhận credential của ứng dụng, không nhận quyền admin database.
- File tệp chỉ đọc, quyền phù hợp UID/GID không đặc quyền.
- Có thể rotate database password và mTLS cert với downtime trong SLO.
- Có audit truy cập và monitoring việc reload/auth.
- Có rollback không khôi phục lại credential đã bị thu hồi trái chính sách.

### 22.2. Thiết kế lớp kiểm soát

| Lớp | Phương án | Bằng chứng |
|---|---|---|
| Nguồn | Secret manager hoặc native Secret provisioning được duyệt | IAM/RBAC, audit, TTL/rotation owner |
| Kubernetes | Namespace riêng, volume Secret/CSI, `items` chỉ những key cần | Pod spec, Secret reference, admission |
| Identity | Workload user/group non-root, service account tối thiểu | `securityContext`, test quyền đọc không in bytes |
| Filesystem | Directory mount read-only, không `subPath` nếu cần rotation | Mount metadata, app path configuration |
| Application | `*_FILE` contract, fail closed, reload/reconnect đúng | Startup tests, auth success metrics |
| TLS | Cặp cert/key được cập nhật nhất quán, expiry alert | Test client handshake, certificate metadata |
| Network | Chỉ kết nối DB và downstream đã duyệt | NetworkPolicy/egress logs và test |
| Monitoring | Events, provider versions, reload timestamp, error rate | Dashboards có ACL, không raw secret |
| Incident | Revoke/rotate, quarantine và evidence retention | Runbook, tabletop/drill report |

### 22.3. Ma trận chấp nhận trước release

| Phép thử | Kết quả mong đợi |
|---|---|
| Start khi Secret tồn tại | Pod Ready, app có thể đọc đúng file và kết nối DB |
| Secret không tồn tại | Pod/app không dùng password fallback yếu; alert rõ |
| Secret tồn tại nhưng key sai | Pod fail mount/start hoặc app fail rõ theo policy |
| UID non-root | App đọc được file qua quyền tối thiểu, không cần `chmod 777` |
| Rootfs read-only | App vẫn chạy, secret mount không cho ghi |
| Rotate password có overlap | Kết nối mới dùng password mới, auth errors trong ngưỡng |
| Rotate cert/key | Cert/key khớp, mTLS handshake tiếp tục, không lộ private key |
| One Pod bị restart | Pod mới nhận Secret version phù hợp và Ready |
| CSI/provider unavailable | Fail/retry theo thiết kế, không tắt xác thực |
| Actor thiếu RBAC/Pod edit | Không thể tùy ý đọc/mount secret ngoài thẩm quyền |
| Debug/logs | Không in password hoặc private key; debug tools không auto-mount secret |
| Revoke credential cũ | Backend từ chối credential cũ khi thời hạn overlap kết thúc |

**Không đánh dấu một test PASS nếu chỉ thấy Secret object đã tạo thành công.** Test phải chứng minh **ứng dụng thực sự sử dụng secret đúng cách** mà không đưa dữ liệu mật vào báo cáo.

## 23. Bài thực hành an toàn

**Phạm vi:** Tất cả ví dụ dùng credential giả không có quyền thật, VM hoặc namespace lab được cấp phép. Không tạo/sửa Secret trên production, không in giá trị Secret thật, không vô hiệu hóa TLS hay cấp `privileged` để vượt lỗi quyền. Những bài chỉ yêu cầu phân tích có thể làm trên giấy khi chưa có cluster/runtime.

### Lab A — Từ Secret object đến một file cụ thể

Giả sử một Secret `orders-db-credentials` có các key:

~~~text
db-password
admin-password
service-token
~~~

Container `orders-api` chỉ cần `db-password` và phải đọc tại `/run/secrets/orders/db-password`.

**Nhiệm vụ:**

1. Viết phần `volumes` dùng `secretName: orders-db-credentials`, `items` chỉ chọn key `db-password` và `defaultMode: 0440`.
2. Viết `volumeMounts` chỉ ở container `app`, mount directory read-only.
3. Đặt `DB_PASSWORD_FILE` thành đường dẫn file; không đặt password trong `env.value`.
4. Mô tả điều gì xảy ra nếu key thiếu hoặc Secret chưa được provision.
5. Giải thích vì sao mount toàn bộ Secret vào một sidecar debug là không phù hợp.

**Đáp án định hướng:**

~~~yaml
# Chỉ là các đoạn trong Pod spec.
volumes:
  - name: db-credentials
    secret:
      secretName: orders-db-credentials
      optional: false
      defaultMode: 0440
      items:
        - key: db-password
          path: db-password

# Chỉ đưa vào container cần đọc:
volumeMounts:
  - name: db-credentials
    mountPath: /run/secrets/orders
    readOnly: true

env:
  - name: DB_PASSWORD_FILE
    value: /run/secrets/orders/db-password
~~~

`volumes` thuộc cấp Pod, còn `volumeMounts` và `env` thuộc container. Khi Secret/key bắt buộc thiếu, Pod có thể không setup volume; không âm thầm rơi về password hard-coded.

### Lab B — Quyền non-root và mode 0440

Cho trạng thái giả định:

~~~text
Application UID: 10001
Application GID: 20001
Secret file owner: 0
Secret file group: 0
Secret file mode: 0400
Secret path: /run/secrets/orders/db-password
Application error: EACCES
~~~

**Câu hỏi:**

1. Vì sao app không đọc được?
2. `chmod 777` hay chạy root có phải khắc phục ưu tiên?
3. Có những hướng nào để cấp quyền đọc tối thiểu?
4. Vì sao cần kiểm nghiệm `fsGroup`/driver thay vì chỉ sửa YAML rồi coi đã thành công?

**Gợi ý:** UID/GID không khớp owner root, mode chỉ cho owner đọc. Giữ app non-root; thiết kế ownership/group/mode thông qua runtime/native volume/CSI phù hợp. Với Kubernetes, thử `fsGroup`, `runAsGroup` và `defaultMode: 0440` có điều kiện; với Podman có `uid/gid/mode` ở `--secret`. Kiểm tra `id`, `stat`, `test -r` không in nội dung; tính cả thư mục cha và LSM.

### Lab C — `subPath` và vòng đời rotation

Hai Pod dùng cùng Secret mutable:

~~~yaml
# Pod A: mount thư mục bình thường.
volumeMounts:
  - name: creds
    mountPath: /run/secrets/orders
    readOnly: true
~~~

~~~yaml
# Pod B: mount một file qua subPath.
volumeMounts:
  - name: creds
    mountPath: /app/config/db-password
    subPath: db-password
    readOnly: true
~~~

Giả sử Kubernetes API cập nhật giá trị của key `db-password`. Không thực hiện trên cluster thật trong lab.

**Câu hỏi:**

1. Pod nào có khả năng nhận cập nhật theo native volume mechanism?
2. Có thể đưa ra một thời gian cố định cho mọi node không?
3. Nếu Pod A đã thấy file mới, app chắc chắn dùng password mới chưa?
4. Pod B cần thay đổi kiến trúc mount hoặc lifecycle thế nào?

**Đáp án:** Pod A có cơ chế eventual-consistent update; độ trễ phụ thuộc kubelet/watch/cache/sync. App cần reopen/reload/reconnect. Pod B dùng `subPath` không nhận automatic Secret updates; dùng directory mount hoặc rolling recreation theo policy.

### Lab D — File mới nhưng kết nối database vẫn dùng credential cũ

Timeline:

~~~text
10:00 Backend chấp nhận credential V1.
10:05 Secret source cập nhật V2; backend tạm chấp nhận cả V1/V2.
10:06 Pod A nhận file V2.
10:08 App A vẫn dùng connection pool được tạo từ V1.
10:10 Operator thấy Kubernetes Secret là V2 và nghĩ đã xong.
10:12 Backend muốn revoke V1.
~~~

**Nhiệm vụ:** Viết quy trình chứng minh tất cả **kết nối mới** dùng V2 trước khi thu hồi V1.

**Đáp án định hướng:** Đọc app reload events/metrics, chủ động mở kết nối mới qua chức năng được duyệt, quan sát backend auth audit, xét connection pool expiry, readiness và số replica; nếu app không reload, rolling restart có PodDisruptionBudget/maxUnavailable phù hợp. Không revoke V1 tại 10:12 chỉ vì API Secret là V2.

### Lab E — Chứng chỉ và khóa riêng phải được đọc nhất quán

Một Pod mount `tls.crt` và `tls.key` trong cùng thư mục, ứng dụng đọc cert trước, key 2 giây sau. Trong khoảng đó, một rotation diễn ra.

**Câu hỏi:**

1. Rủi ro của việc đọc hai file ở hai snapshot khác nhau là gì?
2. Kiểm chứng cert và private key khớp ra sao mà không in key?
3. Cần xem các dữ liệu nào để điều tra TLS handshake failure?
4. Có nên vô hiệu hóa certificate verification để phục vụ trong lúc lỗi không?

**Gợi ý:** Có thể ghép cert mới và key cũ gây mismatch. Thiết kế load snapshot nhất quán/retry, kiểm tra cert public key so với key theo công cụ/SDK được phê duyệt mà không xuất private key, theo dõi cert metadata/expiry/handshake, không tắt TLS verification.

### Lab F — So sánh native Secret và Secrets Store CSI

Đội có external secret provider và muốn không lưu thêm giá trị vào Kubernetes API khi không cần.

**Nhiệm vụ:**

1. Chọn direct CSI mount hay sync thành native Kubernetes Secret?
2. Nêu IAM/ServiceAccount/provider identity cần cấp tối thiểu.
3. Rotation có tự bật không? Driver/provider nào hỗ trợ?
4. Nếu app chỉ đọc file lúc startup, cần cơ chế gì?
5. Khi provider unavailable, failure mode/alert thế nào?

**Gợi ý:** Direct CSI có thể tránh tạo thêm Secret API object nếu không sync. Auto rotation cần cấu hình/driver/provider hỗ trợ và thử trên phiên bản thật; ứng dụng vẫn cần reopen hoặc rolling restart. Provider IAM và node/CSI component là một trust boundary mới.

### Lab G — Docker Compose và Swarm không có cùng bảo đảm

Cho hai tình huống:

~~~text
Compose: secret từ ./secrets/db_password.txt trên host, mount /run/secrets/db_password.
Swarm: secret được tạo thành đối tượng, cấp cho service task dưới /run/secrets/db_password.
~~~

**Câu hỏi:**

1. File gốc và disk backup của Compose cần bảo vệ thế nào?
2. Vì sao không nói Compose secret luôn được đưa tới container qua tmpfs có mã hóa như Swarm?
3. Swarm rotation thường cập nhật reference theo phiên bản mới ra sao?
4. Với cả hai, app có tự reload secret sau khi file thay không?
5. Khi service chạy non-root mà không đọc được file, cần xem gì?

**Gợi ý:** Compose file source được bind mount và chịu chính sách host; Swarm quản lý object service-level khác semantics. App vẫn cần reload hoặc recreate theo điều kiện. Kiểm tra UID/GID, mode, rootless mapping và runtime version, không `chmod 777`.

### Lab H — Podman rootless và file owner

Một container Podman chạy UID 10001, secret mount mặc định có owner UID 0 và mode `0444`. Chính sách tổ chức muốn chỉ owner app đọc file.

**Nhiệm vụ:**

1. Đề xuất `--secret name,type=mount,uid=10001,gid=10001,mode=0400` theo version hỗ trợ.
2. Phân biệt UID 10001 trong user namespace với UID ngoài host trong rootless mode.
3. Xác minh bằng `stat`/`test -r` trong lab, không in giá trị.
4. Mô tả ai có thể gọi Podman bằng cùng host user và vì sao cần bảo vệ runtime socket.
5. Thiết kế rotation theo hướng **không giả định** sửa Podman secret hiện có sẽ lập tức thay file trong mọi container/version.

**Gợi ý:** Kiểm tra mode/ownership thực tế; tách service user/trust boundary và dùng lifecycle test/recreate nếu cần. Rootless giảm đặc quyền host của engine, không bảo vệ secret khỏi process đã được cấp quyền đọc.

### Lab I — Tabletop incident lộ secret qua debug

Một sidecar debug được thêm vào Pod production, mount thư mục `/run/secrets/orders` và ghi nội dung certificate private key vào log tập trung. Cùng lúc một báo cáo “pod restarted successfully” được dùng làm bằng chứng đã xử lý.

**Nhiệm vụ:** Lập timeline và phân vai:

- Security phân loại secret và đối tượng có thể đọc log.
- Platform xác định container/pod/node nào có volume mount và RBAC/Pod edit.
- Application owner lập kế hoạch rotation/dual credential và reload.
- SRE kiểm tra runtime readiness, backend auth và rollback.
- Incident owner bảo toàn bằng chứng/audit, kiểm soát log copies và kết luận phạm vi ảnh hưởng.

**Câu hỏi:** Vì sao Pod restart không thu hồi private key đã lộ? Khi nào rotate và xóa phiên bản cũ? Cần chứng cứ nào để đóng incident?

**Đáp án:** Người xem log có thể đã sao chép key; restart không làm key bị vô hiệu. Thu hồi/rotate theo playbook, đánh giá tác động và thông báo cần thiết, kiểm tra cert mới được dùng, quyền cấp secret đã thu hẹp và logs không còn chứa secret.

## 24. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Mount file là secret an toàn tuyệt đối.” | App/process có quyền đọc vẫn có thể tiết lộ. |
| “Base64 trong Kubernetes Secret là mã hóa.” | Base64 là encoding, cần RBAC/encryption at rest/backup controls. |
| “Secret file trong container là image layer.” | Mount runtime khác bytes của image, nhưng app có thể copy nó vào layer/volume khác. |
| “Secret volume Linux mặc định nằm trên disk như PVC.” | Native K8s Secret volume trên Linux dùng tmpfs ở node; etcd/backup/provider vẫn phải bảo vệ. |
| “Tất cả container trong một Pod tự thấy mọi Secret.” | Chỉ container có mount được khai báo được cấp volume theo cấu hình, dù trust boundary Pod còn quan trọng. |
| “`readOnlyRootFilesystem` tự bảo vệ mọi mount.” | Volume có quyền riêng, read-only mount và scope phải kiểm tra. |
| “Mặc định `defaultMode` chỉ chủ ứng dụng đọc.” | Kubernetes mặc định có thể là 0644, cần giảm mode và xác minh UID/GID. |
| “Dùng `fsGroup` chắc chắn mọi CSI volume đọc được.” | Tùy driver, fsGroupPolicy, kubelet và platform; cần test. |
| “Không đọc được thì dùng root/`chmod 777`.” | Sửa ownership/mode/identity đúng scope, giữ least privilege. |
| “Chỉ cần đổi Secret API object là ứng dụng dùng bản mới.” | Kubelet propagation, app cache/FD/connection pool có thể giữ cũ. |
| “Mount file bằng `subPath` vẫn tự rotate.” | Kubernetes Secret `subPath` không nhận automatic updates. |
| “App watch inode cũ luôn thấy symlink replacement.” | Watcher có thể bỏ lỡ; cần theo dõi directory/reopen/reload hoặc restart. |
| “Secret qua env tự cập nhật khi key đổi.” | Env của process đang chạy thường không đổi; cần restart. |
| “Immutable Secret có thể sửa data khi cần.” | Phải tạo object mới và cập nhật workload. |
| “Bật CSI là tự có auto rotation.” | Feature/driver/provider version cần cấu hình; app vẫn phải reload. |
| “CSI direct mount và External Secrets controller là một.” | Một bên mount trực tiếp, bên kia có thể tạo native Secret API object. |
| “Compose secrets có cùng lưu trữ như Swarm secrets.” | Compose file source thường bind mount; Swarm service-managed secrets có semantics khác. |
| “Hậu tố `_FILE` tự được mọi chương trình hiểu.” | Là convention, app phải có code hỗ trợ. |
| “Rootless Podman tự giấu secret khỏi mọi tiến trình.” | Same host user/runtime API và app được cấp quyền vẫn có thể đọc. |
| “Bind mount read-only tự mã hóa file host.” | File gốc, backup và snapshot vẫn cần bảo vệ. |
| “Dùng `emptyDir.medium: Memory` là secret manager.” | Đó là volume tạm, không tự có IAM/rotation/audit. |
| “Vừa restart Pod là key cũ không còn giá trị.” | Credential cũ phải được revoke tại issuer/backend. |
| “Quét logs không thấy token là không có lộ.” | Có thể có bản sao trong backups, metrics, traces, crash dump hoặc actor khác. |
| “Kubernetes Pod edit vô hại nếu không có quyền get Secret.” | Quyền tạo/chỉnh workload có thể tạo cách mount Secret tùy policy; cần quản trị cả hai. |

## 25. Checklist nghiệm thu runtime file/volume secrets

- [ ] Đã phân loại secret theo chủ sở hữu, dữ liệu, quyền, TTL và hệ thống đích.
- [ ] Secret không nằm trong image layers, Dockerfile `ARG/ENV`, Git, ConfigMap hoặc OCI metadata.
- [ ] Nguồn secret manager/K8s API có IAM/RBAC tối thiểu, audit, backup và encryption at rest theo policy.
- [ ] Nếu dùng Kubernetes, Secret nằm đúng namespace và Pod chỉ tham chiếu những key cần thiết.
- [ ] `volumeMounts` chỉ có ở container cần dùng; không cấp cho debug/sidecar ngoài mục đích.
- [ ] Mount vào thư mục chuyên biệt, không đè `/app`, `/etc` hoặc dữ liệu không liên quan.
- [ ] Mount read-only, file mode/UID/GID và quyền thư mục cha được đo trên node/runtime thực.
- [ ] Ứng dụng chạy non-root khi phù hợp, không cần `privileged`, hostPath hoặc chmod rộng.
- [ ] `fsGroup`/CSI fsGroupPolicy đã được xác minh theo driver, không suy đoán từ YAML.
- [ ] Runtime ENV nếu có chỉ chứa đường dẫn file; app thật sự hỗ trợ contract `*_FILE`.
- [ ] App fail closed khi secret không tồn tại, sai định dạng, rỗng hoặc không đọc được.
- [ ] Đã kiểm tra Secret volume updates theo eventual consistency và định nghĩa SLO phù hợp.
- [ ] Không dùng `subPath` nếu cần tự cập nhật nội dung Secret volume; hoặc có Pod recreation plan.
- [ ] File watcher/reopen và connection pool/TLS context reload được thử bằng token/cert giả.
- [ ] Khi dùng immutable Secrets, có versioned object/rollout và kế hoạch retire.
- [ ] Khi dùng CSI, driver/provider/auth/rotation flags và SecretProviderClass được kiểm tra theo version.
- [ ] Khi sync external secret thành native Secret, đánh giá thêm bản sao tại Kubernetes API/etcd.
- [ ] Docker Compose file source được bảo vệ trên host; không suy diễn semantics Swarm.
- [ ] Docker Swarm service secrets có version/rotation và service update được kiểm thử.
- [ ] Podman secrets có mode/UID/GID và rootless user namespace mapping đã được xác minh.
- [ ] TLS certificate và key được thay như một cặp logic, có expiry alert và reload test.
- [ ] Secret không bị copy ra volume bền vững, cache, crash dump, logs, trace, metrics hoặc ticket.
- [ ] RBAC `get/list/watch Secrets` và quyền tạo/chỉnh Pod đều được đánh giá.
- [ ] Node/Pod security, egress policies và quyền exec/debug bảo vệ workload có secret.
- [ ] Monitoring nhìn thấy lỗi mount, permission, rotation, auth và certificate expiry **mà không in giá trị**.
- [ ] Có kế hoạch dual credential/grace period hoặc rollout thay thế bảo đảm availability theo yêu cầu.
- [ ] Có runbook revoke/rotate, containment, audit, rollback và bảo toàn bằng chứng khi lộ.
- [ ] Bài thử nghiệm trên lab dùng secret giả, không can thiệp credential thật hay host production.

## 26. Tổng kết

**Cấp bí mật lúc chạy qua tệp và volume** là cách tách secret khỏi image và nhiều rủi ro của `ARG`/`ENV` trong Dockerfile. Nhưng cơ chế này chỉ có giá trị khi đi kèm với **nguồn secret có IAM/RBAC, mount đúng scope, UID/GID/mode tối thiểu, ứng dụng đọc file đúng contract, rotation/reload đáng tin và khả năng revoke khi sự cố**.

Với **Kubernetes**, native Secret volumes trên Linux có cơ chế tmpfs và cập nhật theo eventual consistency, trong khi `subPath` và environment variables có các giới hạn cập nhật khác. Với **Secrets Store CSI Driver**, external provider/identity/rotation là các thành phần phải kiểm tra theo phiên bản. Với **Docker Compose**, secret từ file host dùng cơ chế bind mount khác với **Docker Swarm** service secrets. **Podman** hỗ trợ runtime secret mounts nhưng quyền và rotation phụ thuộc runtime/version. Không được áp một lời hứa bảo mật/vòng đời của một nền tảng cho nền tảng khác.

Trong **DEVSECOPS_CONTAINER_SECURITY**, câu hỏi quan trọng không dừng ở “file `/run/secrets/db-password` đã tồn tại chưa?”, mà là: **“Ai có quyền cấp và đọc nó, nó nằm ở đâu trước/sau khi mount, ứng dụng đã dùng phiên bản nào, nếu rotate hoặc lộ thì chúng ta chứng minh và thu hồi ra sao?”**

## Tài liệu tham khảo chính thức

1. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): đối tượng Secret, base64, tmpfs mount, quyền truy cập, eventual updates, `subPath` và immutable Secrets.
2. [Kubernetes — Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/): `items`, `defaultMode`, volume mounts và quyền file.
3. [Kubernetes — Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): RBAC, encryption at rest và các rủi ro từ quyền tạo Pod.
4. [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `fsGroup` và giới hạn đặc quyền.
5. [Kubernetes — Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/): projected volume từ nhiều nguồn, service account token và semantics mount.
6. [Secrets Store CSI Driver — Introduction](https://secrets-store-csi-driver.sigs.k8s.io/introduction): direct mount external secrets, providers và phạm vi tính năng.
7. [Secrets Store CSI Driver — Usage](https://secrets-store-csi-driver.sigs.k8s.io/getting-started/usage.html): `SecretProviderClass`, CSI volume và tùy chọn sync.
8. [Secrets Store CSI Driver — Auto Rotation](https://secrets-store-csi-driver.sigs.k8s.io/topics/secret-auto-rotation): điều kiện, phiên bản và hạn chế rotation.
9. [Docker Compose — Manage secrets securely](https://docs.docker.com/compose/how-tos/use-secrets/): secret file mounts, phân quyền theo service, khác biệt runtime/build-time.
10. [Docker — Manage sensitive data with Docker secrets](https://docs.docker.com/engine/swarm/secrets/): Swarm secrets, service tasks, management và rotation.
11. [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host file mounts và quyền filesystem.
12. [Podman — podman-run](https://docs.podman.io/en/latest/markdown/podman-run.1.html): `--secret`, mount/env, uid/gid/mode và runtime semantics.
13. [Podman — podman-secret-create](https://docs.podman.io/en/latest/markdown/podman-secret-create.1.html): secret creation/storage drivers.
14. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): quản trị dữ liệu nhạy cảm trong container security.

> **Lưu ý áp dụng:** Các flag, file permission, volume driver, `fsGroup`, cập nhật Secret, CSI auto rotation và cơ chế rootless thay đổi theo OS, Kubernetes/kubelet, CSI provider, Docker/Compose/Swarm và Podman version. Mọi lệnh thay đổi Secret trên hệ thống thật phải được duyệt và có kế hoạch rollback, thu hồi, theo dõi. Ví dụ bài học chỉ dùng placeholder hoặc secret giả, tuyệt đối không in/commit credential production.
