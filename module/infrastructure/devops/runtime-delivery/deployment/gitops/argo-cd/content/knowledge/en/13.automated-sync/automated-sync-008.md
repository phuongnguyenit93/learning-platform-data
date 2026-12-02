# Tạm dừng hoặc khôi phục auto-sync tại đúng tài nguyên sở hữu cấu hình

Tắt auto-sync trên màn hình Application có thể chỉ tồn tại một thời gian ngắn nếu Application được sinh từ ApplicationSet hoặc được Application cha quản lý. Controller sở hữu cấu hình sẽ tiếp tục đưa spec con về giá trị được khai báo. Để tạm dừng có hiệu lực và khôi phục đúng, cần tìm nơi quyết định `spec.syncPolicy.automated`.

Mục tiêu của bài là tạm ngừng việc khởi động sync tự động trong phạm vi đã chọn, giữ được thông tin chính sách cần khôi phục và xác minh trạng thái thực. Tạm dừng auto-sync không tự dừng operation đang chạy, không khóa manual sync và không ngăn controller Kubernetes tiếp tục công việc đã nhận.

## 1. Xác định chính xác điều cần tạm dừng

Trước khi sửa cấu hình, phân biệt các yêu cầu:

| Yêu cầu | Phạm vi cần xử lý |
| --- | --- |
| Không tự triển khai commit mới | Automated policy của Application cùng nguồn quản lý nó |
| Không tự sửa drift | Self-heal hoặc toàn bộ automated policy, tùy mục tiêu |
| Chấm dứt sync hiện tại | Operation đang chạy |
| Không cho CI/người dùng sync thủ công | Luồng gọi API, quyền hoặc chính sách phù hợp |
| Dừng rollout Deployment | Cơ chế của Deployment và nguồn GitOps tương ứng |
| Không cho ApplicationSet sửa Application con | Chính sách/ngoại lệ của ApplicationSet |
| Ngừng mọi thay đổi vào hệ thống ngoài | Controller, workflow hoặc tác vụ ngoài liên quan |

Trong bài, “tạm dừng auto-sync” nghĩa là vô hiệu hóa chính sách tự đồng bộ của Application được chọn. Khi cần phạm vi rộng hơn, bổ sung hành động cho từng luồng; không suy ra một cờ giải quyết toàn bộ bảng.

Ví dụ, tắt selfHeal nhưng vẫn để automated bật có thể ngăn một ca sửa drift đơn lẻ, nhưng commit mới hoặc nguồn khác thay đổi vẫn có thể tạo sync. Nếu cần giữ môi trường trong lúc điều tra, xác định toàn bộ đầu vào có thể khởi động triển khai.

## 2. Nhận diện bên quyết định syncPolicy

Có thể mô hình hóa quyền sở hữu như sau:

~~~text
Manifest / Helm values / cấu hình Git
                |
                v
ApplicationSet hoặc Application cha, nếu có
                |
                v
Application.spec.syncPolicy.automated
                |
                v
Application-controller quyết định auto-sync
                |
                v
Resource trong cluster
~~~

Trong một môi trường khác, Application có thể được tạo trực tiếp bằng API và không có tầng khai báo bên trên đang đối soát nó.

Câu hỏi cần trả lời là: “Nếu tôi thay trường này trên Application, ai có thể ghi lại nó?”. Người ghi lại có thể là ApplicationSet controller, Application cha, Helm, operator, hệ thống quản lý cấu hình hoặc một pipeline.

Phân biệt hai khái niệm:

- Owner reference là quan hệ Kubernetes có giá trị cho việc nhận diện quản lý/vòng đời.
- Nguồn có thẩm quyền với một trường là nơi quy trình vận hành lấy cấu hình để tiếp tục ghi trường đó.

Không có ownerReferences không chứng minh Application độc lập. App-of-apps có thể quản lý manifest Application con thông qua resource tracking mà không cần một owner reference kiểu Application.

## 3. Thu thập bằng chứng từ Application

Đọc đúng server và đối tượng:

~~~shell
argocd context
argocd app get catalog-dev --app-namespace argocd --show-operation -o yaml
kubectl -n argocd get application catalog-dev -o yaml
~~~

