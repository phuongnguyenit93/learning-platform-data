# Windows container và khác biệt so với container Linux

> **Chương:** Môi trường đặc thù  
> **Bài học:** Windows container và khác biệt so với container Linux  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — bảo mật container từ build, image scan/SBOM/provenance và registry đến giới hạn đặc quyền, Secrets, Kubernetes policy, runtime monitoring và ứng phó sự cố. Trọng tâm: **điều gì thay đổi khi container chạy Windows thay vì Linux?**

## 1. Vấn đề thực tế: securityContext Linux không thể sao chép sang Windows

Một ứng dụng .NET Framework chuyển từ VM Windows Server vào Kubernetes cần base image Windows Server Core. Người triển khai lấy mẫu Linux:

```yaml
securityContext:
  runAsUser: 10001
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
  seccompProfile:
    type: RuntimeDefault
```

Nếu Pod khai báo `spec.os.name: windows`, Kubernetes có thể **từ chối** nhiều field trên vì chúng chỉ hỗ trợ Linux. Cách xử lý sai là xóa toàn bộ securityContext rồi chạy Windows image với user mặc định, có thể là `ContainerAdministrator`. Một nhầm lẫn khác: nhóm DevOps thấy Docker Windows hỗ trợ `--isolation=hyperv` và suy Kubernetes Windows Pods cũng có VM isolation. Theo tài liệu Kubernetes hiện hành, Windows Pods chỉ hỗ trợ **process isolation**, không phải Hyper-V isolation.

Windows Secrets cũng có khác biệt: data từ Secret volume có thể tồn tại plaintext ở local node storage, không thể mặc định coi như Linux tmpfs. Vì vậy bảo vệ Windows workload cần Windows-native identity/ACL, node encryption và chính sách HostProcess.

### Mục tiêu

Người học sẽ:

1. Phân biệt Linux container, Windows process isolation và Windows Hyper-V isolation.
2. Hiểu Windows host/kernel và container image OS build compatibility.
3. Cấu hình Windows Pod với `spec.os.name`, nodeSelector/Windows build và `windowsOptions.runAsUserName`.
4. Giải thích ContainerUser/ContainerAdministrator, SIDs/NTFS ACLs thay cho UID/GID/capabilities/seccomp.
5. Nhận diện HostProcess, gMSA, Secret projection và Windows CNI/HNS/HCS rủi ro.
6. Thực hành Docker/Kubernetes **trong lab được phê duyệt**, với positive/negative dry-run, không tạo HostProcess Pod thật.
7. Thiết kế image signing/SBOM/CVE, policy CI, patching và incident response phù hợp Windows.

**Điều kiện:** biết Pod/Deployment, Docker, Linux securityContext, ServiceAccount và NetworkPolicy. Khi không có Windows node, thực hiện phần chỉ đọc và dry-run; không tự cài node/Hyper-V/runtime.

## 2. So sánh ba kiểu container

| Thuộc tính | Linux process container | Windows process-isolated container | Windows Hyper-V-isolated container |
| --- | --- | --- | --- |
| Kernel xử lý tiến trình | Linux host kernel | Windows host kernel | Windows kernel riêng trong utility VM |
| Isolation chính | Namespaces/cgroups/capabilities/seccomp/LSM | Windows namespaces/job objects/HCS/HNS/ACL | VM boundary và Windows container mechanisms |
| Danh tính | UID/GID, Linux capabilities | User/SID, access token, ACL | Windows identity bên trong VM |
| Image phù hợp | Linux image | Windows image tương thích host OS build | Windows image theo Hyper-V compatibility matrix |
| Docker Windows engine | Linux mode phải có VM/WSL2 phù hợp | `--isolation=process` | `--isolation=hyperv` |
| Kubernetes Windows Pods | Không chạy Linux image trên Windows node | Được hỗ trợ | Không được Kubernetes hỗ trợ hiện hành |
| Cần Secret/RBAC/egress policies? | Có | Có | Có |

**Cẩn trọng:** tên Docker isolation mode khác với Kubernetes RuntimeClass và khác cả VM-backed sandbox trên Linux. Không dùng tên class `hyperv` làm bằng chứng Windows Kubernetes đã bật Hyper-V.

## 3. Kiến trúc Windows containers trên Kubernetes

```mermaid
flowchart TD
  G["Pod manifest/Deployment"] --> A["API server: RBAC, admission, PSS"]
  A --> S["Scheduler: Windows OS/build node selector"]
  S --> K["Windows kubelet"]
  K --> C["containerd Windows CRI"]
  C --> H["Host Compute Service (HCS)"]
  C --> N["CNI + Host Networking Service (HNS)"]
  H --> P["Windows process-isolated container"]
  P --> W["Windows host kernel"]
  N --> V["Windows vNIC/vSwitch/VFP network policies"]
```

Các tầng:

- Kubelet gọi CRI để khởi tạo container.
- Containerd/CRI sử dụng Windows host APIs/HCS.
- HNS quản lý virtual networks, endpoints và các policies liên quan CNI.
- Windows job objects và namespace filtering giới hạn resources/processes.
- Kubernetes RBAC/admission quyết định ai được tạo Pod, không tự đặt Windows ACLs trên mọi host file.
- HostProcess là trường hợp quyền node cao, không phải lựa chọn cho app phổ thông.

## 4. Windows process isolation: chia sẻ kernel

Ở Windows process isolation, các container **chia sẻ host Windows kernel**, tương tự khái niệm Linux containers chia sẻ host Linux kernel nhưng cơ chế nội bộ khác.

- ContainerAdministrator bên trong container không mặc định là host Administrator; tuy vậy nhiều resources/mounts có thể vẫn bị tác động nếu cấp sai.
- Kernel/HCS/containerd vulnerability và node administrator compromise vẫn là rủi ro chung.
- Không có Linux POSIX capability sets, `no_new_privs` hay seccomp/SELinux runtime semantics giống Linux.
- Để giảm attack surface: ContainerUser, Windows ACL, Secret/RBAC, CNI egress policy, image trust và node isolation khi cần.
- Không xem Windows process isolation là VM per tenant; workloads không đáng tin cần threat model rõ và phương án node/cluster riêng khi cần.

## 5. Docker Windows có Hyper-V isolation, Kubernetes Windows không

Trên **Docker Windows engine** với host/image compatibility và quyền đã phê duyệt:

```powershell
# Windows host lab, process isolation:
docker run --rm --isolation=process mcr.microsoft.com/windows/servercore:ltsc2022 cmd.exe /S /C ver

# Chỉ khi host được cài Hyper-V và mode này được hỗ trợ:
docker run --rm --isolation=hyperv mcr.microsoft.com/windows/servercore:ltsc2022 cmd.exe /S /C ver
```

Hyper-V isolation cung cấp utility VM với Windows kernel riêng, tăng separation với host, đổi lại startup/cost. **Không** đồng nghĩa Kubernetes Windows Pod hỗ trợ Hyper-V isolation. Windows process-isolated containers trong Kubernetes có giới hạn khác Docker standalone.

Linux containers trên Windows developer desktop thường chạy qua Linux VM/WSL2; không phải Linux binaries được Windows kernel thực thi trực tiếp.

## 6. Windows base image và Windows host build

| Image family | Phù hợp | Lưu ý |
| --- | --- | --- |
| `mcr.microsoft.com/windows/nanoserver:ltsc2022` | App Windows API subset, modern runtimes | Gọn hơn, không đầy đủ PowerShell/.NET Framework |
| `mcr.microsoft.com/windows/servercore:ltsc2022` | .NET Framework, Windows APIs rộng hơn, PowerShell | Image lớn, patching/resource costs |
| `mcr.microsoft.com/windows/server:ltsc2022` | Workloads cần Windows APIs rộng đặc biệt | Footprint lớn, cần lý do |
| Các image `ltsc2025` | Host Windows Server 2025 được hỗ trợ | Kiểm tra image/build compatibility và availability |
| Linux `alpine`/`ubuntu` | Linux node | Không chạy dưới Windows process isolation |

