# Bảo vệ cấu hình, chứng thư và thư mục dữ liệu runtime

> **Bối cảnh mô-đun:** Bài học thuộc chương **Bảo vệ host** của **DEVSECOPS_CONTAINER_SECURITY**. Mô-đun hướng đến bảo mật container xuyên suốt quá trình thiết kế và build image, quét lỗ hổng, tạo SBOM, bảo vệ registry, giới hạn đặc quyền Linux, quản lý secrets, áp dụng chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Ở đây, đối tượng cần bảo vệ là **các file cấu hình, danh tính mật mã và trạng thái runtime nằm trên host**, tức những tài sản có thể ảnh hưởng tới nhiều workload cùng lúc.

Quét CVE và ký image giúp kiểm soát artifact trước khi triển khai, nhưng không bảo đảm một node an toàn nếu người không được phép sửa file cấu hình container runtime, đọc khóa riêng của kubelet hoặc truy cập socket quản trị. Khi đó, kẻ tấn công có thể thay đổi cách node vận hành hoặc sử dụng danh tính được cấp cho node mà không cần thay đổi image ứng dụng. **Tính toàn vẹn của cấu hình, tính bí mật của private key và quyền truy cập runtime data là ba mục tiêu liên quan nhưng không thể dùng một biện pháp duy nhất để giải quyết.**

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện các nhóm cấu hình, chứng thư/khóa và thư mục runtime quan trọng trên Linux host chạy container hoặc Kubernetes.
2. Phân biệt **certificate**, **private key**, **CA trust store**, **kubeconfig**, **service-account token**, **runtime socket**, **snapshot/backup** và hệ quả khi từng loại bị lộ hoặc bị thay đổi.
3. Đánh giá quyền sở hữu, mode, ACL, user/group, đường dẫn cha, mount và chính sách MAC trước khi đề xuất hardening.
4. Thiết kế kiểm soát toàn vẹn cấu hình, vòng đời TLS/PKI, hạn chế truy cập socket/runtime data, bảo vệ bản sao lưu và phát hiện drift.
5. Thực hiện kiểm kê **chỉ đọc** trên host lab; xử lý tình huống giả định về khóa riêng bị lộ, cấu hình runtime bị sửa hoặc runtime directory có quyền quá rộng.
6. Lập kế hoạch phục hồi dựa trên **danh tính bị ảnh hưởng + cấu hình bị thay + workload/dữ liệu liên quan**, không chỉ sửa chmod hoặc restart daemon.

## 2. Tại sao tài sản trên host nguy hiểm hơn một file cấu hình thông thường?

Trên Kubernetes worker, một ứng dụng chạy trong Pod phụ thuộc vào kernel, kubelet, container runtime, CNI, CSI, node identity và hệ thống chứng thư của host. Các đường dẫn host có thể được mount vào Pod đặc quyền hoặc được đọc bởi các dịch vụ có quyền cao.

~~~mermaid
flowchart TB
    S["Source / Dockerfile / SBOM / CI"] --> R["Registry: image + provenance"]
    R --> K["Kubernetes API / Deployment"]
    K --> L["Kubelet trên worker"]
    L --> C["Container runtime / CRI"]
    C --> P["Pod và container"]
    X["Cấu hình host"] --> L
    X --> C
    I["CA, cert, private key, kubeconfig"] --> L
    I --> C
    D["Runtime data, volume mounts, logs, sockets"] --> C
    D --> P
    M["Audit / IAM / giám sát"] -. "Bằng chứng" .-> X
    M -. "Bằng chứng" .-> I
    M -. "Bằng chứng" .-> D
~~~

**Một thay đổi sai ở tầng host** có thể ảnh hưởng nhiều image/Pod cùng node; **một private key bị lộ** có thể cho phép kẻ tấn công chứng thực là một danh tính được tin tùy phạm vi chứng thư; **một runtime socket bị lạm dụng** có thể cho phép điều khiển các container trên node theo quyền daemon. Ngược lại, quyền truy cập một đường dẫn không tự chứng minh kẻ tấn công đã chiếm toàn bộ cluster: phải kiểm tra **quyền thực tế, cấu hình bảo vệ và chứng cứ hành động**.

### 2.1. Ba mục tiêu bảo mật khác nhau

| Nhóm tài sản | Thuộc tính ưu tiên | Ví dụ sự cố | Cần xác minh |
|---|---|---|---|
| **Cấu hình** | **Integrity**: chỉ người/quy trình được phép sửa | File cấu hình runtime thay registry endpoint, policy hay chế độ debug | Actor thay đổi, diff, baseline, trạng thái daemon sau reload |
| **Chứng thư và khóa** | **Confidentiality của private key**, integrity của trust roots, availability của PKI | Private key bị tải ra ngoài, CA không tin cậy bị thêm vào store | Vai trò chứng thư, thời hạn, scope, nơi khóa được lưu, đường thu hồi |
| **Runtime directories/socket** | Integrity, confidentiality và availability tùy nội dung | Container khác đọc file secret được mount, xóa image cache, truy cập runtime API | UID/GID, ACL, mount, service owner, phạm vi daemon, log truy cập |

Phân biệt **mất bí mật** với **mất toàn vẹn**: public certificate thường được thiết kế để công bố, nhưng thay **certificate/CA trust store** mà không kiểm soát có thể làm dịch vụ tin sai danh tính. Ngược lại, private key có thể bị sao chép mà không thay đổi nội dung file; kiểm tra checksum file không phát hiện chắc chắn hành vi đọc trộm.

## 3. Bản đồ tài sản: những đường dẫn cần biết

Các vị trí dưới đây là **ví dụ thường gặp**, không phải tiêu chuẩn đường dẫn cố định cho mọi distro, kubeadm, K3s, RKE2, OpenShift, cloud managed Kubernetes hoặc runtime. Cần lấy đường dẫn thực từ **config của dịch vụ, unit/arguments, tài liệu nhà cung cấp và trạng thái node**, không tự kết luận file vắng mặt là lỗi.

| Tài sản | Đường dẫn hoặc nhóm đường dẫn ví dụ | Ý nghĩa bảo mật |
|---|---|---|
| Cấu hình Docker Engine | `/etc/docker/daemon.json`, file service/drop-in | Điều chỉnh daemon, endpoint, logging, registry và network theo khả năng phiên bản |
| Cấu hình containerd | `/etc/containerd/config.toml` và cấu hình liên quan | Snapshotter, plugin, registry, CRI/runtime và chính sách daemon |
| Cấu hình CRI-O | `/etc/crio/crio.conf`, `/etc/crio/crio.conf.d/` | Cấu hình OCI runtime, storage và registry |
| Cấu hình kubelet | `/var/lib/kubelet/config.yaml`, kubelet flags/unit, kubeconfig | Node identity, quản lý Pod, authn/authz và runtime endpoint |
| PKI/control plane kubeadm | `/etc/kubernetes/pki/` và kubeconfig trong `/etc/kubernetes/` | CA, chứng thư dịch vụ và client; nhạy cảm theo vai trò node |
| Kubelet client/server PKI | Thường `/var/lib/kubelet/pki/` | Khóa và chứng thư node; một số chứng thư có cơ chế rotation |
| Kubelet runtime state | Thường `/var/lib/kubelet/` và các thư mục con | Trạng thái Pod, cấu hình volume, đường mount và dữ liệu có thể nhạy cảm |
| Container runtime state | Ví dụ `/var/lib/containerd/`, `/run/containerd/` | Image/content store, snapshots, metadata, trạng thái runtime |
| Docker state (nếu dùng Docker) | Ví dụ `/var/lib/docker/`, `/run/docker.sock` hoặc `/var/run/docker.sock` | Image/layer/volume metadata và API socket của daemon |
| CRI-O storage/runtime | Thường `/var/lib/containers/storage/`, `/run/crio/` | Storage, overlay và trạng thái container theo cấu hình |
| Container/POD logs | Ví dụ `/var/log/pods/`, `/var/log/containers/` | Log có thể chứa token, thông tin cá nhân hoặc dữ liệu điều tra |
| Etcd data/control plane | Đường dẫn do etcd cấu hình, thường `/var/lib/etcd/` trong môi trường kubeadm | Có thể chứa trạng thái Kubernetes và Secret; mức nhạy cảm rất cao |
| CA hệ thống | Ví dụ `/etc/ssl/certs/` hoặc trust store theo distro | Nơi hệ thống quyết định CA nào được tin; thay đổi trust anchor rất nhạy cảm |
| Backup/snapshot | Theo hệ thống backup, volume, object store | Có thể sao chép toàn bộ key/config/state ra khỏi node và tồn tại lâu hơn node |

**Chú ý Docker và Kubernetes:** Kubernetes hiện đại thường dùng CRI runtime như containerd hoặc CRI-O; không giả định Docker Engine được kubelet dùng trực tiếp. Một host cài Docker cho workload khác vẫn có Docker state/socket riêng cần bảo vệ. Trên managed Kubernetes, nhà cung cấp có thể quản lý một phần thư mục và đường cập nhật theo mô hình **shared responsibility**.

### 3.1. Phân loại theo nhạy cảm, không theo phần mở rộng

