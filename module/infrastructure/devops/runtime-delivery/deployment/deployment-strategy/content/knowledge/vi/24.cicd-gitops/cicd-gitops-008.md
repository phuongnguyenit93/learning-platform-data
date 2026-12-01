# Đánh giá vòng reconcile có thể khôi phục cấu hình cũ sau thao tác khẩn cấp

> **Chương:** CI/CD và GitOps  
> **Mô-đun:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Phạm vi:** đánh giá cách vòng reconcile của GitOps phản ứng với thay đổi khẩn cấp trên cluster; xác định khi nào controller ghi đè hotfix, khi nào có thể khôi phục cấu hình cũ từ source of truth; thực hiện revert, pause/resume, kiểm tra drift và xác minh trạng thái sau phục hồi trên Kubernetes/cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích desired state, live state, drift và reconcile loop trong GitOps.
2. Phân biệt thao tác khẩn cấp trên cluster với thay đổi đã được ghi vào source of truth.
3. Đánh giá controller có thể khôi phục cấu hình cũ hay sẽ áp lại cấu hình mới.
4. Xác định đúng Git revision, Helm values, Kustomize overlay hoặc artifact chứa cấu hình cần phục hồi.
5. Nhận biết vai trò của auto-sync, self-heal, prune, retry, sync policy và trạng thái suspend.
6. Phân biệt trường do GitOps quản lý với trường do HPA, operator hoặc controller khác sở hữu.
7. Thực hiện emergency change có kiểm soát, cập nhật source of truth và resume reconcile an toàn.
8. Xác minh rollback cấu hình không gây tác động phụ lên database, queue, secret hoặc tài nguyên ngoài phạm vi declarative state.
9. Xây dựng runbook và diễn tập phục hồi cấu hình sau thao tác khẩn cấp.

## 2. Reconcile loop là gì?

GitOps quản lý hạ tầng và ứng dụng bằng trạng thái mong muốn được lưu trong một nguồn khai báo, thường là Git repository, Helm chart repository hoặc OCI artifact. Controller quan sát nguồn này và trạng thái thật trên cluster, sau đó cố gắng đưa live state về gần desired state.

Ba khái niệm cần phân biệt:

- **Desired state:** cấu hình được khai báo trong nguồn có thẩm quyền, chẳng hạn commit Git, Helm values hoặc Kustomize overlay.
- **Live state:** tài nguyên thực tế đang tồn tại trên Kubernetes/cloud tại thời điểm kiểm tra.
- **Drift:** khác biệt giữa desired state và live state.

**Reconcile loop** là chu kỳ đọc desired state, quan sát live state, tính khác biệt và áp dụng hành động để hội tụ. Chu kỳ này có thể chạy theo interval, webhook, sự kiện hoặc thao tác reconcile thủ công.

~~~text
Source of truth (Git / Helm / OCI)
              |
              v
        Desired state
              |
              v
       GitOps controller
              |
      Compare desired/live
              |
        +-----+-----+
        |           |
      Same         Drift
        |           |
        v           v
      Observe    Apply / Sync
                    |
                    v
                Live cluster
                    |
                    +----> Observe again
~~~

Mục tiêu của reconcile là hội tụ về trạng thái đang được khai báo. Controller không tự biết cấu hình nào là “tốt nhất”, “cũ nhất” hay “an toàn nhất” nếu nguồn trạng thái không nói rõ điều đó.

## 3. Reconcile có tự khôi phục cấu hình cũ không?

Câu trả lời phụ thuộc vào desired state hiện tại.

**Reconcile không tự động chọn phiên bản cũ.** Nó áp dụng trạng thái mong muốn từ nguồn đã cấu hình. Vì vậy:

- Nếu Git/source of truth đang chứa cấu hình cũ và controller quản lý resource đó, reconcile có thể khôi phục cấu hình cũ sau khi live state bị sửa khẩn cấp.
- Nếu Git/source of truth vẫn chứa cấu hình mới, thao tác sửa live cluster về cấu hình cũ có thể bị controller ghi đè trở lại cấu hình mới.
- Nếu controller bị pause, mất quyền, source không truy cập được hoặc resource không nằm trong phạm vi quản lý, reconcile chưa chắc thực hiện được.
- Nếu thay đổi đã gây side effect bên ngoài declarative resource, reconcile không tự đảo ngược side effect đó.

