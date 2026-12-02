# Khai báo sources và phân biệt với trường source

## Mục tiêu bài học

Sau bài này, bạn có thể chuyển cách khai báo một nguồn sang danh sách nguồn, đọc vai trò và revision của từng source, đồng thời kiểm tra tập manifest được tổng hợp. Bạn cũng sẽ phân biệt nguồn sinh tài nguyên với nguồn chỉ cung cấp Helm values và nhận diện tài nguyên bị khai báo trùng.

Bài thuộc chương **Nhiều nguồn** của module `DEVOPS_ARGO_CD`. Multiple sources phục vụ việc kết hợp các đầu vào liên quan để hình thành một Application, không tự tạo nhiều Application hoặc nhiều destination riêng.

## 1. source là một đối tượng, sources là danh sách các đối tượng

Dạng đơn nguồn:

```yaml
spec:
  source:
    repoURL: https://git.example.com/platform/catalog.git
    targetRevision: main
    path: manifests
```

Dạng danh sách nguồn:

```yaml
spec:
  sources:
    - repoURL: https://git.example.com/platform/catalog.git
      targetRevision: main
      path: manifests
    - repoURL: https://git.example.com/platform/catalog-settings.git
      targetRevision: main
      path: environments/lab
```

Dấu `-` tạo một phần tử trong danh sách YAML. repoURL, targetRevision, path và cấu hình công cụ nằm bên trong phần tử tương ứng.