| Nội dung | Có bí mật không? | Kiểm soát trọng tâm |
|---|---|---|
| CA certificate công khai | **Thường không bí mật** | Integrity, nguồn CA tin cậy, cơ chế update/revoke |
| Server/client certificate công khai | **Thường không bí mật** | Authenticity, thời hạn, SAN/EKU/chain, mapping danh tính |
| Private key `.key` hoặc key trong file `.pem` | **Có** | Chặn đọc trái phép, không log/backup công khai, rotation khi lộ |
| Kubeconfig | **Tùy nội dung**: có thể chứa client key/token, hoặc cấu hình exec auth plugin | Xem như nhạy cảm cho đến khi phân tích; bảo vệ cả integrity |
| File cấu hình CRI/Docker/Kubelet | **Nhạy cảm về integrity**; đôi khi có credential | Chỉ admin/automation hợp lệ sửa; phát hiện drift; bảo vệ secret tách riêng |
| Runtime socket | Không nhất thiết chứa secret ở file | Ai có quyền **kết nối socket** có thể nhận quyền API mạnh |
| Snapshot etcd / backup host | **Có thể chứa secrets, token, state** | Mã hóa, quyền đọc, retention, restore test, audit |
| Log host/Pod | Tùy dữ liệu được log | Privacy, ACL, retention, redaction và bảo vệ chứng cứ |

Một file `.pem` có thể chứa **certificate, private key, chain hoặc nhiều đối tượng**. Không dùng regex tên file để kết luận an toàn, và **không in nội dung file nghi là private key ra log/terminal chia sẻ**.

## 4. Mô hình đe dọa: kẻ tấn công chạm tới host bằng đường nào?

Giả sử dịch vụ `orders-api` chạy trong Pod theo image digest đã được duyệt, nhưng nhóm quản trị node dùng một công cụ tự động hóa với tài khoản có quyền sửa cấu hình runtime.

### 4.1. Các tác nhân và tiền điều kiện

- **Tiến trình trong Pod bị chiếm:** Thông thường chỉ có quyền container được cấp. Mức ảnh hưởng host phụ thuộc mount, capabilities, user namespace, service account và lỗ hổng runtime/kernel.
- **Tài khoản host bị chiếm:** Có thể sửa file, thay dịch vụ hoặc đọc key theo scope UID/GID/sudo/polkit thực tế.
- **Tài khoản tự động hóa/CI:** Nếu token hoặc agent quyền cao bị lộ, có thể đẩy cấu hình không được duyệt ra nhiều node.
- **Thành phần cung ứng bị xâm nhập:** OS image, package repo, driver, node bootstrap hoặc bản cập nhật runtime có thể phân phối thay đổi ngoài mong đợi.
- **Người nội bộ có quyền quá mức:** Dùng quyền hợp lệ để truy cập dữ liệu hoặc tạo cấu hình sai; audit phải theo dõi cả thay đổi có quyền.

### 4.2. Chuỗi tấn công khái niệm

~~~mermaid
flowchart TD
    A["Credential hoặc workload bị chiếm"] --> B{"Tài sản host nào bị tiếp cận?"}
    B --> C["Config / service unit"]
    B --> D["Private key / kubeconfig / token"]
    B --> E["Runtime socket hoặc state directory"]
    C --> F["Thay daemon behavior / trust / logging"]
    D --> G["Giả danh identity theo quyền credential"]
    E --> H["Đọc / sửa / điều khiển qua quyền daemon"]
    F --> I["Ảnh hưởng nhiều workload hoặc mất bằng chứng"]
    G --> I
    H --> I
    J["File ACL + MAC + IAM + admission + audit"] -. "Kiểm soát ranh giới" .-> B
    K["Baseline + cert rotation + immutable rollout"] -. "Giảm tác động" .-> I
~~~

Đây là **sơ đồ để đặt kiểm soát**, không phải hướng dẫn xâm nhập. Không phải mọi quyền đọc runtime state đều cho phép điều khiển container; việc sử dụng credential phụ thuộc **mục đích và scope** chứng thư/token; mọi giả thuyết phải dựa vào bằng chứng.

### 4.3. Threat statements đủ cụ thể

| ID | Điều kiện | Sự cố có thể xảy ra | Hậu quả | Điểm kiểm soát |
|---|---|---|---|---|
| HP-01 | Automation có quyền sửa config runtime trên nhiều node | File config thay endpoint registry/daemon setting ngoài change ticket | Thay hành vi phân phối image, giảm bảo mật hoặc gián đoạn node | Review cấu hình, quyền ghi tối thiểu, signed rollout, drift alert |
| HP-02 | File chứa client private key bị đọc trái phép | Kẻ tấn công lấy key và chứng thư client tương ứng | Giả mạo danh tính cho đến khi key/cert hết hiệu lực hoặc bị thu hồi nếu hệ thống chấp nhận | DAC/ACL, key storage, rotation, audit chứng thực |
| HP-03 | Pod được mount runtime socket host và có quyền kết nối | Mã trong Pod gọi API runtime theo quyền daemon | Điều khiển container, ảnh hưởng workload/node | Chặn hostPath/socket, tách workload quản trị, RBAC/admission |
| HP-04 | Backup `/var/lib/kubelet` hoặc etcd được lưu trong bucket công khai | Dữ liệu/credential bị sao chép qua kênh backup | Lộ state, Secret và metadata ngoài thời gian sống của Pod | Phân loại backup, encryption, IAM, retention và audit |
| HP-05 | Thư mục log hoặc file cấu hình bị sửa bởi group quá rộng | Audit bị xóa/sửa, cấu hình bị thay | Mất khả năng điều tra hoặc integrity | Restrict ownership, chuyển log ra nơi độc lập, phát hiện drift |
| HP-06 | Node không được cập nhật chứng thư đúng vòng đời | Certificate hết hạn hoặc key cũ vẫn được dùng | Node mất kết nối hoặc danh tính cũ còn giá trị | Giám sát expiry, quy trình rotation và thay node |

## 5. Phân biệt ba đối tượng PKI: certificate, private key và trust anchor

### 5.1. Certificate không phải secret, private key mới là bí mật

Một chứng thư X.509 thường chứa thông tin danh tính, public key, issuer, thời hạn, extension và chữ ký của bên phát hành. Nó **không chứa private key tương ứng** nếu chỉ là certificate thuần. Private key được dùng để chứng minh quyền kiểm soát danh tính hoặc tạo chữ ký; việc private key bị lộ là sự cố nghiêm trọng ngay cả khi certificate vẫn còn hợp lệ về thời hạn.

~~~text
Trust root CA (được cấu hình tin cậy)
       |
       +-- Certificate của dịch vụ / kubelet / client
               |
               +-- Public key: có thể công bố
               +-- Private key: phải hạn chế đọc và sao chép
~~~

**Mối liên hệ thực tế:** Trong TLS, phía xác thực kiểm tra chain, thời hạn, mục đích sử dụng, tên/định danh (ví dụ SAN) và các chính sách liên quan. Một certificate “chưa hết hạn” hoặc “được ký bằng CA hợp lệ” **không tự đủ** nếu danh tính, EKU, revocation/policy hoặc peer verification không đúng.

### 5.2. Những loại certificate thường liên quan đến Kubernetes

| Loại | Bên sử dụng | Rủi ro nếu key bị lộ | Lưu ý vận hành |
|---|---|---|---|
| Kubernetes API serving certificate | API server chứng minh danh tính trước client | Có thể giả dạng server trong điều kiện mạng/trust phù hợp | Kiểm tra SAN, issuer, trust bundle, rotation, API endpoint |
| Kubelet client certificate | Kubelet chứng thực khi gọi API server | Có thể giả dạng node identity nếu hệ thống chấp nhận và điều kiện khác thỏa | Scope node, Node authorizer/RBAC, cert rotation |
| Kubelet serving certificate | Kubelet phục vụ kết nối inbound | Có thể giả dạng kubelet server tùy người tin và đường mạng | Kiểm tra phương pháp ký/phê duyệt, SAN, thời hạn |
| Etcd peer/server/client certificates | Bảo vệ giao tiếp và danh tính đối với etcd | Giả mạo peer/client theo quyền đã cấp | Phân vai PKI, giới hạn mạng, bảo vệ data/snapshot |
| Control-plane client certificate | Component hoặc admin chứng thực tới API | Rủi ro rất cao nếu có quyền quản trị | Chỉ trên node/vị trí cần thiết, cẩn thận với kubeconfig admin |
| Registry/mTLS certificate | TLS tới registry hoặc máy khách quản trị | Mất trust identity hoặc lỗi kết nối tới nguồn image | Kiểm chứng registry CA và không tắt TLS verify |

**Điều không được suy đoán:** Mọi file certificate đều cấp cùng quyền. Quyền thực tế của danh tính thường còn phụ thuộc Kubernetes authorizer, RBAC, Node authorizer, admission, mạng và cấu hình dịch vụ đích.

### 5.3. Kubeconfig có thể nguy hiểm vì hai lý do

Kubeconfig không chỉ lưu địa chỉ cluster. Nó có thể bao gồm:

- Client certificate và **client private key** được nhúng bằng dữ liệu base64 hoặc đường dẫn tới file.
- Bearer token, credential plugin hoặc lệnh `exec` để lấy credential.
- CA bundle và cấu hình context/user/cluster.

Nếu kubeconfig bị **đọc trộm**, kẻ tấn công có thể dùng credential chứa bên trong hoặc theo đường dẫn truy cập tương ứng. Nếu kubeconfig bị **sửa trái phép**, nó có thể làm người dùng/công cụ kết nối tới endpoint không đúng hoặc sử dụng authentication plugin không mong muốn. Do đó cần bảo vệ **confidentiality và integrity**, đồng thời không chạy một kubeconfig không tin cậy như dữ liệu đầu vào vô hại.

