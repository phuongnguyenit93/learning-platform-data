# Phân định nền tảng điều phối với công cụ quản lý cấu hình máy chủ

Một nền tảng Kubernetes có thể duy trì số lượng Pod, tự khởi động lại container, đặt workload lên node và cập nhật Service khi endpoint thay đổi. Tuy nhiên, Kubernetes không tự chịu trách nhiệm cho toàn bộ cấu hình hệ điều hành của node, cài đặt package, quản lý tài khoản SSH, hardening kernel hoặc cấu hình agent ở cấp máy chủ. Ngược lại, một công cụ quản lý cấu hình máy chủ có thể cài package, quản lý file và service trên VM, nhưng không thay thế cơ chế điều phối Pod, scheduling, service discovery hay autoscaling của Kubernetes.

Hai nhóm công cụ giải quyết hai phạm vi trạng thái khác nhau. **Nền tảng điều phối container** quản lý trạng thái mong muốn của workload và resource trong cluster. **Công cụ quản lý cấu hình máy chủ** quản lý trạng thái mong muốn của hệ điều hành và dịch vụ trên host. Chúng cần phối hợp trong một workflow có thứ tự, quyền sở hữu rõ ràng và cơ chế kiểm tra drift để tránh hai hệ thống cùng sửa một tài nguyên.

Trong module **DevOps Orchestration Fundamentals**, người học tìm hiểu cách Kubernetes điều phối container qua trạng thái mong muốn, scheduling, discovery, lưu trữ và vòng đời workload. Bài học này tập trung vào việc phân định nền tảng điều phối với công cụ quản lý cấu hình máy chủ, đồng thời chỉ ra cách tích hợp provisioning, bootstrap node, cấu hình cluster, GitOps và phát hành ứng dụng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt trách nhiệm của Kubernetes orchestration, server configuration management và infrastructure provisioning.
- Xác định lớp nào sở hữu cấu hình cloud resource, OS, node, cluster và workload.
- Giải thích cách Ansible, Puppet, Chef hoặc Salt phối hợp với Kubernetes.
- Thiết kế workflow từ tạo hạ tầng, bootstrap node đến triển khai workload.
- Tránh để nhiều công cụ cùng quản lý một file, package, service hoặc Kubernetes resource.
- Chọn giữa cấu hình node tại chỗ, image bất biến và thay thế node.
- Quản lý cấu hình ứng dụng bằng ConfigMap, Secret, external secret manager và GitOps.
- Phát hiện config drift, kiểm chứng trạng thái và xử lý thay đổi an toàn.

## 1. Hai miền trạng thái mong muốn

Kubernetes và công cụ quản lý cấu hình đều có thể hoạt động theo mô hình khai báo: người vận hành mô tả trạng thái mong muốn, hệ thống kiểm tra trạng thái hiện tại và đưa nó về gần trạng thái đã khai báo. Điểm khác biệt nằm ở đối tượng được quản lý.

### Kubernetes orchestration

Kubernetes quản lý các resource được khai báo qua API:

- Deployment, ReplicaSet, StatefulSet, DaemonSet, Job và CronJob.
- Pod, container lifecycle, scheduling và restart.
- Service, EndpointSlice, Ingress/Gateway API và service discovery.
- ConfigMap, Secret, ServiceAccount và RBAC.
- PVC, PV, StorageClass và các resource liên quan đến storage.
- HPA, disruption policy, NetworkPolicy và custom resources.

Controller liên tục so sánh desired state với actual state. Ví dụ, Deployment yêu cầu năm replica; nếu chỉ còn bốn Pod phù hợp, ReplicaSet controller tạo Pod bổ sung. Scheduler chọn node; kubelet và container runtime chạy container; readiness và EndpointSlice quyết định Pod có tham gia phục vụ hay không.

Kubernetes chủ yếu điều phối workload và resource trong cluster. Nó không phải công cụ tổng quát để quản lý package của OS, tài khoản host, file cấu hình SSH hoặc toàn bộ baseline bảo mật của VM.

### Server configuration management

Công cụ quản lý cấu hình máy chủ duy trì cấu hình trên host hoặc nhóm host:

- Package và phiên bản package.
- User, group, SSH key và sudo policy.
- File cấu hình, permission, owner và template.
- Systemd service, daemon và lịch tác vụ.
- Kernel module, sysctl và OS baseline.
- Firewall, audit agent, monitoring agent và log shipper.
- Runtime hoặc thành phần nền tảng cần cài trên node, theo mô hình triển khai.

