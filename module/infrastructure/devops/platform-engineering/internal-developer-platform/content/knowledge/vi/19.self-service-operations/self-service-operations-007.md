# Phối hợp thao tác khẩn cấp với nguồn khai báo để tránh bị ghi đè

Trong môi trường được quản lý bằng cấu hình khai báo, hệ thống điều khiển liên tục so sánh trạng thái thực tế với trạng thái mong muốn rồi điều chỉnh để hai bên hội tụ. Cơ chế này giúp vận hành nhất quán, nhưng có thể gây rủi ro trong sự cố: người trực vừa sửa nóng một cấu hình để giảm ảnh hưởng thì controller lại áp dụng cấu hình cũ từ Git hoặc IaC state và ghi đè thay đổi đó.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Nền tảng cần hỗ trợ cả vận hành thường ngày lẫn tình huống khẩn cấp. Khi cần thao tác trực tiếp trên runtime, người vận hành phải phối hợp với nguồn khai báo để thay đổi tạm thời không bị mất, không tạo drift kéo dài và không làm controller tiếp tục gây tác động ngoài ý muốn. Bài viết trình bày cách thiết kế break-glass workflow có phạm vi, thời hạn, audit, đồng bộ lại desired state và xác minh sau sự cố.

## 1. Vì sao thao tác khẩn cấp có thể bị ghi đè?

Trong mô hình declarative, người vận hành mô tả trạng thái mong muốn; controller hoặc công cụ IaC áp dụng trạng thái đó lên hệ thống đích. Ví dụ, Git repository khai báo deployment có ba replica và giới hạn tài nguyên nhất định. Controller liên tục quan sát runtime. Nếu người trực chạy lệnh để scale deployment lên tám replica trong lúc hệ thống quá tải, controller có thể phát hiện sai khác và đưa số replica về ba.

Hành vi đó đúng theo desired state hiện tại. Vấn đề nằm ở chỗ thay đổi khẩn cấp chưa được phản ánh vào nguồn khai báo hoặc controller chưa biết đang có một thao tác sự cố cần được giữ tạm thời.

### 1.1. Các dạng nguồn khai báo thường gặp

| Nguồn khai báo | Thành phần thực thi | Ví dụ thay đổi có thể bị ghi đè |
|---|---|---|
| Git repository chứa Kubernetes manifests | GitOps controller | Sửa trực tiếp Deployment, ConfigMap hoặc NetworkPolicy |
| Helm values/chart | Helm release controller hoặc GitOps controller | Thay replica, image hoặc values trực tiếp trong cluster |
| Terraform/OpenTofu configuration | IaC pipeline hoặc automation | Sửa security group, instance size hoặc IAM policy trên cloud console |
| Configuration management | Agent/controller trên VM hoặc host | Sửa file cấu hình trực tiếp trên máy chủ |
| Policy/configuration service | Policy controller hoặc platform API | Thay policy runtime mà không cập nhật policy source |

Các công cụ có cách reconcile khác nhau. Có hệ thống tự sửa drift liên tục; có hệ thống chỉ áp dụng khi chạy pipeline hoặc theo lịch; có hệ thống quản lý một phần trường của resource. Vì vậy, trước khi thao tác cần xác định chính xác controller nào sở hữu tài nguyên và thời điểm nó có thể ghi thay đổi.

### 1.2. Ba trạng thái cần phân biệt

- **Desired state:** trạng thái được khai báo trong Git, IaC hoặc hệ thống cấu hình có thẩm quyền.
- **Observed/actual state:** trạng thái hiện tại mà runtime hoặc provider đang báo.
- **Emergency intent:** ý định thay đổi tạm thời hoặc lâu dài được kích hoạt trong quá trình xử lý sự cố.

Thao tác khẩn cấp thường làm actual state khác desired state. Nếu không có emergency intent được ghi nhận, controller chỉ nhìn thấy drift và có thể tự sửa theo cấu hình cũ.

### 1.3. Ví dụ đơn giản

```mermaid
flowchart TD
    A[Git declares replicas = 3] --> B[GitOps controller reconciles]
    B --> C[Runtime has 3 replicas]
    D[On-call scales runtime to 8] --> E[Actual state differs from Git]
    E --> F{Controller still reconciling?}
    F -->|Yes| G[Controller restores replicas = 3]
    F -->|Temporarily paused by approved break-glass| H[Emergency state remains while incident is handled]
    H --> I[Update desired state through reviewed change]
    I --> J[Resume reconciliation and verify convergence]
```

Sơ đồ minh họa rủi ro cốt lõi: thay đổi trực tiếp chỉ tồn tại nếu hệ thống quản lý desired state biết cách giữ hoặc tiếp nhận nó.

## 2. Break-glass là cơ chế ngoại lệ có kiểm soát

Break-glass là quy trình cho phép người có thẩm quyền thực hiện hành động đặc biệt khi quy trình thông thường không đáp ứng được nhu cầu xử lý sự cố. Nó không phải một tài khoản quản trị dùng chung hoặc quyền bỏ qua mọi policy.

Một break-glass workflow cần xác định:

- Sự kiện hoặc điều kiện nào cho phép kích hoạt.
- Ai được yêu cầu, ai phê duyệt và ai thực hiện.
- Tài nguyên, environment và phạm vi thao tác được phép.
- Controller hoặc automation nào có thể xung đột.
- Thời hạn hiệu lực và điều kiện tự hết hạn.
- Cách ghi lại thay đổi và bằng chứng.
- Cách đưa thay đổi vào nguồn khai báo.
- Cách khôi phục reconciliation và xác minh kết quả.

