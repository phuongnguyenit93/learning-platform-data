# Đọc cây tài nguyên và xác định thay đổi trước đồng bộ

Trước khi sync, cần biết Argo CD sẽ tác động tới những tài nguyên nào và thay đổi đó có ý nghĩa gì với workload. Cây tài nguyên giúp nhìn cấu trúc hiện tại; diff giúp đối chiếu trạng thái thực tế với đầu ra mong muốn. Hai góc nhìn bổ sung cho nhau, nhưng không tự thay thế việc đánh giá chính sách sync, quyền sở hữu và ảnh hưởng vận hành.

Bài học thuộc chương **Ứng dụng đầu tiên**. Ví dụ sử dụng Application `hello-dev` với Deployment và Service tên `hello` trong namespace `gitops-lab`.

Sau bài học, bạn có thể:

- Phân biệt tài nguyên được Application khai báo với tài nguyên con do Kubernetes sinh.
- Đọc sync status, health và thông báo của từng tài nguyên.
- Phân loại thay đổi tạo mới, cập nhật, cần xóa và có nguy cơ tạo lại.
- Dùng UI và CLI để xem cây cùng diff ở đúng revision.
- Viết một nhận định trước sync có phạm vi và điều kiện hoàn tất rõ ràng.

## 1. Bắt đầu từ đúng Application và revision

Trước khi đọc cây, kiểm tra:

| Thông tin | Điều cần đối chiếu |
|---|---|
| Instance Argo CD | Đúng môi trường và context |
| Tên/namespace Application | Đúng đối tượng đang được giao |
| Project | Đúng phạm vi ứng dụng |
| Source | Repository, revision, path và tham số |
| Destination | Cluster và namespace workload |
| Revision đã resolve | Commit thực tế đang được so sánh |
| Sync policy | Manual hay tự động, có self-heal/prune không |
| Operation | Có thao tác đang chạy hoặc kết quả lỗi cần đọc không |

Một cây tài nguyên trông quen thuộc vẫn có thể thuộc cluster khác. Đừng dùng riêng tên Deployment để nhận diện môi trường.

Trong bài thực hành cần thời gian review trước sync, nên dùng Application có chính sách manual đã được nhóm lựa chọn. Với auto-sync, thay đổi có thể được thực thi ngay khi được phát hiện; quy trình review phải nằm ở nguồn hoặc cổng được thiết kế trước đó.

### Làm mới dữ liệu có chủ đích

~~~powershell
argocd app get hello-dev --refresh
argocd app get hello-dev --show-operation
~~~

Refresh yêu cầu đánh giá lại thông tin, còn sync yêu cầu áp dụng trạng thái. Khi auto-sync đang bật, việc refresh phát hiện một khác biệt vẫn có thể dẫn tới đồng bộ theo chính sách.

Ghi lại revision và thời điểm quan sát, vì branch có thể tiếp tục di chuyển trong lúc bạn review.

## 2. Cây tài nguyên biểu diễn những gì?

Một ứng dụng nhỏ có thể được hình dung:

~~~text
Application/hello-dev
├── Deployment/hello                 [được khai báo]
│   └── ReplicaSet/hello-7c8f9d...     [controller sinh]
│       └── Pod/hello-7c8f9d...-...    [controller sinh]
└── Service/hello                    [được khai báo]
~~~

Tên ReplicaSet và Pod được rút gọn để minh họa. Thực tế có thể có nhiều ReplicaSet và nhiều Pod trong quá trình rollout.

Deployment và Service là tài nguyên đầu ra từ nguồn Application. ReplicaSet cùng Pod xuất hiện do các controller Kubernetes hiện thực hóa Deployment. Không cần có một file Git cho từng Pod đang thấy trong cây.

