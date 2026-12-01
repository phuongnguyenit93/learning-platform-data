# Hiểu ownerReferences và chuỗi xóa khi ApplicationSet biến mất

## Mục tiêu và tình huống mở đầu

Một ApplicationSet bị xóa khỏi cluster. Vài giây sau, các Application con cũng biến mất và một số workload ở cluster đích bị dọn. Trong một trường hợp khác, parent đã mất nhưng Application vẫn còn, tiếp tục quản lý tài nguyên. Vì sao hai kết quả khác nhau?

Cần phân biệt hai cơ chế nối tiếp:

1. **Kubernetes garbage collection** sử dụng ownerReferences để xử lý quan hệ ApplicationSet → Application.
2. **Argo CD application controller** sử dụng resources finalizer của Application để xử lý tài nguyên mà Application quản lý.

Hai cơ chế này không phải một phép xóa đệ quy duy nhất. Chúng có policy, thời điểm, lỗi và chủ thể xử lý khác nhau.

Bài học thuộc phạm vi DEVOPS_ARGO_CD: dùng Git làm nguồn trạng thái mong muốn, phân phối Kubernetes bằng Argo CD và đối soát với cluster. Mục tiêu là dự đoán đúng tác động khi parent biến mất, giữ đúng thành phần cần giữ và kiểm chứng vòng đời thay vì chỉ nhìn một lệnh delete trả thành công.

Sau bài học, người học có thể:

- Đọc ownerReferences của Application theo đúng UID parent.
- Phân biệt nhãn, owner reference và finalizer.
- Giải thích foreground, background và orphan ở đúng tầng.
- Phân biệt giữ Application với giữ workload.
- Hiểu giới hạn của applicationsSync, preserveResourcesOnDeletion và prune.
- Thực hành ba kết quả xóa trên ConfigMap lab dùng một lần.
- Điều tra parent/child đang pending deletion mà không gỡ finalizer mù.
- Đánh giá rủi ro khi tạo lại parent cùng tên, mất kết nối cluster hoặc xóa namespace.

Các kết quả lab là kỳ vọng cần kiểm chứng trên phiên bản và cấu hình của người học. Bài không khẳng định đã thực hiện thao tác xóa trên một cluster cụ thể.

## 1. Đọc đúng chuỗi ownership

### 1.1. Quan hệ ApplicationSet → Application

Application do ApplicationSet controller tạo thường có owner reference tới parent:

~~~yaml
metadata:
  name: owner-demo-cascade
  namespace: argocd
  ownerReferences:
    - apiVersion: argoproj.io/v1alpha1
      kind: ApplicationSet
      name: owner-cascade
      uid: "<UID-parent-thuc-te>"
      controller: true
      blockOwnerDeletion: true
~~~

Đoạn trên minh họa hình dạng; không tự chép UID vào manifest để tạo quan hệ quản lý.

Các field cần hiểu:

| Field | Vai trò |
|---|---|
| apiVersion/kind | Loại owner |
| name | Tên owner để nhận diện |
| uid | Định danh duy nhất của object owner cụ thể |
| controller | Đánh dấu quan hệ owner đóng vai trò controller |
| blockOwnerDeletion | Tham gia điều kiện chặn xóa owner trong foreground theo cơ chế Kubernetes |

UID là quan trọng. Một ApplicationSet được xóa rồi tạo lại cùng tên có UID mới; tên giống nhau không làm nó tự trở thành chính object cũ.

Kubernetes dùng ownerReferences cho quan hệ owner/dependent và garbage collection, không dùng tên label để thay thế quan hệ này. [Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/).

### 1.2. Nhãn không phải owner reference

Một label như:

~~~yaml
app.kubernetes.io/part-of: owner-demo
~~~

giúp tìm và phân loại. Nó không tự khiến Kubernetes dọn object khi một ApplicationSet cùng tên bị xóa.

Ngược lại, bỏ label đó không tự ngăn GC nếu owner reference vẫn tồn tại. Khi kiểm kê child, dùng UID parent và ownerReferences, không chỉ selector nhãn.

### 1.3. Quan hệ Application → workload thường là cơ chế khác

Application có thể nằm ở namespace argocd, còn Deployment/ConfigMap ở namespace nghiệp vụ hoặc cluster remote. Kubernetes không cung cấp owner reference tùy ý xuyên namespace và xuyên cluster.

