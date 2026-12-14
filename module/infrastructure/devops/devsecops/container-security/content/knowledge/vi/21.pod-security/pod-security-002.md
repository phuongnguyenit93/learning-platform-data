# RunAsNonRoot, runAsUser và runAsGroup

## 1. Bối cảnh: vì sao danh tính Linux của tiến trình quan trọng trong Pod?

Một container có thể dùng image đã quét lỗ hổng, có SBOM và được lấy từ registry tin cậy nhưng vẫn tạo rủi ro lớn khi tiến trình ứng dụng chạy với **UID 0 (root)** mà không thực sự cần. Nếu ứng dụng bị khai thác, danh tính root trong container có thể đọc/ghi nhiều tệp hơn, tác động lên dữ liệu được mount và làm tăng hậu quả khi kết hợp với capabilities, hostPath, socket runtime hoặc lỗ hổng kernel.

Trong Kubernetes, ba trường **runAsNonRoot**, **runAsUser** và **runAsGroup** giúp mô tả và thực thi một phần danh tính Linux của workload:

- **runAsNonRoot** yêu cầu container không được chạy với UID 0.
- **runAsUser** chọn **UID** cho tiến trình.
- **runAsGroup** chọn **GID chính (primary group)** cho tiến trình.

Ba trường liên quan chặt chẽ nhưng **không thay thế nhau**. Một Pod có **runAsUser: 10001** vẫn có thể sở hữu **GID 0** nếu không quản lý nhóm đúng cách; một Pod có **runAsNonRoot: true** nhưng image mặc định chạy root có thể **không khởi động được**; và một Pod chạy UID/GID không phải root vẫn có thể được trao quyền nguy hiểm qua privileged, capabilities, ServiceAccount hoặc host mounts.

Đây là bài **“RunAsNonRoot, runAsUser và runAsGroup”** của chương **Bảo vệ Pod**, trong module **DEVSECOPS_CONTAINER_SECURITY**. Nội dung đặt danh tính Linux trong bối cảnh bảo mật container xuyên suốt build, phân phối, runtime, quản lý secrets, chính sách Pod/Kubernetes và giám sát ứng phó sự cố.

**Kết quả học tập:**

1. Phân biệt UID, GID chính, nhóm bổ sung, quyền file, root trong container và các quyền Kubernetes API.
2. Giải thích chính xác tác dụng và mức ưu tiên của **runAsNonRoot**, **runAsUser**, **runAsGroup** ở Pod và container.
3. Thiết kế image với **USER** phù hợp rồi kiểm chứng UID/GID tại runtime thay vì chỉ nhìn Dockerfile.
4. Cấu hình Pod non-root với **fsGroup**, read-only filesystem, capabilities tối thiểu và seccomp.
5. Chẩn đoán các lỗi **CreateContainerConfigError**, **Permission denied**, image USER dạng tên và volume không ghi được.
6. Thực hành lab Docker và Kubernetes có test thành công/thất bại, không dùng dữ liệu hay host mount nhạy cảm.
7. Xây dựng checklist đánh giá Pod Security và phương án chuyển ứng dụng root sang non-root an toàn.

**Nguyên tắc triển khai:** UID/GID và quyền tệp thực tế phụ thuộc image, runtime, volume driver, filesystem, Kubernetes version và admission policy. Trước khi áp dụng production, thử nghiệm trên staging với **đúng image digest**, storage class và chính sách bảo mật của cluster.

## 2. Nhắc lại danh tính Linux: UID, GID và quyền truy cập

### 2.1. UID là gì?

Trong Linux, tiến trình có UID hiệu lực (effective user ID) được kernel dùng khi kiểm tra nhiều quyền truy cập. **UID 0** thường là root. UID khác 0 không tự có đặc quyền root, nhưng quyền thực tế còn chịu ảnh hưởng của capabilities, file ownership, groups, ACL, LSM, seccomp và cách container được cấu hình.

Ví dụ đầu ra của lệnh **id** trong một container:

~~~text
uid=10001(app) gid=10001(app) groups=10001(app),2000(shared)
~~~

Ở đây:

- **10001** là UID của tiến trình.
- **10001** sau **gid** là GID chính.
- **2000** là nhóm bổ sung có thể dùng để truy cập tệp/volume được cấp cho nhóm đó.
- Tên **app**/**shared** chỉ có ý nghĩa nếu hệ thống phân giải được UID/GID thành tên thông qua cơ sở dữ liệu user/group; **kernel kiểm tra số ID, không kiểm tra tên thân thiện**.

### 2.2. GID 0 không phải là UID 0, nhưng vẫn đáng chú ý

Một tiến trình **UID 10001, GID 0** không mặc nhiên là root. Tuy nhiên nó có thể đọc/ghi những file cấp quyền cho nhóm **root (GID 0)**. Nếu image hoặc volume chứa các file **root:root** và đặt quyền group-write, tiến trình non-root nhưng thuộc GID 0 vẫn có thể sửa chúng.

Đó là lý do chỉ nhìn **id -u** chưa đủ. Cần kiểm tra **id -g**, **id -G**, quyền thư mục và mount. Khi nền tảng không có lý do tương thích đặc biệt để dùng GID 0, thiết kế UID và primary GID riêng có thể giảm quyền không cần thiết.

### 2.3. Linux xét quyền file như thế nào?

Ví dụ:

~~~text
-rw-r----- 1 10001 2000 4096 ... report.dat
drwxrws--- 2 10001 2000 4096 ... shared/
~~~

- Chủ sở hữu file có UID **10001**.
- Nhóm sở hữu file có GID **2000**.
- File có thể đọc/ghi bởi owner; group chỉ đọc; others không có quyền.
- Thư mục **shared/** dùng bit **setgid** (ký tự **s** ở nhóm) để các file/thư mục con mới có thể kế thừa group của thư mục theo hành vi filesystem.
- Quyền truy cập còn phụ thuộc **umask**, ACL, SELinux/AppArmor và mount options.

**chmod 777** không phải cách khắc phục an toàn khi container báo Permission denied. Nó mở quyền cho mọi người dùng có thể truy cập tệp theo namespace/filesystem và có thể làm lộ dữ liệu qua các workload khác hoặc host.

### 2.4. Danh tính Linux khác danh tính ServiceAccount

~~~mermaid
flowchart LR
    P["Container process"] --> L["Linux UID / primary GID / supplementary groups"]
    L --> F["Quyền filesystem, volume, socket"]
    P --> SA["Kubernetes ServiceAccount token nếu được cấp"]
    SA --> API["Authentication / RBAC của API server"]
    P --> N["Network identity, TLS / mTLS"]
    N --> E["Dịch vụ và API nghiệp vụ"]
~~~

**runAsUser: 10001** không cấp và cũng không thu hồi Kubernetes **RoleBinding**. **ServiceAccount** là danh tính gọi Kubernetes API; UID/GID là danh tính tiến trình trong Linux. Một Pod không được tự động xem là an toàn chỉ vì cả hai đã cấu hình theo nguyên tắc quyền tối thiểu.

## 3. So sánh ba trường cấu hình chính

| Trường | Kiểu | Mục tiêu | Điều không bảo đảm |
| --- | --- | --- | --- |
| **runAsNonRoot** | Boolean | Yêu cầu container chạy bằng user không phải UID 0; kubelet/runtime kiểm tra trước khi khởi động | Không tự chọn UID/GID hợp lệ; không thay Linux capabilities/privileged |
| **runAsUser** | Số nguyên UID | Đặt UID cho tiến trình/container | Không tự đặt GID chính; không sửa owner của volume hoặc image files |
| **runAsGroup** | Số nguyên GID | Đặt GID chính cho tiến trình/container | Không cấp quyền filesystem nếu thư mục dùng owner/group khác; không tương đương fsGroup |

Các trường thuộc **securityContext**. **Pod.spec.securityContext** cung cấp mặc định cho các container thích hợp; **container.securityContext** có thể ghi đè các giá trị trùng tên ở cấp Pod đối với container đó.

Ví dụ cấu hình chung:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: identity-baseline
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
~~~

Đây mới là ba trường danh tính, **chưa phải** manifest production hardened: vẫn cần seccomp, capability drops, allowPrivilegeEscalation, read-only rootfs khi khả thi, NetworkPolicy, resource limits và image verification.

### 3.1. Trường nào được kiểm tra ở đâu?

- Khi **runAsNonRoot: true**, kubelet/container runtime không được chạy tiến trình ban đầu dưới UID 0. Nếu image khai báo **USER 0** hoặc không khai báo USER nên mặc định root mà không có override non-root, container có thể bị từ chối khởi động.
- Khi **runAsUser: 10001**, runtime được yêu cầu chạy process với UID đó, không cần tên **app** tồn tại trong **/etc/passwd**. Tuy nhiên một số ứng dụng cần tài khoản có entry trong passwd (home directory, user lookup).
- Khi **runAsGroup: 10001**, runtime được yêu cầu dùng GID chính đó. Các group bổ sung vẫn có thể được thêm qua **fsGroup**, **supplementalGroups** hoặc thông tin trong image theo cách runtime xử lý.
- Các trường chỉ ảnh hưởng process/container được áp dụng; chúng không sửa quyền tệp trong image và không tự đổi owner mọi file trên PVC.

