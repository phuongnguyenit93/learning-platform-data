# Kiểm tra chính sách version skew và lộ trình nâng cấp được hỗ trợ

Nâng cấp Kubernetes không đơn giản là đổi tag image từ phiên bản cũ sang phiên bản mới. Một cluster có nhiều thành phần giao tiếp với nhau: `kube-apiserver`, `kube-controller-manager`, `kube-scheduler`, `kubelet`, `kube-proxy`, `kubectl`, v.v. Trong quá trình nâng cấp tuần tự, các thành phần này có thể **tạm thời chạy khác phiên bản**. Kubernetes gọi mức chênh lệch phiên bản được chấp nhận là **version skew**.

Nếu thứ tự nâng cấp sai, cluster có thể rơi vào cấu hình ngoài phạm vi hỗ trợ ngay cả khi trạng thái **trước** và **sau** nâng cấp đều hợp lệ. Chẳng hạn, các node quá cũ có thể đang nằm ở giới hạn version skew hiện tại, nhưng sẽ vượt giới hạn ngay khi API Server tăng thêm một minor version. Người vận hành phải kiểm tra **mọi trạng thái trung gian** và quy trình nâng cấp mà công cụ cài đặt hoặc nhà cung cấp hỗ trợ.

Bài này thuộc chương **Nâng cấp cụm** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Mục tiêu là áp dụng nguyên tắc trạng thái mong muốn, hiểu sự phụ thuộc giữa control plane và node, chuẩn bị rollout an toàn, đọc được tình trạng cluster, và lập kế hoạch nâng cấp có khả năng kiểm chứng và phục hồi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích `major.minor.patch`, version skew, version support và vì sao **tương thích kỹ thuật** khác **đường nâng cấp được hỗ trợ**.
- Kiểm tra version thực tế của API Server, các thành phần control plane, kubelet, kube-proxy và kubectl.
- Áp dụng quy tắc version skew cho cluster một control plane và cluster HA đang chạy đồng thời nhiều phiên bản API Server.
- Phát hiện trước các tình huống nguy hiểm: kubelet mới hơn API Server, kubelet quá cũ, nhiều API Server lệch quá một minor, hoặc kubectl nằm ngoài khoảng hỗ trợ.
- Lập đường nâng cấp **từng minor version liên tiếp**, chọn thứ tự giữa control plane, các controller, node và add-on.
- Sử dụng bước kiểm tra `kubeadm upgrade plan` ở cluster kubeadm, đồng thời phân biệt runbook kubeadm với cluster managed.
- Kiểm tra API bị loại bỏ, CRD, admission webhook, CNI/CSI, PDB, chứng chỉ, etcd và khả năng phục hồi trước khi thay đổi production.

## 2. Hiểu “phiên bản”, “được hỗ trợ” và “nâng cấp”

### 2.1. Cách đọc số phiên bản

Một phiên bản Kubernetes thường có dạng:

```text
v1.36.4
 | |  |
 | |  +-- patch: bản vá/sửa lỗi trong nhánh minor
 | +----- minor: nhánh tính năng và thay đổi API
 +------- major
```

- **Patch upgrade**, ví dụ `v1.36.2 → v1.36.4`: cập nhật trong cùng minor; nên dùng bản vá được khuyến nghị, nhưng vẫn phải đọc release notes và khả năng tương thích add-on.
- **Minor upgrade**, ví dụ `v1.36.x → v1.37.y`: chuyển sang nhánh minor mới, có thể liên quan thay đổi hành vi hoặc loại bỏ API từng được deprecate.
- **Skip minor**, ví dụ `v1.35 → v1.37`: bỏ qua v1.36. Với `kube-apiserver`, chính sách nâng cấp chính thức không cho phép bỏ qua minor; công cụ kubeadm cũng không hỗ trợ lộ trình nhảy cóc này.

Version skew được định nghĩa chủ yếu theo **minor version**. Hai thành phần cùng minor nhưng khác patch có thể phù hợp theo skew, song không có nghĩa mọi sự kết hợp patch đều được nhà cung cấp chứng nhận hoặc không còn bug.

### 2.2. Ba tầng điều kiện bắt buộc

| Tầng | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| **Version skew giữa thành phần Kubernetes** | Thành phần A được phép chạy lệch bao nhiêu minor so với B? | Kubelet không được mới hơn API Server mà nó dùng. |
| **Đường nâng cấp của công cụ/nền tảng** | Installer/provider có hỗ trợ bước nâng cấp cụ thể không? | Kubeadm yêu cầu từng minor liên tiếp; managed service có danh sách đích được phép chọn. |
| **Tương thích workload và add-on** | CNI, CSI, CoreDNS, CRD, webhook, autoscaler, manifest còn hoạt động ở bản đích? | Một API beta đã bị loại bỏ hoặc webhook không hiểu phiên bản tài nguyên mới. |

Đạt tầng thứ nhất **không bảo đảm** hai tầng còn lại đạt. Ngược lại, lộ trình UI của nhà cung cấp hiển thị “Upgrade available” cũng không thay thế kiểm tra ứng dụng, cấu hình network/storage và ngân sách gián đoạn.

### 2.3. Nguồn tham chiếu phải đúng thời điểm và phiên bản

Chính sách version skew chính thức ở `https://kubernetes.io/releases/version-skew-policy/`. Tài liệu này mô tả cả giới hạn giữa các thành phần và thứ tự nâng cấp được hỗ trợ. Hướng dẫn kubeadm ở `https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-upgrade/`. Với từng release cũ, đối chiếu thêm tài liệu được lưu theo minor tương ứng.

**Tại thời điểm biên soạn 29/11/2026**, tài liệu Kubernetes liệt kê các nhánh minor đang được dự án bảo trì là **1.37, 1.36 và 1.35**. Danh sách này thay đổi theo chu kỳ phát hành; trước khi làm thực tế phải xác nhận lại trang Supported Versions và chính sách của nhà cung cấp, không coi các con số của bài là bất biến.

## 3. Chính sách version skew cho các thành phần chính

