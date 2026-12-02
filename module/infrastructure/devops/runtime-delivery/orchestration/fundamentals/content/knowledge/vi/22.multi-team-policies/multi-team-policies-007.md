# Quản lý ngoại lệ chính sách có phê duyệt và thời hạn

Trong cluster dùng chung, chính sách bảo vệ giúp các nhóm làm việc theo cùng một mức an toàn: giới hạn quyền container, ngăn truy cập host, kiểm soát image, cô lập mạng, giới hạn tài nguyên và phân quyền theo namespace. Tuy nhiên, một số workload hạ tầng hoặc tình huống chuyển đổi có thể cần ngoại lệ tạm thời. Ví dụ, agent mạng cần `hostNetwork`, công cụ quan sát node cần đọc một phần host filesystem, hoặc một workload cũ cần thêm thời gian để chuyển sang image đã ký.

Ngoại lệ có thể cần thiết, nhưng nếu không có phạm vi, người chịu trách nhiệm, phê duyệt, thời hạn và cách thu hồi, nó dễ trở thành đường vòng vĩnh viễn làm suy yếu baseline của toàn cluster. Quản lý ngoại lệ tốt phải trả lời được: ai yêu cầu, vì sao policy hiện tại không đáp ứng, workload nào bị ảnh hưởng, rủi ro được chấp nhận là gì, ai phê duyệt, biện pháp bù trừ nào được áp dụng và khi nào ngoại lệ tự hết hiệu lực.

## 1. Baseline và ngoại lệ có mục đích khác nhau

Baseline là tập quy tắc mặc định áp dụng cho workload trong cluster hoặc một nhóm namespace. Ví dụ:

- Không cho phép `privileged: true` trong namespace ứng dụng.
- Không cho phép `hostNetwork`, `hostPID`, `hostIPC` hoặc hostPath tùy ý.
- Yêu cầu container chạy non-root, drop Linux capabilities và dùng seccomp profile phù hợp.
- Chỉ cho phép image từ registry đã phê duyệt.
- Yêu cầu CPU/memory requests và giới hạn tài nguyên.
- Áp dụng NetworkPolicy để giới hạn luồng traffic giữa các nhóm.
- Giới hạn ServiceAccount và quyền RBAC theo nguyên tắc least privilege.

Ngoại lệ là một quyết định có phạm vi hẹp cho phép một workload hoặc một nhóm workload không tuân theo một quy tắc cụ thể trong điều kiện đã xác định. Ngoại lệ không nên làm mất hiệu lực toàn bộ baseline của namespace hoặc cluster.

| Baseline | Ngoại lệ có kiểm soát |
| --- | --- |
| Áp dụng mặc định cho nhóm workload xác định | Chỉ áp dụng cho đối tượng và quy tắc được nêu rõ |
| Có hiệu lực liên tục cho tới khi policy thay đổi | Có ngày bắt đầu, ngày hết hạn và điều kiện thu hồi |
| Được quản trị bởi platform/security owners | Cần requester, owner và approver có trách nhiệm rõ ràng |
| Mô tả mức bảo vệ tối thiểu | Ghi lý do, rủi ro và biện pháp bù trừ |
| Thay đổi qua quy trình quản trị policy | Được rà soát lại trước khi gia hạn hoặc thay đổi phạm vi |

Ngoại lệ không phải một cơ chế thay thế policy. Nó là quyết định rủi ro có giới hạn, cần bằng chứng và có thể kiểm toán.

## 2. Khi nào nên xem xét ngoại lệ?

Một yêu cầu chỉ nên được xem xét khi nhóm đã xác định quy tắc cụ thể đang chặn workload và có lý do kỹ thuật hoặc vận hành hợp lệ.

| Tình huống | Ví dụ yêu cầu | Câu hỏi trước khi phê duyệt |
| --- | --- | --- |
| Workload hạ tầng cần truy cập node | CNI hoặc node monitoring cần `hostNetwork` | Có thể dùng giao diện CNI/agent hẹp hơn không? Có thể giới hạn node pool và port không? |
| Cần đọc dữ liệu host | Log collector cần mount một thư mục log cụ thể | Có thể dùng log pipeline hoặc mount read-only đúng đường dẫn không? |
| Ứng dụng cũ chưa đáp ứng chuẩn mới | Image chưa hỗ trợ non-root | Có kế hoạch rebuild, owner và deadline chuyển đổi không? |
| Migration hoặc incident response | Cần quyền bổ sung trong thời gian ngắn | Ai giám sát, thao tác nào được phép và cách thu hồi quyền sau sự kiện? |
| Tích hợp bên thứ ba | Agent vendor cần capability đặc thù | Vendor có tài liệu chứng minh nhu cầu và cách giảm quyền không? |
| Chuyển đổi policy | Một namespace cần thời gian sửa manifest | Có mốc tiến độ, metric theo dõi và ngày chấm dứt không? |

