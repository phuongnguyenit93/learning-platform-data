# Đánh giá rủi ro còn lại trước khi lựa chọn rootless

## Mục tiêu học tập và bối cảnh

Trong chương **Chạy rootless** của module `DEVSECOPS_CONTAINER_SECURITY`, bài học này hướng dẫn **ra quyết định kiến trúc dựa trên rủi ro còn lại** (*residual risk*) khi cân nhắc Docker/Podman rootless, `userns-remap`, container non-root hoặc Kubernetes Pod user namespaces. Câu hỏi không chỉ là “chạy được rootless hay chưa”, mà là: **sau khi chuyển quyền daemon/process khỏi root trên host, những đường tấn công nào vẫn tồn tại, mức độ chấp nhận được ra sao và bằng chứng nào chứng minh những kiểm soát bổ sung có hiệu lực?**

Trong module, bảo mật container được xem xét từ thiết kế image, build và quản trị dependency, quét lỗ hổng/SBOM, bảo vệ registry, tới Linux privileges, secrets, chính sách Pod/Kubernetes, runtime monitoring và ứng phó sự cố. Rootless giúp giảm một phần quyền host ở lớp runtime, **không tự giải quyết** lỗ hổng ứng dụng, tấn công supply chain, lộ secrets, cấu hình mạng, quyền Kubernetes/IAM hay lỗi vận hành.

Sau bài học, người học có thể:

1. Phân biệt **rủi ro vốn có** (*inherent risk*), **kiểm soát hiện có/đề xuất**, **rủi ro còn lại** và **rủi ro được chấp nhận**; không xem việc bật rootless là kết quả cuối cùng.
2. Xác định tài sản, actor, quyền ban đầu, ranh giới tin cậy và chuỗi tác động khi daemon/process rootless bị xâm nhập.
3. Đánh giá rủi ro còn lại của **kernel/user namespace**, host user và credential, Docker/Podman socket, filesystem/volume, mạng, tài nguyên, CI/CD, registry và vận hành.
4. So sánh rootless daemon, rootful `userns-remap`, non-root container và Kubernetes Pod user namespaces theo **đối tượng được bảo vệ**, khả năng tương thích và mức rủi ro.
5. Dùng ma trận rủi ro có điều kiện, evidence, owner, mức chắc chắn và ngưỡng go/no-go để đưa ra lựa chọn có thể giải trình.
6. Viết yêu cầu bảo mật, phép thử dương/âm, hồ sơ ngoại lệ và kế hoạch giám sát/ứng phó cho một trường hợp triển khai rootless cụ thể.

> **Nguyên tắc quyết định:** Chọn rootless khi nó **giảm đúng rủi ro cần giảm** mà không tạo rủi ro còn lại vượt ngưỡng chấp nhận do mất giới hạn tài nguyên, mở network exposure, mount dữ liệu nhạy cảm, mất telemetry hoặc rollback về rootful. Không chọn chỉ vì công cụ trả về nhãn `rootless: true`.

## 1. Rootless giảm quyền, nhưng giảm quyền cho ai?

### 1.1. Bốn mô hình thường bị nhầm lẫn

| Mô hình | Quyền daemon/engine trên host | UID/GID của ứng dụng | Rủi ro được giảm đáng kể | Rủi ro còn lại cần đánh giá |
| --- | --- | --- | --- | --- |
| **Container non-root** với daemon rootful | `dockerd` vẫn có thể chạy root | App dùng UID khác 0, ví dụ `10001` | Lạm dụng quyền UID 0 trong app và một số lỗi permission | Nếu lộ rootful daemon socket hoặc credential điều khiển engine, vẫn có thể gây tác động host lớn |
| **Rootful Docker + `userns-remap`** | Daemon vẫn root trên host | UID 0 container được map sang UID không đặc quyền trên host trong những cấu hình phù hợp | Giảm quyền file/UID của process container đối với host | Daemon API/rootful socket vẫn là điểm điều khiển quyền cao; bind mounts/ngoại lệ có thể làm mất tính bảo vệ |
| **Docker Engine rootless / Podman rootless** | Engine/daemon hoặc process quản lý container chạy dưới user host không đặc quyền theo mô hình sản phẩm | Container có thể thấy UID 0 **bên trong** user namespace hoặc UID ứng dụng cụ thể | Giảm quyền host mà engine và container có thể dùng khi bị điều khiển | Attacker vẫn có thể truy cập tài sản của user engine, gây DoS trong phạm vi được phép, lợi dụng kernel/volume/network hoặc API engine |
| **Kubernetes Pod user namespace** (`hostUsers: false` khi được hỗ trợ) | Kubelet/CRI không tự biến thành rootless daemon | Process Pod có mapping UID/GID riêng theo runtime | Tách danh tính process trong Pod khỏi host | Rủi ro control plane/RBAC, kubelet/CRI, volumes/CSI, host mounts, network và kernel vẫn cần review |

**Trọng tâm bài học:** Nếu mối đe dọa chính là *người có quyền điều khiển rootful Docker daemon gây tác động host*, chuyển **daemon** sang rootless có thể giảm quyền. Nếu chỉ đặt `USER 10001` trong image, daemon vẫn có thể là rootful. Nếu mối đe dọa chính là **lộ credential trong container**, rootless không thay thế secret scoping. Nếu vấn đề là **workload đa tenant dùng chung user**, mỗi workload rootless dưới một user host vẫn cần đánh giá tách danh tính, tài nguyên và network.

### 1.2. Tách khái niệm privilege khỏi rủi ro thực tế

Rootless không tự mang đến kernel riêng như máy ảo. Process vẫn gọi **kernel dùng chung** và thường còn quyền đọc/ghi những file mà host user sở hữu, truy cập network endpoint được phép và gọi service API bằng token có sẵn. Chuyển từ rootful sang rootless làm **thay đổi điều kiện cần của nhiều đường tấn công**, chứ không làm xác suất tấn công thành 0.

Không nên mô tả hai câu sau như hai cực tuyệt đối:

- “Rootless hoàn toàn an toàn, không cần kiểm soát nào khác.” — sai vì ứng dụng, kernel, storage, network và danh tính vẫn tồn tại.
- “Rootless chẳng có tác dụng vì kernel vẫn dùng chung.” — sai vì khả năng điều khiển host bằng quyền rootful daemon hoặc UID 0 host có thể giảm rất đáng kể.

Đánh giá phải trả lời **quyền nào đã bị loại**, **quyền nào còn lại** và **tài sản nào hiện vẫn tiếp cận được**.

### 1.3. Sơ đồ trust boundary trước và sau

```mermaid
flowchart TB
    A[Actor có foothold trong build hoặc ứng dụng] --> CH{Chọn runtime}
    CH -->|Rootful daemon/socket| R[Engine có quyền host cao]
    CH -->|Rootless engine| U[Engine thuộc user không đặc quyền]
    R --> H[Host resources / workloads khác theo quyền daemon]
    U --> M[User namespace và UID/GID mapping]
    M --> S[Tài sản của user: home / secrets / volumes / socket]
    M --> K[Kernel dùng chung + network + cgroups]
    S --> RR[Rủi ro còn lại cần đánh giá]
    K --> RR
```

Những mũi tên biểu thị **bề mặt có thể tiếp cận theo điều kiện**. Không khẳng định actor chiếm được host chỉ vì có một socket, hoặc có toàn quyền root trong host chỉ vì thấy UID 0 trong container. Phải xác định socket thuộc daemon nào, host UID mapping, quyền file, LSM/seccomp, mounts, network và quyền actor thực tế.

## 2. Khung đánh giá: tài sản, actor, foothold và tác động

Một đánh giá residual risk có ích bắt đầu bằng **tình huống cụ thể**, không bắt đầu bằng checklist sản phẩm.

### 2.1. Liệt kê tài sản cần bảo vệ

| Nhóm tài sản | Ví dụ | Câu hỏi ranh giới tin cậy |
| --- | --- | --- |
| **Host/node** | Kernel, filesystem, device, daemon, node management services | Process rootless còn thao tác gì trên host qua user quyền thấp hoặc kernel? |
| **Dữ liệu và secret của user engine** | `$HOME`, SSH keys, registry tokens, config, volume | Có mount/ACL/socket nào đưa những tài sản này vào workload không tin cậy? |
| **Workloads cùng user/host** | Container khác do cùng rootless daemon sở hữu, cache, volume | Một container bị chiếm có thể điều khiển engine hoặc truy cập dữ liệu của container khác không? |
| **CI/CD và supply chain** | Runner, build cache, signing key, provenance, registry push | Untrusted job có quyền với release credential, builder/daemon socket hoặc artefact của job khác không? |
| **Control plane/Kubernetes** | ServiceAccount, RBAC, CRI/kubelet, policy admission | Pod userns có tác dụng gì với quyền Kubernetes API và host runtime? |
| **Mạng và dịch vụ bên ngoài** | Database, metadata API, control endpoint, egress internet | Rootless network có ngăn được luồng trái phép hay vẫn cho request hợp lệ về mặt network? |
| **Tính sẵn sàng và khả năng phục hồi** | CPU, memory, pids, disk, user manager, backup | Cgroups và storage đã được giới hạn; service có phục hồi sau logout/reboot không? |

### 2.2. Actor không giống nhau thì rủi ro không giống nhau

| Actor hoặc quyền ban đầu (*T0*) | Đường vào | Điều rootless thay đổi | Điều vẫn có thể xảy ra |
| --- | --- | --- | --- |
| Người dùng Internet chưa xác thực | HTTP public API, đầu vào không tin cậy | Nếu RCE xảy ra, quyền host của process/engine có thể bị thu hẹp | Actor vẫn có thể đọc app data/token và kết nối network theo quyền ứng dụng |
| Contributor tạo pull request | Source code/build script do CI chạy | Rootless builder giảm quyền host của engine so với rootful builder | CI token, cache, user home hoặc signing credentials vẫn có thể bị lộ |
| Client có quyền Docker socket | Local user, mounted socket, SSH/TLS Docker API | Rootless daemon không là rootful daemon theo mô hình thông dụng | Có thể quản lý toàn bộ container/images/volumes của rootless user, không mặc định read-only |
| Tenant khác trên cùng node | Workload đồng vị trí, user host khác hoặc chung user | Mapping có thể hạn truy cập các host UID khác | Shared kernel, tài nguyên chung, networking, backend storage và cấu hình multi-user |
| Maintainer/operator | Quyền triển khai/cấu hình/registry | Có thể áp engine least privilege nếu mô hình được quản lý | Quyền CI/Kubernetes/host IAM sai vẫn có thể đổi workload hoặc nới quyền |
| Attacker có credential cloud/API | Token được mount hoặc trong config | Không tự thu hồi token hoặc hạ phạm vi API | API vẫn chấp nhận credential theo RBAC/IAM đã cấp |

### 2.3. Mẫu kịch bản threat có thể kiểm tra

```text
Threat ID: T-RL-<nn>
Asset: <host kernel / CI registry token / user volume / availability>
Actor + T0: <anonymous HTTP / untrusted PR / compromised CI token>
Foothold: <RCE UID 10001 / control rootless socket / ability to deploy>
Trust boundary crossed: <app to user / userns to host / CI to release>
Runtime mode: <rootful / rootless / userns-remap / Pod userns>
Preconditions: <mounts, UID map, credentials, kernel/CRI, network, cgroups>
Plausible impact: <confidentiality/integrity/availability and scope>
Controls: <rootless and other independent control layers>
What rootless reduces: <specific removed capability>
Residual paths: <paths still possible, not presumed exploited>
Evidence and confidence: <verified/assumed/unknown, test reference>
Owner and decision: <risk owner, status, expiry, reassessment trigger>
```

**Cách dùng:** Một câu như “Nếu có RCE trong API thì mọi node sẽ bị chiếm” thiếu điều kiện và thường sai. Một câu có ích hơn là “Nếu API bị RCE, actor có quyền user của ứng dụng, có thể truy cập những volume/secret và endpoint nào; rootless UID mapping giảm quyền host nào; còn điều kiện kernel/mount nào dẫn tới tác động node?”.

## 3. Rủi ro vốn có, rủi ro còn lại và quyết định chấp nhận

### 3.1. Định nghĩa các trạng thái

