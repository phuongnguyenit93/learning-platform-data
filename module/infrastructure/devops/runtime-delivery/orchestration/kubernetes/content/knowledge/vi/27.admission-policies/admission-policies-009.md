# Phân biệt kiểm tra admission với đối soát tài nguyên đã tồn tại

## 1. Vì sao bật một chính sách mới không làm mọi tài nguyên cũ lập tức tuân thủ?

Giả sử namespace `orders` đang có ba Pod được tạo từ tuần trước. Các Pod này không khai báo `runAsNonRoot: true` và chưa đáp ứng đầy đủ **Pod Security Standards Restricted**. Hôm nay, nhóm platform đổi nhãn namespace:

```yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
```

Một câu hỏi thường xuất hiện: **Ba Pod đang chạy có tự bị xóa, bị eviction hoặc được sửa securityContext không?**

**Không.** Pod Security Admission (PSA) là cơ chế kiểm soát ở **thời điểm yêu cầu API phù hợp được xử lý**, không phải bộ máy liên tục sửa/xóa mọi Pod đã tồn tại. Những Pod cũ có thể tiếp tục chạy trong khi Pod mới cùng cấu hình bị từ chối ở lần `CREATE` tiếp theo. Khi đổi nhãn `enforce`, PSA có thể **cảnh báo về Pod hiện hữu chưa phù hợp**, nhưng điều đó không đồng nghĩa tự xử lý hoặc tự evict chúng.

Đây là khác biệt quan trọng giữa:

- **Kiểm tra admission (request-time enforcement):** xét một yêu cầu API khi nó đi qua kube-apiserver và chấp thuận, cảnh báo, chỉnh sửa hoặc từ chối theo loại cơ chế được cấu hình.
- **Đối soát tài nguyên đã tồn tại (inventory/compliance assessment):** quét những object hiện có rồi đối chiếu với chính sách, tạo báo cáo/drift findings.
- **Hòa giải trạng thái mong muốn (controller reconciliation):** một controller theo dõi trạng thái thực tế và thực hiện hành động nhằm đạt trạng thái mong muốn do controller quản lý.
- **Khắc phục vi phạm (remediation):** người vận hành hoặc automation được phê duyệt sửa manifest, rollout hoặc thay object; có thể làm Pod được tạo lại và phải đi qua admission.

Bài thuộc chương **Admission và chính sách** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Mô-đun hướng tới việc hiểu Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

### Mục tiêu sau bài học

Bạn sẽ có thể:

1. Phân biệt **admission decision tại API request** với **đối soát/audit những object đã được lưu** và **controller reconciliation**.
2. Giải thích vì sao chính sách mới thường không tự áp dụng ngược lên resource hiện hữu, nhưng các thao tác `CREATE`/`UPDATE` tương lai có thể bị chặn.
3. Phân biệt PSA `enforce`, `warn` và `audit` với **background audit**; biết rằng tên `audit` không mặc nhiên có nghĩa quét toàn cluster.
4. Đánh giá ưu/nhược điểm của ValidatingAdmissionPolicy (CEL), admission webhooks và công cụ policy audit bổ sung.
5. Hiểu `server-side dry-run` kiểm tra được điều gì và không thay thế được inventory/background scan.
6. Xây dựng kế hoạch policy rollout tránh làm gián đoạn Deployment, StatefulSet, DaemonSet, Job và autoscaling.
7. Thực hành lab: một Pod đã tồn tại tiếp tục sống sau khi namespace chuyển từ `baseline` sang `restricted`, trong khi Pod mới không đạt chuẩn bị admission từ chối.
8. Viết checklist/rungbook để kiểm tra compliance, xử lý violations và chứng minh trạng thái thực sự của cluster.

## 2. Ba vòng đời: admission, audit và reconciliation

### 2.1. Sơ đồ luồng xử lý

```mermaid
flowchart TD
    U["kubectl / GitOps / controller"] --> API["kube-apiserver nhận request"]
    API --> ID["Authentication & authorization"]
    ID --> ADM{"Admission/validation áp dụng?"}
    ADM -->|"Bị từ chối"| REJ["API error: object không được lưu theo request này"]
    ADM -->|"Được chấp nhận"| STORE["Object được lưu / phản hồi API"]
    STORE --> ETCD["Tập object đang tồn tại"]
    ETCD --> CTRL["Controller reconciliation: so desired và actual"]
    CTRL -->|"Tạo/sửa Pod mới"| API
    ETCD --> AUD["Audit/compliance scan có cấu hình riêng"]
    AUD --> REPORT["Findings: compliant / violation / unknown"]
    REPORT --> OWNER["Owner review + remediation có kiểm soát"]
    OWNER -->|"Patch/rollout/recreate theo quy trình"| API
```

Điểm đáng chú ý là **những mũi tên khác nhau tạo các hành vi khác nhau**:

- Kube-apiserver xử lý **request** và policy áp dụng cho request đó.
- Scan hiện trạng có thể chỉ **đọc** object; việc quét bằng `GET`/`LIST` không mặc nhiên kích hoạt những admission rules vốn kiểm tra `CREATE`/`UPDATE`.
- Controller như Deployment controller có thể tiếp tục tạo Pod để duy trì replicas. **Pod mới lại phải qua admission của thời điểm mới**, dù Deployment object được tạo từ lâu.
- Để chữa vi phạm, thường cần owner sửa trạng thái mong muốn (manifest/GitOps), rồi thực hiện rollout/replace phù hợp, chứ không chỉ bật một policy.

### 2.2. Bảng so sánh cốt lõi

| Câu hỏi | Admission request-time | Audit/đối soát hiện trạng | Controller reconciliation |
| --- | --- | --- | --- |
| **Khi nào chạy?** | Khi API nhận operation phù hợp | Theo lịch, theo trigger hoặc theo lần scan được cấu hình | Liên tục/theo events, retry/queue của controller |
| **Đầu vào?** | UserInfo, operation, old/new object, namespace, policy | Object đang lưu, inventory, policy và ngữ cảnh scan thu được | Desired state và actual state theo controller |
| **Làm gì?** | Mutate/allow/warn/deny tùy cơ chế | Liệt kê violations, báo cáo, metrics | Tạo/cập nhật/xóa tài nguyên thuộc trách nhiệm controller |
| **Chặn request ngay?** | **Có**, với policy enforcement phù hợp | **Không**, chỉ phát hiện trừ khi có automation riêng | Không hoạt động như authorizer/admission |
| **Tự sửa Pod hiện hữu?** | **Không tự động** | **Không**, nếu chỉ audit | Có thể tạo thay Pod theo desired state, nhưng không tự “vá bảo mật” ngoài ý định |
| **Có thể đụng resource cũ?** | Khi resource cũ có request mới thuộc operation được kiểm tra | **Có**, nếu scanner quan sát loại resource đó | Có, trong scope controller |
| **Cần kiểm tra an toàn gì?** | Failure policy, availability, scope, dry-run | Coverage, staleness, identity/context thiếu | Rollout, availability, PDB/quorum, rollback |

Một chương trình bảo mật Kubernetes đáng tin phải có **ít nhất kiểm tra tại cửa vào và đánh giá kho tài nguyên hiện hữu**. Nếu chỉ có admission, những object cũ không tự được rà soát. Nếu chỉ có scanner, có thể tìm ra lỗi nhưng vẫn cho phép người khác tạo object sai mới cho tới khi enforcement được bật.

## 3. Admission của kube-apiserver thực sự kiểm tra những gì?

### 3.1. Authentication và authorization luôn là lớp khác admission

Trong luồng thường gặp:

```text
HTTPS API request
    ↓
Authentication: ai là chủ thể?
    ↓
Authorization: được phép verb/resource/namespace này không?
    ↓
Admission (nếu operation được plugin/policy xử lý)
    ↓
API object validation + lưu/đọc phản hồi
    ↓
Controllers / scheduler / kubelet (bất đồng bộ)
```

Sơ đồ là một **mô hình khái niệm**. Quá trình parsing, conversion, schema/defaulting, mutating/validating admission và object validation có điểm chạy cụ thể theo API/resource. Không nên dùng sơ đồ đơn giản để khẳng định mọi validation kỹ thuật đều xảy ra sau admission.

Ví dụ user không có `create pods`: authorization có thể trả `403 Forbidden` **trước khi** PodSecurity/validating webhook kiểm tra Pod. Ngược lại, user có `create pods` nhưng gửi Pod privileged vào namespace Restricted: admission có thể trả `Forbidden: violates PodSecurity`.

### 3.2. Không phải mọi API operation đều được admission policy kiểm tra

**Admission controllers/webhooks thường áp cho thao tác làm thay đổi đối tượng**, ví dụ:

- `CREATE`: tạo Pod, ConfigMap, Deployment, custom resource.
- `UPDATE`: cập nhật field của object, kể cả qua request patch được quy về operation UPDATE tương ứng ở admission.
- `DELETE`: một số admission mechanisms/rules có thể xét request xóa.
- `CONNECT`: kết nối tới subresource như một số thao tác exec/attach/port-forward theo cơ chế API/admission.

Những hành động **`GET`, `LIST`, `WATCH` thông thường không đi qua mutating/validating admission webhook để đánh giá lại nội dung object**. Cần bảo vệ read access bằng **authorization (RBAC, authorizer)** và phân quyền dữ liệu; muốn kiểm tra compliance toàn bộ object đã lưu, phải chủ động đọc/quét.

**Quan trọng:** webhooks và policies có `operations`/match rules, selectors và API versions riêng. Không phải cứ có một webhook thì mọi `CREATE/UPDATE/DELETE/CONNECT` trên mọi tài nguyên đều bị kiểm tra. Bằng chứng là configuration *và* một phép thử request đúng scope.

### 3.3. Mutating và validating admission

- **Mutating admission** có thể default hoặc thay object trước khi lưu, trong phạm vi cấu hình và policy. Ví dụ LimitRanger có thể gán resource defaults theo namespace.
- **Validating admission** xác định object/operation có được chấp nhận không, hoặc tạo warning/audit annotations tùy cơ chế; nó **không phải cơ chế tự chỉnh object hiện hữu**.
- Webhook hoặc CEL policy có thể trả về thông báo sai phạm của **request hiện tại**. Không hiểu đó là một hàng đợi “vi phạm lịch sử cần tự sửa”.

Ví dụ nếu một người tạo Deployment hôm trước, hôm nay thêm validating policy yêu cầu label `owner`, policy mới không tự bổ sung label vào Deployment hôm trước. Khi một `UPDATE` phù hợp đi qua API, policy có thể từ chối nếu object sau sửa vẫn thiếu `owner`, **kể cả sửa một trường không liên quan**, trừ khi policy được thiết kế miễn trừ, tính cả `oldObject` hoặc dùng chiến lược chuyển tiếp.

### 3.4. API trả thành công không đồng nghĩa workload đạt trạng thái phục vụ

Admission chấp thuận Deployment nghĩa là request liên quan đã qua các kiểm tra và object có thể được lưu. Các controller còn phải tạo ReplicaSet/Pod, scheduler bố trí node, kubelet kéo image và ứng dụng vượt readiness probes. Pod mới sinh ra từ controller vẫn phải qua admission **như một request riêng**.

Do đó:

```text
Deployment object: tồn tại, accepted
ReplicaSet desired replicas: 3
Pod create: bị admission mới từ chối
Actual Ready Pods: 0
```

Đây là một tình huống có thể xảy ra và không mâu thuẫn. Đừng chỉ kiểm tra kết quả `kubectl apply deployment.yaml` mà bỏ qua Events của ReplicaSet và Pod.

## 4. Chính sách đổi, object cũ còn: những trường hợp cần phân biệt

### 4.1. Chính sách mới không tự áp ngược lên object đã lưu

Một namespace trước đó cho Pod không có `securityContext.runAsNonRoot`. Sau đó nhóm platform đặt PSA Restricted:

```text
T0: CREATE Pod legacy-a → được phép theo policy cũ
T1: Pod legacy-a Running
T2: Namespace enforce=restricted
T3: legacy-a vẫn có thể Running; không có auto-eviction
T4: CREATE Pod legacy-b cùng spec → có thể bị PSA từ chối
```

Tại T2, PSA có thể đưa **warning về những Pod cũ** trong quá trình đổi nhãn namespace; đó là bước hỗ trợ người vận hành nhìn tác động của chính sách, **không phải remediation**.

Đối với PodSecurity, kết quả `CREATE/UPDATE` còn phụ thuộc **phiên bản, operation và những field được thay đổi**. Không khẳng định mọi `UPDATE` với mọi object cũ đều bị từ chối giống hệt tạo Pod mới; hãy kiểm tra cụ thể policy/version và request.

### 4.2. Pod cũ vẫn chạy, nhưng controller có thể tạo Pod mới rồi bị chặn

Ví dụ Deployment cũ có 2 Pod không đạt Restricted. Hôm nay namespace bật Restricted:

- **Không có rollout/scale/restart:** hai Pod cũ có thể vẫn chạy.
- **Một Pod chết hoặc node fail:** ReplicaSet cố tạo Pod thay thế; Pod mới bị admission từ chối nếu template vẫn vi phạm.
- **HPA scale-out:** HPA tăng desired replicas, nhưng những Pod bổ sung có thể bị chặn.
- **Rollout đổi image:** Deployment/ReplicaSet tạo Pod mới; nếu template chưa sửa, rollout có thể bị kẹt.
- **Scale-down:** việc xóa Pod cũ có thể diễn ra, nhưng không bảo đảm scale-up trở lại thành công.

Vì vậy khi chuyển policy từ warn/audit sang enforce, **rủi ro availability có thể chỉ xuất hiện về sau**. Trạng thái “hiện tại có hai Pod Running” chưa chứng minh policy migration an toàn.

### 4.3. Có thể chặn UPDATE trên object cũ?

Có, nếu policy được cấu hình áp `UPDATE` và object mới vi phạm quy tắc. Một validating webhook yêu cầu mọi ConfigMap của namespace phải có label `team` có thể chặn update tới ConfigMap cũ thiếu label, dù người dùng chỉ sửa một key hợp lệ khác.

Một policy chuyển tiếp có thể cân nhắc `oldObject`, phân biệt object mới/cũ, hoặc cho phép những update không làm tăng mức vi phạm trong giai đoạn remediation; chi tiết phụ thuộc cơ chế policy. Không nên mở ngoại lệ “mọi object cũ luôn được bỏ qua” vô thời hạn vì vi phạm sẽ tồn tại mãi.

### 4.4. Đối tượng chủ (Deployment) và Pod con

Policy Pod Security tập trung vào Pod admission. Một controller object như Deployment có thể tồn tại hoặc được cập nhật dù **Pod template sẽ bị chặn khi ReplicaSet thực sự tạo Pod**. Một số luồng tạo/sửa workload có thể nhận **warning** về Pod template, nhưng không nên coi warning đó là bảo đảm Pod con đã được tạo hay sẽ được chấp nhận.

Khi đối soát trạng thái cũ, cần xem **cả Pod hiện hữu và Pod template** trong Deployment/StatefulSet/DaemonSet/Job/CronJob; nếu chỉ quét Pod đang Running, bạn bỏ qua nguy cơ một lần recreate trong tương lai.

### 4.5. Object được lưu và trạng thái thực tế có thể khác nhau

Ngay cả khi stored resource thỏa admission, một runtime hoặc external system có thể trôi khỏi trạng thái mong muốn. Ví dụ một Secret đã rotate trong API nhưng ứng dụng vẫn dùng environment cũ; một NetworkPolicy tồn tại nhưng CNI không enforce; một Deployment spec hợp lệ nhưng Pod Pending vì scheduler. **Admission compliance không đồng nghĩa runtime compliance hoặc data-plane enforcement**.

## 5. PSA: `enforce`, `warn`, `audit` không phải “background audit”

### 5.1. Ba chế độ PSA

Namespace có thể khai báo độc lập:

```yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: latest
```

| Chế độ | Tác dụng ở request phù hợp | Có tự quét và sửa mọi Pod cũ không? |
| --- | --- | --- |
| `enforce` | Có thể **từ chối** Pod không đáp ứng chuẩn | **Không** |
| `warn` | Trả warning đến client khi phát hiện vi phạm | **Không** |
| `audit` | Thêm annotation vào audit event cho request phù hợp, theo audit policy đã cấu hình | **Không** |

**Cảnh báo quan trọng:** chữ **`audit` trong PSA** không đồng nghĩa “có một job định kỳ liệt kê toàn bộ Pod và xuất báo cáo compliance”. Nó là một chế độ liên quan **audit của các API requests được xử lý**, và muốn nhìn thấy event còn phụ thuộc audit logging được bật/định cấu hình phù hợp.

### 5.2. Khi nâng `enforce` có thể có cảnh báo Pod cũ

Khi thay nhãn namespace của PSA theo hướng chặt hơn, Kubernetes có thể **kiểm tra Pod hiện có để phát cảnh báo** về những Pod không đạt mức mới. Đó là tiện ích đánh giá tác động tại thời điểm sửa nhãn, không phải bằng chứng rằng những Pod đó đã bị evict, tự đổi `securityContext`, hay có một scanner nền tiếp tục quét mãi.

Đừng hiểu “lệnh label thành công và có warning” như policy migration đã hoàn tất. Sau đó cần **inventory Pod và workload templates**, ghi backlog remediation, rồi kiểm chứng rollout/recreate.

### 5.3. Phiên bản chuẩn và exemption

