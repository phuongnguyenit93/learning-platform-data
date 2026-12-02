# Xử lý tài nguyên trùng định danh và RepeatedResourceWarning

## Mục tiêu bài học

Sau bài này, bạn có thể xác định tài nguyên bị nhiều nguồn khai báo trùng, giải thích quy tắc ưu tiên và phân biệt override có chủ đích với xung đột vô tình. Bạn cũng sẽ biết cách điều tra warning, chọn một nơi khai báo có thẩm quyền và kiểm tra tác động trước khi sửa nguồn.

Bài thuộc chương **Nhiều nguồn** của module `DEVOPS_ARGO_CD`. Trọng tâm là trùng tài nguyên trong đầu ra của một Application; vấn đề hai Application tranh cùng một resource được phân biệt riêng để tránh dùng nhầm tùy chọn xử lý.

## 1. Trùng định danh là trùng tài nguyên nào?

Trong một Application nhiều nguồn, Argo CD xem tài nguyên trùng theo các thành phần:

```text
group + kind + namespace + name
```

Ví dụ hai nguồn đều sinh:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: catalog-lab
```

Chúng nhắm tới cùng ConfigMap ở đích của Application, dù nằm trong hai file hoặc hai repository khác nhau. Đổi tên file không đổi định danh Kubernetes.

Namespace chỉ phân biệt tài nguyên có phạm vi namespace. Hai ClusterRole cùng tên trong cùng cluster không được cô lập bằng cách đặt các Application ở hai namespace đích khác nhau. Kubernetes cũng dùng UID để phân biệt các lần tạo đối tượng, không coi tên file nguồn là danh tính resource. [Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/).

Khi kiểm tra, dùng định danh **sau render** và namespace thực tế được xác định, không chỉ tên gốc trước các phép biến đổi Helm/Kustomize.

## 2. Nguồn sau được ưu tiên và Argo CD phát warning

Tài liệu multiple sources quy định: nếu các nguồn sinh cùng group, kind, name và namespace, nguồn xuất hiện sau được ưu tiên; Application có RepeatedResourceWarning nhưng vẫn có thể sync. [Multiple Sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

```mermaid
flowchart TD
    A[Nguồn 1 sinh catalog-settings] --> C[Phát hiện cùng định danh]
    B[Nguồn 2 sinh catalog-settings] --> C
    C --> W[RepeatedResourceWarning]
    C --> D[Dùng khai báo của nguồn sau theo quy tắc ưu tiên]
    D --> S[So sánh và sync theo policy]
```

Warning không tự đồng nghĩa sync chắc chắn bị chặn. Ngược lại, một operation thành công không chứng minh cấu hình trùng là vô hại.

Nếu nguồn đứng sau không phải nguồn đội định chọn, desired có thể khác ý định dù trạng thái sync nhìn bình thường. Vì vậy, xem warning như dữ kiện về quyền quyết định cấu hình, không chỉ một dòng trang trí trên UI.

## 3. Quy tắc ưu tiên không phải merge từng field

Giả sử nguồn 1 sinh:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: catalog-lab
data:
  mode: passive
  endpoint: https://catalog.example.com
```

Nguồn 2 sinh:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: catalog-lab
data:
  mode: active
```

Không hiểu kết quả ưu tiên là lấy mode từ nguồn 2 rồi tự giữ endpoint của nguồn 1. Đây không phải Kustomize patch, Helm values merge hoặc một phép cộng data của hai ConfigMap.

Ở lớp lựa chọn target, đối tượng từ nguồn sau được ưu tiên. Hãy đọc đầy đủ resource đó và xác định mọi field cần có. Với đối tượng phức tạp như Deployment, một bản khai báo “chỉ vài field” dùng như override có thể thiếu cấu hình cần thiết hoặc có ý nghĩa khác mong đợi.

Tác động cuối lên live còn phụ thuộc cơ chế apply, field management và trạng thái hiện có. Không dùng một field vẫn còn live làm bằng chứng hai nguồn đã được merge. Kubernetes có cơ chế quản lý field riêng, chẳng hạn Server-Side Apply. [Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

## 4. Đổi thứ tự sources có thể đổi desired mà không sửa resource

Ví dụ:

```yaml
sources:
  - name: baseline
    repoURL: https://git.example.com/platform/catalog-base.git
    targetRevision: main
    path: manifests
  - name: customization
    repoURL: https://git.example.com/platform/catalog-custom.git
    targetRevision: main
    path: environments/lab
