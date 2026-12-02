# Phân biệt tự đồng bộ khi nguồn đổi với selfHeal khi cluster sai lệch

Khi bật automated sync, Argo CD có thể triển khai cấu hình mong muốn mà không cần người dùng bấm Sync cho mỗi lần thay đổi. Tuy nhiên, tự triển khai khi nguồn thay đổi và tự sửa một thay đổi trực tiếp trong cluster là hai tình huống cần phân biệt. `selfHeal` quyết định hành vi quan trọng ở tình huống thứ hai.

Ví dụ, Git yêu cầu ConfigMap có `mode: git-b`. Argo CD đã đồng bộ thành công revision đó, rồi một người sửa trực tiếp thành `mode: manual-drift`. Argo CD có thể phát hiện OutOfSync nhưng chưa tự đưa giá trị về Git nếu selfHeal đang tắt. Ngược lại, một commit mới làm desired state thay đổi có thể khởi động sync tự động và ghi lại giá trị từ nguồn, dù selfHeal vẫn tắt.

Bài này giúp bạn xác định nguồn của thay đổi, đọc chính sách có hiệu lực và quan sát riêng hai cơ chế bằng một ConfigMap trong môi trường thử nghiệm.

## 1. Tách phát hiện sai lệch khỏi hành động sửa

Quá trình vận hành có thể chia thành các câu hỏi nối tiếp:

~~~text
Nguồn được render thành desired state
                 |
                 v
So sánh desired với live state
                 |
                 v
Có sai lệch thuộc phạm vi so sánh không?
                 |
                 v
Chính sách và điều kiện hiện tại có cho phép sync không?
                 |
                 v
Thực hiện operation và quan sát kết quả
~~~

Phát hiện khác biệt không tự đồng nghĩa sửa khác biệt. Một Application ở chế độ thủ công vẫn có thể hiển thị OutOfSync; người dùng quyết định thời điểm chạy operation. Khi tự động hóa được bật, controller còn xét chính sách, revision, nguồn, kết quả trước, ràng buộc và trạng thái operation.

Vì thế, cần ghi riêng:

| Bằng chứng | Điều nó cho biết |
| --- | --- |
| Diff có trường khác nhau | Một sai lệch đang được nhìn thấy theo phép so sánh |
| Application OutOfSync | Desired và live chưa khớp trong phạm vi đánh giá |
| Automated policy đang bật | Có cấu hình cho phép controller khởi động tự động |
| Operation được khởi động | Một hành động sync thực sự đã được yêu cầu |
| Live trở về giá trị nguồn | Kết quả cụ thể đã được quan sát |

Đừng xem checkbox selfHeal như công tắc bật hoặc tắt khả năng phát hiện drift. Nó liên quan tới việc xử lý sai lệch bằng sync tự động, không phải việc Argo CD có đọc được sự khác nhau hay không.

## 2. Hai loại thay đổi cần phân biệt

Giả sử Application có một nguồn Git và đã Synced ở commit A.

**Thay đổi nguồn:** Nhóm merge commit B, sửa `data.mode` trong ConfigMap từ `git-a` sang `git-b`. Branch mà Application theo dõi chuyển tới B, manifest render thay đổi và live vẫn đang giữ giá trị cũ. Automated sync có thể triển khai B nếu những điều kiện khác cho phép.

**Thay đổi live:** Git và cấu hình Application vẫn như B, nhưng một người patch ConfigMap trong cluster thành `manual-drift`. Sau lần sync B thành công, desired state vẫn là `git-b`. Để tự động sync lại nhằm sửa sai lệch đó trong tình huống cơ bản, cần selfHeal.

| Đặc điểm | Nguồn đổi | Live đổi sau khi đã sync |
| --- | --- | --- |
| Điểm bắt đầu | Git/chart/values hoặc cấu hình render | Kubernetes API, người vận hành hoặc controller khác |
| Desired state | Có thể thay đổi | Giữ nguyên trong ca thử được kiểm soát |
| Revision hoặc bộ nguồn | Có thể chuyển sang đầu vào mới | Giữ nguyên trong ca thử được kiểm soát |
| Mục đích sync | Triển khai trạng thái mong muốn mới | Đưa live trở lại trạng thái đã được xác định |
| Vai trò của selfHeal | Không phải điều kiện cần để mọi thay đổi nguồn được triển khai | Cho phép sửa drift theo cơ chế tự động tương ứng |

