# ValidatingAdmissionPolicy, CEL và điều kiện phiên bản hỗ trợ

## Mục tiêu bài học

Trong Kubernetes, kiểm tra manifest trước khi triển khai không chỉ là bảo đảm YAML đúng cú pháp. Một đối tượng có thể hợp lệ với API schema nhưng vẫn vi phạm chính sách của tổ chức: Deployment yêu cầu quá nhiều replicas, Pod thiếu nhãn chủ sở hữu, workload dùng image không được phê duyệt hoặc một thay đổi vô tình phá ranh giới giữa các môi trường. Kubernetes có **admission control** để đánh giá những yêu cầu này **trước khi trạng thái được lưu vào API server**.

**ValidatingAdmissionPolicy (VAP)** cho phép định nghĩa những quy tắc xác thực theo ngôn ngữ **Common Expression Language (CEL)**, sau đó dùng **ValidatingAdmissionPolicyBinding** để chọn phạm vi áp dụng và hành động khi vi phạm. Điểm mạnh của VAP là quy tắc khai báo, chạy trong cơ chế admission của API server và **không cần triển khai một validating webhook server riêng** cho những điều kiện có thể diễn đạt bằng CEL. Nhưng nó không thay toàn bộ cơ chế authorization, Pod Security Admission, validating webhook hay reconciliation; phiên bản Kubernetes, admission plugin và quyền quản trị phải phù hợp.

Bài thuộc chương **Admission và chính sách** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, tiếp nối Pod, Deployment, Service, RBAC, storage, scheduling và autoscaling. Mục tiêu cuối cùng là viết, thử, quan sát và triển khai policy một cách an toàn theo nguyên tắc **trạng thái mong muốn, phạm vi tối thiểu, có thể kiểm chứng và có đường rollback**.

Sau khi học, bạn có thể:

1. Mô tả vị trí của VAP trong luồng xử lý một yêu cầu đến Kubernetes API server, đặc biệt sau authentication/authorization và các bước mutation cần thiết.
2. Phân biệt `ValidatingAdmissionPolicy` với `ValidatingAdmissionPolicyBinding`, `ValidatingWebhookConfiguration`, Pod Security Admission (PSA), RBAC và CEL trong CRD schema.
3. Viết biểu thức CEL trả về boolean với `object`, `oldObject`, `request`, `namespaceObject`, `params` và `variables` khi ngữ cảnh hỗ trợ.
4. Dùng `matchConstraints`, `matchResources`, `matchConditions`, selectors và resource rules để khống chế chính xác policy đánh giá đối tượng nào.
5. Giải thích khác biệt giữa **validation false**, **lỗi đánh giá CEL**, `failurePolicy`, `validationActions` (`Deny`, `Warn`, `Audit`) và tham số tùy chọn.
6. Kiểm tra **điều kiện phiên bản hỗ trợ**: feature VAP trải qua alpha, beta, stable; phiên bản API `admissionregistration.k8s.io/v1` phải được API server phục vụ và admission plugin phải có hiệu lực.
7. Triển khai lab trên cluster kind riêng với VAP giới hạn Deployment replicas **chỉ trong namespace có nhãn chỉ định**, thử manifest hợp lệ và không hợp lệ bằng `--dry-run=server`.
8. Phân tích những rủi ro: policies cluster-scoped áp nhầm phạm vi, selector có thể bị người dùng thay đổi, lỗi `oldObject` trên CREATE, `deployments/scale` không được match, CEL evaluation cost, và tác động lên controller/HPA/GitOps.
9. Quan sát admission errors, warnings, audit/Events và trạng thái policy; xây runbook rollout **Audit/Warn → Deny** có review/rollback thay vì chặn toàn cluster ngay.
10. Làm các bài tập phân tích phiên bản, rule matching, bảo mật và tình huống vận hành thực tế.

**Giới hạn thực hành:** VAP và VAP Binding là **resource cấp cluster**; dù policy được cấu hình chỉ tác động tới một namespace trong lab, việc tạo/xóa resource vẫn cần quyền cluster-scoped. Chỉ làm lab trên cluster kind **thuộc riêng bạn**, không áp policy demo vào cluster production/chia sẻ. Không chỉnh admission plugins, API server flags hoặc cluster-wide policy đang phục vụ người khác để làm bài.

## 1. Admission control nằm ở đâu trong API request?

### 1.1. Từ kubectl tới tài nguyên đã lưu

Hãy xét thao tác:

```bash
kubectl apply -f deployment.yaml
```

Ở mức khái niệm, API server xử lý:

```mermaid
flowchart TD
    A["Client: kubectl / controller / GitOps"] --> B["Authentication"]
    B --> C["Authorization: RBAC và cơ chế khác"]
    C --> D["Decode, defaulting, API validation,<br/>conversion và admission processing"]
    D --> M["Mutating admission<br/>có thể sửa object"]
    M --> V["Validating admission<br/>VAP / webhooks / PSA theo cấu hình"]
    V --> X{"Được phép?"}
    X -->|"Không"| E["API error: không persist request"]
    X -->|"Có"| S["Persist vào storage của API server"]
    S --> R["Controllers reconcile desired state"]
```

Sơ đồ biểu diễn **các vai trò chính**, không cam kết thứ tự tuyệt đối giữa mọi plugin, mọi bước conversion/defaulting và mọi webhook trong từng phiên bản. Điều quan trọng đối với VAP là: policy đánh giá **yêu cầu admission** với đối tượng được cung cấp trong ngữ cảnh tương ứng, sau các mutation có liên quan, trước khi request được chấp thuận để lưu.

### 1.2. Ba câu hỏi không được trộn

| Câu hỏi | Hệ thống thường phụ trách | Ví dụ |
|---|---|---|
| **Ai được gửi yêu cầu?** | Authentication | User, ServiceAccount, OIDC identity |
| **Ai có quyền thực hiện động tác này?** | Authorization: RBAC và cơ chế khác | Có quyền `create deployments`? |
| **Đối tượng mới có thỏa chính sách?** | Admission: VAP/PSA/webhook… | Deployment có quá 3 replicas không? |

Ví dụ một developer có RBAC `create deployments` nhưng policy giới hạn tối đa 3 replicas: API server có thể **cho phép về RBAC nhưng từ chối về admission** khi manifest yêu cầu 6 replicas.

**VAP không cấp quyền RBAC.** Nếu một người không có quyền tạo Deployment, tạo VAP `expression: "true"` không giúp họ vượt authorization.

### 1.3. Admission khác reconciliation

VAP được đánh giá khi có **yêu cầu API phù hợp với rules**, như CREATE hoặc UPDATE. Nó không chạy như controller định kỳ duyệt toàn bộ object cũ rồi tự sửa những Deployment đã tồn tại. Vì vậy:

- Policy mới không tự sửa các Pod/Deployments đã được lưu trước đây.
- Workload có thể tồn tại với spec không tuân chính sách mới cho tới lần UPDATE phù hợp.
- Một request chỉ sửa status, scale subresource hoặc namespace khác có thể **không match** rules của policy.
- Một controller (HPA, operator, GitOps) cũng là API client; nếu request của controller match rule thì có thể bị policy chặn.

VAP là **điểm kiểm tra tại admission**, không phải một replacement controller để liên tục điều hòa spec đã vi phạm.

### 1.4. Validating khác mutating

**ValidatingAdmissionPolicy không sửa object.** CEL expression trả boolean cho validation, chọn có/không/cảnh báo/audit dựa trên binding.

Nếu muốn **thêm nhãn mặc định** hoặc **thay đổi spec** trước khi lưu, cần cơ chế mutation tương ứng (ví dụ built-in defaulting hoặc mutating admission phù hợp với nền tảng/version). Không thể dùng VAP để đặt:

```text
object.metadata.labels["owner"] = "platform"
```

CEL trong VAP có chủ đích **không cho side effects/mutation** kiểu trên; kiểm tra có nhãn và *từ chối nếu thiếu* là thiết kế phù hợp hơn.

## 2. ValidatingAdmissionPolicy khác webhook ở điểm nào?

### 2.1. Kiến trúc hai resource

VAP dùng ít nhất hai object:

```text
ValidatingAdmissionPolicy  [cluster-scoped]
    ├── matchConstraints: những API requests có thể áp dụng
    ├── validations: biểu thức CEL / message
    ├── matchConditions: điều kiện lọc bổ sung (nếu dùng)
    ├── variables: khai báo biến trung gian (nếu dùng)
    ├── paramKind: tham số hóa (nếu dùng)
    └── failurePolicy: cách xử lý lỗi đánh giá

ValidatingAdmissionPolicyBinding  [cluster-scoped]
    ├── policyName: tham chiếu policy
    ├── matchResources: giới hạn đối tượng/namespace áp dụng
    ├── validationActions: Deny / Warn / Audit
    └── paramRef: tài nguyên cấu hình tham số (nếu policy dùng)

Yêu cầu API → phải match policy và binding → đánh giá CEL → action
```

**Policy định nghĩa quy tắc; Binding kích hoạt quy tắc ở một phạm vi**. Một policy không có binding tương ứng thường **không được áp dụng để từ chối yêu cầu**. Một policy có thể có nhiều binding khác nhau cho nhiều môi trường với actions khác nhau, nhưng phải quản lý overlap/cost và tính nhất quán.

### 2.2. VAP so với ValidatingWebhookConfiguration

| Tiêu chí | VAP + CEL | Validating webhook |
|---|---|---|
| Nơi chạy logic | API server admission CEL evaluation | HTTP(S) service nhận AdmissionReview |
| Triển khai server riêng | Không cần cho logic CEL | Có, cần server/cert/network/HA |
| Ngôn ngữ | CEL có giới hạn, typed context | Code tùy chọn theo webhook implementation |
| Thay đổi object | Không, validation | Validating webhook cũng không mutate |
| Tra cứu external systems | Không gọi API/service tùy ý từ expression | Webhook service có thể truy cập ngoài theo thiết kế và quyền |
| Availability | Dựa vào API server, CEL và policies | Thêm dependency webhook network/endpoint/TLS |
| Tác động hiệu năng | Giới hạn bởi CEL evaluation budget | Tính cả HTTP latency, timeout, dependency |
| Logic phức tạp | Thích hợp kiểm tra khai báo, rule theo object/context | Phù hợp khi cần logic không diễn đạt được an toàn bằng CEL |
| Rollout | Policy/Binding/actions/scoping | Webhook config + service + cert + versions |

Không có lựa chọn “luôn tốt nhất”. VAP thường phù hợp **quy tắc thuần kiểm tra, không side effects, không cần external data**. Webhook vẫn cần thiết khi điều kiện vượt khả năng CEL hoặc cần tích hợp hệ thống khác, nhưng tăng độ phức tạp vận hành.

### 2.3. VAP so với CEL trong CustomResourceDefinition

Kubernetes CRDs có thể dùng:

```yaml
x-kubernetes-validations:
  - rule: "self.minReplicas <= self.maxReplicas"
    message: "minReplicas must not exceed maxReplicas"
```

Đây là **CEL schema validation của một CRD**, chủ yếu ràng buộc cấu trúc/giá trị của custom resources theo schema tương ứng.

**VAP** là resource admission chung, có thể nhắm đến nhiều loại đối tượng API (Deployment, Pod, Secret, ConfigMap hoặc CRDs) qua match rules. Nó dùng `object/oldObject/request/params` theo admission context, không dùng nguyên mô hình `self` của CRD schema rule.

Đừng sao chép nguyên biểu thức `self.spec.foo` từ CRD validation sang VAP mà không đổi kiểu biến/ngữ cảnh. Ngược lại, VAP không thay schema/API validation bắt buộc của CRD.

### 2.4. VAP so với Pod Security Admission

PSA áp các Pod Security Standards như Baseline/Restricted qua namespace policy và admission plugin. Nó đặc biệt phù hợp ràng buộc mức bảo mật Pod theo những chuẩn dựng sẵn.

VAP cho phép tạo **policy riêng theo nghiệp vụ**, ví dụ yêu cầu Deployment ở namespace được chỉ định có không quá ba replicas hoặc có nhãn vận hành.

**Không dùng VAP viết lại toàn bộ PSA Restricted một cách tùy tiện**. Cách kiểm soát các field Pod khác nhau theo OS/version và các trường hợp init/ephemeral containers rất phức tạp; tận dụng PSA cho baseline, dùng VAP bổ sung nếu thật sự cần.

### 2.5. VAP so với policy engine của bên thứ ba

Kyverno, OPA Gatekeeper hoặc những công cụ tương đương có thể cung cấp thư viện policies, reporting, mutation, audit, supply-chain checks và quy trình quản trị riêng. VAP là tính năng API server native, **không đòi phải cài policy engine để evaluate biểu thức CEL hỗ trợ**.

Nếu cluster đã có policy engine khác, cần định nghĩa trách nhiệm:

- Ai enforce chính sách nào?
- Có validation trùng lặp hoặc thông báo lỗi mâu thuẫn không?
- Có mutating webhook thay đổi object trước khi VAP kiểm tra không?
- Controller nào quản lý GitOps/revision của policies?
- Làm sao thử không khóa deployment pipeline khi thay đổi policy?

**Không tự cài thêm policy engine** chỉ để thử một CEL expression trong lab.

## 3. Điều kiện phiên bản hỗ trợ: không bỏ qua preflight

### 3.1. Lịch sử tính năng

Các mốc phát triển chính:

| Giai đoạn Kubernetes | Tình trạng VAP | Ý nghĩa cho người viết manifest |
|---|---|---|
| **v1.26** | Alpha, sau feature gate/admission configuration tương ứng | API/cú pháp/semantics thử nghiệm, không coi như stable |
| **v1.28** | Beta, feature được bật mặc định theo tài liệu release tương ứng | Kiểm tra version API beta và plugin thực tế |
| **v1.30** | **Stable/GA** | VAP và Binding dùng `admissionregistration.k8s.io/v1` |
| **Sau v1.30** | Chức năng stable, nhưng các tính năng nhỏ và policies còn có thay đổi | Kiểm tra API discovery, schema và release notes của cluster |

Các mốc trên là **lịch sử tính năng**, không phải cam kết rằng một cluster chạy đúng release đó **chắc chắn đã bật plugin** hoặc có mọi option. Cloud managed distribution có thể có cấu hình/availability riêng; không suy từ `kubectl` client version.

### 3.2. Bộ điều kiện phải đạt

Để dùng ví dụ `admissionregistration.k8s.io/v1` trong bài:

1. **API server** chạy release hỗ trợ VAP v1 (thông thường Kubernetes v1.30 trở lên).
2. API discovery có các resource `validatingadmissionpolicies` và `validatingadmissionpolicybindings` trong đúng group/version.
3. **ValidatingAdmissionPolicy admission plugin** và những thành phần liên quan có hiệu lực theo cấu hình cluster.
4. Người thao tác có **RBAC cluster-scoped** phù hợp để tạo Policy/Binding, và quyền đối tượng thử nghiệm trong namespace.
5. CEL expression/resource rules hợp schema của bản API server.
6. Namespace/Binding match đúng request cần bảo vệ và không mở rộng ngoài phạm vi phê duyệt.

Một câu hỏi “có dùng được VAP không?” **không thể trả lời chỉ bằng kết quả `kubectl version --client`**.

### 3.3. Lệnh kiểm tra server và discovery

Chỉ đọc:

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> version

kubectl --context <APPROVED_CONTEXT> \
  api-resources --api-group=admissionregistration.k8s.io

kubectl --context <APPROVED_CONTEXT> \
  explain validatingadmissionpolicy

kubectl --context <APPROVED_CONTEXT> \
  explain validatingadmissionpolicybinding

kubectl --context <APPROVED_CONTEXT> \
  explain validatingadmissionpolicy.spec
```

Đọc resource/API group/version và phần schema. Với `kubectl explain`, nếu client/server version có mismatch hoặc CRDs/API unavailable, kết quả có thể khác; so với raw API discovery/version từ server là quan trọng.

**Không dùng quyền cluster-admin thường trực để “kiểm tra”**. Nếu RBAC cấm xem Policies/Bindings, yêu cầu platform team cung cấp thông tin hoặc cluster lab riêng.

### 3.4. Phân biệt API object tồn tại với plugin đang thực thi

Có trường hợp API resource được phục vụ nhưng admission plugin hoặc cấu hình phân phối không xử lý requests như mong đợi. Vì vậy:

- `kubectl api-resources` xác nhận khả năng **gọi loại object**.
- Tạo Policy+Binding cho một namespace lab xác nhận **manifest được chấp nhận**.
- Gửi request **chủ đích vi phạm** bằng `--dry-run=server` xác nhận **thực sự được evaluate/deny**.

Một dry-run được **chấp nhận** khi lẽ ra phải bị Deny là tín hiệu cần điều tra: plugin, binding selector, rules, CEL logic, propagation hoặc exemptions. Không tuyên bố policy đã bảo vệ production chỉ vì Binding tồn tại.

### 3.5. Không sửa API server flags để thỏa lab

Nếu cluster cũ không hỗ trợ, giải pháp đúng là:

- Dùng một cluster lab/phiên bản phù hợp.
- Hoặc dùng cơ chế admission hiện có đã được platform phê duyệt.
- Hoặc lên kế hoạch nâng cấp control plane theo quy trình riêng.

**Không tự thay `--enable-admission-plugins`, `--feature-gates`, restart kube-apiserver hay sửa manifests control plane trên production**. Admission là thành phần có ảnh hưởng diện rộng tới mọi namespace.

## 4. Cấu trúc ValidatingAdmissionPolicy và Binding

### 4.1. Ví dụ tối thiểu: giới hạn Deployment replicas

Một policy có thể yêu cầu Deployment **không vượt quá 3 replicas khi được tạo/cập nhật qua resource `deployments`**:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: limit-replicas.example.com
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: ["apps"]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["deployments"]
        scope: Namespaced
  validations:
    - expression: "!has(object.spec.replicas) || object.spec.replicas <= 3"
      message: "Deployment must not request more than three replicas"
```

**Điểm quan trọng:**

- `apiVersion` là API của VAP object (stable/v1), **không phải** API của resource Deployment được kiểm tra.
- `matchConstraints.resourceRules` chọn nhóm API `apps/v1`, resource `deployments`, operations CREATE/UPDATE, namespaced.
- `validations[].expression` là CEL boolean; nếu biểu thức trả `false` thì validation không đạt.
- `!has(object.spec.replicas)` tránh truy cập trường replicas không có trong object trước khi so sánh. Kubernetes có defaulting cho Deployment replicas nhưng không nên dựa tuyệt đối vào một field tùy chọn khi expression được tái sử dụng.
- `failurePolicy: Fail` xử lý lỗi đánh giá/khởi tạo policy theo ngữ cảnh; **không có nghĩa chỉ cần policy tồn tại là mọi request bị Deny**.
- Chính sách này **chưa có Binding**, nên chưa được áp thực tế cho namespace nào.