Các công cụ phổ biến:

- **Ansible:** thường dùng mô hình agentless qua SSH/WinRM, chạy playbook theo yêu cầu hoặc lịch; có thể tích hợp với CI/CD.
- **Puppet:** thường dùng agent và catalog để hội tụ cấu hình node theo policy.
- **Chef:** dùng cookbook/recipe và client để áp dụng cấu hình trên node.
- **Salt:** hỗ trợ remote execution và state management, thường có minion hoặc chế độ agentless tùy cách triển khai.

Chi tiết kiến trúc và cơ chế hội tụ khác nhau giữa sản phẩm, phiên bản và cách vận hành. Điểm chung là chúng quản lý trạng thái host, không thay thế Deployment controller hoặc scheduler của Kubernetes.

### Infrastructure provisioning

Provisioning tạo và thay đổi hạ tầng mà host hoặc cluster sử dụng:

- VM, instance, bare-metal host và node pool.
- VPC/VNet, subnet, route, firewall và load balancer.
- Disk, storage account, database và KMS.
- Managed Kubernetes cluster hoặc control plane.
- IAM role, service identity, registry và DNS.

Terraform, OpenTofu, Pulumi, cloud-native templates và Cluster API có thể tham gia lớp này tùy kiến trúc. Provisioning trả lời câu hỏi tài nguyên hạ tầng nào tồn tại; configuration management cấu hình OS và dịch vụ trên host; Kubernetes orchestration vận hành workload bên trong cluster.

Ranh giới trên mô tả trách nhiệm vận hành, không phải giới hạn cứng của sản phẩm. Terraform có provider quản lý Kubernetes resource; Ansible có module gọi Kubernetes API; một số platform controller có thể quản lý cả node và cluster. Những khả năng này có thể hữu ích trong bootstrap hoặc workflow tích hợp, nhưng cần chỉ định một nguồn ghi có thẩm quyền cho từng resource/field và tránh nhiều vòng reconcile cạnh tranh.

## 2. So sánh phạm vi và quyền sở hữu

| Phạm vi | Công cụ thường phù hợp | Trạng thái được quản lý |
|---|---|---|
| Cloud account, network, VM, disk, load balancer | Terraform/OpenTofu, cloud API, Cluster API | Hạ tầng được cấp phát và quan hệ phụ thuộc |
| OS, package, user, file, systemd, host firewall | Ansible/Puppet/Chef/Salt | Cấu hình máy chủ |
| Container runtime và kubelet trên node tự quản lý | Image build, cloud-init, Ansible hoặc node lifecycle tooling | Thành phần host phục vụ Kubernetes |
| Control plane và cluster lifecycle | Managed service, kubeadm, Cluster API hoặc platform tooling | Phiên bản cluster, control plane, node membership |
| CNI, CSI, ingress, policy engine và platform add-on | GitOps/Helm/Operator hoặc cluster lifecycle tooling | Thành phần chạy trong cluster |
| Deployment, Service, HPA, Job và application resource | Kubernetes API, Helm, Kustomize, GitOps controller | Workload và cấu hình ứng dụng ở cấp cluster |
| Secret và identity | Secret manager, KMS, Kubernetes Secret/External Secrets | Credential, key, quyền và vòng đời bí mật |

Không có một công cụ duy nhất phải sở hữu mọi lớp. Điều quan trọng là mỗi tài nguyên có một nguồn khai báo có thẩm quyền và một quy trình thay đổi được xác định.

## 3. Ranh giới giữa node configuration và workload orchestration

Một worker node cần OS, kernel, network, container runtime, kubelet và cấu hình xác thực để tham gia cluster. Đây là phần nền tảng của node. Sau khi node Ready, Kubernetes có thể schedule Pod lên node đó và quản lý vòng đời Pod.

Ví dụ phân chia:

| Hạng mục | Chủ sở hữu thường gặp | Ghi chú |
|---|---|---|
| VM/instance và subnet | Provisioning/IaC | Tạo, resize, thay thế hoặc xóa máy |
| OS image và patch baseline | Image pipeline/config management | Cần tương thích Kubernetes và runtime |
| Kernel module/sysctl | Image pipeline/config management | Áp dụng trước khi node nhận workload |
| containerd/CRI runtime | Node lifecycle/config management | Version và config phải tương thích cluster |
| kubelet và bootstrap credential | Cluster lifecycle tooling | Quản lý join, certificate rotation và node registration |
| CNI/CSI agent | Cluster add-on hoặc operator | Có thể chạy dưới dạng DaemonSet nhưng cần bootstrap dependency |
| Pod và container ứng dụng | Kubernetes controllers | Scheduling, restart, readiness và rollout |
| Service và EndpointSlice | Kubernetes controllers | Discovery và routing trong cluster |