### 3.2. runAsNonRoot là ràng buộc, không phải phép chuyển đổi

**runAsNonRoot: true** không thực hiện thao tác tương đương **su app** hoặc **chown -R**. Nếu image chỉ có user mặc định root và Pod không đặt runAsUser khác 0, kết quả đúng thường là **Pod không khởi động**, kèm một sự kiện lỗi cấu hình container.

Điều này có ích: không cho image mới vô tình trở lại UID 0. Nhưng nó cũng đòi hỏi image/application phải được chuẩn bị sẵn để hoạt động dưới UID không phải root.

### 3.3. runAsUser không tự chứng minh “ít quyền”

Một Pod khai báo **runAsUser: 10001** nhưng **privileged: true**, mount Docker/containerd socket, hostPath nhạy cảm hoặc cấp capability nguy hiểm vẫn có thể tác động mạnh lên host. Linux capability và user namespace có thể thay đổi khả năng thực tế; UID khác 0 không bù cho cấu hình host access sai.

**runAsNonRoot** nên đi với **runAsUser** được kiểm soát khi image chưa có USER số đáng tin cậy và **runAsGroup** không phải 0 khi phù hợp.

## 4. Mức ưu tiên: image USER, Pod securityContext và container securityContext

### 4.1. Image USER là mặc định từ lúc build

Dockerfile/OCI image có thể khai báo:

~~~dockerfile
USER 10001:10001
~~~

Khi không có override ở runtime, tiến trình container thường chạy với UID/GID này. Nếu image không có **USER**, nhiều image mặc định chạy với UID 0. **USER app** dùng tên thay vì số có thể làm kubelet không xác minh được image chắc chắn non-root khi chỉ có **runAsNonRoot: true** mà không chỉ định **runAsUser** số; hành vi cụ thể phụ thuộc runtime/metadata. Đặt UID số rõ ràng tránh mơ hồ.

**Không giả định tag mới nhất giữ nguyên USER.** Trong pipeline, pin image digest, kiểm tra image config và thực thi thử; một bản cập nhật base image có thể thay UID hoặc thư mục làm việc.

### 4.2. Cấp Pod và cấp container

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: override-example
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
    - name: helper
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        runAsUser: 10002
        runAsGroup: 10002
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

- Container **api** dùng UID/GID mặc định của Pod: **10001:10001**.
- Container **helper** ghi đè hai trường thành **10002:10002**.
- **runAsNonRoot: true** vẫn áp dụng nếu không bị ghi đè ở container; helper với UID 10002 đáp ứng.
- Một Pod có nhiều init containers, app containers hoặc ephemeral/debug containers cần review từng container. Không được dựa vào cấu hình một container để khẳng định mọi container còn lại đều an toàn.

Cụ thể, nếu một container được phép ghi đè **runAsNonRoot: false** hay đặt **runAsUser: 0** thì cấu hình Pod chung không phải biện pháp đảm bảo cuối cùng. **Pod Security Admission** hoặc admission policy tương ứng giúp enforce ở biên API, bên cạnh kiểm tra của kubelet.

### 4.3. Các tình huống nên dự đoán trước

| Cấu hình | Hành vi/kỳ vọng phổ biến | Nhận xét |
| --- | --- | --- |
| Image mặc định root, không có securityContext | Tiến trình có thể chạy UID 0 | Không nên với ứng dụng thông thường |
| Image mặc định root, **runAsNonRoot: true**, không đặt UID số | Container bị từ chối chạy vì là root | Fail closed, cần sửa image hoặc runAsUser |
| Image **USER 10001**, **runAsNonRoot: true** | Có thể chạy UID 10001 | Vẫn cần kiểm tra GID và tệp |
| Image **USER app** dạng tên, chỉ **runAsNonRoot: true** | Có thể bị từ chối vì runtime không xác định được UID số | Nên khai báo runAsUser số |
| **runAsUser: 10001**, không có runAsGroup | UID non-root, primary GID có thể không như mong muốn | Kiểm tra **id -g** và image metadata |
| **runAsUser: 10001**, **runAsGroup: 10001**, **runAsNonRoot: true** | Rõ UID/GID và yêu cầu không root | Cấu hình khởi đầu tốt nhưng chưa đủ hardening |
| Container override **runAsUser: 0** trong Pod non-root | Mâu thuẫn nếu runAsNonRoot vẫn true; admission có thể từ chối | Review override và policy |

Một số kiểm tra này diễn ra lúc Pod được admission nhận, số khác diễn ra trên node khi kubelet chuẩn bị container. Phải xem cả **API response**, **Pod status** và **Events** để xác định lỗi ở đâu.

## 5. Những giới hạn bảo mật cần hiểu

### 5.1. Non-root không phải sandbox hoàn chỉnh

Giảm UID là một biện pháp **least privilege** quan trọng, nhưng không tự ngăn:

- Lỗi kernel, runtime, syscall được cho phép hoặc lỗ hổng privilege escalation.
- Truy cập Docker/containerd socket đã bị mount vào container.
- Đọc token, Secret hay cấu hình mà Pod đã được cấp.
- Kết nối mạng tới service/metadata endpoint nếu egress còn mở.
- Tấn công qua Linux capabilities bổ sung, **privileged**, **allowPrivilegeEscalation** hoặc host namespaces.
- Ghi vào volume khi UID/GID được cấp đúng quyền (kể cả dữ liệu ứng dụng rất nhạy cảm).

Do đó việc dùng **runAsNonRoot**, **runAsUser** và **runAsGroup** là **một lớp** trong defense-in-depth. Cần thêm image verification/SBOM, registry controls, securityContext hardening, Pod Security, secret isolation, NetworkPolicy, RBAC và runtime monitoring.

### 5.2. Container root và host root không hoàn toàn đồng nhất trong mọi môi trường

Docker Engine/rootless mode, user namespace remapping và một số sandboxed runtimes có thể ánh xạ UID trong container sang UID khác trên host. Tuy vậy **UID 0 trong container** vẫn có ý nghĩa quyền cao trong user namespace tương ứng. Không nên tuyên bố rootless Docker biến một image chạy root thành tương đương chạy non-root bên trong container.

Tương tự, **runAsUser: 10001** mô tả danh tính process trong container; quyền với host bind mount có thể chịu ảnh hưởng UID/GID mapping, ACL và SELinux labels. Luôn kiểm chứng kết quả truy cập file tại runtime.

### 5.3. Kiểu tấn công qua volume

Nếu nhiều container cùng mount một volume và dùng chung UID hoặc GID ghi, chúng có thể sửa dữ liệu của nhau. Một container UID 10001 vẫn có thể gây hại nếu quyền file cho phép ghi toàn bộ volume. Khi cần ranh giới tin cậy mạnh:

- Không chia sẻ volume giữa các tenant không tin cậy.
- Dùng PVC riêng, namespace tách biệt và mount **readOnly** nơi có thể.
- Phân tách UID/GID, POSIX ACL hoặc quyền của backend storage.
- Dùng policy của CSI/SELinux/AppArmor phù hợp.
- Kiểm soát ServiceAccount và quyền tạo Pod/PVC, tránh một workload tự mount dữ liệu người khác.

**Một UID khác 0 không bảo vệ dữ liệu nếu chính UID đó có quyền ghi quá rộng.**

## 6. runAsGroup, fsGroup và supplementalGroups: ba khái niệm khác nhau

### 6.1. Vai trò từng trường

