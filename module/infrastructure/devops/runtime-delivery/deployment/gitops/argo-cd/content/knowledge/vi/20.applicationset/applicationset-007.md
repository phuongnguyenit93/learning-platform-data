# Phân biệt chỉnh template với sửa trực tiếp Application được sinh

## Mục tiêu và tình huống mở đầu

Một kỹ sư mở Application `orders-dev`, đổi revision sang một nhánh hotfix và thấy lệnh cập nhật thành công. Một lúc sau, revision lại trở về giá trị cũ. Người khác tắt auto-sync trên Application con nhưng nó được bật lại. Những hiện tượng này thường xuất hiện khi Application đang được ApplicationSet quản lý.

Lệnh sửa thành công chứng minh API đã nhận một thay đổi live ở thời điểm đó. Nó chưa chứng minh thay đổi trở thành trạng thái mong muốn lâu dài. ApplicationSet có template và dữ liệu generator riêng; controller sẽ đối soát các Application được sinh với đầu ra mong muốn theo policy hiệu lực.

Bài học thuộc phạm vi DEVOPS_ARGO_CD: Git là nguồn khai báo, Argo CD phân phối ứng dụng Kubernetes và đối soát liên tục. Mục tiêu là xác định đúng nơi sửa, tránh hai chủ thể tranh nhau một field và xử lý ngoại lệ mà vẫn giữ được khả năng kiểm toán.

Sau bài học, người học có thể:

- Xác định một Application có được ApplicationSet quản lý hay không.
- Phân biệt template chung, dữ liệu generator và Application live.
- Chọn nơi sửa cho thay đổi toàn bộ tập hoặc một thành viên.
- Giải thích vì sao sửa Application con có thể bị ghi lại.
- Phân biệt policy quản lý Application với auto-sync workload.
- Thiết kế ngoại lệ có chủ đích bằng ignore hoặc preserved metadata.
- Kiểm tra giới hạn của ngoại lệ khi dùng nhiều source.
- Đóng ngoại lệ và đưa quyền sở hữu field về nguồn khai báo rõ ràng.

Các ca lab là kỳ vọng cần kiểm chứng trên môi trường của người học. Bài không khẳng định đã chạy các lệnh trên cluster cụ thể.

## 1. Xác định ai sở hữu trạng thái mong muốn

### 1.1. Ba lớp cấu hình cần tách

~~~mermaid
flowchart TB
    A[Git hoặc công cụ quản lý ApplicationSet] --> B[ApplicationSet live]
    C[Dữ liệu generator] --> B
    B --> D[Template tạo Application mong muốn]
    D --> E[Application live]
    E --> F[Source workload]
    F --> G[Tài nguyên Kubernetes live]
~~~

Có thể có nhiều tầng đối soát:

1. Một Application quản trị hoặc công cụ khác duy trì ApplicationSet từ Git.
2. ApplicationSet controller duy trì các Application con.
3. Argo CD duy trì workload của từng Application khi sync.

Nếu sửa live ở tầng dưới mà không sửa nguồn sở hữu tầng trên, thay đổi có thể bị ghi lại.

Ví dụ, sửa trực tiếp ApplicationSet trên cluster cũng có thể chỉ tồn tại tạm nếu parent Application quản trị đang tự đồng bộ manifest ApplicationSet từ Git. “Đã sửa parent” chưa đủ; cần sửa đúng nguồn khai báo được hệ thống quản lý.

### 1.2. Kiểm tra quan hệ ownership

Với quyền đọc phù hợp:

~~~bash
kubectl --context platform-lab -n argocd get application orders-dev -o yaml
~~~

Tìm `metadata.ownerReferences`, các nhãn liên quan và spec. Một owner reference có kind `ApplicationSet` chỉ ra quan hệ quản lý với parent trong cấu hình tương ứng.

Đọc tiếp ApplicationSet đó:

~~~bash
kubectl --context platform-lab -n argocd get applicationset orders-fleet -o yaml
~~~

Không suy luận chỉ từ tên. Application có tên giống mẫu vẫn có thể được tạo độc lập; một ApplicationSet có tên khác vẫn có thể sinh ra nó.

Owner reference cũng có vai trò trong vòng đời, không phải toàn bộ cơ chế phân quyền. Xóa owner reference không phải cách chuẩn để “cho phép sửa tạm” một Application.

### 1.3. Preview là đầu ra khai báo, live có thể khác

Để biết parent hiện tại muốn sinh gì:

~~~bash
argocd appset generate orders-fleet.yaml --argocd-context lab -o yaml
~~~