- **Inherent risk (rủi ro vốn có):** Rủi ro của một kịch bản xét trước **những kiểm soát đang đánh giá**. Phải ghi phạm vi baseline rõ ràng; không có nghĩa bỏ qua mọi biện pháp vật lý/pháp lý của hệ thống.
- **Controls (kiểm soát):** Rootless, user namespace, seccomp, LSM, hạn host mounts, tách user, cgroups, network policy, CI isolation, secret management, monitoring và incident response.
- **Residual risk (rủi ro còn lại):** Khả năng/hậu quả còn tồn tại **sau khi những kiểm soát có bằng chứng hiệu lực được xét vào kịch bản**.
- **Accepted risk (rủi ro đã được chấp nhận):** Residual risk còn vượt mức lý tưởng nhưng được người có thẩm quyền phê duyệt **đúng phạm vi, thời hạn và điều kiện theo dõi**, không phải một trạng thái mặc định của mọi thiết kế.
- **Unverified risk (rủi ro chưa xác minh):** Chưa đủ chứng cứ để ước lượng mức còn lại; không được ghi `LOW` chỉ vì chưa thấy sự cố.

### 3.2. Một thang đánh giá minh họa, không phải chuẩn áp dụng chung

Để thực hành, có thể dùng thang **Likelihood (L) từ 1–5** và **Impact (I) từ 1–5**; điểm `R = L × I`. Đây chỉ là công cụ sắp thứ tự, **không phải xác suất toán học đã được hiệu chuẩn**. Các ngưỡng sau là **ví dụ học tập**, tổ chức phải thay bằng risk appetite/policy thật.

| Điểm | Nhóm minh họa | Quyết định tham khảo |
| --- | --- | --- |
| `1–4` | Thấp | Có thể xem xét chấp nhận nếu kiểm soát đã được xác minh và có owner |
| `5–9` | Trung bình | Cần kế hoạch cải thiện, theo dõi và review theo chu kỳ |
| `10–16` | Cao | Không rollout rộng nếu chưa giảm thêm hoặc được risk owner phê duyệt ngoại lệ có kiểm soát |
| `17–25` | Rất cao | Mặc định **no-go** cho workload production cho tới khi đổi kiến trúc/kiểm soát; mọi ngoại lệ đòi thẩm quyền đặc biệt |

**Không cộng/trừ điểm một cách cơ học cho mỗi tool.** Ví dụ scanner image và SBOM có thể cung cấp bằng chứng về dependency risk, nhưng không giảm trực tiếp tác động từ việc mount Docker socket vào app. Nếu không có test cho memory limits, không được giảm `L` của DoS chỉ vì đã khai báo `--memory`.

### 3.3. Cách ước lượng L/I và độ tin cậy

**Likelihood** cần xét khả năng actor có foothold, mức phơi lộ, exploit prerequisites, độ khó của chuỗi, tần suất tương tác và sức mạnh của **các kiểm soát đã chứng minh**. **Impact** xét ảnh hưởng confidentiality, integrity, availability, quy mô node/runner/cluster, dữ liệu nhạy cảm, khả năng phục hồi và nghĩa vụ vận hành. Đối với rủi ro khác bản chất nhau (C/I/A), điểm tổng không nên che lấp tác động nghiêm trọng hiếm gặp; ghi rõ tác động cực đại hợp lý và giả định.

Nên thêm trường **confidence** tách biệt với score:

| Mức | Bằng chứng | Cách dùng |
| --- | --- | --- |
| **High** | Cấu hình hiệu dụng + test dương/âm + telemetry phù hợp trên môi trường mục tiêu | Có thể dùng trong quyết định rollout theo đúng scope |
| **Medium** | Manifest và lab gần production, một số edge path/kiến trúc chưa thử | Go có điều kiện/canary nếu risk policy cho phép |
| **Low** | Chỉ dựa vào tài liệu, giả định, tool output thiếu ngữ cảnh | Ghi `INCONCLUSIVE`; yêu cầu evidence trước quyết định quan trọng |

### 3.4. Residual risk không bằng tổng các công cụ đã bật

```mermaid
flowchart LR
    T[Threat scenario có T0, tài sản, điều kiện] --> I[Inherent risk và độ tin cậy]
    I --> C[Kiểm soát đúng boundary]
    C --> V{Có evidence hiệu lực?}
    V -->|Không| U[Unverified: không tự hạ score]
    V -->|Có| R[Residual risk + scope + confidence]
    R --> D{Đạt risk appetite?}
    D -->|Có| G[Go theo guardrails]
    D -->|Không| M[Mitigate / change architecture / explicit exception / no-go]
```

Một đánh giá tốt luôn phân biệt **đã thiết kế**, **đã khai báo**, **đã enforce**, **đã kiểm chứng**, vì các trạng thái đó không tương đương nhau. Rootless có thể được bật trong test lab nhưng deployment script production vẫn trỏ tới daemon rootful: đó là lỗi lựa chọn đường thực thi, không phải bằng chứng giảm rủi ro.

## 4. Rủi ro còn lại số một: kernel và user namespace attack surface

### 4.1. Rootless vẫn đi qua cùng kernel

Rootless engine dựa vào Linux user namespaces, UID/GID mappings và những thành phần runtime để giảm quyền host. Tuy nhiên, syscall cuối cùng vẫn được phục vụ bởi **kernel của máy chủ**. Khi một process bị xâm nhập, actor có thể cố sử dụng kernel interfaces mà process còn được phép truy cập. Rootless có thể làm thiếu đi nhiều capabilities ở **initial user namespace** của host, nhưng **không chặn mọi lỗ hổng kernel** và không loại bỏ attack surface của user namespaces.

Ngược lại, việc cho unprivileged users tạo user namespaces có thể làm các đường kernel trước đây chỉ root mới gọi được trở nên có thể truy cập trong phạm vi namespace. Một số hệ điều hành cố ý hạn chế tạo unprivileged user namespaces bằng **LSM, sysctl hoặc security policy** để cân bằng lợi ích của rootless với nguy cơ phát sinh. Không có đáp án “luôn bật cho mọi máy”: quyết định phải gắn với threat model, bản vá kernel, workloads và nhà cung cấp.

| Rủi ro còn lại | Điều kiện cần | Phòng vệ bổ sung | Bằng chứng |
| --- | --- | --- | --- |
| Kernel bug có thể được kích hoạt từ user namespace | Kernel/interface có lỗi, process gọi được chuỗi syscall liên quan | Vá kernel, giới hạn syscall/capabilities/LSM khi có thể, giảm mã không tin cậy | Kernel/LSM policy, patch inventory, seccomp hiệu dụng, thông tin lỗ hổng phù hợp |
| Namespace creation bị lạm dụng | Userns được phép, actor có foothold tại user host hoặc container | Giới hạn người dùng/namespace quota theo thiết kế, cgroups/PIDs, hardening | Userns policy và kiểm thử từ đúng tài khoản/đường chạy |
| Sandbox runtime bị lỗi/cấu hình yếu | OCI runtime/helper/kernel có vấn đề hoặc ngoại lệ đặc quyền | Runtime update, package signing, policy review, isolate workload | Version, advisory áp dụng, regression tests |
| Quyền trong namespace bị hiểu nhầm là quyền host | UID map/volume/privilege boundaries không được kiểm chứng | Test UID/GID mapping, mount permissions, LSM và capabilities | `uid_map`, `gid_map`, file ACL/ownership tests |

**Đừng ghi `kernel compromise impossible`** sau khi bật rootless. Một nhận định chính xác hơn: “Rootless loại bỏ nhu cầu rootful daemon và giảm nhiều đường lấy quyền host bằng thiết kế quyền; vẫn còn shared-kernel attack surface với các điều kiện cụ thể”.

### 4.2. Mối quan hệ với seccomp, LSM và cập nhật kernel

Seccomp lọc syscall theo profile và ABI; AppArmor/SELinux có thể bổ sung quyết định truy cập. Các lớp này có tác dụng **bổ sung**, nhưng không mặc định mọi rootless workload đều có cùng seccomp/LSM policy. Container `privileged` hoặc sandbox bị nới bảo vệ có thể làm giảm hiệu lực của một số lớp tùy runtime. Cần kiểm tra **profile thực sự được nạp**, không chỉ dựa vào file cấu hình.

Khung đánh giá:

1. Node chạy kernel/distro nào, lịch security patch và reboot như thế nào?
2. Có unprivileged userns policy/LSM nào đang enforce, với user hoặc workload nào?
3. Engine/runtime phiên bản nào và được cập nhật từ nguồn ký tin cậy ra sao?
4. Seccomp và LSM của container/rootless daemon đã được kiểm chứng chưa?
5. Có công cụ theo dõi kernel/audit events và playbook cô lập node khi nghi xâm nhập không?

Khi chính sách host cấm unprivileged user namespaces, **không tự tắt toàn bộ biện pháp bảo vệ để đạt mục tiêu rootless**. Có thể chọn node pool khác, nâng nền tảng đã được duyệt hoặc không chọn rootless cho trường hợp đó; quyết định phải dựa trên mức rủi ro tổng thể.

## 5. Rủi ro của tài khoản host sở hữu rootless engine

### 5.1. Rootless chuyển trọng tâm sang quyền của host user

Trong nhiều thiết lập Docker rootless/Podman rootless, process điều khiển engine chạy bằng **một user Linux thông thường**. Khi engine hoặc workload thuộc user đó bị chiếm, actor có thể tác động đến các tài sản **mà user được phép tiếp cận**, dù không phải root của toàn host. Đó vẫn có thể là dữ liệu quan trọng: registry credentials, SSH private keys, Git configuration, cloud tokens, socket rootless, build cache, package signing keys hoặc file dữ liệu của các workload cùng user.

Ví dụ `buildrunner` có quyền đọc `$HOME/.docker/config.json`, nơi có thể chứa thông tin xác thực registry hoặc tham chiếu credential helper. Nếu job build không tin cậy chạy trong môi trường có mount/khả năng truy cập tài nguyên đó, rootless không ngăn việc lấy credential mà **chính user host đã được cấp**. Phương án đúng là tách account/runner và cấp credential theo job, không chỉ giảm quyền daemon.

### 5.2. Socket rootless vẫn là socket quản trị

Rootless Docker thường dùng socket người dùng như `/run/user/<uid>/docker.sock` theo cấu hình hệ thống. Client có quyền kết nối socket đó có thể quản lý **toàn bộ container, image, volumes, networks thuộc daemon user-level tương ứng**, trừ khi có cơ chế authorization hạn riêng. Không xem socket rootless là read-only hay “không cần bảo vệ” chỉ vì daemon không root.

```mermaid
flowchart TD
    R[Ứng dụng RCE hoặc job CI không tin cậy] --> B{Có quyền rootless socket?}
    B -->|Không| C[Giới hạn bởi quyền process/volume/network]
    B -->|Có| D[Rootless Engine API]
    D --> E[Container và volume khác cùng user engine]
    D --> F[Image build cache và credential dùng bởi engine]
    E --> G[Phạm vi quyền user host, không mặc định root host]
    F --> G
```

Đường tấn công qua rootless socket bị giới hạn bởi **host user**, nhưng có thể vượt qua ranh giới của **hai ứng dụng** nếu chúng cùng do một engine/user quản lý. Vì vậy, **một user host không phải là biên an toàn cho nhiều workload không tin cậy lẫn nhau**.

### 5.3. Multi-tenancy và sự nguy hiểm của dùng chung account

| Thiết kế | Rủi ro cần xét | Hướng giảm |
| --- | --- | --- |
| Nhiều app/tenant dùng cùng rootless daemon và cùng host user | Một client/socket hoặc volume bị lộ ảnh hưởng các app khác cùng user | Tách host account/engine/runner theo trust domain, ACL và mạng |
| PR build và release build cùng user/rootless engine | Job không tin cậy có thể chạm cache, image, credential hoặc socket của release job | Runner tạm thời riêng, identity và cache/secret scope tách biệt |
| App có bind mount toàn bộ `$HOME` của user engine | Secret của user có thể bị process ứng dụng đọc | Mount đúng dữ liệu cần, read-only khi phù hợp, dedicated service user |
| Rootless daemon phục vụ HTTP/TCP API từ xa | Client hợp lệ có quyền API rộng đối với tài sản của user engine | Không mở endpoint nếu không cần; SSH/mTLS + ACL + authz/logging khi cần |
| User engine có `sudo` hoặc thuộc nhóm `docker` rootful | Có đường quyền host cao tồn tại ngoài rootless design | Review quyền host, hạn sudo/docker group và kiểm tra mọi socket/context |

Một cách triển khai có thể là **tài khoản service theo workload/trust domain**, home riêng, các dải subordinate ID phù hợp, rootless socket chỉ owner đọc/ghi, registry credential ngắn hạn và cấu hình CI không cho job khác sử dụng. Nhưng số lượng account/engine nhiều cũng tạo chi phí vận hành và resource overhead; phải đánh giá khả năng giám sát, patch, quota và backup.

### 5.4. Kiểm soát danh tính và evidence