Các giới hạn dưới đây dựa trên chính sách Kubernetes hiện hành và được dùng cho **minor hiện đại**, đặc biệt các bản từ 1.25 trở về sau. Cần xem quy tắc và ngoại lệ trong tài liệu của **minor đang dùng**, nhất là với cluster cũ.

| Thành phần | Quy tắc chính theo `kube-apiserver` | Lưu ý |
| --- | --- | --- |
| `kube-apiserver` trong cluster HA | API Server mới nhất và cũ nhất chỉ được lệch **tối đa 1 minor**. | Không đồng thời chạy 1.35 và 1.37 trong một cluster HA. |
| `kubelet` | **Không mới hơn** API Server mà kubelet liên lạc; được cũ hơn tối đa **3 minor**. | `kubelet` trước 1.25 có giới hạn lịch sử chặt hơn: tối đa 2 minor cũ hơn. |
| `kube-proxy` | Không mới hơn API Server; được cũ hơn tối đa **3 minor**. | Đồng thời được lệch tối đa 3 minor, **theo cả hai chiều**, so với kubelet chạy cùng node; có ngoại lệ lịch sử trước 1.25. |
| `kube-controller-manager` | Không mới hơn API Server nó giao tiếp; thông thường cùng minor hoặc tối đa **1 minor cũ hơn**. | Trong HA qua load balancer, phải tương thích với **mọi API Server có thể được chọn**. |
| `kube-scheduler` | Cùng quy tắc với controller-manager. | Chú ý leader election và API kết nối trong lúc HA upgrade. |
| `cloud-controller-manager` | Cùng quy tắc cơ bản với controller-manager/scheduler. | Khả năng hỗ trợ cụ thể còn phụ thuộc bản cloud integration. |
| `kubectl` | Được chênh tối đa **±1 minor** so với API Server. | Trong HA, phải nằm trong khoảng tương thích với tất cả API Server mà CLI có thể kết nối. |
| `kubeadm` | Có quy tắc tương thích riêng với cluster và kubelet; không áp dụng máy móc khoảng của `kubectl`. | Chọn phiên bản kubeadm đúng với bước nâng cấp, đọc hướng dẫn của installer. |

**Phân biệt quan trọng:** “kubelet có thể cũ hơn API Server ba minor” không có nghĩa mọi quy trình cài đặt đều cho phép giữ node cũ mãi. Sau vài lần upgrade control plane, một node từng hợp lệ có thể trở thành quá cũ. Đồng thời các add-on ngoài Kubernetes core có **ma trận version riêng**, không nằm trong bảng trên.

### 3.1. Ví dụ một API Server ở v1.37

Giả sử `kube-apiserver` duy nhất là `v1.37`. Theo giới hạn minor nêu trên:

| Thành phần | Minor phù hợp trong ví dụ |
| --- | --- |
| `kube-apiserver` | 1.37 |
| `kubelet` | 1.37, 1.36, 1.35, 1.34 |
| `kube-proxy` | 1.37, 1.36, 1.35, 1.34; phải thỏa thêm skew với kubelet cùng node |
| `kube-controller-manager` / `kube-scheduler` / `cloud-controller-manager` | 1.37 hoặc 1.36 |
| `kubectl` | 1.38, 1.37 hoặc 1.36 |

Đây là **khoảng hỗ trợ version skew**, không phải khuyến nghị trộn tất cả phiên bản trong sản xuất. Với ví dụ kube-proxy 1.37 và kubelet 1.34 trên cùng node, chênh đúng ba minor nên đạt giới hạn này; nếu kubelet còn cũ hơn thì không được áp dụng phép so sánh với API Server một cách tách biệt.

### 3.2. Cluster HA khi API Server ở hai minor khác nhau

Giả sử một cluster HA đang nâng cấp tuần tự, có:

```text
kube-apiserver A: v1.37.x
kube-apiserver B: v1.36.y
kube-apiserver C: v1.36.y
```

Đây là trạng thái trung gian được cho phép vì API Server mới và cũ chỉ lệch một minor. Nhưng tập phiên bản hợp lệ cho những thành phần kết nối **qua load balancer có thể vào bất kỳ API Server nào** sẽ bị thu hẹp:

| Thành phần | Khoảng phù hợp trong giai đoạn HA trộn 1.36/1.37 | Lý do |
| --- | --- | --- |
| `kubelet` | 1.36, 1.35, 1.34 | Không được mới hơn API Server 1.36; không được cũ hơn API Server 1.37 quá 3 minor. |
| `kube-proxy` | 1.36, 1.35, 1.34, đồng thời thỏa điều kiện với kubelet cùng node | Tương tự kubelet và có thêm giới hạn chênh với kubelet. |
| `kube-controller-manager` / `kube-scheduler` / `cloud-controller-manager` | **1.36** | 1.37 mới hơn API Server 1.36; 1.35 cũ hơn API Server 1.37 quá 1 minor. |
| `kubectl` | 1.36 hoặc 1.37 | Giao của hai khoảng ±1 minor. |

**Hệ quả về thứ tự:** nếu các controller/scheduler nói chuyện qua LB đến mọi API Server, phải đợi **toàn bộ API Server liên quan đạt v1.37** rồi mới nâng chúng lên v1.37. Các công cụ như kubeadm phải điều phối điều này theo topology và vòng đời component; không tự sửa một static Pod manifest riêng lẻ để vượt quy tắc.

```mermaid
flowchart LR
    A["APIServer: 1.36 / 1.36 / 1.36"] --> B["Nâng cấp từng API Server"]
    B --> C["APIServer: 1.37 / 1.36 / 1.36"]
    C --> D["APIServer: 1.37 / 1.37 / 1.36"]
    D --> E["APIServer: 1.37 / 1.37 / 1.37"]
    E --> F["Hoàn tất thành phần control plane 1.37 theo installer"]
    F --> G["Nâng cấp kubelet, kube-proxy, node và add-on"]
```

Sơ đồ thể hiện **ràng buộc logic về phiên bản**, không phải chuỗi lệnh thủ công bất biến. Một installer có thể quản lý static Pods, chứng chỉ, etcd và thành phần khác theo các phase riêng. Tuân theo runbook của installer/provider và bảo đảm quorum/HA trước mỗi node.

