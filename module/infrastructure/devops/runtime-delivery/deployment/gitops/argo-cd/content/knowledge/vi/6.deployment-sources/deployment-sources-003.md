# Quản lý repository Secret và mẫu thông tin xác thực

Argo CD cần đọc nguồn triển khai bằng danh tính của hệ thống, độc lập với tài khoản Git trên máy lập trình viên. Với repository riêng tư, thông tin kết nối được quản lý qua Kubernetes Secret và các cơ chế cấu hình tương ứng của Argo CD.

Hai loại Secret thường gặp là `repository` cho một nguồn cụ thể và `repo-creds` cho một mẫu credential áp dụng theo URL prefix. Hiểu đúng sự khác nhau giúp tránh lặp credential, dùng nhầm token hoặc xoay vòng mà không biết những ứng dụng nào bị ảnh hưởng.

Bài học thuộc chương **Nguồn triển khai**. Sau bài học, bạn có thể:

- Khai báo repository Secret và credential template.
- Giải thích cách chọn credential có hiệu lực.
- Phân biệt xác thực Git, tin cậy TLS/SSH và quyền AppProject.
- Lưu và cấp bí mật qua nguồn quản lý phù hợp.
- Kiểm tra kết nối mà không in nội dung credential.
- Xoay vòng, thu hồi và chẩn đoán lỗi theo đúng lớp.

## 1. Bốn thông tin cần được tách riêng

| Thành phần | Trả lời câu hỏi |
|---|---|
| Repository URL và loại nguồn | Argo CD cần kết nối tới đâu và bằng công cụ nào? |
| Credential | Argo CD xác thực với nguồn bằng danh tính nào? |
| Tin cậy máy chủ | Argo CD kiểm chứng đúng Git/registry server bằng cách nào? |
| Policy của project và RBAC | Nguồn có được sử dụng và ai được quản lý kết nối không? |

Một token đúng không sửa được CA không được tin cậy. Một repository kết nối thành công vẫn có thể không được AppProject cho phép. Một máy cá nhân clone được không chứng minh repository server có cùng credential hoặc đường mạng.

### Đường đi khái niệm

~~~mermaid
flowchart LR
    App["Application: repoURL"]
    Config["Cấu hình repository"]
    Own{"Có credential riêng?"}
    Template["Chọn repo-creds phù hợp"]
    Auth["Credential có hiệu lực"]
    Trust["TLS CA hoặc SSH known hosts"]
    Source["Git hoặc nguồn triển khai"]
    App --> Config
    Config --> Own
    Own -->|"có"| Auth
    Own -->|"không"| Template
    Template --> Auth
    Auth --> Source
    Trust --> Source
~~~

Sơ đồ giản lược cách xác định đầu vào kết nối. Các dependency, nguồn nhiều phần và cơ chế danh tính bên ngoài cần được đánh giá theo cấu hình thực tế.

## 2. Repository Secret và repo-creds khác nhau thế nào?

| Thuộc tính | Repository Secret | Credential template |
|---|---|---|
| Label loại Secret | `repository` | `repo-creds` |
| Mục đích | Khai báo một repository cụ thể | Tái sử dụng credential cho URL có prefix phù hợp |
| Trường URL | URL của repository | URL prefix |
| Credential riêng | Có thể chứa hoặc không | Chứa credential dùng chung theo phạm vi đã chọn |
| Ảnh hưởng khi đổi credential | Thường một cấu hình nguồn cụ thể | Có thể nhiều repository cùng kế thừa |
| Phạm vi project | Có cơ chế repository scoped theo project | Không nên suy ra scope chỉ từ tên Secret hoặc prefix |

Tên Kubernetes Secret có thể do nhóm đặt. Label và các trường dữ liệu cần đúng cơ chế Argo CD, không phải chỉ đặt tên có chữ “repo”.

Các Secret cấu hình repository được đặt ở namespace quản trị Argo CD mà instance sử dụng, thường là `argocd`. Không đặt chúng vào namespace workload rồi giả định instance tự tìm được.

## 3. Khai báo một repository có credential riêng

Ví dụ HTTPS:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-repository
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: https://git.example.com/teams/orders/runtime-config.git
  username: orders-reader
  password: REPLACE_WITH_READ_ONLY_TOKEN