Tài liệu Resources View phân biệt danh sách tài nguyên được Argo CD quản lý trực tiếp với tài nguyên con do controller sinh; cây trong trang Application là nơi có thể quan sát các tài nguyên con đó. [Resources View](https://argo-cd.readthedocs.io/en/stable/user-guide/resources-view/)

### Ba loại quan hệ dễ bị nhầm

~~~mermaid
flowchart TD
    App["Application hello-dev"]
    Dep["Deployment hello"]
    Svc["Service hello"]
    RS["ReplicaSet"]
    Pod["Pod"]
    App -->|"quản lý từ nguồn"| Dep
    App -->|"quản lý từ nguồn"| Svc
    Dep -->|"owner/controller"| RS
    RS -->|"owner/controller"| Pod
    Svc -.->|"selector chọn Pod"| Pod
~~~

- Quan hệ Application–resource liên quan phạm vi quản lý của Argo CD.
- Quan hệ owner/dependent của Kubernetes giúp xác định tài nguyên cha–con và vòng đời.
- Service chọn Pod bằng label selector; Service không phải chủ sở hữu của Deployment hay Pod chỉ vì định tuyến tới chúng.

Kubernetes sử dụng owner references cho các quan hệ sở hữu và phụ thuộc. Không nên suy ra mọi đường nối logic của ứng dụng đều là owner reference. [Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/)

### Cây không phải sơ đồ lưu lượng hoàn chỉnh

Cây có thể giúp tìm Pod sau một Deployment, nhưng chưa mô tả đầy đủ:

- Request của người dùng đi qua gateway nào.
- NetworkPolicy có cho phép lưu lượng không.
- Service selector có chọn đúng Pod đang Ready không.
- Một dependency bên ngoài có hoạt động không.
- Ứng dụng có trả đúng kết quả nghiệp vụ không.

Muốn đánh giá đường phục vụ phải kết hợp cấu hình, trạng thái và kiểm tra phù hợp.

## 3. Nhận diện tài nguyên bằng đầy đủ danh tính

Một tài nguyên cần được xác định bằng các thông tin:

~~~text
API group
Kind
Namespace nếu là tài nguyên namespaced
Name
Cluster đích
~~~

Ví dụ:

~~~text
Cluster: dev
Group: apps
Kind: Deployment
Namespace: gitops-lab
Name: hello
~~~

Hai Deployment cùng tên ở namespace hoặc cluster khác là hai đối tượng khác nhau.

### Tên file không phải danh tính tài nguyên

| Thay đổi trong Git | Hệ quả cần dự đoán |
|---|---|
| Đổi tên file nhưng giữ nguyên nội dung tài nguyên | Có thể không đổi đối tượng Kubernetes |
| Đổi `metadata.name` | Có thể tạo đối tượng mới và làm đối tượng cũ cần prune |
| Đổi namespace của tài nguyên | Chuyển sang một danh tính khác; cần đánh giá tạo mới và xử lý bản cũ |
| Chỉ sửa comment YAML | Có thể không đổi manifest có ý nghĩa |
| Đổi API version | Cần đánh giá hỗ trợ và chuyển đổi API; không tự kết luận luôn là tài nguyên mới |

Nếu cây xuất hiện thêm một Deployment sau “đổi tên cho dễ đọc”, hãy kiểm tra xem nhóm đã đổi tên đối tượng hay chỉ đổi tên file.

## 4. Đọc trạng thái theo hai câu hỏi riêng

### 4.1. Sync status: có khớp trạng thái mong muốn không?

Sync status liên quan kết quả so sánh. Với tài nguyên được quản lý, có thể gặp:

| Quan sát | Cách hiểu ban đầu |
|---|---|
| Synced | Đang khớp theo đầu vào và cách so sánh có hiệu lực |
| OutOfSync | Có khác biệt liên quan cần đọc |
| Tài nguyên mong muốn chưa có ở live | Có thể cần tạo mới, đồng thời có thông tin Missing |
| Tài nguyên live không còn ở desired | Có thể cần xử lý prune |
| Không có kết quả so sánh đáng tin | Đọc lỗi nguồn, render, quyền hoặc trạng thái quan sát |

Không nên coi OutOfSync là đồng nghĩa dịch vụ đã gián đoạn. Một ứng dụng đang chạy khỏe có thể chỉ đang chờ áp dụng cấu hình mới.

### 4.2. Health: tài nguyên đang vận hành ra sao?

Health thường cho thấy các tình trạng như Healthy, Progressing, Degraded, Missing, Suspended hoặc Unknown tùy tài nguyên và dữ liệu.

- **Healthy:** đáp ứng đánh giá health được cấu hình cho loại tài nguyên.
- **Progressing:** đang chuyển tới điều kiện cần đạt.
- **Degraded:** có dấu hiệu lỗi theo đánh giá tương ứng.
- **Missing:** tài nguyên cần quan sát chưa có.
- **Suspended:** tài nguyên đang bị tạm dừng theo trạng thái liên quan.
- **Unknown:** chưa có đánh giá phù hợp hoặc có vấn đề cần điều tra.

Argo CD có kiểm tra health cho nhiều loại chuẩn và hỗ trợ tùy chỉnh. Quy tắc là theo loại tài nguyên; Healthy không tự chứng minh mọi chức năng nghiệp vụ đều đúng. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

### Hai ví dụ cần phân biệt

| Tình huống | Nhận định |
|---|---|
| Image trong Git đổi, Pod cũ vẫn phục vụ tốt | Ứng dụng có thể OutOfSync nhưng workload hiện tại vẫn hoạt động |
| Spec live đã nhận image mới, Pod lỗi khởi động | Phần cấu hình có thể khớp nhưng health chưa đạt |

Màu tổng quan giúp ưu tiên quan sát. Thông báo chi tiết, revision và đối tượng lỗi mới giúp xác định việc cần làm.

## 5. Đọc cây trên UI theo một trình tự

Tên nút và cách bố trí có thể khác giữa các phiên bản, nhưng trình tự quan sát có thể giữ ổn định.

### Bước 1: Xem các tài nguyên đầu ra chính

Với ví dụ đơn giản, kỳ vọng Deployment và Service. Nếu thấy thêm Namespace, ClusterRole, CRD hoặc tài nguyên môi trường khác, cần xem lại nguồn và phạm vi.

Điều này không có nghĩa các loại đó luôn sai. Vấn đề là chúng có nằm trong thay đổi được giao hay không.

### Bước 2: Mở nhánh workload

Theo Deployment xuống ReplicaSet và Pod. Quan sát:

- Có bao nhiêu ReplicaSet và replica đang hoạt động.
- Pod nào mới, Pod nào cũ.
- Container có restart không.
- Readiness và reason/message.
- Image hoặc version liên quan khi cần.

Nhiều ReplicaSet không tự là lỗi. Deployment có thể giữ lịch sử cũ, và rollout có thể tạm thời có cả bản cũ lẫn bản mới.

### Bước 3: Đọc thông tin tài nguyên gốc

Xem manifest live, desired hoặc diff theo khả năng của giao diện. Tập trung vào các trường thay đổi có ảnh hưởng.

Với Service, kiểm tra selector và cổng. Với Deployment, kiểm tra Pod template, replica, strategy, probe và tài nguyên.

### Bước 4: Xem lỗi và cảnh báo của Application

Một cây không có đủ tài nguyên có thể do nguồn render lỗi, sai path hoặc không đọc được cluster. Đừng kết luận “Git không có gì” trước khi đọc conditions và thông báo.

### Bước 5: Kiểm tra bộ lọc

Loại tài nguyên bị ẩn, nhánh bị thu gọn hoặc chế độ nhóm node có thể làm cây nhìn thiếu. Khi cần đếm và đối chiếu, mở đúng bộ lọc và nhóm tài nguyên.

Không dựa vào vị trí trái–phải hoặc màu đường nối như một hợp đồng cố định của API.

## 6. Quan sát bằng CLI

Xem thông tin Application và danh sách tài nguyên:

~~~powershell
argocd app get hello-dev
argocd app resources hello-dev
~~~

Xem quan hệ cha–con:

~~~powershell
argocd app resources hello-dev --output tree
argocd app resources hello-dev --output tree=detailed
~~~

CLI hỗ trợ đầu ra tree và tree=detailed, trong đó chế độ chi tiết cung cấp thêm thông tin như tuổi, health và reason theo dữ liệu hiện có. [argocd app resources](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_resources/)

Có thể lấy Application dưới dạng JSON:

~~~powershell
argocd app get hello-dev -o json
~~~

JSON thích hợp khi cần ghi nhận revision, destination, conditions hoặc trạng thái tài nguyên bằng script. Không giả định mọi đối tượng con đều có một mục giống tài nguyên đầu ra trong `status.resources`; cây và danh sách desired/managed có mục đích khác nhau.

### Đối chiếu Kubernetes khi có quyền

~~~powershell
kubectl --namespace gitops-lab get deployment,replicaset,pod,service
kubectl --namespace gitops-lab describe deployment hello
kubectl --namespace gitops-lab get events --sort-by=.metadata.creationTimestamp
~~~

Các lệnh dùng kubecontext của người gọi. Cần chắc chắn đó là cluster destination của Application.

Lệnh `kubectl get all` không đại diện cho mọi loại tài nguyên, còn danh sách ở một namespace không tự nói tất cả tài nguyên đều do cùng Application quản lý.

## 7. Diff là so trạng thái mong muốn với live state

Chạy:

~~~powershell
argocd app diff hello-dev
~~~

Kết quả khác với `git diff`:

| Công cụ | Hai phía đang được so sánh |
|---|---|
| `git diff` | Các phiên bản file hoặc working tree trong Git |
| `argocd app diff` | Manifest mong muốn và live state theo cách Argo CD tính diff |

Một pull request chỉ đổi vài dòng values có thể làm nhiều trường của nhiều tài nguyên thay đổi sau render. Ngược lại, một commit sửa nhiều file có thể render ra cùng tài nguyên như trước.

### Đọc nhãn hai phía trước khi đọc dấu cộng/trừ

Diff tool hoặc tùy chọn có thể trình bày khác nhau. Hãy xem header xác định phía live và target/desired, rồi mô tả thay đổi bằng lời.

Ví dụ minh họa:

~~~diff
 spec:
   template:
     spec:
       containers:
         - name: hello
-          image: registry.example.com/training/hello:v1
+          image: registry.example.com/training/hello:v2
~~~

Trong ví dụ này, giả định phần trừ là live và phần cộng là desired. Nhận định đúng cần là: “Pod template sẽ chuyển image v1 sang v2”, không chỉ “có một dòng xanh”.

### So với revision cụ thể

~~~text
argocd app diff hello-dev --revision FULL_COMMIT_SHA
~~~

`FULL_COMMIT_SHA` là placeholder cho commit đã chọn. Điều này giúp review không bị mơ hồ khi branch tiếp tục đổi.

Bước sync sau đó cần nhất quán với revision đã review hoặc phải đánh giá lại khi revision thay đổi. Với Application nhiều nguồn, còn phải chỉ rõ từng nguồn và revision liên quan theo khả năng CLI.

### Exit code và giới hạn đầu ra

Theo tài liệu lệnh, mặc định có diff có thể trả exit code `1`, còn không có diff trả `0`. Không được coi mọi mã khác 0 là lỗi kết nối hoặc render.

Tài liệu cũng nêu Kubernetes Secret bị bỏ qua khỏi đầu ra lệnh diff này. Vì vậy, “CLI không hiện diff” không tự là bằng chứng rằng secret đã được kiểm tra đầy đủ. [argocd app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/)

Dữ liệu nhạy cảm trong các loại tài nguyên hoặc output khác vẫn cần xử lý theo quyền và cách lưu trữ của môi trường.

## 8. Phân loại thay đổi trước sync

| Nhóm thay đổi | Dấu hiệu | Câu hỏi đánh giá |
|---|---|---|
| Tạo mới | Có desired, chưa có live | Đúng tên/namespace/quyền và dependency chưa? |
| Cập nhật | Cùng tài nguyên, field khác | Ảnh hưởng rollout, lưu lượng hoặc dữ liệu gì? |
| Không còn desired | Có live được quản lý nhưng đã bỏ khỏi nguồn | Có prune không? Ai chấp thuận xóa? |
| Có khả năng tạo lại | Thay field bất biến hoặc dùng cách thực thi thay thế | Có gián đoạn hoặc mất dữ liệu không? |
| Hook | Tài nguyên gắn phase/wave đặc biệt | Chạy khi nào, điều kiện thành công là gì? |
| Thay đổi ngoài dự kiến | Tài nguyên hoặc trường không có trong yêu cầu | Có nguồn dùng chung, override hoặc path sai không? |

### 8.1. Tạo mới

Ở lần sync đầu, Deployment và Service có thể đều chưa tồn tại. Cây chưa có ReplicaSet/Pod là hợp lý vì controller Kubernetes chưa có Deployment để hiện thực hóa.

Trước khi sync, kỳ vọng cụ thể là:

~~~text
Sẽ tạo Deployment/hello.
Sẽ tạo Service/hello.
Kubernetes sẽ sinh ReplicaSet và Pod từ Deployment.
Namespace đã được chuẩn bị ngoài nguồn workload.
~~~

Không cần thêm manifest Pod riêng chỉ vì cây chưa có Pod.

### 8.2. Cập nhật image

Khi image trong Pod template Deployment đổi, Deployment sẽ thực hiện rollout theo strategy. Cây có thể xuất hiện ReplicaSet mới, Pod mới và Pod cũ trong giai đoạn chuyển đổi.

Kubernetes xác định rollout Deployment khi Pod template thay đổi; thay riêng replica là một loại điều chỉnh khác. [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)

Các câu hỏi trước sync:

- Artifact v2 có tồn tại và phù hợp kiến trúc không?
- Probe và cấu hình có còn phù hợp không?
- Strategy có đáp ứng mức sẵn sàng cần giữ không?
- Có tài nguyên để chạy giai đoạn chuyển đổi không?
- Image cũ có thể dùng lại an toàn nếu cần khôi phục không?

### 8.3. Đổi Service selector

Một thay đổi nhỏ:

~~~diff
 spec:
   selector:
-    app.kubernetes.io/name: hello
+    app.kubernetes.io/name: hello-v2
~~~

Nếu Pod template vẫn có label `hello`, Service có thể không chọn Pod mong muốn. Diff chỉ hai dòng nhưng ảnh hưởng tới đường phục vụ.

Cây có thể vẫn có Deployment khỏe và Service tồn tại. Cần đọc quan hệ selector, không chỉ số lượng node hoặc health tổng quan.

### 8.4. Đổi tên tài nguyên

Đổi `metadata.name` của Service từ `hello` sang `hello-web` có thể được nhìn như một đối tượng mới cần tạo cùng một đối tượng cũ không còn trong desired.

Cần đánh giá dependency đang dùng tên DNS cũ, kế hoạch chuyển tiếp và prune. Đây không chỉ là một lần “rename file”.

## 9. Phân biệt prune, orphaned và tài nguyên con

### Tài nguyên cần prune

Là tài nguyên thuộc phạm vi quản lý nhưng không còn trong đầu ra mong muốn, theo cơ chế tracking và so sánh hiện tại. Việc xóa còn phụ thuộc policy và tùy chọn được chọn cho lần sync.

### Tài nguyên orphaned

Argo CD có tính năng theo dõi tài nguyên namespaced cấp cao không thuộc Application nào, với quy tắc và ngoại lệ của project. Một operator có thể tạo tài nguyên hợp lệ nhưng nó vẫn cần được đánh giá trong ngữ cảnh đó.

Orphaned không có nghĩa tài nguyên chắc chắn vô dụng hoặc đã được chấp thuận xóa. [Orphaned Resources Monitoring](https://argo-cd.readthedocs.io/en/stable/user-guide/orphaned-resources/)

### Tài nguyên con

ReplicaSet và Pod do Deployment sinh có thể không nằm trực tiếp trong Git nhưng là thành phần hợp lệ của cây. Chúng không tự trở thành “file thiếu trong repository”.

### Tracking không phải chỉ dựa vào tên

Argo CD liên hệ tài nguyên với Application bằng cơ chế tracking theo cấu hình instance, chẳng hạn annotation hoặc label. Khi thấy tài nguyên chia sẻ hoặc nguồn sở hữu không rõ, phải xác minh tracking và các chủ thể quản lý. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/)

Không sửa annotation tracking để làm cảnh báo biến mất mà chưa biết tác động tới so sánh và prune.

## 10. Diff chưa phải kế hoạch thực thi đầy đủ

Hai Application có cùng diff vẫn có thể thực thi khác nhau do sync policy, option và hook.

Cần xem thêm:

- Prune có được bật hoặc chọn cho thao tác không.
- Có quy tắc giữ tài nguyên hay yêu cầu xác nhận xóa không.
- Có Server-Side Apply, Replace hoặc Force không.
- Có selective sync hoặc chỉ áp dụng tài nguyên OutOfSync không.
- Có hook và sync wave không.
- Có cửa sổ sync hay điều kiện đang chặn không.
- Có tài nguyên được ứng dụng khác cùng quản lý không.

Replace/Force có thể dẫn tới thay thế hoặc xóa/tạo lại tài nguyên tùy cấu hình. Không suy ra “chỉ cập nhật nhẹ” từ số dòng diff nhỏ khi cách thực thi có khả năng phá hủy đối tượng. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/)