Kubernetes Windows nodes hiện hỗ trợ Windows Server 2022/2025 theo version/distribution tương ứng. Windows process isolation có host/image version compatibility requirements, không coi mọi image cũ chạy trên mọi node mới.

Ví dụ node label Windows Server 2022:

```yaml
nodeSelector:
  kubernetes.io/os: windows
  node.kubernetes.io/windows-build: "10.0.20348"
```

Windows Server 2025 có build khác (chẳng hạn `10.0.26100`). **Đọc nhãn node thật** và đối chiếu Microsoft Windows container compatibility matrix trước triển khai.

**Hai vòng đời patch độc lập:** cập nhật Windows host kernel/HCS/HNS/kubelet/CRI; đồng thời rebuild/rebase image Windows base layers, scan CVE và ký/pin image digest. Host được vá không tự cập nhật image đã chạy, và ngược lại.

## 7. Windows và Linux cùng cluster, không cùng Pod

```mermaid
flowchart LR
  C["Kubernetes control plane"] --> L["Linux worker"]
  C --> W["Windows worker"]
  L --> P1["Pod Linux: app + Linux sidecar"]
  W --> P2["Pod Windows: app + Windows sidecar"]
  P1 <-. "Service, HTTP, mTLS" .-> P2
```

Không đặt Windows container cùng Linux sidecar vào một Pod. Tách thành Pods phù hợp với OS/architecture của node; kết nối qua Service/DNS/mTLS.

Rà soát image platform, service-mesh sidecars, logging/security DaemonSets, CNI, CSI/PVC và deployment templates riêng. Một Linux-only agent/image không tự tương thích với Windows node.

## 8. `spec.os.name` không phải scheduler selector

```yaml
spec:
  os:
    name: windows
  nodeSelector:
    kubernetes.io/os: windows
    node.kubernetes.io/windows-build: "10.0.20348"
```

- `spec.os.name: windows` xác định OS semantics/API field validation.
- `nodeSelector: kubernetes.io/os: windows` là ràng buộc scheduler để chọn Windows node.
- `node.kubernetes.io/windows-build` hỗ trợ chọn đúng Windows host version cho image.
- Kubernetes **không dùng trực tiếp `spec.os.name` để schedule**.
- Windows tainted nodes có thể cần toleration, nhưng toleration không tự ép node placement.
- Không trao quyền sửa node labels/taints hoặc deployment nodeSelector cho tenant chưa đáng tin.

Một manifest hợp lệ qua API có thể vẫn `Pending` nếu không có node tương thích.

## 9. Linux securityContext fields không hợp lệ trên Windows Pod

| Linux field | Trên Windows `spec.os.name=windows` | Thay thế phù hợp |
| --- | --- | --- |
| `runAsUser`, `runAsGroup` | Không hỗ trợ | `windowsOptions.runAsUserName`, Windows user/SID |
| `fsGroup`/`supplementalGroups` | Không hỗ trợ | NTFS ACL, Windows storage driver |
| `capabilities.add/drop` | Không hỗ trợ | ContainerUser, Windows permissions/host hardening |
| `allowPrivilegeEscalation` | Không hỗ trợ Linux NNP semantics | Cấm HostProcess và giới hạn Windows process token |
| `seccompProfile`, SELinux, AppArmor | Linux-only | Windows-native OS/EDR controls |
| `readOnlyRootFilesystem` | Không hỗ trợ | Read-only data volumes, ACL; Windows registry cần writable filesystem |
| `privileged` | Linux-style privileged không hỗ trợ | HostProcess chỉ cho admin/system agents |
| `procMount`/`shareProcessNamespace` | Không có Linux /proc/process ns model | Windows process/job object mechanisms |
| Linux sysctl | Không hỗ trợ | Windows host/HNS configuration theo OS support |
| `runAsNonRoot` | **Có hỗ trợ** | Dùng cùng `ContainerUser` cho app thường |

Đoạn Windows securityContext đúng hướng:

```yaml
spec:
  os:
    name: windows
  securityContext:
    runAsNonRoot: true
    windowsOptions:
      runAsUserName: ContainerUser
  containers:
    - name: app
      image: mcr.microsoft.com/windows/servercore:ltsc2022
      securityContext:
        windowsOptions:
          runAsUserName: ContainerUser
```

Đây là **fragment**, chưa có selector/command. Những field Linux-only có thể bị API validation từ chối trước khi chính sách PSS được xét; cần phân loại đúng lỗi.

## 10. ContainerUser, ContainerAdministrator và ACLs

Windows containers có built-in `ContainerUser` (hạn chế) và `ContainerAdministrator` (quyền quản trị trong container). Theo tài liệu, Nano Server images thường mặc định ContainerUser còn Server Core images thường mặc định ContainerAdministrator. **Không dựa vào mặc định** khi chạy production.

Dockerfile Windows minh họa:

```dockerfile
FROM mcr.microsoft.com/windows/servercore:ltsc2022
WORKDIR C:\app
# Setup/build cần quyền cao chỉ trong giai đoạn đã review.
USER ContainerUser
CMD ["cmd.exe", "/S", "/C", "whoami"]
```

Trong Windows, access token chứa SIDs và privileges; NTFS ACLs kiểm soát file/object access thay cho Linux UID/GID/chmod và capabilities. Kiểm tra **read-only** trong container lab:

```powershell
whoami
whoami /user
whoami /groups
icacls C:\app
```

Không chỉnh ACL ở `C:\` hoặc `C:\Windows`, không cấp `Everyone:(F)` để chữa lỗi. Nếu app cần ghi, cấp quyền hẹp vào đúng data directory, không chạy ContainerAdministrator hoặc HostProcess mặc định.


## 11. HostProcess: đường có quyền node cao trên Windows

Windows không hỗ trợ `privileged: true` theo Linux. Kubernetes có **HostProcess containers** để chạy một số system/node agents (networking, logging, storage, security). HostProcess không phải một container app bình thường; nó có thể tiếp cận host resources ở mức mạnh, nên được bảo vệ như code quản trị node.

Đặc điểm:

- `securityContext.windowsOptions.hostProcess: true` là flag đặc thù Windows.
- HostProcess Pod phải có `hostNetwork: true` và cấu hình Windows `runAsUserName` phù hợp.
- Tài khoản Windows mức host, HostProcess mount/pipe access và privileges có thể làm blast radius tới node.
- Pod Security Standards **Baseline** và **Restricted** chặn HostProcess. Chỉ hệ thống được phê duyệt mới có thể dùng profile/namespace cho phép.
- Tránh đưa app production sang HostProcess khi gặp lỗi `Access is denied`; trước tiên kiểm tra ACL/user/volume.

### 11.1. Manifest HostProcess chỉ để nhận diện — không tạo thật

```yaml
# KHÔNG tạo Pod này thật; chỉ dùng --dry-run=server trong namespace Restricted lab.
apiVersion: v1
kind: Pod
metadata:
  name: win-bad-hostprocess
  namespace: windows-security-lab
spec:
  os:
    name: windows
  nodeSelector:
    kubernetes.io/os: windows
  hostNetwork: true
  securityContext:
    windowsOptions:
      hostProcess: true
      runAsUserName: 'NT AUTHORITY\SYSTEM'
  containers:
    - name: agent
      image: mcr.microsoft.com/windows/servercore:ltsc2022
      command: ["cmd.exe", "/S", "/C"]
      args: ["echo DRY_RUN_ONLY"]
      securityContext:
        windowsOptions:
          hostProcess: true
          runAsUserName: 'NT AUTHORITY\SYSTEM'
