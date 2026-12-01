# Ranh giới giữa cấu hình trong Kubernetes và trạng thái được khai báo ở Git

Git và Kubernetes đều có thể chứa thông tin mang tính khai báo, nhưng chúng giữ những vai trò khác nhau. Git lưu quyết định cấu hình được quản lý theo quy trình của nhóm. Kubernetes lưu các đối tượng đang có hiệu lực và thông tin do hệ thống cập nhật trong quá trình vận hành. Argo CD nối hai lớp này bằng việc sinh trạng thái mong muốn, so sánh và đồng bộ.

Vì vậy, “Git là nguồn trạng thái mong muốn” không có nghĩa mọi byte đang tồn tại trong Kubernetes phải được sao chép vào Git. Cần xác định đối tượng nào, trường nào và phần dữ liệu nào thuộc quyền quản lý của GitOps.

Bài học thuộc chương **Kiến trúc** của module Argo CD. Sau bài học, bạn có thể:

- Phân biệt nơi lưu dữ liệu với nơi có thẩm quyền quyết định giá trị.
- Giải thích quan hệ giữa Application, manifest đã render, live spec và status.
- Nhận diện dữ liệu nên khai báo trong Git và dữ liệu nên để controller quản lý.
- Thiết kế ranh giới với HPA, admission webhook, operator và hệ thống secret.
- Xử lý thay đổi trực tiếp mà không tạo ra nhiều nguồn quyết định mâu thuẫn.

## 1. Hai vòng khai báo lồng nhau

Trong một hệ thống GitOps, thường có ít nhất hai vòng đối soát:

~~~mermaid
flowchart TD
    Git["Git: cấu hình được chấp nhận"]
    Render["Manifest mong muốn sau render"]
    Live["Đối tượng Kubernetes đang có hiệu lực"]
    Runtime["Pod, tiến trình và kết quả vận hành"]
    Argo["Vòng Argo CD"]
    Kube["Vòng controller Kubernetes"]
    Git --> Render
    Render --> Argo
    Live -->|"quan sát"| Argo
    Argo -->|"đồng bộ các trường được quản lý"| Live
    Live -->|"spec là đầu vào"| Kube
    Runtime -->|"quan sát kết quả"| Kube
    Kube -->|"thực hiện và cập nhật trạng thái"| Runtime
    Kube -->|"cập nhật status và đối tượng liên quan"| Live
~~~

Ví dụ, Git khai báo Deployment cần ba replica. Argo CD áp dụng cấu hình đó vào Kubernetes. Deployment controller cùng các thành phần liên quan làm việc để có số Pod tương ứng.

Trong vòng Kubernetes, `spec.replicas: 3` là mong muốn của Deployment. Trong vòng Argo CD, live Deployment là một đối tượng cần được đối chiếu với manifest sinh từ nguồn. Cùng một đối tượng có thể là đầu ra của vòng này và đầu vào của vòng khác.

