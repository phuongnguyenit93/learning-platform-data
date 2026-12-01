# Đưa thay đổi xử lý sự cố trở lại nguồn cấu hình chuẩn

## 1. Vì sao hotfix trên cluster phải được đưa về Git?

Trong mô hình GitOps, Git chứa trạng thái mong muốn (desired state). Controller đọc cấu hình trong repository, so sánh với trạng thái thực tế trên cluster và liên tục đưa cluster về trạng thái đã khai báo. Vì vậy, một thay đổi khẩn cấp thực hiện trực tiếp bằng kubectl, dashboard cloud hoặc lệnh của nhà cung cấp thường chỉ thay đổi live state.

Nếu hotfix không được ghi lại vào repository, lần reconcile tiếp theo có thể ghi đè nó. Sự cố tưởng như đã khắc phục có thể tái diễn khi:

- Argo CD tự đồng bộ lại Application.
- Flux tiếp tục reconcile Kustomization hoặc HelmRelease.
- Một pipeline khác render và apply manifest từ nhánh Git cũ.
- Cluster được tạo lại hoặc workload được thay thế.
- Một nhóm vận hành khác chạy deployment từ nguồn cấu hình chưa có hotfix.

Ví dụ: trong incident, kỹ sư tăng timeout của orders API từ 2 giây lên 5 giây bằng lệnh chỉnh Deployment trực tiếp. Request lỗi giảm ngay. Nhưng repository vẫn khai báo 2 giây. Khi GitOps controller đồng bộ lại, Deployment trở về 2 giây và lỗi xuất hiện lần nữa.

Đưa thay đổi xử lý sự cố về nguồn cấu hình chuẩn nghĩa là biến quyết định đã áp dụng trong incident thành thay đổi khai báo có thể review, kiểm thử, audit và tái tạo. Live cluster cần hội tụ với cấu hình Git đã được phê duyệt.

## 2. Phân biệt desired state, live state và drift

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Desired state | Trạng thái được khai báo trong Git hoặc nguồn cấu hình chuẩn | Deployment có 4 replicas, timeout 5 giây |
| Live state | Trạng thái đang tồn tại trên cluster | Deployment thực tế đang có timeout 5 giây |
| Drift | Khác biệt giữa desired state và live state | Git khai báo 2 giây nhưng cluster đang chạy 5 giây |
| Reconciliation | Quá trình controller phát hiện và xử lý khác biệt | Argo CD/Flux cập nhật cluster theo Git |
| Hotfix | Thay đổi khẩn cấp để khôi phục dịch vụ | Tăng timeout, đổi route, scale tạm thời |
| Source of truth | Nguồn được tổ chức công nhận là nơi lưu cấu hình có thẩm quyền | Git repository, Helm values hoặc Kustomize overlay |

Không phải mọi khác biệt live state đều là drift cần sửa trong Git. HPA có thể thay đổi replica count theo tải; scheduler gán node; controller thêm metadata; Pod status và EndpointSlice thay đổi liên tục. Đây là trạng thái runtime hoặc trường do controller quản lý.

Mục tiêu là đưa **ý định cấu hình lâu dài** của hotfix về đúng nguồn sở hữu, không sao chép toàn bộ kết quả kubectl get thành manifest mới.

## 3. Khi nào thay đổi trực tiếp trên cluster là hợp lý?

Ưu tiên thay đổi qua Git khi pipeline và controller còn hoạt động bình thường. Thay đổi trực tiếp có thể cần thiết khi:

- Production đang mất khả năng phục vụ và thời gian chờ pipeline vượt incident budget.
- CI/CD hoặc Git hosting gặp sự cố.
- Cần giảm blast radius ngay, ví dụ scale down một workload lỗi hoặc chặn một route.
- Cần thao tác điều tra tạm thời được incident commander cho phép.
- Một thay đổi ngoài Git là bước break-glass đã được quy định trong runbook.

Break-glass là quyền khẩn cấp có kiểm soát. Người thực hiện cần ghi incident ID, người phê duyệt, cluster/namespace/resource, thời điểm, lệnh hoặc thao tác, giá trị trước/sau và lý do. Quyền này cần giới hạn theo RBAC, thời gian và phạm vi.

