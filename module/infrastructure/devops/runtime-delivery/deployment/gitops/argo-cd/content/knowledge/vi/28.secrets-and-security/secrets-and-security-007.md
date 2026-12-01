# Giảm quyền repo-server, plugin sidecar và application controller

Repo-server xử lý nội dung repository, plugin thực thi công cụ render, còn application controller đối soát và ghi tài nguyên vào cluster đích. Nếu một thành phần có credential hoặc quyền vượt quá nhiệm vụ, lỗi plugin, source bị sửa hoặc tài khoản bị chiếm có thể mở rộng phạm vi ảnh hưởng ngoài ứng dụng ban đầu.

Trong module **DEVOPS_ARGO_CD**, Git là nguồn desired state và Argo CD đối soát với Kubernetes. Giảm quyền cần giữ cho chuỗi đọc source, render, compare, sync và health hoạt động đúng, đồng thời giới hạn việc mỗi thành phần có thể đọc hoặc ghi. Bài học xây dựng bản đồ quyền, cấu hình mẫu và lab kiểm chứng theo một phạm vi ứng dụng cụ thể.

Tên context, namespace, image và URL là minh họa. Kiểm tra release Argo CD, chart/operator cài đặt và manifest hiệu lực trước khi áp dụng. Các lệnh thực hành chỉ dành cho lab đã chuẩn bị; không xóa ClusterRoleBinding hoặc tắt token của controller production theo một mẫu chung.

## 1. Quyền tối thiểu có nhiều lớp

```mermaid
flowchart LR
    G[Git được cho phép và credential đọc] --> R[Repo-server]
    R --> P[CMP sidecar: render]
    R --> C[Application controller]
    P --> R
    C --> M[Kubernetes API cluster quản lý]
    C --> D[Kubernetes API cluster đích]
    I[Credential đích hoặc workload identity] --> C
```

Không gom mọi lớp thành một Role Kubernetes:

| Lớp | Điều cần giới hạn |
|---|---|
| Kubernetes RBAC | Principal, cluster, namespace, API group, resource và verb |
| Credential Git/Helm/OCI | Repository cụ thể, read/write và nguồn cấp credential |
| Secret store/cloud identity | Được đọc path/key hoặc nhận token nào |
| Filesystem/volume | File, socket, credential, tmp và quyền ghi |
| Network | Đích Git, registry, cache, API, provider và cổng cần thiết |
| Runtime container | UID, capabilities, filesystem, privilege và giới hạn tài nguyên |
| Chính sách Argo CD | Repo/destination/resource được chấp nhận bởi AppProject |

Một container không có Kubernetes token vẫn có thể đọc private repo qua credential được truyền hoặc mount, hay dùng cloud identity do admission cấp. Ngược lại, bỏ quyền Git write không làm controller mất quyền apply Kubernetes nếu credential đích vẫn rộng.

Xác định phạm vi dựa trên nhiệm vụ đang dùng và các đường dữ liệu thực. Tên ServiceAccount hoặc nhãn “read-only” không tự chứng minh không có quyền ghi ở nơi khác.

## 2. Lập bản đồ danh tính và quyền hiện có trước khi sửa

Cần phân biệt cluster quản lý Argo CD với cluster workload. Context `management` trong các lệnh sau là cluster quản lý lab. Deployment/StatefulSet mặc định có thể khác tên nếu cài bằng chart/operator.

```bash
kubectl --context management -n argocd get deployment argocd-repo-server \
  -o jsonpath='{.spec.template.spec.serviceAccountName}{"\t"}{.spec.template.spec.automountServiceAccountToken}{"\n"}{.spec.template.spec.containers[*].name}{"\n"}{.spec.template.spec.containers[*].image}{"\n"}'
kubectl --context management -n argocd get statefulset argocd-application-controller \
  -o jsonpath='{.spec.template.spec.serviceAccountName}{"\n"}{.spec.template.spec.containers[*].image}{"\n"}'
```

Đối chiếu với Pod thực để thấy thay đổi do admission/operator. Giá trị automount trống cần được phân giải cùng ServiceAccount và mặc định/admission, không hiểu là false.

Kiểm kê tối thiểu cho từng container:

- ServiceAccount, RBAC bindings và quyền cloud/workload identity.
- Secret references, envFrom, projected token và các credential file đang mount.
- VolumeMount, socket dùng chung, hostPath, tmp và thư mục cache.
- Image/version, entrypoint, init container và công cụ chạy khi render.
- Endpoint network cần tới, cùng các đường quản trị exec/port-forward/debug.
- Cluster credential mà controller dùng khi nói chuyện với từng đích.

