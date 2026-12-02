# Quản lý ConfigMap hoặc Secret generator và tên có hậu tố hash

## Mục tiêu bài học

Sau bài này, bạn có thể tạo ConfigMap/Secret bằng Kustomize generator, giải thích tên có hậu tố hash và kiểm tra việc cập nhật reference trong workload. Bạn cũng sẽ phân biệt thay đổi desired, rollout Pod, prune tài nguyên cũ và quản lý dữ liệu bí mật trong quy trình GitOps.

Bài thuộc chương **Kustomize** của module `DEVOPS_ARGO_CD`. Mọi credential xuất hiện trong ví dụ đều là dữ liệu giả để học cơ chế, không dùng cho hệ thống thật.

## 1. Generator biến dữ liệu đầu vào thành tài nguyên Kubernetes

Thay vì tự viết toàn bộ manifest ConfigMap hoặc Secret, bạn có thể khai báo dữ liệu trong Kustomization để công cụ sinh tài nguyên.

```text
File / env file / literal
       → Kustomize generator
         → ConfigMap hoặc Secret có tên được tính
           → cập nhật các reference được công cụ nhận biết
             → manifest mong muốn cho Argo CD
```

Generator chạy ở bước build manifest. Nó không phải một controller trên cluster tự theo dõi file Git, cũng không tự quản lý toàn bộ lịch sử cấu hình hoặc vòng đời tài nguyên cũ.

Argo CD lấy kết quả build làm desired state, rồi so sánh và sync theo policy. Cần hiểu cả hai phần: Kustomize tạo nội dung/định danh, Argo CD quản lý việc đưa tập tài nguyên đó vào cluster.

## 2. ConfigMap generator nhận dữ liệu theo nhiều dạng

Một ví dụ Kustomization:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
configMapGenerator:
  - name: catalog-config
    literals:
      - LOG_LEVEL=info
      - FEATURE_MODE=passive
```

Các dạng đầu vào phổ biến:

| Khai báo | Cách hiểu |
| --- | --- |
| literals | Các cặp key=value ghi trong cấu hình generator |
| envs | Đọc các cặp key=value từ env file |
| files | Đưa nội dung file vào giá trị của một key |

Ví dụ env file có hai dòng có thể sinh hai key; một file cấu hình trong `files` thường trở thành một key mang toàn bộ nội dung file. Hai cách này không tự có cùng cấu trúc data. [configMapGenerator](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/configmapgenerator/).

Hãy kiểm tra manifest sau build để xác nhận key và giá trị ứng dụng thực sự sẽ đọc. Không đổi từ files sang envs chỉ vì chúng cùng tham chiếu một file mà bỏ qua cấu trúc kết quả.

## 3. Vì sao tên được thêm hậu tố hash?

Kustomize mặc định có thể sinh tên dạng:

```text
catalog-config-<hash>
```

Khi dữ liệu generator thay đổi, tên sinh ra có thể đổi theo. Ví dụ sơ đồ:

```text
LOG_LEVEL=info   → catalog-config-H1
LOG_LEVEL=debug  → catalog-config-H2
```

`H1`, `H2` ở đây là ký hiệu minh họa, không phải hash thật để copy vào manifest. Hãy đọc tên được công cụ thực tế tạo ra; không dự đoán một chuỗi hash cụ thể từ ví dụ.

Cơ chế này giúp một phiên bản cấu hình có định danh khác, và công cụ có thể cập nhật những reference đã biết tới tên mới. [Kustomize generators và name suffix hash](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

Hậu tố không phải mật mã bảo vệ dữ liệu, cũng không phải một bản ghi lịch sử có chính sách giữ/xóa sẵn. Nó không làm giá trị ConfigMap trở thành bí mật và không tự chứng minh nguồn gốc Secret.

## 4. Ghi tên logic trong workload, để Kustomize cập nhật reference

Trong manifest đầu vào của Deployment, có thể tham chiếu tên logic:

```yaml
spec:
  template:
    spec:
      containers:
        - name: catalog
          image: registry.example.com/apps/catalog:1.0.0
          envFrom:
            - configMapRef:
                name: catalog-config
