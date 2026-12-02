# Kiểm tra tác động của auto-sync khi xử lý sự cố hoặc quay lui

## 1. Thay đổi khẩn cấp vẫn nằm trong một vòng đối soát

Khi xử lý sự cố, người vận hành có thể muốn sửa một field trực tiếp trong cluster, triển khai lại revision trước hoặc tạm giữ một trạng thái để điều tra. Nếu auto-sync vẫn hoạt động và nguồn khai báo chưa thay đổi, Argo CD có thể tiếp tục đưa ứng dụng về trạng thái mà Git đang mô tả.

Ví dụ, Git đang yêu cầu `release-b`, nhưng người trực ca sửa live ConfigMap thành `emergency-a`. Với self-heal phù hợp, Argo CD có thể ghi lại `release-b`. Người vận hành nhìn thấy thay đổi “tự biến mất”, còn controller đang thực hiện đúng chính sách đã cấu hình.

Vì vậy, trước một thao tác khôi phục cần xác định cả trạng thái muốn đạt và những bộ điều khiển có quyền ghi lên trạng thái đó. Một thao tác thành công ở Kubernetes API không đồng nghĩa thay đổi sẽ được giữ lâu dài.

Bài học tập trung vào việc kiểm tra auto-sync, tạm dừng đúng phạm vi khi cần, xử lý operation đang chạy, chọn phương án khôi phục và đưa nguồn khai báo về trạng thái phù hợp trước khi bật lại automation.

## 2. Tách ba trạng thái cần đối chiếu

| Lớp thông tin | Ví dụ | Ý nghĩa khi điều tra |
|---|---|---|
| Cấu hình nguồn của Application | Theo branch `main`, Helm chart, values, override | Xác định đầu vào mà hệ thống tiếp tục sử dụng |
| Revision và kết quả operation | Lần sync gần nhất dùng commit B | Cho biết operation đã thử triển khai gì |
| Live state và chức năng | ConfigMap B, Deployment đang rollout, dịch vụ lỗi | Cho biết điều gì đang thực sự tồn tại và hoạt động |

Ba lớp này có thể không trùng nhau. Branch có thể đã tiến sang C khi operation B còn chạy. Live workload có thể chứa một phần thay đổi B dù operation thất bại. Một lần rollback có thể triển khai A nhưng Application vẫn được cấu hình theo branch chứa B.

Không dùng từ “đã quay lui” nếu chỉ có bằng chứng một request đã được chấp nhận. Cần chỉ ra revision được chọn, resource đã thay đổi và kiểm tra sau khôi phục.

Với nhiều source, ghi lại từng revision/chart/values liên quan. Một commit từ kho values không phải định danh đầy đủ của image, chart và các nguồn khác.

## 3. Kiểm tra policy và operation trước khi thao tác

Các ví dụ dùng Application `recovery-lab`, Argo CD context `lab-argocd` và Kubernetes context `lab-cluster`. Đây là tên minh họa, phải thay bằng giá trị thật của môi trường cần thao tác.

```sh
argocd app get recovery-lab --argocd-context lab-argocd --show-operation
argocd app get recovery-lab --argocd-context lab-argocd -o yaml
argocd app get recovery-lab --argocd-context lab-argocd --show-params
```

Đọc Application, project, repository/path/chart, destination, revision và các override. Sau đó kiểm tra:

- Auto-sync đang bật hay tắt thực tế?
- Self-heal, prune và allowEmpty có giá trị nào?
- Có operation đang chạy, chờ hook, chờ prune hay đang retry không?
- Retry có cho phép lấy revision mới không?
- Sync options hoặc annotation resource có thay đổi cách apply/xóa không?

