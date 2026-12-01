# Xử lý nguồn generator lỗi hoặc đột ngột trả tập kết quả rỗng

ApplicationSet dùng kết quả generator để xác định những Application cần tồn tại. Một nguồn không truy cập được và một nguồn truy cập thành công nhưng không tìm thấy phần tử mang hai ý nghĩa vận hành khác nhau. Nếu biến lỗi kết nối thành danh sách rỗng, hệ thống có thể hiểu một sự cố hạ tầng là yêu cầu ngừng quản lý toàn bộ ứng dụng.

Trong mô hình GitOps của Argo CD, cần bảo vệ cả tính đúng đắn của tập Application lẫn trạng thái workload trên Kubernetes. Khi phát hiện số phần tử giảm bất thường, việc đầu tiên là xác định controller đang nhìn thấy dữ liệu gì và policy nào đang có hiệu lực. Chỉ sửa credential rồi thấy hết thông báo lỗi chưa đủ để kết luận sự cố đã được xử lý.

Bài này xây dựng cách phân loại, khoanh vùng, bảo vệ, phục hồi và kiểm chứng cho tình huống generator lỗi hoặc trả tập rỗng. Các cấu hình và lệnh là hướng dẫn thực hành; phải kiểm tra phiên bản Argo CD, CRD và cách cài đặt thực tế trước khi áp dụng.

## 1. Tách hai vòng đối soát và hai loại “rỗng”

ApplicationSet controller sinh và quản lý các đối tượng `Application`. Application controller đọc nguồn triển khai của từng Application, so sánh manifest với cluster và thực hiện đồng bộ khi được yêu cầu hoặc theo automated sync.

~~~mermaid
flowchart TD
    A["Git inventory / cluster registration / SCM API / plugin"] --> B["Generator + selector + template"]
    B --> C["Tập Application mong muốn"]
    C --> D["ApplicationSet controller"]
    D --> E["Application CR trên cluster quản lý"]
    E --> F["Application controller"]
    F --> G["Helm / Kustomize / manifest"]
    G --> H["Workload trên cluster đích"]
~~~

Có hai trường hợp rỗng cần gọi tên rõ:

| Trường hợp | Tập đang rỗng | Chủ thể quyết định hành động |
|---|---|---|
| Generator không sinh Application | Danh sách Application mong muốn của ApplicationSet | ApplicationSet controller và policy quản lý Application |
| Application render không có resource | Danh sách manifest mong muốn của một Application đang tồn tại | Application controller, cấu hình sync, prune và allow-empty |

