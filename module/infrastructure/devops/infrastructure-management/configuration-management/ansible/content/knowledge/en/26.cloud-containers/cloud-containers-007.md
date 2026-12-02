# Áp dụng tài nguyên Kubernetes theo collection hỗ trợ

## 1. Tại sao dùng Ansible để quản lý tài nguyên Kubernetes?

Kubernetes quản lý ứng dụng bằng các tài nguyên khai báo như `Namespace`, `ConfigMap`, `Deployment`, `Service`, `Ingress` và `Secret`. Mỗi tài nguyên có `apiVersion`, `kind`, `metadata` và thường có `spec` mô tả trạng thái mong muốn. Kubernetes liên tục đối chiếu trạng thái thực tế với trạng thái mong muốn để thực hiện các thay đổi tương ứng.

Ansible có thể trở thành lớp điều phối bên ngoài Kubernetes: chuẩn bị cấu hình theo môi trường, lấy bí mật từ hệ thống được phê duyệt, áp dụng manifests, đợi rollout và xác minh kết quả. Với collection **`kubernetes.core`**, ta dùng `kubernetes.core.k8s` để tạo, cập nhật hoặc xóa tài nguyên và `kubernetes.core.k8s_info` để đọc tài nguyên từ API server.

Ví dụ: nhóm DevOps triển khai ứng dụng web `catalog-demo` lên cluster lab, gồm một `ConfigMap`, một `Deployment` hai replicas và một `Service`. Khi thay đổi image, Ansible cập nhật `Deployment`; Kubernetes thực hiện rollout. Ansible tiếp tục kiểm tra readiness trước khi báo thành công. Quá trình này kết hợp inventory, playbook, biến Jinja2, collections và bước kiểm tra trước khi thay đổi, phù hợp mục tiêu của module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`.

Sau bài học, bạn sẽ:

1. Chọn đúng collection và phân biệt `kubernetes.core.k8s`, `kubernetes.core.k8s_info` với các module liên quan.
2. Chuẩn bị Python dependencies, kubeconfig, context và quyền RBAC trên máy chạy Ansible.
3. Viết playbook khai báo manifests ngay trong YAML hoặc đọc manifests từ tệp/Jinja2.
4. So sánh `state: present`, `apply: true`, Server-Side Apply và cách xử lý conflict.
5. Đợi `Deployment` sẵn sàng và xác minh trạng thái thay vì chỉ dựa vào kết quả tạo tài nguyên.
6. Thực hiện kiểm tra an toàn, giới hạn phạm vi và lập phương án rollback khi có sự cố.

> **Phân biệt hai bộ điều khiển:** Ansible gửi trạng thái mong muốn đến Kubernetes API. Kubernetes controllers tiếp tục đối chiếu và điều chỉnh tài nguyên sau khi Ansible kết thúc. Một task `k8s` thành công không nhất thiết nghĩa Pod đã Ready hoặc ứng dụng đáp ứng yêu cầu từ người dùng.

## 2. Collection và module cần sử dụng

`kubernetes.core` là collection dành cho các thao tác Kubernetes trong hệ sinh thái Ansible. Nó **không được bảo đảm có sẵn chỉ vì đã cài `ansible-core`**.

| Module | Mục đích chính | Khi nào chọn? |
| --- | --- | --- |
| `kubernetes.core.k8s` | Tạo, cập nhật, patch hoặc xóa tài nguyên qua Kubernetes API | Áp dụng Deployment, Service, ConfigMap, Namespace, CRD/Custom Resource |
| `kubernetes.core.k8s_info` | Đọc một hoặc nhiều tài nguyên, trả về `resources` | Xác minh namespace, trạng thái Deployment/Pod/Service và điều kiện rollout |
| `kubernetes.core.k8s_json_patch` | Áp dụng thao tác JSON Patch có chỉ định đường dẫn | Thay đổi chính xác một phần của tài nguyên đã tồn tại; cân nhắc field ownership |
| `kubernetes.core.helm` | Quản lý bản phát hành Helm chart | Khi đơn vị triển khai và vòng đời ứng dụng được quản lý bằng Helm |

Ví dụ định danh:

```yaml
- name: Đọc các Deployment trong namespace lab
  kubernetes.core.k8s_info:
    api_version: apps/v1
    kind: Deployment
    namespace: ansible-lab
  register: deployments
```

Tên `kubernetes.core.k8s_info` là **FQCN** (Fully Qualified Collection Name), giúp chỉ rõ module thuộc collection nào. Tài liệu module trên máy controller cho biết các option và phiên bản thực tế đang sử dụng:

```bash
ansible --version
ansible-galaxy collection list
ansible-doc -t module kubernetes.core.k8s
ansible-doc -t module kubernetes.core.k8s_info
```

Không thay module bằng `ansible.builtin.command: kubectl apply ...` chỉ để tránh học API của collection. Gọi CLI đôi khi cần thiết cho tác vụ đặc thù, nhưng dễ bỏ qua các dữ liệu trả về, check mode, quản lý credential và cấu trúc idempotent mà module Ansible cung cấp.

## 3. Sơ đồ đường đi của một lần áp dụng tài nguyên

```mermaid
flowchart TD
    A["Inventory/vars và manifest đã kiểm tra"] --> B["Playbook Ansible trên controller"]
    B --> C["kubernetes.core.k8s"]
    C --> D["Kubernetes Python client"]
    D --> E{"API server + TLS + RBAC + admission"}
    E -->|Bị từ chối| X["Dừng: phân tích quyền/schema/conflict"]
    E -->|Chấp nhận| F["Lưu desired state vào cluster"]
    F --> G["Deployment controller tạo/cập nhật ReplicaSet"]
    G --> H["Scheduler / kubelet tạo Pods"]
    H --> I{"Readiness và rollout đạt?"}
    I -->|Không| J["Điều tra / rollback"]
    I -->|Có| K["k8s_info và kiểm tra xác nhận"]