Ranh giới thực tế phụ thuộc mô hình. Managed Kubernetes thường quản lý control plane và một phần node lifecycle; người dùng chỉ cấu hình node pool, extension hoặc workload. Cluster tự quản lý có thể dùng kubeadm, Cluster API hoặc công cụ nội bộ để bootstrap và nâng cấp node.

Không nên để Ansible và một node image controller cùng thay đổi phiên bản containerd hoặc kubelet mà không có quy ước. Nếu hai công cụ áp dụng cấu hình khác nhau, node có thể drift hoặc bị thay đổi qua lại.

## 4. Tích hợp theo workflow từ hạ tầng đến workload

Một workflow phổ biến có thể chia thành các giai đoạn:

1. **Provision:** tạo network, IAM, VM/node pool, disk và cluster.
2. **Prepare host:** áp dụng OS baseline, package, kernel setting, runtime và monitoring/security agent cho node tự quản lý.
3. **Bootstrap cluster:** khởi tạo hoặc join node, cấu hình control plane và kiểm tra node Ready.
4. **Install platform services:** cài CNI, CSI, DNS, ingress/gateway, metrics và admission policy.
5. **Configure cluster policy:** tạo namespace, RBAC, quota, NetworkPolicy và policy-as-code.
6. **Build artifact:** kiểm thử ứng dụng, tạo container image bất biến, scan, SBOM và ký artifact.
7. **Deploy workload:** GitOps/Helm/Kustomize hoặc pipeline cập nhật Kubernetes resource.
8. **Verify:** kiểm tra rollout, readiness, SLO, security policy và dependency.
9. **Operate:** giám sát drift, vá node, nâng cấp cluster, rotate credential và xử lý incident.

~~~mermaid
flowchart TD
    A[Source / Infrastructure definition] --> B[Provision network, IAM, VM, storage, cluster]
    B --> C[Configure OS and host baseline]
    C --> D[Bootstrap / join Kubernetes nodes]
    D --> E[Install CNI, CSI, DNS and platform add-ons]
    E --> F[Apply cluster policies and tenant guardrails]
    G[Application source] --> H[CI: test, build, scan, sign image]
    H --> I[Publish immutable artifact]
    I --> J[GitOps / deployment pipeline updates desired workload]
    F --> J
    J --> K[Kubernetes controllers reconcile workload]
    K --> L[Readiness, SLO and security verification]
    L --> M[Operate, observe and manage drift]
    M --> C
    M --> J
~~~

Các giai đoạn có thể được tự động hóa bởi một pipeline hoặc nhiều pipeline phối hợp. Không nhất thiết mọi lần release ứng dụng phải chạy lại provisioning hoặc cấu hình OS. Node lifecycle thường có chu kỳ thay đổi chậm hơn application delivery.

## 5. Dùng công cụ quản lý cấu hình cho node

Với cluster tự quản lý trên VM hoặc bare metal, công cụ quản lý cấu hình có thể chuẩn bị node trước khi kubelet tham gia cluster. Ví dụ Ansible playbook minh họa việc áp dụng một số prerequisite Linux:

~~~yaml
---
- name: Prepare Kubernetes worker hosts
  hosts: k8s_workers
  become: true
  tasks:
    - name: Install required host packages
      ansible.builtin.package:
        name:
          - containerd
          - iproute2
          - iptables
        state: present

    - name: Load overlay kernel module
      community.general.modprobe:
        name: overlay
        state: present

    - name: Load bridge netfilter module
      community.general.modprobe:
        name: br_netfilter
        state: present

    - name: Configure bridge netfilter
      ansible.posix.sysctl:
        name: net.bridge.bridge-nf-call-iptables
        value: "1"
        state: present
        sysctl_set: true
        reload: true

    - name: Ensure container runtime is enabled
      ansible.builtin.service:
        name: containerd
        enabled: true
        state: started
~~~

Đây là ví dụ minh họa, không phải playbook hoàn chỉnh cho mọi bản phân phối. Tên package, module Ansible, đường dẫn cấu hình, cgroup driver, runtime version và các sysctl cần thiết phụ thuộc OS, Kubernetes version và CNI. Phải kiểm tra tài liệu của bản Kubernetes/CNI đang triển khai và test trên node thử nghiệm trước khi áp dụng production.