| Trường | Tác động chính | Phạm vi |
| --- | --- | --- |
| **runAsGroup** | Chọn **primary GID** cho tiến trình | Linux process credentials |
| **supplementalGroups** | Thêm một hoặc nhiều supplementary GID | Linux process credentials |
| **fsGroup** | Thêm GID liên quan truy cập volume, và có thể kích hoạt thay owner/quyền trên volume được hỗ trợ | Pod-level securityContext và volume |
| **fsGroupChangePolicy** | Điều chỉnh khi kubelet thực hiện đổi quyền/owner cho volume hỗ trợ cơ chế đó | Pod-level; phụ thuộc volume type/CSI |

**fsGroup không phải từ đồng nghĩa của runAsGroup.** Một Pod có thể có **runAsGroup: 10001** và **fsGroup: 2000**: process có primary GID 10001, được thêm group 2000 để có thể đọc/ghi volume sở hữu bởi group 2000.

### 6.2. Ví dụ chia nhóm cho dữ liệu dùng chung

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: group-access-example
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
    supplementalGroups: [3000]
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: shared
          mountPath: /data
  volumes:
    - name: shared
      emptyDir: {}
~~~

Về ý định cấu hình, process chạy UID **10001**, primary GID **10001**, có các nhóm bổ sung phục vụ volume **2000** và mục đích riêng **3000**. **Nhóm 3000 chỉ nên cấp nếu cần**; mỗi group bổ sung có thể mở quyền với tệp/sockets thuộc group đó.

Các group nhận được thực tế còn có thể bị ảnh hưởng bởi thông tin **/etc/group** trong image theo cách kubelet/runtime xử lý. Vì vậy cần chạy **id** bên trong container thay vì chỉ đọc YAML.

### 6.3. Hành vi kế thừa nhóm từ image

Khi xử lý user trong image, một số runtime có thể bổ sung các group được khai báo trong **/etc/group** cho user đó. Ví dụ image cũ có user **app** trong một group có quyền đọc dữ liệu khác; group đó có thể đi vào process dù không nằm trong **supplementalGroups** khai báo rõ.

Ở các Kubernetes/runtime có hỗ trợ, **supplementalGroupsPolicy: Strict** có thể hạn cách kết hợp group từ image so với chính sách mặc định **Merge**. **Khả năng hỗ trợ và hành vi khi node không hỗ trợ phụ thuộc phiên bản Kubernetes, runtime và feature gate/CRI**; trước khi sử dụng cần kiểm tra cluster/node và tài liệu phiên bản, không giả định trường này luôn có hiệu lực. Nơi không hỗ trợ, kiểm soát image /etc/group và quan sát group thực tế.

### 6.4. fsGroup và sự thay đổi quyền trên volume

Khi **fsGroup** được thiết lập, kubelet có thể điều chỉnh group ownership và quyền trên một số volume để container truy cập được. Nhưng:

- Không phải mọi volume/backend đều cho kubelet thay owner/quyền.
- Với CSI driver, việc áp dụng **fsGroup** có thể do driver xử lý; **CSIDriver.fsGroupPolicy** và khả năng mount group có ảnh hưởng.
- **fsGroupChangePolicy: OnRootMismatch** có thể giảm chi phí quét đổi quyền trên volume hỗ trợ so với **Always**, nhưng không áp dụng như nhau cho mọi loại volume và driver.
- Volume lớn có hàng triệu file có thể khiến thao tác chown/chmod lúc startup kéo dài, ảnh hưởng thời gian Pod Ready.
- **hostPath** không nên được “chữa” bằng cách bật privileged để chown host data; đây là đường mở quyền host.
- NFS hoặc filesystem có **root_squash**, ACL hoặc policy backend có thể khiến thay owner thất bại dù kubelet đang chạy với quyền cao trên node.

Muốn thay đổi fsGroup cho PVC production, phải thử trên bản sao dữ liệu/staging và đo thời gian startup, quyền thực tế, tác động tới các Pod khác.

### 6.5. fsGroupChangePolicy có điều kiện

Fragment sau dùng để minh họa:

~~~yaml
spec:
  securityContext:
    fsGroup: 2000
    fsGroupChangePolicy: OnRootMismatch
~~~

Nó chỉ kiểm soát **cách kubelet xử lý thay đổi quyền/owner trên các loại volume hỗ trợ**; không thay đổi primary GID và không phải giải pháp mặc định cho Secret, ConfigMap, projected volumes hoặc mọi CSI driver. Khi CSI nhận trách nhiệm mount group, kubelet có thể không thực hiện thay đổi quyền theo **fsGroupChangePolicy**.

## 7. Phối hợp với các trường securityContext khác

Danh tính non-root cần đi cùng các ràng buộc runtime:

| Kiểm soát | Vai trò | Phân biệt với UID/GID |
| --- | --- | --- |
| **allowPrivilegeEscalation: false** | Ngăn tiến trình giành thêm đặc quyền qua cơ chế như setuid/setgid exec theo điều kiện Linux | Không tự chuyển UID 0 thành 10001 |
| **capabilities.drop: ["ALL"]** | Bỏ các Linux capabilities không cần | UID khác 0 vẫn có thể được cấp capability nếu không kiểm soát |
| **seccompProfile: RuntimeDefault** | Dùng bộ lọc syscall mặc định của runtime | Không điều khiển quyền file bằng UID/GID |
| **readOnlyRootFilesystem: true** | Không cho ghi filesystem root của container | Không ngăn ghi trên volume mount có quyền |
| **privileged: false** | Tránh chế độ container đặc quyền rộng | Không tự chọn non-root UID |
| **hostNetwork/hostPID/hostIPC: false** | Giữ namespace container tách host theo mặc định | Không thay ServiceAccount/RBAC |
| **automountServiceAccountToken: false** | Tránh tự mount Kubernetes API token khi app không cần | Không điều khiển Linux file ownership |
| **resources.requests/limits** | Giảm blast radius tài nguyên | Không giải quyết filesystem authorization |

Ví dụ một container dùng cap drop ALL vẫn cần mở cổng; trên nhiều Linux hiện đại cổng dưới 1024 có thể dùng được trong container khi sysctl **net.ipv4.ip_unprivileged_port_start** đã được cấu hình phù hợp. Nếu runtime/OS yêu cầu quyền bind cổng thấp, cân nhắc dùng cổng cao (8080/8443) và map cổng qua Service/Ingress, **không** bật root chỉ để lắng nghe 80/443. Khi cần capability riêng như **NET_BIND_SERVICE**, đánh giá thật sự cần thiết và policy cluster.

**Không cấp NET_ADMIN/SYS_ADMIN hoặc privileged để vượt lỗi permission của thư mục.** Những quyền đó không phải biện pháp sửa owner/ACL phù hợp.

### 7.1. Manifest Pod hardened tham khảo

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: hardened-nonroot-example
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      emptyDir: {}
~~~

Đây là Pod test an toàn chứ không phải ứng dụng production: production cần image digest đã xác minh, ServiceAccount hợp lý, NetworkPolicy, probes và cấu hình storage phù hợp. **runAsUser** và **runAsGroup** không làm **/etc** ghi được khi **readOnlyRootFilesystem** bật; đó là trạng thái mong muốn.

## 8. Chuẩn bị image để chạy non-root từ lúc build

### 8.1. Tránh phụ thuộc vào root trong entrypoint

Một Dockerfile chuẩn bị user riêng (dùng Alpine làm ví dụ):

~~~dockerfile
# Ví dụ dạy học: tag phải được thay bằng digest đã xác minh ở production.
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app app \
    && mkdir -p /app /data \
    && chown -R 10001:10001 /app /data

WORKDIR /app

# Chỉ minh họa đường dẫn artifact đã được build bằng pipeline tin cậy.
COPY --chown=10001:10001 my-app /app/my-app

USER 10001:10001

CMD ["/app/my-app"]
~~~

**my-app** ở ví dụ là artifact giả định do pipeline tạo, không phải file có sẵn; Dockerfile không tự chạy nếu không cung cấp binary đó. Image production cần pin digest, kiểm tra signature/SBOM, quét lỗ hổng, bỏ package/shell không cần, chọn base image phù hợp và không chứa secret.

### 8.2. Vì sao nên tạo passwd/group entry?

Linux kernel có thể chạy với UID **10001** ngay cả khi **/etc/passwd** không có tên tương ứng. Nhưng một số ứng dụng gọi **getpwuid**, cần home directory, shell, passwd lookup hoặc group names; chúng có thể lỗi khi chỉ override numeric UID mà image không được chuẩn bị.