| Trạng thái | Cấu hình trong Git | Thao tác khẩn cấp trên cluster | Kết quả khi reconcile |
|---|---|---|---|
| A | Cấu hình cũ v2 | Sửa live state thành v3 | Controller có thể đưa live state về v2 |
| B | Cấu hình mới v3 | Sửa live state về v2 | Controller có thể đưa live state trở lại v3 |
| C | Git đã revert về v2 | Live state vẫn là v3 | Controller có thể áp v2 lên cluster |
| D | Git giữ v3, controller đang suspend | Sửa live state về v2 | Thay đổi tạm thời tồn tại tới khi reconcile được bật lại |

Điều quan trọng là xác định trạng thái mong muốn trước khi bật lại controller. Nếu không, thao tác khẩn cấp có thể bị đảo ngược ngay khi reconcile tiếp tục.

### 3.1. Ví dụ tình huống thực tế

Git đang khai báo:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  replicas: 5
  template:
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout-api:v3
          env:
            - name: PAYMENT_MODE
              value: "new"
~~~

Trong incident, người vận hành dùng kubectl để đổi image về v2 và chuyển PAYMENT_MODE về legacy nhằm khôi phục giao dịch. Live cluster tạm thời chạy cấu hình v2.

Nếu Git vẫn chứa v3 và controller bật auto-sync/self-heal, controller có thể phát hiện drift và áp v3 trở lại. Khi đó emergency fix biến mất dù người vận hành vừa thấy dịch vụ phục hồi.

Nếu quyết định giữ v2, cần cập nhật source of truth bằng revert commit hoặc thay manifest/values về v2 rồi để controller reconcile. Khi Git đã khai báo v2, reconcile trở thành cách đưa cluster về đúng cấu hình phục hồi.

### 3.2. Reconcile không phải lịch sử phiên bản

Controller không mặc định lưu và chọn “last known good” như một hệ thống backup. Git history, Helm release history hoặc artifact repository có thể giúp tìm cấu hình trước đó, nhưng người vận hành phải chọn revision và cập nhật desired state.

Muốn phục hồi đúng, cần xác định:

- Commit/release revision nào là bản tốt đã biết.
- Image digest nào đã chạy cùng revision đó.
- ConfigMap/Secret reference và feature flag version nào đi kèm.
- Schema/database có còn tương thích với bản cũ không.
- Resource nào thuộc GitOps và resource nào do controller khác quản lý.

## 4. Các nguồn trạng thái có thẩm quyền

Một cluster có thể có nhiều lớp cấu hình. Không nên giả định chỉ một file YAML là nguồn cuối cùng.

| Nguồn | Vai trò | Cần kiểm tra |
|---|---|---|
| Git repository | Lưu manifest, overlay, policy và revision | Branch, commit, path, review/approval |
| Kustomize | Ghép base với overlay theo môi trường | Patch, image transform, generator và namespace |
| Helm | Template resource từ chart và values | Chart version, values files, release revision |
| OCI artifact | Đóng gói chart/manifests/config | Digest, provenance, registry access |
| External secret manager | Cung cấp secret value/version | Secret reference, rotation state, sync status |
| Cluster live state | Trạng thái hiện tại sau apply/controller | Managed fields, annotations, drift |
| Operator/controller khác | Quản lý field hoặc resource chuyên biệt | Ownership, reconciliation priority và conflict |

Với Kustomize, cấu hình production có thể là kết quả của base cộng nhiều overlay/patch. Với Helm, giá trị hiệu lực có thể đến từ chart defaults, values file, --set hoặc controller-specific values. Chỉ revert một file chưa chắc đưa effective config về bản cũ.

Trước khi kết luận GitOps có thể khôi phục cấu hình, hãy xác định chính xác revision và pipeline tạo ra desired state hiệu lực.

## 5. Những điều kiện để reconcile khôi phục được cấu hình cũ

Một vòng reconcile chỉ có thể phục hồi cấu hình cũ khi các điều kiện chính được đáp ứng:

1. **Có revision cấu hình cũ:** commit, chart, values hoặc manifest cũ vẫn truy cập được.
2. **Desired state đã trỏ về bản cũ:** source of truth đã được revert/chọn revision cũ.
3. **Resource thuộc phạm vi quản lý:** controller đang track resource và field cần phục hồi.
4. **Controller hoạt động:** reconcile không bị suspend/paused, source truy cập được và controller có đủ quyền.
5. **Không có controller khác ghi đè xung đột:** HPA, operator, admission mutation hoặc automation khác không liên tục thay cùng field.
6. **Artifact còn tồn tại:** image/chart/package mà cấu hình cũ tham chiếu vẫn pull được.
7. **Dependency tương thích:** schema, secret, API và dữ liệu hiện tại vẫn hỗ trợ cấu hình cũ.
8. **Policy cho phép sync:** sync window, approval, health gate và prune policy không chặn hoặc thay đổi hành động.
9. **Không có side effect cần phục hồi riêng:** database migration, queue message, payment hoặc dữ liệu ngoài resource manifest có runbook riêng.