- Xác minh **daemon process identity** qua công cụ host được phép, **không chỉ** xem `docker version` thành công.
- Kiểm tra Docker context/`DOCKER_HOST`, user-level socket và quyền filesystem của socket.
- Inventory user groups, sudo permissions, SSH keys, credentials, cloud workload identity và mount paths mà process được tiếp cận.
- Kiểm thử workload thường **không kết nối được** vào rootful socket và rootless socket của trust domain khác.
- Có audit cho việc tạo/sửa container, registry operations và thay đổi user-level service.

**Đừng kết luận bằng cách ghi “user này không phải root”.** Cần đánh giá **quyền thực tế của user đó**, vì một user thường có thể được cấp các quyền gián tiếp rất rộng.

## 6. Rủi ro về filesystem, volume, ownership và dữ liệu

### 6.1. Rootless hạn quyền host nhưng không tách dữ liệu được mount

Linux user namespaces ánh xạ UID/GID; không tự ngăn một process đọc dữ liệu đã được **mount hợp lệ và cấp quyền đọc**. Nếu một rootless container nhận bind mount thư mục chứa báo cáo, token hoặc dữ liệu khách hàng, code bị khai thác có thể đọc đúng các dữ liệu đó. Nếu mount có quyền ghi, actor có thể sửa/xóa dữ liệu trong phạm vi filesystem permissions và policy còn lại.

Các vùng cần kiểm tra trước khi lựa chọn rootless:

1. Data root/image store của engine nằm ở đâu, ai sở hữu, disk quota và backup ra sao?
2. Tất cả bind mounts/volumes được cấp cho app nào, read-only hay read-write, chứa secret không?
3. UID/GID trong container ánh xạ thành host ID nào? File owner và ACL có đồng nhất trên mọi node/backup restore không?
4. Storage driver rootless được hỗ trợ trên backing filesystem không, có rủi ro performance/compatibility nào?
5. Có mount rootful Docker/CRI socket, host `/proc` hay host filesystem nhạy cảm trái nhu cầu không?

### 6.2. Những sai lầm làm vô hiệu mục tiêu giảm quyền

| Sai lầm | Tác động | Phương án tốt hơn |
| --- | --- | --- |
| `chmod -R 777` trên volume để khắc phục permission | Mở quyền đọc/ghi ngoài phạm vi, khó truy vết | Xác định UID mapping, owner/ACL, dùng volume riêng |
| `chown -R` toàn bộ host data sang subordinate UID khi chưa hiểu mapping | Rủi ro mất quyền, sai owner, hỏng backup/migration | Thử trên dữ liệu giả và có phương án chuyển đổi/rollback được duyệt |
| Mount `$HOME`/`~/.ssh`/`.docker` vào ứng dụng | Lộ private keys, registry/cloud tokens theo quyền user | Mount chỉ những file cần, dùng secret broker/credential manager |
| Rootless data root đặt trên filesystem không hỗ trợ | Fail startup/unpack, sai ownership, tăng latency | Chọn local filesystem/driver được hỗ trợ, test chức năng và tải |
| Dùng chung volume nhạy cảm giữa hai app không tin cậy | Cô lập UID/process có thể không chặn chia sẻ dữ liệu đã cấp | Tách volume/user/trust boundary; hạn permission và access policy |
| Dùng rootless nhưng vẫn mount rootful Docker socket | App có thể có đường tới daemon đặc quyền cao | Bỏ mount; dùng API quản trị hẹp hoặc builder cô lập |

### 6.3. Rủi ro migration về quyền sở hữu dữ liệu

Khi chuyển từ rootful Docker sang rootless hoặc thay đổi subordinate ID ranges, numeric owners của image store/volume có thể thay đổi. Việc chuyển trực tiếp một data-root rootful sang user rootless **không phải một phép copy an toàn phổ quát**. Cần xác định cách export/import image/volume được hỗ trợ, backup dữ liệu ứng dụng, consistency snapshot và test restore, nhất là với database/stateful workloads.

Đối với một hệ thống backup chứa UID ngoài dải mapping mới, dữ liệu có thể không đọc được hoặc được hiển thị bằng overflow ID. Không tuyên bố migration đạt chỉ vì container start; cần kiểm tra **read/write đúng dữ liệu, owner, ACL, thời gian phục hồi và tính toàn vẹn sau restart**.

### 6.4. Những kết quả kiểm thử cần có

| Loại test | Mục tiêu | Bằng chứng hợp lệ |
| --- | --- | --- |
| Positive storage | Process được duyệt đọc/ghi volume dữ liệu thử và restart không mất dữ liệu | UID map + file owner + checksum test dữ liệu |
| Negative host file | Container không đọc/ghi file giả root-owned ngoài quyền user host | Quyền file và mapping đúng; deny được xác minh từ lý do permission |
| Negative secret scope | Workload không thể đọc credential không được mount/cấp | Inventory mounts, file ACL, identity scope và test lab |
| Backup/restore | Dữ liệu có thể phục hồi vào rootless runtime theo mapping mới | Restore drill, tính toàn vẹn dữ liệu, logs và owner |
| Storage performance | Pull/build/run trong giới hạn SLO và quota | Metrics disk/inode/latency theo driver và filesystem |

**Lưu ý:** Negative test fail vì “file không tồn tại trong container” chỉ chứng minh đường dẫn chưa được mount, không chứng minh UID mapping đủ mạnh. Để đánh giá quyền host, phải thiết kế tài nguyên giả, xác định mount và quyền thực tế, rồi kết luận đúng cơ chế đã chặn.

## 7. CI/CD và supply chain: rootless builder có thể vẫn giữ credential quyền cao

### 7.1. Build image bằng rootless không bảo đảm pipeline an toàn

Rootless build có thể giảm nguy cơ một lệnh trong Dockerfile, build dependency hoặc builder exploit tác động trực tiếp đến rootful host. Tuy nhiên pipeline thường còn **registry push token, package registry credentials, signing keys, build cache và access đến source/artifacts**. Nếu job PR không tin cậy có những credential này, actor vẫn có thể thay artefact hoặc thu thập dữ liệu ngay cả khi builder đã rootless.

```mermaid
flowchart LR
    PR[Untrusted PR code] --> RUNNER[CI runner rootless]
    RUNNER --> CACHE[Build cache / user home]
    RUNNER --> REG[Registry token nếu được inject]
    RUNNER --> SOCK[Rootless builder socket]
    CACHE --> R[Residual risk: dữ liệu/cache nhiễm bẩn]
    REG --> R2[Residual risk: quyền push hoặc secrets]
    SOCK --> R3[Residual risk: container/artefact cùng daemon user]
    RELEASE[Trusted release riêng] --> SIGN[Signer + provenance + deploy gate]
```

**Điểm cần phân biệt:** Chạy tool build trong một namespace user tách biệt không tự tạo ranh giới giữa **hai job cùng user/runner** nếu chúng chia sẻ HOME, Docker socket, cache hoặc secret mount. Các cơ chế build rootless khác nhau (Docker RootlessKit, BuildKit rootless, Podman rootless, builder được container hóa) có yêu cầu và giới hạn riêng; không suy từ một tên sản phẩm rằng mọi công cụ phía sau đều chạy không có quyền cao.

### 7.2. Ma trận trust của pipeline

| Job / nguồn mã | Quyền builder phù hợp | Credential được phép | Rủi ro còn lại và kiểm soát |
| --- | --- | --- | --- |
| PR không tin cậy | Builder/runner cô lập, ít quyền, lifecycle ngắn | Chỉ token cần đọc source/dependency công khai hoặc được scope hẹp | Không có signing key, deploy key, registry push token production hoặc rootful socket |
| Internal integration test | Rootless builder với cache có kiểm soát | Credentials test theo môi trường, hết hạn | Không cho cache từ PR ghi đè artefact trusted mà thiếu validation |
| Trusted release | Builder/release job tách identity, network và approval | Signing/provenance/registry push trong thời gian và phạm vi hạn chế | Bảo vệ release workflow, signer và registry permission; xác minh digest |
| Production deploy | Deploy service/controller có chính sách | Deployment identity theo môi trường | Không cấp full Docker Engine/Kubernetes API cho job không cần |

**Đường kiểm chứng:** Đối với PR job, phải thử rằng environment không có signing/production token, không mở được socket release/host và không ghi vào artefact đích ngoài scope. Đối với release job, xác minh image được pin digest, scan/SBOM/provenance và policy gates có hiệu lực. Một lệnh `docker build` thành công không chứng minh supply-chain isolation đạt.

### 7.3. Rootless không thay thế quản lý secrets

Trong container, Secret mount, environment variables, workload identity hoặc file token vẫn có thể bị process được cấp quyền đọc. Một kẻ khai thác app code có thể sử dụng token hợp lệ để gọi database, cloud API hoặc registry, bất kể UID mapping trên host.

Yêu cầu riêng gồm least-privilege service account, secret injection theo tác vụ, token ngắn hạn, rotation, không đưa credential vào image/CI logs, không dùng chung user home và không cho untrusted job nhận secrets của trusted release. Với một workload không cần Kubernetes API, cân nhắc `automountServiceAccountToken: false`; với cloud workload identity, kiểm tra RBAC/IAM thực tế chứ không chỉ Linux UID.

## 8. Mạng: rootless networking không phải mạng bị cách ly theo chính sách

### 8.1. User-mode networking vẫn có khả năng kết nối ra ngoài

Docker/Podman rootless có thể dùng RootlessKit, `slirp4netns`, `pasta` hoặc backend khác theo phiên bản/cấu hình. Cơ chế này giải quyết việc cung cấp kết nối cho container khi host user không có quyền cấu hình network stack ở mức root. **Nó không tự là firewall deny-all**, cũng không mặc định chặn một process bị RCE kết nối tới database, cloud metadata hoặc Internet nếu route và auth cho phép.

Mặt khác, mô hình port forwarding có thể thay **source IP**, localhost semantics, hỗ trợ IPv6/UDP và hiệu năng theo backend. Điều này ảnh hưởng cả **bảo mật** (policy dựa vào IP, audit identity) và **vận hành** (latency, kết nối lại, DNS).

### 8.2. Phân tích rủi ro network theo đường đi

| Đường mạng | Rủi ro còn lại | Kiểm soát đúng boundary |
| --- | --- | --- |
| Internet → ứng dụng rootless | Lỗ hổng app, authn/authz, DoS và listener công khai | Ingress/proxy TLS, application auth, rate limit, WAF khi phù hợp |
| Ứng dụng → database | Credential hoặc network path có thể cho truy vấn ngoài nhiệm vụ | DB auth/roles, network ACL/egress controls, secret scope |
| Ứng dụng → cloud metadata API | Metadata endpoint có thể tiếp cận và cấp credential | Cloud IAM, metadata access restrictions, egress policy và SDK identity controls |
| Ứng dụng → host-local services | `localhost`/host namespace tùy backend, có thể khác rootful | Kiểm chứng reachability và auth của admin services, host firewall |
| Rootless engine → registry | Image trust, token và supply-chain path còn cần bảo vệ | TLS verify, registry ACL, signature/provenance, digest pinning |
| Admin → rootless engine API/socket | Client có thể điều khiển tài sản của engine user | Socket permissions, SSH/mTLS, mạng quản trị, API authorization, audit |

Không coi Docker `--network=host` của rootless luôn giống daemon rootful; một số cấu hình RootlessKit tham chiếu network namespace của môi trường rootless. Để đánh giá “host port/localhost có bị lộ không”, phải thử trên chính engine/backend/node dự kiến thay vì suy từ tên tùy chọn.

### 8.3. Cổng thấp, port publishing và thay đổi quyền host

Rootless thường gặp giới hạn khi publish các cổng thấp như 80/443 theo quyền của host user và cơ chế chuyển tiếp. Phương án ưu tiên là dùng **cổng không đặc quyền** (ví dụ 8080/8443) rồi đặt reverse proxy/gateway do platform quản lý. Thay đổi `net.ipv4.ip_unprivileged_port_start`, thêm file capabilities cho port helper hoặc nới quyền toàn host để bind cổng thấp là **một quyết định bảo mật bổ sung** phải được xét độc lập.

Nếu lựa chọn rootless dẫn tới mở port công khai không được bảo vệ chỉ để app vẫn hoạt động, **tổng residual risk có thể tăng** dù daemon bớt quyền host. Vì vậy cần test client authentication, source IP propagation, firewall, ingress routes và tốc độ/độ ổn định khi chuyển backend.

## 9. Tính sẵn sàng: cgroup limits, user service và rủi ro DoS

### 9.1. Rootless có thể chạy nhưng chưa enforce giới hạn tài nguyên

Một rootless engine có thể chạy container dù user-level cgroups thiếu controller được delegate. Trên Docker rootless, nhiều chức năng giới hạn CPU/memory/PIDs phụ thuộc **cgroup v2 cùng systemd delegation**, theo phiên bản và cấu hình. Nếu engine bỏ qua hoặc không hỗ trợ một giới hạn nào đó, app bị lỗi hoặc actor có quyền thực thi vẫn có thể tiêu thụ tài nguyên ngoài dự kiến trong phạm vi node/user.