Một số kubeconfig chỉ chứa đường dẫn tới certificate/key có thể không dùng được khi bị copy sang máy khác nếu các file đó không bị lộ. Việc đánh giá phải đọc **cấu trúc và nguồn credential**, không tự đồng nhất mọi kubeconfig với “admin key”.

### 5.4. CA trust store: thường công khai nhưng thay đổi là nhạy cảm

CA root certificate không cần giữ bí mật như private key. Rủi ro chính là **thêm hoặc thay trust anchor không được phép** khiến client tin danh tính sai. Đường phân phối CA phải được kiểm soát bằng quản lý cấu hình, chữ ký/nguồn package đáng tin, quyền sửa và kiểm toán.

Không coi file có mode `0644` trong CA trust store là lỗi bảo mật chỉ vì mọi người đọc được. Trọng tâm là **ai có quyền thêm/sửa/xóa** file và liệu dịch vụ có tải lại trust store đúng quy trình.

## 6. Quyền file/thư mục: thiết kế theo principal và thao tác

### 6.1. DAC là lớp đầu tiên, không phải lớp duy nhất

Kernel Linux dùng UID/GID, ownership, mode và ACL để xét quyền truy cập; LSM như AppArmor/SELinux, mount flags, user namespace và capabilities có thể làm thay đổi kết quả. Một file root-owned `0600` thường chỉ root có thể đọc theo DAC cơ bản, nhưng root/capability được cấp quyền rộng hoặc policy đặc biệt có thể vượt qua rào cản đó.

**Quyền thư mục quan trọng không kém quyền file:** Muốn tra cứu `/etc/kubernetes/pki/client.key`, tiến trình cần quyền traverse (`x`) trên các thư mục tổ tiên. Muốn thay thế/xóa entry, quyền đối với thư mục cha cũng có vai trò; file mode chỉ đọc không tự bảo đảm file không bị thay.

### 6.2. Không có một mode áp dụng cho mọi file

| Tài sản | Kiểm soát quyền mong muốn | Ví dụ định hướng, không phải mệnh lệnh toàn cục |
|---|---|---|
| Private key host/server/client | Chỉ tiến trình/danh tính cần khóa được đọc; chặn group/others không cần | `0600` owner đúng hoặc `0640` với nhóm dịch vụ có kiểm soát, nếu thực sự cần |
| Public certificate | Có thể cho đọc rộng, chỉ người quản trị được thay | Thường `0644`, nhưng integrity path quan trọng hơn bí mật |
| Kubeconfig nhúng credential | Giới hạn cả quyền đọc và sửa; không đưa vào home/shared workspace thiếu kiểm soát | Mode hạn chế tùy sản phẩm, chủ sở hữu là daemon/admin phù hợp |
| Config runtime | Chỉ admin/provisioning được sửa; daemon đọc nếu cần | Root-owned, group/other không có quyền ghi; xem secret bên trong |
| Thư mục runtime state | Chỉ runtime/kubelet/agent phù hợp có quyền thao tác | Owner/group theo vendor, không mở `0777` để sửa lỗi |
| Unix runtime socket | Chỉ kubelet hoặc nhóm quản trị thực sự cần kết nối | Owner/group/mode được kiểm soát; không cấp nhóm rộng cho app |
| Log/audit | Daemon ghi, người điều tra đọc theo phân quyền | Tránh ghi bởi workload; chuyển log sang hệ thống có quyền độc lập |
| Backup/snapshot | Chỉ job backup và người khôi phục được phép | Mã hóa và IAM song song với quyền file/object |

**Chống “sửa nhanh” nguy hiểm:** Không chạy `chmod -R 777` hoặc `chown -R root:root` lên `/var/lib/kubelet`, `/var/lib/containerd`, `/var/lib/docker` hay `/var/lib/etcd`. Những cây này có file, socket, mountpoint, UID/GID được runtime quản lý, volume dữ liệu và trạng thái cần thiết; thay toàn bộ quyền có thể gây lỗi dịch vụ, mất dữ liệu hoặc mở quyền thừa.

### 6.3. Nhóm truy cập runtime socket là nhóm quyền cao

Một Unix socket thường có đường dẫn trong `/run`. Việc socket **không mở TCP port** không khiến nó an toàn nếu một user/Pod có thể đọc/ghi socket qua filesystem và gửi request tới daemon. Với **Docker Engine rootful**, quyền điều khiển Docker daemon nhìn chung là quyền rất mạnh đối với host; thành viên nhóm có thể dùng socket thường không phải “user giới hạn” chỉ vì không dùng `sudo`.

Với kubelet/CRI runtime, quyền tới socket cũng cần đánh giá theo API và daemon thực tế. Chặn hostPath mount socket cho workload thông thường; nếu một node agent thực sự cần, cấp riêng namespace/identity, chỉ node phù hợp, có review, log và policy.

## 7. Thư mục runtime: không đồng nhất mọi thư mục thành “cache”

### 7.1. Những loại dữ liệu thường có trên host

| Phần dữ liệu | Ví dụ | Rủi ro | Lưu ý khôi phục |
|---|---|---|---|
| Content store, image layers | Runtime storage theo cấu hình | Có thể lộ code/artifact private; thay nội dung trái quy trình gây lỗi integrity | Không chỉnh tay; dùng công cụ/runtime và quy trình rebuild |
| Metadata runtime | Container ID, snapshots, runtime state | Mất đồng bộ nếu sửa/xóa ngoài daemon | Thường thay node sạch an toàn hơn “repair” ngẫu hứng |
| Kubelet Pod directories | `/var/lib/kubelet/pods/...` | Có thể có volume mounts, config/secret được trình bày tới Pod | Không backup/copy bừa; cần đánh giá thông tin nhạy cảm |
| CSI/volume mounts | Theo plugin, PVC, device | Chứa dữ liệu ứng dụng; ACL/quyền mount nhạy cảm | Phân biệt data volume với state tái tạo được |
| Runtime sockets | `/run/...sock` | Có thể điều khiển daemon theo quyền được cấp | Tái tạo khi dịch vụ chạy; không coi là file backup |
| PID/state tạm | `/run`, `/tmp` tùy dịch vụ | Lộ thông tin hoặc tấn công qua đường dẫn tạm | Kiểm soát quyền, lifetime và mount flags |
| Container/POD logs | `/var/log/pods`, `/var/log/containers` | Có thể chứa secrets/token và thông tin điều tra | Log rotation/retention, sao lưu và redaction |
| Etcd data/snapshot | Control plane datastore | Có thể chứa Kubernetes Secret và tài nguyên cluster | Backup/restore có kiểm thử, encryption và truy cập rất hạn chế |

**Không xóa thủ công runtime state để “dọn rác”** khi daemon/kubelet còn chạy. Registry/image garbage collection, pruning và xóa container cần thực hiện bằng công cụ được nhà cung cấp hỗ trợ, có hiểu biết về workload, volume và quyền phục hồi.

### 7.2. Secret volume và thông tin nhạy cảm trong kubelet data

Kubernetes Secret được trình bày cho Pod bằng volume theo cơ chế của kubelet; trên Linux, dữ liệu Secret volume thường được giữ trên filesystem bộ nhớ (ví dụ tmpfs), giảm nguy cơ ghi dữ liệu nguyên bản xuống storage thông thường. Tuy nhiên:

- Secret vẫn có thể bị đọc bởi **process trong Pod được phép**, hoặc chủ thể có quyền host tương ứng.
- Pod logs, core dump, tracing, file tạm hoặc backup thiếu kiểm soát có thể làm secret xuất hiện ở nơi khác.
- Kubelet data directory và mount namespace có thể tạo các đường dẫn khác với đường dẫn trong container.
- Khác biệt storage, runtime và phiên bản cần được kiểm chứng; không coi tất cả dữ liệu dưới `/var/lib/kubelet` đều vô hại hoặc đều là Secret.

Không nên backup toàn bộ cây kubelet một cách mù quáng rồi sao chép lên object store hoặc máy cá nhân. Backup phải phân loại **cái cần khôi phục**, loại bỏ dữ liệu có thể tái tạo và mã hóa/giới hạn dữ liệu nhạy cảm thật sự phải giữ.

### 7.3. Đường dẫn `/run` có tính tạm thời

Trên nhiều distro, `/run` là tmpfs hoặc filesystem runtime được tạo lại khi boot. Symlink `/var/run` có thể trỏ tới `/run`. Socket, PID, lock và trạng thái ngắn hạn thường nằm tại đây.

- Không đặt private key bền vững trong thư mục tạm không có cơ chế quản lý vòng đời.
- Không backup Unix socket như một artifact có thể “khôi phục” để daemon hoạt động.
- Không thay quyền `/run` hoặc các thư mục con trên diện rộng; dùng cơ chế service manager/runtime để tạo đường dẫn đúng chủ sở hữu.
- Để điều tra, lưu **metadata/log** theo playbook; thay đổi file đang sống có thể làm mất chứng cứ hoặc gây race condition.

### 7.4. Etcd và dữ liệu control plane

Trên các cluster tự quản lý dùng etcd, dữ liệu có thể chứa nhiều tài nguyên Kubernetes và những Secret lưu qua API. **Encryption at rest** cho các loại tài nguyên được cấu hình phải được đánh giá riêng; không mặc định etcd data/snapshot đã được mã hóa chỉ vì API dùng TLS.