Không nên cấp ngoại lệ chỉ vì manifest hiện tại bị từ chối hoặc nhóm chưa muốn sửa pipeline. Trước khi chấp nhận rủi ro, hãy kiểm tra giải pháp thay thế: sidecar, API hẹp hơn, host agent được quản trị tập trung, runtime sandbox, cấu hình capability tối thiểu hoặc thay đổi ứng dụng.

## 3. Hồ sơ ngoại lệ cần có những thông tin nào?

Một hồ sơ đủ tốt giúp người phê duyệt hiểu chính xác điều gì đang được nới lỏng và giúp hệ thống tự kiểm tra thời hạn.

| Trường | Nội dung cần ghi |
| --- | --- |
| ID / ticket | Mã yêu cầu duy nhất, liên kết tới ticket hoặc hồ sơ thay đổi |
| Requester | Người hoặc nhóm gửi yêu cầu |
| Workload owner | Nhóm chịu trách nhiệm vận hành workload trong suốt thời gian ngoại lệ |
| Approver | Người có thẩm quyền chấp nhận rủi ro; tách khỏi requester |
| Policy reference | Tên policy, rule và phiên bản đang được ngoại lệ |
| Scope | Cluster, namespace, workload kind/name hoặc selector cụ thể |
| Requested permission | Trường/capability/traffic/registry cụ thể được cho phép |
| Business/technical reason | Lý do, tác động nếu không cấp và vì sao giải pháp chuẩn chưa dùng được |
| Risk assessment | Tài sản có thể bị ảnh hưởng, threat scenario và mức độ tác động |
| Compensating controls | Biện pháp bù trừ như node pool riêng, firewall, read-only mount, alert hoặc giám sát tăng cường |
| Valid from / expires at | Thời điểm bắt đầu và hết hạn, có timezone rõ ràng |
| Review date | Mốc rà soát trước ngày hết hạn |
| Exit plan | Việc cần hoàn thành để quay lại baseline |
| Evidence | Kết quả test, tài liệu vendor, log, ticket và người xác nhận |

Hồ sơ không nên chỉ ghi “cần quyền đặc biệt để ứng dụng chạy”. Hãy ghi đúng trường nào cần nới, cho object nào, trong namespace nào, ở node pool nào và lý do kỹ thuật không thể giải quyết bằng cấu hình ít quyền hơn.

### Phạm vi phải hẹp

Thứ tự ưu tiên khi chọn phạm vi:

1. Một workload cụ thể bằng kind/name và namespace.
2. Một nhóm workload có label do platform kiểm soát, selector có giới hạn rõ ràng.
3. Một namespace riêng dành cho thành phần hạ tầng, nếu mọi workload trong namespace đều cần cùng ngoại lệ.
4. Phạm vi cluster chỉ khi chức năng thực sự cần tác động toàn cluster và có phê duyệt cấp tương ứng.

Tránh selector rộng như `matchLabels: {team: platform}` nếu label đó có thể được nhiều nhóm tự gán. Label dùng để xác định ngoại lệ cần được bảo vệ bằng admission policy hoặc quyền cập nhật metadata phù hợp. Nếu người yêu cầu có thể tự thêm label để lọt vào selector, phạm vi ngoại lệ không còn đáng tin cậy.

## 4. Quy trình phê duyệt và phân tách trách nhiệm

Quy trình ngoại lệ nên có các trạng thái rõ ràng:

```mermaid
flowchart TD
    A[Request submitted] --> B[Platform validates scope and policy]
    B --> C[Security / risk review]
    C --> D{Approved?}
    D -->|No| E[Rejected with reason]
    D -->|Yes| F[Record approval and expiry]
    F --> G[Admission enforcement activates exception]
    G --> H[Monitor and review]
    H --> I{Renewal approved before expiry?}
    I -->|Yes| J[New expiry and evidence]
    J --> H
    I -->|No| K[Exception expires and is revoked]
    K --> L[Workload returns to baseline]
```

### Vai trò

- **Requester:** mô tả nhu cầu, workload, thời hạn và bằng chứng.
- **Workload owner:** chịu trách nhiệm kỹ thuật, vận hành, biện pháp bù trừ và kế hoạch loại bỏ ngoại lệ.
- **Platform team:** xác minh scope, policy bị tác động, khả năng thực thi và ảnh hưởng tới cluster.
- **Security/risk approver:** đánh giá rủi ro và quyết định chấp nhận hoặc từ chối theo thẩm quyền.
- **Policy administrator:** triển khai ngoại lệ đã được phê duyệt vào admission/policy engine.
- **Auditor/reviewer:** kiểm tra lịch sử, bằng chứng, việc hết hạn và tuân thủ quy trình.