~~~

Địa chỉ, username và token đều là minh họa. Placeholder không dùng được để kết nối; credential thật phải được cấp bằng cơ chế quản lý secret phù hợp, không commit bản rõ của ví dụ đã điền token.

### Ý nghĩa từng phần

- `metadata.namespace` là nơi Argo CD đọc cấu hình quản trị.
- Label `argocd.argoproj.io/secret-type: repository` xác định loại cấu hình.
- `type: Opaque` là loại Kubernetes Secret.
- `stringData.type: git` là loại repository mà Argo CD sử dụng.
- `url` là clone URL, không phải trang xem một file trên giao diện Git.
- `username/password` là các trường credential HTTPS theo cơ chế nguồn.

Hai trường có tên type nằm ở hai tầng khác nhau, không nên bỏ một trường chỉ vì nghĩ chúng trùng nghĩa.

Tài liệu declarative setup mô tả repository được biểu diễn bằng Secret, label nhận diện và các trường theo cơ chế xác thực. [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/)

### Token trong trường password

Với nhiều Git provider, HTTPS token được dùng trong trường password. Giá trị username và scope token cần theo hướng dẫn provider; không mặc định một chuỗi tùy ý luôn được mọi dịch vụ chấp nhận.

Quyền thường cần cho luồng đối soát là đọc nguồn. Bot tạo commit hoặc công cụ cập nhật image có nhu cầu ghi riêng và nên có phạm vi credential tương ứng.

## 4. Repository không chứa credential để kế thừa template

Một repository có thể chỉ khai báo:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-runtime-repository
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: https://git.example.com/teams/orders/runtime-config.git
~~~

Credential dùng chung nằm ở Secret khác:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-git-credentials
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repo-creds
type: Opaque
stringData:
  type: git
  url: https://git.example.com/teams/orders/
  username: orders-reader
  password: REPLACE_WITH_TEAM_READ_TOKEN
~~~

Prefix hẹp thể hiện ý định dùng credential cho một phạm vi nguồn cụ thể. Cần kiểm tra URL thật cùng quy tắc match của phiên bản đang dùng.

Template không phải một bản manifest được chép vào từng repository Secret. Khi xác định credential, Argo CD có thể dùng mẫu phù hợp theo điều kiện của cơ chế này.

### Không thêm username cho “đẹp”

Nếu một repository được định để kế thừa template, đừng để lại các trường credential riêng ngoài ý định. Ngay cả credential sai hoặc phần credential sót lại cũng có thể khiến hệ thống không dùng template như người quản trị mong đợi.

Đọc sự hiện diện của các trường bằng công cụ quản trị được phép, không cần in giá trị token để xác minh vấn đề.

## 5. Quy tắc chọn template

Theo tài liệu:

1. Repository không có credential riêng, hoặc chưa có cấu hình riêng tương ứng, mới đủ điều kiện dùng template.
2. URL template phải match như prefix của URL repository.
3. Khi nhiều prefix phù hợp, prefix dài nhất được ưu tiên.
4. Không dùng thứ tự khai báo để quyết định mẫu nào thắng. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/)

### Ví dụ phạm vi

Giả sử có các mẫu:

~~~text
A: https://git.example.com/
B: https://git.example.com/teams/orders/
C: https://git.example.com/teams/orders/runtime-config
~~~

Với repository:

~~~text
https://git.example.com/teams/orders/runtime-config.git
~~~

Nếu đủ điều kiện kế thừa và các prefix được hệ thống nhận diện tương ứng, mẫu C là mẫu cụ thể nhất. Nếu repository có credential riêng, không thể kết luận template C sẽ thay credential đó chỉ vì prefix khớp.

### Bảng tình huống

| Tình huống | Điều cần kỳ vọng |
|---|---|
| Không có credential riêng, một prefix phù hợp | Mẫu đó có thể được dùng |
| Không có credential riêng, nhiều prefix phù hợp | Mẫu phù hợp dài nhất thắng |
| Có credential riêng đúng | Sử dụng đường credential riêng |
| Có credential riêng sai, template đúng | Không nên kỳ vọng tự fallback sang template |
| URL không match prefix | Không kế thừa mẫu theo giả định đó |
| HTTPS repository nhưng chỉ có mẫu SSH không phù hợp | Cần cấu hình đúng cơ chế/URL |
| Nhiều template cùng ý định chồng lấn | Cần chuẩn hóa để tránh mơ hồ vận hành |