**Giới hạn của ví dụ:** Rule chỉ match resource chính `deployments`. Request tới subresource `deployments/scale` (được HPA hoặc `kubectl scale` sử dụng) **không tự nằm trong `resources: ["deployments"]`**. Đây là bài test về tạo/cập nhật Deployment, **không phải hàng rào tuyệt đối chống mọi cách scale replicas**. Phần nâng cao sẽ phân tích subresources.

### 4.2. Binding cho phép deny trong namespace được chọn

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: limit-replicas-lab.example.com
spec:
  policyName: limit-replicas.example.com
  validationActions:
    - Deny
  matchResources:
    namespaceSelector:
      matchLabels:
        workshop.example.com/replica-limit: "enabled"
```

Binding này **chỉ kích hoạt policy đối với requests namespaced trong những namespace có nhãn phù hợp**, theo semantics namespace selector.

- `policyName` phải khớp tên VAP.
- `validationActions: [Deny]` khiến một validation failure thuộc binding có thể trả API error để chặn request.
- `matchResources.namespaceSelector` giới hạn scope; namespace label phải được quản lý bằng RBAC/admission.
- Tên Binding là cluster-scoped và phải được quản lý như tài nguyên hạ tầng.

**Cảnh báo:** Đừng đưa Binding có `namespaceSelector` rỗng/toàn cluster lên production trước khi có đủ bằng chứng. VAP và Binding đều cluster-scoped; một lỗi selector có thể chặn Deployments trong nhiều namespace.

### 4.3. Sơ đồ điều kiện kết hợp

```mermaid
flowchart TB
    R["API request CREATE/UPDATE"] --> P{"Match policy<br/>resourceRules?"}
    P -->|"Không"| S["Skip policy"]
    P -->|"Có"| B{"Có Binding phù hợp?<br/>matchResources selectors"}
    B -->|"Không"| S
    B -->|"Có"| C{"matchConditions<br/>cho phép evaluate?"}
    C -->|"Không"| S
    C -->|"Có"| E["Đánh giá validations CEL"]
    E --> V{"Các expressions<br/>đều true?"}
    V -->|"Có"| A["Policy chấp nhận request<br/>(còn checks khác)"]
    V -->|"Không"| X["Deny / Warn / Audit<br/>theo Binding"]
```

Sơ đồ chưa biểu diễn đầy đủ **lỗi CEL, params không tìm thấy và failurePolicy**. Những trường hợp đó có lộ trình xử lý khác với expression trả boolean false, xem mục 8.

### 4.4. Một policy, nhiều bindings

Một VAP có thể áp ở staging theo action `Warn`, rồi ở production theo `Deny`:

```text
Policy P: kiểm tra Deployment <= 3 replicas
    |
    +-- Binding staging: namespaceSelector environment=staging
    |       validationActions: ["Warn"]
    |
    +-- Binding production: namespaceSelector environment=production
            validationActions: ["Deny", "Audit"] (nếu hợp lệ theo API)
```

Đây là **mẫu tổ chức**, không phải đề nghị áp rộng ngay. Phải kiểm soát ai được gắn/đổi label `environment`; nếu developer có thể tự sửa namespace label để thoát policy, việc tách môi trường **không phải ranh giới bảo mật**.

Nếu hai bindings cùng match một request, có thể nhận nhiều evaluations/warnings/audit events và hành vi khó dự đoán hơn khi sửa rules. Chọn scopes **rõ và không chồng lấp ngoài chủ đích**.

### 4.5. Validation actions hỗ trợ gì?

| Action | Tác động khi policy validation fail | Người vận hành thấy |
|---|---|---|
| `Deny` | Từ chối request API theo cơ chế policy | Status error và message |
| `Warn` | Trả HTTP warning trong response, không deny chỉ vì action đó | kubectl/client warnings nếu hiển thị |
| `Audit` | Ghi audit annotation theo cơ chế API audit khi được cấu hình | Audit logs/sink nếu có |

Tùy version, các actions có **quy tắc kết hợp**, đặc biệt `Deny` và `Warn` **không được dùng cùng nhau trong một Binding** vì sẽ trùng thông báo từ chối. `Deny` có thể kết hợp `Audit` nếu API chấp nhận; `Warn` có thể kết hợp `Audit` để quan sát trước khi enforce.

**Không coi Audit đồng nghĩa Kubernetes Event hay stdout log tự động xuất hiện**. Audit cần cấu hình audit logging/pipeline của API server; có thể không truy cập được bởi user namespace.

### 4.6. Khi validation false, message được tạo ra sao?

```yaml
validations:
  - expression: "!has(object.spec.replicas) || object.spec.replicas <= 3"
    message: "The number of requested replicas exceeds the approved lab limit"
```

Thông báo nên:

- Nêu **đối tượng/quy tắc** bị vi phạm.
- Tránh tiết lộ nội dung Secret/token, internal architecture hoặc account identifiers.
- Cho developer một cách sửa đúng (giảm replicas hoặc request ngoại lệ).
- Không phụ thuộc vào tên controller cụ thể nếu policy match nhiều clients.

Có thể dùng `messageExpression` để tạo message động trong phiên bản hỗ trợ, nhưng phải kiểm tra semantics/schema, tính an toàn của dữ liệu xuất trong message và expression errors. Đối với lab, dùng **message cố định** để giảm độ phức tạp.

### 4.7. Policy và Binding có vòng đời độc lập

Việc sửa Policy có thể thay đổi hành vi **tất cả bindings** của policy đó. Vì vậy rollout một expression mới trong policy đang được production Binding với Deny sử dụng có rủi ro rộng.

Một chiến lược an toàn:

1. Tạo policy tên/version mới.
2. Thử trên namespace lab với Binding Warn/Audit.
3. So sánh expected deny/allow cases.
4. Chuyển dần bindings của môi trường mục tiêu.
5. Giữ rollback và dọn Policy cũ khi không còn binding.

Tránh chỉnh Policy sản xuất trực tiếp và giả định chỉ ảnh hưởng một workload đang quan sát.

## 5. CEL căn bản dành cho ValidatingAdmissionPolicy

### 5.1. CEL trả giá trị gì?

Trong `validations[].expression`, CEL cần đánh giá thành **boolean**:

```cel
object.spec.replicas <= 3
```

CEL có các phép:

- So sánh: `==`, `!=`, `<`, `<=`, `>`, `>=`.
- Logic: `&&`, `||`, `!`.
- Kiểm tra sự có mặt field: `has(...)`.
- Membership: `'key' in map` hoặc `value in list`.
- Các hàm collection/macro thường gặp: `all`, `exists`, `exists_one`, `filter`, `map`.
- Một số thao tác string được môi trường CEL cung cấp: `startsWith`, `endsWith`, `matches`.

**CEL không phải shell, JavaScript hay Go template**. Không dùng cú pháp gán, nhập thư viện hoặc gọi HTTP để lấy dữ liệu tùy ý từ expression.

### 5.2. Kiểm tra field tùy chọn an toàn

Ví dụ replicas:

```cel
!has(object.spec.replicas) || object.spec.replicas <= 3
```

Ý nghĩa: Nếu field chưa có, không áp so sánh; nếu có, giá trị không vượt 3. Cần quyết định policy có muốn **cho phép trường bị bỏ trống** (dùng default Kubernetes) hay buộc manifest chỉ định cụ thể.

Nếu muốn buộc người dùng khai báo:

```cel
has(object.spec.replicas) && object.spec.replicas >= 1 && object.spec.replicas <= 3
```

Nhưng nhớ rằng **API defaulting có thể đã thêm trường** trước khi CEL đánh giá, nên `has(...)` trên object sau defaulting không chắc chứng minh YAML client **đã ghi** trường. VAP không tái dựng byte-for-byte manifest ban đầu.

### 5.3. Kiểm tra nhãn bắt buộc

Ví dụ Deployment phải có nhãn `app.kubernetes.io/part-of`:

```cel
has(object.metadata.labels) &&
  'app.kubernetes.io/part-of' in object.metadata.labels &&
  object.metadata.labels['app.kubernetes.io/part-of'] != ''
```

Khi chép vào YAML:

```yaml
validations:
  - expression: >
      has(object.metadata.labels) &&
      'app.kubernetes.io/part-of' in object.metadata.labels &&
      object.metadata.labels['app.kubernetes.io/part-of'] != ''
    message: "Set the app.kubernetes.io/part-of label"
```

**Đừng bỏ qua `has` và kiểm tra map membership** khi truy cập field/key có thể không xuất hiện. Một CEL runtime error có thể làm API request bị xử lý theo `failurePolicy`, khác với validation false có message rõ ràng.

### 5.4. Kiểm tra mọi container trong Pod

Ví dụ kiểm tra image reference không kết thúc đúng bằng tag `:latest`:

```cel
object.spec.containers.all(c, !c.image.endsWith(':latest'))
```

**Giới hạn có chủ đích:** Biểu thức chỉ phát hiện image reference **kết thúc đúng bằng `:latest`**. Nó không kiểm tra implicit latest khi không có tag, digest, registry rewriting, image pull policy hay init/ephemeral containers. **Đừng đưa nó vào production rồi quảng bá là policy bắt buộc image digest**.

Một chính sách image provenance đúng cần parse/validate reference cẩn thận, quan tâm `initContainers`, runtime mutators và admission của subresources. Nếu yêu cầu signature verification hoặc kết nối registry, CEL thuần VAP không tự kiểm tra chữ ký và cần lớp khác.

### 5.5. CEL macros all và exists

Cho một list Pod containers:

```cel
object.spec.containers.all(c, c.image != '')
```

nghĩa mọi container đều có image khác chuỗi rỗng (schema Pod vốn đã có kiểm tra riêng).

```cel
object.spec.containers.exists(c, c.image.endsWith(':debug'))
```

nghĩa có ít nhất một container dùng image reference kết thúc bằng chuỗi đó.

Tuy nhiên, macro trên collection lớn hoặc biểu thức lồng nhau có thể tiêu tốn tài nguyên đánh giá. **Không dựng policy regex/loops quá phức tạp** chỉ vì CEL hỗ trợ macro; API server áp giới hạn cost để ngăn admission bị quá tải.

### 5.6. Từ data type sang biểu thức

CEL ở admission sử dụng kiểu dữ liệu dựa trên schema của object. Các giá trị có thể là string, bool, int, list, map, null hoặc object fields, với quy tắc conversion của môi trường.

Ví dụ dễ sai:

```cel
object.spec.replicas <= '3'
```

Đây là so sánh số với **chuỗi**, có thể bị type checking từ chối. Viết:

```cel
object.spec.replicas <= 3
```

Với Kubernetes Quantity như `resources.requests.cpu`, **không coi nó là số thập phân đơn giản** rồi so `<= '500m'` theo thứ tự từ điển. Muốn kiểm tra resource quantities, cần hiểu kiểu CEL/Kubernetes quantity helpers được hỗ trợ và version, hoặc dùng một policy mechanism phù hợp khác.

### 5.7. Tránh regex quá rộng

CEL có string `matches`, nhưng regex cần được review:

- Regex có kiểm tra toàn chuỗi hay chỉ substring?
- Có tránh false positives với image ports, registry paths, tags/digests không?
- Có đảm bảo evaluation cost chấp nhận được?
- Có kiểm tra được field absent/null không?
- Có test cả CREATE/UPDATE và nhiều API versions?

Ở cấp admission control, một lỗi expression có thể chặn hàng loạt Deployments; **đơn giản và testable** quan trọng hơn regex “bao trọn mọi trường hợp” chưa kiểm chứng.

### 5.8. Thực hành đọc biểu thức, không cần chạy lệnh

Xem:

```cel
has(object.metadata.labels) &&
  'owner' in object.metadata.labels &&
  object.metadata.labels['owner'] in ['team-a', 'team-b']
```

Bạn cần tự trả lời:

1. Khi labels absent → expression có false an toàn không?
2. Có nhãn owner nhưng giá trị rỗng → kết quả gì?
3. owner=team-c → bị chặn không?
4. Nếu user có quyền sửa labels tùy ý, nhãn owner tự khai có phải security identity đáng tin không?

**Đáp án định hướng:** Rule xác minh **dữ liệu trong object**, không xác thực quyền sở hữu ngoài hệ thống. Khi dùng label như security boundary, phải hạn chế người dùng tự giả nhãn.

## 6. Ngữ cảnh CEL: object, oldObject, request, namespaceObject

### 6.1. object là đối tượng được yêu cầu

Trong validation của VAP, `object` đại diện object liên quan đến request hiện tại. Với rule `apps/v1 deployments`, bạn có thể kiểm tra:

```cel
object.metadata.name.startsWith('team-')
```

hoặc:

```cel
!has(object.spec.replicas) || object.spec.replicas <= 3
```

**Không áp thuộc tính của Deployment cho Pod một cách mù quáng**: `object.spec.template.spec.containers` tồn tại trên Deployment, còn `object.spec.containers` tồn tại trực tiếp trên Pod. Với `deployments/scale`, object schema lại là Scale, không phải Deployment đầy đủ.

### 6.2. oldObject khi UPDATE

`oldObject` đại diện trạng thái cũ trong các hoạt động có đối tượng cũ, đặc biệt UPDATE. Với CREATE, có thể không có oldObject (null); biểu thức phải phòng trường hợp đó.

Ví dụ **minh họa điều kiện không tăng replicas quá 2 trong một UPDATE**:

```cel
oldObject == null ||
  !has(object.spec.replicas) ||
  !has(oldObject.spec.replicas) ||
  object.spec.replicas <= oldObject.spec.replicas + 2
```

**Giới hạn:** Việc defaulting và resource subresources khiến policy khó bảo đảm một hạn mức tuyệt đối về replicas. Nếu áp expression này vào resource khác, oldObject có thể không tương thích field. Những UPDATE do controller thực hiện cũng có thể bị chặn, khiến workload không tiến triển.

### 6.3. request chứa thông tin về admission request

Ngữ cảnh `request` có thể cho phép kiểm tra operation, namespace, resource, subResource và thông tin user đã được xác thực:

```cel
request.operation == 'CREATE'
```

hoặc:

```cel
request.namespace == 'team-a'
```

Sử dụng đúng semantics của resource namespaced/cluster-scoped: request namespace có thể rỗng đối với một số tài nguyên cấp cluster. Đừng so sánh `request.namespace` như một thuộc tính bắt buộc của mọi request.

### 6.4. request.userInfo và bảo mật danh tính

Ví dụ nhận diện thông tin user:

```cel
request.userInfo.username.startsWith('system:serviceaccount:')
```

Đây là nguồn từ authentication đã diễn ra trước admission, **không phải nhãn tùy ý trong PodSpec**. Nhưng việc dựa hoàn toàn vào username strings để tạo ngoại lệ admission có thể rủi ro do hệ thống xác thực và tài khoản service thay đổi. Quy tắc quyền **nên nằm ở RBAC/authorization khi phù hợp**, và các ngoại lệ policy phải được review riêng.

Một người được RBAC quyền update Deployment vẫn có thể bị VAP chặn; ngược lại VAP `true` không cấp thêm quyền cho ServiceAccount.

### 6.5. namespaceObject

`namespaceObject` có thể đưa object Namespace chứa resource đang được yêu cầu vào ngữ cảnh evaluation khi phù hợp. Điều đó cho phép đọc metadata/labels namespace mà không gọi HTTP tới Kubernetes API trong CEL.

Tuy nhiên, với **cluster-scoped object**, request tạo Namespace hoặc các trường hợp đặc thù, `namespaceObject` có thể không có. Cần guard null và xem semantics API hỗ trợ:

```cel
namespaceObject != null &&
  has(namespaceObject.metadata.labels) &&
  'environment' in namespaceObject.metadata.labels
```

Nếu chỉ cần chọn namespace theo nhãn, **ưu tiên `matchResources.namespaceSelector` của Binding** vì rõ phạm vi hơn, thay vì dùng validation expression false để chặn mọi namespace không match.

### 6.6. authorizer trong CEL

Kubernetes hỗ trợ ngữ cảnh CEL liên quan đến authorization checks trong VAP ở những phiên bản tương ứng, cho phép tham chiếu `authorizer` theo cú pháp/phương thức chuyên dụng.

Nó **không phải HTTP client tùy ý** và không nên thay mọi policy RBAC. Trước khi áp dụng:

- Xác minh API version và các helper methods có trong server.
- Hiểu danh tính đang được kiểm tra và phạm vi resource.
- Kiểm thử cả allow và deny đối với người dùng/ServiceAccount thật.
- Không tạo circular/expensive logic hoặc ngoại lệ dựa trên label có thể tự thay.

Vì bài tập tập trung tính năng cơ bản, lab **không phụ thuộc vào authorizer**. Đây là lựa chọn tránh đưa quyền không cần thiết vào một policy demo.

### 6.7. Những biến không thể giả định có mọi lúc

| Biến/ngữ cảnh | Khi dùng | Cần phòng lỗi |
|---|---|---|
| `object` | Giá trị của request hiện tại | Schema khác nhau theo resource/subresource |
| `oldObject` | So sánh khi UPDATE | Null khi CREATE hoặc operation không có old object |
| `request` | Operation/user/resource metadata | Không coi namespaced là bắt buộc mọi resource |
| `namespaceObject` | Đọc Namespace metadata khi phù hợp | Có thể null với cluster-scoped/Namespace |
| `params` | Policy tham số hóa có Binding paramRef | Có thể null/missing theo param resolution và policy |
| `variables` | Tái sử dụng biểu thức trung gian trong Policy | Phải khai báo tên/kiểu đúng, tránh vòng phụ thuộc |
| `authorizer` | Kiểm tra quyền theo khả năng CEL admission | Scope/performance/security review |

**Cách viết CEL bền vững:** guard field có thể thiếu, giữ expression đơn giản, test CREATE/UPDATE, và test object đã qua defaulting/mutation thay vì chỉ một JSON viết tay.

## 7. Match constraints: chính sách áp cho yêu cầu nào?

### 7.1. resourceRules

Ví dụ:

```yaml
matchConstraints:
  resourceRules:
    - apiGroups: ["apps"]
      apiVersions: ["v1"]
      operations: ["CREATE", "UPDATE"]
      resources: ["deployments"]
      scope: Namespaced
```

Nó xác định nhóm **requests có khả năng được evaluate**, không phải quyền RBAC của policy. Một policy yêu cầu kiểm tra Deployments **không áp** cho CronJobs/Pods hoặc Scale subresource chỉ vì chúng cũng vận hành workload.

### 7.2. include/exclude rules

Những trường `resourceRules` và `excludeResourceRules` cho phép mô tả các resource rules được bao gồm/loại trừ theo cấu trúc MatchResources.

**Cẩn thận với exclusions:** Nếu mục tiêu chính sách là bảo vệ production workloads, loại trừ theo tên/namespace hoặc label có thể tạo lỗ hổng. Đừng dùng exclusion khái quát kiểu “mọi update của namespace system” mà chưa hiểu controller paths.

### 7.3. matchPolicy Exact và Equivalent

`matchPolicy` ảnh hưởng cách admission matching xử lý requests ở các phiên bản API tương đương:

- `Exact`: match theo group/version/resource được nêu trực tiếp.
- `Equivalent`: có thể match requests qua các API versions tương đương cho **cùng tài nguyên**, với conversion tương ứng khi được API server hỗ trợ.

**Equivalent không có nghĩa match mọi loại resource liên quan**. Deployment và Pod không trở thành một object chỉ vì Pod là phần template của Deployment; `deployments/scale` cũng cần được xem như subresource riêng.

Nếu một CRD có conversion webhook, version equivalence có thể phức tạp; test requests theo từng API version mà client thật sử dụng.

### 7.4. namespaceSelector và objectSelector

Một Binding có thể dùng:

```yaml
matchResources:
  namespaceSelector:
    matchLabels:
      workshop.example.com/replica-limit: "enabled"
