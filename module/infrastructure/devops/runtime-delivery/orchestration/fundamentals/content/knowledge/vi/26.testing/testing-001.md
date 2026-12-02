# Kiểm tra cú pháp, schema và chính sách của khai báo

Khai báo Kubernetes thường được viết bằng YAML hoặc sinh ra từ Helm, Kustomize và các công cụ triển khai. Một file YAML có thể đúng cú pháp nhưng vẫn chứa API version không được cluster hỗ trợ; object có thể đúng schema nhưng vi phạm quy tắc bảo mật của tổ chức; manifest có thể vượt qua mọi bước kiểm tra tĩnh nhưng vẫn bị API server từ chối bởi admission policy. Vì vậy, kiểm tra khai báo cần nhiều lớp và phải chạy trên đúng artifact sẽ được triển khai.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần biết cách kiểm tra cú pháp YAML, xác thực schema Kubernetes, đánh giá chính sách bảo mật và tài nguyên, kiểm tra manifest sau khi render, rồi dùng server-side dry-run để xác nhận khả năng được API server chấp nhận. Kết quả kiểm tra cần gắn với phiên bản Kubernetes, CRD và policy thực tế của môi trường đích.

## 1. Bốn lớp kiểm tra cần phân biệt

Một quy trình validation tốt tách bốn câu hỏi:

1. **Cú pháp:** file có parse được thành cấu trúc YAML/JSON hợp lệ không?
2. **Schema:** object có đúng cấu trúc API, kiểu dữ liệu, trường bắt buộc và API version được hỗ trợ không?
3. **Policy:** object có tuân thủ quy tắc bảo mật, tài nguyên, naming và vận hành của tổ chức không?
4. **Admission:** API server của cluster đích có chấp nhận object sau khi áp dụng defaulting và admission controls không?

~~~mermaid
flowchart TD
    A["Source YAML / Helm / Kustomize"] --> B["Render manifest cuối"]
    B --> C["Parse và lint YAML"]
    C --> D["Validate Kubernetes schema"]
    D --> E["Policy as Code"]
    E --> F["Server-side dry-run"]
    F --> G{"API server chấp nhận?"}
    G -->|"Không"| H["Đọc lỗi và sửa manifest/policy"]
    H --> C
    G -->|"Có"| I["Review và triển khai"]
    I --> J["Kiểm tra rollout và runtime"]
~~~

Các lớp có thể phát hiện loại lỗi khác nhau. YAML parser phát hiện indentation sai hoặc cấu trúc không hợp lệ. Schema validator phát hiện replicas có kiểu string thay vì integer. Policy engine phát hiện container bật privileged hoặc thiếu resource requests. Server-side dry-run phát hiện API version không có trong cluster, CRD chưa được cài hoặc admission webhook từ chối request.

Vượt qua validation không chứng minh ứng dụng chạy tốt. Readiness, scheduling, network, storage, dependency và runtime behavior vẫn cần kiểm thử sau đó.

## 2. Kiểm tra cú pháp YAML trước tiên

YAML là định dạng có ý nghĩa theo indentation. Một khoảng trắng sai có thể làm thay đổi cấu trúc object hoặc khiến file không parse được. Kubernetes nhận object dạng JSON qua API; YAML được chuyển đổi sang cấu trúc tương ứng trước khi gửi.

Các lỗi thường gặp:

- Dùng tab thay cho spaces để thụt lề.
- Đặt spec, metadata hoặc containers sai cấp.
- Viết list item không cùng indentation.
- Quên dấu hai chấm hoặc đặt dấu gạch đầu dòng sai vị trí.
- Dùng giá trị chuỗi ở trường cần boolean, integer hoặc object.
- Khai báo key trùng lặp khiến parser hoặc tool xử lý khác nhau.
- Dùng ký tự đặc biệt mà không quote khi cần.
- Trộn nhiều YAML document nhưng quên separator hoặc đặt separator sai vị trí.

Ví dụ lỗi kiểu dữ liệu:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: "3"
~~~

replicas là integer trong schema Deployment. Một số parser vẫn đọc giá trị có quote thành chuỗi hợp lệ về mặt YAML; schema validation mới phát hiện kiểu không đúng. Sửa thành:

~~~yaml
spec:
  replicas: 3
~~~

### 2.1. Quy tắc quote và kiểu dữ liệu

Nên viết rõ kiểu dữ liệu theo schema:

~~~yaml
spec:
  replicas: 3
  paused: false
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 600
~~~

Các trường như label, annotation, port name và image reference thường là string. Các trường boolean phải dùng true hoặc false; trường số phải dùng dạng số khi schema yêu cầu integer/number.

Khi giá trị có thể bị YAML parser diễn giải đặc biệt, dùng quote để biểu đạt rõ ý định. Ví dụ version, account ID hoặc chuỗi có số 0 ở đầu nên được giữ dưới dạng string:

~~~yaml
metadata:
  labels:
    release: "0012"
    environment: "production"
~~~