## 4. Thu thập version thực tế của cluster

Không lên kế hoạch bằng một con số “cluster version” duy nhất. Cần lập **inventory riêng cho từng thành phần**; version trả về từ API Server qua LB có thể chỉ đại diện cho một instance.

### 4.1. Thu thập qua Kubernetes API (read-only)

```bash
# Client và server mà lệnh hiện tại kết nối
kubectl version
kubectl version --client
kubectl get --raw /version

# Node đang Ready/SchedulingDisabled, kubelet version và runtime
kubectl get nodes -o wide
kubectl get nodes \
  -o custom-columns='NAME:.metadata.name,KUBELET:.status.nodeInfo.kubeletVersion,RUNTIME:.status.nodeInfo.containerRuntimeVersion'

# Thành phần và add-on đang được quản lý dưới dạng Pod/Deployment/DaemonSet
kubectl get pods -n kube-system -o wide
kubectl get deployments,daemonsets -n kube-system -o wide
```

Phân biệt kết quả:

- `kubectl version` hiển thị client và server version nếu truy cập API được; `kubectl get --raw /version` là phiên bản API endpoint trả lời request **đó**.
- `kubectl get nodes` và `nodeInfo.kubeletVersion` cho biết kubelet được báo lên API; không tự suy ra phiên bản kube-proxy hay CNI từ cột này.
- Các control plane do kubeadm triển khai bằng static Pod thường có mirror Pod trong `kube-system`; nhưng một cluster managed có thể **không phơi bày** chúng. Không coi việc thiếu Pod trong `kube-system` là bằng chứng control plane chưa chạy.
- Nếu kube-proxy được triển khai dưới dạng DaemonSet, đọc image/args của DaemonSet và Pod thực tế. Một số môi trường dùng thay thế kube-proxy, nên DaemonSet vắng mặt không luôn là lỗi.

Nếu quản lý cluster HA, phải lấy version **từng API Server instance** từ endpoint riêng hoặc trạng thái của provider/installer; gọi `/version` nhiều lần qua cùng một LB không bảo đảm đã chạm đủ tất cả backend. Đồng thời ghi lại topology LB, etcd và control plane để phân tích giai đoạn mixed version.

### 4.2. Kiểm tra phiên bản từ image và runtime

Với những thành phần Kubernetes đang hiển thị trên API:

```bash
kubectl get pod -n kube-system -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .spec.containers[*]}{.name}={.image}{" "}{end}{"\n"}{end}'

# Nếu cluster thật sự dùng DaemonSet tên kube-proxy:
kubectl get daemonset kube-proxy -n kube-system \
  -o jsonpath='{range .spec.template.spec.containers[*]}{.name}={.image}{"\n"}{end}'
```

Image tag là bằng chứng tham khảo, nhưng có thể dùng digest hoặc tag tùy biến. Với xác minh chính xác, lấy build version từ tiến trình/container hoặc công cụ quản lý cluster nếu khả dụng. Điều này đặc biệt quan trọng khi một số node chưa được rollout.

### 4.3. Đọc version của kubeadm đúng nơi

Trên node **kubeadm tự quản lý** và khi đã có quyền phù hợp:

```bash
kubeadm version
sudo kubeadm upgrade plan
```

`kubeadm upgrade plan` kiểm tra trạng thái có thể nâng cấp, một số yêu cầu version/preflight và đưa ra lựa chọn version đích. Đây là bước **lập kế hoạch**, chưa thực hiện upgrade. Phiên bản kubeadm dùng để chạy lệnh và nguồn package/repository phải phù hợp với minor dự định, nếu không kết quả có thể không phản ánh đường nâng cấp mong muốn.

Nếu cần xem dự kiến thay đổi static Pod manifest, kubeadm cung cấp chức năng `kubeadm upgrade diff`; đọc help và tài liệu đúng phiên bản trước khi dùng. Đừng sử dụng lệnh `kubeadm upgrade apply` trên cluster managed hoặc một bản phân phối không quản lý control plane bằng kubeadm.

### 4.4. Ghi inventory tối thiểu cho quyết định

| Thành phần | Hiện tại (ví dụ) | Đích (ví dụ) | Nguồn xác minh | Vấn đề cần kiểm tra |
| --- | --- | --- | --- | --- |
| API Server A/B/C | 1.36.x / 1.36.x / 1.36.x | 1.37.x | Instance endpoint/provider | HA skew và khả năng failover. |
| Controller-manager/scheduler | 1.36.x | 1.37.x | Manifest/image/binary | Kết nối với API trong mixed-version window. |
| Kubelet node nhóm 1 | 1.36.x | 1.37.x | NodeInfo/runtime | Drain, PDB và tài nguyên thay thế. |
| Kubelet node nhóm 2 | 1.33.x | 1.37.x sau các bước trung gian | NodeInfo/runtime | **Nâng qua các phiên bản được hỗ trợ để đạt ít nhất 1.35** trước bước API Server lên 1.37. |
| Kube-proxy | 1.36.x | 1.37.x | DaemonSet/implementation | Giới hạn với cả kubelet và API Server. |
| Kubectl vận hành | 1.36.x | 1.37.x hoặc phiên bản tương thích | `kubectl version` | Nằm trong khoảng ±1 với mọi API Server được dùng. |
| CNI/CSI/CoreDNS/Gateway controller | Theo vendor | Release đã được chứng nhận | Release notes/support matrix | CRD, API, data plane và kernel/CRI tương thích. |

Con số chỉ là **kịch bản minh họa**, không phải kết quả quan sát cluster thật. Danh sách chính thức phải phản ánh tất cả node pools, control plane instance, add-on và môi trường. Nếu đang dùng managed Kubernetes, phiên bản patch/control plane thực tế có thể được provider công bố theo cấu trúc khác.

## 5. Kiểm tra đường nâng cấp trước khi bắt đầu

Một đường nâng cấp cần trả lời:

1. **Điểm xuất phát:** cluster đang ở minor/patch nào, cluster đã khỏe chưa, có thành phần nào lệch policy hiện hành?
2. **Đích:** minor/patch được dự án Kubernetes **và** installer/provider hỗ trợ, có sẵn image/package, phù hợp add-on?
3. **Các chặng trung gian:** nếu nâng hai minor, cần những bước `N → N+1 → N+2` nào? Có thành phần quá cũ ngay ở bước đầu không?
4. **Thứ tự:** API Server, controller-manager/scheduler, kubelet, kube-proxy, add-on, các node pool phải đi theo thứ tự nào?
5. **Điều kiện bảo trì:** còn quorum etcd, dự phòng APIServer, PDB và capacity, snapshot/backup hợp lệ, giám sát và quy trình phục hồi?
6. **Tín hiệu hoàn thành từng chặng:** API Ready, node Ready, workload Available, endpoints phục vụ, metrics/SLO bình thường và không còn version ngoài policy.

### 5.1. Vì sao không bỏ qua minor?

Giả sử cluster đang ở `1.35` và cần lên `1.37`. Với kubeadm và chính sách nâng `kube-apiserver`, lộ trình hợp lệ là:

```text
1.35.latest-patch
      |
      v
1.36.latest-patch
      |
      v
1.37.latest-patch
```

Trong mỗi chặng phải kiểm tra các component theo version skew, API deprecation và tài liệu nâng cấp tương ứng. Chuyển trực tiếp `1.35 → 1.37` bằng cách đổi image tag có thể khiến các thành phần vượt khoảng tương thích và không nằm trong phạm vi upgrade được hỗ trợ.

Nếu một dịch vụ managed có lộ trình riêng (ví dụ phải nâng control plane lên version trung gian hoặc cần add-on update trước), **đường nâng cấp của provider** là một ràng buộc bổ sung. Không áp dụng nguyên xi quy trình package/kubeadm cho cluster managed.

### 5.2. “Control plane trước, node sau” có ngoại lệ quan trọng

Thứ tự cơ bản được hướng dẫn cho kubeadm là:

1. Nâng control plane node đầu tiên theo quy trình kubeadm.
2. Nâng lần lượt các control plane node bổ sung.
3. Nâng các worker node theo từng nhóm có ngân sách khả dụng.

Tuy nhiên, bước **kiểm tra trước khi nâng API Server** phải đảm bảo mọi kubelet/kube-proxy vẫn nằm trong khoảng hỗ trợ **sau khi API Server tăng minor**, đồng thời thỏa **điều kiện tiền đề của thứ tự nâng cấp được tài liệu công bố**. Với ví dụ 1.36 → 1.37, Kubernetes yêu cầu các kubelet đang ở **1.35 hoặc 1.36** trước khi bắt đầu nâng API Server. Sau khi API Server đã ở 1.37, kubelet 1.34 vẫn nằm trong khoảng *version skew khi vận hành*, nhưng điều này không làm thay đổi điều kiện tiền đề của lộ trình upgrade. Nếu node quá cũ, cần điều chỉnh version theo installer trong khoảng tương thích với API Server hiện tại, có drain node trước mỗi lần nâng minor kubelet.

**Ví dụ:** API Server hiện `1.36`, kubelet một node `1.33`. Đây là mức chênh 3 minor và vẫn hợp lệ theo giới hạn chung. Nếu nâng API Server lên `1.37` mà kubelet vẫn `1.33`, chênh thành 4 minor: **không được hỗ trợ**. Để thỏa điều kiện tiền đề chính thức khi lên 1.37, đưa kubelet qua lộ trình phiên bản được installer hỗ trợ để đạt **1.35 hoặc 1.36** trong lúc API Server vẫn là 1.36; drain và kiểm chứng ở từng bước. Sau đó mới nâng control plane theo quy trình.

Lộ trình này là ví dụ về **bước điều chỉnh trước nâng cấp**, không phải chỉ dẫn nâng cấp kubelet bừa bãi. Phải xác nhận installer hỗ trợ phiên bản trung gian, package version, kubeadm/kubelet compatibility và cấu hình node.

## 6. Thứ tự nâng cấp có kiểm soát

### 6.1. Giai đoạn chuẩn bị

Trước khi thay bất kỳ component nào:

- Xác định kiểu cluster: **kubeadm tự quản lý**, bản phân phối khác hay **managed**; công cụ nào thực sự sở hữu control plane, etcd, node pool và add-on.
- Chọn minor đích được hỗ trợ và patch phù hợp; đọc **release notes**, các thay đổi phá vỡ tương thích, danh sách API bị loại bỏ, điều kiện runtime/OS/container registry.
- Liệt kê API Server instances, kubelet/kube-proxy, controller-manager/scheduler, cloud-controller-manager, CNI/CSI/CoreDNS, metrics, cluster-autoscaler, ingress/Gateway controller, CRD và admission webhook.
- Tính khoảng skew hiện tại và sau **từng pha**. Nếu chặng mới khiến một node/agent vượt giới hạn, dừng để thiết kế bước chỉnh version trước.
- Kiểm tra sức khỏe control plane, etcd/quorum, backup/snapshot và phương án phục hồi. Việc sao lưu etcd không thay thế backup dữ liệu trong PVC hoặc cơ sở dữ liệu ứng dụng.
- Xác nhận PDB, số Pod Ready, `maxUnavailable` của workload, quota, capacity còn lại, node affinity/taint/topology/PV zone để drain từng nhóm node.

Không lên kế hoạch chỉ theo “cluster nhìn xanh”. Ví dụ API deprecation có thể chưa gây lỗi ở hiện tại nhưng sẽ làm manifest, webhook hoặc controller cũ không hoạt động sau nâng cấp.

### 6.2. Control plane và cửa sổ mixed version

Trong HA, nâng từng API Server instance theo công cụ quản lý. Tại mỗi mốc, kiểm tra API Server còn phục vụ, load balancer route tới instance khỏe, etcd vẫn đủ quorum và lệch version giữa các API Server **không vượt một minor**. Chỉ nâng controller-manager/scheduler theo điều kiện các API Server mà chúng có thể kết nối đã đáp ứng skew.

Với kubeadm, các thao tác nâng cấp control plane bao gồm xử lý static Pod manifest, chứng chỉ và một số add-on theo phase của kubeadm. Không dùng sơ đồ logic ở phần trước để tự thay tag image của từng static Pod nếu installer có quy trình riêng.