Playbook này dùng các collection community.general và ansible.posix ngoài ansible-core; cần cài đúng collection version trong execution environment và pin dependency để các lần chạy có thể tái lập.

Một playbook node nên có:

- Kiểm tra OS/version và điều kiện trước khi thay đổi.
- Package pinning hoặc nguồn repository được xác minh.
- Template cấu hình có version control.
- Handler restart service chỉ khi nội dung thay đổi.
- Idempotency để chạy lại không tạo thay đổi ngoài dự kiến.
- Preflight và post-check cho runtime, kubelet, disk, network và certificate.
- Rollback hoặc node replacement plan nếu cấu hình mới làm node không thể tham gia cluster.

Không nên dùng playbook chung để sửa trực tiếp cấu hình bên trong mọi Pod đang chạy. Pod có vòng đời ngắn và được tái tạo từ image cùng manifest; thay đổi thủ công trong container sẽ mất khi Pod được tạo lại và làm lệch nguồn khai báo.

## 6. Bootstrap và lifecycle của node

Một node Kubernetes cần được tạo, cấu hình, đăng ký, nâng cấp và loại bỏ theo quy trình có kiểm soát.

### Bootstrap

Quy trình tự quản lý có thể gồm:

1. Provision VM/bare metal từ image đã chuẩn hóa.
2. Cấu hình hostname, network, DNS, time sync, kernel và OS security baseline.
3. Cài container runtime và cấu hình CRI/cgroup phù hợp.
4. Cài kubelet và công cụ bootstrap theo version cluster.
5. Join node bằng token/certificate bootstrap có thời hạn và quyền tối thiểu.
6. Xác minh Node Ready, CNI hoạt động, image pull và Pod test có thể chạy.
7. Gắn label/taint phù hợp và đưa node vào workload pool.

Với managed node group, nhà cung cấp có thể thực hiện phần lớn bước này thông qua node image, launch template hoặc extension. Người vận hành vẫn cần hiểu cấu hình được áp dụng ở đâu và cách kiểm tra node sau khi scale.

### Nâng cấp node

Nâng cấp OS, runtime hoặc kubelet cần phối hợp với Kubernetes orchestration:

1. Chọn node và kiểm tra workload/PDB.
2. Cordon node để ngăn scheduling Pod mới.
3. Drain workload theo chính sách disruption và thời gian termination.
4. Thay image hoặc áp dụng patch theo node lifecycle.
5. Khởi động lại node, xác minh kubelet/runtime và node Ready.
6. Kiểm tra CNI/CSI, DaemonSet, storage mount và workload placement.
7. Uncordon khi node đạt điều kiện nhận workload.

Lệnh quản trị cơ bản:

~~~bash
kubectl cordon worker-01
kubectl drain worker-01 --ignore-daemonsets --delete-emptydir-data
kubectl get node worker-01
kubectl uncordon worker-01
~~~

Các lệnh trên chỉ minh họa. Drain có thể bị chặn bởi PodDisruptionBudget, local data hoặc workload không thể evict; không thêm tùy chọn force/disable eviction nếu chưa hiểu ảnh hưởng. Việc nâng cấp node cần tuân thủ runbook của cloud provider hoặc Cluster API nếu nền tảng quản lý node.

### Thay node bất biến

Một mô hình thường dùng là tạo node mới từ image đã kiểm thử, đưa node mới vào cluster, chuyển workload, rồi loại bỏ node cũ. Cách này giảm config drift so với sửa host lâu năm tại chỗ, nhưng cần capacity tạm thời, kế hoạch drain và kiểm tra local storage.

Configuration management vẫn hữu ích để xây dựng image, chuẩn hóa bootstrap hoặc quản lý ngoại lệ. Tuy nhiên, không nên coi việc chạy lại playbook trên node production là thay thế cho chiến lược patch/replace có kiểm soát.

## 7. Quản lý cấu hình ứng dụng bên trong Kubernetes

Sau khi workload được triển khai, cấu hình ứng dụng nên được biểu diễn bằng resource Kubernetes hoặc secret manager phù hợp:

- ConfigMap cho cấu hình không nhạy cảm.
- Secret hoặc external secret integration cho dữ liệu nhạy cảm.
- Environment variables hoặc mounted files để cung cấp cấu hình cho container.
- Helm values/Kustomize overlays để phân biệt môi trường.
- GitOps repository làm nguồn khai báo mong muốn.