```

hoặc theo object labels:

```yaml
matchResources:
  objectSelector:
    matchLabels:
      app.kubernetes.io/managed-by: platform
```

**Bẫy bảo mật:** Nếu user có quyền tự chọn/sửa object labels, họ có thể **bỏ nhãn để request không match objectSelector**, qua đó lách một chính sách bắt buộc. ObjectSelector thích hợp cho **opt-in chính sách hoặc đối tượng mà labels được kiểm soát**, không phải ranh giới bảo mật cho data do chính user nắm.

Với `namespaceSelector`, người có quyền sửa Namespace labels cũng có thể ảnh hưởng scope. Vì vậy policy security cần **RBAC và admission cho quyền đổi Namespace labels**.

### 7.5. Phạm vi đồng thời của Policy và Binding

Nếu Policy match Deployments/UPDATE, Binding chỉ match Namespace có nhãn thì **giao của hai bộ lọc** mới bị evaluate. Không đọc một rule rồi quên filter còn lại.

Ví dụ:

```text
Policy:  CREATE/UPDATE apps/v1 deployments
Binding: namespaces có label workshop.example.com/replica-limit=enabled

CREATE Deployment ở lab namespace được label    → match
UPDATE Deployment ở lab namespace được label    → match
CREATE ConfigMap ở lab namespace                 → không match
CREATE Deployment ở namespace khác               → không match
UPDATE deployments/status                        → không match theo rule cơ bản
UPDATE deployments/scale                         → không match theo rule cơ bản
```

**Không nhầm việc Binding match namespace với một yêu cầu Namespace resource CREATE**; Namespaces là cluster-scoped và có semantics selector riêng.

### 7.6. matchConditions: điều kiện CEL để bỏ qua request

Policy có thể thêm:

```yaml
matchConditions:
  - name: only-create
    expression: "request.operation == 'CREATE'"
```

Khi expression false, policy có thể **không evaluate validations** cho request đó. Đây là khác biệt với một validation expression trả false, vốn tạo violation.

Một lý do dùng matchConditions là tránh đánh giá một rule nặng hoặc không phù hợp với một subset requests. Nhưng:

- Đừng tạo ngoại lệ dựa trên field dễ giả mạo.
- Guard null/missing request context.
- Đặt tên condition rõ ràng.
- Đọc tương tác của **lỗi evaluation** và `failurePolicy`.

### 7.7. Điều kiện sai và lỗi điều kiện là hai chuyện khác nhau

Với nhiều matchConditions, nếu có condition được đánh giá **false**, policy được coi là không match theo semantics tương ứng. Nếu không condition nào false nhưng có lỗi đánh giá, lỗi sẽ được xử lý theo `failurePolicy`.

**Không cố tạo một CEL error để “skip” policy**. Một expression không kiểm tra field nullable có thể gây fail-closed đúng lúc cluster đang bảo trì và chặn requests quan trọng.

### 7.8. Matching cần lập bảng trước khi enforce

Trước khi đưa Binding Deny vào production, liệt kê:

| API request | Có nên match? | Lý do |
|---|---|---|
| Tạo Deployment ở team namespace | Có/không theo policy | Đây là đối tượng chính |
| Update Deployment image | Có nếu rule kiểm tra mọi UPDATE | Controller/GitOps sẽ bị ảnh hưởng |
| HPA update Deployment scale | Cần quyết định rõ | `deployments/scale` là subresource |
| Update Deployment status | Thường không nên bị rule spec-only chặn | Tránh ảnh hưởng status controller |
| Tạo Pod trực tiếp | Policy Deployment không match | Cần policy riêng nếu muốn kiểm tra Pod |
| Tạo CronJob tạo Pods về sau | Không match tự động | Cần xét workload hierarchy |
| Tạo Namespace mới | Thường không match với namespace-scoped Deployment rule | Có thể cần policy namespace riêng |
| DELETE Deployment | Không match trong ví dụ CREATE/UPDATE | Policy không chặn deletes ở đây |

Một policy rõ ràng cần nói **nó không bảo vệ điều gì**, không chỉ mô tả happy path.

## 8. failurePolicy, validationActions và lỗi CEL

### 8.1. Ba kết quả cần phân biệt

Giả sử Binding match và expression:

```cel
!has(object.spec.replicas) || object.spec.replicas <= 3
```

Hệ thống có thể thấy:

1. **True:** validation đạt; Binding này không cản yêu cầu (admission policies khác vẫn có thể từ chối).
2. **False:** yêu cầu **vi phạm quy tắc**, cần áp `validationActions` của Binding.
3. **Evaluation/type/parameter error:** không có kết quả boolean thành công; `failurePolicy` quyết định cách lỗi này đi vào xử lý admission theo ngữ cảnh, sau đó action thích hợp quyết định mức tác động.

**False không đồng nghĩa lỗi evaluator.** Nếu cấu hình `failurePolicy: Ignore`, các **vi phạm thật được evaluate thành false** vẫn có thể bị Deny. `Ignore` không phải là “tắt policy cho mọi trường hợp”.

### 8.2. failurePolicy: Fail

```yaml
spec:
  failurePolicy: Fail
```

Ý định fail-closed: khi có lỗi đánh giá policy theo các điều kiện được Kubernetes quy định, lỗi đó được coi là failure thay vì lặng lẽ bỏ qua. Với Binding có `validationActions: [Deny]`, điều này có thể **chặn** requests do expression không xử lý được dữ liệu mới, params sai hoặc lỗi evaluation.

**Rủi ro vận hành:** Một expression `object.metadata.labels['owner']` không guard field/key có thể lỗi khi object thiếu labels, từ đó chặn cả những requests mà tác giả chỉ định cảnh báo. Luôn test **missing fields, null, wrong types, CREATE/UPDATE** trước khi bật Deny.

### 8.3. failurePolicy: Ignore

```yaml
spec:
  failurePolicy: Ignore
```

Ý định fail-open **đối với một số lỗi đánh giá**: cho phép admission tiếp tục thay vì chặn request do evaluator error, theo semantics API.

**Giới hạn:** Nếu expression đã đánh giá thành boolean false hợp lệ thì validation vẫn **fail** và Binding Deny vẫn có thể từ chối. `Ignore` không bảo đảm “mỗi khi có sự cố hệ thống sẽ cho qua” nếu request vi phạm rõ ràng.

**Rủi ro bảo mật:** Nếu kẻ xấu có thể tạo object/field gây lỗi đánh giá và failurePolicy Ignore bỏ qua lỗi đó, có thể tạo đường bypass cho policy. Do đó:

- Guard nullable fields thay vì dựa vào Ignore.
- Dùng Fail khi muốn fail-closed và đã chứng minh tính sẵn sàng.
- Theo dõi evaluation errors; không chuyển sang Ignore chỉ để ẩn lỗi expression.

### 8.4. Bảng hành vi đơn giản

Giả sử **Binding Deny**, request đã match policy/binding, không có các policy khác:

| Kết quả CEL | `failurePolicy: Fail` | `failurePolicy: Ignore` |
|---|---|---|
| True | Validation đạt | Validation đạt |
| False | Deny theo Binding | Deny theo Binding |
| Evaluation error | Fail/error được xử lý theo Deny → có thể từ chối request | Lỗi được bỏ qua theo semantics → không Deny chỉ vì lỗi đó |
| Không match rules/conditions | Policy bỏ qua request | Policy bỏ qua request |

Đây là mô hình học tập; với nhiều `validations`, `auditAnnotations`, tham số nhiều đối tượng, `matchConditions` và actions khác, kết quả cụ thể cần xem API server version.

### 8.5. Warn và Audit không cùng mức với Deny

Binding chỉ `Warn`:

```yaml
validationActions:
  - Warn
```

có thể trả warning dù expression false, để developer nhận feedback nhưng request không bị chặn **chỉ vì policy đó**. Những admission checks khác vẫn có thể Deny.

Binding `Audit`:

```yaml
validationActions:
  - Audit
```

đặt thông tin về policy violation trong đường audit, tùy cấu hình audit của cluster. Nếu không có audit policy/sink phù hợp, người namespace có thể **không thấy log nào**.

**Chiến lược triển khai:** bắt đầu Warn/Audit để thấy tỉ lệ vi phạm, sau đó Deny khi đã sửa workloads và test controllers.

### 8.6. message và messageExpression

Thông báo cố định:

```yaml
validations:
  - expression: "!has(object.spec.replicas) || object.spec.replicas <= 3"
    message: "Deployment replicas must be at most 3"
```

Thông báo động (mẫu tham khảo, cần kiểm tra version/schema):

```yaml
validations:
  - expression: "!has(object.spec.replicas) || object.spec.replicas <= 3"
    messageExpression: "'Requested replicas exceed the approved maximum for ' + object.metadata.name"
```

**Không đưa thông tin nhạy cảm vào messageExpression**, nhất là Secret data, token, nội dung annotations riêng tư hoặc danh tính nội bộ nếu không được phép. Admission errors có thể hiển thị trong CI logs và terminal của nhiều người.

### 8.7. Lỗi type checking trước runtime

CEL expression có thể bị type checking cảnh báo hoặc không thể compile:

```cel
object.spec.replicas < 'three'
```

Một chuỗi không phải số. Trên VAP, có thể thấy thông tin kiểu/cảnh báo tại trạng thái policy hoặc API error tùy version và policy. **Không dựa vào việc API object tạo thành công để kết luận CEL đã chạy đúng**. Luôn có ít nhất:

- Một request **phải được allow**.
- Một request **phải bị deny/warn**.
- Một request với field **absent** hoặc unusual object.
- Một request từ controller/subresource nếu policy dự định bao phủ.

### 8.8. Cost và resource budget

VAP CEL được evaluate trên đường admission của API server, nên expressions cần được **ràng buộc chi phí tính toán**. Các cơ chế validation/limits có thể từ chối hoặc ngăn policy quá tốn resources.

Ví dụ dễ gây cost:

```cel
object.spec.template.spec.containers.all(c,
  object.spec.template.spec.containers.exists(d, c.name == d.name))
```

Expression ở đây lặp lồng nhau qua cùng list, **không cần thiết** cho mục tiêu kiểm tra đơn giản và còn không phát hiện duplicate names như mong muốn (mỗi container thường match chính nó).

Đừng tối ưu bằng cách tăng API server limits tùy tiện. Thay vào đó:

1. Loại bỏ phép lặp không có giá trị.
2. Dùng schema built-in/CRD validations khi bài toán thuộc cấu trúc dữ liệu.
3. Dùng variables cho phần kiểm tra tái sử dụng.
4. Hạn chế policy scope bằng rules/matchConditions.
5. Test trên object lớn nhất mà workload thật cho phép.

### 8.9. Quan hệ giữa nhiều validations

Một policy có thể có nhiều expressions:

```yaml
validations:
  - expression: "object.metadata.name.size() <= 50"
    message: "Name must be no longer than 50 characters"
  - expression: "!has(object.spec.replicas) || object.spec.replicas <= 3"
    message: "Replicas must be at most 3"
```

Đây là các điều kiện kiểm tra **cùng một object**; về mặt mục tiêu, phải thỏa toàn bộ để không vi phạm. **Không coi danh sách validations là if/else**, và không suy việc có expression thứ hai sẽ bỏ qua expression đầu.

Nếu cần logic phân nhánh, biểu diễn bằng CEL boolean rõ ràng hoặc tách policy/binding theo scope. Không gộp hàng trăm yêu cầu không liên quan vào một VAP khó debug.

## 9. Variables và tham số hóa policy

### 9.1. variables giúp expression dễ đọc

Khi biểu thức được lặp lại, `variables` có thể khai báo tính toán chung:

```yaml
spec:
  variables:
    - name: requestedReplicas
      expression: "has(object.spec.replicas) ? object.spec.replicas : 1"
  validations:
    - expression: "variables.requestedReplicas <= 3"
      message: "Replicas must not exceed three"
```

Đây là **trích spec**, không phải VAP hoàn chỉnh. Biến được tham chiếu qua `variables.<name>` trong ngữ cảnh CEL hỗ trợ. Biểu thức ternary bảo vệ field optional, dùng default 1 cho minh họa Deployment.

**Đừng tạo biến để che schema mismatch**: Nếu policy match Pod thay vì Deployment, `object.spec.replicas` vẫn không phải field của Pod, bất kể bạn đặt tên biến dễ hiểu.

### 9.2. Parameterized policy giải quyết bài toán gì?

Bạn có cùng một quy tắc “replicas <= giới hạn”, nhưng:

```text
namespace team-a  → maxReplicas=3
namespace team-b  → maxReplicas=5
namespace staging → maxReplicas=10
```

Thay vì copy ba VAP expressions, có thể dùng **`paramKind` + `params` + Binding `paramRef`** để truyền tham số từ resource được API server đọc theo cơ chế VAP.

Lưu ý: **đây không phải đọc tùy ý một ConfigMap bằng HTTP từ expression**. API server phải biết loại parameter resource, schema, reference và quyền cần thiết.

### 9.3. Sơ đồ parameter flow

```mermaid
flowchart TB
    P["ValidatingAdmissionPolicy<br/>paramKind: ReplicaLimit"] --> B["Binding<br/>paramRef: team-a-limits"]
    B --> K["Param resource<br/>ReplicaLimit team-a-limits"]
    K --> CEL["CEL: object.spec.replicas <=<br/>params.spec.maxReplicas"]
    CEL --> R["Deny / Warn / Audit<br/>theo binding"]
```

**Không có tham số** nếu policy không khai `paramKind`; khi đó không thể dùng `params.spec...` như thể biến luôn tồn tại.

### 9.4. Trích policy tham số hóa

Giả sử tổ chức **đã định nghĩa CRD `ReplicaLimit`** có trường integer `spec.maxReplicas` và đã công bố kiểu schema:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: parameterized-replicas.example.com
spec:
  failurePolicy: Fail
  paramKind:
    apiVersion: policy.example.com/v1
    kind: ReplicaLimit
  matchConstraints:
    resourceRules:
      - apiGroups: ["apps"]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["deployments"]
  validations:
    - expression: "params != null && (!has(object.spec.replicas) || object.spec.replicas <= params.spec.maxReplicas)"
      message: "Requested replicas exceed the configured limit"
```

**KHÔNG áp dụng trích này khi chưa có CRD**: `policy.example.com/v1 ReplicaLimit` chỉ là loại giả định cho minh họa; bài không tạo/sửa CRD ngoài phạm vi được giao. Nếu param kind/schema không tồn tại hoặc không được hỗ trợ, Policy có thể không evaluate hợp lệ.

### 9.5. Trích Binding paramRef

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: parameterized-team-a.example.com
spec:
  policyName: parameterized-replicas.example.com
  validationActions: ["Deny"]
  paramRef:
    name: team-a-limits
    namespace: team-a
    parameterNotFoundAction: Deny
  matchResources:
    namespaceSelector:
      matchLabels:
        policy.example.com/group: team-a