Kiểm tra:

| Nhóm dữ liệu | Ý nghĩa |
| --- | --- |
| `metadata.ownerReferences` | Có ApplicationSet hoặc owner Kubernetes nào không |
| Labels/annotations tracking | Có dấu vết Application cha hoặc hệ thống quản lý không |
| `metadata.managedFields` | Những manager nào từng ghi, trường nào liên quan |
| `spec.syncPolicy` | Chính sách hiệu lực hiện tại |
| `spec.source`/`sources` | Nguồn workload và các revision đang theo dõi |
| `operation`/`status.operationState` | Có thao tác đang chạy hoặc retry không |
| Repository quản lý cấu hình | File/template/values nào sinh Application này |

Managed fields là một đầu mối chẩn đoán, không phải bằng chứng duy nhất về quyền sở hữu bền vững. Cùng một manager có thể áp dụng từ nhiều quy trình khác nhau, còn tên manager không cho biết đầy đủ đường dẫn Git.

Nếu có owner ApplicationSet, đọc đúng tên và namespace từ owner reference rồi xem ApplicationSet đó:

~~~shell
kubectl -n argocd get applicationset catalog-fleet -o yaml
~~~

Tên `catalog-fleet` là ví dụ. Đừng đoán tên owner từ tiền tố Application.

Nếu nghi có Application cha, xem resource tree của cha và manifest nguồn sinh Application con. Sau đó lần tiếp tới nơi quản lý cha nếu chính cha cũng được sinh tự động.

## 4. Hiểu enabled=false, bỏ automated và giá trị rỗng

Ở phiên bản hỗ trợ trường `enabled`, có thể tạm dừng mà giữ các tùy chọn:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: false
      selfHeal: true
      prune: false
      allowEmpty: false
~~~

Policy tự động bị tắt dù các tùy chọn selfHeal hoặc prune còn được khai báo. Đây là cách giữ ý định để khôi phục sau, thay vì phải nhớ lại các giá trị đã xóa.

So sánh:

| Cấu hình | Ý nghĩa trong bản hỗ trợ semantics hiện tại |
| --- | --- |
| Không có `automated` | Không bật automated policy bằng mục đó |
| `automated: {}` | Automated được bật với các mặc định liên quan |
| Có automated, `enabled: true` | Bật rõ ràng |
| Có automated, `enabled: false` | Tắt rõ ràng |
| Có automated, enabled bỏ trống/null | Được xem như bật |

Vì thế, xóa riêng `enabled: false` trong khi vẫn để `automated` có thể bật tự động hóa trở lại. Đừng dùng một object rỗng như cách biểu thị “đã tạm dừng”.

Đối chiếu CRD và server của môi trường trước khi dùng enabled. Với bản cũ không hỗ trợ trường này, phương án thường là bỏ automated ở nguồn có thẩm quyền và lưu lại đầy đủ các giá trị cần khôi phục. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

## 5. Ghi lại chính sách trước khi sửa

Lưu một bản ghi ngắn đủ để phục hồi:

~~~text
Application và namespace:
Cluster/project:
Nguồn sở hữu policy:
File hoặc template:
Revision cấu hình trước thay đổi:
automated.enabled:
selfHeal:
prune:
allowEmpty:
syncOptions và retry liên quan:
Operation đang chạy:
Phạm vi tạm dừng:
Điều kiện bật lại:
~~~

Đây là dữ liệu cho thao tác cụ thể, không cần sao chép toàn bộ mọi cấu hình trong cluster. Giữ thông tin nhạy cảm ở nơi phù hợp.

Không chỉ ghi “trước đó auto-sync bật”. Nếu trước đó prune tắt và selfHeal bật, khôi phục automated bằng một object rỗng có thể không trở lại cùng hành vi.

Cũng không áp dụng lại nguyên Application YAML cũ có status, resourceVersion hoặc spec đã lỗi thời chỉ để khôi phục một trường. Trong thời gian tạm dừng, nguồn, destination hoặc cấu hình hợp lệ khác có thể đã thay đổi. Khôi phục phần chính sách đã chọn trong nguồn hiện hành, rồi xem diff cụ thể.