```

`kubernetes.core.k8s` kết nối trực tiếp đến **Kubernetes API server** qua Python client. Module thường chạy ở controller hoặc execution environment, còn Kubernetes nodes thực hiện workload sau khi API server chấp nhận manifests. Vì vậy, ví dụ trong bài dùng:

```yaml
hosts: localhost
connection: local
gather_facts: false
```

Ta không cần inventory riêng cho từng Kubernetes worker node để tạo một `Deployment`. Inventory/biến của Ansible vẫn hữu ích khi quản lý nhiều **cluster**, **context**, namespace và ứng dụng.

## 4. Chuẩn bị môi trường trên controller

### 4.1. Cài collection và Python dependencies

Trên môi trường thử nghiệm, cài collection:

```bash
ansible-galaxy collection install kubernetes.core
```

Theo tài liệu `kubernetes.core.k8s` hiện hành, Python environment **thực thi module** cần các thư viện như `kubernetes`, `PyYAML` và `jsonpatch`; yêu cầu phiên bản tối thiểu thay đổi theo collection. Ví dụ dùng một virtual environment đã cài `ansible-core`:

```bash
python -m pip install 'kubernetes>=24.2.0' 'PyYAML>=3.11' jsonpatch
python -m pip show kubernetes PyYAML jsonpatch
ansible-doc -t module kubernetes.core.k8s
```

Các mốc dependency trên chỉ minh họa theo tài liệu collection `kubernetes.core` hiện tại; trong hệ thống thực, cần chọn bộ phiên bản **tương thích và đã kiểm thử**, đồng thời pin chúng trong build environment. Một collection có thể yêu cầu Python cao hơn trên bản mới. Nếu chạy bằng Ansible Automation Platform hoặc containerized execution environment, dependencies phải có **trong image chạy module**, không phải cài ngẫu nhiên vào máy chủ Kubernetes.

Một `requirements.yml` của Ansible có thể chỉ định collection:

```yaml
---
collections:
  - name: kubernetes.core
    version: "==6.6.0"  # Ví dụ pin bản đã chọn; xác minh tương thích trước khi dùng
```

Phiên bản trong ví dụ thể hiện cách **cố định bản phát hành**, không phải khuyến nghị dùng 6.6.0 cho mọi môi trường. `requirements.yml` không tự pin toàn bộ thư viện Python; hãy ghi nhận cả phiên bản `ansible-core`, Kubernetes Python client và execution environment.

### 4.2. Kubeconfig, context và xác thực TLS

Kubernetes `kubeconfig` chứa thông tin cluster, server URL, CA, context và cơ chế xác thực. Mỗi **context** chọn một cặp cluster/user cùng namespace mặc định (nếu có). Việc đổi context có thể làm Ansible áp dụng cùng playbook sang **cluster khác**, vì vậy production nên khai báo context rõ ràng.

Ví dụ trong terminal dành cho lab:

```bash
export KUBECONFIG="$HOME/.kube/lab-config"
kubectl --kubeconfig "$KUBECONFIG" config get-contexts
kubectl --kubeconfig "$KUBECONFIG" config current-context
kubectl --kubeconfig "$KUBECONFIG" cluster-info
```

Các lệnh `kubectl` là bước kiểm tra tùy chọn nếu CLI được cài; **modules `kubernetes.core.k8s` và `k8s_info` không yêu cầu phải gọi `kubectl`**. Mẫu chính phía dưới truyền `kubeconfig` và `context` tường minh để tránh phụ thuộc context mặc định.

Kubeconfig có thể chứa token hoặc tham chiếu tới plugin xác thực (ví dụ exec plugin). Hãy bảo vệ quyền đọc, quản lý thời hạn token và không commit kubeconfig chứa bí mật vào Git. Với TLS, dùng CA chính xác và giữ `validate_certs: true`; không vô hiệu hóa kiểm tra chứng chỉ để vượt qua lỗi.

### 4.3. RBAC và namespace lab

Trước khi chạy playbook, đội vận hành chuẩn bị namespace `ansible-lab` và cấp cho danh tính dùng trong kubeconfig quyền phù hợp. Ví dụ tạo namespace **một lần** bằng người có quyền quản trị cluster:

```bash
kubectl --context lab-k8s create namespace ansible-lab
```

Đây là bước bootstrap giả định; nếu namespace đã tồn tại thì không cần tạo lại. Với production, namespace thường được quản lý bằng quy trình GitOps/platform riêng, có phê duyệt và kiểm soát chính sách.

Ứng dụng ví dụ cần các quyền `get`, `list`, `watch`, `create`, `patch` và `update` trên `deployments`, `services`, `configmaps` trong namespace đó. Tránh cấp `cluster-admin` chỉ vì playbook chạy dễ hơn. Nếu cần tạo `Namespace`, `ClusterRole`, CRD hoặc tài nguyên phạm vi cluster, phải đánh giá và cấp thêm quyền **riêng cho thao tác đó**.

Để kiểm tra quyền RBAC cho danh tính hiện tại (chỉ đọc):

```bash
kubectl --context lab-k8s -n ansible-lab auth can-i create deployments.apps
kubectl --context lab-k8s -n ansible-lab auth can-i patch deployments.apps
kubectl --context lab-k8s -n ansible-lab auth can-i get services
```

Nếu dùng `ServiceAccount` trong CI, hãy ràng buộc `Role`/`RoleBinding` vào namespace cần quản lý. Tài khoản trong kubeconfig phải đúng chủ thể được cấp quyền; không giả định service account của Pod chạy ứng dụng cũng là tài khoản dùng để triển khai.

## 5. Phân biệt các trường trong manifest Kubernetes

Một tài nguyên thường có cấu trúc:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-demo
  namespace: ansible-lab
  labels:
    app: catalog-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-demo
  template:
    metadata:
      labels:
        app: catalog-demo
    spec:
      containers:
        - name: web
          image: nginx:1.27.5
          ports:
            - name: http
              containerPort: 80
```

| Trường | Vai trò | Chú ý |
| --- | --- | --- |
| `apiVersion` | Phiên bản API cho tài nguyên | `Deployment` thường dùng `apps/v1`; không nhầm với phiên bản image |
| `kind` | Loại tài nguyên | `Deployment`, `Service`, `ConfigMap`, `Secret`... |
| `metadata.name` | Tên tài nguyên trong phạm vi áp dụng | Kết hợp với `kind`, API group và namespace để định danh |
| `metadata.namespace` | Namespace của tài nguyên namespaced | `Namespace`, `ClusterRole` và nhiều tài nguyên khác là cluster-scoped, không có trường namespace tương ứng |
| `metadata.labels` | Gắn nhãn để chọn/lọc tài nguyên | Các `selector` và labels của Pod template phải nhất quán |
| `spec` | Trạng thái mong muốn do người vận hành khai báo | Controller cập nhật `status` khi xử lý |
| `status` | Trạng thái quan sát được do Kubernetes trả về | Thường **không** viết `status` trong manifest apply |