**Rủi ro còn lại ở đây là availability**, không chỉ host compromise. Một thiết kế rootless cho runner đa tenant có thể giảm nguy cơ root takeover nhưng lại gây contention/OOM node nếu resource accounting không được enforce. Điều kiện `--memory=256m` nằm trong script chưa phải evidence; cần đo xem kernel thực sự giới hạn process.

### 9.2. User service, socket lifecycle và logout/reboot

Docker rootless chạy dưới user account thường có socket trong `XDG_RUNTIME_DIR` và có thể được systemd user manager quản lý. Linger policy, user session, startup unit, storage permissions và login/logout có thể quyết định daemon có tiếp tục tồn tại hoặc khởi động lại sau reboot. Nếu không ổn định, hệ thống build/deploy bị gián đoạn, CI reconnect sai daemon hoặc nhân viên chuyển thủ công sang rootful socket để khắc phục.

### 9.3. Bảng rủi ro availability

| Nguy cơ | Điều kiện gây tác động | Bằng chứng cần có | Xử lý |
| --- | --- | --- | --- |
| Cạn RAM/CPU/PIDs | Cgroup limits không được delegate hoặc không enforce đúng | Cgroup mode/controller, limit test có kiểm soát và metrics | Cgroups v2/systemd delegation, quota và workload isolation |
| Cạn disk/inodes | User data root/cache/volume không có quota/cleanup | Disk/inode metrics, build cache inventory, alert | Quota, cache policy, storage capacity plan |
| Daemon dừng khi logout | User manager/linger lifecycle không đúng | Test logout/relogin trên lab, service logs | User service startup/linger được review, recovery playbook |
| Data root/volume không tương thích | Backing filesystem NFS/overlay/FUSE/idmap không được hỗ trợ | Pull/build/run/backup tests và driver thực tế | Local supported storage, driver phù hợp, migration plan |
| Network backend gây hồi quy | User-mode network throughput/semantics khác thiết kế | P95/P99, error rate, DNS/source-IP tests | Thay kiến trúc proxy/network driver, canary/rollback |
| CI tự fallback rootful | Rootless daemon lỗi và script dùng Docker socket mặc định | Context/endpoint audit, test lỗi intentionally | Fail closed, explicit socket/context, không silent fallback |

Đặt **go/no-go gate** cho availability ngay trong quyết định security: nếu app có SLA cao và rootless setup hiện tại chưa có phương án enforce cgroups/restore dữ liệu, **chưa thể kết luận mô hình đó phù hợp production**. Lựa chọn có thể là cập nhật node OS, tách runner, sử dụng backend khác được hỗ trợ hoặc tạm chưa migrate, kèm kiểm soát bù và kế hoạch rõ ràng.

## 10. Kubernetes: Pod user namespace không đồng nghĩa nền tảng rootless

### 10.1. Phạm vi thật của `hostUsers: false`

Trong những phiên bản Kubernetes, kernel và CRI runtime hỗ trợ tính năng, `spec.hostUsers: false` có thể yêu cầu dùng **user namespace cho Pod**. Đây là một biện pháp giảm quyền UID/GID của process trong Pod đối với host. Nó **không tự khiến kubelet, CRI/containerd/CRI-O hoặc control plane chạy dưới user không đặc quyền**, và không thay thế `runAsNonRoot`, seccomp, capabilities, NetworkPolicy, RBAC hay image trust.

| Kiểm soát | Phạm vi | Rủi ro còn lại |
| --- | --- | --- |
| Pod user namespace | Mapping UID/GID của Pod process theo runtime | Kernel chung, volume compatibility, Kubernetes API/SA token và network |
| `runAsNonRoot` | Danh tính process ứng dụng | Kubelet/CRI vẫn có quyền riêng; secrets/capabilities/mounts phải review |
| Pod Security Standards (Baseline/Restricted) | Admission policy cho các cấu hình Pod theo phiên bản chuẩn | Không bảo đảm mọi network flow/secret/IAM hoặc image provenance an toàn |
| Kubernetes RBAC | Quyền API theo danh tính và resource | Không hạn quyền syscall/file của process, không tự bảo vệ credential bị lộ |
| Runtime/cgroup/kernel hardening | Node process và resource controls | Không thay thế chính sách ứng dụng hoặc tenant isolation |

Tình trạng hỗ trợ Pod user namespaces phụ thuộc Kubernetes version, kubelet/CRI, kernel, filesystem, volume và CSI driver. **Không tự xem mọi cluster đều hỗ trợ hoàn toàn `hostUsers: false`**, và không coi Pod ở trạng thái `Running` là bằng chứng mọi dữ liệu volume đã map UID/GID đúng. Cần test volume ownership, persistence, secret mount, init container và policy admission trên môi trường mục tiêu.

### 10.2. Rủi ro nếu bật userns nhưng cấp Kubernetes identity quá rộng

Giả sử Pod `orders-api` chạy trong user namespace riêng nhưng có ServiceAccount được phép đọc Secrets của cả namespace hoặc cập nhật Deployments. Nếu ứng dụng bị RCE và token ServiceAccount còn truy cập được, actor có thể gọi **Kubernetes API với quyền token**. User namespace không làm token trở nên vô dụng. Tương tự, nếu workload identity trên cloud có quyền cao, quyền cloud được quyết định ở IAM/API, không phải host UID.

Yêu cầu bổ sung: dedicated ServiceAccount; RBAC tối thiểu; vô hiệu hóa auto-mount token nếu không cần; chính sách bảo vệ secret; audit API; image digest/provenance; admission/PSA; hạn hostPath/host namespaces/privileged; network segmentation và runtime monitoring. **Quyền Kubernetes API và quyền Linux là hai trục phải đánh giá độc lập.**

### 10.3. Những tổ hợp phải chứng minh tương thích

Khi dùng Pod userns, các cấu hình như hostPID/hostIPC/hostNetwork, `privileged`, hostPath, CSI volumes, `fsGroup`, idmapped mounts và LSM có thể tương tác theo quy tắc của runtime/phiên bản. Không xây tài liệu chính sách kiểu “bật `hostUsers: false` là được cấp `hostPath` nhạy cảm” hoặc “mọi volume đều map owner tự động”.

Phép thử đúng là **PodSpec được admission chấp nhận**, **runtime tạo user namespace thành công**, **UID/GID mapping được kiểm chứng**, **volume đọc/ghi đúng quyền**, **chức năng và security tests đạt trên từng node group**. Một manifest hợp lệ nhưng Pod không thể mount volume phải được coi là rủi ro availability chưa giải quyết, không lách bằng privileged.

## 11. Lập risk register có điểm trước và sau kiểm soát

### 11.1. Ví dụ: rootless builder của tổ chức

Giả sử một đội DevOps muốn thay rootful Docker builder bằng rootless BuildKit/Docker rootless trên một runner VM. Nguồn code bao gồm PR của contributor ngoài tổ chức; job release được bảo vệ riêng. Dưới đây là **điểm minh họa để học**, không phải kết quả kiểm thử thật. Chỉ được ghi `residual` như một **ước tính có điều kiện**; trạng thái phải giữ `INCONCLUSIVE` cho tới khi có evidence trên hạ tầng.

| ID / tài sản | Threat scenario và điều kiện | Inherent `L×I` | Kiểm soát đề xuất | Residual *ước tính* | Evidence thiếu / owner |
| --- | --- | --- | --- | --- | --- |
| `R-01` Host kernel/daemon | Untrusted build step chiếm quyền điều khiển rootful daemon/socket | `4×5=20` | Rootless builder, userns, không rootful socket; kernel updates | `2×4=8` | Xác minh socket/process/UID map; Platform |
| `R-02` Registry release | PR job thấy registry push token | `4×5=20` | Tách runner, secrets theo job, protected release workflow | `2×4=8` | Negative PR secret access test; CI owner |
| `R-03` Dữ liệu user home | Container build mount toàn `$HOME` của runner | `4×4=16` | Home riêng, mount hẹp, không signing key, ACL | `2×3=6` | Inventory mounts + file permission test; DevOps |
| `R-04` Availability | Rootless cgroups chưa được delegate, job gây cạn RAM/PIDs | `3×4=12` | Cgroup v2 delegation, quota, bounded test | `2×3=6` | Cgroup enforce test; SRE |
| `R-05` Supply chain | Dependency độc hại vào image được phát hành | `3×5=15` | SBOM/scan/provenance, signer protected, review release | `2×4=8` | Trusted release simulation; Security |
| `R-06` Shared kernel | Namespace/kernel vulnerability bị khai thác | `2×5=10` | Patch, seccomp/LSM, runtime update, isolation | `1×5=5` | Host inventory/advisory + mitigation coverage; Platform/SecOps |
| `R-07` Shared rootless socket | Job không tin cậy cùng user thao tác container release | `4×4=16` | Socket/account/runner tách theo trust domain | `2×3=6` | Cross-job socket denial test; CI owner |

**Cách đọc:** `R-01` giảm rõ vì rootless giới hạn quyền của engine, nhưng impact tối đa vẫn cao nếu có một đường kernel bug hoặc quyền gián tiếp khác. `R-02` **không giảm chỉ bằng rootless**: phần giảm đến từ tách credentials/runner. `R-04` thậm chí có thể **tăng** sau migration nếu cgroups không còn enforce; điểm residual trong bảng chỉ hợp lệ **sau khi** delegation/test pass.

Điểm `L×I` do người học lựa chọn để so sánh, **không phải một xác suất đã được đo**. Nếu một control chưa được kiểm chứng, hãy ghi `residual = UNKNOWN` hoặc giữ score vốn có cho quyết định rủi ro, thay vì khẳng định mức `8/25` đã đạt. Risk owner phải ký duyệt theo risk appetite và thời hạn review của tổ chức.

### 11.2. Mẫu bản ghi risk register đủ truy vết

```yaml
# Mẫu đánh giá rủi ro, KHÔNG PHẢI Kubernetes resource.
risk_id: R-ROOTLESS-EXAMPLE-01
asset: build-runner-host
scenario: untrusted_pr_job_can_use_builder_daemon_socket
actor_and_initial_access: contributor_code_executed_by_ci
inherent_risk:
  likelihood: 4
  impact: 5
  score: 20
proposed_architecture: isolated_rootless_builder_per_trust_domain
controls:
  - no_rootful_docker_socket_in_untrusted_jobs
  - unprivileged_user_and_reviewed_uid_mapping
  - no_release_secrets_in_pr_runner
  - enforced_cgroup_limits_and_egress_policy
  - updated_kernel_and_runtime_with_seccomp_lsm
required_evidence:
  - runtime_rootless_identity_readback
  - negative_cross_domain_socket_access
  - negative_release_secret_access
  - resource_limit_test
residual_risk:
  likelihood: NOT_ASSESSED
  impact: NOT_ASSESSED
  confidence: LOW
decision: INCONCLUSIVE
owner: platform-security
risk_approver: designated-risk-owner
review_by: REPLACE_WITH_APPROVED_DATE
```

YAML này là **worksheet**, không tự tạo kiểm soát hay admission rule. Trong thực tế, kết quả và evidence IDs cần được quản lý tập trung, liên kết commit/image digest/runner version/policy revision. Thay giá trị `NOT_ASSESSED` sau khi có bằng chứng; đừng viết sẵn `ACCEPTED` như một cách bỏ qua phê duyệt.

### 11.3. Đánh giá residual risk theo từng tầng thay vì một nhãn tổng

```text
ROOTLESS_DECISION
  Host privilege:       Reduced / Not reduced / Unknown
  Kernel attack surface:Reduced / Remaining / Unknown
  Secrets/IAM exposure: Reduced / Remaining / Unknown
  Storage/volume access: Controlled / Overbroad / Unknown
  Network reachability: Controlled / Overbroad / Unknown
  Resource isolation:   Enforced / Not enforced / Unknown
  Supply chain trust:   Verified / Missing / Unknown
  Audit and recovery:   Ready / Not ready / Unknown
  Overall decision:     GO / CONDITIONAL_GO / NO_GO / INCONCLUSIVE
```

**Không sử dụng trung bình cộng** để xóa một lỗ hổng nghiêm trọng: nếu một builder rootless vẫn giữ signing key release trong untrusted job, rủi ro supply chain có thể là **blocker** cho dù CPU/disk/network tests đều pass. Tương tự, nếu kernel host đã hết hỗ trợ bản vá bảo mật, quyền rootless không đủ làm residual risk thấp.

## 12. Quyết định chọn rootless, biện pháp thay thế hay chưa triển khai