Trong nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò vận hành, nhưng người yêu cầu không nên tự phê duyệt rủi ro của chính mình. Người triển khai policy cũng không nên tự tạo bằng chứng rằng ngoại lệ đã được phê duyệt.

### Các bước phê duyệt

1. Requester gửi hồ sơ với scope, policy reference, lý do và thời hạn.
2. Platform xác minh policy thực sự chặn workload, selector không quá rộng và giải pháp thay thế đã được xem xét.
3. Security/risk owner đánh giá threat scenario, tài sản bị ảnh hưởng và biện pháp bù trừ.
4. Approver ghi quyết định, điều kiện, ngày hết hạn và bằng chứng vào hệ thống quản lý thay đổi.
5. Policy administrator triển khai đúng exception object hoặc policy rule đã duyệt.
6. Admission test xác nhận workload trong scope được phép và workload ngoài scope vẫn bị chặn.
7. Hệ thống theo dõi thời hạn, cảnh báo trước khi hết hạn và thu hồi khi không có gia hạn hợp lệ.

Không nên triển khai ngoại lệ chỉ dựa trên lời nhắn hoặc một nhãn do requester tự thêm vào namespace. Admission cần dựa trên trạng thái phê duyệt có nguồn tin cậy.

## 5. Thời hạn và trạng thái vòng đời

Ngoại lệ phải có thời điểm hết hạn cụ thể. “Tạm thời”, “đến khi migration xong” hoặc “cho tới khi có thông báo mới” không phải thời hạn có thể tự động kiểm tra.

Một vòng đời tham khảo:

| Trạng thái | Ý nghĩa | Hành động được phép |
| --- | --- | --- |
| Draft | Đang chuẩn bị hồ sơ | Bổ sung scope và bằng chứng |
| Pending approval | Chờ người có thẩm quyền quyết định | Chưa được admission xem là ngoại lệ có hiệu lực |
| Approved | Đã phê duyệt, có hiệu lực trong khoảng thời gian quy định | Admission cho phép đúng scope và policy rule |
| Active | Workload đang sử dụng ngoại lệ | Theo dõi, audit và kiểm tra biện pháp bù trừ |
| Renewal pending | Đang xin gia hạn trước khi hết hạn | Ngoại lệ hiện tại chỉ còn hiệu lực tới `expiresAt` cũ |
| Expired | Đã quá thời điểm hết hạn | Admission từ chối tiếp tục áp dụng ngoại lệ |
| Revoked | Bị thu hồi trước hạn | Admission ngừng cho phép ngay sau khi trạng thái thu hồi có hiệu lực |
| Closed | Workload đã quay lại baseline và bằng chứng được lưu | Chỉ đọc lịch sử và audit |

### Chọn thời hạn

Thời hạn nên ngắn nhất có thể nhưng đủ để hoàn thành mục tiêu. Ví dụ:

- Incident response: vài giờ hoặc hết cửa sổ xử lý sự cố.
- Chuyển đổi cấu hình: vài ngày hoặc một sprint, kèm mốc kiểm tra.
- Workload vendor: thời hạn theo hợp đồng hoặc kế hoạch nâng cấp đã xác nhận.
- Ngoại lệ hạ tầng dài hạn: cần rà soát định kỳ và tái phê duyệt, không để vô thời hạn.

Mọi timestamp cần có timezone hoặc dùng định dạng UTC như `2026-12-15T10:00:00Z`. Không dùng ngày hết hạn chỉ có ngày mà không xác định giờ nếu admission cần so sánh chính xác.

## 6. Kubernetes không tự hết hạn mọi ngoại lệ tùy biến

Kubernetes có TTL cho một số loại tài nguyên cụ thể, ví dụ Job có `ttlSecondsAfterFinished`. Nhưng không có một trường `expiresAt` chung tự động làm mọi policy exception, label, annotation, RBAC binding hoặc admission rule hết hiệu lực.

Ghi `expiresAt` trong annotation hoặc ticket chỉ lưu metadata. Nếu admission policy không kiểm tra thời gian và không có controller thu hồi, ngoại lệ vẫn có thể tiếp tục hoạt động sau ngày ghi trên hồ sơ.

Để thực thi expiry đáng tin cậy, cần kết hợp:

1. **Exception registry:** lưu trạng thái, scope, approver và `expiresAt` trong một nguồn có kiểm soát.
2. **Admission enforcement:** trước khi chấp nhận object, xác minh exception đang Approved/Active, đúng scope và thời gian hiện tại chưa vượt `expiresAt`.
3. **Expiry controller/automation:** phát hiện ngoại lệ hết hạn, chuyển trạng thái Expired và xóa hoặc vô hiệu hóa binding/rule liên quan.
4. **Alerting:** cảnh báo trước hạn, khi controller không chạy hoặc khi exception vẫn được sử dụng sau khi hết hạn.
5. **Audit trail:** giữ lại hồ sơ đã hết hạn/thu hồi để điều tra và chứng minh quyết định.

