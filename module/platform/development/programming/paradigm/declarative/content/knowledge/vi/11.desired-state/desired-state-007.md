# Tạo mới, cập nhật, thay thế và xóa tài nguyên

Trong mô hình desired state, người dùng khai báo trạng thái tài nguyên cần có, còn hệ thống quản lý vòng đời tài nguyên để đưa trạng thái thực tế tiến gần trạng thái đó. Một tài nguyên có thể là Deployment, Service, database, bucket lưu trữ, máy ảo, tài khoản dịch vụ hoặc một đối tượng nghiệp vụ được quản lý qua API.

Vòng đời thường gồm bốn loại thay đổi: **tạo mới (create), cập nhật (update), thay thế (replace) và xóa (delete)**. Các từ này nghe quen thuộc như CRUD, nhưng trong hệ thống khai báo chúng có thêm một lớp ý nghĩa: hệ thống phải so sánh trạng thái mong muốn với trạng thái hiện tại, xác định thao tác cần thiết, thực hiện thay đổi an toàn và tiếp tục đối soát khi có sai lệch.

Một lệnh gửi thành công không nhất thiết có nghĩa tài nguyên đã đạt trạng thái cuối. Ví dụ, tạo một Deployment chỉ tạo đối tượng điều khiển; các Pod có thể vẫn đang khởi động. Xóa một tài nguyên có finalizer có thể chỉ đánh dấu yêu cầu xóa và chờ dọn dẹp. Do đó, cần phân biệt **yêu cầu thay đổi**, **thao tác API**, **trạng thái quan sát được** và **trạng thái hội tụ**.

## 1. Desired state và vòng đời tài nguyên

### Trạng thái mong muốn và trạng thái thực tế

Một hệ thống desired state thường có hai tập thông tin:

- **Desired state:** cấu hình do người dùng hoặc hệ thống cấp trên khai báo, ví dụ số replica mong muốn là 3, image cần chạy là **app:v2**, dung lượng volume là 100 GiB.
- **Observed state:** trạng thái hệ thống hiện có, ví dụ đang có 2 Pod sẵn sàng, image đang chạy là **app:v1**, volume hiện có 50 GiB.

Controller hoặc reconciler so sánh hai trạng thái rồi xác định hành động cần thực hiện. Sau khi hành động hoàn tất, nó quan sát lại và tiếp tục cho đến khi trạng thái đáp ứng điều kiện hội tụ hoặc gặp lỗi cần xử lý.

~~~mermaid
flowchart TD
    A[Desired state] --> C[Compare desired and observed]
    B[Observed state] --> C
    C --> D{Difference?}
    D -- No --> E[Converged]
    D -- Yes --> F[Choose create, update, replace or delete]
    F --> G[Apply change]
    G --> H[Observe actual result]
    H --> C
~~~

Quá trình này có thể lặp nhiều lần. Một lần gọi API có thể chỉ bắt đầu công việc; controller tiếp tục thử lại nếu tài nguyên chưa sẵn sàng hoặc một phụ thuộc chưa hoàn tất.

### Định danh tài nguyên

Trước khi tạo, cập nhật hoặc xóa, hệ thống phải biết đang nói đến tài nguyên nào. Định danh có thể gồm:

- Loại tài nguyên hoặc API group/version/kind.
- Namespace hoặc phạm vi tổ chức.
- Tên ổn định hoặc khóa nghiệp vụ.
- Một số hệ thống còn dùng ID do server cấp.

Trong Kubernetes, một đối tượng thường được nhận diện bởi API group/version/kind, namespace và name. Trong Terraform, resource address và state giúp liên kết cấu hình với đối tượng thật. Trong API nghiệp vụ, khóa có thể là customerId, accountId hoặc một mã tài nguyên duy nhất.

Nếu định danh thay đổi, hệ thống có thể hiểu nhầm một tài nguyên cũ là tài nguyên khác và tạo mới thay vì cập nhật. Vì vậy, tên và khóa định danh cần ổn định qua các lần triển khai.

## 2. Tạo mới tài nguyên (create)

### Tạo khi tài nguyên chưa tồn tại

Create biểu đạt ý định đưa một tài nguyên mới vào hệ thống. Người khai báo cung cấp loại, định danh và cấu hình ban đầu. API kiểm tra quyền, tính hợp lệ, xung đột tên và các ràng buộc liên quan trước khi lưu đối tượng.

Ví dụ một Deployment Kubernetes:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: example/web:v1
          ports:
            - containerPort: 8080
~~~

Tài liệu YAML mô tả Deployment cần có tên web, ba replica và container dùng image example/web:v1. Nó không chỉ dẫn từng bước tạo Pod. Kubernetes Deployment controller quan sát đối tượng và tạo hoặc điều chỉnh ReplicaSet/Pod để tiến tới trạng thái được yêu cầu.