Kubernetes mô tả spec là đặc tính mong muốn và status là trạng thái do hệ thống cùng các thành phần cập nhật. Phân biệt này giúp đọc đối tượng đúng theo vai trò của từng phần. [Objects In Kubernetes](https://kubernetes.io/docs/concepts/overview/working-with-objects/)

### Một cách hỏi rõ hơn

Thay vì chỉ hỏi “giá trị này nằm ở Git hay Kubernetes?”, hãy hỏi:

1. Giá trị hiện được lưu ở đâu?
2. Ai được phép quyết định giá trị?
3. Controller hoặc quy trình nào thực thi quyết định đó?
4. Nếu có chênh lệch, bên nào sẽ được dùng để hòa giải?

Bốn câu hỏi này giúp tránh nhầm “đang tồn tại trong cluster” với “đã được chấp thuận làm cấu hình lâu dài”.

## 2. Nơi lưu và nguồn quyết định là hai trục khác nhau

| Ví dụ | Nơi đang lưu giá trị có hiệu lực | Nguồn quyết định được thiết kế |
|---|---|---|
| Image của Deployment do Argo CD quản lý | Đối tượng Deployment trong Kubernetes | Manifest render từ cấu hình đã chọn |
| Replica do HPA quản lý | Trường scale/replica của workload | Chính sách HPA và metric |
| Trạng thái Pod Ready | Status trong Kubernetes | Quan sát của node và các controller liên quan |
| Cấu hình Application | Custom resource Application | Git, ApplicationSet hoặc quy trình quản trị đã chọn |
| Credential truy cập repository | Cơ chế Secret/cấu hình của hệ thống | Hệ thống quản lý credential cùng quy trình cấp quyền |
| Dữ liệu đơn hàng | Database hoặc kho lưu trữ ứng dụng | Giao dịch và nghiệp vụ của ứng dụng |

Không thể xác định ranh giới chỉ bằng loại đối tượng. Một ConfigMap có thể do Git quản lý; ConfigMap khác có thể do operator sinh ra. Một Secret có thể đến từ hệ thống quản lý secret ở cluster đích.

Cần xác định quyền sở hữu theo từng đối tượng và, khi cần, theo từng trường.

## 3. Bốn lớp cấu hình cần nhìn riêng

### 3.1. Nguồn khai báo trong Git

Nguồn có thể gồm YAML, Helm chart/values, Kustomize base/overlay, Application, AppProject và các cấu hình được tổ chức chọn quản lý bằng Git.

Git cung cấp lịch sử và quy trình thay đổi. Để trở thành nguồn đáng tin cậy, repository cần có quyền truy cập, review và bảo vệ branch phù hợp. Một giá trị đã được commit vào nhánh cá nhân chưa chắc là cấu hình mà production đang theo dõi.

### 3.2. Application đang có hiệu lực

Application trong Kubernetes mô tả Argo CD cần đọc nguồn nào và triển khai tới đâu. Những trường như repository, revision, path, destination, parameters và sync policy ảnh hưởng trạng thái mong muốn được tính ra.

Application có thể:

- Được bootstrap trực tiếp rồi quản lý theo quy trình riêng.
- Được một Application khác quản lý từ Git.
- Được ApplicationSet tạo ra.
- Được thay đổi qua UI/CLI/API trong phạm vi được cấp quyền.

Nếu chưa quản lý định nghĩa Application trong Git, repository workload không tự chứa toàn bộ quyết định triển khai.

### 3.3. Manifest sau render

Helm values hoặc Kustomize overlay là đầu vào, còn Deployment, Service và các tài nguyên được render là đầu ra Argo CD đối soát.

Cần xem kết quả render để biết image, namespace, replica hoặc tham số cuối cùng thực sự là gì. Một giá trị trong file mặc định có thể bị values môi trường hoặc parameter override thay thế.

### 3.4. Live state trong Kubernetes

Live state gồm đối tượng đã được API chấp nhận, giá trị mặc định, các cập nhật hợp lệ từ controller và thông tin vận hành.

Nó là bằng chứng về điều đang tồn tại, nhưng không tự là bản khai báo chuẩn để đưa ngược vào Git. Trước khi dùng làm đầu vào lâu dài, cần phân loại nguồn và quyền sở hữu của các trường.

### Bảng đối chiếu

| Lớp | Dùng để trả lời | Sai lầm thường gặp |
|---|---|---|
| Git | Nhóm đã chấp thuận điều gì ở revision nào? | Đọc nhầm branch hoặc bỏ qua dependency |
| Application | Argo CD đang được yêu cầu dùng nguồn và chính sách nào? | Giả định spec luôn khớp bản trong Git |
| Manifest render | Đầu ra mong muốn cụ thể là gì? | Chỉ xem values mà không xem kết quả |
| Live state | Cluster đang có gì và báo kết quả ra sao? | Sao chép toàn bộ đối tượng sống vào Git |

## 4. Ví dụ: cùng một Deployment ở Git và trong cluster

Một Deployment trong Git có thể chứa:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: orders-dev
  labels:
    app: orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: orders
          image: registry.example.com/team/orders:git-a111111
~~~

Tên và địa chỉ image chỉ dùng để minh họa. Manifest thực tế cần có các trường ứng dụng yêu cầu.

Khi đọc lại từ Kubernetes, bạn có thể thấy thêm metadata và status. Trích đoạn minh họa:

~~~yaml
metadata:
  uid: "<uid-do-kubernetes-cap>"
  resourceVersion: "<phien-ban-doi-tuong>"
  generation: 4
  creationTimestamp: "<thoi-diem-tao>"
spec:
  replicas: 3
status:
  replicas: 3
  readyReplicas: 3
  availableReplicas: 3
~~~

Đây là trích đoạn giải thích, không phải manifest hoàn chỉnh để apply.

### Những gì cần phân biệt

- `spec.replicas` diễn đạt số replica mong muốn ở lớp Deployment.
- `status.readyReplicas` báo số replica đã sẵn sàng theo trạng thái được quan sát.
- `uid` nhận diện một lần tồn tại cụ thể của đối tượng.
- `resourceVersion` phục vụ phiên bản đối tượng trong API.
- `generation` giúp theo dõi thay đổi cấu hình theo quy tắc của tài nguyên.

Không nên đưa metadata do hệ thống cấp và status hiện thời vào cấu hình ứng dụng chỉ vì chúng xuất hiện trong lệnh export.

Mặt khác, không phải mọi metadata đều là dữ liệu cần loại bỏ. Tên, namespace, label nghiệp vụ, annotation cấu hình và finalizer do quy trình quản lý yêu cầu có thể là một phần của ý định. Cần hiểu từng trường thay vì xóa metadata hàng loạt.

### Không phải loại tài nguyên nào cũng dùng spec

ConfigMap dùng `data`, Secret dùng các trường dữ liệu của Secret, còn Role dùng `rules`. Phân biệt “mong muốn” và “quan sát” là về ý nghĩa, không phải quy tắc rằng chỉ những gì nằm dưới `spec` mới được quản lý trong Git.

## 5. Cấu hình của chính Argo CD cũng ở Kubernetes

Argo CD không chỉ quản lý tài nguyên ứng dụng. Bản thân hệ thống có các tài nguyên cấu hình như:

| Thành phần cấu hình | Ví dụ biểu diễn |
|---|---|
| Định nghĩa ứng dụng | Application |
| Phạm vi nguồn, đích và chính sách theo project | AppProject |
| Sinh nhiều Application | ApplicationSet |
| Thiết lập hệ thống | ConfigMap phù hợp với loại cấu hình |
| RBAC của Argo CD | Cấu hình trong `argocd-rbac-cm` |
| Kết nối repository hoặc cluster | Secret và cấu hình kết nối tương ứng |
| Tùy chọn chạy thành phần | Cấu hình triển khai hoặc tham số hệ thống |

Tài liệu Argo CD hỗ trợ định nghĩa declarative cho ứng dụng, project và các thiết lập bằng Kubernetes manifest. Những manifest đó có thể được quản lý qua quy trình khai báo của tổ chức. [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/)

Điều này tạo ra hai phạm vi thay đổi:

1. **Cấu hình ứng dụng:** image, Deployment, Service, values và overlay.
2. **Cấu hình hệ thống phân phối:** nguồn được tin cậy, quyền, cluster đích, controller và các chính sách chung.

Quyền đổi image một dịch vụ thường cần hẹp hơn quyền sửa RBAC của Argo CD. Khi Argo CD quản lý chính cấu hình của nó, repository chứa cấu hình quản trị phải được bảo vệ theo phạm vi ảnh hưởng đó.

### Bootstrap là một phần của thiết kế

Để Argo CD đọc được Git cần có cài đặt, quyền và kết nối ban đầu. Không thể chỉ nói “mọi thứ ở Git” rồi bỏ qua cách cấp credential đầu tiên, cách khôi phục kết nối hoặc cách xác thực khi hệ thống lỗi.

Một thiết kế rõ cần ghi:

- Những gì được khởi tạo ngoài vòng GitOps.
- Những gì sau bootstrap sẽ do Git quản lý.
- Hệ thống nào cấp secret.
- Ai có thể khôi phục đường truy cập.
- Cách ngăn việc thay đổi tạm thời trở thành cấu hình không được ghi nhận.

## 6. Khi Application cũng được Git quản lý

Xét hai tầng:

~~~mermaid
flowchart TD
    ControlGit["Git quản trị: Application và chính sách"]
    Parent["Application hoặc cơ chế bootstrap quản lý"]
    AppCR["Application orders-dev trong Kubernetes"]
    WorkGit["Git workload: chart, values hoặc overlay"]
    Child["Đối soát orders-dev"]
    Dep["Deployment orders trong Kubernetes"]
    Pods["ReplicaSet và Pod"]
    ControlGit --> Parent
    Parent --> AppCR
    AppCR --> Child
    WorkGit --> Child
    Child --> Dep
    Dep --> Pods
~~~

Nếu ai đó sửa `targetRevision` của Application trực tiếp:

- Ở tầng con, Application có thể dùng revision mới để render.
- Ở tầng quản lý Application, thay đổi đó có thể là drift so với Git.
- Khi tầng trên đối soát, Application có thể bị đưa về spec đã khai báo.

Nếu ApplicationSet sinh Application, template và dữ liệu generator là nguồn cần kiểm tra. Sửa đối tượng con không nhất thiết là cách thay đổi lâu dài.

### Một Application có thể Synced nhưng quyết định ngoài Git vẫn tồn tại

Giả sử chart trong Git chọn image v1, nhưng người dùng đặt parameter override image v2 trên Application. Nếu v2 trở thành đầu vào render có hiệu lực và live workload khớp v2, Application có thể báo Synced.

Điều đó chứng minh live workload khớp đầu vào có hiệu lực, không chứng minh toàn bộ quyết định đã nằm trong repository mà người review đang xem.

Tài liệu Parameter Overrides nêu rõ nguồn quyết định khi dùng override ngoài Git trở thành sự kết hợp giữa Git và override ứng dụng. Cần quản lý chúng có chủ đích và đưa vào Git nếu đó là mô hình vận hành đã chọn. [Parameter Overrides](https://argo-cd.readthedocs.io/en/stable/user-guide/parameters/)

## 7. Phân quyền sở hữu theo trường

Một đối tượng có thể có nhiều bên tham gia hợp lệ:

| Phần dữ liệu | Chủ thể có thể quản lý |
|---|---|
| Image và cấu hình Pod template | GitOps của nhóm ứng dụng |
| Replica theo tải | HPA |
| Sidecar được chèn | Admission webhook theo chính sách cluster |
| Certificate hoặc Secret sinh ra | Controller chuyên trách |
| Status | Controller tương ứng |
| Metadata theo dõi của Argo CD | Argo CD |
| Dữ liệu nghiệp vụ | Ứng dụng và hệ thống lưu trữ |

Nếu hai bên đều liên tục đặt cùng một trường tới hai giá trị khác nhau, hệ thống có thể dao động hoặc xuất hiện diff kéo dài.

### Ví dụ với HPA

Nhóm muốn Git giữ chính sách HPA, còn HPA quyết định replica theo tải. Nếu Deployment trong Git cũng liên tục ấn định một giá trị replica cố định, phải đánh giá cách hai cơ chế tương tác.

Một lựa chọn là không khai báo trường replica cố định trong nguồn mà GitOps quản lý khi thiết kế tài nguyên cho HPA. Với tài nguyên đã tồn tại, chuyển quyền cần được đánh giá để tránh giá trị bị reset theo cách apply hoặc lịch sử quản lý trường.

Trong một số mô hình, có thể cần cấu hình diff cho đúng trường. Tuy nhiên, `ignoreDifferences` điều chỉnh so sánh; hành vi trong sync còn liên quan `RespectIgnoreDifferences` và điều kiện của tùy chọn đó. Không nên dùng một rule bỏ qua để ngầm thay cho toàn bộ thiết kế sở hữu. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/)

### managedFields giúp được gì?

Kubernetes có thông tin quản lý trường, đặc biệt có ý nghĩa trong Server-Side Apply. Nó giúp xác định manager liên quan và phát hiện xung đột ở các trường được áp dụng.

Thông tin này là bằng chứng kỹ thuật, không tự là văn bản phân công trách nhiệm của tổ chức. Thấy một manager xuất hiện không có nghĩa mọi thay đổi của nó đều nên được chấp nhận. [Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/)

## 8. Drift có phải luôn là lỗi?

Drift là chênh lệch liên quan giữa trạng thái mong muốn và trạng thái quan sát theo cách so sánh được cấu hình. Nguyên nhân và mức cần xử lý có thể khác nhau.

| Tình huống | Cách hiểu |
|---|---|
| Người dùng đổi image trực tiếp | Có quyết định triển khai ngoài nguồn đang quản lý |
| HPA điều chỉnh replica | Có thể là hành vi hợp lệ nếu đã thiết kế ranh giới |
| Webhook chèn sidecar | Có thể là biến đổi được cluster yêu cầu |
| API bỏ field không hợp lệ | Nguồn khai báo cần được sửa |
| Chart sinh dữ liệu ngẫu nhiên | Đầu ra mong muốn không ổn định |
| Một tài nguyên bị xóa ngoài Git | Cần xem cơ chế tạo lại và ảnh hưởng dịch vụ |
| Pod chết rồi được tạo lại | Có thể là vòng phục hồi bình thường của Kubernetes |

Argo CD hỗ trợ tùy chỉnh diff, nhưng nên bắt đầu từ việc hiểu nguyên nhân, sửa nguồn hoặc làm rõ quyền sở hữu. Bỏ qua một trường nhạy cảm chỉ để Application hết màu cảnh báo có thể làm mất khả năng phát hiện thay đổi quan trọng. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/)