Cách xử lý an toàn: tạo user/group số cố định trong image hoặc sử dụng base image/runtime hỗ trợ arbitrary UID, tránh quyền ghi root filesystem. Không chuyển ngược về UID 0 chỉ vì ứng dụng báo không tìm thấy username.

### 8.3. File sở hữu bởi ai sau COPY/ADD?

Một Dockerfile **COPY** không khai báo **--chown** thường tạo tệp dưới owner root trong nhiều kiểu build Linux. Root ownership của file **không nhất thiết là lỗi** nếu UID 10001 chỉ cần đọc/execute; tuy nhiên thư mục cần ghi (upload/cache/temp) phải có owner/group/quyền phù hợp.

- Dùng **COPY --chown=10001:10001** cho file mà app cần sở hữu.
- Chỉ tạo thư mục writable rõ ràng như **/data**, **/tmp** hoặc volume.
- Không **chmod -R 777 /** hoặc cho app ghi toàn bộ **/usr**, **/etc**, **/app** nếu không cần.
- Nếu bật read-only rootfs, chuyển các đường cần ghi sang **emptyDir**, **tmpfs** hoặc PVC có policy.
- Trước khi chạy production, kiểm tra dependency/entrypoint có còn yêu cầu **chown** hoặc package initialization dưới root lúc startup hay không.

### 8.4. Build-time root khác runtime root

Các lệnh **RUN** trong Dockerfile có thể dùng quyền root ở giai đoạn build để cài đặt package hoặc tạo user. Điều quan trọng là **image cuối** chạy dưới UID/GID không phải root và quá trình build được bảo vệ (secrets/SSH forwarding, nguồn dependency, registry, digest).

Một entrypoint tự chạy root để **chown** volume rồi mới hạ quyền có thể được thay bằng cơ chế chuẩn bị volume được kiểm soát bởi nền tảng. Nếu buộc cần init container có quyền cao, xem xét admission, phạm vi volume, nguyên tắc quyền tối thiểu và khả năng thay cách cấp quyền từ CSI. Không xem việc có “su app” ở cuối script là đủ an toàn khi script ban đầu xử lý đầu vào không tin cậy với UID 0.

## 9. Lab A — Docker: xác nhận UID/GID và quyền ghi khi chạy non-root

Lab dùng **BusyBox**, không dùng hostPath nhạy cảm, không cần network và không chạy container privileged. Mục tiêu là tạo phép thử **dương** cho UID/GID/tệp hợp lệ và phép thử **âm** khi non-root không được sửa file hệ thống.

**Điều kiện:** Docker Engine hoặc Docker Desktop đã hoạt động, quyền chạy container và tải image **busybox:1.36**. Chỉ chạy trên môi trường test. Các tên volume **psec-002-volume** dành riêng cho lab; nếu trùng với tài nguyên của người khác, chọn tên mới.

### 9.1. Xem danh tính mặc định của image

~~~bash
# Chỉ đọc thông tin image, không gọi network bên trong container.
docker image inspect busybox:1.36 \
  --format 'Image USER={{json .Config.User}}'

# Nếu image chưa có trên máy, có thể pull từ registry được phép.
# docker pull busybox:1.36
~~~

Trường **Config.User** trống có nghĩa image không chỉ định USER rõ ràng; với cấu hình Docker thông thường, tiến trình mặc định root. Không kết luận dựa vào tên **busybox**, hãy xem metadata thực tế của image được dùng. Production dùng image digest thay vì chỉ tag.

### 9.2. Chạy non-root, rootfs chỉ đọc và /tmp tmpfs

~~~bash
docker run --rm \
  --network none \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  busybox:1.36 sh -ec '
    echo "UID=$(id -u) GID=$(id -g)"
    test "$(id -u)" = "10001"
    test "$(id -g)" = "10001"
    printf "ok\n" > /tmp/app-test.txt
    test "$(cat /tmp/app-test.txt)" = "ok"
    echo "PASS: non-root can write approved tmpfs"

    if touch /etc/should-not-exist 2>/dev/null; then
      echo "FAIL: wrote to read-only root filesystem"
      exit 1
    else
      echo "PASS: system filesystem not writable"
    fi
  '
~~~

**Kỳ vọng:** UID và GID đều là **10001**; ghi tệp test trong **/tmp** thành công, còn ghi **/etc** bị từ chối. Kết quả âm ở **/etc** chịu ảnh hưởng cả UID non-root **và** tùy chọn **--read-only**, minh họa defense-in-depth chứ không tách riêng đóng góp của từng lớp.

**--network none** tránh traffic ngoài để lab không vô tình kết nối dịch vụ thật. **no-new-privileges** và **--cap-drop ALL** giảm nguy cơ leo thang, nhưng không biến mọi image thành sandbox tuyệt đối.

### 9.3. Negative test tách riêng quyền UID/GID

Không cần rootfs read-only để chứng minh user 10001 không thể sửa file hệ thống thường do root sở hữu:

~~~bash
docker run --rm \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  busybox:1.36 sh -ec '
    if touch /etc/forbidden-by-uid 2>/dev/null; then
      echo "FAIL: unexpected write allowed"
      exit 1
    fi
    echo "PASS: UID 10001 cannot write root-owned /etc"
  '
~~~

Phép thử chạy trong container dùng image test, không sửa host. Một image/FS tùy chỉnh có **/etc** group-writable hoặc permissions khác có thể cho kết quả khác; đó là lý do phải kiểm tra file mode thực tế. Không dùng nó như cách duy nhất đánh giá quyền filesystem.

### 9.4. Named volume: root sở hữu mount root, app chỉ ghi thư mục được cấp

Tạo volume **mới** dành riêng cho lab:

~~~bash
docker volume create psec-002-volume

# Chuẩn bị DUY NHẤT một thư mục con trên volume lab.
# Container setup dùng root bên trong container, KHÔNG dùng --privileged.
docker run --rm \
  --network none \
  --mount type=volume,source=psec-002-volume,target=/work \
  busybox:1.36 sh -ec '
    mkdir -p /work/app
    chown 10001:10001 /work/app
    chmod 0750 /work/app
    ls -ld /work /work/app
  '
~~~

Bước chuẩn bị này chỉ nên dùng trên **volume mới của lab**, không chown dữ liệu production. Trong hệ thống thật, ưu tiên image provisioning, CSI/StorageClass hỗ trợ fsGroup hoặc quy trình cấp quyền storage được quản trị.

Chạy process non-root để kiểm tra:

~~~bash
docker run --rm \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --mount type=volume,source=psec-002-volume,target=/work \
  busybox:1.36 sh -ec '
    echo "UID=$(id -u), GID=$(id -g)"
    printf "user-owned\n" > /work/app/marker.txt
    test "$(cat /work/app/marker.txt)" = "user-owned"
    echo "PASS: app writes its own directory"

    if touch /work/unapproved.txt 2>/dev/null; then
      echo "FAIL: app wrote outside approved directory"
      exit 1
    else
      echo "PASS: app cannot write volume root"
    fi
  '
~~~

**Kỳ vọng:** Ghi **/work/app/marker.txt** PASS; ghi **/work/unapproved.txt** FAIL vì thư mục gốc của volume không thuộc quyền ghi user 10001. Nếu môi trường Docker rootless hoặc user namespace remapping khiến quyền khác mong đợi, kiểm tra mount owner và UID mapping trước khi điều chỉnh.

### 9.5. Kiểm chứng và dọn dẹp

~~~bash
docker volume inspect psec-002-volume

docker run --rm \
  --network none \
  --user 10001:10001 \
  --mount type=volume,source=psec-002-volume,target=/work,readonly \
  busybox:1.36 sh -ec '
    id
    ls -ld /work /work/app
    ls -l /work/app/marker.txt
    cat /work/app/marker.txt
  '

# Xóa CHỈ volume do lab vừa tạo và không còn container sử dụng.
docker volume rm psec-002-volume
~~~

Không dùng **docker volume prune** hoặc xóa volume có dữ liệu của người khác. Lab chứng minh quyền Linux của process đối với volume; không chứng minh đã kiểm soát Kubernetes RBAC hay quyền truy cập mạng.

## 10. Lab B — Kubernetes: Pod non-root với primary GID và fsGroup

### 10.1. Mục tiêu và điều kiện tiên quyết

Lab Kubernetes chứng minh:

1. Pod được thực thi bằng **UID 10001** và primary **GID 10001**.
2. Process có thêm group **2000** để truy cập **emptyDir** khi cơ chế fsGroup phù hợp.
3. Root filesystem chỉ đọc, nhưng volume dữ liệu được phép ghi.
4. Pod không tuân thủ non-root bị **admission** từ chối ở namespace có Pod Security Restricted, và một Pod không chỉ định UID phù hợp có thể bị **kubelet** từ chối khi image mặc định root.

**Yêu cầu:**

- Cluster test/staging có quyền tạo namespace, Pod và chạy **kubectl exec** trong namespace lab.
- Cluster bật **Pod Security Admission** nếu muốn quan sát bước kiểm thử admission; điều kiện này phụ thuộc bản phân phối và chính sách hiện hành.
- CNI/CSI và runtime được vận hành bình thường. Lab dùng **emptyDir**, không yêu cầu CSI PVC.
- Image **busybox:1.36** được phép pull hoặc có sẵn; chỉ là image demo, production cần pin digest và xác minh signature.
- Namespace **pod-security-lab-002** chỉ được dùng khi chưa tồn tại hoặc thuộc chính người học; không dùng namespace production.

### 10.2. Namespace với Pod Security Restricted

Lưu thành **namespace-002.yaml** trong thư mục thực hành (không ghi vào repository bài học):

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: pod-security-lab-002
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
~~~

~~~bash
kubectl apply -f namespace-002.yaml
kubectl get namespace pod-security-lab-002 --show-labels
~~~

**Cảnh báo:** Nếu namespace đã tồn tại với tài nguyên người khác, không áp YAML thay label security policy của namespace chung. Khi cần thử trên cluster không hỗ trợ Pod Security Admission, chỉ làm các bước kiểm chứng runtime an toàn và ghi nhận thiếu điều kiện tiền đề; không tự cài admission controller.

### 10.3. Manifest Pod hợp lệ

Lưu thành **nonroot-pod-002.yaml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: identity-app
  namespace: pod-security-lab-002
  labels:
    app: identity-app
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      emptyDir: {}
~~~

Ở đây:

- **runAsNonRoot: true** và **runAsUser: 10001** áp dụng mặc định cho container.
- **runAsGroup: 10001** đặt GID chính.
- **fsGroup: 2000** phục vụ quyền group với volume.
- **readOnlyRootFilesystem** chặn ghi filesystem root của image, nhưng **/data** là writable mount riêng.
- **automountServiceAccountToken: false** tránh token Kubernetes API khi app không cần.
- **seccomp RuntimeDefault**, **capabilities.drop ALL** và **allowPrivilegeEscalation false** hỗ trợ tuân thủ Pod Security Restricted ở nhiều cluster.

### 10.4. Positive tests: UID/GID, group và volume

~~~bash
kubectl apply -f nonroot-pod-002.yaml

kubectl -n pod-security-lab-002 wait \
  --for=condition=Ready pod/identity-app --timeout=120s

kubectl -n pod-security-lab-002 exec identity-app -- id

kubectl -n pod-security-lab-002 exec identity-app -- \
  sh -ec '
    test "$(id -u)" = "10001"
    test "$(id -g)" = "10001"
    id -G | tr " " "\n" | grep -qx 2000
    echo "PASS: UID/GID and fsGroup membership"
  '

kubectl -n pod-security-lab-002 exec identity-app -- \
  sh -ec '
    printf "POD_SECURITY_LAB_002\n" > /data/marker.txt
    test "$(cat /data/marker.txt)" = "POD_SECURITY_LAB_002"
    ls -ld /data
    ls -l /data/marker.txt
    echo "PASS: writable approved volume"
  '
~~~

**Kỳ vọng:** **id** báo UID 10001, GID 10001, có supplementary group 2000. Process ghi được **/data** nếu cách Kubernetes/volume plugin triển khai fsGroup như mong đợi. Nếu không, **đừng** coi việc UID/GID sai; hãy kiểm tra storage permissions và fsGroup behavior theo mục troubleshooting.

Lệnh **kubectl exec** được thực thi theo quyền API/RBAC của người điều hành lab; không được suy diễn rằng app ServiceAccount có quyền **pods/exec**.

### 10.5. Negative test: không được sửa filesystem root

~~~bash
kubectl -n pod-security-lab-002 exec identity-app -- \
  sh -ec '
    if touch /etc/not-allowed-002 2>/dev/null; then
      echo "FAIL: unexpected write to /etc"
      exit 1
    fi
    echo "PASS: root filesystem is not writable"
  '
~~~

Kết quả dự kiến PASS theo nghĩa **hành động ghi bị từ chối**. Đây là thử nghiệm phối hợp read-only rootfs và non-root identity; muốn kiểm tra riêng quyền file, cần đối chiếu owner/mode/ACL ở một filesystem writable riêng trong môi trường lab.

### 10.6. Negative test: Pod yêu cầu UID 0 bị Restricted admission từ chối

Chỉ dùng **server-side dry-run**, không tạo Pod nguy hiểm thật. Lưu thành **root-denied-002.yaml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-uid-zero
  namespace: pod-security-lab-002
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 0
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

~~~bash
kubectl apply --dry-run=server -f root-denied-002.yaml
~~~

**Kỳ vọng trên cluster bật PSA Restricted:** API server từ chối với lỗi policy liên quan **runAsUser: 0**. Nếu lệnh lại PASS, **không tạo Pod đó**; kiểm tra namespace labels, phiên bản Pod Security Admission, policy ngoại lệ và webhook khác. Server-side dry-run chỉ kiểm tra đường API có hỗ trợ dry-run, không chạy tiến trình.

**Cần phân biệt:** Lỗi từ admission xảy ra trước khi Pod được tạo; lỗi kubelet khi kiểm tra runAsNonRoot có thể xảy ra **sau** khi API đã chấp nhận Pod. Hai lớp bổ sung nhau.

### 10.7. Tình huống fail-closed ở kubelet khi image mặc định root

Một thí nghiệm tùy chọn trong staging: tạo Pod có **runAsNonRoot: true** nhưng **không đặt runAsUser**, dùng image mà metadata USER mặc định root và các trường PSS còn lại hợp lệ. Namespace Restricted có thể chấp nhận Pod vì manifest yêu cầu non-root, nhưng kubelet sau đó không thể chạy image root và báo **CreateContainerConfigError** hoặc sự kiện tương đương.

Manifest ví dụ **runtime-denied-002.yaml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: image-root-rejected
  namespace: pod-security-lab-002
spec:
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

~~~bash
kubectl apply -f runtime-denied-002.yaml

kubectl -n pod-security-lab-002 get pod image-root-rejected
kubectl -n pod-security-lab-002 describe pod image-root-rejected

# Đã kiểm tra xong thì dọn riêng Pod bị chặn:
kubectl -n pod-security-lab-002 delete pod image-root-rejected
~~~

**Kỳ vọng:** Nếu image thật sự dùng UID 0, container không chạy. Không thể dùng chỉ **kubectl apply succeeded** để kết luận chính sách non-root đã đạt. Cũng không phải cứ **CreateContainerConfigError** là do root: đọc Events để tìm nguyên nhân thực sự.

### 10.8. Xác minh YAML, trạng thái và cleanup

~~~bash
kubectl -n pod-security-lab-002 get pod identity-app -o yaml
kubectl -n pod-security-lab-002 describe pod identity-app

# Chỉ khi chắc chắn namespace và mọi resource đều thuộc lab:
kubectl delete namespace pod-security-lab-002
~~~

Xóa namespace xóa mọi tài nguyên trong namespace đó. Không chạy nếu nó chứa tài nguyên chung hoặc chưa được xác nhận quyền sở hữu. Không thay đổi namespace security policy của tổ chức chỉ để bài lab qua.