Đối với một `Deployment`, `spec.selector.matchLabels` phải khớp với labels của `spec.template.metadata.labels`. Sau khi tạo, nhiều trường selector có giới hạn thay đổi; sửa nhầm có thể làm API từ chối hoặc yêu cầu tạo tài nguyên mới.

Nên đặt tên và namespace có chủ đích, ví dụ `catalog-demo` trong `ansible-lab`. Không dùng cùng một biến namespace chung cho mọi play nếu có nguy cơ triển khai nhầm staging và production.

## 6. Playbook hoàn chỉnh: tạo ConfigMap, Deployment và Service

Ví dụ sử dụng **cluster lab** đã có namespace `ansible-lab` và một kubeconfig có context `lab-k8s`. Ứng dụng minh họa là NGINX trả về trang mặc định qua HTTP/80. Image tag chỉ phục vụ lab; production nên pin image bằng **digest** đã được kiểm chứng và xác nhận khả năng tương thích.

Tạo playbook `deploy-catalog.yml` như sau:

```yaml
---
- name: Áp dụng tài nguyên Kubernetes cho catalog-demo
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    cluster_kubeconfig: "{{ lookup('ansible.builtin.env', 'KUBECONFIG') }}"
    cluster_context: lab-k8s
    target_namespace: ansible-lab
    app_name: catalog-demo
    app_image: "nginx:1.27.5"
    app_replicas: 2

  pre_tasks:
    - name: Bắt buộc chỉ rõ kubeconfig và context của lab
      ansible.builtin.assert:
        that:
          - cluster_kubeconfig | length > 0
          - cluster_context == 'lab-k8s'
          - target_namespace == 'ansible-lab'
          - app_replicas | int > 0
        fail_msg: "Phải chọn kubeconfig, context và namespace lab hợp lệ"

    - name: Kiểm tra file kubeconfig trên máy chạy Ansible
      ansible.builtin.stat:
        path: "{{ cluster_kubeconfig }}"
      register: kubeconfig_file

    - name: Không tiếp tục nếu kubeconfig không tồn tại
      ansible.builtin.assert:
        that:
          - kubeconfig_file.stat.isreg | default(false)
        fail_msg: "Kubeconfig không tồn tại hoặc không phải file"

  tasks:
    - name: Tạo hoặc cập nhật ConfigMap không chứa bí mật
      kubernetes.core.k8s:
        kubeconfig: "{{ cluster_kubeconfig }}"
        context: "{{ cluster_context }}"
        validate_certs: true
        state: present
        apply: true
        server_side_apply:
          field_manager: ansible-catalog-lab
          force_conflicts: false
        definition:
          apiVersion: v1
          kind: ConfigMap
          metadata:
            name: "{{ app_name }}-config"
            namespace: "{{ target_namespace }}"
            labels:
              app: "{{ app_name }}"
          data:
            LOG_LEVEL: info
            FEATURE_FLAG: "false"

    - name: Tạo hoặc cập nhật Deployment và đợi rollout
      kubernetes.core.k8s:
        kubeconfig: "{{ cluster_kubeconfig }}"
        context: "{{ cluster_context }}"
        validate_certs: true
        state: present
        apply: true
        server_side_apply:
          field_manager: ansible-catalog-lab
          force_conflicts: false
        wait: true
        wait_timeout: 180
        wait_sleep: 5
        definition:
          apiVersion: apps/v1
          kind: Deployment
          metadata:
            name: "{{ app_name }}"
            namespace: "{{ target_namespace }}"
            labels:
              app: "{{ app_name }}"
          spec:
            replicas: "{{ app_replicas | int }}"
            strategy:
              type: RollingUpdate
              rollingUpdate:
                maxSurge: 1
                maxUnavailable: 0
            selector:
              matchLabels:
                app: "{{ app_name }}"
            template:
              metadata:
                labels:
                  app: "{{ app_name }}"
              spec:
                containers:
                  - name: web
                    image: "{{ app_image }}"
                    imagePullPolicy: IfNotPresent
                    ports:
                      - name: http
                        containerPort: 80
                    readinessProbe:
                      httpGet:
                        path: /
                        port: http
                      initialDelaySeconds: 2
                      periodSeconds: 5
                    resources:
                      requests:
                        cpu: 50m
                        memory: 64Mi
                      limits:
                        cpu: 250m
                        memory: 128Mi

    - name: Tạo hoặc cập nhật Service cho Deployment
      kubernetes.core.k8s:
        kubeconfig: "{{ cluster_kubeconfig }}"
        context: "{{ cluster_context }}"
        validate_certs: true
        state: present
        apply: true
        server_side_apply:
          field_manager: ansible-catalog-lab
          force_conflicts: false
        definition:
          apiVersion: v1
          kind: Service
          metadata:
            name: "{{ app_name }}"
            namespace: "{{ target_namespace }}"
          spec:
            type: ClusterIP
            selector:
              app: "{{ app_name }}"
            ports:
              - name: http
                port: 80
                targetPort: http

    - name: Đọc lại Deployment sau khi áp dụng
      kubernetes.core.k8s_info:
        kubeconfig: "{{ cluster_kubeconfig }}"
        context: "{{ cluster_context }}"
        validate_certs: true
        api_version: apps/v1
        kind: Deployment
        name: "{{ app_name }}"
        namespace: "{{ target_namespace }}"
      register: deployed_app

    - name: Xác nhận có đúng một Deployment
      ansible.builtin.assert:
        that:
          - deployed_app.resources | length == 1
        fail_msg: "Không tìm thấy Deployment được yêu cầu"

    - name: Kiểm tra generation và số replica sẵn sàng
      ansible.builtin.assert:
        that:
          - >-
            deployed_app.resources[0].status.observedGeneration | default(0) | int
            >= deployed_app.resources[0].metadata.generation | int
          - >-
            deployed_app.resources[0].status.availableReplicas | default(0) | int
            >= app_replicas | int
        fail_msg: "Deployment chưa sẵn sàng theo generation và replicas"

    - name: Ghi nhận kết quả kiểm tra không nhạy cảm
      ansible.builtin.debug:
        msg: >-
          Deployment {{ app_name }} trên {{ cluster_context }}/{{ target_namespace }}
          có {{ deployed_app.resources[0].status.availableReplicas | default(0) }}
          available replicas
```