Không nên dùng Ansible để SSH vào node rồi sửa file trong filesystem của container hoặc Pod. Khi container cần cấu hình mới, cập nhật ConfigMap/Secret và cơ chế rollout/reload tương ứng. Lưu ý việc cập nhật ConfigMap/Secret không phải ứng dụng nào cũng tự nạp lại; có thể cần restart Pod hoặc hỗ trợ reload của ứng dụng.

### Ví dụ ConfigMap và Deployment

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config
  namespace: shop
data:
  LOG_LEVEL: info
  FEATURE_SEARCH: "true"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
          envFrom:
            - configMapRef:
                name: catalog-config
~~~

GitOps controller có thể theo dõi manifest/Helm/Kustomize trong repository và reconcile cluster về trạng thái đã khai báo. CI thường build/test/publish image; sau đó cập nhật image digest hoặc version trong repository triển khai. GitOps controller thực hiện apply và báo trạng thái rollout.

Không nên để cả Ansible và GitOps cùng thay đổi Deployment catalog. Nếu Ansible apply một manifest cũ trong khi GitOps đang reconcile manifest mới, hai hệ thống có thể liên tục ghi đè hoặc tạo drift.

## 8. Chọn một nguồn khai báo có thẩm quyền

Một tài nguyên chỉ nên có một chủ sở hữu ghi chính. Nhiều hệ thống có thể đọc hoặc kiểm tra cùng tài nguyên, nhưng không nên cùng điều khiển field hoặc file mà không có phân công rõ.

Ví dụ:

| Tài nguyên | Nguồn có thẩm quyền | Hệ thống có thể kiểm tra |
|---|---|---|
| VPC, subnet, VM, disk | Terraform/OpenTofu hoặc cloud IaC | Policy scanner, cloud inventory |
| OS package và sysctl | Image pipeline hoặc Ansible/Puppet/Chef | Compliance scanner |
| containerd config trên node | Node image/config management | Node health check |
| Kubernetes Deployment | GitOps hoặc một deployment controller | CI policy/test, Kubernetes status |
| HPA và Service | GitOps/platform repository | Metrics/observability |
| Secret value | Secret manager hoặc quy trình secret delivery | Audit/rotation monitor |
| Cluster add-on | Cluster lifecycle/GitOps theo ownership đã định | Compatibility test |

Nếu nhiều controller cùng quản lý một resource, hãy xác định field ownership và cơ chế phối hợp. Server-side apply có field manager để theo dõi ownership của field, nhưng nó không tự giải quyết xung đột kiến trúc giữa hai hệ thống liên tục ghi cùng một cấu hình.

### Tránh hai hệ thống cùng quản lý một file

Ví dụ rủi ro:

- Ansible quản lý file cấu hình containerd, trong khi cloud-init cũng ghi file đó khi reboot.
- Một script sửa sysctl trực tiếp, trong khi Puppet liên tục áp lại giá trị khác.
- GitOps quản lý Deployment, nhưng pipeline khác chạy kubectl set image ngoài repository.
- Helm release và một controller khác cùng quản lý cùng resource mà không có ownership rõ.

Kết quả có thể là cấu hình thay đổi qua lại, diff không ổn định hoặc drift xuất hiện sau reboot. Hãy chọn một nguồn ghi, các hệ thống khác chỉ validate hoặc báo drift.

## 9. GitOps và configuration management bổ sung cho nhau

GitOps thường quản lý resource Kubernetes qua API bằng cách so sánh trạng thái cluster với cấu hình trong Git. Configuration management quản lý host và có thể quản lý một số bước bootstrap. Hai mô hình có thể phối hợp:

- Ansible chuẩn bị node và bootstrap một cluster tự quản lý.
- GitOps cài platform add-on và policy sau khi API server sẵn sàng.
- CI build image, scan, ký và cập nhật repository triển khai.
- GitOps controller reconcile workload trong cluster.
- Observability theo dõi cả node configuration drift và Kubernetes resource drift.

GitOps không thay thế mọi configuration management. Một repository Git chứa manifest không tự cài package vào OS hoặc sửa kernel setting trên node, trừ khi có agent/controller riêng làm việc đó.