Sau khi dịch vụ ổn định, phải chuyển quyết định còn hiệu lực thành thay đổi Git. Nếu thao tác chỉ là biện pháp tạm thời, ghi rõ thời hạn, điều kiện gỡ bỏ và owner để tránh biến workaround thành cấu hình vĩnh viễn.

## 4. Quy trình incident-to-Git

Một quy trình an toàn có thể chia thành các bước:

1. **Stabilize:** khôi phục dịch vụ bằng thay đổi nhỏ nhất có thể và xác nhận tác động.
2. **Record:** ghi incident ID, thời điểm, resource, người thao tác, lệnh và giá trị trước/sau.
3. **Protect reconciliation:** xác định controller nào đang quản lý resource; nếu cần, tạm dừng auto-reconcile theo quy trình được phép.
4. **Capture delta:** lấy diff giữa live state và desired state, xác định phần thay đổi có chủ đích.
5. **Classify:** phân biệt cấu hình lâu dài, runtime fields, dữ liệu nhạy cảm và thay đổi do controller tạo.
6. **Codify:** sửa đúng file nguồn, chart values hoặc overlay sở hữu cấu hình.
7. **Validate:** render, lint, policy check, test và review diff.
8. **Merge and reconcile:** merge qua quy trình phê duyệt rồi cho controller đồng bộ.
9. **Verify:** xác nhận live state khớp desired state và dịch vụ vẫn khỏe.
10. **Close:** gỡ cơ chế tạm dừng, ghi audit/postmortem và cập nhật runbook.

~~~mermaid
flowchart TD
    A[Production incident] --> B[Stabilize service]
    B --> C[Record hotfix and owner]
    C --> D{GitOps có thể reconcile ngay?}
    D -->|Có nguy cơ ghi đè| E[Pause hoặc disable auto-reconcile có kiểm soát]
    D -->|Không| F[Capture live diff]
    E --> F
    F --> G[Classify intended config delta]
    G --> H[Update source in branch]
    H --> I[Render, validate, test, review]
    I --> J[Merge approved change]
    J --> K[Resume / sync controller]
    K --> L[Verify health and zero unintended drift]
    L --> M[Close incident and audit]
~~~

Không nên bỏ qua bước xác định owner của resource. Nếu Deployment được sinh từ HelmRelease, Kustomization hoặc Application khác, hãy sửa nguồn cấp cao nhất đang quản lý nó. Sửa manifest con có thể bị lần render kế tiếp ghi đè.

## 5. Ghi nhận hotfix ngay khi thực hiện

Trong incident, người vận hành thường tập trung khôi phục dịch vụ và có thể quên chính xác điều gì đã đổi. Hãy ghi lại thông tin tối thiểu:

| Trường | Nội dung cần ghi |
| --- | --- |
| Incident | ID, severity, thời điểm bắt đầu và người chỉ huy |
| Environment | Cluster, region, namespace, account/project |
| Resource | Kind, name, owner/controller và Git path dự kiến |
| Before/after | Giá trị trước và sau thay đổi |
| Action | Lệnh/API/dashboard action và identity thực hiện |
| Reason | Triệu chứng, giả thuyết và lý do chọn workaround |
| Scope | Một Pod, một workload, một region hay toàn fleet |
| Expiry | Khi nào cần đánh giá lại hoặc gỡ thay đổi tạm |
| Verification | Metric/log/test chứng minh dịch vụ đã phục hồi |

Ví dụ incident note:

~~~text
Incident: INC-2026-0412
Service: orders
Cluster/namespace: prod-hcm / commerce
Resource: Deployment/orders-api
Change: requestTimeout 2s -> 5s
Reason: downstream inventory latency spike caused request timeout
Applied by: on-call engineer, 10:42 UTC
Verification: 5xx fell from 8% to 0.7%, p95 returned below SLO
Git owner: environments/prod-hcm/orders/values.yaml
Follow-up: validate dependency timeout budget and codify before resume
~~~

Không ghi token, password, private key, cookie, raw secret hoặc dữ liệu khách hàng vào incident note, PR hay Git commit.

## 6. Capture live diff mà không sao chép runtime noise

### 6.1. Lấy trạng thái hiện tại