**Giả định của playbook:** Namespace đã tồn tại; kubeconfig là **một file** được chọn tường minh; context thực sự trỏ tới cluster lab; Ansible identity được cấp quyền trong namespace. Controller có thể kết nối API server và tải image từ registry phù hợp với chính sách cluster.

### 6.1. Diễn giải luồng triển khai

1. **Preflight:** kiểm tra đường dẫn kubeconfig, context và namespace dự kiến. Dừng nếu thiếu điều kiện cơ bản.
2. **ConfigMap:** tạo hoặc cập nhật dữ liệu cấu hình không nhạy cảm. Trong ví dụ, NGINX không đọc `LOG_LEVEL` hay `FEATURE_FLAG`; ConfigMap chỉ minh họa loại tài nguyên, không tuyên bố nó đã cấu hình NGINX.
3. **Deployment:** khai báo 2 replicas, probes và giới hạn tài nguyên. `wait: true` giúp chờ Deployment đạt trạng thái mà module nhận biết được, trong giới hạn `wait_timeout`.
4. **Service:** tạo ClusterIP Service, chọn Pods bằng label `app: catalog-demo`. Nó chỉ truy cập được từ mạng cluster hoặc đường kết nối đã được cấu hình thích hợp.
5. **Xác minh:** đọc lại tài nguyên bằng `k8s_info`, xác nhận `observedGeneration` và `availableReplicas`, thay vì chỉ dựa vào việc API đã nhận manifest.

Mỗi lần áp dụng, Kubernetes controllers có thể vẫn đang xử lý, hoặc admission controller có thể thay đổi manifest theo chính sách. Vì vậy cần xem `status`, Events, logs và kiểm tra end-to-end nếu dùng cho production.

**Điểm đặc biệt của `Deployment`:** `maxUnavailable: 0` cố gắng giữ replicas sẵn sàng khi rollout, nhưng không bảo đảm zero downtime nếu cluster hết tài nguyên, image lỗi, readinessProbe sai hoặc phụ thuộc bên ngoài gặp sự cố.

## 7. Chạy thử và quan sát kết quả

Từ máy điều khiển có Ansible và quyền tới cluster lab:

```bash
export KUBECONFIG="$HOME/.kube/lab-config"

# Kiểm tra cú pháp trước khi gọi Kubernetes API.
ansible-playbook deploy-catalog.yml --syntax-check

# Xem phạm vi host Ansible sẽ chạy (localhost).
ansible-playbook deploy-catalog.yml --list-hosts

# Thử check/diff ở mức các module hỗ trợ.
ansible-playbook deploy-catalog.yml --check --diff

# Áp dụng vào cluster lab sau khi đã xác nhận context và quyền.
ansible-playbook deploy-catalog.yml

# Đọc lại trạng thái qua Kubernetes CLI nếu đã cài kubectl.
kubectl --context lab-k8s -n ansible-lab get deployments,services,configmaps
kubectl --context lab-k8s -n ansible-lab rollout status deployment/catalog-demo
```

**Không nhầm `--syntax-check` với kiểm tra quyền truy cập**: cú pháp hợp lệ không chứng minh API server có thể kết nối, chứng chỉ tin cậy, namespace tồn tại hoặc RBAC cho phép tạo tài nguyên.

**Không xem `--check --diff` là mô phỏng đầy đủ rollout**: module có hỗ trợ check mode, nhưng môi trường check không thực sự tạo Deployment/Pods để đánh giá readiness như khi chạy thật. Một số bước đọc lại tài nguyên sẽ thấy dữ liệu cũ hoặc trống; playbook ví dụ có thể thất bại tại assertion trong check mode khi resource chưa tồn tại. Với nhu cầu preview, có thể chạy riêng các task `k8s` trong check mode và bỏ qua bước xác nhận hậu triển khai bằng tags hoặc một play kiểm tra riêng. Chỉ chạy thực tế trên cluster staging/lab mới chứng minh đường deploy và health checks hoạt động.

### Tại sao không kiểm tra bằng HTTP Service từ localhost?

`Service` loại `ClusterIP` thường chỉ định tuyến được **bên trong mạng cluster**. Trên controller bên ngoài, URL `http://catalog-demo.ansible-lab.svc.cluster.local` có thể không phân giải được DNS hoặc không truy cập được, dù ứng dụng đang chạy ổn. Kiểm tra HTTP end-to-end phải xuất phát từ **một Pod phù hợp bên trong cluster**, từ Ingress/gateway hoặc từ mạng đã được mở hợp lệ; không cố gắng gọi ClusterIP từ máy bất kỳ rồi kết luận Deployment lỗi.

## 8. `state: present`, `apply: true`, patch và Server-Side Apply

Đây là phần quyết định liệu playbook chỉ “chạy được” hay còn giúp trạng thái ổn định, có khả năng kiểm soát drift.

| Cách gọi | Ý nghĩa chính | Điểm cần chú ý |
| --- | --- | --- |
| `state: present`, không đặt `apply` | Tạo tài nguyên nếu thiếu, cập nhật/patch khi thuộc tính được khai báo khác hiện trạng | Việc patch, defaults và lựa chọn kiểu merge ảnh hưởng hành vi |
| `state: present`, `apply: true` | Apply theo mô tả mong muốn, so sánh với trạng thái đã khai báo trước đó | Chế độ apply mặc định ở client; phải quản lý rõ các fields mình sở hữu |
| `apply: true` + `server_side_apply` | Kubernetes API server quản lý quyền sở hữu fields theo `field_manager` | Có thể gặp conflict nếu công cụ khác quản lý cùng field |
| `state: patched` | Patch tài nguyên **nếu nó đã tồn tại** | Nếu tài nguyên không tồn tại, module có thể bỏ qua mà không coi là lỗi |
| `state: absent` | Xóa tài nguyên được định danh | Dễ ảnh hưởng workload; luôn ghi rõ kind, name, namespace và quy trình phê duyệt |
| `force: true` với `state: present` | Thay thế resource trong trường hợp cần thiết | Có thể gây thay đổi lớn; không thay cho xử lý conflict bằng kế hoạch rõ ràng |

`apply` và `merge_type` không được dùng cùng nhau. Với `server_side_apply`, **bắt buộc** đặt `apply: true` để lựa chọn server-side có hiệu lực.

### 8.1. Ví dụ Server-Side Apply (SSA) riêng lẻ