### 2.1. Nguyên tắc tối thiểu

1. Chỉ dùng khi có lý do sự cố hoặc nguy cơ rõ ràng.
2. Cấp quyền vừa đủ cho tài nguyên và khoảng thời gian cần thiết.
3. Ghi nhận actor, incident ID, lý do và hành động trước khi hoặc ngay khi thực hiện.
4. Xác định controller owner và cơ chế tránh ghi đè trước khi sửa runtime.
5. Dùng thay đổi nhỏ nhất có thể giảm ảnh hưởng.
6. Đặt thời hạn cho mọi trạng thái tạm dừng hoặc ngoại lệ.
7. Đồng bộ lại nguồn khai báo và xác minh sau khi xử lý.
8. Thu hồi quyền break-glass và đóng ngoại lệ sau khi hoàn tất.

Nếu hệ thống hỗ trợ approval trước thao tác, hãy dùng approval đó. Trong tình huống cần phản ứng ngay, có thể cho phép emergency action theo policy đã phê duyệt trước, nhưng phải ghi nhận và thực hiện review sau sự cố.

### 2.2. Phân biệt emergency change và permanent change

Emergency change là thay đổi để giảm tác động ngay lập tức, thường có thời hạn hoặc điều kiện kết thúc. Permanent change là thay đổi được chấp nhận làm trạng thái mong muốn mới và phải được cập nhật vào nguồn có thẩm quyền.

Ví dụ, scale một service từ ba lên tám replica để xử lý đột biến tải có thể là emergency change. Nếu tải tăng trở thành đặc tính dài hạn, capacity profile, autoscaling policy hoặc resource limit cần được cập nhật qua quy trình thiết kế và review phù hợp.

Không để một emergency change tồn tại vô thời hạn chỉ vì nó đang hoạt động tốt. Mỗi thay đổi cần được quyết định: giữ lại thành desired state, hoàn tác, hay thay bằng một giải pháp khác.

## 3. Xác định nguồn có thẩm quyền và owner của resource

Trước khi thực hiện thao tác, cần biết ai là source of truth cho từng tài nguyên hoặc trường cấu hình. Một môi trường có thể dùng nhiều hệ thống quản lý, nhưng không nên để hai hệ thống cùng sở hữu một thuộc tính mà không có quy tắc phối hợp.

### 3.1. Xác định ownership theo resource và field

Ví dụ một Kubernetes Deployment có thể được quản lý bởi GitOps controller. Một số metadata khác có thể do autoscaler hoặc admission controller điều chỉnh. Nếu người trực sửa `replicas` trong khi autoscaler sở hữu trường đó, thay đổi có thể bị ghi đè hoặc gây xung đột.

Hãy xác định:

- Resource ID, namespace, cluster hoặc cloud account.
- Repository, path, module và version chứa desired state.
- Controller, pipeline hoặc agent có quyền reconcile.
- Owner của resource và owner của cấu hình.
- Field nào do controller nào quản lý.
- Lịch reconcile, sync policy và cơ chế drift correction.
- Các automation liên quan như autoscaler, policy controller hoặc operator.

### 3.2. Tránh hai nguồn khai báo cùng sở hữu một trường

Nếu GitOps controller và một deployment API cùng cập nhật image hoặc replica count của một resource, kết quả có thể phụ thuộc thứ tự ghi. Cần xác định một nguồn có thẩm quyền hoặc phân chia ownership theo field được công cụ hỗ trợ và kiểm thử.

Việc phân chia field ownership không chỉ là quy ước tài liệu. Cần được thể hiện bằng cấu hình controller, field manager hoặc adapter để các bên không ghi đè lẫn nhau.

### 3.3. Xác minh source of truth trước khi hành động

Một resource có thể được tạo từ Terraform nhưng sau đó được một controller khác quản lý. Nếu chỉ nhìn thấy file IaC, người trực có thể bỏ sót controller đang reconcile runtime. Cần tra resource catalog, deployment history hoặc ownership metadata đã được xác nhận.

Nếu chưa xác định được owner, tránh thao tác phá hủy. Chuyển yêu cầu đến platform operations hoặc người chịu trách nhiệm hệ thống cấu hình để xác minh.

## 4. Chọn cách phối hợp với controller trong lúc khẩn cấp

Không phải lúc nào cũng cần dừng controller. Cách xử lý phụ thuộc vào khả năng của công cụ, phạm vi sự cố và loại thay đổi.

### 4.1. Các lựa chọn thường gặp

| Cách phối hợp | Khi phù hợp | Rủi ro cần kiểm soát |
|---|---|---|
| Cập nhật desired state ngay qua emergency PR/API | Có thể cập nhật nguồn khai báo nhanh và an toàn | Thời gian review/merge có thể không đáp ứng sự cố tức thời |
| Tạm dừng reconcile cho đúng resource/application | Controller đang liên tục hoàn tác emergency action | Resource có thể không nhận các thay đổi bảo vệ khác trong thời gian pause |
| Tạm dừng sync ở một environment hoặc phạm vi hẹp | Cần ngăn nhiều lần ghi đè trong một khoảng xử lý | Pause quá rộng có thể ảnh hưởng workload khác |
| Dùng emergency overlay/override có TTL | Nền tảng hỗ trợ lớp override có ưu tiên và thời hạn | Cần bảo đảm override không trở thành desired state ẩn lâu dài |
| Chọn action được controller hỗ trợ | Có thể scale, suspend hoặc rollback qua API chính thức | Cần hiểu semantics và giới hạn của action |
| Cho phép drift tạm thời nhưng không tự sửa | Controller hỗ trợ cảnh báo-only hoặc policy có điều kiện | Drift có thể tồn tại và cần theo dõi rõ |

