# Kiểm tra feature gate, thay đổi mặc định và tương thích webhook

## 1. Vì sao một bản nâng cấp “thành công” vẫn có thể làm hỏng workload?

Nâng cấp Kubernetes không chỉ đổi phiên bản **kube-apiserver**, **kube-controller-manager**, **kube-scheduler**, **kubelet** và các thành phần liên quan. Hành vi quan sát được có thể thay đổi vì **feature gate** chuyển giai đoạn, **giá trị mặc định** được điều chỉnh, API cũ bị ngừng phục vụ, hoặc **admission webhook** không còn tương thích với request mà API server mới gửi đến.

Ví dụ: cluster đã nâng cấp control plane và node đều trở lại `Ready`, nhưng các lệnh tạo Deployment bắt đầu trả `InternalError: failed calling webhook`. Root cause có thể là webhook dùng phiên bản `AdmissionReview` không được hỗ trợ, chứng chỉ TLS không khớp Service DNS, endpoint webhook chưa Ready, hoặc webhook xử lý sai một phiên bản tài nguyên vừa được chuyển đổi. Trong tình huống đó, trạng thái `Ready` của node và thành công của lệnh nâng cấp chưa chứng minh ứng dụng còn triển khai được.

Bài học này tập trung vào **đánh giá tương thích trước và sau nâng cấp**, đặt trong quy trình vận hành Kubernetes theo nguyên tắc trạng thái mong muốn. Sau bài, người học có thể:

- Phân biệt giai đoạn Alpha/Beta/GA, **mặc định bật/tắt**, và việc feature gate còn cho phép cấu hình hay đã bị loại bỏ.
- Lập bảng so sánh **hành vi mặc định thực tế** của phiên bản nguồn và phiên bản đích, thay vì chỉ nhìn manifest không đổi.
- Kiểm tra admission webhook từ đăng ký API, điều kiện match, giao thức AdmissionReview, TLS/Service/CA đến timeout, fail-open/fail-closed và độ sẵn sàng.
- Chạy kiểm thử `--dry-run=server`, canary và kiểm thử ghi tài nguyên có kiểm soát; biết tìm nguyên nhân khi lỗi chỉ xuất hiện sau nâng cấp.
- Chuẩn bị khả năng phục hồi phù hợp vì **hạ phiên bản cluster không phải lúc nào cũng được hỗ trợ**.

**Phạm vi:** ví dụ chủ yếu là cluster tự quản lý trên Linux/kubeadm và các đối tượng admissionregistration. Với managed Kubernetes, một số cờ và cấu hình control plane không được khách hàng chỉnh trực tiếp; dùng thông tin phiên bản, chính sách và công cụ do nhà cung cấp hỗ trợ.

## 2. Ba nguồn thay đổi cần kiểm tra độc lập

| Nhóm thay đổi | Điều có thể diễn ra | Nguy cơ |
| --- | --- | --- |
| **Feature gate** | Chuyển Alpha → Beta → GA, đổi mặc định, ngừng cho phép tắt/bật hoặc loại bỏ gate. | Component triển khai behavior mới dù manifest workload không đổi; hai thành phần không có cùng mức hỗ trợ. |
| **Thay đổi mặc định** | Default của field trong API, admission/plugin, kubelet, scheduler, network/storage hoặc controller đổi. | Tài nguyên khai báo thiếu field sẽ mang hành vi mới khi tạo/cập nhật; cấu hình runtime khác với suy đoán từ YAML nguồn. |
| **Tương thích API và webhook** | API version không còn served, schema/validation thay đổi, webhook không bắt đúng resource/version hoặc không xử lý AdmissionReview đúng. | `apply` thất bại, request bị từ chối hoặc webhook làm tắc luồng ghi API. |

Các thay đổi có quan hệ với nhau. Một feature đi vào GA có thể kéo theo default mới; một webhook dùng `matchPolicy: Equivalent` có thể nhận đối tượng ở phiên bản tương đương đã được API server chuyển đổi; webhook dùng `failurePolicy: Fail` có thể làm nhiều request thất bại khi Service của webhook chưa sẵn sàng sau nâng cấp.

**Không mặc định rằng mọi feature gate ở giai đoạn Beta đều bật, mọi gate GA đều còn cấu hình được, hoặc một giá trị mặc định sẽ giữ nguyên qua các bản phát hành.** Cần kiểm tra tài liệu feature-gate, release notes, API deprecation guide và cấu hình cho **đúng phiên bản nguồn/đích**.

## 3. Lập hồ sơ phiên bản và trạng thái hiện tại

Trước khi thay đổi, ghi nhận phiên bản control plane, kubelet và các thành phần có ảnh hưởng đến workload.

~~~bash
# Từ máy có kubectl và quyền đọc thích hợp
kubectl version
kubectl get nodes -o wide
kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name}{"  "}{.status.nodeInfo.kubeletVersion}{"  "}{.status.nodeInfo.containerRuntimeVersion}{"\n"}{end}'
kubectl get --raw='/readyz?verbose'
kubectl api-versions
kubectl api-resources -o wide
~~~