`enforce-version: latest` thuận tiện cho lab, nhưng production nên đánh giá kỹ khi **nâng cấp Kubernetes** vì chuẩn Pod Security có thể có thay đổi. Một số cluster có **PSA exemptions** (usernames, namespaces, runtimeClasses) cấu hình bởi quản trị viên; request được miễn trừ có thể khác với kỳ vọng.

Không tự thay control-plane exemption để “làm các Pod cũ tiếp tục chạy”; cách làm đó tác động bảo mật toàn cluster. Cần xác minh version, policy và exempted subjects với platform team.

### 5.4. So sánh ba trường hợp nhìn thấy

| Hiện tượng | Diễn giải |
| --- | --- |
| Lệnh CREATE Pod mới bị `violates PodSecurity "restricted"` | Request-time **enforcement** hoạt động ở scope đó |
| Lệnh CREATE Pod vẫn thành công nhưng có warning `would violate` | `warn` hoặc cơ chế cảnh báo khác; **không đồng nghĩa** enforce |
| Audit event có annotation vi phạm | `audit` ghi lại tại request được log; không chứng minh có scan nền |
| Pod cũ chưa phù hợp vẫn Running | Không bất thường: admission không tự evict resource cũ |
| Pod cũ bị xóa rồi recreate thất bại | Template không đạt policy đang được áp khi controller gửi CREATE mới |

## 6. ValidatingAdmissionPolicy, admission webhooks và công cụ quét riêng

### 6.1. ValidatingAdmissionPolicy (CEL)

**ValidatingAdmissionPolicy** (VAP) dùng **CEL (Common Expression Language)** để viết điều kiện validating ngay trong Kubernetes API khi phiên bản/feature hỗ trợ. Các khái niệm thường liên quan:

- `ValidatingAdmissionPolicy`: chứa `matchConstraints`, `validations` và các điều kiện/param declarations phù hợp.
- `ValidatingAdmissionPolicyBinding`: chọn policy/params và `validationActions` như `Deny`, `Warn` hoặc `Audit` theo cấu hình được phép.
- `resourceRules`, `namespaceSelector`, `objectSelector`, operation matching: quyết định request nào được đánh giá.
- `object` và `oldObject`: cho phép policy biểu diễn logic dựa trên object mới/cũ trong operation phù hợp.

VAP là **cơ chế admission**, **không tự sinh một background compliance scan** chỉ vì đã tạo Policy/Binding. Nếu policy áp cho `CREATE`/`UPDATE`, tài nguyên chưa có request mới vẫn không tự bị đánh giá lại và đưa vào bảng violations.

Không đưa một policy CEL lên cluster production mà chưa xem API version/feature availability, expression semantics, scope binding, failure policy và khả năng chạy lại request an toàn. Khi policy `Deny` dùng điều kiện quá rộng, những update hợp lệ của tài nguyên cũ có thể bị chặn.

### 6.2. Một ví dụ CEL nhỏ để đọc, không phải policy deploy hoàn chỉnh

Ví dụ một điều kiện để yêu cầu ConfigMap có label `team` ở những API requests phù hợp:

```yaml
validations:
  - expression: "has(object.metadata.labels) && 'team' in object.metadata.labels"
    message: "ConfigMap must declare metadata.labels.team"
```

Đây chỉ là **trích đoạn ý tưởng**, **không phải VAP manifest hoàn chỉnh**. Với Kubernetes CEL, việc `metadata.labels` có thể không tồn tại/null và các trường optional phải được xử lý cẩn thận; ví dụ đầy đủ cần kiểm tra sự hiện diện của labels theo API/schema và test trên cluster phù hợp. Ngoài ra phải xác định `matchConstraints`/binding và `validationActions`; không nên diễn giải riêng đoạn expression như một bộ enforcement đang hoạt động.

Một policy thực tế nên định nghĩa rõ câu hỏi:

> “Khi tạo ConfigMap mới, hoặc sửa ConfigMap cũ, object sau thao tác có cần label team? Có cần cho phép update chưa sửa label trong giai đoạn chuyển đổi?”

Nếu không trả lời, cả policy CEL lẫn webhook có thể gây outage do chặn các update không liên quan.

### 6.3. Mutating/ValidatingAdmissionWebhook

Admission webhook là HTTP service được kube-apiserver gọi khi request khớp các rules. Một số trường cần review:

| Trường/cơ chế | Vai trò | Rủi ro |
| --- | --- | --- |
| `rules.operations` | `CREATE`, `UPDATE`, `DELETE`, `CONNECT` phù hợp | Quên operation khiến không chặn đường vào mong đợi |
| `apiGroups`/`resources` | Loại resource/subresource được kiểm tra | Match quá rộng ảnh hưởng nhiều controllers |
| `namespaceSelector`/`objectSelector` | Thu hẹp scope request | Labels có thể bị thay nếu RBAC/admission không quản trị |
| `timeoutSeconds` | Giới hạn thời gian gọi | Webhook chậm có thể làm API request chậm |
| `failurePolicy` | Xử lý khi webhook không gọi được/bị lỗi | `Fail` ảnh hưởng availability, `Ignore` có nguy cơ fail-open |
| `sideEffects` | Khai báo hỗ trợ dry-run an toàn | Webhook không phù hợp có thể làm dry-run lỗi |
| `matchConditions` và `matchPolicy` | Điều chỉnh điều kiện/phiên bản match khi hỗ trợ | Logic sai làm bỏ sót hoặc chặn sai request |

Một webhook được tạo hôm nay **không được kube-apiserver chủ động gọi cho toàn bộ object tồn tại từ hôm qua**. Chỉ khi object có request match mới được kiểm tra như admission. Nếu muốn báo cáo lịch sử, cần scanner/audit process riêng.

### 6.4. Policy engines: audit khác enforce

Một số công cụ bổ sung, ví dụ **OPA Gatekeeper** hoặc **Kyverno**, có thể cung cấp chức năng liên quan **inventory/background audit/reporting** ngoài admission, tùy phiên bản, feature và policy configuration.

| Khả năng | Admission policy thuần túy | Công cụ có background scan, khi đã bật |
| --- | --- | --- |
| Chặn CREATE/UPDATE phù hợp | Có thể | Có thể |
| Quét object đã tồn tại mà không cần API write mới | **Không tự làm** | **Có thể**, theo coverage/config |
| Sinh PolicyReport/violation status | Không mặc định | Tùy engine, phiên bản, CRDs và controller |
| Tự sửa/explode/recreate vi phạm | Không | Chỉ khi có remediation/mutation automation **được cấu hình riêng** |
| Đánh giá request-specific context như userInfo | Có thể dùng trong admission | Background scan có thể **không có cùng ngữ cảnh** |
| Đảm bảo mọi đối tượng và mọi API path đều được scan | Không | **Không được giả định**; phải đo coverage và staleness |

**Không hiểu “Gatekeeper/Kyverno đã cài” là compliance report tự đúng, đủ và real-time.** Một policy có logic phụ thuộc `request.userInfo`, operation, oldObject hoặc identity có thể không áp dụng nguyên xi khi scanner chỉ nhìn object hiện tại. Kết quả audit và kết quả admission phải được đối chiếu theo **ngữ cảnh đánh giá**.

### 6.5. Audit chỉ báo vi phạm, remediation là hành động khác

Một compliance report ghi:

```text
namespace: orders
resource: Pod/legacy-a
rule: require-run-as-non-root
status: violation
observed_at: ...
```

**Không có nghĩa** Pod đã bị restart, evict, cập nhật hoặc controller của ứng dụng được phép tự sửa nó. Để thay Pod có cấu hình an toàn, phải sửa **Pod template/manifest source-of-truth** và thực hiện quá trình rollout phù hợp.

## 7. Server-side dry-run kiểm tra được gì?

### 7.1. `--dry-run=client` khác `--dry-run=server`

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  create --dry-run=client -f candidate-pod.yaml

kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  create --dry-run=server -f candidate-pod.yaml
```

Đây là **các lệnh khuôn mẫu**, không nên chạy khi chưa xem manifest và scope. Khác biệt:

- **Client-side dry-run:** chủ yếu kiểm tra/chuẩn bị dữ liệu tại phía client; **không đại diện đầy đủ** cho admission, authorization, webhook và trạng thái API thực tế.
- **Server-side dry-run:** gửi request tới kube-apiserver, thực hiện các kiểm tra server-side phù hợp (bao gồm admission tương thích dry-run), nhưng **không persist object**.

Kết quả server-side dry-run còn phụ thuộc quyền RBAC của người thử, rules match, webhook `sideEffects`, các default/mutation/validation và loại operation. Nếu một webhook không tương thích dry-run hoặc service không sẵn sàng, kết quả có thể là lỗi webhook thay vì vi phạm chính sách nghiệp vụ.

### 7.2. Dry-run không thay thế quét mọi resource cũ

Một lần:

```bash
kubectl create --dry-run=server -f candidate-pod.yaml
```

chỉ kiểm tra **candidate API request**. Nó không tự đọc hết hàng trăm Pod đang Running, không phát hiện mọi rollout tương lai, không đánh giá mọi Secret/PVC/CRD đã lưu và không biết ứng dụng thực tế còn khả năng phục vụ không.

Nếu dùng `kubectl apply --dry-run=server` với một object đã tồn tại, operation/thông tin đánh giá có thể khác `CREATE` và còn liên quan field ownership/apply conflicts. **Dry-run update không giống kiểm thử “Pod cũ sẽ bị evict khi tăng policy”**; nó chỉ kiểm thử thao tác update cụ thể mà client gửi.

### 7.3. Có thể dùng dry-run để giảm rủi ro rollout

Một quy trình hữu ích:

1. Dùng scanner/inventory để lập danh sách object/template chưa đáp ứng policy.
2. Sửa manifests trong Git/Helm, pin policy version theo quy trình.
3. Thử `--dry-run=server` với resource mẫu và người dùng/ServiceAccount được cấp đúng quyền.
4. Kiểm thử deployment/rollout **trên staging** để biết controller có thể tạo Pod mới.
5. Chỉ sau đó mới nâng enforce trên production, giám sát Events và availability.

**Không tự động patch live object của mọi team** chỉ vì dry-run của một ví dụ đã PASS.

## 8. Đối soát hiện trạng: phải scan cái gì?

### 8.1. Ít nhất ba nhóm đối tượng

Khi áp policy bảo mật hoặc tài nguyên, kiểm tra:

- **Object đang tồn tại:** Pod, Namespace, PVC, Secret, ConfigMap, Role/Binding, NetworkPolicy, CRDs trong scope thích hợp.
- **Template sẽ sinh object tương lai:** Deployment `spec.template`, StatefulSet, DaemonSet, Job, CronJob `jobTemplate`, operator-managed templates.
- **Trạng thái runtime/backend:** Pod securityContext thực tế, node/kubelet, Secret mount, CNI enforcement, storage backend, Service Endpoints, metrics/audit.

Ví dụ Pod đang chạy non-root nhưng Deployment template thiếu `runAsNonRoot: true`: scan Pod hiện tại có thể trông an toàn; **lần rollout tới có thể tạo Pod vi phạm Restricted**.

### 8.2. Đối soát qua Kubernetes API không làm admission tự chạy lại

Ví dụ lệnh **chỉ đọc** cho namespace do bạn sở hữu:

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pods -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pods -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get deployments,statefulsets,daemonsets,jobs,cronjobs
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get networkpolicies,serviceaccounts
kubectl --context LAB_CONTEXT get namespace LAB_NAMESPACE --show-labels
```

Những lệnh `GET`/`LIST` này **không mutate hoặc gọi validating admission như một `CREATE` mới**. Chúng giúp inventory, nhưng người vận hành phải phân tích theo chính sách mong đợi hoặc dùng scanner hỗ trợ.

Không đọc `Secret.data` chỉ để “quét bảo mật”, vì đó có thể là credential thật. Nếu cần kiểm tra Secret metadata/rotation, dùng metadata, audit, kiểm soát nội bộ hoặc công cụ đã được phê duyệt; đừng xuất toàn bộ Secret YAML ra chat/ticket.

### 8.3. Phân biệt desired state và observed state

| Nguồn | Trả lời được | Không tự kết luận được |
| --- | --- | --- |
| GitOps/Helm manifests | Cấu hình được nhóm ứng dụng khai báo | Object runtime không bị mutate/drift |
| Kubernetes `spec`/`status` | Object đang lưu, trạng thái controller/kubelet báo cáo | Security compliance không được scanner đánh giá |
| Admission decisions/Events | Request cụ thể được allow/deny vì sao | Mọi object cũ đều compliant |
| Compliance report | Tập violations đã quan sát tại thời điểm scan | Hoàn toàn realtime, coverage 100%, auto-remediation |
| Controller metrics/Events | Reconcile có thành công/failed không | RBAC, network và data access đều an toàn |
| Runtime/CNI/data logs | Network/volume/credential behavior thực tế | Không tự chứng minh mọi admission rule đúng |

Không đồng nhất “Git có cấu hình Restricted” với “Pod hiện hữu đã đạt Restricted”, cũng không đồng nhất “Pod hiện hữu đạt Restricted” với “sẽ scale-out thành công”.

### 8.4. Cách ghi findings có thể hành động

Một bảng đối soát tối thiểu nên có:

| Trường | Ví dụ |
| --- | --- |
| Cluster/namespace | `lab-cluster/orders` |
| Resource và UID | `Pod/legacy-a`, object UID cụ thể |
| Owner/controller | `Deployment/orders-api` hoặc Pod độc lập |
| Rule/version | `PSS Restricted vX.Y` hoặc policy ID |
| Giá trị hiện tại | `runAsNonRoot: unset` |
| Giá trị mong đợi | `runAsNonRoot: true` |
| Nguồn phát hiện | Scanner/version, admission warning hay thủ công |
| Thời điểm và độ mới | `observedAt`, scan interval |
| Tác động nếu recreate | Pod mới có thể bị deny, nguy cơ availability |
| Kế hoạch khắc phục | Update template, rollout canary, rollback |

Không đăng toàn bộ inventory có Secret volume handles, địa chỉ nội bộ và user identity lên nguồn công khai. Báo cáo compliance cũng là dữ liệu vận hành cần kiểm soát truy cập.

## 9. Lab: chuyển từ Baseline sang Restricted, Pod cũ vẫn tồn tại

### 9.1. Kết quả lab cần chứng minh

Chúng ta cố tình tạo **một Pod thực tế chạy bằng UID 10001**, nhưng manifest **không khai báo `runAsNonRoot: true`**. Đây là ví dụ về **thiếu khai báo theo Pod Security Restricted**, không phải yêu cầu Pod chạy root hoặc privileged. Namespace lab ban đầu dùng PSA `enforce: baseline` và bật `warn/audit: restricted` để quan sát.

Khi Pod `legacy-pod` đã Running, chúng ta đổi Namespace `enforce=restricted` và kiểm tra:

1. Pod `legacy-pod` **không tự bị xóa/evict** và không tự có thêm `runAsNonRoot: true`.
2. Một Pod **mới** có cấu hình giống legacy, thử bằng `--dry-run=server`, **bị admission từ chối** nếu PSA Restricted thực thi và người thử có quyền create Pod.
3. Một Pod **mới có `runAsNonRoot: true`** được chấp nhận và chạy, khi các điều kiện khác của cluster đáp ứng.
4. `kubectl get/list` vẫn đọc Pod cũ; không vì đọc nó mà admission tự kiểm tra lại và xóa.
5. Một inventory thủ công có thể **phát hiện thiếu khai báo** trên object cũ; việc kiểm tra này không tự sửa object.

Đây là một bài tập về **sự khác biệt thời điểm kiểm soát**, không phải hướng dẫn giữ Pod không tuân thủ chính sách trong production.

### 9.2. Giới hạn an toàn

- Chỉ chạy trên **kind/minikube hoặc cluster lab được phê duyệt** với Pod Security Admission thực sự hoạt động.
- Tạo namespace riêng `admission-existing-lab`. Nếu namespace đã có hoặc do người khác sở hữu, **không ghi đè/xóa**; chọn tên khác rồi thay nhất quán trong tất cả manifest và lệnh.
- Không sửa PSA configuration toàn cluster, ClusterRole/ClusterRoleBinding, webhook configuration hoặc `kube-apiserver` để làm lab chạy.
- Không dùng `privileged`, hostPath, Secret thật, service public, PVC hay workload production.
- Kiểm tra quyền tạo Namespace/Pod và thay Namespace label theo RBAC được cấp. Nếu không được phép, dừng và sử dụng cluster thử nghiệm đúng scope.
- Images chỉ dùng cho lab (`busybox:1.36`); production nên dùng image registry đã được phê duyệt, pin digest và vulnerability scanning.
- Pod có `activeDeadlineSeconds: 1200`, requests/limits nhỏ, rootfs chỉ đọc và không mount ServiceAccount token.

Nếu cluster có một validating webhook khác yêu cầu `runAsNonRoot` từ đầu, Pod legacy có thể bị từ chối **ngay cả khi PSA ở Baseline**. Khi đó lab không chứng minh được chuyển trạng thái mong muốn; cần dùng cluster lab phù hợp, **không vô hiệu hóa policy bảo mật đang dùng trên cluster chung**.