Đối với cluster **một control plane**, mỗi thay đổi có thể làm API tạm thời không phục vụ. Cần lên lịch downtime/khả năng ngừng phục vụ hợp lý và chuẩn bị đường phục hồi ngoài API Server. Với HA, không nhầm số lượng replica control plane với bảo đảm không gián đoạn: LB, etcd, chứng chỉ và topology mới quyết định sức chịu lỗi thực tế.

### 6.3. Worker node và kubelet

Sau khi control plane đạt trạng thái phù hợp:

1. Chọn một node/canary pool trước; quan sát workload và các add-on trên node đó.
2. Kiểm tra PodDisruptionBudget, số replica Ready, node nhận thay thế và ràng buộc storage/scheduling.
3. Cordon/drain theo quy trình, nâng kubeadm/kubelet hoặc công cụ quản lý node theo guide, restart kubelet nếu bước đó yêu cầu.
4. Kiểm tra kubelet reported version, node `Ready`, CNI/CSI, kube-proxy và khả năng phục vụ workload; uncordon khi node thực sự khỏe.
5. Mở rộng theo batch đủ nhỏ để bảo đảm ngân sách gián đoạn và khả năng phục hồi.

`kubectl drain` chủ yếu dùng Eviction API và có thể bị PDB chặn. Không bỏ qua `--disable-eviction` hoặc xóa Pod trực tiếp chỉ để cho upgrade tiếp tục khi service sẽ mất khả dụng. Kubelet patch/minor upgrade cũng có thể ảnh hưởng tới tiến trình/Pod trên node, nên cần xác nhận điều kiện vận hành theo runbook.

### 6.4. Kube-proxy, CNI, CSI và các add-on

Kube-proxy phải thỏa skew với API Server và kubelet theo từng node. CNI và CSI là phần mềm riêng, thường có version compatibility matrix và yêu cầu kernel/CRI/Kubernetes API cụ thể. Kubeadm có thể quản lý CoreDNS/kube-proxy theo cấu hình; ở managed cluster, các add-on có thể có nhánh nâng cấp độc lập hoặc theo lịch của provider.

Đặc biệt kiểm tra:

| Thành phần | Trước nâng cấp | Sau nâng cấp |
| --- | --- | --- |
| CNI / NetworkPolicy | Bản release có hỗ trợ Kubernetes đích? Dataplane/BPF/iptables yêu cầu gì? | Pod-to-Pod, Service, DNS, NetworkPolicy, egress hoạt động. |
| CSI / StorageClass | Driver hỗ trợ API/sidecar đích, volume topology/attach? | PVC attach/mount, StatefulSet phục vụ, volume không mắc kẹt. |
| CoreDNS | Manifest/ConfigMap/plugin tương thích, endpoint đủ Ready? | DNS nội bộ phân giải đúng, CoreDNS không CrashLoop. |
| Metrics / Autoscaler | Metrics API, HPA/cluster autoscaler phù hợp release? | HPA scale theo metrics, node pool auto-scale khi cần. |
| Ingress / Gateway | Controller, CRD, webhook và API version phù hợp? | Host/path/TLS và HTTPRoute/Gateway condition đúng, request đến backend. |
| Admission / Policy | Webhook nhận schema/API mới, cert/CA vẫn hợp lệ? | Không làm tắc mọi create/update; admission decision như kỳ vọng. |

Thứ tự nâng add-on cụ thể phải theo vendor. Một số add-on cần nâng **trước** control plane để tương thích; số khác nâng **sau**. Bảng này là checklist kỹ thuật, không thay thế release notes.

## 7. API deprecation và admission: kiểm tra trước khi nâng

Version skew giữa binary chỉ là một phần. Một manifest dùng API đã bị loại bỏ có thể bị API Server mới từ chối dù tất cả binary đều đạt skew.

### 7.1. Điều gì có thể thay đổi giữa minor?

- API version cũ bị deprecate rồi ngừng phục vụ; client/manifest phải chuyển sang API version được hỗ trợ.
- CRD storage/served versions, conversion webhook, schema và defaulting có thể cần xem lại.
- Admission webhook có thể gặp phiên bản tài nguyên/field mới hoặc lỗi TLS/network trong giai đoạn upgrade.
- Controller bên thứ ba có thể dựa vào hành vi API không còn được đảm bảo.
- Thành phần client có thể phải cập nhật thư viện Kubernetes SDK hoặc RBAC cho hành vi API mới.

Đọc **Deprecated API Migration Guide** tại `https://kubernetes.io/docs/reference/using-api/deprecation-guide/` và release notes cho **mỗi minor trung gian**, không chỉ minor cuối cùng.

### 7.2. Các lệnh quan sát hữu ích

```bash
kubectl api-resources
kubectl get apiservices
kubectl get crd
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get --raw='/readyz?verbose'
```

Danh sách trên cho biết API extension và admission hiện có, **không tự xác nhận** tất cả API usage đều an toàn. Cần thêm API server metrics/audit, inventory manifest/Helm/GitOps, phân tích warning về deprecated API, kiểm tra controller/webhook version và chạy thử trên môi trường staging với version đích.

Khi test bản mới, xem webhook có hiểu version được gửi đến và field mới không; `matchPolicy: Equivalent` có thể hữu ích cho một số admission webhook nhưng không tự sửa logic conversion hay ứng dụng. Một webhook quan trọng lỗi có thể làm request triển khai workload thất bại; phải có đường khôi phục riêng trước khi nâng.

## 8. Backup, khả dụng và phương án khôi phục

### 8.1. Tối thiểu phải có gì trước khi nâng?

- Có bản ghi trạng thái **etcd/control plane** hoặc cơ chế snapshot/backup của provider theo topology thật, kèm xác minh restore procedure tương thích.
- Có cấu hình kubeadm/distribution, PKI/chứng chỉ, manifest, add-on versions và lịch sử GitOps/IaC cần thiết để phục hồi.
- Có backup dữ liệu ứng dụng quan trọng (database, PVC/volume snapshot) vì backup trạng thái Kubernetes không đồng nghĩa backup dữ liệu.
- Có kế hoạch dừng thay đổi và tiêu chí rollback/roll forward: API error rate, scheduling delay, Pod Ready, storage/network lỗi, SLO.
- Có lịch nâng theo wave/canary, đủ node dự phòng, PDB, quorum và cơ chế chuyển traffic.