### Self-heal thực thi nguồn được chọn

Khi self-heal được cấu hình, Argo CD có thể đưa live state về trạng thái mong muốn trong phạm vi nó quản lý. Nó không tự biết một sửa tay là “tốt hơn” hay “khẩn cấp hơn” chỉ vì người trực đã thực hiện.

Nếu sửa tay là quyết định cần giữ lâu dài, phải đưa nó về đúng nguồn quản lý hoặc điều chỉnh ranh giới một cách được chấp thuận. Nếu đó chỉ là thử nghiệm, để GitOps khôi phục có thể là kết quả mong muốn của bài thực hành.

## 9. Phạm vi tài nguyên và phạm vi xóa

Argo CD không coi mọi đối tượng trong một namespace là tài nguyên cần khớp Git của một Application. Hệ thống sử dụng cơ chế tracking để liên hệ tài nguyên với Application.

Cần phân biệt:

- Tài nguyên được khai báo trực tiếp trong đầu ra của Application.
- Tài nguyên con do controller sinh từ tài nguyên đó.
- Tài nguyên khác cùng namespace.
- Tài nguyên dùng chung với ứng dụng hoặc cơ chế khác.

Ví dụ, Deployment được Git khai báo, còn ReplicaSet và Pod thường do các controller Kubernetes tạo. Việc UI hiển thị tài nguyên con không có nghĩa nhóm cần commit từng Pod đó vào Git.