```yaml
- name: Apply ConfigMap bằng Server-Side Apply
  kubernetes.core.k8s:
    kubeconfig: "{{ cluster_kubeconfig }}"
    context: "{{ cluster_context }}"
    state: present
    apply: true
    server_side_apply:
      field_manager: ansible-catalog-lab
      force_conflicts: false
    definition:
      apiVersion: v1
      kind: ConfigMap
      metadata:
        name: catalog-demo-config
        namespace: ansible-lab
      data:
        LOG_LEVEL: info
```

`field_manager` là tên ổn định để Kubernetes ghi nhận **ai quản lý trường nào**. Nên dùng một tên nhất quán theo ứng dụng hoặc controller, tránh đổi ngẫu nhiên qua mỗi pipeline. Nếu một field đã được manager khác sở hữu và Ansible định thay đổi nó, API có thể trả lỗi conflict.

Giá trị `force_conflicts: false` giúp phát hiện xung đột để điều tra. Không vội đổi thành `true` vì tùy chọn này có thể buộc ghi đè quyền sở hữu field của công cụ khác (ví dụ một GitOps controller). Trước khi đổi, cần xác định hệ thống nào có trách nhiệm quản lý tài nguyên và phối hợp chuyển ownership.

### 8.2. Các tình huống dẫn đến drift

- Pipeline Ansible đặt `spec.replicas: 2`, nhưng HPA hoặc hệ thống khác thay đổi `replicas`. Nếu Ansible tiếp tục quản lý field này, có thể xảy ra giằng co hoặc conflict; khi HPA chịu trách nhiệm scale, cân nhắc bỏ `replicas` khỏi manifest do Ansible quản lý hoặc thay đổi ownership có kế hoạch.
- Một quản trị viên dùng `kubectl edit` để sửa trực tiếp image, trong khi Git/playbook vẫn chỉ định image cũ. Lần apply kế tiếp có thể phục hồi image cũ hoặc báo conflict, tùy cơ chế apply/field ownership.
- Một admission webhook thêm labels, annotations hoặc sidecars. Không nên tự động loại bỏ các fields này nếu chúng thuộc trách nhiệm của controller khác.

Với production, cần quyết định **một nguồn sự thật** cho mỗi nhóm fields, ghi rõ quyền quản lý và kiểm tra thay đổi qua Git/CI. Nếu dùng GitOps như Argo CD hoặc Flux, phải tránh để Ansible và GitOps cùng áp đặt manifest giống nhau nhưng giá trị khác nhau.

## 9. Tách manifests ra tệp và sử dụng Jinja2

Khi ứng dụng có nhiều tài nguyên, để toàn bộ `definition` trong một playbook dài sẽ khó bảo trì. Module `kubernetes.core.k8s` hỗ trợ `src`, `definition`/`resource_definition` và `template`.

| Cách cung cấp manifest | Nên dùng khi | Lưu ý |
| --- | --- | --- |
| `definition:` với dict YAML trong playbook | Manifest ngắn, bài học hoặc tài nguyên cần xây từ vars | Dễ đọc nhưng playbook nhanh dài khi có nhiều objects |
| `src: /path/to/file.yml` | Manifest đã có trên filesystem nơi module thực thi | `src` đọc từ máy **thực thi module**; với `hosts: localhost` là controller |
| `definition: "{{ lookup('file', ...) | from_yaml }}"` | Muốn đọc file trên controller qua lookup | Phù hợp khi task có thể chạy từ host khác; file lookup chạy trên controller |
| `template: path/to/resource.yml.j2` | Manifest cần thay các giá trị theo biến Jinja2 | Template phải nằm trên controller; bảo vệ giá trị nhạy cảm |
| `definition: "{{ lookup('file', ...) | from_yaml_all | list }}"` | Một file chứa nhiều tài nguyên YAML với dấu `---` | Cần kiểm soát thứ tự đối với Namespace/CRD trước dependent resources |

Ví dụ cấu trúc dự án:

```text
k8s-ansible/
├── deploy.yml
├── inventories/
│   ├── staging/
│   │   └── group_vars/
│   │       └── all.yml
│   └── production/
│       └── group_vars/
│           └── all.yml
└── manifests/
    ├── deployment.yml.j2
    ├── service.yml
    └── configmap.yml
```

Ví dụ task để áp dụng file template:

```yaml
- name: Áp dụng Deployment từ manifest Jinja2 trên controller
  kubernetes.core.k8s:
    kubeconfig: "{{ cluster_kubeconfig }}"
    context: "{{ cluster_context }}"
    state: present
    apply: true
    template: manifests/deployment.yml.j2
    wait: true
    wait_timeout: 180
```

Trong `manifests/deployment.yml.j2` có thể dùng các biến `{{ app_image }}`, `{{ app_name }}` và `{{ target_namespace }}`. Khi biến chứa cấu trúc YAML phức tạp, hãy cân nhắc filters `to_nice_yaml`, `to_json` hoặc truyền dictionary qua `definition` để tránh sinh YAML sai hoặc vô tình biến chuỗi thành kiểu dữ liệu khác.

**Lưu ý về tệp nhiều tài nguyên:** Kubernetes CRD cần được đăng ký và API discovery nhận biết trước khi áp dụng Custom Resource thuộc CRD đó. Không giả định cùng một lần apply đa tài nguyên sẽ tự động xử lý mọi phụ thuộc bất kể thứ tự. Hãy áp dụng CRD, kiểm tra `Established`, rồi áp dụng Custom Resources ở bước tiếp theo.

## 10. Đọc và lọc tài nguyên với `kubernetes.core.k8s_info`

`k8s_info` dùng các tham số như `api_version`, `kind`, `name`, `namespace` và `label_selectors` để truy vấn API server.

### 10.1. Đọc Deployment theo tên

```yaml
- name: Đọc Deployment cụ thể
  kubernetes.core.k8s_info:
    kubeconfig: "{{ cluster_kubeconfig }}"
    context: "{{ cluster_context }}"
    api_version: apps/v1
    kind: Deployment
    name: catalog-demo
    namespace: ansible-lab
  register: deployment_info

- name: Kiểm tra Deployment tồn tại
  ansible.builtin.assert:
    that:
      - deployment_info.resources | length == 1
```

Kết quả `resources` là **danh sách**, kể cả khi đã chỉ định `name`. Vì vậy, cần kiểm tra số phần tử trước khi truy cập `resources[0]`. Một kết quả rỗng không tương đương “Deployment đã Ready”.