Admission check là lớp chặn quan trọng: nếu controller cleanup bị trễ, admission vẫn phải từ chối yêu cầu mới dùng ngoại lệ đã hết hạn. Controller cleanup giúp dọn cấu hình và cập nhật trạng thái; không nên chỉ dựa vào việc xóa object sau một khoảng thời gian.

### Hồ sơ YAML minh họa

Ví dụ sau mô tả một custom resource giả định dùng làm exception registry. `governance.example.com/v1` và `PolicyException` không phải API Kubernetes tích hợp sẵn; cần CRD, controller và admission integration do tổ chức triển khai. Các trường trong `spec` là mô hình minh họa, không thể `kubectl apply` vào cluster nếu CRD tương ứng chưa được cài.

```yaml
apiVersion: governance.example.com/v1
kind: PolicyException
metadata:
  name: node-observer-hostpid-2026-12
  namespace: governance
spec:
  policyRef: restricted-host-namespaces
  rule: deny-host-pid
  scope:
    namespaces:
      - observability
    workload:
      kind: DaemonSet
      name: node-observer
  requestedBy: team-observability
  owner: platform-observability
  reason: "Node process metrics require host PID visibility"
  compensatingControls:
    - "Dedicated infrastructure node pool"
    - "Non-root container and drop all capabilities"
    - "Read-only root filesystem and RuntimeDefault seccomp"
  validFrom: "2026-12-02T08:00:00Z"
  expiresAt: "2026-12-16T08:00:00Z"
  reviewAt: "2026-12-12T08:00:00Z"
  exitPlan: "Replace host PID inspection with the approved node telemetry agent"
status:
  phase: Approved
  ticket: SEC-4821
  approvedBy: security-on-call
  approvedAt: "2026-12-02T08:00:00Z"
```

Trong hệ thống thật, `status` nên được quản lý qua status subresource bởi workflow/controller có thẩm quyền; requester chỉ được tạo hoặc cập nhật phần request trong `spec`. Không nên tin trường `approvedBy` nếu requester có thể ghi hoặc sửa nó. Có thể tách quyền tạo request khỏi quyền approve và quyền activate exception; admission chỉ tin trạng thái được ghi bởi controller hoặc service account có thẩm quyền.

## 7. Admission enforcement phải kiểm tra cả scope lẫn thời hạn

Admission policy là nơi phù hợp để ngăn object mới hoặc object được cập nhật sử dụng ngoại lệ không hợp lệ. Một exception chỉ có hiệu lực khi tất cả điều kiện đều đúng:

- Policy reference trùng với rule đang được ngoại lệ.
- Namespace và workload kind/name hoặc selector nằm trong scope.
- Exception đã được phê duyệt bởi danh tính có thẩm quyền.
- Thời điểm hiện tại nằm trong khoảng `validFrom` đến trước `expiresAt`.
- Exception chưa bị thu hồi.
- Biện pháp bù trừ bắt buộc vẫn có trong Pod spec hoặc môi trường triển khai.

Không dùng wildcard rộng nếu không cần. Nếu ngoại lệ cho phép `hostPID`, không nên vô tình cho phép thêm `hostNetwork`, `hostIPC`, `privileged` hoặc hostPath. Mỗi rule cần có phạm vi field riêng.

### Ví dụ logic kiểm tra

Logic admission có thể được diễn đạt như sau:

```text
on Pod CREATE or UPDATE:
  find exception matching policy rule and exact workload scope
  if no exception:
    enforce baseline policy
  else if exception.status is not Approved/Active:
    deny request
  else if now < validFrom or now >= expiresAt:
    deny request
  else if exception is revoked:
    deny request
  else if required compensating controls are missing:
    deny request
  else:
    allow only the explicitly excepted fields
```

Đây là logic minh họa, không phải cú pháp trực tiếp của một admission engine. ValidatingAdmissionPolicy phù hợp với các điều kiện có thể kiểm tra từ object được admission và parameter resource đã cấu hình; nó không tự truy vấn tùy ý một exception registry bên ngoài hoặc cung cấp một đồng hồ thời gian thực cho biểu thức CEL. Nếu cần tra cứu trạng thái phê duyệt, so sánh `expiresAt` với thời gian hiện tại hoặc kiểm tra trạng thái thu hồi, hãy dùng webhook/controller hoặc policy engine có hỗ trợ external data và time evaluation rõ ràng. Với Kyverno, Gatekeeper hay giải pháp khác, phải xác minh cụ thể nguồn dữ liệu, cache, timeout và hành vi khi API phụ thuộc không truy cập được; không mặc định mọi engine hỗ trợ giống nhau.