Cần phân biệt:

1. TLS bảo vệ **kết nối** tới etcd/API.
2. Encryption at rest bảo vệ **dữ liệu lưu** khi được bật và quản lý đúng.
3. Snapshot/backup có thể là một bản sao chứa dữ liệu nhạy cảm, phải được bảo vệ bằng IAM, encryption, key management và retention.
4. Quyền file của etcd data và snapshot chỉ là **một lớp**; quyền cloud/storage và khả năng giải mã cũng quyết định mức an toàn.

Không thực hành dump/snapshot etcd production trong bài lab nếu không có quyền, phương án bảo vệ dữ liệu và playbook chính thức.

## 8. Quản lý cấu hình: bảo đảm integrity từ nguồn đến tiến trình

### 8.1. Cấu hình nên có “source of truth” rõ ràng

Một thay đổi trong `containerd`, `kubelet` hay cấu hình registry có thể đến từ:

- Image node được build và ký/phê duyệt.
- Hệ thống quản lý cấu hình (ví dụ IaC, GitOps cho phần phù hợp, automation).
- API quản trị hệ điều hành/chức năng cloud.
- Tác vụ sửa tay qua SSH/console.
- Package update hoặc bootstrap script.

**Nguồn cấu hình được duyệt** cần version, người phê duyệt, nguyên nhân thay đổi, phạm vi node, thời điểm rollout và cách rollback. Không đủ chỉ lưu file `config.toml` vào Git nếu node có thể bị sửa thủ công và không có detection/reconciliation.

### 8.2. Những thay đổi có rủi ro cao

| Nhóm thiết lập | Thay đổi đáng điều tra | Vì sao |
|---|---|---|
| Docker/runtime API endpoints | Bật listener từ xa hoặc thay quyền Unix socket | Có thể mở đường quản trị daemon |
| Registry trust/transport | Thêm registry không tin, bỏ yêu cầu TLS verify, đổi mirror không được duyệt | Artifact có thể tới từ nguồn không kỳ vọng |
| Kubelet authentication/authorization | Bật anonymous/giảm kiểm soát truy cập theo cách sai | Mở quyền tới chức năng node |
| Logging/audit | Tắt audit, đổi level/đích log hoặc giảm retention | Mất dấu vết để điều tra |
| Runtime isolation | Thay seccomp/cgroup/LSM, cho phép privilege rộng | Giảm ranh giới giữa workload và host |
| PKI/CA | Thêm trust anchor hoặc đổi file certificate/key ngoài quy trình | Thay chuỗi tin cậy và danh tính |
| Volume/storage | Thay đường dẫn data root, mount hoặc permission | Mất integrity/availability dữ liệu |

Không mặc định thay đổi nào trong bảng cũng là độc hại; một migration hợp lệ vẫn có thể cần đổi endpoint hay cert. **Hợp lệ** phải được chứng minh bằng change ticket, người phê duyệt, provenance và kiểm tra sau triển khai.

### 8.3. Hardening cấu hình bằng nhiều lớp

1. Chỉ service/admin/automation được cấp quyền chính xác mới sửa file.
2. Hạn chế sửa trên node: ưu tiên image-based rollout/immutable node khi nền tảng hỗ trợ.
3. Quản lý cấu hình dưới version control và có review; **không commit private key/token**.
4. Ghi nhận checksum hoặc hash của phần cấu hình không chứa secret từ nguồn tin cậy; phát hiện thay đổi không khớp baseline.
5. Theo dõi file integrity events, systemd unit/drop-in changes và hành vi reload/restart service.
6. Gắn kết quả với số version runtime, OS image, node pool và ticket thay đổi.
7. Kiểm thử tương thích và khả năng rollback trước khi áp rộng trên cluster.

**Giới hạn của checksum:** Một file bị thay rồi được trả về trạng thái cũ giữa hai kỳ quét có thể không được phát hiện; đồng thời file private key bị đọc trộm sẽ không đổi hash. Cần kết hợp audit, IAM, phiên truy cập và runtime telemetry.

## 9. Vòng đời chứng thư: cấp phát, lưu, kiểm tra, gia hạn và thu hồi

### 9.1. Quy trình TLS/PKI đầy đủ

~~~mermaid
flowchart LR
    A["Danh tính + scope + policy"] --> B["Tạo key an toàn"]
    B --> C["CSR / cấp chứng thư"]
    C --> D["Phân phối tới đúng host/daemon"]
    D --> E["Xác minh chain + SAN/EKU + expiry"]
    E --> F["Sử dụng / giám sát"]
    F --> G{"Sắp hết hạn hoặc có sự cố?"}
    G -->|"Gia hạn theo lịch"| B
    G -->|"Nghi lộ key"| H["Thu hồi/quay vòng + điều tra"]
    H --> B
~~~

Điểm quan trọng:

- **Tạo khóa:** Private key nên được tạo/giữ bởi thành phần tin cậy với quyền truy cập tối thiểu; dùng KMS/HSM/TPM khi khả năng nền tảng và nghiệp vụ phù hợp.
- **Cấp phát:** CA và quy trình phê duyệt phải gắn danh tính với mục đích đúng; tránh cấp certificate client quá rộng cho node hoặc automation.
- **Phân phối:** Đúng node/daemon, đường truyền được bảo vệ, file mode/owner và logging phù hợp; không gửi key qua chat/ticket hoặc artifact công khai.
- **Xác minh:** Kiểm tra subject/SAN, issuer/chain, EKU/KeyUsage, thời hạn, hostname/identity và trust root mà client thực sự dùng.
- **Rotation:** Có lịch, có cảnh báo trước hạn, có chạy thử, đồng bộ certificate/key mới và kiểm tra service reload/restart khi cần.
- **Thu hồi:** Khi nghi lộ key, phải xem CA/cluster xử lý revocation ra sao; không mặc định mọi Kubernetes client đều kiểm tra CRL/OCSP theo một cơ chế thống nhất.

### 9.2. Kubelet certificate rotation

Kubelet có cơ chế bootstrap và **client certificate rotation** trong các cấu hình Kubernetes phù hợp; behavior và đường dẫn thực tế phụ thuộc cách dựng cluster/nhà cung cấp. Ngoài ra, **serving certificate rotation** có điều kiện cấu hình/ký/chấp thuận riêng, không được đồng nhất với client rotation.

Câu hỏi kiểm toán:

1. Ai ký và phê duyệt chứng thư kubelet? Identity của node có bị đổi ngoài quy trình không?
2. Certificate đang dùng còn hiệu lực và có đúng mục đích sử dụng không?
3. Có monitoring cho ngày hết hạn và lỗi gia hạn không?
4. File key mới/cũ nằm ở đâu; key cũ được xử lý theo chính sách nào?
5. Khi node bị chiếm, quy trình **loại bỏ node identity/replace node** và đánh giá credential liên quan là gì?

**Không khắc phục cert lỗi bằng cách tắt TLS verification**, bỏ xác thực kubelet hoặc copy bừa file khóa từ một node khỏe sang node khác. Điều này có thể tạo danh tính trùng lặp và phá ranh giới tin cậy.

### 9.3. Kiểm tra metadata của public certificate (chỉ đọc)

Trên host lab có OpenSSL, đối với một **file chỉ chứa certificate công khai** mà bạn có quyền đọc:

~~~bash
# Đọc metadata của một certificate X.509; không in private key.
openssl x509 -in /path/to/public-cert.crt -noout \
  -subject -issuer -dates -fingerprint -sha256

# Xem các extension liên quan (nếu định dạng/version phù hợp).
openssl x509 -in /path/to/public-cert.crt -noout -text
~~~

Lệnh `-text` in thêm extension và public key; dùng đúng file **certificate public**, không chỉ dựa vào hậu tố `.pem`. Nếu certificate file nhạy cảm về metadata trong tổ chức, bảo vệ output theo chính sách. Trên hệ không có OpenSSL hoặc dùng PKI format khác, dùng công cụ được nhà cung cấp hỗ trợ.

**Lưu ý về fingerprint:** Fingerprint giúp so sánh đúng certificate với một giá trị tin cậy đã được phân phối độc lập. Không chứng minh nguồn tin chỉ vì hai file lấy từ **cùng nguồn nghi bị chiếm** có fingerprint trùng nhau.

### 9.4. Kiểm tra CA và endpoint phải có ngữ cảnh

Ví dụ ý tưởng cho quá trình kiểm chứng có mục đích rõ:

~~~bash
# Chỉ ví dụ với CA bundle được cấp từ nguồn tin cậy.
openssl verify -CAfile /path/to/trusted-ca.crt /path/to/server.crt
~~~

`openssl verify` có các tùy chọn chain/purpose cần áp phù hợp từng loại certificate. Đối với kết nối TLS thực tế, vẫn cần xác minh **tên endpoint/SAN** và mTLS/identity theo quy tắc client; một kết quả “OK” của phép kiểm tra chain chưa khẳng định cấu hình ứng dụng đã đúng.

## 10. Runtime socket: quyền filesystem có thể chuyển thành quyền API

### 10.1. Vì sao socket khác file dữ liệu?

Một file ảnh hoặc log được mở để đọc/ghi dữ liệu. Unix domain socket là **điểm kết nối tới một tiến trình đang chạy**. Nếu client được phép kết nối và daemon chấp nhận request, client có thể gọi những thao tác daemon hỗ trợ theo cơ chế xác thực/ủy quyền tương ứng.