Ưu tiên cách hẹp nhất mà công cụ hỗ trợ. Không tắt toàn bộ GitOps controller, IaC automation hoặc policy enforcement chỉ vì một resource đang gặp sự cố.

### 4.2. Pause reconciliation có thời hạn

Nếu cần tạm dừng reconcile, phải ghi rõ:

- Resource/application nào bị pause.
- Lý do và incident ID.
- Ai yêu cầu và ai phê duyệt.
- Thời điểm bắt đầu và thời điểm hết hạn.
- Hành động nào được phép trong khoảng pause.
- Ai chịu trách nhiệm cập nhật desired state.
- Điều kiện resume sớm hoặc escalation khi quá hạn.

Pause là thay đổi trạng thái vận hành có rủi ro. Trong lúc controller dừng, các thay đổi hợp lệ khác có thể không được áp dụng và drift có thể tích lũy. Cần cảnh báo và giám sát resource trong toàn bộ thời gian đó.

### 4.3. Không nhầm pause với tắt quản lý

Pause tạm thời có phạm vi và thời hạn. Tắt quản lý hoặc xóa ownership binding có thể khiến resource không còn được bảo vệ bởi reconciliation. Đây là thay đổi kiến trúc hoặc vòng đời, cần quy trình riêng và approval phù hợp.

### 4.4. Nếu controller không hỗ trợ pause

Có thể cần cập nhật desired state trước, dùng một emergency overlay được nền tảng hỗ trợ hoặc thực hiện action qua control plane chính thức. Không nên tự ý sửa internal state của controller hoặc chỉnh sửa IaC state file để ép công cụ chấp nhận thay đổi.

## 5. Quy trình break-glass end-to-end

Một quy trình chuẩn giúp người trực biết phải làm gì trong điều kiện áp lực và giảm khả năng bỏ sót bước đồng bộ lại cấu hình.

```mermaid
flowchart TD
    A[Incident detected] --> B[Declare break-glass request]
    B --> C[Identify resource, owner and source of truth]
    C --> D[Check controller and field ownership]
    D --> E[Authorize scoped emergency action]
    E --> F[Pause or coordinate reconciliation if needed]
    F --> G[Apply minimum emergency change]
    G --> H[Verify impact and record evidence]
    H --> I[Update desired state through approved path]
    I --> J[Review and merge/apply source change]
    J --> K[Resume reconciliation]
    K --> L[Verify desired/actual convergence]
    L --> M[Revoke emergency access and close exception]
    M --> N[Post-incident review]
```

### 5.1. Bước 1: khai báo incident và mục tiêu thao tác

Ghi incident ID, dịch vụ, môi trường, phạm vi ảnh hưởng và mục tiêu cần đạt. Ví dụ: “Khôi phục khả năng phục vụ API bằng cách tăng replica tạm thời trong production”. Tránh mô tả mơ hồ như “sửa cluster” vì không xác định được phạm vi quyền.

### 5.2. Bước 2: xác định resource và nguồn khai báo

Tra service catalog và deployment platform để tìm resource ID, owner, repository/path, module version, controller và trạng thái reconcile. Xác định field cần thay đổi và hệ thống đang sở hữu field đó.

### 5.3. Bước 3: cấp quyền và phê duyệt

Xác minh actor có quyền break-glass cho environment và resource đó. Nếu policy yêu cầu dual control, một người yêu cầu và một người phê duyệt. Credential phải có thời hạn ngắn và được cấp qua cơ chế quản lý identity, không dùng tài khoản chia sẻ.

### 5.4. Bước 4: ngăn xung đột reconcile

Nếu controller có thể ghi đè thay đổi, áp dụng pause hoặc emergency override theo đúng cơ chế. Ghi thời điểm hết hạn và người chịu trách nhiệm resume. Nếu có thể cập nhật desired state tức thời mà không gây trì hoãn nguy hiểm, ưu tiên con đường đó.

### 5.5. Bước 5: thực hiện thay đổi nhỏ nhất

Chỉ thay đổi resource hoặc field cần thiết để giảm tác động. Ghi lại giá trị trước và sau, command/API operation, thời gian, actor và output. Không thực hiện thêm refactor hoặc thay đổi không liên quan trong cửa sổ break-glass.

### 5.6. Bước 6: xác minh kết quả

Kiểm tra cả tác động nghiệp vụ lẫn trạng thái kỹ thuật: error rate, latency, availability, queue lag, health check hoặc metric liên quan. Nếu thay đổi không đạt mục tiêu, dừng và đánh giá lại; không tiếp tục tích lũy thay đổi tùy tiện.

### 5.7. Bước 7: cập nhật nguồn khai báo

Tạo emergency PR, commit, IaC change hoặc request được phê duyệt để phản ánh trạng thái mới. Bản cập nhật cần ghi lý do, incident ID, phạm vi và thời hạn nếu thay đổi vẫn chỉ là tạm thời.

### 5.8. Bước 8: resume và xác minh hội tụ

Khi desired state đã được chấp nhận và sẵn sàng áp dụng, resume controller. Xác minh controller đã đọc đúng revision, actual state hội tụ với desired state và không có thao tác ngược ngoài ý muốn.

### 5.9. Bước 9: thu hồi quyền và review