### Prefix không phải một policy Git hoàn chỉnh

Nó không thay quyền repository tại Git provider hoặc allowlist của AppProject. Chọn prefix cũng không cấp quyền mà token thực tế không có.

Cần xét URL gần giống, scheme, host, đường dẫn và cách chuẩn hóa của phiên bản thật. Đừng dùng việc “trông giống cùng tổ chức” làm bằng chứng rằng chỉ đúng tập repository dự kiến sẽ nhận credential.

## 6. Chọn cơ chế xác thực phù hợp

### HTTPS token hoặc tài khoản kỹ thuật

Phù hợp khi Git provider hỗ trợ token có scope đọc nguồn cần thiết. Ghi rõ chủ sở hữu, hạn dùng, tập repository được phép và quy trình thay thế.

Tránh dùng credential cá nhân dài hạn làm dependency không có người tiếp quản.

### SSH key

Ví dụ cấu trúc:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-ssh-repository
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: ssh://git@git.example.com/teams/orders/runtime-config.git
  sshPrivateKey: |
    REPLACE_WITH_VALID_SSH_PRIVATE_KEY
~~~

Đây chỉ là cấu trúc. Khóa thật phải đúng định dạng và được Git provider cấp quyền tương ứng.

SSH private key xác thực client. SSH host key xác thực server là phần riêng, cần được cấu hình tin cậy.

Với cổng SSH không mặc định, dùng URL thể hiện cổng theo cú pháp phù hợp thay vì nhầm số sau dấu hai chấm trong dạng SCP là cổng.

### TLS client certificate

Một số nguồn HTTPS yêu cầu mTLS. Khi đó credential có thể dùng certificate và private key của client ở các trường được hỗ trợ.

Không nhầm certificate client với CA dùng để kiểm tra certificate server. Hai nhiệm vụ khác nhau.

### GitHub App hoặc workload identity

Một số môi trường có thể dùng GitHub App, service principal hoặc workload identity theo provider và khả năng phiên bản. Đây là lựa chọn có vòng đời, scope và dependency runtime riêng.

Không chuyển một cấu hình token sang workload identity chỉ bằng đổi label Secret. Cần chuẩn bị trust, quyền provider và danh tính của thành phần Argo CD.

## 7. Tin cậy TLS/SSH tách khỏi credential

| Vấn đề | Thành phần cần xem |
|---|---|
| Git từ chối username/token | Credential và scope |
| Certificate server không được tin cậy | CA/trust store phù hợp |
| SSH host key chưa biết hoặc thay đổi | known_hosts và xác minh host |
| Endpoint không tới được | DNS, mạng, proxy, firewall |
| Certificate client sai | Cặp client cert/key và quyền phía server |

Argo CD có cấu hình như `argocd-tls-certs-cm` cho TLS trust repository và `argocd-ssh-known-hosts-cm` cho SSH host keys trong mô hình quản trị tương ứng.

Khi CA hoặc host key thay đổi, xác nhận dữ liệu mới qua nguồn có thẩm quyền rồi cập nhật. Không dùng token mới để chữa lỗi certificate, cũng không tắt kiểm tra server để che credential sai.

### Chuẩn hóa URL

Giữ một cách biểu diễn URL nhất quán giữa Application, cấu hình repository, template và AppProject.

Một số provider yêu cầu hậu tố `.git` và có thể trả redirect nếu thiếu. Argo CD có quy tắc xử lý URL cần được đối chiếu với provider, thay vì suy ra từ việc trình duyệt tự chuyển trang thành công.

## 8. Repository scoped theo project

Một repository Secret có thể dùng trường project để biểu đạt scope:

~~~yaml
stringData:
  type: git
  url: https://git.example.com/teams/orders/runtime-config.git
  project: orders
~~~

Đây là trích đoạn cho repository đã được quản lý, không phải Secret đầy đủ.