Không quote tất cả mọi thứ một cách máy móc. Mục tiêu là khớp kiểu dữ liệu mà API schema mong đợi.

### 2.2. Dùng yamllint

yamllint kiểm tra cú pháp và các quy ước trình bày như indentation, trailing spaces, line length và key formatting.

~~~bash
yamllint .
yamllint k8s/deployment.yaml
~~~

Có thể dùng file cấu hình .yamllint để thống nhất quy tắc trong repository. Lint giúp file dễ đọc và phát hiện lỗi cấu trúc, nhưng không biết mọi trường Kubernetes có đúng schema hay không.

Ví dụ một file có thể vượt qua yamllint nhưng vẫn khai báo apiVersion không tồn tại hoặc đặt spec.replicas sai kiểu. Vì vậy, lint chỉ là bước đầu.

### 2.3. YAML nhiều document

Một file có thể chứa nhiều object được ngăn cách bằng ---:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
~~~

Mỗi document phải được parse và validate riêng. Kiểm tra chỉ document đầu tiên có thể bỏ sót lỗi ở các object phía sau. Đảm bảo công cụ lint/schema validator xử lý toàn bộ file và pipeline không vô tình chỉ truyền một phần output.

## 3. Xác thực schema Kubernetes

Schema mô tả cấu trúc API mà Kubernetes chấp nhận: apiVersion, kind, metadata, spec, kiểu dữ liệu, trường bắt buộc và các ràng buộc cấu trúc. Schema phụ thuộc phiên bản Kubernetes và API được cài đặt.

Ví dụ Deployment thuộc apps/v1; một số API cũ đã bị loại bỏ qua các phiên bản Kubernetes. Manifest có thể từng chạy trên cluster cũ nhưng không còn hợp lệ trên cluster mới.

### 3.1. Chọn đúng Kubernetes version

Khi kiểm tra schema, cần xác định version của cluster mục tiêu:

~~~bash
kubectl version
kubectl api-versions
kubectl api-resources
~~~

kubectl version cho biết phiên bản client/server; api-versions liệt kê API group/version được phục vụ; api-resources liệt kê resource type hiện có trong cluster.

Không dùng schema của phiên bản mới nhất nếu production đang chạy phiên bản cũ hơn. Ngược lại, không kiểm tra theo cluster cũ nếu workload sẽ triển khai lên cluster đã nâng cấp và loại bỏ API deprecated.

Trong môi trường có nhiều cluster, kiểm tra theo từng version hoặc theo version thấp nhất mà manifest cần hỗ trợ. Có thể dùng CI matrix để validate cùng bộ manifest trên nhiều Kubernetes version mục tiêu.

### 3.2. Dùng kubeconform

kubeconform kiểm tra manifest theo JSON schema của Kubernetes. Ví dụ:

~~~bash
kubeconform \
  -strict \
  -summary \
  -kubernetes-version 1.30.0 \
  k8s/
~~~

Cần thay version ví dụ bằng phiên bản Kubernetes mục tiêu. Cờ strict giúp phát hiện field không được schema định nghĩa thay vì âm thầm chấp nhận; summary tổng hợp kết quả theo file.

Schema validator kiểm tra cấu trúc theo schema, nhưng không thể thay thế API server. Nó có thể không biết CRD riêng của cluster nếu chưa được cung cấp schema tương ứng, và không thực thi mọi admission webhook hoặc policy runtime.

### 3.3. API version deprecated hoặc removed

Trước khi nâng cấp cluster, kiểm tra manifest và chart có còn dùng API version bị deprecated/removed không. Ví dụ một số API Ingress, PodSecurityPolicy hoặc autoscaling cũ đã thay đổi qua các bản Kubernetes.

Quy trình nâng cấp nên gồm:

- Quét manifest trong repository.
- Render Helm chart/Kustomize overlays của từng môi trường.
- Validate với schema version mới.
- Kiểm tra CRD và controller tương thích.
- Thử server-side dry-run trên cluster staging đã nâng cấp.
- Kiểm thử rollout và hành vi controller trước production.

Không thay apiVersion chỉ để làm validator xanh. Cần kiểm tra schema và semantics của API mới vì tên trường, defaulting hoặc behavior có thể thay đổi.

## 4. CRD và schema của API mở rộng

Custom Resource Definition (CRD) mở rộng Kubernetes API bằng resource do controller/operator định nghĩa, ví dụ Certificate, ExternalSecret, Prometheus hoặc HTTPRoute tùy thành phần được cài đặt.

Schema của CRD nằm trong spec.versions[].schema.openAPIV3Schema. Validator chỉ hiểu CRD nếu có schema tương ứng. Nếu schema không có sẵn, công cụ có thể báo missing schema hoặc bỏ qua object theo cấu hình; không nên xem việc bỏ qua là PASS.

Cần kiểm tra:

- CRD đã được cài trên cluster mục tiêu chưa?
- apiVersion và kind có đúng với CRD version được served không?
- CRD có bật version đó cho storage/served phù hợp không?
- Schema có validation, enum, required fields và default đúng không?
- Controller/operator tương ứng có được triển khai và tương thích không?
- Có conversion webhook hoặc admission webhook cần thiết không?