```

Khi generator và workload cùng tham gia build, Kustomize biết nhiều vị trí reference chuẩn và có thể thay tên logic bằng tên có hash tương ứng:

```yaml
configMapRef:
  name: catalog-config-H1
```

Image và hash trên chỉ minh họa. Không ghi cứng hash đã nhìn thấy vào file nguồn rồi sửa thủ công mỗi lần dữ liệu đổi; điều đó làm mất lợi ích của việc công cụ liên kết tên.

Kustomize không thay mọi chuỗi giống tên trong mọi field. Với custom resource hoặc một tên nằm trong script/string tùy ý, cần cấu hình biến đổi hỗ trợ hoặc thiết kế reference phù hợp. Luôn đọc đầu ra để biết reference thực sự đã được cập nhật.

## 5. Tên mới có thể dẫn tới rollout, nhưng cần đủ chuỗi điều kiện

Xét Deployment dùng ConfigMap trong Pod template:

```mermaid
flowchart TD
    D[Dữ liệu generator thay đổi] --> H[ConfigMap có tên hash mới]
    H --> R[Reference trong Pod template đổi]
    R --> S[Argo CD đồng bộ Deployment mới]
    S --> P[Deployment controller tạo rollout]
```

Rollout đến từ Pod template thay đổi và được áp dụng, không phải vì mọi ConfigMap đổi đều tự restart Pod. Nếu Application chưa sync, cluster vẫn có thể chạy template cũ. Nếu field reference không được rewrite, template có thể không đổi như mong muốn.

Với một ConfigMap tên cố định, dữ liệu dùng qua environment variable không tự cập nhật trong process đang chạy. Dữ liệu mount qua volume có cơ chế cập nhật khác và ứng dụng còn cần đọc lại; mount qua subPath có giới hạn riêng. [ConfigMaps và cách tiêu thụ](https://kubernetes.io/docs/concepts/configuration/configmap/).

Vì vậy, hãy nối ba bằng chứng: ConfigMap/Secret mới, reference trong desired Pod template và rollout/live workload thực tế.

## 6. Secret generator tạo Secret, không mã hóa nguồn Git

Ví dụ chỉ dùng credential giả:

```yaml
secretGenerator:
  - name: catalog-demo-credentials
    type: Opaque
    literals:
      - username=demo-user
      - password=NOT_A_REAL_PASSWORD
```

Kustomize tạo Secret từ dữ liệu tương ứng. Secret generator có các cách đọc dữ liệu tương tự ConfigMap generator. [secretGenerator](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/secretgenerator/).

Giá trị trong trường data của Secret thường được biểu diễn base64. Base64 không phải mã hóa bảo mật. Dữ liệu rõ trong literals, env file hoặc file nguồn vẫn là dữ liệu nhạy cảm nếu bạn dùng credential thật. [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

Một file bí mật chỉ có trên laptop và bị gitignore cũng không tự xuất hiện trong filesystem của repo-server. Nếu generator yêu cầu file ấy khi build, phải có cơ chế cung cấp được thiết kế rõ ràng; không thể vừa không cung cấp file vừa kỳ vọng Argo CD dựng được từ Git.

Với hệ thống thật, chọn cơ chế quản lý bí mật được hỗ trợ như tài nguyên mã hóa có bước xử lý phù hợp hoặc controller lấy bí mật từ kho bên ngoài. Đừng coi việc đổi sang secretGenerator là bước thay thế cho quản lý credential, quyền đọc và rotation.

## 7. Một bài lab chỉ dùng dữ liệu không nhạy cảm

Chuẩn bị trong repository thực hành:

```text
apps/catalog-generators/lab/
├── kustomization.yaml
└── deployment.yaml
```

File `kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: catalog-lab
resources:
  - deployment.yaml
configMapGenerator:
  - name: catalog-config
    literals:
      - LOG_LEVEL=info
      - FEATURE_MODE=passive
secretGenerator:
  - name: catalog-demo-credentials
    type: Opaque
    literals:
      - username=demo-user
      - password=NOT_A_REAL_PASSWORD
```

File `deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-generator-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: catalog-generator-demo
  template:
    metadata:
      labels:
        app: catalog-generator-demo
    spec:
      containers:
        - name: catalog
          image: registry.example.com/apps/catalog:1.0.0
          envFrom:
            - configMapRef:
                name: catalog-config
          env:
            - name: DEMO_USERNAME
              valueFrom:
                secretKeyRef:
                  name: catalog-demo-credentials
                  key: username