### Create khác với apply

Trong API kiểu CRUD, create thường có nghĩa tạo một đối tượng mới và báo lỗi nếu định danh đã tồn tại. Ví dụ Kubernetes:

~~~bash
kubectl create -f deployment.yaml
~~~

Nếu đối tượng cùng namespace và tên đã tồn tại, lệnh create thường báo xung đột. Đây là hành vi hữu ích khi caller muốn bảo đảm rằng mình thật sự tạo một đối tượng mới.

Với lệnh khai báo:

~~~bash
kubectl apply -f deployment.yaml
~~~

apply tạo đối tượng nếu chưa có hoặc cập nhật các trường được quản lý nếu đối tượng đã tồn tại. Nó phù hợp cho quy trình lặp lại cùng một cấu hình. Tuy nhiên, apply không đơn giản là ghi đè toàn bộ object; cơ chế merge, field ownership và loại apply ảnh hưởng đến trường nào được thay đổi.

### Giá trị mặc định và trường do server sinh

Không phải mọi trường đều cần khai báo. API server có thể điền giá trị mặc định, cấp ID, timestamp hoặc trường trạng thái. Người dùng thường khai báo phần cấu hình thuộc quyền quản lý của mình; controller và server cập nhật các trường trạng thái.

Ví dụ Kubernetes phân biệt:

- **spec:** phần mô tả cấu hình mong muốn.
- **status:** phần controller/server báo trạng thái quan sát được.

Không nên chỉnh sửa status như thể đó là phần cấu hình mong muốn của người dùng. Với các API khác, tên trường có thể khác, nhưng nguyên tắc phân tách spec và status vẫn hữu ích.

### Tạo tài nguyên có phụ thuộc

Một ứng dụng có thể cần Network, Secret, Database và Service trước khi sẵn sàng. Tạo đối tượng Deployment trước không có nghĩa mọi phụ thuộc đã sẵn sàng. Hệ thống nên khai báo quan hệ phụ thuộc, tham chiếu ổn định và điều kiện readiness.

Nếu một tài nguyên tham chiếu Secret chưa tồn tại, controller có thể chờ và thử lại. Đây là tình huống bình thường trong hệ thống hội tụ; không nhất thiết phải tự viết một chuỗi lệnh cứng nhắc cho mọi thứ, nhưng vẫn phải xác định các phụ thuộc quan trọng và cách báo lỗi.

## 3. Cập nhật tài nguyên (update)

### Cập nhật để thay đổi trạng thái mong muốn

Update áp dụng khi tài nguyên vẫn là cùng một thực thể nhưng một hoặc nhiều thuộc tính cần thay đổi. Ví dụ đổi số replica từ 3 thành 5, nâng image từ app:v1 lên app:v2, tăng giới hạn CPU hoặc thay đổi nhãn quản lý.

Một manifest đầy đủ sau khi cập nhật:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
spec:
  replicas: 5
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: example/web:v2
~~~

Khi cấu hình mới được áp dụng, Deployment controller sẽ điều chỉnh workload theo chính sách rollout. Việc cập nhật Deployment có thể tạo ReplicaSet mới và thay Pod dần dần; nó không nhất thiết xóa toàn bộ Deployment rồi tạo lại.

### PUT và PATCH trong API

Ở mức HTTP/API, hai kiểu cập nhật phổ biến là:

- **PUT:** thường gửi một biểu diễn đầy đủ của tài nguyên tại URI xác định. Theo ngữ nghĩa HTTP, PUT là idempotent; chi tiết create-if-absent hay replace phụ thuộc hợp đồng API.
- **PATCH:** gửi một phần thay đổi hoặc một tài liệu patch. PATCH không mặc định idempotent; điều đó phụ thuộc định dạng patch và thao tác được yêu cầu.

Ví dụ patch một trường:

~~~bash
kubectl patch deployment web -n demo \
  --type=merge \
  -p '{"spec":{"replicas":5}}'
~~~

Patch chỉ nhắm đến trường replica theo nội dung patch. Với mảng, quan hệ lồng nhau và các kiểu patch khác nhau, ngữ nghĩa merge có thể phức tạp; cần đọc tài liệu API thay vì giả định mọi patch đều hợp nhất theo cùng cách.

### Apply và quản lý trường

Kubernetes kubectl apply theo kiểu client-side và Server-Side Apply có cơ chế theo dõi trường khác nhau. Server-Side Apply lưu field ownership trong managedFields; mỗi field manager sở hữu các trường mà nó quản lý. Nếu hai manager cùng muốn thay đổi một trường, API server có thể báo conflict để tránh âm thầm ghi đè quyền sở hữu của bên khác.

Ví dụ:

~~~bash
kubectl apply --server-side \
  --field-manager=platform-deployer \
  -f deployment.yaml
~~~

Field manager nên được đặt tên ổn định theo vai trò của hệ thống. Không nên đổi manager liên tục hoặc dùng --force-conflicts như giải pháp mặc định; force có thể chiếm quyền sở hữu trường của một controller hoặc nhóm khác.

### Tránh ghi đè thay đổi đồng thời

Hai client có thể đọc cùng một phiên bản tài nguyên, sau đó cùng cập nhật. Nếu client thứ hai gửi toàn bộ object cũ kèm một thay đổi khác, nó có thể vô tình ghi đè thay đổi của client thứ nhất.

Các API thường dùng version, ETag hoặc compare-and-swap để phát hiện cập nhật lỗi thời. Trong Kubernetes, metadata.resourceVersion hỗ trợ kiểm soát đồng thời lạc quan; client cần đọc phiên bản mới và thử lại khi nhận conflict.

Trong API nghiệp vụ, có thể dùng trường version:

~~~sql
UPDATE resources
SET configuration = :new_configuration,
    version = version + 1
WHERE resource_id = :resource_id
  AND version = :expected_version;
~~~

Nếu số hàng cập nhật bằng 0, bản ghi đã đổi phiên bản hoặc không còn tồn tại. Ứng dụng cần đọc lại và quyết định có thể hợp nhất thay đổi hay cần người dùng xử lý xung đột.

## 4. Thay thế tài nguyên (replace)

Replace được dùng theo hai nghĩa liên quan nhưng khác nhau:

1. **Thay thế biểu diễn của một đối tượng:** cập nhật toàn bộ object theo nội dung mới, thường gần với PUT.
2. **Thay thế thực thể tài nguyên:** xóa hoặc ngừng tài nguyên cũ rồi tạo một tài nguyên mới vì một thay đổi không thể áp dụng tại chỗ.

Cần xác định đang nói đến nghĩa nào trước khi chọn thao tác.

### Thay thế toàn bộ biểu diễn

Một API có thể cung cấp lệnh replace yêu cầu caller gửi đầy đủ object. Trường bị bỏ khỏi biểu diễn có thể bị đặt lại mặc định hoặc xóa tùy hợp đồng API. Vì vậy, replace đòi hỏi caller biết rõ schema và quyền sở hữu trường.

Ví dụ Kubernetes:

~~~bash
kubectl replace -f deployment.yaml
~~~

Lệnh này cập nhật một đối tượng đã tồn tại theo biểu diễn được gửi và có thể cần resourceVersion hợp lệ. Nó khác kubectl apply ở cách xử lý nội dung khai báo và trường được quản lý. Không dùng replace với một tệp chỉ chứa vài trường nếu API yêu cầu object đầy đủ.

### Thay thế thực thể vì trường bất biến

Một số thuộc tính không thể thay đổi sau khi tài nguyên được tạo. Ví dụ, Kubernetes Deployment có một số trường selector bất biến. Nếu cần đổi selector, cách xử lý có thể là tạo Deployment mới và chuyển workload, hoặc xóa rồi tạo lại tùy thiết kế.

Trong công cụ quản lý hạ tầng như Terraform, thay đổi một thuộc tính được đánh dấu ForceNew có thể khiến resource phải được destroy/create hoặc create/destroy theo chiến lược thay thế. Thứ tự này ảnh hưởng đến downtime, tên tài nguyên, địa chỉ IP, volume và dữ liệu.

### Create-before-destroy và destroy-before-create

Hai chiến lược thường gặp:

- **Create-before-destroy:** tạo tài nguyên mới trước, xác nhận nó sẵn sàng, chuyển traffic/tham chiếu rồi mới xóa tài nguyên cũ. Có thể giảm downtime nhưng cần đủ quota, tên hoặc địa chỉ không xung đột, và có bước chuyển đổi rõ ràng.
- **Destroy-before-create:** xóa tài nguyên cũ trước rồi mới tạo mới. Có thể cần thiết khi tên/địa chỉ phải duy nhất hoặc không thể tồn tại hai bản cùng lúc, nhưng có thể gây gián đoạn.

Không phải mọi loại tài nguyên đều hỗ trợ create-before-destroy. Với database, volume hoặc tài nguyên giữ trạng thái, cần chính sách backup, migration và khả năng tương thích dữ liệu trước khi thay thế.

Trong Terraform, lifecycle meta-argument có thể yêu cầu tạo trước rồi mới hủy:

~~~hcl
resource "example_service" "web" {
  name     = "web"
  replicas = 3

  lifecycle {
    create_before_destroy = true
  }
}
~~~