Thiếu một điều kiện có thể khiến reconcile không chạy, chạy không đầy đủ hoặc áp được manifest nhưng ứng dụng vẫn không hoạt động.

## 6. Auto-sync, self-heal và prune ảnh hưởng thế nào?

Các GitOps controller có tên và cấu hình khác nhau, nhưng cần phân biệt ba hành vi.

### 6.1. Auto-sync

Auto-sync cho phép controller tự áp desired state khi phát hiện revision nguồn thay đổi hoặc khi policy cho phép. Nếu Git đã được revert về v2, auto-sync có thể tự triển khai v2 mà không cần lệnh sync thủ công.

Nếu Git vẫn là v3, auto-sync có thể đưa v3 trở lại sau khi người vận hành patch live state về v2.

### 6.2. Self-heal

Self-heal là hành vi sửa drift trên live cluster để khớp với desired state. Đây là cơ chế thường khiến emergency patch trực tiếp bị ghi đè.

Tùy controller và cấu hình, self-heal có thể:

- Phát hiện field khác desired state.
- Đưa field về giá trị được khai báo.
- Re-apply resource hoặc phần resource được quản lý.
- Retry khi apply thất bại.

Không phải mọi field trong object đều nhất thiết bị quản lý hoặc self-heal; cần xem diff, ignore rule và ownership.

### 6.3. Prune

Prune xử lý resource được GitOps quản lý nhưng không còn nằm trong desired source. Nếu bật prune, controller có thể xóa resource tracked đã bị loại khỏi source.

Trong emergency response, cần cẩn thận với việc xóa/di chuyển manifest: một resource bị bỏ khỏi Git có thể bị prune khi sync. Prune không đồng nghĩa controller sẽ xóa mọi object thủ công trong cluster; hành vi phụ thuộc tracking/ownership và policy của controller.

### 6.4. Sync policy và retry

Sync có thể bị giới hạn bởi:

- Manual sync hoặc approval.
- Sync window.
- Health check.
- Retry/backoff.
- Resource hook/wave.
- Permission/RBAC.
- Admission policy.
- Source repository/registry outage.

Vì vậy, “Git đã revert” chưa có nghĩa live cluster đã phục hồi. Cần theo dõi trạng thái sync, revision đang áp dụng và health sau apply.

## 7. Phân biệt thao tác khẩn cấp và thay đổi bền vững

Trong incident, có thể cần sửa live cluster ngay để giảm tác động. Thao tác này có thể hợp lý, nhưng cần biết nó là tạm thời hay trở thành trạng thái mong muốn mới.

### 7.1. Emergency patch trực tiếp

Ví dụ:

~~~bash
kubectl patch deployment checkout-api -n production --type=merge -p '{"spec":{"template":{"spec":{"containers":[{"name":"api","image":"registry.example.com/checkout-api:v2"}]}}}}'
~~~

Lệnh minh họa thay image trong live Deployment. Với GitOps, thay đổi có thể bị reconcile ngược nếu desired source vẫn chứa v3. Ngoài ra, patch merge trên danh sách container có thể có semantics khác theo schema; trong thực tế nên dùng manifest/patch được kiểm tra và xác nhận diff trước khi apply.

### 7.2. Thay đổi bền vững qua source of truth

Nếu quyết định giữ v2:

1. Xác định commit/manifest/Helm values chứa v3.
2. Tạo revert commit hoặc cập nhật desired values về v2.
3. Review diff và xác nhận đúng môi trường.
4. Kiểm tra artifact/config/schema tương thích.
5. Merge theo quy trình incident/break-glass.
6. Để GitOps reconcile.
7. Xác minh revision đã áp dụng và workload khỏe.

Đây là cách giữ cluster và source of truth đồng nhất sau incident.

### 7.3. Khi cần giữ emergency patch tạm thời

Nếu chưa thể sửa source of truth ngay:

- Xác định controller nào có thể ghi đè patch.
- Tạm pause/suspend reconciliation đúng phạm vi nếu cơ chế hỗ trợ.
- Ghi lại patch, thời điểm, người thực hiện và lý do.
- Xác định owner và deadline cập nhật Git.
- Không pause toàn cluster nếu chỉ một application/resource bị ảnh hưởng.
- Sau khi source được cập nhật, resume/reconcile và xác minh.