```

Image là placeholder; bước render không cần kéo image. Nếu muốn sync và chạy workload, phải thay bằng image thật được phép dùng, còn tồn tại và tương thích với môi trường; chuẩn bị pull credential nếu cần. Không sử dụng credential giả trong bài để xác thực một dịch vụ thật.

Password giả không được process trong ví dụ tham chiếu; nó chỉ minh họa nội dung Secret generator. Không in giá trị Secret ra log ứng dụng để xác nhận bài thực hành.

## 8. Build hai lần và theo dõi những field thay đổi

Từ root repository, dùng công cụ phù hợp:

```bash
kubectl kustomize apps/catalog-generators/lab
```

Hoặc Kustomize CLI độc lập:

```bash
kustomize build apps/catalog-generators/lab
```

Đọc đầu ra và ghi nhận tên thực tế của ConfigMap, Secret, configMapRef và secretKeyRef. Hash trong reference phải khớp đúng tài nguyên được sinh cùng lần build.

Sau đó thay `LOG_LEVEL=info` thành `LOG_LEVEL=debug` và build lại. Dự kiến cần giải thích được:

- Nội dung ConfigMap thay đổi.
- Tên ConfigMap có hash mới theo cơ chế đang dùng.
- configMapRef trong Pod template được cập nhật.
- Secret không nhất thiết đổi nếu dữ liệu/đầu vào liên quan của nó giữ nguyên.
- Tên Deployment vẫn giữ nguyên nếu không có phép biến đổi tên khác.

Nếu lưu hai đầu ra để so, bảo vệ file theo mức nhạy cảm của manifest thực tế. Trong bài chỉ có dữ liệu giả; nguyên tắc này vẫn quan trọng khi áp dụng cùng thao tác cho ứng dụng thật.

Đây là bước quan sát local, chưa tạo Pod hoặc đổi cluster. Khi so với Argo CD, cần cùng revision, version công cụ và đầu vào build.

## 9. Đưa generator vào desired của Application

Giả định repository thật có các file, namespace `catalog-lab` đã chuẩn bị và project cho phép nguồn/đích/tài nguyên cần dùng:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-generators-lab
  namespace: argocd
spec:
  project: platform-lab
  source:
    repoURL: https://git.example.com/platform/gitops-demo.git
    targetRevision: main
    path: apps/catalog-generators/lab
    kustomize: {}
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

Thay URL giả định bằng nguồn thật và đưa các thay đổi vào revision được Application theo dõi. Ví dụ chưa bật automated sync hoặc tự chọn chính sách prune; người học kiểm tra diff trước khi đồng bộ.

```bash
argocd app get catalog-generators-lab --refresh
argocd app manifests catalog-generators-lab
argocd app diff catalog-generators-lab
```

Đọc tên ConfigMap/Secret và reference trong manifest. Lưu ý command reference của app diff nêu Secret bị bỏ qua trong diff; không dùng việc không thấy Secret ở đây làm bằng chứng dữ liệu Secret không đổi. [app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

Chỉ sync workload khi image và các điều kiện chạy đã được chuẩn bị. Nếu mục tiêu là hiểu generator/hash, hoàn thành phần render và review manifest cũng đã cho thấy cơ chế mà không cần triển khai một image placeholder.

## 10. Hash mới nghĩa là tài nguyên mới trong desired

Sau thay đổi, có thể có:

```text
Desired mới: catalog-config-H2 và Deployment tham chiếu H2
Live cũ:    catalog-config-H1 và Deployment tham chiếu H1
```

Khi sync, hệ thống cần đưa ConfigMap mới cùng Pod template mới vào cluster. ConfigMap H1 có thể còn live nhưng không còn thuộc tập desired hiện tại.

Tài nguyên cũ không tự được Kustomize xóa vì hash đã đổi. Argo CD xử lý theo tracking, policy sync/prune và những tùy chọn vòng đời có liên quan.

Giữ lại tài nguyên cũ có thể phục vụ một số nhu cầu vận hành, nhưng tạo tích lũy và cần chính sách dọn. Với Secret, bản cũ còn tồn tại cũng là một bản dữ liệu nhạy cảm phải được quản lý quyền/retention, không phải lịch sử miễn phí.

Xóa ngay tài nguyên cũ cũng cần cân nhắc consumer và khôi phục. Pod/template cũ khi được tạo lại có thể vẫn cần reference cũ. Không kết luận mọi consumer đã bỏ bản cũ chỉ vì một Deployment mới đã bắt đầu rollout.

## 11. IgnoreExtraneous xử lý trạng thái so sánh, không phải retention

Một cấu hình có thể dùng cho tài nguyên generator:

```yaml
generatorOptions:
  annotations:
    argocd.argoproj.io/compare-options: IgnoreExtraneous