Phases và waves cũng ảnh hưởng thứ tự, điều kiện chờ và hook được chạy. Thứ tự file hoặc vị trí node trên UI không thay thế các quy tắc đó. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/)

### Giới hạn dự đoán

Review có thể dự đoán đầu vào và phạm vi tác động, nhưng không bảo đảm:

- Mọi image đều kéo được.
- Mọi admission request đều được chấp nhận.
- Ứng dụng mới không có lỗi runtime.
- Dependency bên ngoài đang sẵn sàng.
- Mọi tài nguyên tạo ra sau đó đều đạt điều kiện đúng thời hạn.

Vì vậy, phần nhận định trước sync phải kèm tiêu chí theo dõi sau sync.

## 11. Xử lý khác biệt không rõ nguyên nhân

Nếu diff có nhiều trường không thuộc yêu cầu, chưa nên tự động bỏ qua hoặc đồng bộ toàn bộ.

Một trình tự điều tra:

1. Xác nhận đúng source, revision và destination.
2. Xem kết quả render, các values/overlay và parameter override.
3. Kiểm tra phần dùng chung có ảnh hưởng nhiều môi trường không.
4. Xem live object và manager/controller đang cập nhật trường.
5. Kiểm tra defaulting, mutation hoặc field không hợp lệ.
6. Đọc ignoreDifferences và sync options đang có hiệu lực.
7. Chốt nguồn có thẩm quyền của từng thay đổi cần giữ.