Argo CD hỗ trợ các phương thức tracking dựa trên annotation hoặc label tùy cấu hình. Cần kiểm tra phương thức của instance thực tế khi đánh giá quyền sở hữu, chia sẻ tài nguyên và hành vi prune. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/)

### Bỏ file khỏi Git không có một kết quả xóa duy nhất

Một tài nguyên không còn trong đầu ra mong muốn có thể được đánh dấu cần xóa, nhưng việc xóa còn phụ thuộc prune, sync policy, annotation và các giới hạn liên quan.

Không nên suy luận:

~~~text
Xóa file trong Git = xóa ngay mọi thứ tương ứng trong cluster
~~~

Cũng không nên suy luận rằng tắt prune sẽ giữ an toàn mọi dữ liệu trong mọi trường hợp. Xóa một tài nguyên cha, finalizer, garbage collection và chính sách của controller khác vẫn cần được đánh giá riêng.

Với tài nguyên có dữ liệu bền vững, việc ngừng quản lý, xóa đối tượng và xóa dữ liệu là ba quyết định cần làm rõ.

## 10. Secret: khai báo cách lấy và bảo vệ giá trị

Một Secret là đối tượng Kubernetes nhưng giá trị của nó không nhất thiết nên được lưu trực tiếp trong Git.