Ví dụ:

~~~text
Ứng dụng trong Pod
       |
       | (nếu được mount socket host và có quyền kết nối)
       v
Unix socket runtime trên host
       |
       v
Daemon quản lý container
       |
       v
Các container, image, volume và tác vụ trong phạm vi daemon
~~~

Không cần socket lắng nghe TCP để có nguy cơ. Kiểm soát:

- Không mount `/run/containerd`, `/var/run/docker.sock` hay socket quản trị khác vào Pod ứng dụng bình thường.
- Xem quyền nhóm của socket là **quyền đặc biệt**, kiểm toán ai được thêm vào nhóm đó.
- Dùng admission policy/Pod Security Standards để giới hạn hostPath và workload đặc quyền theo khả năng nền tảng.
- Với node agent bắt buộc quản lý container, đặt ở môi trường/nhóm riêng, giới hạn nhiệm vụ và log thao tác.
- Không đặt socket ở thư mục world-writable hoặc đổi mode cho mọi người dùng chỉ để sửa lỗi permission.

### 10.2. Khi workload cần API runtime

Một scanner hay log collector có thể cần thông tin container, nhưng **nhu cầu quan sát** không đồng nghĩa nó cần toàn bộ quyền quản lý runtime. Ưu tiên API chỉ đọc/metrics hoặc dữ liệu do kubelet/CRI/telemetry cung cấp khi được hỗ trợ; nếu không có cơ chế phân quyền granular, cần coi quyền socket là rủi ro cao và thiết kế cô lập tương ứng.

Đừng coi “node agent do nhóm nội bộ viết” là tin cậy mặc định. Đánh giá image provenance, update, RBAC, host mount, service account, network egress, bảo vệ secret và khả năng thu hồi quyền.

## 11. Kiểm kê quyền file và mount trên Linux host (chỉ đọc)

Các lệnh sau chỉ dành cho **host lab hoặc node được cấp quyền kiểm toán**. Chúng không thay đổi nội dung file; một số đường dẫn có thể không tồn tại hoặc khác biệt theo nhà cung cấp. **Không dùng `cat`, `grep`, `tar` hoặc sao chép nguyên văn nội dung private key, kubeconfig hay secret** để làm báo cáo lab.

### 11.1. Xác nhận đường dẫn và owner/mode

~~~bash
# Chỉ xem metadata: type, mode, numeric owner:group và path.
stat -c '%F %A %a %u:%g %n' \
  /etc/kubernetes \
  /var/lib/kubelet \
  /etc/containerd \
  /var/lib/containerd \
  /run/containerd 2>&1

# Chỉ khi path tồn tại và bạn được phép kiểm tra:
namei -l /etc/kubernetes/kubelet.conf
~~~

Một số path có thể báo `No such file or directory`: đây là tín hiệu **kiểm tra lại kiến trúc/runtime**, không tự suy ra có lỗi bảo mật. `namei -l` giúp thấy quyền từng thư mục tổ tiên; kết quả chỉ là **metadata**, không đủ để đánh giá ACL, AppArmor/SELinux hoặc mount.

### 11.2. Tìm file có quyền ghi rộng trong cây cấu hình được phép

~~~bash
# Tham khảo GNU find: tìm file group/others có bit ghi.
# Chỉ chạy khi được phép kiểm kê cây cấu hình này.
sudo find /etc/containerd -xdev -type f -perm /022 -print
~~~

Với `-perm /022`, GNU find chọn file có **ít nhất một** bit ghi thuộc group hoặc others; không có nghĩa tất cả những file đó đều là lỗ hổng. Một file có group owner là nhóm quản trị được kiểm soát chặt có thể có lý do khác file world-writable. Trong audit thực, **ghi cả lỗi quét**, vì không nhìn thấy file không đồng nghĩa cây đó an toàn.

Không chuyển công thức trên thành `find / -exec chmod ...`. **Tự động sửa quyền trên toàn bộ host có thể phá runtime, CSI/volume mount hoặc chính sách OS.**

### 11.3. Kiểm tra ACL, mount và các rào cản ngoài mode

~~~bash
# Khi công cụ có sẵn và quyền đọc phù hợp:
getfacl -p /etc/containerd/config.toml

# Quan sát các filesystem/mount liên quan đến node.
findmnt -T /var/lib/kubelet
findmnt -T /var/lib/containerd
~~~

Trên host bật SELinux, cần xem label/policy và denial qua công cụ quản trị; trên host dùng AppArmor, xem profile/mode của tiến trình. Với mount read-only, quyền `w` trong mode file không làm filesystem trở thành ghi được. Với network filesystem, quyền server/export và UID/GID mapping cũng có thể quyết định kết quả.

### 11.4. Kiểm tra socket mà không gọi API quản trị

~~~bash
# Kiểm tra metadata của các socket thực tồn tại (ví dụ).
stat -c '%F %A %a %u:%g %n' /run/containerd/containerd.sock

# Những Unix listener đang được kernel ghi nhận.
sudo ss -xlpn
~~~

Không dùng lệnh tương tác/gọi API runtime trong bài kiểm kê nếu không có quyền hoặc playbook, vì một số lệnh có thể **thay đổi trạng thái**. Kết quả `ss` cho thấy listener và process theo khả năng quan sát, không xác định đầy đủ ai có thể kết nối nếu chưa kiểm tra DAC/ACL/LSM và namespace.

### 11.5. Đối chiếu danh tính dịch vụ và cấu hình được triển khai

~~~bash
# Quan sát systemd unit và drop-in, không sửa cấu hình.
systemctl status containerd.service --no-pager
systemctl cat containerd.service

# Xem thông tin dịch vụ do systemd báo.
systemctl show containerd.service \
  -p User -p Group -p FragmentPath -p DropInPaths
~~~

Chỉ chạy khi host dùng systemd và có service tương ứng. **Unit file có thể chứa tham số nhạy cảm**; đừng chia sẻ nguyên output với người không có quyền. Service còn có thể được cung cấp bởi node image hoặc manager khác, nên lệnh không phải cách kiểm tra duy nhất.

## 12. Bảo vệ log, backup và chứng cứ điều tra

### 12.1. Log cũng là tài sản nhạy cảm

Container/process logs có thể chứa:

- Access token, credential hoặc header HTTP bị log nhầm.
- Connection string, địa chỉ backend, account metadata.
- Lỗi ứng dụng tiết lộ path, cấu hình và tên service.
- Thông tin cá nhân hoặc nội dung giao dịch.

Giảm lộ log từ nguồn bằng redaction và không ghi secret; kết hợp ACL/IAM, encryption, retention, cơ chế xóa theo chính sách và quyền truy cập của hệ thống giám sát. Không để workload tùy ý xóa/sửa audit log dùng để điều tra chính workload đó.

### 12.2. Backup phải được phân loại theo khả năng tái tạo

| Loại dữ liệu | Có cần backup không? | Yêu cầu bảo vệ |
|---|---|---|
| OS image, runtime package, cấu hình khai báo | Thường **tái tạo được** từ artifact đã duyệt; vẫn cần giữ version/metadata | Bảo vệ source of truth, chữ ký và artifact |
| Private key đang được quản lý | Theo chính sách PKI, có thể dùng backup/KMS/HSM phù hợp | Encryption, phân quyền, truy cập/khôi phục có kiểm toán |
| Etcd/cluster state | Thường rất quan trọng trong cluster tự quản lý | Snapshot an toàn, encryption, restore drill, kiểm tra nhất quán |
| PVC/dữ liệu ứng dụng | Tùy RPO/RTO và quy trình backup ứng dụng | Backup nhất quán, mã hóa, thử restore, phân vai quyền |
| Image cache/runtime snapshot | Thường có thể tái tạo từ registry, tùy workload/offline mode | Không sao lưu bừa dữ liệu có thể chứa secrets |
| Log kiểm toán | Cần lưu theo retention và yêu cầu điều tra | Tách quyền khỏi node, bảo vệ integrity và truy vết truy cập |
| Socket và PID tạm | **Không** như dữ liệu backup khôi phục | Tái tạo bởi daemon/service manager |

### 12.3. Bốn tình huống backup thường bị bỏ sót

1. Backup image host được gửi lên bucket có quyền đọc quá rộng.
2. Snapshot chứa key cũ còn được dùng để chứng thực dù host đã được thay mới.
3. Snapshot etcd chứa Secret nhưng chưa được mã hóa hoặc quản lý khóa ngoài đường cấp phát.
4. Bản backup được bảo vệ tốt nhưng **quyền restore** cho phép người không phù hợp tạo bản sao state và giải mã.

Muốn bảo vệ thật, cần quản lý **quyền tạo, đọc, giải mã, sao chép, xóa và khôi phục backup**, không chỉ quyền file trên host.

### 12.4. Kiểm thử restore là một kiểm soát bảo mật

Backup không có ý nghĩa nếu không thể khôi phục an toàn. Trong diễn tập:

- Khôi phục trên môi trường tách biệt, không nhập nhằng identity giữa lab và production.
- Kiểm tra integrity và phiên bản của dữ liệu/config.
- Đảm bảo key/CA/token từ backup **không được kích hoạt ngoài ý muốn**.
- Kiểm tra RPO/RTO thực tế, thứ tự khôi phục API/etcd/node và ảnh hưởng lên workload.
- Xóa dữ liệu phục hồi tạm theo quy trình và giữ báo cáo, không giữ bản sao secret không cần thiết.