Ví dụ, HPA thay replica có thể là hành vi đã thiết kế. Ngược lại, một image bị chỉnh tay trong cluster cần được điều tra như thay đổi ngoài luồng đã quản lý.

Một quy tắc ignore quá rộng có thể che khác biệt quan trọng. Tài liệu Diff Customization mô tả các nguyên nhân OutOfSync như mutation, field bị API bỏ hoặc template sinh dữ liệu không ổn định; cần hiểu nguyên nhân trước khi thêm ngoại lệ. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/)

## 12. Viết nhận định trước đồng bộ

Một bản ghi hữu ích không cần dài nhưng phải nói rõ điều sẽ diễn ra.

~~~text
Application:
Instance/project:
Destination:
Revision đã review:
Thời điểm quan sát:

Tài nguyên sẽ tạo:
Tài nguyên sẽ cập nhật:
Tài nguyên có thể cần prune:
Hook hoặc thứ tự đặc biệt:

Thay đổi ảnh hưởng Pod template:
Thay đổi ảnh hưởng Service/lưu lượng:
Thay đổi ảnh hưởng quyền hoặc dữ liệu:

Sync policy và options liên quan:
Khác biệt chưa giải thích được:
Điều kiện cho phép sync:

Kết quả mong đợi sau sync:
Cách theo dõi:
Điều kiện dừng hoặc khôi phục:
~~~

