# Đọc diff giữa manifest mong muốn và đối tượng đang chạy

## Mục tiêu bài học

Sau bài này, bạn có thể xác định target và live trong một bản diff, đọc thay đổi theo tài nguyên/field và phân biệt thay đổi source đang chờ sync với sai lệch trên cluster. Bạn cũng sẽ biết khi nào cần kiểm tra controller, default, ignore rules hoặc lỗi render trước khi quyết định xử lý.

Bài thuộc chương **Đối chiếu và sai lệch** của module `DEVOPS_ARGO_CD`. Diff là bằng chứng về sự khác nhau tại thời điểm quan sát, chưa tự giải thích ai đã thay đổi hoặc hệ thống nên được sửa theo hướng nào.

## 1. Diff đặt desired và live cạnh nhau

**Desired/target** là manifest Argo CD sinh từ source và cấu hình Application đang xét. **Live** là đối tượng hiện có ở cluster đích theo dữ liệu quan sát của hệ thống.

```mermaid
flowchart TD
    G[Source, revision và đầu vào render] --> D[Manifest mong muốn]
    K[Kubernetes API và tài nguyên live] --> L[Trạng thái quan sát]
    D --> C[So sánh theo cơ chế Argo CD]
    L --> C
    C --> F[Diff và trạng thái sync]
```

Ví dụ Git yêu cầu ConfigMap có featureMode passive, nhưng live đang là active. Diff cho thấy hai giá trị không khớp. Muốn kết luận đây là sửa trực tiếp trên cluster hay desired vừa đổi, cần thêm source revision, lịch sử và dấu vết thao tác.

Cũng cần đọc đúng đối tượng. Một Application có thể quản lý Deployment, còn Pod do controller tạo ra có nhiều metadata/spec được bổ sung. Không dùng một Pod bất kỳ thay cho Deployment target rồi gọi mọi khác biệt là drift của source.

## 2. Bắt đầu từ ngữ cảnh Application và revision

Các lệnh quan sát:

```bash
argocd app get catalog-diff-lab --refresh
argocd app get catalog-diff-lab --show-operation
argocd app history catalog-diff-lab
argocd app diff catalog-diff-lab
```

Ghi nhận Application, cluster/namespace, nguồn, revision thực tế được so sánh và operation gần nhất. Với multiple sources, ghi tổ hợp revision của từng nguồn thay vì một SHA đơn.

Đầu nhánh đã tới commit mới không có nghĩa commit đó đã được triển khai. Manual sync có thể để desired mới khác live một cách dự kiến. Ngược lại, nguồn không đổi nhưng live đổi là một hướng điều tra drift.