Argo CD theo dõi tài nguyên bằng cơ chế tracking của nó và thực hiện cleanup qua controller/finalizer. Không nên tưởng tượng mọi Deployment remote đều có ownerReference trực tiếp hợp lệ trỏ tới Application CR trong cluster quản trị.

Bên trong cluster đích, vẫn có các quan hệ Kubernetes riêng như Deployment → ReplicaSet → Pod. Khi Argo CD xóa Deployment, Kubernetes lại xử lý các dependent của Deployment theo cơ chế tương ứng.

## 2. Hai bộ điều khiển trong chuỗi xóa

~~~mermaid
flowchart TB
    A[DELETE ApplicationSet] --> B[Kubernetes GC xét ownerReferences]
    B --> C[Application nhận yêu cầu xóa nếu cascade phù hợp]
    C --> D{Application có resources finalizer?}
    D -->|Có| E[Argo CD dọn tài nguyên được quản lý]
    E --> F[Kubernetes và controller đích xử lý dependent/finalizer]
    F --> G[Argo CD hoàn tất cleanup và bỏ finalizer]
    G --> H[Application biến mất]
    D -->|Không| I[Application có thể bị xóa mà Argo CD không chạy cleanup này]
~~~

Sơ đồ mô tả trường hợp cơ bản. Những controller/finalizer bổ sung, policy giữ tài nguyên, lỗi kết nối và cấu hình theo phiên bản có thể làm chuỗi dừng hoặc thay đổi kết quả.

ApplicationSet controller duy trì các Application; Argo CD xử lý tài nguyên của từng Application. [ApplicationSet integration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/).

Không thể suy ra “parent mất thì mọi thứ đã sạch”. Parent có thể mất trước khi dependent và tài nguyên remote được xử lý xong.

## 3. Finalizer là điều kiện hoàn tất, không phải backup

### 3.1. Resources finalizer trên Application

Hai dạng thường gặp:

~~~yaml
metadata:
  finalizers:
    - resources-finalizer.argocd.argoproj.io
~~~

Hoặc:

~~~yaml
metadata:
  finalizers:
    - resources-finalizer.argocd.argoproj.io/background
~~~