### 12.1. Các phương án và trade-off

| Phương án | Lợi ích chính | Điều kiện và chi phí | Phù hợp khi | Cần tránh khi |
| --- | --- | --- | --- | --- |
| **Docker Engine rootless** | Giảm quyền daemon so với rootful | Userns/subuid/subgid, rootless networking/storage, cgroup delegation, user service | Builder/dev workstation/API phù hợp, quy trình socket/identity rõ | Workload yêu cầu host devices/net admin không có thay thế; resource controls chưa đáp ứng |
| **Podman rootless** | Container thuộc user thường, không cần kiến trúc daemon Docker tương tự | Backend network/storage, systemd user, OCI runtime support | Workflow tương thích Podman, cần account isolation | Nếu toolchain bị buộc dùng Docker-specific API và chưa có kế hoạch tương thích |
| **Rootful Docker + `userns-remap`** | Hạn host UID của container process | Daemon vẫn root; mapping và volumes có thể phức tạp | Không thể chuyển daemon rootless ngay nhưng cần giảm process permissions | Nếu rootful socket/API vẫn được cấp cho untrusted job và bị coi là an toàn |
| **Rootful daemon + app non-root/hardening** | Ít thay đổi toolchain, có thể dùng một số host features | Engine API vẫn quyền cao; cần bảo vệ socket và host | Hệ thống legacy chưa tương thích, có exception và containment | Nếu chỉ dùng non-root image để chứng minh rootless daemon |
| **Kubernetes Pod userns** | Tách UID/GID của process Pod khỏi host theo feature hỗ trợ | Version API/kubelet/CRI/kernel/CSI và các tổ hợp policy | Cluster hỗ trợ, volumes/mounts được test | Nếu kỳ vọng kubelet/CRI rootless hoặc bỏ RBAC/PSA |
| **VM hoặc node pool cô lập** | Ranh giới isolation khác, có thể giảm blast radius giữa trust domains | Resource/operations overhead, patching riêng | Multi-tenant không tin cậy cao, kernel risk yêu cầu cô lập mạnh hơn | Nếu không có khả năng duy trì node/VM và monitoring |

**Không có phương án duy nhất luôn thắng.** Nếu rootless cho một workload thêm nhiều ngoại lệ `privileged`, bind mounts nhạy cảm hoặc chạy daemon rootful song song mà không giám sát, hãy đánh giá **kiến trúc cuối cùng**, không so một flag rootless với một baseline tưởng tượng.

### 12.2. Cây quyết định có điều kiện

```mermaid
flowchart TD
    A[Workload / actor / asset cụ thể] --> B{Có thể chạy userns và runtime được hỗ trợ?}
    B -->|Không| X[Đổi node/OS/runtime hoặc phương án khác]
    B -->|Có| C{Nhu cầu chức năng có dùng host quyền cao?}
    C -->|Có| D[Thiết kế lại: API, node agent hẹp, device plugin, VM riêng]
    C -->|Không| E{Rootless storage/network/cgroup tests đạt?}
    D --> E
    E -->|Không| F[Mitigate/đổi architecture, NO_GO hiện tại]
    E -->|Có| G{Secrets, socket, CI, IAM, kernel controls đã được review?}
    G -->|Không| H[Residual risk INCONCLUSIVE hoặc cao]
    G -->|Có| I[Chấm residual risk và confidence]
    I --> J{Trong risk appetite và guardrails?}
    J -->|Có| K[GO / canary / monitor]
    J -->|Không| L[NO_GO, giảm tiếp hoặc exception có thẩm quyền]
```

### 12.3. Cần quyết định theo workload, không theo slogan

**Trường hợp A — API stateless:** App chỉ cần HTTP 8080, DNS, database và một volume cache có owner riêng. Engine/rootless supported, cgroups/network/volume tests pass, secrets scoped. Đây thường là trường hợp có thể đạt **GO sau canary**, vì không có nhu cầu host devices/privileged đặc biệt; vẫn phải kiểm tra application auth và database role.

**Trường hợp B — exporter node:** Cần quan sát network/process/device host theo API đặc biệt. Rootless engine có thể không đáp ứng yêu cầu; bật nhiều exceptions để chạy được có thể tạo rủi ro mới. Hướng hợp lý là tách một node agent chuyên trách, có quyền tối thiểu và review, để phần API/collector còn lại rootless hoặc non-root. Không tự coi “agent vendor yêu cầu privileged” là bằng chứng đã đánh giá đầy đủ.

**Trường hợp C — untrusted CI build:** Rootless builder giảm nguy cơ chạm rootful daemon, nhưng nếu untrusted PR job giữ registry push/signing key, quyết định phải là **NO_GO hoặc INCONCLUSIVE** cho tới khi tách runner/credentials. Rootless là một lớp, không thay thế trust boundary giữa PR và release.

**Trường hợp D — multi-tenant workload cạnh tranh:** Nếu nhiều bên không tin cậy cùng dùng một rootless user và socket, actor có thể tác động container/volume của tenant khác trong cùng engine. Cần tách user/engine/node hoặc dùng VM/sandbox khác và xác minh cross-tenant isolation. Một rootless daemon dùng chung không biến multi-tenancy thành an toàn.

### 12.4. Tiêu chí go, conditional go và no-go

| Quyết định | Điều kiện minh họa | Những gì cần ghi |
| --- | --- | --- |
| `GO` | Bằng chứng trên đúng môi trường, critical controls pass, residual risk trong appetite | Owner, revisions, scope, alert, rollback, review trigger |
| `CONDITIONAL_GO` | Một số rủi ro thấp/trung bình còn mở nhưng có guardrails và người phê duyệt | Canary scope, expiry, metrics thresholds, kế hoạch xử lý, điều kiện dừng |
| `NO_GO` | Critical secret exposure, dùng rootful socket không kiểm soát, thiếu cgroups quan trọng, kernel không được hỗ trợ hoặc không có recovery | Blocker, chủ sở hữu, giải pháp thay thế và ngày đánh giá lại |
| `INCONCLUSIVE` | Thiếu evidence/không đủ quyền test hoặc chưa xác minh backend nào đang chạy | Câu hỏi còn mở, người thực hiện test, môi trường và thời hạn |

Ngưỡng cụ thể phụ thuộc chính sách tổ chức và phân loại dữ liệu. **Không dùng `CONDITIONAL_GO` như ngoại lệ vô thời hạn**, cũng không dùng `INCONCLUSIVE` đồng nghĩa an toàn tạm thời. Với quyền cấp hoặc dữ liệu trọng yếu, thiếu bằng chứng có thể phải coi như blocker.

## 13. Yêu cầu bảo mật và kiểm soát bù cho từng residual risk

Để tránh dừng ở nhận định “rootless tốt hơn”, phải chuyển risk register thành **yêu cầu có thể được kiểm tra**. Một yêu cầu tốt xác định *đối tượng, scope, điều kiện phải đạt, phép thử, evidence và owner*.

| ID | Yêu cầu bảo mật đề xuất | Positive test | Negative test | Control owner |
| --- | --- | --- | --- | --- |
| `SEC-RL-01` | Workload được chỉ định phải sử dụng **engine rootless đã được xác minh**, không gọi rootful socket qua đường khác | Engine info + process identity + `uid_map` + user socket phù hợp | Job untrusted không kết nối được `/var/run/docker.sock` hoặc daemon production | Platform |
| `SEC-RL-02` | Mỗi trust domain có account/socket/cache/volume phù hợp; không chia sẻ release secrets | Job đúng domain build/pull được image đã duyệt | PR job không đọc signing key/registry push token hoặc socket release | DevOps/Security |
| `SEC-RL-03` | User namespace và filesystem permission hạn host file access | App đọc/ghi volume được cấp theo mapping | Truy cập host-owned file giả ngoài permission bị deny đúng lý do | Platform/Storage |
| `SEC-RL-04` | Cgroups CPU/memory/PIDs phải enforce theo resource plan | Bài test workload nằm trong giới hạn hoạt động đúng | Bài test giới hạn nhỏ được chặn theo expected controller | SRE |
| `SEC-RL-05` | Rootless network không mở thêm admin endpoint/egress ngoài yêu cầu | DNS/TLS/DB/reverse proxy theo thiết kế hoạt động | Network endpoint ngoài allowlist bị chặn bởi policy ở đúng dataplane | Network/SRE |
| `SEC-RL-06` | Kernel/runtime, seccomp/LSM và userns policy phải được quản trị theo baseline | Engine hoạt động với patch/profile đã duyệt | Profile/quyền bị nới hoặc engine lạc version bị policy/alert phát hiện | Platform Security |
| `SEC-RL-07` | Image/registry provenance và credential phải tách khỏi quyền runtime | Trusted release ký/phát hành image đúng digest | Untrusted job không push/cập nhật artefact release | AppSec/DevOps |
| `SEC-RL-08` | User service, storage và workload phải khôi phục trong giới hạn vận hành | Reboot/restore drill pass trên lab | Simulated service failure không dẫn đến silent rootful fallback | SRE |
| `SEC-RL-09` | Với Pod userns, version/CRI/CSI policy phải được thử đúng môi trường | Pod với userns và volume hợp lệ chạy, owner đúng | Cấu hình không hỗ trợ hoặc ngoài policy bị từ chối có lý do | Kubernetes Platform |
| `SEC-RL-10` | Audit phải liên kết actor, engine, image, container và thay đổi quyền | Test benign tạo audit event đến đúng owner | Missing audit/unauthorized socket access tạo alert xử lý | SecOps |

**Quan trọng:** Test “không thấy file” khác test “có file nhưng UID mapping ngăn đọc”. Test “port không route” khác test “TLS từ chối client”; cả hai có thể hữu ích nhưng chúng chứng minh hai ranh giới khác nhau. Evidence phải nêu rõ **tại đâu** request bị chặn và tại sao.

### 13.1. Phân loại kiểm soát: preventive, detective, corrective

| Loại | Ví dụ | Rủi ro được xử lý | Hạn chế |
| --- | --- | --- | --- |
| **Preventive** | Rootless userns, cgroups enforced, không mount rootful socket, network deny, RBAC, seccomp/LSM | Ngăn hoặc thu hẹp hành động của attacker | Không đảm bảo mọi exploit path bị loại bỏ |
| **Detective** | Runtime process/socket telemetry, kernel/LSM events, CI audit, registry logs, inventory drift | Phát hiện dấu hiệu xâm nhập hoặc quyền bị nới | Nếu thiếu coverage/logging hoặc owner, alert không đảm bảo phục hồi |
| **Corrective** | Rotate credential, rollout image đã duyệt, isolate runner/node, restore data, patch kernel | Giảm thời gian tồn tại và hậu quả sau sự cố | Chỉ restart rootless daemon không đủ nếu secret hoặc node đã bị ảnh hưởng |

Tổ chức không nên giảm residual score cho một *detective control* như thể nó đã ngăn syscall xâm nhập. Monitoring có thể giảm **thời gian tồn tại và tác động**, nhưng xác suất bước đầu thành công vẫn phụ thuộc preventive controls.

## 14. Kế hoạch kiểm chứng rootless và residual risk trên môi trường được phép

### 14.1. Phân biệt ba cấp bằng chứng

| Cấp | Ví dụ | Điều có thể kết luận | Điều chưa được kết luận |
| --- | --- | --- | --- |
| **Khai báo** | Docker context tên `rootless`, Pod `hostUsers: false`, policy CI | Thiết kế mong muốn đã được viết | Engine/process đang chạy đúng và giới hạn có hiệu lực |
| **Trạng thái runtime** | Rootless engine identity, security options, socket path, UID map, cgroup driver | Có tín hiệu runtime phù hợp với rootless hiện hành | Dữ liệu app/secret/network mọi đường đều được bảo vệ |
| **Kiểm thử dương/âm và quan sát** | Userns mapping, resource, file ACL, secret separation, network policy, recovery test | Có bằng chứng cụ thể về từng ranh giới đã thử | Không thể suy chứng minh tuyệt đối không có bug tương lai |

**Không có một lệnh duy nhất cho toàn bộ kết luận rootless và risk thấp.** Cần nhiều nguồn kiểm tra vì Docker CLI có thể trỏ nhầm daemon; UID 0 bên trong container có thể là UID được map; một container có cgroup limit cấu hình nhưng chưa enforce.

### 14.2. Lệnh kiểm tra chỉ đọc cho Docker rootless

Những lệnh sau chỉ nên chạy trên host/VM **được phép kiểm tra**, dưới tài khoản người dùng dự kiến vận hành engine. Tên context `rootless` là cách đặt phổ biến nhưng không bảo đảm được tạo trong mọi bản cài; thay bằng socket/context đã được xác minh.