```

Đây là ví dụ tham khảo, **không phải một lab runnable**. Khi sử dụng:

- Parameter object phải tồn tại, đúng `apiVersion/kind` và schema.
- Cần hiểu parameter **namespaced hay cluster-scoped** để cấu hình namespace phù hợp.
- API server/VAP cần đọc parameter theo cơ chế/ủy quyền được hỗ trợ; quản lý RBAC và quyền sửa param.
- `parameterNotFoundAction` quyết định xử lý khi không tìm được params trong trường hợp phù hợp; cần phối hợp `failurePolicy` và `validationActions`.
- Policy có thể evaluate nhiều params khi dùng selector; kết quả/hiệu năng cần test.

### 9.6. parameterNotFoundAction và sự cố cấu hình

Giả sử team xóa resource parameter mà policy đang tham chiếu:

- Chọn `Deny` có thể biến lỗi thiếu param thành tình trạng chặn requests theo semantics policy/failurePolicy.
- Chọn `Allow` có thể làm bỏ qua kiểm tra, nên có nguy cơ **không còn hàng rào bảo vệ**.

Không chọn Allow chỉ vì “tránh incident” nếu policy điều khiển quyền có tác động bảo mật. Đồng thời, không chọn Deny mà không có runbook để tránh khóa toàn bộ deploy khi cấu hình param bị xóa.

### 9.7. Cách dùng params an toàn trong production

1. Định nghĩa CRD/schema parameter theo phiên bản hỗ trợ (nếu sử dụng).
2. Tách quyền **sửa parameter** khỏi quyền **deploy workload**, tránh tự nâng hạn mức.
3. Dùng GitOps/IaC quản lý params và bindings, có approval history.
4. Test khi param tồn tại, không tồn tại, sai schema, giá trị zero/negative và nhiều matching params.
5. Xác minh policy được compile/evaluate sau mỗi update.
6. Theo dõi errors và có runbook khôi phục parameter.
7. Không đưa tài liệu bí mật vào param values/messages nếu không cần thiết.

**Nếu policy chỉ cần giới hạn replicas cố định trong một namespace**, cách dễ vận hành hơn có thể là **không dùng parameters**. Sự đơn giản là biện pháp bảo vệ reliability.

## 10. Trường hợp đặc biệt: scale subresource và controllers

### 10.1. Vì sao `deployments` khác `deployments/scale`?

Kubernetes có nhiều **subresources**, ví dụ:

```text
apps/v1 /namespaces/ns/deployments/web
apps/v1 /namespaces/ns/deployments/web/scale
apps/v1 /namespaces/ns/deployments/web/status
```

Request cập nhật Deployment qua resource chính thường chứa `apps/v1 Deployment`. Request tới `/scale` thường dùng đối tượng **Scale** với schema không giống Deployment đầy đủ; `/status` mang mục đích cập nhật trạng thái của controller.

Nếu rule VAP chỉ ghi:

```yaml
resources: ["deployments"]
```

thì **không tự match `deployments/scale` hoặc `deployments/status`**.

### 10.2. Vì sao HPA liên quan?

HPA thường điều chỉnh replicas qua **scale subresource** của target workload. Một policy chỉ chặn tạo/update Deployment chính có thể bị bỏ qua bởi requests vào `/scale`.

Hệ quả:

- Developer tạo Deployment 3 replicas thành công.
- HPA sau đó yêu cầu Scale object 8 replicas.
- Nếu không có rule nào match scale subresource, **VAP giới hạn Deployment chính không đánh giá request đó**.

**Không tuyên bố giới hạn replicas của §4 là bất biến hệ thống**. Đó là giới hạn cụ thể trong phạm vi API request rule đã cấu hình.

### 10.3. Muốn bảo vệ scale: cần rules và expression khác

Về mặt thiết kế có thể cần policy match `deployments/scale` (và các workload scale subresources liên quan), nhưng phải xác minh:

- Resource/subresource và group/version mà API server đưa vào admission.
- **Object schema của Scale**, không phải Deployment đầy đủ.
- HPA, `kubectl scale`, GitOps/operator và các controllers sử dụng subresource nào.
- Tác động khi Deny: HPA không tăng đủ replicas dưới peak load có thể gây outage.
- Ranh giới RBAC và ngoại lệ/service account theo chính sách được phê duyệt.

Ví dụ concept CEL đối với một **Scale object**:

```cel
object.spec.replicas <= 3
```

Đừng copy nguyên toàn bộ VAP dành cho Deployment rồi bổ sung string `deployments/scale` vào resourceRules mà không thử **API discovery, schema, request version và controller behavior**. Mỗi resource type cần một ma trận allow/deny test riêng.

### 10.4. Status update thường không nên bị chặn tùy tiện

Controllers cập nhật `status` để phản ánh observed state. Một validation chỉ quan tâm user-provided desired state không nên vô tình ngăn các status updates. Nếu chặn status vì một field không liên quan, **Deployment controller có thể không cập nhật trạng thái** và dashboard/GitOps có thể báo lỗi khó giải thích.

Chỉ match UPDATE của `.../status` nếu thật sự có policy dành cho status operation và đã được controller owners review. Admission không phải nơi thuận tiện để thay logic reconciliation của controller.

### 10.5. Pod template không đồng nghĩa Pod creation

Một Deployment có Pod template được chấp nhận, ReplicaSet controller mới tạo Pods. Nếu chỉ có VAP match Deployments, **Pod được tạo bởi một đường khác** (Pod trực tiếp, Job/CronJob/DaemonSet/StatefulSet) có thể không được kiểm tra bởi rule đó.

Nếu policy muốn bảo vệ **mọi Pod runtime spec**, phải xem admission trên Pods hoặc dùng PSA/other policies phù hợp. Nếu muốn bảo vệ **template ở từng parent resource**, phải xem riêng từng schema, tránh bỏ sót initContainers/containers.

### 10.6. Policy thay đổi có thể ảnh hưởng cả automation

Những clients gửi request:

```text
kubectl apply → API server
GitOps controller → API server
HPA → scale subresource → API server
Deployment/StatefulSet/Job controllers → resources/subresources
Cluster operators → API server
```

Nếu policy Deny một UPDATE từ controller, controller thường retry và tiếp tục báo lỗi. **Nhiều requests bị chặn có thể tạo retry noise, lag và giảm availability**, không chỉ làm developer “bị lỗi kubectl”.

Trước enforce, thu thập những paths controllers sử dụng và **test ở min/max scale** theo SLO, nhất là policy liên quan replicas, resource requests, taints/affinity hoặc images.

### 10.7. Không tạo ngoại lệ bằng cách tự do thay đổi labels

Một user có thể bị Deny khi namespace có label policy enabled; họ muốn tự gỡ nhãn namespace hoặc object để bypass.

**Mô hình an toàn phải bảo vệ quyền chỉnh nhãn** bằng RBAC/authorization/admission và review, hoặc dùng một cách scoping không phụ thuộc field do user toàn quyền sửa. Một selector chỉ hữu ích cho security khi **metadata quyết định scope có nguồn đáng tin**.

## 11. Lab kind: ValidatingAdmissionPolicy + Binding + CEL

Lab chứng minh bốn điều:

1. Có thể tạo **VAP v1 và Binding** trên cluster hỗ trợ.
2. Binding chỉ bật `Deny` đối với Deployment CREATE/UPDATE trong **namespace lab được gắn nhãn riêng**.
3. Deployment 2 replicas được API server chấp nhận qua `--dry-run=server`.
4. Deployment 5 replicas bị Deny qua `--dry-run=server`, **không thực sự tạo** Deployment vi phạm.

**Không cần cài ValidatingWebhook server, Pod Security exception, policy engine bên thứ ba hay tạo Pod privileged**. Để test admission không cần kéo image thật hoặc chạy Deployment; API server chỉ nhận yêu cầu dry-run. Tuy nhiên, việc tạo VAP/Binding vẫn là **thay đổi cấp cluster**, chỉ làm trên cluster kind hoàn toàn riêng.

### 11.1. Danh sách resource và ranh giới sở hữu

```text
Cluster kind:              vap-lab
kubectl context:           kind-vap-lab
Namespace:                 vap-lab
Namespace label:           workshop.example.com/replica-limit=enabled
Policy cluster-scoped:     replica-limit.vap-lab.example.com
Binding cluster-scoped:    replica-limit-binding.vap-lab.example.com
Deployment allow:          replicas-allowed (server dry-run)
Deployment deny:           replicas-denied (server dry-run)
Policy constraint:         CREATE/UPDATE apps/v1 deployments, <= 3 replicas
Binding action:            Deny (chỉ namespace được gắn label)
```

Chỉ tạo resource này trên cluster thuộc chính bạn; đặt tên cụ thể và cleanup chính xác. Không dùng `kubectl delete validatingadmissionpolicies --all`, không xóa Binding do người khác sở hữu và không áp cùng policy lên cluster sản xuất.

### 11.2. Chuẩn bị kubectl, kind và một cluster mới

Yêu cầu:

- `kubectl` và `kind` đã sẵn sàng.
- Container engine tương thích kind, có thể chạy một control-plane và một worker.
- Cluster kind được tạo bằng một image node **có Kubernetes server hỗ trợ VAP v1**, thông thường v1.30+.
- Quyền tạo cluster kind và quyền cluster admin **chỉ trong cluster lab**.

Đọc:

```bash
kubectl version --client
kind version
kind get clusters
```

**Nếu tên cluster `vap-lab` đã tồn tại và không chắc thuộc quyền bạn, chọn tên khác; không xóa cluster đang tồn tại.** Với tên trống và cluster chỉ dành cho lab:

```bash
kind create cluster --name vap-lab

kubectl config get-contexts

kubectl --context kind-vap-lab cluster-info

kubectl --context kind-vap-lab get nodes -o wide
```

kind tự chọn node image theo phiên bản kind/config cục bộ nếu không chỉ định image. **Không mặc định image hiện tại sẽ chạy Kubernetes v1.30+**. Cần xem server thực và API discovery trước khi tiến hành.

### 11.3. Kiểm tra server version, VAP API và RBAC

```bash
kubectl --context kind-vap-lab version

kubectl --context kind-vap-lab \
  api-resources --api-group=admissionregistration.k8s.io

kubectl --context kind-vap-lab \
  explain validatingadmissionpolicy

kubectl --context kind-vap-lab \
  explain validatingadmissionpolicybinding

kubectl --context kind-vap-lab \
  auth can-i create validatingadmissionpolicies.admissionregistration.k8s.io

kubectl --context kind-vap-lab \
  auth can-i create validatingadmissionpolicybindings.admissionregistration.k8s.io
```

**Điều kiện dừng:**

- Kubernetes server không phục vụ `admissionregistration.k8s.io/v1` cho hai types trên.
- API server quá cũ, dùng bản alpha/beta với schema khác.
- RBAC không cho phép tạo Policy/Binding.
- Cluster kind không phải của bạn hoặc có workloads quan trọng.

Nếu v1 API không sẵn có, **dừng lab** hoặc dùng một kind node image/version được platform hỗ trợ theo quy trình riêng; không chép ví dụ v1 vào cluster alpha/beta rồi đoán fields.

### 11.4. Tạo namespace lab và label scope

Kiểm tra:

```bash
kubectl --context kind-vap-lab \
  get namespace vap-lab
```

Nếu namespace chưa có, trên cluster riêng:

```bash
kubectl --context kind-vap-lab \
  create namespace vap-lab

kubectl --context kind-vap-lab \
  label namespace vap-lab \
  workshop.example.com/replica-limit=enabled

kubectl --context kind-vap-lab \
  get namespace vap-lab --show-labels
```

Nhãn ở **Namespace**, không phải Deployment. Binding dùng `namespaceSelector` nên việc Deployment có/không có nhãn cùng key không làm nó match nếu namespace chưa được gắn nhãn.

Nếu namespace đã tồn tại và có tài nguyên của người khác, chọn tên riêng khác và thay **tất cả** metadata.namespace/commands, không xóa namespace để “giành tên”.

### 11.5. Manifest Policy: vap-policy.yaml

Lưu file local `vap-policy.yaml`:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: replica-limit.vap-lab.example.com
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups:
          - apps
        apiVersions:
          - v1
        operations:
          - CREATE
          - UPDATE
        resources:
          - deployments
        scope: Namespaced
  validations:
    - expression: "!has(object.spec.replicas) || object.spec.replicas <= 3"
      message: "Lab Deployment must request no more than three replicas"
```

Các điểm cần kiểm:

- `kind: ValidatingAdmissionPolicy` là **cluster-scoped**, không khai `metadata.namespace`.
- `failurePolicy: Fail` giúp quan sát tình huống evaluator error dưới hành động Deny nếu có, nhưng lab chỉ dùng expression guard trường optional.
- Rules chỉ match `apps/v1 deployments` trên CREATE/UPDATE, không match Pod/ConfigMap/Scale.
- Validation false khi replicas=5.
- Policy có tên prefix demo độc nhất để cleanup an toàn.

**Không dùng policy này để giới hạn HPA tuyệt đối**; `deployments/scale` không được match ở đây.

### 11.6. Manifest Binding: vap-binding.yaml

Lưu file local `vap-binding.yaml`:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: replica-limit-binding.vap-lab.example.com
spec:
  policyName: replica-limit.vap-lab.example.com
  validationActions:
    - Deny
  matchResources:
    namespaceSelector:
      matchLabels:
        workshop.example.com/replica-limit: "enabled"
```

Nhắc lại: **Binding cũng cluster-scoped**, nhưng scope evaluation được giới hạn qua `matchResources.namespaceSelector`. Không thêm `objectSelector` có thể bị user tự thay labels để bypass; policy match Deployments trong namespace lab đã label.

### 11.7. Đọc diff và dry-run của chính hai policy objects

```bash
kubectl --context kind-vap-lab \
  apply --dry-run=server -f vap-policy.yaml -o name

kubectl --context kind-vap-lab \
  apply --dry-run=server -f vap-binding.yaml -o name

kubectl --context kind-vap-lab \
  diff -f vap-policy.yaml

kubectl --context kind-vap-lab \
  diff -f vap-binding.yaml
```

`kubectl diff` có thể trả exit code 1 khi có khác biệt. Dry-run **không kích hoạt một policy mới**, vì object chỉ tồn tại tạm trong request. Để kiểm tra Deny thật, cần tạo Policy và Binding trên **cluster lab** trước.

Đặc biệt, nếu Binding dry-run báo không tìm thấy Policy chưa được tạo, hãy apply **Policy trước** rồi test Binding; đừng kết luận mọi phiên bản cho phép tạo Binding tham chiếu một policy chưa tồn tại. Xác nhận exact API error.

### 11.8. Apply Policy trước, Binding sau

Chỉ trên kind riêng:

```bash
kubectl --context kind-vap-lab \
  apply -f vap-policy.yaml

kubectl --context kind-vap-lab \
  get validatingadmissionpolicy replica-limit.vap-lab.example.com -o yaml

kubectl --context kind-vap-lab \
  apply -f vap-binding.yaml

kubectl --context kind-vap-lab \
  get validatingadmissionpolicybinding \
    replica-limit-binding.vap-lab.example.com -o yaml
```

Đọc kỹ:

- Policy và Binding tên đúng.
- Expression và message đúng.
- Resource rules đúng `apps/v1 deployments`.
- Binding action `Deny`.
- Namespace selector chỉ match nhãn lab.
- Bất kỳ type-checking warnings hoặc status conditions do server báo.

Một số thành phần cập nhật bất đồng bộ; sau khi apply, không được coi Binding xuất hiện là bằng chứng policy đã evaluate. **Negative test là phép kiểm chứng cuối**.

### 11.9. Deployment hợp lệ: deploy-allowed.yaml

Lưu file local `deploy-allowed.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: replicas-allowed
  namespace: vap-lab
  labels:
    app: replicas-allowed
spec:
  replicas: 2
  selector:
    matchLabels:
      app: replicas-allowed
  template:
    metadata:
      labels:
        app: replicas-allowed
    spec:
      containers:
        - name: web
          image: nginx:1.28-alpine
          ports:
            - containerPort: 80
```

Không cần chạy NGINX để đánh giá VAP. Manifest Deployment hợp lệ với Kubernetes schema; bài **chỉ gửi server-side dry-run**, nên không kéo image hay tạo Pod thật.

### 11.10. Deployment vi phạm: deploy-denied.yaml

Lưu file local `deploy-denied.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: replicas-denied
  namespace: vap-lab
  labels:
    app: replicas-denied
spec:
  replicas: 5
  selector:
    matchLabels:
      app: replicas-denied
  template:
    metadata:
      labels:
        app: replicas-denied
    spec:
      containers:
        - name: web
          image: nginx:1.28-alpine
          ports:
            - containerPort: 80
```

**Không apply bình thường manifest vi phạm**. Chỉ gửi nó dưới dạng `--dry-run=server` để quan sát admission Deny.

### 11.11. Positive test bằng server-side dry-run

```bash
kubectl --context kind-vap-lab -n vap-lab \
  apply --dry-run=server \
  -f deploy-allowed.yaml -o name
```

Kỳ vọng:

```text
deployment.apps/replicas-allowed
```

hoặc thông báo dry-run thành công tùy kubectl version. Điều này chứng minh schema/admission chấp nhận request hợp lệ; **không chứng minh deployment đã tạo Pods hoặc Service có traffic**.

Nếu request hợp lệ vẫn bị Deny:

- Đọc exact error và xem policy nào từ chối.
- Kiểm tra có policy khác trên cluster lab không.
- Xác minh CEL expression type, namespace label và Binding.
- Đọc server version/feature support.

### 11.12. Negative test bằng server-side dry-run

```bash
kubectl --context kind-vap-lab -n vap-lab \
  apply --dry-run=server \
  -f deploy-denied.yaml -o name
```

Kỳ vọng khi VAP plugin thực sự hoạt động và scope đúng:

```text
Error from server (Forbidden/Invalid/...):
  ... Lab Deployment must request no more than three replicas ...
```

**Wording/status reason có thể khác** theo API server/kubectl version và các admission plugins khác. Tiêu chí là **request không được chấp nhận do VAP validation**, có policy/message phù hợp, **không phải** chỉ đơn thuần lệnh exit nonzero vì thiếu RBAC hoặc YAML sai.

**Không chạy `kubectl apply -f deploy-denied.yaml`** để lấy bằng chứng Deny. Server dry-run đã đủ để kiểm tra admission mà không tạo deployment vi phạm.

### 11.13. Xác minh dry-run không tạo Deployments

```bash
kubectl --context kind-vap-lab -n vap-lab \
  get deployments

kubectl --context kind-vap-lab -n vap-lab \
  get deployment replicas-allowed

kubectl --context kind-vap-lab -n vap-lab \
  get deployment replicas-denied
```

Trên namespace lab mới, kỳ vọng không có hai Deployments trên vì tất cả requests đều dùng dry-run. **NotFound không tự chứng minh VAP deny**: cả allow dry-run và deny dry-run đều không persist; phải lưu output/exit code của hai phép thử để phân biệt.

### 11.14. Kiểm chứng điều kiện namespace selector

Kiểm tra:

```bash
kubectl --context kind-vap-lab \
  get namespaces --show-labels

kubectl --context kind-vap-lab \
  get validatingadmissionpolicybinding \
  replica-limit-binding.vap-lab.example.com -o yaml
```

Kỳ vọng Binding chọn namespace có label `workshop.example.com/replica-limit=enabled`. **Không tự nhãn thêm namespace khác** chỉ để thử policy. Nếu muốn test exclusion, tạo một namespace control disposable trên cùng kind và file deployment khác đúng namespace, nhưng đây là phần mở rộng tùy chọn, không cần cho kết quả chính.

### 11.15. Nếu negative test unexpectedly được allow

Không vội áp policy vào production. Kiểm tra theo thứ tự:

1. Server có hỗ trợ VAP v1 và admission plugin thực sự hoạt động?
2. `vap-policy.yaml` có được persist thật, không chỉ dry-run?
3. `vap-binding.yaml` đã được persist, `policyName` đúng chưa?
4. Namespace `vap-lab` có label đúng chính tả/value chưa?
5. ResourceRule match `apps/v1 deployments CREATE` chưa?
6. Expression có thật trả false với `replicas: 5` không?
7. Có lỗi type-checking/params được log ở Policy status không?
8. Có propagation delay hoặc API server config đặc biệt không?

**Đừng sửa bằng cách bỏ namespaceSelector trên Binding**: điều đó tăng blast radius lên mọi namespaces và không giải quyết nguyên nhân gốc.

### 11.16. Nếu negative test bị chặn do nguyên nhân khác

Ví dụ API trả:

```text
Error from server (Forbidden): User cannot create deployments
```

Đây là **RBAC denial**, không phải VAP success. Một lỗi schema như selector Pod labels không match template labels cũng có thể gây reject.

Chỉ kết luận VAP Deny khi error/message/evidence **gắn với chính policy/CEL**. Dùng namespace lab và quyền đủ trong cluster kind, không leo thang quyền production.

### 11.17. Đọc Policy status và các cảnh báo CEL

```bash
kubectl --context kind-vap-lab \
  get validatingadmissionpolicy \
  replica-limit.vap-lab.example.com -o yaml

kubectl --context kind-vap-lab \
  describe validatingadmissionpolicy \
  replica-limit.vap-lab.example.com

kubectl --context kind-vap-lab \
  get validatingadmissionpolicybindings
```

Tùy phiên bản và tính năng, Policy status có thể chứa thông tin type checking/expression warnings; API có thể không điền ngay mọi trường. **Không lấy việc không thấy warning làm bằng chứng duy nhất** rằng expression đúng. Kết hợp positive/negative admission tests và exact errors.

Nếu cần audit logs của API server, chỉ đọc qua platform/admin quyền phù hợp; **không bật API server debug logging, không trích Secret values** làm dữ liệu test.

### 11.18. Mở rộng có điều kiện: đổi action sang Warn

**Tùy chọn trên cluster kind riêng**: Sau khi đã xác nhận `Deny` hoạt động, có thể thử rollout từ cảnh báo sang cưỡng chế bằng việc sửa **file binding lab**:

```yaml
spec:
  policyName: replica-limit.vap-lab.example.com
  validationActions:
    - Warn
  matchResources:
    namespaceSelector:
      matchLabels:
        workshop.example.com/replica-limit: "enabled"