## 11. Những lỗi thường gặp khi chuyển workload từ root sang non-root

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra và sửa |
| --- | --- | --- |
| **CreateContainerConfigError** kèm thông báo image sẽ chạy root | runAsNonRoot true nhưng image USER root; không có runAsUser hợp lệ | Sửa image USER hoặc đặt runAsUser số có kiểm chứng |
| Lỗi “non-numeric user” hoặc không xác minh được USER | Dockerfile dùng USER dạng tên, runtime không kiểm tra được UID số | Khai báo runAsUser số và kiểm tra passwd/group metadata |
| Pod đã Ready nhưng **id -g = 0** | runAsGroup chưa đặt hoặc image/runtime dùng GID 0 | Đặt runAsGroup số phù hợp; kiểm tra owner/group files |
| **Permission denied** khi ghi /app hoặc /var/cache | Image path do root sở hữu hoặc rootfs read-only | Tách writable path sang emptyDir/PVC, cấp owner/ACL phù hợp |
| Pod bị kẹt **ContainerCreating** với PVC lớn | Thay group/owner volume chậm hoặc CSI mount lỗi | Events, CSI logs, fsGroupChangePolicy/FSGroupPolicy phù hợp |
| Ghi PVC không được dù fsGroup đã đặt | CSI/NFS/ACL/root_squash không hỗ trợ như kỳ vọng | Kiểm tra backend và policy; không chmod 777 |
| UID 10001 nhưng vẫn đọc được file group root | Primary/supplementary GID 0 hoặc file world-readable | Kiểm tra **id -G**, file group và ACL |
| Ứng dụng lỗi “no such user”, “HOME not set” | UID numeric không có passwd entry/home | Bổ sung user entry hoặc runtime hỗ trợ arbitrary UID |
| Bind port 80 báo permission denied | Cổng đặc quyền/runtime sysctl hoặc permission khác | Dùng port cao và Service mapping; tránh bật root |
| Init container chạy root dù app non-root | Cấu hình init/ephemeral khác; PodSecurity chưa enforce | Review mọi containers, Pod/Container overrides, PSA |
| PSA Restricted từ chối Pod | runAsNonRoot chưa true, runAsUser=0, cap/seccomp/privilege thiếu | Đọc message cụ thể; sửa manifest theo policy |
| Non-root nhưng ghi được nhiều volume không mong muốn | Shared UID/GID, fsGroup, ACL hoặc volume mount quá rộng | Chia PVC, giảm groups, mount readOnly, xét trust boundary |
| Token bị lộ dù process non-root | Token được mount/ServiceAccount quá quyền | Bỏ automount khi không cần, RBAC least privilege, rotate secret |
| App lỗi khi readOnlyRootFilesystem=true | Thư viện ghi temp/cache/PID/log trên rootfs | Khai báo temp writable mounts riêng, chỉnh đường dẫn app |

### 11.1. Quy trình chẩn đoán theo lớp

1. **API admission:** Pod có được tạo không? Nếu từ chối, xem chính sách Pod Security hoặc admission webhook.
2. **Kubelet/runtime:** Nếu Pod tạo được nhưng container không chạy, xem **kubectl describe pod**, Events và trạng thái container. Không ép bỏ runAsNonRoot chỉ để sửa nhanh.
3. **Danh tính process:** Nếu chạy được, dùng **id**, **id -u**, **id -g**, **id -G** tại runtime (khi image có shell).
4. **Filesystem:** Kiểm tra **ls -ld**, **stat**, group, mode, ACL và mount options trên thư mục cần đọc/ghi.
5. **Volume backend:** Xem fsGroup, CSI/NFS, StorageClass, chown behavior và mount permissions.
6. **Ứng dụng:** Kiểm tra đường temp/cache/log, HOME, passwd user, TLS certificate paths và port lắng nghe.
7. **Ranh giới khác:** Đánh giá Pod Security, ServiceAccount/RBAC, Linux capabilities, seccomp, NetworkPolicy và secrets.
8. **Sửa nhỏ nhất:** Điều chỉnh image ownership/UID/GID hoặc mount đúng chỗ; kiểm tra lại positive/negative tests.

### 11.2. Lệnh quan sát an toàn

~~~bash
# Đọc cấu hình Pod; thay namespace/pod thực sự được phép kiểm tra.
kubectl -n YOUR_NAMESPACE get pod YOUR_POD -o yaml
kubectl -n YOUR_NAMESPACE describe pod YOUR_POD

# Nếu image có sh/id và chính sách cho phép exec:
kubectl -n YOUR_NAMESPACE exec YOUR_POD -- id

kubectl -n YOUR_NAMESPACE exec YOUR_POD -- \
  sh -c 'id -u; id -g; id -G; ls -ld /tmp /data'
~~~

**YOUR_NAMESPACE** và **YOUR_POD** phải được thay bằng tên thật. Container distroless có thể không có shell/id; dùng metadata, runtime signals hoặc ephemeral debug container qua quy trình phê duyệt. Không bật privileged hay thêm shell vào image production chỉ để chạy một lệnh audit.

## 12. Pod Security Standards và chính sách admission

### 12.1. Cấu hình non-root với mức Restricted

**Pod Security Standards (PSS) Restricted** của Kubernetes yêu cầu container chạy theo ràng buộc non-root; trong nhiều phiên bản, Pod hoặc container phải khai báo **runAsNonRoot: true**, và **runAsUser** nếu đặt **không được bằng 0**. Profile này còn có các yêu cầu khác với privilege escalation, capabilities, seccomp, volume types, host namespaces và cấu hình Linux.

**runAsGroup** và **fsGroup** không phải lúc nào cũng là yêu cầu bắt buộc để Pod đạt Restricted; tổ chức có thể đặt thêm policy riêng để yêu cầu GID cụ thể/không phải 0. Một workload vượt qua PSA Restricted vẫn có thể có nhóm hoặc volume access không phù hợp nghiệp vụ.

Kubernetes **Pod Security Admission** hỗ trợ ba chế độ:

| Chế độ | Tác dụng | Khi dùng |
| --- | --- | --- |
| **enforce** | Có thể từ chối tạo/cập nhật Pod vi phạm policy | Bảo vệ namespace production sau khi thử nghiệm |
| **audit** | Ghi vi phạm để quan sát qua audit mà không nhất thiết chặn | Rà soát hành vi hệ thống |
| **warn** | Trả cảnh báo cho người dùng khi thao tác | Giai đoạn chuẩn bị migration |

Nhãn namespace có thể kèm **-version** để ghim policy theo bản Kubernetes thích hợp. Dùng **latest** trong lab để tiện thử, nhưng production cần đánh giá rủi ro thay đổi policy khi nâng cấp cluster và có kế hoạch rollout.

### 12.2. Admission không tự sửa image

Một admission controller kiểm tra PodSpec; nó thường không tự thay **USER** trong OCI image hoặc chown volume. Nếu image cũ buộc root, khi gắn policy non-root Pod có thể bị từ chối hoặc không khởi động. Migration thành công cần đồng bộ team build, ứng dụng, storage, platform và security.

**Không cho phép mọi Pod chạy root như một ngoại lệ toàn namespace** chỉ vì vài image legacy chưa được sửa. Phân loại từng workload, ưu tiên rebuild, giới hạn ngoại lệ theo owner và thời hạn.

### 12.3. Kiểm soát vượt mức PSS khi cần

Một tổ chức có thể dùng admission policy bổ sung để:

- Yêu cầu **runAsUser** thuộc khoảng UID đã được phê duyệt cho loại workload/tenant.
- Bắt buộc **runAsGroup** khác 0 hoặc bằng nhóm được cấp, trừ exception có review.
- Ngăn **supplementalGroups** lạ hoặc GID 0 khi không cần.
- Chặn container-level override làm yếu Pod-level runAsNonRoot.
- Bắt buộc **readOnlyRootFilesystem**, **capabilities.drop ALL**, **allowPrivilegeEscalation false** theo risk profile.
- Hạn **hostPath**, shared PVC, hostNetwork, runtime socket và image registry không tin cậy.
- Kiểm tra **ServiceAccountName** và tính nhất quán giữa image/app identity.

**Quan trọng:** Policy phải được hiện thực bằng cú pháp và tính năng đúng của Kubernetes version hoặc engine (ValidatingAdmissionPolicy, Kyverno, Gatekeeper...), có canary và kiểm thử âm. Một đoạn YAML minh họa ý tưởng không có nghĩa cluster đã enforce.

## 13. Kết hợp với security controls trong pipeline CI/CD

### 13.1. Kiểm tra image trước khi merge

Một pipeline bảo mật nên kiểm tra:

1. Dockerfile/image config có **USER** số khác 0 không?
2. Final image có khác builder stage không? **USER root** ở stage build không đồng nghĩa stage runtime cũng root.
3. Các đường app cần ghi đã có owner/group/mode phù hợp chưa?
4. Thư viện có cần passwd entry, HOME hoặc thư mục cache không?
5. Có còn binary/setuid bất thường hoặc capabilities không cần không?
6. Image đã scan CVE, có SBOM, ký và pin digest chưa?
7. Image có Secret, credential hay file debug nhạy cảm bị copy vào layer không?