Đây là cách phân biệt để quan sát, không phải tuyên bố mọi commit đều tạo operation. Nếu commit không làm manifest hay trạng thái cần triển khai thay đổi, Application có thể vẫn Synced và không cần sync.

## 3. Đọc cấu hình automated, enabled và selfHeal

Một cấu hình minh họa:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      selfHeal: false
      prune: false
~~~

Ý nghĩa:

- `automated` cấu hình chính sách tự đồng bộ.
- `enabled: true` bật automated sync ở phiên bản hỗ trợ trường này.
- `selfHeal: false` chưa bật tự sửa drift bằng cơ chế self-heal.
- `prune: false` chưa bật tự xóa resource không còn thuộc desired state trong automated sync.

Cấu hình bật selfHeal:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      selfHeal: true
      prune: false
~~~

Không đặt `selfHeal` ở cùng cấp với `automated`:

~~~yaml
# Sai vị trí cho mục đích cấu hình self-heal của automated sync
spec:
  syncPolicy:
    selfHeal: true
~~~

Trước khi dùng trường `enabled`, xác nhận CRD và server đang chạy hỗ trợ nó. Với cách cấu hình có `automated: {}`, hoặc có automated nhưng enabled bị bỏ trống/null trong các bản hỗ trợ semantics này, automated sync được xem là bật. Giá trị `enabled: false` mới thể hiện việc vô hiệu hóa rõ ràng theo trường đó. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

Đọc YAML hiệu lực của Application thay vì chỉ nhìn một file chưa được áp dụng. Một thay đổi đúng trong Git nhưng chưa tới Application không làm hành vi controller đổi ngay.

## 4. Ma trận hành vi cơ bản

Bảng sau giả định nguồn đã render được, quyền đầy đủ, không bị sync window chặn, không có operation khác và không có quy tắc ignore che trường đang thử:

| Automated có hiệu lực | selfHeal | Tình huống | Hành vi cần hiểu |
| --- | --- | --- | --- |
| Tắt | Bất kỳ | Desired đổi hoặc live drift | Không tự khởi động sync theo automated policy này |
| Bật | Tắt | Desired mới tạo khác biệt cần triển khai | Có thể khởi động automated sync |
| Bật | Tắt | Live drift sau lần sync thành công cùng đầu vào | Phát hiện OutOfSync nhưng thường không tự sync lại chỉ vì drift đó |
| Bật | Bật | Live drift sau lần sync thành công cùng đầu vào | Có thể khởi động self-heal để đưa live về desired |
| Bật | Bật | Application Synced nhưng health lỗi | Không suy ra sẽ sửa được lỗi sức khỏe khi không có drift cần apply |
| Bật | Bật | Nguồn không render được | Không có manifest hợp lệ để self-heal dựa vào đó |

Từ “có thể” nhắc rằng policy không thay thế điều kiện thực thi. Một permission error, nguồn không truy cập được hoặc operation đang chạy vẫn cần xử lý.

Tắt selfHeal không phải cơ chế cho phép người dùng giữ thay đổi trực tiếp mãi mãi. Bất kỳ sync phù hợp nào về sau vẫn có thể áp dụng lại desired state.

## 5. Prune là một quyết định khác

Phân biệt ba tình huống:

| Trạng thái resource | Hướng xử lý liên quan |
| --- | --- |
| Desired còn resource, live bị xóa mất | Có thể cần tạo lại resource thiếu |
| Desired và live cùng có resource nhưng trường khác nhau | Có thể cần cập nhật resource |
| Live có resource được theo dõi nhưng desired không còn nó | Có thể cần prune |

`selfHeal` không đồng nghĩa `prune`. Có thể bật selfHeal nhưng giữ prune tắt. Trong cấu hình đó, một resource vẫn nằm trong nguồn nhưng bị xóa trực tiếp có thể được tạo lại theo cơ chế self-heal, còn một resource đã bỏ khỏi nguồn không tự bị prune chỉ vì selfHeal bật.