Lệnh app diff so target với live, có thể dùng công cụ diff bên ngoài theo cấu hình CLI. Command Reference cũng phân biệt mã thoát có diff với lỗi chung. [app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

Đừng để pipeline hiểu mọi mã thoát khác 0 là lỗi render, hoặc hiểu có diff là chắc chắn cần sync ngay.

## 3. Đọc chiều diff trước khi đọc dấu cộng/trừ

Trong ví dụ sau, bài **quy ước live ở bên cũ, desired ở bên mới**:

```diff
--- live
+++ desired
 data:
-  featureMode: active
+  featureMode: passive
```

Cách đọc là: để live đi về desired trong ví dụ, field featureMode sẽ từ active thành passive.

Không nói “Git vừa thêm passive” chỉ vì thấy dấu cộng. Đây là phép so hai trạng thái, không nhất thiết là Git commit diff. Desired có thể đã tồn tại từ trước, còn live mới bị sửa.

Trong UI/CLI thật, xác nhận nhãn Live/Desired, header và quy ước của công cụ đang dùng. Không mặc định màu đỏ luôn là trạng thái đang chạy hoặc cột trái luôn là Git trong mọi màn hình.

Nếu thay công cụ qua cấu hình diff bên ngoài, định dạng có thể khác. Điều bất biến cần hiểu là field nào có giá trị ở mỗi phía, không phải màu hoặc số thứ tự dòng.

## 4. Đọc theo định danh tài nguyên rồi mới đọc từng field

Với mỗi resource, xác định:

```text
Cluster đích
Group / kind
Namespace nếu tài nguyên có namespace
Name
```

Sau đó phân loại:

| Tình huống | Ý nghĩa cần kiểm tra |
| --- | --- |
| Có desired, chưa có live | Tài nguyên cần tạo hoặc chưa được quan sát ở đúng đích |
| Có live, không còn desired | Tài nguyên ngoài tập desired hiện tại theo phạm vi tracking |
| Cùng định danh, khác field | Cần đọc giá trị và bên sở hữu field |
| Đổi tên/namespace | Có thể là đối tượng mới và đối tượng cũ riêng biệt |

Đổi tên ConfigMap từ catalog-config sang catalog-settings không phải một phép rename đơn giản trên đối tượng Kubernetes. Cần xem consumer/reference và policy xử lý bản cũ.

Tài nguyên dư trong Application cũng không có nghĩa mọi đối tượng khác trong namespace đều thuộc Application và được phép xóa. Tracking, nguồn sở hữu và phạm vi quyền cần được xác định riêng.

## 5. Ưu tiên field có tác động hành vi và vòng đời

| Nhóm | Ví dụ cần đọc |
| --- | --- |
| Workload | Image, replicas, args, env, resources và probes |
| Liên kết | Selector, Pod labels, tên Secret/ConfigMap, service account |
| Mạng | Service port/type, Ingress host/path/TLS, NetworkPolicy |
| Quyền | Role/ClusterRole, binding và security context |
| Dữ liệu | PVC, storageClass, mount và field cấu hình ứng dụng |
| Vòng đời | Resource thêm/bỏ, hook, finalizer và định danh thay đổi |

Một diff chỉ một dòng có thể quan trọng: image digest khác, RoleBinding mở thêm quyền hoặc reference chuyển sang một Secret khác.

Ngược lại, nhiều dòng metadata có thể là dữ liệu runtime khi bạn so YAML thô. Số dòng thay đổi không phải thước đo rủi ro; cần giải thích field tạo tác động gì.

Nếu nhìn thấy resource bị loại khỏi desired, review policy prune và retention trước khi sync. Diff không tự chứng minh việc xóa là ý định đúng hoặc sẽ không ảnh hưởng dữ liệu.

## 6. Desired mới chưa sync và live drift cần được phân biệt

### Source có thay đổi đã review

```text
Lần sync thành công trước: featureMode passive
Git mới yêu cầu:          featureMode active
Live vẫn là:             passive
```

Đây có thể là thay đổi mong muốn đang chờ triển khai. Không gọi người sửa live là nguyên nhân khi chưa có bằng chứng.

### Source giữ nguyên, live bị thay

```text
Git vẫn yêu cầu: passive
Live bị sửa:     active
```

Đây là một dạng sai lệch cần điều tra, nếu thay đổi không thuộc cơ chế controller được thiết kế quản lý.

Để phân biệt, đối chiếu revision, operation/history, PR và audit/event phù hợp. Diff tự nó không ghi lại toàn bộ lịch sử dẫn tới hai giá trị đang có.

Khi thay đổi trực tiếp là xử lý sự cố được chấp thuận, vẫn cần quyết định desired bền vững ở nguồn sở hữu. Không mặc định mọi giá trị live đều nên đưa vào Git hoặc mọi trường hợp đều nên lập tức ghi đè live.

## 7. Default và controller có thể làm live khác source thô

Kubernetes API và controller có thể thêm/default/chỉnh field. Admission webhook hoặc operator cũng có thể tham gia. Một file YAML từ Git và kết quả `kubectl get -o yaml` vì vậy thường không giống từng byte.

Các field như uid, resourceVersion, managedFields và status có ý nghĩa runtime/field management. Không copy toàn bộ chúng vào source để làm mất diff thô.

Tài liệu Argo CD nêu những nguyên nhân diff như field không hợp lệ bị API loại bỏ, dữ liệu template thay đổi giữa lần render và controller sắp xếp lại list. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

Tuy vậy, không gọi mọi khác biệt do controller là nhiễu được phép bỏ qua. Cần xác định controller nào có thẩm quyền trên field đó, hành vi có đúng thiết kế và cấu hình source có đang cạnh tranh không.

Ví dụ, replica do HPA quản lý cần chính sách sở hữu phù hợp; xóa replicas khỏi diff mà không đánh giá sync có thể chỉ che một cuộc tranh chấp chưa giải quyết.

## 8. Diff Argo CD không chỉ là so hai chuỗi YAML

Argo CD có các chiến lược và bước xử lý để tính khác biệt. Tùy cấu hình/phiên bản, phép so có thể dùng thông tin apply trước đó hoặc dự đoán trạng thái qua server-side dry-run. [Diff Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/diff-strategies/).

Vì vậy:

- Hai file raw có khác biệt không có nghĩa Argo CD nhất thiết báo OutOfSync vì chính các dòng đó.
- Một bản diff của Argo CD không hiển thị mọi metadata runtime như YAML live thô.
- Cần biết strategy và cấu hình so sánh trước khi kết luận công cụ đã bỏ sót field.

Server-side diff là cơ chế dự đoán/so sánh, khác một operation sync thực sự. Khả năng tham gia của default/validation/mutation còn phụ thuộc cơ chế và tùy chọn hiện hành; không mặc định mọi webhook luôn được phản ánh đầy đủ trong mọi phép so.

Bài này không yêu cầu đổi diff strategy. Mục tiêu trước tiên là đọc đúng phép so mà hệ thống đang thực hiện.

## 9. Ignore rules giới hạn điều bạn có thể kết luận

Application hoặc cấu hình hệ thống có thể bỏ qua một số field khi tính diff. Ví dụ minh họa:

```yaml
ignoreDifferences:
  - group: apps
    kind: Deployment
    name: catalog
    namespace: catalog-lab
    jsonPointers:
      - /spec/replicas
```

Khi có rule phù hợp, trạng thái Synced không tự chứng minh replicas live bằng giá trị source. Cần xem chính sách đã bỏ qua field nào và lý do.

Mặc định, ignoreDifferences phục vụ so sánh; việc tôn trọng field bỏ qua trong sync là vấn đề riêng với tùy chọn RespectIgnoreDifferences và các điều kiện hỗ trợ. [Respect Ignore Differences](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#respect-ignore-differences-configs).

Không mở ignore rộng chỉ vì diff gây khó chịu. Trước khi thêm rule, xác định field, manager/controller, phạm vi resource và hành vi sync cần có.

Tương tự, IgnoreExtraneous liên quan tác động trạng thái của resource dư, không phải một chính sách giữ resource khỏi prune. Đừng suy luận vòng đời từ việc UI đã hết báo khác biệt.

## 10. Secret và dữ liệu bị che cần kênh kiểm tra phù hợp

Command Reference của app diff nêu Kubernetes Secret bị bỏ qua trong diff. Những màn hình/công cụ khác cũng có thể che giá trị nhạy cảm theo cơ chế riêng.

Vì vậy, “không thấy Secret đổi” không đủ để kết luận Secret bằng nhau, credential còn hiệu lực hoặc workload đã nhận giá trị mới. Cần kiểm tra qua kênh được phép với dữ liệu tối thiểu phục vụ điều tra.

Không in hoặc giải mã Secret thật vào log rộng để minh họa diff. Khi lưu manifest từ local hoặc những công cụ có thể xuất dữ liệu rõ, áp dụng quyền bảo vệ tương ứng.

Bài thực hành dưới đây chỉ dùng ConfigMap chứa chuỗi không nhạy cảm để bạn đọc được cả hai phía mà không cần xử lý credential.

## 11. Chuẩn bị bài lab ConfigMap với manual sync

Trong repository thực hành, file `apps/catalog-diff/lab/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-diff-demo
  namespace: catalog-lab
data:
  featureMode: passive
  logLevel: info
```

Application minh họa:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-diff-lab
  namespace: argocd
spec:
  project: platform-lab
  source:
    repoURL: https://git.example.com/platform/gitops-demo.git
    targetRevision: main
    path: apps/catalog-diff/lab
    directory: {}
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

Thay URL bằng nguồn thật, chuẩn bị project/quyền/namespace và xác nhận không có Application khác quản lý ConfigMap này. Chưa bật automated sync trong ví dụ; kiểm tra policy thực tế nếu Application được một controller khác sinh/quản lý.

Đưa cấu hình vào Argo CD theo quy trình lab, review manifest/diff rồi sync lần đầu khi được phép. Đọc operation và ConfigMap tại đúng cluster. Ghi nhận source revision và giá trị passive làm baseline.

## 12. Tạo một sai lệch có chủ đích rồi đọc bằng chứng

Bước này chỉ dành cho ConfigMap lab đã chuẩn bị và context thật đã kiểm tra. Thay `lab-cluster` bằng kubeconfig context đích; không thực hiện trên resource production:

```bash
kubectl --context lab-cluster -n catalog-lab patch configmap catalog-diff-demo --type merge -p '{"data":{"featureMode":"active"}}'
```

Lệnh thay live trong bài thử, không đổi file Git. Nếu policy tự sửa drift đang bật ngoài dự định, thay đổi có thể nhanh chóng bị đối soát lại; cần kiểm tra policy thay vì kết luận diff không hoạt động.

Quan sát:

```bash
argocd app get catalog-diff-lab --refresh
argocd app manifests catalog-diff-lab --source git
argocd app manifests catalog-diff-lab --source live
argocd app diff catalog-diff-lab
```

CLI manifests hỗ trợ chọn target từ nguồn và live. [app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Dữ kiện cần giải thích là target vẫn passive, live active, logLevel không đổi và Git revision baseline không có thay đổi liên quan. Bài không có workload đọc ConfigMap, nên không suy ra hành vi ứng dụng từ việc ConfigMap đã đổi.

## 13. Khôi phục bài lab và so với tình huống desired mới

Sau khi ghi nhận diff, đưa resource lab về desired bằng quy trình sync đang được phép:

```bash
argocd app sync catalog-diff-lab
```

Đọc operation, refresh và xác nhận featureMode live về passive. Một lần yêu cầu sync chưa đủ; cần kết quả thực tế và không có lỗi apply/quyền.

Tiếp theo có thể review thay đổi **Git** để desired thành active trong khi manual sync chưa chạy. Lúc đó live vẫn passive, target active. Diff có nguồn gốc khác tình huống live bị patch dù cùng field và cùng hai giá trị.

Qua hai lượt, hãy ghi rõ:

```text
Revision/desired đã đổi chưa?
Live đổi do thao tác nào đã biết?
Operation sync đã thực hiện gì?
Field nào hiện còn khác?
```

Refresh cập nhật quan sát; sync có thể thay cluster. Không dùng hai thao tác như hai tên gọi tương đương. Automated sync và selfHeal là các policy điều khiển hành động theo điều kiện, không phải hệ quả bắt buộc chỉ vì có diff. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 14. Synced, OutOfSync và health trả lời các câu hỏi khác nhau

| Trạng thái/kết quả | Điều có thể hiểu |
| --- | --- |
| OutOfSync | Có khác biệt được hệ thống tính là lệch so với target |
| Synced | Các field/resource được so đang phù hợp theo quy tắc hiện hành |
| Healthy/Degraded | Đánh giá sức khỏe tài nguyên theo cơ chế hỗ trợ |
| Operation Succeeded/Failed | Kết quả thao tác cụ thể đã chạy |
| Kiểm tra chức năng đạt | Bằng chứng riêng về hành vi ứng dụng cần kiểm tra |

Một ứng dụng OutOfSync có thể vẫn phục vụ bản cũ ổn trong lúc chờ release. Một ứng dụng Synced có thể có Pod lỗi hoặc cấu hình nghiệp vụ sai. Health cũng không thay toàn bộ kiểm tra chức năng. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

Không báo “dịch vụ đã phục hồi” chỉ vì diff biến mất. Nêu đúng bằng chứng đã xác nhận và phần nào cần quan sát thêm.

## 15. Quy trình đọc diff để quyết định bước tiếp theo

Một trình tự thực tế:

1. Xác nhận Application, đích và revision/tổ hợp revision đang so.
2. Đọc nhãn hai phía để biết chiều diff.
3. Xác định resource và phân loại thêm/bỏ/đổi định danh/đổi field.
4. Đọc field chức năng và reference có tác động.
5. Kiểm tra source mới, lịch sử operation và bên quản lý live field.
6. Đối chiếu default, strategy, ignore rules và dữ liệu bị che.
7. Chọn sửa nguồn, đồng bộ, điều chỉnh quyền sở hữu hoặc điều tra controller theo nguyên nhân.
8. Kiểm chứng kết quả resource và workload phù hợp sau hành động được phép.

Các quyết định cần tránh gồm xóa live resource để hết diff, force replace khi chưa hiểu field bất biến, copy mọi metadata live vào Git hoặc bỏ qua cả spec bằng một rule rộng.

Một ghi nhận ngắn có thể là: “Deployment catalog ở namespace lab khác image giữa live và target commit B; đây là release đã review chưa sync, không có bằng chứng drift thủ công; cần thực hiện theo policy release và kiểm tra rollout”. Câu này hữu ích hơn chỉ ghi “Application đỏ”.

## 16. Tự kiểm tra

Một Application hiện OutOfSync. Diff hiển thị replicas và image khác; HPA đang quản lý replicas, source image vừa được merge, còn một ignore rule hệ thống đã được thêm từ trước. Pod vẫn đang phục vụ bản cũ.

Hãy giải thích:

1. Cần xác nhận chiều và revision của diff như thế nào?
2. Vì sao không thể gọi mọi khác biệt là sửa live trái phép?
3. Field replicas cần kiểm tra bên sở hữu và policy gì?
4. Ignore rule ảnh hưởng kết luận Synced và hành vi sync ra sao?
5. Sau khi diff hết, cần bằng chứng nào để nói workload đã nhận bản mới và hoạt động đúng?

Hoàn thành bài khi bạn có thể đọc **resource nào khác, field nào khác, mỗi phía mang ý nghĩa gì và nguyên nhân nào đã có bằng chứng**, rồi chọn bước xử lý phù hợp thay vì tự động đồng bộ mọi khác biệt nhìn thấy.