Có thể dùng kubectl để xem resource:

~~~bash
kubectl get deployment orders-api -n commerce -o yaml
kubectl diff -k environments/prod-hcm
kubectl get deployment orders-api -n commerce -o json
~~~

Các lệnh trên chỉ là ví dụ; đường dẫn Kustomize và tên resource phải khớp môi trường. kubectl get cho biết live object. kubectl diff so sánh cấu hình được render từ nguồn local với live object nếu manifest và context đúng. Kiểm tra current context/cluster trước mọi lệnh production.

### 6.2. Những trường không nên đưa vào Git từ live output

Thông thường không copy nguyên trạng các trường:

- status và các trạng thái do controller/kubelet cập nhật.
- metadata.creationTimestamp, resourceVersion, uid, generation.
- metadata.managedFields và các dấu vết server-side apply.
- Pod IP, nodeName, container runtime ID và restart count.
- ownerReferences hoặc annotation được controller sinh tự động, trừ khi chúng là cấu hình có chủ đích.
- token hoặc dữ liệu được mount vào Secret.

Một số annotation/label có ý nghĩa vận hành và phải được giữ nếu chúng thuộc desired state. Hãy hiểu nguồn gốc từng field trước khi bỏ hoặc commit.

### 6.3. Phân biệt cấu hình mong muốn và giá trị do controller điều khiển

Ví dụ Deployment có replicas = 6 trong live state nhưng HPA sở hữu scale target. Nếu commit replicas = 6 vào Git, controller hoặc apply process có thể cạnh tranh với HPA. Cần xác định field nào do HPA quản lý và cách GitOps controller xử lý field đó.

Tương tự, không ghi Pod count hiện tại vào Git chỉ vì thấy số replica tăng trong incident. Nếu cần thay đổi minReplicas/maxReplicas, sửa cấu hình HPA tại nguồn sở hữu.

### 6.4. Resource được sinh từ chart/operator

Nếu Deployment được tạo từ Helm chart hoặc custom operator:

- Xác định HelmRelease/Helm values hoặc custom resource gốc.
- Sửa values/CR field được hỗ trợ.
- Render lại chart hoặc để operator sinh resource.
- Tránh chỉnh Deployment con nếu lần reconcile sẽ render lại từ parent.

Sửa đúng tầng sở hữu giúp thay đổi tồn tại qua lần reconcile và upgrade sau này.

## 7. Phân loại thay đổi trước khi codify

| Nhóm thay đổi | Ví dụ | Cách đưa về source |
| --- | --- | --- |
| Durable application config | Timeout, feature flag mặc định, env var, resource request/limit | Sửa manifest/Helm values/Kustomize overlay |
| Routing/network policy | Ingress route, service weight, NetworkPolicy | Sửa chart hoặc manifest sở hữu route/policy |
| Scaling policy | HPA min/max, KEDA trigger, worker concurrency | Sửa resource scaling gốc |
| Image/version | Image tag hoặc digest | Sửa release values bằng immutable digest đã kiểm chứng |
| Runtime-only state | Pod IP, status, restart count, EndpointSlice | Không commit |
| Autoscaled value | Replica count do HPA điều chỉnh | Sửa HPA policy nếu cần; không chốt giá trị runtime |
| Secret material | Password, API token, private key | Cập nhật secret manager/external secret reference; không commit plaintext |
| Data-plane side effect | Database update, queue purge, cache invalidation | Tạo migration/runbook/audit riêng; Git manifest không hoàn tác side effect |
| Temporary workaround | Tắt feature trong 30 phút, chặn một route | Codify nếu còn hiệu lực; ghi expiry và kế hoạch gỡ |

Một thay đổi có thể thuộc nhiều nhóm. Ví dụ đổi image và tăng memory limit đều là desired config; tăng replica do HPA có thể chỉ là runtime response.

## 8. Đưa hotfix vào branch và sửa đúng nguồn

### 8.1. Bắt đầu từ revision đang được triển khai

Ghi lại Git commit/revision mà controller đang deploy. Tạo branch từ nhánh nguồn phù hợp và xác nhận không có commit mới hơn làm thay đổi cùng resource. Nếu repository đã tiến lên, cập nhật branch và giải quyết conflict có chủ đích.