### Ví dụ một thay đổi image đơn giản

~~~text
Revision: commit cấu hình đã chốt trong repository thực hành.
Destination: cluster dev, namespace gitops-lab.

Cập nhật:
- Deployment/hello chuyển image v1 sang v2.
- Service/hello không thay đổi selector hoặc cổng.

Phạm vi:
- Không có tài nguyên mới ngoài workload dự kiến.
- Không có tài nguyên chờ prune trong thay đổi này.
- Không có Force/Replace hoặc hook bổ sung theo cấu hình đã kiểm tra.

Dự kiến:
- Deployment rollout theo strategy hiện có.
- Cây xuất hiện ReplicaSet/Pod cho template mới.
- Pod mới Ready và Service chọn được endpoint phù hợp.

Xác minh:
- Revision đúng, spec image đúng, rollout hoàn tất.
- Kiểm tra HTTP và chỉ số cần thiết đạt yêu cầu.
~~~

Nội dung “không có” trong bản ghi phải đến từ kiểm tra thực tế, không phải giả định mặc định của bài học.

## 13. Thực hành đọc cây và dự đoán thay đổi

Dùng Application dev được phép quan sát. Nếu bài cần chờ review trước sync, giữ chính sách manual theo quy trình thực hành.

### Phần A: Trước lần sync đầu