```

Nếu hai nguồn sinh cùng ConfigMap, customization đứng sau. Chỉ đảo hai phần tử có thể đổi bản khai báo được ưu tiên.

Vì vậy, một PR sắp xếp lại sources không mặc định là thay đổi định dạng. Review nó như thay đổi có thể ảnh hưởng desired, nhất là khi đã có warning trùng.

Thứ tự nguồn cũng không có nghĩa triển khai xong nguồn 1 rồi mới áp dụng nguồn 2 như hai lượt patch. Sau giai đoạn tổng hợp/lựa chọn, Argo CD làm việc với tập tài nguyên của Application theo cơ chế sync.

## 5. Những nguyên nhân trùng thường gặp

| Nguyên nhân | Ví dụ cần kiểm tra |
| --- | --- |
| Hai thư mục đều chứa bản sao cùng resource | ConfigMap chung được copy vào cả app và settings repo |
| Chart sinh resource đã được khai báo riêng | ServiceAccount hoặc ConfigMap tên cố định |
| Source bị thêm hai lần | Cùng URL/revision/path xuất hiện lặp trong sources |
| Chọn sai path | Chọn cả thư mục tổng hợp lẫn một phần đã nằm trong đó |
| Transform tạo tên trùng | Hai đầu vào khác tên nhưng override/name helper làm chúng hội tụ |
| Dùng values repo với path ngoài ý định | Nguồn đáng lẽ chỉ cấp values lại sinh thêm resources |
| Cấu hình chung bị nhiều đơn vị sở hữu | Namespace hoặc tài nguyên cấp cluster xuất hiện ở nhiều nguồn |

Không đoán nguyên nhân chỉ từ tên warning. Cần truy ngược từ định danh được cảnh báo tới từng nguồn thực sự sinh nó tại các revision đang dùng.

Tài nguyên trong một file được sinh từ template có thể không xuất hiện nguyên tên trong source thô. Tìm kiếm file hỗ trợ điều tra, nhưng manifest sau render mới cho thấy định danh cuối.

## 6. Thu thập Application, warning và revision trước khi sửa

```bash
argocd app get catalog-duplicate-lab --refresh
argocd app get catalog-duplicate-lab -o yaml
argocd app get catalog-duplicate-lab --show-operation
argocd app manifests catalog-duplicate-lab
argocd app diff catalog-duplicate-lab
```

Ghi nhận:

- Định danh resource được warning nêu.
- Thứ tự sources và vai trò từng nguồn.
- Revision/version thực tế được resolve.
- Công cụ và override của từng source.
- Operation gần nhất và live resource hiện tại.

Các thao tác get/refresh giúp đọc Application và trạng thái; chúng không tự sửa nguồn trùng. [app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Đừng bắt đầu bằng xóa resource live hoặc chỉnh tracking metadata. Nếu source vẫn sinh hai khai báo, vòng đối soát tiếp theo vẫn gặp cùng vấn đề cấu hình.

## 7. Đầu ra manifest có thể còn nhiều document cùng định danh

Khi đọc đầu ra manifests, không mặc định document đầu tiên có tên khớp chính là target được ưu tiên. Ở những bước/API tổng hợp manifest, bạn có thể vẫn thấy các document từ nhiều nguồn trước khi controller xử lý trùng.

Mã nguồn API Application hiện hành cho thấy việc nối manifest từ các nguồn; chi tiết quan sát cần đối chiếu phiên bản hệ thống. [Luồng tổng hợp manifest của Application API](https://github.com/argoproj/argo-cd/blob/master/server/application/application.go).

Cách đọc có thể kiểm chứng:

1. Liệt kê tất cả document cùng group/kind/namespace/name.
2. Xác định nguồn và revision sinh từng bản.
3. Áp dụng quy tắc ưu tiên nguồn đã được tài liệu nêu.
4. Đối chiếu resource target trong giao diện/so sánh và operation tương ứng.
5. Chỉ sau đó so với live để biết điều gì đã được áp dụng.

Nếu cần render riêng, tái hiện đúng source và override của nguồn đó. Với Helm/Kustomize, chỉ đọc file gốc hoặc build một checkout khác revision có thể cho kết luận sai.

Manifest thực tế có thể chứa dữ liệu nội bộ hoặc Secret; lưu/chia sẻ theo quyền bảo vệ thích hợp trong quá trình điều tra.

## 8. Bài lab hai nguồn chỉ tạo ConfigMap trùng

Chuẩn bị hai repository thử nghiệm được Argo CD đọc được.

Repository catalog-base, file `manifests/settings.yaml` dùng ConfigMap nguồn 1 ở phần trước: mode passive và endpoint minh họa.

Repository catalog-custom, file `environments/lab/settings.yaml` dùng ConfigMap nguồn 2: cùng tên/namespace, mode active và không có endpoint.

Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-duplicate-lab
  namespace: argocd
spec:
  project: platform-lab
  sources:
    - name: baseline
      repoURL: https://git.example.com/platform/catalog-base.git
      targetRevision: main
      path: manifests
      directory: {}
    - name: customization
      repoURL: https://git.example.com/platform/catalog-custom.git
      targetRevision: main
      path: environments/lab
      directory: {}
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

Thay URL example bằng repository thật. Project và namespace lab cần được chuẩn bị, quyền nguồn/đích phù hợp và không có Application khác quản lý ConfigMap này. Ví dụ không bật automated sync.

Đưa cấu hình vào hệ thống theo quy trình lab rồi đọc warning/manifest. Bài có thể hoàn thành phần quan sát trước sync; không cần xóa hoặc thay resource production để học cơ chế.

## 9. Quan sát và dự đoán trước khi đồng bộ

Với thứ tự baseline rồi customization, hãy xác định:

```text
Định danh trùng: ConfigMap catalog-lab/catalog-settings
Nguồn ưu tiên:  customization
Target cần đọc: khai báo từ source customization
Warning:       RepeatedResourceWarning theo tình huống trùng
```

Không yêu cầu một chuỗi thông báo warning giống từng byte giữa mọi phiên bản. Điều cần kiểm chứng là định danh bị lặp và quy tắc nguồn nào có quyền quyết định nội dung target.

Nếu chỉ muốn thử tác động đảo thứ tự, chuẩn bị một bản preview/nhánh lab và review desired mới trước khi áp dụng. Không thay danh sách trên Application có automated sync chỉ để xem điều gì xảy ra.

Sau khi đã hiểu và được phép sync trong lab, đọc operation rồi kiểm tra live bằng context thật:

```bash
kubectl --context lab-cluster -n catalog-lab get configmap catalog-settings -o yaml
```

Dữ liệu live giúp biết kết quả thực tế, nhưng phải xét cơ chế apply khi so các field còn lại. Đừng suy từ một field live rằng Argo CD đã thực hiện merge giữa hai nguồn.

## 10. Chọn cách sửa dựa trên ý định sở hữu

### Một resource chỉ nên có một nơi khai báo

Nếu trùng do copy vô tình, giữ bản có thẩm quyền và bỏ bản dư khỏi nguồn sinh. Sau đó render lại tất cả nguồn để xác nhận resource vẫn có trong desired với nội dung đúng.

### Muốn tùy biến một resource có sẵn

Nếu mục tiêu là chỉnh vài field của chart/base, trước hết xem khả năng values, patch hoặc overlay của công cụ đang dùng. Cách này thường giúp người review thấy rõ một resource được tạo từ nguồn và phép biến đổi nào.

### Cần override nguyên resource giữa nguồn

Có thể dùng quy tắc ưu tiên có chủ đích, nhưng phải ghi lại resource được override, nguồn thắng, lý do, những field cần cung cấp và cách kiểm tra khi upstream đổi. Warning lúc đó vẫn cần được hiểu, không phải bằng chứng hệ thống đã tự xác minh override đúng.

### Thật sự là hai tài nguyên riêng

Chỉ đổi tên/namespace khi thiết kế cần hai đối tượng riêng. Kiểm tra consumer, selector/reference, quota, dữ liệu và phạm vi quyền. Đổi tên để làm mất warning có thể vô tình tạo workload thứ hai hoặc bỏ tài nguyên cũ khỏi desired.

## 11. Override từ chart cần được review lại khi chart nâng cấp

Giả sử nguồn đầu là chart, nguồn sau khai báo lại Deployment cùng định danh. Khi chart mới thêm một field cần thiết, bản override nguyên resource ở nguồn sau có thể tiếp tục che mất thay đổi đó.

Một quy trình review nên so:

```text
Resource chart cũ
Resource chart mới
Resource override hiện tại
Target cuối của tổ hợp ứng viên
```

Cần trả lời: override còn cần không, đã tương thích schema/API mới chưa, có bỏ sót quyền, probes, volume hoặc reference mới không?

Không dùng `RepeatedResourceWarning` như cách patch một resource bằng một mảnh YAML không đủ ý nghĩa. Nó chỉ cho biết nguồn lặp và ưu tiên; validation/apply còn có điều kiện riêng.

Với CRD, storage, hook hoặc migration, xem tác động vận hành ngoài bản diff của một object. Sync thành công không tự xác nhận dữ liệu hoặc chức năng ứng dụng được khôi phục đúng.

## 12. Phân biệt với shared resource giữa các Application

| Tình huống | Ranh giới |
| --- | --- |
| RepeatedResourceWarning trong nhiều nguồn | Nhiều đầu ra trong một Application nhắm cùng định danh |
| Resource bị Application khác quản lý | Nhiều Application tranh thẩm quyền quản lý một đối tượng |
| Field conflict của apply | Những manager/cơ chế ghi field có xung đột riêng |

Argo CD có sync option:

```yaml
syncPolicy:
  syncOptions:
    - FailOnSharedResource=true