`kubectl version` cho biết phiên bản client/server nếu server truy cập được. `kubectl get nodes` cho biết phiên bản kubelet theo từng node. `kubectl api-versions` và `kubectl api-resources` hiển thị **API đang được phục vụ**, không phải danh sách mọi feature gate đang bật.

Trong cluster kubeadm, sau khi có quyền vào từng control-plane node, có thể **đọc** cách component được khởi chạy:

~~~bash
# Ví dụ trên control-plane node có static Pod
sudo grep -n -- '--feature-gates' /etc/kubernetes/manifests/kube-apiserver.yaml
sudo grep -n -- '--feature-gates' /etc/kubernetes/manifests/kube-controller-manager.yaml
sudo grep -n -- '--feature-gates' /etc/kubernetes/manifests/kube-scheduler.yaml

# Ví dụ trên worker node dùng systemd kubelet
sudo systemctl cat kubelet
sudo grep -n -A 15 'featureGates:' /var/lib/kubelet/config.yaml
~~~

Nếu `grep` không có kết quả, **không có nghĩa gate đang tắt**: component có thể dùng **mặc định của phiên bản**, file cấu hình khác, tham số từ systemd hoặc cấu hình do nhà cung cấp quản lý. Cờ `--feature-gates` không có ở mọi thành phần/phiên bản. Đừng thêm hoặc sửa tùy tiện `--feature-gates` trong static Pod: kubelet có thể khởi động lại thành phần control plane ngay khi manifest đổi.

Để lập báo cáo nhất quán, lưu một bảng giống mẫu sau (các tên gate bên dưới là chỗ trống để điền từ tài liệu phiên bản đích, **không phải tên gate thực**):

| Thành phần | Feature/behavior cần kiểm tra | Nguồn hiện tại | Trạng thái bản đích | Hành động |
| --- | --- | --- | --- | --- |
| API server | `<TEN_GATE_API>` | Config thực tế + mặc định theo version | Mặc định, giai đoạn và gate còn khả dụng? | Kiểm thử request/API liên quan. |
| Controller manager | `<TEN_GATE_CONTROLLER>` | Flag/config + release notes | Controller reconciliation có đổi? | Canary trên tài nguyên đại diện. |
| Scheduler | `<TEN_GATE_SCHEDULER>` | Scheduler profile và config | Filter/score/default behavior có đổi? | Kiểm tra Pod placement. |
| Kubelet | `<TEN_GATE_KUBELET>` | KubeletConfiguration từng node | Tương thích với API server mới? | Kiểm thử một node trong đợt canary. |
| Add-on/controller ngoài | Feature do CNI/CSI/ingress/operator dùng | Phiên bản add-on, manifest, CRD | Có hỗ trợ Kubernetes đích? | Xếp lịch nâng cấp add-on đúng thứ tự. |

## 4. Hiểu vòng đời feature gate và rủi ro lệch phiên bản

Feature gate thường cho phép bật/tắt một tính năng trong giai đoạn phát triển. Trạng thái **Alpha**, **Beta** và **Stable/GA** phản ánh mức trưởng thành của tính năng; trạng thái default/on/off và thời điểm xóa gate vẫn cần xem trên **feature-gate reference** của đúng bản phát hành.

- **Alpha:** thường chưa bật mặc định; API/hành vi có thể thay đổi và không thích hợp làm nền tảng sản xuất khi chưa đánh giá.
- **Beta:** độ ổn định cao hơn, nhưng hành vi/default vẫn có thể thay đổi; không kết luận gate nào cũng bật.
- **GA/Stable:** chức năng đã ổn định theo chính sách phát hành, nhưng bản thân **tùy chọn gate** có thể bị cố định hoặc loại bỏ ở các bản sau.
- **Gate bị loại bỏ:** đặt lại cờ cũ có thể khiến process **không khởi động** vì không nhận diện tên gate; phải bỏ cấu hình lỗi thời theo hướng dẫn của bản đích.

Trạng thái feature gate cần được xét **theo component**. Một tính năng có thể liên quan API server, kubelet và controller: bật ở một nơi nhưng không có hỗ trợ tương ứng ở nơi khác có thể tạo trạng thái không nhất quán hoặc không hiệu lực như mong đợi.

**Ví dụ tư duy:** một cụm đang dùng tính năng scheduling có hỗ trợ trong API server và scheduler. Nâng scheduler lên bản có default mới, nhưng giữ config cũ không tương thích, có thể làm placement của Pod thay đổi. Việc phải làm là so tài liệu version skew, config schema và thử Pod đại diện, chứ không chỉ kiểm tra `kubectl get nodes`.

### 4.1. Kiểm tra tương thích version skew trước khi dựng kế hoạch

Các thành phần Kubernetes không bắt buộc chạy cùng phiên bản trong suốt quá trình nâng cấp, nhưng **chỉ một số khoảng lệch phiên bản được hỗ trợ**. Từ tài liệu chính thức của phiên bản đích, cần kiểm tra:

1. Đường nâng cấp minor-version hợp lệ và trình tự nâng control plane/kubelet/kubectl.
2. Mức lệch phiên bản cho kube-apiserver, kube-controller-manager, kube-scheduler, kubelet và kube-proxy.
3. Điều kiện khi sau một load balancer có nhiều API server ở **các phiên bản khác nhau** trong thời gian rolling upgrade.
4. Tương thích của CNI, CSI, CoreDNS, ingress controller, operator, CRD, admission webhook và những thành phần do người dùng cài.

**Không suy ra phiên bản hỗ trợ từ dấu “+1 minor” chung chung**: chính sách version skew có chi tiết theo thành phần và topology HA. Cũng không nâng từng thành phần ngược thứ tự chỉ vì container image phiên bản mới tồn tại.

## 5. Thay đổi mặc định: xem hành vi sau admission, không chỉ YAML nguồn

Một manifest được lưu trong Git có thể bỏ trống nhiều field và dựa vào server-side defaulting, mutating admission hoặc default của controller/node. Khi nâng cấp, những field bỏ trống có thể nhận giá trị hoặc được xử lý khác, nhất là **đối tượng tạo mới hoặc được cập nhật**.

Ví dụ về các nhóm cần rà soát:

| Nhóm | Câu hỏi cần kiểm tra | Bằng chứng |
| --- | --- | --- |
| API object defaulting | Field không khai báo nay mặc định thành gì? Có bị validate chặt hơn? | Release notes, API schema, dry-run server và manifest sau khi tạo. |
| Scheduler | Profile/plugin scoring, topology spread, taint/toleration, resource requests có thay đổi cách áp dụng? | Scheduler config thực tế; Pod placement ở canary. |
| Kubelet/runtime | KubeletConfiguration, eviction thresholds, cgroup driver, resource management có thay đổi default? | Config từ node mẫu và log kubelet/runtime. |
| Admission / Pod security | Admission controller và policy nào đang bật? Rule hoặc policy được nâng cấp có chặn workload cũ không? | Admission configs, audit events, dry-run; kiểm tra resource cụ thể. |
| Networking / storage | CNI, CSI, StorageClass và plugin liên quan có default mới? | Version tương thích của add-on, tạo Pod/PVC thử nghiệm. |
| API deprecation | GVK đang được sử dụng còn served không? | API discovery, audit/metric deprecated APIs, manifest/Helm/Operator templates. |

Chú ý sự khác nhau giữa **field không có trong manifest gửi đến API**, **field đã được default khi lưu trong etcd**, và **giá trị runtime cuối cùng mà controller/node sử dụng**. Kiểm tra cả `kubectl get -o yaml` sau khi tạo đối tượng thử nghiệm và hành vi thực tế của controller.

### 5.1. Kiểm tra API version và hành vi ghi tài nguyên

~~~bash
# API resources thực sự được serve
kubectl api-versions
kubectl api-resources --api-group=apps -o wide
kubectl explain deployment.spec.strategy

# Kiểm tra manifests có vượt được API validation/admission không
kubectl -n upgrade-check apply --dry-run=server -f manifests/smoke-deployment.yaml

# Kiểm tra một đối tượng đã được lưu sau tạo/cập nhật thực tế
kubectl -n upgrade-check get deployment smoke-deployment -o yaml
~~~

Hai lệnh trong namespace `upgrade-check` chỉ có ý nghĩa nếu **namespace và manifest thử nghiệm đã tồn tại**. `--dry-run=server` không lưu tài nguyên, nhưng request đi qua các bước xác thực, authorization, defaulting, admission tương ứng; webhook phải xử lý dry-run đúng cách. Lệnh `get` cuối chỉ dùng sau khi đối tượng thử nghiệm được tạo thực sự trong môi trường được phép.

Một số cluster phát ra metric như **`apiserver_requested_deprecated_apis`** để phát hiện API cũ đã được gọi. Kiểm tra khả năng có metric, quyền truy cập và retention của hệ quan sát hiện tại; **không coi việc metric vắng mặt là bằng chứng không còn client dùng API cũ**. Kết hợp audit log, API discovery và quét template sinh manifest từ Helm/Kustomize/Operator.

### 5.2. Đặt mặc định có ý thức vào cấu hình

Khi behavior quan trọng với SLO, nên cân nhắc **khai báo tường minh** các field mà API hỗ trợ: ví dụ `Deployment.spec.strategy`, `readinessProbe`, `resources.requests`, `terminationGracePeriodSeconds`, `PodDisruptionBudget`, `StorageClass` hoặc các selector. Việc tường minh giúp review thay đổi dễ hơn nhưng **không chống được mọi thay đổi hành vi thực thi**; vẫn phải thử trên Kubernetes và add-on phiên bản đích.

## 6. Admission webhook là điểm nhạy cảm khi nâng cấp

Admission webhooks là HTTP(S) endpoint được API server gọi để quyết định hoặc biến đổi request tương ứng. Hai loại chính:

- **MutatingAdmissionWebhook** có thể chỉnh sửa đối tượng được gửi, thường trước các bước validation tiếp theo.
- **ValidatingAdmissionWebhook** có thể cho phép hoặc từ chối dựa trên policy, không sửa object theo nghĩa của mutating webhook.

Admission xảy ra đối với các thao tác thích hợp như `CREATE`, `UPDATE`, `DELETE`, `CONNECT` khi matching rules phù hợp; **không phải `GET`/`LIST`/`WATCH` đều đi qua webhook admission**. Vì vậy `kubectl get` thành công không chứng minh `kubectl apply` sẽ thành công.

Một webhook có thể lỗi theo các nhóm sau:

| Lớp | Lỗi thường gặp | Triệu chứng |
| --- | --- | --- |
| **API đăng ký webhook** | Dùng phiên bản tài nguyên admissionregistration đã bị ngừng serve; thiếu field bắt buộc. | `kubectl apply` của WebhookConfiguration thất bại, validation lỗi. |
| **AdmissionReview** | Server không hỗ trợ phiên bản mà API server chọn; response sai `uid` hoặc cấu trúc. | Webhook call lỗi hoặc API server từ chối response. |
| **Matching / conversion** | Rule không match resource, subresource, operation hoặc version; webhook giả định một GVK duy nhất. | Policy không áp dụng hoặc handler lỗi khi request có GVK khác. |
| **TLS / Service** | CA không đúng, SAN không khớp, service không có ready endpoint, sai port/path. | `x509`, connection refused, no endpoints, timeout. |
| **Availability / latency** | Webhook crash, quá tải, dependency treo, request timeout. | Create/update chậm hoặc thất bại theo `failurePolicy`. |
| **Logic nghiệp vụ** | Handler không xử lý nil/optional field, default mới, unknown field, dry-run, PATCH-like update hoặc delete. | Từ chối nhầm workload, webhook 5xx, policy thay đổi ngoài ý muốn. |

### 6.1. Các trường quan trọng của WebhookConfiguration

| Trường | Ý nghĩa | Kiểm tra khi nâng cấp |
| --- | --- | --- |
| `apiVersion` của WebhookConfiguration | API được dùng để đăng ký đối tượng. | Bản đích còn serve phiên bản này không? Dùng bản stable được hỗ trợ. |
| `admissionReviewVersions` | Các version `AdmissionReview` mà webhook server hiểu. | Có ít nhất một phiên bản chung với API server bản đích và handler hỗ trợ đúng version thực tế. |
| `rules` | Operations, groups, versions, resources, scope. | Có bắt đúng GVR/subresource, kể cả version trong thời gian chuyển đổi không? |
| `matchPolicy` | `Exact` hay `Equivalent` khi match version tương đương. | Kiểm thử object sau conversion; không mặc định mọi version của CRD đều tương đương có thể chuyển đổi. |
| `namespaceSelector` / `objectSelector` | Lọc phạm vi webhook. | Có vô tình chặn system namespace hoặc bỏ sót object không có label? |
| `clientConfig.service` / `url` | Nơi API server gọi webhook. | Mạng từ API server tới webhook, DNS, Service port/path và TLS. |
| `clientConfig.caBundle` | CA để xác minh server TLS khi sử dụng. | CA còn hạn/đúng chuỗi trust, certificate SAN tương thích tên endpoint. |
| `timeoutSeconds` | Thời gian chờ webhook cho mỗi call. | Đặt ngắn, dựa vào số đo latency, tránh làm chậm toàn bộ admission. |
| `failurePolicy` | `Fail` chặn request khi call lỗi/timeout; `Ignore` bỏ qua lỗi gọi webhook. | Chọn theo rủi ro bảo mật và yêu cầu khả dụng; thử mất endpoint. |
| `sideEffects` | Khai báo tác động ngoài của webhook, quyết định khả năng tham gia dry-run. | Thiết kế không gây side effect hoặc tuân thủ `NoneOnDryRun`. |
| `reinvocationPolicy` (mutating) | Có thể cho phép gọi lại webhook mutating khi các webhook khác sửa object. | Handler phải idempotent, thử thứ tự/reinvocation. |

Với `failurePolicy: Ignore`, API server **có thể bỏ qua lỗi gọi webhook**, nhưng không bỏ qua một **quyết định từ chối hợp lệ** mà webhook đã trả về. Với `failurePolicy: Fail`, một webhook quan trọng bị hỏng có thể ngăn mọi request matching trong thời gian lỗi. Đây là lựa chọn đánh đổi cần được ghi nhận theo policy của tổ chức, **không tự động đổi tất cả sang `Ignore` để nâng cấp cho nhanh**.

### 6.2. Manifest minh họa đăng ký validating webhook

Ví dụ sau là **mẫu để đọc và thảo luận**, không thể áp dụng ngay nếu chưa có Service, TLS certificate, CA bundle và chương trình xử lý `AdmissionReview` tương ứng:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingWebhookConfiguration
metadata:
  name: workload-policy.example.internal