```

**Tuyệt đối không chạy `kubectl apply -f win-bad-hostprocess.yaml`.** Nếu một namespace cho phép HostProcess, manifest này có thể tạo workload quyền cao; ca negative chỉ được gửi server dry-run và phải kiểm tra nguyên nhân deny.

### 11.2. Bảo vệ HostProcess

- Giới hạn quyền tạo/sửa Pod, DaemonSet và HostProcess bằng RBAC + admission.
- Cách ly namespaces của node agents, chỉ cho phép image đã ký/pin digest.
- Không cấp AD/gMSA/domain admin identity khi không thực sự cần.
- Bảo vệ Windows node services, host named pipes, ETW/Event Logs, storage volumes.
- Theo dõi ai tạo HostProcess, ở node nào, với image digest nào; có approval và thời hạn.
- Nếu HostProcess bị chiếm, điều tra **toàn node và Pods cùng node**, không chỉ một container.

## 12. Pod Security Standards theo loại OS

Pod Security Admission có mức `Privileged`, `Baseline` và `Restricted`. Với Windows Pod khai `spec.os.name: windows` trên Kubernetes versions hỗ trợ:

- Rule về Linux `capabilities`, `seccomp` và `allowPrivilegeEscalation` không áp đặt theo cách Linux.
- `runAsNonRoot` vẫn có ý nghĩa và Restricted yêu cầu process không root/admin.
- HostProcess bị cấm bởi Baseline và Restricted.
- Một số checks về host access, securityContext, volume types cần được đánh giá theo Windows semantics.
- PSS **không** tự tạo NTFS ACL, mã hóa node disk, ràng buộc gMSA hoặc bảo đảm host/image build matching.

### 12.1. Policy doanh nghiệp phải phân nhánh Windows và Linux

```text
Nếu Pod OS == windows:
  yêu cầu nodeSelector kubernetes.io/os=windows
  kiểm chứng Windows build/image family tương thích
  yêu cầu runAsNonRoot và ContainerUser cho app thông thường
  deny HostProcess/host named pipes ở app namespace
  kiểm soát image digest, signature, provenance và SBOM
  kiểm soát gMSA, ServiceAccount, Secrets, network egress

Nếu Pod OS == linux:
  yêu cầu runAsNonRoot, allowPrivilegeEscalation=false
  yêu cầu capabilities.drop=ALL, seccomp/LSM phù hợp
  deny privileged, hostPath và runtime socket theo policy
```

Đây là pseudocode, **không phải** API object. Áp dụng bằng ValidatingAdmissionPolicy/CEL, Kyverno/Gatekeeper hoặc webhook theo version/platform, có positive/negative fixtures cho cả hai OS. Nếu user có thể tự sửa nodeSelector hoặc Pod labels để bypass, phải bảo vệ nguồn tin cậy của selectors và ownership.

## 13. Windows Secret volumes cần bảo vệ node disk

Kubernetes Secrets được cấp vào Pod qua env hoặc volume trên cả hai OS. Tuy nhiên, **Windows Secret volume data có thể được ghi plaintext vào local node storage**; trên Linux, Kubernetes thường dùng tmpfs cho Secret volume.

Những gì phải kiểm soát:

1. **Windows file ACLs** bảo vệ nơi node lưu dữ liệu từ Secret projections.
2. **BitLocker/volume encryption** cho node disks và quản lý encryption keys.
3. Kubernetes Secret encryption at rest trong etcd — khác bảo vệ node storage.
4. RBAC về `get/list/watch secrets`, quyền `create pods`, `pods/exec` và quyền host.
5. Container mounts được giới hạn; tắt `automountServiceAccountToken` nếu app không cần API.
6. External secret provider/CSI/workload identity chỉ dùng nếu **có Windows support được xác minh**.
7. Credential scope nhỏ, TTL ngắn, rotate/revoke tại issuer khi nghi lộ.
8. Log redaction, kiểm soát backups/snapshots/exports vì Secret có thể được sao chép.

**Không dùng Secret thật trong lab và không in env/password để kiểm tra.** Xóa Pod hoặc Kubernetes Secret object không tự vô hiệu credential đã rời cluster.

## 14. Danh tính Windows, Kubernetes ServiceAccount và gMSA

| Loại danh tính | Issuer | Mục đích |
| --- | --- | --- |
| Kubernetes ServiceAccount | Kubernetes API | Gọi Kubernetes API theo RBAC |
| ContainerUser/local Windows user | Windows container | Access token/ACL cho process và file |
| Group Managed Service Account (gMSA) | Active Directory | Domain/Kerberos access tới SQL/SMB/Windows services |
| Cloud workload identity | Cloud IAM/STS | Cloud APIs theo federation, scope và TTL |

**gMSA không phải ServiceAccount token.** Kubernetes hỗ trợ gMSA với `GMSACredentialSpec` CRD, mutating/validating admission webhooks và RBAC verb `use` để hạn chế ServiceAccount nào được tham chiếu credential spec.

```mermaid
flowchart LR
  P["Windows Pod gmsaCredentialSpecName"] --> W["gMSA webhooks"]
  S["Kubernetes ServiceAccount"] --> R["RBAC: use exact gMSA spec"]
  R --> W
  W --> C["Windows container runtime"]
  C --> A["AD identity / Kerberos to service"]
```

CredentialSpec mô tả gMSA cho runtime, không phải password plaintext. Setup Active Directory, SPNs, gMSA rights, CRD/webhooks và node association là trách nhiệm identity/platform operator, **không phải phần lab tự tạo**.

### 14.1. Đoạn trích gMSA — chỉ để review

```yaml
spec:
  os:
    name: windows
  serviceAccountName: app-gmsa
  securityContext:
    runAsNonRoot: true
    windowsOptions:
      runAsUserName: ContainerUser
      gmsaCredentialSpecName: example-app-gmsa
  nodeSelector:
    kubernetes.io/os: windows