Pause là biện pháp điều phối tạm thời, không phải cách hoàn tất rollback. Để trạng thái paused lâu có thể khiến drift tích lũy và làm mất bảo vệ tự động.

## 8. Quy trình xử lý emergency change có kiểm soát

### Bước 1 — Xác định phạm vi và trạng thái hiện tại

Thu thập:

- Kube context, cluster, namespace và application.
- GitOps application/Kustomization/HelmRelease liên quan.
- Desired source revision và live revision.
- Sync status, health status và drift diff.
- Các field cần thay đổi.
- Controller khác có thể quản lý cùng field.
- Blast radius và tác động tới dữ liệu.

Không chạy lệnh thay đổi trước khi chắc chắn đang thao tác đúng cluster và namespace.

### Bước 2 — Quyết định mục tiêu khẩn cấp

Ghi rõ:

- Cần khôi phục phiên bản/config cũ hay áp hotfix mới?
- Thay đổi là tạm thời hay bền vững?
- Cấu hình nào là trạng thái đích sau incident?
- Có cần pause controller trước khi patch không?
- Điều kiện nào để resume reconcile?
- Ai phê duyệt và ai theo dõi?

Không dùng “rollback” như một từ chung nếu chưa xác định image, config, routing, secret và schema nào sẽ thay đổi.

### Bước 3 — Bảo toàn bằng chứng

Lưu:

- Desired revision trước incident.
- Live manifest/diff trước patch.
- Lệnh hoặc patch đã thực hiện.
- Resource version và timestamp.
- Event, log, trace và metric liên quan.
- Người thực hiện và approval.

Không lưu raw secret trong bản chụp cấu hình hoặc ticket. Redact dữ liệu nhạy cảm trước khi lưu.

### Bước 4 — Thực hiện emergency operation

Nếu cần thay live state ngay, dùng thao tác tối thiểu và có thể kiểm chứng. Nếu controller sẽ ghi đè trong vài phút, pause/suspend đúng đối tượng theo runbook của nền tảng, hoặc cập nhật source of truth ngay nếu đã có quyết định.

Không thay đổi đồng thời nhiều resource không liên quan khi chưa hiểu dependency. Ưu tiên một thay đổi có phạm vi hẹp, xác minh tác dụng rồi mới tiếp tục.

### Bước 5 — Đồng bộ source of truth

- Nếu cần giữ cấu hình cũ: revert source về revision đã biết tốt.
- Nếu cần hotfix: commit hotfix và manifest tương ứng.
- Nếu cần tạm thời: ghi exception/temporary overlay có owner và expiry.
- Nếu quyết định không giữ patch: khôi phục desired source hiện tại và để controller áp lại.

Review diff cuối cùng trước khi cho controller sync.

### Bước 6 — Resume và reconcile

Khi desired state đã đúng:

1. Resume controller hoặc bật lại auto-sync theo policy.
2. Trigger reconcile/sync nếu cần.
3. Theo dõi controller apply và retry.
4. Kiểm tra resource status và managed fields nếu có conflict.
5. Kiểm tra Pod startup/readiness, service endpoint và routing.
6. Chạy smoke test qua đường truy cập thực tế.
7. Đối chiếu live state với source revision mong đợi.

### Bước 7 — Đóng incident và loại bỏ drift

- Xác nhận source revision đang áp dụng.
- Xác nhận không còn emergency patch chưa được ghi nhận.
- Kiểm tra controller không còn liên tục ghi đè field.
- Gỡ pause/suspend tạm thời.
- Xóa temporary overlay/exception sau khi hết hiệu lực.
- Ghi lại nguyên nhân và cải thiện quy trình để lần sau không cần thao tác ngoài source.

## 9. Tạm dừng và bật lại reconcile

Có trường hợp cần pause controller trong lúc incident để ngăn nó ghi đè emergency fix. Cách làm phụ thuộc công cụ.

### 9.1. Flux

Flux có cơ chế suspend/resume cho các reconciliation resource như Kustomization hoặc HelmRelease. Có thể dùng CLI tương ứng hoặc thay đổi field suspend theo quy trình quản trị.

Ví dụ lệnh minh họa:

~~~bash
flux get kustomizations -A
flux suspend kustomization checkout-api -n flux-system
# Thực hiện emergency operation và cập nhật source theo runbook
flux resume kustomization checkout-api -n flux-system
flux reconcile kustomization checkout-api -n flux-system
~~~