```bash
# Xem danh tính Linux host và dải ID được cấp.
id
grep -F "$(id -un):" /etc/subuid /etc/subgid 2>/dev/null || true

# Phân biệt context/daemon endpoint hiện dùng.
docker context ls
docker context inspect rootless

# Chỉ định rõ context thay vì dựa vào context mặc định.
docker --context rootless info --format '{{json .SecurityOptions}}'
docker --context rootless info --format 'RootDir={{.DockerRootDir}} Driver={{.Driver}}'

# Xem tình trạng cgroups và user manager của host khi hệ thống hỗ trợ.
stat -fc %T /sys/fs/cgroup
systemctl --user status docker 2>/dev/null || true

# Đọc ánh xạ của shell đang chạy (KHÔNG phải mapping của container).
cat /proc/self/uid_map
cat /proc/self/gid_map
```

**Diễn giải đúng:** `docker context inspect rootless` chỉ cho biết cấu hình endpoint; kết quả `docker info` phải được đối chiếu với **SecurityOptions chứa dấu hiệu rootless**, data root và daemon process user. `cat /proc/self/uid_map` ở shell host thường chỉ mô tả user namespace hiện tại của shell, **không chứng minh container mapping**. Muốn xem ánh xạ của container, cần quan sát process trong đúng container/namespace hoặc bằng platform telemetry được phép.

Không dùng `docker run --privileged`, `sudo docker`, mount rootful socket hoặc tắt LSM để chứng minh rootless. Nếu công cụ inspection yêu cầu cấp quyền cao bất thường, hãy dùng quy trình quan sát được phê duyệt hoặc staging lab; không phá ranh giới cần kiểm thử.

### 14.3. Lệnh quan sát cho Podman rootless và Kubernetes Pod userns

```bash
# Trên host có Podman được cài hợp lệ, chạy dưới user thường.
podman info

# Một số phiên bản Podman hỗ trợ truy vấn trực tiếp rootless flag.
podman info --format '{{.Host.Security.Rootless}}'

# Trên cluster và namespace được cấp quyền đọc.
kubectl -n security-lab get pod <pod-name> -o yaml
kubectl -n security-lab describe pod <pod-name>
kubectl -n security-lab get events --sort-by=.lastTimestamp
```

Với Kubernetes, đối chiếu `hostUsers`, `runAsUser`, `securityContext`, volumes, các PodSpec thực tế và sự kiện kubelet/CRI. Phép kiểm tra runtime mapping phải tuân theo quyền truy cập của cluster và image (nhiều distroless image không có shell). Một Pod `Running` với `hostUsers: false` **không chứng minh kubelet hay CRI đã trở thành rootless daemon**; đây là hai mô hình khác nhau.

### 14.4. Positive và negative tests bắt buộc tách bạch

| Test ID | Test dương (tính năng hợp lệ) | Test âm (quyền/đường ngoài scope) | Evidence kỳ vọng |
| --- | --- | --- | --- |
| `VER-MODE` | Rootless engine khởi động và app phục vụ request | Lệnh/CI không silently fallback sang rootful context | Process identity, socket, SecurityOptions, CI logs |
| `VER-IDMAP` | UID/GID mapping, volume thử nghiệm hoạt động | Host-root-owned test data không bị ghi trái quyền | Mapping, owner/ACL, test file được chuẩn bị trong lab |
| `VER-SOCKET` | User quản trị được phép xem engine metadata | User/workload khác không gọi được rootless hoặc rootful socket ngoài scope | Socket permissions, denied access test, audit |
| `VER-SECRET` | Trusted release lấy đúng token trong phiên được phép | PR job không thấy release registry token/signing key | CI secret mapping, negative test, identity logs |
| `VER-NET` | HTTP/DNS/TLS/DB/registry hoạt động | Egress/admin endpoint trái policy bị deny | Flow test, firewall/CNI logs, auth logs |
| `VER-CGROUP` | Workload nhỏ chạy đúng resource budget | Workload lab có giới hạn nhỏ không vượt quá controller đã khai | Engine cgroup details, measured limits, test results |
| `VER-STORAGE` | Build/pull, volume restart và restore thành công | Không thể truy cập host file ngoài permission | Driver info, checksum, ACL và restore record |
| `VER-LIFECYCLE` | User service hoạt động sau reboot/logout theo yêu cầu | Sự cố user service không khiến CI tự dùng privileged/rootful fallback | Service logs, pipeline fail-closed test, recovery report |
| `VER-KERNEL` | Engine chạy với kernel/runtime seccomp/LSM được duyệt | Configuration drift hoặc ngoại lệ userns trái policy được phát hiện | Host inventory, advisory, policy/alert test |

Không thử phá hoại, tạo fork bomb, đọc secrets thật hoặc khai thác kernel để “chứng minh” rootless. Negative tests nên dùng **file giả với permission đã chuẩn bị**, **endpoint giả không chứa dữ liệu**, và **môi trường runner/cluster lab**. Để chứng minh cgroup, sử dụng workload test có timeout và resource budget nhỏ, theo quy trình được phê duyệt.

### 14.5. Tiêu chí chấp nhận dạng Gherkin

```gherkin
Feature: Rootless engine and residual-risk controls

Scenario: An approved application runs through the intended rootless daemon
  Given an approved image digest and a dedicated unprivileged engine user
  And the platform meets documented userns, storage and cgroup requirements
  When the application starts, handles requests and completes a restart test
  Then the engine identity and socket correspond to the rootless configuration
  And UID/GID mappings and resource limits match the approved evidence
  And the application's functional checks pass

Scenario: An untrusted CI job cannot access release assets
  Given a job executing untrusted pull-request code
  When the job attempts to use resources outside its assigned trust domain
  Then it cannot connect to the production daemon socket
  And it cannot read release signing keys or registry push credentials
  And the denial and execution identity are recorded for review

Scenario: Failure does not trigger an uncontrolled privilege fallback
  Given the rootless user service is intentionally unavailable in a lab
  When a build job requests its configured builder endpoint
  Then the job fails with an actionable error
  And it does not silently switch to a rootful Docker daemon
```

Gherkin là **đặc tả test**, không phải bằng chứng đã chạy. Chỉ chuyển `status` của test sang `PASS` sau khi có observed result, context (image digest, user, node, runtime, identity) và link tới evidence.

### 14.6. Mẫu bằng chứng chấp nhận/không chấp nhận

```yaml
# Worksheet minh họa, KHÔNG PHẢI kết quả test đã chạy.
verification_id: ROOTLESS-RISK-REVIEW-EXAMPLE-01
workload: buildrunner
environment: staging-lab
engine_mode: expected_rootless
host_user: REPLACE_WITH_APPROVED_IDENTITY
image_digest: REPLACE_WITH_TRUSTED_IMAGE_DIGEST
kernel_version: REPLACE_WITH_OBSERVED_KERNEL
engine_version: REPLACE_WITH_OBSERVED_ENGINE
storage_driver: REPLACE_WITH_OBSERVED_DRIVER
cgroup_mode: REPLACE_WITH_OBSERVED_MODE
security_policy_revision: REPLACE_WITH_ACTUAL_REVISION
tests:
  - id: VER-MODE
    expected: PASS
    observed: NOT_RUN
  - id: VER-SOCKET
    expected: DENIED_OUT_OF_SCOPE
    observed: NOT_RUN
  - id: VER-SECRET
    expected: DENIED_OUT_OF_SCOPE
    observed: NOT_RUN
  - id: VER-CGROUP
    expected: LIMIT_ENFORCED
    observed: NOT_RUN
decision: INCONCLUSIVE
owner: platform-security
evidence_reference: REPLACE_WITH_SECURE_TEST_REPORT
```

Sau khi test, ghi thêm timestamp, người test, mã commit, phiên bản rootless runtime, rule firewall/CI và giới hạn thử. **Không đưa key/token hoặc thông tin nhạy cảm vào báo cáo mở**, kể cả khi evidence nhằm chứng minh bảo mật.

## 15. Ngoại lệ, rủi ro được chấp nhận và kế hoạch giảm rủi ro

### 15.1. Khi nào cần ngoại lệ?

Một workload có thể chưa đáp ứng đầy đủ rootless vì cần một thiết bị/host interface cụ thể, kernel không hỗ trợ storage driver cần thiết, cgroups delegation chưa đủ, hoặc phần mềm vendor không tương thích. Điều đó **không tự buộc** chọn `--privileged` hoặc giữ rootful daemon cho mọi thành phần. Có thể tách một agent đặc thù khỏi ứng dụng, dùng API/driver chính thức, thay backend storage, chọn node pool phù hợp hoặc lập kế hoạch nâng cấp.

Nếu tổ chức vẫn chọn rootful/privileged hoặc một mode nới quyền, hồ sơ phải chỉ rõ **rủi ro còn lại đã được người có thẩm quyền chấp nhận**, chứ không ghi “đã rootless nên ngoại lệ không cần”.

### 15.2. Mẫu exception record

```yaml
# Hồ sơ ngoại lệ quản trị, không phải policy tự được áp bởi runtime.
exception_id: EX-ROOTLESS-EXAMPLE-01
workload: host-device-observer
environment: restricted-node-pool
owner: platform-observability
risk_approver: designated-security-risk-owner
requested_exception: rootful_component_for_specific_device_api
business_justification: REPLACE_WITH_VERIFIED_TECHNICAL_REQUIREMENT
reason_rootless_not_yet_possible: REPLACE_WITH_TEST_OR_VENDOR_EVIDENCE
alternatives_considered:
  - dedicated_host_service_with_narrow_API
  - supported_device_plugin_or_kernel_interface
  - separate_rootless_application_and_privileged_observer
scope:
  hosts: APPROVED_NODE_SET_ONLY
  service_account: APPROVED_IDENTITY_ONLY
  image_digest: REPLACE_WITH_APPROVED_DIGEST
  mounts_and_capabilities: REPLACE_WITH_REVIEWED_MINIMAL_SCOPE
compensating_controls:
  - host_and_daemon_socket_access_restrictions
  - isolated_node_placement_and_patch_baseline
  - image_provenance_and_registry_policy
  - runtime_telemetry_and_incident_playbook
acceptance_tests:
  - function_test_with_minimal_required_access
  - deny_unapproved_workload_privilege_escalation
  - check_no_untrusted_ci_job_has_host_socket
residual_risk: NOT_ASSESSED
confidence: LOW
expiry: REPLACE_WITH_APPROVED_DATE
reassessment_trigger: kernel_or_runtime_or_vendor_capability_changes
remediation_plan: replace_rootful_requirement_with_narrow_supported_API
decision: PENDING_APPROVAL
```

Hồ sơ này không tự kích hoạt RBAC, admission, kernel policy hay firewall. **Cấu hình enforcement phải khớp scope đã duyệt**: một ngoại lệ cho host device observer không được mở full rootful socket cho tất cả CI jobs hoặc cho tất cả workload trong namespace.

### 15.3. Kiểm soát bù không thể thay thế biện pháp phòng ngừa cốt lõi

| Rủi ro chưa giải quyết | Kiểm soát bù tạm thời | Điều kiện hết ngoại lệ |
| --- | --- | --- |
| Phải chạy một component rootful | Node riêng, RBAC/SSH/daemon access hạn chế, no untrusted code, monitor | Có API/agent khác với quyền tối thiểu được kiểm thử |
| Userns bị chặn bởi distro security policy | Dùng VM/node pool được phép hoặc giữ mô hình đã harden, không tắt LSM đại trà | Kernel/OS/runtime policy có hỗ trợ được duyệt |
| Cgroup resource limit chưa enforce | Hạn số job đồng thời, VM quotas, resource monitoring và node isolation | Cgroups delegation và bounded resource tests pass |
| Rootless storage chưa hỗ trợ workload stateful | Giữ stateful service ở backend được hỗ trợ, backup/test restore | Volume/CSI/storage-driver compatibility verified |
| Registry token chưa tách khỏi build runner | Tạm không chạy untrusted PR trên runner đó; xử lý CI isolation | Negative token-access test pass |
| Runtime audit còn thiếu | Hạn canary nhỏ và log bổ sung ở host/runner/CI | Alert/evidence pipeline có owner và test end-to-end |

Không nên “bù” rủi ro host compromise bằng monitoring đơn thuần nếu không có cách cô lập và kiểm soát truy cập. Tương tự, muốn giảm rủi ro DoS do thiếu cgroups có thể chọn **VM limit ở tầng hạ tầng** nếu được kiểm thử, nhưng điều đó không chứng minh cgroup limit bên trong rootless engine đã có hiệu lực; phải ghi đúng nơi policy được enforce.

### 15.4. Các trigger buộc đánh giá lại

