# Xử lý auto-sync trước rollback từ lịch sử Argo CD và đồng bộ lại nguồn chuẩn

Rollback từ deployment history của Argo CD có thể giúp phục hồi tạm thời một phiên bản đã triển khai. Nhưng nếu nguồn desired vẫn yêu cầu phiên bản lỗi, việc bật lại automation có thể đưa lỗi trở lại. Vì vậy cần xử lý cả operation rollback lẫn nguồn điều khiển GitOps.

Quy trình quan trọng là: xác định bản tốt, giữ các tác nhân tự đồng bộ, tắt auto-sync có hiệu lực, rollback theo history ID đã kiểm tra, xác minh runtime, đưa nguồn chuẩn về trạng thái tốt rồi mới khôi phục automation.

Bài này tập trung vào rollback từ history của Argo CD. Đây không phải Helm release rollback, không phải `kubectl rollout undo` của một Deployment và không phải bản sao lưu đầy đủ của cluster hoặc dữ liệu.

## 1. Hai loại phục hồi khác nhau

| Cách | Thay đổi chính | Điều cần hiểu |
|---|---|---|
| Revert/cập nhật nguồn GitOps rồi sync | Desired state chuẩn được sửa trước | Thường giữ Git và live cùng hướng |
| Rollback từ Argo CD history | Khởi động operation dựa trên lần triển khai trước | Nguồn desired hiện tại chưa chắc đã thay |

Ví dụ:

~~~text
Git main đang yêu cầu B
Cluster đang chạy B và có lỗi

History rollback về A:
    live được phục hồi theo A
    Git main vẫn yêu cầu B

Nếu bật lại automation mà chưa sửa nguồn:
    hệ thống có thể đồng bộ về B
~~~

Nếu có thể sửa Git và đưa desired state tốt tới target đủ nhanh, không phải lúc nào cũng cần đi qua history rollback. Nhưng khi chọn history để phục hồi runtime trước, phần đồng bộ lại nguồn chuẩn là công việc bắt buộc của quy trình, không phải việc dọn dẹp tùy chọn.

## 2. Auto-sync phải được tắt có hiệu lực

Tài liệu Argo CD nêu rollback không thực hiện được khi automated sync đang bật. Trong server Argo CD `v3.6.0` được đối chiếu, API rollback kiểm tra `IsAutomatedSyncEnabled` và từ chối nếu đang bật. [Automated Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/), [rollback server v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/server/application/application.go).

### Tắt selfHeal chưa phải tắt auto-sync

Các trạng thái cần phân biệt:

~~~yaml
automated:
  selfHeal: false
~~~

Cấu hình này không tự tắt automated sync. Các thay đổi Git mới vẫn có thể được xử lý theo policy.

Ở phiên bản hỗ trợ field tương ứng:

~~~yaml
automated:
  enabled: false
  prune: false
  selfHeal: true
~~~

`enabled: false` tắt automated sync theo semantics được hỗ trợ, dù các flag còn lại vẫn có giá trị. Giá trị `enabled` để null/không đặt không được mặc định là tắt.

Một cách CLI phổ biến cho Application độc lập:

~~~bash
argocd app set payments-prod --sync-policy none
~~~

Sau đó phải đọc lại object live, không chỉ tin thông báo lệnh thành công. [app set](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/).

### Không dùng field chưa được CRD/controller hỗ trợ

Nếu muốn dùng `automated.enabled`, kiểm tra phiên bản và CRD trước. Không đưa field không được hỗ trợ rồi cho rằng đã tắt automation; field có thể không được xử lý như dự kiến. Một block `automated: {}` lại mang nghĩa khác với ý định “off”.

Trong runbook, ghi rõ phương pháp đã được thử trên release đang dùng và bằng chứng trạng thái sau thay đổi.

## 3. Tắt auto-sync của child chưa giữ mọi tác nhân

Một Application có thể được điều khiển bởi nhiều vòng:

~~~mermaid
flowchart TD
    G["Git / nguồn khai báo"] --> P["Root Application hoặc ApplicationSet"]
    P --> A["Application spec và sync policy"]
    R["RollingSync / pipeline / người dùng"] --> O["Sync operation"]
    A --> C["Application controller"]
    O --> C
    C --> W["Workload"]
~~~

Cần kiểm tra:

| Tác nhân | Nguy cơ trong lúc rollback |
|---|---|
| Auto-sync của chính Application | Server chặn rollback hoặc automation áp desired lỗi |
| ApplicationSet | Ghi lại child sync policy/source theo template |
| Root App of Apps | Sync lại child manifest và bật policy cũ |
| RollingSync | Có thể cấp sync operation dù child autosync đã bị tắt |
| Pipeline phát hành | Gửi operation hoặc thay desired revision |
| Người dùng khác | Sync, override hoặc thay config giữa sự cố |

Không coi `automated.enabled=false` là lệnh pause toàn hệ thống. Nó không tự thu hồi operation đã gửi và không cấm người có quyền sync.

### Application độc lập

Ghi lại policy, source/destination và operation. Tắt autosync, giữ pipeline/manual actions theo quy trình sự cố và xác nhận live state ổn định.

### ApplicationSet quản lý

Ưu tiên thay nguồn điều khiển để child giữ trạng thái cần thiết. Có thể cần chỉnh template/input hoặc một ngoại lệ có phạm vi rõ nếu chỉ giữ một Application. Những cơ chế ignore/preserve field phải được kiểm chứng theo semantics patch của release.

Đừng tắt trên child rồi để set ghi lại `automated` ngay sau đó. `applicationsSync: create-update` vẫn cho phép update và không phải policy đóng băng child.

Nếu có RollingSync, phải giữ scheduler operation riêng. Một bước maxUpdate bằng 0 không tự hủy operation đã pending hoặc chặn mọi manual sync. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### App of Apps quản lý

Sửa desired child manifest hoặc dùng quy trình tạm thời có kiểm soát ở parent. Dừng root autosync cũng không tự dừng child workload operation đã có. Đọc cả parent và child.

Nếu không giữ được các writer/scheduler đang cạnh tranh, không nên giả định history rollback sẽ tồn tại đủ lâu để phục hồi. Ưu tiên sửa nguồn chuẩn hoặc thiết lập lớp giữ đã được diễn tập.

## 4. Hiểu deployment history trước khi chọn ID

Xem history:

~~~bash
argocd app history payments-prod
~~~

History ID là định danh một lần triển khai trong history của **Application đó**. Nó không phải Git SHA, không phải số phiên bản image và không có ý nghĩa chung cho mọi Application.

Đọc nội dung liên quan:

~~~bash
argocd app get payments-prod -o json |
  jq '{
    uid: .metadata.uid,
    source: .spec.source,
    sources: .spec.sources,
    destination: .spec.destination,
    project: .spec.project,
    syncPolicy: .spec.syncPolicy,
    history: .status.history,
    operation: .operation,
    operationState: .status.operationState
  }'
~~~

Source/values trong Application/history có thể chứa thông tin nhạy cảm nếu hệ thống đưa chúng vào đó. Lưu evidence theo kênh được bảo vệ và tránh đăng nguyên object lên ticket công khai.

Chọn bản tốt bằng bằng chứng:

- Đã từng triển khai thành công chưa?
- Đúng môi trường và target hiện tại không?
- Source revision, chart/values và image artifact là gì?
- Bản đó có tương thích với dữ liệu/schema hiện tại không?
- Artifact và repository cũ còn truy cập được không?
- Có thay đổi destination/project/sync options sau lần triển khai đó không?

Không chọn “ID trước đó” một cách mù quáng. Lần trước có thể cũng lỗi hoặc chỉ là lần retry không đại diện bản tốt mong muốn.

### History không phải snapshot đầy đủ