```

Không tự tạo gMSA, không cấp `use *` mọi credspec và không bake AD password vào image/Pod/CI log. Test positive/negative `use` permissions chỉ trong cluster lab đã có gMSA được operator chuẩn bị.

## 15. Windows networking: HNS/CNI không phải Linux iptables

Windows networking dùng HNS/HCS, virtual NICs, virtual switches và policies (VFP) qua CNI plugin. Linux CNI có thể dựa vào iptables/nftables/eBPF; không thể mặc định cùng feature matrix.

Một NetworkPolicy object **không chứng minh** Windows dataplane đang enforce tất cả rules. Phải kiểm tra plugin support và chạy connectivity tests.

| Ca | Kiểm tra | Điều cần tránh |
| --- | --- | --- |
| DNS/Service | Windows Pod resolve và connect tới Service | Không coi ping lỗi là bằng chứng mọi TCP/UDP hỏng |
| Linux↔Windows | Giao tiếp HTTP/mTLS qua hai Pods | Không nhét Linux sidecar vào Windows Pod |
| Egress deny | TCP connect tới endpoint không được phép thất bại vì policy | Không chỉ đọc YAML NetworkPolicy |
| Local ServiceIP/NodePort | Kiểm tra Windows HNS/CNI behavior thực tế | Không mặc định giống Linux |
| IPv6/overlay | Version/feature matrix của CNI | Không suy hỗ trợ universal |
| Service mesh | Sidecar Windows image/proxy support | Không copy Linux iptables agent |

Một số triển khai Windows CNI có giới hạn ICMP/NAT, local NodePort hoặc overlay IPv6. Hãy thử **TCP/HTTPS application requests** và đối chiếu plugin telemetry thay vì chỉ `ping`.

## 16. Storage Windows: root filesystem và NTFS ACL khác Linux

Windows containers sử dụng Windows registry state, NTFS/layered filesystem, permissions thông qua ACL/SIDs:

- `readOnlyRootFilesystem: true` không hỗ trợ như Linux vì system/registry processes cần write.
- Read-only **data volumes** có thể hữu ích khi được storage driver hỗ trợ.
- Paths Windows dạng `C:\app`, `C:\data`; không copy `/var/run` theo Linux.
- Volume user/group/mode bits/`fsGroup` không có same semantics.
- Docker vs containerd/CSI có thể khác nhau ở cách mount directory/single file.
- CSI/PVC/SMB/NTFS/backup cần kiểm tra theo Windows node support.
- Host named pipes hoặc admin shares cần bị chặn với app thường.
- BitLocker, ACL và Secret rotation vẫn cần vì Windows node có thể lưu dữ liệu Secret cục bộ.

Không khắc phục lỗi permission bằng cách nâng toàn Pod thành ContainerAdministrator hoặc HostProcess. Tìm đúng user, ACL, path, storage driver.

## 17. Windows resource management khác cgroups

| Khía cạnh | Linux | Windows |
| --- | --- | --- |
| Process/resource boundary | cgroups, namespaces | Job objects, Windows container namespace filtering |
| CPU/memory | Kubernetes requests/limits + cgroup enforcement | Requests/limits với Windows implementation khác |
| HugePages | Hỗ trợ theo node/kernel | Không hỗ trợ theo cách Linux |
| PIDPressure/eviction | Linux kubelet/cgroup metrics | Windows kubelet hỗ trợ/behavior khác |
| Process debug | `/proc`, `CapEff`, `NoNewPrivs` | Windows tools/performance counters/Event Logs |
| Termination/lifecycle | Linux signals/process model | Windows services/job objects semantics |

Không dùng `cat /proc/1/status` làm bằng chứng trên Windows; dùng Windows process/node metrics, containerd/HCS events và performance tests. Windows memory overcommit/scheduling có thể khác, cần đặt requests/limits phù hợp và test eviction/failure modes.

## 18. Logging và Windows-native runtime monitoring

`kubectl exec` và `kubectl logs` vẫn hoạt động về mặt Kubernetes API nhưng command environment khác:

- `cmd.exe` có trong các Windows images thích hợp; PowerShell thường có trên Server Core nhưng **không mặc định** trên Nano Server.
- Windows Event Logs, ETW, HCS/HNS/containerd telemetry và Windows-native EDR quan trọng.
- Linux auditd/eBPF/seccomp/Falco-based host assumptions không tự đúng trên Windows node.
- Windows security/logging DaemonSet hoặc HostProcess cần Windows-compatible image và review quyền node.
- Logs có thể chứa HTTP headers, cookies, API keys, Kerberos/AD metadata; dùng structured logging allowlist/redaction.
- Bảo vệ exporters, archives, session recording và quyền `pods/log`/`pods/exec`.
- Monitor HCS/HNS errors, container crashes, image pull latency, node patch/reboot events và HostProcess creation.

**Không đưa credential thật vào command line hoặc incident ticket** để chứng minh ứng dụng hoạt động.

## 19. Lab A — Docker Windows: quan sát process/Hyper-V isolation an toàn

**Chỉ thực hiện** trên Windows host/VM lab có Docker Windows container engine, quyền truy cập daemon và image/host compatibility đã xác nhận. Không bật Hyper-V, cài runtime, sửa daemon.json hay chạy Docker trên host production chỉ để học.

### Bước 1 — Xem Windows host và daemon

```powershell
docker version
docker info --format '{{.OSType}}'
Get-ComputerInfo | Select-Object OsName,OsVersion,OsBuildNumber
```

Nếu Engine OS là `linux`, **SKIP** Windows process container lab; Docker Desktop có thể đang dùng Linux VM/WSL2. Không coi Linux container chạy được trên Windows desktop là Windows process isolation.

### Bước 2 — Xem image platform khi đã có image

```powershell
docker image inspect mcr.microsoft.com/windows/servercore:ltsc2022 --format '{{.Os}} {{.Architecture}}'
```

Nếu image chưa có, pull chỉ khi được phép và có disk/network capacity; Windows images có kích thước đáng kể. Nếu không sẵn sàng, ghi `SKIPPED: image absent`.

### Bước 3 — Process isolation non-admin identity

```powershell
docker run --rm --isolation=process --user ContainerUser mcr.microsoft.com/windows/servercore:ltsc2022 cmd.exe /S /C "whoami && ver"
```

**Kỳ vọng:** process là ContainerUser và version image tương ứng. Nếu gặp host/image version mismatch, **không** tắt compatibility checks hay tăng quyền. Đối chiếu matrix của Microsoft.

### Bước 4 — Hyper-V isolation tùy chọn (Docker, không Kubernetes)

Chỉ khi operator xác nhận host/Hyper-V/nested virtualization phù hợp:

```powershell
docker run --rm --isolation=hyperv --user ContainerUser mcr.microsoft.com/windows/servercore:ltsc2022 cmd.exe /S /C "whoami && ver"
```

Output `whoami` có thể gần giống process mode, **không chứng minh isolation giống nhau**. Nếu muốn xem mode qua `docker inspect`, cần chạy một container có vòng đời dài trong lab rồi inspect nó trước khi xóa. Container `--rm` ở trên biến mất sau khi command hoàn tất.

**Điểm học:** Docker isolation options không phải Kubernetes Windows RuntimeClass support.

## 20. Lab B — Inventory Windows nodes và build labels (chỉ đọc)

**Mục tiêu:** biết cluster lab có Windows nodes không, phân biệt OS, image build và CRI version. Không tạo/sửa tài nguyên.

```bash
kubectl config current-context
kubectl get nodes -o wide

kubectl get nodes -L kubernetes.io/os,node.kubernetes.io/windows-build

kubectl get nodes -l kubernetes.io/os=windows --show-labels
```

Kỳ vọng:

- Có Windows nodes sẽ thấy `kubernetes.io/os=windows`.
- Label `node.kubernetes.io/windows-build` cho biết Windows OS build, cần đối chiếu image tag.
- Nếu chỉ có Linux nodes, Windows runtime lab sau phải **SKIP**; không tự tạo node mới hoặc gắn nhãn Linux node thành Windows.
- `containerRuntimeVersion` từ Node status cho biết CRI version, không chứng minh image tương thích/Windows process chạy thành công.

Tạo ma trận bằng chứng lab:

| Node | OS | Windows build | CRI | Image planned | Ready/compatible? |
| --- | --- | --- | --- | --- | --- |
| WIN-LAB-01 | windows | Ví dụ 10.0.20348 | containerd version | servercore:ltsc2022 | Xác minh |
| WIN-LAB-02 | windows | Ví dụ 10.0.26100 | containerd version | servercore:ltsc2025 | Xác minh |

Cả build labels lẫn images trong bảng là **ví dụ**, không phải danh sách node có thật trong cluster.

## 21. Lab C — Positive/negative server-side dry-run với Windows Pod

**Mục tiêu:** tạo manifest Windows an toàn, kiểm tra API Windows field semantics và HostProcess denial mà không tạo Pod đặc quyền.

**Điều kiện:** Kubernetes cluster lab có Pod Security Admission, quyền tạo namespace/Pods. Nếu không có Windows node, vẫn có thể thử API dry-run nhưng **không được suy là runtime chạy được**.

### Bước 1 — Namespace riêng

```bash
kubectl create namespace windows-security-lab