### Fail closed hay fail open?

Nếu admission không thể xác minh trạng thái exception do registry/API lỗi, quyết định phải theo threat model. Với ngoại lệ có rủi ro cao như privileged, host namespace hoặc hostPath nhạy cảm, thường nên fail closed: từ chối object mới cho tới khi xác minh được. Tuy nhiên, cần vận hành registry có HA, cache có thời hạn ngắn và runbook để tránh một lỗi governance làm ngừng toàn bộ hoạt động triển khai.

Không nên cache trạng thái Approved vô thời hạn. Cache phải có TTL ngắn và cách xử lý khi exception bị thu hồi hoặc hết hạn trong lúc cache còn dữ liệu cũ.

## 8. Biện pháp bù trừ phải giảm đúng rủi ro

Biện pháp bù trừ không phải danh sách chung chung. Nó phải trực tiếp giảm threat scenario do policy được nới lỏng tạo ra.

| Ngoại lệ | Rủi ro chính | Biện pháp bù trừ có thể áp dụng |
| --- | --- | --- |
| `hostNetwork` | Mở rộng khả năng truy cập mạng node và port host | Bind interface/port cụ thể, host firewall, CNI host policy, node pool riêng, xác thực endpoint |
| `hostPID` | Quan sát process và metadata của node | Non-root, drop capabilities, seccomp, hạn chế proc access, node pool chuyên dụng, audit |
| `hostPath` | Đọc/ghi filesystem node | Mount đúng path, read-only, tránh `/`, `/proc`, `/sys`, `/dev` và runtime socket |
| `privileged` | Quyền kernel/device rộng | Thay bằng capability tối thiểu; nếu không thể, cluster/node pool riêng và giám sát tăng cường |
| Egress policy exception | Workload có thể gọi endpoint ngoài phạm vi | FQDN/IP/port cụ thể, egress proxy, DNS logging, TLS và alert |
| Registry exception | Có thể chạy image từ nguồn chưa được phê duyệt | Pin digest, quét image, xác minh chữ ký, giới hạn namespace và thời hạn |
| RBAC exception | Có thêm quyền API | Resource/verb cụ thể, namespace scope, thời hạn binding và audit API calls |

Biện pháp bù trừ cần được kiểm tra bằng test hoặc bằng chứng. Ví dụ, ghi “đặt firewall” không đủ; cần chỉ ra rule nào giới hạn cổng nào, trên node pool nào và ai xác nhận.

## 9. Gia hạn phải là một quyết định mới

Ngoại lệ không nên tự động gia hạn chỉ vì workload vẫn đang sử dụng nó. Trước ngày hết hạn, hệ thống gửi cảnh báo cho owner và approver để đánh giá lại:

- Lý do ban đầu còn tồn tại không?
- Có phiên bản ứng dụng hoặc giải pháp thay thế đã sẵn sàng chưa?
- Ngoại lệ có còn đúng scope và biện pháp bù trừ không?
- Có incident, thay đổi threat model hoặc policy baseline mới không?
- Thời hạn gia hạn có đủ ngắn và có exit plan cụ thể không?

Gia hạn cần ghi approver, thời điểm, lý do cập nhật và thời hạn mới. Không chỉnh lùi `expiresAt` hoặc tái sử dụng approval cũ mà không có audit record.

Nếu không có quyết định gia hạn trước thời điểm hết hạn, ngoại lệ phải hết hiệu lực. Workload mới hoặc cập nhật tiếp theo phải tuân theo baseline. Với workload đang chạy, cần xác định chính sách thực thi: admission có thể ngăn Pod replacement/rollout dùng cấu hình ngoại lệ, trong khi Pod cũ vẫn tồn tại. Vì vậy, controller expiry cần tạo ticket/alert và kích hoạt kế hoạch chuyển đổi hoặc thu hồi workload theo quy trình đã duyệt.

## 10. Thu hồi và xử lý workload đang chạy

Thu hồi ngoại lệ không chỉ là xóa một annotation. Cần biết workload nào đang dùng quyền được miễn và điều gì xảy ra khi quyền đó bị rút.

Quy trình thu hồi:

1. Đánh dấu exception Revoked/Expired trong registry có thẩm quyền.
2. Admission ngừng chấp nhận Pod mới hoặc update cần ngoại lệ đó.
3. Controller gỡ policy binding/exception matcher hoặc cập nhật policy để baseline có hiệu lực.
4. Xác định Pod đang chạy có còn vi phạm baseline không.
5. Thực hiện rollout thay thế, sửa manifest hoặc dừng workload theo kế hoạch.
6. Xác minh Pod mới tuân thủ baseline và các biện pháp bù trừ không còn cần thiết.
7. Lưu bằng chứng thu hồi, người thực hiện và thời điểm hoàn tất.