webhooks:
  - name: deployment.workload-policy.example.internal
    admissionReviewVersions: ["v1"]
    sideEffects: None
    timeoutSeconds: 3
    failurePolicy: Fail
    matchPolicy: Equivalent
    namespaceSelector:
      matchLabels:
        policy.example.internal/enforce: "true"
    rules:
      - operations: ["CREATE", "UPDATE"]
        apiGroups: ["apps"]
        apiVersions: ["v1"]
        resources: ["deployments"]
        scope: "Namespaced"
    clientConfig:
      service:
        namespace: policy-system
        name: workload-policy
        path: /validate
        port: 443
      caBundle: "REPLACE_WITH_BASE64_ENCODED_CA_CERT"
~~~

Cấu hình trên cố ý chỉ áp dụng cho Deployment trong namespace gắn label `policy.example.internal/enforce=true`. Mục tiêu là giới hạn vùng ảnh hưởng để thử nghiệm; cần xác định ai được phép sửa namespace labels vì đây là đầu vào của điều kiện áp chính sách.

Webhook server phải trả response `AdmissionReview` đúng version, với `response.uid` **trùng `request.uid` của call đang xử lý**. Ví dụ hình thức response cho một request đã được cho phép:

~~~json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "REQUEST_UID_FROM_THE_CALL",
    "allowed": true
  }
}
~~~

Đây chỉ là cấu trúc minh họa; server thật phải đọc request, kiểm tra policy, xử lý lỗi và bảo đảm `Content-Type`, HTTP status, TLS và response chính xác. Với mutating webhook còn phải kiểm tra định dạng JSONPatch, `patchType`, idempotency và các trường liên quan theo API version.

### 6.3. Những tình huống rất dễ bỏ sót

1. **Version chuyển đổi:** webhook đăng ký `matchPolicy: Equivalent` có thể được gọi khi client dùng một API version tương đương; đối tượng gửi đến webhook có thể được API server chuyển về version khớp rules. Code webhook không được giả định field layout hoặc GVK từ request gốc là bất biến. Quan sát `request.kind`, `request.resource`, `request.requestKind` và `request.requestResource` khi có.
2. **CRD conversion webhook:** đây là cơ chế **chuyển đổi phiên bản CRD**, khác **admission webhook**; nhưng cũng phụ thuộc HTTPS Service, CA và version contract. Nếu CRD có nhiều served/storage versions, cần kiểm tra conversion và storage migration theo hướng dẫn riêng.
3. **Dry-run:** API server chỉ hỗ trợ dry-run cho webhook được khai báo side effects phù hợp; `sideEffects: None` hoặc `NoneOnDryRun` có ý nghĩa cụ thể. Không khai `None` nếu code vẫn ghi vào hệ ngoài khi kiểm tra request.
4. **Request bị xóa:** `DELETE` có thể có oldObject trong AdmissionReview; webhook không nên giả định luôn có object mới.
5. **Service và TLS sau rolling update:** API server mới có thể gọi webhook khi Service chưa có endpoint Ready hoặc cert vừa đổi SAN; kiểm tra đường từ **API server tới webhook**, không chỉ từ Pod ứng dụng tới Service.
6. **Webhook gọi ngược API server:** dependency sai có thể tạo vòng chờ: admission của resource để tạo Pod webhook lại phải đi qua chính webhook đang chưa sẵn sàng. Thiết kế phạm vi matching/namespace và bootstrap path để tránh tự chặn đường hồi phục.
7. **Tài nguyên hệ thống:** policy rộng bắt `CREATE/UPDATE` Pod, EndpointSlice hoặc các resource nền có thể làm mất khả năng khôi phục nếu webhook không sẵn sàng. Cần giới hạn scope một cách có chủ đích và thử trên môi trường giả lập lỗi.

## 7. Kiểm tra tương thích webhook trước nâng cấp

### 7.1. Kiểm kê WebhookConfigurations

~~~bash
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get validatingwebhookconfigurations -o yaml
kubectl get mutatingwebhookconfigurations -o yaml

# Kiểm tra một cấu hình cụ thể
kubectl describe validatingwebhookconfiguration workload-policy.example.internal

# Kiểm tra API registration được phục vụ
kubectl api-resources --api-group=admissionregistration.k8s.io -o wide
~~~

Khi trích xuất cấu hình để kiểm tra hoặc trao đổi, rà soát thông tin nhạy cảm và dữ liệu môi trường nội bộ. `caBundle` là certificate CA công khai, nhưng Service name, internal URL, DNS và logic policy vẫn có thể là dữ liệu vận hành cần kiểm soát.

Với mỗi webhook, lập bản ghi:

- **Owner/runbook:** ai duy trì service, ảnh hưởng khi service xuống, liên hệ khi nâng cấp?
- **Contract:** GVK, operations, API versions, AdmissionReview versions, conversion và dry-run được hỗ trợ?
- **Đường mạng/TLS:** Service/URL, endpoint, port, path, SAN, CA bundle và hạn cert.
- **SLO:** replicas, readiness, resource requests, PDB, latency p95/p99, timeout và failurePolicy.
- **Giới hạn ảnh hưởng:** namespaceSelector/objectSelector/rules/matchPolicy, các đối tượng cluster/system bị chọn.
- **Bản phát hành:** phiên bản webhook/operator có tuyên bố tương thích với Kubernetes đích không?

### 7.2. Kiểm tra sức khỏe Service và endpoint

~~~bash
# Thay namespace, service, deployment theo webhook thực
kubectl -n policy-system get deployment workload-policy
kubectl -n policy-system get service workload-policy
kubectl -n policy-system get endpointslices -l kubernetes.io/service-name=workload-policy
kubectl -n policy-system get pods -l app=workload-policy -o wide
kubectl -n policy-system logs deployment/workload-policy --since=20m
kubectl -n policy-system describe deployment workload-policy
~~~

Các lệnh chỉ có tác dụng nếu mô hình webhook triển khai như ví dụ. `EndpointSlice` chỉ có endpoint khi selector và trạng thái Pod/port phù hợp; webhook có thể chạy ngoài cluster thông qua `clientConfig.url`. `kubectl logs` cho biết hành vi server, nhưng cần thêm audit/metric từ API server để đo số request admission thực tế và tỷ lệ thất bại.

### 7.3. Kiểm thử dry-run và request thật

Dùng namespace thực hành có nhãn khớp chính sách, manifest an toàn và quyền đã được cấp:

~~~bash
# Tạo namespace thử nghiệm trong môi trường được phép
kubectl create namespace upgrade-check
kubectl label namespace upgrade-check policy.example.internal/enforce=true

# Thử request mà không ghi Deployment vào etcd
kubectl -n upgrade-check apply --dry-run=server -f manifests/smoke-deployment.yaml

# Quan sát kết quả, webhook logs và audit/metrics phù hợp
kubectl -n policy-system logs deployment/workload-policy --since=5m
~~~

Manifest `smoke-deployment.yaml` phải tồn tại trước khi chạy; các lệnh tạo namespace và gắn label **có thay đổi cluster**, chỉ dùng tại cluster thực hành/namespace được phép. Webhook cần trả đúng outcome như chính sách thiết kế. `--dry-run=server` **không chứng minh webhook chịu được tải, không chứng minh đủ endpoint khi upgrade hoặc kiểm chứng được mọi side effect**.

Thử ít nhất các trường hợp:

| Ca kiểm thử | Kết quả kỳ vọng |
| --- | --- |
| Request hợp lệ `CREATE` trong namespace match | Được phép, không lỗi TLS/parse; webhook được gọi đúng. |
| Request vi phạm policy | Bị từ chối với reason cụ thể và ổn định. |
| `UPDATE` một Deployment đã tồn tại | Logic xử lý newObject/oldObject đúng; không từ chối do field mới được default. |
| Namespace không match selector | Không bị webhook áp policy ngoài ý muốn. |
| `--dry-run=server` | Không gây side effect không hợp lệ; request được xử lý theo khai báo. |
| Một API version hoặc schema được bản đích hỗ trợ | Webhook xử lý conversion/version nhất quán, không bỏ sót rule. |
| Service webhook bị down hoặc timeout trong môi trường thử | `Fail` hay `Ignore` tạo hành vi đúng với thiết kế và được cảnh báo. |
| Load tăng, rolling update webhook | Admission latency và tỷ lệ lỗi vẫn trong mục tiêu. |

## 8. Kế hoạch canary nâng cấp và điều kiện dừng

Một nâng cấp an toàn nên có **baseline**, phạm vi canary và tiêu chí dừng trước khi thay đổi control plane production.

### Giai đoạn A — Kiểm tra trước nâng cấp

1. Chốt phiên bản nguồn/đích, hỗ trợ version skew, release notes, API removals, feature gate lifecycle và compatibility matrix của add-on.
2. Chụp cấu hình gate/default và WebhookConfiguration hiện tại; xác định workload nhạy cảm với admission, networking, scheduling hoặc storage.
3. Kiểm tra backup/restore etcd theo quy trình cluster, kế hoạch phục hồi control plane và cách quay lại cấu hình webhook/operator trước đó.
4. Kiểm thử ở môi trường có workload/CRD/webhook tương đương production; lưu bằng chứng `dry-run`, create/update/delete có kiểm soát và tình huống Service webhook unavailable.
5. Chuẩn bị dashboard: API request error/latency, audit webhook denial, admission duration/rejection, etcd, scheduling, Pod Pending/Ready và SLO ứng dụng.

### Giai đoạn B — Nâng cấp theo kế hoạch được hỗ trợ