## 6. Trường hợp Application độc lập có nguồn khai báo

Nếu Application được quản lý bằng một file Git/Helm values nhưng không có ApplicationSet hay cha đang ghi đè, sửa tại nguồn quản lý đó.

Trước:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      selfHeal: true
      prune: false
~~~

Trong thời gian tạm dừng:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: false
      selfHeal: true
      prune: false
~~~

Đưa thay đổi tới cluster bằng đúng quy trình đang sở hữu Application. Commit mới chỉ là một bước trong đường truyền cấu hình; cần kiểm tra Application sống đã nhận `enabled: false`.

Đọc lại:

~~~shell
argocd app get catalog-dev --app-namespace argocd -o yaml
~~~

Sau khi policy có hiệu lực, tiếp tục theo dõi qua một lần refresh hoặc một thay đổi đầu vào có kiểm soát để xác định nó không bị ghi lại.

Nếu nguồn định nghĩa Application lại được một Application cha triển khai, đây thực chất là trường hợp app-of-apps ở phần sau. Không coi việc file nằm trong Git là đủ để biết ai sẽ áp dụng và khi nào.

## 7. Trường hợp độc lập được quản lý trực tiếp

Với Application thực sự do người vận hành quản lý qua API và không bị tầng trên đối soát policy, CLI hỗ trợ:

~~~shell
argocd app set catalog-dev --app-namespace argocd --sync-policy manual
~~~

Cờ manual/none loại bỏ automated policy theo cách CLI xử lý. Lệnh không nên được mô tả như chỉ đổi một boolean mà bảo toàn mọi tùy chọn. [Tham chiếu app set](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/), [mã xử lý sync-policy](https://github.com/argoproj/argo-cd/blob/master/cmd/util/app.go)

Khi bật lại bằng:

~~~shell
argocd app set catalog-dev --app-namespace argocd --sync-policy automated
~~~

phải kiểm tra và khôi phục selfHeal, prune, allowEmpty theo bản ghi trước. Không xem hai dòng lệnh là một cặp có tính hoàn tác đầy đủ trong mọi phiên bản.

Nếu muốn giữ object automated và chỉ đổi enabled trong môi trường hỗ trợ, có thể dùng patch hẹp theo cơ chế được quy trình của nhóm cho phép. Ví dụ file `pause-autosync.json`:

~~~json
{
  "spec": {
    "syncPolicy": {
      "automated": {
        "enabled": false
      }
    }
  }
}
~~~

Áp dụng trực tiếp qua Kubernetes API cho Application đã xác định đúng nguồn sở hữu:

~~~shell
kubectl -n argocd patch application catalog-dev --type merge --patch-file ./pause-autosync.json
~~~

Lệnh này dùng quyền Kubernetes của kube-context, không phải quyền của phiên đăng nhập Argo CD. Xác minh context và nguồn quản lý trước khi dùng. Nếu Application có nguồn khai báo tiếp tục áp dụng lại, cập nhật nguồn ấy để thay đổi không chỉ là tạm thời do trùng hợp.

## 8. ApplicationSet có hai lớp syncPolicy khác nhau

Với ApplicationSet, vị trí đúng của policy dành cho Application sinh ra là:

~~~yaml
spec:
  template:
    spec:
      syncPolicy:
        automated:
          enabled: false
          selfHeal: true
          prune: false
~~~

Trong khi đó, `ApplicationSet.spec.syncPolicy` chứa những cài đặt về cách ApplicationSet quản lý các Application hoặc vòng đời liên quan. Nó không phải nơi đặt automated policy của workload.

| Vị trí | Phạm vi |
| --- | --- |
| `ApplicationSet.spec.template.spec.syncPolicy` | Chính sách của Application sinh ra |
| `ApplicationSet.spec.syncPolicy` | Hành vi ApplicationSet quản lý resource Application |
| `Application.spec.syncPolicy` | Policy hiệu lực mà application-controller đọc |
| Sync policy của Application quản lý ApplicationSet | Một tầng triển khai khác, nếu có |

Đổi ApplicationSet sang create-only hoặc thay chính sách xóa không đồng nghĩa đã tắt auto-sync của các Application con đang tồn tại. Application-controller vẫn đọc spec con hiện tại.

Tài liệu ApplicationSet phân biệt điều khiển việc sửa Application với việc Application tự triển khai xuống cluster. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/)