```

Đây là **trích** chỉ phần spec cần thay, không phải Binding hoàn chỉnh. Cần sửa `vap-binding.yaml` tương ứng, sau đó:

```bash
kubectl --context kind-vap-lab \
  apply --dry-run=server -f vap-binding.yaml -o name

kubectl --context kind-vap-lab \
  diff -f vap-binding.yaml

# Chỉ trong cluster kind riêng sau khi xác minh diff:
kubectl --context kind-vap-lab \
  apply -f vap-binding.yaml

kubectl --context kind-vap-lab -n vap-lab \
  apply --dry-run=server -f deploy-denied.yaml -o name
```

Khi Binding thật sự ở `Warn`, request 5 replicas có thể **được admission chấp nhận nhưng kèm warning**, vì policy này không Deny. Không gọi hành vi đó là bypass: đây chính là ý nghĩa của Warn.

**Sau phép thử, phục hồi file Binding về `validationActions: [Deny]` nếu tiếp tục dùng lab**, và xác minh Deny lại. Không đổi action từ Deny sang Warn trên production mà chưa có change approval.

### 11.19. Mở rộng khác: test UPDATE không cần tạo Pod thật

Lab chính chứng minh CREATE. Nếu muốn kiểm thử UPDATE thì cần một Deployment thật đang tồn tại. Tuy nhiên, việc tạo Deployment sẽ khiến ReplicaSet controller tạo Pod, có thể kéo image và tiêu tốn tài nguyên.

**Thay vì làm điều đó trong bài bắt buộc**, hãy:

- Ghi rõ UPDATE là một operation được rules chọn nhưng chưa được lab này thực thi.
- Trong staging/CI test cluster riêng, nếu có nhu cầu, dùng workload disposable được kiểm soát, có quota và cleanup.
- Khi chuyển resource/version, test update paths của kubectl, GitOps và controller tương ứng.

**Không tuyên bố CREATE dry-run chứng minh UPDATE, HPA và Scale subresource đều đã hoạt động đúng.** Kiểm thử phải theo từng API request path thật.

### 11.20. Cleanup theo đúng thứ tự, phạm vi và quyền sở hữu

Trước cleanup, xác nhận chỉ có hai cluster-scoped objects **do chính lab tạo**:

```bash
kubectl --context kind-vap-lab \
  get validatingadmissionpolicy replica-limit.vap-lab.example.com

kubectl --context kind-vap-lab \
  get validatingadmissionpolicybinding \
    replica-limit-binding.vap-lab.example.com

kubectl --context kind-vap-lab \
  get namespace vap-lab --show-labels
```

Nếu đã thay đổi Binding sang Warn, không cần đưa Deny trở lại chỉ để dọn; **xóa Binding trước** để vô hiệu hóa phạm vi policy:

```bash
kubectl --context kind-vap-lab \
  delete -f vap-binding.yaml

kubectl --context kind-vap-lab \
  delete -f vap-policy.yaml
```

Lưu ý: Kubernetes delete áp theo `kind`, `metadata.name` trong file, không phụ thuộc các validationActions cuối cùng trong file. **Chỉ sử dụng những file chứa tên riêng của lab và đã đối chiếu với API objects**.

Nếu namespace được tạo riêng cho lab và không còn resource quan trọng:

```bash
kubectl --context kind-vap-lab \
  delete namespace vap-lab

kubectl --context kind-vap-lab \
  get validatingadmissionpolicies

kubectl --context kind-vap-lab \
  get validatingadmissionpolicybindings
```

Không dùng lệnh xóa theo `--all`, tránh xóa Policies/Bindings của người khác. Các objects cluster-scoped có thể vẫn tồn tại khi xóa namespace: **namespace cleanup không tự xóa VAP hoặc Binding**.

Chỉ khi **toàn bộ cluster kind vap-lab thuộc riêng bạn**, không chứa dữ liệu/lab của người khác:

```bash
kind delete cluster --name vap-lab
```

Lệnh cuối hủy **toàn bộ cluster kind**, không phải chỉ namespace. Không bao giờ đổi tên cluster trong lệnh thành một cluster production có tên gần giống.

### 11.21. Bảng ghi kết quả thực hành

| Phép thử | Kết quả kỳ vọng | Khẳng định được | Không khẳng định được |
|---|---|---|---|
| Server v1 discovery | VAP/Binding được serve | API version hỗ trợ các types | Admission plugin thực thi đúng |
| RBAC can-i | yes trong cluster kind | Người lab có quyền thao tác | User production có quyền |
| Policy apply | Object được lưu | Policy schema được chấp nhận | Policy có tác dụng ngay khi chưa Binding |
| Binding apply | Binding tồn tại, scope đúng | Policy được liên kết | CEL đã chạy với request thực |
| Positive dry-run | Deployment 2 replicas được allow | Request này không bị policy Deny | Deployment đang chạy/Ready |
| Negative dry-run | Deployment 5 replicas bị VAP Deny | CEL/rules/action match trường hợp này | Các subresources đều được bảo vệ |
| Không có Deployment objects | NotFound | Dry-run không persist | Không tự phân biệt allow với deny |
| Warn thử nghiệm | Có warning, request có thể được allow | Action rollout có thể quan sát | Cùng policy đã enforce Deny |
| Cleanup | Xóa đúng Binding/Policy/Namespace | Không còn objects lab | Cluster khác cũng đã sạch |

**Bằng chứng quan trọng nhất là cặp positive/negative admission response có thể tái hiện trên cluster lab**; đừng chọn một thông báo có lợi rồi bỏ qua phép thử còn lại.

### 11.22. Những điều lab không kiểm chứng

Lab **không**:

- Chạy Kubernetes autoscaler, HPA hay kiểm tra `deployments/scale`.
- Chặn Pod, CronJob, Job, DaemonSet hoặc StatefulSet bằng policy này.
- Dùng parameter CRD/paramRef.
- Tạo audit pipeline hay đối chiếu external policy engine.
- Benchmark CEL evaluation cost trên production-size objects.
- Chứng minh mọi distribution/provider của Kubernetes hỗ trợ VAP.
- Chứng minh một policy chỉ có VAP đủ chống mọi security attack.

Nêu đúng phạm vi giúp người học hiểu admission là **một tập requests được match và đánh giá**, không phải phép bảo vệ tự động trên mọi hành vi Kubernetes.

## 12. Troubleshooting VAP theo lớp

### 12.1. Cây quyết định

```mermaid
flowchart TB
    A["Request không có kết quả mong đợi"] --> B{"API có hỗ trợ<br/>VAP v1?"}
    B -->|"Không"| BV["Server/version/API discovery<br/>không phù hợp"]
    B -->|"Có"| C{"Policy và Binding<br/>được persist?"}
    C -->|"Không"| CV["RBAC, YAML schema,<br/>resource names"]
    C -->|"Có"| D{"Rules và selector<br/>có match request?"}
    D -->|"Không"| DV["Group/version/resource/<br/>subresource, ns labels"]
    D -->|"Có"| E{"CEL compile/evaluate<br/>đúng kiểu và giá trị?"}
    E -->|"Không"| EV["Status warnings, missing fields,<br/>params, failurePolicy"]
    E -->|"Có"| F{"Binding action<br/>đúng Deny/Warn/Audit?"}
    F -->|"Không"| FV["Xem validationActions,<br/>policy overlap và audit config"]
    F -->|"Có"| G["Đọc chính xác API response<br/>và các admission checks khác"]
```

Mỗi nhánh có thể có **nhiều nguyên nhân cùng lúc**. Ví dụ Binding match nhưng policy expression lỗi, trong khi quyền RBAC của user cũng bị từ chối trước admission. Hãy xác định **request đi được tới bước nào** thay vì sửa expression mù.

### 12.2. Bắt đầu từ context và API discovery

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> version

kubectl --context <APPROVED_CONTEXT> \
  api-resources --api-group=admissionregistration.k8s.io

kubectl --context <APPROVED_CONTEXT> \
  get validatingadmissionpolicies

kubectl --context <APPROVED_CONTEXT> \
  get validatingadmissionpolicybindings
```

Nếu resource type không tồn tại:

- Server có thể quá cũ hoặc chưa serve API.
- API group/version khác cú pháp ví dụ.
- Cluster có cấu hình distribution/version không hỗ trợ.

**Không đọc `kubectl version --client` rồi kết luận control plane có tính năng stable**.

### 12.3. Binding không tham chiếu đúng Policy

Một Binding:

```yaml
spec:
  policyName: replica-limt.example.com
```

trong khi Policy tên `replica-limit.example.com`. Đây là lỗi tên, không phải CEL.

Điều tra:

```bash
kubectl --context <APPROVED_CONTEXT> \
  get validatingadmissionpolicy <POLICY_NAME> -o yaml

kubectl --context <APPROVED_CONTEXT> \
  get validatingadmissionpolicybinding <BINDING_NAME> -o yaml
```

So sánh `metadata.name` và `spec.policyName` chính xác, kể cả dấu chấm/gạch nối. Không sửa một Binding production đang dùng mà chưa review impacts.

### 12.4. Binding không match namespace

Nếu label:

```text
workshop.example.com/replica-limit=enabled
```

nhưng Binding match value `"enforce"`, request bị skip. Đọc:

```bash
kubectl --context <APPROVED_CONTEXT> \
  get namespace <NAMESPACE> --show-labels

kubectl --context <APPROVED_CONTEXT> \
  get validatingadmissionpolicybinding <BINDING_NAME> -o yaml
```

**Không bỏ namespaceSelector để thử trên production**. Chọn namespace staging có label đã review, hoặc xem exact mismatch.

### 12.5. Policy match Deployment nhưng request đi qua Scale

Một người dùng chạy:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  scale deployment/<DEPLOYMENT_NAME> --replicas=8
```

**Chỉ là ví dụ khái niệm, không chạy lên production từ bài này.** Nếu Policy rules chỉ `resources: ["deployments"]`, Scale subresource không được match.

Đọc audit/request path hoặc controller behavior để xác nhận operation. Nếu muốn giới hạn /scale, cần rule mới, expression phù hợp với Scale object và test HPA. Không nên sửa policy đang hoạt động giữa lúc autoscaling đang khắc phục tải cao.

### 12.6. Violation Deny hay RBAC Forbidden?

Hai lỗi nhìn có thể tương tự:

```text
Forbidden: User cannot create deployments
```

và:

```text
Denied by validating admission policy:
  Deployment must request no more than three replicas
```

Lỗi thứ nhất thường đến từ authorization; lỗi thứ hai từ validation. **RBAC deny xảy ra trước admission**, nên không được dùng một request thiếu quyền làm phép thử VAP.

### 12.7. Syntax/type error CEL

Ví dụ:

```cel
object.spec.replicas < 'three'
```

Số và string không tương thích. Xem:

- Policy `status`/type-checking warnings khi được expose.
- API error khi tạo/sửa Policy.
- Logs của admission subsystem qua platform nếu có quyền.
- Minimal expression và positive/negative dry-run test.

Không lấy việc một request khác thành công làm bằng chứng expression hiện tại đã evaluate: nó có thể **không match Binding**.

### 12.8. Missing field và failurePolicy Fail

Expression:

```cel
object.metadata.labels['owner'] == 'platform'
```

có thể lỗi khi thiếu map/key. Nếu `failurePolicy: Fail` và action Deny, API có thể từ chối vì evaluator error, không phải message mong muốn “owner label required”.

Sửa theo hướng guard:

```cel
has(object.metadata.labels) &&
  'owner' in object.metadata.labels &&
  object.metadata.labels['owner'] == 'platform'
```

Test cả object thiếu labels, labels rỗng, owner khác platform và owner đúng. **Không chuyển Fail sang Ignore để né việc viết guard**.

### 12.9. params không tìm thấy

Khi Policy dùng `paramKind` và Binding dùng `paramRef`, kiểm tra:

- ParamKind apiVersion/kind và CRD/schema.
- Param object name/namespace có tồn tại?
- Binding có đúng `paramRef.name` hoặc selector không?
- Các quyền cần thiết để resolve parameter đã sẵn sàng?
- `parameterNotFoundAction`, `failurePolicy` và `validationActions` phối hợp thế nào?

Một thay đổi param namespace/name có thể khiến policy **fail-open hoặc fail-closed** khác kỳ vọng. Không xóa param trước khi di chuyển tất cả Binding references.

### 12.10. Warn không xuất hiện ở terminal

Nếu Binding action Warn và CEL false, kubectl/client có thể hiển thị HTTP warning. Nhưng logs/format/transport có thể ảnh hưởng cách trình bày; một CI tool có thể ẩn warnings.

Kiểm tra exact Binding/action, request match, client stderr/warnings và API server behavior. Không dựa vào việc “không thấy warning ở dashboard” để tuyên bố policy không chạy.

### 12.11. Audit không có Kubernetes Event

`Audit` trong Binding liên quan **API audit record annotations** khi audit logging được cấu hình. Nó **không nhất thiết sinh Event object** ở namespace và không tự tạo Prometheus metric tùy tên.

Nếu cần theo dõi vi phạm:

1. Định nghĩa audit policy/sink/retention với đội platform.
2. Kết nối pipeline tới dashboard/alerting.
3. Phân loại theo policy, binding, namespace và client.
4. Tránh log raw Secret/object payload.
5. Test một request vi phạm ở namespace lab và xác nhận audit sink có record.

### 12.12. HPA hoặc controller liên tục bị Deny

Biểu hiện:

- HPA báo lỗi update scale.
- GitOps controller retry cùng manifest.
- Operator báo reconcile failures.
- Deployment rollout không tiến được.

Điều tra request path, operation, policy scope và những clients đang match. **Không vô hiệu hóa toàn bộ VAPs**, hãy tách policy có lỗi và sử dụng runbook rollback Binding chính xác theo owner.

### 12.13. Một policy chặn mọi Deployment trong nhiều namespaces

Có thể vì:

- Binding không có namespaceSelector phù hợp.
- Namespace labels quá rộng hoặc được tái sử dụng.
- Một Binding thứ hai match toàn cluster.
- Policy `matchConstraints` bao phủ nhiều resource rules hơn dự định.
- Expression lỗi + Fail/Deny.

**Ưu tiên dừng rollout và giảm blast radius theo change plan**, không sửa một nhãn ở tất cả namespaces mà chưa hiểu tác động.

### 12.14. Bảng triage nhanh

| Triệu chứng | Nguyên nhân cần xem | Bằng chứng |
|---|---|---|
| `no matches for kind ValidatingAdmissionPolicy` | API server cũ hoặc API group/version không serve | version, api-resources, explain |
| `unknown field` khi apply Policy | Schema/API version/indentation sai | server-side dry-run, explain |
| Binding có nhưng request không bị Deny | Selector/rules không match, action Warn/Audit | Policy+Binding YAML, namespace labels |
| Vi phạm bằng `kubectl scale` nhưng không bị Deny | /scale subresource không match | resources rules, request path |
| Request chuẩn bị bị Deny không rõ | CEL error, other admission policy | Error body, policy status, logs |
| Policy có type-check warnings | Expression/schema mismatch | status.typeChecking, dry-run cases |
| `failurePolicy: Ignore` nhưng false vẫn bị Deny | Ignore chỉ cho evaluation errors | validation result vs error |
| ParamRef trỏ object không có | Missing param action, RBAC, namespace | Binding paramRef, param kind/object |
| Warn không chặn | Action chỉ warning | Binding validationActions |
| Audit không thấy Events | Audit pipeline khác Event API | API audit logs/config |
| Deployments của controller stuck | Policy deny CREATE/UPDATE trên controller path | Events, controller logs, resourceRules |
| Scope mở rộng bất ngờ | Label permissions/Binding overlap | All Bindings, namespace labels |
| Regex/cost error | Expression quá phức tạp/limits | Policy warnings, API error |
| Request deny vì RBAC | Authorization trước VAP | auth can-i, error |
| Existing resources vẫn vi phạm | Admission không phải periodic reconciliation | Rule triggers, object update history |

## 13. Runbook production: từ đề xuất policy đến Deny an toàn

Một ValidatingAdmissionPolicy có thể ảnh hưởng trực tiếp khả năng **deploy, scale và khắc phục sự cố**. Từ chối một thay đổi có thể là chính sách đúng, nhưng từ chối nhầm API request của HPA/operator khi hệ thống đang tải cao có thể gây outage. Vì vậy rollout policy phải theo **change management có bằng chứng, phạm vi nhỏ và rollback rõ**.

### 13.1. Giai đoạn 0 — xác định yêu cầu và owner

Trước khi viết CEL, trả lời:

1. Bài toán nghiệp vụ là gì: tiêu chuẩn tên, nhãn owner, hạn mức replicas, image source hay resource requests?
2. Vì sao API schema/PSA/RBAC hiện có chưa đáp ứng?
3. Chính sách áp cho **CREATE**, **UPDATE**, **DELETE**, **CONNECT** hay subresource cụ thể nào?
4. Những resource types/group/versions nào cần match?
5. Những namespace/team/môi trường nào phải enforce?
6. User có thể sửa metadata dùng để chọn scope hay không?
7. Controller nào cũng gửi cùng loại request? HPA/GitOps/operator có bị ảnh hưởng?
8. Failure mode nên là Deny hay Warn/Audit? Vì sao?
9. Có exception được thiết kế theo quy trình không?
10. Ai sở hữu policy, Binding, audit dashboard và rollback?

**Không lấy “vì VAP làm được” làm lý do xây một policy**; cần so sánh với PSA, API validation, Namespace ResourceQuota/LimitRange, RBAC và controller khác. Ví dụ giới hạn CPU/memory tổng thể của namespace có thể phù hợp với ResourceQuota hơn một CEL kiểm tra mỗi Deployment riêng lẻ.

### 13.2. Giai đoạn 1 — điều tra tính năng trên cluster

Chỉ đọc:

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> version

kubectl --context <APPROVED_CONTEXT> \
  api-resources --api-group=admissionregistration.k8s.io

kubectl --context <APPROVED_CONTEXT> \
  get validatingadmissionpolicies

kubectl --context <APPROVED_CONTEXT> \
  get validatingadmissionpolicybindings
```

Kiểm tra:

- API v1 VAP/Binding được server hỗ trợ không?
- Feature/admission plugin được platform bật không?
- Policy/controller nào đã enforce các rules tương tự?
- RBAC có cho nhóm quản lý policy thực hiện change không?
- Audit configuration có cung cấp dữ liệu để đánh giá không?

Nếu thiếu RBAC, **không đề xuất cấp cluster-admin cho cả developer team**. Chỉ một pipeline/service account chuyên quản lý admission policies nên có quyền cluster-scoped phù hợp, và yêu cầu phải được review.

### 13.3. Giai đoạn 2 — viết threat model và failure model

Nêu rõ:

- **Tài sản cần bảo vệ:** production workload availability, dữ liệu, Secret, cluster control plane.
- **Chủ thể:** developer, service account CI, GitOps controller, operators và người có quyền sửa namespace labels.
- **Đường bypass:** update subresources, resource type khác, objectSelector user mutable, paramRef bị đổi hoặc vắng mặt, failurePolicy Ignore.
- **Rủi ro availability:** lỗi CEL type checking, cost, fail-closed trong đợt incident, policy đánh nhầm system namespace.
- **Đường xử lý ngoại lệ:** ticket, approver, thời hạn, điều kiện giới hạn và audit.

Một policy chặn Deployment replicas trên main resource chỉ bảo vệ **một đường cập nhật**; threat model phải nói rõ nếu HPA /scale được phép vượt giới hạn vì SLO hoặc cần kiểm soát khác.

### 13.4. Giai đoạn 3 — chọn đúng mechanism

| Nhu cầu | Cơ chế nên xem trước | Lý do |
|---|---|---|
| Chỉ cho team X tạo Deployment | RBAC | Bài toán authorization |
| Chống Pod privileged/hostPath | PSA Restricted/Baseline | Có policy dựng sẵn |
| Mặc định thêm annotation | Mutating admission/defaulting | VAP không mutate |
| Ràng buộc một field trên CRD | CRD schema + CEL | Đặt constraint gần data type |
| Yêu cầu một nhãn tên cụ thể trên Deployment | VAP CEL | Đơn giản, không cần webhook riêng |
| Giới hạn tổng tài nguyên namespace | ResourceQuota/LimitRange | Bộ điều khiển quota chuyên dụng |
| Xác minh image chữ ký từ registry | Signature admission solution/webhook được duyệt | CEL không gọi registry để verify |
| Kiểm tra tình trạng external ticket/database | Webhook/service integration được duyệt | Cần dữ liệu ngoài request |
| Tự bảo đảm replicas và workload Ready | Deployment/HPA/controllers | Reconciliation, không phải chỉ admission |

Không phải mọi chính sách “nên có” đều là VAP. Một mô hình kết hợp đúng lớp **dễ vận hành hơn** một VAP cố giải quyết toàn bộ bảo mật.

### 13.5. Giai đoạn 4 — thiết kế Policy và Binding riêng

Quyết định:

- **Policy name/version:** tách bản thay đổi lớn để rollback.
- **ResourceRules:** chính xác group/version/resources/operations/scope.
- **matchPolicy:** Exact/Equivalent theo API versions cần hỗ trợ.
- **MatchConditions:** nếu cần filter bổ sung, không dùng như ngoại lệ giả nhãn.
- **Validation expressions:** bool, guard missing fields và null.
- **FailurePolicy:** Fail/Ignore theo yêu cầu bảo vệ và SLO.
- **Binding scope:** namespaceSelector/objectSelector chỉ trên metadata đáng tin.
- **Validation actions:** Warn/Audit khi thử, Deny khi đã được duyệt.
- **Parameters:** chỉ khi cần dùng chung với nhiều giới hạn và đã có CRD schema/quyền.

**Không lưu cả policy và binding Deny toàn cluster trong một tệp rồi apply không kiểm tra**; tách vòng đời giúp triển khai Policy chưa enforce, sau đó mới bật Binding có phạm vi.

### 13.6. Giai đoạn 5 — lập ma trận allow/deny có edge cases

Một change review không đủ nếu chỉ có “tạo Deployment 2 replicas thành công”.

| Test | Kỳ vọng | Bẫy cần kiểm tra |
|---|---|---|
| CREATE Deployment replicas=2 ở namespace target | Allow | API/Binding đúng |
| CREATE Deployment replicas=5 ở namespace target | Deny/Warn tùy phase | CEL trả false đúng |
| CREATE Deployment không khai replicas | Kết quả được thiết kế | Defaulting/has |
| CREATE Deployment ở namespace ngoài scope | Skip | namespaceSelector đúng |
| CREATE ConfigMap cùng namespace | Skip | ResourceRule đúng |
| UPDATE Deployment từ 2 sang 5 | Deny nếu match UPDATE | Operation rules |
| UPDATE Deployment chỉ đổi image, replicas hợp lệ | Allow | Không chặn vô cớ |
| UPDATE /scale từ 2 lên 5 | Theo chính sách riêng | Subresource bypass/controller |
| UPDATE /status | Skip nếu rule chỉ main resource | Không chặn controller status |
| HPA scale-up khi tải cao | SLO-safe theo thiết kế | Controller rights và subresource |
| Param missing/null, nếu dùng | Fail/allow có chủ đích | ParamRef/failurePolicy |
| CEL invalid type/missing label | Không gây lỗi không dự đoán | Expression guards |
| Namespace label bị đổi bởi user | Không bypass nếu là security policy | RBAC/admission label ownership |

Mỗi dòng cần **kết quả thực từ staging/CI**, không chỉ suy từ tên trường.

### 13.7. Giai đoạn 6 — bật Warn/Audit trên phạm vi nhỏ

Trên cluster staging hoặc namespace canary:

1. Apply Policy (không binding Deny).
2. Apply Binding chọn **namespace label riêng**, `validationActions: ["Warn"]` hoặc Warn+Audit theo version.
3. Tạo test requests hợp lệ/không hợp lệ bằng `--dry-run=server`.
4. Đọc HTTP warnings và API audit records nếu có.
5. Ghi nhận các controller requests bị đánh dấu vi phạm.
6. Kiểm tra errors/typeChecking và time cost.
7. Sửa policy expression/matching thay vì nới toàn bộ scope.

**Warn không bảo vệ production**, nó là công cụ thử trước enforcement. Không triển khai một policy security-critical chỉ ở Warn rồi báo cáo đã “bật bảo vệ”.

### 13.8. Giai đoạn 7 — canary Deny

Chọn namespace production có owner đồng ý, workload ít phụ thuộc và khả năng rollback tốt. Xác minh các clients thật:

- Kubectl/manual deployment.
- GitOps reconciliation.
- HPA/scale subresource khi policy liên quan replicas.
- Operators và update controllers.
- Namespace lifecycle/tên nhãn.

Chỉ đổi Binding sang Deny trong **phạm vi canary** nếu:

- Không có violations ngoài dự kiến.
- Không có controller bị mắc retry.
- Audit/readiness/SLO bình thường.
- Có người trực và kế hoạch rollback.

**Không thực hiện “Deny toàn cluster” trong một bước vì lab 2 manifests đã pass**.

### 13.9. Giai đoạn 8 — mở rộng với quyền giới hạn

Sau canary:

1. Mở sang nhóm namespaces kế tiếp.
2. So sánh admission deny rate và workloads SLO.
3. Tránh scope trùng lặp giữa bindings/các policy engines.
4. Tài liệu hóa ngoại lệ từng namespace/môi trường.
5. Gắn owner trên Policy/Binding trong GitOps.
6. Lưu version baseline để rollback.

Nếu policy có `failurePolicy: Fail`, cần có on-call có khả năng xử lý một evaluator error khiến deploy bị block. Fail-closed là lựa chọn bảo vệ, **không miễn yêu cầu khả dụng và quan sát**.

### 13.10. Giai đoạn 9 — rollback khi có sự cố

Nếu một policy mới gây chặn requests quan trọng:

- Xác định **Binding cụ thể** đang tạo hiệu ứng và policy nào nó tham chiếu.
- Giảm phạm vi hoặc tạm chuyển action theo **quy trình ứng cứu được duyệt**, ưu tiên thay đổi nhỏ nhất có thể rollback.
- Không sửa mọi namespace labels tùy tiện.
- Không xóa tất cả VAP policies hay tắt admission plugin ở control plane.
- Nếu cần loại bỏ policy, **xóa/disable Binding trước** để ngừng enforcement, sau đó xử lý Policy sau khi điều tra.
- Ghi lại deny/audit logs và khôi phục rule đúng trước khi enable lại.

**Phân quyền rollback là vấn đề quan trọng**: quyền sửa các object cluster-scoped không nên mở rộng cho tất cả developers, nhưng on-call/platform phải có đường break-glass có kiểm soát để khôi phục khả năng deploy khi incident.

### 13.11. Giai đoạn 10 — hậu kiểm

Sau mỗi đợt rollout:

- So sánh intended vs observed scope: những namespaces/resources nào đã bị evaluate?
- Có false positives/false negatives hoặc bypass qua subresource không?
- Warning volume, denial rate và timeouts như thế nào?
- Controller/GitOps/HPA có retry/failure do admission không?
- Audit logs có chứa dữ liệu nhạy cảm ngoài ý muốn không?
- Có cần tối ưu CEL complexity và giới hạn scope không?
- Chứng minh policy version đang lưu trùng với source of truth?

Định kỳ test policy sau nâng cấp Kubernetes/CRI/policy engine, vì **hành vi API và schema của resource được validate có thể thay đổi**, ngay cả khi VAP đã stable.

### 13.12. Bảng Go/No-go

| Hạng mục | Go khi | No-go khi |
|---|---|---|
| API server | VAP v1 supported, plugin active | Chỉ client mới nhưng server cũ |
| Scope | Namespace labels/rules được kiểm soát | Selector user tự bỏ được |
| CEL | Type-check và positive/negative tests đạt | Missing field gây evaluation errors |
| Actions | Warn/Audit trước, Deny theo plan | Deny toàn cluster chưa review |
| Failure policy | Có rationale Fail/Ignore và incident path | Ignore giúp bypass hoặc Fail khóa deploy không rõ |
| Controllers | HPA/GitOps/operator đã test | Scale subresource không được tính |
| Parameters | Có schema/owner/RBAC/restore | ParamRef có thể mất và khóa admission |
| Audit/observability | Có logs/warnings và responsible owner | Không biết request bị policy nào chặn |
| Availability | SLO và rollback có người trực | Policy làm controller retry vô hạn |
| Cleanup | Names/ownership rõ ràng | Định delete all policies để sửa một lỗi |

## 14. Thiết kế policy tránh bypass, lỗi và blast radius

### 14.1. Admission rule chỉ bảo vệ những API requests match

Một vấn đề phổ biến là nghĩ policy trên Deployment template tự bảo vệ mọi Pod. Thực tế Kubernetes có nhiều parent resources và cách tạo Pods khác nhau:

```text
Deployment → ReplicaSet → Pod
StatefulSet → Pod
DaemonSet → Pod
Job/CronJob → Job → Pod
Pod trực tiếp
Custom operator → resources tùy API
```

Nếu muốn bảo vệ **container image runtime**, một policy chỉ match `apps/v1 deployments` không ngăn Job hay Pod trực tiếp sử dụng image khác. Một policy match Pod admission có thể bảo vệ những Pods được tạo từ nhiều controllers, nhưng cần hiểu Pod Security Admission và các đường tạo static/mirror pods, node/runtime exemptions theo nền tảng.

### 14.2. Object labels dễ tạo bypass nếu có quyền sửa

Ví dụ Binding:

```yaml
matchResources:
  objectSelector:
    matchLabels:
      security-approved: "true"
```

Nếu developer có thể bỏ nhãn `security-approved` khỏi Deployment, **request có thể không match Binding**, nghĩa là không bị evaluate. Đây là lỗi thiết kế nếu policy intended “mọi Deployment phải được approved”.

**An toàn hơn:** dùng namespaceSelector trên nhãn namespace do platform quản lý, hoặc policy check presence/value của nhãn trong validations mà rule match mọi object trong scope. Nếu user có quyền sửa namespace labels, vẫn cần bảo vệ riêng.

### 14.3. Cần phân biệt scope policy với điều kiện compliance

Hai ý định khác nhau:

- “Chỉ kiểm tra những Deployment thuộc nhóm A” → Binding scope theo namespace đáng tin.
- “Mọi Deployment của nhóm A phải có nhãn owner” → Validation expression kiểm tra nhãn owner.

Không thay câu thứ hai bằng `objectSelector owner=team-a`: Deployment không có nhãn owner có thể **không match** và thoát điều kiện kiểm tra chính.

### 14.4. oldObject và bypass khi CREATE

CEL:

```cel
object.metadata.labels['owner'] == oldObject.metadata.labels['owner']
```

không phù hợp với CREATE vì `oldObject` có thể null. Một policy nhằm “không cho thay owner” cần:

```cel
oldObject == null ||
  (
    has(object.metadata.labels) &&
    has(oldObject.metadata.labels) &&
    'owner' in object.metadata.labels &&
    'owner' in oldObject.metadata.labels &&
    object.metadata.labels['owner'] == oldObject.metadata.labels['owner']
  )
```

Nhưng kiểm tra invariant kiểu này cần quyết định **CREATE có bắt buộc owner hay không**, và khi nhãn cũ thiếu thì nên sửa hay từ chối. Có thể cần tách hai validations: một cho presence mọi lúc, một cho immutability trên UPDATE.

**Đừng chỉ thêm `oldObject == null ||` rồi tin chính sách owner đã hoàn chỉnh**.

### 14.5. failurePolicy không phải admission “bật/tắt”

Một expression có thể **trả false đúng** hoặc **throw evaluation error**. Đặt Ignore chỉ xử lý lớp error tương ứng, không làm false thành true. Nếu policy bị lỗi evaluator thường xuyên, sửa expression và test cases; không đổi Ignore rồi để một lỗ hổng tiềm tàng.

### 14.6. API server là thành phần shared critical

Không đặt logic CEL chi phí cao ở phạm vi cluster-wide khi có hàng chục nghìn requests/giây; API server cần giữ latency admission cho mọi workloads. Chọn resource rules chính xác, expression đơn giản và quan sát metrics theo version/controller.

Một VAP quá phức tạp gây performance regression có thể ảnh hưởng **toàn bộ pipeline triển khai** dù không chặn request một cách rõ ràng. Chi phí của rule phải được tính vào capacity planning.

### 14.7. Không dùng CEL như một external policy database

CEL trong VAP có quyền truy cập object và context **được cung cấp**; không dùng nó để:

- Gọi API server tùy ý tìm tất cả Deployments hiện có.
- Gọi dịch vụ billing nội bộ/registry để kiểm tra trạng thái.
- Đọc Secret toàn namespace mà không có schema/context.
- Tự gắn label hoặc sửa image.
- Gửi network request hoặc ghi file.

Khi cần dữ liệu ngoài object/context, hãy xem params được API server hỗ trợ hoặc validating webhook/policy engine thích hợp, cùng đánh giá availability/security của dependency đó.

### 14.8. Audit và bảo vệ thông tin

CEL message/audit annotations có thể vô tình lộ:

- Tên nội bộ của cluster/namespace/team.
- Chuỗi image registry riêng.
- Token/Secret data nếu policy log nguyên object fields.
- Danh tính người dùng nếu không cần thiết.

Giới hạn message ở **mô tả vi phạm và hành động sửa**, không dump toàn bộ request. Audit logs phải có quyền xem và retention phù hợp.

### 14.9. “Fail-closed” và “operable” cần thiết kế cùng nhau

Một policy deny mọi Deployment UPDATE khi thiếu nhãn bắt buộc có thể đúng về compliance nhưng gây lock khi:

- Controller cần sửa image lỗi để khôi phục.
- HPA/operator dùng object thay đổi trước khi nhãn được chuẩn hóa.
- Pipeline emergency deploy có trường hợp riêng.
- Parameter CRD vô tình bị xóa.

Thiết kế cần:

1. Quy tắc đơn giản, đúng và đã test.
2. Policy rollout theo phạm vi.
3. Break-glass có audit/approval, không bypass thầm lặng.
4. Backup/source control cho Policy và Binding.
5. Dashboard và người chịu trách nhiệm incident.

**Không giảm an toàn bằng cách tắt mọi admission**, cũng không khóa khả năng khắc phục sự cố vì thiếu kế hoạch vận hành policy.

## 15. Tình huống thực tế khi áp dụng VAP

### 15.1. Tình huống A — kubectl mới nhưng API server quá cũ

Developer cài phiên bản kubectl mới và sử dụng:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
```

API server báo `no matches for kind`.

**Kết luận:** Khả năng VAP v1 phụ thuộc server, không phụ thuộc chỉ client. Xem `kubectl version` của đúng context và `api-resources`. Nếu server cũ, dùng cluster lab mới phù hợp hoặc upgrade theo kế hoạch; không chép schema beta/alpha ngẫu nhiên.

### 15.2. Tình huống B — Policy được tạo nhưng không có Binding

Team apply VAP, sau đó test Deployment 10 replicas được chấp nhận. Họ kết luận CEL expression sai.

**Chưa đủ bằng chứng.** VAP cần Binding phù hợp để policy được áp. Kiểm tra `get validatingadmissionpolicybindings`, `policyName`, validationActions và namespace selectors trước khi sửa expression.

### 15.3. Tình huống C — Binding có namespaceSelector nhầm label

Namespace có:

```text
environment=production
```

Binding match:

```yaml
matchLabels:
  environment: prod
```

Request ở namespace production không match. **Không phải CEL trả true**; rule chưa được evaluate. Cần sửa scope theo metadata do platform sở hữu, không mở selector ra toàn cluster chỉ để “đỡ nhầm”.

### 15.4. Tình huống D — objectSelector cho phép user né policy

Binding chỉ match Deployments `metadata.labels.policy=enabled`. Developer tạo Deployment không có nhãn đó. Policy không chạy.

**Nguyên nhân:** Object selector đang được dùng như một điều kiện opt-in, trong khi yêu cầu lại là bắt buộc. Hãy match phạm vi Namespace đáng tin, rồi **validate nhãn bắt buộc** trong CEL. RBAC/admission phải hạn chế sửa nhãn scope khi có yêu cầu compliance.

### 15.5. Tình huống E — CEL lỗi khi thiếu labels

Expression:

```cel
object.metadata.labels['owner'] == 'platform'
```

Request không có labels khiến CEL evaluation fail. Với Fail/Deny, request có thể bị chặn do expression error thay vì thông báo vi phạm mong muốn.

**Sửa:** dùng `has(object.metadata.labels)`, kiểm tra `'owner' in ...` rồi mới so giá trị. Test labels absent/rỗng/đúng/sai bằng server dry-run.

### 15.6. Tình huống F — failurePolicy Ignore vẫn Deny

Policy có:

```yaml
failurePolicy: Ignore
validations:
  - expression: "object.spec.replicas <= 3"
```

Request Deployment 6 replicas bị Deny. Người vận hành nghĩ Ignore sẽ vô hiệu policy.

**Giải thích:** CEL trả false hợp lệ, nên validation fail và Binding Deny vẫn có thể chặn. `failurePolicy` chủ yếu nói về **evaluation failure**, không làm mọi violation được allow.

### 15.7. Tình huống G — Deny và Warn cùng một Binding

Team đặt:

```yaml
validationActions:
  - Deny
  - Warn
