# Quản lý trường được bỏ qua và giới hạn sửa Application được sinh

## Mục tiêu và tình huống mở đầu

Một ApplicationSet quản lý nhiều Application. Nhóm vận hành muốn tạm giữ revision khác cho một ứng dụng, trong khi template vẫn quản lý project, destination và các cấu hình còn lại. Một công cụ khác cần ghi annotation chứa mã sự cố mà không bị controller xóa.

Nếu bỏ qua toàn bộ spec, hệ thống mất quá nhiều quyền kiểm soát từ khai báo. Nếu không có ngoại lệ, controller có thể ghi lại những thay đổi live cần thiết. Nếu cấp quyền update rộng chỉ vì muốn sửa một field, người dùng có thể sửa cả những field ngoài nhu cầu.

Bài học thuộc phạm vi DEVOPS_ARGO_CD: Git là nguồn trạng thái mong muốn, ApplicationSet sinh Application và Argo CD đối soát workload với Kubernetes. Mục tiêu là quản lý ngoại lệ có phạm vi rõ và giới hạn đúng chủ thể sửa, thay vì để nhiều công cụ tranh nhau cùng một field.

Sau bài học, người học có thể:

- Lập hợp đồng sở hữu field giữa template, generator, người vận hành và công cụ khác.
- Dùng ignoreApplicationDifferences với JSON Pointer hoặc JQ theo scope cụ thể.
- Dùng preservedFields cho metadata phù hợp.
- Đọc policy create/update/delete hiệu lực của controller.
- Hiểu giới hạn MergePatch khi ngoại lệ nằm trong list.
- Phân biệt cơ chế giữ field với RBAC/admission.
- Kiểm chứng ngoại lệ bằng ca canary/control và cập nhật không bị ignore.
- Đóng ngoại lệ và đưa trạng thái cuối về nguồn khai báo.

Các ví dụ và kết quả lab là kỳ vọng để kiểm chứng trên phiên bản của môi trường. Bài không khẳng định đã thực thi các lệnh trên cluster cụ thể.

## 1. Bắt đầu bằng hợp đồng sở hữu field

### 1.1. Một field nên có một chủ thể chịu trách nhiệm chính

Ví dụ:

| Field | Chủ thể chính | Có ngoại lệ? | Cách kết thúc |
|---|---|---|---|
| spec.project | Nền tảng qua template | Không cho nhóm tự sửa | Review thay đổi nền tảng |
| spec.destination | Nền tảng qua template/dữ liệu được duyệt | Theo quy trình di chuyển | Cập nhật nguồn |
| spec.source.targetRevision | Quy trình phát hành | Có thể cho một app lab/hotfix | Đưa revision cuối vào dữ liệu generator |
| Một annotation ticket | Công cụ vận hành | Được giữ theo key | Xóa ticket/đóng incident theo owner |
| spec.syncPolicy.automated.enabled | Chính sách triển khai | Có thể tạm pause theo scope | Khôi phục và xác nhận live |
| status | Controller tương ứng | Không là cấu hình người dùng | Không sửa như desired spec |

Bảng phải phản ánh hệ thống thật. Không chọn ignore chỉ vì một field thường xuyên xuất hiện trong diff; cần biết tại sao nó khác và ai sẽ chịu trách nhiệm giá trị live.

### 1.2. Có ba câu hỏi riêng

~~~text
1. Controller có ghi lại field khi reconcile không?
2. Chủ thể nào có quyền gửi thay đổi field?
3. Giá trị nào được phép và được audit như thế nào?
~~~

Ignore chủ yếu trả lời câu 1. RBAC và admission cùng quy trình Git trả lời những phần khác của câu 2 và 3.

Một field được controller giữ không tự có nghĩa mọi người được phép sửa. Một field không được ignore cũng không đủ bảo vệ nếu người có quyền sửa có thể gây tác động trước khi bị ghi lại.

## 2. Phân biệt các cơ chế dễ nhầm