Configuration management cũng không nên trở thành một cơ chế apply manifest liên tục song song với GitOps. Nếu dùng Ansible để bootstrap cluster resource trước khi GitOps sẵn sàng, cần chuyển quyền sở hữu rõ ràng sang GitOps sau giai đoạn bootstrap và ngừng job cũ ghi cùng resource.

Một số công cụ configuration management có module Kubernetes để tạo namespace, cài chart hoặc apply resource. Có thể dùng chúng cho bootstrap có giới hạn hoặc tác vụ một lần; sau khi bàn giao cho GitOps, hãy dừng workflow ghi cũ và xác minh resource đã được GitOps quản lý. Việc một công cụ có thể gọi Kubernetes API không làm nó tự trở thành bộ điều phối vòng đời Pod.

## 10. Quản lý drift ở host và cluster

Config drift là khác biệt giữa cấu hình mong muốn và trạng thái thực tế. Drift có thể xuất hiện do thay đổi thủ công, automation lỗi, package update ngoài lịch, controller khác ghi đè hoặc node được thay thế từ image khác.

### Drift ở máy chủ

Ví dụ:

- Package containerd bị nâng cấp ngoài quy trình.
- Sysctl thay đổi sau khi reboot.
- SSH key hoặc user cũ chưa được thu hồi.
- File runtime config khác với template trong repository.
- Monitoring agent hoặc security agent bị dừng.

Configuration management có thể phát hiện và hội tụ lại trạng thái; compliance scanner có thể báo drift mà không tự sửa. Với thay đổi nhạy cảm, ưu tiên cảnh báo và phê duyệt trước khi tự động remediate.

### Drift ở Kubernetes

Ví dụ:

- Replica count bị sửa thủ công ngoài Git.
- Image tag hoặc environment variable khác manifest.
- NetworkPolicy hoặc RBAC bị xóa.
- Một namespace có label Pod Security bị thay đổi.
- Resource được tạo trực tiếp bằng kubectl mà không có trong repository.

GitOps controller có thể phát hiện và reconcile drift theo policy. Cần phân biệt thay đổi có chủ ý với thay đổi khẩn cấp; quy trình break-glass phải ghi lại lý do và đưa thay đổi hợp lệ trở lại source of truth.

### Drift không phải lúc nào cũng cần tự sửa

Một số trạng thái do controller sinh ra như status, Pod IP, EndpointSlice hoặc replica count thực tế không nên bị automation bên ngoài ép về một giá trị tĩnh. Chỉ so sánh những field thuộc quyền sở hữu của hệ thống khai báo. Với node autoscaler, replica controller và HPA, tránh đặt cấu hình replica cố định ở một hệ thống khác nếu HPA là chủ sở hữu scale subresource.

## 11. Tích hợp pipeline CI/CD với provisioning và orchestration

Một pipeline nên tách thay đổi hạ tầng/nền tảng khỏi release ứng dụng, dù chúng có thể dùng chung hệ thống CI:

### Pipeline hạ tầng và node

1. Validate IaC plan và policy.
2. Provision network, identity, node pool hoặc cluster.
3. Build hoặc chọn OS image đã phê duyệt.
4. Chạy configuration management/bootstrap.
5. Kiểm tra node Ready, runtime, CNI/CSI và security baseline.
6. Bàn giao cluster endpoint và quyền GitOps/platform.

### Pipeline ứng dụng

1. Lint, unit test và integration test.
2. Build image từ commit cụ thể.
3. Scan dependency/image, tạo SBOM và ký artifact.
4. Push image và ghi lại digest.
5. Cập nhật version/digest trong GitOps repository.
6. Chờ GitOps reconcile và Kubernetes rollout.
7. Kiểm tra readiness, smoke test, SLO và release gate.
8. Promote hoặc rollback theo quy trình release.

Ví dụ flow phát hành:

~~~text
Developer commit
    |
    v
CI: tests -> build -> scan -> sign
    |
    v
Registry: immutable image digest
    |
    v
Deployment config repository: update digest
    |
    v
GitOps controller: reconcile Kubernetes API
    |
    v
Deployment / ReplicaSet / Pod rollout
    |
    v
Readiness + smoke test + SLO checks
    |
    +---- pass ----> promote
    |
    +---- fail ----> revert desired version / rollback
~~~

Pipeline ứng dụng không cần SSH vào từng node để thay image. Kubernetes controllers chịu trách nhiệm rollout Pod; node configuration chỉ thay đổi khi có lý do nền tảng như patch OS, runtime hoặc kubelet.

## 12. Ví dụ phân chia ownership cho một nền tảng