Đánh giá nội dung của **final image**, không chỉ grep Dockerfile: multi-stage COPY, base image, entrypoint và build system có thể làm thay đổi UID/GID thực tế.

### 13.2. Kiểm tra Kubernetes manifest trước deploy

- Với mỗi init/app container, tính effective securityContext từ Pod và container overrides.
- Kiểm tra **runAsNonRoot** có true và UID số không phải 0 khi cần.
- Kiểm tra **runAsGroup** và supplementary group được cấp đúng dữ liệu cần đọc/ghi.
- So khớp **fsGroup** với loại volume/backend, không tùy ý chọn một GID duy nhất cho mọi namespace.
- Xác minh **privileged false**, capabilities drop ALL, seccomp RuntimeDefault và read-only rootfs.
- Kiểm tra Pod không mount hostPath nhạy cảm, không dùng host namespaces hoặc ServiceAccount mạnh.
- Thử **server-side dry-run/admission** rồi **canary Pod**; kiểm tra Events, UID/GID và phép thử filesystem.
- Lưu bằng chứng đúng image digest, policy version, StorageClass, runtime/node và kết quả.

### 13.3. Kiểm tra cả sidecar, init và ephemeral containers

Một Pod gồm ứng dụng chính, service mesh proxy, log collector hoặc init container có thể có UID/GID khác nhau. Đôi khi việc dùng cùng **fsGroup** cho hai container giúp cùng đọc/ghi một thư mục, nhưng cũng tạo shared write access.

- Thiết kế group per volume/Pod theo nhu cầu thật.
- Không chạy init container root chỉ để chown toàn bộ PVC khi CSI có cơ chế phù hợp.
- Nếu sidecar cần ghi log, cân nhắc stdout/stderr qua logging pipeline thay vì mount host log directory.
- Khi gỡ lỗi bằng ephemeral container, tuân thủ Pod Security, kiểm soát **pods/ephemeralcontainers** RBAC và tránh cấp privileged chỉ để có shell.
- Một thành phần cần đặc quyền đặc biệt nên có namespace/node pool và exception riêng, không nới quyền toàn bộ workload.

## 14. Giám sát runtime: cấu hình đúng nhưng hành vi phải được xác minh

### 14.1. Tín hiệu cần theo dõi

| Nguồn | Tín hiệu | Cảnh báo tiềm năng |
| --- | --- | --- |
| Kubernetes admission/audit | Pod mới chạy UID 0 hoặc không có runAsNonRoot | Policy bị bỏ qua/migration sai |
| Pod status/events | ContainerConfigError, Permission denied, startup loop | Image USER hoặc quyền volume không khớp |
| Runtime telemetry | UID/GID của process và những tiến trình mới | Process chạy identity ngoài baseline |
| File access errors | EACCES/EROFS, permission failures | Volume owner/mount không đúng |
| Image attestations | USER/capabilities/image digest bị thay | Supply chain/config drift |
| RBAC audit | ServiceAccount app đọc Secret/Pod vượt nhu cầu | Rủi ro credential dù process non-root |
| Host audit/CNI logs | Container truy cập socket/host endpoint | Vượt ranh giới do mount/network |
| CSI/storage metrics | Chown startup quá lâu, mount failures | fsGroup/backend không tương thích |

**Không suy luận rằng một image được cấu hình USER 10001 thì mọi process runtime chắc chắn luôn có UID 10001.** Các công cụ, sidecar, init containers và việc thao tác exec/entrypoint trong môi trường khác có thể tạo tiến trình với cấu hình khác. Quan sát process và PodSpec thực tế là cần thiết.

### 14.2. Mẫu cảnh báo vận hành

- Một Deployment trước đây chạy UID 10001 nay xuất hiện Pod có **runAsUser: 0** hoặc **runAsNonRoot: false**.
- Container bất ngờ được cấp **privileged**, **SYS_ADMIN** hoặc hostPath mount.
- Image digest mới gây **CreateContainerConfigError** ở nhiều node.
- Nhiều Pod lỗi khi gắn PVC có fsGroup sau cập nhật CSI.
- Một sidecar ghi dữ liệu ngoài volume dự kiến hoặc chia nhóm ghi với container không liên quan.
- Process app non-root gọi bất thường vào Docker socket, kubelet API hoặc metadata endpoint.

Mỗi alert cần có baseline ứng dụng, cluster policy, namespace và owner. Không dùng một ngưỡng UID/GID chung cho cả CNI/CSI/system DaemonSets có thiết kế đặc biệt mà không đánh giá.

## 15. Runbook khi thay đổi UID/GID gây gián đoạn hoặc lộ dữ liệu

### Tình huống A — Sau nâng cấp image, Pod không chạy vì runAsNonRoot

1. Ghi image digest cũ/mới, Pod UID, node, runtime, namespace, thời điểm rollout.
2. Xem **kubectl describe pod** và Events: admission bị từ chối hay kubelet phát hiện image root?
3. Kiểm tra OCI **USER** của image mới, Dockerfile multi-stage và effective **runAsUser** trong manifest.
4. Nếu image quay về root ngoài ý muốn, chặn rollout và rebuild/rollback theo quy trình; không tắt runAsNonRoot như phản ứng mặc định.
5. Kiểm tra app startup với UID/GID mong muốn và các thư mục writable.
6. Triển khai canary; kiểm tra UID/GID bằng **id**, health checks và positive/negative filesystem tests.
7. Bổ sung CI policy để tránh lặp lại lỗi.

### Tình huống B — Non-root không ghi được PVC

1. Xem file owner/group/mode và mount options trên Pod test; không thực hiện chown toàn bộ dữ liệu production.
2. Kiểm tra **runAsUser/runAsGroup**, **id -G**, **fsGroup**, StorageClass và CSIDriver fsGroupPolicy.
3. Đối chiếu NFS ACL/root_squash, SELinux label hoặc backend-specific access policy.
4. Chuẩn bị cơ chế sửa quyền có kiểm soát (một thư mục con/bản sao/snapshot) hoặc cấu hình CSI phù hợp.
5. Thử trên bản sao PVC với data representative; đo latency và tính toàn vẹn dữ liệu.
6. Thực hiện staged rollout, theo dõi EACCES, crashloop, readiness; sẵn sàng rollback.
7. Không mở **chmod 777** hay privileged init container như biện pháp vĩnh viễn.

### Tình huống C — UID non-root nhưng vẫn đọc được dữ liệu nhạy cảm

1. Xác định data path, owner/group/ACL và supplementaryGroups thực tế trong process.
2. Kiểm tra chia sẻ PVC/volume, Secret projection, group 0 hoặc group từ /etc/group của image.
3. Khoanh vùng dữ liệu bị đọc; xử lý credential nếu bị lộ.
4. Giảm nhóm bổ sung, tách volume và namespace, sửa ACL/ownership có kiểm soát.
5. Rà ServiceAccount/RBAC và network paths vì non-root không tự hạn những đường đó.
6. Kiểm chứng negative test từ identity không được phép và bổ sung audit.

### Tình huống D — Nghi có container escape hoặc host mount bị lạm dụng

Nếu process non-root vẫn tiếp cận runtime socket/hostPath nhạy cảm, coi đây là vấn đề trust boundary, không chỉ UID/GID. Cô lập workload, giữ bằng chứng PodSpec, host mounts, image digest và runtime events, rà node integrity, credential liên quan rồi reprovision node nếu dấu hiệu root compromise đủ mạnh.

**Nguyên tắc ứng phó:** Tìm và sửa đường cấp quyền nguy hiểm; chỉ đổi **runAsUser** mà vẫn để privileged/socket mount không giải quyết nguồn rủi ro.

## 16. Checklist triển khai RunAsNonRoot, runAsUser và runAsGroup

### Phân tích image và runtime

- [ ] Image cuối có USER được kiểm tra theo digest; không dựa vào tag hoặc tên base image.
- [ ] Đã xác định ứng dụng có cần passwd entry, HOME và thư mục ghi nào.
- [ ] UID không phải 0, primary GID đúng yêu cầu; đã đo bằng **id** trong container.
- [ ] **runAsNonRoot: true** được enforce, không chỉ khuyến nghị.
- [ ] Không có init/sidecar/ephemeral container override thành root trái phép.
- [ ] Không bật privileged, capabilities nguy hiểm hoặc hostPath/socket mount để sửa lỗi UID.