Đây là yêu cầu cho Terraform lập thứ tự thao tác; nó chỉ khả thi nếu provider và nền tảng cho phép hai resource cùng tồn tại tạm thời. Nếu tên phải duy nhất hoặc resource mới không thể cùng bind vào endpoint cũ, plan có thể thất bại hoặc cần thêm bước chuyển đổi.

### Thay thế không giống cập nhật rollout

Nâng image của container trong Deployment thường là cập nhật Pod template và kích hoạt rollout. Controller tạo ReplicaSet mới, thay Pod theo chiến lược RollingUpdate hoặc Recreate. Đối tượng Deployment vẫn là cùng một tài nguyên.

Ngược lại, thay thế một database instance hoặc một tài nguyên có định danh bất biến có thể tạo ra thực thể mới. Hai trường hợp có rủi ro, thứ tự và cách rollback khác nhau. Không nên gọi mọi thay đổi lớn là replace.

### Kiểm tra trước khi thay thế

Trước khi chọn replacement, cần biết:

- Thuộc tính nào không thể cập nhật tại chỗ?
- Resource cũ có dữ liệu hoặc trạng thái cần chuyển không?
- Tài nguyên mới có thể cùng tồn tại tạm thời không?
- Tham chiếu, DNS, endpoint hoặc quyền truy cập sẽ được chuyển lúc nào?
- Điều kiện readiness nào cho phép chuyển traffic?
- Nếu tạo mới thất bại, tài nguyên cũ còn dùng được không?
- Khi nào được phép xóa tài nguyên cũ?

## 5. Xóa tài nguyên (delete)

### Desired state có thể biểu đạt sự vắng mặt

Trong mô hình desired state, xóa có thể được hiểu là trạng thái mong muốn không còn chứa một tài nguyên do hệ thống quản lý. Reconciler phát hiện tài nguyên tồn tại nhưng không còn trong cấu hình sở hữu và quyết định xóa theo chính sách.

Tuy nhiên, cách hiểu khi bỏ một mục khỏi manifest phụ thuộc công cụ:

- Với Terraform, bỏ một resource khỏi cấu hình đang được quản lý thường khiến kế hoạch đề xuất destroy resource đó, trừ khi dùng cơ chế chuyển quyền quản lý/state phù hợp.
- Với kubectl apply, chỉ bỏ một object khỏi tệp manifest không tự động bảo đảm object sẽ bị xóa. Việc prune phải được bật và quản lý theo phạm vi phù hợp.
- Với API tự xây dựng, cần định nghĩa rõ “không còn khai báo” nghĩa là xóa, bỏ quản lý hay giữ lại.

Không được suy ra hành vi xóa chỉ từ việc một object biến mất khỏi một tệp cấu hình.

### Xóa tường minh

Kubernetes:

~~~bash
kubectl delete deployment web -n demo
~~~

API nhận yêu cầu xóa đối tượng. Với resource được controller quản lý, các đối tượng phụ thuộc như ReplicaSet và Pod có thể được dọn theo owner reference và garbage collection policy.

Trong API REST, DELETE thường nhắm đến một URI định danh. Theo ngữ nghĩa HTTP, DELETE là idempotent về hiệu quả dự kiến của yêu cầu: gọi lặp không làm tài nguyên trở lại. Tuy nhiên, response của lần gọi thứ hai có thể khác (ví dụ 404), và side effect ngoài API vẫn cần được quản lý riêng.

### Xóa không phải lúc nào cũng tức thời

Một tài nguyên có thể có quy trình dọn dẹp trước khi xóa hẳn:

- Ngắt kết nối hoặc chuyển traffic.
- Xóa dữ liệu phụ thuộc.
- Thu hồi IP, credential hoặc quyền.
- Chờ backup hoặc xác nhận chính sách lưu trữ.
- Gỡ tài nguyên khỏi hệ thống bên ngoài.

Trong Kubernetes, deletionTimestamp cho biết yêu cầu xóa đã được ghi nhận. Finalizer có thể giữ đối tượng tồn tại cho đến khi controller hoàn tất công việc dọn dẹp và loại bỏ finalizer. Nếu controller bị lỗi hoặc mất quyền, tài nguyên có thể ở trạng thái Terminating lâu dài.

Không nên xóa finalizer bằng tay chỉ để làm đối tượng biến mất; trước hết phải hiểu công việc dọn dẹp nào đang bị chặn và dữ liệu nào có thể bị bỏ lại.

### Cascade, orphan và thứ tự xóa

Một tài nguyên có thể sở hữu hoặc tham chiếu tài nguyên khác. Khi xóa parent, hệ thống có thể:

- **Cascade delete:** xóa các đối tượng con theo quan hệ sở hữu.
- **Orphan:** giữ đối tượng con lại nhưng bỏ liên kết sở hữu.
- **Foreground deletion:** chờ các đối tượng phụ thuộc được dọn trước khi xóa parent hoàn tất.
- **Background deletion:** xóa parent rồi để controller dọn con ở phía sau.