Giả sử tổ chức có một shared cluster cho nhiều nhóm sản phẩm:

| Nhóm | Trách nhiệm | Công cụ có thể dùng |
|---|---|---|
| Cloud/platform infrastructure | Account, network, VM/node pool, disk, IAM | Terraform/OpenTofu, cloud APIs |
| Host/platform operations | OS baseline, patch, runtime prerequisites, monitoring/security agents | Packer, Ansible/Puppet/Chef/Salt |
| Cluster platform | Kubernetes version, CNI/CSI, ingress, policy, cluster add-on | Managed service, Cluster API, GitOps |
| Application teams | Deployment, Service, HPA, ConfigMap, application release | CI, Helm/Kustomize, GitOps |
| Security | Image policy, admission, RBAC review, audit, secret policy | Policy-as-code, scanner, secret manager |
| SRE/operations | SLO, observability, incident response, capacity | Metrics/logs/traces, alerting, runbook |

Ranh giới cần được ghi vào runbook và quyền truy cập. Nhóm ứng dụng không cần SSH vào node để triển khai release; nhóm host không nên tự thay Deployment trong namespace nếu GitOps đang quản lý nó.

## 13. Những tình huống cần phối hợp chặt

### Nâng cấp container runtime

Configuration management hoặc node image pipeline chuẩn bị runtime version mới. Cluster lifecycle tooling kiểm tra tương thích với Kubernetes. Node được cordon/drain, nâng cấp, xác minh CRI và kubelet, rồi mới nhận workload. Không cập nhật runtime đồng loạt trên mọi node nếu chưa có canary node pool.

### Thay đổi sysctl hoặc kernel module

Thay đổi có thể yêu cầu reboot và ảnh hưởng network/storage. Cần test trên node đại diện, drain theo PDB, cập nhật từng batch và theo dõi Pod rescheduling, CNI, CSI cùng SLO.

### Cập nhật CNI/CSI

CNI/CSI thường được triển khai dưới dạng Kubernetes resource nhưng phụ thuộc kernel, runtime, node permission và host networking. Platform team cần phối hợp manifest/add-on version với node OS/kernel prerequisite. Một bản CNI mới không nên được triển khai trước khi xác nhận node hỗ trợ.

### Rotate certificate hoặc credential

Host automation, cluster lifecycle tooling và Kubernetes Secret/ServiceAccount có thể cùng tham gia. Cần xác định issuer, nơi lưu private key, thứ tự phát hành/thu hồi và cách xử lý node hoặc controller chưa nhận credential mới. Không để hai hệ thống tự tạo key khác nhau cho cùng identity.

### Thay đổi cấu hình ứng dụng

ConfigMap/Secret và Deployment được cập nhật qua GitOps. Ứng dụng cần reload hoặc rollout. Không SSH vào node để sửa file trong container; thay đổi phải đi qua nguồn khai báo và release process.

## 14. Kiểm chứng sau mỗi giai đoạn

| Giai đoạn | Kiểm tra tối thiểu |
|---|---|
| Provisioning | VM/network/disk/IAM tồn tại, đúng region/zone và tag |
| Host configuration | Package/version, sysctl, service, user, permission và security baseline |
| Node bootstrap | kubelet/runtime khỏe, Node Ready, certificate hợp lệ |
| Cluster add-ons | CNI/CSI/DNS/ingress hoạt động, không có lỗi reconcile |
| Policy | RBAC, Pod Security, quota và NetworkPolicy có hiệu lực |
| Artifact | Image digest, scan, SBOM và signature được xác minh |
| Workload rollout | Replica Available, readiness pass, Service endpoint đúng |
| Application | Smoke test, latency/error SLI và dependency check đạt |
| Drift | Không có thay đổi ngoài source of truth hoặc có exception được ghi nhận |

Không coi một lệnh apply hoặc playbook exit code 0 là bằng chứng cuối cùng. Cần kiểm tra trạng thái thực tế của host, node, cluster và ứng dụng sau thay đổi.

## 15. Những lỗi tích hợp thường gặp

**Dùng Ansible để quản lý vòng đời từng Pod.** Pod có thể bị xóa và tạo lại bởi controller; sửa trực tiếp bên trong Pod không bền vững. Hãy quản lý Pod template và application config qua Kubernetes API.

**Dùng Kubernetes để cấu hình toàn bộ OS node.** Kubernetes điều phối workload nhưng không thay thế baseline management cho package, user, kernel và host service.