Ví dụ:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      selfHeal: true
      prune: false
~~~

Cấu hình này không phải “mọi thứ trong namespace đều bị ép giống Git”. Argo CD có phạm vi quản lý resource của Application; một ConfigMap bất kỳ do nhóm khác tạo không tự trở thành đối tượng cần xóa.

Khi xem xét prune, cần đọc thêm quan hệ theo dõi, tùy chọn trên resource và giới hạn bảo vệ đang áp dụng. Không bật prune chỉ để kiểm chứng bài selfHeal; bài lab dưới đây không cần xóa resource khỏi Git.

## 6. Tại sao cùng revision không luôn được sync lặp lại

Nếu Application vẫn OutOfSync sau một operation, tự sync vô hạn cùng đầu vào có thể tạo vòng lặp. Ví dụ chỉ còn resource thừa trong khi prune tắt; áp dụng lại cùng manifest liên tục cũng không xử lý được nguyên nhân.

Argo CD vì thế xét thông tin lần thử trước cùng revision và cấu hình nguồn/parameters. Trong trường hợp cơ bản, khi đã sync thành công một bộ đầu vào, selfHeal cho phép thực hiện lại để xử lý drift phát sinh sau đó. Nếu lần thử trước thất bại, không nên suy ra selfHeal biến nó thành vòng thử lại vô hạn.

Cần phân biệt:

| Khái niệm | Mục đích |
| --- | --- |
| Automated sync | Khởi động triển khai theo chính sách khi trạng thái cần đối soát |
| Self-heal | Xử lý drift trong trường hợp đầu vào đã được triển khai thành công |
| Retry của operation | Thử lại thao tác thất bại theo giới hạn/backoff |
| Refresh | Cập nhật dữ liệu đánh giá, không tự biến lỗi thành thành công |

Để hiểu một operation thực tế, đọc phase, retry count, revision và message. Đừng sửa một dòng Git không liên quan chỉ để tạo commit mới rồi coi đó là cách giải quyết lỗi bền vững. Nếu nguồn tạo manifest không đổi và cơ chế tối ưu phát hiện không có thay đổi liên quan, một commit như vậy cũng chưa chắc có tác động mong đợi.