### Quyền filesystem/volume

- [ ] Image artifacts có owner/group/mode phù hợp; không dùng chmod 777 tùy tiện.
- [ ] Root filesystem chỉ đọc khi ứng dụng hỗ trợ; writable paths được khai báo tường minh.
- [ ] **runAsGroup** khác với **fsGroup** và supplementaryGroups; các giá trị đều có lý do.
- [ ] Đã rà mọi group thực tế, kể cả group từ image khi runtime gộp.
- [ ] CSI/PVC/NFS/ACL/root_squash và fsGroupChangePolicy được thử trên staging.
- [ ] Shared PVC chỉ mở đúng nhóm workload tin cậy; mount readOnly nơi có thể.
- [ ] Đã kiểm tra tệp chứa Secret không lộ qua group/mount ngoài ý muốn.

### Policy, CI/CD và danh tính

- [ ] Pod Security Admission Restricted hoặc policy tương đương đã được thử và có owner.
- [ ] Admission cấm runAsUser=0/override yếu, hostPath và privileged theo risk profile.
- [ ] Image scan/SBOM/signature, registry policy và pin digest được kết hợp.
- [ ] ServiceAccount/RBAC tối thiểu, không tự mount token nếu app không cần Kubernetes API.
- [ ] NetworkPolicy, seccomp, capability drops và no-privilege-escalation được kiểm tra riêng.
- [ ] CI/staging có cả positive test ứng dụng và negative test hành động bị cấm.
- [ ] Manifest/env thay đổi UID/GID có review, bằng chứng và rollback.

### Vận hành

- [ ] Có quan sát UID/GID thực tế, EACCES/EROFS, startup/restart, CSI mount và audit.
- [ ] Có runbook khi chuyển image non-root làm hỏng volume permissions.
- [ ] Có quy trình xử lý nếu dữ liệu bị lộ qua supplementary group hoặc host mount.
- [ ] Ngoại lệ workload hệ thống có owner, node pool/phạm vi và ngày review.
- [ ] Không tuyên bố "Pod an toàn" chỉ vì runAsNonRoot true; các lớp phòng vệ khác đã được đánh giá.

## 17. Bài tập tổng hợp

**Bối cảnh:** Một ứng dụng xử lý hóa đơn chạy trên Kubernetes. Dockerfile trước đây dùng **USER root** để ghi cache vào **/var/cache/invoices**. PVC hiện chứa dữ liệu thuộc **root:2000**; một sidecar log collector có quyền đọc cùng PVC. Team chuyển app sang **runAsNonRoot: true**, **runAsUser: 10001** nhưng không đặt **runAsGroup** hoặc **fsGroup**. Pod bắt đầu lỗi Permission denied. Developer đề xuất bật **privileged: true** và **chmod -R 777** toàn bộ PVC. Cluster có Pod Security Restricted ở namespace production.

**Nhiệm vụ:**

1. Vẽ danh tính của app, sidecar và volume: UID/GID, supplementary groups và owner/ACL.
2. Giải thích khác nhau giữa lỗi kubelet từ chối image root và lỗi ứng dụng không được ghi PVC.
3. Thiết kế image/manifest có **runAsNonRoot true**, **runAsUser 10001**, **runAsGroup 10001** và **fsGroup 2000** khi backend hỗ trợ.
4. Đề xuất cách đưa cache sang **emptyDir** hoặc đường writable riêng, không cần mở quyền cho toàn bộ rootfs.
5. Chọn **capabilities.drop ALL**, **allowPrivilegeEscalation false**, **seccomp RuntimeDefault**, readOnly rootfs và ServiceAccount tối thiểu.
6. Rà quyền của sidecar: có thực sự cần ghi hay chỉ đọc? Có cần dùng chung fsGroup và PVC không?
7. Viết positive tests: app khởi động, có thể ghi cache được cấp, không mất dữ liệu hóa đơn, read-only volumes vẫn đọc được.
8. Viết negative tests: UID 0 bị từ chối, app không ghi được thư mục ngoài phạm vi, sidecar không xem Secret trái phép.
9. Kiểm chứng trên CSI driver/StorageClass thực, đo startup latency và lập rollback.
10. Lập kế hoạch chuyển rollout theo canary, có alert nếu volume mount/permission lỗi.

### Rubric nghiệm thu

| Tiêu chí | Bằng chứng cần nộp |
| --- | --- |
| Hiểu ba trường | Giải thích đúng runAsNonRoot/runAsUser/runAsGroup, không nhầm fsGroup |
| Không root thực tế | id -u=10001, id -g=10001, nhóm volume phù hợp |
| Có quyền đúng dữ liệu | App ghi được nơi cần; không chmod 777 toàn volume |
| Không mở đặc quyền | privileged=false, cap drop, seccomp, no-new-privileges |
| Storage tương thích | CSI/ACL/fsGroup được xác minh trên staging |
| Policy hiệu lực | PSA Restricted hoặc admission từ chối manifest UID 0 |
| Test đầy đủ | Positive/negative tests có exit code và bằng chứng |
| Vận hành được | Rollout, rollback, monitoring và owner rõ ràng |

### Câu hỏi tự kiểm tra

1. **runAsNonRoot: true** có tự chọn UID 10001 và đổi quyền tệp trong image không?
2. **runAsUser** và **runAsGroup** khác nhau ở khía cạnh nào?
3. UID 10001 nhưng GID 0 có nghĩa tiến trình trở thành root không? Rủi ro nhóm 0 là gì?
4. Vì sao image khai báo **USER app** dạng tên có thể khó kiểm chứng non-root hơn USER số?
5. Nếu Pod-level runAsUser=10001 nhưng container-level runAsUser=10002, giá trị nào có hiệu lực đối với container đó?
6. **fsGroup** bổ sung điều gì so với **runAsGroup**, và vì sao nó có thể không hoạt động trên mọi CSI volume?
7. Vì sao **chmod 777** và **privileged** không phải cách sửa lỗi PVC Permission denied?
8. Khi nào kubelet từ chối container dù Kubernetes API đã chấp nhận PodSpec?
9. Vì sao một container non-root vẫn có thể làm lộ Secret hoặc sử dụng Docker socket?
10. Vì sao cần kiểm tra UID/GID thực tế sau nâng cấp image thay vì chỉ xem Dockerfile?
11. Điều gì sẽ xảy ra nếu một sidecar nhận group bổ sung có quyền ghi nhầm vào thư mục của app?
12. Pod Security Restricted có bảo đảm **runAsGroup** khác 0 trên mọi cluster không?

## 18. Tài liệu đối chiếu và những điểm cần ghi nhớ

**Tài liệu chính thức để đối chiếu theo phiên bản:**

- Kubernetes — Configure a Security Context for a Pod or Container: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Pod Security Admission: https://kubernetes.io/docs/concepts/security/pod-security-admission/
- Kubernetes — Linux kernel capabilities, seccomp, và runtime security (từ Kubernetes Security Concepts): https://kubernetes.io/docs/concepts/security/
- Docker — Dockerfile USER: https://docs.docker.com/reference/dockerfile/#user
- Docker — Run containers with resource/runtime options: https://docs.docker.com/engine/containers/run/
- Kubernetes — Volumes and fsGroup behavior: https://kubernetes.io/docs/concepts/storage/volumes/

**Ghi nhớ:**

- **runAsNonRoot** là điều kiện bảo đảm process không chạy bằng UID 0; **runAsUser** là UID được chọn; **runAsGroup** là primary GID được chọn. Ba trường hỗ trợ nhau nhưng **không đồng nghĩa**.
- **Image USER, Pod securityContext và container overrides** quyết định UID/GID ở runtime. Kiểm chứng bằng **id** và Events, không chỉ đọc manifest.
- **fsGroup** hỗ trợ quyền với volume và là supplementary group, **không thay primary GID**; CSI/backend có thể xử lý quyền theo cơ chế khác.
- **Non-root không đồng nghĩa không thể leo thang** nếu privileged, capabilities, host socket, Secret mount, RBAC hay network egress vẫn quá rộng.
- **Test dương** chứng minh ứng dụng còn hoạt động và ghi đúng nơi; **test âm** chứng minh UID 0, ghi rootfs hoặc truy cập volume sai quyền bị từ chối.
- **Chuyển đổi an toàn cần image, Pod manifest, volume permissions, admission và giám sát cùng đúng**, không chỉ thêm một dòng YAML.