Cần phân biệt:

| Cấu hình | Vai trò |
|---|---|
| `repository Secret.project` | Phạm vi project của cấu hình kết nối theo cơ chế hỗ trợ |
| `AppProject.sourceRepos` | Policy về nguồn mà ứng dụng được dùng |
| Argo CD RBAC repositories | Ai được tạo/sửa/xóa cấu hình repository |
| Quyền Git provider | Credential thực sự đọc được repository nào |

Project-scoped repository phục vụ mô hình tự phục vụ có kiểm soát. Các trường hợp ApplicationSet với project được template hóa có điều kiện riêng; cần đọc tài liệu của tính năng trước khi áp dụng cơ chế scoped. [Project-scoped Repositories and Clusters](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters)

Không suy ra repo-creds có cùng scope chỉ vì tên Secret chứa tên project. Tên đối tượng không tự tạo giới hạn quyền.

## 9. Quản lý bí mật qua đúng nguồn có thẩm quyền

### stringData và data đều là dữ liệu nhạy cảm

`stringData` thuận tiện để biểu diễn giá trị chưa base64 trong manifest đầu vào. `data` biểu diễn giá trị base64. Base64 không phải mã hóa bảo mật.

Kubernetes Secret cần được bảo vệ bằng quyền truy cập và cấu hình lưu trữ phù hợp. Đưa token base64 vào Git không giải quyết việc lộ credential. [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)

### Các mô hình có thể dùng

- Hệ thống quản lý secret cấp giá trị vào Secret đích.
- Manifest được mã hóa bằng cơ chế tổ chức đã chọn, kèm quản lý khóa.
- Quy trình bootstrap quản trị cấp Secret rồi chuyển giao vòng đời rõ ràng.
- Danh tính workload hoặc provider phù hợp thay một số loại secret tĩnh.

Nếu dùng controller tạo Secret, phải bảo đảm đối tượng đầu ra có namespace, label và các key Argo CD yêu cầu.

### Không đặt secretKeyRef tùy ý vào stringData

Các key như password trong repository Secret cần có giá trị đúng định dạng mà Argo CD đọc. Không có nghĩa bạn có thể thay bằng một object `secretKeyRef` trong `stringData.password`.

Muốn tham chiếu kho bí mật, dùng controller/công cụ có nhiệm vụ lấy giá trị rồi tạo Secret đúng schema. Tương tự, chuỗi `${TOKEN}` trong YAML không tự được Argo CD thay bằng biến môi trường chỉ vì nó trông giống placeholder.

### Tránh hai công cụ cùng ghi

Nếu Secret được external secret controller, Helm hoặc GitOps quản lý, sửa trực tiếp giá trị live có thể bị trả lại nguồn cũ.

Trước khi xoay vòng, xác định:

1. Nơi lưu giá trị có thẩm quyền.
2. Cơ chế đồng bộ vào Kubernetes.
3. Thời gian cập nhật dự kiến.
4. Ai được sửa và ai được đọc.
5. Cách khôi phục khi cấp giá trị mới lỗi.

## 10. Bootstrap và vòng phụ thuộc

Một repository riêng tư không thể tự cung cấp credential đầu tiên cho Argo CD nếu chính việc đọc repository đã cần credential đó.

Cần một đường bootstrap được thiết kế, ví dụ:

~~~mermaid
flowchart TD
    Initial["Cài Argo CD và cơ chế secret"]
    Provider["Cấp danh tính đọc Git"]
    Secret["Tạo repository Secret hoặc repo-creds"]
    Read["Argo CD đọc repository quản trị"]
    Manage["Đối soát cấu hình lâu dài"]
    Initial --> Provider
    Provider --> Secret
    Secret --> Read
    Read --> Manage
~~~

Ghi lại phần nào ngoài vòng GitOps lúc đầu và phần nào sẽ được quản lý lâu dài sau đó.

Cũng cần giữ đường khôi phục nếu credential Git hết hạn: ai có quyền cập nhật nguồn bí mật khi Argo CD đang không đọc được repository.

Không cần đặt private key giải mã hoặc token vào cùng repository chỉ để phá vòng phụ thuộc. Hệ thống danh tính và secret phải có đường cấp phù hợp.