Trong implementation `v3.6.0`, rollback tạo Sync operation với Source/Sources và Revision/Revisions được ghi trong history. Nó không sửa toàn bộ Application spec về một bản chụp cũ; sync options được lấy từ cấu hình hiện tại theo đường xử lý đó.

Đặc biệt, đừng mặc định history rollback phục hồi destination hoặc project trước đây. Nếu destination hiện tại đã đổi, phải kiểm tra cẩn thận đích operation sẽ dùng.

History cũng không chứa bản sao toàn bộ dữ liệu database, volume hoặc bytes của mọi image. Image tag/chart dependency mutable có thể khiến nội dung fetch lại khác trước dù revision/history còn tồn tại.

## 5. Điều kiện trước rollback

Trước operation:

| Nhóm | Kiểm tra |
|---|---|
| Phạm vi | Đúng Application, namespace quản lý, UID, target và môi trường |
| Quyền | Argo CD API action đúng và target authorization phù hợp |
| Tự động hóa | Autosync off có hiệu lực; các scheduler/writer khác đã được giữ |
| Operation | Không còn operation cạnh tranh chưa được xử lý |
| Lịch sử | History ID và Source(s)/Revision(s) đúng bản tốt |
| Tái lập | Git/chart/image/dependency còn và có thể fetch đúng |
| Tương thích | API/schema/admission/data phù hợp với bản cũ |
| Xóa resource | Hiểu tác động prune và resource chỉ có ở bản lỗi |
| Quan sát | Có bằng chứng runtime và điều kiện dịch vụ sau phục hồi |
| Nguồn chuẩn | Có kế hoạch đưa Git/root/set về trạng thái tốt |

Nếu Application đang deleting, cần xử lý vòng đời đó trước. Đừng coi rollback là cách hủy deletion timestamp hoặc thay thế việc điều tra finalizer.

### Quyền rollback có thể tùy release/cấu hình

Ở đường server `v3.6.0` được đối chiếu, kiểm tra quyền có thể dùng action sync hoặc action rollback riêng tùy cấu hình `server.rbac.rollback.enforce.enable`.

Do đó không khẳng định mọi hệ thống luôn chỉ cần một rule `applications, sync`. Kiểm tra policy hiệu lực và phiên bản, cùng quyền cập nhật sync policy nếu cần. Không mở wildcard chỉ để vượt lỗi permission.

### Operation đang chạy

Tắt autosync không tự hủy operation đã bắt đầu. Xem phase, revision và resource result. Nếu quy trình sự cố yêu cầu kết thúc operation, dùng cơ chế phù hợp và kiểm chứng.

~~~bash
argocd app terminate-op payments-prod
~~~

Đây là yêu cầu kết thúc operation, không phải rollback giao dịch. Resource hoặc Job đã được tạo và side effect ngoài cluster có thể vẫn cần xử lý riêng. [terminate-op](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/).

## 6. Preview phải dùng đúng đầu vào lịch sử

Một lệnh xem manifest theo revision có thể hữu ích:

~~~bash
argocd app manifests payments-prod --revision "<GOOD_REVISION>"
~~~

Nhưng revision này được render theo source configuration mà lệnh đang sử dụng. Nếu history có path, chart values, parameters hoặc Sources khác hiện tại, chỉ đổi một revision không tái tạo đầy đủ đầu vào history.

Đối chiếu Source/Sources trong entry đã chọn. Khi cần, render với bộ source/options lịch sử trong môi trường kiểm chứng phù hợp. Với multiple sources, phải xem toàn bộ vector revision và mapping source, không chỉ revision đầu tiên.

Có thể xem diff theo revision khi cấu hình source tương đương:

~~~bash
argocd app diff payments-prod --revision "<GOOD_REVISION>"
~~~