Ví dụ kiểm tra CRD:

~~~bash
kubectl get crd
kubectl get crd certificates.cert-manager.io -o yaml
kubectl explain certificate --api-version=cert-manager.io/v1
~~~

Tên CRD trong ví dụ giả định cert-manager đã được cài. kubectl explain truy vấn schema mà API server công bố; nó không chứng minh controller xử lý resource đúng sau khi object được tạo.

### 4.1. Kiểm tra CRD trong CI

Có thể cung cấp schema CRD cho kubeconform thông qua schema location hoặc lưu schema versioned trong repository. Cần pin schema theo đúng phiên bản operator được triển khai.

Không lấy schema mới nhất một cách tự động nếu production dùng operator cũ. Nếu CRD thay đổi, cần kiểm tra thứ tự nâng cấp CRD/controller và backward compatibility của custom resource hiện có.

### 4.2. Server-side dry-run cho CRD

Server-side dry-run chỉ hoạt động khi API server đã nhận biết CRD và các webhook liên quan hỗ trợ dry-run đúng cách. Nếu CRD chưa được cài, API server báo no matches for kind hoặc resource type không được phục vụ.

Nếu admission webhook khai báo sideEffects không tương thích dry-run, request có thể bị từ chối. Cần triển khai CRD/controller/webhook trên môi trường test trước khi validate custom resources.

## 5. Kiểm tra manifest sau khi render

Nhiều repository không lưu Deployment cuối cùng dưới dạng YAML tĩnh. Manifest có thể được sinh ra từ Helm, Kustomize, Jsonnet hoặc template engine. Vì vậy, cần validate output đã render với đúng values và overlay của môi trường.

### 5.1. Helm

Các bước thường dùng:

~~~bash
helm lint ./charts/catalog
helm template catalog ./charts/catalog \
  --namespace production \
  --values values-production.yaml \
  --include-crds \
  > rendered.yaml

kubeconform \
  -strict \
  -summary \
  -kubernetes-version 1.30.0 \
  rendered.yaml
~~~

helm lint kiểm tra chart và một số quy tắc cấu trúc. helm template render template thành Kubernetes manifest. Kubeconform kiểm tra schema của output đã render.

Cần kiểm tra đúng values file, release name, namespace và chart dependency. Một chart có thể lint thành công nhưng render ra manifest sai do values production hoặc template condition khác.

Không đưa secret thật vào values file được lưu trong CI artifact. Dùng placeholder hoặc secret injection phù hợp khi render; tránh lưu rendered manifest chứa dữ liệu nhạy cảm trong log.

### 5.2. Kustomize

Với Kustomize, kiểm tra output của overlay:

~~~bash
kubectl kustomize overlays/production > rendered.yaml

kubeconform \
  -strict \
  -summary \
  -kubernetes-version 1.30.0 \
  rendered.yaml
~~~

Không chỉ validate base/ nếu production overlay thêm patch, image digest, namespace, resource limits hoặc policy khác. Cũng cần validate overlay staging/dev nếu chúng có cấu hình riêng.

### 5.3. Render đúng artifact sẽ deploy

Một lỗi phổ biến là validate file source nhưng CD lại dùng values hoặc overlay khác. Kết quả CI xanh không đại diện cho manifest thực tế được triển khai.

Nên tạo rendered artifact một lần trong pipeline, lưu checksum hoặc metadata và chuyển chính output đó qua các bước policy/server validation. Nếu CD render lại, phải bảo đảm cùng chart version, values, Kustomize version và input commit.

## 6. Kiểm tra chính sách bằng Policy as Code

Schema chỉ trả lời object có đúng cấu trúc API hay không. Tổ chức thường cần thêm quy tắc riêng:

- Container phải chạy non-root.
- Không được dùng privileged mode hoặc host namespace ngoài ngoại lệ.
- Phải drop Linux capabilities không cần thiết.
- Phải khai báo CPU/memory requests và limits.
- Image phải đến từ registry được phép và pin digest theo policy.
- Workload production phải có readiness/liveness probes phù hợp.
- Namespace, labels, owner và cost-center phải được khai báo.
- Không được mount hostPath nhạy cảm.
- Workload phải tuân thủ quota, security baseline và network policy.

Policy as Code đưa các quy tắc này thành mã có thể chạy tự động trong CI và/hoặc admission trên cluster. Điều này giúp phát hiện vi phạm trước khi triển khai và giảm khác biệt giữa môi trường.

### 6.1. Phân biệt policy admission và policy runtime

Một số policy kiểm tra object lúc tạo/cập nhật, ví dụ cấm privileged Pod. Những policy khác thực thi hành vi runtime, ví dụ NetworkPolicy giới hạn traffic hoặc runtime security phát hiện syscall bất thường.

NetworkPolicy không phải admission schema validation. Nó kiểm soát luồng mạng sau khi workload được tạo; cần kiểm tra cả cấu hình policy lẫn khả năng enforcement của CNI.