## 9. Tạm dừng cả nhóm bằng template ApplicationSet

Nếu mục tiêu là toàn bộ tập Application do một template quản lý, sửa automated.enabled ở template hoặc nguồn render template đó.

Trước khi áp dụng:

1. Liệt kê các Application sẽ được sinh.
2. Kiểm tra có generator template hoặc templatePatch ghi đè policy không.
3. Xác định ApplicationSet controller hiện có quyền cập nhật Application con không.
4. Kiểm tra có ignoreApplicationDifferences làm trường policy không được đưa xuống không.
5. Xem thay đổi ở nguồn có thẩm quyền, không chỉ object live của ApplicationSet.
6. Sau áp dụng, đọc từng Application thuộc phạm vi đã chọn.

Nếu controller đang chạy policy create-only, template đổi không bảo đảm Application đã tồn tại được cập nhật. Ngược lại, khi bỏ một ignore rule, giá trị template có thể lại ghi xuống. Đọc cấu hình hiệu lực trước khi dự đoán.

Tạm dừng template dùng chung có phạm vi rộng. Nếu chỉ cần catalog-dev, không sửa cả nhóm rồi hy vọng catalog-qa không bị tác động. Chọn cách biểu diễn theo từng Application hoặc ngoại lệ có giới hạn.

## 10. Biểu diễn tạm dừng riêng trong nguồn ApplicationSet

Một cách giữ quyền sở hữu rõ ràng là đưa trạng thái bật/tắt theo từng phần tử generator. Ví dụ dưới đây dùng List generator và templatePatch; repository, path và tên môi trường là minh họa:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: catalog-fleet
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - name: catalog-dev
            namespace: catalog-dev
            autoSyncEnabled: false
          - name: catalog-qa
            namespace: catalog-qa
            autoSyncEnabled: true
  template:
    metadata:
      name: '{{ .name }}'
    spec:
      project: default
      source:
        repoURL: https://git.example.com/team/platform-config.git
        targetRevision: main
        path: 'apps/{{ .name }}'
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{ .namespace }}'
      syncPolicy:
        automated:
          enabled: true
          selfHeal: true
          prune: false
        syncOptions:
          - CreateNamespace=true
  templatePatch: |
    spec:
      syncPolicy:
        automated:
          enabled: {{ .autoSyncEnabled }}
~~~

Sau render, catalog-dev có enabled=false, catalog-qa có enabled=true. Muốn khôi phục dev, sửa giá trị của chính phần tử dev tại nguồn ApplicationSet, xem thay đổi sinh ra rồi áp dụng qua quy trình quản lý.