Đọc cả mã thoát và nội dung; mã báo có diff không đồng nghĩa lệnh không truy cập được nguồn. [app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

Trong CLI `v3.6.0` được đối chiếu, `app rollback` không có flag `--dry-run` dù API nội bộ có field liên quan. Không tự thêm flag không được CLI hỗ trợ hoặc coi preview là bằng chứng mọi tác động runtime chắc chắn sẽ thành công.

## 7. Thực hiện rollback theo history ID tường minh

Ví dụ:

~~~bash
argocd app rollback payments-prod <GOOD_HISTORY_ID> --timeout 180
~~~

Thay ID bằng entry thực đã kiểm chứng. CLI cũng có hành vi chọn phiên trước khi không truyền ID theo release, nhưng trong runbook sự cố nên chọn tường minh để tránh nhầm.

`--prune` cho phép xóa resource không còn trong desired của operation. Không bật như một phản xạ chỉ để “rollback sạch”.

~~~bash
argocd app rollback payments-prod <GOOD_HISTORY_ID> \
  --prune --timeout 180
~~~

Chỉ dùng biến thể prune sau khi biết resource nào sẽ bị xóa và đã chấp thuận tác động. Nếu không prune, resource chỉ có ở bản lỗi có thể còn lại; cần kiểm kê và xử lý riêng.

### Đây không phải Helm rollback hook

Argo CD render Helm và quản lý resource theo cơ chế Argo CD. History của Argo CD khác Helm release history.

Trong `v3.6.0` được đối chiếu, server rollback tạo Apply sync strategy; controller chuyển đường apply đó thành cấu hình skip sync hooks trong engine. Không giả định PreSync/migration hay hook rollback của Helm sẽ chạy như một workflow rollback nghiệp vụ.

Nếu phục hồi dữ liệu cần migration ngược hoặc tác vụ ngoài cluster, phải có kế hoạch riêng được kiểm chứng. [Rollback server](https://github.com/argoproj/argo-cd/blob/v3.6.0/server/application/application.go), [controller sync](https://github.com/argoproj/argo-cd/blob/v3.6.0/controller/sync.go), [sync engine](https://github.com/argoproj/argo-cd/blob/v3.6.0/gitops-engine/pkg/sync/sync_context.go).

## 8. Sau rollback: chờ operation và runtime, chưa vội chờ Synced

Khi nguồn chuẩn vẫn yêu cầu B nhưng rollback đã áp A:

~~~text
desired: B
live: A
auto-sync: off
sync status: có thể OutOfSync
runtime: có thể đã phục hồi đúng mục tiêu
~~~

Không coi OutOfSync này tự động là rollback thất bại. Ngược lại, không bấm Sync bình thường chỉ để làm nó xanh: operation đó có thể áp lại B.

Có thể chờ operation và health phù hợp:

~~~bash
argocd app wait payments-prod --operation --health --timeout 180
~~~

Chưa dùng `--sync` làm điều kiện hoàn tất ở giai đoạn desired vẫn khác live. Sau khi nguồn chuẩn được sửa, Synced mới là một gate phù hợp cho trạng thái hội tụ cuối.

Kiểm tra bằng chứng:

~~~bash
argocd app get payments-prod -o json |
  jq '{
    desired: .spec.source,
    desiredSources: .spec.sources,
    comparedRevision: .status.sync.revision,
    syncStatus: .status.sync.status,
    health: .status.health,
    operationPhase: .status.operationState.phase,
    operationResult: .status.operationState.syncResult
  }'
~~~

`status.sync.revision` là thông tin revision của quá trình so sánh, không phải ảnh chụp bytes đang chạy trên mọi Pod. Đối chiếu operation result rồi kiểm tra live resource, image/runtime và dịch vụ.

Một operation Succeeded không tự chứng minh dữ liệu hoặc nghiệp vụ đã phục hồi.

## 9. Đưa nguồn chuẩn về trạng thái tốt

Sau phục hồi tạm thời, thực hiện thay đổi GitOps có chủ đích:

- Revert commit gây lỗi hoặc sửa đúng các field release/config của môi trường.
- Với Application pin revision, cập nhật pin ở source quản lý Application.
- Với root/ApplicationSet, cập nhật template/input/child manifest tương ứng.
- Với multiple sources, đưa đầy đủ chart/values/dependency về bộ tốt.
- Giữ policy tạm thời off cho tới khi source live và nguồn điều khiển nhất quán.

Không cần force-push branch về commit cũ. Một commit khôi phục mới thường thể hiện rõ ý định và giữ lịch sử audit.

Ví dụ:

~~~text
R1: manifest tốt A
R2: manifest lỗi B
R3: commit khôi phục, manifest tương đương A

Operation history rollback đã áp R1.
Nguồn chuẩn sau xử lý là R3.
~~~

R3 không cần có cùng Git SHA với R1 để có cùng desired output. Mục tiêu là đúng nội dung và artifact được chấp thuận, không phải ép mọi chỉ báo hiển thị một SHA cũ.

Nếu dùng `git revert`, xem diff và các commit sau đó; revert một commit có thay đổi nhiều môi trường có thể ảnh hưởng ngoài phạm vi sự cố. Chỉ đưa phần khôi phục đã được đánh giá vào nguồn chuẩn.

## 10. Hội tụ lại rồi mới khôi phục automation

Sau khi thay đổi nguồn được merge/publish:

~~~bash
argocd app get payments-prod --refresh
argocd app diff payments-prod
~~~

Xác nhận source resolved đúng commit khôi phục và output tốt. Nếu artifact/values/options còn khác, giải quyết trước khi bật lại.

Có thể sync bình thường khi desired đã đúng:

~~~bash
argocd app sync payments-prod
argocd app wait payments-prod --sync --health --timeout 180
~~~

Một sync hội tụ có thể không đổi resource nếu rollback đã đưa live về cùng nội dung. Nó vẫn cần kiểm tra source, diff và trạng thái cuối.

Chỉ sau đó khôi phục policy đã được duyệt và các scheduler theo thứ tự rõ. Đọc lại child/root/set để bảo đảm không còn một nguồn cũ bật lại release lỗi.

Đừng bật autosync trước rồi mới chuẩn bị PR khôi phục. Khoảng trống đó có thể đủ để automation đưa B trở lại.

## 11. Lab: rollback history và khôi phục Git chuẩn

Lab dùng ConfigMap, không chứa dữ liệu quan trọng và không cần cố ý gây lỗi ứng dụng thật. “Bad” là giá trị nội dung quy ước để quan sát luồng; ConfigMap vẫn có thể làm Application Healthy dù nội dung nghiệp vụ sai.

### 11.1. Chuẩn bị

Cần:

- Một Argo CD lab, CLI/server/CRD tương thích.
- Application độc lập, không do root/set/RollingSync quản lý.
- Không có pipeline/manual actor cạnh tranh.
- Repo thử nghiệm có branch `main`.
- Namespace `rollback-lab`, project và quyền ConfigMap phù hợp.
- Deployment history được giữ; không dùng cấu hình tắt history.
- Không có ignoreDifferences che field thử nghiệm.
- Chỉ dùng resource lab cố định, chưa cần prune.

Repo:

~~~text
workload/
└── configmap.yaml
~~~

Nội dung tốt ban đầu:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: rollback-proof
data:
  release: "good-a"
~~~

Commit/push, ghi SHA R1.

### 11.2. Application có autosync

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: rollback-lab
  namespace: argocd
spec:
  project: rollback-lab
  revisionHistoryLimit: 10
  source:
    repoURL: https://github.com/example/rollback-lab-config.git
    targetRevision: main
    path: workload
  destination:
    server: https://kubernetes.default.svc
    namespace: rollback-lab
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
      allowEmpty: false
~~~

Thay repo trước apply. Lab giả định release hỗ trợ `automated.enabled` và đã được xác nhận. Ghi policy này để khôi phục đúng sau thực hành.

Sau khi Application sync R1, kiểm tra:

~~~bash
argocd app history rollback-lab

kubectl --context=target-lab -n rollback-lab \
  get configmap rollback-proof -o jsonpath='{.data.release}'
~~~

Kỳ vọng `good-a`. Ghi history ID của R1 từ kết quả thật, không giả định luôn bằng 0.

### 11.3. Tạo phiên bản B

Đổi Git:

~~~yaml
data:
  release: "bad-b"
~~~

Commit/push thành R2, đợi autosync thực sự áp. Kiểm tra ConfigMap là `bad-b` và có record phù hợp trong history.

Đây là một lần sync thành công về mặt kỹ thuật nhưng sai theo mục tiêu lab. Không tạo resource/image hỏng hoặc dữ liệu production để mô phỏng.

Nếu gọi history rollback lúc autosync còn bật, server release được đối chiếu sẽ từ chối. Quy trình chính không cần cố gọi lệnh sai để chứng minh điều kiện đó.

### 11.4. Tắt autosync và kiểm tra live

Với Application độc lập của lab:

~~~bash
argocd app set rollback-lab --sync-policy none

kubectl --context=argocd-lab -n argocd \
  get application rollback-lab -o json |
  jq '{
    automated: .spec.syncPolicy.automated,
    ownerReferences: .metadata.ownerReferences,
    operation: .operation,
    lastOperation: .status.operationState
  }'