### 6.2. Ví dụ policy với Conftest/OPA

Conftest có thể chạy policy Rego trên manifest YAML/JSON. Ví dụ policy đơn giản yêu cầu mọi container trong Deployment có CPU request:

~~~rego
package kubernetes.workloads

deny contains msg if {
    input.kind == "Deployment"
    some container in input.spec.template.spec.containers
    not container.resources.requests.cpu
    msg := sprintf(
        "Deployment %s: container %s thiếu CPU request",
        [input.metadata.name, container.name],
    )
}
~~~

Lưu policy trong thư mục policy/, sau đó chạy:

~~~bash
conftest test rendered.yaml --policy policy/
~~~

Ví dụ dùng cú pháp Rego v1 và chỉ kiểm tra Deployment cùng CPU request để minh họa. Policy thực tế cần xử lý StatefulSet, DaemonSet, Job, CronJob, initContainers và các dạng workload khác; cần quyết định có bắt buộc request/limit cho sidecar hay không. Hãy pin phiên bản Conftest/OPA tương thích với cú pháp policy đã chọn.

Policy Rego cần được kiểm thử bằng positive/negative fixtures. Một policy luôn PASS hoặc không match đúng object sẽ tạo cảm giác an toàn giả.

### 6.3. Ví dụ policy cho Pod Security

Một policy bảo mật có thể yêu cầu:

| Quy tắc | Lý do |
|---|---|
| runAsNonRoot: true | Tránh chạy process bằng UID 0 nếu không cần. |
| allowPrivilegeEscalation: false | Ngăn tiến trình tự nâng quyền qua cơ chế cho phép. |
| capabilities.drop: ["ALL"] | Loại bỏ quyền Linux không cần thiết. |
| seccompProfile.type: RuntimeDefault | Dùng syscall filter mặc định của runtime. |
| Không privileged: true | Giảm quyền truy cập host/kernel. |
| Không hostPID, hostNetwork, hostIPC | Tránh chia sẻ namespace của node. |
| Không mount hostPath nhạy cảm | Hạn chế truy cập filesystem host. |

Kubernetes Pod Security Admission cung cấp các mức Pod Security Standards như privileged, baseline và restricted. Có thể cấu hình namespace để enforce, audit hoặc warn. Policy engine như Kyverno hoặc Gatekeeper có thể bổ sung quy tắc chi tiết hơn.

### 6.4. Policy phải có ngoại lệ được quản lý

Một số workload hạ tầng cần quyền đặc biệt, ví dụ CNI, storage plugin hoặc node agent. Không nên áp dụng ngoại lệ toàn cluster chỉ để một Pod chạy được.

Ngoại lệ cần ghi rõ workload và namespace được phép, quyền hoặc field được miễn, lý do kỹ thuật và owner, node/cluster scope, thời hạn xem xét hoặc ngày hết hiệu lực, biện pháp giảm thiểu và audit.

Không cho team tự thêm label để bỏ qua policy nếu label đó không được bảo vệ bằng RBAC/admission.

## 7. Server-side dry-run: hỏi API server trước khi ghi

kubectl apply --dry-run=server gửi request đến API server với dry-run option. API server thực hiện authentication, authorization, schema validation, defaulting và admission chain có hỗ trợ dry-run, nhưng không lưu object như một lần apply thông thường.

Ví dụ:

~~~bash
kubectl apply --dry-run=server -f rendered.yaml
~~~

Có thể dùng cho một thư mục hoặc nhiều file:

~~~bash
kubectl apply --dry-run=server -f k8s/
~~~

Lợi ích:

- Kiểm tra API version và schema mà cluster đang phục vụ.
- Chạy admission plugins và webhook có hỗ trợ dry-run.
- Phát hiện policy từ chối object.
- Kiểm tra quyền của identity chạy CI.
- Nhận phản hồi từ cluster đích mà không lưu object.

Server-side dry-run cần quyền tương ứng để gửi request; một số admission webhook phải khai báo sideEffects: None hoặc NoneOnDryRun. Nếu webhook không hỗ trợ dry-run, API server có thể từ chối request thay vì bỏ qua webhook đó.

### 7.1. Client-side dry-run không tương đương server-side

~~~bash
kubectl apply --dry-run=client -f rendered.yaml
~~~

Client-side dry-run hữu ích để xem cách kubectl xử lý object phía client, nhưng không gọi admission chain trên cluster. Nó không xác nhận policy webhook, CRD hiện có hoặc quyền thực tế của identity triển khai.

Không dùng client-side dry-run làm bằng chứng cuối cùng rằng cluster sẽ chấp nhận manifest.

### 7.2. Dry-run không phải triển khai thử

Server-side dry-run không lưu object và không khởi chạy Pod. Vì vậy, nó không kiểm tra image có pull được từ registry không, scheduler có tìm được node phù hợp không, PVC có bind/attach được không, container có start và pass probes không, Service có route đến endpoint không, hoặc controller/operator có reconcile resource đúng không.