## 11. Kiểm tra mà không in credential

### Inventory qua CLI

~~~powershell
argocd repo list
argocd repocreds list
~~~

Các lệnh giúp xem cấu hình nguồn và các prefix đã khai báo theo quyền được cấp. Không dùng output làm bằng chứng đủ cho mọi path, revision hoặc dependency.

### Inventory Kubernetes chỉ đọc metadata

~~~powershell
kubectl --namespace argocd get secret -l argocd.argoproj.io/secret-type=repository

kubectl --namespace argocd get secret -l argocd.argoproj.io/secret-type=repo-creds
~~~

Không cần xuất `-o yaml` của mọi Secret vào terminal, ticket hoặc log để kiểm tra label và sự tồn tại.

### Làm mới kiểm tra kết nối có chủ đích

~~~powershell
argocd repo get https://git.example.com/teams/orders/runtime-config.git --refresh hard
~~~

Với repository scoped, thêm project tương ứng khi cần:

~~~powershell
argocd repo get https://git.example.com/teams/orders/runtime-config.git --project orders --refresh hard
~~~

Lệnh hỗ trợ refresh trạng thái kết nối để tránh chỉ nhìn kết quả cache cũ. [argocd repo get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_repo_get/)

### Kiểm tra ứng dụng liên quan

~~~powershell
argocd app get orders-dev --show-operation
~~~

Đọc source và conditions. Khi cần làm mới/render, thực hiện theo quy trình môi trường và nhớ auto-sync vẫn có thể hoạt động theo policy nếu đầu vào tạo ra diff.

Kết nối thành công chưa đủ để kết luận chart dependency, submodule hoặc revision cụ thể đều hợp lệ. Kiểm tra đúng đường mà Application sử dụng.

## 12. Xoay vòng credential có phạm vi kiểm soát

### Bước 1: Kiểm kê ảnh hưởng

Với repository Secret riêng, tìm Application dùng nguồn đó. Với template, xác định mọi repository có thể kế thừa và những mẫu cụ thể hơn đang chồng lấn.

Ghi cả người sở hữu và môi trường bị ảnh hưởng. Đừng chỉ tìm một Application đầu tiên rồi kết luận không có dependency khác.

### Bước 2: Cấp credential thay thế

Credential mới cần có scope phù hợp, ngày hết hạn và chủ sở hữu. Nếu provider cho phép giai đoạn chồng lấn, có thể giữ credential cũ đủ lâu để xác minh đường mới theo kế hoạch.

Nếu provider không hỗ trợ chồng lấn, chuẩn bị trình tự chuyển đổi và thời gian ảnh hưởng tương ứng.

### Bước 3: Cập nhật nguồn bí mật

Cập nhật secret manager, manifest mã hóa hoặc cơ chế có thẩm quyền. Chờ Secret đầu ra có phiên bản mới theo cơ chế đồng bộ.

Không tạo một repository Secret mới trùng URL hoặc một template cùng prefix chỉ để thử mà chưa biết quy tắc chọn trong hệ thống.

### Bước 4: Kiểm tra kết nối mới

Làm mới kiểm tra từ Argo CD, rồi xác minh các Application đại diện và nguồn phụ thuộc cần thiết.

Cache manifest cũ có thể khiến một ứng dụng vẫn hiển thị bình thường dù credential mới sai. Cần có bằng chứng đường truy cập mới thực sự hoạt động.

### Bước 5: Thu hồi credential cũ ở provider

Xóa Secret cũ khỏi Kubernetes không tự thu hồi token hoặc SSH key đã được cấp tại Git provider. Phải khép lại cả hiệu lực phía nguồn.

### Bước 6: Dọn và ghi nhận

Loại bỏ bản sao tạm không cần, cập nhật hạn dùng/người sở hữu và xác minh lần đọc tiếp theo vẫn thành công. Không lưu token mới vào biên bản xoay vòng.

## 13. Chẩn đoán theo triệu chứng