Không dump toàn bộ Secret, environment hoặc kubeconfig để làm bảng kiểm kê. Dùng tên reference và policy/quyền cần thiết; chỉ đọc giá trị khi có mục đích và phạm vi được giao.

RBAC cộng dồn qua nhiều binding. Thêm một Role hẹp không thu hồi quyền từ ClusterRoleBinding rộng đang có. Mỗi quyền dự kiến bỏ phải được truy ra nguồn cấp và kiểm tra sau thay đổi, kể cả binding theo nhóm ServiceAccount.

## 3. Repo-server: phục vụ render mà không cần quyền ghi cluster

Repo-server chuẩn thực hiện truy cập source và tạo manifest; không nên được cấp quyền apply workload chỉ để render. Manifest repo-server upstream stable hiện đặt `automountServiceAccountToken: false`. Kiểm tra bản cài thực thay vì thêm binding rộng khi một plugin báo lỗi. Xem [Upstream repo-server Deployment](https://github.com/argoproj/argo-cd/blob/stable/manifests/base/repo-server/argocd-repo-server-deployment.yaml).

Tắt token tự mount loại một đường nhận credential mặc định, không thu hồi các credential explicit được mount hoặc identity cloud. Cần kiểm tra riêng env, volume, projected token và cấu hình do admission chèn.

Quyền Git nên phù hợp việc fetch source; repo-server thông thường không cần credential push/merge. Không dùng một token quản trị organization chỉ vì nó truy cập được mọi dependency. Cấp repository/phạm vi cần thiết và xác minh TLS/SSH host identity theo môi trường.

Giới hạn nguồn bằng AppProject/repository policy có ích, nhưng Helm dependency hoặc Kustomize remote base có thể dẫn công cụ tới nguồn bổ sung. Quyền network và credential của tool cần phản ánh điều đó, không chỉ danh sách repoURL gốc. Xem [Argo CD Git and Helm repository security](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#git--helm-repositories).

Nếu một plugin đòi kubectl apply hoặc đọc mọi Secret để tạo manifest, xem lại hợp đồng của plugin. Render thường nên là bước tạo desired objects; apply thuộc chuỗi sync theo policy. Những nhu cầu đặc biệt phải có principal, scope và bằng chứng riêng, không kế thừa toàn bộ quyền controller.

Repo-server vẫn xử lý source từ repo được tin cậy. Quyền sửa/merge source có thể ảnh hưởng công cụ render hoặc output triển khai; securityContext không thay thế review nguồn, provenance của image/plugin và giới hạn nơi được deploy.

## 4. CMP: chọn công cụ, tham số và credential theo nhiệm vụ

Một plugin chạy công cụ render trong sidecar. Cấu hình plugin được đưa vào image hoặc file ở đường dẫn CMP yêu cầu; không coi ConfigManagementPlugin trong ví dụ là một CR Kubernetes mới cần apply trực tiếp.

Ví dụ `plugin.yaml` cho plugin chỉ chạy Kustomize đã có trong image:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ConfigManagementPlugin
metadata:
  name: kustomize-restricted
spec:
  version: v1
  discover:
    fileName: kustomization.yaml
  generate:
    command:
      - kustomize
      - build
      - .
  preserveFileMode: false
  provideGitCreds: false
```

Lệnh cố định tránh biến một parameter từ Application thành shell command tự do. Plugin dùng shell vẫn cần quote/validate input theo hợp đồng; prefix `ARGOCD_ENV_` không làm một chuỗi được eval trở thành an toàn.

`provideGitCreds: false` giữ plugin không yêu cầu cơ chế chia sẻ Git credential đó. Bật true khi thật sự cần sẽ mở quyền lấy credential repo trong thời gian chạy, nên cần tin cậy plugin và source theo phạm vi ấy. `preserveFileMode: false` không giữ executable mode gốc, nhưng không ngăn một tool cố ý gọi `sh script.sh`. Xem [CMP additional settings](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/#additional-settings).

Chỉ cài công cụ cần thiết trong image được kiểm soát, pin phiên bản/digest và xác minh artifact theo policy. Tải script/binary tùy ý từ Internet trong mỗi generate vừa mở thêm dependency vừa cần quyền network khó kiểm soát.

Nếu plugin chỉ render dữ liệu không cần secret provider, đừng mount khóa decrypt hoặc token provider vào sidecar. Nếu cần secret injection, giới hạn identity/path/TTL của provider và kiểm kê plaintext output/cache; tách secret delivery ở đích có thể giúp bỏ quyền đó khỏi render.

stdout phải là manifest hợp lệ, lỗi trả nonzero và stderr chỉ có thông tin chẩn đoán cần thiết. Không log env hoặc credential để chứng minh plugin đã nhận quyền; đó có thể là một bản sao bí mật mới.

## 5. Sidecar không tạo ServiceAccount hoặc mạng riêng

Các container trong cùng Pod dùng một `serviceAccountName`; không chọn ServiceAccount khác cho từng container qua field đó. Token tự mount/volumeMount có thể được kiểm soát theo cấu hình, nhưng sidecar không tự có một miền Kubernetes RBAC riêng chỉ vì tên container khác.

Container cũng chia sẻ network namespace của Pod. NetworkPolicy thông thường chọn Pod, không đặt allow/deny khác cho repo-server và plugin dựa vào container name. Nếu repo-server cần tới Git mà plugin trong cùng Pod không được tin cậy với đường đó, cần thiết kế isolation mạnh hơn thay vì kỳ vọng hai policy theo tên container sẽ tách chúng.

Filesystem có thể tách bằng volumeMount. Chỉ mount những volume cần cho CMP protocol, file plugin và thư mục làm việc. Không mount kubeconfig, cluster credential, repository secret hoặc toàn bộ thư mục home của thành phần khác cho tiện.

Tài liệu CMP yêu cầu dùng tmp volume riêng với repo-server để giảm rủi ro path traversal. Không gộp `/tmp` của hai container thành một emptyDir chung vì muốn dễ debug. Xem [Register the plugin sidecar](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/#register-the-plugin-sidecar).

Các socket cần chia sẻ là những giao diện có quyền, không phải file thường vô hại. Nếu bật Git ASKPASS sharing, đánh giá socket/volume riêng theo tài liệu và quyền mà plugin nhận; không chia sẻ nhiều thư mục hơn nhu cầu của giao thức.

Giữ `shareProcessNamespace` tắt khi không có nhu cầu đã xác định. Nếu nhiều nhóm/source/plugin không cùng miền tin cậy, cân nhắc instance hoặc môi trường render riêng. Sidecar cùng Pod và các volume tối thiểu giúp giảm tiếp xúc, nhưng không phải ranh giới cô lập tương đương một cluster/instance độc lập.

## 6. Mẫu tăng cường Pod repo-server/CMP cần ghép với base đúng release

Đoạn dưới là patch có chủ đích cho Deployment lab, không phải bản cài Argo CD hoàn chỉnh. Giữ các container/init container/env/volume khác cần thiết từ base đúng release. Image plugin phải có shell/công cụ cần thiết, hỗ trợ UID 999 và entrypoint CMP được chia sẻ từ bản cài.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: argocd-repo-server
  namespace: argocd
spec:
  template:
    spec:
      automountServiceAccountToken: false
      shareProcessNamespace: false
      securityContext:
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: argocd-repo-server
          securityContext:
            runAsNonRoot: true
            runAsUser: 999
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
        - name: kustomize-restricted
          image: registry.example.com/platform/cmp-kustomize@sha256:<DIGEST_64_HEX_THUC>
          command:
            - /var/run/argocd/argocd-cmp-server
          securityContext:
            runAsNonRoot: true
            runAsUser: 999
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: var-files
              mountPath: /var/run/argocd
              readOnly: true
            - name: plugins
              mountPath: /home/argocd/cmp-server/plugins
            - name: restricted-plugin-config
              mountPath: /home/argocd/cmp-server/config/plugin.yaml
              subPath: plugin.yaml
              readOnly: true
            - name: restricted-cmp-tmp
              mountPath: /tmp
      volumes:
        - name: restricted-plugin-config
          configMap:
            name: restricted-plugin-config
        - name: restricted-cmp-tmp
          emptyDir:
            sizeLimit: 256Mi
```

Thay digest và xác nhận volume var-files/plugins/init đã có đúng cách ở base. ConfigMap restricted-plugin-config phải chứa key plugin.yaml từ phần 4. Đừng gửi patch trên bằng một thao tác làm thay list container/volume hiện hữu ngoài ý muốn; render bộ cấu hình cuối và xem diff trước rollout.

`readOnlyRootFilesystem` vẫn cần các mount writable cho socket/tmp/cache mà process thực sự dùng. Nếu tool cần cache khác, chọn đường dẫn/mount giới hạn và kiểm tra quyền owner; không khôi phục root hoặc mount hostPath để chữa lỗi permission.

Giới hạn CPU/memory/tmp là kiểm soát tài nguyên, không phải cấp/thu hồi RBAC. Kiểm tra request/limit theo workload render và concurrency thực; limit quá nhỏ có thể gây OOM/timeout khiến sync không hoạt động.

RuntimeDefault, non-root, bỏ capabilities và không cho privilege escalation là các lớp tăng cường runtime thường dùng. Chúng không ngăn mọi tác động của manifest do repo độc hại tạo ra hoặc mọi quyền credential đã được cấp. Xem [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/).

## 7. Application controller có ít nhất hai mặt phẳng quyền

Controller phải đọc/cập nhật dữ liệu điều khiển Argo CD ở cluster quản lý và phải quan sát/ghi workload ở cluster đích. Khi đích là cluster ngoài, quyền ở đó có thể đến từ credential/identity đăng ký cluster, không phải chỉ ServiceAccount gắn trên Pod controller.

| Kết nối | Principal cần xác định | Đối tượng quyền cần kiểm tra |
|---|---|---|
| Controller → management API | ServiceAccount/identity của controller | Application, Project, cấu hình và dữ liệu cần cho đối soát |
| Controller → local workload API | Identity thực khi dùng local cluster | Quyền quan sát/apply tại đích local |
| Controller → remote workload API | Bearer/exec/cloud identity của đăng ký cluster | RBAC/access entry/provider policy ở cluster đích |
| Controller → repo-server/cache | Identity/kênh nội bộ tương ứng | Được gọi API/đọc dữ liệu đúng chức năng |

Không đặt `automountServiceAccountToken: false` cho controller chỉ vì repo-server dùng cấu hình đó. Nếu controller dùng in-cluster identity để nói chuyện management API, tắt token mà không có cơ chế thay thế sẽ làm nó mất khả năng hoạt động.

Khi đích dùng execProvider/cloud federation, xem audience, trust policy và role/identity cuối. Xóa một Kubernetes binding ở management cluster không tự thu hồi quyền cloud hoặc credential remote đang có hiệu lực.

Bắt đầu từ tập resource/namespace app thật cần, quan sát được child resources và các hành động vòng đời sync/prune đã chọn. Không chỉ test quyền create Deployment rồi kết luận đã đủ cho list/watch, patch, health hoặc delete khi prune.

RBAC read cũng cần phân loại: get/list/watch Secret cho phép nhận nội dung Secret, không chỉ metadata. Giảm read phải đi cùng cơ chế discovery/cache phù hợp, không bỏ quyền tùy tiện rồi chấp nhận trạng thái thiếu quan sát như thành công.

## 8. Lab RBAC đích bằng một danh tính riêng

Lab này kiểm tra thiết kế quyền, chưa đăng ký credential hoặc thay quyền controller hiện có. Dùng context `target-lab` trỏ cluster workload thử nghiệm; người chạy có quyền tạo namespace/RBAC và impersonate đúng subject/nhóm để kiểm tra. Không dùng credential production.

Lưu `target-rbac-lab.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: argocd-auth-lab
---
apiVersion: v1
kind: Namespace
metadata:
  name: workloads-dev-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: argo-deployer-lab
  namespace: argocd-auth-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: argo-workload-writer
  namespace: workloads-dev-lab
rules:
  - apiGroups:
      - ""
    resources:
      - configmaps
      - services
    verbs:
      - get
      - list
      - watch
      - create
      - update
      - patch
      - delete
  - apiGroups:
      - apps
    resources:
      - deployments
    verbs:
      - get
      - list
      - watch
      - create
      - update
      - patch
      - delete
  - apiGroups:
      - apps
    resources:
      - replicasets
    verbs:
      - get
      - list
      - watch
  - apiGroups:
      - ""
    resources:
      - pods
    verbs:
      - get
      - list
      - watch
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: argo-workload-writer
  namespace: workloads-dev-lab
subjects:
  - kind: ServiceAccount
    name: argo-deployer-lab
    namespace: argocd-auth-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: argo-workload-writer
```

Áp dụng bằng tài khoản bootstrap của lab sau khi xem diff đúng phạm vi:

```bash
kubectl --context target-lab apply --dry-run=server -f target-rbac-lab.yaml
kubectl --context target-lab apply -f target-rbac-lab.yaml
```

Role này là mẫu allow-list cho tập resource đã nêu, không phải toàn bộ RBAC cài Argo CD hoặc một danh sách hoàn chỉnh cho mọi ứng dụng. Nó không cấp ghi Secret, RBAC, CRD, Namespace, Job hoặc quyền exec. Thêm resource/subresource chỉ sau khi xác định nghiệp vụ cần và kiểm tra tác động.

Không tạo bearer token rồi in ra để test. Impersonation kiểm tra quyết định authorization mà không đưa credential của ServiceAccount vào terminal. Tuy nhiên, principal/nhóm phải đúng và tài khoản kiểm tra phải có quyền impersonate; lỗi permission của người test không phải kết quả deny của subject.

Trong Bash:

```bash
principal=system:serviceaccount:argocd-auth-lab:argo-deployer-lab
impersonation=(
  --as="$principal"
  --as-group=system:serviceaccounts
  --as-group=system:serviceaccounts:argocd-auth-lab
  --as-group=system:authenticated
)

kubectl --context target-lab auth can-i patch deployments.apps \
  -n workloads-dev-lab "${impersonation[@]}"
kubectl --context target-lab auth can-i list pods \
  -n workloads-dev-lab "${impersonation[@]}"
kubectl --context target-lab auth can-i create configmaps \
  -n workloads-dev-lab "${impersonation[@]}"
```

Kỳ vọng yes với ba quyền trên nếu lab không có policy khác gây từ chối. Sau đó kiểm tra những quyền không được cấp:

```bash
kubectl --context target-lab auth can-i get secrets \
  -n workloads-dev-lab "${impersonation[@]}"
kubectl --context target-lab auth can-i create rolebindings.rbac.authorization.k8s.io \
  -n workloads-dev-lab "${impersonation[@]}"
kubectl --context target-lab auth can-i create pods/exec \
  -n workloads-dev-lab "${impersonation[@]}"
kubectl --context target-lab auth can-i patch deployments.apps \
  -n workloads-stage-lab "${impersonation[@]}"
kubectl --context target-lab auth can-i create clusterroles.rbac.authorization.k8s.io \
  "${impersonation[@]}"
```

Kỳ vọng no khi không có binding khác cấp các quyền đó. Với namespace stage, chuẩn bị namespace đối chứng riêng nếu muốn thử thao tác API ngoài `can-i`; lab không yêu cầu tạo resource stage hoặc đọc secret thật.

Nếu một kết quả đáng lẽ no lại là yes, tìm binding theo subject/nhóm và các nguồn cấp quyền khác. Không sửa bằng một Role “deny”, vì Kubernetes RBAC là cơ chế cộng quyền, không thêm deny rule để triệt một binding allow. Xem [Kubernetes RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

Phép thử này chưa chứng minh toàn controller hoạt động. Sau đó mới đưa identity vào một đăng ký cluster lab theo cơ chế được chọn, kiểm tra discovery, compare, sync và prune cho app mẫu trước khi dùng rộng hơn.

## 9. Giới hạn namespace, discovery và quyền hiệu lực cùng nhau

Đăng ký cluster có thể khai báo phạm vi namespace và cluster-level resources. Hai field ví dụ cần cân nhắc ở nguồn khai báo đăng ký lab:

```yaml
namespaces: workloads-dev-lab
clusterResources: "false"
```

Đây chỉ là fragment cấu hình phạm vi, không phải manifest Secret hoàn chỉnh để apply. Credential/config/kết nối được cấp riêng, không in vào bài hoặc Git plaintext. `clusterResources` có ý nghĩa khi đã giới hạn namespaces theo mô hình đăng ký cluster. Xem [Declarative cluster configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters).

Phạm vi đăng ký không thay Kubernetes RBAC thực của identity. Nếu bearer token vẫn có cluster-admin, việc UI hiện một namespace chưa chứng minh token không thể ghi nơi khác khi bị sử dụng ngoài luồng đó.

Khi giảm quyền list/watch, controller có thể gặp Forbidden cho resource ngoài allow-list. Bản Argo CD hỗ trợ `resource.respectRBAC` có thể phối hợp việc theo dõi tài nguyên với quyền đọc được cấp. Fragment cấu hình argocd-cm:

```yaml
data:
  resource.respectRBAC: "strict"
```

Merge field vào nguồn cấu hình hiện có; không thay toàn bộ ConfigMap rồi làm mất các key khác. Đây là thay đổi cấu hình controller ảnh hưởng phạm vi vận hành, cần kiểm tra release và rollout theo bản cài.

Ở mode strict, cần quyền create SelfSubjectAccessReview tại API đích được kiểm tra; mode normal không làm bước kiểm tra bổ sung đó. Tính năng này không cấp quyền mới và không thay việc kiểm chứng create/patch/delete. Xem [Auto respect RBAC for controller](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#auto-respect-rbac-for-controller).

Nếu bản cài/target cần bổ sung quyền SelfSubjectAccessReview, tạo binding đúng identity với resource authorization.k8s.io/selfsubjectaccessreviews và verb create; không cấp wildcard nhóm authorization chỉ để strict hết lỗi. Kiểm tra quyền đó riêng trước rollout.

Resource exclusions/inclusions cũng có thể giảm phần được theo dõi, nhưng không thu hồi credential. Một resource không xuất hiện trong cache/UI không đồng nghĩa identity không có quyền API với nó.

Tương tự, `can-i list` là bằng chứng về một verb trong một phạm vi; nó không chứng minh quyền apply hoặc delete đã đúng. Giữ ma trận quyền cho từng hành động và kiểm thử vòng đời thực bằng resource lab không nhạy cảm.

## 10. AppProject và admission giữ ranh giới ứng dụng

Một AppProject lab có thể chỉ cho phép repo cấu hình, namespace đích và loại resource được chọn. Ví dụ dùng API server minh họa của đăng ký target-lab:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: constrained-workloads
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/constrained-workloads.git
  destinations:
    - server: https://api.target.example.test:6443
      namespace: workloads-dev-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: ConfigMap
    - group: ""
      kind: Service
```

Thay endpoint theo cluster đăng ký thật. Namespace được bootstrap ngoài app; không thêm CreateNamespace=true hoặc quyền cluster-wide chỉ để bỏ bước chuẩn bị trong lab.

AppProject là lớp policy của Argo CD; RBAC đích là lớp authorization của Kubernetes. Muốn giới hạn cả hai cần cùng thu hẹp và kiểm tra, vì người có credential đích có thể gọi API ngoài đường AppProject.

Quyền tạo/patch Deployment cho phép gián tiếp tạo workload qua Kubernetes controllers. Dù identity không có get Secret hoặc create Pod trực tiếp, manifest Deployment có thể yêu cầu mount Secret hoặc chọn ServiceAccount trong namespace. Vì vậy “không đọc được Secret qua API” không tự là cô lập dữ liệu hoàn chỉnh.

Admission/Pod Security và policy của môi trường cần hạn chế privilege, hostPath, host namespaces, serviceAccount selection, secret reference và workload identity theo ranh giới đã chọn. Role không thể diễn tả mọi ràng buộc nội dung trong spec bằng resource/verb.

Bootstrap/platform app cần tạo CRD, Namespace hoặc RBAC có miền quyền khác app nghiệp vụ. Tách principal/instance hoặc luồng chấp nhận phù hợp; không giữ quyền cluster-admin trên mọi app chỉ vì một app hạ tầng thỉnh thoảng cần cluster resource.

Khi các đội không cùng miền tin cậy, đánh giá instance/namespace/cluster tách biệt theo yêu cầu. AppProject, sidecar và một Role hẹp là các lớp cần thiết trong nhiều thiết kế, nhưng không tự là chứng nhận multi-tenancy hoàn chỉnh.

## 11. Giới hạn network theo đường công việc thực

Lập bảng lưu lượng trước khi viết policy:

| Thành phần/Pod | Đích thường cần theo thiết kế | Đích cần xem lại nếu không dùng |
|---|---|---|
| Repo-server/CMP Pod | Repo/registry/chart/dependency, DNS, Redis và luồng nội bộ cần thiết | Workload API, cloud metadata/provider không thuộc chức năng |
| Application controller | Management API, target API, repo-server/cache, DNS | Git push endpoint hoặc Internet tùy ý |
| CMP có provider identity | Provider endpoint đúng scope, cùng luồng Pod được phép | Mọi secret store hoặc API quản trị khác |
| Người vận hành | Đường API/quản trị được cấp | Truy cập Redis/repo-server trực tiếp rộng rãi |

Đây là bảng kiểm kê, không phải allow-list mặc định áp dụng cho mọi bản cài. Plugin có dependency riêng, mạng HA/sharding, DNS và auth proxy cần được xác nhận từ triển khai thực.

NetworkPolicy Kubernetes thông thường chọn Pod và IP/port, không kiểm soát URL path hoặc quyền Git repository. Nếu cần FQDN/proxy/path policy, dùng khả năng của hạ tầng tương ứng và test rõ; không viết hostname vào ipBlock như thể Kubernetes tự phân giải theo domain.

Kiểm tra CNI hỗ trợ và thực thi policy. Giữ các kết nối hợp lệ chạy được, đồng thời thử endpoint lab không được phép; chỉ xem YAML policy có tồn tại chưa đủ. Xem [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

Repo-server và CMP cùng Pod nhận hợp các quyền network của Pod đó. Nếu plugin không nên tới một endpoint mà repo-server phải tới, NetworkPolicy theo Pod không tách được hai process; cân nhắc thay kiến trúc hoặc giới hạn credential/provider theo tác vụ để giảm hệ quả.

Network không thay RBAC: tới được API chưa nghĩa có quyền tạo resource, và bị chặn network không thu hồi token. Giữ cả identity scope lẫn egress theo mục đích để một lớp hỏng không tự mở toàn bộ quyền.

## 12. Xác minh repo-server/CMP trước và sau rollout

Kiểm tra nguồn manifest cuối và Pod thực, gồm init container/admission injection. Một patch đã render đúng không bảo đảm operator không ghi lại hoặc admission không thêm credential khác.

| Kiểm tra | Kỳ vọng trong mẫu plugin chỉ render |
|---|---|
| Token tự mount mặc định | Không có khi không cần API |
| Credential/identity explicit | Chỉ có nguồn cần thiết, không có kubeconfig controller |
| Tmp repo-server và CMP | Hai volume riêng |
| Root filesystem và UID | Non-root, đường writable có giới hạn |
| Git credential sharing | Tắt nếu plugin không cần |
| Pod mạng | Chỉ các luồng được chấp nhận cho toàn Pod |
| Render | Kết quả đúng và lỗi trả nonzero, không lộ secret |

Ví dụ kiểm tra token path mặc định mà không in nội dung, sau khi chọn đúng Pod/container lab:

```bash
kubectl --context management -n argocd exec pod/REPO_SERVER_POD \
  -c kustomize-restricted -- \
  sh -c 'test ! -e /var/run/secrets/kubernetes.io/serviceaccount/token'
```

Thay tên Pod, xác nhận shell có trong image lab. Không cài thêm shell/tool vào production chỉ để chạy phép kiểm tra này. Test chỉ bao phủ path mặc định; kiểm tra projected token, secret file và cloud identity ở path khác bằng source/Pod spec phù hợp.

Có thể kiểm tra quyền Kubernetes của repo-server SA bằng impersonation tương tự phần 8 tại management cluster. Nếu thiết kế không cấp quyền Secret/apply, kết quả expected là no cho các thao tác đó, sau khi tính đủ nhóm/binding. Phép thử can-i đánh giá identity khi được dùng, khác với bằng chứng token đó có được cấp vào container hay không.

Để kiểm tra CMP, dùng một repo lab có kustomization và ConfigMap không bí mật. Application khai báo plugin name kustomize-restricted-v1 theo config ở phần 4, nằm trong project/đích đã giới hạn. Kiểm tra render baseline, thay nội dung ConfigMap và render lại; test lỗi input cho thấy generate fail thay vì stream rỗng thành công.

Nếu read-only filesystem gây lỗi ghi cache/socket, xác định đúng đường cần writable và owner. Không giải quyết bằng cách chạy root, bật privileged, mount host filesystem hoặc chép credential controller vào sidecar.

## 13. Rollout giảm quyền có mốc quay lui rõ ràng

Thay đổi quyền nên được kiểm chứng trên instance/cluster lab hoặc một phạm vi app đã chọn, rồi mở rộng theo bằng chứng. Một rollout có thể tổ chức như sau:

1. Lưu nguồn cấu hình/version hiện tại và ma trận quyền cần giữ/bỏ, không xuất credential vào báo cáo.
2. Dựng repo-server/CMP từ base đúng release, render cấu hình cuối và kiểm tra volume/token/securityContext.
3. Tạo identity/role đích hẹp trong lab và thực hiện cả can-i cho phép lẫn từ chối.
4. Phối hợp phạm vi đăng ký cluster, discovery/respectRBAC và AppProject theo bản cài.
5. Kiểm tra refresh/compare, sync resource lab, thay cấu hình, quan sát health và prune một resource lab được phép xóa.
6. Theo dõi log/metrics và audit theo thời điểm rollout; bổ sung đúng quyền còn thiếu nếu có bằng chứng.
7. Triển khai theo phạm vi nhỏ, xác nhận các app ngoài phạm vi không bị gián đoạn, rồi mới mở rộng.

Không chạy prune trên app thật chỉ để thử quyền delete. Dùng một ConfigMap lab có tên/owner rõ và nguồn Git phù hợp, xem diff rồi xác nhận tác động trước sync/prune.

Quay lui cấu hình permission/runtime cần có nguồn trước đó và operator được phép khôi phục. Không tạo một wildcard binding tạm không thời hạn rồi quên thu hồi. Nếu cần quyền khẩn cấp theo runbook, ghi rõ owner, thời hạn, lý do và bước xác minh thu hồi sau sự cố.

Với Argo CD tự quản lý chính nó, giữ đường bootstrap/khôi phục có kiểm soát để một thay đổi RBAC không khóa mất khả năng sửa cấu hình. Không cấp workload application quyền tự mở rộng control-plane RBAC để tránh phải quản lý đường phục hồi.

Các version mới hoặc CRD mới có thể làm quyền wildcard mở rộng ngoài dự kiến; mẫu allow-list cần được cập nhật có chủ đích khi chức năng thay đổi. Sau upgrade, lặp các kiểm tra liên quan thay vì chỉ xác nhận Pod controller Running.

## 14. Chẩn đoán thiếu quyền mà không phục hồi quyền rộng mù quáng

| Triệu chứng | Điểm kiểm tra trước | Hướng xử lý |
|---|---|---|
| Repo-server/CMP không render | Tool, file path, tmp/cache writable, dependency egress | Sửa đúng input/đường writable/kết nối |
| Plugin không clone dependency | Repo URL, quyền Git và provideGitCreds theo nhu cầu | Cấp read đúng repo, không mount token quản trị |
| Controller lỗi đọc Application | Management identity/token/RBAC | Sửa quyền điều khiển cần thiết ở management |
| Remote cluster Unauthorized | Credential/exec/cloud trust/audience | Sửa authentication đúng identity đích |
| Remote cluster Forbidden | Resource/verb/namespace và binding đích | Thêm đúng quyền có bằng chứng cần thiết |
| List/watch liên tục Forbidden | Phạm vi đăng ký, RBAC đọc, respectRBAC/exclusions | Hòa giải discovery, không bỏ qua mù lỗi quan sát |
| Sync tạo được nhưng update/prune lỗi | Patch/update/delete hoặc resource/subresource riêng | Kiểm tra vòng đời đầy đủ trong lab |
| AppProject từ chối resource | Source/destination/kind trong project | Đánh giá policy app, không nhầm với target RBAC |
| Secret read no nhưng app vẫn dùng được Secret | Deployment/Pod spec và admission | Hiểu quyền gián tiếp qua workload, giữ policy nội dung |
| Role mới hẹp nhưng can-i vẫn yes ngoài scope | Binding/nhóm/cloud identity khác | Thu hồi đúng nguồn quyền thừa |
| Policy network có nhưng kết nối vẫn được | CNI, selectors, allow policy khác, shared Pod | Kiểm chứng mạng thực và topology |

Phân biệt lỗi authentication, authorization, policy Argo CD và runtime/container. Chúng không được sửa bằng cùng một hành động. Ví dụ TLS/credential sai không giải bằng RBAC wildcard; file permission sai không giải bằng cluster-admin.

Log/can-i/audit dùng để xác nhận principal, scope, resource và verb, không để xuất bearer token hoặc decrypted manifest. Giữ loại lỗi, thời điểm, app/revision và target identity reference theo phạm vi báo cáo cần thiết.

“Không có lỗi” cũng chưa đủ nếu resource bị bỏ khỏi discovery/cache và không còn được theo dõi. Xác nhận health/sync của các resource mong muốn, đồng thời các quyền ngoài phạm vi bị từ chối theo thiết kế.

## 15. Tiêu chí hoàn tất và duy trì quyền tối thiểu

Một cấu hình giảm quyền đạt mục tiêu khi có bằng chứng cho cả chức năng được giữ và khả năng bị loại bỏ:

- Repo-server không mang Kubernetes token/quyền apply ngoài nhu cầu, và Git credential đúng phạm vi đọc.
- Plugin chỉ có tool, input, volume và credential cần thiết; tmp riêng, UID/runtime phù hợp và không chia sẻ nhiều hơn giao thức yêu cầu.
- Danh tính controller ở management và từng target được phân biệt, không suy quyền remote từ một ServiceAccount local.
- Quyền target giới hạn namespace/resource/verb, cùng phạm vi đăng ký, AppProject và admission được kiểm chứng.
- Can-i bao gồm quyền cho phép và từ chối, tính đủ binding/nhóm, không chỉ kiểm tra một Role YAML.
- Render, compare, sync, health và prune lab vẫn chạy đúng, với lỗi/quyền thừa có cách điều tra cụ thể.
- Network, credential/provider, debug và backup không tạo đường quyền vượt khỏi phạm vi đã chọn.

Lab hoàn tất khi tạo được identity đích riêng, kiểm tra ma trận quyền dự kiến và giải thích được vì sao quyền tạo Deployment vẫn cần policy bảo vệ nội dung workload. Nếu nối với instance lab thật, phải có thêm bằng chứng vòng đời app và render/CMP sau tăng cường runtime.

Giảm quyền là công việc giữ hợp đồng giữa chức năng và phạm vi truy cập. Mỗi lần thêm plugin, dependency, target cluster hoặc resource mới cần xem lại danh tính, credential, volume, network và permission thay vì mở rộng wildcard để mọi thao tác tiếp tục chạy.