Khi Application sử dụng sources, Argo CD bỏ qua source số ít. Không coi source là nguồn bổ sung ngầm đứng trước danh sách. Để cấu hình dễ review, chỉ giữ dạng đang dùng thay vì khai báo cả hai và dựa vào một phần bị bỏ qua. [Multiple Sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Các URL trong bài là minh họa. Cần thay bằng nguồn thật có nội dung và quyền truy cập phù hợp trước khi thực hành.

## 2. Những field chung vẫn thuộc Application

| Field | Phạm vi |
| --- | --- |
| metadata.name | Tên một Application |
| spec.project | Project của Application |
| spec.sources | Danh sách đầu vào nguồn |
| spec.destination | Destination chung của Application |
| spec.syncPolicy | Policy đồng bộ của Application |
| sources từng phần tử | URL/revision/path/công cụ cho nguồn đó |

Không đặt một destination dưới mỗi source để kỳ vọng một Application phân phối cùng lúc tới nhiều cluster. Các tài nguyên sinh ra vẫn cần được kiểm tra namespace cụ thể, nhưng nguồn không trở thành một Application con có policy riêng. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Nếu mục tiêu thực tế là nhiều ứng dụng có vòng đời/quyền/đích riêng, nên đánh giá cấu trúc Application hoặc ApplicationSet phù hợp. Không dùng một danh sách nguồn dài để che đi những ranh giới vận hành khác nhau.

## 3. Argo CD render từng nguồn rồi kết hợp manifest

```mermaid
flowchart TD
    S1[Source 1: cấu hình lõi] --> R1[Render nguồn 1]
    S2[Source 2: cấu hình môi trường] --> R2[Render nguồn 2]
    R1 --> M[Manifest tổng hợp của Application]
    R2 --> M
    M --> D[So sánh với live]
    D --> Y[Sync theo policy]
```

Đây là kết hợp **kết quả manifest**. Không mặc định hai repository được nối thành một filesystem chung hoặc file cùng tên tự được merge theo key.

Ví dụ source 1 có Kustomization, source 2 có một patch YAML độc lập. Việc đặt cả hai vào sources không tự làm patch của source 2 được Kustomize áp dụng lên source 1. Mỗi source cần được cấu hình sinh đầu ra hợp lệ theo cơ chế hỗ trợ.

Một ngoại lệ có thiết kế riêng là Helm source tham chiếu value files từ Git source qua ref. Đó là khả năng cụ thể, không phải quyền truy cập tùy ý mọi file của mọi source trong mọi công cụ.

## 4. Mỗi phần tử cần xác định nguồn của chính nó

Ví dụ hai nguồn Git:

```yaml
sources:
  - name: core
    repoURL: https://git.example.com/platform/catalog-core.git
    targetRevision: main
    path: manifests
  - name: environment
    repoURL: https://git.example.com/platform/catalog-settings.git
    targetRevision: main
    path: environments/lab
```

Các điểm cần đọc:

- Cùng chữ main nhưng là hai reference ở hai repository khác nhau.
- Path được tính trong repository của từng phần tử.
- Cấu hình công cụ của nguồn này không tự kế thừa từ nguồn kia.
- name giúp nhận diện source trong những chức năng/CLI có hỗ trợ; nó không phải tên tài nguyên Kubernetes được sinh.

Không bỏ repoURL của nguồn thứ hai vì cho rằng nó sẽ dùng URL của nguồn thứ nhất. Cũng không đặt một targetRevision chung ngoài danh sách rồi mong áp dụng cho tất cả.

Khả năng field và thao tác UI/CLI cần khớp phiên bản Argo CD đang chạy. Khi làm trên hệ thống cũ, kiểm tra CRD/schema và command reference đúng phiên bản trước khi dùng tùy chọn mới.

## 5. Một Application hai nguồn đầy đủ

Bài lab dùng hai ConfigMap liên quan đến cùng ứng dụng, tách ở hai repository để thấy rõ cách kết hợp.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-multi-lab
  namespace: argocd
spec:
  project: platform-lab
  sources:
    - name: core
      repoURL: https://git.example.com/platform/catalog-core.git
      targetRevision: main
      path: manifests
      directory: {}
    - name: environment
      repoURL: https://git.example.com/platform/catalog-settings.git
      targetRevision: main
      path: environments/lab
      directory: {}
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

Giả định cần chuẩn bị:

1. Argo CD đang hoạt động và hỗ trợ cấu hình nhiều nguồn.
2. Hai repository thật tồn tại, chứa đúng path và được Argo CD đọc được.
3. AppProject platform-lab cho phép cả nguồn, destination và loại tài nguyên cần dùng.
4. Namespace catalog-lab đã được chuẩn bị.
5. Không có Application khác quản lý hai ConfigMap cùng định danh.

Ví dụ dùng Directory rõ ràng vì các file lab là manifest thuần. Nếu nguồn thực tế là Kustomize hoặc Helm, chọn cấu hình công cụ tương ứng thay vì giữ block Directory theo thói quen.

Không bật automated sync trong ví dụ để người học có thể đọc manifest và diff trước khi đồng bộ.

## 6. Chuẩn bị tài nguyên riêng cho từng nguồn

Trong repository catalog-core, file `manifests/core-config.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-core-config
  namespace: catalog-lab
data:
  component: catalog
  configSchema: "1"
```

Trong repository catalog-settings, file `environments/lab/environment-config.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-env-config
  namespace: catalog-lab
data:
  environment: lab
  featureMode: passive
```

Hai đối tượng có tên khác nhau nên dự kiến cùng xuất hiện trong tập manifest tổng hợp. Bài chưa có workload đọc chúng; mục tiêu là kiểm tra cách Application kết hợp đầu ra, không chứng minh một ứng dụng nghiệp vụ đã hoạt động.

Đưa file vào đúng revision mà Application theo dõi theo quy trình Git đang dùng. File chỉ có trên laptop không tự trở thành đầu vào của repo-server.

Nếu tự tạo các nguồn thử nghiệm, giữ phạm vi lab riêng. Không dùng nhiều nguồn mới để vô tình nhận quản lý tài nguyên đã được một Application production sở hữu.

## 7. Tạo Application từ manifest đầy đủ rồi quan sát

Có thể đưa Application vào nguồn quản lý khai báo của hệ thống. Nếu lab sử dụng CLI trực tiếp, tài liệu hỗ trợ tạo từ file đầy đủ:

```bash
argocd app create catalog-multi-lab --file catalog-multi-lab.yaml
```

Các flag đơn nguồn như repo/path không diễn đạt đầy đủ một cấu hình nhiều nguồn; file Application là kết quả cụ thể để review. [Tạo multi-source Application bằng CLI](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#creating-with-the-cli).

Chỉ chạy lệnh khi file đã thay bằng URL/project/đích thật của lab và cấu hình được phép. Sau đó đọc:

```bash
argocd app get catalog-multi-lab --refresh
argocd app get catalog-multi-lab -o yaml
argocd app manifests catalog-multi-lab
argocd app diff catalog-multi-lab
```

Tìm hai ConfigMap, kiểm tra namespace/data và xem có warning hay lỗi generation không. Lệnh manifests cho đầu ra của Application; diff so target với live theo cơ chế của Argo CD.

Khi manifest/diff đã được chấp thuận trong lab, sync theo quy trình đang dùng rồi đọc tài nguyên tại đúng kubeconfig context:

```bash
kubectl --context lab-cluster -n catalog-lab get configmap catalog-core-config catalog-env-config
```

Thay context thật. Kết nối được hai repository chưa thay cho bằng chứng render/sync và tài nguyên tồn tại đúng đích.

## 8. Nguồn chỉ cung cấp values khác nguồn sinh manifest

Một trường hợp phổ biến là chart bên ngoài và values trong Git:

```yaml
sources:
  - repoURL: https://charts.example.com/platform
    chart: catalog
    targetRevision: 1.4.2
    helm:
      valueFiles:
        - $values/environments/lab/catalog.yaml
  - repoURL: https://git.example.com/platform/catalog-values.git
    targetRevision: main
    ref: values
```

`ref: values` tạo reference `$values` cho value file. Khi Git source đó không có path, nó chỉ cung cấp values theo cơ chế này, không tự sinh một tập Kubernetes resources từ root repository.

Nếu thêm path vào nguồn ref, Argo CD sẽ cố sinh tài nguyên từ path ấy. `$values` vẫn bắt đầu từ root repository được tham chiếu, không tự chuyển gốc sang path vừa đặt. Reference chỉ được dùng theo quy tắc hỗ trợ, gồm vị trí đầu đường dẫn value file. [Helm values từ Git source](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#helm-value-files-from-external-git-repository).

Phân biệt name và ref: name nhận diện source, còn ref phục vụ khả năng tham chiếu như ví dụ. Không đổi name thành values rồi mong `$values` tự hoạt động nếu chưa có ref tương ứng.

Chart/version/key values là minh họa; phải dùng chart thật và values đúng schema của nó. Source có ref không đồng thời được dùng như một chart source khác để làm kho value file.

## 9. Các revision là một tổ hợp, không phải một mốc duy nhất

Với hai nguồn Git, trạng thái mong muốn có thể là:

```text
Core:        commit A
Environment: commit B
```

Sau đó chỉ nguồn environment tiến tới C:

```text
Core:        commit A
Environment: commit C
```

Application có thể thay desired dù core không đổi. Với chart và values, phải ghi nhận cả chart version lẫn commit values tương ứng.

Hai repository được merge ở hai thời điểm không tạo ra một commit Git nguyên tử chung. Nếu cần quảng bá một tổ hợp được kiểm tra, quy trình cần chỉ rõ các revision được chọn cùng nhau và review manifest của tổ hợp đó.

Có thể pin từng nguồn bằng định danh phù hợp hoặc quản lý ref theo quy trình phát hành. Không điền SHA giả; revision phải resolve được trong nguồn thật. Cũng không mặc định cùng tên tag ở hai repository có cùng nội dung hoặc cùng mức chấp thuận.

Khi điều tra deployment, ghi lại các revision thực tế được resolve/đồng bộ, không chỉ một nhánh hiển thị thuận tiện trên UI.

## 10. Đọc và chọn source qua CLI cẩn thận

Để xem tham số nguồn cụ thể theo vị trí:

```bash
argocd app get catalog-multi-lab --show-params --source-position 1
argocd app get catalog-multi-lab --show-params --source-position 2
```

Vị trí được tính từ 1 theo command reference. Nếu danh sách đổi thứ tự, vị trí thay đổi ý nghĩa; không để automation giả định nguồn 2 mãi là values mà không kiểm tra cấu hình. [app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Lệnh manifests hỗ trợ các cặp revision với source position hoặc source name để quan sát tổ hợp cụ thể. Cần dùng revision thật, khớp nguồn được chọn và khả năng của phiên bản CLI/server. [app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Xem manifest tại revision cụ thể là thao tác quan sát, không đồng nghĩa Application spec đã đổi hoặc revision đó đã được sync. Phân biệt cấu hình yêu cầu, kết quả so sánh hiện tại và lịch sử triển khai thành công.

Với thao tác làm thay đổi nguồn/revision, review cả mapping nguồn, không chỉ giá trị revision. Một version chart hợp lệ đặt nhầm vào Git source vẫn là cấu hình sai.

## 11. Tài nguyên trùng nhau có quy tắc riêng

Nếu nhiều source sinh cùng tài nguyên theo group, kind, name và namespace, nguồn xuất hiện sau có ưu tiên. Argo CD đưa ra RepeatedResourceWarning nhưng vẫn có thể sync tập tài nguyên đó. [Quy tắc nguồn trùng tài nguyên](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Ví dụ hai nguồn cùng sinh ConfigMap `catalog-shared` ở catalog-lab. Không được mặc định data của hai ConfigMap tự merge như patch; cần đọc resource cuối cùng để biết nó thực sự chứa gì.

```text
Nguồn 1: catalog-shared với key A và B
Nguồn 2: catalog-shared với key B mới
→ Không giả định key A chắc chắn còn trong resource cuối
```

Cơ chế này có thể được dùng có chủ đích để override một tài nguyên, nhưng phải có kiểm soát: biết nguồn nào thắng, vì sao cần override và những field nào phải được cung cấp.

Trong bài lab ban đầu, dùng hai tên ConfigMap khác nhau để không phụ thuộc quy tắc này. Nếu thử trùng tên, ưu tiên quan sát manifest/warning trong phạm vi lab trước khi sync.

## 12. Thứ tự sources không phải thứ tự triển khai

Danh sách nguồn giúp mô tả các đầu vào và có ý nghĩa khi giải quyết resource trùng. Nó không tự diễn đạt rằng “triển khai xong toàn bộ nguồn 1 rồi mới triển khai nguồn 2”.

Sau khi kết hợp, Argo CD làm việc với tập tài nguyên của Application và các quy tắc sync hỗ trợ. Nếu cần trình tự giữa tài nguyên, đánh giá cơ chế phase/wave/hook phù hợp; không dùng thứ tự repository như một dependency graph ngầm.

Tương tự, một Application nhiều nguồn không tạo một giao dịch nguyên tử cho mọi thay đổi trên cluster. Một thao tác sync có thể gặp lỗi ở một số resource, và migration/dữ liệu có giới hạn khôi phục riêng.

Thiết kế đầu vào liên quan, kiểm tra manifest và tiêu chí quan sát giúp tránh việc số lượng nguồn che đi tính phụ thuộc thực tế của ứng dụng.

## 13. Quyền và lỗi generation phải được kiểm tra cho từng nguồn

Một Application có hai nguồn cần cả hai nguồn được truy cập và được project cho phép. Project kiểm soát source/destination và loại tài nguyên; credential trả lời một câu hỏi khác về truy cập thực tế. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Checklist chuẩn bị cụ thể:

- Repository/registry từng source có tồn tại và đúng URL không?
- Revision/path/chart của nguồn đó có đúng loại và còn khả dụng không?
- Credential, DNS, mạng và TLS của repo-server có đáp ứng không?
- AppProject cho phép tất cả source cần thiết chưa?
- Công cụ của từng source có được hỗ trợ và cấu hình đúng không?
- Tập manifest tổng hợp có đúng phạm vi tài nguyên không?

Không lấy việc nguồn 1 kết nối thành công làm bằng chứng nguồn 2 hoạt động. Khi một nguồn build lỗi, phải đọc lỗi ở nguồn tương ứng trước khi có thể tin rằng desired tổng hợp mới đã sẵn sàng.

Refresh không cấp thêm quyền hoặc tạo một file chưa tồn tại. Không mở toàn bộ sourceRepos chỉ để che một cấu hình nguồn sai.

## 14. Chuyển từ source sang sources có thể review từng bước

Một cách chuẩn bị thay đổi:

1. Ghi lại source cũ, revision, manifest và policy đang có.
2. Chuyển đối tượng source cũ thành phần tử đầu của sources, giữ nguyên field liên quan.
3. Bỏ field source cũ khỏi cấu hình khai báo để tránh hiểu nhầm.
4. Kiểm tra desired tương đương khi danh sách mới chỉ có nguồn ban đầu.
5. Thêm nguồn cần kết hợp và chuẩn bị quyền/path/revision của nó.
6. Review manifest thêm/bớt, warning trùng tài nguyên và tác động prune.
7. Đưa thay đổi vào nguồn sở hữu theo quy trình đồng bộ của môi trường.

Không thực hiện thử các bước trên trực tiếp ở production có automated sync trước khi chuẩn bị review phù hợp. Có thể chuẩn bị manifest/preview trong nhánh hoặc môi trường kiểm tra để đánh giá tác động trước khi đổi desired đang vận hành.

Nếu Application do ApplicationSet sinh hoặc do một Application khác quản lý từ Git, sửa ở template/dữ liệu hoặc nguồn sở hữu đúng. Một thay đổi trực tiếp ở Application con có thể bị ghi lại.

## 15. Khi nào cần tách thành nhiều Application?

Multiple sources phù hợp khi các đầu vào cùng tạo nên một ứng dụng có mục tiêu quản lý chung, chẳng hạn chart và values hoặc manifest lõi cùng cấu hình môi trường liên quan.

Nên đánh giá tách Application khi xuất hiện:

| Dấu hiệu | Câu hỏi thiết kế |
| --- | --- |
| Nhiều workload không liên quan | Vì sao phải chung vòng đời và quyền? |
| Destination/policy cần độc lập | Có đang cần nhiều Application thay vì nhiều source không? |
| Danh sách nguồn tăng dài | Ranh giới ứng dụng có còn rõ không? |
| Override resource trùng nhiều tầng | Có thể chuyển về cấu hình/overlay dễ review hơn không? |
| Không biết revision nào tạo tài nguyên nào | Có cần giảm ghép nối và ghi nhận nguồn rõ hơn không? |

Tài liệu Argo CD khuyến nghị không dùng tính năng này như cách gom tùy ý những ứng dụng khác nhau. Quyết định cần dựa vào vòng đời, quyền và khả năng vận hành, không chỉ vì YAML ít file hơn.

## 16. Tự kiểm tra

Một Application giữ source cũ, thêm sources gồm một chart và một repository values có ref nhưng không có path. Người vận hành cho rằng có ba nguồn sinh resource, nguồn đứng đầu sẽ sync trước và hai resource trùng tên sẽ merge data.

Hãy sửa từng suy luận:

1. Field source cũ có tham gia khi sources được dùng không?
2. Git source có ref nhưng không path đang đóng vai trò gì?
3. Vì sao thứ tự danh sách không thay cho thứ tự sync?
4. Nếu hai source sinh cùng định danh, cần đọc warning và resource cuối thế nào?
5. Cần ghi nhận những revision nào để tái hiện desired?

Hoàn thành bài khi bạn đọc được **mỗi nguồn cung cấp gì, render hay chỉ cung cấp dữ liệu, revision nào được chọn và tập tài nguyên cuối được hình thành thế nào**. Danh sách sources khi đó là một khai báo có thể kiểm chứng cho một Application, thay vì một tập URL chưa rõ vai trò.