Thu hồi credential hoặc quyền break-glass, đóng pause/override, cập nhật incident timeline và tạo action item nếu cần. Review sau sự cố xác định thay đổi nào nên trở thành cấu hình chuẩn, thay đổi nào cần hoàn tác và runbook nào cần cải thiện.

## 6. Quản lý emergency override và thời hạn

Một emergency override có thể là lớp cấu hình tạm thời được ưu tiên trong một khoảng thời gian. Nó hữu ích khi nền tảng hỗ trợ rõ thứ tự ưu tiên giữa base desired state và override.

### 6.1. Thuộc tính cần có

- `overrideId`: định danh ngoại lệ.
- `incidentId`: incident liên quan.
- `resourceRef`: resource và environment bị ảnh hưởng.
- `fieldScope`: field hoặc hành vi được override.
- `requestedBy` và `approvedBy`.
- `reason` và `expectedOutcome`.
- `createdAt` và `expiresAt`.
- `desiredStateRevision` hoặc base version mà override dựa vào.
- `status`: active, expired, revoked hoặc superseded.
- `reconciliationAction`: cách xử lý khi override hết hạn.

### 6.2. Ví dụ descriptor minh họa

```yaml
apiVersion: platform.example.io/v1
kind: EmergencyOverride
metadata:
  overrideId: ov-2026-0042
  incidentId: INC-1842
  serviceId: orders-api
  environment: production
spec:
  resourceRef: cluster-a/orders-prod/deployment/orders-api
  fieldScope:
    - spec.replicas
  desiredValue:
    replicas: 8
  baseRevision: git:4a81c2d
  reason: "Tạm tăng capacity để giảm request backlog"
  requestedBy: oncall-order
  approvedBy: incident-commander
  expiresAt: "2026-12-01T12:00:00Z"
  reconciliationAction: require-review
```

Descriptor chỉ minh họa một contract nội bộ. Nó không phải tài nguyên Kubernetes chuẩn và không nên được áp dụng trực tiếp nếu nền tảng chưa có controller hoặc workflow hiểu semantics của nó.

### 6.3. Hết hạn không đồng nghĩa tự động xóa thay đổi

Khi override hết hạn, hệ thống cần quyết định rõ:

- Trở về base desired state nếu thay đổi tạm thời không còn cần thiết.
- Giữ trạng thái hiện tại và yêu cầu owner review nếu thay đổi có thể cần duy trì.
- Tạo task hoặc pull request để chuyển đổi thành cấu hình chính thức.
- Chuyển manual intervention nếu tự động revert có thể gây gián đoạn.

Không nên tự động revert một thay đổi quan trọng chỉ vì đồng hồ hết hạn. TTL là thời điểm bắt buộc đánh giá, không nhất thiết là lệnh xóa ngay. Với các thay đổi an toàn để tự revert, policy có thể quy định hành động cụ thể và điều kiện xác minh.

### 6.4. Cảnh báo override sắp hết hạn

Gửi cảnh báo đến owner trước khi hết hạn. Nếu chưa có quyết định, có thể chuyển sang `manual_review_required`, giữ trạng thái được kiểm soát và escalation. Không để override tồn tại vô thời hạn mà không có owner.

## 7. Cập nhật nguồn khai báo sau thao tác trực tiếp

Một thao tác khẩn cấp chỉ hoàn tất khi nguồn khai báo đã phản ánh quyết định cuối cùng. Nếu không, controller có thể khôi phục cấu hình cũ ở lần reconcile sau.

### 7.1. Backport thay đổi vào Git

Trong GitOps, cách thường dùng là tạo commit hoặc pull request cập nhật manifest/values. Thay đổi cần thể hiện:

- Incident ID và lý do.
- Resource và field đã thay đổi.
- Giá trị mong muốn sau xử lý.
- Thời hạn nếu là cấu hình tạm.
- Bằng chứng kiểm tra và người review.
- Kế hoạch xóa override hoặc chuyển thành cấu hình chuẩn.

Nếu thao tác runtime đã thay đổi giá trị từ ba lên tám replica, commit cần thể hiện đúng desired state được chấp nhận hoặc một cơ chế autoscaling phù hợp. Không chỉ ghi chú trong incident mà bỏ quên cấu hình.

### 7.2. Cập nhật IaC

Nếu resource được quản lý bằng Terraform/OpenTofu, cần cập nhật configuration để phản ánh quyết định. Sau đó chạy plan và review thay đổi trước khi apply. Nếu resource được tạo hoặc thay đổi ngoài IaC, cần đánh giá import, refresh hoặc điều chỉnh configuration theo workflow của công cụ.

Không sửa state file bằng tay để che drift. State là dữ liệu quản lý của IaC tool; thao tác trực tiếp có thể làm mất liên kết resource hoặc gây thay đổi phá hủy ở lần apply sau.

### 7.3. Xử lý khi emergency change không nên trở thành desired state

Có trường hợp thao tác khẩn cấp chỉ là biện pháp tạm thời, ví dụ chặn một IP, scale tạm hoặc tắt một feature flag. Khi đó, nguồn khai báo vẫn cần ghi nhận ngoại lệ hoặc trạng thái mong muốn sau khi sự cố kết thúc.

Có thể:

- Thêm override có TTL và owner.
- Tạo change record liên kết với incident.
- Cập nhật policy để controller biết field đang trong cửa sổ xử lý.
- Tạo task có deadline để revert hoặc thay bằng giải pháp bền vững.