kubectl label namespace windows-security-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace windows-security-lab --show-labels
kubectl auth can-i create pods -n windows-security-lab
```

Nếu namespace đã tồn tại của người khác, **không** sửa labels; chọn một namespace lab mới và thay nhất quán trong tất cả files. Trong production pin PSS version đã kiểm thử; `latest` chỉ dùng ví dụ lab.

### Bước 2 — Positive fixture: `win-good.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: win-good
  namespace: windows-security-lab
  labels:
    app: win-good
spec:
  os:
    name: windows
  nodeSelector:
    kubernetes.io/os: windows
    node.kubernetes.io/windows-build: "10.0.20348"
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    windowsOptions:
      runAsUserName: ContainerUser
  containers:
    - name: test
      image: mcr.microsoft.com/windows/servercore:ltsc2022
      command: ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command"]
      args:
        - "Write-Output 'WINDOWS_LAB_OK'; Start-Sleep -Seconds 600"
      resources:
        requests:
          cpu: 100m
          memory: 256Mi
        limits:
          cpu: "1"
          memory: 1024Mi
      securityContext:
        windowsOptions:
          runAsUserName: ContainerUser
```

**Chỉ dùng Windows Server 2022 node/image phù hợp.** Không đặt Linux-only seccomp/APE/capabilities/rootfs RO. Image Server Core có PowerShell; Nano Server không mặc định có. App chạy dưới ContainerUser và không tự mount API token.

Kiểm tra admission:

```bash
kubectl apply --dry-run=server -f win-good.yaml
```

**Kỳ vọng:** được API nhận nếu RBAC, PSS và policies khác cho phép. Nó chưa chứng minh scheduling/image pull/runtime.

### Bước 3 — Negative: Linux-only capability field

Tạo bản sao `win-good.yaml` thành `win-bad-linux-fields.yaml`, đổi tên Pod thành `win-bad-linux-fields` và **chỉ** bổ sung dưới container securityContext:

```yaml
securityContext:
  windowsOptions:
    runAsUserName: ContainerUser
  capabilities:
    drop: ["ALL"]  # Linux-only, invalid for spec.os.name=windows
```

Chạy:

```bash
kubectl apply --dry-run=server -f win-bad-linux-fields.yaml
```

**Kỳ vọng:** API validation từ chối Linux-specific field với Windows Pod. Đây là **field compatibility test**, không phải bằng chứng Windows PSS đã chặn capability.

### Bước 4 — Negative: HostProcess dưới Restricted

Lưu mẫu đầy đủ ở mục 11.1 thành `win-bad-hostprocess.yaml` rồi chạy **duy nhất dry-run**:

```bash
kubectl apply --dry-run=server -f win-bad-hostprocess.yaml
```

**Kỳ vọng:** bị PSS Restricted/Baseline từ chối HostProcess. Nếu lỗi là `cannot create pods`, YAML schema hoặc webhook failure, đó là **INCONCLUSIVE**, không phải policy PASS.

**Không tạo HostProcess Pod thật.** Không chạy `kubectl apply -f win-bad-hostprocess.yaml`.

### Bước 5 — Ghi evidence phân biệt ba kết quả

| Test | Expected | PASS khi |
| --- | --- | --- |
| P-WIN-01 | ALLOW | win-good server dry-run thành công |
| N-WIN-01 | DENY | API từ chối `capabilities` trong Windows Pod |
| N-WIN-02 | DENY | PSA từ chối HostProcess với thông báo đúng |
| F-WIN-01 | INCONCLUSIVE | Lỗi RBAC/network/schema khác rule hoặc webhook timeout |
| F-WIN-02 | SKIP RUNTIME | Không có Windows node phù hợp, không tạo live Pod |

Đừng đếm mọi HTTP 403 hoặc exit nonzero là negative PASS. Đánh giá **policy/field error reason** và cluster context.

### Bước 6 — Không để lại object nguy hiểm

Server-side dry-run không tạo các negative Pods. Có thể giữ namespace để làm lab tiếp theo hoặc xóa **nếu chính bạn tạo và không ai khác dùng**:

```bash
# Không tự xóa namespace nếu chưa kiểm tra quyền sở hữu.
# kubectl delete namespace windows-security-lab
```


## 22. Lab D — Chạy Windows Pod non-admin khi có Windows node (tùy chọn)

**Chỉ thực hiện** nếu cluster lab có Windows Server 2022 worker, node Ready, đúng Windows build label `10.0.20348`, image `servercore:ltsc2022` được phép pull và người học có quyền tạo Pod. Nếu không, ghi **SKIPPED: compatible Windows worker unavailable**, không tự cài Windows node hoặc chuyển Windows 2025 host thành 2022.

### Bước 1 — Xác minh tiền điều kiện

```bash
kubectl get nodes -l kubernetes.io/os=windows -o wide
kubectl get nodes -l node.kubernetes.io/windows-build=10.0.20348 -o wide
kubectl auth can-i create pods -n windows-security-lab
```

Nếu chỉ có Windows 2025 nodes, tạo fixture riêng với image/Windows build đã được operator xác nhận; không dùng ltsc2022 như thể tương thích process isolation tự động.

### Bước 2 — Tạo Pod hợp lệ sau khi positive dry-run PASS

```bash
kubectl apply -f win-good.yaml

kubectl -n windows-security-lab get pod win-good -o wide

kubectl -n windows-security-lab wait \
  --for=condition=Ready pod/win-good --timeout=180s
```

**Kỳ vọng:** Pod Running/Ready sau khi image đã pull và PowerShell sleep process chạy. Windows Server Core image lớn, startup có thể lâu và cần memory/network capacity; timeout chỉ là lab setting, không phải SLO.

Nếu không Ready, **không** chỉnh HostProcess hoặc ContainerAdministrator để ép chạy. Dùng events, Pod status và node image compatibility để tìm lỗi thực.

### Bước 3 — Xác minh Windows user và log

```bash
kubectl -n windows-security-lab logs win-good -c test --tail=10

kubectl -n windows-security-lab exec win-good -c test -- cmd.exe /S /C whoami

kubectl -n windows-security-lab get pod win-good \
  -o jsonpath='{.spec.os.name}{"\n"}{.spec.nodeName}{"\n"}{.spec.securityContext.windowsOptions.runAsUserName}{"\n"}'
```

**Kỳ vọng:** log chứa `WINDOWS_LAB_OK`; `whoami` cho thấy ContainerUser; Pod spec là Windows và node thuộc Windows 2022 pool.

Nếu user kiểm thử không được `pods/exec`, đánh dấu `NOT_RUN: missing exec permission` thay vì tự xin cluster-admin. Không dùng lệnh `env`, in secrets hoặc đọc host paths.

### Bước 4 — Chỉ đọc node/operator evidence khi cần

Node/platform operator có thể đối chiếu Windows HCS/containerd logs, Event Logs/ETW, patch/build metadata và node network/secret storage controls bằng kênh vận hành đã phê duyệt. Không chạy HostProcess debug Pod tùy tiện.

### Bước 5 — Cleanup

```bash
kubectl -n windows-security-lab delete pod win-good --ignore-not-found