- Nâng kernel, distro hoặc cấu hình user namespace/LSM/seccomp.
- Thay container runtime, RootlessKit/Podman backend, image runtime hoặc OCI runtime.
- Đổi subordinate UID/GID ranges, host user ownership, NFS/local storage hoặc CSI driver.
- Đổi CI runner trust model, Git permissions, registry signing/push token hoặc build cache strategy.
- Thay network backend, reverse proxy, egress policy, public port exposure hoặc cloud identity.
- Thêm/đổi volume, runtime socket mounts, privileged/host namespaces hoặc ServiceAccount permissions.
- Phát hiện kernel/runtime CVE tác động đến mô hình user namespaces đang dùng.
- Thay SLO/tenant sensitivity/node placement, có sự cố hoặc audit chứng minh các giả định cũ sai.

Người phê duyệt có thể yêu cầu đánh giá định kỳ cả khi không có thay đổi rõ ràng. Ngày hết hạn ngoại lệ nên kích hoạt nhắc review, không tự đổi thành `ACCEPTED` vô thời hạn.

## 16. Giám sát residual risk và ứng phó sự cố

### 16.1. Những tín hiệu cần theo dõi

| Tầng | Dấu hiệu | Vì sao liên quan residual risk | Đầu mối xử lý |
| --- | --- | --- | --- |
| Host/kernel | Kernel/LSM audit, userns policy drift, runtime advisory chưa vá | Shared-kernel attack surface vẫn tồn tại | Platform/SecOps |
| Engine/socket | Rootless daemon mới, socket permission đổi, client ngoài scope, CLI trỏ rootful | Có thể mất ranh giới user/engine được thiết kế | Platform |
| Host user | User được thêm sudo/docker group, credential/SSH key mới, home mount bất thường | Rủi ro user host tăng dù engine rootless | IAM/Platform |
| CI/registry | Signing key được dùng từ job lạ, registry push trái quy trình, artefact drift | Rootless không ngăn lạm dụng quyền release/token | DevOps/AppSec |
| Storage | Owner UID/GID drift, cache/volume bất thường, disk/inode saturation | Mất integrity/availability hoặc lộ tài sản shared user | SRE/Storage |
| Network | Listener/egress mới, host admin endpoint reachability bất ngờ | User-mode network không tự chặn kết nối trái policy | Network/SecOps |
| Cgroups | Memory/pids limits không enforce, node resource pressure | DoS còn khả thi dù không có host root | SRE |
| Kubernetes | `hostUsers`, PSA labels, privileged, hostPath, RBAC/SA token drift | Pod userns không bảo vệ những quyền khác | K8s Platform/SecOps |

Một alert nên có `cluster/host`, host user, engine mode, socket/context, container/Pod UID, image digest, node/kernel/runtime revision, thời điểm, actor identity, policy/risk/exception ID và **mức độ tác động dự kiến**. Với CI, liên kết thêm repo/PR/runner ID, workflow, job role, registry event và credential identity. Bảo vệ log khỏi việc chứa private key/token; hạn chế retention và quyền xem theo chính sách.

### 16.2. Phát hiện rootful fallback

Một tình huống nguy hiểm là script CI cố gọi rootless daemon nhưng lỗi kết nối, sau đó tự chạy `docker` không chỉ định context và trỏ vào daemon rootful. Kết quả pipeline có thể vẫn xanh, khiến mọi đánh giá rootless dựa trên label trở nên sai.

Biện pháp thiết kế:

- Trong trusted workflow, chỉ định **Docker context/socket rõ ràng** và xác minh mode tại đầu job.
- Chặn truy cập rootful socket từ untrusted runner, không chỉ ẩn biến môi trường `DOCKER_HOST`.
- Khi rootless endpoint không khả dụng, **fail closed** với lỗi hành động được, không chuyển sang privileged/rootful tự động.
- Cảnh báo khi client/job truy cập socket ngoài inventory hoặc khi engine mode khác baseline.
- Kiểm thử một lần cố ý tắt rootless service **trên lab** và xác minh pipeline dừng, không âm thầm đổi đường.

Đây là ví dụ rõ ràng của rủi ro **configuration drift**: kiểm soát rootless có thể đúng về thiết kế nhưng không còn đúng ở đường thực thi.

### 16.3. Playbook phản ứng khi nghi rootless workload bị chiếm

**Ví dụ:** Hệ thống phát hiện một build job rootless bất thường gọi registry endpoint không thuộc workflow và cố chạm socket khác. Chưa biết có dữ liệu bị lấy hay không. Quy trình xử lý cần tách **phạm vi quyền user** khỏi **dấu hiệu kernel/host compromise**.

| Giai đoạn | Hành động | Bằng chứng và kết quả cần có |
| --- | --- | --- |
| Xác nhận | Xác định runner/user, process, image digest, engine socket, UID map, job/PR và nguồn alert | Biết actor/foothold và mode thực tế, không nhầm rootful với rootless |
| Giới hạn | Dừng job/builder bất thường, cô lập runner/network/credential theo playbook và thẩm quyền | Không còn đường lặp lại hành động; giữ bằng chứng trước khi xóa môi trường nếu khả thi |
| Bảo toàn dữ liệu | Thu CI logs, Docker/Podman events, host user service logs, runtime telemetry, network flow, registry audit, file owner/volume metadata | Có timeline, giữ log nhạy cảm trong kho an toàn |
| Đánh giá phạm vi | Xem user home/secret/socket/cache/volume nào actor có thể tiếp cận; process/kernel anomalies | Không kết luận “an toàn” chỉ vì daemon không root; cũng không kết luận host root compromise khi chưa có bằng chứng |
| Thu hồi | Revoke/rotate registry/cloud/SSH/CI credentials có thể bị lộ, vô hiệu các user/session bị lạm dụng | Credential cũ bị từ chối theo test được phê duyệt |
| Khôi phục | Thay runner/daemon/image từ nguồn tin cậy; restore volume nếu integrity bị ảnh hưởng; xử lý host/node riêng nếu nghi compromise | Chức năng và quyền đã được xác minh lại |
| Tái kiểm chứng | Chạy rootless identity, socket separation, resource/network/secret negative tests và audit checks | Evidence mới đạt đúng yêu cầu của risk register |
| Rút kinh nghiệm | Cập nhật CI trust model, rootless controls, host policy, rủi ro còn lại và playbook | Có owner, hạn, trigger review và hành động phòng ngừa |

Nếu có bằng chứng kernel/host bị chiếm, **chỉ restart rootless daemon hoặc xóa container là không đủ**; cần điều tra node, credential và workloads liên quan theo quy trình IR, cân nhắc reimage node. Ngược lại, một lỗi quyền file `EPERM` đơn thuần khi migration không mặc định là attack; cần triage đúng loại sự cố.

## 17. Bài thực hành tổng hợp: quyết định có nên chọn rootless cho CI và API

### 17.1. Bối cảnh giả định

Một tổ chức SaaS vận hành:

- **`build-a`**: CI runner Linux dùng Docker rootful daemon để build image từ pull requests nội bộ và contributor ngoài tổ chức; release job có quyền ký/push image.
- **`payments-api`**: một API public đọc database bằng workload identity, sử dụng Redis/cache và một volume báo cáo; hiện chạy non-root trong container, node runtime vẫn là rootful.
- **`node-observer`**: agent cần một số dữ liệu kernel/network từ node để giám sát và có image/DaemonSet riêng.

Nhóm platform đề xuất thay **mọi workload** bằng rootless vì muốn giảm nguy cơ container escape. Tuy nhiên khảo sát sơ bộ mới có những nhận định sau, **chưa phải bằng chứng thực thi**:

| Mã | Thông tin ban đầu | Điều chưa được biết |
| --- | --- | --- |
| `A1` | `build-a` hỗ trợ Docker rootless setup trên một VM thử nghiệm | Production runner có userns/LSM/subuid/subgid, storage và cgroups tương thích không? |
| `A2` | Job PR và release đang dùng chung user Linux `ci-runner` | Chúng có chia sẻ HOME/cache/socket/registry token và signing key không? |
| `A3` | `payments-api` chạy `USER 10001` trong image | Rootless daemon có đem lại lợi ích nào khi deploy qua platform thực tế? |
| `A4` | Volume của API có dữ liệu và file owner theo UID hiện tại | UID mapping mới có khiến volume đọc/ghi/restore sai không? |
| `A5` | CI node dùng cgroup v2 | User-level controllers đã delegate và limit test pass chưa? |
| `A6` | Rootless network chạy được trên laptop developer | Backend, DNS, source IP, latency/egress có tương thích production không? |
| `A7` | `node-observer` có yêu cầu truy cập interface host | Có API/agent quyền hẹp thay thế không? Rootless hỗ trợ chức năng nào? |
| `A8` | Kubernetes cluster có version hỗ trợ một số userns features | CSI/CRI/volume support, PSS và SA/RBAC có test trên cluster thật không? |
| `A9` | Đội bảo mật có image scanner, SBOM và chữ ký image | Kernel patch, runtime monitoring, secret scope và socket ACL đang ở trạng thái nào? |

**Nhiệm vụ không phải bật rootless trên production**, mà là đưa ra **quyết định kiến trúc theo từng workload**: `GO`, `CONDITIONAL_GO`, `NO_GO` hoặc `INCONCLUSIVE` với evidence cần thu, owner và kế hoạch khắc phục.

### 17.2. Bài làm yêu cầu

1. Xác định tài sản và actor T0 cho `build-a`, `payments-api`, `node-observer`; vẽ trust boundaries giữa untrusted PR, release, registry, app user, node, kernel và cloud IAM.
2. Viết ít nhất **sáu threat scenarios**, gồm rootful Docker socket, release key lộ, shared user rootless, host volume ACL, cgroup DoS, kernel/userns và API token trong Pod.
3. Với mỗi scenario, ghi **kiểm soát nào rootless giảm được** và **rủi ro nào không giảm**, kèm tác động C/I/A, điều kiện thành công và mức độ chắc chắn.
4. Lập risk register `L×I` trước/sau **có điều kiện**, không điền điểm residual thấp nếu chưa có evidence.
5. Đề xuất kiến trúc cho **ba loại workload**; có thể chọn rootless builder, tách release, Pod user namespace, non-root app, agent quyền hẹp hoặc node pool/VM riêng theo yêu cầu.
6. Liệt kê kiểm soát cần thiết: kernel patch/LSM/seccomp, user/subuid mapping, socket access, network controls, cgroup limits, storage/backup, image trust, RBAC/IAM và runtime monitoring.
7. Thiết kế ít nhất **sáu test dương/âm**; mỗi test ghi expected, observed (ban đầu `NOT_RUN`), environment, owner và nguồn evidence.
8. Viết một ngoại lệ nếu cần rootful `node-observer`: phạm vi node, image digest, quyền Linux/host mount tối thiểu, người phê duyệt, thời hạn và phương án loại bỏ.
9. Lập kế hoạch canary và rollback cho `build-a`, tập trung không làm lộ signing keys và **không fallback rootful** khi rootless service lỗi.
10. Nêu trường hợp nào phải `NO_GO` ngay và trường hợp nào cần `INCONCLUSIVE` vì thiếu bằng chứng.

### 17.3. Ví dụ nhận định và quyết định có điều kiện

| Workload | Kết luận **chưa phải test result** | Quyết định dự kiến | Cần kiểm chứng trước Go |
| --- | --- | --- | --- |
| `build-a` untrusted PR | Rootless có thể giảm host privilege của builder, nhưng shared account với release là rủi ro supply chain cao | `NO_GO` cho **mô hình runner dùng chung**; chuyển sang tách runner/user và làm lại risk review | PR không đọc được release credential, rootful socket; cgroups/storage/rootless identity pass |
| Trusted release job | Cần image trust và quyền ký/push, không nhất thiết dùng daemon rootful | `INCONCLUSIVE` cho kiến trúc rootless release mới | Signing identity separation, provenance/digest và audit, dependency compatibility |
| `payments-api` | Non-root app đã giảm một số quyền; rootless hoặc Pod userns có thể giảm thêm host UID risk | `INCONCLUSIVE` trước volume/CRI/CNI/functional tests | Volume owner/backup, network/DB, SA token, seccomp/LSM, SLO |
| `node-observer` | Một số chức năng có thể thật sự cần host API/device | `NO_GO` cho chuyển nguyên xi nếu chức năng không tương thích | Tách component, API thay thế, per-need permission và exception |

**Phân biệt rõ:** `NO_GO` cho một **thiết kế cụ thể** không đồng nghĩa “không nên dùng rootless ở mọi nơi”. Đội có thể đạt `GO` sau khi thay đổi trust boundary và kiểm thử. Cũng không suy rằng API phải tiếp tục rootful chỉ vì CSI/volume support chưa được xác minh; quyết định đúng khi đó là **thu evidence trước**.