### 9.3. Preflight context và quyền

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get namespace admission-existing-lab
kubectl --context LAB_CONTEXT auth can-i create namespaces
```

`LAB_CONTEXT` là placeholder, phải thay bằng context được xác minh. Lệnh `get namespace` nhận `NotFound` là hợp lý trước khi tạo. Nếu tên đã được sử dụng, **đừng apply đè**.

Sau khi tạo Namespace, bạn cần có quyền `create pods`, `get/list pods` và `patch/update namespaces` để thực hiện các bước tương ứng. `kubectl auth can-i` dùng credential hiện tại, không kiểm tra PSA hay thay thế việc xác nhận quyền.

### 9.4. Manifest giai đoạn đầu: Namespace Baseline và Pod legacy

Lưu thành `admission-existing-base.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: admission-existing-lab
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: latest
---
apiVersion: v1
kind: Pod
metadata:
  name: legacy-pod
  namespace: admission-existing-lab
  labels:
    app: admission-legacy-demo
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 1200
  automountServiceAccountToken: false
  securityContext:
    # UID/GID thật đã là non-root, nhưng thiếu runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "id; sleep 7200"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Vì sao Pod này là ví dụ tốt?**

- `runAsUser: 10001` là numeric UID không phải 0, nên container **không cần chạy root**.
- `allowPrivilegeEscalation: false`, `capabilities.drop: ALL`, `seccompProfile: RuntimeDefault`, không hostPath và không API token khiến ví dụ có blast radius nhỏ.
- Chúng ta **cố ý bỏ trống** `runAsNonRoot` ở Pod và container. Restricted PSS yêu cầu cấu hình bắt buộc chạy non-root; đây là điểm vi phạm để quan sát. Vì container chạy thực bằng UID 10001 nên mức rủi ro lab thấp hơn thử bật privileged.
- `enforce: baseline` không bắt buộc cờ `runAsNonRoot: true` theo cùng cách Restricted, vì vậy Pod có thể được nhận nếu cluster không áp thêm policy khác.
- `warn: restricted` có thể tạo warning **ngay lúc CREATE Pod legacy**, nhưng warning không ngăn object được lưu khi `enforce` vẫn là Baseline.
- `audit: restricted` chỉ hỗ trợ audit annotation trên request nếu audit logging được cấu hình, **không phải scanner nền**.

**Chú ý:** Đây là một Pod trần (không do Deployment quản lý) để tránh controller tạo lại trong lúc thử nghiệm. Production thường dùng Deployment/StatefulSet; hệ quả của chúng được phân tích ở mục 4 và 12.

### 9.5. Áp manifest và xác minh trước khi nâng policy

```bash
kubectl --context LAB_CONTEXT apply -f admission-existing-base.yaml
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  wait --for=condition=Ready pod/legacy-pod --timeout=180s
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  get pod legacy-pod -o wide
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  logs pod/legacy-pod -c worker --tail=20
kubectl --context LAB_CONTEXT get namespace admission-existing-lab --show-labels
```

Kỳ vọng Pod Ready/Running và log `id` hiện UID 10001. Có thể nhận warning PodSecurity Restricted khi Pod được tạo: **không coi warning là lỗi apply nếu lệnh tạo thành công**.

Đọc Pod spec:

```bash
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  get pod legacy-pod -o yaml
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  get pod legacy-pod \
  -o jsonpath='{.spec.securityContext.runAsNonRoot}{"\n"}'
```

Lệnh jsonpath có thể in dòng trống vì trường chưa được đặt. Đọc thêm `containers[].securityContext` để chắc chắn không có giá trị `runAsNonRoot: true` tại container-level. **Trường chưa khai báo và UID thực non-zero là hai tính chất khác nhau**.

Nếu Pod bị từ chối ngay ở bước này, xem nguyên văn admission error, RBAC và cluster policy khác; **không tiếp tục bài thử bằng cách xóa/nới chính sách trên cluster không sở hữu**.

### 9.6. Nâng `enforce` của namespace lên Restricted

Sau khi xác nhận Pod legacy tồn tại, đổi **đúng một Namespace label**:

```bash
kubectl --context LAB_CONTEXT label namespace admission-existing-lab \
  pod-security.kubernetes.io/enforce=restricted --overwrite
kubectl --context LAB_CONTEXT get namespace admission-existing-lab --show-labels
kubectl --context LAB_CONTEXT -n admission-existing-lab get pods -o wide
```

Kỳ vọng:

- Namespace báo `pod-security.kubernetes.io/enforce=restricted`.
- Lệnh thay label **có thể trả warning** về Pod hiện hữu chưa tuân thủ Restricted.
- `legacy-pod` **vẫn tồn tại và thường tiếp tục Running** nếu chưa chạm `activeDeadlineSeconds` hoặc lỗi runtime độc lập.
- Pod legacy **không tự có `runAsNonRoot: true`** trong spec.

Kiểm tra lần nữa:

```bash
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  get pod legacy-pod \
  -o jsonpath='{.metadata.name}{"\t"}{.status.phase}{"\t"}{.spec.securityContext.runAsNonRoot}{"\n"}'
```

Việc Pod còn Running là bằng chứng **policy mới không tự evict/mutate object cũ**, không phải bằng chứng Pod cũ đáp ứng Restricted. Nếu Pod đã hết `activeDeadlineSeconds`, đó là một nguyên nhân **độc lập** làm nó kết thúc; hãy phân biệt trước khi kết luận.

### 9.7. Manifest mới không đạt Restricted: thử bằng server-side dry-run

Lưu thành `admission-new-rejected.yaml`. Manifest dùng UID non-root thật, nhưng **cố tình thiếu `runAsNonRoot: true`**, giống Pod legacy:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: new-noncompliant
  namespace: admission-existing-lab
  labels:
    app: admission-legacy-demo
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 1200
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 7200"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Chỉ chạy server-side dry-run, không tạo Pod sai thật:**

```bash
kubectl --context LAB_CONTEXT auth can-i create pods -n admission-existing-lab
kubectl --context LAB_CONTEXT create --dry-run=server \
  -f admission-new-rejected.yaml
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  get pod new-noncompliant
```

Nếu user hiện tại có `create pods`, PSA Restricted được bật và không có exemption, kỳ vọng request bị từ chối:

```text
Error from server (Forbidden): pods "new-noncompliant" is forbidden:
violates PodSecurity "restricted": ... runAsNonRoot ...
```

Nội dung thông báo thực tế phụ thuộc Kubernetes version và policy. Lệnh `get pod new-noncompliant` dự kiến trả `NotFound` vì dry-run **không persist object**.

Nếu `auth can-i create pods` trả `no`, lỗi 403 tại dry-run có thể là **RBAC**, không phải PSA. Nếu dry-run thành công bất ngờ, xem PSA enablement, exemption, Namespace labels, manifest field, admission controller version và policy khác. **Không chuyển sang tạo Pod không compliant thật để thử xem nó chạy hay không**.

### 9.8. Manifest mới đáp ứng Restricted: positive test

Lưu thành `admission-new-compliant.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: new-compliant
  namespace: admission-existing-lab
  labels:
    app: admission-compliant-demo
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 1200
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "id; sleep 7200"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Đối chiếu từ server dry-run rồi mới tạo:

```bash
kubectl --context LAB_CONTEXT create --dry-run=server \
  -f admission-new-compliant.yaml
kubectl --context LAB_CONTEXT create \
  -f admission-new-compliant.yaml
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  wait --for=condition=Ready pod/new-compliant --timeout=180s
kubectl --context LAB_CONTEXT -n admission-existing-lab get pods -o wide
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  logs pod/new-compliant -c worker --tail=20
```

Kỳ vọng `new-compliant` được chấp nhận và Running/Ready, vì đã khai báo `runAsNonRoot: true` và các cài đặt Restricted liên quan. Nếu Pod tạo được nhưng Pending/ImagePullBackOff, đó là **sự cố scheduling/runtime** sau admission; đọc Events thay vì coi PSA thất bại.

### 9.9. Đối soát hiện trạng thủ công: minh họa scan không mutate

Dùng một lệnh **chỉ đọc**:

```bash
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  get pods \
  -o custom-columns='NAME:.metadata.name,PHASE:.status.phase,POD_RUN_AS_NON_ROOT:.spec.securityContext.runAsNonRoot'
```

Kỳ vọng đại ý:

```text
NAME              PHASE     POD_RUN_AS_NON_ROOT
legacy-pod        Running   <none>
new-compliant     Running   true
```

Kết quả chỉ phản ánh **trường Pod-level**. Một scanner PSS đầy đủ còn phải kiểm tra `containers[]`, `initContainers[]`, `ephemeralContainers[]`, Windows-specific conditions, admission exemptions, seccomp/capabilities, volume types và PSS version; vì thế **đừng dùng riêng bảng custom-columns làm chứng nhận compliance Restricted**.

Lệnh list trên chỉ phát hiện khác biệt; **không tự bổ sung field `runAsNonRoot`, không evict legacy Pod và không tạo báo cáo chính sách nền**. Đây là minh họa chính xác cho “đối soát hiện trạng” ở mức thủ công.

### 9.10. Cleanup: không biến lab thành thay đổi production

Trước khi xóa, xác minh namespace và object có đúng do bạn tạo:

```bash
kubectl --context LAB_CONTEXT get namespace admission-existing-lab --show-labels
kubectl --context LAB_CONTEXT -n admission-existing-lab get pods
```

Nếu namespace chỉ thuộc lab:

```bash
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  delete pod legacy-pod new-compliant --wait=true
kubectl --context LAB_CONTEXT delete namespace admission-existing-lab --wait=false
kubectl --context LAB_CONTEXT \
  wait --for=delete namespace/admission-existing-lab --timeout=180s