# Chỉ xóa namespace nếu do bạn tạo, đã xác nhận không có
# resource của người khác và được phép:
# kubectl delete namespace windows-security-lab
```

Không xóa resources không thuộc lab hoặc dùng lệnh `kubectl delete pods --all`. Hai negative tests không tạo Pod thật vì dùng dry-run.

## 23. Lab E — Đối chiếu Linux security goals với Windows-native controls

Một chính sách tốt phải giữ **mục tiêu bảo mật** dù cơ chế khác nhau:

| Mục tiêu | Linux workload | Windows workload |
| --- | --- | --- |
| Không chạy root/admin | `runAsUser: 10001` + runAsNonRoot | `ContainerUser` + runAsNonRoot |
| Giảm quyền process | Drop ALL, APE=false, seccomp/LSM | NTFS ACL, Windows token rights, không HostProcess cho app |
| Chặn quyền host | No privileged/hostPath/runtime socket | No HostProcess/host named pipes/administrative mounts |
| File/data bảo vệ | POSIX mode bits/ACL, ro rootfs | Windows ACLs, ro data volumes, registry/rootfs behavior |
| API token tối thiểu | automount false, RBAC | automount false, RBAC |
| Secret storage | tmpfs volume trên Linux node; etcd encryption | Windows node ACL/BitLocker + etcd encryption |
| Network | CNI/NetworkPolicy trên Linux dataplane | CNI/HNS/VFP + Windows positive/negative connectivity |
| External identity | ServiceAccount/SPIFFE/OIDC/cloud IAM | gMSA/AD khi cần, cùng Kubernetes/cloud identities |
| Image provenance | Signed digest, SBOM/CVE | Như Linux, thêm Windows OS build/version compatibility |
| Runtime logs | Linux syscalls/audit/eBPF tùy stack | ETW/Event Logs/HCS/HNS/Windows EDR |

**Bài tập review:** Cho Pod Windows có `runAsUser: 10001`, `readOnlyRootFilesystem: true`, `capabilities.drop: ["ALL"]` và `nodeSelector: kubernetes.io/os=linux`. Hãy sửa để áp Windows `runAsNonRoot`/`ContainerUser`, nodeSelector Windows + đúng build label, kiểm tra image Windows digest; tuyệt đối không biến sang HostProcess.

## 24. Khi nào và tại sao nên dùng gMSA?

Ứng dụng IIS/.NET Framework có thể cần Kerberos với SQL Server/SMB, khiến gMSA hữu ích. Nhưng không phải mọi Windows Pod đều cần gMSA:

- App chỉ gọi HTTPS/cloud services bằng workload identity không nhất thiết cần domain identity.
- gMSA làm tăng dependencies vào AD/DNS/SPN, node domain integration, CredentialSpec CRD và webhooks.
- Cần test `use` permission theo đúng Kubernetes ServiceAccount, đúng resourceName.
- Credentials/keys không được in ra stdout hoặc ghi vào Dockerfile.
- Việc dùng `gmsaCredentialSpecName` không tự cấp quyền Kubernetes API; API và AD là hai trust domains.
- Nếu gMSA auth fail, kiểm tra SPN, DNS, account rights và admission webhook qua operator, không xin domain-admin làm workaround.

### 24.1. Ma trận positive/negative gMSA (operator-only)

| Case | Input | Expected |
| --- | --- | --- |
| GMSA-P-01 | SA được `use` đúng credential spec | ALLOW bởi gMSA authorization |
| GMSA-N-01 | SA khác không có `use` | DENY đúng bởi validating webhook |
| GMSA-N-02 | Reference credspec không tồn tại | DENY/ERROR đúng reason |
| GMSA-B-01 | Webhook timeout | Theo failurePolicy; không được tính security PASS |
| GMSA-B-02 | AD node/domain chưa chuẩn bị | Pod có thể fail authentication ở runtime, không phải API RBAC proof |

Không chạy thật nếu cluster chưa triển khai gMSA hợp lệ; đây là thiết kế test để platform team thực hiện.

## 25. CI/CD: kiểm chứng cả positive lẫn negative theo OS

Một security gate có thể chia:

```text
Source code
  ↓
Build Windows/Linux image theo OS và architecture
  ↓
Scan CVE + SBOM + provenance + signature/digest verification
  ↓
Render Kubernetes template theo spec.os.name
  ↓
Schema/policy unit tests riêng cho Windows và Linux
  ↓
Server dry-run: Windows hợp lệ, Linux-only fields bị chặn,
                  HostProcess bị chặn theo PSS
  ↓
NodeSelector / Windows image-build compatibility test
  ↓
Windows lab runtime: ContainerUser, logs, network, storage
  ↓