**Rollback control plane không mặc nhiên là đổi image tag về bản cũ.** Kubernetes API/etcd và schema có thể đã thay đổi; downgrade không phải đường nâng cấp ngược luôn được hỗ trợ. Kế hoạch phục hồi cần do installer/provider xác nhận; trong nhiều trường hợp nên sửa lỗi và **roll forward** theo chỉ dẫn hơn là hạ version tùy ý.

### 8.2. PDB không bảo vệ mọi dạng gián đoạn

PDB giới hạn các **eviction tự nguyện** đi qua Eviction API, ví dụ node drain. Nó không chặn node mất điện, control plane downtime, Pod tự crash, volume lỗi hoặc các thay đổi controller không dùng Eviction API. Ngoài PDB, cần đủ replica trải rộng node/zone, readiness chính xác, Service endpoints và graceful termination. Một Pod thay thế Pending vì thiếu volume/node vẫn có thể khiến drain kéo dài dù skew hợp lệ.

## 9. Runbook kiểm tra nâng cấp kubeadm an toàn

Phần này mô tả một runbook **khung** cho cluster kubeadm tự quản lý; không phải lệnh tự động nâng cấp mọi cluster. Thay version/namespace/node bằng dữ liệu thực và làm theo hướng dẫn kubeadm **đúng minor nguồn và đích**.

### Bước 1: Xác định hiện trạng

```bash
kubectl version
kubectl get nodes -o wide
kubectl get nodes \
  -o custom-columns='NAME:.metadata.name,KUBELET:.status.nodeInfo.kubeletVersion'
kubectl get pods -A -o wide
kubectl get pdb -A
kubectl get --raw='/readyz?verbose'
```

Xác minh cụ thể từng API Server trong cluster HA, kube-proxy trên các node và health của etcd; việc này không thể suy ra đầy đủ từ mỗi `kubectl version`. Xác định cả node có version cũ nhất vì đó thường là yếu tố buộc phải xử lý trước.

### Bước 2: Chọn đường upgrade và chạy preflight

Trên **control plane node dùng kubeadm**:

```bash
kubeadm version
sudo kubeadm upgrade plan
```

Đọc kết quả cho biết đích khả thi, các preflight error, chênh lệch version hiện tại và requirements. Kiểm tra installer/package repository có hỗ trợ bản vá đích. Chuẩn bị release notes, API deprecation và bảng compatibility add-on.

Không dùng `--force` hay `--ignore-preflight-errors=all` như một cách bỏ qua rủi ro. Nếu có preflight fail, xử lý nguyên nhân trước.

### Bước 3: Dựng bảng trạng thái trung gian

Với mục tiêu `1.36 → 1.37`:

| Mốc | API Server | Controller/scheduler qua LB | Kubelet node | Điều kiện chấp nhận |
| --- | --- | --- | --- | --- |
| T0 | Tất cả 1.36 | 1.36 | 1.35–1.36 theo tiền đề upgrade | API/node/etcd khỏe, các điều kiện khác đạt. |
| T1 | Một số 1.36, một số 1.37 | 1.36 | Vẫn 1.35–1.36 | API Server lệch tối đa 1; tất cả thành phần giao tiếp đạt skew. |
| T2 | Tất cả 1.37 | 1.36, sau đó 1.37 theo installer | 1.35–1.36 | Điều kiện controller-manager/scheduler đạt. |
| T3 | Tất cả 1.37 | 1.37 | Nâng theo wave lên 1.37 | Node Ready, kube-proxy/add-on tương thích và workload khỏe. |

Khoảng tại T0 có tính đến **điều kiện tiền đề chính thức để bước T1 được phép**, chặt hơn khoảng skew thuần túy. Nếu còn kubelet 1.34 hoặc 1.33, phải có bước chuẩn bị riêng để nâng lên ít nhất 1.35 trước khi nâng API Server 1.37. Trong thực tế việc nâng các thành phần control plane có thể là các phase được installer ghép lại; bản kế hoạch phải phản ánh chính xác cách triển khai đó.

### Bước 4: Nâng theo quy trình chính thức và quan sát từng mốc

Phần thao tác thay đổi thực tế dùng tài liệu kubeadm theo phiên bản, công cụ package của OS và quy trình thay thế node đã phê duyệt. Không đưa ra một lệnh `kubeadm upgrade apply` hardcode chung cho mọi cluster, vì bước này phụ thuộc version/package, topology etcd và số control plane node.

Trước khi chuyển node kế tiếp, kiểm tra API readiness, số backend khỏe của LB, etcd quorum, controller activity, log thành phần, và các Pod hệ thống. Nếu control plane có một instance, chuẩn bị trước khoảng gián đoạn API có thể xảy ra. Không sửa file static manifest thủ công để “đổi version nhanh”.

### Bước 5: Nâng node theo wave và xác nhận dữ liệu/traffic

Trên mỗi nhóm node: tính PDB, đảm bảo workload có thể di dời, thực hiện `cordon/drain`, nâng node theo hướng dẫn, kiểm tra kubelet/CNI/CSI/kube-proxy, rồi `uncordon` khi node khỏe. Giữ đủ node cho workload quan trọng. Theo dõi metrics, request qua Service/Ingress/Gateway, trạng thái PVC, Pod restart và HPA.

### Bước 6: Đóng đợt nâng cấp

```bash
kubectl get nodes -o wide
kubectl get pods -A
kubectl get deployments -A
kubectl get pdb -A
kubectl get apiservices
kubectl get --raw='/readyz?verbose'
```

Xác minh từng thành phần thực tế đã tới version mục tiêu hoặc **còn trong khoảng hỗ trợ có chủ đích**, không chỉ thấy `Ready`. Kiểm thử ứng dụng, API, network, storage, DNS, admission, autoscaler và SLO trong khoảng quan sát đủ dài; lưu lại inventory cuối, sự cố phát sinh và những việc còn cần hoàn tất.