Các nhánh quyết định về OutOfSync, lần thử trước và selfHeal có thể được đối chiếu trong [mã application-controller](https://github.com/argoproj/argo-cd/blob/master/controller/appcontroller.go).

## 7. SelfHeal không phải cơ chế chữa mọi lỗi runtime

Giả sử manifest Deployment trong Git và cluster đều yêu cầu image `catalog:2.0`. Container bị lỗi do thiếu cấu hình từ hệ thống ngoài. Application có thể Synced nhưng Degraded hoặc Progressing.

Apply lại cùng manifest không tự sửa lỗi image, tạo mật khẩu hợp lệ hoặc mở đường mạng đang bị chặn. SelfHeal tập trung đưa live state về desired state; nếu desired state có lỗi, nó có thể tiếp tục duy trì cấu hình lỗi đó.

Các trường hợp cần phân biệt:

| Sự kiện | Thành phần thường chịu trách nhiệm chính |
| --- | --- |
| Container thoát và được chạy lại | Kubelet cùng chính sách restart |
| Pod thuộc Deployment bị xóa và có Pod thay thế | Controller quản lý workload |
| Replicas bị sửa khác Git và được Argo CD ghi lại | Có thể là sync/self-heal, cần bằng chứng operation |
| Operator tạo lại tài nguyên con | Operator theo spec của custom resource |
| ConfigMap bị patch rồi trở lại desired | Có thể do Argo CD hoặc thành phần khác, cần xác minh |

Việc thấy Pod tự xuất hiện trở lại không đủ chứng minh Argo CD selfHeal đang hoạt động. Cần đọc trạng thái Application, operation và lịch sử thay đổi resource.

SelfHeal cũng không ghi thay đổi live ngược về Git. Muốn giữ một điều chỉnh lâu dài, đưa ý định đó vào nguồn cấu hình có thẩm quyền thay vì chờ Argo CD tự commit hộ.

## 8. Xác định nguồn quản lý chính sách

Một Application có thể được quản lý bởi manifest độc lập, Helm, ApplicationSet hoặc Application cha. Sửa trực tiếp spec con có thể bị controller khác đưa trở lại.

Trước khi đổi selfHeal, xác định:

- Ai tạo và cập nhật Application?
- Policy nằm ở file hoặc template nào?
- Có nguồn tự động nào ghi lại `spec.syncPolicy` không?
- Có cơ chế cho phép tạm đổi ở Application con hay không?
- Bằng chứng nào cho biết cấu hình mới đã có hiệu lực?

Với ApplicationSet, kiểm tra template và quy tắc quản lý sửa đổi của bản cài đặt. Đừng coi một lệnh app set thành công là đủ nếu vài giây sau controller ghi lại giá trị cũ.

CLI có thể cấu hình automated sync và self-heal, nhưng bài này dùng YAML để nhìn rõ hợp đồng. Nếu dùng CLI cho thử nghiệm một Application độc lập, phải ghi nhận thay đổi đó và đưa cấu hình cuối vào nguồn quản lý đúng nơi.

## 9. Điều kiện để quan sát bài lab rõ ràng

Bài thực hành dùng ConfigMap vì thay đổi dữ liệu của nó dễ đọc và không cần giả lập lỗi của workload đang phục vụ.

Chuẩn bị:

~~~text
Application: autosync-lab
Namespace chứa Application: argocd
Namespace workload: autosync-lab
Nguồn: một Git repository và branch thử nghiệm riêng
Path: autosync-lab
Resource chính: ConfigMap drift-demo
~~~

Giả định không có HPA, operator hoặc tác vụ khác sửa ConfigMap; không có ignore rule cho data.mode; không có pipeline đồng thời gửi sync. Chỉ một người hoặc một lượt thực hành thay đổi branch.

Repository dưới đây là địa chỉ mẫu, phải thay bằng nguồn thật và quyền truy cập phù hợp. Project và cluster đích cũng phải được kiểm tra:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: autosync-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/team/argocd-labs.git
    targetRevision: lab-autosync
    path: autosync-lab
  destination:
    server: https://kubernetes.default.svc
    namespace: autosync-lab
  syncPolicy:
    automated:
      enabled: true
      selfHeal: false
      prune: false
    syncOptions:
      - CreateNamespace=true
~~~

Tạo Application bằng nguồn quản lý của môi trường. Với namespace đã được cấp sẵn, xem lại nhu cầu `CreateNamespace=true` theo chính sách nhóm. Không thêm force, replace, prune hoặc hook cho bài cơ bản.

Đặt file định nghĩa Application ngoài thư mục manifest mà chính Application này đọc, để tránh biến bài lab thành bài quản lý Application lồng nhau.

## 10. Tạo baseline đã đồng bộ

Trong thư mục `autosync-lab` của nguồn Git, tạo:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: drift-demo
  namespace: autosync-lab
data:
  mode: git-a
  marker: release-a
~~~

Commit và push lên branch thử nghiệm. Ghi lại commit đầy đủ là A. Sau khi Application được tạo, quan sát:

~~~shell
argocd app get autosync-lab --app-namespace argocd --refresh --show-operation
argocd app wait autosync-lab --app-namespace argocd --sync --operation --timeout 180
kubectl -n autosync-lab get configmap drift-demo -o yaml
~~~

Không dùng riêng kết quả wait để khẳng định A đã triển khai. Đọc operationState, revision và dữ liệu ConfigMap. Với một resource như ConfigMap, bài tập trung vào giá trị cấu hình và sync; không dùng health rỗng hoặc mặc định làm bằng chứng ứng dụng phục vụ người dùng.

Chỉ bắt đầu ca drift sau khi baseline đã được sync thành công, không còn operation đang chạy và live có `mode: git-a`. Nếu baseline chưa đúng, các thay đổi tiếp theo sẽ trộn lẫn lần triển khai đầu với việc sửa drift.

## 11. Ca A: nguồn đổi trong khi selfHeal tắt

Sửa trong Git:

~~~yaml
data:
  mode: git-b
  marker: release-b
~~~

Commit và push thành B, không chạy `argocd app sync` thủ công. Mục tiêu là quan sát controller khởi động automated sync.

Đọc lại Application và ConfigMap:

~~~shell
argocd app get autosync-lab --app-namespace argocd --refresh --show-operation -o yaml
kubectl -n autosync-lab get configmap drift-demo -o yaml
~~~

Quan sát các bằng chứng:

1. Branch theo dõi đã được phân giải tới B.
2. Desired manifest chứa `mode: git-b`.
3. Có operation tự động tương ứng, nếu bản cài đặt hiển thị thông tin initiatedBy.
4. Operation kết thúc thành công.
5. Live chứa `mode: git-b` và `marker: release-b`.

Nếu dùng wait, trước đó xác nhận phép so sánh đã nhìn thấy revision B. Nếu gọi wait ngay khi Application vẫn Synced ở A, lệnh có thể hoàn tất theo trạng thái cũ trước khi controller quan sát commit mới.

Kết luận của ca này là automated sync có thể triển khai desired state mới dù selfHeal tắt. Không gọi đây là bằng chứng self-heal chỉ vì không có người bấm nút Sync.

## 12. Ca B: live drift sau lần sync B thành công

Giữ nguyên nguồn và policy. Xác nhận B đã sync thành công, không có operation đang hoạt động và không có commit mới trên branch.

Tạo file patch cục bộ `live-drift.json` nằm ngoài thư mục nguồn được Argo CD render:

~~~json
{
  "data": {
    "mode": "manual-drift"
  }
}
~~~

Patch trực tiếp ConfigMap lab:

~~~shell
kubectl -n autosync-lab patch configmap drift-demo --type merge --patch-file ./live-drift.json
~~~

Đây là thao tác thay đổi live có chủ đích trong namespace thử nghiệm. Không đặt file patch dưới path ứng dụng rồi commit như một manifest Kubernetes.

Yêu cầu cập nhật phép so sánh:

~~~shell
argocd app get autosync-lab --app-namespace argocd --refresh --show-operation
argocd app diff autosync-lab --app-namespace argocd
kubectl -n autosync-lab get configmap drift-demo -o yaml
~~~

Trong điều kiện kiểm soát của bài, quan sát dự kiến:

| Dữ liệu | Giá trị cần đối chiếu |
| --- | --- |
| Desired | `mode: git-b` |
| Live | `mode: manual-drift` |
| Revision | Vẫn B |
| Sync status | OutOfSync sau khi phát hiện |
| selfHeal hiệu lực | false |
| Operation mới do riêng drift này | Không được mặc định sẽ có |

Ghi lại thời điểm cùng operation trước và sau. Nếu giá trị tự trở về Git, kiểm tra có manual sync, commit mới, policy đổi hoặc thành phần khác ghi ConfigMap không. Chỉ một ảnh chụp sau cùng không chỉ ra được cơ chế nào đã sửa.

Không kết luận “live sẽ giữ mãi” từ việc chưa thấy thay đổi trong một khoảng quan sát. Ca này chứng minh tình trạng hiện tại cùng chính sách, không tạo một quyền sở hữu lâu dài cho chỉnh sửa tay.

## 13. Ca C: một thay đổi nguồn sau đó có thể ghi đè drift

Giữ selfHeal tắt và live đang `manual-drift`. Sửa Git để desired vẫn yêu cầu `mode: git-b` nhưng đổi marker:

~~~yaml
data:
  mode: git-b
  marker: release-c
~~~

Commit và push thành C. ConfigMap mục tiêu hiện có thay đổi nguồn thực sự ở cùng resource. Quan sát automated sync và dữ liệu sau đó.

Khi operation C áp dụng ConfigMap theo cấu hình bài lab, live có thể trở lại:

~~~yaml
data:
  mode: git-b
  marker: release-c
~~~

Điều này giải thích vì sao selfHeal tắt không bảo đảm thay đổi tay được giữ. Một đợt sync vì nguồn đổi vẫn áp dụng desired state của resource, gồm trường đang bị drift trong ví dụ.

Nếu môi trường có ignoreDifferences, RespectIgnoreDifferences hoặc cách áp dụng khác, cần đọc các quy tắc ấy trước khi dự đoán trường cụ thể. Ca cơ bản cố ý không sử dụng chúng.

Với một Application nhiều resource, phạm vi apply còn có thể chịu lựa chọn chỉ áp dụng resource OutOfSync hoặc các tùy chọn khác. Dùng thay đổi trên cùng ConfigMap giúp bài thực hành có quan hệ nhân quả dễ kiểm tra hơn thay vì trông chờ mọi resource không đổi đều được apply lại.

## 14. Ca D: bật selfHeal rồi tạo drift mới

Sau ca C, đưa baseline về trạng thái đã khớp: live có đúng giá trị Git, operation C thành công và không còn thao tác đang chạy.

Tại nguồn quản lý Application, đổi:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      selfHeal: true
      prune: false
~~~

Đọc YAML Application hiệu lực để xác nhận. Nếu việc cập nhật policy cũng làm revision nguồn di chuyển, đợi trạng thái ổn định và ghi baseline mới trước khi tạo drift. Không dùng một drift đã tồn tại trong lúc đổi policy làm ca chứng minh duy nhất, vì khi đó có nhiều đầu vào thay đổi đồng thời.

Sau khi baseline mới Synced, patch cùng ConfigMap một lần nữa bằng file `live-drift.json`. Giữ nguyên Git và các parameters trong thời gian quan sát:

~~~shell
kubectl -n autosync-lab patch configmap drift-demo --type merge --patch-file ./live-drift.json
argocd app get autosync-lab --app-namespace argocd --refresh --show-operation
~~~

Quan sát cho tới khi thấy giá trị được đưa về desired. Có thể dùng:

~~~shell
argocd app wait autosync-lab --app-namespace argocd --sync --operation --timeout 180
kubectl -n autosync-lab get configmap drift-demo -o yaml
argocd app get autosync-lab --app-namespace argocd --show-operation -o yaml
~~~

Bằng chứng self-heal cần ghi lại:

- Policy hiệu lực có selfHeal=true và automated đang bật.
- Drift đã được tạo trên live.
- Nguồn/revision và parameters liên quan không đổi trong ca thử.
- Có hành vi đối soát tương ứng và operation được đọc đúng ngữ cảnh.
- Live được đưa về giá trị mong muốn.

Sync status có thể chuyển rất nhanh, nên không luôn bắt được OutOfSync trên màn hình. Dữ liệu patch đã thành công, timestamp, operation và giá trị trở lại Git giúp dựng lại diễn biến.

## 15. Ca bổ sung: resource thiếu khác resource thừa

Nếu muốn mở rộng trong cùng namespace lab, có thể kiểm tra tạo lại ConfigMap còn trong desired. Chỉ thực hiện sau khi đã hoàn thành các ca trước và hiểu đây là hành động xóa resource lab:

~~~shell
kubectl -n autosync-lab delete configmap drift-demo
~~~

Khi selfHeal đang bật và các điều kiện khác cho phép, quan sát việc resource được tạo lại từ nguồn. Kiểm tra UID và dữ liệu để phân biệt đối tượng được tạo lại với một bản đọc cũ.

Không áp dụng ca xóa này cho PVC, Secret nghiệp vụ hoặc custom resource có tác động ngoài. Mục tiêu bài bổ sung chỉ là hiểu chiều “desired có, live thiếu”.

Ngược lại, bỏ ConfigMap khỏi Git là chiều “live có, desired không còn”. Với prune=false, không kỳ vọng selfHeal tự xóa nó chỉ vì đã bật. Hai ca này có hướng thao tác khác nhau và cần chính sách riêng.

Không cần làm ca bổ sung để hoàn thành bài chính; bốn ca trước đã đủ phân biệt triển khai nguồn mới, drift không tự sửa và self-heal.

## 16. Tốc độ đối soát không phải lời hứa tức thời

Giữa một thay đổi và hành động có thể có thời gian phát hiện, cập nhật cache, phân giải revision, chờ backoff và xử lý operation. Webhook từ Git giúp thông báo thay đổi nguồn; sự kiện resource trong cluster là một luồng quan sát khác.

Một lần refresh giúp yêu cầu cập nhật đánh giá nhưng không bỏ qua quyền, sync window hay điều kiện operation. Không dùng số giây cố định trong một bản tài liệu làm cam kết mọi drift phải được sửa trong đúng thời gian đó.

Nếu cần đo, ghi các mốc:

| Mốc | Ví dụ bằng chứng |
| --- | --- |
| Thay đổi bắt đầu | Commit được push hoặc patch live thành công |
| Argo CD quan sát | Revision so sánh hoặc trạng thái OutOfSync |
| Operation bắt đầu | startedAt, initiatedBy, revision |
| Apply hoàn tất | Kết quả resource và live data |
| Trạng thái ổn định | Sync status cùng resource mong muốn |

Sync window có thể chặn automated sync dù selfHeal bật; đọc trạng thái cửa sổ và project khi chẩn đoán. [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/)

Nếu nguồn có commit mới rất nhanh hoặc nhiều hệ thống cùng ghi resource, cần môi trường tách biệt để đo được đúng cơ chế. Tăng timeout không giải quyết sự mơ hồ về đầu vào.

## 17. Ngoại lệ quan trọng với nhiều nguồn

Application có thể ghép chart từ nguồn thứ nhất với values từ nguồn thứ hai. Khi một nguồn thay đổi, cả tập desired manifest có thể được render lại và một automated sync có thể được khởi động.

Giả sử:

~~~text
Source 1: chart version 3.2.0
Source 2: values commit V1
Live: một trường đã bị chỉnh tay
selfHeal: false
~~~

Sau đó values chuyển V2 và làm manifest thay đổi. Một sync vì bộ nguồn mới có thể ghi đè thay đổi tay ở resource tương ứng, dù chart vẫn giữ 3.2.0.

Vì vậy, không coi “source chứa file này không đổi” là bảo đảm resource từ đó không bị tác động. Bộ revision cùng kết quả render mới là đầu vào cần theo dõi. Ghi nguồn, revision và parameters theo cùng lần so sánh hoặc operation, không trộn danh sách từ những thời điểm khác nhau.

Tắt selfHeal không phải giải pháp tạm dừng đáng tin cậy cho một Application nhiều nguồn trong khi các nguồn khác vẫn tiếp tục phát hành. Nếu cần ngăn tự triển khai trong thời gian can thiệp, quản lý automated policy phù hợp và kiểm chứng tại nguồn điều khiển Application.

## 18. Phân chia quyền sở hữu với controller khác

Một số sai lệch là kết quả hợp lệ của controller khác. Ví dụ HPA điều chỉnh replicas theo nhu cầu tải; operator cập nhật một trường mà nó có trách nhiệm quản lý.

Nếu Git liên tục yêu cầu một giá trị trong khi controller khác liên tục ghi giá trị khác, bật selfHeal có thể tạo vòng tranh chấp thay vì làm hệ thống ổn định. HPA là controller điều chỉnh quy mô workload theo các chỉ số được cấu hình. [Horizontal Pod Autoscaling của Kubernetes](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/)

Trước khi bỏ qua drift, xác định:

- Trường nào thuộc quyền quản lý của Git?
- Trường nào được controller khác điều chỉnh hợp lệ?
- Git có cần khai báo trường đó không?
- Diff có cần bỏ qua một phạm vi hẹp không?
- Sync có cần tôn trọng trường được bỏ qua khi resource đã tồn tại không?

Argo CD cho phép ignore differences theo đường dẫn hoặc manager. Bỏ qua khi diff và bảo toàn khi sync là hai quyết định khác nhau; `RespectIgnoreDifferences` có mục đích xử lý giai đoạn sync cho resource đã tồn tại. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/), [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/)