**Hai công cụ cùng quản lý một file hoặc resource.** Ansible, cloud-init, Puppet hoặc GitOps có thể ghi đè lẫn nhau. Cần một owner có thẩm quyền cho mỗi đối tượng/field.

**Dùng SSH để release ứng dụng trên mọi node.** Cách này bỏ qua Deployment controller, readiness, rollout history và khả năng tự phục hồi. Hãy cập nhật desired workload state.

**Coi node Ready là host đã harden.** Ready chủ yếu là trạng thái node trong cluster; nó không chứng minh OS baseline, patch, SSH policy hoặc security agent đạt yêu cầu.

**Chạy playbook thay đổi runtime trên toàn cluster cùng lúc.** Có thể làm mất capacity hoặc khiến nhiều node không Ready. Dùng canary/batch, drain và post-check.

**Để pipeline CI có cluster-admin dài hạn.** Cấp danh tính ngắn hạn, quyền theo namespace hoặc quyền GitOps cần thiết; tách quyền provision hạ tầng khỏi quyền deploy ứng dụng.

**Để drift remediation tự sửa mọi field.** Có field do HPA/controller quản lý hoặc do hệ thống runtime sinh ra. Chỉ remediate field thuộc quyền sở hữu đã xác định.

**Không ghi lại ngoại lệ break-glass.** Thay đổi thủ công khẩn cấp có thể bị automation đảo ngược hoặc tạo drift kéo dài. Cần audit và đồng bộ thay đổi hợp lệ về source of truth.

## 16. Checklist thiết kế workflow tích hợp

Trước khi triển khai, hãy trả lời:

1. Ai sở hữu cloud resource, node OS, Kubernetes cluster, add-on và application workload?
2. Nguồn khai báo có thẩm quyền của từng lớp nằm ở đâu?
3. Công cụ nào có quyền ghi và công cụ nào chỉ validate/observe?
4. Node được tạo từ image bất biến hay cấu hình tại chỗ?
5. Ai quản lý container runtime, kubelet, certificate và bootstrap token?
6. GitOps bắt đầu quản lý cluster ở thời điểm nào?
7. CNI/CSI và add-on cần prerequisite nào trên host?
8. Cấu hình ứng dụng và Secret được phân phối, rotate và audit ra sao?
9. Làm thế nào phát hiện drift và xử lý thay đổi khẩn cấp?
10. Có canary node, batch rollout, drain và rollback không?
11. CI/CD dùng identity nào và quyền có được giới hạn theo nhiệm vụ không?
12. Sau mỗi giai đoạn có kiểm tra trạng thái thực tế và SLO không?

## 17. Nguyên tắc vận hành

- **Phân định theo đối tượng:** IaC cấp phát hạ tầng; configuration management duy trì host; Kubernetes orchestration quản lý workload.
- **Một nguồn ghi có thẩm quyền:** tránh nhiều công cụ cùng thay đổi một file, resource hoặc field.
- **Dùng node image và replacement khi phù hợp:** giảm drift dài hạn và chuẩn hóa patch.
- **Dùng configuration management cho host:** package, user, file, kernel, service và agent.
- **Dùng Kubernetes API cho workload:** Deployment, Service, HPA, Job, ConfigMap và Secret.
- **Dùng GitOps cho trạng thái cluster/workload:** CI tạo artifact; GitOps reconcile desired state.
- **Phối hợp node lifecycle với disruption policy:** cordon/drain, PDB, batch upgrade và post-check.
- **Bảo vệ identity và secret:** credential ngắn hạn, least privilege, rotation và audit.
- **Phát hiện drift có chọn lọc:** chỉ hội tụ những field thuộc quyền sở hữu của hệ thống.
- **Kiểm tra end-to-end:** host, node, add-on, workload và SLO đều phải đạt sau thay đổi.

Nền tảng điều phối và công cụ quản lý cấu hình máy chủ bổ sung cho nhau khi mỗi bên sở hữu đúng lớp trạng thái. Công cụ quản lý cấu hình chuẩn hóa OS và node; provisioning tạo hạ tầng; Kubernetes duy trì workload và service discovery; GitOps kết nối cấu hình khai báo với vòng lặp reconcile trong cluster. Khi ownership, thứ tự workflow, quyền ghi và kiểm tra drift được xác định rõ, tổ chức có thể tự động hóa từ máy chủ đến ứng dụng mà không tạo ra các hệ thống liên tục ghi đè trạng thái của nhau.