Các bước này cần integration test hoặc triển khai trên cluster test/staging.

### 7.3. Server-side apply và field ownership

kubectl apply --server-side dùng Server-Side Apply để quản lý field ownership qua managedFields. --dry-run=server chỉ kiểm tra request ở chế độ dry-run; nó không chứng minh một lần apply thực tế sẽ không gặp conflict field ownership hoặc conflict với manager khác trong mọi trường hợp.

Nếu pipeline dùng Server-Side Apply, có thể kiểm tra hành vi bằng server-side dry-run với cùng field manager:

~~~bash
kubectl apply \
  --server-side \
  --dry-run=server \
  --field-manager=ci-validation \
  -f rendered.yaml
~~~

Nếu có conflict, xem managedFields và xác định manager sở hữu field. Không dùng --force-conflicts tự động trong CI để làm cho validation xanh; đó là quyết định ghi đè quyền sở hữu field và có thể làm thay đổi cấu hình do controller hoặc team khác quản lý.

## 8. ValidatingAdmissionPolicy và admission webhook

Kubernetes có thể áp dụng policy tại API server thông qua admission plugin, ValidatingAdmissionPolicy dùng CEL hoặc webhook bên ngoài.

### 8.1. ValidatingAdmissionPolicy

ValidatingAdmissionPolicy cho phép khai báo điều kiện CEL để kiểm tra object. Ví dụ có thể yêu cầu Pod không bật hostNetwork hoặc container không bật privileged. Khả năng và API version phụ thuộc phiên bản Kubernetes; cần kiểm tra cluster có hỗ trợ API tương ứng.

Ví dụ minh họa một policy từ chối Pod dùng hostNetwork:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: deny-host-network
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: "!has(object.spec.hostNetwork) || object.spec.hostNetwork == false"
      message: "Pod không được phép dùng hostNetwork"
~~~

Để policy có hiệu lực, cần một ValidatingAdmissionPolicyBinding tham chiếu policy và xác định phạm vi áp dụng. Tạo policy object mà không có binding sẽ không tự áp dụng rule cho request.

Ví dụ binding chỉ áp dụng policy cho Pod trong namespace production:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: deny-host-network-production
spec:
  policyName: deny-host-network
  validationActions:
    - Deny
  matchResources:
    namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: production
~~~

Policy và binding cần được cài trên cluster có hỗ trợ API version này. Namespace selector dùng label tên namespace do Kubernetes tự gắn; nếu tổ chức dùng selector khác, cần xác minh label thực tế và quyền sửa namespace.

failurePolicy: Fail khiến request bị từ chối nếu policy evaluation gặp lỗi theo semantics của API. Điều này tăng tính fail-closed nhưng cũng có thể ảnh hưởng khả năng tạo workload khi policy lỗi; cần thử nghiệm và có kế hoạch vận hành.

### 8.2. Admission webhook

Webhook nhận AdmissionReview từ API server và trả quyết định allow/deny hoặc mutation. Ví dụ Kyverno và Gatekeeper có thể triển khai policy theo namespace, kind, label hoặc field.

Khi kiểm tra webhook:

- Service webhook có endpoint Ready.
- TLS certificate và CA bundle hợp lệ.
- rules match đúng operation/resource.
- namespaceSelector và objectSelector không vô tình bỏ qua phạm vi cần bảo vệ.
- failurePolicy phù hợp mức độ quan trọng.
- timeoutSeconds hợp lý.
- sideEffects khai báo đúng để hỗ trợ dry-run.
- Webhook có đủ capacity và monitoring.

Webhook không hoạt động có thể khiến API request bị chậm hoặc bị từ chối tùy failurePolicy. Cần giám sát latency, error rate và availability của admission components.

## 9. Kiểm tra policy trong CI và cluster phải nhất quán

Chạy Conftest/Kyverno CLI trong CI giúp feedback sớm, nhưng cluster admission vẫn là lớp thực thi cuối. Policy có thể khác phiên bản, khác cấu hình hoặc khác phạm vi giữa CI và cluster.

Một chiến lược:

1. Lưu policy cùng repository hoặc versioned policy bundle.
2. CI chạy đúng version policy dùng ở cluster.
3. Test policy bằng manifest hợp lệ và manifest vi phạm.
4. Server-side dry-run trên cluster staging.
5. Admission policy production enforce cùng rule đã được kiểm chứng.
6. Theo dõi audit/warn trước khi chuyển policy mới sang enforce.
7. Quản lý ngoại lệ bằng review và expiry.

Không chỉ dựa vào CI vì người dùng có thể tạo object trực tiếp bằng kubectl, Helm hoặc controller. Admission trên cluster giúp enforce với nhiều nguồn request khác nhau.

## 10. Kiểm tra các trường quan trọng theo loại workload

Policy nên phù hợp từng workload kind. Một số trường cần kiểm tra:

| Workload | Trường cần chú ý |
|---|---|
| Deployment | selector khớp template labels, replicas, strategy, probes, requests/limits, securityContext. |
| StatefulSet | serviceName, volumeClaimTemplates, updateStrategy, podManagementPolicy và storage. |
| DaemonSet | nodeSelector/affinity, tolerations, resource requests, host access và rollout strategy. |
| Job | completions, parallelism, backoffLimit, activeDeadlineSeconds, restartPolicy. |
| CronJob | schedule, timeZone nếu dùng, concurrencyPolicy, startingDeadlineSeconds và jobTemplate. |
| Service | selector, port/targetPort, type và annotation phụ thuộc provider. |
| Ingress/HTTPRoute | host/path, parentRefs/ingressClass, backend Service và TLS. |
| PVC | accessModes, storageClassName, requests.storage và volume mode. |
| NetworkPolicy | podSelector, ingress/egress, namespaceSelector và policyTypes. |
| Pod | securityContext, probes, image reference, resources, volumes và serviceAccountName. |

Không áp dụng một policy chung một cách máy móc. Ví dụ Job có thể không cần readiness probe như API; DaemonSet hạ tầng có thể cần hostPath. Ngoại lệ phải dựa trên nhu cầu đã xác minh và được giới hạn.

### 10.1. Kiểm tra selector và label consistency

Deployment selector phải khớp labels trong Pod template. Nếu selector không khớp, API server có thể từ chối object. Nếu selector quá rộng, controller có thể quản lý nhầm Pod.

Service selector cần khớp label Pod dự kiến. Schema validation không thể luôn chứng minh Service sẽ có endpoint thực tế vì Pod có thể được tạo sau; integration test hoặc kiểm tra EndpointSlice sau deploy mới xác nhận được.

### 10.2. Kiểm tra probes và tài nguyên

Policy có thể yêu cầu HTTP workload có readiness probe và resource requests. Nhưng probe path/port phải tồn tại trong ứng dụng; schema không kiểm tra endpoint thực sự trả 200. Requests/limits cần phù hợp workload và namespace quota, không nên dùng một giá trị mặc định cho mọi loại ứng dụng.

## 11. Một pipeline validation tham khảo

Pipeline có thể tổ chức theo thứ tự sau:

~~~mermaid
flowchart LR
    A["Checkout commit"] --> B["YAML lint"]
    B --> C["Render Helm/Kustomize"]
    C --> D["Schema validation"]
    D --> E["Policy tests"]
    E --> F["Server-side dry-run"]
    F --> G["Package validation reports"]
    G --> H["Review / deploy"]
~~~

Ví dụ shell:

~~~bash
set -euo pipefail

yamllint k8s/

helm lint ./charts/catalog
helm template catalog ./charts/catalog \
  --namespace production \
  --values values-production.yaml \
  --include-crds \
  > rendered.yaml

kubeconform \
  -strict \
  -summary \
  -kubernetes-version 1.30.0 \
  rendered.yaml

conftest test rendered.yaml --policy policy/

kubectl apply --dry-run=server -f rendered.yaml
~~~

Đây là ví dụ Bash cho pipeline. Cần pin version của yamllint, Helm, kubeconform, Conftest và kubectl. Nếu repository dùng Kustomize thay Helm, thay bước render bằng kubectl kustomize overlays/production.

CI identity cần có quyền đọc/validate API object tương ứng trên cluster test. Không cấp cluster-admin chỉ để dry-run. Dùng Role/ClusterRole có verbs cần thiết theo loại resource và policy; với dry-run CREATE, API authorization vẫn kiểm tra quyền create.

### 11.1. Lưu kết quả kiểm tra

Nên lưu commit SHA và source branch/tag, Kubernetes version mục tiêu, Helm/Kustomize version và values/overlay được dùng, schema validator version và kết quả, policy bundle version, rendered manifest checksum, server-side dry-run result, warning/deprecation report, danh tính CI và thời điểm kiểm tra.

Không lưu Secret plaintext hoặc rendered manifest có credentials trong artifact công khai. Nếu cần lưu manifest đã render, dùng nơi lưu có quyền truy cập và retention phù hợp.

### 11.2. Fail fast nhưng giữ báo cáo hữu ích

Cú pháp YAML có thể kiểm tra rất nhanh nên chạy đầu pipeline. Schema validation tiếp theo; policy checks chạy sau khi có rendered manifest; server-side dry-run chạy cuối khi các bước tĩnh đã đạt.

Nếu một bước fail, pipeline cần hiển thị file, object kind/name và field gây lỗi. Tránh chỉ trả “validation failed” mà không có context. Có thể thu thập report của nhiều job song song, nhưng publish/deploy phải phụ thuộc tất cả gate bắt buộc.

## 12. Đọc lỗi validation và xử lý