## 13. Phát hiện cấu hình drift và hành vi truy cập bất thường

### 13.1. Những sự kiện cần quan sát

| Tín hiệu | Khả năng diễn giải | Bằng chứng bổ sung cần thu |
|---|---|---|
| File config runtime đổi hash ngoài lịch rollout | Thay đổi ngoài source of truth hoặc update hợp lệ chưa được ghi nhận | Actor, file diff đã redacted, ticket, unit reload/restart |
| ACL hoặc group của runtime socket bị mở rộng | Có thể tăng người được quyền gọi daemon | ACL trước/sau, group membership, Pod hostPath mount |
| Private key bị đọc bởi tiến trình không thuộc baseline | Có nguy cơ lộ credential | PID/UID/process lineage, audit, destination, nguồn tiến trình |
| Thêm CA lạ vào trust store | Chuỗi tin cậy có thể bị mở rộng ngoài phê duyệt | Hash nguồn CA, package/update, thay đổi config của client |
| Certificate sắp hết hạn hoặc expired | Mất availability hoặc lỗi TLS | Expiry inventory, rotation logs, client/server error |
| Kubelet mất kết nối sau thay cert | Có thể lỗi chain, SAN, key/cert mismatch hoặc clock | Kubelet logs, API audit, CA/trust, cấu hình node |
| Runtime data root bất ngờ giảm/mất file | GC hợp lệ hoặc thao tác ngoài daemon | Runtime events, disk metrics, update jobs, storage error |
| Audit/log forwarding ngừng hoạt động | Mất quan sát, có thể là sự cố bảo mật hoặc vận hành | Health agent, log pipeline, host resource, node reboot |
| Backup được tải về địa điểm/identity lạ | Có nguy cơ exfiltration | Object storage access logs, IAM, session và phê duyệt |

**Không kết luận tự động:** Hash thay đổi là **dấu hiệu**; cert gia hạn tự động có thể làm file thay đổi hợp lệ. Audit event đọc key là tín hiệu có giá trị, nhưng agent backup/PKI cũng có thể đọc theo lịch. Cần đối chiếu baseline và actor.

### 13.2. Nguồn log và bằng chứng quan trọng

- Linux audit/eBPF/EDR theo khả năng OS: truy cập file, metadata changes, process exec, socket, privilege changes.
- systemd journal/service manager: daemon restart/reload, lỗi parse config, certificate load.
- Kubelet/CRI logs: lỗi khởi tạo Pod, kết nối runtime, image pull, mount volumes.
- Kubernetes audit: hành vi node/client identity và các thao tác API bất thường.
- IAM/cloud audit: phiên quản trị node, thay security policy, snapshot access.
- Artifact configuration: Git change, automation run, signed node image, config digest và người phê duyệt.

Đối chiếu theo **node ID, Pod UID, container ID, process, danh tính, digest và thời gian**. Đồng bộ đồng hồ là điều kiện quan trọng khi ghép timeline.

### 13.3. Kiểm soát có tính chủ động

1. Baseline/version config, key/cert inventory và paths theo node role.
2. File integrity monitoring cho vùng cấu hình quan trọng, không theo dõi bừa cây runtime luôn thay đổi để tránh nhiễu.
3. Audit quyền đọc key và quyền kết nối socket quản trị trong phạm vi telemetry/chi phí phù hợp.
4. Alert expiry certificate trước thời điểm hết hạn; đo rotation thành công, thay vì chỉ kiểm tra sau khi node mất kết nối.
5. Chặn hostPath nhạy cảm và privileged workload trái quy trình bằng admission policy.
6. Kiểm soát admin/automation account và thay đổi kubeconfig/CA theo review.
7. Backup integrity, retention và lịch restore drill; phát hiện truy cập dữ liệu backup bất thường.

## 14. Tự động hóa hardening mà không phá kubelet/runtime

### 14.1. “Hạ quyền” phải dựa vào service identity

Thay đổi một file owner từ root sang UID của daemon có thể đúng hoặc sai tùy dịch vụ. Ví dụ, một runtime cần đọc config nhưng không nên có quyền sửa nguồn config chính của nó; ngược lại, một thư mục state có thể cần daemon được phép tạo/xóa metadata.

Phân loại theo hành vi:

| Vùng | Ai cần đọc? | Ai cần sửa? | Cách tiếp cận |
|---|---|---|---|
| Config declarative | Daemon, admin read-only theo vai trò | Config management/admin được duyệt | Root-owned/immutable workflow, file integrity |
| Private key | Đúng tiến trình sở hữu danh tính, PKI automation | Rotation agent/PKI theo policy | Secret storage, ACL/LSM, không đưa vào logs |
| Public CA trust store | Những client kiểm chứng TLS | Chỉ OS/package/config management được duyệt | Integrity controls và trust review |
| Runtime data root | Daemon và các tiến trình hỗ trợ được thiết kế | Runtime/kubelet theo lifecycle | Không đổi owner/mode đệ quy ngoài vendor playbook |
| Volume dữ liệu ứng dụng | Pod/service account theo nhu cầu | Ứng dụng hoặc CSI theo phạm vi | Storage permissions, fsGroup nếu hỗ trợ, RBAC |
| Runtime socket | Kubelet/agent admin cần thiết | Daemon quản lý socket | Giới hạn group/mount; chặn workload thường |
| Logs/audit | Collector/admin được ủy quyền | Agent ghi log/audit | Truy xuất tập trung và phân quyền độc lập |

### 14.2. systemd sandbox cho service phụ trợ của riêng tổ chức

Với **một service phụ trợ tự viết**, có thể cân nhắc các chỉ thị systemd như `User=`, `Group=`, `UMask=`, `ProtectSystem=`, `ReadWritePaths=`, `StateDirectory=`, `RuntimeDirectory=` và `NoNewPrivileges=`, tùy phiên bản/đặc tính service.

Đoạn **minh họa ý tưởng** cho service `orders-audit-exporter` **không phải** kubelet/containerd/CRI-O:

~~~ini
[Service]
User=orders-audit
Group=orders-audit
UMask=0077
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
StateDirectory=orders-audit
RuntimeDirectory=orders-audit
ReadWritePaths=/var/lib/orders-audit /run/orders-audit
ExecStart=/usr/local/bin/orders-audit-exporter
~~~

Ý nghĩa: dịch vụ phụ trợ chạy dưới user riêng, hạn chế ghi vào hệ thống, có các thư mục state/runtime do service manager quản lý và chỉ được mở quyền ghi ở đường dẫn dự kiến. **Cần kiểm tra executable, file chứng thư và nhu cầu I/O thực tế**: ví dụ config nằm ở vị trí khác, socket hoặc log path có thể làm service không hoạt động nếu áp sai.

**Không dán trực tiếp những chỉ thị trên vào unit của kubelet/containerd/CSI hoặc agent vendor.** Nhiều daemon đó cần thao tác kernel, mount, cgroup, network và filesystem với quyền đặc biệt; sandbox sai có thể làm hỏng toàn node. Dùng vendor baseline, staging/canary node và theo dõi chức năng.

### 14.3. Đừng dùng chmod/chown như một “migration tự động” không kiểm soát

Quy trình đúng:

1. Ghi lại owner/mode/ACL trước và sau, kèm service identity và lý do.
2. Xác định đang thao tác trên file thông thường, symlink, socket hay mountpoint.
3. Dự báo ảnh hưởng tới kubelet, runtime, CSI, ACL/LSM và người đọc hợp lệ.
4. Thử trên node lab cùng phiên bản OS/runtime và cùng loại storage.
5. Áp bằng nguồn cấu hình có review, có rollback và health check.
6. Xác minh **người được phép vẫn hoạt động**, **người không được phép vẫn bị chặn**.

Một thay đổi mode “đúng” trên giấy nhưng làm kubelet không đọc được key khi gia hạn cũng là **thất bại bảo mật về availability**.

## 15. Kubernetes: ngăn Pod trở thành đường vào cấu hình và dữ liệu host

### 15.1. HostPath không phải volume ứng dụng thông thường

`hostPath` mount file/thư mục host vào Pod. Một Pod có quyền ghi hostPath tới cấu hình hay runtime state có thể tạo ảnh hưởng rất lớn. Tránh mount `/etc/kubernetes`, `/var/lib/kubelet`, `/run/containerd`, Docker socket, `/var/lib/etcd` hoặc trust store host vào Pod ứng dụng.

**Các lớp kiểm soát bổ sung:**

- Pod Security Admission (Baseline/Restricted khi phù hợp) hoặc admission policy riêng để kiểm soát hostPath và privileged workloads.
- Tách node group cho agent đặc quyền thật sự cần quyền host; giới hạn namespace, danh tính, image provenance và thay đổi cấu hình.
- Hạn chế cloud instance role và Kubernetes service-account RBAC; credential trong Pod có thể là đường tấn công ngay cả khi không có hostPath.
- Dùng CSI, projected Secret/ConfigMap và các cơ chế mount được hỗ trợ thay vì tự quản lý file secret trên host.
- Root filesystem read-only, UID/GID non-root, capability tối thiểu, seccomp và LSM theo khả năng nền tảng.

### 15.2. Một manifest minh họa không yêu cầu hostPath