Không tạo manifest mới từ toàn bộ live object rồi thay file cũ. Cách đó có thể làm mất template, anchors, values, policy hoặc biến môi trường của các workload khác.

### 8.2. Chỉnh đúng lớp cấu hình

Ví dụ repository tổ chức theo base và environment overlay:

~~~text
deploy/
  base/
    orders/
      deployment.yaml
      service.yaml
      kustomization.yaml
  overlays/
    staging/
      orders/
        kustomization.yaml
        patch.yaml
    prod-hcm/
      orders/
        kustomization.yaml
        patch.yaml
~~~

Nếu hotfix chỉ áp dụng cho prod-hcm, thay đổi overlay prod-hcm. Nếu đây là cấu hình chung đã được kiểm chứng cho mọi môi trường, cân nhắc sửa base và xác nhận tác động lên staging/production khác.

Với Helm, sửa values file hoặc chart template theo ownership của repo. Với ApplicationSet/Flux Kustomization, sửa generator/parent source nếu đó là nguồn khai báo thực sự.

### 8.3. Ưu tiên thay đổi nhỏ, có thể giải thích

Một PR tốt:

- Chỉ thay đổi field cần thiết để xử lý incident.
- Ghi lý do và bằng chứng.
- Có incident ID trong PR/commit.
- Nêu rõ thay đổi là lâu dài hay tạm thời.
- Ghi expiry/owner nếu là workaround.
- Có cách xác minh và cách rollback.

Không gộp refactor, đổi tên file hoặc nâng version không liên quan vào cùng hotfix PR. Thay đổi nhỏ giúp reviewer đánh giá blast radius và giảm nguy cơ xung đột.

### 8.4. Dùng image digest thay cho tag có thể thay đổi

Nếu hotfix là rollback image, ưu tiên digest bất biến đã xác minh thay vì tag như latest. Ghi rõ image registry, digest và provenance. Nếu dùng tag, đảm bảo quy trình pin/resolve tag nhất quán và controller không triển khai một image khác khi tag bị cập nhật.

## 9. Secret và dữ liệu nhạy cảm

Không lấy live Secret rồi commit nội dung YAML vào Git. Manifest Secret có thể chứa base64 nhưng base64 không phải mã hóa.

Nếu incident yêu cầu đổi credential:

1. Xoay credential trong secret manager hoặc hệ thống quản lý secret đã phê duyệt.
2. Cập nhật ExternalSecret, SecretStore, CSI reference hoặc cơ chế tham chiếu phù hợp.
3. Đưa version/reference mới vào Git.
4. Xác minh workload nhận được version mới và kết nối thành công.
5. Thu hồi credential cũ sau khi xác nhận mọi consumer đã chuyển.

Nếu credential đã bị lộ, coi đó là incident bảo mật độc lập: revoke/rotate ngay theo quy trình, giới hạn truy cập và lưu audit. Không chờ PR hoàn tất mới thu hồi secret bị compromise.

## 10. Validate trước khi merge

### 10.1. Render cấu hình

Với Kustomize:

~~~bash
kubectl kustomize environments/prod-hcm
~~~

Với Helm:

~~~bash
helm template orders ./charts/orders -f environments/prod-hcm/orders-values.yaml
~~~

Render phải dùng đúng phiên bản chart, plugin và values như pipeline. Kết quả render cần được kiểm tra để chắc rằng hotfix xuất hiện đúng resource, đúng namespace và đúng environment.

### 10.2. Kiểm tra cú pháp và policy

Chạy các kiểm tra mà repository quy định:

- YAML/schema validation.
- Kustomize/Helm render.
- Kubernetes schema và API version compatibility.
- Policy-as-code: security context, privilege, image registry, resource limits.
- Secret scanning và policy cấm plaintext secret.
- Unit/integration/smoke test phù hợp với thay đổi.
- Diff review để phát hiện resource bị xóa hoặc thay thế ngoài ý muốn.

Không xem lệnh render thành bằng chứng thay đổi an toàn. Cần đọc diff và hiểu ảnh hưởng lên live resource.

### 10.3. Server-side dry run và diff

Có thể kiểm tra manifest đã render với API server:

~~~bash
kubectl diff -f rendered-orders.yaml
kubectl apply --server-side --dry-run=server -f rendered-orders.yaml
~~~

Đây là kiểm tra bổ sung, không thay thế controller GitOps. Server-side dry-run có thể phát hiện schema/admission error nhưng không chứng minh rollout sẽ khỏe hoặc mọi controller sẽ xử lý field giống nhau.

### 10.4. Kiểm tra tác động

Trước merge, trả lời:

- Resource nào sẽ thay đổi?
- Có resource nào bị prune/delete không?
- Có thay đổi selector, immutable field hoặc service identity không?
- Có tác động tới HPA, PDB, autoscaler, service mesh hoặc ingress không?
- Có thay đổi schema/database cần thứ tự triển khai không?
- Stable capacity và rollback target còn sẵn sàng không?

## 11. Pull request, review và audit

PR nên cho reviewer thấy mối liên hệ giữa incident và desired-state change:

~~~text
Title: [INC-2026-0412] Persist orders API timeout hotfix

Context:
Inventory latency spike caused orders API requests to time out.
The emergency mitigation increased request timeout from 2s to 5s.

Change:
Persist the approved timeout in the prod-hcm orders overlay.

Validation:
- Rendered production overlay
- Reviewed live-vs-rendered diff
- Schema and policy checks passed
- Smoke test and 5xx/p95 verification passed

Risk and recovery:
- Confirm downstream timeout budget remains bounded
- Revert this overlay change if the mitigation causes resource exhaustion

Follow-up:
- Revisit inventory latency and timeout budget after incident
~~~

Yêu cầu review theo mức rủi ro. Production hotfix có thể dùng emergency approval path nhưng vẫn cần người chịu trách nhiệm, audit trail và hậu kiểm. Không dùng shared admin identity hoặc commit không xác định tác giả.

Sau merge, ghi commit SHA, PR URL/ID, reviewer, pipeline run và controller sync revision vào incident record.

## 12. Phối hợp với Argo CD

### 12.1. Argo CD quản lý Application

Argo CD so sánh desired manifests từ Git/Helm/Kustomize với live objects. Automated sync cho phép Argo CD tự apply thay đổi từ source. Self-heal cho phép controller sửa drift live ngay cả khi Git chưa đổi. Prune cho phép xóa resource không còn trong source nếu policy bật.

Điều đó có nghĩa hotfix trực tiếp trên cluster có thể bị self-heal ghi đè. Nếu source chưa có hotfix, cần hiểu sync policy và phối hợp để tránh race giữa thao tác incident và controller.

### 12.2. Tạm ngừng tự động đồng bộ có kiểm soát

Argo CD không dùng cùng cơ chế suspend của Flux Kustomization. Có thể tạm thời tắt automated sync policy của Application bằng quy trình vận hành đã được phê duyệt, hoặc dùng cơ chế quản trị rollout của tổ chức. Không chỉnh trực tiếp nhiều lớp Application/ApplicationSet mà không biết nguồn sinh chúng.

Ví dụ xem trạng thái:

~~~bash
argocd app get orders-prod
argocd app diff orders-prod
~~~

Việc tắt automated sync phải được ghi lại và có owner/time limit. Sau khi PR merge và source revision chứa hotfix, bật lại policy hoặc thực hiện sync theo runbook.

### 12.3. Sync sau khi Git đã chứa hotfix

Trước khi sync:

- Xác nhận Application đang trỏ đúng repository, path, target revision và destination.
- Xác nhận rendered desired state chứa hotfix.
- Đọc diff, đặc biệt các resource sẽ prune hoặc replace.
- Kiểm tra sync wave/hook và thứ tự phụ thuộc.
- Đảm bảo không có commit mới ghi đè thay đổi.

Sau sync, xác nhận Application Synced/Healthy, workload Ready và metric phục hồi. Trạng thái Synced chỉ nói desired/live được đồng bộ theo cách Argo CD so sánh; nó không tự chứng minh business behavior đúng.

### 12.4. Automated sync, self-heal và prune

Ba cài đặt này có tác động khác nhau:

- Automated sync: tự apply khi phát hiện revision Git mới cần sync.
- Self-heal: sửa drift do live change khi source chưa thay đổi.
- Prune: xóa resource live không còn được khai báo trong source khi sync.