Tên resource và namespace phải khớp cluster. Suspend một Kustomization không nhất thiết dừng mọi controller hoặc mọi resource con; cần kiểm tra HelmRelease, source controller và operator liên quan.

### 9.2. Argo CD

Argo CD có sync policy và chế độ automated sync/self-heal có thể được quản lý theo Application. Trong incident, cần xác định auto-sync/self-heal có đang bật và application nào sẽ bị tác động nếu policy thay đổi.

Không tắt automated sync toàn bộ project/cluster khi chỉ một app cần emergency patch. Dùng cơ chế pause/disable sync đã được tổ chức chuẩn hóa, ghi lại policy trước/sau và bật lại sau khi source of truth đã được cập nhật.

### 9.3. Không pause mà quên resume

Mỗi lần suspend cần có:

- Lý do và incident/ticket ID.
- Phạm vi resource.
- Người sở hữu.
- Thời điểm bắt đầu.
- Deadline hoặc điều kiện resume.
- Desired revision cần áp sau resume.
- Bước kiểm tra sau reconcile.

Có thể tạo alert cho controller/application bị suspend lâu hơn ngưỡng. Pause không có owner hoặc không có expiry dễ trở thành drift kéo dài.

## 10. Xem diff trước khi reconcile

Trước khi cho controller áp trạng thái, cần biết chính xác thay đổi sẽ diễn ra.

### 10.1. Diff cần kiểm tra

- Image tag/digest.
- Replica count và autoscaling setting.
- Environment/config reference.
- Secret version/reference.
- Service, Ingress/Gateway và routing.
- Service account, RBAC và security context.
- Resource requests/limits.
- Probe và termination settings.
- PVC, storage và network policy.
- Custom resource/operator settings.
- Resource bị thêm, sửa hoặc prune.

Không chỉ xem một field image. Một revert commit có thể đồng thời đưa config, routing hoặc quyền truy cập về giá trị cũ.

### 10.2. Công cụ quan sát

Các lệnh sau chỉ đọc trạng thái:

~~~bash
kubectl get deployment checkout-api -n production -o yaml
kubectl describe deployment checkout-api -n production
kubectl get events -n production --sort-by=.lastTimestamp
kubectl get pods -n production -l app=checkout-api -o wide
~~~

Với GitOps tool, dùng lệnh get/status/diff tương ứng để xem source revision, sync status và diff. Ví dụ Argo CD có thể xem Application và app diff; Flux có thể xem Kustomization/HelmRelease status và reconcile condition.

Các lệnh diff phải chạy đúng context/namespace và không làm lộ secret. Một số công cụ hiển thị rendered manifest có thể chứa dữ liệu nhạy cảm nếu secret được render trực tiếp; chỉ lưu output đã redact.

### 10.3. Kiểm tra managed fields

Kubernetes có thể hiển thị field manager trong metadata managedFields. Đây là một tín hiệu giúp hiểu manager nào đã cập nhật field, đặc biệt khi dùng Server-Side Apply.

Tuy nhiên:

- managedFields không thay thế tài liệu ownership của hệ thống.
- Field ownership có thể thay đổi qua lần apply.
- Controller/operator có thể quản lý field khác nhau trên cùng resource.
- Conflict có thể xảy ra khi hai manager cùng áp một field.
- Không dùng force ownership mù quáng trong incident.

Nếu HPA quản lý replica count, GitOps không nên liên tục ép replicas về một số cố định. Nếu cert-manager quản lý Secret certificate, không để GitOps ghi đè nội dung do cert-manager phát hành.

## 11. Resource do nhiều controller quản lý

Một Kubernetes cluster thường có nhiều controller cùng hoạt động:

| Controller | Ví dụ phạm vi quản lý | Rủi ro khi reconcile |
|---|---|---|
| GitOps controller | Manifest/Helm/Kustomize được track | Revert field về desired source |
| HPA | Số replica theo metric | Xung đột nếu GitOps ép replicas |
| Operator | Custom resource và resource con | Recreate/update theo spec của CR |
| cert-manager | Certificate và Secret liên quan | Secret có thể được tái phát hành/ghi đè |
| External Secrets | Đồng bộ Secret từ secret manager | Giá trị Secret có thể quay về external source |
| Cloud controller | Load balancer, route, volume | Live patch có thể bị controller tái điều chỉnh |
| Admission webhook | Mutation/validation lúc create/update | Live object khác manifest ban đầu |