Nếu không có cơ chế override, cần cập nhật source theo trạng thái tạm thời rồi tạo follow-up change để đưa về cấu hình chuẩn sau khi incident được giải quyết. Điều này vẫn tốt hơn để một thay đổi trực tiếp không có dấu vết.

### 7.4. Giải quyết xung đột khi source đã thay đổi trong lúc xử lý

Trong sự cố, một developer hoặc pipeline khác có thể merge thay đổi mới vào cùng file. Trước khi backport, cần so sánh revision ban đầu, emergency state và source revision hiện tại. Không force-push hoặc revert toàn bộ file một cách mù quáng.

Tạo một thay đổi mới dựa trên source hiện tại, giữ lại những thay đổi hợp lệ và chỉ sửa field cần thiết. Nếu xung đột ảnh hưởng hành vi runtime, người owner phải review trước khi resume reconcile.

## 8. Resume reconciliation và xác minh hội tụ

Resume không đơn giản là bật lại controller. Cần chắc chắn source đã sẵn sàng và controller sẽ áp dụng đúng revision.

### 8.1. Precondition trước khi resume

- Emergency action đã được ghi nhận đầy đủ.
- Desired state đã được cập nhật hoặc override hợp lệ đang active.
- Review/approval bắt buộc đã hoàn tất.
- Resource và field ownership không bị xung đột.
- Dependency cần thiết đã ổn định.
- Không còn lệnh triển khai cũ đang chờ có thể ghi đè thay đổi.
- Thời hạn pause/override và người chịu trách nhiệm đã rõ.

### 8.2. Kiểm tra trạng thái sau resume

Theo dõi:

- Controller đang quan sát đúng repository revision hoặc IaC configuration.
- Sync/reconcile status không báo lỗi.
- Actual state đạt desired state đã chấp nhận.
- Không có drift mới do controller khác quản lý cùng field.
- Workload health và SLO vẫn đạt điều kiện.
- Emergency override đã được giữ, chuyển hoặc thu hồi đúng quyết định.

### 8.3. Không đóng incident chỉ vì controller báo synced

`Synced` chỉ cho biết controller đã áp dụng desired state theo tiêu chí của nó. Cần kiểm tra ứng dụng và tác động nghiệp vụ. Ví dụ, replicas đã đúng nhưng request error rate vẫn cao; incident chưa thể đóng chỉ dựa vào sync status.

### 8.4. Resume thất bại

Nếu controller không hội tụ, không tiếp tục thao tác thủ công lặp lại. Kiểm tra source revision, validation, policy rejection, field ownership, quota và provider health. Giữ trạng thái pause trong phạm vi đã phê duyệt hoặc chuyển escalation nếu việc resume có thể làm sự cố nặng hơn.

## 9. Xử lý các tình huống thường gặp

### 9.1. Scale workload khẩn cấp

Nếu cần tăng replicas:

1. Xác định replicas do GitOps, HPA/autoscaler hay API khác quản lý.
2. Nếu autoscaler sở hữu replicas, kiểm tra metric, min/max và policy thay vì sửa field bị autoscaler kiểm soát.
3. Nếu GitOps sở hữu field, cập nhật desired state hoặc dùng override có TTL.
4. Xác minh capacity của node, quota và dependency.
5. Theo dõi latency, error rate và saturation.
6. Sau sự cố, quyết định cấu hình autoscaling/replica mới và cập nhật source.

Không scale vô hạn khi database hoặc downstream đã quá tải; tăng capacity ở một tầng có thể làm tầng khác suy giảm.

### 9.2. Chặn traffic hoặc thay đổi network policy

Khi cần chặn một nguồn traffic độc hại, người trực có thể cần thay đổi firewall, ingress hoặc network policy. Cần xác định resource owner, scope IP/CIDR, thời hạn và cách tránh chặn nhầm health check hoặc dependency hợp lệ.

Ghi rule vào emergency source/override được quản lý, liên kết incident, đặt TTL và kiểm tra log traffic sau khi áp dụng. Khi loại bỏ rule, cập nhật desired state và xác minh controller không đưa rule cũ trở lại.

### 9.3. Rollback release

Nếu release gây lỗi, rollback qua cơ chế có thẩm quyền: revert GitOps desired state hoặc gọi deployment API rollback. Nếu cần thao tác trực tiếp, phải đồng bộ source về artifact/config version được chấp nhận. Kiểm tra database migration, feature flags và backward compatibility trước khi rollback binary.

### 9.4. Tắt tạm feature flag

Feature flag có thể được quản lý trong một feature management service thay vì GitOps. Xác định nguồn có thẩm quyền, audit và propagation delay. Nếu flag được khai báo trong Git, thao tác khẩn cấp cần cập nhật source hoặc tạo override có TTL. Tránh để hai nguồn điều khiển cùng flag.

### 9.5. Thay đổi cloud resource ngoài IaC

Nếu cần tăng instance size hoặc sửa security rule qua cloud console, ghi resource ID và giá trị trước/sau. Sau khi ổn định, cập nhật IaC configuration và chạy plan để xác nhận không có thay đổi ngoài ý muốn. Nếu thay đổi không còn cần thiết, lập kế hoạch revert qua IaC và xác minh trạng thái thực tế.

## 10. Quyền break-glass, audit và bằng chứng

Break-glass có quyền cao nên phải được kiểm soát và ghi lại. Quyền khẩn cấp không nên trở thành đường truy cập thường xuyên.

### 10.1. Identity và quyền tối thiểu