Không tắt prune tùy tiện nếu việc giữ resource mồ côi gây rủi ro; cũng không bật prune trong hotfix mà chưa review resource deletion. Đánh giá policy thực tế trên Application và phiên bản Argo CD đang chạy.

## 13. Phối hợp với Flux

### 13.1. Kustomization và HelmRelease

Flux thường dùng source controller tải artifact từ Git/Helm repository, sau đó Kustomize controller hoặc Helm controller reconcile resource. Nếu live resource bị sửa trực tiếp, lần reconcile kế tiếp có thể đưa nó về cấu hình trong Git.

### 13.2. Suspend/resume có chủ đích

Flux hỗ trợ suspend và resume reconciliation cho Kustomization hoặc HelmRelease. Ví dụ:

~~~bash
flux get kustomizations -A
flux suspend kustomization orders-prod -n flux-system
flux resume kustomization orders-prod -n flux-system
~~~

Với HelmRelease, dùng lệnh suspend/resume tương ứng cho resource đó. Tên và namespace phải khớp cluster. Suspend chỉ nên dùng trong thời gian break-glass cần thiết; ghi owner, lý do và thời điểm resume.

### 13.3. Trình tự resume an toàn

1. Codify hotfix vào Git path mà Kustomization/HelmRelease thực sự theo dõi.
2. Kiểm tra source controller đã fetch revision chứa commit mới.
3. Render và review diff.
4. Resume reconciliation.
5. Theo dõi Kustomize/Helm controller status và workload health.
6. Xác nhận drift đã hết và không có resource ngoài ý muốn bị prune.

Nếu source chưa chứa hotfix khi resume, Flux có thể lập tức đưa live state về cấu hình cũ. Không resume chỉ vì incident đã được đánh dấu resolved.

## 14. Xử lý conflict và thay đổi song song

Trong incident, nhiều người có thể cùng sửa live resource hoặc repository. Trước khi merge:

- So sánh commit mà cluster đang chạy với HEAD mới nhất của branch đích.
- Kiểm tra PR khác có sửa cùng field/resource không.
- Rebase/merge branch và giải quyết conflict bằng cách hiểu ý định của từng thay đổi.
- Re-render toàn bộ environment sau khi resolve.
- Không force push hoặc reset branch dùng chung để xóa commit của người khác.
- Nếu hotfix đã lỗi thời vì một fix mới, cập nhật PR thay vì cố giữ nguyên patch cũ.

Nếu hai incident cùng sửa timeout, replica hoặc route, hãy hợp nhất thành một desired state có chủ sở hữu và lý do rõ ràng. Tránh hai controller/pipeline cùng sở hữu một resource.

## 15. Xác minh sau reconcile

Sau khi controller sync, kiểm tra nhiều lớp:

1. **Source:** commit SHA và rendered manifest đúng với PR đã duyệt.
2. **Controller:** Argo CD Synced/Healthy hoặc Flux Ready/Reconciled theo trạng thái resource.
3. **Kubernetes:** Deployment rollout complete, Pod Ready, restart không tăng bất thường.
4. **Traffic:** Service/Ingress/Gateway route đúng backend và endpoint.
5. **Application:** smoke test qua đường request thật.
6. **SLO:** error rate, p95/p99, throughput và saturation trở lại mức chấp nhận.
7. **Drift:** lần diff tiếp theo không còn hotfix ngoài Git hoặc khác biệt ngoài ý muốn.
8. **Audit:** incident record có PR, commit, sync revision và người phê duyệt.

Đừng dừng ở việc Pod Ready. Một Deployment có thể khỏe về mặt process nhưng route, dependency hoặc business behavior vẫn sai.

## 16. Rollback, roll-forward và thay đổi dữ liệu

### 16.1. Rollback cấu hình

Nếu hotfix gây tác dụng phụ, cách rollback chuẩn trong GitOps thường là tạo commit revert hoặc commit sửa cấu hình rồi để controller reconcile. Cách này giữ lịch sử và audit. Không chỉnh live state về giá trị cũ trong khi Git vẫn giữ giá trị mới, vì controller sẽ lại áp dụng desired state.