~~~

Xác nhận automation của chính Application không còn bật, không có operation cạnh tranh và không có nguồn parent sẽ ghi lại policy. Git workload vẫn ở R2.

Nếu không đạt điều kiện, dừng bước rollback và giải quyết nguồn điều khiển thay vì thử liên tục.

### 11.5. Rollback về entry R1

Chọn đúng history ID R1:

~~~bash
argocd app history rollback-lab

argocd app rollback rollback-lab <GOOD_HISTORY_ID> --timeout 120

argocd app wait rollback-lab --operation --health --timeout 120
~~~

Không bật prune trong lab vì chỉ thay dữ liệu trên một ConfigMap cố định.

Kiểm tra:

~~~bash
kubectl --context=target-lab -n rollback-lab \
  get configmap rollback-proof -o jsonpath='{.data.release}'

argocd app get rollback-lab --refresh
~~~

Kỳ vọng live là `good-a`, trong khi source vẫn theo `main` đang chứa `bad-b`. Application có thể OutOfSync. Đó là trạng thái tạm được chủ đích tạo ra để thực hành nguồn chuẩn.

Không bấm Sync bình thường và không bật lại autosync tại đây.

### 11.6. Tạo commit khôi phục R3

Trong Git, khôi phục ConfigMap về `good-a` bằng revert phù hợp hoặc thay đổi được review. Commit/push thành R3.