Trong Kubernetes, garbage collection sử dụng ownerReferences và propagation policy. Đây là quan hệ sở hữu; một tham chiếu thông thường trong cấu hình không nhất thiết có nghĩa là đối tượng kia sẽ bị cascade delete.

Trong hạ tầng, xóa một network có thể bị chặn khi còn máy ảo hoặc load balancer phụ thuộc. Hệ thống nên thể hiện lỗi phụ thuộc rõ ràng thay vì xóa cưỡng bức một tài nguyên nền.

### Retain, backup và bảo vệ dữ liệu

Một số tài nguyên không nên bị xóa tự động chỉ vì cấu hình thay đổi. Persistent volume, database, bucket hoặc khóa mã hóa có thể chứa dữ liệu quan trọng. Cần xác định retention policy, backup, snapshot, soft delete hoặc quy trình phê duyệt.

Với Terraform, lifecycle prevent_destroy có thể bảo vệ một số resource khỏi kế hoạch destroy ngoài ý muốn. Cơ chế này không thay thế backup và cũng không bảo vệ mọi đường xóa bên ngoài Terraform.

## 6. So sánh create, update, replace và delete

| Loại thay đổi | Ý nghĩa | Dấu hiệu thường gặp | Rủi ro cần quản lý |
|---|---|---|---|
| Create | Tạo định danh tài nguyên mới | Tài nguyên chưa tồn tại | Trùng tên, thiếu phụ thuộc, quota |
| Update | Giữ cùng thực thể, thay đổi trường có thể sửa | Cấu hình khác nhưng định danh không đổi | Ghi đè đồng thời, rollout, downtime |
| Replace | Thay biểu diễn đầy đủ hoặc thay thực thể cũ bằng thực thể mới | Trường bất biến hoặc thay đổi yêu cầu recreate | Mất dữ liệu, gián đoạn, chuyển tham chiếu |
| Delete | Đưa tài nguyên về trạng thái vắng mặt | Yêu cầu xóa hoặc không còn được quản lý theo chính sách | Cascade, finalizer, orphan, retention |

Một controller có thể chuyển qua nhiều loại thay đổi trong một lần hội tụ. Ví dụ: tạo database mới, cập nhật Secret chứa endpoint, chuyển Deployment sang endpoint mới, chờ readiness rồi xóa database cũ. Đây là một quy trình nhiều bước, không phải một thao tác atomic duy nhất.

## 7. Idempotency và retry trong vòng đời tài nguyên

### Vì sao reconciler phải chạy lặp an toàn?

Controller có thể nhận cùng một sự kiện nhiều lần, khởi động lại sau khi process chết hoặc retry khi API timeout. Nếu mỗi lần chạy đều tạo thêm một tài nguyên mới, hệ thống sẽ sinh bản sao và lệch trạng thái.

Một thao tác idempotent là thao tác mà áp dụng lặp cùng một ý định không làm trạng thái cuối khác đi sau lần đầu. Trong desired-state system, reconcile nên hướng tới tính idempotent:

- Nếu tài nguyên đã tồn tại và đúng cấu hình, không tạo thêm.
- Nếu replica đã đúng, không tiếp tục tăng.
- Nếu tài nguyên đã vắng mặt, yêu cầu xóa lặp không tạo lỗi nghiệp vụ ngoài dự kiến.
- Nếu update đã được áp dụng, retry không tạo thêm tác dụng phụ không mong muốn.

Idempotency không có nghĩa không có request lặp hoặc không có log lặp. Nó nói về hiệu quả trạng thái và các tác dụng phụ được định nghĩa.

### Timeout tạo ra trạng thái không chắc chắn

Giả sử client gửi yêu cầu create, server đã tạo resource nhưng response bị mất do mạng. Client không biết lệnh đã thành công hay chưa. Nếu gửi lại một create mới với ID ngẫu nhiên, có thể tạo bản sao. Nếu dùng định danh ổn định, client có thể đọc lại resource và so sánh trạng thái trước khi quyết định.

Với thao tác quan trọng, dùng idempotency key hoặc khóa nghiệp vụ duy nhất để server nhận diện yêu cầu lặp. Không nên chỉ dựa vào việc client có nhận được HTTP 200 hay không để kết luận trạng thái thực tế.

### Retry có backoff và giới hạn

Khi phụ thuộc chưa sẵn sàng hoặc API tạm thời lỗi, controller có thể retry với exponential backoff và jitter để tránh nhiều worker cùng dồn request vào một dịch vụ đang quá tải. Cần phân biệt lỗi tạm thời (timeout, 429, 5xx) với lỗi cấu hình hoặc quyền (400, 403) cần người vận hành sửa.