So sánh output với Application live. Preview cần kết nối và quyền phù hợp theo CLI/server; nó không phải bằng chứng workload đã được áp dụng. [Tham chiếu appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Nếu có ignore hoặc policy chặn update, Application live có thể cố ý khác đầu ra template. Báo cáo phải ghi cả hai trạng thái thay vì coi preview là bản chụp live.

## 2. Chỉnh template thay đổi phần chung

### 2.1. Template là quy tắc tạo Application

Ví dụ:

~~~yaml
template:
  metadata:
    name: 'orders-{{.env}}'
    labels:
      app.kubernetes.io/part-of: orders-fleet
  spec:
    project: orders-lab
    source:
      repoURL: https://github.com/example/orders-lab.git
      targetRevision: '{{.revision}}'
      path: demo/config
    destination:
      server: https://kubernetes.default.svc
      namespace: '{{.namespace}}'
~~~

Thay một field cố định trong template có thể ảnh hưởng mọi Application sử dụng field đó.

Ví dụ, thêm annotation chung vào `template.metadata.annotations` có thể cập nhật metadata của cả tập. Đổi `source.path` chung có thể chuyển nguồn workload của mọi thành viên.

Do đó, review template cần nhìn danh sách Application chịu ảnh hưởng. Số dòng YAML nhỏ không phản ánh mức tác động.

### 2.2. Không phải mọi giá trị đều đến từ template cấp cao nhất

ApplicationSet có thể có template tại generator, dữ liệu kết hợp hoặc patch. Template ở cấp generator có thể ghi đè những field tương ứng của template chung. [Thứ tự ưu tiên template trong generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/#generator-templates).

Nếu sửa `spec.template` mà một Application không thay đổi, cần kiểm tra nguồn override trước khi kết luận controller không chạy.

Quy trình điều tra nên lần theo:

~~~text
Field ở Application live
  ← Field trong Application đầu ra
  ← Template/override/patch
  ← Tham số generator
  ← Nguồn dữ liệu và revision
~~~

Không sửa nhiều tầng cùng lúc để “cho chắc”, vì như vậy khó biết tầng nào thật sự sở hữu field.

## 3. Chỉnh dữ liệu generator thay đổi một thành viên

### 3.1. Tham số hóa phần khác nhau có chủ đích

Với List:

~~~yaml
generators:
  - list:
      elements:
        - env: dev
          namespace: orders-dev
          revision: main
        - env: test
          namespace: orders-test
          revision: main
~~~

Template dùng `targetRevision: '{{.revision}}'`. Muốn chỉ dev dùng `hotfix-lab`, thay revision của phần tử dev:

~~~yaml
- env: dev
  namespace: orders-dev
  revision: hotfix-lab
~~~

Đây là thay đổi trạng thái mong muốn của một thành viên, không phải ngoại lệ ẩn trên output.

Nếu dùng Git file generator, nơi sửa tương ứng có thể là file dữ liệu được generator đọc. Nếu dùng cluster generator, cần hiểu tham số đến từ metadata cluster nào và ai quản lý metadata đó.

### 3.2. Tham số hóa không tự làm dữ liệu an toàn

Nếu cho dữ liệu chọn project, cluster hoặc repository, người sửa dữ liệu có thể có ảnh hưởng lớn hơn một thay đổi revision.

Cần giữ những ranh giới nhạy cảm cố định hoặc kiểm tra bằng policy và review phù hợp. Không thêm mọi field vào inventory chỉ để người dùng tránh sửa template.

### 3.3. Đổi key định danh khác với đổi thuộc tính

Nếu tên Application là `orders-{{.env}}`, đổi `env: test` thành `env: qa` làm thay tên đầu ra. Tùy policy, controller có thể tạo `orders-qa` và loại bỏ `orders-test`.

Đây không phải cập nhật revision tại chỗ. Review cần phân biệt:

- Sửa thuộc tính của thành viên giữ nguyên định danh.
- Thêm thành viên mới.
- Loại bỏ thành viên.
- Đổi thuật toán định danh dẫn tới thay tập.

Không dùng đổi tên để thử việc controller có cập nhật hay không trên ứng dụng chứa dữ liệu thật.

## 4. Sửa trực tiếp Application là thay trạng thái live

### 4.1. Cập nhật được nhận không có nghĩa được giữ lại

Có thể sửa Application qua UI, CLI Argo CD hoặc Kubernetes API nếu có quyền tương ứng. Trong cả ba trường hợp, nếu thay field do ApplicationSet quản lý thì controller có thể đưa nó về đầu ra mong muốn.

ApplicationSet controller duy trì Application; việc triển khai Deployment, Service hay ConfigMap thuộc luồng Argo CD phía sau. [Vai trò ApplicationSet controller](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/).

Ví dụ:

~~~text
Template/generator muốn revision main.
Người dùng đổi child thành hotfix-lab.
API nhận thay đổi.
ApplicationSet reconcile và update được phép.
Child trở lại main.
~~~

Thay đổi live vẫn có thể có tác động trong khoảng thời gian trước khi bị ghi lại, đặc biệt nếu child bật auto-sync hoặc có người gửi manual sync. Vì vậy, không gọi sửa con là “không có tác dụng” theo nghĩa tuyệt đối.

### 4.2. Không phải mọi metadata đều bị xử lý như spec

Một số annotation được hệ thống bảo toàn; người vận hành cũng có thể cấu hình preserved fields hoặc ignore có chủ đích.

Vì thế, không nên nói “mọi byte của Application luôn được chép lại từ template”. Status, metadata hệ thống, field bảo toàn và ngoại lệ có cơ chế riêng.

Khi muốn kiểm chứng ownership, chọn một field rõ ràng như `spec.source.targetRevision` ở single-source Application, không dùng một annotation refresh vốn có hành vi đặc biệt.

### 4.3. Quyền update không thay nguồn sở hữu

Một người có quyền update Application có thể gửi thay đổi, nhưng không tự thay policy của ApplicationSet. Ngược lại, việc controller sẽ sửa lại không phải biện pháp thay thế RBAC.

Nếu trường không nên được người dùng sửa trực tiếp, phải giới hạn đường API/Kubernetes phù hợp. Đừng dựa vào việc “controller sẽ trả về sau vài giây” để bảo vệ destination hoặc source nhạy cảm. [Argo CD RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

## 5. Hai loại drift và hai loại syncPolicy

### 5.1. Drift của Application khác drift workload

| Khác biệt | Ví dụ | Chủ thể thường xử lý |
|---|---|---|
| Application khác đầu ra ApplicationSet | Child revision bị sửa tay | ApplicationSet controller theo policy |
| Workload khác source của Application | ConfigMap live bị sửa | Argo CD sync/self-heal theo policy |
| ApplicationSet live khác Git quản trị | Parent bị sửa trực tiếp | Cơ chế quản lý parent từ Git |

Tắt self-heal workload không ngăn ApplicationSet ghi lại spec Application. Chặn ApplicationSet update cũng không tự dừng workload controller, một manual sync hoặc thao tác đang chạy.

### 5.2. Policy quản lý Application

Ở tầng ApplicationSet:

~~~yaml
spec:
  syncPolicy:
    applicationsSync: create-update
~~~

Các policy thường gặp:

| Policy | Tạo Application | Cập nhật Application | Xóa do tập đầu ra thay đổi |
|---|---|---|---|
| `sync` | Có | Có | Có |
| `create-only` | Có | Không | Không |
| `create-update` | Có | Có | Không |
| `create-delete` | Có | Không | Có |

Bảng mô tả hành vi đối soát của ApplicationSet controller. Nó không bảo đảm chặn mọi đường xóa qua owner reference khi parent bị xóa và không phải quyền API của người dùng.

Policy toàn cục, cờ controller và cơ chế cho phép override theo ApplicationSet có thể quyết định giá trị hiệu lực. Không chỉ thêm field vào YAML rồi mặc định hệ thống đã dùng nó. [Kiểm soát sửa đổi Application](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### 5.3. Auto-sync thuộc Application con

Ở template child:

~~~yaml
spec:
  template:
    spec:
      syncPolicy:
        automated:
          enabled: false
~~~

Đây là giá trị được đưa vào Application để điều khiển tự động sync workload trong các phiên bản hỗ trợ field `enabled`.

`enabled: false` khác với `enabled: null` hoặc chỉ có `automated: {}`. Cần đối chiếu phiên bản CRD/controller; không dựa vào một field mà bản cũ có thể chưa hỗ trợ. [Automated sync policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Nếu template vẫn khai báo enabled true, sửa enabled false ở child có thể bị ApplicationSet ghi lại. Muốn tạm dừng bền qua reconciliation, sửa nguồn sở hữu hoặc có ngoại lệ được cấu hình rõ.

Dù đã tắt auto-sync, manual sync hoặc operation đã được chấp nhận trước đó vẫn cần đánh giá riêng. Đây không phải nút dừng mọi tác động ngay lập tức.

## 6. Ngoại lệ với ignoreApplicationDifferences

### 6.1. Bỏ qua một field của một Application cụ thể

Ví dụ cho phép tạm thay revision của `orders-dev`:

~~~yaml
spec:
  ignoreApplicationDifferences:
    - name: orders-dev
      jsonPointers:
        - /spec/source/targetRevision
~~~

Khi cấu hình khớp và cơ chế hoạt động theo phiên bản, ApplicationSet không dùng khác biệt ở field đó để đưa child về revision template theo cách đối soát tương ứng.

Không có `name` thường làm rule áp dụng rộng hơn cho các Application được quản lý. Vì vậy, ưu tiên scope rõ khi nhu cầu chỉ thuộc một ứng dụng.

Ignore không sửa nội dung source và không tự cấp quyền update. Người thực hiện vẫn cần quyền API/Kubernetes để đổi field; AppProject và các ràng buộc khác vẫn áp dụng.

### 6.2. Ngoại lệ là thay đổi hợp đồng sở hữu

Trước ignore:

~~~text
Revision của child do template/generator quyết định.
~~~

Trong thời gian ignore:

~~~text
Field live có thể được người hoặc cơ chế được giao quản lý.
Template không còn là nguồn duy nhất giải thích giá trị live của field.
~~~

Do đó, ngoại lệ cần có người sở hữu, lý do, giá trị được phép, thời hạn và cách kết thúc. Nếu không, revision live trở thành cấu hình khó truy vết.

Một commit parent ghi main nhưng child live chạy hotfix không nhất thiết là lỗi controller khi ignore đang hoạt động. Báo cáo phải nêu ngoại lệ thay vì che khác biệt.

### 6.3. Ba cơ chế ignore dễ nhầm

| Cơ chế | Đối tượng so sánh |
|---|---|
| `ApplicationSet.spec.ignoreApplicationDifferences` | Application đầu ra và Application live |
| `Application.spec.ignoreDifferences` | Manifest workload mong muốn và tài nguyên workload live |
| `RespectIgnoreDifferences=true` | Cách sync xử lý phần ignoreDifferences ở tầng workload |

Cấu hình `ignoreDifferences` trong child không tự ngăn ApplicationSet ghi lại revision của chính child. Ngược lại, ignoreApplicationDifferences không tự ngăn Argo CD thay Deployment.

Tài liệu diff và sync option mô tả các cơ chế ở tầng Application/workload; cần phân biệt với ignore của ApplicationSet. [Diff customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/), [sync options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

### 6.4. Giới hạn quan trọng khi field nằm trong list

Với multi-source:

~~~yaml
spec:
  sources:
    - repoURL: https://git.example.com/team/chart.git
      targetRevision: main
      path: chart
    - repoURL: https://git.example.com/team/values.git
      targetRevision: main
      ref: values
~~~

Có thể dùng JQ để chọn revision một source:

~~~yaml
spec:
  ignoreApplicationDifferences:
    - name: orders-dev
      jqPathExpressions:
        - .spec.sources[] | select(.repoURL == "https://git.example.com/team/chart.git").targetRevision
~~~

Nhưng trong cơ chế MergePatch được tài liệu mô tả, cập nhật list có thể thay toàn bộ list. Một thay đổi ở source khác hoặc field khác trong `sources` có thể làm revision đang ignore bị đưa về giá trị template.

Không gọi ignore một phần tử list là khóa bảo toàn độc lập cho source đó. Cần kiểm tra cả trường hợp “chỉ field bị ignore thay đổi” và “một field không bị ignore trong cùng list cũng thay đổi”.

Nếu đây là điều kiện quan trọng cho vận hành, chọn thiết kế hoặc quy trình tránh phụ thuộc vào giả định merge từng phần tử; đối chiếu lại hành vi khi nâng cấp.

## 7. Preserved metadata và ngoại lệ có phạm vi nhỏ

Đối với annotation hoặc label do công cụ khác quản lý, có thể khai báo preserved fields theo khả năng phiên bản:

~~~yaml
spec:
  preservedFields:
    annotations:
      - ops.example.com/ticket
    labels:
      - ops.example.com/maintenance
~~~

Đây là lựa chọn khác với bỏ qua toàn bộ spec Application. Dùng khi hợp đồng yêu cầu một chủ thể khác duy trì đúng các key metadata đó.

Cần kiểm tra cả cấu hình preserved toàn cục của controller nếu có. Đừng dùng một annotation có tên nhạy cảm làm thử nghiệm rồi mặc định hành vi giống mọi annotation khác.

Preserved metadata không tự biến người sửa nhãn thành người được phép đổi source hoặc destination. Tuy nhiên, nếu hệ thống khác dùng nhãn đó để cấp ngoại lệ, nhãn lại có tác động bảo mật và phải được bảo vệ tương ứng.

## 8. Lab: quan sát child bị ghi lại và ngoại lệ có chủ đích

### 8.1. Chuẩn bị

Dùng một Argo CD lab riêng với context Kubernetes `platform-lab` và Argo CD context `lab`. Ví dụ đặt CR ở namespace `argocd`.

Chuẩn bị repository thật thay URL placeholder, có:

~~~text
main:
  demo/config/configmap.yaml

hotfix-lab:
  demo/config/configmap.yaml
~~~

Hai revision đều chứa ConfigMap vô hại:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ownership-demo
data:
  message: "lab-only"
~~~

Không cần nội dung hai nhánh khác nhau để đo ownership của revision. Source hợp lệ giúp tránh nhầm lỗi nhánh không tồn tại với hành vi reconciliation.

Tạo trước hai namespace `orders-dev` và `orders-test`. AppProject `orders-lab` cần cho phép đúng repository, cluster lab và hai namespace, cùng loại ConfigMap. Không cho phép namespace quản trị chỉ để hoàn thành lab.

### 8.2. Parent mẫu

Lưu `orders-fleet.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: orders-fleet
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - env: dev
            namespace: orders-dev
            revision: main
          - env: test
            namespace: orders-test
            revision: main
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'orders-{{.env}}'
      labels:
        app.kubernetes.io/part-of: orders-fleet
      annotations:
        lab.example.com/template-version: v1
    spec:
      project: orders-lab
      source:
        repoURL: https://github.com/example/orders-lab.git
        targetRevision: '{{.revision}}'
        path: demo/config
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
~~~

Mẫu không bật child auto-sync. Trước khi bắt đầu, kiểm tra controller lab cho phép update Application và không có ignore/preserved rule khác ảnh hưởng field thử.

Nếu policy hiện tại là create-only hoặc controller đang dry-run, bài thử “sửa con bị trả về” sẽ không có cùng kỳ vọng. Ghi lại điều kiện đó trước khi thử, không sửa policy toàn hệ thống đang dùng chung chỉ để tạo kết quả mong muốn.

### 8.3. Preview và tạo parent

Sau khi thay URL và chuẩn bị project:

~~~bash
argocd appset generate orders-fleet.yaml --argocd-context lab -o yaml

kubectl --context platform-lab apply -f orders-fleet.yaml

kubectl --context platform-lab -n argocd get applications -l app.kubernetes.io/part-of=orders-fleet
~~~

Kỳ vọng có `orders-dev` và `orders-test`, cùng revision `main`.

Đọc child:

~~~bash
kubectl --context platform-lab -n argocd get application orders-dev -o yaml

kubectl --context platform-lab -n argocd get application orders-test -o yaml
~~~

Xác nhận owner reference và field thử. Không cần manual sync workload để kiểm tra metadata/spec Application trong phần này.

### 8.4. Thử A: sửa template chung

Đổi annotation trong template:

~~~yaml
lab.example.com/template-version: v2
~~~

Áp dụng lại file parent và chờ controller xử lý. Kỳ vọng cả hai child được cập nhật annotation v2 nếu không có rule bảo toàn khác.

Đây là thay đổi metadata Application, không tự thay annotation ConfigMap workload.

Ghi lại hai child và revision parent. Một ca chỉ thành công ở dev chưa chứng minh template chung đã được áp dụng đầy đủ cho test.

### 8.5. Thử B: sửa trực tiếp child

Trên Bash, gửi patch tới đúng child lab:

~~~bash
kubectl --context platform-lab -n argocd patch application orders-dev --type merge -p '{"spec":{"source":{"targetRevision":"hotfix-lab"}}}'
~~~

Đọc lại revision để thấy API đã nhận. Sau đó quan sát quá trình đối soát:

~~~bash
kubectl --context platform-lab -n argocd get application orders-dev -w
~~~

Lệnh watch là chế độ quan sát; dừng khi đã thu được bằng chứng. Đọc YAML hoặc output tùy chọn để kiểm tra field revision, vì bảng mặc định không nhất thiết hiện nó.

Kỳ vọng field trở lại main khi ApplicationSet reconciliation và update xảy ra. Thời gian không phải cam kết cố định; không kết luận từ một lần đọc quá sớm.

Nếu cần yêu cầu làm mới theo tính năng phiên bản:

~~~bash
kubectl --context platform-lab -n argocd annotate applicationset orders-fleet argocd.argoproj.io/application-set-refresh=true --overwrite
~~~

Annotation refresh yêu cầu parent được xử lý lại theo cơ chế hỗ trợ; nó không phải một manual sync workload. [ApplicationSet refresh annotation](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#the-argocdargoprojioapplication-set-refresh-annotation).

Không thực hiện patch revision kiểu này trên ứng dụng production đang auto-sync để làm thử nghiệm. Field có thể gây tác động trước khi bị ghi lại.

### 8.6. Thử C: sửa đúng dữ liệu generator

Đổi revision của phần tử dev trong file parent thành hotfix-lab, giữ test là main, preview rồi áp dụng.

Kỳ vọng:

~~~text
orders-dev:  hotfix-lab
orders-test: main
~~~

Sau nhiều lần đối soát, dev vẫn có hotfix-lab vì nó đã là đầu ra mong muốn.

Đây là cách phù hợp để biểu diễn một khác biệt có chủ đích lâu dài. Khi hoàn tất ca, đưa dữ liệu về main hoặc giữ revision được lựa chọn theo mục tiêu lab và ghi rõ trạng thái.

### 8.7. Thử D: ngoại lệ có scope name

Trước tiên đưa cả hai revision trong dữ liệu về main. Thêm:

~~~yaml
spec:
  ignoreApplicationDifferences:
    - name: orders-dev
      jsonPointers:
        - /spec/source/targetRevision
~~~

Đây là đoạn bổ sung vào spec hiện có, không phải manifest thay thế toàn bộ.

Áp dụng parent, xác nhận rule live, rồi patch `orders-dev` thành hotfix-lab như thử B. Yêu cầu refresh/quan sát reconciliation và kiểm tra revision.

Kỳ vọng với single-source field trong cấu hình lab: revision dev được giữ theo ngoại lệ. Sửa child test theo cùng cách phải vẫn bị đưa về main, vì rule chỉ nhắm dev.

Tiếp theo đổi annotation template-version sang v3 để tạo một cập nhật không bị ignore. Kiểm tra dev nhận annotation mới và revision vẫn đúng hành vi ignore của phiên bản. Ca này mạnh hơn việc chỉ đọc child ngay sau patch.

### 8.8. Đóng ngoại lệ

Quyết định trạng thái revision cuối cùng trước khi xóa rule:

- Nếu hotfix là trạng thái cần giữ, cập nhật dữ liệu generator để khai báo hotfix.
- Nếu quay về main, giữ dữ liệu main rồi loại bỏ ignore theo kế hoạch.

Sau khi bỏ rule, refresh và đọc lại child. Kỳ vọng field trở về quyền quản lý của template/generator theo policy.

Bỏ ignore khi child auto-sync đang bật có thể dẫn tới workload thay đổi theo revision mới. Trong lab chính auto-sync chưa bật, nhưng quy trình thực tế phải đánh giá tác động đó trước khi đóng ngoại lệ.

## 9. Tạm dừng auto-sync đúng tầng

Một tình huống phổ biến là cần tạm dừng tự động đồng bộ cho riêng một Application.

Có hai hướng:

### 9.1. Khai báo trạng thái dừng trong nguồn sở hữu

Nếu mọi thành viên cùng dừng, sửa child sync policy trong template. Nếu chỉ một thành viên cần dừng, biểu diễn khác biệt bằng thiết kế template/dữ liệu hoặc nhóm ApplicationSet phù hợp với phiên bản và kiểu field.

Không đưa chuỗi Go Template vào field boolean một cách tùy tiện. Các field boolean/object cần cơ chế khai báo đúng schema.

### 9.2. Cho phép một ngoại lệ live hẹp

Với phiên bản hỗ trợ field enabled, có thể thiết kế rule theo field cụ thể:

~~~yaml
spec:
  ignoreApplicationDifferences:
    - name: orders-dev
      jsonPointers:
        - /spec/syncPolicy/automated/enabled
~~~

Sau khi xác minh cấu trúc hiện có và hành vi patch, người được giao quyền có thể đổi enabled của child. Nếu thay toàn bộ automated object hoặc xóa nó, rule hẹp này chưa chắc bao phủ thay đổi đó.

Không bỏ qua cả `/spec/syncPolicy` chỉ để cho phép một công tắc nhỏ mà không đánh giá các field khác cũng mất sự quản lý. Tài liệu có ví dụ rộng hơn, nhưng phạm vi ngoại lệ của tổ chức phải theo nhu cầu thực tế.

Đối với bản cũ chưa hỗ trợ enabled, chọn cơ chế phù hợp theo release. Đừng để một field bị prune hoặc không được controller hiểu tạo cảm giác auto-sync đã tắt.

Trước khi kết luận đã dừng:

~~~text
Đúng child và đúng server?
Parent có còn ghi lại field không?
Field live đã có trạng thái mong muốn?
Có operation đang chạy hoặc đã được chấp nhận trước đó không?
Có người/công cụ còn có thể manual sync không?
Ngoại lệ sẽ được kết thúc khi nào?
~~~

## 10. Multi-source cần ca thử riêng

Một ví dụ có hai nguồn:

~~~yaml
spec:
  sources:
    - repoURL: https://git.example.com/team/chart.git
      targetRevision: main
      path: chart
    - repoURL: https://git.example.com/team/values.git
      targetRevision: main
      ref: values
~~~

Nếu ignore revision của source chart, cần thử ít nhất ba tình huống trong lab:

1. Chỉ sửa revision bị ignore trên child.
2. Đổi một field không bị ignore trong cùng source.
3. Đổi revision hoặc field của source values trong template.

Theo giới hạn MergePatch được tài liệu hiện tại mô tả, trường hợp có thay đổi list không bị ignore có thể làm toàn bộ sources được thay, kéo field đang giữ ngoại lệ về template.

Bằng chứng cần ghi cả hai source trước/sau và patch nếu có. Không chỉ ghi “ignore có tác dụng” sau ca đầu tiên rồi đem kết luận đó áp dụng cho mọi cập nhật sau.

Cũng không dùng số thứ tự source làm định danh bền vững mà không đánh giá việc reorder. Một cấu hình nhìn trỏ vào phần tử đầu có thể đổi nghĩa khi danh sách được sắp lại.

## 11. Các thay đổi không nên giải quyết bằng sửa child

| Nhu cầu | Nơi sửa thường phù hợp |
|---|---|
| Đổi source path chung cho cả tập | Template hoặc override đang sở hữu field |
| Chỉ dev dùng revision khác | Dữ liệu generator có tham số revision |
| Thêm môi trường | Dữ liệu generator cùng project/destination cần thiết |
| Thay project hoặc cluster | Nguồn quản trị có review quyền |
| Thêm annotation do công cụ vận hành quản lý | Preserved fields hoặc ignore metadata có hợp đồng |
| Tạm kiểm tra revision ở một app lab | Ngoại lệ hẹp và kế hoạch kết thúc |
| Sửa ConfigMap workload lâu dài | Source workload |
| Tạm xử lý drift workload | Quy trình vận hành tầng Application/workload |
| Đổi tên Application | Review tập tạo/xóa và vòng đời trước khi đổi template |

Đây là định hướng, không phải luật suy ra chỉ từ tên field. Hệ thống có nhiều template, generator hoặc công cụ quản lý có thể cần nơi sửa khác; phải theo chuỗi ownership thực tế.

Không “tách” Application bằng cách xóa owner reference, xóa parent hay đổi controller policy toàn cục để né một cập nhật field. Những hành động đó ảnh hưởng vòng đời và các Application khác.

## 12. Debug khi giá trị không ổn định

### 12.1. Thu thập ba bản

Để điều tra một field nhảy qua lại, lấy:

~~~text
1. Nguồn khai báo parent và generator tại revision cụ thể.
2. Application mong muốn được render từ nguồn đó.
3. Application live ở những thời điểm liên quan.
~~~

Sau đó ghi policy controller, ignore/preserved rule và những chủ thể có thể ghi vào child.

Nếu có nhiều controller hoặc nhiều nguồn cùng quản lý một Application, các patch có thể luân phiên làm giá trị thay đổi. Không mặc định mọi lần ghi lại đều đến từ ApplicationSet mà người dùng đang xem.

### 12.2. Quan sát patch và writer

Conditions/events cho biết quá trình xử lý; audit và log controller có thể giúp xác định ai đã cập nhật. Debug logging của ApplicationSet có thể hiển thị patch trong các phiên bản hỗ trợ.

Chỉ bật mức log cao theo phạm vi và quy trình môi trường; template/spec có thể chứa dữ liệu cần bảo vệ. Không bật debug toàn hệ thống dùng chung mà không đánh giá dung lượng và nội dung log.

`managedFields` có thể cung cấp dấu vết công cụ ghi, nhưng không tự thay một bằng chứng audit đầy đủ hoặc giải thích mọi cách patch. Cần đối chiếu thời điểm và thao tác thực tế.

### 12.3. Bảng chẩn đoán

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Child bị trả về template | Update được phép, không có ignore khớp, parent muốn giá trị cũ |
| Parent sửa rồi lại về cũ | Parent được GitOps/Helm/operator khác quản lý |
| Sửa template nhưng child không đổi | Override, lỗi generator, policy create-only/create-delete, ignore, controller |
| Ignore không giữ revision | Sai name/path, source vs sources, MergePatch list, phiên bản |
| Annotation được giữ còn spec bị đổi | Preserved metadata hoặc hành vi mặc định |
| Auto-sync lại bật | Parent sở hữu field, ngoại lệ chưa khớp hoặc đang sửa sai app |
| Spec đã đúng nhưng workload chưa đổi | Child sync policy/manual sync, render hoặc lỗi triển khai |
| Child bị xóa thay vì cập nhật | Định danh đầu ra đổi hoặc tập thành viên thay đổi |
| Bỏ phần tử nhưng child còn | Policy delete bị chặn hoặc reconcile chưa hoàn tất |
| Tắt update nhưng workload vẫn đổi | Nguồn workload, operation hiện có hoặc manual/auto sync của child |

Không chữa lỗi ownership bằng cách tăng thời gian reconcile để thay đổi live tồn tại lâu hơn. Điều đó chỉ thay thời điểm xung đột, chưa xác định ai chịu trách nhiệm field.

## 13. Quy trình ngoại lệ vận hành

Một ngoại lệ nên có hồ sơ:

~~~text
Application:
Parent ApplicationSet:
Field được giao quyền tạm:
Giá trị hiện tại và giá trị mong muốn:
Lý do:
Người thực hiện và reviewer:
Revision parent/generator:
Rule ignore/preserved:
Tác động khi thay field:
Thời hạn:
Cách khôi phục quyền sở hữu:
Ca kiểm tra sau khi kết thúc:
~~~

Trình tự thực hiện:

1. Xác nhận đúng tầng đang sở hữu field.
2. Chọn sửa nguồn hay tạo ngoại lệ.
3. Preview thay đổi và phạm vi ảnh hưởng.
4. Áp dụng rule ngoại lệ trước khi sửa child nếu thiết kế yêu cầu.
5. Kiểm tra qua ít nhất một lần đối soát liên quan.
6. Quan sát workload nếu field có tác động triển khai.
7. Đưa trạng thái cuối vào nguồn khai báo.
8. Gỡ ngoại lệ, đối soát lại và xác nhận không còn tranh chấp.

Revert parent hoặc dữ liệu không tự rollback mọi tác động workload. Nếu ngoại lệ đã chạy migration hoặc thay dữ liệu, cần đánh giá phục hồi riêng.

## 14. Vòng đời và kết thúc lab

ApplicationSet, Application và workload liên kết qua owner reference, finalizer cùng policy. Các cơ chế giữ Application hoặc giữ workload khác với ignore field. [Vòng đời ApplicationSet và Application](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Nếu lab chỉ thử spec và chưa sync workload, xác nhận điều đó trước khi dọn. Kiểm kê parent cùng tất cả child thực tế, kể cả ứng dụng được tạo do đổi tên.

Để giữ child khi bỏ parent lab, có thể chọn xóa parent theo kiểu orphan đúng mục tiêu:

~~~bash
kubectl --context platform-lab -n argocd delete applicationset orders-fleet --cascade=orphan
~~~

Đọc lại Application, owner reference và finalizer. Child còn tồn tại vẫn có thể tiếp tục được Argo CD quản lý; orphan parent không tự dừng auto-sync của child.

Nếu muốn dọn cả Application, thực hiện theo lựa chọn cascade/giữ workload đã kiểm kê. Không xóa namespace dùng chung để làm sạch lab và không bỏ finalizer mù.

## 15. Câu hỏi tự kiểm tra

1. Vì sao một lệnh patch thành công chưa chứng minh thay đổi child sẽ tồn tại lâu dài?
2. Nếu ApplicationSet cũng được GitOps quản lý, cần sửa nguồn nào?
3. Khi nào sửa dữ liệu generator phù hợp hơn sửa template?
4. Tắt self-heal workload có ngăn ApplicationSet ghi lại revision không?
5. Policy create-update có ngăn update Application không? Nó có chặn mọi đường xóa không?
6. IgnoreApplicationDifferences khác ignoreDifferences của child như thế nào?
7. Vì sao rule không có name có thể rộng hơn nhu cầu?
8. Một field revision trong sources list có giới hạn gì khi giữ ngoại lệ?
9. Tắt auto-sync có tự dừng operation đang chạy hoặc manual sync không?
10. Preserved annotation có thay quyền update spec không?
11. Đổi env làm tên Application thay đổi có thể gây tác động vòng đời nào?
12. Cần bằng chứng gì để kết luận ngoại lệ đã đóng và quyền sở hữu field đã rõ ràng?

Bài thực hành đạt mục tiêu khi người học chứng minh được thay đổi ở child bị đối soát, thay đổi đúng nguồn được duy trì và một ngoại lệ có thể được tạo, kiểm tra rồi kết thúc có kiểm soát.

## Tài liệu đối chiếu

Các đường dẫn stable có thể thay đổi theo release. Khi áp dụng, đối chiếu đúng bản Argo CD, CRD, controller policy và các tính năng ignore/preserved đang dùng.

- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/)
- [ApplicationSet templates](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/) và [controller integration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/)
- [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)
- [Diff customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/) và [sync options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/)
- [ApplicationSet deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/)
- [CLI appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/) và [Argo CD RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/)