Kiểm tra diff Git chỉ chứa mục tiêu phục hồi. Đừng sửa live ConfigMap thay cho commit.

Sau khi Argo CD đọc được R3:

~~~bash
argocd app get rollback-lab --refresh
argocd app diff rollback-lab

argocd app sync rollback-lab
argocd app wait rollback-lab --sync --health --timeout 120
~~~

Kỳ vọng desired và live đều là `good-a`. Revision nguồn có thể là R3, không phải R1; điều này đúng vì R3 là commit khôi phục mới.

### 11.7. Khôi phục policy sau khi desired đã tốt

Trên release lab hỗ trợ field, khôi phục đúng block đã ghi:

~~~bash
kubectl --context=argocd-lab -n argocd \
  patch application rollback-lab --type=merge \
  -p '{"spec":{"syncPolicy":{"automated":{"enabled":true,"prune":false,"selfHeal":true,"allowEmpty":false}}}}'
~~~

Trong hệ thống có nguồn khai báo quản lý Application, phải khôi phục ở nguồn đó và áp qua luồng phù hợp; lệnh patch chỉ dành cho Application độc lập đã xác nhận của lab.

Đọc lại policy, source và runtime:

~~~bash
argocd app get rollback-lab --refresh

kubectl --context=target-lab -n rollback-lab \
  get configmap rollback-proof -o jsonpath='{.data.release}'