1. Xem thông tin nguồn–đích và revision.
2. Liệt kê Deployment và Service từ đầu ra mong muốn.
3. Giải thích vì sao chúng có thể Missing và chưa có tài nguyên con.
4. Dự đoán những thành phần Kubernetes sẽ sinh sau khi tạo Deployment.
5. Ghi nhận phạm vi dự kiến trước khi chuyển sang bước sync.

### Phần B: Sau khi ứng dụng đã tồn tại

1. Mở cây trên UI hoặc chạy `argocd app resources hello-dev --output tree`.
2. Phân loại tài nguyên khai báo trực tiếp và tài nguyên con.
3. Xem ReplicaSet/Pod cũ và mới nếu có.
4. Đối chiếu label/selector của Service và Pod.
5. Giải thích riêng sync status và health.

### Phần C: Một đề xuất cập nhật

Chuẩn bị thay đổi image hoặc replica qua Git theo quy trình, nhưng dành thời gian review trước khi áp dụng.

~~~powershell
argocd app get hello-dev --refresh
argocd app resources hello-dev --output tree=detailed
argocd app diff hello-dev
~~~

Ghi revision và lập nhận định: đối tượng nào đổi, cây dự kiến biến đổi ra sao và kết quả nào cần kiểm tra.

### Phần D: Một tình huống giả lập có rủi ro

Trên giấy hoặc branch thử nghiệm, xem một diff đổi tên Service, đổi selector hoặc bỏ một tài nguyên khỏi nguồn. Không cần thực hiện xóa hoặc phá đường phục vụ để hoàn thành bài.

Mô tả tác động và điều kiện cần giải quyết trước sync. Bài thực hành hoàn tất khi bạn có thể chuyển từ một cây và một diff sang nhận định cụ thể về phạm vi thay đổi, thay vì chỉ kết luận “có OutOfSync nên cần bấm Sync”.