Trước khi chỉnh resource, xác định ai là owner thực sự của field. Nếu emergency patch sửa Secret do External Secrets quản lý, controller có thể đồng bộ giá trị cũ từ secret manager trở lại. Khi đó phải cập nhật secret manager source hoặc version reference, không chỉ patch Kubernetes Secret.

## 12. Prune, delete và phục hồi resource

Reconcile có thể tạo lại resource bị xóa thủ công nếu resource vẫn còn trong desired source và controller có quyền quản lý. Nhưng cần phân biệt ba trường hợp:

1. Resource bị xóa khỏi live cluster nhưng vẫn có trong Git: controller có thể tạo lại.
2. Resource bị xóa khỏi Git và prune được bật: controller có thể xóa resource tracked trên cluster.
3. Resource được tạo thủ công và không được controller track: không thể mặc định rằng GitOps sẽ quản lý hoặc xóa/tạo lại nó.

Prune có thể nguy hiểm nếu một emergency change xóa manifest của resource stateful như PVC, database object hoặc queue. Kiểm tra policy bảo vệ và finalizer trước khi sync.

### 12.1. Reconcile không phải backup/restore

Controller có thể tạo lại Deployment, Service hoặc ConfigMap theo manifest. Nó không khôi phục dữ liệu trong PVC/database đã mất, không đảo ngược migration và không tái tạo payment/event đã phát.

Với stateful resource, cần backup/restore hoặc recovery procedure riêng. Declarative manifest mô tả cấu hình tài nguyên; nó không chứa toàn bộ trạng thái dữ liệu.

## 13. Kiểm tra cấu hình cũ có còn an toàn không

Một manifest cũ có thể apply thành công nhưng không còn phù hợp với trạng thái hệ thống hiện tại.

Trước khi revert, xác minh:

- Image cũ còn trong registry và pull được.
- Config key cũ còn tồn tại.
- Secret/certificate cũ còn hợp lệ hoặc có phương án tương thích.
- Database schema vẫn backward-compatible.
- Event/queue payload mới không làm worker cũ crash.
- API contract và feature flag không gây side effect sai.
- CRD/API version vẫn được Kubernetes cluster hỗ trợ.
- IAM/RBAC và network policy cũ còn phù hợp.
- Persistent data có thể được phiên bản cũ đọc/ghi.
- Các resource phụ thuộc chưa bị xóa hoặc đổi tên.

Nếu cấu hình cũ không tương thích, đừng để reconcile tự áp một bản manifest cũ rồi kỳ vọng dịch vụ tự phục hồi. Có thể cần roll-forward, adapter, migration bù hoặc phục hồi dữ liệu.

## 14. Tình huống mẫu: emergency rollback bị reconcile ghi đè

**Bối cảnh:** checkout-api v3 gây lỗi payment. Người vận hành chạy lệnh đổi image live về v2. GitOps application đang bật auto-sync và self-heal; Git vẫn chứa v3.

### Diễn biến

1. Live cluster chuyển image từ v3 về v2.
2. Controller phát hiện live state lệch desired state.
3. Controller áp manifest v3 từ Git.
4. Pod v3 được tạo lại và lỗi payment quay trở lại.

### Cách xử lý

1. Giữ incident ở trạng thái active và xác nhận image/diff hiện tại.
2. Xác định Git revision vẫn chứa v3.
3. Chọn revision v2 đã biết tốt và xác minh schema/config tương thích.
4. Tạo revert commit hoặc cập nhật desired image/config về v2.
5. Review diff để bảo đảm chỉ thay đổi cần thiết.
6. Cho GitOps sync/reconcile.
7. Xác minh controller đã áp revision mới và live state là v2.
8. Chạy smoke test payment sandbox và theo dõi business metric.
9. Kiểm tra không còn controller khác ghi v3 trở lại.
10. Ghi lại timeline và đóng incident khi nghiệp vụ ổn định.

### Điều không được suy luận

- Không kết luận GitOps “tự rollback về v2” chỉ vì nó có self-heal.
- Không kết luận rollback hoàn tất chỉ vì Deployment image đã đổi.
- Không giả định database, secret hoặc routing đã trở về trạng thái tương thích.
- Không bỏ qua việc source of truth vẫn có thể chứa cấu hình gây lỗi.

## 15. Tình huống mẫu: reconcile khôi phục cấu hình cũ sau emergency patch

**Bối cảnh:** Git đã được revert về commit v2 và chứa image/config cũ đã biết tốt. Trong lúc xử lý incident, live cluster vẫn đang chạy v3 do thao tác trước đó.

### Điều kiện