- Nâng control plane theo **quy trình chính thức của distribution/kubeadm/provider**, giữ quorum etcd và đường API HA.
- Phối hợp add-on và webhook controller theo version compatibility do nhà cung cấp cung cấp; với những thành phần cần cập nhật trước, chuẩn bị trước khi đổi API server.
- Canary một nhóm node/workload theo version skew hợp lệ; dùng `cordon/drain` và PodDisruptionBudget, capacity khi có thể.
- Theo dõi canary qua thời gian đủ để phát hiện request bình thường và request hiếm như deploy, scale, rotate cert, create/delete CRD.
- Chỉ mở rộng nâng cấp khi lỗi, latency và hành vi admission nằm trong ngưỡng chấp nhận.

**Không lấy trạng thái `kubectl get nodes` tất cả `Ready` làm tiêu chí duy nhất để kết thúc.** Hãy kiểm tra **thao tác ghi API được phép**, webhook và reconciliation thật của workload.

### Giai đoạn C — Kiểm chứng sau nâng cấp

~~~bash
kubectl version
kubectl get nodes -o wide
kubectl get --raw='/readyz?verbose'
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get deployment -A
kubectl get pods -A --field-selector=status.phase=Pending
kubectl get events -A --sort-by=.lastTimestamp
~~~

Bên cạnh đó phải chạy lại bộ thử **server dry-run và create/update/delete** trong phạm vi có quyền; quan sát ít nhất một Deployment rollout có readiness, một workload dùng CNI/CSI/CRD quan trọng, hệ thống admission và lỗi API. Kết quả cần đối chiếu trực tiếp với baseline đã chụp.

### Tiêu chí dừng/ứng phó gợi ý

| Tín hiệu | Ý nghĩa | Phản ứng |
| --- | --- | --- |
| API `readyz` thất bại hoặc lỗi `5xx` gia tăng | Control plane chưa ổn định; có thể liên quan etcd/TLS/thành phần API. | Dừng mở rộng, khoanh vùng component/endpoint và khôi phục theo runbook. |
| `failed calling webhook` tăng sau upgrade | Webhook Service, TLS, timeout hoặc AdmissionReview mismatch. | Kiểm tra WebhookConfiguration, endpoint, log webhook, TLS và version handler. |
| Nhiều request `Forbidden` hoặc bị policy deny bất thường | RBAC/admission/default behavior có thay đổi. | Đối chiếu danh tính, matching rule, policy và API object thực tế. |
| Pod canary Pending/NotReady | Scheduling, runtime, CNI/CSI hoặc admission tạo Pod có vấn đề. | `describe pod`, event, kubelet/CNI/CSI logs, so với baseline. |
| API lỗi khi webhook tạm xuống | Failure policy và high availability không phù hợp mục tiêu. | Dừng nâng cấp; khôi phục webhook, điều chỉnh policy có phê duyệt. |

## 9. Xử lý sự cố webhook sau nâng cấp

**Tình huống:** sau khi nâng API server, `kubectl get deployments` hoạt động nhưng `kubectl apply -f deployment.yaml` trả lỗi:

~~~text
Error from server (InternalError): failed calling webhook ...
~~~

Không nên coi lỗi này là “Deployment hỏng” hoặc vội đổi `failurePolicy: Ignore`. Quy trình kiểm tra:

1. **Ghi nhận full error đã lược bỏ dữ liệu nhạy cảm** và operation, namespace, resource, thời điểm. Chú ý các từ `x509`, `connection refused`, `context deadline exceeded`, `no endpoints available`, `invalid AdmissionReview`.
2. **Xác định WebhookConfiguration match request**: `rules`, `matchPolicy`, selector, `admissionReviewVersions`, `failurePolicy`, `timeoutSeconds`, `clientConfig`.
3. **Kiểm tra Service và endpoint**: webhook Pod Ready? Service port/path đúng? CA bundle và server cert SAN phù hợp? API server có route đến Service không?
4. **Đọc webhook logs và audit**: request có tới handler? Có parse được version, GVK và object? Có crash, hết timeout, 5xx hoặc chính sách từ chối rõ ràng?
5. **Tái hiện bằng server dry-run** trên resource không nhạy cảm; thử CREATE và UPDATE nếu phù hợp. Ghi kết quả so với bản trước nâng cấp.
6. **Khôi phục có kiểm soát**: sửa cấu hình chứng chỉ/Service/handler hoặc triển khai bản webhook tương thích. Nếu cần giảm ảnh hưởng tạm thời, thay selector/failurePolicy chỉ sau khi đánh giá mục tiêu bảo mật và được phép thay policy.

Các lưu ý:

- Thay `failurePolicy: Ignore` có thể **cho lọt request không được policy kiểm tra**, dẫn đến vi phạm kiểm soát bảo mật. Đây là quyết định vận hành có rủi ro rõ ràng.
- Nếu webhook không còn đáp ứng vì lỗi nâng cấp, **rollback phiên bản webhook/operator hoặc khôi phục cấu hình tương thích** có thể thực tế hơn hạ phiên bản API server.
- Việc **downgrade Kubernetes** thường không được bảo đảm hoặc có giới hạn nghiêm ngặt; không lập kế hoạch “rollback toàn cluster” nếu chưa có quy trình hỗ trợ được kiểm chứng.
- Nếu webhook chặn cả resource cần thiết để sửa chính webhook, cần dùng quy trình break-glass đã chuẩn bị, có audit và giới hạn thay đổi.
- Kiểm tra lại deployment workload và resource đã thất bại khi request được mở lại; Kubernetes không tự đảm bảo mọi lần apply bị từ chối đã được thử lại.