## 10. Managed Kubernetes: khác kubeadm ở điểm nào?

Với cluster managed, nhà cung cấp thường sở hữu control plane, lịch nâng cấp và một số thành phần hệ thống. Người dùng có thể quản node pool, add-on và workload, nhưng không nhất thiết được chạy `kubeadm` hay truy cập node control plane.

Quy trình kiểm tra thường là:

1. Xác định version control plane hiện có và **version đích thực sự được provider cho phép**, gồm region, tier và chính sách lifecycle.
2. Đối chiếu matrix **control plane ↔ node pool ↔ add-on** của provider: một giới hạn bổ sung có thể chặt hơn chính sách Kubernetes upstream.
3. Kiểm tra cảnh báo API deprecation, plugin CNI/CSI, admission webhook, Ingress/Gateway và khả năng dùng version mới trong staging.
4. Chuẩn bị node pool mới hoặc wave upgrade theo khả năng của nền tảng, tính PDB/capacity và kế hoạch rollback/khôi phục do provider hỗ trợ.
5. Thực hiện control plane upgrade theo API/console của provider; sau đó cập nhật node pool/add-on theo thứ tự hướng dẫn và kiểm thử end-to-end.

Một tính năng “automatic upgrade” hoặc “surge upgrade” không có nghĩa ứng dụng chắc chắn không gián đoạn. Cần hiểu cách nhà cung cấp thay node, số Pod có thể bị evict đồng thời, giới hạn PDB và thời gian Pod thay thế Ready.

## 11. Các tình huống thực tế

### Tình huống A: Kubelet vẫn 1.33 trước khi API Server lên 1.37

**Hiện trạng:** API Server 1.36, kubelet một worker 1.33, các node còn lại 1.36. Nhóm muốn nâng API Server lên 1.37.

**Phân tích:** Kubelet 1.33 hợp lệ với API Server 1.36 theo giới hạn chênh 3 minor, nhưng sau khi API Server thành 1.37 thì kubelet 1.33 sẽ cũ hơn 4 minor. Đây là đường nâng cấp không hợp lệ.

**Hành động:** Theo installer và runbook bảo trì, drain và nâng node cũ qua những minor trung gian được hỗ trợ để đạt ít nhất 1.35 trước khi bắt đầu nâng API Server, theo tiền đề của tài liệu 1.36 → 1.37. Sau đó kiểm tra lại toàn bộ cluster, kube-proxy và chặng HA trung gian. Không mặc định “control plane luôn nâng đầu tiên” mà bỏ qua precondition.

### Tình huống B: HA hỗn hợp 1.36/1.37, controller-manager bị nâng sớm

**Hiện trạng:** Hai API Server đã 1.37, một API Server vẫn 1.36. Controller-manager được nâng lên 1.37 và có thể kết nối qua LB tới cả ba.

**Phân tích:** Controller-manager 1.37 có thể kết nối API Server 1.36; thành phần **mới hơn** API Server nó giao tiếp, ngoài skew được hỗ trợ. Hệ thống có thể chạy không ổn định dù API Server mới hơn đã healthy.

**Hành động:** Quay lại trình tự được installer hỗ trợ: duy trì controller-manager ở 1.36 khi còn API Server 1.36 có thể được chọn, hoàn tất API Server rollout rồi nâng controller-manager. Xem LB targets và logs để xác minh thực tế.

### Tình huống C: Cùng minor nhưng Admission webhook cũ gây lỗi

**Hiện trạng:** API Server đã nâng thành công, kubelet Ready, nhưng các yêu cầu tạo Deployment bị trả lỗi webhook. Các Pod cũ tiếp tục chạy.

**Phân tích:** Binary skew không nhất thiết có vấn đề. Webhook/CRD có thể không hỗ trợ API representation mới, CA hết hạn, service endpoint lỗi hoặc logic webhook không tương thích field mới.

**Hành động:** Xem admission webhook config, version image, TLS và logs; đối chiếu release notes, migration guide, staging tests và cấu hình `matchPolicy` nếu phù hợp. Không bỏ qua admission hoặc hạ policy trong production khi chưa đánh giá tác động.

### Tình huống D: Cluster managed muốn nhảy 1.35 → 1.37

**Hiện trạng:** Provider chỉ đưa lựa chọn nâng 1.35 → 1.36 ở thời điểm hiện tại; node pool còn dùng add-on cũ.

**Phân tích:** UI provider đang thể hiện lộ trình mà họ hỗ trợ. Việc image Kubernetes 1.37 đã được phát hành không có nghĩa cluster/region/node pool hiện tại được nâng thẳng đến đó.

**Hành động:** Lập chặng 1.35 → 1.36, cập nhật add-on yêu cầu, kiểm chứng rồi mới chọn bước tiếp theo khi provider cho phép. Không cố thay image/control plane bằng công cụ ngoài quy trình managed.

### Tình huống E: Kubectl và nhiều API Server không cùng khoảng

**Hiện trạng:** HA có API Server 1.36 và 1.37. Laptop vận hành dùng kubectl 1.38.

**Phân tích:** Kubectl 1.38 lệch 1 minor so với 1.37 nhưng lệch 2 minor so với 1.36. Nếu LB có thể gửi tới API Server 1.36 thì kubectl 1.38 **không nằm trong khoảng hỗ trợ cho cả cluster mixed version**.

**Hành động:** Dùng kubectl 1.36 hoặc 1.37 trong giai đoạn nâng, kiểm tra version client/server và không giả định một request thành công qua LB chứng minh mọi endpoint đều tương thích.

## 12. Bài tập ứng dụng

### Bài A: Tính giao các khoảng version

Cluster HA có API Server A = 1.37, B = 1.36. Mọi kubelet, kube-proxy và kubectl có thể liên hệ với cả A và B; các controller-manager cũng qua LB.

1. Kubelet 1.33 có hợp lệ không? Kubelet 1.37 có hợp lệ không?
2. Khoảng minor nào phù hợp cho kubelet?
3. Controller-manager 1.37 có hợp lệ không?
4. Kubectl 1.35 và 1.38 có hợp lệ không?