- Application được GitOps controller track.
- Commit v2 là desired revision hiện tại.
- Controller đã được resume và có quyền apply.
- Image/config v2 còn tồn tại.
- Schema và dependency tương thích.

### Diễn biến mong đợi

1. Controller đọc commit v2.
2. So sánh live v3 với desired v2.
3. Tạo diff thể hiện image/config cần thay.
4. Áp v2 lên Deployment/ConfigMap/route thuộc phạm vi quản lý.
5. Kubelet rollout Pod mới.
6. Readiness và health gate xác nhận Pod phục vụ được.
7. Smoke test qua Gateway xác nhận đúng release.
8. Controller tiếp tục quan sát và không còn drift liên quan.

Trong trường hợp này, reconcile là cơ chế đưa cluster về trạng thái v2 đã được khai báo. Nếu Git không chứa v2 hoặc controller không quản lý resource, kết quả sẽ khác.

## 16. Runbook: đánh giá và phục hồi sau thao tác khẩn cấp

### Giai đoạn A — Quan sát trước khi thay đổi

1. Xác nhận cluster/context/namespace.
2. Xác định GitOps Application/Kustomization/HelmRelease.
3. Lấy desired revision và live state.
4. Xem sync status, health, diff và recent events.
5. Xác định field/resource thuộc controller nào.
6. Kiểm tra controller có auto-sync, self-heal và prune không.

### Giai đoạn B — Chọn trạng thái đích

1. Quyết định cần giữ emergency fix, quay về revision cũ hay roll-forward.
2. Xác minh artifact/config/schema compatibility.
3. Ghi release ID, commit và config version đích.
4. Xác định có cần pause controller để tránh ghi đè trong lúc xử lý.
5. Ghi owner, approval, thời hạn và điều kiện resume.

### Giai đoạn C — Cập nhật và reconcile

1. Thực hiện emergency patch tối thiểu nếu cần.
2. Cập nhật source of truth bằng revert/hotfix/temporary overlay.
3. Review diff và prune impact.
4. Resume controller.
5. Trigger sync/reconcile theo công cụ.
6. Theo dõi apply result và retry/conflict.

### Giai đoạn D — Xác minh

1. Desired revision đúng với quyết định.
2. Live resource khớp các field thuộc GitOps ownership.
3. Không có field bị HPA/operator ghi đè bất ngờ.
4. Pod Ready/Available và không restart bất thường.
5. Service/Ingress/Gateway route đúng.
6. Smoke test và business metric đạt.
7. Không có side effect/data inconsistency cần xử lý riêng.

### Giai đoạn E — Đóng incident

1. Bật lại mọi sync policy đã tạm dừng.
2. Gỡ temporary patch/overlay không còn cần.
3. Xác nhận không còn drift chưa giải thích.
4. Lưu commit, revision, diff, audit và người phê duyệt.
5. Cập nhật runbook/automation để lần sau thay đổi được thực hiện qua source of truth nhanh hơn.

## 17. Bài thực hành: kiểm chứng reconcile có khôi phục cấu hình cũ

**Bối cảnh:** Một ứng dụng checkout được quản lý bằng GitOps. Commit v10 triển khai image v2 và config payment legacy. Commit v11 nâng image v3 và bật payment mode mới. Sau rollout, payment error tăng. Operator dùng kubectl patch live Deployment về image v2 nhưng GitOps vẫn theo dõi commit v11.

### Nhiệm vụ

1. Vẽ desired state và live state trước khi patch.
2. Giải thích vì sao self-heal có thể đưa live state trở lại v3.
3. Xác định những resource/field thuộc GitOps, HPA, External Secrets và operator khác.
4. Tìm revision v10 và kiểm tra image/config artifacts còn tồn tại.
5. Xác minh database schema và payment contract có tương thích với v2 không.
6. Tạo revert commit hoặc cập nhật desired source về v10.
7. Xem diff trước sync và xác định resource có thể bị prune.
8. Thực hiện reconcile trong môi trường staging và ghi nhận controller condition.
9. Xác minh live state đã khớp desired revision v10.
10. Chạy health check, smoke test và payment sandbox.
11. Mô phỏng controller bị suspend; xác định vì sao Git đã revert nhưng cluster chưa đổi.
12. Mô phỏng HPA tiếp tục quản lý replica count; phân biệt field do HPA và GitOps sở hữu.
13. Mô phỏng External Secrets ghi lại secret cũ; cập nhật đúng nguồn secret manager.
14. Ghi runbook cho emergency patch, source update, resume và hậu kiểm.

### Ma trận tình huống