### 10.2. Lọc Pods theo label

```yaml
- name: Liệt kê Pods của ứng dụng
  kubernetes.core.k8s_info:
    kubeconfig: "{{ cluster_kubeconfig }}"
    context: "{{ cluster_context }}"
    api_version: v1
    kind: Pod
    namespace: ansible-lab
    label_selectors:
      - app=catalog-demo
  register: app_pods

- name: Hiển thị số Pods được chọn
  ansible.builtin.debug:
    msg: "Tìm thấy {{ app_pods.resources | length }} Pods"
```

Khi rollout, có thể tồn tại cả Pods cũ, Pods mới và Pods đang terminating; không nên chỉ đếm `Pods` để kết luận tất cả replicas của phiên bản mới đã sẵn sàng. Nên dựa vào `Deployment.status`, rollout conditions và, nếu cần, kiểm tra image của Pods cụ thể.

### 10.3. Đợi trạng thái cụ thể

`k8s` và `k8s_info` hỗ trợ tùy chọn `wait` cho một số loại tài nguyên. Ví dụ:

```yaml
- name: Chờ Deployment đạt trạng thái mong muốn
  kubernetes.core.k8s_info:
    kubeconfig: "{{ cluster_kubeconfig }}"
    context: "{{ cluster_context }}"
    api_version: apps/v1
    kind: Deployment
    name: catalog-demo
    namespace: ansible-lab
    wait: true
    wait_timeout: 180
    wait_sleep: 5
  register: rollout_info
```

Theo tài liệu collection, `wait: true` có cơ chế chờ tích hợp cho những kind như `Deployment`, `DaemonSet`, `Pod` ở `state: present` và cho nhiều trường hợp xóa; các kinds khác có thể trả về ngay nếu không khai báo `wait_condition` phù hợp. Không xem `wait: true` là “đợi mọi tài nguyên Kubernetes đều được ứng dụng sẵn sàng”.

Khi quan tâm một condition cụ thể (ví dụ Pod `Ready`), tham số `wait_condition` chỉ hoạt động nếu bật `wait`:

```yaml
- name: Chờ Pod trong lab đạt condition Ready
  kubernetes.core.k8s_info:
    kubeconfig: "{{ cluster_kubeconfig }}"
    context: "{{ cluster_context }}"
    kind: Pod
    namespace: ansible-lab
    name: example-pod
    wait: true
    wait_condition:
      type: Ready
      status: "True"
    wait_timeout: 180
```

Ví dụ `example-pod` là Pod giả định: chỉ sử dụng khi đã biết tên Pod cụ thể. Không nên hardcode tên Pod do Deployment tạo ra trong production, vì tên có thể thay đổi ở lần rollout tiếp theo.

## 11. Tổ chức nhiều cluster và môi trường

Ansible inventory không phải inventory các worker nodes trong ví dụ này; nó là một cách tổ chức **cluster targets** và biến triển khai. Cách đơn giản nhất là một playbook chạy trên localhost nhưng nhận giá trị context và namespace từ file vars được kiểm duyệt.

| Môi trường | Kubeconfig | Context | Namespace | Replicas |
| --- | --- | --- | --- | ---: |
| Lab | kubeconfig của lab | `lab-k8s` | `ansible-lab` | 2 |
| Staging | kubeconfig riêng staging | `staging-k8s` | `catalog-staging` | 2 |
| Production | kubeconfig riêng production | `prod-k8s` | `catalog-prod` | 4 |

Đây là các tên **minh họa**, không phải cluster có thật. Trong production, không nên cho phép job tự chọn context bằng giá trị tùy ý không qua kiểm soát. Nên quản lý mapping giữa môi trường, kubeconfig, context, namespace và danh tính RBAC ở một nơi được review.

Ví dụ một lớp biến:

```yaml
# Giá trị được truyền theo môi trường khi chạy playbook
cluster_context: staging-k8s
target_namespace: catalog-staging
app_replicas: 2
app_image: "registry.example.invalid/catalog@sha256:<digest-da-xac-minh>"
```

`<digest-da-xac-minh>` là placeholder **không phải image reference có thể dùng ngay**. Khi triển khai thực tế, thay bằng digest SHA-256 đầy đủ được pipeline build và kiểm tra. Pin image theo digest giúp chỉ tới cùng nội dung dù tag trên registry có thể thay đổi.

Nếu có nhiều namespaces hoặc clusters trong một lần chạy, có thể dùng `loop` qua danh sách được quản trị, nhưng tuyệt đối không xem `loop` tự cấp quyền hoặc tự giới hạn mức ảnh hưởng. Các tác vụ xóa, sửa RBAC, Secret và cluster-scoped resources nên tách quy trình và có điều kiện phê duyệt riêng.

## 12. Kiểm tra an toàn và rollback

### 12.1. Ba vòng xác minh

| Vòng | Ví dụ | Chứng minh điều gì? |
| --- | --- | --- |
| Trước khi apply | `ansible-playbook --syntax-check`, review manifests, kiểm tra kubeconfig/context, RBAC | Cấu trúc và phạm vi khai báo có vẻ phù hợp; chưa chứng minh rollout |
| Sau khi API chấp nhận | `kubernetes.core.k8s` trả kết quả; `k8s_info` đọc lại `metadata`/`spec` | Resource đã tồn tại và API trả trạng thái; chưa chắc ứng dụng phục vụ được |
| Sau khi workload chạy | `wait: true`, kiểm tra `availableReplicas`, Pod conditions, kiểm tra HTTP từ đường mạng đúng, metric lỗi/latency | Workload đã sẵn sàng theo các tiêu chí đo được, trong giới hạn probe và phép thử |

Readiness probe chỉ chứng minh endpoint được thiết kế để đáp ứng tiêu chí sẵn sàng; nó có thể chưa kiểm tra toàn bộ phụ thuộc và đường đi qua Ingress. Với ứng dụng quan trọng, nên thêm smoke test từ điểm truy cập thực, kiểm tra resource limits và giám sát sau rollout.

### 12.2. Khi bản mới không sẵn sàng