~~~

Đợi qua các lần đối soát phù hợp và xác nhận `bad-b` không quay lại. Không coi một lần đọc ngay sau patch là đã thử được sự ổn định sau khôi phục automation.

### 11.8. Bảng bằng chứng

| Giai đoạn | Nguồn chuẩn | Live | Auto-sync | Ý nghĩa |
|---|---|---|---|---|
| Ban đầu | R1/good-a | good-a | Bật | Baseline tốt |
| Sau lỗi lab | R2/bad-b | bad-b | Bật | Desired lỗi đã áp |
| Giữ trước rollback | R2/bad-b | bad-b | Tắt | Không để autosync cạnh tranh |
| History rollback | R2/bad-b | good-a | Tắt | Phục hồi runtime tạm, có thể OutOfSync |
| Khôi phục nguồn | R3/good-a | good-a | Tắt | Desired/live cùng hướng |
| Kết thúc | R3/good-a | good-a | Bật theo policy | Hội tụ ổn định sau xử lý |

Lab đạt khi có đủ các bằng chứng này, không chỉ một operation rollback báo Succeeded.

## 12. ApplicationSet, RollingSync và root cần runbook riêng

Khi áp quy trình vào Application được sinh:

1. Tìm owner/tracking và nguồn quản lý policy/source.
2. Ghi scope tác động nếu sửa template dùng chung.
3. Giữ rollout scheduler/pipeline, không chỉ child autosync.
4. Áp thay đổi tạm thời có thể tồn tại qua nhiều lần reconcile.
5. Xác nhận child live không bị bật lại automation.
6. Rollback và xác minh runtime.
7. Cập nhật nguồn desired chuẩn của child.
8. Đóng ngoại lệ, khôi phục từng scheduler có kiểm chứng.

Một ngoại lệ ignore field giúp giữ live change không tự là approval hoặc ACL. Người có quyền thay set/root/input vẫn có thể thay cấu hình khác; cần quyền và audit phù hợp.

Không xóa ApplicationSet hoặc root để “ngừng controller” khi chưa hiểu owner reference, tracking và finalizer. Việc đó có thể kích hoạt xóa thay vì giữ Application.

Nếu chuyển cả template về revision tốt, đánh giá những child khác sẽ nhận thay đổi. Sự cố một môi trường không tự chấp thuận rollback mọi cluster.

## 13. Các giới hạn của history rollback

| Giới hạn | Hệ quả |
|---|---|
| History đã bị giới hạn/xóa | Có thể không còn entry cần chọn |
| Application tạo lại cùng tên | UID/history cũ không tự được khôi phục |
| Repo/chart/image cũ mất | Rollback có thể không render/pull được |
| Artifact mutable | Cùng reference chưa chắc cùng nội dung cũ |
| Source/options khác history | Chỉ xem một SHA chưa đủ để preview |
| Destination/project hiện tại khác | Không được coi history là full-spec snapshot |
| Sync options hiện tại có hành vi mạnh | Cần kiểm tra trước operation |
| Data/schema đã đổi | Workload cũ có thể không tương thích |
| Hooks không chạy như dự đoán | Kế hoạch migration phải được xác nhận riêng |
| Live còn resource từ B khi không prune | Cần kiểm kê, không mặc định đã sạch |
| Scheduler ngoài còn hoạt động | Có thể áp lại B dù child autosync đã off |

Với multiple sources, đọc cả sources/revisions được entry giữ. Không nói chung rằng mọi rollback đều chỉ có một Git SHA hoặc mọi phiên bản đều hỗ trợ cùng tập trường lịch sử.

Nếu history không đủ, dùng quy trình phục hồi desired source/manifest đã được kiểm chứng; không sửa tay `status.history` để tạo một entry giả.

## 14. Chẩn đoán nhanh