```

`new-noncompliant` **không nên tồn tại** vì chỉ thử `--dry-run=server`. Nếu lệnh `delete` trả NotFound cho một Pod đã hết hạn, hãy đối chiếu `get pods` và tiếp tục cleanup các resource đúng owner; không force-remove finalizers.

**Nếu namespace đang được chia sẻ, không xóa namespace.** Chỉ xóa các Pod lab do mình sở hữu, sau đó phối hợp owner để trả nhãn `enforce` về trạng thái trước lab nếu bạn đã thay đổi namespace của họ (nhưng theo preflight bạn **không nên dùng namespace chia sẻ từ đầu**).

Không chạy cleanup với context không rõ hoặc tên Namespace production. Lab không tạo PVC, Secret, Service, ClusterRoleBinding hoặc admission webhook toàn cluster.

## 10. Khi admission policy bị siết, workload controllers sẽ phản ứng thế nào?

### 10.1. Deployment

Một Deployment cũ có template không đáp ứng chuẩn mới có thể tiếp tục vận hành với các Pod hiện hữu. Nhưng:

```text
Old Deployment template: runAsNonRoot unset
Old Pods: 3 Running
Namespace: enforce Restricted

User updates image:
  Deployment object updated
  New ReplicaSet tries CREATE Pods
  Pod admission rejects new Pods
  Rollout cannot reach desired Ready replicas
```

Tùy chiến lược RollingUpdate, `maxUnavailable` và `maxSurge`, có thể còn Pod cũ phục vụ hoặc bị giảm capacity. Nếu Recreate strategy xóa Pod cũ trước, rủi ro downtime có thể lớn hơn. **Không áp policy mới khi chưa kiểm tra template và mô phỏng rollout trong staging**.

Đọc:

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get deployment LAB_DEPLOYMENT -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe deployment LAB_DEPLOYMENT
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get replicasets -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
```

Nếu thấy Event `FailedCreate` với message PodSecurity, xử lý **Pod template của controller** trong source-of-truth, không patch thủ công một Pod do ReplicaSet tạo.

### 10.2. StatefulSet

StatefulSet có Pod identity, PVC riêng và thứ tự rollout; khi Pod cũ bị xóa rồi Pod mới bị admission deny, nó có thể kẹt ở một ordinal, ảnh hưởng quorum hoặc availability. Trước khi siết policy cần:

- Kiểm tra từng `volumeClaimTemplate`/PVC và file permissions nếu chuyển non-root.
- Cập nhật `spec.template.spec.securityContext` và container-level options.
- Đánh giá OrderedReady/Parallel, partitioned updates, quorum, backup và yêu cầu remount.
- Không xóa PVC để “restart sạch” khi bị admission từ chối; dữ liệu có thể bị mất theo reclaim policy.

### 10.3. DaemonSet

DaemonSet thường tạo Pod trên nhiều node. Một Pod mới không đạt Restricted có thể bị chặn khi DaemonSet rollout hoặc node mới gia nhập, trong khi Pod cũ trên các node khác còn chạy. Nếu đây là agent hạ tầng thật sự cần hostNetwork/privileged/hostPath, cần thiết kế namespace/policy/exception có kiểm soát theo platform security — **không hạ Restricted ở namespace ứng dụng chỉ vì một agent**.

### 10.4. Job/CronJob

Một CronJob được tạo từ trước có Pod template không hợp policy mới; CronJob object vẫn tồn tại, nhưng mỗi lần chạy Job mới dẫn tới việc tạo Pod có thể thất bại ở admission. Đây là ví dụ **vi phạm tiềm ẩn** mà scan Pod đang Running không thấy. Inventory phải bao gồm `CronJob.spec.jobTemplate.spec.template` và Job templates.

### 10.5. HPA, autoscaling và node recovery

HPA có thể tăng `spec.replicas` của Deployment, nhưng **không thể bypass admission** để tạo Pod thiếu bảo mật. Node autoscaler có thể thêm node, nhưng Pod vẫn không được API chấp thuận nếu admission từ chối. Một sự cố node làm Pod cũ biến mất có thể kích hoạt recreate thất bại đúng lúc traffic cao.

**Availability risk thường xuất hiện tại thời điểm có “request mới”**: rollout, failover, scaling, eviction hoặc node replacement. Đây là lý do đối soát trước enforce có giá trị hơn chỉ kiểm tra “Pod vẫn Running sau khi đổi nhãn”.

## 11. Kế hoạch đưa chính sách mới lên production

### 11.1. Tách pha phát hiện và pha chặn

Một quy trình thay đổi an toàn:

| Pha | Mục tiêu | Bằng chứng cần có |
| --- | --- | --- |
| 1. Inventory | Biết tất cả objects/templates và owner | Danh sách namespace, controllers, workloads, chính sách đang áp |
| 2. Shadow/warn/audit | Nhìn violations của **request mới** mà chưa chặn | Warnings, audit events, error-free deployment |
| 3. Background compliance scan | Tìm **object cũ** và template không compliant | Findings có timestamp, coverage và owner |
| 4. Remediation | Sửa manifests/source-of-truth, canary rollout | Pod/Deployment mới đạt policy và SLO |
| 5. Enforce theo scope | Chặn request không compliant tại API | Positive/negative dry-run, audit, Events |
| 6. Theo dõi sau rollout | Đảm bảo không làm gián đoạn recreation/scaling | FailedCreate, desired/ready replicas, alerts |
| 7. Đối soát lại | Xác nhận backlog cũ được xử lý | Inventory mới, findings giảm, không có drift |

**Đừng đảo thứ tự** bằng cách bật `enforce: restricted` trên tất cả namespace rồi mới điều tra những Deployment đang dùng Pod template cũ. Admission mới có thể chưa ảnh hưởng Pod Running, khiến sự cố chỉ bộc lộ khi Pod bị recreate.

### 11.2. Khai báo policy như code

Quản trị các thành phần trong repo/source-of-truth được review:

- PSA namespace labels và phiên bản chuẩn.
- Admission policies/webhooks/bindings nếu có.
- Security contexts của Pod và controller templates.
- ResourceQuota, LimitRange, RBAC của service/workload.
- Exception policy có owner, phạm vi, lý do, ngày hết hạn.
- Compliance scan config, reporting và alert routing.

Không chỉ patch live cluster và để GitOps controller ghi đè trở lại giá trị cũ. Một chính sách được sửa bằng tay để khắc phục sự cố cần được phản ánh hoặc rollback có chủ đích ở nguồn khai báo.

### 11.3. Thiết kế ngoại lệ có vòng đời

Một số hệ thống như CSI/CNI agent hoặc collector đặc biệt thực sự cần quyền cao. Nếu có exemption:

1. Giới hạn namespace/user/RuntimeClass hay object selector theo cơ chế được hỗ trợ.
2. Ghi rõ lý do nghiệp vụ, owner, thời hạn và phương án thoát khỏi ngoại lệ.
3. Không dùng exemption toàn cluster chỉ để sửa một Pod.
4. Kiểm tra xem exemption có ảnh hưởng cả admission và audit coverage không.
5. Giám sát resource mới sinh ra trong scope exemption.

**Ngoại lệ không phải remediation.** Nó có thể khiến workload tiếp tục chạy nhưng rủi ro gốc vẫn tồn tại.

### 11.4. Định nghĩa exit criteria cụ thể

Một namespace được coi là sẵn sàng cho Restricted khi:

- Pod hiện hữu **và Pod templates** đã được đánh giá theo PSS version tương ứng.
- Các violations cũ có owner và được sửa hoặc có ngoại lệ được duyệt.
- Thử nghiệm server-side dry-run **cả Pod compliant và noncompliant** cho kết quả đúng.
- Canaries/rollouts chạy được, replicas Ready và SLA/SLO không giảm.
- Controller Events không xuất hiện `FailedCreate` do policy.
- Scanner/report có dữ liệu mới và coverage được xác minh, không có nhầm lẫn `audit: restricted` với scan nền.
- Có rollback theo namespace/team và người trực xử lý sự cố.

## 12. Runbook: phân biệt admission denial và compliance finding

### 12.1. Bộ lệnh đọc trạng thái ít tác động