### 16.2. Khi revert không an toàn

Không phải mọi thay đổi đều có thể đảo ngược:

- Database migration có thể đã xóa hoặc biến đổi dữ liệu.
- Message đã phát có thể đã được consumer xử lý.
- Secret cũ có thể đã bị revoke.
- Client mới có thể đã ghi dữ liệu mà code cũ không đọc được.
- Traffic đã chuyển region hoặc external side effect đã xảy ra.

Trong các trường hợp này, có thể cần roll-forward bằng một commit sửa mới, compatibility window hoặc migration bù. Phải xác định data compatibility trước khi rollback ứng dụng.

### 16.3. Phân biệt rollback application và rollback data

Revert manifest không tự undo dữ liệu. Ghi rõ:

- Cấu hình/image nào được khôi phục?
- Database schema có tương thích code cũ không?
- Có cần backfill/compensation không?
- Queue consumer có cần pause hoặc replay không?
- Secret/certificate có thể dùng lại không?
- Có external side effect cần đối soát không?

Không đưa thao tác destructive data rollback vào cùng một bước sync cấu hình nếu chưa có phê duyệt và backup/restore plan.

## 17. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Hotfix live nhưng quên commit Git | Reconcile ghi đè, incident tái diễn | Incident-to-Git checklist và owner |
| Resume controller trước khi source cập nhật | Hotfix bị revert ngay | Chỉ resume sau khi commit được fetch/render |
| Copy nguyên kubectl get YAML | Commit status, UID, managedFields hoặc secret | Capture diff và lọc field theo ownership |
| Sửa resource con do Helm/operator sinh | Lần render sau xóa thay đổi | Sửa chart values hoặc custom resource gốc |
| Commit Secret plaintext/base64 | Lộ credential | Dùng secret manager và reference |
| Ghi replica count do HPA tạo ra | Git và autoscaler tranh quyền điều khiển | Sửa HPA/KEDA policy đúng owner |
| Merge patch không render/test | Sai namespace, schema hoặc resource deletion | Render, validate, inspect diff |
| Revert Git nhưng không xét dữ liệu | Code cũ không tương thích dữ liệu mới | Compatibility check và roll-forward plan |
| Tắt auto-sync nhưng quên bật lại | Drift tồn tại lâu, không còn reconciliation | Time limit, owner và resume verification |
| Không lưu incident ID/commit SHA | Mất audit và khó điều tra | Gắn incident, PR, commit và sync revision |

## 18. Runbook đưa emergency change về Git

### Trong incident

1. Xác định incident commander và người thực hiện hotfix.
2. Ghi cluster/context, namespace, resource và desired revision hiện tại.
3. Thực hiện thay đổi nhỏ nhất được phê duyệt.
4. Xác minh tác động bằng metric và smoke test.
5. Ghi before/after, action, timestamp, owner và expiry.
6. Kiểm tra auto-sync/self-heal hoặc Flux reconcile có thể ghi đè live fix không.

### Sau khi ổn định

1. Xác định nguồn cấu hình gốc và đúng Git path.
2. Capture live-vs-desired diff.
3. Loại runtime fields, managed fields và secret material.
4. Chuyển thay đổi durable vào branch/PR.
5. Render, validate, review và ghi incident ID.
6. Merge, xác nhận controller đã fetch đúng revision.
7. Resume/sync theo quy trình của controller.
8. Kiểm tra health, SLO, route và drift.
9. Gỡ pause/override tạm, đóng audit và postmortem.

### Nếu controller đã ghi đè hotfix

1. Không lặp lại thao tác trực tiếp một cách mù quáng.
2. Xác định vì sao source chưa cập nhật hoặc self-heal đang hoạt động.
3. Nếu incident vẫn đang diễn ra, thực hiện lại mitigation theo break-glass policy.
4. Ưu tiên codify và merge thay đổi ngay khi có thể.
5. Chỉ tạm suspend/disable reconcile nếu có owner và kế hoạch resume rõ ràng.

## 19. Bài thực hành: đưa hotfix orders API trở lại GitOps

**Bối cảnh:** orders API trên Kubernetes production bị tăng 5xx vì inventory service phản hồi chậm. On-call đã tăng request timeout từ 2 giây lên 5 giây trực tiếp trên Deployment. Argo CD đang bật automated sync và self-heal. Repository vẫn khai báo 2 giây.