Không nên giả định admission tự động xóa Pod đang chạy khi exception hết hạn. Admission chủ yếu kiểm tra request API mới. Muốn kiểm tra workload tồn tại sau khi policy đổi, cần controller/audit scan đối chiếu object hiện có với baseline và phát cảnh báo hoặc tạo remediation.

Với ngoại lệ rủi ro cao bị thu hồi khẩn cấp, có thể cần cordon node, isolate network hoặc xóa workload. Đây là thao tác có thể ảnh hưởng availability và dữ liệu; cần incident commander hoặc người có thẩm quyền quyết định theo runbook.

## 11. Break-glass: ngoại lệ khẩn cấp

Break-glass là quy trình cấp quyền hoặc nới policy trong tình huống khẩn cấp để khôi phục dịch vụ hoặc ngăn thiệt hại. Nó không phải tài khoản dùng chung hay cách bỏ qua audit.

Một quy trình break-glass cần:

- Lý do incident và mã sự cố.
- Người kích hoạt có danh tính cá nhân và MFA.
- Phạm vi quyền tối thiểu, namespace/workload/node cụ thể.
- Thời hạn rất ngắn và tự động thu hồi.
- Ghi log đầy đủ mọi API action và thay đổi policy.
- Người giám sát hoặc approver thứ hai nếu tình huống cho phép.
- Rà soát hậu kiểm trong thời hạn đã quy định.
- Kế hoạch đưa workload trở lại baseline và xoay credential nếu cần.

Nếu quy trình cho phép một người kích hoạt khi không thể chờ phê duyệt thứ hai, phải có hậu kiểm bắt buộc, cảnh báo tức thời và bằng chứng bất biến. Không dùng break-glass để hợp thức hóa ngoại lệ tồn tại lâu dài.

## 12. GitOps và tránh policy drift

Trong môi trường GitOps, policy và exception record nên được quản lý như cấu hình có version. Thay đổi cần có pull request, review, approval và lịch sử commit. Controller đồng bộ trạng thái từ repository về cluster.

Một số nguyên tắc:

- Lưu exception manifest trong thư mục/repository được bảo vệ; quyền merge tách khỏi quyền deploy thông thường.
- Không để requester tự sửa trạng thái `Approved` trong Git nếu không có review tương ứng.
- Có policy test trong CI để phát hiện selector rộng, thiếu expiry, thiếu owner hoặc ngoại lệ vượt quyền cho phép.
- Đối chiếu trạng thái cluster với nguồn GitOps; cảnh báo khi có exception thủ công hoặc policy drift.
- Dùng controller để phát hiện exception hết hạn ngay cả khi repository chưa được cập nhật.
- Khi thu hồi, cập nhật nguồn GitOps và trạng thái registry để controller không khôi phục ngoại lệ ở vòng reconcile tiếp theo.

Nếu chỉ xóa exception trực tiếp trong cluster nhưng GitOps repository vẫn chứa manifest Approved, controller có thể tạo lại nó. Ngược lại, nếu chỉ sửa Git mà admission cache hoặc controller chưa đồng bộ, ngoại lệ có thể còn hiệu lực trong một khoảng thời gian. Quy trình cần xác định nguồn có thẩm quyền và độ trễ thu hồi tối đa.

## 13. Quan sát và audit ngoại lệ

Ngoại lệ cần được xem như một đối tượng vận hành có vòng đời, không phải một lần phê duyệt rồi quên đi.

Các metric và báo cáo nên có:

- Tổng số ngoại lệ đang Active theo policy, namespace, team và mức rủi ro.
- Số ngoại lệ hết hạn nhưng chưa được thu hồi hoàn toàn.
- Số ngoại lệ còn dưới 7 ngày tới hạn.
- Số yêu cầu gia hạn bị từ chối hoặc chờ xử lý.
- Thời gian trung bình từ request tới approval và từ expiry tới closure.
- Số lần admission cho phép/từ chối do exception.
- Số lần policy registry hoặc controller lỗi, cache quá hạn hoặc admission fail closed.
- Workload vẫn vi phạm baseline sau khi exception đã hết hạn.

Audit record cần trả lời: ai yêu cầu, ai phê duyệt, ai triển khai, rule nào được miễn, object nào sử dụng ngoại lệ, khi nào ngoại lệ bắt đầu/hết hạn/thu hồi và bằng chứng nào xác nhận workload đã trở về baseline.

### Rà soát định kỳ

- Hằng ngày: kiểm tra ngoại lệ sắp hết hạn, controller lỗi và ngoại lệ đã hết hạn nhưng còn được dùng.
- Hằng tuần: owner xác nhận ngoại lệ Active vẫn cần thiết và biện pháp bù trừ còn hoạt động.
- Hằng tháng hoặc theo chu kỳ governance: security/platform rà soát nhóm ngoại lệ rủi ro cao, selector rộng và ngoại lệ đã gia hạn nhiều lần.
- Sau incident hoặc thay đổi lớn: đánh giá lại threat model và policy baseline.