Thay placeholders bằng cluster và namespace bạn có quyền:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT get namespace LAB_NAMESPACE --show-labels
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pods -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get deployments,statefulsets,daemonsets,jobs,cronjobs
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe deployment LAB_DEPLOYMENT
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pod LAB_POD
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  get pods -o custom-columns='NAME:.metadata.name,NON_ROOT:.spec.securityContext.runAsNonRoot'
```

Đối với ValidatingAdmissionPolicy/webhook ở cấp cluster, việc liệt kê policy cần RBAC phù hợp và review của platform team. Không cấp cluster-admin cho người học chỉ để debug một namespace.

### 12.2. Ma trận triệu chứng và nguyên nhân

| Hiện tượng | Lớp/nguồn có khả năng | Bước xử lý |
| --- | --- | --- |
| Pod CREATE trả `violates PodSecurity restricted` | Admission `enforce` | Sửa Pod securityContext/template, xác minh namespace labels |
| Pod CREATE trả `cannot create pods` | RBAC/authorization | Kiểm tra user/SA, verb/resource/namespace, không gán cho PSA |
| Namespace đổi `enforce` có warning về Pod cũ | PSA cảnh báo đối tượng đang tồn tại | Scan/inventory và lên kế hoạch sửa; không mặc định Pod đã bị xóa |
| Pod cũ vẫn Running sau đổi policy | Admission không retroactive | Đây có thể là expected; kiểm tra spec và templates |
| Deployment còn object nhưng rollout kẹt | Controller tạo Pod mới bị admission deny | `describe replicaset`, FailedCreate Events, sửa template |
| CronJob tồn tại, Job mới không có Pod | Admission trên Pod mới | Xem CronJob/Job Pod template và Job Events |
| Audit report báo violation mà API không trả 403 | Background scan hoặc mode warn/audit | Phân biệt chế độ policy và thời điểm scan/enforce |
| API deny request mới nhưng scan không có finding | Scan chưa bật, scope khác, stale hoặc request-only context | Kiểm tra coverage, schedule, selectors và version |
| Scan báo violation nhưng Pod spec đã sửa | Report cũ hoặc scan trễ | Xem observedAt, scan lại và xác minh object UID |
| VAP tồn tại nhưng request không bị deny | Binding/match/validationActions thiếu hoặc request không match | Đọc policy/binding, scope, API version, operations |
| Webhook khiến update timeout | Admission infrastructure | Webhook Service/EndpointSlice/TLS/timeout/failurePolicy |
| Server-side dry-run failed do `Forbidden` | RBAC hoặc admission | Đọc nguyên văn message, kiểm tra `auth can-i` |
| Client-side dry-run OK, server-side deny | Client không chạy đầy đủ admission | Sửa manifest/policy, dùng server-side làm bằng chứng |
| Pod vẫn Pending dù server-side dry-run OK | Scheduling/runtime | Requests, taints, PVC, image pull, kubelet và readiness |
| Scanner chỉ thấy Pod, bỏ sót template | Inventory không đủ | Thêm Deployment/StatefulSet/DaemonSet/Job/CronJob coverage |
| NetworkPolicy object tồn tại nhưng traffic vẫn qua | CNI/data-plane enforcement | Kiểm tra CNI, source/destination test; không nhầm với admission |

### 12.3. Chẩn đoán theo tầng

**Tầng 1 — Request:** loại operation (`CREATE/UPDATE/...`), API group/resource, user/namespace, HTTP status và message là gì?

**Tầng 2 — Policy match:** PSA version/labels, VAP binding/validationActions, webhook rules/selectors, những exemptions nào có hiệu lực?

**Tầng 3 — Object lifecycle:** resource có tồn tại trước policy không? Có request mới không? Controller nào tạo lại object? Object UID có thay đổi không?

**Tầng 4 — Scan:** công cụ scan nào? Có background controller hoạt động không? Policy nào scan được? Last scan, errors, permissions và staleness?

**Tầng 5 — Runtime:** rollout/PVC/scheduler/Service readiness có lỗi khác không? Việc API trả allow/deny không tự trả lời những tầng này.

**Tầng 6 — Remediation:** sửa source-of-truth, đánh giá PDB/quorum/availability, rollback có kiểm soát, scan lại và xác nhận không có violations bị bỏ sót.

### 12.4. Những điều không nên làm

- **Không tạo ClusterRoleBinding `cluster-admin`** để bỏ qua lỗi PodSecurity hoặc policy validation.
- **Không xóa Pod đang Running hàng loạt** ngay sau khi bật policy mới; Pod thay thế có thể bị deny và gây downtime.
- **Không coi warning của PSA là một scan nền đầy đủ** hoặc evidence mọi object cũ compliant.
- **Không dùng `kubectl apply --dry-run=server` một lần để kết luận toàn cluster sạch vi phạm**.
- **Không vô hiệu hóa webhook/đổi `failurePolicy: Ignore`** chỉ vì lệnh apply bị lỗi mà chưa điều tra availability/security trade-off.
- **Không “sửa” Pod do ReplicaSet quản lý bằng patch ad hoc** rồi quên sửa Deployment template/GitOps.
- **Không ép xóa finalizers, PVC hoặc resource cũ** để làm bảng compliance trống; xóa có thể mất dữ liệu.
- **Không dựa vào một report không có timestamp/coverage rõ ràng** để phê duyệt thay đổi production.

## 13. Các tình huống điển hình

### Tình huống A — Một namespace mới bật `enforce: restricted`

**Quan sát:** Pod cũ tiếp tục chạy, Pod mới vi phạm bị deny.

**Diễn giải:** admission kiểm tra **yêu cầu tạo mới**. Chính sách mới không tự sửa/evict resource cũ.

**Hành động:** inventory Pod hiện hữu lẫn templates, đưa warnings/findings vào backlog, sửa source-of-truth, canary rollout. Không xóa các Pod cũ cho đến khi template tạo Pod compliant.

### Tình huống B — ValidatingAdmissionPolicy yêu cầu label `team`

**Quan sát:** ConfigMap tồn tại lâu thiếu label; việc đọc ConfigMap vẫn được, nhưng một UPDATE mới bị deny.

**Diễn giải:** Policy áp request update hiện tại, không chạy nền để bổ sung label cũ.

**Hành động:** thiết kế migration/exemption hợp lý, bổ sung label qua update được policy cho phép, test bằng dry-run. Không tạo rule khiến mọi cập nhật bị khóa mà không còn đường sửa sai.

### Tình huống C — Webhook được cài sau khi 500 Deployment đã tồn tại

**Quan sát:** Không có 500 webhook requests tự động tới các Deployment cũ.

**Diễn giải:** webhook được gọi theo **API operation phù hợp**, không theo thời điểm policy được tạo.

**Hành động:** nếu cần compliance report hiện trạng, sử dụng inventory/scanner riêng; với Pod policy, quét Pod templates và thử rollout trên staging.

### Tình huống D — Compliance report báo 20 violations nhưng `kubectl apply` vẫn được

**Quan sát:** Scanner phát hiện vi phạm; admission hiện đang `warn` hoặc policy enforcement không match operation.

**Diễn giải:** Detection và enforcement **khác nhau**.

**Hành động:** kiểm tra policy mode, binding, audit lag, match selectors và quy trình chuyển sang enforce sau remediation.

### Tình huống E — PSA `audit: restricted` bật nhưng dashboard không có report toàn namespace

**Quan sát:** Không có “danh sách Pod vi phạm đã tồn tại” dù Namespace có label audit.

**Diễn giải:** PSA `audit` cung cấp annotation cho API requests được audit, **không phải công cụ background inventory**.

**Hành động:** xác minh audit policy/collector rồi bổ sung scan hiện trạng riêng nếu mục tiêu là compliance inventory.

### Tình huống F — Deployment đủ 3 replicas trước change; HPA scale lên 5 rồi 2 Pod Pending/FailedCreate

**Quan sát:** HPA tăng desired replicas nhưng số Pod Ready không đạt.

**Diễn giải:** controller yêu cầu Pod mới và admission mới có thể deny, dù Pod cũ vẫn còn.

**Hành động:** đọc `FailedCreate` Events và template; sửa workload, không tăng `maxReplicas` hoặc thêm node nếu nguyên nhân là admission.

### Tình huống G — Scanner báo mọi Pod compliant nhưng rollout sau đó lỗi

**Quan sát:** Pod đang chạy hợp policy, template CronJob/Deployment cũ không hợp.

**Diễn giải:** Audit coverage chưa xét **nguồn sinh Pod tương lai**.

**Hành động:** mở rộng scan để đánh giá templates và thử request tạo Pod, không chỉ list Pods đang Running.

### Tình huống H — Policy vừa tạo nhưng một operator Pod privileged tiếp tục hoạt động

**Quan sát:** Pod hạ tầng có thể đã tồn tại, thuộc namespace được exempt, hoặc Policy không match.

**Diễn giải:** Không thể kết luận admission không hoạt động chỉ từ Pod cũ.

**Hành động:** xác minh namespace, PSA exemptions/versions, controller templates và positive/negative dry-run trong namespace test. Không tạo Pod privileged thật ở production để chứng minh.

## 14. Câu hỏi tự kiểm tra

1. **Admission khác audit hiện trạng ở đâu?** Admission đánh giá request phù hợp ngay khi API xử lý; audit hiện trạng quét object đã được lưu.
2. **Đổi PSA `enforce` từ Baseline sang Restricted có tự xóa mọi Pod cũ không?** Không.
3. **Vì sao Pod cũ vẫn chạy mà Pod mới tương tự bị từ chối?** Chúng trải qua admission ở **những thời điểm/chính sách khác nhau**.
4. **PSA `audit: restricted` có tự scan toàn bộ Pod hiện hữu định kỳ không?** Không, nó liên quan audit annotation của API requests.
5. **PSA `warn` khác `enforce` thế nào?** Warn cảnh báo nhưng không tự chặn chỉ vì warning; enforce có thể deny.
6. **Một Namespace label update có thể cảnh báo Pod cũ không?** Có, tùy PSA/version/config; đó không phải eviction.
7. **GET/LIST/WATCH có thường khiến validating webhook đánh giá lại toàn bộ resource nội dung không?** Không.
8. **Một CREATE Pod mới từ ReplicaSet có đi qua admission không?** Có, khi kube-apiserver xử lý request CREATE Pod.
9. **Deployment cũ có template không hợp Restricted, đổi image có thể gây gì?** Pod mới bị deny và rollout kẹt.
10. **CronJob cũ có thể là “vi phạm tiềm ẩn” không?** Có, vì mỗi lần chạy có thể tạo Pod mới.
11. **Tại sao không chỉ scan các Pod Running?** Bỏ sót Deployment/StatefulSet/Job/CronJob templates.
12. **ValidatingAdmissionPolicy có tự bổ sung label thiếu vào các object cũ không?** Không, nó là validating admission.
13. **Đã có VAP nhưng chưa có binding/match phù hợp, có chắc mọi request bị kiểm tra không?** Không.
14. **Mutating webhook mới có tự gọi với tất cả ConfigMap cũ không?** Không.
15. **Một scanner background có nhất thiết dùng được `request.userInfo` của lần CREATE cũ không?** Không; ngữ cảnh scan khác admission.
16. **Compliance report có tự nghĩa là object bị xóa/sửa không?** Không, trừ khi remediation riêng được bật và hoạt động.
17. **Server-side dry-run làm gì?** Gửi API request để kiểm tra server-side phù hợp nhưng không persist object.
18. **Client-side dry-run có đủ chứng minh PSA/webhook sẽ chấp thuận không?** Không.
19. **Server-side dry-run một Pod có kiểm tra toàn bộ Pod đã tồn tại không?** Không.
20. **Lỗi `403 cannot create pods` ở dry-run có chứng minh PSA chặn không?** Không; có thể do RBAC trước admission.
21. **Trong lab, vì sao Pod legacy dù UID 10001 vẫn bị Restricted từ chối nếu tạo mới?** Vì không khai báo `runAsNonRoot: true` theo quy tắc Restricted.
22. **Lệnh GET Pod sau khi nâng policy có sửa `runAsNonRoot` không?** Không.
23. **Vì sao cần đo SLO sau khi bật enforcement?** Pod recreation/scale có thể bị deny và ảnh hưởng availability sau thời điểm change.
24. **Một webhook timeout gây ảnh hưởng gì?** Tùy failurePolicy, có thể làm API write chậm/bị chặn hoặc fail-open; cần đánh giá security/availability.
25. **Audit report có thể stale không?** Có; cần timestamp, scan errors và coverage.
26. **Cách đúng sửa Pod từ Deployment là gì?** Sửa Pod template/source-of-truth rồi rollout có kiểm soát.
27. **PSA compliant có bảo đảm NetworkPolicy được thực thi không?** Không, đó là lớp data plane/CNI khác.
28. **Policy exception có làm vi phạm biến mất thực sự không?** Không; chỉ thay hiệu lực kiểm soát, cần review.
29. **Khi policy deny Pod mới, thêm node hoặc tăng HPA maxReplicas có chữa được không?** Không nếu nguyên nhân là admission.
30. **Hai kết quả quan trọng nhất để chứng minh khác biệt admission vs hiện trạng là gì?** Pod cũ không bị tự xóa/sửa, còn request CREATE Pod mới không hợp bị từ chối.

## 15. Checklist vận hành và tổng kết

### 15.1. Checklist trước khi siết policy

| Kiểm tra | Tiêu chí PASS |
| --- | --- |
| **Đúng cluster/namespace** | Có owner, context, quyền và phạm vi áp dụng rõ |
| **Mode/version** | `enforce`/`warn`/`audit` và policy version đã được review |
| **API request matching** | Operations/resources/selectors/binding đúng mục tiêu |
| **Authn/Authz** | Tester có quyền operation, phân biệt 403 RBAC với admission |
| **Inventory hiện trạng** | Pod, Namespace, CRDs và resource có liên quan được liệt kê đầy đủ |
| **Controller templates** | Deployment/StatefulSet/DaemonSet/Job/CronJob templates được đánh giá |
| **Background scan** | Engine/feature được bật, coverage và freshness có bằng chứng |
| **Known violations** | Có danh sách, owner, mức ưu tiên và deadline remediation |
| **Dry-run** | Có negative và positive test server-side cho object mẫu |
| **Controller availability** | Rollout, HPA scale, node replacement, CronJob đều được xét |
| **Admission availability** | Webhooks/CEL policies, failurePolicy/timeout và rollback được kiểm tra |
| **Source-of-truth** | GitOps/Helm/manifest phản ánh trạng thái bảo mật mong muốn |
| **Data safety** | Không xóa PVC/Secret hoặc force-remove finalizer để làm report đẹp |
| **Change management** | Canary, approvals, audit, monitoring/SLO, rollback, on-call rõ |

### 15.2. Checklist sau khi bật enforce

| Quan sát | Cách xác nhận |
| --- | --- |
| **Policy có hiệu lực trên request mới** | Pod vi phạm bị deny trong server-side dry-run đúng scope |
| **Pod hợp lệ tạo được** | Positive dry-run và thử Pod/Deployment compliant trên staging |
| **Pod cũ không bị “ngộ nhận compliant”** | Inventory và scan hiện trạng riêng, xem field thực tế |
| **Không còn template vi phạm** | Rà Deployment/StatefulSet/DaemonSet/CronJob/Job templates |
| **Controller hoạt động** | Desired/ready replicas, Events `FailedCreate` và rollout status |
| **Audit có dữ liệu** | Có request annotations/events và scan reports đúng định nghĩa |
| **Không còn các vi phạm quá hạn** | Backlog scan có owner, được xác minh sau remediation |
| **SLO không giảm** | Error rate, latency, readiness, batch success và autoscaling |
| **Không drift** | GitOps/source-of-truth trùng với policy/workload objects dự kiến |

### Ghi nhớ

- **Admission đánh giá request tại thời điểm API được gọi**, không phải bộ máy tự sửa hoặc đuổi mọi object cũ sau khi policy đổi.
- **Đối soát tài nguyên đã tồn tại cần hoạt động đọc/quét riêng**; `GET/LIST` không mặc nhiên kích hoạt lại các admission decisions của `CREATE/UPDATE`.
- **`audit` trong Pod Security Admission không phải background compliance scan**. Nếu cần inventory định kỳ, dùng scanner/process tương ứng.
- **ValidatingAdmissionPolicy và validating webhooks không tự mutate object cũ**; policy engines có background audit chỉ khi feature/config thực sự hoạt động.
- **Controller reconciliation khác policy audit**: controller cố đạt desired state, nhưng Pod mới do nó tạo vẫn phải qua admission tại thời điểm hiện tại.
- **Chính sách mới có thể làm hỏng rollout/scale/recovery về sau** ngay khi Pod cũ vẫn Running. Đánh giá cả objects và templates trước enforce.
- **Server-side dry-run giúp kiểm tra một request**, không phải bằng chứng toàn cluster sạch vi phạm; cần đúng quyền RBAC và webhook tương thích.
- **Remediation phải có owner, nguồn trạng thái mong muốn, backup/availability/rollback**; không xóa Pod/PVC hoặc nới policy để chữa tạm.

Phân biệt đúng **admission, đối soát hiện trạng và reconciliation** giúp bạn trả lời chính xác ba câu hỏi độc lập: **“Yêu cầu mới có được chấp nhận không?”, “Tài nguyên đã tồn tại có đang tuân thủ không?”, và “Controller có thể tiếp tục tạo tài nguyên hợp lệ để giữ ứng dụng vận hành không?”**. Chỉ khi trả lời và kiểm chứng cả ba, một thay đổi policy Kubernetes mới thực sự an toàn và bền vững.