- Dùng danh tính cá nhân hoặc identity có thể truy vết.
- Cấp quyền theo service, environment và resource scope.
- Credential có thời hạn ngắn và có thể thu hồi.
- Dùng approval/dual control cho hành động rủi ro cao khi điều kiện cho phép.
- Tách quyền pause controller khỏi quyền thay đổi runtime nếu phù hợp.
- Không chia sẻ tài khoản admin hoặc lưu token trong runbook.

### 10.2. Audit record

Mỗi emergency operation cần ghi:

- Incident ID và lý do.
- Actor, approver và identity được dùng.
- Resource ID, environment và source of truth.
- Controller/pipeline liên quan và trạng thái trước thao tác.
- Giá trị trước/sau, command hoặc API action và timestamp.
- Pause/override ID, phạm vi và expiry.
- Bằng chứng xác minh tác động.
- Commit/PR/IaC change tham chiếu sau thao tác.
- Thời điểm resume, trạng thái hội tụ và người xác nhận.
- Quyền đã thu hồi và follow-up owner.

Audit log nên bất biến hoặc được bảo vệ khỏi chỉnh sửa trái phép. Không ghi secret value hoặc credential vào log.

### 10.3. Snapshot trước thay đổi

Trước khi sửa, lưu snapshot cấu hình cần thiết: Git revision, IaC plan/state reference, resource version, field values và controller status. Snapshot phải được lưu ở nơi có quyền truy cập phù hợp. Không xuất toàn bộ state hoặc secret vào incident ticket nếu không cần thiết.

### 10.4. Review sau sự cố

Post-incident review cần xác định:

- Thao tác khẩn cấp có thực sự cần thiết không?
- Controller có ghi đè hoặc gây xung đột không?
- Source of truth có dễ tìm và cập nhật không?
- Quyền break-glass có quá rộng hoặc quá khó tiếp cận không?
- Có thể cung cấp self-service action an toàn thay cho thao tác thủ công không?
- Có cần thay đổi runbook, alert, policy hoặc automation không?

Mục tiêu là giảm nhu cầu break-glass trong tương lai bằng cách cải thiện nền tảng, không đổ lỗi cho người trực đã xử lý theo điều kiện lúc đó.

## 11. Thiết kế API và dữ liệu cho emergency operation

IDP có thể cung cấp workflow khẩn cấp có kiểm soát thay vì yêu cầu người trực tự nhớ nhiều bước và lệnh.

### 11.1. Request contract

Một request break-glass có thể gồm:

```yaml
apiVersion: platform.example.io/v1
kind: EmergencyChangeRequest
metadata:
  incidentId: INC-1842
  serviceId: orders-api
  environment: production
spec:
  resourceRef: cluster-a/orders-prod/deployment/orders-api
  action: set-replicas
  requestedValue:
    replicas: 8
  reason: "Giảm backlog trong lúc xử lý tải tăng đột biến"
  requestedBy: oncall-order
  expiresAt: "2026-12-01T12:00:00Z"
  reconciliationMode: scoped-pause
```

Server cần xác thực actor, quyền, incident reference, resource ownership, policy và expiry. Client không được tự khai báo rằng một request đã được phê duyệt chỉ bằng cách điền `approvedBy`; approval phải được xác minh từ workflow hoặc identity system.

### 11.2. API bất đồng bộ

```http
POST /api/v1/emergency-changes
Idempotency-Key: 2b17c8d1-8a43-4b1f-9d70-3f3c6b4a9e20
Content-Type: application/json
```

```http
HTTP/1.1 202 Accepted
Location: /api/v1/emergency-changes/ec-1042
```

```json
{
  "emergencyChangeId": "ec-1042",
  "state": "awaiting_approval",
  "incidentId": "INC-1842",
  "statusUrl": "/api/v1/emergency-changes/ec-1042"
}
```

`202 Accepted` chỉ xác nhận yêu cầu được tiếp nhận. Client cần theo dõi approval, pause, apply, source update và resume đến khi operation hoàn tất.

### 11.3. Operation states

| Trạng thái | Ý nghĩa |
|---|---|
| `requested` | Đã nhận yêu cầu |
| `validating` | Đang kiểm tra policy và ownership |
| `awaiting_approval` | Chờ phê duyệt |
| `preparing_reconciliation` | Đang pause hoặc thiết lập override |
| `applying_emergency_change` | Đang thực hiện thay đổi khẩn cấp |
| `verifying` | Đang kiểm tra tác động |
| `source_update_pending` | Chờ cập nhật desired state |
| `resuming` | Đang resume controller |
| `converged` | Desired state và actual state hội tụ |
| `expired_review_required` | Override hết hạn nhưng cần quyết định xử lý |
| `failed` | Thao tác không hoàn tất và cần xử lý theo error contract |
| `closed` | Quy trình kết thúc, quyền/override đã được xử lý |

### 11.4. Idempotency và concurrency

Request có thể được gửi lại khi client timeout. API cần idempotency key gắn với actor, payload và incident. Cùng key với payload khác phải bị từ chối.

Một resource có thể chỉ cho phép một emergency change đang active trên cùng field. Dùng lock/lease hoặc version precondition để tránh hai người trực cùng sửa. Lease phải có expiry, owner và recovery khi worker bị dừng.

### 11.5. Error contract

Một số lỗi cần được phân biệt:

| Mã lỗi | Ý nghĩa | Hướng xử lý |
|---|---|---|
| `RESOURCE_OWNER_UNKNOWN` | Chưa xác định được source/owner | Chuyển platform operations xác minh |
| `BREAK_GLASS_NOT_ALLOWED` | Actor không có entitlement | Dùng quy trình escalation hợp lệ |
| `RECONCILIATION_CONFLICT` | Controller khác đang sở hữu field hoặc có operation cạnh tranh | Xác định ownership trước khi tiếp tục |
| `OVERRIDE_TTL_REQUIRED` | Thiếu thời hạn cho thay đổi tạm | Bổ sung expiry theo policy |
| `SOURCE_UPDATE_FAILED` | Runtime đã đổi nhưng desired state chưa cập nhật | Giữ trạng thái theo dõi và giao owner xử lý |
| `CONVERGENCE_FAILED` | Resume không đưa actual state về desired state | Điều tra policy, provider và controller |
| `APPROVAL_REQUIRED` | Thao tác cần phê duyệt | Chờ approver theo workflow |

## 12. Ví dụ end-to-end: scale orders-api khi tải tăng đột biến

Giả sử `orders-api` production có ba replica theo Git. Đột biến traffic làm p95 latency tăng và request backlog tích tụ. On-call xác định ứng dụng cần capacity tạm thời trong lúc điều tra.

### 12.1. Xác minh owner và autoscaling

Người trực kiểm tra service catalog, deployment history và runtime. Họ xác nhận GitOps controller quản lý manifest, đồng thời kiểm tra HPA có đang quản lý `spec.replicas` hay không. Nếu HPA sở hữu trường replicas, cần điều chỉnh autoscaling policy theo cơ chế hợp lệ thay vì tranh quyền ghi với autoscaler.

### 12.2. Kích hoạt break-glass

On-call tạo request gắn với incident, resource ID, lý do và giá trị mong muốn. Policy xác nhận quyền production và yêu cầu incident commander phê duyệt. Workflow lưu Git revision hiện tại và trạng thái controller.

### 12.3. Ngăn controller hoàn tác

Nếu GitOps controller sẽ liên tục khôi phục replicas về ba, workflow pause reconciliation cho đúng application hoặc tạo emergency override có TTL theo khả năng nền tảng. Không pause toàn bộ cluster.

### 12.4. Áp dụng thay đổi và xác minh

Workflow scale lên tám replica hoặc cập nhật profile phù hợp. Người trực kiểm tra node capacity, quota, database connection và queue lag. Nếu latency giảm nhưng database connection saturation tăng mạnh, cần dừng tăng capacity và điều tra dependency.

### 12.5. Cập nhật desired state

Sau khi xác nhận thay đổi có ích, tạo PR cập nhật cấu hình phù hợp. Nếu chỉ là giải pháp tạm thời, PR có thể ghi override có thời hạn và action sau khi hết hạn. Nếu tải tăng trở thành bình thường, nhóm đánh giá autoscaling target và capacity profile thay vì giữ một con số cố định.

### 12.6. Resume và đóng ngoại lệ

Sau khi PR được chấp nhận, workflow resume GitOps controller và xác minh sync revision đúng, replicas thực tế đạt desired state và service health ổn định. Sau đó thu hồi quyền break-glass, đóng override và ghi lại commit/PR trong incident timeline.

Nếu controller resume nhưng lập tức scale về ba, không tiếp tục chạy lệnh scale thủ công. Cần kiểm tra source revision, HPA ownership, manifest rendering và controller status; giữ incident operation ở trạng thái chưa hoàn tất cho đến khi có kết quả rõ.

## 13. Tình huống với IaC và các hệ thống khai báo khác

Nguyên tắc phối hợp nguồn khai báo cũng áp dụng ngoài Kubernetes.

### 13.1. Terraform/OpenTofu

Nếu người trực thay security group hoặc instance size qua cloud console, lần `plan/apply` sau có thể đảo ngược thay đổi. Sau khi xử lý sự cố:

1. Ghi resource ID và snapshot trạng thái trước/sau.
2. Xác định configuration và state đang quản lý resource.
3. Cập nhật HCL/module input để phản ánh trạng thái được chấp nhận.
4. Chạy plan, kiểm tra drift và review các thay đổi dự kiến.
5. Apply theo quyền và quy trình đã định nghĩa.
6. Xác minh provider state và IaC state nhất quán.

Nếu resource mới được tạo ngoài IaC, đánh giá quy trình import phù hợp. Không xóa state entry hoặc chỉnh file state bằng tay để che thay đổi.

### 13.2. Configuration management trên VM

Nếu agent quản lý file cấu hình, thay đổi trực tiếp có thể bị agent ghi lại. Cần xác định nguồn template, variable và lịch chạy agent. Emergency change có thể dùng override được quản lý hoặc tạm dừng agent trên đúng host theo policy. Sau đó cập nhật template/variable và chạy agent để hội tụ.

### 13.3. Policy và security configuration

Trong sự cố bảo mật, có thể cần chặn traffic hoặc thu hồi quyền ngay. Việc cập nhật policy trực tiếp cần được ghi nhận và đồng bộ vào policy source. Không tắt toàn bộ policy controller để xử lý một rule. Sau sự cố, review scope, thời hạn và các ngoại lệ còn tồn tại.

### 13.4. Nguồn khai báo và hệ thống tự động khác

Autoscaler, certificate manager, operator, service mesh controller và cloud control plane có thể cùng thay đổi resource. Cần lập bản đồ ownership theo resource/field trước khi thiết kế break-glass. Một thao tác có thể bị một controller khác ghi đè dù GitOps controller đã pause.

## 14. Quan sát, cảnh báo và đo lường break-glass

Break-glass cần có telemetry riêng để phát hiện ngoại lệ kéo dài và cải thiện quy trình.