| Lỗi | Lớp phát hiện | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|---|
| YAML parse error | Parser/linter | Indentation, tab, dấu hai chấm hoặc list sai. | Sửa cấu trúc và lint lại. |
| Unknown field | Schema/API server | Field sai tên hoặc không có trong API version. | Kiểm tra schema/version, không bỏ strict mode để che lỗi. |
| Invalid type | Schema/API server | String thay integer/boolean hoặc ngược lại. | Sửa kiểu theo API schema. |
| No matches for kind | API discovery | CRD chưa cài hoặc API version không được serve. | Cài CRD/controller hoặc dùng version được hỗ trợ. |
| Missing schema | Static validator | Validator không có schema CRD. | Cung cấp schema versioned hoặc xác minh bằng API server. |
| Policy violation | Policy engine/admission | Privileged, thiếu requests, registry không được phép. | Sửa object hoặc xin ngoại lệ có kiểm soát. |
| Forbidden | Authorization/admission | CI identity thiếu quyền hoặc policy từ chối. | Phân biệt RBAC với policy; cấp quyền tối thiểu phù hợp. |
| Webhook timeout | Admission | Webhook không sẵn sàng hoặc quá tải. | Kiểm tra service/endpoints, TLS, latency và capacity. |
| Dry-run side effects error | Admission webhook | Webhook không hỗ trợ dry-run theo sideEffects. | Cập nhật webhook hoặc kiểm thử trong môi trường phù hợp. |
| Object accepted nhưng Pod Pending | Scheduler/runtime | Thiếu capacity, taint, affinity, quota hoặc PVC. | Đọc events và kiểm tra scheduling/storage. |

Không sửa lỗi bằng cách bỏ qua validator hoặc thêm annotation bypass toàn cục. Xác định lớp nào từ chối và xử lý đúng nguyên nhân.

## 13. Kiểm tra API và policy trên cluster

Một số lệnh hữu ích:

~~~bash
# Kiểm tra version và API resource
kubectl version
kubectl api-versions
kubectl api-resources

# Xem schema của resource
kubectl explain deployment.spec
kubectl explain pod.spec.securityContext

# Kiểm tra CRD
kubectl get crd
kubectl get crd <crd-name> -o yaml

# Validate mà không ghi object
kubectl apply --dry-run=server -f rendered.yaml

# Xem thay đổi dự kiến so với cluster
kubectl diff -f rendered.yaml

# Kiểm tra policy resources tùy hệ thống cài đặt
kubectl get validatingadmissionpolicies
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
~~~

kubectl diff cần quyền đọc object và có thể gửi dry-run request để tính diff. Nó không thay thế review, và kết quả phụ thuộc cấu hình client/server-side apply. Các lệnh liệt kê policy API chỉ hiển thị loại policy Kubernetes có hỗ trợ; Kyverno/Gatekeeper có CRD và lệnh riêng.

Khi policy từ chối object, đọc message trả về và kiểm tra audit/event nếu có. Admission webhook có thể ghi log riêng; cần kết nối request UID để đối chiếu API server và webhook logs.

## 14. Versioning policy và quản lý thay đổi

Policy cũng là phần mềm cần version, test và review. Thay đổi policy có thể khiến workload đang triển khai được nhưng rollout mới thất bại.

Một quy trình an toàn:

1. Viết policy mới hoặc cập nhật policy hiện có.
2. Tạo positive fixtures cho workload hợp lệ.
3. Tạo negative fixtures cho cấu hình phải bị chặn.
4. Chạy policy test trong CI.
5. Triển khai ở chế độ audit/warn nếu hệ thống hỗ trợ.
6. Quan sát các vi phạm hiện tại và xác định owner.
7. Sửa workload hoặc tạo ngoại lệ có thời hạn.
8. Chuyển sang enforce sau khi đã đánh giá tác động.
9. Theo dõi admission rejection và rollback policy nếu cần.

Khi đổi Kubernetes version, cần test cả schema và admission policy. CEL expression hoặc policy engine có thể phụ thuộc field/API version. CRD upgrade cũng cần được kiểm tra theo thứ tự tương thích.

## 15. Phạm vi và giới hạn của validation

Validation tốt giảm lỗi cấu hình trước khi triển khai nhưng không thay thế kiểm thử runtime.

| Kiểm tra | Có thể xác nhận | Không thể bảo đảm |
|---|---|---|
| YAML lint | Cấu trúc YAML và style cơ bản. | Object đúng Kubernetes schema. |
| Schema validation | Field/type/API structure theo schema đã chọn. | API server/admission hiện tại chấp nhận mọi request. |
| Policy as Code | Tuân thủ quy tắc đã được viết và test. | Policy bao phủ mọi rủi ro hoặc không có false negative. |
| Server-side dry-run | API server chấp nhận request dry-run qua admission chain hỗ trợ. | Pod schedule, image pull, volume mount hoặc app hoạt động. |
| Integration test | Một số tương tác trên cluster test. | Production không có khác biệt về dữ liệu, tải và dependency. |
| Runtime monitoring | Hành vi thực tế sau triển khai. | Không có lỗi chưa xuất hiện trong cửa sổ quan sát. |

Một manifest vượt qua mọi gate vẫn có thể fail do thiếu capacity, image registry outage, Secret sai, storage backend lỗi, network policy hoặc dependency không sẵn sàng. Cần kết hợp validation với rollout health và observability.