### Phần A – Xác định drift và owner

1. Xác định Argo CD Application đang quản lý Deployment.
2. Ghi revision Git đang được deploy và sync policy.
3. So sánh live Deployment với manifest/values đã render.
4. Xác định field timeout được khai báo ở file nào.
5. Phân biệt field do HPA/controller quản lý với field hotfix.

**Kết quả cần ghi:** incident record, owner map và diff tối thiểu.

### Phần B – Codify thay đổi

1. Tạo branch từ revision phù hợp.
2. Sửa đúng production overlay hoặc Helm values.
3. Không copy status, managedFields, UID hoặc Secret từ live YAML.
4. Ghi incident ID và lý do trong PR.
5. Render manifest, kiểm tra schema/policy và review diff.

**Kết quả cần ghi:** PR/commit chứa desired state tương ứng hotfix.

### Phần C – Reconcile có kiểm soát

1. Kiểm tra Argo CD có self-heal ghi đè live change hay không.
2. Nếu cần, tạm tắt automated sync theo quy trình và ghi owner/expiry.
3. Merge PR và xác nhận Application đọc đúng revision mới.
4. Sync/resume theo quy trình.
5. Xác nhận timeout vẫn là 5 giây sau lần reconcile tiếp theo.

**Kết quả cần ghi:** sync revision, Application health và live diff.

### Phần D – Xác minh và đóng incident

1. Chạy smoke test qua ingress/service.
2. Theo dõi 5xx, p95/p99 và inventory dependency.
3. Xác nhận không có drift ngoài ý muốn.
4. Bật lại automated sync nếu đã tạm tắt.
5. Ghi PR, commit SHA, sync result và quyết định follow-up về timeout budget.

**Tiêu chí hoàn thành:** người học giải thích được vì sao live hotfix bị GitOps ghi đè; tìm đúng source owner; chuyển đúng delta về Git; validate và review; reconcile mà không làm mất mitigation; và chứng minh live state hội tụ với desired state.

## 20. Checklist đưa incident change về source of truth

### Incident và ownership

- [ ] Có incident ID, owner, approver và thời điểm.
- [ ] Đã ghi giá trị trước/sau và lý do hotfix.
- [ ] Đã xác định GitOps controller và nguồn cấu hình sở hữu resource.
- [ ] Đã xác định hotfix lâu dài hay tạm thời, có expiry nếu cần.

### Capture và codify

- [ ] Đã so sánh live state với rendered desired state.
- [ ] Đã loại status, managedFields, UID, resourceVersion và runtime noise.
- [ ] Không commit Secret plaintext hoặc dữ liệu nhạy cảm.
- [ ] Đã sửa đúng base/overlay/Helm values/parent resource.
- [ ] Đã kiểm tra HPA/operator ownership và immutable fields.

### Validate và review

- [ ] Đã render bằng đúng chart/tool/version.
- [ ] Đã chạy schema, policy và secret scan.
- [ ] Đã đọc diff, kiểm tra prune/delete/replace.
- [ ] PR có incident ID, validation, risk và recovery plan.
- [ ] Có review/approval theo production policy.

### Reconcile và verify

- [ ] Source revision chứa hotfix trước khi resume/sync.
- [ ] Argo CD/Flux đang theo đúng repository/path/revision.
- [ ] Automated sync/self-heal/suspend state được quản lý có owner.
- [ ] Controller đã reconcile thành công.
- [ ] Workload, route, smoke test và SLO đều đạt.
- [ ] Live state không còn drift ngoài ý muốn.
- [ ] Pause/override tạm đã được gỡ và audit record đã cập nhật.

**Ghi nhớ:** hotfix khôi phục dịch vụ ở live cluster chỉ là bước xử lý incident. Muốn thay đổi tồn tại qua lần reconcile, restart hoặc tái tạo cluster, hãy đưa đúng phần desired-state delta về nguồn cấu hình chuẩn, review và validate qua Git, rồi mới để Argo CD/Flux đồng bộ. Không commit runtime noise hay secret; sau sync phải kiểm tra cả controller health, application behavior và drift.