Đầu ra CLI hỗ trợ xem operation, YAML và parameter override theo [tham chiếu `argocd app get`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Kiểm tra đúng Argo CD server và destination trước khi hành động. Context Argo CD của CLI thông thường chọn server quản lý; context Kubernetes chọn cluster cho từng lệnh `kubectl`. Đổi một context không tự đổi cấu hình destination của Application.

## 4. Đừng chỉ tắt self-heal rồi coi hệ thống đã được giữ nguyên

Self-heal điều khiển phản ứng với drift từ cluster theo chính sách tương ứng. Tắt self-heal có thể ngăn một số lần sửa lại live state, nhưng không đồng nghĩa tắt mọi automated sync.

Nếu nguồn có revision mới, một operation tự động vẫn có thể được khởi tạo theo điều kiện của Application và áp dụng lại những field liên quan. Với nhiều source, thay đổi ở một source có thể dẫn tới operation tác động tới resource từ nguồn khác. Tài liệu [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/) lưu ý rằng tắt self-heal không bảo đảm thay đổi live được giữ trong Application nhiều source.

Cũng không xem việc tắt prune là tạm dừng triển khai. Prune liên quan tới xóa resource không còn trong tập đích; create/update vẫn là các hành động khác. Ngược lại, tắt auto-sync không phải chính sách cấm mọi manual sync hoặc thao tác trực tiếp qua Kubernetes.

Trước khi giữ một hotfix để điều tra, hãy xác định đúng điều cần ngăn: operation mới, operation đang chạy, retry hay một controller khác. Mỗi cơ chế cần cách xử lý phù hợp, không thể suy ra từ một checkbox đơn lẻ.

## 5. Tạm dừng auto-sync bằng cấu hình rõ ràng

Theo schema hiện hành, có thể biểu diễn auto-sync tắt như sau:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: false
      prune: false
      selfHeal: true
      allowEmpty: false
```

`enabled: false` mới là dấu tắt ở ví dụ này. `selfHeal: true` được giữ để minh họa rằng các tùy chọn có thể vẫn tồn tại nhưng automated sync bị vô hiệu hóa theo field enabled. Đừng xóa field enabled rồi cho rằng vẫn tắt; `automated: {}` hoặc giá trị enabled không được đặt có thể được hiểu là bật theo schema/cơ chế hiện hành.

Với Application độc lập được quản lý trực tiếp, CLI cũng có lựa chọn:

```sh
argocd app set recovery-lab --argocd-context lab-argocd --sync-policy manual
```

Cú pháp policy được mô tả trong [tham chiếu `argocd app set`](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/). Sau thay đổi, đọc lại Application YAML để biết cấu hình thực tế; không giả định mọi tùy chọn cũ được giữ nguyên theo đúng cách của đoạn khai báo phía trên.

Đây là thao tác ảnh hưởng đến triển khai, cần nằm trong quy trình xử lý sự cố của môi trường. Hãy giới hạn đúng Application và ghi nhận thời điểm, lý do, người chịu trách nhiệm cùng điều kiện bật lại. Không dừng controller Argo CD toàn hệ thống chỉ vì một ứng dụng cần được kiểm soát riêng.

Trên phiên bản cũ, kiểm tra CRD và tài liệu tương ứng thay vì áp dụng field mới rồi suy luận nó đã có hiệu lực.

## 6. Tìm đúng nơi quản lý Application

Một Application có thể được tạo trực tiếp, sinh bởi ApplicationSet hoặc được một Application cha quản lý từ Git. Khi đó, thay đổi ở object con có thể bị bộ quản lý phía trên ghi lại.

| Nguồn quản lý | Nơi cần xem xét thay đổi policy |
|---|---|
| Application độc lập được quản lý trực tiếp | Cấu hình Application và quy trình cập nhật đang dùng |
| Application khai báo trong Git | File/nguồn quản lý Application đó |
| ApplicationSet sinh Application | Template/generator hoặc cơ chế tạm thay đổi đã thiết kế |
| Application cha quản lý Application con | Manifest con và hành vi sync của cha |

Đối với ApplicationSet, tài liệu có cơ chế `ignoreApplicationDifferences` để cho phép một số field của Application sinh ra được thay đổi tạm thời. Việc cho phép này phải được thiết kế đúng field và đúng phạm vi; không thêm một ignore rộng cho mọi Application trong lúc chỉ cần xử lý một ứng dụng. Xem [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Nếu hệ thống chưa có cơ chế tạm dừng riêng, sửa nguồn quản lý phù hợp và xác nhận Application live không bị bật lại sau reconcile. Không dựa vào việc sửa thành công một lần rồi ngừng quan sát.

Tắt automated sync của Application cha không nhất thiết tắt automated sync đã cấu hình bên trong Application con. Cần kiểm tra từng lớp điều khiển liên quan đến workload đang khôi phục.

## 7. Auto-sync tắt không chứng minh operation hiện tại đã dừng

Operation đã khởi tạo có thể tiếp tục áp dụng resource, chờ health hoặc chạy retry theo strategy đã lưu. Sau khi đổi policy, đọc operation đang chạy và xác định có cần để nó hoàn thành hay chủ động chấm dứt.

```sh
argocd app get recovery-lab --argocd-context lab-argocd --show-operation
```

Nếu phải dừng một operation cụ thể đang gây tác động ngoài ý định, Argo CD có lệnh:

```sh
argocd app terminate-op recovery-lab --argocd-context lab-argocd
```

Xem [tham chiếu terminate-op](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/) và kiểm tra đúng operation trước khi sử dụng. Sau yêu cầu, theo dõi trạng thái đến khi hiểu rõ kết quả dừng; không kết luận chỉ vì CLI đã trả về.

Terminate không tự hoàn tác những resource đã cập nhật, những Pod đã được tạo hoặc những lệnh gọi ra hệ thống bên ngoài. Các controller của Kubernetes vẫn có thể tiếp tục xử lý object hiện có theo logic của chúng.

Tương tự, sửa retry policy của Application không được dùng làm bằng chứng rằng chuỗi retry đã bắt đầu sẽ lập tức biến mất. Đọc strategy và phase thực tế của operation. Không xóa status hoặc field nội bộ để làm dấu hiệu đang chạy biến mất khỏi UI.

## 8. HPA, operator và các nguồn ghi khác vẫn hoạt động

Argo CD chỉ là một thành phần có thể ghi vào cluster. Tạm dừng auto-sync không dừng Deployment controller, HPA, operator, Job controller hoặc công cụ triển khai khác.

Ví dụ, sửa replica của workload do HPA quản lý có thể bị HPA điều chỉnh tiếp. Sửa một Deployment là con của custom resource có thể bị operator đối soát từ cấu hình CR. Khi đó, việc live field đổi lại không nhất thiết do Argo CD.

Điều tra theo quan hệ sở hữu và bằng chứng: events, managedFields, ownerReferences, trạng thái controller và log liên quan. Không gán mọi thay đổi tự động cho một hệ thống chỉ vì Application đang dùng GitOps.

Nếu cần thay đổi khẩn cấp, chọn đúng cấp khai báo của field. Giữ chính sách HPA trong HPA, cấu hình operator ở CR phù hợp và cấu hình ứng dụng ở nguồn được quản lý. Tránh tạo hai vòng điều khiển cùng tranh một field rồi liên tục sửa ngược nhau.

Tạm dừng một vòng đối soát không phải đóng băng toàn bộ hệ thống. Kế hoạch khôi phục phải liệt kê rõ những thành phần vẫn tiếp tục hoạt động và các tác động đã được gửi trước đó.

## 9. Chọn khôi phục qua Git hoặc rollback operation

Hai hướng thường gặp cần được phân biệt:

| Hướng xử lý | Điều đạt được | Việc vẫn phải làm |
|---|---|---|
| Tạo commit khôi phục/sửa nguồn | Nguồn khai báo mô tả trạng thái muốn đạt lâu dài | Render, review diff, triển khai và kiểm tra dữ liệu/chức năng |
| Rollback về deployment history | Triển khai lại đầu vào của bản ghi được chọn | Kiểm tra source hiện hành, automation, dữ liệu và phần thay đổi còn lại |

Theo tài liệu Argo CD, rollback không thực hiện được khi automated sync đang bật. Vì vậy, nếu chọn cơ chế rollback, cần kiểm tra auto-sync đã tắt thực tế cùng operation hiện tại trước khi gửi yêu cầu.

Xem history:

```sh
argocd app history recovery-lab --argocd-context lab-argocd
```

Chọn bằng nội dung và revision, không đoán số ID:

```sh
argocd app rollback recovery-lab HISTORY_ID_DA_KIEM_TRA --argocd-context lab-argocd
```

Thay chỗ giữ chỗ bằng History ID thật. Lệnh history và rollback được mô tả trong [tham chiếu history](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_history/) và [tham chiếu rollback](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_rollback/).

Rollback không tự tạo một commit revert trong Git. Nếu nguồn vẫn mô tả trạng thái gây sự cố, một operation tương lai sau khi bật lại automation có thể triển khai trạng thái đó theo điều kiện hiện hành. Phải đưa cấu hình nguồn về mục tiêu được chấp nhận hoặc chọn một đầu vào được kiểm soát.

Việc triển khai lại manifest cũ cũng không bảo đảm đảo ngược migration database, khôi phục dữ liệu đã xóa hoặc hoàn tác tác động ra dịch vụ bên ngoài. Đánh giá tính tương thích dữ liệu trước khi chọn hướng quay lui.

## 10. Kiểm tra phạm vi thay đổi trước khi khôi phục

Một revision trước có thể khôi phục image nhưng đồng thời loại bỏ resource vừa được tạo, thay đổi schema hoặc yêu cầu cấu hình không còn tương thích. Vì vậy, xem manifest và diff theo revision muốn triển khai.

```sh
argocd app manifests recovery-lab --argocd-context lab-argocd
argocd app diff recovery-lab --argocd-context lab-argocd
```

Hai lệnh không có cờ revision ở đây xem theo cấu hình nguồn hiện tại. Nếu định triển khai revision khác, dùng tùy chọn đúng phiên bản để kiểm tra chính đầu vào đó; không duyệt diff của branch hiện tại rồi triển khai một commit khác mà chưa xem xét.

Đọc cả tập create/update/delete dự kiến, sync options, hook và thao tác prune. Không thêm force, replace hoặc prune chỉ để lệnh khôi phục dễ hoàn thành. Các tùy chọn này có thể làm vòng đời resource và tác động dữ liệu thay đổi. Xem [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Với Application nhiều source, cần một tập đầu vào tương thích thay vì chỉ hạ một chart version rồi giữ values mới không được kiểm tra. Với source theo branch hoặc tag di chuyển, ghi lại revision đã giải quyết thực tế.

Nếu tài nguyên đã bị xóa, việc tạo lại cùng tên không đồng nghĩa cùng danh tính UID hoặc cùng dữ liệu. Kiểm tra các tham chiếu, credential, storage và dịch vụ liên quan theo hợp đồng ứng dụng.

## 11. Bài thực hành: hotfix bị self-heal ghi lại rồi khôi phục qua Git

### Điều kiện chuẩn bị

Dùng Application độc lập `recovery-lab`, trỏ tới thư mục Git `labs/recovery` trên branch lab riêng. Destination namespace `recovery-lab` đã tồn tại. Application chỉ quản lý ConfigMap minh họa trong bài, không có hooks, tài nguyên lưu trữ hoặc dịch vụ dùng chung.

Argo CD context `lab-argocd` và Kubernetes context `lab-cluster` là tên minh họa. Chỉ thay bằng context của lab đã xác nhận. Bài có thao tác sửa live ConfigMap để quan sát drift; các giá trị “bad” và “emergency” chỉ là chuỗi dữ liệu, không gây ra một sự cố ứng dụng thật.

Policy của Application được quản lý ở nơi riêng đã biết. Nếu dùng Git để quản lý Application, file policy không được vô tình đặt trong thư mục workload rồi tạo thêm một Application tự quản lý sai phạm vi.

### Bước 1: triển khai trạng thái A

Đặt automated policy:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
      allowEmpty: false
```

Trong nguồn workload, tạo `configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: recovery-demo
data:
  release: stable-a
```

Commit/push A, chờ automated sync. Xác nhận operation thành công và live ConfigMap có `stable-a`:

```sh
argocd app get recovery-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n recovery-lab get configmap recovery-demo -o yaml
```

Manifest không đặt namespace nên cần xác nhận Application đưa resource vào namespace lab đúng như dự kiến.

### Bước 2: đưa nguồn tới trạng thái B

Đổi `data.release` thành `bad-b`, commit/push B rồi chờ automated sync. Ghi lại revision operation và đọc live ConfigMap để xác nhận B.

Ở đây “bad” chỉ đánh dấu trạng thái muốn khôi phục trong bài. Không có Deployment hoặc kiểm tra nghiệp vụ, nên không kết luận health đang phát hiện một sự cố thật từ chuỗi này.

### Bước 3: sửa live khi self-heal vẫn bật

Tạo file cục bộ `emergency-patch.json` với nội dung:

```json
{"data":{"release":"emergency-a"}}
```

Thực hiện patch đúng ConfigMap lab:

```sh
kubectl --context lab-cluster -n recovery-lab patch configmap recovery-demo --type merge --patch-file emergency-patch.json
kubectl --context lab-cluster -n recovery-lab get configmap recovery-demo -o yaml
```

Sau khi Argo CD phát hiện drift và xử lý theo policy, đọc lại ConfigMap cùng operation. Kỳ vọng dữ liệu được đưa về `bad-b` từ nguồn. Thời điểm phụ thuộc cấu hình hệ thống; không đặt một số giây cố định rồi xem đó là cam kết.

Nếu không thấy thay đổi quay về, kiểm tra policy thực tế, trạng thái reconcile, quyền, ignore rules và operation. Không suy luận tự động rằng self-heal bị lỗi.

### Bước 4: tạm dừng đúng Application và xác nhận trạng thái

Cập nhật policy qua nơi quản lý thành `automated.enabled: false`, giữ các tùy chọn khác theo ý định. Với Application độc lập quản lý trực tiếp, có thể dùng đường CLI manual policy đã giới thiệu, rồi kiểm tra YAML thực tế.

```sh
argocd app get recovery-lab --argocd-context lab-argocd -o yaml
argocd app get recovery-lab --argocd-context lab-argocd --show-operation
```

Bài lab chỉ tiếp tục khi auto-sync đã tắt thực tế và không còn operation đang áp dụng/retry có thể ghi lại ConfigMap. Không tự terminate một operation chưa hiểu; ở lab nhỏ, xác nhận operation nền đã hoàn thành trước thao tác tiếp theo.

### Bước 5: tạo thay đổi live tạm thời trong phạm vi đã kiểm soát

Dùng lại patch file:

```sh
kubectl --context lab-cluster -n recovery-lab patch configmap recovery-demo --type merge --patch-file emergency-patch.json
argocd app get recovery-lab --argocd-context lab-argocd --refresh
kubectl --context lab-cluster -n recovery-lab get configmap recovery-demo -o yaml
```

Kỳ vọng live là `emergency-a`, còn nguồn vẫn `bad-b`, nên Application có thể báo `OutOfSync`. Đây là trạng thái tạm thời đã biết, không phải trạng thái kết thúc cần che đi.

Quan sát chỉ chứng minh những gì xảy ra trong điều kiện lab hiện tại. Nó không bảo đảm sẽ không có người hoặc controller khác thay đổi resource sau đó.

### Bước 6: đưa trạng thái khôi phục về Git

Sửa file nguồn `configmap.yaml` thành:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: recovery-demo
data:
  release: emergency-a
```

Commit/push C và ghi rõ lý do khôi phục. Trong lúc auto-sync vẫn tắt, refresh để Argo CD nhận đầu vào mới rồi xem manifest/diff:

```sh
argocd app get recovery-lab --argocd-context lab-argocd --refresh
argocd app manifests recovery-lab --argocd-context lab-argocd
argocd app diff recovery-lab --argocd-context lab-argocd
```

Xác nhận tập đích đã mô tả `emergency-a` ở revision C. Nếu live đã khớp thì phần diff dữ liệu có thể trống; điều quan trọng là Git và live không còn mô tả hai mục tiêu mâu thuẫn.

Trong lab, có thể gửi một manual sync toàn Application tới đầu vào C đã kiểm tra để xác nhận luồng triển khai và kết quả operation:

```sh
argocd app sync recovery-lab --argocd-context lab-argocd
argocd app get recovery-lab --argocd-context lab-argocd --show-operation
```

Đừng dùng diff C để duyệt operation nếu branch đã nhận thêm thay đổi khác. Khi cần định danh chắc chắn, chọn revision cụ thể phù hợp với phiên bản CLI và kiểm tra đúng revision đó.

### Bước 7: bật lại automation sau khi nguồn đã đúng

Trước khi bật, xác nhận policy nguồn có thẩm quyền, trạng thái muốn giữ là C và không còn resource cần xóa/cập nhật ngoài dự kiến. Sau đó khôi phục automated policy theo mục tiêu của lab:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
      allowEmpty: false
```

Đọc lại Application, operation và live ConfigMap sau khi chính sách có hiệu lực. Kỳ vọng không quay về `bad-b` vì nguồn hiện hành đã mô tả `emergency-a`.

Bài không yêu cầu xóa namespace hoặc Application. Ghi lại policy cuối, revision C và kết quả quan sát để người tiếp theo không tưởng automation vẫn đang tạm dừng.

## 12. Nếu chọn rollback theo history trong một lượt thử riêng

Bài chính dùng commit khôi phục C. Nếu muốn thực hành cơ chế rollback, dùng một lượt riêng với hai deployment history đã xác nhận A/B, tắt auto-sync đúng nơi và xác nhận không còn operation đang chạy trước khi chọn History ID của A.

Sau rollback, đọc live ConfigMap và operation để xác nhận đầu vào A đã được áp dụng. Sau đó xem cấu hình nguồn hiện tại. Nếu nguồn vẫn chứa B, ghi nhận rõ rằng cluster đang A còn target theo Git có thể là B.

Không bật lại automation ngay trong trạng thái mâu thuẫn đó. Đưa mục tiêu A hoặc bản sửa phù hợp về nguồn, hoặc cập nhật cấu hình nguồn tới đầu vào đã được kiểm soát, rồi kiểm tra lại trước khi tiếp tục.

Không dùng `kubectl rollout undo` cho một Deployment như bằng chứng rằng Application GitOps đã được cập nhật. Đó là thao tác ở một lớp khác; nguồn, các resource phụ thuộc và những operation tiếp theo vẫn cần được đối chiếu.

Với dữ liệu thật, xác minh việc chạy code cũ với schema/dữ liệu hiện tại có được hỗ trợ hay không. Một rollback Kubernetes thành công có thể vẫn tạo ra lỗi nghiệp vụ nếu giả định tương thích không còn đúng.

## 13. Điều kiện bật lại và kiểm chứng sau đó

Trước khi bật lại, cần có bằng chứng cho các điểm sau:

1. Nguồn khai báo và đầu vào render mô tả trạng thái muốn giữ.
2. Không có operation cũ/retry chưa được hiểu có thể tiếp tục tạo tác động.
3. Live resource, health và kiểm tra chức năng phù hợp với mục tiêu khôi phục.
4. Cấu hình prune, self-heal, retry và sync options đã được xem xét.
5. Nguồn quản lý Application không ghi lại một policy trái với dự định.
6. Những thay đổi khẩn cấp ngoài Git đã được hợp thức hóa hoặc có kế hoạch xử lý rõ.

Sau khi bật, quan sát đủ để thấy chính sách được áp dụng và nguồn được nhận. Kiểm tra revision so sánh cùng revision operation, không chỉ một màu tổng hợp trong UI.

`Synced` là kết quả so sánh theo quy tắc Argo CD; `Healthy` là đánh giá health của các resource theo cơ chế đã cấu hình. Hai tín hiệu đó cần được bổ sung bằng kiểm tra traffic, dữ liệu và chức năng liên quan trong sự cố thật.

Sync windows cũng có thể ảnh hưởng operation mới và operation đang chạy theo cấu hình phiên bản, bao gồm lựa chọn overrun ở hệ thống hỗ trợ. Không coi cửa sổ thời gian là một sự bảo đảm chung rằng toàn bộ việc ghi đã dừng. Xem [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/).

## 14. Ghi nhận sự cố để tránh tái triển khai nguyên nhân cũ

Biên bản cần nêu Application/destination, policy ban đầu, revision gây sự cố, operation đang chạy khi can thiệp, thao tác tạm dừng, trạng thái live đã đổi, phương án khôi phục và policy cuối cùng.

Một ví dụ ngắn cho lab:

> B được tự đồng bộ và self-heal ghi lại giá trị live bị sửa. Đã tắt auto-sync của Application độc lập, xác nhận operation cũ hoàn thành, rồi đặt live thành emergency-a. Commit C đưa cùng trạng thái vào nguồn. Đã kiểm tra target/live C và bật lại auto-sync; ConfigMap giữ emergency-a theo nguồn mới.

Cách ghi này giải thích vì sao hotfix ban đầu không được giữ và vì sao bật lại automation không tái đưa B lên cluster. Câu “rollback xong” không cung cấp đủ thông tin đó.

Nếu chưa bật lại, ghi rõ lý do và điều kiện còn thiếu cùng người chịu trách nhiệm. Không để auto-sync bị tắt vô thời hạn chỉ vì sự cố đã hết triệu chứng; khi nguồn và live tiếp tục thay đổi độc lập, lần phát hành sau sẽ khó kiểm soát hơn.

## 15. Câu hỏi tự kiểm tra

1. Vì sao sửa live resource có thể bị Argo CD ghi lại khi self-heal hoạt động?
2. Tắt self-heal khác gì tắt automated sync, đặc biệt với nhiều source?
3. Sau khi đổi policy sang tắt auto-sync, thông tin nào chứng minh operation cũ đã kết thúc?
4. Nếu ApplicationSet quản lý Application, vì sao sửa object con một lần chưa đủ?
5. Rollback theo history có tự tạo commit sửa nguồn không?
6. Khi nào bật lại auto-sync có thể đưa trạng thái gây sự cố trở lại?
7. HPA/operator vẫn có thể làm gì sau khi Argo CD auto-sync đã tắt?
8. Vì sao nguồn, revision operation và live state phải được ghi riêng trong biên bản khôi phục?

Xử lý sự cố dưới auto-sync cần kiểm soát cả ý định khai báo và các operation đang thực thi. Một lần khôi phục chỉ thực sự ổn định khi trạng thái được kiểm chứng, nguồn quản lý phù hợp và automation tiếp tục hoạt động theo mục tiêu đã chấp nhận.