## 16. Các lỗi thiết kế thường gặp

- **Chỉ chạy yamllint:** file parse được nhưng schema Kubernetes có thể sai.
- **Chỉ validate source YAML:** Helm/Kustomize render ra object khác với file đã kiểm tra.
- **Dùng schema của phiên bản mới nhất:** production cluster cũ có thể không hỗ trợ API/field đó.
- **Bỏ qua CRD thiếu schema:** validator bỏ qua custom resource nhưng pipeline vẫn báo xanh.
- **Chỉ chạy client-side dry-run:** không kiểm tra admission webhook và policy trên API server.
- **Tin server-side dry-run là integration test:** Pod không được tạo, scheduler/controller không chạy.
- **Không kiểm tra policy negative fixtures:** policy sai hoặc không match mà vẫn PASS.
- **Policy quá rộng:** chặn workload hạ tầng hợp lệ hoặc tạo ngoại lệ không kiểm soát.
- **Policy quá lỏng:** privileged, hostPath hoặc image registry không tin cậy vẫn được chấp nhận.
- **Không pin tool/schema version:** cùng commit nhưng kết quả validation thay đổi theo thời gian.
- **Không lưu rendered artifact:** khó biết chính xác object nào đã được kiểm tra.
- **Cấp cluster-admin cho CI:** tăng blast radius khi pipeline hoặc dependency bị chiếm.
- **Bỏ qua webhook timeout:** có thể khiến deploy thất bại hàng loạt hoặc tạo đường fail-open ngoài dự kiến.
- **Xem NetworkPolicy là admission policy:** network enforcement là hành vi runtime, cần kiểm tra riêng.
- **Không kiểm tra API deprecation trước upgrade:** manifest có thể bị từ chối sau khi cluster nâng cấp.

## 17. Checklist trước khi merge hoặc deploy

- [ ] YAML parse được, indentation nhất quán và không có duplicate key.
- [ ] Mọi document trong file đều được kiểm tra.
- [ ] API version được cluster mục tiêu hỗ trợ.
- [ ] Schema validator dùng đúng Kubernetes version.
- [ ] CRD schema được cung cấp hoặc kiểm tra trên cluster có CRD.
- [ ] Helm chart lint và render với đúng values của môi trường.
- [ ] Kustomize overlay đích đã được build và validate.
- [ ] Policy engine chạy trên rendered manifest.
- [ ] Có positive và negative fixtures cho policy quan trọng.
- [ ] Security policy kiểm tra privileged, host namespaces, capabilities và service account.
- [ ] Resource policy kiểm tra requests/limits, quota và workload-specific exceptions.
- [ ] Image registry/digest tuân thủ policy phát hành.
- [ ] Server-side dry-run chạy trên cluster/version mục tiêu.
- [ ] CI identity có quyền tối thiểu và không cần cluster-admin.
- [ ] Admission webhook hỗ trợ dry-run và có availability phù hợp.
- [ ] Kết quả validation gắn với commit, tool version và rendered checksum.
- [ ] Có bước kiểm tra rollout/runtime sau deploy.

## 18. Câu hỏi tự kiểm tra

1. Vì sao YAML parse thành công chưa chứng minh Kubernetes chấp nhận manifest?
2. Schema validation khác policy validation ở điểm nào?
3. Vì sao phải kiểm tra theo đúng Kubernetes version mục tiêu?
4. CRD schema được lấy từ đâu và điều gì xảy ra nếu validator thiếu schema?
5. Vì sao cần validate output đã render của Helm hoặc Kustomize?
6. Conftest/OPA hoặc Kyverno có thể kiểm tra những quy tắc nào ngoài schema?
7. Server-side dry-run kiểm tra thêm điều gì so với client-side dry-run?
8. Vì sao admission webhook cần khai báo sideEffects phù hợp để hỗ trợ dry-run?
9. ValidatingAdmissionPolicy cần binding như thế nào để rule có hiệu lực?
10. Vì sao NetworkPolicy không thay thế admission policy?
11. Làm thế nào kiểm tra policy có false negative hoặc match nhầm workload?
12. Vì sao manifest được API server chấp nhận vẫn có thể tạo Pod Pending?
13. Những quyền nào CI cần để chạy dry-run mà không cần cluster-admin?
14. Khi nâng cấp Kubernetes, cần kiểm tra lại schema, CRD và policy theo thứ tự nào?

Kiểm tra cú pháp, schema và chính sách của khai báo cần thực hiện trên đúng manifest cuối cùng và đúng môi trường mục tiêu. YAML lint phát hiện lỗi cấu trúc; schema validation kiểm tra API version và kiểu dữ liệu; Policy as Code kiểm tra quy tắc tổ chức; server-side dry-run xác nhận API server và admission chain chấp nhận request. Khi các bước này được version hóa, kiểm thử cả trường hợp hợp lệ lẫn vi phạm và nối với kiểm tra rollout/runtime, nhóm vận hành có thể phát hiện lỗi cấu hình sớm và triển khai workload Kubernetes nhất quán hơn.