Chu kỳ thực tế nên dựa trên mức rủi ro. Ngoại lệ host namespace hoặc privileged cần theo dõi chặt hơn một ngoại lệ cho phép một endpoint egress có kiểm soát.

## 14. Ví dụ vận hành ngoại lệ hostPID

Giả sử nhóm observability cần `hostPID` cho DaemonSet thu thập process metrics. Baseline của namespace ứng dụng đang từ chối host namespaces.

**Yêu cầu:** nhóm gửi exception cho đúng DaemonSet `node-observer` trong namespace `observability`, tham chiếu rule `deny-host-pid`, nêu lý do cần quan sát PID node và cung cấp kế hoạch thay thế bằng node telemetry agent được chuẩn hóa.

**Đánh giá:** platform xác nhận `shareProcessNamespace` không đủ vì agent cần quan sát process của node. Security yêu cầu container chạy non-root, drop capabilities, dùng seccomp `RuntimeDefault`, root filesystem read-only và chạy trên node pool hạ tầng.

**Phê duyệt:** approver chấp nhận ngoại lệ trong 14 ngày, ghi ticket, owner, ngày hết hạn và review date. Admission chỉ cho phép `hostPID: true` trên đúng DaemonSet, namespace và rule đã phê duyệt.

**Theo dõi:** hệ thống cảnh báo trước 4 ngày. Owner chứng minh node agent thay thế đã thu thập đủ metric trong staging và production.

**Thu hồi:** exception chuyển Expired/Revoked, admission từ chối Pod template mới có hostPID, GitOps cập nhật DaemonSet bỏ cờ hostPID. Controller xác minh Pod mới đã Ready và không còn hostPID; hồ sơ được đóng nhưng vẫn lưu audit.

Nếu workload vẫn cần hostPID sau 14 ngày, nhóm phải gửi yêu cầu gia hạn với bằng chứng mới. Việc workload vẫn chạy không tự động làm ngoại lệ được gia hạn.

## 15. Chẩn đoán khi ngoại lệ không hoạt động hoặc không hết hạn

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Workload vẫn bị từ chối dù exception Approved | Scope không khớp, policy reference sai, thời gian chưa bắt đầu hoặc cache chưa cập nhật | Xem admission response, registry record, namespace/kind/name và timestamp |
| Workload ngoài scope được phép | Selector quá rộng, label do requester tự gán hoặc admission match sai | Kiểm tra selector, quyền cập nhật label và admission test âm tính |
| Exception đã hết hạn nhưng vẫn cho phép tạo Pod | Admission không kiểm tra expiry hoặc cache Approved quá lâu | Kiểm tra expiry check, cache TTL, clock synchronization và webhook logs |
| Controller xóa exception nhưng GitOps tạo lại | Manifest nguồn vẫn giữ trạng thái Approved | Kiểm tra repository, reconcile events và nguồn có thẩm quyền |
| Pod cũ vẫn chạy sau khi exception hết hạn | Admission chỉ kiểm tra API request mới, chưa có inventory/remediation scan | Quét workload hiện có và thực hiện rollout/containment theo runbook |
| Requester tự đặt `approvedBy` và được chấp nhận | Admission tin field do requester kiểm soát | Tách quyền approve/activate, xác minh identity và chỉ tin registry do controller quản lý |
| Admission từ chối nhiều workload khi registry lỗi | Fail-closed không có HA/cache/runbook phù hợp | Kiểm tra registry availability, webhook timeout, cache TTL và quy trình break-glass |
| Không có bằng chứng ai thu hồi exception | Audit logging hoặc workflow không ghi actor/time | Đối chiếu API audit logs, Git history và ticket; bổ sung immutable audit trail |

Các lệnh kiểm tra tổng quát:

```bash
# Xem namespace và workload đang tồn tại
kubectl get namespaces --show-labels
kubectl get deployments,daemonsets,statefulsets,pods -A -o wide

# Kiểm tra các admission policy/binding nếu cluster sử dụng API này
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings

# Kiểm tra tài nguyên exception nếu CRD đã được cài
kubectl api-resources | grep -i exception
kubectl get policyexceptions -A

# Xem chi tiết một workload bị admission từ chối hoặc policy cảnh báo
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp
```

`policyexceptions` chỉ là tên resource ví dụ; tên thật phụ thuộc CRD/policy engine được cài. Không phải cluster nào cũng có `ValidatingAdmissionPolicy` hoặc exception CRD. Hãy kiểm tra API discovery trước khi dùng lệnh tương ứng và dùng log của webhook/controller khi cần xác định quyết định admission.