**Đáp án định hướng:** (1) Kubelet 1.33 cũ hơn 1.37 bốn minor nên không; 1.37 mới hơn API Server 1.36 nên không. (2) Giao khoảng là 1.34–1.36. (3) Không, vì có thể gặp API Server 1.36. (4) 1.35 lệch 2 minor với 1.37; 1.38 lệch 2 minor với 1.36; cả hai đều không hợp lệ. Kubectl phù hợp là 1.36 hoặc 1.37.

### Bài B: Sửa kế hoạch nâng cấp

Kế hoạch ban đầu của một nhóm:

```text
1. Nâng toàn bộ worker kubelet từ 1.35 lên 1.37.
2. Nâng API Server từ 1.35 lên 1.37.
3. Nâng controller-manager và scheduler lên 1.37.
```

**Yêu cầu:** Chỉ ra ít nhất ba vấn đề và viết lại thứ tự hợp lệ.

**Đáp án định hướng:** Kubelet 1.37 không được mới hơn API Server 1.35; API Server không được nhảy 1.35 → 1.37; kế hoạch thiếu kiểm tra add-on, backup, PDB và HA. Cần xác minh 1.35 hiện tại, đi 1.35 → 1.36 theo installer, kiểm tra đủ mọi thành phần/trạng thái, rồi 1.36 → 1.37; ở từng chặng điều chỉnh kubelet theo chính sách hiện hành, control plane/worker theo runbook, trước mỗi minor mới kiểm tra không còn node quá cũ.

### Bài C: Điều kiện để nâng node khi PDB hết ngân sách

Deployment có 4 replica mong muốn, PDB `minAvailable: 3`, nhưng hiện chỉ 3 Pod Ready; node chứa một Pod Ready cần bảo trì để nâng kubelet.

**Yêu cầu:** Có thể drain node đó ngay không? Version skew hợp lệ có đủ để bảo đảm upgrade an toàn không?

**Đáp án định hướng:** `disruptionsAllowed` thường bằng 0 vì số Pod khỏe đang đúng ngưỡng, nên Eviction API có thể từ chối; cần kiểm tra `kubectl describe pdb` và tình trạng Pod thiếu Ready. Khôi phục replica/năng lực scheduling trước khi drain. Version skew chỉ xác nhận tương thích phiên bản, không bảo đảm sự sẵn sàng của ứng dụng.

### Bài D: Xây dựng bảng kiểm trước nâng cấp

Một cluster kubeadm có control plane 1.36, 3 API Server, worker pools khác nhau, CNI/CSI của bên thứ ba, cert do kubeadm quản lý và một admission webhook tự phát triển.

**Yêu cầu:** Lập checklist kiểm tra cho `1.36 → 1.37`, gồm inventory, hỗ trợ version, HA, vướng mắc API, data plane, trạng thái trung gian và tiêu chí kết thúc.

**Đáp án định hướng:** Kiểm tra từng API Server và kubelet/kube-proxy version, `kubeadm upgrade plan`, tài liệu version skew, release notes/API deprecation, ma trận CNI/CSI/webhook, etcd quorum/backup/certs, PDB/capacity, wave/canary, điều kiện mixed HA, Pod/Service/PVC metrics và ứng dụng. Mọi phase phải có bước quan sát và tiêu chí dừng/khôi phục.

## 13. Checklist quyết định có được nâng cấp hay không

- [ ] Xác định kiểu cluster và công cụ sở hữu: kubeadm, distribution khác hay managed service.
- [ ] Ghi version/patch của **từng** API Server, scheduler, controller-manager, kubelet, kube-proxy, kubectl và add-on quan trọng.
- [ ] Kiểm tra chính sách version skew theo minor hiện hành; với HA tính **giao các khoảng tương thích** cho mọi endpoint có thể kết nối.
- [ ] Bảo đảm không có kubelet/kube-proxy quá cũ khi API Server tăng thêm một minor.
- [ ] Chọn đường nâng cấp không skip minor, đúng nhánh patch và quy trình được installer/provider hỗ trợ.
- [ ] Đọc release notes, API deprecation và compatibility matrix CNI, CSI, CoreDNS, autoscaler, Ingress/Gateway, admission.
- [ ] Xác nhận backup/snapshot, etcd quorum, LB/API health, chứng chỉ và phương án phục hồi được hỗ trợ.
- [ ] Kiểm tra PDB, số Pod Ready, capacity, topology, volume và lịch drain/nâng node theo wave.
- [ ] Dựng bảng trạng thái trung gian, nêu rõ phiên bản nào được chạy đồng thời và điều kiện chuyển bước.
- [ ] Quan sát API readiness, controller reconciliation, node Ready, kube-proxy/network, storage/DNS và request nghiệp vụ sau mỗi phase.
- [ ] Lưu inventory cuối, so sánh với mục tiêu và chắc chắn mọi thành phần còn lại đều trong khoảng hỗ trợ.

## 14. Tài liệu tham khảo chính thức

- [Kubernetes Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/) — quy tắc tương thích từng thành phần, thứ tự nâng cấp và các ngoại lệ.
- [Upgrading kubeadm clusters](https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-upgrade/) — trình tự nâng cấp cluster bằng kubeadm và điều kiện trước/sau.
- [kubeadm upgrade reference](https://kubernetes.io/docs/reference/setup-tools/kubeadm/kubeadm-upgrade/) — cách sử dụng `plan`, `diff`, `apply` và `node`.
- [Deprecated API Migration Guide](https://kubernetes.io/docs/reference/using-api/deprecation-guide/) — các API version bị loại bỏ và hướng di chuyển.

**Ghi nhớ:** Kiểm tra version skew không chỉ là so sánh bản đầu và bản cuối. Phải kiểm tra **từng thành phần, từng API Server trong HA và từng chặng nâng cấp trung gian**. Lộ trình an toàn còn phải thỏa quy trình của installer/provider, tương thích add-on và API, khả năng duy trì workload khi drain và phương án phục hồi khi control plane hoặc node gặp lỗi.