```

Tùy chọn này làm sync thất bại khi gặp resource đang được Application khác quản lý theo điều kiện hỗ trợ. Nó không thay thế quy trình loại trùng giữa các sources của cùng Application. [Fail On Shared Resource](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

Tương tự, đổi nhãn hoặc annotation tracking không làm hai spec trùng trở thành một patch hợp lệ. Tracking giúp liên hệ resource với Application; việc chọn nguồn khai báo bên trong Application là lớp khác. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

## 13. Sau khi sửa nguồn phải kiểm tra cả tài nguyên bị loại và prune

Có hai trường hợp khác nhau:

```text
Bỏ một bản trùng, vẫn còn bản cùng định danh
→ Resource có thể vẫn nằm trong desired, nhưng nội dung được chọn có thể đổi.

Đổi tên hoặc bỏ mọi bản của định danh cũ
→ Resource cũ có thể không còn trong desired.
```

Trường hợp thứ hai cần review policy prune, annotation vòng đời và consumer trước sync. Trường hợp thứ nhất cũng có thể thay đổi dữ liệu/spec mạnh dù không có thao tác xóa resource.

Không bật prune hoặc xóa thủ công để làm sạch warning. Warning nguồn trùng được sửa ở đầu vào; prune quyết định vòng đời resource live đã ngoài desired theo cấu hình. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Nếu chuyển quyền giữa hai Application, còn cần kế hoạch ownership riêng, tránh một bên prune đối tượng trong khi bên kia bắt đầu quản lý. Không gộp chuyển quyền và đổi định danh vào một thao tác không có diff/kiểm chứng.

## 14. Ghi nhận override có chủ đích bằng bằng chứng

Một ghi nhận vận hành hữu ích gồm:

- Định danh đầy đủ của resource bị lặp.
- Source URL/path/revision của mọi bản khai báo.
- Thứ tự sources và nguồn được ưu tiên.
- Lý do giữ override hoặc quyết định loại trùng.
- Nội dung target cuối và tác động so với live.
- Điều kiện review lại khi chart/base hoặc môi trường đổi.
- Quy trình sync, quan sát và khôi phục phù hợp.

Tổ hợp revision quan trọng vì các repository có thể thay đổi độc lập. Không ghi chung “đang dùng main” rồi xem đó là đủ để tái hiện sự cố.

Nếu tài nguyên vốn là phần dùng chung cho nhiều ứng dụng, có thể cần tách một Application nền tảng quản lý nó và để consumer tham chiếu, thay vì để mọi Application khai báo lại. Thiết kế cần rõ vòng đời/quyền và tránh phụ thuộc ẩn.

## 15. Những cách xử lý dễ gây hiểu sai

| Cách làm | Vấn đề |
| --- | --- |
| Đảo sources theo phỏng đoán | Có thể đổi target của nhiều resource trùng |
| Đổi tên file YAML | Không đổi định danh tài nguyên |
| Xóa live resource | Không sửa khai báo trùng còn trong nguồn |
| Bỏ qua warning vì Synced | Không chứng minh nguồn thắng đúng ý định |
| Bật FailOnSharedResource để sửa mọi duplicate | Nhầm xung đột nội bộ với quản lý giữa Application |
| Thêm Force/Replace | Không tạo quy tắc merge hoặc chọn nguồn đúng |
| Đổi namespace tùy ý | Có thể tạo đối tượng mới và phá reference/dữ liệu |
| Chỉ đọc document đầu tiên | Có thể bỏ qua bản từ nguồn sau được ưu tiên |

Khi còn chưa chắc, thu hẹp câu hỏi: resource nào, hai nguồn nào, revision nào, target cuối khác ý định ở field nào? Một câu hỏi cụ thể giúp chọn đúng bằng chứng cần lấy.

## 16. Tự kiểm tra

Nguồn chart và nguồn Git cùng sinh Service `catalog` ở namespace prod. Git đứng sau, chỉ khai báo một phần spec mà người viết muốn thay. Application có RepeatedResourceWarning nhưng sync gần nhất thành công. Người vận hành muốn đổi tên file và bật FailOnSharedResource để sửa.

Hãy giải thích:

1. Tên file có tham gia định danh đang trùng không?
2. Nguồn nào được ưu tiên và vì sao đây không phải field merge?
3. Sync thành công đã chứng minh những gì, còn điều gì cần kiểm tra?
4. FailOnSharedResource áp dụng ranh giới quản lý nào?
5. Nếu chọn đổi tên Service, phải review reference và prune thế nào?

Hoàn thành bài khi bạn xác định được **resource trùng, nguồn có quyền quyết định target và phương án sửa phù hợp với ý định sở hữu**. Warning khi đó trở thành tín hiệu để làm rõ cấu hình, thay vì một trạng thái cần che đi bằng thao tác trên cluster.