`spec.template.spec.syncPolicy.automated.allowEmpty: false` là bảo vệ ở vòng Application. Nó không phải điều kiện “ApplicationSet phải sinh ít nhất một Application”. Tắt auto-prune hoặc auto-sync trên Application cũng không ngăn mọi đường xóa đối tượng Application và xử lý resources finalizer. [Tài liệu Automated Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Ví dụ: inventory từng có 60 dịch vụ, nay pattern không khớp file nào. ApplicationSet nhận tập mong muốn bằng 0. Nếu policy cho phép xóa, 60 Application cũ có thể trở thành ứng viên xóa, dù các Application đó trước đây đều render thành công và có `allowEmpty: false`.

## 2. Lỗi, thành công rỗng và thành công thiếu đều phải có nhánh xử lý

Đừng chỉ ghi “generator failed” cho mọi tình huống giảm số lượng.

| Nhánh | Ví dụ | Cách hiểu cần kiểm chứng |
|---|---|---|
| Lỗi lấy dữ liệu | DNS, TLS, token hết hạn, API 403, timeout | Chưa có tập dữ liệu đáng tin cậy để quyết định xóa |
| Lỗi biến đổi hoặc render | JSON không hợp lệ, thiếu key với Go Template, template sai | Dữ liệu không tạo được tập Application hợp lệ |
| Thành công rỗng | Selector không còn khớp, tất cả PR đã đóng, Git glob không khớp | Tập mong muốn có thể thật sự là rỗng; cần xác nhận ý định |
| Thành công nhưng thiếu | Token chỉ nhìn thấy một phần repository, thay label ở một cluster | Có thể xóa một phần fleet dù tổng số vẫn lớn hơn 0 |
| Thành công nhưng đổi danh tính | Đổi công thức tên Application hoặc tên thư mục | Có thể đồng thời tạo tên mới và xóa tên cũ |
| Lỗi sau sinh | Application không hợp lệ, Kubernetes từ chối ghi, project không phù hợp | Không nên đồng nhất với lỗi ở bước generator |

Trong mã nguồn Argo CD `v3.6.0`, lỗi được trả về từ bước sinh/render khiến nhánh reconcile tương ứng ghi condition lỗi và quay lại trước bước tạo/cập nhật/xóa Application. Nhưng một tập sinh thành công có độ dài 0 không tự trở thành lỗi. Đây là quan sát của phiên bản được đối chiếu, không phải cam kết rằng mọi plugin, provider hoặc phiên bản đều chuyển mọi loại lỗi thành cùng một kết quả. [Controller v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/controllers/applicationset_controller.go), [bước sinh template](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/controllers/template/template.go).

Không suy luận “ApplicationSet có `ErrorOccurred=True` nên chắc chắn chưa thay đổi gì”. Lỗi có thể xuất hiện ở bước sau sinh, sau khi một số thao tác đã thành công. Condition là dấu hiệu điều tra; audit, UID, deletion timestamp và trạng thái đối tượng mới cho biết điều gì đã xảy ra.

## 3. Mô hình tập hợp để đánh giá phạm vi ảnh hưởng

Gọi:

- `L`: tập Application hiện tại do đúng ApplicationSet này sở hữu.
- `D`: tập Application được sinh thành công từ đầu vào đang xem xét.
- `C = D \ L`: các tên cần tạo.
- `R = L \ D`: các tên có thể bị xóa nếu policy cho phép.
- `U = L ∩ D`: các tên tiếp tục tồn tại; spec vẫn có thể thay đổi.

Ví dụ:

~~~text
L = {orders-eu, orders-us, billing-eu}
D = {orders-eu}

C = {}
R = {orders-us, billing-eu}
U = {orders-eu}
~~~

Kết quả không rỗng nhưng đã mất hai phần ba fleet. Kiểm tra `count(D) > 0` sẽ bỏ qua sự cố này.

Một ví dụ khác:

~~~text
L = {orders-eu, orders-us}
D = {orders-prod-eu, orders-prod-us}
~~~

Số lượng không đổi, nhưng hai tên cũ biến mất và hai tên mới xuất hiện. Application mới có UID khác, lịch sử khác và có thể tác động tới cơ chế tracking resource. Vì vậy, kiểm tra cả danh tính, destination, project và revision; đếm tổng chỉ là một tín hiệu.

Đối với inventory production, một hợp đồng hợp lý có thể yêu cầu:

~~~text
Mọi lần publish inventory phải:
- có snapshot ID và thời điểm thu thập;
- hoàn tất toàn bộ phân trang;
- xác nhận phạm vi tenant/project/cluster;
- sinh được tập tên không trùng;
- so sánh danh sách biến mất với snapshot đã chấp thuận;
- dừng publish khi vượt ngưỡng giảm hoặc có tên quan trọng biến mất;
- có phê duyệt riêng cho thay đổi ngừng triển khai.
~~~

Đây là quy trình kiểm soát bổ sung do nền tảng xây dựng, không phải field `minApplications` hay một “deletion budget” mặc định của ApplicationSet.

## 4. Các nguyên nhân thường tạo ra tập rỗng hoặc thiếu

### 4.1. Git generator

Kiểm tra đúng repository của generator, đúng revision và đúng file hoặc thư mục được dùng làm inventory.

Các nguyên nhân phổ biến:

- Repository được đổi tên, chuyển tổ chức hoặc quyền của credential thay đổi.
- Branch còn tồn tại nhưng inventory được chuyển sang folder mới.
- Pattern `directories` hoặc `files` bị sửa sai, hoặc quy tắc exclude loại hết kết quả.
- Một commit xóa inventory trong khi ứng dụng thật vẫn còn ở folder khác.
- Thay đổi cách glob hoặc phiên bản khiến tập file khớp khác trước.
- File vẫn có mặt nhưng thiếu field cần thiết cho template.
- Repository cache làm việc quan sát revision mới chậm hơn dự kiến.

Phải tách `generators[].git.repoURL/revision` với `template.spec.source.repoURL/targetRevision`. Chúng có thể trỏ tới hai repository khác nhau. Với List generator, sửa URL của nguồn triển khai không làm List generator tự báo lỗi lấy inventory; lỗi đó thường xuất hiện ở Application khi render manifest.

Tài liệu Git generator mô tả cơ chế polling và ảnh hưởng của revision cache. Annotation `argocd.argoproj.io/application-set-refresh` yêu cầu refresh; đối với Git generator nó giúp bỏ qua revision cache khi resolve ref. Refresh không sửa pattern sai hay phục hồi credential. [Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

### 4.2. Cluster generator

Nguồn dữ liệu thường là các Secret đăng ký cluster của Argo CD và metadata gắn trên chúng. Thay label ở Node không tương đương thay label trên Secret đăng ký.

Ví dụ, selector chọn `fleet=production`. Một công cụ quản lý Secret thay label đó thành `fleet=prod` có thể làm cluster không còn thuộc kết quả. Không nhất thiết có lỗi kết nối Kubernetes; ApplicationSet đang chọn một tập khác.

Không dùng thao tác xóa đăng ký cluster như cách “làm sạch” sự cố inventory. Nó làm mất cả thông tin kết nối và có thể làm phức tạp việc xử lý Application đang xóa. Chứng minh trước cluster nào còn phải được quản lý.

### 4.3. Pull Request và SCM Provider

Một tập PR rỗng có thể hợp lệ khi tất cả preview đã kết thúc. Nhưng cũng có thể xuất phát từ owner/repo sai, label bị đổi, bộ lọc branch quá chặt, hoặc identity mới nhìn thấy một tập tài nguyên khác.

Credential để gọi API SCM và credential để clone repository triển khai có vai trò khác nhau. Token API còn hoạt động không chứng minh repo-server clone được commit; clone được repository không chứng minh API inventory nhìn thấy đầy đủ repository hoặc PR.

Với GitHub, `404` đối với tài nguyên private cũng có thể do xác thực hoặc phân quyền, không chỉ do tài nguyên đã bị xóa. [GitHub REST troubleshooting](https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api#404-not-found-for-an-existing-resource).

Ở mã nguồn Pull Request generator `v3.6.0`, `continueOnRepoNotFoundError` có thể chuyển lỗi repository-not-found được nhận diện thành kết quả rỗng thành công. Chỉ dùng khi hiểu hành vi provider, CRD hỗ trợ và ý nghĩa cleanup mong muốn. Bật nó để “hết lỗi đỏ” có thể thay một cơ chế giữ trạng thái bằng một quyết định xóa. [Pull Request generator v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/generators/pull_request.go).

### 4.4. Plugin hoặc dịch vụ inventory tự viết

Một anti-pattern nghiêm trọng:

~~~text
try:
    lấy toàn bộ inventory
catch:
    log lỗi
    trả HTTP 200 với output.parameters = []
~~~

Về giao thức, đó là câu trả lời hợp lệ nhưng không có Application nào. Consumer không thể biết hệ thống inventory bị gián đoạn.

Thiết kế tốt hơn:

1. Trả lỗi rõ ràng khi không thu thập được snapshot đầy đủ.
2. Chỉ trả danh sách rỗng khi nghiệp vụ xác nhận thật sự không có phần tử.
3. Phân biệt không có dữ liệu mới với dữ liệu mới bằng 0.
4. Ghi nhận snapshot ID, tuổi dữ liệu, số trang và phạm vi truy vấn.
5. Không trả tập một phần thành thành công nếu yêu cầu cần một snapshot đầy đủ.

Plugin generator nhận danh sách dưới `output.parameters`. HTTP thành công không tự chứng minh nội dung đầy đủ. [Plugin generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Plugin/).

Nếu dùng snapshot tốt gần nhất khi nguồn lỗi, phải có giới hạn tuổi và cảnh báo rõ. Snapshot cũ có thể giữ nhầm preview đã đóng hoặc giữ quyền triển khai cho môi trường đã ngừng. Đây là một lựa chọn vận hành có đánh đổi, cần được thiết kế ở dịch vụ inventory; không giả định ApplicationSet có sẵn kho snapshot nghiệp vụ như vậy.

### 4.5. Generator kết hợp và post-selector

Phải quan sát cả đầu vào từng nhánh lẫn kết quả cuối:

| Cấu trúc | Hệ quả có thể xảy ra khi một nhánh thành công rỗng |
|---|---|
| Nhiều generator cấp ngoài | Các nhánh khác vẫn có thể sinh Application; tập cuối thiếu một vùng |
| Matrix | Một chiều rỗng có thể làm mất toàn bộ tích kết hợp hoặc các tổ hợp phụ thuộc chiều đó |
| Merge | Base rỗng làm kết quả rỗng; override rỗng thường để lại base nhưng mất giá trị override |
| Post-selector | Có thể loại hết phần tử dù lấy nguồn và render dữ liệu đều không có lỗi |

Ví dụ Merge vẫn sinh đủ 20 Application nhưng nguồn override image digest rỗng. Fleet có thể quay về giá trị base khác trước. Trong sự cố này, số lượng không giảm nhưng revision hoặc tham số triển khai đã thay đổi.

Không áp dụng cùng một mô hình “child rỗng thì parent rỗng” cho mọi generator kết hợp. [Matrix generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Matrix/), [Merge generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Merge/).

## 5. Lớp bảo vệ phải đúng đối tượng và có hiệu lực thật

### 5.1. Policy quản lý Application

`spec.syncPolicy.applicationsSync` của ApplicationSet và policy cấp controller điều chỉnh quyền tạo, cập nhật, xóa Application:

| Policy | Tạo Application | Cập nhật Application | Xóa Application vì không còn trong kết quả |
|---|---:|---:|---:|
| `sync` | Có | Có | Có |
| `create-update` | Có | Có | Không |
| `create-only` | Có | Không | Không |
| `create-delete` | Có | Không | Có |

`create-update` là lựa chọn hữu ích để ngăn cleanup tự động do tập generator co lại. Nó vẫn cho phép tạo tên mới và cập nhật spec của Application đang khớp. Nếu đầu vào đang sai cả destination, revision hoặc công thức tên, chỉ chặn xóa chưa đủ để đóng băng ảnh hưởng.

`create-only` cũng cho phép tạo Application mới. Cần ngừng mọi thao tác của ApplicationSet thì phải dùng cơ chế dừng ghi được kiểm chứng cho cách cài đặt, chẳng hạn chế độ dry-run cấp controller theo tài liệu; không gọi `create-only` là chế độ chỉ đọc. Thay cấu hình controller dùng chung có phạm vi ảnh hưởng tới nhiều ApplicationSet và cần được điều phối như một thay đổi nền tảng. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Đừng nhìn một đoạn YAML rồi kết luận đã được bảo vệ:

~~~yaml
spec:
  syncPolicy:
    applicationsSync: create-update
~~~

Trong implementation `v3.6.0` được đối chiếu, nếu không bật quyền override theo ApplicationSet, policy cấp controller vẫn được dùng. Kiểm tra `--policy`, `--enable-policy-override`, biến môi trường và cấu hình cài đặt đã render. [Hàm chọn policy v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/utils/policy.go).

Biện pháp bảo vệ nên được bật và diễn tập trước sự cố. Patch policy khi một vòng reconcile đã gửi yêu cầu xóa không thể thu hồi yêu cầu đó một cách nguyên tử.

### 5.2. Giữ workload không đồng nghĩa giữ Application

`spec.syncPolicy.preserveResourcesOnDeletion: true` dùng để tránh thêm resources finalizer theo cơ chế sinh Application của ApplicationSet. Nó hướng tới việc giữ resource triển khai khi Application bị xóa, không biến tập kết quả rỗng thành lỗi và không giữ đối tượng Application khỏi bị xóa.

~~~yaml
spec:
  syncPolicy:
    applicationsSync: create-update
    preserveResourcesOnDeletion: true
~~~

Với Application đã tồn tại, phải đọc finalizer thực tế. Không giả định việc vừa đổi parent policy đã giải quyết ngay mọi trạng thái live hoặc mọi thao tác xóa đang diễn ra. Workload còn sống sau khi Application mất vẫn có thể không còn được quản lý như trước. [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

### 5.3. Những đường xóa nằm ngoài bảo vệ co tập

Policy không cho ApplicationSet xóa do so sánh tập không phải lá chắn trước mọi tác nhân:

- Người dùng hoặc automation khác xóa trực tiếp Application.
- Parent ApplicationSet bị xóa và Kubernetes xử lý owner reference.
- Một công cụ khác thao tác finalizer hoặc namespace chứa Application.
- Application tiếp tục sync/prune workload do chính nguồn manifest của nó đổi.

Đừng xóa ApplicationSet để “dừng generator” trong lúc chưa hiểu owner reference và finalizer. Đừng xóa finalizer hàng loạt để làm dashboard hết trạng thái terminating. Những thao tác đó thay đổi vòng đời resource, có thể làm mất workload hoặc bỏ lại resource không còn được quản lý.

## 6. Runbook: ưu tiên chặn ảnh hưởng rồi phục hồi nguồn

### Bước 1 — Xác nhận đúng phạm vi và giữ bằng chứng

Ghi thời điểm, namespace, tên, UID của ApplicationSet, revision cấu hình, phiên bản controller và thời điểm lần cuối tập kết quả được xác nhận đầy đủ.

Các lệnh ví dụ dưới dùng Bash, `kubectl` và `jq`. Chọn đúng Kubernetes context trước khi chạy; namespace `argocd` và tên controller phải thay theo môi trường.

~~~bash
kubectl config current-context
kubectl -n argocd get applicationset fleet-prod -o yaml
kubectl -n argocd describe applicationset fleet-prod

kubectl -n argocd get applicationset fleet-prod -o json |
  jq '.status.conditions // []'
~~~

Để liệt kê theo owner UID thay vì đoán qua tên hoặc label:

~~~bash
appset_uid="$(kubectl -n argocd get applicationset fleet-prod \
  -o jsonpath='{.metadata.uid}')"

kubectl -n argocd get applications -o json |
  jq --arg uid "$appset_uid" '
    [.items[]
     | select(any(.metadata.ownerReferences[]?; .uid == $uid))
     | {
         name: .metadata.name,
         uid: .metadata.uid,
         deleting: .metadata.deletionTimestamp,
         finalizers: .metadata.finalizers,
         project: .spec.project,
         destination: .spec.destination,
         source: .spec.source,
         sources: .spec.sources
       }]
  '
~~~

Owner UID giúp tránh lẫn với một parent cùng tên đã bị xóa rồi tạo lại. Label vẫn hữu ích cho truy vấn nhanh nhưng không thay thế bằng chứng sở hữu.

Lưu snapshot và log trong kho sự cố có kiểm soát. Tránh đưa Secret, bearer token, URL có credential hoặc dữ liệu inventory nhạy cảm vào ticket công khai.

### Bước 2 — Xác minh có yêu cầu xóa đang chạy hay chưa

Kiểm tra `deletionTimestamp` của Application, finalizer, log controller và tình trạng workload ở cluster đích. Phân loại ít nhất ba nhóm:

| Nhóm | Trạng thái | Hướng xử lý |
|---|---|---|
| Chưa bị đánh dấu xóa | Application vẫn bình thường | Chặn reconcile gây xóa và sửa nguồn |
| Đã có deletion timestamp | Application đang kết thúc vòng đời | Điều tra finalizer và resource; không coi revert Git là hủy xóa |
| Đã mất Application hoặc workload | Đã có tác động | Phục hồi có thứ tự và đánh giá dữ liệu đã mất |

Tên được sinh lại giống trước không có nghĩa đối tượng cũ được sống lại. Đối tượng tạo mới có UID mới. Một commit rollback không thể khôi phục dữ liệu đã bị xóa khỏi database hoặc volume chỉ bằng cách tạo lại manifest.

### Bước 3 — Áp dụng lớp chặn phù hợp và xác minh hiệu lực

Nếu cần chặn việc xóa do co tập, chuyển sang `create-update` bằng quy trình đã chuẩn bị và bảo đảm policy đó có hiệu lực. Một lệnh minh họa cho môi trường đã cho phép override theo ApplicationSet:

~~~bash
kubectl -n argocd patch applicationset fleet-prod \
  --type=merge \
  -p '{"spec":{"syncPolicy":{"applicationsSync":"create-update"}}}'
~~~

Sau patch, đọc lại parent và kiểm tra controller thực sự dùng policy. Nếu một Application cấp cha đang quản lý manifest của ApplicationSet, thay đổi live có thể bị đối soát về cấu hình Git. Phải duy trì biện pháp tạm thời bằng cơ chế vận hành đã thống nhất và ghi lại thay đổi Git tương ứng.

Nếu đầu vào sai có thể cập nhật spec hoặc tạo rất nhiều tên mới, cần lớp chặn rộng hơn đã được diễn tập. Dừng riêng ApplicationSet controller không tự dừng Application controller; các Application hiện có vẫn có thể auto-sync, self-heal hoặc thực hiện operation đã khởi động. Khi cần giữ cả workload, xử lý vòng Application riêng và kiểm tra trạng thái operation.

Không dùng một lỗi cố ý ở template hay một token hỏng làm cơ chế “pause production” lâu dài. Khi lỗi vô tình được sửa, reconcile có thể tiếp tục ngay với dữ liệu vẫn sai.

### Bước 4 — Xác định nhánh lỗi và tập dữ liệu thực tế

Thu thập:

~~~bash
kubectl -n argocd logs deployment/argocd-applicationset-controller \
  --since=30m --all-containers=true

kubectl -n argocd get events \
  --field-selector involvedObject.name=fleet-prod \
  --sort-by=.metadata.creationTimestamp
~~~

Cách truy cập log phụ thuộc cách cài đặt và số replica. Không chỉ xem một pod nếu các lần reconcile có thể nằm ở replica khác; dùng hệ thống log tập trung khi có.

Kiểm tra theo thứ tự:

1. AppSet YAML live có đúng revision cấu hình được dự kiến không?
2. Lỗi ở fetch, parse, render, validate hay ghi Kubernetes?
3. Provider trả lỗi thật, `200` với `[]`, hay một tập thiếu?
4. Cùng identity của controller nhìn thấy những phần tử nào?
5. Selector, exclude, Matrix, Merge làm thay đổi tập ở bước nào?
6. Có đổi công thức tên hay destination dù số lượng không đổi không?

Đăng nhập bằng tài khoản cá nhân có quyền admin rồi thấy đủ dữ liệu không chứng minh token của controller nhìn thấy đủ. Kiểm tra quyền, scope, installation, tenant và tất cả trang kết quả theo credential thực tế; không in token ra terminal chung.

### Bước 5 — Khôi phục một nguồn có thể chứng minh là đầy đủ

Tùy nguyên nhân:

- Khôi phục credential đúng scope và endpoint.
- Revert commit sửa sai inventory, pattern, selector hoặc template.
- Phục hồi label trên đúng đối tượng đăng ký.
- Sửa plugin để báo lỗi cho dữ liệu chưa đầy đủ.
- Đợi rate-limit theo hướng dẫn provider thay vì refresh liên tục.
- Pin revision inventory tốt để có đầu vào ổn định trong thời gian điều tra, nếu generator hỗ trợ và quy trình chấp nhận.

Pin generator revision chỉ ổn định nguồn inventory tương ứng. Nếu các Application vẫn trỏ tới branch triển khai thay đổi liên tục, workload vẫn có thể nhận phiên bản mới. Muốn giữ revision workload phải kiểm soát `template.spec.source` hoặc `sources` và vòng sync riêng.

Trước khi áp dụng cấu hình đã sửa, preview bằng công cụ phiên bản tương thích:

~~~bash
argocd appset generate fleet-prod-recovered.yaml -o yaml
~~~

Lệnh nhận manifest ApplicationSet để sinh thử, không có nghĩa đã apply Application hay sync workload. Nó vẫn phụ thuộc Argo CD server, quyền gọi API và khả năng truy cập nguồn. Xem mã thoát và stderr; stdout rỗng từ một lệnh thất bại không phải kết quả sinh rỗng hợp lệ. [Tham chiếu appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Đối chiếu tập tên sinh thử với snapshot tốt và tập live. Preview phải được thực hiện trên đúng nội dung sẽ đưa vào Git, đúng namespace/project và điều kiện truy cập phù hợp. Đầu vào API động có thể đổi ngay sau preview; nó không phải khóa giao dịch cho lần reconcile tiếp theo.

### Bước 6 — Cho đối soát lại khi đang giữ lớp chặn

Sau khi đầu vào được sửa và đã đánh giá tập Application:

~~~bash
kubectl -n argocd annotate applicationset fleet-prod \
  argocd.argoproj.io/application-set-refresh=true --overwrite
~~~

Theo dõi condition mới, log sau thời điểm refresh, tập tên/UID và destination. Đợi qua một số chu kỳ phù hợp với generator và cache đang dùng. Đừng lấy một lần API trả thành công làm bằng chứng rằng một sự cố chập chờn đã chấm dứt.

Một cảnh báo biến mất nhưng tập vẫn chỉ còn 4/40 Application chưa phải phục hồi. Ngược lại, thấy đủ 40 Application live khi dùng `create-update` có thể chỉ là 36 Application cũ được giữ lại; cần kiểm tra tập sinh mới thật sự đã trở lại đủ.

### Bước 7 — Mở lại cleanup có chủ đích

Chỉ trả policy về hành vi bình thường sau khi:

- Tập sinh được xác nhận đúng, đầy đủ và ổn định.
- Mọi tên biến mất có lý do và người chịu trách nhiệm.
- Không còn Application đang xóa chưa được xử lý.
- Destination, project, revision và template thay đổi đã được đánh giá.
- Có kế hoạch phục hồi cho phần dữ liệu hoặc workload bị tác động.
- Thay đổi tạm thời và thay đổi Git đã được thống nhất.

Khi dùng `create-update`, các Application không còn trong tập sẽ tồn tại cho đến khi có thao tác cleanup khác. Ghi nhận danh sách đó như công việc còn lại. Đừng để policy tạm thời che giấu inventory sai nhiều tuần rồi bật `sync` một lần để xóa toàn bộ backlog.

## 7. Lab cô lập: lỗi render, tập rỗng và xóa chủ đích

Lab này kiểm tra vòng ApplicationSet. Không chạy lệnh sync workload trong các bước thử lỗi. Các trạng thái mô tả bên dưới là kết quả kỳ vọng để người học kiểm chứng trên môi trường của mình.

### 7.1. Chuẩn bị

Dùng cluster lab và namespace Argo CD riêng hoặc phạm vi đã được cấp. Cần:

- ApplicationSet controller và CRD tương thích với manifest.
- Policy override theo ApplicationSet đã bật và được xác minh; nếu chưa có, nhờ quản trị viên chuẩn bị môi trường lab thay vì tự sửa controller dùng chung.
- Project `empty-source-lab` cho phép repository thử nghiệm, destination `https://kubernetes.default.svc` và namespace `generator-empty-lab`.
- Một repository Git thử nghiệm có hai path hợp lệ `apps/alpha` và `apps/beta`, mỗi path chứa một ConfigMap có tên riêng.
- Credential của Argo CD đọc được repository.
- `kubectl`, quyền thao tác đúng ApplicationSet lab và quyền xem Application.

Repository `https://github.com/example/appset-empty-lab.git` là placeholder. Thay bằng repository thực tế của lab trước khi apply.

Manifest ban đầu:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: source-loss-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - workload: alpha
            state: active
          - workload: beta
            state: active
  syncPolicy:
    applicationsSync: create-update
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'empty-lab-{{.workload}}'
      labels:
        lab.example.com/scenario: source-loss
    spec:
      project: empty-source-lab
      source:
        repoURL: https://github.com/example/appset-empty-lab.git
        targetRevision: main
        path: 'apps/{{.workload}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: generator-empty-lab
~~~

Ở đây không có `automated`. `preserveResourcesOnDeletion: true` giúp giới hạn thử nghiệm xóa ở đối tượng Application nếu sau này chủ động thử; vẫn kiểm tra finalizer live trước bước xóa.

Lưu manifest đã thay URL thành `source-loss-lab.yaml`:

~~~bash
argocd appset generate source-loss-lab.yaml -o yaml
kubectl apply -f source-loss-lab.yaml

kubectl -n argocd get applications \
  -l lab.example.com/scenario=source-loss \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,DELETING:.metadata.deletionTimestamp
~~~

Kỳ vọng có `empty-lab-alpha` và `empty-lab-beta`. Lưu hai UID và owner reference. Xác nhận không có automated sync, đúng project/destination và không có operation workload đang chạy.

### 7.2. Gây lỗi render thay vì trả rỗng

Patch công thức tên để truy cập key không tồn tại:

~~~bash
kubectl -n argocd patch applicationset source-loss-lab \
  --type=json \
  -p '[{"op":"replace","path":"/spec/template/metadata/name","value":"empty-lab-{{.missingWorkload}}"}]'

kubectl -n argocd get applicationset source-loss-lab -o json |
  jq '.status.conditions // []'
~~~

Với `missingkey=error`, đây là lỗi render ở vòng sinh Application. Kỳ vọng có condition lỗi tương ứng. Hai Application cũ vẫn tồn tại và UID chưa đổi; kiểm tra thực tế thay vì chỉ nhìn condition.

Khôi phục:

~~~bash
kubectl -n argocd patch applicationset source-loss-lab \
  --type=json \
  -p '[{"op":"replace","path":"/spec/template/metadata/name","value":"empty-lab-{{.workload}}"}]'
~~~

Đợi reconcile thành công trước khi sang bước tiếp theo. Đây là fault injection của lab, không phải phương pháp pause production.

### 7.3. Tạo kết quả rỗng thành công bằng selector

Thêm selector không khớp phần tử nào:

~~~bash
kubectl -n argocd patch applicationset source-loss-lab \
  --type=json \
  -p '[{"op":"add","path":"/spec/generators/0/selector","value":{"matchLabels":{"state":"paused"}}}]'
~~~

List có hai phần tử `state: active` nhưng selector chọn `state: paused`. Đây là tình huống nguồn hợp lệ, kết quả sau lọc bằng 0.

Kiểm chứng:

~~~bash
kubectl -n argocd get applicationset source-loss-lab -o json |
  jq '{generators: .spec.generators,
       policy: .spec.syncPolicy,
       conditions: (.status.conditions // [])}'

kubectl -n argocd get applications \
  -l lab.example.com/scenario=source-loss \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,DELETING:.metadata.deletionTimestamp
~~~

Kỳ vọng khi `create-update` có hiệu lực: hai Application cũ vẫn được giữ, UID không đổi, không có deletion timestamp do co tập. Tập live có hai Application trong khi tập sinh mới bằng 0.

Có thể lấy manifest hiện tại để preview riêng; loại metadata/status do API quản lý trước khi dùng như một fixture:

~~~bash
kubectl -n argocd get applicationset source-loss-lab -o json |
  jq 'del(.status,
          .metadata.managedFields,
          .metadata.resourceVersion,
          .metadata.uid,
          .metadata.creationTimestamp)' > source-loss-empty.json

argocd appset generate source-loss-empty.json -o yaml
~~~

Xem cả mã thoát và log. Cách hiển thị kết quả 0 có thể khác giữa phiên bản CLI; không cố suy số Application từ một dòng stdout hoặc một file bị ghi rỗng do lệnh lỗi.

Nếu Application bị xóa ở bước này, dừng lab và điều tra policy hiệu lực, actor khác, owner reference và audit. Không tiếp tục với giả định manifest `create-update` chắc chắn đã được dùng.

### 7.4. Khôi phục dữ liệu khi vẫn giữ bảo vệ

~~~bash
kubectl -n argocd patch applicationset source-loss-lab \
  --type=json \
  -p '[{"op":"remove","path":"/spec/generators/0/selector"}]'
~~~

Preview và đối soát lại. Kỳ vọng tập sinh trở về hai tên, Application hiện có vẫn giữ UID cũ. Điều này chứng minh khôi phục nguồn trước khi cho phép cleanup tránh được một chu kỳ xóa rồi tạo lại trong trường hợp chưa có yêu cầu xóa.

### 7.5. Thử đường xóa trong phạm vi lab

Bước này cố ý xóa hai Application lab, không dùng trên Application production. Xác nhận lại namespace, tên, owner UID, finalizer và không có workload quan trọng. Với manifest trên, không có auto-sync và không cần triển khai workload để kiểm tra hành vi.

Thêm lại selector rỗng như bước 7.3. Sau khi xác nhận đang giữ hai Application với policy `create-update`, chủ động chuyển riêng ApplicationSet lab sang `sync`:

~~~bash
kubectl -n argocd patch applicationset source-loss-lab \
  --type=merge \
  -p '{"spec":{"syncPolicy":{"applicationsSync":"sync"}}}'
~~~

Kỳ vọng: khi policy cho phép xóa và tập sinh bằng 0, controller xóa hai Application do nó sở hữu. Đây không phải hoạt động auto-prune của workload.

Sau khi ghi nhận kết quả, khôi phục lớp bảo vệ trước rồi mới bỏ selector rỗng:

~~~bash
kubectl -n argocd patch applicationset source-loss-lab \
  --type=merge \
  -p '{"spec":{"syncPolicy":{"applicationsSync":"create-update"}}}'

kubectl -n argocd patch applicationset source-loss-lab \
  --type=json \
  -p '[{"op":"remove","path":"/spec/generators/0/selector"}]'
~~~

Hai Application được sinh lại có thể có cùng tên nhưng phải kiểm tra UID mới. So sánh với UID lưu ở bước đầu để thấy khác biệt giữa “giữ Application khi nguồn lỗi” và “tạo lại Application sau khi đã xóa”.

Dọn lab theo danh sách đối tượng đã tạo và chính sách vòng đời đã chọn. Nếu đã sync ConfigMap ở một thử nghiệm khác, `preserveResourcesOnDeletion` có thể khiến chúng còn trên cluster sau khi Application mất; phải kiểm kê và dọn riêng trong đúng namespace lab. Không mở rộng lệnh cleanup sang cả namespace Argo CD.

### 7.6. Bảng bằng chứng cần thu

| Thử nghiệm | Kết quả sinh | Policy hiệu lực | Bằng chứng cần lưu |
|---|---|---|---|
| Ban đầu | Hai Application | create-update | Hai tên, UID, owner UID |
| Thiếu key template | Lỗi render | create-update | Condition lỗi, log mới, UID còn nguyên |
| Selector không khớp | Thành công rỗng | create-update | Preview rỗng, live vẫn hai Application |
| Khôi phục selector | Hai Application | create-update | Tập tên đúng, UID cũ được giữ |
| Cho phép cleanup khi rỗng | Thành công rỗng | sync | Application bị xóa đúng phạm vi |
| Khôi phục sau xóa | Hai Application | create-update | Tên giống nhưng UID mới |

Lab dùng List để tạo tình huống xác định được. Khi chuyển sang Git, SCM hoặc plugin, bổ sung test lỗi credential, timeout, dữ liệu thiếu và phản hồi rỗng bằng môi trường giả lập riêng; không thu hồi credential production để thử.

## 8. Thiết kế phòng ngừa trước khi có sự cố

### 8.1. Tách phát hiện khỏi quyền xóa

Một thiết kế thực tế cho môi trường quan trọng:

~~~text
Thu thập inventory
    ↓
Kiểm tra snapshot đầy đủ và danh tính
    ↓
So sánh với bản đã được duyệt
    ↓
Publish inventory vào Git bằng pull request
    ↓
ApplicationSet chạy create-update
    ↓
Cleanup các tên biến mất qua một bước đánh giá riêng
~~~

Đổi lại, cleanup không còn hoàn toàn tự động và cần kiểm kê các Application được giữ. Với preview ngắn hạn có vòng đời rõ, có thể chấp nhận cleanup tự động; vẫn cần điều tra quyền API và lỗi nguồn để tránh xóa nhầm.

### 8.2. Ràng buộc nội dung trước khi publish

Cổng kiểm tra nên xem ít nhất:

- Tập tên không trùng, không đổi danh tính ngoài dự kiến.
- Không xuất hiện destination/project ngoài phạm vi được cấp.
- Tỷ lệ và danh sách Application biến mất.
- Sự biến mất của các ứng dụng quan trọng dù chỉ một phần tử.
- Revision nguồn và tham số triển khai không rơi về giá trị mặc định ngoài ý muốn.
- Dấu hiệu dữ liệu cũ, thiếu trang, đổi tenant hoặc giảm scope của token.
- Thay đổi nhạy cảm ở selector, generator, template và policy xóa.

Không “điền một phần tử giả” vào inventory chỉ để vượt điều kiện không rỗng. Nó làm mất ý nghĩa dữ liệu và vẫn không ngăn mất các phần tử thật khác.

### 8.3. Định nghĩa rỗng hợp lệ theo nghiệp vụ

Một tập preview rỗng vào cuối sprint có thể bình thường. Một fleet hệ thống thanh toán rỗng vào giữa ngày cần được xem là bất thường cho đến khi có quyết định ngừng triển khai.

Bản ghi chấp thuận một tập rỗng nên chỉ rõ:

~~~text
ApplicationSet:
Nguồn và snapshot:
Phạm vi:
Các Application dự kiến biến mất:
Lý do:
Người chịu trách nhiệm:
Thời điểm hiệu lực:
Workload và dữ liệu cần giữ:
Cách cleanup:
Cách phục hồi:
Thời điểm kiểm chứng sau thay đổi:
~~~

Chấp thuận “rỗng” cho một phạm vi không tự chấp thuận rỗng cho toàn bộ tổ chức hoặc tất cả cluster.

## 9. Quan sát đồng thời nguồn, tập sinh, Application và workload

Theo dõi bốn lớp:

| Lớp | Tín hiệu hữu ích |
|---|---|
| Nguồn | Thành công/lỗi theo identity, độ trễ, rate-limit, snapshot mới nhất, độ đầy đủ |
| Sinh Application | Số lượng và tập tên mong muốn, lỗi fetch/render, tên mới, tên biến mất |
| Application | Tập live, UID, deletion timestamp, finalizer, spec thay đổi, actor ghi/xóa |
| Workload | Resource tồn tại, readiness, lưu lượng, lỗi dịch vụ, trạng thái dữ liệu |

Các cảnh báo nên xử lý được hai kiểu sự cố:

1. `ErrorOccurred` hoặc lỗi truy cập nguồn tăng.
2. Nguồn báo thành công nhưng tập sinh giảm mạnh hoặc đổi danh tính.

Nếu chỉ có metric số Application live, `create-update` có thể làm count ổn định trong khi generator đã rỗng nhiều ngày. Nếu chỉ nhìn workload health, ứng dụng có thể vẫn Healthy vì Application cũ còn chạy với dữ liệu inventory đã lỗi thời.

Tên metric và label phụ thuộc phiên bản và hệ thống quan sát đã triển khai. Dùng endpoint/CRD/log thực tế để xây dashboard; không tự giả định có sẵn metric “desired generator count” đủ mọi nhánh. Khi cần, pipeline preview hoặc dịch vụ inventory phát metric bổ sung với snapshot ID và số phần tử đã kiểm chứng.

Đối với generator dạng Matrix hoặc nhiều nguồn, lưu số lượng theo nhánh và tập kết quả cuối. Một con số tổng không giải thích được vùng nào đã biến mất.

## 10. Những phản ứng dễ làm sự cố nặng hơn

| Phản ứng | Vấn đề | Cách xử lý đúng hướng |
|---|---|---|
| Bật tùy chọn bỏ qua lỗi cho hết cảnh báo | Có thể biến lỗi thành rỗng thành công | Xác nhận semantics, bảo vệ xóa và kiểm thử provider |
| Refresh liên tục khi API rate-limit | Tăng tải và kéo dài giới hạn | Theo retry/reset của provider, sửa lịch polling |
| Tắt prune rồi cho rằng an toàn | Không chặn xóa Application qua đường khác | Bảo vệ đúng vòng ApplicationSet và finalizer |
| Patch từng Application khi parent vẫn đối soát | Thay đổi có thể bị template ghi lại | Sửa nguồn điều khiển hoặc dùng ngoại lệ được kiểm chứng |
| Xóa parent để ngừng sinh | Có thể kích hoạt garbage collection | Dùng cơ chế dừng ghi phù hợp, hiểu owner reference |
| Gỡ finalizer hàng loạt | Làm mất quản lý vòng đời hoặc để lại resource | Điều tra từng nhóm, phục hồi kết nối và lập kế hoạch |
| Revert một commit rồi đóng incident | Tập sinh có thể chưa đủ, thao tác xóa đã bắt đầu | Đối chiếu tên, UID, deletion timestamp và workload |
| Chỉ kiểm tra count khác 0 | Bỏ sót mất một phần hoặc đổi toàn bộ tên | So sánh tập danh tính và nội dung spec |
| Dùng token admin cá nhân để chứng minh nguồn tốt | Khác identity của controller | Kiểm tra đúng credential và scope thực tế |
| Giữ create-update vô thời hạn mà không kiểm kê | Tích lũy Application không còn thuộc inventory | Có sổ theo dõi và quy trình cleanup được duyệt |

## 11. Tiêu chí hoàn tất một lần xử lý

Một incident chỉ nên đóng khi có bằng chứng cho toàn bộ chuỗi:

1. Nguyên nhân gốc ở nguồn, quyền, selector, template hoặc vòng đời được xác định.
2. Không còn lỗi thu thập hoặc dữ liệu thiếu bị ngụy trang thành thành công.
3. Tập Application mong muốn khớp với phạm vi nghiệp vụ được chấp thuận.
4. Application live có đúng danh tính, project, destination và revision.
5. Các đối tượng đang xóa đã được xử lý; resource và dữ liệu bị tác động có phương án phục hồi.
6. Workload đạt kiểm tra vận hành cần thiết.
7. Policy tạm thời, pin revision và các ngoại lệ đã được giữ có chủ đích hoặc được gỡ có kiểm chứng.
8. Có cải tiến ngăn tái diễn: test dữ liệu rỗng, kiểm tra tính đầy đủ, cảnh báo giảm tập hoặc quy trình review cleanup.

“Generator không còn báo lỗi”, “ApplicationSet condition xanh” và “các Pod vẫn chạy” là ba tín hiệu khác nhau. Cần nối chúng thành bằng chứng rằng nguồn đã đúng, tập đã đúng và hệ thống triển khai vẫn được quản lý đúng.

## 12. Câu hỏi tự kiểm tra

1. Vì sao lỗi API trả về rõ ràng đôi khi ít gây mất Application hơn HTTP thành công với danh sách rỗng?
2. Tập sinh từ 100 còn 99 có thể nghiêm trọng hơn từ 20 còn 10 trong tình huống nào?
3. Tại sao `allowEmpty: false` của Application không phải bảo vệ không-rỗng cho ApplicationSet?
4. Khi nào `create-update` chưa đủ để ngăn tác động từ inventory sai?
5. Làm sao chứng minh một policy per-ApplicationSet thật sự được controller sử dụng?
6. Vì sao lỗi validation sau sinh không nên được suy diễn giống lỗi fetch hoặc render?
7. Trong Merge, nguồn override rỗng có thể đổi hành vi mà không giảm số Application như thế nào?
8. Điều gì xảy ra nếu bật lại `sync` khi đang giữ nhiều Application ngoài tập sinh?
9. Vì sao cùng tên Application sau phục hồi không chứng minh đối tượng cũ đã được giữ nguyên?
10. Cần thu bằng chứng gì trước khi coi một tập PR rỗng là cleanup hợp lệ?

## Tài liệu tham khảo

- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/): policy và phạm vi kiểm soát thao tác Application.
- [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/): owner reference, resources finalizer và giữ workload.
- [Git Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/): nguồn inventory Git, cache và refresh.
- [Pull Request Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Pull-Request/) và [SCM Provider Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-SCM-Provider/): nguồn API và các bộ lọc.
- [Plugin Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Plugin/): hợp đồng đầu ra của plugin.
- [ApplicationSet controller v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/controllers/applicationset_controller.go), [template generation v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/controllers/template/template.go), [policy selection v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/utils/policy.go): đối chiếu hành vi với một release cụ thể.
- [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/): preview tập Application trước khi áp dụng.