```

Trong API version có quy tắc cấm kết hợp này, Binding không hợp lệ. **Không cần vừa Deny vừa Warn cho cùng violation** vì Deny đã trả lỗi; có thể kết hợp Deny và Audit khi schema cho phép. Chọn rollout Warn/Audit ở phase đầu, rồi Deny/Audit khi enforce.

### 15.8. Tình huống H — VAP chặn Deployment nhưng HPA vẫn scale

Policy rules:

```yaml
resources: ["deployments"]
operations: ["CREATE", "UPDATE"]
```

Developer bị Deny khi apply Deployment replicas=6. Nhưng HPA update `deployments/scale` lên 6 thành công.

**Đây là scope mismatch**: policy không match subresource. Nếu policy cần giới hạn scale path, thiết kế thêm rule/validation cho Scale object và test tác động tới HPA, không chỉ sửa expression Deployment.

### 15.9. Tình huống I — Cố chặn HPA khiến service thiếu capacity

Team mở rộng Deny tới `deployments/scale` và hạn mức cứng 3 replicas. Traffic tăng, HPA muốn scale lên 10 nhưng bị từ chối; CPU quá tải và lỗi 5xx.

**Policy có thể hoạt động đúng kỹ thuật nhưng sai yêu cầu vận hành**. Review SLO, resource budget và cơ chế quota; nếu giới hạn scale là bắt buộc, cần cảnh báo/plan capacity thay vì đột ngột chặn autoscaler trong incident.

### 15.10. Tình huống J — GitOps liên tục retry

Một GitOps controller áp manifest có nhãn chưa được cập nhật theo VAP. Binding Deny active, mỗi reconcile request đều bị chặn. Dashboard GitOps báo OutOfSync và retries.

**Điều tra:** xem exact VAP message, source manifest, namespace scope và resource version. Sửa source of truth rồi rollout; không sửa tay live object khi GitOps sẽ ghi đè trở lại.

### 15.11. Tình huống K — Policy mới khiến recovery update bị chặn

Một Deployment đang lỗi image. Team cần đổi image để khôi phục nhưng VAP mới bắt buộc nhãn chưa có ở Deployment cũ, và expression làm mọi UPDATE bị Deny.

**Bài học:** Policy mới có thể chặn khả năng **sửa object đã tồn tại** nếu không có migration plan. Cần canary, warn/audit inventory và quy trình backfill labels trước khi enforce; có break-glass được audit nếu cần.

### 15.12. Tình huống L — Expression trên oldObject không guard CREATE

Policy muốn cấm thay đổi nhãn team:

```cel
object.metadata.labels['team'] == oldObject.metadata.labels['team']
```

Trên CREATE, `oldObject` có thể null và CEL error.

**Sửa:** guard CREATE, kiểm tra field existence và tách presence requirement với immutability rule. Đừng chuyển sang `failurePolicy: Ignore` để ẩn lỗi.

### 15.13. Tình huống M — JSON object type khác sau API version conversion

Policy khai `apiVersions: ["v1"]` và `matchPolicy: Equivalent`. Một client gửi request bằng API version khác tương đương, có conversion hoặc CRD schema changes.

**Rủi ro:** Expression phải phù hợp object sau conversion và supported versions. Test cùng resource qua các phiên bản client dùng thật; Equivalent không tự bảo đảm field presence hoặc semantics giống nhau tuyệt đối với mọi custom API.

### 15.14. Tình huống N — VAP chỉ kiểm tra Deployment, Pod trực tiếp vẫn chạy

Team viết policy cấm image `:latest` trong Deployment template, nhưng developer tạo Pod trực tiếp với image đó.

**Giải thích:** Pod CREATE là API resource khác. Muốn bảo vệ Pod runtime, cân nhắc PSA/image policy admission và rule cho Pod; nếu chỉ muốn parent templates, phải xem mọi workload controllers (Job, CronJob, StatefulSet…). Một VAP Deployment-only không là policy toàn cluster cho images.

### 15.15. Tình huống O — CI báo policy vi phạm nhưng không tạo object

Lệnh:

```bash
kubectl apply --dry-run=server -f deploy-denied.yaml
```

trả Deny từ API, còn `kubectl get deployment replicas-denied` trả NotFound.

**Đây là kết quả mong muốn.** Dry-run không persist; NotFound không tự phân biệt Deny với Allow, vì cả hai đều không tạo object. Cần lưu response/exit code của chính dry-run.

### 15.16. Tình huống P — Binding Warn, request vẫn thành công

Binding:

```yaml
validationActions: ["Warn"]
```

Deployment vi phạm policy vẫn được tạo nếu các admission checks khác cho phép.

**Không phải CEL bị bỏ qua.** Warn là hành động quan sát, không enforce. Nếu muốn chuyển sang Deny, phải có kế hoạch rollout, owner và monitoring.

### 15.17. Tình huống Q — Audit không xuất hiện trong Events

Team bật:

```yaml
validationActions: ["Audit"]
```

rồi chạy `kubectl get events -n team-a`, không thấy gì.

**Giải thích:** Audit ở VAP đi theo Kubernetes **API audit records**, không nhất thiết tạo Kubernetes Event. Cần audit pipeline/sink, không tìm trong Events như dấu hiệu duy nhất.

### 15.18. Tình huống R — Policy có params nhưng parameter bị xóa

Một Binding `paramRef` trỏ tới `ReplicaLimit team-a-limits`. Người quản lý xóa parameter trước khi xóa Binding, khiến requests xử lý khác kỳ vọng.

**Cần:** quản lý dependency giữa CRD/param object/Policy/Binding, explicit `parameterNotFoundAction`, failurePolicy và kịch bản rollback. Không xóa parameters dưới policy live khi không có maintenance plan.

### 15.19. Tình huống S — Developer tự tăng param maxReplicas

VAP dùng `params.spec.maxReplicas`, nhưng role của developer có quyền sửa parameter object. Developer tăng 3 thành 300 rồi apply.

**Lỗ hổng quyền quản trị:** tham số policy là một phần của **trust boundary**. Tách quyền sửa param khỏi quyền deploy app và audit những thay đổi giới hạn. VAP tự nó không ngăn người có quyền sửa policy parameter phá hạn mức.

### 15.20. Tình huống T — Regex phức tạp làm evaluation lỗi

Policy dùng nhiều nested loops/regex để parse image references. Một Deployment rất lớn khiến CEL cost vượt giới hạn hoặc type checking/performance không phù hợp.

**Hướng xử lý:** đơn giản expression, scope nhỏ, test input max size và xem CI/metrics. Không mở rộng API server evaluation budgets tùy tiện; thử các quy tắc khác hoặc webhook khi cần complex external logic.

### 15.21. Tình huống U — Policy lỗi nhưng không thấy type warnings

VAP object tồn tại, `status.typeChecking` không hiện warning, nhưng request vi phạm vẫn được allow.

**Có nhiều khả năng:** Binding không match, chưa có Binding, action Warn/Audit, plugin không active hoặc request thuộc subresource khác. Không lấy “không warning” làm bằng chứng expression đã chạy với request đó.

### 15.22. Tình huống V — Kubernetes upgrade làm thay đổi behavior

Cluster nâng từ beta-era version lên stable, manifest cũ dùng API beta/alpha bị từ chối hoặc fields/semantics không còn phù hợp. Một policy khác dùng `latest` behavior sau upgrade có thể khác.

**Hành động:** inventory Policy/Bindings, API version, release notes và served APIs; test trên pre-production upgrade cluster, chạy positive/negative cases và có migration path. Không giả định beta schema là alias vĩnh viễn của v1.

### 15.23. Tình huống W — Nhiều bindings cùng match

Một Binding Warn và Binding Deny của cùng Policy đều match namespace production. Một request có thể nhận warning/audit và Deny theo nhiều xử lý.

**Thiết kế dễ hiểu hơn:** binding scopes tách biệt, thử staging trước, rồi thay binding/action theo release plan. Khi điều tra phải liệt kê **mọi Bindings tham chiếu Policy**, không chỉ tên đầu tiên bạn nhớ.

### 15.24. Tình huống X — Policy thông báo lộ Secret

Một expression/messageExpression xây message từ raw object payload và trả ra CI logs chứa dữ liệu nội bộ hoặc thông tin Secret.

**Đây là vấn đề bảo mật của chính policy**. Tránh đưa dữ liệu nhạy cảm vào messages/audit annotations; dùng message tĩnh, không chèn raw Secret content và bảo vệ audit logs theo retention/RBAC.

### 15.25. Tình huống Y — Namespace label bị đổi để thoát Deny

Team dùng `namespaceSelector environment=production`. Một user có quyền update Namespace labels đổi thành `environment=dev` rồi tạo Deployment vi phạm.

**Kết luận:** scope selector không tự bảo đảm trust. Hạn chế namespace update permissions, dùng policy bảo vệ labels hoặc cơ chế governance khác. Không khắc phục bằng cách đặt một objectSelector cũng do user có quyền sửa.

### 15.26. Tình huống Z — VAP không tự sửa replicas đang vi phạm

Deployment 10 replicas tồn tại từ trước. Team bật policy max3 và chờ Kubernetes tự scale xuống 3.

**Không xảy ra chỉ nhờ VAP.** Admission không phải reconciliation loop; policy sẽ kiểm requests phù hợp trong tương lai. Nếu muốn thay desired replicas, cần controller/operation được phê duyệt và có thể bị tác động bởi chính policy mới.

### 15.27. Tình huống AA — Policy chính xác nhưng sai đối tượng

Policy dùng:

```cel
object.spec.template.spec.containers.all(c, c.image != '')
```

nhưng resourceRules lại match trực tiếp Pods, nơi containers nằm ở `object.spec.containers`.

**Không phải “Kubernetes bỏ qua CEL”.** Expression đang dùng schema Deployment trên Pod; cần khai báo rule và expression đồng nhất, test type checking và dry-run.

### 15.28. Tình huống AB — Sửa Policy làm tất cả bindings đổi hành vi

Một VAP dùng chung cho team A, B, C. Người quản lý thay limit 3 thành 1 để thử A, khiến B/C cũng bị Deny.

**Bài học:** Policy và Binding tách vòng đời; **sửa Policy có thể thay logic cho mọi Binding tham chiếu**. Dùng Policy phiên bản/canary riêng, kiểm tra reference graph và rollback.

### 15.29. Tình huống AC — API server phục vụ types nhưng plugin chưa áp

Tạo VAP/Binding thành công, nhưng negative dry-run 5 replicas vẫn được allow. API discovery đã pass nhưng admission execution chưa chứng minh.

**Điều tra:** cấu hình plugin/feature trên API server đúng release, status warnings, Binding selector, rules và request path. **Không tự tắt/bật admission plugins trên control plane production**; cần platform xử lý.

### 15.30. Tình huống AD — Cấp cluster-admin để test VAP

Một developer không có quyền tạo VAP cluster-scoped. Team định cấp cluster-admin vĩnh viễn để làm lab.

**Không cần thiết và không phù hợp least privilege.** Thử trên cluster kind riêng hoặc dùng pipeline của platform với role hạn chế; một production VAP/Binding có thể chặn toàn cluster nên cần change review và audit quyền sửa.

## 16. Bài tập và câu hỏi tự kiểm tra

### 16.1. Bài 1 — Xếp đúng lớp API control

Cho bốn yêu cầu:

1. Chỉ ServiceAccount `team-a-deployer` được tạo Deployment ở namespace team-a.
2. Deployment trong namespace team-a phải có không quá 3 replicas trên CREATE/UPDATE.
3. Pod không được chạy privileged hoặc mount hostPath theo baseline bảo mật.
4. Deployment mới phải tự được thêm nhãn `managed-by=platform` nếu user quên.

Bạn chọn **RBAC**, **VAP**, **PSA** hay **mutating admission/defaulting** cho từng yêu cầu? Khi nào cần kết hợp nhiều lớp?

### 16.2. Bài 2 — Hoàn chỉnh VAP tối thiểu

Viết một manifest `admissionregistration.k8s.io/v1`, `kind: ValidatingAdmissionPolicy` có:

- `metadata.name: deployment-limit.example.com`.
- `failurePolicy: Fail`.
- `matchConstraints.resourceRules` match `apps/v1 deployments CREATE/UPDATE`.
- `validations[].expression` giới hạn replicas ≤ 3, guard optional field.
- Thông báo tiếng Anh ngắn và không chứa dữ liệu nhạy cảm.

Vì sao mới tạo Policy mà chưa có Binding thì chưa thể tuyên bố đã enforce?

### 16.3. Bài 3 — Hoàn chỉnh Binding

Viết Binding tham chiếu Policy ở Bài 2, dùng:

```yaml
matchResources:
  namespaceSelector:
    matchLabels:
      workshop.example.com/replica-limit: "enabled"
```

Hãy giải thích các giá trị `Deny`, `Warn`, `Audit` và lý do không nên cấu hình Deny+Warn cùng nhau khi schema cấm.

### 16.4. Bài 4 — Tính kết quả CEL replicas

Với:

```cel
!has(object.spec.replicas) || object.spec.replicas <= 3
```

Hãy điền:

| Đối tượng Deployment | Kết quả mong đợi |
|---|---|
| replicas=1 | ? |
| replicas=3 | ? |
| replicas=4 | ? |
| replicas=0 | ? |
| spec.replicas absent trong payload trước defaulting | ? |

Vì sao Kubernetes defaulting có thể ảnh hưởng quan sát `has(...)` lúc evaluation? Có cần ràng buộc replicas ≥1 cho một dịch vụ cần endpoint hay không?

### 16.5. Bài 5 — Guard nhãn optional

Expression lỗi:

```cel
object.metadata.labels['owner'] == 'platform'
```

Sửa để:

- Labels absent → boolean false hợp lệ.
- owner absent → false.
- owner="platform" → true.
- owner="team-a" → false.

Không dùng `failurePolicy: Ignore` làm cách “giải quyết”.

### 16.6. Bài 6 — Chọn scope theo API

Policy match:

```yaml
resourceRules:
  - apiGroups: ["apps"]
    apiVersions: ["v1"]
    operations: ["CREATE", "UPDATE"]
    resources: ["deployments"]
```

Hãy xác định có match:

1. POST tạo Deployment.
2. PUT update Deployment spec.
3. PATCH update Deployment replicas qua resource chính.
4. PUT vào `deployments/scale`.
5. PUT vào `deployments/status`.
6. POST tạo Pod.
7. POST tạo CronJob.
8. DELETE Deployment.

Giải thích vì sao answer không được dựa vào việc Pod có nằm trong Deployment template hay không.

### 16.7. Bài 7 — object và oldObject

Một rule cho phép tăng tối đa hai replicas mỗi UPDATE:

```cel
object.spec.replicas <= oldObject.spec.replicas + 2
```

Vấn đề gì xảy ra trên CREATE? Viết lại có guard oldObject null và optional replicas. Sau đó giải thích vì sao điều kiện này **vẫn không kiểm soát /scale** nếu resource rules không match Scale subresource.

### 16.8. Bài 8 — request.userInfo và authorization

Giả sử policy dùng:

```cel
request.userInfo.username.startsWith('system:serviceaccount:')
```

Hãy giải thích:

- Giá trị userInfo xuất phát từ đâu?
- Có thể thay vai trò RBAC bằng rule này không?
- Vì sao một exception dựa trên tên account cần review bảo mật?
- Nếu ServiceAccount bị cấp quyền quá rộng, VAP true có làm quyền tăng nữa không?

### 16.9. Bài 9 — namespaceObject có null

Expression:

```cel
namespaceObject.metadata.labels['environment'] == 'production'
```

Hãy sửa để phòng null/missing map/key. Trong trường hợp chỉ cần chọn namespace production, vì sao `Binding.matchResources.namespaceSelector` có thể đơn giản và dễ audit hơn?

### 16.10. Bài 10 — matchConditions và validations

Cho:

```yaml
matchConditions:
  - name: only-create
    expression: "request.operation == 'CREATE'"
validations:
  - expression: "object.metadata.name.startsWith('team-')"
    message: "Name must start with team-"
```

Hãy dự đoán hành vi đối với CREATE và UPDATE (đã được resourceRules match). Vì sao matchCondition false khác validation false?

### 16.11. Bài 11 — failurePolicy matrix

Điền:

| Evaluation outcome | Fail + Deny | Ignore + Deny |
|---|---|---|
| CEL true | ? | ? |
| CEL false | ? | ? |
| CEL evaluation error | ? | ? |
| Request không match | ? | ? |

Vì sao `failurePolicy: Ignore` **không** đồng nghĩa policy không còn tác dụng?

### 16.12. Bài 12 — Deny, Warn, Audit

Một team muốn:

1. Tuần đầu chỉ thu warning và audit thông tin vi phạm.
2. Tuần sau chặn các Deployment vi phạm ở staging.
3. Sau canary, mở Deny trên một namespace production.

Thiết kế Bindings/actions và phạm vi theo từng phase. Giải thích vì sao **Audit không tự tạo Kubernetes Event**, và cần pipeline gì để đo tỉ lệ vi phạm.

### 16.13. Bài 13 — Namespace label bypass

Binding chỉ match:

```text
environment=production
```

Nhưng developer có quyền cập nhật Namespace labels. Đề xuất ít nhất ba guardrails để tránh người dùng tự đổi label và thoát policy. Vai trò của RBAC, admission bảo vệ label và GitOps owner là gì?

### 16.14. Bài 14 — Object selector bypass

Binding dùng:

```yaml
objectSelector:
  matchLabels:
    policy-enabled: "true"