~~~yaml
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
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.org/team/orders-api@sha256:<digest-da-duyet>
          securityContext:
            allowPrivilegeEscalation: false
            privileged: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: temp
              mountPath: /tmp
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
      volumes:
        - name: temp
          emptyDir:
            sizeLimit: 64Mi
~~~

Đây là mẫu tư duy **không mount tài sản host nhạy cảm**; không phải Deployment production đầy đủ. Phải thay digest placeholder, xác minh image chạy được non-root/read-only, và thiết kế egress, secrets, liveness/readiness, storage cùng policy admission riêng.

### 15.3. Pod không mount socket vẫn cần hạn chế quyền

Không có hostPath là tốt, nhưng image độc hại vẫn có thể đọc secret được mount hợp lệ, gọi Kubernetes/cloud API qua identity đang có hoặc truy cập mạng. Vì vậy không coi việc “không mount thư mục host” là đủ để bỏ qua secrets, RBAC, NetworkPolicy, runtime detection và image provenance.

## 16. Diễn tập ứng phó: cấu hình bị sửa hoặc private key bị lộ

### 16.1. Kịch bản A — Runtime config drift bất thường

Giả sử giám sát phát hiện `/etc/containerd/config.toml` thay hash ngoài maintenance window; 10 phút sau có Pod mới trên node.

**Quy trình:**

1. Ghi timeline, node identity, file metadata, nguồn hash baseline, trạng thái service/reload và phiên bản cấu hình đã duyệt.
2. Xác định thay đổi được thực hiện bởi config management hợp lệ, OS update hay actor không được phép.
3. Thu thập diff **đã loại bỏ secret/credential**, unit/drop-in và audit theo playbook; không copy nguyên config nhạy cảm lên kênh chat công khai.
4. Kiểm tra cấu hình có thực sự được daemon tải không; khác biệt file trên đĩa và trạng thái tiến trình đang chạy có thể quan trọng.
5. Khoanh vùng image pull, runtime events và Pod được tạo trong khoảng thời gian nghi vấn.
6. Khi xác nhận ảnh hưởng hoặc rủi ro đang diễn ra, cô lập node/giới hạn rollout theo playbook; khôi phục image/config từ nguồn tin cậy, kiểm thử rồi thay node nếu cần.
7. Tìm nguyên nhân gốc: quyền file rộng, automation token lộ, thiếu review hay node compromise; sửa trước khi đưa node trở lại.

**Không làm:** Chỉ `chmod 600` file rồi tuyên bố xong sự cố. Nếu config đã được sửa và daemon đã nhận thay đổi, cần đánh giá tác động đã xảy ra.

### 16.2. Kịch bản B — Nghi private key bị sao chép

Giả sử audit phát hiện một tiến trình không thuộc baseline đọc file client private key của kubelet. Trạng thái cert còn hạn 60 ngày.

**Quy trình:**

1. Xác minh event, process lineage, UID/GID, thời điểm, đường dẫn và liệu tiến trình có phải PKI/backup agent được phê duyệt hay không.
2. Nếu nghi ngờ hợp lý, **coi key có nguy cơ bị lộ** dù file hash không thay đổi và cert chưa hết hạn.
3. Xác định danh tính certificate, phạm vi API/scope node, các certificate khác dùng cùng key, trust/CA và cơ chế chấp nhận credential.
4. Phối hợp nhóm quản trị PKI/Kubernetes: rotate/reissue và thực hiện thủ tục revoke/invalidate/remove trust hoặc replace node theo khả năng nền tảng và playbook. Không giả định phát hành cert mới tự vô hiệu hóa cert cũ trong mọi hệ thống.
5. Tìm hoạt động xác thực/API tương ứng, đánh giá workload/secret có thể bị ảnh hưởng và thu hồi credential liên quan khi cần.
6. Khắc phục nguồn lộ (ACL, host user, agent, backup, hostPath), giám sát identity mới và test node kết nối bình thường.

**Điểm đặc biệt:** Nếu key thuộc một **CA có quyền ký**, phạm vi sự cố khác rất nhiều so với key của một node client. Cần phân loại chính xác trước quyết định thu hồi và thay trust root.

### 16.3. Kịch bản C — Runtime socket bị mở quyền rộng

Giả sử mode của `/run/containerd/containerd.sock` đổi bất thường khiến một nhóm user không được phê duyệt có thể kết nối.

1. Lưu metadata, danh sách thành viên nhóm, actor thay quyền và timeline của service.
2. Xác định nhóm/user nào **thực sự có khả năng và đã sử dụng** socket theo log/telemetry.
3. Cô lập quyền sai theo chính sách host và quy trình vendor; không thay socket bằng cách xóa file sống.
4. Đánh giá runtime operations, container/image/volume và những Pod được tạo/thay đổi trong khoảng nghi vấn.
5. Điều chỉnh baseline, unit/daemon socket ownership, IAM và admission để chặn tái diễn.

Quyền socket bị mở rộng không tự chứng minh đã có thao tác quản trị trái phép. Nhưng khi không có log đầy đủ, phải ghi rõ **khoảng không chắc chắn** trong điều tra.

## 17. Bài thực hành trên môi trường được phép

Các bài lab hướng đến đọc chứng cứ, tính toán quyền và thiết kế bảo vệ; **không tạo private key production, không sao chép Secret thật, không sửa quyền node thật**.

### Lab A — Phân loại tài sản theo yêu cầu bảo mật

Cho dữ liệu giả:

~~~text
A  /etc/ssl/certs/org-ca.crt             0644 root:root
B  /var/lib/kubelet/pki/kubelet-client.key 0644 root:root
C  /etc/containerd/config.toml           0666 root:root
D  /run/containerd/containerd.sock       0660 root:container-ops
E  /var/log/pods/demo/api/current.log    0640 root:log-readers
F  backup/snapshot-etcd.db               private object-storage bucket
~~~

1. File nào có khả năng là **bí mật**, file nào chủ yếu là **integrity sensitive**?
2. Nếu `container-ops` có 50 người dùng, mức rủi ro ở D là gì?
3. Tại sao mode A có thể chấp nhận được trong khi mode B và C đáng lo?
4. Có thể đánh giá F là an toàn chỉ vì bucket “private” không? Cần hỏi thêm gì về encryption, IAM và restore?
5. Sau khi xác định B có quyền quá rộng, cần điều tra **lịch sử truy cập và credential exposure** ra sao trước khi chỉ sửa mode?

**Gợi ý:** A là public CA certificate, đọc rộng thường không phải lỗi; integrity vẫn cần bảo vệ. B là private key, `0644` thường quá rộng vì others có quyền đọc. C là config runtime world-writable, ảnh hưởng integrity. D là socket quyền cao nên group membership cần rà soát. E có thể chứa log nhạy cảm, phải kiểm soát nhóm đọc. F cần đánh giá object ACL/IAM, mã hóa, retention, quyền restore, snapshot có chứa secrets và access logs.

### Lab B — Kiểm kê read-only và ghi bằng chứng

Trên node lab hoặc máy học có runtime phù hợp, chạy các **lệnh chỉ đọc** đã được phép:

~~~bash
cat /etc/os-release
uname -r
stat -c '%F %a %u:%g %n' /etc/containerd /var/lib/containerd
findmnt -T /var/lib/containerd
sudo ss -xlpn
~~~

**Đầu ra cần viết:** Bảng gồm tài sản, đường dẫn thực, tồn tại/không tồn tại, owner:group, mode, mount, principal cần truy cập, baseline kỳ vọng, phát hiện và bước xác minh tiếp theo. Nếu không có `/etc/containerd` do OS/runtime khác, ghi “không áp dụng theo kiến trúc đã xác minh”, **không tự tạo** nó.

### Lab C — Bài tập kiểm tra chứng thư không đọc private key

Cho một public certificate giả lập nằm trong file lab của nhóm (không chứa private key). Xác định:

- Subject và issuer có đúng danh tính/CA được phê duyệt không?
- `notBefore` và `notAfter` so với thời gian hệ thống có phù hợp không?
- Có đúng SAN cho endpoint và đúng EKU/KeyUsage cho vai trò client/server không?
- Trust root lấy từ nguồn độc lập đáng tin chưa?
- Nếu certificate chưa hết hạn nhưng private key bị lộ, cần làm gì?

**Gợi ý:** Metadata expiry chỉ là một điều kiện. Key bị lộ cần incident response và rotation/invalidation theo trust model, không đợi đến `notAfter`.

### Lab D — Xử lý sự kiện drift theo bằng chứng

Dữ kiện giả:

~~~text
08:00 node-1: config hash = H1, daemon version = V1
08:35 automation A báo chạy cập nhật, ticket chưa được phê duyệt
08:40 node-1: config hash = H2
08:41 runtime daemon restart
08:47 Pod order-worker mới bắt đầu
08:50 audit: node identity gọi Kubernetes API nhiều hơn baseline
~~~

Hãy xây timeline và phân loại:

1. Đâu là **sự kiện quan sát được** và đâu là **giả thuyết**?
2. Điều gì chứng minh config H2 đã được daemon nạp và thay đổi hành vi?
3. Bạn thu thập những log nào từ IAM, automation, runtime, Kubernetes và network?
4. Bước cô lập nào có thể thực hiện mà vẫn bảo toàn chứng cứ và availability?
5. Sau phục hồi, tiêu chí nào cho phép đưa node trở lại phục vụ?