Giả sử vừa đổi `app_image` sang phiên bản lỗi. Một hướng rollback rõ ràng là **khôi phục manifest phiên bản đã kiểm thử** (image digest cũ và các biến tương ứng), sau đó chạy lại `k8s` với trạng thái mong muốn cũ và chờ Deployment trở lại khỏe. Ví dụ dưới đây yêu cầu tệp `manifests/deployment-previous.yml` đã được lưu và phê duyệt trước đó trong kho release; nội dung phải là **manifest Deployment đầy đủ**, gồm cả `selector`, Pod template, readiness probe và cấu hình quan trọng:

```yaml
- name: Đưa Deployment trở lại image đã phê duyệt
  kubernetes.core.k8s:
    kubeconfig: "{{ cluster_kubeconfig }}"
    context: "{{ cluster_context }}"
    state: present
    apply: true
    server_side_apply:
      field_manager: ansible-catalog-lab
      force_conflicts: false
    wait: true
    wait_timeout: 180
    definition: >-
      {{ lookup('ansible.builtin.file',
                'manifests/deployment-previous.yml') | from_yaml }}
```

**Lưu ý quan trọng:** File minh họa `manifests/deployment-previous.yml` phải có sẵn trên controller và trỏ đúng context/namespace mục tiêu. Với Server-Side Apply, manifest rollback cần tôn trọng field ownership và những trường do manager đó sở hữu. Nếu chỉ apply một phần spec rồi bỏ các fields từng được manager sở hữu, API có thể xóa hoặc đặt lại defaults cho các fields bị bỏ. **Để rollback production đáng tin cậy, hãy dùng manifest hoàn chỉnh đã duyệt của phiên bản trước**, không suy đoán rằng patch rút gọn luôn an toàn với mọi deployment. Ngoài image, rollback có thể liên quan ConfigMap, Secret, CRD, schema database và sự tương thích giữa các phiên bản đang cùng chạy.

Nếu rollout dùng Helm, nên quản lý rollback theo revision Helm và module/quy trình tương ứng, không đồng thời áp lại một phần tài nguyên Helm bằng Ansible mà chưa thống nhất nguồn quản lý.

### 12.3. Xóa tài nguyên cụ thể

Trong một lab đã được xác nhận không còn sử dụng tài nguyên:

```yaml
- name: Xóa ConfigMap demo đã chọn rõ tên
  kubernetes.core.k8s:
    kubeconfig: "{{ cluster_kubeconfig }}"
    context: "{{ cluster_context }}"
    state: absent
    api_version: v1
    kind: ConfigMap
    name: catalog-demo-config
    namespace: ansible-lab
```

Không chạy tác vụ xóa trên production chỉ vì muốn “dọn sạch”. Việc xóa ConfigMap/Secret/Service/Deployment có thể làm ứng dụng lỗi hoặc mất khả năng phục hồi. Tránh `delete_all: true` khi chưa có yêu cầu rất rõ, và luôn xác nhận context, namespace, kind, name trước khi xóa.

## 13. Bảo mật khi Ansible truy cập Kubernetes

- **Kubeconfig và token:** giữ trong kho bí mật hoặc đường dẫn được kiểm soát; áp dụng quyền tối thiểu, tránh in nội dung file và không commit token vào Git.
- **RBAC:** dùng Role/RoleBinding giới hạn namespace và các động từ API cần thiết. Tách tài khoản triển khai ứng dụng khỏi tài khoản tạo CRD/RBAC tài nguyên cluster.
- **TLS:** xác thực chứng chỉ API server qua CA phù hợp. Không dùng `validate_certs: false` để né cảnh báo trong production.
- **Secret:** trường `data` trong Kubernetes Secret chỉ dùng mã hóa Base64, **không phải mã hóa bảo mật**. Kết hợp Ansible Vault/secret manager khi lưu manifest, bảo vệ Secret trong cluster bằng quyền RBAC và cơ chế mã hóa ở trạng thái lưu trữ nếu được yêu cầu.
- **`no_log`:** dùng cho các task có thể lộ token hoặc secret qua tham số/kết quả. Tránh `debug: var=...` đối với tài nguyên Secret hoặc dữ liệu có annotations nhạy cảm.
- **Truy cập từ CI:** pin versions của `kubernetes.core` và dependencies, sử dụng execution environment được kiểm soát, gắn danh tính theo môi trường và lưu audit trail cho mỗi lần apply.
- **Admission policies:** Pod Security Admission, policy engines, quota và webhooks có thể từ chối hoặc thay đổi manifest. Khi API báo lỗi, điều tra policy trước khi tăng quyền hoặc vô hiệu hóa cơ chế kiểm soát.

Một playbook có thể chạy thành công trên lab nhưng thất bại ở production do khác API versions, resources quota, storage class, registry access hoặc RBAC. Đây là đặc tính của môi trường, không nên sửa bằng cách cấp `cluster-admin` cho mọi pipeline.

## 14. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `couldn't resolve module/action 'kubernetes.core.k8s'` | Thiếu collection hoặc dùng execution environment không đúng | Kiểm tra `ansible-galaxy collection list`, `ansible-doc` và image đang chạy |
| `No module named 'kubernetes'` hoặc `jsonpatch` | Thiếu thư viện Python trong interpreter thực thi module | Xác nhận Python interpreter và pip dependencies trong controller/execution environment |
| Không tìm thấy kubeconfig hoặc context | Sai đường dẫn, thiếu `KUBECONFIG`, context bị đổi tên | Kiểm tra path, `kubectl config get-contexts`, tham số `context` tường minh |
| TLS certificate verify failed | Thiếu CA, sai hostname, chứng chỉ hết hạn | Sửa CA chain/kubeconfig, giữ `validate_certs: true` |
| HTTP 401 Unauthorized | Token sai/hết hạn hoặc cơ chế auth không hoạt động | Làm mới credential, kiểm tra exec auth plugin và quyền đọc secret |
| HTTP 403 Forbidden | RBAC không cho phép động từ/kind/namespace | `kubectl auth can-i` với đúng danh tính, bổ sung quyền nhỏ nhất |
| HTTP 404 / no matches for kind | Namespace thiếu, `apiVersion`/`kind` sai, CRD chưa được đăng ký | Kiểm tra API discovery, namespace và thứ tự CRD trước Custom Resource |
| HTTP 409 conflict khi SSA | Field do manager khác sở hữu | Xem `managedFields` và nguồn điều khiển; thống nhất ownership thay vì ép conflict |
| HTTP 422 Unprocessable Entity | Manifest không hợp lệ, selector sai, field immutable hoặc schema không hợp lệ | Kiểm tra thông báo API, sửa schema và thử trên lab |
| Pod `ImagePullBackOff` | Registry sai, image không tồn tại hoặc thiếu imagePullSecret | Xem Pod events, xác minh digest và credential registry |
| Pod `CrashLoopBackOff` | Container liên tục lỗi, command/config sai | Xem logs và events; kiểm tra ConfigMap, Secrets, probe |
| Deployment đợi `wait_timeout` rồi fail | Readiness không đạt, thiếu CPU/memory, PVC pending, quota/affinity | Xem Deployment conditions, events, ReplicaSet và Pods |
| `changed` liên tục qua các lần chạy | Manifest chồng chéo với HPA/GitOps, defaults hoặc mutable fields | Xem field manager, trạng thái live, loại trừ fields do controller khác sở hữu |
| `--check` báo lỗi assertion dù chưa apply | Resource chưa tồn tại nên các task hậu kiểm tra nhận kết quả rỗng | Tách bước preview khỏi bước xác minh sau deploy; chạy staging thật |