Retry vô hạn không có giới hạn có thể che giấu lỗi và tạo tải nền. Nên ghi nhận trạng thái lỗi, lần thử gần nhất, thời gian thử tiếp theo và điều kiện cần để khôi phục.

## 8. Drift và reconciliation

### Drift là gì?

Drift xảy ra khi trạng thái thực tế khác desired state. Nguyên nhân có thể là:

- Người vận hành chỉnh sửa trực tiếp trên console.
- Một controller khác thay đổi cùng trường.
- Tài nguyên tự điều chỉnh theo autoscaling.
- Một thao tác triển khai trước đó chỉ thành công một phần.
- Một hệ thống bên ngoài thay đổi thuộc tính được quản lý.

Reconciler cần quyết định trường nào được quản lý và ai có quyền sửa. Nếu hệ thống luôn ghi đè mọi trường, nó có thể phá các thay đổi hợp lệ của controller khác. Nếu không sửa drift nào, trạng thái có thể ngày càng lệch khỏi chính sách.

### Field ownership và quyền quản lý

Trong Kubernetes Server-Side Apply, field manager theo dõi trường do từng actor quản lý. Một controller có thể sở hữu spec.replicas, trong khi autoscaler quản lý trường replica theo chính sách được cấu hình. Nếu hai actor cùng ghi một trường, conflict có thể chỉ ra vấn đề ownership cần giải quyết.

Trong Terraform, state và resource address giúp liên kết resource block với đối tượng thật. Nếu chỉnh sửa ngoài Terraform, lần plan tiếp theo có thể phát hiện drift và đề xuất cập nhật để đưa hạ tầng về cấu hình. Tuy nhiên, state có thể bị lệch hoặc mất; cần bảo vệ backend state, locking và quy trình import/move resource.

### Ignore có chủ đích

Không phải mọi khác biệt đều phải tự động sửa. Một số trường được hệ thống khác quản lý, được phép thay đổi động hoặc chứa giá trị do server sinh. Cấu hình ignore/ownership phải ghi rõ trường nào được bỏ qua và lý do. Bỏ qua quá rộng làm mất khả năng phát hiện drift; quản lý quá rộng làm các controller tranh quyền.

## 9. Thứ tự phụ thuộc và trạng thái sẵn sàng

### Tạo theo đồ thị phụ thuộc

Giả sử một ứng dụng cần:

1. Network và firewall rule.
2. Database và credential.
3. Deployment tham chiếu database.
4. Service và ingress trỏ đến Deployment.

Đây là đồ thị phụ thuộc. Tài nguyên có thể được tạo song song nếu độc lập; những bước cần tham chiếu phải chờ phụ thuộc tương ứng tồn tại hoặc đạt điều kiện sẵn sàng.

~~~mermaid
flowchart TD
    N[Network] --> D[Database]
    N --> W[Workload]
    D --> S[Secret / connection config]
    S --> W
    W --> V[Service]
    V --> I[Ingress]
~~~

Thứ tự tạo không nhất thiết là thứ tự readiness. API có thể trả thành công khi object đã lưu nhưng database chưa nhận kết nối hoặc Pod chưa Ready. Controller cần điều kiện quan sát được như readiness probe, endpoint health hoặc trạng thái provider.

### Xóa theo thứ tự ngược khi cần

Khi dọn ứng dụng, có thể cần ngừng traffic trước, dừng workload, xóa tài nguyên phụ trợ rồi mới xóa network hoặc database. Thứ tự cụ thể phụ thuộc chính sách lưu dữ liệu và quan hệ sở hữu.

Không nên giả định mọi đồ thị phụ thuộc đều có thể đảo ngược đơn giản. Một tài nguyên có thể được chia sẻ bởi nhiều ứng dụng; xóa một consumer không có nghĩa được xóa provider đang dùng chung.

### Tránh chu trình phụ thuộc

Nếu A chờ B sẵn sàng còn B lại chờ A, controller có thể không bao giờ hội tụ. Cần phát hiện chu trình trong đồ thị phụ thuộc hoặc thiết kế giao thức bootstrap để một bên có thể khởi tạo ở trạng thái chưa hoàn chỉnh.

## 10. Ví dụ Terraform: plan, apply và replacement

Terraform là một ví dụ về công cụ desired-state cho hạ tầng. Người dùng khai báo resource block; Terraform đọc state hiện tại, refresh thông tin từ provider và tạo execution plan trước khi áp dụng.

Ví dụ khái niệm:

~~~hcl
resource "example_service" "web" {
  name     = "web"
  replicas = 3
  image    = "example/web:v1"
}
~~~

Khi muốn đổi cấu hình:

~~~hcl
resource "example_service" "web" {
  name     = "web"
  replicas = 5
  image    = "example/web:v2"
}
~~~

Quy trình thường dùng:

~~~bash
terraform plan
terraform apply
~~~

Plan cho biết Terraform dự kiến create, update, replace hoặc destroy những resource nào. Người vận hành có thể review trước khi apply. Đây là điểm quan trọng với thay đổi hạ tầng có tác động lớn.

Nếu provider đánh dấu một thuộc tính cần recreate, plan sẽ thể hiện replacement. Có thể yêu cầu thay thế một resource cụ thể bằng tùy chọn replace khi cần, nhưng phải xem kế hoạch trước:

~~~bash
terraform plan -replace=example_service.web
~~~

Không dùng auto-approve hoặc chạy apply mù quáng trong môi trường quan trọng nếu quy trình yêu cầu review. Việc tạo mới/xóa cũ, giữ dữ liệu và thời gian downtime phụ thuộc provider và lifecycle rule.

### State không phải desired configuration

Terraform state ghi nhận liên kết giữa resource address trong cấu hình và đối tượng thực tế, cùng các thuộc tính cần cho lần chạy sau. Cấu hình mô tả điều mong muốn; state là dữ liệu vận hành để theo dõi resource. Nếu state mất hoặc bị sửa sai, Terraform có thể không nhận diện đúng tài nguyên và đề xuất create/destroy ngoài dự kiến.

Khi tiếp nhận một tài nguyên đã tồn tại, cần dùng quy trình import phù hợp để đưa nó vào quản lý. Không nên tạo một resource block mới rồi giả định tool tự hiểu đó là tài nguyên cũ.

## 11. An toàn khi thay đổi và xóa tài nguyên

### Phân loại mức độ tác động

Trước khi áp dụng thay đổi, hãy phân biệt:

- Thay đổi cấu hình có thể rollback nhanh.
- Thay đổi cần rollout hoặc restart.
- Thay đổi thay thế thực thể, có thể làm đổi endpoint hoặc định danh.
- Xóa tài nguyên có dữ liệu hoặc quan hệ phụ thuộc.

Một thay đổi replica từ 3 thành 5 thường có rủi ro khác với xóa database hoặc thay storage volume. Quy trình review nên dựa trên loại tác động, không chỉ số dòng diff.

### Kiểm tra trước và sau thay đổi

Trước khi áp dụng:

- Xem diff/plan và xác định resource nào create, update, replace hoặc delete.
- Kiểm tra quyền, quota, phụ thuộc và trường bất biến.
- Xác nhận backup/retention với tài nguyên chứa dữ liệu.
- Kiểm tra chiến lược rollout, readiness và rollback.
- Kiểm tra thay đổi có ảnh hưởng tài nguyên dùng chung không.

Sau khi áp dụng:

- Đọc lại trạng thái thực tế.
- Xác nhận điều kiện readiness hoặc health.
- Kiểm tra metric, log, event và lỗi controller.
- Xác nhận không có resource ngoài dự kiến được tạo hoặc xóa.
- Lưu kết quả và phiên bản cấu hình để có thể truy vết.

### Rollback không phải lúc nào cũng là apply cấu hình cũ

Đổi image về phiên bản cũ có thể là rollback đơn giản nếu schema và dữ liệu tương thích. Nhưng rollback database migration, thay volume hoặc xóa resource đã mất dữ liệu không đơn giản như khôi phục một file manifest.

Với thay đổi không thể đảo ngược, cần backup, snapshot, migration hai chiều hoặc quy trình phục hồi đã thử nghiệm. Không hứa rằng mọi thao tác desired-state đều có thể hoàn tác tự động.

### Quyền tối thiểu và phạm vi quản lý

Controller nên chỉ có quyền trên loại resource, namespace hoặc tài khoản cloud cần thiết. Một lỗi cấu hình xóa nhầm có thể lan rộng nếu controller có quyền quản trị toàn bộ tổ chức. Dùng scope, policy, admission control và phê duyệt cho các thao tác rủi ro cao.

## 12. Kiểm thử vòng đời tài nguyên

Một bài kiểm thử không nên chỉ xác nhận lệnh trả exit code 0. Cần kiểm tra trạng thái và hành vi sau mỗi loại thay đổi.

| Tình huống | Điều cần xác minh |
|---|---|
| Create lần đầu | Tài nguyên xuất hiện với định danh và cấu hình đúng |
| Create lặp | Không sinh bản sao; xung đột được xử lý theo hợp đồng |
| Apply cấu hình không đổi | Không có thay đổi không cần thiết; controller hội tụ |
| Update một trường | Chỉ trường được quản lý thay đổi; trường của actor khác được bảo toàn |
| Update đồng thời | Conflict được phát hiện; caller đọc lại và xử lý đúng |
| Replace | Thứ tự tạo/xóa đúng; dữ liệu và tham chiếu được bảo vệ |
| Delete lặp | Trạng thái vắng mặt được giữ; side effect không lặp ngoài ý muốn |
| Delete có finalizer | Công việc dọn dẹp hoàn tất hoặc lỗi được quan sát rõ |
| Drift | Reconciler sửa, cảnh báo hoặc bỏ qua theo ownership policy |
| Dependency chưa sẵn sàng | Controller chờ và retry có backoff |
| Timeout sau khi gửi lệnh | Đọc lại trạng thái trước khi gửi lại thao tác không idempotent |