### 17.4. Worksheet ra quyết định

| Rủi ro / tài sản | Pre-control `L×I` | Kiểm soát rootless | Kiểm soát bổ sung | Test/evidence | Residual & confidence | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| Host daemon trong `build-a` | TBD | Rootless user/daemon | No rootful socket; kernel patch | `VER-MODE`, `VER-SOCKET` | UNKNOWN/LOW | Platform |
| CI signing/registry | TBD | Không giải quyết trực tiếp | Tách PR/release identity, token scope | `VER-SECRET`, CI audit | UNKNOWN/LOW | DevOps |
| API volume owner | TBD | UID mapping | Volume ACL/backup/CSI checks | `VER-IDMAP`, `VER-STORAGE` | UNKNOWN/LOW | Storage |
| API credential/IAM | TBD | Không giải quyết trực tiếp | Token scope, RBAC, secrets manager | SA/credential negative tests | UNKNOWN/LOW | AppSec |
| Cgroup availability | TBD | Không tự enforce | cgroup v2 delegation/quota | `VER-CGROUP` | UNKNOWN/LOW | SRE |
| Kernel/userns | TBD | Giảm host permissions, còn kernel chung | Patch, LSM/seccomp, node isolation | `VER-KERNEL` | UNKNOWN/LOW | Security |

Người học hoàn thiện bảng sau các test giả lập hoặc thực hành lab có thẩm quyền. **Không giảm điểm residual chỉ vì đề xuất một control chưa triển khai.**

### 17.5. Tiêu chí chấm bài

| Tiêu chí | Đạt khi |
| --- | --- |
| Đúng trọng tâm residual risk | Không đồng nhất rootless với không còn rủi ro; chỉ ra giới hạn đã được giảm và vẫn tồn tại |
| Threat model có điều kiện | Actor, T0, boundary, tài sản và precondition rõ; không suy đoán host compromise từ RCE |
| So sánh mô hình | Phân biệt rootless daemon, rootful userns-remap, non-root app, Kubernetes Pod userns |
| Risk register | Có inherent/residual, confidence, owner, evidence và ngưỡng quyết định |
| Kiểm soát đa lớp | Kernel/userns, storage, cgroups, network, secrets/IAM, CI/supply chain, runtime logs |
| Validation | Cả positive/negative tests, kết quả observed và nguyên nhân deny; không ghi PASS giả |
| Go/no-go và exception | Không để untrusted PR chạm release secrets; ngoại lệ có scope/time limit và remediation |
| Vận hành/IR | Có canary, fail-closed, rollback, alert owner, triage và phục hồi đáng tin |

## 18. Những nhận định sai thường làm lệch quyết định rootless

| Nhận định chưa đúng | Vì sao sai hoặc thiếu điều kiện | Cách đánh giá đúng |
| --- | --- | --- |
| “Rootless thì không thể container escape.” | Shared kernel và userns attack surface vẫn tồn tại, rủi ro tùy lỗ hổng và quyền | Review kernel/LSM/seccomp, CVE phù hợp, runtime version và threat path cụ thể |
| “Rootless không có tác dụng vì vẫn dùng kernel host.” | Không cần rootful daemon là giảm một đường quyền quan trọng | So sánh quyền daemon/process và tác động host thực tế, không bỏ qua lợi ích |
| “Dockerfile có `USER 10001` là Docker rootless.” | App UID khác daemon UID; daemon có thể vẫn root | Kiểm tra process daemon, context/socket, SecurityOptions và UID mapping |
| “`userns-remap` khiến Docker daemon chạy không có root.” | Daemon rootful vẫn quản trị host, chỉ process container được remap | Tách đánh giá daemon API/socket và app/container UID |
| “Pod `hostUsers: false` có nghĩa Kubernetes rootless toàn phần.” | Chỉ là Pod user namespace khi được runtime hỗ trợ | Review kubelet/CRI/API/CSI và kiểm tra quyền control plane riêng |
| “Root trong container là host root.” | UID 0 trong user namespace có thể map sang UID host không đặc quyền | Đọc `uid_map`/`gid_map` và thử quyền host trong lab |
| “Rootless engine socket không nguy hiểm.” | Client có quyền có thể quản lý mọi tài sản của user engine | Tách user/trust domain, bảo vệ socket/SSH/TLS và audit |
| “Dùng rootless builder là đã bảo vệ signing key.” | Key/token thuộc CI/runner có thể vẫn accessible | Tách untrusted PR khỏi release, kiểm thử secret non-access |
| “Không có UID 0 host nên app không đọc được secret.” | Secret được mount/cấp cho app vẫn có thể bị đọc qua quyền app | Scope secrets, workload identity, mount và authz đúng nhu cầu |
| “Kernel mới là user namespace an toàn tuyệt đối.” | Distro/LSM/userns policy và advisory thay đổi theo môi trường | Patch policy, runtime support và threat model được xác minh |
| “Có `/etc/subuid` nghĩa là rootless đã bảo mật.” | Còn `/etc/subgid`, helpers, mapping thực tế, engine socket và mounts | Kiểm tra toàn chuỗi UID/GID, engine/process và filesystem ACL |
| “Rootless Docker luôn enforce `--memory`/`--pids-limit`.” | Cgroup v2/systemd delegation và controllers có thể chưa đủ | Kiểm tra cgroup info và resource limit test trên lab |
| “Rootless network tự chặn egress.” | User-mode networking cho kết nối theo backend/route thực tế | Egress ACL, firewall, IAM và network flow test |
| “Cổng 8080 thay 80 nghĩa là bảo mật mạng đạt.” | Port không đặc quyền không tự cung cấp auth/TLS/rate limits | Reverse proxy/ingress và application security tests |
| “Rootless cho phép mount `$HOME` an toàn hơn.” | User host có thể giữ keys, token và dữ liệu quan trọng | Mount scope hẹp, dedicated user, secrets không nằm trong app volume |
| “Scanner đã PASS nên rootless residual risk thấp.” | Scan image không chứng minh network/host rights/CI keys/cgroups | Map kiểm soát đúng rủi ro và thực thi negative tests |
| “Pod chạy được là UID mapping/volume đã đúng.” | Pod có thể chạy nhưng data ownership/restore sai | File ownership, persistence và restore drills trên CSI thực tế |
| “Không có alert là không có sự cố.” | Coverage và retention có thể thiếu, hành vi rootless vẫn khả thi | Audit pipeline, sensor coverage và diễn tập cảnh báo |
| “Lỗi rootless thì tạm dùng rootful không cần báo.” | Mất ranh giới an toàn trong đúng lúc hệ thống đang lỗi | Fail closed, ngoại lệ có owner/approval, cảnh báo fallback |
| “Một điểm residual thấp chứng minh mọi tài sản an toàn.” | Điểm tổng có thể che lộ signing key hoặc host admin socket | Risk register theo tài sản/C-I-A, blocker không được bình quân hóa |
| “Bật nhiều biện pháp bảo mật sẽ luôn giảm score.” | Kiểm soát chỉ có ích nếu đúng threat path và đã kiểm chứng | Link từng kiểm soát với test, outcome và độ tin cậy |

## 19. Checklist để phê duyệt hoặc từ chối lựa chọn rootless

### 19.1. Phạm vi và threat model

- [ ] Xác định workload, môi trường, tài sản, actor, T0, trust boundaries và impact C/I/A.
- [ ] Phân biệt rootless daemon, rootful `userns-remap`, container non-root và Kubernetes Pod userns; không dùng thuật ngữ thay nhau.
- [ ] Có danh sách đường tấn công giảm được do rootless và **đường còn lại** theo từng tài sản.
- [ ] Liệt kê môi trường dùng chung user/socket/cache/node, quyền deploy và người có thể thay đổi runtime mode.
- [ ] Phân tách inherent risk, residual risk, accepted risk, risk chưa xác minh; ghi rõ baseline so sánh.

### 19.2. Host kernel và quyền Linux

- [ ] Kernel/distribution, unprivileged userns policy, LSM và seccomp có support matrix và cập nhật bảo mật.
- [ ] Subordinate UID/GID, helpers và ánh xạ `uid_map`/`gid_map` đã được kiểm chứng trên engine/process thực tế.
- [ ] Không cấp `privileged`, host namespaces, hostPath hoặc các capabilities quá rộng để “sửa” rootless khi chưa có nhu cầu được chứng minh.
- [ ] Đã review quyền host user: sudo/docker group, SSH/cloud/registry credentials, home ACL và quyền gián tiếp.
- [ ] Có quy trình xử lý kernel/runtime advisory và kiểm tra lại khi security policy thay đổi.

### 19.3. Socket, dữ liệu, storage, network và resource controls

- [ ] Docker/Podman context/socket xác nhận **đúng engine rootless**, không silently fallback sang rootful.
- [ ] Không mount rootful Docker/CRI socket hoặc `$HOME` chứa secret cho workload ngoài nhu cầu.
- [ ] Tách user/engine/runner theo trust domain; không ghép untrusted PR và trusted release dưới cùng account/socket/credential.
- [ ] Storage driver, filesystem, ownership/ACL, volume persistence, backup/restore và quota được thử bằng dữ liệu giả.
- [ ] Resource limits CPU/RAM/PIDs được enforce theo cgroup v2/delegation hoặc lớp thay thế có bằng chứng.
- [ ] Rootless networking, DNS/TLS, ingress/egress, host-local API, source IP và SLO được kiểm thử theo backend thực tế.
- [ ] User service lifecycle/logout/reboot, recovery, disk pressure và rootless network helpers được giám sát.

### 19.4. CI, Kubernetes, secrets và provenance

- [ ] Image được pin bằng digest, có scan/SBOM/provenance/signing trust theo yêu cầu tổ chức.
- [ ] Untrusted CI jobs không nhận release signing keys, registry push token production, cloud credential hoặc daemon socket đặc quyền.
- [ ] Kubernetes Pod userns (nếu dùng) tương thích phiên bản API/kubelet/CRI/kernel/CSI; Pod volume/owner tests pass.
- [ ] Đã kiểm tra ServiceAccount/RBAC/cloud IAM/secret mount, Pod Security Admission và các quyền Linux độc lập với rootless.
- [ ] Các network/admin API được bảo vệ bởi authn/authz thích hợp, không coi UID mapping là authorization của API.

### 19.5. Risk decision, validation và ứng phó

- [ ] Risk register có asset, actor/T0, preconditions, inherent/residual, confidence, control owner và evidence refs.
- [ ] Positive tests cho chức năng và negative tests cho quyền ngoài scope có `expected`, `observed`, nguyên nhân deny và phạm vi test.
- [ ] Các blocker critical như lộ release key, rootful fallback, unsupported kernel hoặc không enforce limits đều có **no-go** rõ ràng cho scope tương ứng.
- [ ] Có quyết định `GO`, `CONDITIONAL_GO`, `NO_GO` hoặc `INCONCLUSIVE` với người phê duyệt theo risk appetite.
- [ ] Ngoại lệ có business justification, scope, expiry, compensating controls, owner, review trigger và remediation plan.
- [ ] Canary/rollout/rollback được thiết kế để **không nới quyền ngoài ý muốn** và không mất dữ liệu khi chuyển UID mapping/volume.
- [ ] Có audit engine/socket/runner, registry/CI events, kernel/runtime telemetry, alerts đến owner và incident response playbook.
- [ ] Khi image, kernel, runtime, network, storage, IAM, CI trust hoặc luật admission thay đổi, risk register được đánh giá lại.

## Kết luận

**Rootless là biện pháp giảm đặc quyền rất có giá trị khi đúng điều kiện, nhưng không phải bảo đảm an toàn tuyệt đối.** Nó có thể làm suy giảm đáng kể quyền mà daemon và process container có được đối với host, trong khi **kernel dùng chung, user namespace attack surface, dữ liệu của host user, socket quản trị, secrets, CI/supply chain, mạng, cgroups, storage và vận hành** vẫn là các bề mặt cần kiểm soát.

Trong `DEVSECOPS_CONTAINER_SECURITY`, lựa chọn rootless phải xuất phát từ **threat model và rủi ro còn lại được chứng minh**, không phải chỉ từ tên engine, trường cấu hình hoặc một test khởi động. Quy trình đúng là **xác định tài sản và T0 → so sánh mô hình quyền → kiểm thử kỹ thuật và kiểm soát bù → lập risk register với confidence → quyết định go/no-go có owner → canary, audit, rollback và đánh giá lại**. Một quyết định tốt không nhất thiết luôn chọn rootless cho mọi workload: nó chọn **cách giảm quyền phù hợp nhất với chức năng, dữ liệu, kernel, hạ tầng và mức rủi ro mà tổ chức có thể thực sự kiểm soát**.