| Chỉ số | Ý nghĩa |
|---|---|
| Emergency change count | Số thao tác khẩn cấp theo service/environment |
| Time to authorize | Thời gian từ request đến approval |
| Time to mitigate | Thời gian từ kích hoạt đến khi tác động giảm |
| Reconciliation pause duration | Thời gian controller/resource bị pause |
| Desired/actual drift duration | Thời gian trạng thái thực tế khác nguồn khai báo |
| Source backport completion | Tỷ lệ emergency change được phản ánh vào source trong thời hạn |
| Convergence success rate | Tỷ lệ resume đạt desired/actual convergence |
| Expired override count | Số override quá hạn chưa được xử lý |
| Break-glass access duration | Thời gian quyền đặc biệt còn hiệu lực |
| Repeat emergency rate | Tần suất lặp lại cùng loại emergency change |

### 14.1. Cảnh báo cần có owner

Alert khi pause vượt thời hạn, override sắp hết hạn, source update chưa hoàn tất, quyền break-glass chưa thu hồi hoặc controller không hội tụ. Mỗi cảnh báo cần gắn incident/operation ID, resource owner và hành động tiếp theo.

### 14.2. Đánh giá xu hướng

Nếu cùng một thao tác break-glass lặp lại, có thể thiếu self-service capability, autoscaling policy hoặc quy trình deployment an toàn. Nếu nhiều override hết hạn, có thể workflow cập nhật source quá khó hoặc không có owner. Metrics nên dẫn đến cải tiến IDP, không chỉ dùng để đánh giá người trực.

## 15. Những sai lầm thường gặp

- **Sửa runtime mà không kiểm tra controller:** thay đổi bị ghi đè ngay sau đó. Xác định source of truth và reconciliation trước khi hành động.
- **Tắt toàn bộ controller:** làm tăng blast radius và tích lũy drift. Chỉ pause phạm vi nhỏ nhất được hỗ trợ.
- **Pause không có TTL:** ngoại lệ trở thành trạng thái vận hành vĩnh viễn. Đặt expiry, owner và cảnh báo.
- **Chỉ ghi incident ticket mà không cập nhật source:** controller có thể khôi phục cấu hình cũ. Backport quyết định vào nguồn có thẩm quyền.
- **Coi emergency change là desired state lâu dài:** cấu hình tạm thời có thể gây chi phí hoặc rủi ro kéo dài. Quyết định giữ, revert hoặc thay thế.
- **Sửa IaC state bằng tay:** có thể làm mất liên kết resource và gây destroy ngoài ý muốn. Dùng workflow refresh/import/plan của công cụ.
- **Không xác định field ownership:** autoscaler, GitOps và operator có thể ghi đè nhau. Phân định owner theo resource/field.
- **Resume trước khi source sẵn sàng:** controller áp dụng revision cũ. Kiểm tra revision, approval và desired state trước resume.
- **Đóng incident khi chỉ controller báo synced:** ứng dụng có thể vẫn lỗi. Xác minh SLO và luồng nghiệp vụ.
- **Không thu hồi quyền break-glass:** quyền đặc biệt còn tồn tại sau sự cố. Thu hồi và audit khi đóng workflow.
- **Không ghi lại giá trị trước/sau:** khó điều tra và backport. Lưu snapshot cùng resource ID và actor.

## 16. Checklist phối hợp thao tác khẩn cấp với nguồn khai báo

Trước khi đóng một break-glass operation, hãy xác nhận:

- [ ] Có incident ID, lý do, mục tiêu và phạm vi resource cụ thể.
- [ ] Đã xác định source of truth, resource owner và field owner.
- [ ] Đã kiểm tra GitOps, IaC, autoscaler, operator hoặc agent có thể ghi đè.
- [ ] Actor có quyền tối thiểu; approval được xác minh theo policy.
- [ ] Credential break-glass có thời hạn và có thể thu hồi.
- [ ] Snapshot desired state và actual state trước thao tác đã được lưu an toàn.
- [ ] Reconciliation được phối hợp bằng cơ chế chính thức và phạm vi hẹp.
- [ ] Emergency change có TTL, owner và điều kiện hết hạn.
- [ ] Thay đổi nhỏ nhất cần thiết đã được áp dụng và xác minh.
- [ ] Giá trị trước/sau, command/API action và bằng chứng được audit.
- [ ] Desired state đã được cập nhật qua Git/IaC/configuration source có review.
- [ ] Xung đột source revision và concurrent change đã được giải quyết.
- [ ] Controller đã resume và quan sát đúng revision.
- [ ] Desired state và actual state đã hội tụ.
- [ ] Application health/SLO và impact nghiệp vụ đã được xác minh.
- [ ] Override/pause đã được đóng hoặc có owner cùng deadline tiếp tục.
- [ ] Quyền break-glass đã được thu hồi.
- [ ] Post-incident review và action item có owner.

Phối hợp thao tác khẩn cấp với nguồn khai báo giúp đội vận hành xử lý sự cố nhanh mà vẫn giữ được tính nhất quán của hệ thống tự động. Khi break-glass có phạm vi, thời hạn, owner và audit rõ ràng; khi controller được pause hoặc phối hợp đúng cách; và khi thay đổi cuối cùng được đưa trở lại source of truth trước khi resume, runtime không bị kéo qua lại giữa lệnh thủ công và cấu hình cũ. IDP có thể biến quy trình này thành một năng lực tự phục vụ có kiểm soát, giúp người trực hành động tự tin và giúp nền tảng duy trì trạng thái mong muốn có thể truy vết lâu dài.