Nếu trường drift bị loại khỏi phép so sánh, nó có thể không làm Application OutOfSync. Khi đó không dùng việc “selfHeal không sửa” để kết luận controller lỗi; trước hết xem trường ấy có nằm trong phạm vi quản lý đã chọn hay không.

Tránh ignore toàn bộ spec chỉ để dừng tranh chấp một trường. Điều đó có thể che cả những thay đổi mà Git thực sự cần kiểm soát.

## 19. Chẩn đoán các kết quả trái dự kiến

| Hiện tượng | Cần kiểm tra |
| --- | --- |
| Nguồn đổi nhưng không auto-sync | Revision được theo dõi, manifest có đổi không, automated có hiệu lực không |
| Drift không hiện OutOfSync | Quy tắc diff, field bị ignore, đúng Application/resource chưa |
| OutOfSync nhưng chưa tự sửa | selfHeal, kết quả sync trước, sync window, operation đang chạy |
| selfHeal=false nhưng live trở về Git | Có source/parameter mới, manual sync, CI hoặc controller khác không |
| selfHeal=true nhưng nguồn lỗi | Render, quyền repository, dependency và thông báo comparison |
| Policy vừa đổi bị trả lại | ApplicationSet, Application cha hoặc nguồn quản lý spec |
| Resource bị ghi qua lại | Hai controller cùng quản lý một trường |
| Pod lỗi nhưng không có sync mới | Có drift cấu hình hay chỉ lỗi health/runtime |
| Chỉ còn resource thừa | Prune có đang tắt hoặc bị hạn chế không |