Khi Application đang bị xóa và có finalizer tương ứng, application controller thực hiện việc xóa tài nguyên do Application quản lý theo cơ chế đó. [Argo CD Application deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

Không tự gộp hai key vào cùng một ví dụ vận hành nếu chưa có lý do. Cần đọc giá trị live và ý nghĩa của release.

### 3.2. deletionTimestamp cho biết đã có yêu cầu xóa

Kubernetes đặt metadata.deletionTimestamp khi nhận yêu cầu xóa object có finalizer. Object có thể còn hiển thị trong trạng thái terminating cho tới khi các điều kiện được hoàn tất.

Finalizer là key mà controller nhận biết, không chứa sẵn mã cleanup. Nếu controller không chạy hoặc không thể hoàn tất việc dọn, object có thể còn pending. [Kubernetes finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

Một object đã được đánh dấu xóa không thể được “hủy delete” bằng cách sửa deletionTimestamp. Cũng không thể thêm tùy ý finalizer mới sau thời điểm đó. Đừng xóa rồi định thêm finalizer giữ lại sau khi quan sát thấy tác động ngoài ý định.

### 3.3. Không gỡ mọi finalizer để làm giao diện sạch

Bỏ finalizer có thể cho phép object biến mất trong khi cleanup chưa hoàn tất. Nếu có tài nguyên remote hoặc dữ liệu còn lại, chúng có thể mất chủ thể theo dõi.

Trước mọi quyết định gỡ, cần biết:

~~~text
Finalizer nào đang giữ object?
Controller nào chịu trách nhiệm?
Cleanup nào đã hoàn tất/chưa hoàn tất?
Tài nguyên và dữ liệu nào còn live?
Ai sẽ quản lý phần còn lại nếu object biến mất?
~~~

Không dùng metadata.finalizers: null như thao tác mặc định trong bài lab hoặc runbook sự cố.

## 4. Foreground, background và orphan ở tầng parent

### 4.1. Foreground

Khi xóa ApplicationSet theo foreground, Kubernetes giữ owner trong quá trình xử lý dependent theo cơ chế GC. Các dependent có blockOwnerDeletion và nằm trong tập GC biết tới có thể giữ owner chưa hoàn tất.

Nếu Application con còn finalizer chờ Argo CD dọn workload, parent có thể cũng còn pending theo quan hệ đó.

Không suy ra foreground bảo đảm một thứ tự tuyến tính chi tiết cho mọi tài nguyên remote. Nó là chính sách GC ở một tầng, phối hợp với các controller khác.

### 4.2. Background

Với background, owner có thể biến mất trước, rồi GC xử lý dependent trong nền. Finalizer riêng của owner, nếu có, vẫn có thể giữ nó chưa hoàn tất.

Parent không còn trong API chưa chứng minh Application hoặc workload remote đã mất. Cần kiểm tra từng tầng theo danh sách đã chụp trước.

### 4.3. Orphan

Khi xóa parent với orphan, mục tiêu là để lại dependent thay vì cascade xóa chúng. Với lab cơ bản:

~~~bash
kubectl --context platform-lab -n argocd delete applicationset owner-orphan --cascade=orphan
~~~

Sau khi cơ chế hoàn tất, Application con có thể còn và owner reference tới parent đó được xử lý theo orphan policy.

Nhưng resources finalizer trên child không tự bị bỏ chỉ vì parent bị orphan. Nếu sau đó xóa child có finalizer, workload vẫn có thể bị dọn.

Application con cũng vẫn là Application của Argo CD. Auto-sync, manual sync và các tác động workload khác không tự dừng khi parent không còn.

Kubernetes mô tả foreground, background và orphan với các điều kiện riêng; cần đọc theo version cluster. [Garbage collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/).

## 5. Không nhầm propagation của hai tầng

Có thể có:

~~~text
ApplicationSet → Application:
  Kubernetes propagation policy của yêu cầu xóa parent.

Application → tài nguyên workload:
  Resources finalizer và hành vi deletion của Argo CD.

Deployment → ReplicaSet/Pod:
  Kubernetes GC ở cluster đích.
~~~

Ví dụ:

- Parent bị orphan nên Application còn.
- Application vẫn có resources finalizer.
- Một tuần sau, Application bị xóa cascade.
- Workload được Argo CD dọn.

Kết quả này hoàn toàn phù hợp dù thao tác xóa parent ban đầu là orphan.

Tương tự, gọi:

~~~bash
kubectl delete application owner-demo-orphan --cascade=orphan
~~~

không tự gỡ resources finalizer của Argo CD. Kubernetes orphan ở yêu cầu xóa Application không phải lựa chọn vô hiệu hóa cleanup do finalizer yêu cầu.

Nếu mục tiêu là xóa Application nhưng giữ workload, cần dùng cơ chế non-cascade của Argo CD hoặc quy trình finalizer được review đúng, không suy từ cờ cùng tên ở công cụ khác.

## 6. Bốn cơ chế giữ/xóa cần phân biệt

| Cơ chế | Tác động chính | Không tự bảo đảm |
|---|---|---|
| Xóa parent với orphan | Giữ Application dependent theo GC | Dừng sync hoặc bỏ finalizer child |
| applicationsSync: create-update/create-only | Hạn chế thao tác controller đối với tập child theo policy | Chặn mọi GC khi parent bị xóa |
| preserveResourcesOnDeletion | Điều khiển việc thêm resources finalizer theo cơ chế ApplicationSet | Giữ Application, backup dữ liệu hoặc mọi đường xóa |
| automated.prune của child | Xóa tài nguyên không còn trong source khi sync | Quyết định cascade cleanup khi Application bị xóa |

### 6.1. Preserve được kiểm chứng ở child live

Ví dụ:

~~~yaml
spec:
  syncPolicy:
    preserveResourcesOnDeletion: true
~~~

Field này nằm ở ApplicationSet.spec.syncPolicy. Nó khác với template.spec.syncPolicy của Application con.

Tài liệu mô tả preserve true ngăn resources finalizer được thêm theo cơ chế đó. Với child đã tồn tại, controller policy, template finalizer và phiên bản có thể ảnh hưởng việc reconcile. Luôn đọc child live trước khi kết luận đã giữ workload.

Không chỉ nhìn một commit mới đổi preserve sang true rồi xóa parent ngay.

### 6.2. Policy ngăn delete không thay mọi GC

ApplicationSet policy có thể ngăn controller xóa những Application không còn được sinh. Nhưng khi parent bị xóa, Kubernetes owner reference là một đường khác.

Tài liệu có quy trình dùng finalizer trên parent cùng chính sách delete phù hợp và background để controller xử lý ownership trước khi parent mất; foreground có giới hạn riêng. Đây là thiết kế cần chuẩn bị và thử nghiệm trước, không phải lý do gắn finalizer vào mọi parent một cách máy móc. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Nếu mục tiêu là giữ child qua một lần bỏ parent có chủ đích, explicit orphan và kiểm kê sau thao tác thường là lựa chọn dễ giải thích trong lab cơ bản.

### 6.3. Finalizer trên parent khác finalizer trên child

Cùng chuỗi resources-finalizer có thể xuất hiện ở loại tài nguyên khác nhau theo tính năng của release. Phải xem object kind và controller chịu trách nhiệm.

Một số cấu hình deletion order hoặc controller policy cần parent finalizer để điều phối trước khi parent biến mất. Không gỡ finalizer parent dựa vào giả định nó có cùng công việc với Application finalizer.

Khi dùng Progressive Syncs hoặc deletion order đặc biệt, đọc tài liệu và ca kiểm tra riêng của release. Bài lab dưới đây dùng cấu hình đơn giản, không dựa vào các tính năng đó.

## 7. Kiểm kê trước khi parent biến mất

### 7.1. Chụp danh tính parent

~~~bash
kubectl --context platform-lab -n argocd get applicationset owner-cascade -o yaml
~~~

Ghi namespace, name, UID, finalizers, deletionTimestamp, policy và nguồn Git đang quản lý parent.

Nếu một Application quản trị đang tự đồng bộ parent từ Git, xóa live có thể khiến parent được tạo lại. Cần xử lý đúng nguồn trước khi thực hiện một lần bỏ parent có chủ đích.

### 7.2. Chụp child theo UID

Nhãn giúp tìm nhanh, nhưng dùng UID để xác định child chính xác. Ví dụ Bash và jq:

~~~bash
PARENT_UID=$(kubectl --context platform-lab -n argocd get applicationset owner-cascade -o jsonpath='{.metadata.uid}')

kubectl --context platform-lab -n argocd get applications -o json | jq --arg uid "$PARENT_UID" '
  .items[]
  | select(any(.metadata.ownerReferences[]?; .uid == $uid and .kind == "ApplicationSet"))
  | {
      name: .metadata.name,
      namespace: .metadata.namespace,
      ownerReferences: .metadata.ownerReferences,
      finalizers: .metadata.finalizers,
      deletionTimestamp: .metadata.deletionTimestamp,
      destination: .spec.destination,
      syncPolicy: .spec.syncPolicy
    }
'
~~~

Chỉ tiếp tục khi lệnh lấy UID thành công và UID không rỗng. Trong script vận hành, xử lý lỗi và lưu snapshot đầy đủ ở nơi được bảo vệ.

Khi parent đã mất, không còn lấy UID từ API được. Đây là lý do cần giữ snapshot trước thao tác, gồm danh sách child và tài nguyên liên quan.

### 7.3. Chụp workload và dữ liệu

Đối với mỗi child:

~~~text
Cluster và namespace đích:
Tài nguyên được Argo CD tracking:
Tài nguyên do controller khác sinh:
Namespace có được Application quản lý không:
PVC/PV, reclaim/retention và backup:
Tài nguyên ngoài cluster:
Delete/retention option đặc biệt:
Tình trạng kết nối cluster:
~~~

Không chỉ chụp Deployment. Xóa namespace hoặc PVC có thể có tác động dữ liệu vượt ra ngoài những gì một ConfigMap lab thể hiện.

## 8. Lab ba kết quả xóa trên ConfigMap dùng một lần

### 8.1. Chuẩn bị

Dùng cluster lab không có dữ liệu thật, Argo CD/ApplicationSet controller hoạt động và hai context:

~~~text
Kubernetes: platform-lab
Argo CD: lab
Namespace điều khiển: argocd
~~~

Chuẩn bị một repository thật với `demo/config/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: owner-canary
data:
  purpose: applicationset-deletion-lab
~~~

Không ghi namespace trong source.

Tạo trước ba namespace dùng một lần:

~~~bash
kubectl --context platform-lab create namespace asg-cascade

kubectl --context platform-lab create namespace asg-orphan

kubectl --context platform-lab create namespace asg-preserve
~~~

Nếu tên đã tồn tại, xác minh owner và nội dung trước; không xóa namespace cũ để bắt đầu lại.

AppProject owner-lab cần cho phép repository, cluster lab, ba namespace và loại ConfigMap. Không bật quyền Namespace hoặc namespace quản trị cho lab.

Parent lab không được một hệ thống khác tự tạo lại trong lúc thử. Controller policy cần được xác nhận; các ca giả định delete/update phù hợp và không có finalizer/logic parent đặc biệt ngoài điều đã kiểm tra.

### 8.2. Manifest ca cascade

Lưu owner-cascade.yaml:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: owner-cascade
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - caseName: cascade
            targetNamespace: asg-cascade
  syncPolicy:
    preserveResourcesOnDeletion: false
  template:
    metadata:
      name: 'owner-demo-{{.caseName}}'
      labels:
        app.kubernetes.io/part-of: owner-demo
        lab.example.com/case: '{{.caseName}}'
    spec:
      project: owner-lab
      source:
        repoURL: https://github.com/example/owner-lab.git
        targetRevision: main
        path: demo/config
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.targetNamespace}}'
~~~

Thay URL bằng repository thật ở source và project.

Tạo hai bản sao cho ca khác, chỉ điều chỉnh các giá trị đã liệt kê:

| File | Parent name | caseName | targetNamespace | Preserve |
|---|---|---|---|---|
| owner-cascade.yaml | owner-cascade | cascade | asg-cascade | false |
| owner-orphan.yaml | owner-orphan | orphan | asg-orphan | false |
| owner-preserve.yaml | owner-preserve | preserve | asg-preserve | true |

Ba child có tên owner-demo-cascade, owner-demo-orphan và owner-demo-preserve.

Chưa bật auto-sync để kiểm soát bước triển khai. Trong lab, mỗi namespace chỉ có ConfigMap dùng một lần của ca tương ứng.

### 8.3. Tạo và sync cả ba ca

Áp dụng từng parent đã kiểm tra rồi đọc các child:

~~~bash
kubectl --context platform-lab apply -f owner-cascade.yaml

kubectl --context platform-lab apply -f owner-orphan.yaml

kubectl --context platform-lab apply -f owner-preserve.yaml

kubectl --context platform-lab -n argocd get applications -l app.kubernetes.io/part-of=owner-demo -o yaml
~~~

Xác nhận owner UID và finalizer:

~~~text
owner-demo-cascade:
  Có owner reference đúng parent.
  Có resources finalizer theo cấu hình lab.

owner-demo-orphan:
  Có owner reference đúng parent.
  Có resources finalizer theo cấu hình lab.

owner-demo-preserve:
  Có owner reference đúng parent.
  Không có resources finalizer từ cơ chế preserve của lab.
~~~

Nếu live khác kỳ vọng, dừng phần delete và điều tra. Không patch bỏ/thêm finalizer để ép kết quả mà không giải thích nguyên nhân.

Sync:

~~~bash
argocd app sync owner-demo-cascade --argocd-context lab

argocd app sync owner-demo-orphan --argocd-context lab

argocd app sync owner-demo-preserve --argocd-context lab
~~~

Kiểm tra ConfigMap trong đúng ba namespace trước khi bắt đầu xóa. Nếu ConfigMap chưa tồn tại, ca sau không đủ bằng chứng để nói nó đã được cleanup.

### 8.4. Ca A: xóa parent và cleanup workload

Chụp parent UID, child và ConfigMap trước. Sau đó:

~~~bash
kubectl --context platform-lab -n argocd delete applicationset owner-cascade --cascade=foreground --wait=false
~~~

Quan sát:

~~~bash
kubectl --context platform-lab -n argocd get applicationset owner-cascade -o yaml

kubectl --context platform-lab -n argocd get application owner-demo-cascade -o yaml

kubectl --context platform-lab -n asg-cascade get configmap owner-canary
~~~

Kỳ vọng theo cấu hình lab:

1. Parent nhận yêu cầu xóa.
2. Child được yêu cầu xóa qua quan hệ owner.
3. Application finalizer yêu cầu Argo CD dọn ConfigMap.
4. Child và parent hoàn tất xóa khi các điều kiện tương ứng đạt.
5. Namespace asg-cascade còn vì nó được tạo riêng, không thuộc source child.

Không dựa vào thứ tự hiển thị của ba lệnh đọc để suy một trình tự thời gian tuyệt đối; cơ chế xử lý bất đồng bộ. Ghi timestamps/events khi cần.

### 8.5. Ca B: orphan parent, giữ Application

Chụp trạng thái rồi:

~~~bash
kubectl --context platform-lab -n argocd delete applicationset owner-orphan --cascade=orphan
~~~

Kỳ vọng:

~~~text
Parent owner-orphan không còn sau khi xóa hoàn tất.
Application owner-demo-orphan còn.
Owner reference tới parent đã được xử lý theo orphan policy.
Resources finalizer của child vẫn cần được đọc và có thể còn.
ConfigMap owner-canary ở asg-orphan còn.
~~~

Đọc child và ConfigMap để chứng minh, không chỉ nhìn parent đã mất.

Nếu child từng auto-sync, nó vẫn có thể tiếp tục tác động workload theo policy. Trong lab auto-sync chưa bật; điều này giúp tách phép thử GC khỏi rollout.

Để tiếp tục chứng minh “xóa Application nhưng giữ workload”, parent đã không còn, có thể dùng đường non-cascade của Argo CD:

~~~bash
argocd app delete owner-demo-orphan --cascade=false --argocd-context lab
~~~

Xác nhận đúng mục tiêu trong prompt và đọc lại ConfigMap. Kỳ vọng Application mất còn ConfigMap ở lại theo thao tác này.

Không thay lệnh trên bằng kubectl delete application --cascade=orphan rồi coi hai lựa chọn cùng nghĩa đối với Argo resources finalizer.

### 8.6. Ca C: parent cascade nhưng workload được giữ

Với ca preserve đã được tạo mới và xác nhận child không có resources finalizer tương ứng:

~~~bash
kubectl --context platform-lab -n argocd delete applicationset owner-preserve --cascade=background --wait=false
~~~

Kỳ vọng sau khi hoàn tất:

~~~text
Parent owner-preserve mất.
Application owner-demo-preserve bị GC theo quan hệ owner.
ConfigMap owner-canary ở asg-preserve vẫn còn.
Namespace asg-preserve còn.
~~~

Đây là giữ workload, không phải giữ Application. ConfigMap còn lại không còn được child vừa xóa quản lý theo luồng đó.

Nếu có tài nguyên tự quản lý bởi controller khác, chúng vẫn có vòng đời riêng. Đừng suy từ ConfigMap rằng mọi PVC, cloud resource hoặc operator CR sẽ có kết quả giống hệt.

### 8.7. Dọn phần lab còn lại

Sau cả ba ca, kiểm kê:

- Parent/child nào còn.
- ConfigMap nào còn theo kết quả dự kiến.
- Namespace nào thuộc riêng lab.
- Có tài nguyên ngoài danh sách phát sinh không.

Xóa ConfigMap và namespace dùng một lần chỉ sau khi xác nhận đúng mục tiêu. Không xóa namespace argocd hoặc namespace dùng chung.

Nếu một ca không đạt kỳ vọng, giữ bằng chứng và điều tra trước khi dọn sạch; xóa hết sẽ làm mất dấu lỗi.

## 9. Cùng tên parent không có nghĩa cùng UID

### 9.1. Tạo lại parent không hủy yêu cầu xóa cũ

Khi parent cũ đã bị xóa và được tạo lại cùng tên, object mới có UID khác. Child có thể vẫn tham chiếu UID cũ hoặc đã nhận deletionTimestamp.

Không kỳ vọng việc apply lại cùng YAML sẽ làm yêu cầu xóa của child tự biến mất. Kubernetes không “resurrect” object đang pending deletion chỉ vì một owner mới cùng tên xuất hiện.

### 9.2. Có thể có một giai đoạn ownership phức tạp

Controller có thể cần xử lý tài nguyên cùng tên, orphan hoặc conflict theo phiên bản và tình trạng live. Không tự patch UID để nhận lại child mà chưa đánh giá:

~~~text
Child đang pending deletion không?
Owner reference cũ còn không?
Parent mới muốn sinh đúng child đó không?
Spec live có ngoại lệ cần giữ không?
Workload đã bị xóa một phần chưa?
Có writer khác quản lý child không?
~~~

Khôi phục sau xóa nhầm là một công việc điều tra, không chỉ một lệnh kubectl apply.

### 9.3. GitOps có thể tạo lại parent ngoài dự kiến

Nếu nguồn Git vẫn khai báo ApplicationSet và một Application quản trị self-heal, parent bị xóa live có thể được tạo lại. Có thể xuất hiện UID mới và tập child mới trong lúc tài nguyên cũ đang cleanup.

Trước thao tác bỏ parent có chủ đích, xử lý đúng nguồn quản lý và kế hoạch đồng bộ. Không dùng xóa lặp lại live để “thắng” controller.

## 10. Parent hoặc child bị kẹt pending deletion

### 10.1. Xác định tầng đang chờ

| Object còn lại | Điều cần đọc |
|---|---|
| ApplicationSet | deletionTimestamp, finalizer parent, dependent và delete policy |
| Application | resources finalizer, operation deletion, target cluster, resource còn lại |
| Workload | finalizer của loại tài nguyên, dependent, controller đích |
| Namespace | nội dung còn lại, namespace finalization, API không khả dụng |
| PVC/PV | protection, retention/reclaim và trạng thái sử dụng |

Không gọi mọi trường hợp “kẹt Argo CD”. Có thể Kubernetes đang chờ finalizer của một operator khác hoặc cluster đích không truy cập được.

### 10.2. Cluster đích không reachable

Application finalizer có thể cần truy cập cluster để dọn tài nguyên. Nếu kết nối, credential hoặc quyền đã mất, cleanup có thể không hoàn tất.

Không unregister cluster hoặc xóa Secret đăng ký để “giải phóng” Application. Hành vi một số nhánh xử lý invalid destination phụ thuộc phiên bản và có thể để tài nguyên tồn dư; đó không phải quy trình phục hồi an toàn chung.

Khôi phục đường quan sát/credential đúng hoặc lập kế hoạch cleanup có chủ sở hữu. Ghi rõ tài nguyên chưa được xác nhận đã xóa.

### 10.3. Finalizer của tài nguyên con

Một ConfigMap lab thường xóa đơn giản. Trong hệ thống thật, CR của operator, cloud resource hoặc PVC có thể giữ finalizer chờ việc khác.

Cần đọc controller chịu trách nhiệm và lỗi của nó. Gỡ finalizer ở Application có thể chỉ che object quản lý trong khi tài nguyên con còn lại.

Nếu một tài nguyên cần giữ có chủ đích, dùng chính sách retention đúng và kiểm chứng bằng inventory, không bỏ finalizer như phản xạ.

### 10.4. Thứ tự kiểm tra

Một trình tự điều tra:

1. Chụp các object và UID/deletionTimestamp.
2. Xác định owner reference và finalizer ở mỗi tầng.
3. Đối chiếu policy/controller version.
4. Kiểm tra kết nối, quyền và controller phụ trách.
5. Liệt kê chính xác tài nguyên còn lại.
6. Xác định cleanup cần hoàn tất hoặc retention được chấp thuận.
7. Chỉ xử lý finalizer theo quyết định có bằng chứng.
8. Đọc lại cả cluster quản trị và cluster đích.

Không dùng --force --grace-period=0 như lời giải chung cho chuỗi finalizer. Nó không tự thực thi công việc cleanup chưa làm.

## 11. Dữ liệu và namespace nằm ngoài ví dụ ConfigMap

### 11.1. Namespace có thể kéo theo tài nguyên không thuộc child

Nếu Application quản lý một Namespace và namespace bị xóa, Kubernetes dọn các tài nguyên trong đó theo cơ chế namespace. Một tài nguyên có lựa chọn giữ ở tầng Application vẫn cần được đánh giá trước đường xóa namespace.

Vì vậy, phải biết namespace được tạo riêng bởi nền tảng, bởi child hay bởi cơ chế CreateNamespace/metadata khác. Không suy ownership chỉ vì namespace có cùng tên Application.

### 11.2. PVC và PV cần quyết định riêng

PVC bị xóa có thể ảnh hưởng PV và storage bên ngoài theo reclaim policy. Giữ Application, giữ workload hoặc giữ PV là ba quyết định khác nhau.

Trước thao tác trên ứng dụng có dữ liệu:

~~~text
Có backup và kiểm thử restore phù hợp không?
PVC nào có thể bị xóa?
PV reclaim policy thực tế là gì?
StatefulSet retention ảnh hưởng gì?
Namespace deletion có chạm dữ liệu không?
Tài nguyên ngoài cluster do ai dọn?
~~~

Không áp dụng kết luận “preserve true nên dữ liệu an toàn” cho mọi hệ thống.

### 11.3. Tài nguyên còn lại cần owner mới

Nếu bỏ Application nhưng giữ workload, phải quyết định:

- Công cụ hoặc đội nào theo dõi drift.
- Ai cập nhật/xóa workload về sau.
- Credential và secret còn hiệu lực bao lâu.
- Cách gắn lại quản lý nếu cần.
- Những tài nguyên nào có chi phí hoặc dữ liệu cần giữ.

Orphan là một trạng thái vòng đời có chủ đích, không phải kết thúc mọi trách nhiệm vận hành.

## 12. Những hiểu nhầm cần tránh

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| Parent mất nghĩa mọi thứ đã sạch | Cleanup là bất đồng bộ, nhiều tầng |
| Bỏ label sẽ ngăn GC | GC dựa vào ownerReferences |
| Parent cùng tên là owner cũ | UID mới là object khác |
| Orphan parent bỏ luôn finalizer child | Hai cơ chế khác nhau |
| Tắt prune giữ workload khi Application xóa | Cascade finalizer là đường khác |
| Preserve true giữ Application | Nó liên quan cleanup workload theo cơ chế finalizer |
| Create-update chặn mọi xóa child | GC khi parent mất cần xét riêng |
| Background luôn làm object mất ngay | Finalizer riêng có thể giữ object |
| Foreground bảo đảm mọi thứ remote đã xóa theo thứ tự mong muốn | Chỉ có các bảo đảm theo từng cơ chế |
| Xóa owner reference là cách pause an toàn | Có thể đổi ownership/vòng đời ngoài ý định |
| Gỡ finalizer là cleanup | Có thể bỏ qua cleanup và để tài nguyên tồn dư |
| Xóa namespace là cách dọn app đơn giản | Có thể xóa cả tài nguyên và dữ liệu ngoài phạm vi app |

## 13. Báo cáo cho một lần bỏ ApplicationSet

~~~text
Mục tiêu:
  Giữ Application hay xóa Application?
  Giữ workload hay dọn workload?
  Giữ dữ liệu nào?

Parent:
  Namespace/name/UID:
  Nguồn khai báo:
  Finalizer:
  Delete policy và feature liên quan:

Child:
  Danh sách namespace/name/UID:
  Owner reference:
  Resources finalizer:
  Auto-sync/operation đang chạy:
  Cluster/destination:

Phương án:
  Propagation policy parent:
  Cách xử lý Application:
  Cách xử lý workload/namespace/data:
  Người sở hữu phần giữ lại:

Bằng chứng sau thao tác:
  Parent:
  Child:
  Workload:
  PVC/PV và tài nguyên ngoài:
  Blocker/pending cleanup:
~~~

Báo cáo phải cho phép người khác trả lời “cái gì được giữ và ai quản lý nó” mà không cần đoán từ một lệnh delete.

## 14. Câu hỏi tự kiểm tra

1. Kubernetes dùng label hay ownerReferences để xử lý dependent khi owner bị xóa?
2. Vì sao UID quan trọng hơn chỉ tên parent?
3. Application ở argocd có owner reference trực tiếp hợp lệ tới mọi workload remote không?
4. Resources finalizer trên Application yêu cầu controller nào làm việc gì?
5. Orphan parent có tự dừng auto-sync của child không?
6. Foreground và background ở tầng parent khác lựa chọn finalizer child thế nào?
7. Vì sao kubectl delete application --cascade=orphan không tự vô hiệu hóa Argo cleanup?
8. PreserveResourcesOnDeletion có giữ Application không?
9. Vì sao policy create-update chưa đủ để bỏ qua GC khi parent mất?
10. Có thể hủy deletionTimestamp bằng cách apply lại object cùng tên không?
11. Khi cluster mất kết nối, vì sao không nên xóa đăng ký cluster để giải phóng finalizer?
12. Trước khi gỡ finalizer cần biết những thông tin nào?
13. Namespace deletion có thể làm thay đổi quyết định giữ PVC như thế nào?
14. Sau orphan, ai phải chịu trách nhiệm workload còn lại?

Bài thực hành đạt mục tiêu khi người học dự đoán và chứng minh được ba kết quả: xóa parent kéo theo dọn workload, orphan giữ Application, và xóa Application nhưng giữ workload theo cấu hình được kiểm chứng.

## Tài liệu đối chiếu

Đối chiếu đúng phiên bản Argo CD/Kubernetes và policy live, đặc biệt khi dùng finalizer parent, deletion order hoặc tính năng quản lý Application nâng cao.

- [ApplicationSet deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/)
- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/)
- [Application deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/)
- [ApplicationSet controller integration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/)
- [Kubernetes Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/)
- [Kubernetes Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/)
- [Kubernetes Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/)