Base64 là mã hóa biểu diễn, không phải mã hóa bảo mật. Một Secret YAML có dữ liệu base64 vẫn có thể làm lộ thông tin nếu được đưa vào repository không phù hợp. [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)

Có thể thiết kế để:

- Git khai báo tham chiếu tới secret cần có.
- Controller hoặc hệ thống tại cluster đích lấy hoặc tạo secret.
- Hệ thống quản lý secret chịu trách nhiệm phiên bản, xoay vòng và quyền đọc.
- Workload sử dụng secret theo cơ chế đã được thống nhất.

Trong mô hình dùng công cụ mã hóa cho Git, cần quản lý thêm khóa giải mã, người được quyền giải mã và cách khôi phục. Chỉ nhìn thấy dữ liệu đã mã hóa trong repository chưa trả lời được những câu hỏi này.

Tài liệu Argo CD phân biệt việc cung cấp secret ở cluster đích với việc chèn secret trong bước sinh manifest và khuyến nghị cách ở cluster đích. Cách lựa chọn ảnh hưởng tới phạm vi dữ liệu nhạy cảm mà Argo CD và cache phải tiếp cận. [Secret Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/)

### Secret đổi không luôn đồng nghĩa commit ứng dụng đổi

Khi hệ thống secret độc lập xoay vòng giá trị, Git có thể vẫn giữ cùng một tham chiếu. Đây có thể là thiết kế hợp lệ. Tuy nhiên, ứng dụng có nạp lại giá trị không và lúc nào phải restart vẫn cần được xác định.