## 10. Bài thực hành: thay đổi tương thích trước một nâng cấp minor

**Bối cảnh giả định:** cluster đang có một validating webhook cho `apps/v1 Deployments` ở namespace gắn nhãn `policy.example.internal/enforce=true`. Webhook chạy 2 replicas, cấu hình `failurePolicy: Fail`, timeout 3 giây. Nhóm sắp nâng cấp control plane và một operator phụ thuộc admission webhook.

Người học nhận ba quan sát:

- Nhóm vận hành phát hiện một **feature gate** đang đặt bằng cờ thủ công, nhưng tài liệu của phiên bản đích cho biết tùy chọn đó sẽ không còn cấu hình được.
- Một số manifest trong Git bỏ trống field mà bản đích đổi **default**.
- Webhook dùng HTTPS Service, nhưng handler chỉ test `CREATE` và giả định tất cả AdmissionReview đều có object mới; không có test cho `UPDATE`, `DELETE` hay dry-run.

**Nhiệm vụ:**

1. Điền bảng **component / gate / trạng thái bản nguồn / mặc định bản đích / tương thích / hành động** từ tài liệu release của phiên bản cụ thể đã được chỉ định.
2. Dùng API discovery để tìm phiên bản được phục vụ, xác định trường đang thiếu trong manifest mẫu và viết ca thử server dry-run trước/sau nâng cấp.
3. Kiểm tra WebhookConfiguration: rules đang match operations nào; `admissionReviewVersions`, `sideEffects`, timeout/failurePolicy và TLS Service đã hợp lệ chưa.
4. Thêm kịch bản thử webhook unavailable, handler nhận `UPDATE`, response `uid` hợp lệ, TLS certificate gần hết hạn và request không match selector.
5. Đề xuất **điều kiện dừng** có thể đo (chẳng hạn request tạo Deployment thất bại ngoài ngưỡng, API admission latency tăng, webhook endpoint không Ready); viết runbook khôi phục webhook có kiểm soát.

**Kết quả đạt yêu cầu:** giải thích được vì sao gate cũ cần bỏ khỏi cấu hình, trường default cần thể hiện tường minh hoặc được thử tương thích, và webhook phải đáp ứng đúng contract của API server đích. Người học phải nêu bằng chứng thực nghiệm, không chỉ khẳng định “version mới đã tương thích”.

## 11. Bảng kiểm trước khi đánh dấu nâng cấp hoàn tất

| Câu hỏi | Bằng chứng tối thiểu |
| --- | --- |
| Đã chọn đường nâng cấp và version skew hợp lệ? | Tài liệu hỗ trợ đúng version, kế hoạch từng component và add-on. |
| Đã rà feature gate theo từng component? | Bảng nguồn/đích: giai đoạn, default, gate còn cấu hình được, dependencies. |
| Đã rà thay đổi mặc định quan trọng? | Manifest/Config đối chiếu, dry-run và behavior test trên bản đích. |
| Có API version bị remove/deprecate đang được dùng? | API discovery, audit/metric, quét template và client/operator đang gọi. |
| Webhook registration còn hợp lệ? | WebhookConfiguration được API server đích chấp nhận; rules/versions phù hợp. |
| AdmissionReview handler tương thích? | Test v1 request/response, uid, conversion, update/delete, dry-run, mutation nếu có. |
| TLS và mạng API server → webhook ổn định? | CA/SAN/endpoint đúng, Service Ready, latency/timeout có đo đạc. |
| Failure policy và timeout đã kiểm thử? | Trường hợp webhook down có kết quả phù hợp chính sách bảo mật và yêu cầu khả dụng. |
| Có HA, capacity và PDB cho webhook? | Replicas phân tán hợp lý, resources, rollout có readiness và đủ chỗ. |
| Có kế hoạch ứng phó khi admission lỗi? | Runbook xác định owner, log/audit, điểm dừng và phương án khôi phục. |
| Đã kiểm thử workload thực tế sau nâng cấp? | Canary create/update/delete, rollout, networking/storage/CRD, SLO đối chiếu baseline. |

**Ghi nhớ:** nâng cấp Kubernetes là kiểm tra **hợp đồng hành vi** giữa nhiều phiên bản thành phần. Đọc feature gate theo từng component và đúng bản phát hành, kiểm chứng thay đổi mặc định trên object/runtime thật, rồi thử webhook trên cả **đường thành công lẫn đường lỗi**. Một cluster chỉ được coi là ổn định khi API thực hiện được thao tác mong muốn, admission hoạt động đúng chính sách và workload tiếp tục đạt mục tiêu khả dụng sau thay đổi.