## 16. Những nhầm lẫn thường gặp

- **Ghi `expiresAt` vào annotation làm policy tự hết hạn:** không đúng. Phải có admission kiểm tra thời gian và controller/automation thu hồi.
- **Ngoại lệ được phê duyệt nghĩa là mọi Pod trong namespace được miễn:** không đúng. Scope phải giới hạn tới workload và rule cụ thể.
- **Requester có thể tự đặt `approved: true`:** không an toàn. Approval phải đến từ identity/workflow có thẩm quyền.
- **Xóa exception object là đủ:** không đủ nếu GitOps tái tạo object, admission cache còn dữ liệu hoặc Pod cũ vẫn chạy.
- **Admission thu hồi sẽ tự xóa Pod đang chạy:** không đúng. Cần inventory scan và remediation cho workload tồn tại.
- **Gia hạn là thao tác sửa ngày hết hạn:** gia hạn phải có review rủi ro, bằng chứng và approval mới.
- **Break-glass có thể không cần audit:** không đúng. Cấp quyền khẩn cấp càng cần ghi actor, scope, thời hạn và hậu kiểm.
- **RBAC một mình giới hạn được field nguy hiểm trong Pod spec:** không đúng. Cần admission policy kiểm tra nội dung object.
- **Ngoại lệ càng rộng càng dễ vận hành:** không đúng. Phạm vi rộng làm tăng blast radius và khó xác minh workload nào đang sử dụng.
- **Ngoại lệ hết hạn đồng nghĩa workload đã an toàn:** không đúng. Phải xác minh Pod mới tuân baseline và các Pod cũ đã được thay thế hoặc xử lý.

## Tự kiểm tra

**Tình huống 1:** Một team yêu cầu `hostNetwork` cho toàn namespace vì một DaemonSet cần bind port trên node. Hãy đề xuất cách thu hẹp scope và các biện pháp bù trừ.

**Tình huống 2:** Một exception có annotation `expiresAt: 2026-12-01T00:00:00Z`, nhưng Pod vẫn được admission cho phép vào ngày 2/12. Những thành phần nào có thể thiếu hoặc cấu hình sai?

**Tình huống 3:** Requester tạo exception object với `approvedBy: security-team` và `status: Approved`. Vì sao admission không nên tin các trường này nếu requester có thể tự ghi?

**Tình huống 4:** Exception đã hết hạn và admission từ chối Pod mới, nhưng Pod cũ vẫn đang chạy với `hostPID`. Cần làm gì để hoàn tất thu hồi?

**Tình huống 5:** GitOps liên tục tạo lại exception sau khi operator xóa nó trực tiếp trong cluster. Nguồn nào cần cập nhật và làm thế nào chứng minh exception đã thực sự bị thu hồi?

**Tình huống 6:** Incident nghiêm trọng cần cấp quyền tạm thời ngay, không thể chờ phê duyệt thông thường. Quy trình break-glass cần ghi nhận và giới hạn những gì?

Gợi ý trả lời:

1. Chỉ cấp ngoại lệ cho DaemonSet cụ thể bằng namespace, kind/name hoặc selector được bảo vệ; giới hạn node pool, port/interface, host firewall, non-root, capabilities và thời hạn.
2. Annotation chỉ là metadata. Admission có thể chưa kiểm tra expiry, controller không thu hồi, cache chưa hết hạn, clock sai hoặc policy matcher không đọc đúng trường thời gian.
3. Requester có thể giả mạo approval. Cần tách quyền tạo request khỏi quyền phê duyệt/activate, xác minh identity và chỉ tin trạng thái do workflow/controller có thẩm quyền ghi.
4. Đánh dấu Expired/Revoked, chặn Pod mới, cập nhật nguồn GitOps, rollout DaemonSet bỏ hostPID, kiểm tra Pod cũ đã biến mất và audit bằng chứng hoàn tất.
5. Cập nhật repository/nguồn có thẩm quyền để controller không tạo lại exception. Xác minh registry, admission decision, GitOps reconciliation, Pod spec đang chạy và audit record thu hồi.
6. Ghi incident ID, actor cá nhân/MFA, scope và quyền tối thiểu, thời hạn ngắn, audit mọi action, cảnh báo tức thời, người giám sát nếu có thể, hậu kiểm và kế hoạch thu hồi.

Quản lý ngoại lệ hiệu quả cần một hồ sơ có owner và approver, scope đủ hẹp, thời hạn được thực thi tại admission, controller thu hồi, audit trail và exit plan có thể kiểm chứng. Khi không có gia hạn hợp lệ, workload phải quay về baseline; việc ngoại lệ còn tồn tại chỉ vì chưa ai dọn nó là một lỗi governance cần được phát hiện và xử lý.