Ranh giới cần ghi rõ giữa ý định dùng secret nào, giá trị đang được cung cấp và cách workload tiêu thụ giá trị đó.

## 11. Git không phải bản sao lưu toàn bộ cluster

Git có thể giúp tái tạo định nghĩa tài nguyên, nhưng một repository thường không chứa:

- Dữ liệu database và nội dung PersistentVolume.
- Trạng thái giao dịch của dịch vụ bên ngoài.
- Secret hoặc khóa giải mã nằm ngoài Git.
- Nội dung artifact đã bị xóa khỏi registry.
- Mọi cấu hình bootstrap và quyền truy cập.
- Trạng thái vận hành tại thời điểm sự cố.

Có manifest PVC không có nghĩa có bản sao dữ liệu bên trong volume. Có image digest không có nghĩa registry còn giữ artifact để kéo.

### Hai bài toán khôi phục cần tách

| Bài toán | Đầu vào điển hình |
|---|---|
| Khôi phục hệ thống phân phối | Cài đặt Argo CD, cấu hình, danh tính, kết nối nguồn và cluster |
| Khôi phục dịch vụ | Manifest, artifact, secret, dữ liệu bền vững và dependency cần thiết |

Argo CD có cơ chế import/export dữ liệu quản trị cho mục đích khôi phục. Cơ chế đó cần được dùng trong kế hoạch phù hợp và không thay backup dữ liệu ứng dụng. [Disaster Recovery](https://argo-cd.readthedocs.io/en/stable/operator-manual/disaster_recovery/)

Rollback manifest cũng có cùng giới hạn: quay về image trước không tự đảo ngược migration dữ liệu hoặc giao dịch đã phát sinh.

## 12. Chuyển cấu hình đang có trong cluster vào Git

Đây là công việc thiết kế quyền sở hữu, không chỉ là export rồi commit.

### Quy trình chuyển giao

1. **Kiểm kê:** xác định tài nguyên, dependency và controller đang tham gia.
2. **Chọn phạm vi:** đối tượng và trường nào sẽ do GitOps quản lý.
3. **Trích ý định:** lấy những trường cấu hình cần thiết, phân loại metadata và loại dữ liệu quan sát.
4. **Bảo vệ secret:** xử lý credential trước khi đưa nội dung vào Git.
5. **Render và kiểm tra:** xác nhận đầu ra mong muốn phù hợp tài nguyên hiện có.
6. **Xem diff:** nhận diện phần thay đổi có chủ đích và phần khác biệt cần giải thích.
7. **Chuyển quyền:** điều chỉnh automation cũ để tránh hai bên cùng ghi.
8. **Quan sát:** xác nhận ứng dụng vẫn hoạt động và các cập nhật controller hợp lệ vẫn được giữ.
9. **Ghi trách nhiệm:** cập nhật runbook và người sở hữu cấu hình.

Không nên dùng toàn bộ output `kubectl get ... -o yaml` như bản chuẩn mà không xem xét. Nó có thể chứa field hệ thống, dữ liệu nhạy cảm hoặc giá trị được cấp phát mà việc tái tạo cần chính sách riêng.

Cũng cần nhớ `kubectl get all` không liệt kê mọi loại tài nguyên trong cluster. Việc kiểm kê phải dựa trên loại tài nguyên và dependency thực tế.

### Những gì cần xác minh trước lần sync đầu tiên

- Application sẽ nhận diện đúng tài nguyên đang có.
- Namespace, tên và selector phù hợp.
- Các field bất biến được hiểu rõ.
- HPA, operator và công cụ triển khai cũ không tranh quyền.
- Không có prune hoặc thay thế tài nguyên ngoài ý định.
- Artifact và secret cần thiết còn sẵn sàng.
- Có người theo dõi và điều kiện khôi phục nếu phát sinh ảnh hưởng.

## 13. Xử lý thay đổi trực tiếp theo đúng ranh giới

Giả sử người trực thay image hoặc replica trong cluster để giảm ảnh hưởng một sự cố. Sau khi can thiệp, cần chọn một trong các kết quả được chấp thuận:

| Kết quả mong muốn | Việc cần làm |
|---|---|
| Giữ thay đổi lâu dài | Đưa quyết định vào nguồn khai báo có hiệu lực, review và xác nhận |
| Khôi phục cấu hình đã khai báo | Để cơ chế phù hợp hoặc thao tác được phép đưa tài nguyên về nguồn |
| Giao trường cho controller khác | Thiết kế lại phạm vi trường, diff/apply và quyền sở hữu |
| Tạm thời giữ khác biệt | Ghi rõ thời hạn, người theo dõi và cách khép lại ngoại lệ |

Các bước chung:

1. Ghi nhận diff, lý do và ảnh hưởng.
2. Xác định nguồn có thẩm quyền của trường đã sửa.
3. Xác định controller có thể ghi đè thay đổi.
4. Chốt quyết định lâu dài.
5. Thực hiện qua nguồn quản lý phù hợp.
6. Khôi phục chính sách đối soát và quyền tạm thời đã điều chỉnh.
7. Xác nhận lại cả trạng thái khai báo lẫn kết quả phục vụ.

Một thay đổi bị hoàn nguyên sau vài giây có thể là hệ thống đang làm đúng chính sách, nhưng cũng có thể cho thấy nhóm chưa thiết kế tốt quy trình can thiệp. Cần sửa ranh giới vận hành thay vì để người và controller liên tục ghi đè nhau.

## 14. Thực hành lập bản đồ nguồn quyết định

Chọn một Application dev có sẵn và dùng quyền quan sát phù hợp.

### Bước A: Quan sát các lớp

~~~sh
argocd app get orders-dev -o json
argocd app diff orders-dev

kubectl -n argocd get application orders-dev -o yaml
kubectl -n orders-dev get deployment orders -o yaml
kubectl -n orders-dev get hpa
~~~

Thay tên theo môi trường. Nếu không có HPA, ghi rõ replica đang do cơ chế nào quản lý.

Không xuất Secret ra terminal hoặc đưa dữ liệu nhạy cảm vào báo cáo chỉ để hoàn thành bài thực hành.

### Bước B: Điền bảng sở hữu

| Trường hoặc dữ liệu | Nguồn được chấp nhận | Bên thực thi | Có cần lưu Git? |
|---|---|---|---|
| Image | Điền giá trị và nguồn thực tế | Argo CD/Kubernetes | Theo thiết kế |
| Replica | Git hoặc HPA theo thực tế | Controller tương ứng | Theo quyền sở hữu |
| Label/annotation quan trọng | Chính sách của nhóm | Argo CD hoặc controller | Theo mục đích |
| Status sẵn sàng | Quan sát runtime | Controller Kubernetes | Không dùng làm ý định |
| Secret ứng dụng | Hệ thống cấp secret | Controller/workload phù hợp | Tham chiếu hoặc dạng được bảo vệ |
| Dữ liệu bền vững | Hệ thống lưu trữ | Ứng dụng/storage | Backup theo cơ chế dữ liệu |

### Bước C: Theo dấu một khác biệt

Chọn một diff đang có hoặc một ví dụ giả lập, rồi mô tả:

- Giá trị trong nguồn là gì.
- Giá trị trong live state là gì.
- Ai đã hoặc có thể thay đổi giá trị.
- Chênh lệch có được thiết kế chấp nhận không.
- Nếu cần giữ, phải sửa ở nguồn nào.
- Cách xác nhận sau khi hòa giải.

Kết quả cần thể hiện được ranh giới theo từng trường và từng vòng đối soát. Một cấu hình dễ vận hành là cấu hình mà nhóm biết rõ giá trị nào do Git quyết định, giá trị nào do hệ thống khác quyết định và cách xử lý khi chúng không còn thống nhất.