```

Annotation này loại ảnh hưởng của tài nguyên extraneous khỏi trạng thái sync tổng thể theo cơ chế Argo CD. Nó không tự giữ tài nguyên khỏi prune và không bỏ qua health bị degraded. [Compare Options](https://argo-cd.readthedocs.io/en/stable/user-guide/compare-options/).

generatorOptions dùng chung có thể đưa annotation vào cả ConfigMap lẫn Secret được sinh. Nếu cần phạm vi khác nhau, xem tùy chọn từng generator và kiểm tra metadata đầu ra thay vì giả định block chung chỉ tác động một loại.

Ba câu hỏi phải được trả lời riêng:

```text
Tài nguyên cũ còn live có làm OutOfSync không?
Tài nguyên cũ có được phép prune không?
Khi xóa Application, tài nguyên được xử lý thế nào?
```

Một annotation giải quyết trạng thái hiển thị không đồng nghĩa đã giải quyết cả ba vấn đề. Không thêm IgnoreExtraneous chỉ để che một tập tài nguyên dư chưa hiểu nguồn gốc.

## 12. Prune và giữ bản cũ cần quyết định có chủ đích

Nếu muốn tránh prune một tài nguyên, Argo CD có sync option tại resource:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
```

Có thể dùng generator options để đưa metadata tương ứng vào tài nguyên được sinh, nhưng khi đó cần chấp nhận và quản lý việc các bản cũ tiếp tục tồn tại. Prune=false không đồng nhất với Delete=false cho vòng đời xóa Application. [Resource Pruning và Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Nếu chọn prune, xem xét thứ tự sync và thời điểm consumer chuyển sang reference mới. Argo CD có PruneLast để dời prune thành wave cuối sau những điều kiện được hỗ trợ; nó hỗ trợ thứ tự, không tự chứng minh mọi consumer bên ngoài hay mọi nhu cầu rollback đã an toàn.

Không đặt một chính sách giữ/xóa giống nhau cho mọi ứng dụng theo thói quen. Cần biết thời gian giữ, ai dọn, cách kiểm tra consumer và cách tái tạo bản cần khôi phục.

## 13. disableNameSuffixHash đổi cách cập nhật và rollout

Có thể tắt hậu tố hash bằng:

```yaml
generatorOptions:
  disableNameSuffixHash: true
```

Tùy chọn này điều khiển hash của generator, không đồng nghĩa bỏ mọi namePrefix/nameSuffix khác trong overlay. Các options cũng có thể bổ sung labels/annotations cho tài nguyên sinh ra. [generatorOptions](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/generatoroptions/).

Khi tên giữ cố định, dữ liệu mới có thể được áp dụng lên cùng ConfigMap/Secret. Nếu Pod template chỉ giữ cùng reference, dữ liệu đổi không tự làm template thay đổi để tạo rollout.

Vì vậy, trước khi tắt hash để làm bớt tài nguyên cũ hoặc đáp ứng một consumer tên cố định, hãy thiết kế cách workload nhận cập nhật: restart/rollout được quản lý, reload có hỗ trợ hoặc cơ chế tiêu thụ khác phù hợp.

Tắt hash không sửa một secret workflow thiếu nguồn dữ liệu, không cấp quyền và không làm Secret trở thành encrypted. Nó chỉ thay một phần cơ chế định danh generator.

## 14. Generator trong base/overlay và reference đặc biệt

Nếu base đã có generator cùng tên, overlay có thể cần hành vi merge hoặc replace tùy mục tiêu, thay vì tạo trùng một generator theo cách không hợp lệ. Cần review data cuối cùng và tên được sinh, không chỉ nhìn literal vừa thêm.

| Trường hợp | Điều cần kiểm tra |
| --- | --- |
| Gộp dữ liệu từ overlay | Key nào được thêm/ghi đè; hành vi generator đã đúng chưa? |
| Thay toàn bộ dữ liệu | Có vô tình làm mất key consumer còn cần không? |
| Prefix/suffix môi trường | Reference có trỏ đúng tên cuối cùng không? |
| Custom resource chứa tên ConfigMap | Field đó có được name-reference transformer biết không? |
| Script/string nhúng tên | Có cần thay cách truyền reference thay vì hardcode không? |

Không viết tên hash thật vào custom resource theo kiểu sửa tay lâu dài. Xác định cơ chế rewrite/replacement/schema mà phiên bản Kustomize hỗ trợ, hoặc chọn thiết kế tên ổn định có chiến lược reload phù hợp.

Với nhiều controller, cũng xác định bên tạo/quản lý Secret cuối cùng. Nếu một external controller sinh Secret, đừng mặc định Kustomize generator đồng thời nên ghi cùng tài nguyên đó.

## 15. Quan sát live và xử lý sự cố theo chuỗi reference

Sau một lần triển khai lab đã được phép và có image phù hợp, có thể quan sát tên tài nguyên và rollout:

```bash
kubectl --context lab-cluster -n catalog-lab get configmaps
kubectl --context lab-cluster -n catalog-lab get secrets
kubectl --context lab-cluster -n catalog-lab get deployment catalog-generator-demo -o yaml
kubectl --context lab-cluster -n catalog-lab rollout status deployment/catalog-generator-demo
```

Thay context thật; các lệnh liệt kê Secret chỉ cần để xem tên/type, không cần in hoặc giải mã nội dung credential thật cho bài học.

| Dấu hiệu | Kiểm tra ưu tiên |
| --- | --- |
| Generator không đọc được file | Path tại revision source và dữ liệu có trong môi trường build không? |
| Tên đổi nhưng workload vẫn dùng tên cũ | Reference có thuộc field được rewrite và cùng build không? |
| Desired đổi nhưng Pod chưa rollout | Sync đã thực hiện chưa; Pod template live có đổi không? |
| Pod báo thiếu ConfigMap/Secret | Tên/namespace/key và tài nguyên referenced có tồn tại không? |
| Có nhiều hash cũ | Tracking, prune/retention và nhu cầu consumer |
| Secret không hiện trong app diff | Giới hạn hiển thị và kênh kiểm chứng được bảo vệ |
| Tắt hash rồi cấu hình process không đổi | Cách ứng dụng tiêu thụ dữ liệu và cơ chế reload/rollout |

Hash không phải khả năng rollback độc lập. Khôi phục cần source/đầu vào cũ, artifact còn khả dụng, reference tương thích và chính sách vòng đời phù hợp. Secret cũ có thể đã hết hạn hoặc bị thu hồi nên không mặc định tái dùng được.

## 16. Tự kiểm tra

Một đội dùng configMapGenerator, Deployment tham chiếu tên logic qua envFrom. Sau đổi dữ liệu, manifest có hash mới nhưng họ không bật prune. Để mất OutOfSync, đội thêm IgnoreExtraneous rồi cho rằng tài nguyên cũ đã được giữ an toàn mãi mãi. Sau đó họ tắt hash và chờ Pod tự restart.

Hãy giải thích:

1. Tên hash mới và reference thay đổi ở bước nào?
2. Điều gì thực sự làm Deployment rollout?
3. IgnoreExtraneous có quyết định prune hoặc retention không?
4. Tắt hash ảnh hưởng Pod template như thế nào nếu reference giữ nguyên?
5. Với Secret generator, vì sao base64 và gitignore không thay cho cơ chế quản lý bí mật?

Hoàn thành bài khi bạn theo dõi được **dữ liệu đầu vào → tài nguyên có tên được sinh → reference trong consumer → sync/rollout → vòng đời bản cũ**. Khi đó hash trở thành cơ chế cấu hình có thể kiểm soát, thay vì một chuỗi tên khó hiểu.