| Hiện tượng | Kiểm tra |
|---|---|
| Rollback báo autosync enabled | Policy live, enabled/null semantics, parent ghi lại |
| Đã off nhưng B vẫn được áp | RollingSync, pipeline, manual operation hoặc operation đang chạy |
| Permission denied | Action rollback/sync theo cấu hình, quyền update policy và project |
| Không tìm thấy history ID | Đúng app/namespace/UID, history limit và ID thực |
| Rollback thành công nhưng OutOfSync | Desired source có thể vẫn B; kiểm tra runtime trước |
| Bấm Sync rồi B quay lại | Git/source chưa được khôi phục |
| Git revert xong vẫn B | Argo đọc revision nào, override/values, parent pin hoặc cache |
| Source tốt nhưng còn object của B | Không prune hoặc resource lifecycle khác |
| Bật lại autosync rồi lỗi quay lại | Nguồn điều khiển cũ/override chưa được sửa |
| Pod cũ chạy nhưng dịch vụ lỗi | Schema, secret, dependency hoặc artifact khác |

Không giải quyết bằng cách tắt mọi diff hoặc mở ignore rule rộng để dashboard xanh. Trạng thái đúng cần được chứng minh bằng nguồn, operation và runtime.

## 15. Tiêu chí kết thúc xử lý

Một lần xử lý hoàn tất khi:

- Runtime đã đạt mục tiêu phục hồi và được kiểm chứng.
- Nguồn Git/root/set/promotion đã phản ánh trạng thái tốt được chọn.
- Application không còn phải giữ một sai lệch desired/live chưa được quản lý.
- Resource dư hoặc tác động prune đã được xử lý có chủ đích.
- Automation được khôi phục theo đúng policy và thứ tự.
- Không còn scheduler/writer áp release lỗi ngoài ý muốn.
- Ngoại lệ tạm thời được đóng hoặc có chủ sở hữu/thời hạn rõ.
- Hồ sơ ghi history ID, revision/artifact, target, thao tác, kết quả và giới hạn dữ liệu.
- Có cải tiến ngăn tái diễn ở nguồn hoặc gate phát hành.

Khi dọn lab, kiểm kê Application/resource và finalizer, dọn đúng namespace theo vòng đời đã chọn. Không xóa cluster registration hoặc namespace Argo CD để kết thúc bài thử.

## 16. Câu hỏi tự kiểm tra

1. Vì sao tắt selfHeal chưa đủ để gọi history rollback?
2. Auto-sync off có ngăn RollingSync hoặc pipeline gửi operation không?
3. History ID khác Git SHA và image version thế nào?
4. Vì sao history không phải snapshot toàn bộ Application spec/cluster?
5. Khi destination đã đổi, cần xác nhận gì trước rollback?
6. Vì sao không chờ Synced ngay sau rollback khi Git còn bản lỗi?
7. Một commit R3 khác SHA với R1 có thể là trạng thái phục hồi đúng không?
8. Vì sao không bật lại autosync trước khi sửa nguồn chuẩn?
9. Hooks/migration và dữ liệu cần kế hoạch riêng như thế nào?
10. Cần bằng chứng gì để kết luận B không quay lại sau khi automation được mở?

## Tài liệu tham khảo

- [Automated Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/): điều kiện autosync và rollback.
- [argocd app rollback](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_rollback/), [app history](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_history/): lịch sử và operation.
- [app set](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/), [app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/), [terminate-op](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/): điều khiển và kiểm tra Application.
- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/): nguồn quản lý child của ApplicationSet.
- [Cluster Bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/): quan hệ parent/child của App of Apps.
- [Rollback server v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/server/application/application.go), [CLI v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/cmd/argocd/commands/app.go): đối chiếu precondition, history source và flags.
- [Controller sync v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/controller/sync.go), [sync engine](https://github.com/argoproj/argo-cd/blob/v3.6.0/gitops-engine/pkg/sync/sync_context.go): đường apply/skip hooks của operation được đối chiếu.