### Kiểm thử hội tụ

Với một desired state cố định, chạy reconcile nhiều lần. Sau khi hội tụ, các lần chạy tiếp theo không nên tạo thay đổi mới nếu không có drift hoặc thay đổi đầu vào. Đây là một kiểm thử quan trọng cho tính idempotent.

### Kiểm thử failure injection

Mô phỏng API timeout, mất quyền, quota đầy, resource phụ thuộc bị xóa, controller restart hoặc finalizer không hoàn tất. Quan sát hệ thống có báo đúng trạng thái, retry an toàn và phục hồi khi điều kiện được sửa hay không.

### Kiểm thử thay đổi phá vỡ tương thích

Thử cập nhật một trường bất biến, thay schema hoặc xóa resource đang được tham chiếu. Hệ thống cần trả lỗi có thể hiểu, tạo plan replacement rõ ràng hoặc dừng trước khi thực hiện thay đổi nguy hiểm.

## 13. Những hiểu lầm thường gặp

**“Apply là create.”** Không đúng. Apply thường tạo nếu chưa tồn tại và cập nhật trường được quản lý nếu đã có. Create thường báo xung đột khi định danh đã tồn tại.

**“Apply luôn thay thế toàn bộ object.”** Không đúng. Apply có quy tắc merge và field ownership; hành vi khác với replace toàn bộ biểu diễn.

**“Bỏ tài nguyên khỏi manifest là nó tự bị xóa.”** Không đúng trong mọi công cụ. Kubernetes apply không tự động prune chỉ vì object bị bỏ khỏi file; Terraform có hành vi destroy resource được quản lý khi resource block bị loại khỏi cấu hình, theo state và lifecycle.

**“Update và replace là một.”** Không đúng. Update giữ cùng thực thể và sửa trường có thể thay đổi; replace có thể thay toàn bộ biểu diễn hoặc hủy/tạo một thực thể mới.

**“Delete thành công nghĩa là dữ liệu đã biến mất ngay.”** Không nhất thiết. Finalizer, cascade, provider và công việc dọn dẹp bất đồng bộ có thể làm quá trình kéo dài.

**“Chạy lại lệnh là luôn an toàn.”** Không đúng nếu thao tác tạo ID mới, gửi thông báo hoặc thực hiện side effect không idempotent. Cần định danh ổn định và cơ chế nhận diện yêu cầu lặp.

**“Reconciler có thể sửa mọi drift.”** Không nên. Trường có thể thuộc quyền quản lý của actor khác hoặc được phép thay đổi động. Ownership phải rõ ràng.

**“Rollback luôn là áp dụng lại manifest cũ.”** Không đúng với thay đổi phá hủy dữ liệu, schema migration hoặc replacement không thể đảo ngược.

## 14. Tự kiểm tra mức độ hiểu

1. Desired state khác observed state ở điểm nào? Vì sao controller phải lặp lại việc đối soát?
2. Khi nào dùng create, apply, update, patch và replace? Các thao tác này khác nhau ra sao?
3. Vì sao thay đổi một trường bất biến có thể yêu cầu replacement?
4. Create-before-destroy và destroy-before-create ảnh hưởng thế nào đến downtime và dữ liệu?
5. Vì sao bỏ một object khỏi manifest không nhất thiết làm Kubernetes xóa object đó?
6. Finalizer và owner reference giải quyết những vấn đề gì trong quá trình delete?
7. Field ownership giúp tránh xung đột giữa các controller như thế nào?
8. Một API timeout sau create. Làm thế nào để tránh tạo bản sao khi retry?
9. Những điều kiện nào cần kiểm tra trước khi xóa database hoặc volume?
10. Làm sao kiểm thử rằng reconciler idempotent và hội tụ?

Khi quản lý vòng đời tài nguyên theo desired state, hãy xác định rõ định danh, quyền sở hữu trường, ngữ nghĩa create/update/replace/delete và điều kiện hội tụ. Tách yêu cầu thay đổi khỏi kết quả quan sát được, kiểm tra diff trước khi áp dụng và thiết kế retry an toàn. Cách làm đó giúp hệ thống có thể chạy lặp, phục hồi sau lỗi và quản lý tài nguyên qua nhiều lần thay đổi mà vẫn giữ được tính nhất quán.