Không đặt trực tiếp một chuỗi Go template vào trường boolean enabled của template. Go templating thông thường hoạt động trên trường kiểu chuỗi; templatePatch là cơ chế hỗ trợ tạo patch có boolean trong ví dụ. Dùng giá trị boolean được kiểm soát từ nguồn cấu hình, không chèn chuỗi tùy ý vào YAML patch. [Go Template limitations](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/#limitations), [Template Patch](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/#template-patch)

Xác nhận phiên bản hỗ trợ cả templatePatch và automated.enabled trước khi chọn cách này. Với generator khác, cách biểu diễn trạng thái có thể khác, nhưng nguyên tắc vẫn là render ra policy đúng cho tập Application đã xác định.

## 11. Cho phép ngoại lệ tạm ở Application con

Một cách khác là ApplicationSet chủ động nhường quyền sửa một trường cho một Application cụ thể bằng `ignoreApplicationDifferences`.

Ví dụ phần cấu hình của ApplicationSet:

~~~yaml
spec:
  ignoreApplicationDifferences:
    - name: catalog-dev
      jsonPointers:
        - /spec/syncPolicy/automated
~~~

Quy tắc được giới hạn vào catalog-dev và object automated. Nó không tự đổi enabled thành false; sau khi quy tắc có hiệu lực, vẫn cần thay policy con theo thao tác đã chọn.

Trình tự:

1. Thêm ngoại lệ vào nguồn ApplicationSet có thẩm quyền.
2. Đưa ngoại lệ xuống ApplicationSet sống.
3. Xác nhận đúng tên Application và phạm vi trường.
4. Đổi enabled=false trên Application con theo cơ chế quản lý ngoại lệ.
5. Cho ApplicationSet đối soát lại và kiểm chứng policy không bị trả về.
6. Lưu kế hoạch thu hồi ngoại lệ khi kết thúc.

Không bỏ `name` nếu chỉ một Application được phép thay đổi. Không ignore toàn bộ `/spec` để giải quyết một boolean.

Nhường quyền ở cả automated có nghĩa những giá trị selfHeal/prune trong object đó cũng có thể khác template trong thời gian ngoại lệ. Ghi nhận phạm vi ấy. Nếu môi trường cần phân quyền hẹp hơn, thiết kế và kiểm thử quy tắc tương ứng trước khi sử dụng.

Ignore rule không bảo vệ một Application bị xóa rồi tạo mới theo cách bạn đang kỳ vọng. Resource mới được sinh từ template; không có bản override sống cũ để dựa vào. Nếu cần trạng thái pause tái lập được khi tái tạo, biểu diễn nó tại nguồn generator/template thường rõ hơn.

## 12. Khôi phục và thu hồi ngoại lệ ApplicationSet

Khôi phục cần đồng bộ cả ý định và ngoại lệ:

- Xác nhận template/đầu vào hiện tại mô tả policy cần khôi phục.
- Kiểm tra drift và revision mà Application sẽ hướng tới khi bật lại.
- Thực hiện bật lại theo kế hoạch.
- Thu hồi ignoreApplicationDifferences nếu ngoại lệ chỉ được cấp tạm.
- Kiểm chứng ApplicationSet tiếp tục quản lý trường đúng như thiết kế.

Nếu xóa ngoại lệ trong khi template đang enabled=true, ApplicationSet có thể ghi lại enabled=true ngay trong lần đối soát sau. Đó thực chất là một hành động khôi phục auto-sync, cần xem trước desired state trước thời điểm thu hồi.

Ngược lại, chỉ đổi template sang enabled=true mà vẫn giữ ignore rule có thể không đổi được Application con đang false. Đọc cả hai tầng trước khi kết luận controller không hoạt động.

`ignoreApplicationDifferences` có giới hạn liên quan MergePatch, đặc biệt với các trường nằm trong danh sách. Tránh mở rộng ví dụ pause thành cam kết rằng mọi override trong sources luôn được giữ nguyên khi những trường khác đổi. [Giới hạn ignoreApplicationDifferences](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/#limitations-of-ignoreapplicationdifferences)

## 13. Application cha quản lý Application con

Trong app-of-apps, Application cha render manifest của con. Policy auto-sync của cha điều khiển việc áp dụng các resource con, còn policy của từng con điều khiển việc triển khai workload từ nguồn của con.

Tắt auto-sync ở cha không tự tắt auto-sync của con. Nếu con vẫn enabled=true và theo dõi main, một commit mới trong repository workload của con vẫn có thể được application-controller triển khai.

Cách tái lập được:

1. Tìm manifest/Helm values/Kustomize patch mà cha dùng để tạo con.
2. Sửa automated.enabled=false của đúng con tại nguồn đó.
3. Xem diff của cha để bảo đảm phạm vi chỉ gồm thay đổi dự kiến.
4. Đưa thay đổi của cha tới Application con.
5. Đọc policy con có hiệu lực và quan sát không bị ghi lại.

Tài liệu cluster bootstrapping mô tả quan hệ Application cha quản lý các manifest Application con. [Cluster Bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/)

Nếu cha dùng Helm để render con, nơi sửa có thể là values của cha, không phải file Application render ra. Nếu values của cha lại do một Application khác quản lý, tiếp tục lần tới nguồn quyết định thực sự.

## 14. Ngoại lệ ở app-of-apps cần xét cả diff và sync

Khi thiết kế ngoại lệ tạm cho Application con trong app-of-apps, cơ chế khác với ignoreApplicationDifferences của ApplicationSet.

Một cấu hình minh họa trên Application cha:

~~~yaml
spec:
  ignoreDifferences:
    - group: argoproj.io
      kind: Application
      name: catalog-dev
      namespace: argocd
      jsonPointers:
        - /spec/syncPolicy/automated
  syncPolicy:
    syncOptions:
      - RespectIgnoreDifferences=true
~~~

Quy tắc trên nằm ở cha. Bỏ qua khác biệt khi so sánh chưa tự bảo đảm giá trị sẽ được giữ lúc cha sync vì một thay đổi khác. `RespectIgnoreDifferences=true` làm phần sync xem xét các trường đã được ignore, với điều kiện resource sống đã tồn tại theo cơ chế được tài liệu mô tả. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#respect-ignore-differences-configs)

Sau khi ngoại lệ cha có hiệu lực, mới thay policy con và kiểm chứng qua một lần cha đối soát. Ghi rõ phạm vi đã nhường quyền và cách gỡ ngoại lệ.

Với lần tạo con mới, không coi ignore là cách bắt resource mới giữ một giá trị live chưa tồn tại. Cấu hình nguồn vẫn quyết định trạng thái khởi tạo.

Không sử dụng ngoại lệ như cách quên luôn nguồn có thẩm quyền. Khi kết thúc can thiệp, đưa policy về trạng thái thống nhất và thu hồi phần ignore tạm theo kế hoạch.

## 15. Tắt auto-sync không hủy operation đang chạy

Ngay trước và sau khi policy đổi, đọc:

~~~shell
argocd app get catalog-dev --app-namespace argocd --show-operation -o yaml
~~~

Một operation đã bắt đầu có snapshot cấu hình và có thể tiếp tục áp dụng, chờ hook hoặc retry theo trạng thái của nó. Tắt enabled không tự khôi phục các resource đã đổi.

Nếu mục tiêu còn là dừng operation hiện tại, dùng luồng terminate phù hợp rồi kiểm kê trạng thái còn lại:

~~~shell
argocd app terminate-op catalog-dev --app-namespace argocd
argocd app wait catalog-dev --app-namespace argocd --operation --timeout 120
~~~

Đây là hành động riêng, không phải phần bắt buộc cho mọi lần đổi policy. Không gửi terminate khi không có operation đích chỉ để hoàn thành một checklist.

Sau terminate, đọc phase, message, revision và resource. Hook cleanup, workload controller và tác vụ ngoài có phạm vi khác nhau. Nếu cần dừng Job hoặc Deployment cụ thể, đánh giá hành động riêng theo trạng thái thực.

Ngược lại, terminate operation không sửa enabled và không ngăn một CI hoặc revision mới tạo operation về sau. Hai mục tiêu “dừng hiện tại” và “ngăn khởi động tự động tiếp” phải được xác nhận riêng.

## 16. Những luồng vẫn hoạt động khi auto-sync tắt

Application vẫn có thể:

- Được refresh, render và hiển thị OutOfSync.
- Được sync thủ công bởi người có quyền.
- Nhận yêu cầu sync từ pipeline.
- Có operation đã chạy tiếp tục xử lý.
- Có workload/controller Kubernetes tiếp tục rollout hoặc đối soát.
- Bị ApplicationSet/cha thay đổi những trường chưa được nhường quyền.
- Có custom controller tiếp tục tác động tới hệ thống ngoài.

Do đó, tạm dừng auto-sync không phải chế độ chỉ đọc của cả môi trường. Nếu cần một cửa sổ đóng băng triển khai, phối hợp các luồng gửi yêu cầu, quyền hoặc sync window phù hợp với quy trình.

Không xóa Application khỏi generator hoặc xóa ApplicationSet như một cách pause. Các thao tác đó liên quan vòng đời resource và có thể kéo theo việc xóa Application hoặc tài nguyên con tùy cấu hình.

Cũng không tắt polling, dừng repo-server hoặc scale controller toàn hệ thống chỉ để tạm dừng một Application. Chúng ảnh hưởng chức năng và phạm vi khác với thay policy của đối tượng đích.

## 17. Kiểm chứng policy tạm dừng có hiệu lực

Dùng một ca thử không ảnh hưởng dữ liệu thật trong môi trường lab:

1. Xác nhận Application đích có enabled=false hoặc automated đã được bỏ theo cách hỗ trợ.
2. Xác nhận nguồn sở hữu sẽ tiếp tục giữ giá trị đó.
3. Ghi operation gần nhất và bảo đảm không còn operation cần xử lý riêng.
4. Push một thay đổi manifest nhỏ tới branch lab.
5. Đợi Argo CD nhìn thấy revision mới bằng polling/webhook hoặc refresh có ghi nhận.
6. Kiểm tra OutOfSync và diff.
7. Kiểm tra không có operation tự động mới do thay đổi đó.
8. Đọc resource live để xác nhận chưa bị triển khai tự động.

Nếu dùng `app wait --sync` trong lúc đã cố ý để OutOfSync, timeout có thể là kết quả hợp lý của tình huống thử, nhưng bản thân timeout không chứng minh policy bị tắt đúng. Cần đọc policy, revision, operation và live data cùng nhau.

Nếu giá trị enabled bị trả về true, tìm bên ghi qua owner/source/log thay vì lặp patch nhiều lần. Một lần patch thành công rồi bị controller ghi lại cho thấy thay đổi chưa được đặt đúng tầng.

## 18. Xem trước điều gì sẽ xảy ra khi bật lại

Trong thời gian pause, có thể tích lũy:

| Loại thay đổi | Việc cần đọc trước khôi phục |
| --- | --- |
| Nhiều commit trên branch | Revision hiện tại và toàn bộ diff |
| Chart và values nhiều nguồn | Bộ revision cùng manifest render |
| Live được sửa khẩn cấp | Trường nào sẽ trở lại desired |
| Resource bị bỏ khỏi nguồn | Prune có thể xóa gì khi bật lại |
| Hook hoặc migration mới | Công việc có thể được khởi động |
| Source/parameter của Application đổi | Đầu vào render thực tế |
| Policy template đổi | SelfHeal/prune/allowEmpty cuối cùng là gì |

Bật lại không mặc định phát hành lần lượt từng commit bị bỏ lỡ. Application thường hướng tới trạng thái mong muốn hiện tại của ref đang theo dõi, theo cơ chế phân giải và chính sách của bản cài đặt.

Đọc trước:

~~~shell
argocd app get catalog-dev --app-namespace argocd --refresh --show-operation -o yaml
argocd app diff catalog-dev --app-namespace argocd
argocd app manifests catalog-dev --app-namespace argocd
~~~

Nếu cần xét một revision cụ thể, dùng cờ revision/source tương ứng của CLI và giữ ánh xạ đúng. Đừng xem diff của branch hiện tại rồi bật lại với một bộ nguồn khác.

Quyết định khôi phục dựa trên desired state đã được xem, không dựa vào việc khoảng thời gian pause đã hết.

## 19. Khôi phục tại đúng nguồn và kiểm tra sau đó

Với cách giữ automated object, khôi phục enabled=true tại cùng nguồn đã dùng để tắt:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      selfHeal: true
      prune: false
~~~

Các giá trị selfHeal/prune ở đây chỉ minh họa. Dùng chính sách đã được quyết định cho môi trường, không sao chép mặc định của ví dụ vào một hệ thống khác.

Đưa thay đổi qua luồng quản lý và kiểm tra:

- Application đích nhận đúng policy.
- Những Application ngoài phạm vi không bị thay đổi ngoài ý định.
- Không còn ignore rule tạm nếu kế hoạch yêu cầu thu hồi.
- Revision/bộ nguồn đang được so sánh đúng với bản đã xem.
- Operation mới, nếu có, phù hợp với desired state và chính sách.
- Resource sống cùng health/kiểm thử phù hợp sau đối soát.

Có thể dùng:

~~~shell
argocd app wait catalog-dev --app-namespace argocd --sync --health --operation --timeout 300
argocd app get catalog-dev --app-namespace argocd --show-operation -o yaml
~~~

Wait không tự chứng minh đúng revision hoặc kết quả operation Succeeded. Đối chiếu riêng phase, revision, thời gian và dữ liệu resource. Nếu source có lỗi hoặc operation trước cùng đầu vào thất bại, bật enabled không bảo đảm mọi lỗi tự được thử lại vô hạn.

## 20. Bài thực hành ba mô hình sở hữu

Thực hiện trên Application lab chỉ quản lý một ConfigMap, chẳng hạn `pause-marker` với `data.release: A`. Repository và namespace phải riêng cho bài học, không có dữ liệu nghiệp vụ.

**Mô hình độc lập:** Lưu policy ban đầu, tắt ở nguồn quản lý Application, push release B vào nguồn workload và xác nhận chỉ phát hiện drift. Xem diff, bật lại đúng policy và kiểm tra B được xử lý theo điều kiện thực tế.

**Mô hình ApplicationSet:** Sinh hai Application lab. Chỉ tắt một Application bằng đầu vào templatePatch hoặc ngoại lệ có tên. Kiểm tra Application còn lại vẫn giữ policy. Cho ApplicationSet đối soát lại để chứng minh thay đổi không bị ghi đè. Khôi phục và thu hồi ngoại lệ nếu đã dùng.

**Mô hình app-of-apps:** Xác định file/values sinh con. Tắt đúng con từ nguồn của cha, kiểm chứng policy con. Nếu thử ngoại lệ, cấu hình cả phạm vi diff lẫn hành vi sync phù hợp ở cha, rồi kiểm chứng trước khi kết luận override được giữ.

Không cần tạo đồng thời cả ba mô hình trong một cluster dùng chung. Mỗi lượt cần có sản phẩm rõ ràng:

| Sản phẩm | Bằng chứng |
| --- | --- |
| Sơ đồ sở hữu | Nguồn → controller/cha → Application |
| Policy trước/sau | Các giá trị automated được lưu và đọc lại |
| Phạm vi | Danh sách Application đích và ngoài đích |
| Ca pause | Nguồn mới được phát hiện nhưng chưa tự sync |
| Ca resume | Desired state đã xem trước và kết quả thực tế |
| Cleanup | Ngoại lệ tạm đã được thu hồi hoặc được ghi rõ còn cần giữ |

## 21. Chẩn đoán các kết quả bất ngờ

| Hiện tượng | Điều cần kiểm tra |
| --- | --- |
| UI tắt rồi bật lại | AppSet/cha/Helm/operator đang ghi trường nào |
| Sửa template nhưng con không đổi | TemplatePatch, generator override, ignore rule, applicationsSync |
| Chỉ tắt cha nhưng con vẫn triển khai | Policy con còn bật và nguồn workload con vẫn đổi |
| enabled=false mà có thay đổi live | Operation cũ, manual sync, CI hoặc controller khác |
| Bật lại mất selfHeal/prune | Policy bị xóa và tạo mới qua CLI thay vì khôi phục đầy đủ |
| Xóa enabled=false rồi tự sync | Object automated còn tồn tại, enabled thiếu được xem là bật |
| Thu hồi ignore rule làm auto bật ngay | Template đang yêu cầu enabled=true |
| Ngoại lệ không tồn tại sau tái tạo con | Resource mới được sinh từ template nguồn |
| Resume nhưng vẫn không đạt | Lỗi nguồn, quyền, cửa sổ sync, operation trước hoặc runtime |

Chẩn đoán bằng dữ liệu hiệu lực cùng nguồn quản lý. Không dựa vào một file YAML đã lưu cục bộ nếu chưa biết nó có phải đầu vào mà controller đang dùng hay không.

Bài hoàn thành khi bạn có thể chỉ ra ai quyết định policy, tạm dừng tại đúng tầng, kiểm chứng qua đối soát và khôi phục đúng hành vi đã chọn. Điều quan trọng là giữ cho ý định trong nguồn, policy sống và trạng thái operation được hiểu nhất quán trong suốt thời gian can thiệp.