Khi điều tra, theo trình tự: **đúng cluster/context → đúng namespace và RBAC → API version/kind → trạng thái resource → Pod/ReplicaSet/events → mạng/Ingress và health check**. Thu thập log một cách có chọn lọc để tránh lộ Secret.

## 15. Bài tập thực hành

### Bài tập 1 — Phân biệt loại module

Cho ba yêu cầu: tạo Deployment mới, đọc Service đã tồn tại, thay chính xác một giá trị trong JSON path của ConfigMap. Hãy chọn lần lượt `kubernetes.core.k8s`, `kubernetes.core.k8s_info` hoặc `kubernetes.core.k8s_json_patch`, giải thích lợi ích của mỗi lựa chọn.

### Bài tập 2 — Chạy trên cluster lab

Chuẩn bị namespace `ansible-lab` bằng tài khoản được phép, cấu hình kubeconfig riêng của lab, kiểm tra RBAC, sau đó chạy `deploy-catalog.yml`. Ghi nhận context và tên tài nguyên được tạo, rồi dùng `k8s_info` xác minh `availableReplicas` và `observedGeneration`. Không chạy trên production.

### Bài tập 3 — Kiểm tra idempotence và drift

Chạy lại playbook khi không đổi manifest, quan sát trạng thái `changed`. Sau đó, trong một lab cô lập, thay image bằng phiên bản khác và xem cách Kubernetes rollout. Thử tạo xung đột sở hữu field với một manager riêng có kiểm soát để quan sát lỗi SSA; **không** dùng `force_conflicts: true` làm biện pháp mặc định.

### Bài tập 4 — Readiness thất bại

Trong lab, chỉ định một image bị lỗi hoặc readiness path không tồn tại. Quan sát `wait: true` với `wait_timeout`, dùng `k8s_info` và Events để xác định nguyên nhân. Khôi phục manifest được phê duyệt trước đó và xác minh readiness.

### Bài tập 5 — Chuyển từ YAML inline sang file

Tách Deployment ra `manifests/deployment.yml.j2`, truyền `app_name`, `app_image` và `target_namespace` bằng Jinja2. So sánh cách dùng `definition`, `src` và `template`. Giải thích lúc nào dùng `from_yaml_all | list` và tại sao CRD cần chờ API discovery trước Custom Resources.

### Bài tập 6 — Thiết kế phân quyền CI

Phác thảo một `Role` và `RoleBinding` cấp cho tài khoản triển khai chỉ quyền cần thiết với `Deployment`, `Service`, `ConfigMap` trong `catalog-staging`. Xác định những thao tác (tạo namespace, CRD, ClusterRole) không được cho phép qua tài khoản này.

### Câu hỏi tự đánh giá

1. Vì sao Ansible chạy `k8s` trên `localhost` mà không cần SSH vào Kubernetes worker nodes?
2. Vì sao phải truyền `context` và `namespace` rõ ràng ngay cả khi kubeconfig đã có context mặc định?
3. `state: present` và `apply: true` khác nhau ở hành vi mong muốn như thế nào?
4. Tại sao `server_side_apply` cần `field_manager`, và lỗi 409 khi nào là tín hiệu quan trọng?
5. API trả “resource created” có chứng minh Deployment đã có replicas sẵn sàng chưa?
6. Tại sao không dùng `--check --diff` thay hoàn toàn cho kiểm thử rollout trên staging?
7. Khi rollback Deployment, vì sao phải xét thêm ConfigMap, Secret, database và các thành phần khác?

## 16. Ghi nhớ khi vận hành

Để quản lý Kubernetes bằng Ansible một cách đáng tin cậy, hãy chọn `kubernetes.core.k8s` cho trạng thái mong muốn, `kubernetes.core.k8s_info` cho việc kiểm tra trạng thái, và giữ quyền truy cập API server giới hạn theo namespace. Áp dụng manifest có nguồn gốc, image version và field ownership được xác định rõ; dùng `wait` cùng kiểm tra readiness, không chỉ dựa vào kết quả gửi API. Cố định versions của collection, Python client và môi trường thực thi, thử trên staging trước khi áp dụng production, đồng thời có quy trình rollback và kiểm soát thay đổi ngoài luồng cho CRD/RBAC và hạ tầng quan trọng.

### Tài liệu tham khảo chính thức

- [Ansible: `kubernetes.core.k8s` — quản lý tài nguyên Kubernetes](https://docs.ansible.com/projects/ansible/latest/collections/kubernetes/core/k8s_module.html)
- [Ansible: `kubernetes.core.k8s_info` — truy vấn tài nguyên và wait](https://docs.ansible.com/projects/ansible/latest/collections/kubernetes/core/k8s_info_module.html)
- [Ansible: `kubernetes.core.k8s_json_patch` — JSON patch](https://docs.ansible.com/projects/ansible/latest/collections/kubernetes/core/k8s_json_patch_module.html)
- [Ansible: `kubernetes.core.helm` — quản lý Helm releases](https://docs.ansible.com/projects/ansible/latest/collections/kubernetes/core/helm_module.html)
- [Kubernetes: Declarative Object Management](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/)
- [Kubernetes: Server-Side Apply và field ownership](https://kubernetes.io/docs/reference/using-api/server-side-apply/)
- [Kubernetes: Deployment status và rolling updates](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes: Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes: RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes: Organizing Cluster Access Using kubeconfig Files](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/)