| Cơ chế | Phạm vi |
|---|---|
| ApplicationSet.spec.ignoreApplicationDifferences | Khác biệt giữa Application mong muốn từ parent và Application live |
| ApplicationSet.spec.preservedFields | Những key annotation/label live cần được bảo toàn theo cơ chế tương ứng |
| ApplicationSet.spec.syncPolicy.applicationsSync | Loại thao tác ApplicationSet controller được thực hiện với child |
| Application.spec.ignoreDifferences | Khác biệt giữa manifest workload mong muốn và workload live |
| RespectIgnoreDifferences | Cách sync xử lý các phần ignore ở tầng workload |
| Argo CD RBAC/Kubernetes RBAC | Ai được gọi thao tác trên các resource/object |
| Admission | Nội dung yêu cầu có đáp ứng policy khi gửi tới Kubernetes không |

Cấu hình ignoreDifferences trong Application con không tự ngăn ApplicationSet ghi lại revision của chính Application đó. Ngược lại, ignoreApplicationDifferences không tự ngăn Argo CD sửa Deployment.

Tài liệu diff mô tả lớp workload; tài liệu ApplicationSet resource modification mô tả lớp child Application. [Diff customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/), [ApplicationSet modification control](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

## 3. IgnoreApplicationDifferences có scope cụ thể

### 3.1. Bỏ qua một field của một Application

~~~yaml
spec:
  ignoreApplicationDifferences:
    - name: fields-canary
      jsonPointers:
        - /spec/source/targetRevision
~~~

Rule nhắm Application tên fields-canary trong tập parent quản lý. Nó không phải một rule toàn cluster áp dụng cho mọi Application cùng tên ở mọi hệ thống.

Nếu bỏ name, rule có thể áp dụng cho toàn bộ Application được parent quản lý theo cơ chế phiên bản. Dùng scope hẹp khi nhu cầu chỉ thuộc một ứng dụng.

Rule không sửa giá trị live. Nó thay cách controller xử lý khác biệt tương ứng. Người hoặc công cụ được giao vẫn cần thực hiện cập nhật qua đường được phép.

### 3.2. JSON Pointer là đường dẫn trong JSON

Ví dụ:

~~~text
/spec/source/targetRevision
/spec/syncPolicy/automated/enabled
/metadata/annotations/ops.example.com~1ticket
~~~

Trong key annotation ops.example.com/ticket, dấu chéo bên trong key được viết ~1. Ký tự tilde được escape thành ~0 theo JSON Pointer.

Đừng viết:

~~~text
/metadata/annotations/ops.example.com/ticket
~~~

rồi kỳ vọng nó chọn cùng key. Đường đó mô tả cấu trúc token khác.

JSON Pointer dùng quy tắc của RFC 6901, không phải đường dẫn filesystem hay regex. [RFC 6901](https://www.rfc-editor.org/rfc/rfc6901).

### 3.3. Field tồn tại, bị xóa và parent object khác nhau

Bỏ qua /spec/syncPolicy/automated/enabled không đồng nghĩa bỏ qua mọi thay đổi của /spec/syncPolicy.

Nếu công cụ khác xóa cả automated object hoặc thêm một syncOption khác, rule hẹp có thể không bao phủ ý định đó. Cần kiểm tra cả trường hợp thêm/xóa cấu trúc cha, không chỉ đổi một boolean khi object đã có.

Đừng mở rộng ignore sang cả syncPolicy chỉ để mọi thao tác live “được giữ”. Những field như prune, retry và sync options có tác động riêng cần review.

### 3.4. Ignore không phải desired value

Một template main cùng rule ignore revision có thể cho phép live giữ hotfix. Preview vẫn có thể hiển thị main vì đó là đầu ra template.

Vì vậy, khi báo cáo cần có:

~~~text
Template mong muốn:
  main

Field được giao tạm cho live:
  targetRevision của fields-canary

Giá trị live được phép:
  hotfix-lab

Người sở hữu và thời hạn:
  Đã ghi nhận trong hồ sơ ngoại lệ
~~~

Nếu chỉ đọc Git, người vận hành chưa biết đầy đủ trạng thái ngoại lệ đang hoạt động.

## 4. Chọn field bằng JQ và giới hạn list

### 4.1. JQ cho cấu trúc cần điều kiện

Với multi-source Application:

~~~yaml
spec:
  sources:
    - repoURL: https://git.example.com/team/app.git
      path: chart
      targetRevision: main
    - repoURL: https://git.example.com/team/values.git
      ref: values
      targetRevision: main
~~~

Một rule có thể chọn revision của nguồn values:

~~~yaml
spec:
  ignoreApplicationDifferences:
    - name: fields-canary
      jqPathExpressions:
        - '.spec.sources[] | select(.ref == "values").targetRevision'
~~~

Điều kiện phải chọn đúng phần tử. Nếu nhiều source cùng có ref hoặc thuộc tính được dùng để chọn, rule có thể rộng hơn dự định.

Nếu chọn theo repoURL nhưng Application có nhiều source cùng repository, cần thêm điều kiện hoặc thiết kế định danh source rõ ràng. Không mặc định URL duy nhất trong mọi cấu hình.

### 4.2. JSON Pointer theo chỉ số list dễ đổi nghĩa

~~~text
/spec/sources/0/targetRevision
~~~

Đường này chọn phần tử ở vị trí 0, không phải một nguồn có danh tính nghiệp vụ cố định. Reorder sources có thể làm nó trỏ sang nguồn khác.

JQ có thể giúp chọn theo thuộc tính, nhưng không loại bỏ mọi giới hạn của cách patch list.

### 4.3. MergePatch có thể thay cả list

Tài liệu ApplicationSet mô tả cơ chế cập nhật dùng MergePatch, trong đó một thay đổi list có thể thay toàn bộ list. Vì vậy, dù một revision trong sources được ignore, một thay đổi không bị ignore trong cùng sources có thể kéo field đó về template.

Ví dụ:

~~~text
Live:
  app source revision = main
  values source revision = hotfix-values

Ignore:
  values source targetRevision

Parent cập nhật:
  app source path hoặc revision thay đổi

Kết quả cần kiểm chứng:
  Toàn bộ sources có thể bị thay.
  hotfix-values có thể không còn được giữ.
~~~

Đừng gọi rule đó là khóa bảo toàn độc lập cho từng phần tử. RFC 7396 mô tả cách JSON Merge Patch xử lý giá trị/list; Argo CD áp dụng thêm logic so sánh và ignore của nó, nên phải kiểm tra hành vi đúng phiên bản. [RFC 7396](https://www.rfc-editor.org/rfc/rfc7396).

### 4.4. Ca kiểm tra tối thiểu cho list

Cần có ba ca:

1. Chỉ field đang ignore thay đổi ở live.
2. Một field không bị ignore trong cùng phần tử thay đổi.
3. Một phần tử khác trong cùng list thay đổi hoặc list được reorder.

Nếu yêu cầu vận hành bắt buộc field phải giữ qua mọi cập nhật list mà release không bảo đảm, đổi thiết kế ownership hoặc quy trình. Không chỉ thêm nhiều biểu thức ignore rồi giả định vấn đề đã hết.

## 5. PreservedFields cho annotation và label

### 5.1. Cấu hình theo key metadata

~~~yaml
spec:
  preservedFields:
    annotations:
      - ops.example.com/ticket
    labels:
      - ops.example.com/maintenance
~~~

Các key ở đây là tên annotation/label nguyên vẹn, không dùng escape JSON Pointer.

Preserved fields phù hợp khi một công cụ vận hành quản lý metadata của Application, chẳng hạn ticket hoặc trạng thái điều phối, và ApplicationSet cần không ghi đè key đó trong quá trình reconcile.

Nó không phải cơ chế giữ một field spec bất kỳ. Đừng đưa /spec/source/targetRevision vào danh sách annotations rồi kỳ vọng cùng hiệu quả.

### 5.2. Không tự tạo giá trị

Khai báo preserved key không tự tạo annotation hoặc label đó. Nếu key chưa có, cần nguồn được giao ghi giá trị theo hợp đồng.

Với triển khai v3.6.0 được đối chiếu, controller lấy giá trị preserved đang có trên child và đưa vào metadata dùng để cập nhật. Vì vậy, một giá trị live đã tồn tại có thể được giữ ngay cả khi template có giá trị khác cùng key.

Nếu muốn template giành lại quyền sở hữu, cần đóng preserved rule và xác nhận live sau reconciliation. Chỉ sửa template cùng key có thể chưa đạt mục tiêu.

### 5.3. Cấu hình toàn cục cũng ảnh hưởng

Controller có thể có global preserved annotations/labels, cùng một số annotation được xử lý đặc biệt. Chỉ đọc preservedFields của một parent chưa đủ giải thích mọi key live được giữ.

Khi điều tra, kiểm kê cấu hình controller và release. Không dùng annotation refresh/notification đặc biệt làm ca đại diện cho mọi metadata.

### 5.4. Metadata có thể mang quyền

Một label maintenance có thể được hệ thống khác dùng để bỏ qua rollout, chọn cluster hoặc cấp ngoại lệ policy. Khi đó quyền sửa label là quyền có tác động thực tế.

Không coi annotation/label là an toàn chỉ vì nó không nằm trong spec. Cần bảo vệ những key có ý nghĩa quyền, vòng đời hoặc định tuyến.

## 6. Giới hạn sửa bằng policy của ApplicationSet

### 6.1. Policy điều khiển controller, không điều khiển người dùng

| Policy hiệu lực | Create child | Update child | Delete do thay đổi tập |
|---|---|---|---|
| sync | Có | Có | Có |
| create-only | Có | Không | Không |
| create-update | Có | Có | Không |
| create-delete | Có | Không | Có |

Một field applicationsSync trong parent chỉ có tác dụng theo cấu hình controller và cơ chế cho phép override của release. Nếu global policy đang được dùng mà override chưa bật, đừng mặc định field parent thắng.

Đọc policy hiệu lực trước khi dùng một ca “ignore hoạt động”. Nếu controller bị chặn mọi update, field live được giữ chưa chứng minh rule ignore đã đúng.

### 6.2. Create-only không phải pause toàn bộ hệ thống

Khi controller không update child:

- Các Application hiện có vẫn có thể đọc source.
- Auto-sync của child vẫn có thể hoạt động.
- Người có quyền vẫn có thể manual sync.
- Operation đã được chấp nhận vẫn cần đánh giá.
- Tạo mới hoặc xóa còn phụ thuộc policy được chọn.
- GC khi parent bị xóa là một đường vòng đời khác.

Vì vậy, không dùng create-only như một nút dừng workload mà không kiểm tra tầng Application.

### 6.3. Không dùng global policy cho một ngoại lệ nhỏ

Thay policy toàn controller có thể ảnh hưởng mọi ApplicationSet trong cài đặt. Nếu nhu cầu chỉ là giữ ticket hoặc tạm thay revision một child, chọn cơ chế phạm vi nhỏ phù hợp.

Ngược lại, một hệ thống muốn chỉ tạo Application ban đầu rồi giao quản lý cho chủ thể khác cần một thiết kế ownership rõ hơn một danh sách ignore ngày càng dài.

## 7. RBAC và admission mới giới hạn chủ thể sửa

### 7.1. Ignore không phải ACL theo field

Một rule ignore revision không tự nói “người này chỉ sửa được revision”. Người có applications update qua Argo CD API có thể được phép sửa nhiều phần cấu hình Application theo đường endpoint và ràng buộc liên quan.

RBAC theo resource/action/object không phải một whitelist JSON field. Cú pháp action update/* ở Argo CD còn có ý nghĩa liên quan managed resource theo cơ chế fine-grained RBAC; nó không phải cách viết JSON Pointer cho Application.spec.

Đối chiếu đúng bản Argo CD để hiểu quyền update, sync, override, delete và các action liên quan. [RBAC Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

### 7.2. Mô hình người dùng chỉ xem/sync

Một thiết kế ưu tiên Git có thể cấp quyền xem và sync theo phạm vi, giữ thay đổi spec qua PR được review.

Ví dụ policy minh họa:

~~~csv
p, role:team-a-operator, applications, get, team-a/*, allow
p, role:team-a-operator, applications, sync, team-a/*, allow
g, academy:team-a, role:team-a-operator
~~~

Đây không phải bộ RBAC hoàn chỉnh. Quyền hiệu lực còn có baseline, role khác, group, project role và cấu hình phiên bản. Việc không có dòng update trong đoạn ví dụ chưa chứng minh user thực tế bị từ chối update.

Sync cũng có thể gây thay đổi workload theo operation/configuration, gồm các tác động cần review. Không gọi role xem/sync là chỉ đọc.

### 7.3. Kubernetes direct write là một cửa khác

Nếu người dùng có kubeconfig cho phép patch Application CR trong namespace điều khiển, việc họ không có nút sửa UI chưa đóng đường sửa trực tiếp.

Kubernetes RBAC cũng thường giới hạn resource/verb/namespace, không phải mọi field nội dung. Khi cần cho một chủ thể sửa đúng một số field, cần thiết kế API trung gian hoặc admission phù hợp, cùng kiểm tra quyền thật.

### 7.4. Admission cần xét oldObject, object và writer

Một policy nội dung có thể kiểm tra rằng với nhóm chủ thể cụ thể, chỉ các field được giao thay đổi còn project/source/destination phải giữ nguyên hoặc thuộc allowlist.

Cần hiện thực chính xác trên schema, version và kiểu request của hệ thống. Controller cập nhật child và người dùng cập nhật child có thể có danh tính Kubernetes khác nhau; Argo CD API có thể gửi request theo service account máy chủ thay vì username người dùng ở lớp Kubernetes.

Vì vậy, không giả định admission luôn thấy tác giả Git hoặc user Argo CD trực tiếp. Không tin annotation “updated-by” do người viết tự đặt làm bằng chứng danh tính.

Policy còn cần binding/match để thực sự áp dụng. [Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/).

## 8. Lab: một ngoại lệ revision và một key metadata được bảo toàn

### 8.1. Chuẩn bị

Dùng Argo CD lab riêng, context Kubernetes platform-lab và Argo CD context lab. Các CR trong ví dụ ở namespace argocd.

Chuẩn bị:

- Repository thật thay URL example.
- Hai revision main và hotfix-lab cùng chứa demo/config với ConfigMap vô hại.
- AppProject field-lab cho phép source, cluster và hai namespace field-canary/field-control.
- Namespace đã được nền tảng tạo nếu chuyển sang sync workload.
- Controller cho phép update child.
- Không có global rule khác che các field thử.
- Không có child trùng tên từ parent khác.

Lab không bật auto-sync và không cần sync workload để kiểm tra quyền sở hữu field. Điều này giúp tránh revision thử gây tác động thực thi.

### 8.2. Parent mẫu

Lưu field-contract-lab.yaml:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: field-contract-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - member: canary
            targetNamespace: field-canary
          - member: control
            targetNamespace: field-control
  ignoreApplicationDifferences:
    - name: fields-canary
      jsonPointers:
        - /spec/source/targetRevision
  preservedFields:
    annotations:
      - ops.example.com/ticket
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'fields-{{.member}}'
      labels:
        app.kubernetes.io/part-of: field-contract-lab
      annotations:
        lab.example.com/template-generation: v1
    spec:
      project: field-lab
      source:
        repoURL: https://github.com/example/field-lab.git
        targetRevision: main
        path: demo/config
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.targetNamespace}}'
~~~

Project, source và destination của lab phải được chuẩn bị phù hợp. Không dùng một repository placeholder để kết luận lỗi source là lỗi ignore.

Rule revision chỉ nhắm canary. Preserved annotation là một lựa chọn metadata của parent, không có scope name trong cấu trúc preservedFields này; nếu chỉ muốn ngoại lệ cho một child, có thể chọn ignore metadata có name theo thiết kế.

### 8.3. Preview và áp dụng

~~~bash
argocd appset generate field-contract-lab.yaml --argocd-context lab -o yaml

kubectl --context platform-lab apply -f field-contract-lab.yaml

kubectl --context platform-lab -n argocd get applications -l app.kubernetes.io/part-of=field-contract-lab -o yaml
~~~

Kỳ vọng hai child fields-canary và fields-control cùng revision main. Annotation ticket chưa tự xuất hiện chỉ vì đã khai báo preservedFields.

Đọc owner reference để xác minh đúng parent. Preview mô tả Application được sinh, không tự hiển thị mọi ngoại lệ live đang được giữ.

### 8.4. Thay revision trên cả hai child

Trên Bash:

~~~bash
kubectl --context platform-lab -n argocd patch application fields-canary --type merge -p '{"spec":{"source":{"targetRevision":"hotfix-lab"}}}'

kubectl --context platform-lab -n argocd patch application fields-control --type merge -p '{"spec":{"source":{"targetRevision":"hotfix-lab"}}}'
~~~

Đây là thao tác với credential lab có quyền tương ứng, không phải đề xuất cấp update rộng cho người dùng production.

Đọc lại ngay để xác định request được nhận. Sau đó yêu cầu/quan sát reconciliation theo cơ chế phiên bản:

~~~bash
kubectl --context platform-lab -n argocd annotate applicationset field-contract-lab argocd.argoproj.io/application-set-refresh=true --overwrite
~~~

Kỳ vọng sau khi controller xử lý:

~~~text
fields-canary: hotfix-lab được giữ theo rule.
fields-control: trở lại main vì không có rule tương ứng.
~~~

Nếu cả hai đều giữ, kiểm tra policy update/global ignore/controller trước khi gọi ca thành công. Nếu cả hai đều về main, kiểm tra name, path, rule live và phiên bản.

### 8.5. Ghi annotation được preserved

~~~bash
kubectl --context platform-lab -n argocd annotate application fields-canary ops.example.com/ticket=INC-LAB-42 --overwrite
~~~

Đổi template-generation trong parent từ v1 sang v2, preview và áp dụng lại parent. Việc này tạo một thay đổi không bị ignore để kiểm tra controller vẫn cập nhật child.

Kỳ vọng:

| Child/field | Kết quả |
|---|---|
| fields-canary revision | Vẫn hotfix-lab theo ngoại lệ |
| fields-control revision | Main |
| template-generation cả hai child | V2 |
| ticket của canary | INC-LAB-42 được giữ |
| ticket của control | Không tự có nếu chưa được ghi |

Ca này mạnh hơn việc chỉ đọc child ngay sau annotate, vì đã có một thay đổi template buộc quan sát lại quá trình update.

### 8.6. Thử quyền sửa như một phép đo riêng

Với phiên Argo CD của thành viên chỉ được xem/sync theo thiết kế:

~~~bash
argocd account get-user-info --argocd-context team-a-member -o yaml

argocd account can-i update applications 'field-lab/fields-canary' --argocd-context team-a-member
~~~

Kỳ vọng deny chỉ khi quyền hiệu lực đã được cấu hình như vậy. Rule ignore không quyết định câu trả lời can-i.

Nếu mục tiêu cần chứng minh endpoint hoặc Kubernetes direct write, thực hiện phép thử lab riêng bằng đúng danh tính và policy. Không suy từ một lệnh can-i rằng mọi cửa ghi đã bị đóng.

### 8.7. Đóng ngoại lệ revision

Chọn một trạng thái cuối rõ ràng:

- Muốn quay về main: giữ template main và bỏ rule ignore sau khi đánh giá tác động.
- Muốn giữ hotfix lâu dài: biểu diễn revision trong nguồn dữ liệu/template phù hợp trước khi bỏ rule.

Với lab quay về main, loại bỏ rule revision khỏi parent, áp dụng, refresh và đọc lại child. Kỳ vọng fields-canary trở lại main khi update được phép.

Không bỏ rule trên ứng dụng auto-sync production mà chưa đánh giá rollout. Trong lab chính không bật auto-sync nên chỉ kiểm tra spec.

### 8.8. Đóng preserved metadata

Quyết định ticket cần còn hay không và ai quản lý về sau. Nếu template cần sở hữu key trở lại, cập nhật hợp đồng, bỏ preserved rule và kiểm chứng reconciliation.

Không mặc định việc đổi giá trị ticket trong template khi preserved vẫn hoạt động sẽ ghi đè live. Đọc output và live để thấy nguồn nào đang được ưu tiên.

Khi dọn lab, kiểm kê parent/child/finalizer trước; preserve true không phải lời cho phép xóa namespace dùng chung. Nếu chỉ kiểm tra child và chưa sync workload, ghi nhận rõ điều đó.

## 9. Quản lý ngoại lệ auto-sync

Một ngoại lệ auto-sync cần cụ thể hơn câu “cho phép tắt sync”.

Với release hỗ trợ field enabled:

~~~yaml
spec:
  ignoreApplicationDifferences:
    - name: fields-canary
      jsonPointers:
        - /spec/syncPolicy/automated/enabled
~~~

Cần kiểm tra:

~~~text
Automated object đã tồn tại chưa?
Công cụ thao tác đổi enabled hay xóa cả object?
Enabled false có được bản CRD/controller hỗ trợ không?
Parent/global policy có ảnh hưởng không?
Operation đang chạy có cần xử lý riêng không?
Manual sync còn được cho phép không?
Thời hạn ngoại lệ là bao lâu?
~~~

Enabled null hoặc automated object rỗng có thể mang ý nghĩa bật tự động sync theo cơ chế được tài liệu mô tả. Không dùng null như từ đồng nghĩa chắc chắn với false. [Automated sync policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Nếu bản cũ chưa có enabled, chọn quy trình phù hợp release thay vì đưa field mới vào rồi bỏ qua warning.

Đừng ignore toàn bộ syncPolicy khi chỉ cần một công tắc. Phạm vi rộng có thể khiến prune, retry hoặc sync options mất nguồn quản lý như dự kiến.

## 10. Thiết kế policy cho nhiều nhóm

### 10.1. Giữ field ranh giới ở nền tảng

Những field như project, destination server, repository và nguồn credential thường cần owner nền tảng hoặc quy trình phát hành được duyệt.

Không đưa chúng vào ignore rộng để nhóm ứng dụng tự sửa mà vẫn gọi hệ thống là được giới hạn bởi template. Khi field bị giao cho live, template không còn là rào chắn duy nhất.

### 10.2. Phân biệt tham số nghiệp vụ và ngoại lệ vận hành

Một revision khác theo môi trường là nhu cầu phát hành thường xuyên, nên có thể là tham số generator được review. Một hotfix tạm trong sự cố có thể dùng ngoại lệ với thời hạn.

Nếu cùng một ngoại lệ liên tục được gia hạn, đó là dấu hiệu mô hình dữ liệu chưa biểu diễn đúng nhu cầu. Cần đưa khác biệt vào nguồn khai báo thay vì để live thành nguồn bí mật thứ hai.

### 10.3. Hạn chế quyền sửa chính rule ignore

Ai sửa được parent hoặc nguồn Git chứa rule có thể mở rộng ngoại lệ. Vì vậy, kiểm soát quyền ApplicationSet và review Git là một phần của ranh giới.

Không chỉ hạn chế người patch child trong khi cho cùng người đó tự merge một rule /spec áp dụng toàn bộ tập.

## 11. Quan sát field bị ignore

Ignore không có nghĩa không cần quan sát. Cần báo cáo định kỳ hoặc theo sự kiện về:

- Field live khác template nhưng được phép.
- Giá trị hiện tại và nguồn chịu trách nhiệm.
- Ngoại lệ quá hạn.
- App không còn khớp name của rule.
- Rule rộng không còn lý do.
- Child được tạo lại nên giá trị ngoại lệ cũ không còn.
- Thay đổi list có thể làm ngoại lệ bị reset.
- Writer khác đang tranh field.

Một dashboard chỉ hiển thị ApplicationSet không lỗi có thể không cho thấy revision live được giữ ngoài Git. Bằng chứng vận hành cần phản ánh những field chủ động giao quyền.

Không bỏ qua mọi khác biệt để làm trạng thái “xanh” nếu không có owner và lý do cụ thể.

## 12. Chẩn đoán rule không như dự kiến

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Field vẫn bị ghi lại | Rule name/path, source hay sources, cấu trúc cha, phiên bản |
| Field không bị ghi lại dù rule sai | Controller không update, global ignore/preserved, lỗi reconcile |
| Metadata giữ giá trị cũ | Preserved key có live precedence, global config |
| Template sửa nhưng child không đổi | Ignore, policy create-only/create-delete, generator override |
| Rule JQ không tác dụng | Selector có chọn đúng phần tử không, key có tồn tại không |
| Một source thay làm ngoại lệ source khác mất | MergePatch thay list |
| Reorder list đổi field được chọn | JSON Pointer theo chỉ số hoặc điều kiện không ổn định |
| User sửa được ngoài field được giao | Ignore không phải ACL; RBAC/admission hoặc API trung gian |
| User bị chặn dù field đã ignore | Quyền API/Kubernetes, project hoặc admission chưa cho |
| Auto-sync bật lại | Parent sở hữu field hoặc rule hẹp không bao phủ thao tác |
| Xóa child rồi tạo lại mất ngoại lệ | Ngoại lệ live không phải dữ liệu khai báo ban đầu |
| Parent rule bị trả về cũ | Parent được GitOps/Helm/operator khác quản lý |

Để điều tra, thu thập ba bản: nguồn parent/generator ở revision cụ thể, output generate và Application live.

Nếu cần debug patch controller, dùng mức log theo quy trình môi trường và bảo vệ dữ liệu trong spec/template. Không bật debug toàn cục chỉ để thử một key metadata mà không đánh giá phạm vi.

## 13. Các ca kiểm tra nên giữ cùng cấu hình

| Ca | Mục đích |
|---|---|
| Canary ignored, control không ignored | Chứng minh scope name |
| Cập nhật một field không ignored | Chứng minh controller vẫn update |
| Missing field và thêm/xóa object cha | Chứng minh rule đúng cấu trúc |
| Annotation có dấu chéo | Kiểm tra JSON Pointer escape |
| Preserved key chưa có | Chứng minh rule không tự tạo giá trị |
| Preserved key live khác template | Kiểm tra nguồn ưu tiên theo release |
| List có field khác đổi | Kiểm tra MergePatch limitation |
| Global policy khác parent policy | Xác định cấu hình hiệu lực |
| User không có update | Tách ACL khỏi ignore |
| Người có direct Kubernetes write | Đánh giá cửa ghi khác |
| Child bị tạo lại trong lab | Xem giá trị khởi tạo và ngoại lệ mất/được phục hồi ra sao |
| Bỏ rule | Chứng minh quyền sở hữu trở lại nguồn khai báo |

Các ca cần tập trung vào hành vi ranh giới, không lặp lại từng ký tự của YAML. Một ca đọc ngay sau patch chưa đủ chứng minh thay đổi tồn tại qua reconciliation.

## 14. Hồ sơ ngoại lệ và đóng thay đổi

Mẫu:

~~~text
ApplicationSet:
Application:
Field hoặc metadata key:
Cơ chế: ignore / preserved / policy quản lý khác

Lý do:
Owner giá trị live:
Danh tính được sửa:
Giá trị được phép:
Nguồn kiểm soát quyền:
Thời hạn:
Revision parent/generator:

Bằng chứng:
  Giá trị template:
  Giá trị live:
  Canary/control:
  Reconcile có cập nhật field khác:
  Ca list nếu có:
  Ca quyền sửa:
  Phần chưa kiểm chứng:

Kết thúc:
  Trạng thái cuối đã đưa vào nguồn:
  Rule đã thu hẹp/gỡ:
  Live đã xác nhận:
  Workload/operation liên quan:
~~~

Trước khi gỡ ngoại lệ, đánh giá tác động của việc field quay về template. Với revision hoặc auto-sync, tác động có thể tới workload; với metadata điều phối, có thể ảnh hưởng hệ thống khác.

Revert rule không tự rollback dữ liệu đã thay đổi hoặc chấm dứt một operation đang chạy. Cần quan sát kết quả sau cùng ở đúng tầng.

## 15. Câu hỏi tự kiểm tra

1. IgnoreApplicationDifferences có tự cấp quyền update không?
2. Field không bị ignore có thể vẫn bị người dùng sửa trong một khoảng thời gian không?
3. Khi nào dùng preservedFields thay vì ignore spec?
4. Key annotation có dấu chéo được viết thế nào trong JSON Pointer?
5. Preserved key chưa tồn tại có tự được tạo không?
6. Vì sao sửa template cùng key preserved có thể chưa đổi live?
7. Create-only có dừng auto-sync workload không?
8. Vì sao cần một control Application không có ignore trong lab?
9. Một revision nằm trong sources list có giới hạn gì?
10. Scope name bỏ trống có thể làm rule rộng ra như thế nào?
11. Quyền applications update có phải ACL theo JSON field không?
12. Admission có luôn nhìn thấy trực tiếp username của tác giả Git không?
13. Một ngoại lệ dài hạn lặp lại gợi ý vấn đề thiết kế nào?
14. Cần kiểm tra gì khi đóng ngoại lệ auto-sync hoặc revision?

Bài thực hành đạt mục tiêu khi người học xác định rõ chủ thể sở hữu từng field, chứng minh ngoại lệ hẹp tồn tại qua reconciliation và kiểm tra quyền sửa bằng một cơ chế độc lập.

## Tài liệu đối chiếu

Các hành vi ignore, preserved và policy cần đối chiếu đúng release, CRD và cấu hình controller. Không suy từ một kết quả metadata sang mọi field spec hoặc mọi cấu trúc list.

- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/)
- [ApplicationSet specification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/applicationset-specification/)
- [Argo CD RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/)
- [Diff customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/) và [automated sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)
- [Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/)
- [RFC 6901 JSON Pointer](https://www.rfc-editor.org/rfc/rfc6901) và [RFC 7396 JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396)