| Triệu chứng | Điều cần kiểm tra trước |
|---|---|
| Authentication required/401/403 | Credential có hiệu lực, scope, thời hạn và yêu cầu provider |
| Token đã cập nhật template nhưng vẫn lỗi | Repository có credential riêng đang chặn kế thừa không |
| Hai repository gần giống dùng credential khác nhau | Prefix cụ thể hơn hoặc dạng URL khác |
| Repository không xuất hiện | Namespace, label, nguồn quản lý hoặc quyền người xem |
| Certificate signed by unknown authority | Trust CA của repository |
| SSH host key verification failed | known_hosts và xác minh host |
| Permission denied publickey | URL SSH, key, quyền deploy key và định dạng |
| Timeout/DNS/proxy error | Đường mạng từ Argo CD, không chỉ laptop |
| Kết nối repo tốt nhưng Application render lỗi | Path, revision, chart/base/submodule hoặc tool |
| Secret live đổi rồi bị trả lại | Có controller/Helm/GitOps khác đang ghi |
| Project từ chối nguồn | AppProject/scoped repository/RBAC liên quan |
| Workload ImagePullBackOff | Credential kéo image của node, không mặc định là Git credential |

Thông báo provider có thể cố tình không phân biệt repository không tồn tại và repository không có quyền. Cần dùng quyền quản trị phù hợp để xác nhận, không thử credential hàng loạt.

### Trình tự điều tra ngắn

1. Ghi URL thật Application dùng.
2. Xác định repository có cấu hình credential riêng không.
3. Nếu không, liệt kê prefix phù hợp và mẫu cụ thể nhất.
4. Kiểm tra nguồn cấp giá trị và thời hạn ở provider.
5. Tách lỗi xác thực khỏi trust TLS/SSH.
6. Kiểm tra mạng từ thành phần Argo CD liên quan.
7. Làm mới kiểm tra kết nối.
8. Xác nhận revision/path/dependency mà Application dùng.

Không cần in token vào log để đi qua những bước này.

## 14. Ranh giới với Secret của workload

Repository Secret giúp Argo CD đọc nguồn triển khai. Nó khác:

- imagePullSecret để Kubernetes kéo image.
- Secret database mà ứng dụng sử dụng.
- Credential Argo CD API cho người dùng hoặc automation.
- Credential quản lý cluster đích.

Một số môi trường cung cấp secret tại cluster đích để workload hoặc controller chuyên trách tiêu thụ. Tài liệu Argo CD phân biệt cách đó với chèn secret trong bước sinh manifest, vì chúng có phạm vi dữ liệu và rủi ro cache khác nhau. [Secret Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/)

Đừng chép Git token vào Pod ứng dụng chỉ vì cả hai đều dùng đối tượng Secret. Chỉ cấp credential cho thành phần cần đúng quyền đó.

## 15. Thực hành quản lý một nguồn riêng tư

Dùng repository dev và credential đọc có thể thu hồi, theo quyền được giao.

1. Ghi URL, loại nguồn, project và Application liên quan.
2. Chọn credential riêng hoặc template và giải thích lý do.
3. Chọn prefix đủ hẹp nếu dùng template.
4. Chuẩn bị trust TLS/SSH.
5. Cấp Secret qua cơ chế được quản lý.
6. Kiểm tra label, namespace và việc cấu hình được nhận diện.
7. Làm mới kết nối từ Argo CD.
8. Xác minh đọc được revision/path cần thiết.
9. Diễn tập xoay vòng bằng credential thử nghiệm.
10. Thu hồi credential cũ và ghi bằng chứng không chứa bí mật.

Mẫu bàn giao:

~~~text
Repository URL:
Loại nguồn:
Project nếu scoped:
Application/môi trường liên quan:

Credential riêng hay template:
Tên Secret đầu ra:
URL prefix nếu có:
Nguồn cấp bí mật:
Chủ sở hữu:
Scope tại provider:
Hạn dùng và lịch xoay vòng:

Trust TLS/SSH:
Kết quả kiểm tra kết nối:
Revision/path đã kiểm tra:
Định danh credential đã thu hồi:
Đường khôi phục:
~~~

Bài thực hành hoàn tất khi nhóm giải thích được credential nào được chọn cho mỗi URL, ai quản lý giá trị và cách thay thế/thu hồi mà không để nguồn phân phối phụ thuộc vào một bí mật không rõ chủ sở hữu.