Production promotion + Windows node/runtime monitoring
```

### 25.1. Ma trận regression tối thiểu

| ID | Fixture | Expected |
| --- | --- | --- |
| OS-P-WIN-01 | Windows Pod + ContainerUser, đúng selector/build | ALLOW ở API |
| OS-N-WIN-01 | Windows Pod + Linux `capabilities` | DENY field compatibility |
| OS-N-WIN-02 | Windows Pod + Linux `allowPrivilegeEscalation` | DENY field compatibility |
| PSS-N-WIN-01 | HostProcess ở Restricted namespace | DENY bởi PSA |
| POLICY-N-WIN-01 | ContainerAdministrator trong app namespace | DENY **nếu** policy doanh nghiệp bổ sung rule |
| SCHED-N-WIN-01 | Windows OS nhưng nodeSelector buộc Linux | Không schedulable; API có thể nhận manifest |
| BUILD-N-WIN-01 | Image host-build không tương thích | Runtime/scheduling test FAIL |
| CNI-P-WIN-01 | DNS/Service và TCP allowed egress | PASS connectivity |
| CNI-N-WIN-01 | Bị cấm egress theo policy Windows | DENY ở dataplane |
| PSS-P-LINUX-01 | Linux non-root, APE=false, drop ALL, seccomp | ALLOW |
| PSS-N-LINUX-01 | Linux privileged trong Restricted | DENY bởi PSA |

**Test oracle:** một lệnh exit nonzero không đồng nghĩa policy chính xác đã chặn. Lỗi RBAC, policy engine, YAML schema, quota, scheduling, image pull hoặc Windows build mismatch phải được phân loại riêng.

### 25.2. Không để gate xanh khi Windows tests đều SKIPPED

Nếu production có Windows workloads, pipeline không thể chỉ chạy Linux fixtures và kết luận toàn bộ DevSecOps baseline PASS. Định nghĩa rõ điều kiện:

- Unit/static Windows tests luôn chạy khi có manifest Windows.
- Server dry-run chạy trong test cluster có admission tương đương.
- Windows runtime tests chạy trên node/build phù hợp theo cadence/risk.
- Nếu không có Windows nodes: ghi SKIPPED và lý do; không tự coi runtime kiểm thử đạt.
- Policy thay đổi phải được canary với Windows nodes trước khi áp production.

## 26. Image supply chain cho Windows workloads

### 26.1. Quy trình đáng tin

1. Chọn official/trusted Windows base image phù hợp runtime API requirements.
2. Build trên Windows-compatible builder, ghi source commit, builder identity, inputs.
3. Scan Windows OS packages/binaries/CVEs theo feeds phù hợp.
4. Tạo SBOM, ký artifact và kiểm tra provenance/digest trong admission.
5. Pin base image/workload digest; không chỉ tin mutable `ltsc2022` tag.
6. Kiểm tra host Windows Server OS build support matrix theo Kubernetes/CRI version.
7. Kiểm tra Dockerfile `USER ContainerUser` và application runAsUserName/ACL.
8. Không bake secrets/AD credentials vào image layers/ENV.
9. Xác minh image pull và startup ở Windows node thật trên canary.
10. Rebuild/redeploy sau Windows image patch; patch node OS độc lập.

### 26.2. Những sai lầm phổ biến

- Image Windows hợp lệ ở Docker Hyper-V mode được coi là chắc chắn chạy process isolation ở Kubernetes.
- Signature image hợp lệ được coi là không có CVEs.
- SBOM có sẵn được coi là host kernel đã vá.
- Chỉ kiểm tra container đầu tiên, bỏ qua init/sidecar images.
- Copy Linux Dockerfile shell commands sang Server Core/Nano Server.
- Dùng `ContainerAdministrator` làm default để “dễ triển khai”.
- Không tính image size, network bandwidth, disk pressure và node upgrades trong SLO.

## 27. Windows node operations, monitoring và incident indicators

### 27.1. Baseline node

- Windows Server 2022/2025 theo cluster support matrix.
- Windows Update cho host, HCS/HNS/containerd/kubelet/CNI/CSI và patch compliance.
- Windows Firewall, hạn chế RDP/WinRM/admin access, node authentication.
- BitLocker/disk encryption, Windows ACL và backup access controls.
- NodeSelector/windows-build labels, taints và image/version gates.
- RBAC/admission cấm HostProcess ở application namespaces.
- Windows-specific DaemonSet/security agent được review supply chain.
- Node logs/ETW/EDR access và retention phù hợp, không ghi credential.
- Quota/capacity cho Windows image layers, CPU/memory, job object behavior.
- Canary node rollout/rollback và image digest pinning.

### 27.2. Indicators cần cảnh báo

- HostProcess Pod/DaemonSet mới ngoài allowlist.
- ContainerAdministrator xuất hiện trong app workloads chưa phê duyệt.
- Windows namespace `enforce=restricted` bị hạ hoặc policy bị sửa.
- Image OS build mismatches, repeated HCS/CRI sandbox errors.
- Secret projection paths có ACL/BitLocker sai.
- gMSA/AD unusual logon và Kerberos failures/abuse.
- CNI Windows egress vượt policy hoặc NetworkPolicy không enforce.
- Registry/image digest drift, patch gaps hoặc untrusted signed artifact identity.
- Windows node RDP/WinRM attempts, EDR alerts và security log disabling.
- Log exporter truy cập hàng loạt Pod/host logs hoặc xuất token/PII.

Không bật HostProcess privileged sensor không kiểm soát chỉ để “có monitoring”; sensor bản thân có thể làm node attack surface lớn hơn.

## 28. Troubleshooting theo tầng

| Triệu chứng | Khả năng nguyên nhân | Kiểm tra |
| --- | --- | --- |
| Windows Pod bị API reject | Linux-only fields, RBAC/PSA hoặc YAML syntax | Server response field/policy ID |
| HostProcess bị Forbidden | PSS Baseline/Restricted đang chặn đúng | Phân loại deny trước khi xin ngoại lệ |
| Pod Pending | Không có Windows node, selector/taints/capacity | Node OS/build labels và Pod events |
| Container create/start fail | HCS/containerd hoặc Windows host/image build mismatch | Events, node logs operator-only |
| Server Core chạy Docker nhưng không K8s | Docker Hyper-V khác Kubernetes process isolation | So host/build/isolation mode |
| Nano Server không có PowerShell | Không chứa tool đó mặc định | Dùng `cmd.exe` hoặc Server Core image phù hợp |
| `/bin/sh` không chạy | Windows image không chứa Linux shell | Windows command/entrypoint |
| Access denied ở app | ContainerUser/ACL/volume SID mismatch | `whoami`, `icacls` trên đúng path |
| `readOnlyRootFilesystem` rejected | Windows field không hỗ trợ | Dùng data volume permissions/encryption |
| ServiceIP/NodePort không đúng kỳ vọng | Windows HNS/CNI limitations | Test TCP, plugin version/docs |
| NetworkPolicy không chặn egress | Windows dataplane không enforce rule cần | Negative connectivity + CNI observability |
| Windows Secret có plaintext trên node | Windows volume implementation | ACL/BitLocker, audit/backup policies |
| gMSA Kerberos failure | AD rights/SPN/DNS/credspec webhook | Identity/platform operator evidence |
| Runtime metrics khác Linux | Job object/kubelet implementation khác | Windows-native metrics |
| Linux DaemonSet không chạy Windows | Image/platform mismatch | Windows-native image/host agent |
| App logs lộ token | Debug logging/collector | Redaction, revoke credential và cleanup copies |

## 29. Quy trình di chuyển workload từ Linux hoặc VM Windows

### 29.1. Quyết định có thực sự cần Windows container không

- Ứng dụng dựa trên .NET Framework/COM/Windows APIs đặc thù có thể cần Windows image.
- Ứng dụng .NET hiện đại cross-platform có thể chạy Linux; so sánh operational cost/security.
- Không “Windows hóa” workload Linux chỉ vì đội dùng Windows laptop.
- Với multi-tenant code không tin cậy, xem xét kernel isolation/cluster segregation trước khi lựa chọn Windows process containers.

### 29.2. Checklist migration

1. Inventory app dependencies, OS APIs, registry/services, identity, file paths, network/storage.
2. Chọn Windows Server Core/Nano Server base và host build phù hợp.
3. Build Windows image với non-admin runtime identity; test ACL.
4. Scan, SBOM/provenance/signature và pin digest.
5. Render Pod `spec.os.name=windows`, nodeSelector Windows/build, `runAsNonRoot`, ContainerUser.
6. Không đưa Linux-only securityContext vào Windows Pod.
7. Kiểm tra HostProcess needs; tránh ngoại lệ nếu có giải pháp không quyền host.
8. Kiểm tra Secret projection/BitLocker/ACL/gMSA nếu có.
9. Canaries cho CNI/DNS/NetworkPolicy/CSI/PVC/backup.
10. Kiểm tra logs/metrics/EDR, graceful termination và SLO.
11. Rollout theo node pool/build, có capacity và rollback.
12. Định nghĩa response khi cần rebuild image/patch host hoặc nghi host compromise.

## 30. Incident response: Windows Pod hoặc node bị xâm nhập

1. **Khoanh vùng** Pod/namespace/node build/OS, image digest, ServiceAccount, gMSA và HostProcess status.
2. **Thu chứng cứ** API/audit metadata, PodSpec cuối, Windows Event Logs/ETW, HCS/containerd events, network flows, image hashes.
3. **Phân loại ranh giới:** app process trong ContainerUser, ContainerAdministrator abuse, HostProcess compromise, HCS/kernel exploit hoặc data exfiltration.
4. **Giới hạn phát tán** bằng network egress controls/cordon/isolation node theo runbook, giữ bằng chứng trước khi xóa.
5. **Xem Secret projection/storage**: Windows node ACL/BitLocker, disk snapshots, backups/central logs và credential access.
6. **Thu hồi credentials** ở Kubernetes issuer, AD/Kerberos/gMSA/cloud provider/DB; xóa Pod không đủ.
7. **Đánh giá node blast radius** nếu HostProcess/host admin/runtime bị ảnh hưởng; có thể cần reprovision node.
8. **Vá/rebuild** Windows host/HCS/kubelet/CRI và Windows base image, ký/pin digest mới.
9. **Kiểm chứng lại** PSS/HostProcess deny, Windows Pod ContainerUser, node build match, CNI/Secret controls và runtime telemetry.
10. **Hậu kiểm** timeline, root cause, trách nhiệm, regression tests và update runbooks.

Không tắt Windows EDR/Event Logs hoặc xóa host directory tùy tiện khi đang thực hiện forensic preservation.

## 31. Checklist production cho Windows containers

### OS, image, deployment

- [ ] Có lý do cụ thể ứng dụng cần Windows; xác định Windows API/.NET Framework dependencies.
- [ ] Phân biệt Windows Docker Hyper-V isolation với Kubernetes Windows process-isolation support.
- [ ] Chọn Windows Server host/image family/build tương thích theo support matrix.
- [ ] Pin image digest, ký image, SBOM/CVE scan và provenance được đánh giá.
- [ ] `spec.os.name: windows` và nodeSelector `kubernetes.io/os=windows`.
- [ ] Windows build label được ràng buộc khi cluster có nhiều Windows versions.
- [ ] Không ghép Linux/Windows containers vào cùng Pod.
- [ ] CI có positive/negative fixtures cho cả Windows và Linux.

### Runtime identity và host protection

- [ ] App chạy ContainerUser và `runAsNonRoot: true`; không phụ thuộc default Server Core user.
- [ ] Không đặt Linux-only capabilities/APE/seccomp/fsGroup/rootfs RO trong Windows Pod.
- [ ] NTFS ACLs hạn chế đúng data directory; không cấp Everyone Full Control.
- [ ] HostProcess bị deny ở app namespace; operator exceptions có owner, phạm vi và approval.
- [ ] Không mount host named pipes/admin shares/runtime controls vào app.
- [ ] Host Windows được vá và có security telemetry, hạn chế RDP/WinRM/admin access.

### Network, Secret, AD, storage

- [ ] Windows Secret projection được bảo vệ bằng file ACL/BitLocker và etcd encryption phù hợp.
- [ ] ServiceAccount token automount tắt nếu không cần.
- [ ] gMSA credspec permissions/webhooks chỉ mở cho đúng ServiceAccounts.
- [ ] Windows CNI/HNS NetworkPolicy được thử bằng traffic allowed/denied.
- [ ] Volumes/CSI/PVC/NTFS/SMB permissions, durability và backup/restore được test.
- [ ] Logs/ETW/Event Logs không chứa credential; retention và log export có access controls.
- [ ] Không coi Pod Ready là bằng chứng toàn bộ policy đã enforce.

### Release/incident readiness

- [ ] Positive win-good dry-run PASS; negative Linux-field và HostProcess test deny đúng lý do.
- [ ] Khi có Windows node, đã kiểm chứng live Pod `whoami`, node build và image runtime.
- [ ] Kết quả PASS/FAIL/INCONCLUSIVE/SKIPPED có bằng chứng theo cluster/version.
- [ ] Có patch cadence Windows host+image và rollback/canary.
- [ ] Có runbook rotate/revoke gMSA, API/cloud credentials, xử lý node compromise và Secret copies.

## 32. Câu hỏi tự kiểm tra

1. Windows process-isolated container có kernel riêng hay dùng host kernel?
2. Kubernetes Windows Pod có hỗ trợ Hyper-V isolation như Docker Windows không?
3. Vì sao Docker Desktop chạy Linux image trên Windows không nghĩa Linux process chạy trực tiếp trên Windows kernel?
4. `spec.os.name: windows` có điều khiển Kubernetes scheduling không?
5. Vì sao cần nodeSelector Windows và Windows build label?
6. Có thể trộn Linux sidecar và Windows app trong cùng Pod không?
7. ContainerUser và ContainerAdministrator khác nhau thế nào?
8. Linux `capabilities.drop: ["ALL"]` có hợp lệ trong Windows Pod với os.name Windows không?
9. Windows có Linux `no_new_privs`/seccomp/SELinux giống Linux container không?
10. Có thể đặt `readOnlyRootFilesystem: true` cho Windows Pod không?
11. `runAsNonRoot: true` trên Windows có hỗ trợ và ý nghĩa gì?
12. HostProcess dùng để làm gì, và PSS Baseline/Restricted xử lý thế nào?
13. Vì sao Windows Secret volume cần ACL/BitLocker bên cạnh etcd encryption?
14. Kubernetes ServiceAccount và gMSA phục vụ loại identity khác nhau thế nào?
15. Một NetworkPolicy có trong API có bảo đảm Windows CNI đã chặn egress không?
16. Vì sao Windows `ping` thất bại chưa chắc TCP/HTTPS thất bại?
17. Host và image được vá có phải hai vòng đời độc lập không?
18. Vì sao `servercore:ltsc2022` không nên chạy mù quáng trên Windows 2025-only pool?
19. Khi Windows Pod Pending, nên xem những lớp nào?
20. Xóa Pod có tự revoke AD/gMSA/DB credential đã lộ không?

**Gợi ý đáp án:** (1) host kernel; (2) không theo Kubernetes hiện hành; (3) Linux VM/WSL2; (4) không; (5) đúng OS/build compatibility; (6) không; (7) user hạn chế vs quyền admin trong container; (8) không; (9) không; (10) không; (11) có, giúp chặn ContainerAdministrator; (12) node/system agent đặc biệt, bị cấm bởi Baseline/Restricted; (13) data có thể plaintext trên Windows node disk; (14) Kubernetes API identity vs AD/domain identity; (15) không, phải test dataplane; (16) ICMP/NAT có thể khác; (17) có; (18) process-isolation version requirements; (19) selector, taint, build, capacity, image/HCS/CRI; (20) không, phải revoke tại issuer/provider.

## 33. Tài liệu tham khảo chính thức

Đối chiếu với **Kubernetes version, Windows host build, CRI/CNI implementation và image tag/digest** thực tế trước khi phát hành:

- [Kubernetes — Windows containers in Kubernetes](https://kubernetes.io/docs/concepts/windows/intro/) — process isolation support, API field compatibility và OS limitations.
- [Kubernetes — Guide for Windows containers](https://kubernetes.io/docs/concepts/windows/user-guide/) — spec.os.name, nodeSelector, Windows build labels.
- [Kubernetes — Security for Windows nodes](https://kubernetes.io/docs/concepts/security/windows-security/) — Secret volume data, BitLocker/ACLs, ContainerUser và HostProcess.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Linux-only rules theo OS, Restricted/Baseline, HostProcess.
- [Kubernetes — Create a Windows HostProcess Pod](https://kubernetes.io/docs/tasks/configure-pod-container/create-hostprocess-pod/) — Windows host-privileged agent requirements.
- [Kubernetes — Configure GMSA for Windows Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-gmsa/) — credspec, webhooks, RBAC use và AD.
- [Kubernetes — Windows Storage](https://kubernetes.io/docs/concepts/storage/windows-storage/) — NTFS, mounts và rootfs limitations.
- [Kubernetes — Networking on Windows](https://kubernetes.io/docs/concepts/services-networking/windows-networking/) — HNS/CNI/Service/NetworkPolicy differences.
- [Kubernetes — Resource Management for Windows nodes](https://kubernetes.io/docs/concepts/configuration/windows-resource-management/) — job objects và Kubernetes resources.
- [Microsoft — Windows container isolation modes](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/hyperv-container) — Docker process vs Hyper-V.
- [Microsoft — Windows container version compatibility](https://learn.microsoft.com/en-us/virtualization/windowscontainers/deploy-containers/version-compatibility) — host/image OS matrix.
- [Microsoft — Secure Windows containers](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/container-security) — ContainerUser/Administrator best practices.
- [Microsoft — Windows container host requirements](https://learn.microsoft.com/en-us/virtualization/windowscontainers/deploy-containers/system-requirements) — Windows Server/desktop host and Hyper-V prerequisites.

Ví dụ Windows Server 2022 với build label `10.0.20348` là **lab minh họa**, không phải giá trị chung cho mọi cluster. Các lab được cung cấp dưới dạng hướng dẫn; không có thao tác nào tự chạy trên node/daemon của người học.

## 34. Ghi nhớ

**Windows container không phải Linux container chỉ thay image.** Windows process isolation chia sẻ Windows host kernel, dùng Windows users/SIDs, access tokens/ACLs, HCS/HNS và job objects. Docker Windows có Hyper-V isolation, nhưng **Kubernetes Windows Pods hiện không hỗ trợ Hyper-V isolation**. Khai `spec.os.name: windows` **và** chọn đúng Windows node/build; thay Linux UID/GID/capabilities/seccomp/rootfs RO bằng ContainerUser, ACL/BitLocker, admission deny HostProcess, kiểm soát gMSA/Secrets và Windows-native monitoring. Bảo vệ toàn bộ chuỗi host+image+runtime+identity+network/storage, và dùng positive/negative tests thay vì kết luận một Pod an toàn chỉ vì API đã nhận manifest.