| Git desired state | Live state sau emergency op | Controller | Kết quả mong đợi |
|---|---|---|---|
| v2 | v3 | Active, resource tracked | Reconcile đưa live về v2 |
| v3 | v2 | Active, self-heal bật | Reconcile đưa live về v3 |
| v2 | v3 | Suspended | Live chưa tự đổi cho tới khi resume |
| v2 | v3 | Source không truy cập được | Chưa thể xác nhận sync thành công |
| v2 | v3 | Resource không được track | Không mặc định controller sẽ sửa |
| v2 | v3 | HPA sở hữu replicas | GitOps không nên ép replicas nếu ownership được tách đúng |
| v2 | v3 | Schema không tương thích v2 | Manifest có thể apply nhưng ứng dụng không phục hồi an toàn |
| v2 | v3 | Image v2 không còn trong registry | Apply có thể thành công nhưng Pod không pull được image |

### Câu hỏi tự kiểm tra

1. **Reconcile có tự chọn cấu hình cũ nhất không?**  
   *Không. Nó áp desired state hiện tại từ source of truth đã cấu hình.*

2. **Vì sao emergency patch có thể bị mất sau vài phút?**  
   *Controller phát hiện drift và self-heal về cấu hình vẫn được khai báo trong Git/Helm source.*

3. **Muốn giữ cấu hình cũ lâu dài phải làm gì?**  
   *Cập nhật source of truth bằng revert hoặc manifest/values cũ, sau đó reconcile và xác minh.*

4. **Pause controller có hoàn tất rollback không?**  
   *Không. Pause chỉ ngăn reconcile tạm thời; cần cập nhật desired state và resume.*

5. **Reconcile có khôi phục dữ liệu database đã bị migration phá hủy không?**  
   *Không. Dữ liệu và side effect cần backup/restore, migration bù hoặc compensation riêng.*

6. **Git đã revert nhưng live cluster chưa đổi, cần kiểm tra gì?**  
   *Controller có active không, source revision đã được nhận chưa, resource có được track không, sync có lỗi/RBAC conflict không và policy có chặn sync không.*

## 18. Checklist đánh giá khả năng phục hồi bằng reconcile

**Source of truth**

- [ ] Xác định đúng repository/branch/path/chart/OCI source.
- [ ] Biết revision chứa cấu hình cũ đã biết tốt.
- [ ] Effective config từ base/overlay/values được xác định.
- [ ] Image digest, config version và secret reference còn tồn tại.
- [ ] Có review/approval cho revert hoặc hotfix.

**Controller và ownership**

- [ ] Xác định controller đang quản lý resource.
- [ ] Kiểm tra auto-sync, self-heal, prune, retry và sync window.
- [ ] Biết trạng thái suspend/pause và cách resume.
- [ ] Xác định field do HPA/operator/cert-manager/External Secrets sở hữu.
- [ ] Không force field ownership khi chưa hiểu conflict.
- [ ] Có quyền source, registry và cluster để reconcile.

**Emergency operation**

- [ ] Có incident ID, owner, approval và thời điểm.
- [ ] Live patch được ghi lại và có thể đối chiếu.
- [ ] Pause chỉ áp dụng đúng phạm vi khi cần.
- [ ] Desired state sau incident được quyết định rõ.
- [ ] Diff và prune impact được review trước sync.
- [ ] Không để temporary patch hoặc pause vô thời hạn.

**Phục hồi và xác minh**

- [ ] Controller đã áp đúng source revision.
- [ ] Live state khớp các field thuộc GitOps ownership.
- [ ] Artifact cũ pull được và cấu hình tương thích.
- [ ] Database/event/secret/routing được kiểm tra riêng.
- [ ] Pod health, smoke test và business metric đạt.
- [ ] Không còn drift chưa giải thích.
- [ ] Audit và runbook được cập nhật.

**Kết luận:** reconcile có thể khôi phục cấu hình cũ sau thao tác khẩn cấp khi cấu hình cũ đã được đặt lại làm desired state trong source of truth và controller vẫn quản lý, truy cập, áp dụng được resource đó. Nếu Git vẫn khai báo cấu hình mới, self-heal có thể ghi đè emergency rollback và đưa lỗi trở lại. Vì vậy, hãy phân biệt live patch tạm thời với thay đổi bền vững qua Git/Helm, kiểm tra diff và ownership trước khi resume, rồi xác minh cả workload lẫn dữ liệu và side effect. Reconcile đưa tài nguyên khai báo về trạng thái mong muốn; nó không thay thế backup, data recovery hoặc quy trình xử lý nghiệp vụ ngoài cluster.