Lệnh đọc thông dụng:

~~~shell
argocd app get autosync-lab --app-namespace argocd --refresh --show-operation -o yaml
argocd app diff autosync-lab --app-namespace argocd
argocd app resources autosync-lab --app-namespace argocd
kubectl -n autosync-lab get configmap drift-demo -o yaml
~~~

Đối chiếu kube-context trước khi chạy kubectl. Context của Argo CD và Kubernetes client là hai cấu hình riêng.

Nếu operation thất bại, xử lý lỗi cụ thể thay vì bật thêm selfHeal rồi chờ vô hạn. Nếu live đổi do một hệ thống khác, xác định bên ghi trước khi thay chính sách GitOps.

## 20. Tiêu chí hoàn thành

Sau bài thực hành, lập bảng kết quả thực tế:

| Ca | Policy | Nguồn có đổi? | Live drift? | Operation quan sát được | Kết quả live |
| --- | --- | --- | --- | --- | --- |
| Nguồn A sang B | Auto bật, heal tắt | Có | Live còn bản trước | Ghi revision và mốc thời gian | Giá trị B |
| Patch sau B | Auto bật, heal tắt | Không | Có | Ghi có hoặc không, kèm nguyên nhân | Giá trị được quan sát |
| Nguồn sang C | Auto bật, heal tắt | Có | Có từ ca trước | Ghi revision C | Giá trị từ desired C |
| Patch baseline mới | Auto bật, heal bật | Không | Có | Ghi bằng chứng đối soát cùng đầu vào | Trở về desired |

Hoàn thành khi có thể giải thích bằng chứng cho từng ca, đặc biệt vì sao selfHeal tắt vẫn có thể ghi đè chỉnh sửa tay khi xuất hiện một sync sau đó.

Tự trả lời các câu hỏi:

- Drift được phát hiện bởi phép so sánh hay bởi cờ selfHeal?
- Git không đổi nhưng replicas được sửa lại: có chắc đó là Argo CD không?
- Vì sao Synced nhưng Degraded chưa chắc kích hoạt một lần tự sửa?
- Tại sao selfHeal và prune cần được xem như hai lựa chọn riêng?
- Với nhiều nguồn, phải giữ những revision nào để giải thích một operation?
- Khi cần can thiệp khẩn cấp, tại sao chỉ tắt selfHeal chưa đủ giữ nguyên live?

Cách hiểu đúng là xác định thay đổi bắt đầu ở đâu, desired state lúc đó là gì và chính sách nào cho phép operation. Khi ba điểm này rõ, bạn có thể bật tự động hóa phù hợp và chẩn đoán drift mà không nhầm nó với sự cố runtime hay một lần phát hành từ nguồn mới.