**Gợi ý:** Hash đổi và daemon restart cho thấy biến động nhưng không tự chứng minh compromise. Xem ticket, actor, diff đã redacted, runtime startup logs, API audit, Pod images/digests và sự khác biệt hành vi; kiểm tra rollout/rollback theo canary trước khi kết luận.

### Lab E — Thiết kế quyền cho một service không cần root

Giả sử một node exporter nội bộ chỉ cần đọc một số metadata kernel và ghi state riêng tại `/var/lib/node-inspector`, không cần socket Docker/CRI hoặc private key.

Hãy đề xuất:

- UID/GID riêng, mode directory state và file config.
- Systemd sandbox directives phù hợp (nếu môi trường dùng systemd).
- Cơ chế gửi log và quyền đọc metric.
- Những path không được mount/cấp cho exporter.
- Hai phép thử **chức năng hợp lệ** và hai phép thử **quyền bị từ chối**.

**Gợi ý:** Cấp quyền ghi vào state riêng chứ không toàn host; không thêm exporter vào nhóm docker/runtime; tách quyền đọc metrics với quyền quản trị daemon; ưu tiên output đã tổng hợp hơn quyền đọc trực tiếp secret.

## 18. Các ngộ nhận và phản ví dụ

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “File có hậu tố `.crt` phải để mode `0600` mới an toàn.” | Certificate public có thể đọc rộng; điều quan trọng là integrity, trust chain và private key đi kèm. |
| “`.pem` không phải secret vì tên đuôi file nghe giống certificate.” | PEM là cách mã hóa; có thể chứa private key, certificate hoặc chain. |
| “Private key chưa hết hạn nên chưa cần xử lý khi có dấu hiệu lộ.” | Lộ key là sự cố độc lập với ngày hết hạn; cần đánh giá và rotate/invalidate theo mô hình tin cậy. |
| “Mọi kubeconfig đều có quyền cluster-admin.” | Quyền tùy credential/identity và RBAC; nhưng phải xem kubeconfig có token/key/exec plugin không. |
| “CA certificate là dữ liệu bí mật.” | CA certificate thường công khai; thay trust anchor mới là rủi ro integrity lớn. |
| “`chmod 600` config runtime là giải pháp hoàn chỉnh.” | Phải đúng service owner, ACL/LSM, automation, audit, source of truth và ảnh hưởng thay đổi đã nạp. |
| “Có `0600` là root hoặc người có capability không thể đọc.” | DAC không loại bỏ hoàn toàn quyền root/capability, LSM, backup hoặc quyền quản trị host. |
| “Có checksum bảo đảm key không bị đánh cắp.” | Đọc/sao chép key có thể không thay đổi byte nội dung và checksum. |
| “Socket không mở port nên không cần bảo vệ.” | Unix socket có thể cung cấp API daemon rất mạnh nếu client có quyền kết nối. |
| “`/var/lib/containerd` chỉ là cache, xóa tự do được.” | Có metadata/snapshot/state runtime; chỉnh/xóa ngoài daemon có thể làm hỏng workload/node. |
| “Backup node nào cũng nên copy cả `/var/lib/kubelet`.” | Có mount/secret/state đặc thù; cần phân loại và tránh tạo bản sao dữ liệu nhạy cảm không cần thiết. |
| “API dùng TLS nghĩa là etcd snapshot đã được mã hóa.” | TLS chỉ bảo vệ kênh; snapshot cần bảo vệ dữ liệu at rest và quyền backup riêng. |
| “Secret volume tmpfs nghĩa là secret chắc chắn không lộ.” | Process/host có quyền vẫn đọc được, secret có thể xuất hiện trong log/memory/dump/backup khác. |
| “Kubelet có certificate rotation thì mọi cert tự động được đổi.” | Client và serving cert có cơ chế/điều kiện riêng; phải kiểm tra cấu hình/telemetry thực tế. |
| “Sửa mode là kết thúc sự cố config bị chiếm.” | Cần điều tra thao tác đã xảy ra, credential có bị lộ và runtime có nạp config xấu không. |

## 19. Checklist bảo vệ host config, PKI và runtime data

- [ ] Có inventory cấu hình, private key/certificate, kubeconfig, runtime socket, state directory và backup theo **node role và runtime thực tế**.
- [ ] Mỗi tài sản được phân loại: integrity, confidentiality, availability và mức ảnh hưởng nếu bị truy cập trái phép.
- [ ] Config runtime/kubelet có owner/group/mode/ACL phù hợp, nguồn cấu hình được duyệt và kiểm soát sửa đổi.
- [ ] Private key không world-readable; chỉ principal cần thiết được truy cập; không lộ qua log, image, backup hay ticket.
- [ ] CA trust store được bảo vệ **quyền thay đổi**, nguồn update có thể xác minh.
- [ ] Kubeconfig được đánh giá cả credential embedded/token/exec plugin và giới hạn quyền đọc/sửa.
- [ ] Certificate inventory có issuer, subject/SAN, EKU, expiry, owner, rotation và phương án xử lý lộ key.
- [ ] Rotation kubelet/PKI được kiểm chứng trên phiên bản cluster thật; có cảnh báo expiry và kiểm thử node connectivity.
- [ ] Runtime socket có quyền tối thiểu, nhóm được kiểm toán và không mount vào Pod ứng dụng thường.
- [ ] Kubelet/runtime/etcd data root không bị chmod/chown/xóa đệ quy tùy tiện; storage/mount được phân loại.
- [ ] Pod Security Admission/hostPath policy ngăn workload ngoài phạm vi tiếp cận tài sản host.
- [ ] Audit có thể liên kết file changes, credential access, daemon restart, runtime operations và Kubernetes API events.
- [ ] Log/backup được mã hóa khi cần, giới hạn IAM/ACL, có retention và phục hồi thử nghiệm.
- [ ] File integrity monitoring kiểm tra vùng cấu hình ổn định; runtime data biến động có baseline theo loại dữ liệu.
- [ ] Cập nhật config/OS/runtime qua canary/rolling update có health check và rollback.
- [ ] Có playbook cho lộ private key, drift config, truy cập socket trái phép và mất dữ liệu runtime.

## 20. Tổng kết

**Bảo vệ host không dừng ở việc vá kernel hay tắt service không dùng.** Các cấu hình daemon/Kubernetes, danh tính PKI và runtime data quyết định ai có thể điều khiển node, node tin điều gì và những dữ liệu nào có thể được đọc hoặc thay đổi. Ba nhóm tài sản này đòi hỏi ba câu hỏi: **ai được phép sửa cấu hình, ai được phép dùng private key và ai được phép đọc/điều khiển trạng thái runtime?**

Trong **DEVSECOPS_CONTAINER_SECURITY**, hãy nối chuỗi bằng chứng từ **image provenance và digest → cấu hình node được duyệt → PKI/trust identity → runtime socket/data → Pod thực chạy → audit/ứng phó sự cố**. Dùng quyền file, ACL/LSM, IAM, admission, mã hóa, rotation, backup và giám sát để giảm nguy cơ từ nhiều phía; đồng thời kiểm chứng trên **OS/runtime/cluster thực tế**, không áp một bộ chmod hoặc đường dẫn mặc định cho mọi nền tảng.

## Tài liệu tham khảo

1. [Kubernetes — Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/): kiểm soát host, component và workload theo ranh giới.
2. [Kubernetes — kubelet configuration](https://kubernetes.io/docs/reference/config-api/kubelet-config.v1beta1/): các trường cấu hình kubelet theo phiên bản API.
3. [Kubernetes — TLS bootstrapping](https://kubernetes.io/docs/reference/access-authn-authz/kubelet-tls-bootstrapping/): quá trình bootstrap và client certificate của kubelet.
4. [Kubernetes — Certificate Rotation](https://kubernetes.io/docs/tasks/tls/certificate-rotation/): cơ chế gia hạn kubelet client certificate.
5. [Kubernetes — PKI certificates and requirements](https://kubernetes.io/docs/setup/best-practices/certificates/): loại certificate, key và vai trò Kubernetes PKI.
6. [Kubernetes — Encrypting Confidential Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/): bảo vệ dữ liệu tài nguyên lưu tại etcd.
7. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): cơ chế lưu, mount và rủi ro truy cập Secret.
8. [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): mount, hostPath và giới hạn loại volume.
9. [Docker Engine — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): bảo vệ daemon/API, TLS và quyền truy cập.
10. [Docker — Docker daemon configuration](https://docs.docker.com/engine/daemon/): đường cấu hình và quản lý daemon theo nền tảng.
11. [containerd — Configuration](https://github.com/containerd/containerd/blob/main/docs/man/containerd-config.8.md): cấu hình containerd; cần đối chiếu với phiên bản cài đặt thực tế.
12. [Linux man-pages — credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html): UID/GID, effective IDs và quyền tiến trình.
13. [Linux man-pages — path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html): quyền thư mục và cơ chế duyệt đường dẫn.
14. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): bảo vệ container, host, registry và runtime theo nhiều lớp.

> **Lưu ý thực hành:** Đường dẫn, quyền file, cơ chế PKI, rotation, default runtime và phương pháp backup thay đổi theo distro, Kubernetes distribution, cloud, CRI và node role. Các lệnh ví dụ chỉ dùng để **quan sát** trong môi trường được phép; trước bất kỳ thay đổi về config/permission/certificate nào, cần xác nhận tài liệu nhà cung cấp, ghi nhận bằng chứng, có canary, đánh giá ảnh hưởng và phương án khôi phục.