```

Yêu cầu lại là **mọi Deployment phải có owner label**. Vì sao thiết kế này sai? Hãy thiết kế scope đúng và CEL validation tương ứng.

### 16.15. Bài 15 — MatchPolicy Exact và Equivalent

Giải thích Exact và Equivalent. Một CRD có các versions v1alpha1/v1 được convert như thế nào có thể ảnh hưởng policy? Vì sao Equivalent **không** tự match Deployment và Pod như một loại resource?

### 16.16. Bài 16 — Parameterized ReplicaLimit

Giả sử CRD `policy.example.com/v1 ReplicaLimit` có `spec.maxReplicas`.

Viết phác thảo:

- `paramKind` trong VAP.
- `params.spec.maxReplicas` trong CEL.
- `paramRef.name/namespace` trong Binding.
- `parameterNotFoundAction`.

Vì sao **không nên làm lab này nếu CRD chưa tồn tại** và tại sao phải tách quyền sửa parameter khỏi quyền deploy?

### 16.17. Bài 17 — Param mất trong giờ cao điểm

Một policy fail-closed tham chiếu param object bị xóa nhầm, gây Deny tạo Deployment. Hãy lập runbook:

1. Xác định Binding và ParamKind.
2. Khôi phục param object từ GitOps/versioned backup nếu phù hợp.
3. Tránh tắt toàn admission plugin.
4. Kiểm tra lại positive/negative dry-run.
5. Audit ai thay param và bổ sung RBAC/approval.

### 16.18. Bài 18 — CEL list macro

Đánh giá:

```cel
object.spec.containers.all(c, !c.image.endsWith(':latest'))
```

Hãy nêu **bốn** con đường nó chưa bao phủ, chẳng hạn initContainers, implicit tag, digest/reference parsing và parent resources; đề xuất chiến lược policy image an toàn hơn.

### 16.19. Bài 19 — CEL types

Vì sao biểu thức:

```cel
object.spec.replicas <= '3'
```

không phù hợp? Vì sao không thể so sánh CPU quantity `'500m'` với `'1'` như hai chuỗi đơn giản? Nêu cách thử type checking trước rollout Deny.

### 16.20. Bài 20 — Thực hành kind

Theo §11, ghi:

1. Server version/API discovery.
2. Namespace label và tên Policy/Binding.
3. Hai YAML manifests thật của VAP/Binding.
4. Output positive dry-run Deployment replicas=2.
5. Output negative dry-run Deployment replicas=5.
6. Evidence rằng hai Deployments không tồn tại sau dry-run.
7. Cleanup Binding rồi Policy và namespace.

**Không viết “đã chạy thành công” nếu bạn chỉ đọc bài mà chưa có cluster**. Phân biệt NotFound do dry-run với API Deny trong log.

### 16.21. Bài 21 — Lỗi khi Binding không match

Policy đúng, Binding có label:

```text
workshop.example.com/replica-limit=enabled
```

Nhưng namespace lại có:

```text
workshop.example.com/replica-limit=enforced
```

Bạn mong request replicas=5 bị Deny nhưng được allow. Viết thứ tự lệnh **chỉ đọc** kiểm tra YAML, namespace labels, resource rules và policy status.

### 16.22. Bài 22 — HPA bypass

Deployment được tạo với replicas=3; HPA muốn scale lên 12 qua /scale. Policy chỉ match `resources: ["deployments"]`.

- Request HPA có chắc được evaluate không?
- Nếu muốn kiểm soát /scale thì đối tượng schema là gì?
- Nếu Deny HPA scale-up trong peak traffic, rủi ro SLO ra sao?
- Cần test những clients/subresources nào?

### 16.23. Bài 23 — GitOps bị khóa bởi policy

GitOps muốn cập nhật image cho Deployment cũ thiếu nhãn owner; VAP mới bắt buộc nhãn cho **mọi UPDATE** và Deny.

Hãy đề xuất quy trình migration nhãn:

- Warn/Audit inventory.
- Backfill/patch theo change plan trước enforce.
- Test update image trong canary.
- Break-glass có audit nếu rollout khẩn cấp.
- Không tắt toàn bộ admission.

### 16.24. Bài 24 — Chọn webhook hay VAP

Phân loại các use cases:

1. Deployment phải có nhãn owner.
2. Kiểm tra chữ ký image trên registry bên ngoài.
3. Thêm nhãn tự động.
4. Không cho Pod privileged.
5. Kiểm tra tổng replicas của tất cả Deployments cùng namespace.
6. Không cho replicas > 3 trên Deployment CREATE.

Nêu cơ chế phù hợp nhất và **giới hạn dữ liệu/ngữ cảnh của CEL**.

### 16.25. Bài 25 — Chính sách và tài nguyên cũ

Namespace đã có Deployment replicas=9. Team bật VAP chỉ match CREATE/UPDATE, max3.

- Deployment cũ có bị Kubernetes tự scale xuống không?
- Một status update có chắc match không?
- Một update image có thể bị policy chặn không?
- Làm sao migrate workload để tuân chính sách mà không làm gián đoạn?

### 16.26. Bài 26 — Audit data security

Một policy dùng `messageExpression` xuất toàn bộ namespace labels và image references. Error body được lưu trong CI log công khai nội bộ.

Hãy xác định rủi ro lộ dữ liệu, nguyên tắc log tối thiểu, cách redact/giới hạn message và quyền truy cập audit sink.

### 16.27. Bài 27 — Policy overlap

Một Policy có hai Bindings:

```text
Binding A: environment=staging, Warn
Binding B: environment in (staging,production), Deny
```

Đối với namespace staging, những gì có thể xảy ra? Vì sao rollout “chỉ Warn ở staging” đã thất bại về mặt thiết kế phạm vi? Hãy sửa selector/scope để không chồng lấp.

### 16.28. Bài 28 — Multiple CEL validations

Policy yêu cầu:

```text
metadata.name <= 50 ký tự
spec.replicas <= 3
metadata.labels.owner phải tồn tại
```

Hãy viết ba validations riêng với messages rõ ràng. Một validation false có làm các validations khác tự bị bỏ qua theo quy tắc `if/else` không?

### 16.29. Bài 29 — CEL performance

Một expression duyệt list containers lồng nhiều lần, thêm regex phức tạp, và match mọi CREATE/UPDATE ở tất cả namespaces. Đề xuất cách giảm blast radius và evaluation cost, cùng kế hoạch stress test ở staging theo kích thước object lớn.

### 16.30. Bài 30 — Go/No-go trước production

Bạn nhận change:

```text
API server v1.30+
VAP Policy và Binding đã tạo ở staging
Binding production scope: mọi namespaces
Action: Deny
failurePolicy: Fail
Expression: kiểm tra field chưa guard null
HPA /scale path: chưa test
Rollback: chưa có
Audit dashboard: chưa cấu hình
```

Quyết định Go/No-go? Nêu tối thiểu **năm blocker**, owner cần tham gia và cách chuẩn bị để thay đổi có thể chấp nhận.

## 17. Những nhầm lẫn thường gặp

**Sai:** “ValidatingAdmissionPolicy là một webhook server do người dùng phải tự host.”  
**Đúng:** VAP là Kubernetes-native CEL admission mechanism; không cần triển khai validating webhook endpoint riêng để thực thi expressions hỗ trợ.

**Sai:** “Có Policy object là tất cả requests đã bị enforce.”  
**Đúng:** Phải có Binding phù hợp, match resources/conditions, action và plugin đang thực thi.

**Sai:** “Binding là resource trong namespace của workload.”  
**Đúng:** Policy và Binding đều **cluster-scoped**; scope áp dụng có thể hạn chế bằng selectors/rules.

**Sai:** “Policy chỉ match namespace được gắn label thì người dùng không thể bypass.”  
**Đúng:** Nếu họ có quyền sửa Namespace label, scope có thể bị thay đổi; cần bảo vệ quyền quản lý metadata.

**Sai:** “objectSelector bảo đảm mọi Deployment đều phải có nhãn owner.”  
**Đúng:** Nếu objectSelector dùng chính nhãn owner, object không có nhãn sẽ có thể không match; cần phân biệt scope với validation.

**Sai:** “CEL VAP có thể tự bổ sung label hoặc tăng giới hạn replicas.”  
**Đúng:** VAP validate, không mutate; dùng cơ chế mutation/reconciliation khác.

**Sai:** “CEL có thể gọi URL hoặc Kubernetes API để tự tra dữ liệu.”  
**Đúng:** Chỉ có admission context/parameter/authorizer helpers được hỗ trợ; không có arbitrary external I/O trong expression.

**Sai:** “Biểu thức CRD `self.spec.foo` có thể copy thẳng sang VAP.”  
**Đúng:** VAP dùng `object`, `oldObject`, `request`, `params`… theo ngữ cảnh.

**Sai:** “¬has(field) là cú pháp CEL.”  
**Đúng:** CEL thường dùng `!has(field)`; guard field/key trước khi truy cập để tránh evaluation errors.

**Sai:** “Một expression false là lỗi evaluator.”  
**Đúng:** False là validation failure hợp lệ; evaluation error là trường hợp khác.

**Sai:** “failurePolicy Ignore vô hiệu hóa mọi violations.”  
**Đúng:** Nó liên quan lỗi đánh giá; validation false có thể vẫn bị Deny.

**Sai:** “failurePolicy Fail luôn tốt nhất, không cần test.”  
**Đúng:** Fail-closed có thể chặn nhiều API requests nếu expression lỗi; cần test/rollback/observability.

**Sai:** “Warn và Deny phải được bật cùng lúc.”  
**Đúng:** Cần tuân các quy tắc kết hợp của `validationActions`; với API v1, không cấu hình Deny+Warn cùng một Binding.

**Sai:** “Audit tạo Kubernetes Event để xem bằng `kubectl get events`.”  
**Đúng:** Audit hoạt động qua audit record annotations/pipeline của API server khi được cấu hình.

**Sai:** “Một lần `kubectl apply --dry-run=server` thành công chứng minh policy bảo vệ toàn cluster.”  
**Đúng:** Dry-run thành công chỉ chứng minh request đó được chấp nhận; cần negative case match đúng scope và kiểm plugin.

**Sai:** “NotFound sau dry-run chứng minh request vi phạm bị Deny.”  
**Đúng:** Cả allow và deny dry-run đều không persist; phải xem HTTP response/exit code/message.

**Sai:** “kubectl client v1.30 là đủ dùng API VAP stable.”  
**Đúng:** Phải xác minh Kubernetes **server** và các resource APIs/plugins.

**Sai:** “Kubernetes v1.26 alpha YAML sẽ hoạt động trên mọi v1.30+ cluster.”  
**Đúng:** API/gates/semantics đã thay theo giai đoạn; dùng schema v1 và migration rõ ràng.

**Sai:** “matchPolicy Equivalent có nghĩa policy Deployment match Pods/Jobs.”  
**Đúng:** Equivalent liên quan API versions của cùng resource trong điều kiện hỗ trợ, không chuyển loại đối tượng.

**Sai:** “Rule resources deployments cũng match deployments/scale.”  
**Đúng:** Subresource phải được xem xét/khai báo riêng; HPA có thể đi qua scale path.

**Sai:** “Nếu Policy chặn Deployment CREATE, mọi image sau đó đều an toàn.”  
**Đúng:** Pod trực tiếp/Job/StatefulSet và đường admission khác không tự được bao phủ bởi rule Deployment-only.

**Sai:** “VAP mới sẽ sửa/scale xuống các objects cũ vi phạm.”  
**Đúng:** Admission không tự chạy reconciliation trên dữ liệu đã lưu.

**Sai:** “Mọi CEL type errors sẽ hiện rõ ngay khi `kubectl apply` Policy.”  
**Đúng:** Cần xem API response/status warnings và positive/negative requests thật; object tồn tại không chứng minh logic đúng.

**Sai:** “Tham số policy ai cũng có thể sửa mà vẫn là guardrail.”  
**Đúng:** Quyền sửa ParamKind resources là một phần trust boundary; tách khỏi quyền deploy.

**Sai:** “Khi lỗi Deny nên xóa tất cả ValidatingAdmissionPolicies.”  
**Đúng:** Xác định Binding/Policy đang chặn, rollback phạm vi nhỏ nhất theo change plan, không phá admission cho toàn cluster.

**Sai:** “Deny càng nhiều requests càng chứng minh bảo mật tốt.”  
**Đúng:** False positives có thể khóa HPA/rollout/incident recovery; đánh giá **độ chính xác và availability**.

**Sai:** “Policy CEL đơn giản có thể thay PSA, RBAC, NetworkPolicy, ResourceQuota và image signature verification.”  
**Đúng:** Mỗi công cụ có lớp và threat model riêng; VAP chỉ xử lý validation trong ngữ cảnh admission.

## 18. Checklist nghiệm thu policy theo nguyên tắc trạng thái mong muốn

### 18.1. Bảng kiểm quan trọng

| Hạng mục | Câu hỏi phải trả lời | Bằng chứng |
|---|---|---|
| API server version | Có hỗ trợ `admissionregistration.k8s.io/v1` không? | `kubectl version` và discovery |
| Admission plugin | Request thử vi phạm có được VAP evaluate? | Negative server dry-run |
| Ownership | Ai quản lý Policy/Binding và rollback? | Repo/GitOps/change record |
| Resource rules | Đúng group/version/operations/subresources? | Policy spec, request matrix |
| Policy scope | Đúng namespace/resources? | Binding matchResources + labels |
| Selector trust | User có thể sửa label để bypass không? | RBAC/admission review |
| CEL type | Boolean hợp lệ, guard null/missing fields? | Type status, tests |
| CEL cost | Biểu thức đủ đơn giản/được thử với object lớn? | Load/cost review |
| Old object | CREATE/UPDATE có xử lý oldObject đúng? | Dry-run CREATE + staging UPDATE |
| Failure policy | Fail/Ignore có rationale và error test? | Change plan + matrix |
| Actions | Warn/Audit thử trước, Deny theo phase? | Binding spec và audit |
| Parameters | ParamRef và quyền sửa params được quản lý? | CRD/param RBAC/version |
| HPA/Scale | Subresource đã được phân tích? | Controller request path/canary |
| Controllers | GitOps/operator paths không bị chặn ngoài ý định? | Staging reconciliation |
| Message | Không lộ Secret/sensitive data? | Message/log review |
| Audit | Có log sink, retention và dashboard? | Audit pipeline test |
| Rollout | Có canary và rollback? | Approvals, runbook |
| SLO | Admission latency/denial và app availability đạt? | Telemetry |
| Cleanup | Xóa đúng Binding rồi Policy khi rút policy? | Object inventory |

### 18.2. Các câu hỏi Go/No-go

**Go** khi:

1. API v1 và plugin đã được xác minh bằng negative test.
2. Policy expression type-safe và scope đúng requests.
3. Binding không có selector có thể tự bypass.
4. Warn/Audit đã cho thấy false-positive rate chấp nhận được.
5. HPA, GitOps và controllers có liên quan đã được canary.
6. Monitoring và audit đủ phân biệt lỗi RBAC/admission/CEL.
7. Người trực có quyền rollback theo quy trình và không cần tắt toàn admission.
8. Policy/Binding được quản lý bằng source control/IaC.

**No-go** khi:

- Chỉ biết `kubectl` client version, chưa rõ API server.
- VAP object tồn tại nhưng negative test không bị Deny đúng nguyên nhân.
- Binding áp mọi namespace không có kế hoạch giới hạn.
- Expression truy cập field nullable mà chưa guard.
- User có thể tự thay selector/param để thoát security requirement.
- Policy áp /scale mà chưa test ảnh hưởng HPA khi tăng tải.
- Fail/Deny có thể khóa emergency deploy nhưng chưa có rollback.
- Không có logs/audit để biết policy nào chặn request.

### 18.3. Mẫu báo cáo triển khai nội bộ

Một báo cáo có thể dùng:

```text
Policy name:
Policy API version:
Binding names:
Owner / reviewer:
Kubernetes server version:
Admission plugin verification:
Resource rules / operations / subresources:
Scope: namespace selectors / object selectors:
CEL expressions / parameters / failurePolicy:
Validation actions:
Positive dry-run results:
Negative dry-run results:
Controller/HPA/GitOps test matrix:
Observed warnings/denies/audit records:
Impact to SLO / admission latency:
Rollback steps and owner:
Outstanding risks and exemptions:
```

Không chép raw Secret data hoặc private object payload vào báo cáo. Với policies cluster-scoped, luôn ghi rõ **phạm vi thực tế đã được thử**, không suy từ tiêu đề policy.

### 18.4. Bảng nhớ nhanh

| Bạn muốn… | Hãy bắt đầu ở… | Tránh nhầm… |
|---|---|---|
| Chặn Deployment thiếu nhãn | VAP validations CEL | Không dùng objectSelector của chính nhãn bắt buộc |
| Chọn team namespaces | Binding matchResources.namespaceSelector | Bảo vệ quyền sửa namespace labels |
| Chỉ kiểm CREATE | resourceRules và/hoặc matchConditions | False matchCondition là skip |
| So sánh UPDATE | oldObject + null guard | oldObject không có trên CREATE |
| Giới hạn /scale | Rule subresource + Scale object schema | Deployment main resource không bao phủ |
| Chạy warn-only | Binding validationActions Warn | Không được gọi là enforce |
| Ghi audit | Action Audit + audit pipeline | Không phải Kubernetes Event |
| Lỗi CEL khi field thiếu | has/null guard + test | Đừng chọn Ignore để né lỗi |
| Giới hạn thay theo team | paramKind/paramRef khi có schema/owner | Params là tài nguyên được bảo vệ |
| Thử không tạo workload | server-side dry-run positive và negative | NotFound không chứng minh Deny |
| Gỡ policy an toàn | Xác định rồi gỡ Binding trước | Không delete all VAPs |
| Triển khai production | Warn/Audit → canary Deny → gradual | Không enforce toàn cluster ngay |

## 19. Tổng kết

**ValidatingAdmissionPolicy** cung cấp cách khai báo những quy tắc kiểm tra Kubernetes API objects bằng **CEL**, không cần một validating webhook server riêng cho những điều kiện nằm trong ngữ cảnh được hỗ trợ. Policy chứa `matchConstraints`, `validations`, `matchConditions`, `variables` và các lựa chọn tham số; **ValidatingAdmissionPolicyBinding** chọn policy, phạm vi `matchResources` và hành động `Deny`, `Warn` hoặc `Audit`. Cả hai đều là **đối tượng cluster-scoped** và phải được quản lý với RBAC, change review và rollback phù hợp.

**Điều kiện phiên bản là yêu cầu bắt buộc trước khi thực hành:** VAP trải qua **alpha ở Kubernetes v1.26**, **beta ở v1.28** và **stable ở v1.30**. Manifest API `admissionregistration.k8s.io/v1` cần API server có hỗ trợ, plugin thực thi và quyền thích hợp. `kubectl api-resources` chứng minh loại resource tồn tại; cặp **positive/negative server-side dry-run** trên Policy+Binding được tạo trong cluster lab mới chứng minh request cụ thể được evaluate như kỳ vọng.

**CEL trả boolean trong validation**, và phải phân biệt biểu thức trả false với lỗi đánh giá. `failurePolicy: Fail/Ignore` ảnh hưởng lỗi evaluator, còn `validationActions` xác định hành động đối với policy failures. Các biến `object`, `oldObject`, `request`, `namespaceObject` và `params` có phạm vi/kiểu khác nhau; cần guard missing fields, kiểm tra CREATE/UPDATE, cost và type checking. Matching phải tính **giao của Policy rules và Binding selectors**, cùng subresources như `deployments/scale` khi chính sách liên quan HPA. Policy trên Deployment không tự bảo vệ Pod/Job hay toàn bộ các đường scale.

Lab kind minh họa cách tạo một policy **giới hạn Deployment ≤ 3 replicas chỉ trong namespace có nhãn riêng**, rồi thử một Deployment hợp lệ và một Deployment bị Deny **bằng server-side dry-run**, không tạo workload vi phạm. Cleanup đúng là **xác minh owner và xóa Binding trước Policy**, sau đó mới xóa namespace/cluster kind nếu thật sự disposable.

Trong production, hãy **chọn đúng cơ chế cho đúng lớp kiểm soát**, triển khai Warn/Audit ở phạm vi nhỏ trước, test controllers và edge cases, sau đó chuyển Deny có owner, audit và rollback. Admission là một hàng rào cho **những API requests được match**, không thay RBAC, PSA, ResourceQuota, image supply-chain security hoặc reconciliation.

**Kết luận:** VAP hiệu quả khi một chính sách CEL **đúng kiểu dữ liệu, đúng phiên bản API, đúng phạm vi Binding và được kiểm chứng bằng request thật**. Đó là cách thiết lập kiểm soát admission chặt chẽ mà vẫn bảo vệ khả năng triển khai, autoscaling, khắc phục sự cố và vận hành Kubernetes an toàn.
