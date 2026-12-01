# Kết nối Git repository công khai hoặc riêng tư

Argo CD cần đọc Git repository để lấy cấu hình mong muốn của ứng dụng. Repository công khai thường không yêu cầu credentials; repository riêng tư cần một danh tính được cấp quyền đọc. Trong cả hai trường hợp, Argo CD vẫn phải kết nối được tới Git server và xác minh đúng server trước khi lấy nội dung.

Bài này hướng dẫn kết nối Git qua HTTPS hoặc SSH, kiểm tra truy cập từ phía Argo CD, rồi gắn nguồn đó vào Application. Mục tiêu kiểm chứng là Argo CD đọc và tạo được manifest từ nguồn đã chọn; việc sync workload lên Kubernetes là bước tiếp theo.

## 1. Kết nối thành công gồm nhiều lớp độc lập

Luồng cơ bản:

```text
Bạn dùng CLI/UI -> Argo CD API
Argo CD repo-server -> Git server -> nội dung ở revision/path
Application controller -> đối chiếu với cluster đích
```

Repo-server giữ bản làm việc/cache của nguồn và tạo manifest theo cấu hình Application. Việc bạn clone được repository trên laptop chưa chứng minh repo-server truy cập được: laptop có thể dùng VPN, SSH agent, Git credential helper hoặc trust store khác. [Architectural Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/)

Khi chuẩn bị nguồn, cần phân biệt:

| Lớp kiểm tra | Câu hỏi |
| --- | --- |
| Địa chỉ và mạng | URL clone có đúng, DNS/route/proxy cho phép Argo CD đến Git server không? |
| Tin cậy server | Chứng chỉ HTTPS hoặc SSH host key có đúng và được tin cậy không? |
| Xác thực | Token, SSH private key hoặc cơ chế khác có hợp lệ không? |
| Quyền đọc repository | Danh tính đó có quyền đọc đúng repository và nội dung phụ thuộc không? |
| Chính sách Argo CD | AppProject có cho Application dùng nguồn này không? |
| Revision/path/render | Ref tồn tại, thư mục đúng và tạo được manifest không? |

Đừng sửa credentials để xử lý mọi lỗi. Ví dụ timeout có thể xuất hiện trước cả bước xác thực; lỗi render có thể xảy ra sau khi Git đã đọc thành công.

## 2. Chuẩn bị URL và phạm vi truy cập

### 2.1. Dùng URL clone, không dùng URL trang web

Các dạng thường gặp:

```text
https://git.example.com/platform/gitops-demo.git
git@git.example.com:platform/gitops-demo.git
ssh://git@git.example.com:2222/platform/gitops-demo.git
```

Các URL `git.example.com` là ví dụ phải thay. Không dùng URL trang xem file như `/blob/main/...` hoặc URL so sánh commit làm `repoURL`. Thư mục và revision sẽ được khai báo riêng trong Application.

Với Git server yêu cầu hậu tố `.git`, dùng URL clone đầy đủ để tránh redirect. Một số hệ thống, điển hình GitLab, trả redirect khi thiếu hậu tố này và Argo CD không theo redirect đó. SSH dùng cổng khác mặc định cần dạng `ssh://...:port/...`; dạng giống scp `git@host:path` không biểu diễn cổng theo cách đó. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/)

### 2.2. Chuẩn bị danh tính dành cho việc đọc

Với repository riêng tư, dùng token hoặc deploy key được cấp quyền đọc phù hợp, có người sở hữu và quy trình thu hồi/thay thế. Không dùng quyền ghi Git chỉ để Argo CD đọc manifest. Nhu cầu cập nhật Git của công cụ khác là một luồng riêng cần quyền riêng.

Bạn còn cần tài khoản Argo CD có quyền quản lý repository theo phạm vi được giao. Quyền quản trị repository trong Argo CD khác quyền đọc Git do Git provider cấp. Khi làm trong hệ thống nhóm, dùng repository và project lab đã được cấp thay vì tự mở rộng quyền toàn instance.

Không đặt token vào URL kiểu `https://user:token@host/...`, trong Application YAML hoặc nội dung Git. Người có quyền đọc cấu hình Application không nên vì vậy được thấy credentials nguồn.

## 3. Kết nối repository công khai qua HTTPS

Giả sử CLI đã đăng nhập đúng Argo CD server. Bạn có thể đăng ký repository ví dụ chính thức:

```bash
argocd repo add https://github.com/argoproj/argocd-example-apps.git --type git
argocd repo list
```

Không truyền username/password cho nguồn công khai nếu không có yêu cầu xác thực khác. `--type git` làm rõ loại nguồn; đây không phải Helm repository dù Git repository có thể chứa Helm chart. Cú pháp và các tùy chọn thêm nguồn nằm trong [argocd repo add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_repo_add/).

Một Application có thể tham chiếu Git công khai mà không cần cấu hình credentials riêng. Đăng ký tường minh trong lab giúp bạn xem và kiểm tra thông tin nguồn. Nếu repository đã có trong instance, xem cấu hình hiện có thay vì thêm lại với tùy chọn ghi đè.

Làm mới phép kiểm tra kết nối:

```bash
argocd repo get https://github.com/argoproj/argocd-example-apps.git --refresh hard
```

Đọc trạng thái cùng message. Kết nối đạt chỉ nói Argo CD truy cập được nguồn tại thời điểm kiểm tra; nó chưa xác nhận thư mục ứng dụng cụ thể hay manifest đã hợp lệ. [argocd repo get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_repo_get/)

Repository công khai vẫn có thể lỗi DNS, proxy, chứng chỉ, giới hạn dịch vụ hoặc không có đường ra Internet. Không thêm token ngay khi thấy lỗi kết nối; đọc thông báo để xác định lớp đang hỏng.

## 4. Kết nối repository riêng tư qua HTTPS

### 4.1. Chọn username/token theo Git provider

Với nhiều dịch vụ Git, access token được dùng ở trường password của kết nối HTTPS; username và quyền token phải theo quy định của provider. Không mặc định một token dùng được cho mọi tổ chức hoặc mọi repository. Kiểm tra phạm vi repository, quyền đọc, thời hạn và yêu cầu của tổ chức như cấp quyền cho SSO nếu có.

CLI có thể yêu cầu nhập password khi bạn cung cấp username nhưng không truyền `--password`. Ví dụ với username lab `git-reader` đã được provider chấp nhận:

```bash
argocd repo add https://git.example.com/platform/gitops-demo.git --type git --username git-reader
```

Nhập token vào prompt password trong phiên terminal tương tác. Không gõ token vào phần URL hoặc chép token thật vào ví dụ lệnh. Hành vi prompt được thể hiện trong mã nguồn CLI. Với phiên bản khác, hãy kiểm tra trợ giúp/cách chạy tương ứng; UI cũng cung cấp trường nhập credentials. [Repository CLI password prompt](https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.3/cmd/argocd/commands/repo.go)

Sau khi thêm, kiểm tra đúng URL:

```bash
argocd repo get https://git.example.com/platform/gitops-demo.git --refresh hard
```

Nếu provider trả “repository not found”, có thể repository sai hoặc danh tính không được phép biết repository tồn tại. Kiểm tra URL và quyền của chính danh tính Argo CD đang dùng, không chỉ tài khoản đang đăng nhập trình duyệt của bạn.

### 4.2. CA nội bộ khác token truy cập

Với Git HTTPS dùng CA nội bộ, lấy CA/chứng chỉ tin cậy theo kênh của đội quản trị và thêm cho hostname Git server:

```bash
argocd cert add-tls git.example.com --from ./git-ca.pem
```

File PEM ở đây là dữ liệu tin cậy của server/CA, không phải private key và không phải token. Tham số servername là hostname, không phải URL đầy đủ có đường dẫn repository. Lệnh có các lựa chọn cập nhật chứng chỉ đã tồn tại; cần xem cấu hình hiện có trước khi thay. [argocd cert add-tls](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cert_add-tls/)

Đừng dùng bỏ kiểm tra chứng chỉ làm cấu hình mặc định để vượt qua lỗi trust. Nếu hostname không khớp chứng chỉ hoặc chứng chỉ hết hạn, cần sửa đúng nguyên nhân; thêm CA không tự sửa mọi lỗi TLS.

Cũng cần phân biệt cờ `--insecure` của CLI khi gọi Argo CD API với cấu hình kiểm tra Git HTTPS phía server. Chúng thuộc hai chặng khác nhau. HTTPS dùng client certificate để xác thực là một phương án khác nữa, không đồng nghĩa với việc thêm CA tin cậy.

## 5. Kết nối repository riêng tư qua SSH

### 5.1. Phân biệt ba loại key

| Thành phần | Nơi dùng | Mục đích |
| --- | --- | --- |
| Public key của danh tính đọc | Cấp cho deploy key/tài khoản tại Git provider | Cho Git server nhận diện danh tính được cấp quyền |
| Private key tương ứng | Cấu hình credentials của Argo CD | Chứng minh danh tính khi kết nối SSH |
| Public host key của Git server | Danh sách known hosts của Argo CD | Giúp Argo CD xác minh đúng Git server |

Thêm deploy key ở Git provider chưa khiến Argo CD tin cậy host. Ngược lại, thêm host key chưa cấp quyền đọc repository. Hai phần cần được chuẩn bị độc lập.

Dùng một key dành cho luồng này, cấp quyền đọc repository tại Git provider và giữ private key trong cơ chế quản lý credentials phù hợp. Không dán public key vào trường private key; cũng không lấy SSH agent trên laptop làm bằng chứng rằng repo-server đã có key.

### 5.2. Chuẩn bị known hosts đã được xác minh

Nhận host key hoặc fingerprint từ tài liệu/kênh tin cậy của Git provider hay đội quản trị. Nếu thu thập key qua mạng bằng `ssh-keyscan`, kết quả thu thập cần được đối chiếu trước khi tin cậy; bản thân việc quét không xác minh danh tính host.

Sau khi có file `git-known-hosts` đúng định dạng OpenSSH và đúng host/cổng:

```bash
argocd cert add-ssh --batch --from ./git-known-hosts
argocd cert list --cert-type ssh
```

Lệnh import dùng dữ liệu known_hosts; với CLI/UI, đầu vào hostname không băm là cách được tài liệu hướng dẫn. Nếu dùng cổng SSH tùy chỉnh, entry cần khớp cách nhận diện host/cổng thực tế. [argocd cert add-ssh](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cert_add-ssh/)

Khi host key đổi, cần xác minh đó là thay đổi hợp lệ trước khi cập nhật trust. Không xóa kiểm tra host key chỉ vì gặp lỗi “known hosts”.

### 5.3. Cung cấp private key cho kết nối

Giả sử `./keys/argocd-repo-key` là file private key lab được phép dùng, đọc được trên máy chạy CLI và có định dạng/cơ chế hỗ trợ bởi phiên bản đang cài:

```bash
argocd repo add git@git.example.com:platform/gitops-demo.git --type git --ssh-private-key-path ./keys/argocd-repo-key
```

Với cổng `2222`, thay URL bằng dạng SSH đầy đủ:

```bash
argocd repo add ssh://git@git.example.com:2222/platform/gitops-demo.git --type git --ssh-private-key-path ./keys/argocd-repo-key
```

Chọn URL đúng môi trường rồi chạy một cách, không thêm cả hai như hai bản dự phòng của cùng nguồn. File key được CLI dùng để cấu hình credentials cho Argo CD; không phải yêu cầu repo-server tự tìm file có cùng đường dẫn trong container. Không commit file này vào repository manifest.

Nếu key được bảo vệ bằng passphrase hoặc phụ thuộc agent/phần mềm trên máy, cần kiểm tra cơ chế đó có được Argo CD hỗ trợ trong mô hình credentials đang dùng. Đừng mặc định một lệnh `ssh` thành công trên máy sẽ tái tạo được trong dịch vụ chạy không tương tác.

## 6. Thực hiện cùng công việc qua UI

Nếu dùng UI thay cho CLI:

1. Mở Settings, phần Repositories của đúng instance Argo CD.
2. Chọn kết nối Git với phương thức HTTPS hoặc SSH phù hợp.
3. Nhập URL clone và phạm vi project nếu tổ chức yêu cầu repository có scope.
4. Với HTTPS, nhập username và token/credentials theo provider. Với SSH, cung cấp private key tương ứng với quyền đã cấp.
5. Cấu hình trust HTTPS/SSH ở phần Certificates nếu môi trường cần, rồi kiểm tra kết nối và lưu.
6. Xem lại trạng thái repository cùng thông báo cụ thể.

Tên nút và bố cục có thể khác theo phiên bản. Khi đã cấu hình qua một cách, dùng cách còn lại để xem lại nếu cần; không tạo thêm các bản credentials cạnh tranh mà không biết bản nào được dùng.

Với GitHub App hoặc cơ chế danh tính của cloud, dùng loại credentials mà phiên bản Argo CD hỗ trợ và quy trình của Git provider. Ví dụ một GitHub App cần được cài vào repository được phép truy cập; App ID và key đúng chưa chứng minh installation đã được cấp nguồn cần đọc. Tổ chức có thể chọn cơ chế này thay token cá nhân, nhưng bài lab cơ bản chỉ cần một phương án xác thực đã được cấp.

## 7. Quản lý repository và credentials dưới dạng khai báo

### 7.1. Repository được biểu diễn bằng Secret có nhãn riêng

Ví dụ khai báo một repository công khai, không có credentials:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: repo-example-apps
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: https://github.com/argoproj/argocd-example-apps.git
```

Với repository riêng tư, dữ liệu credentials tương ứng có thể là `username`/`password`, `sshPrivateKey` hoặc các trường của cơ chế khác. Không có trường credentials nào cần đặt vào `spec.source` của Application. Các Secret repository và credential template được mô tả trong [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#repositories).

Đây là cách thay thế việc đăng ký qua CLI/UI, không phải yêu cầu tạo thêm một Secret có cùng URL sau khi đã cấu hình nguồn. Chọn một nguồn quản lý rõ ràng để tránh cấu hình trùng hoặc cập nhật bị ghi đè.

### 7.2. Secret không biến dữ liệu rõ thành dữ liệu được mã hóa an toàn

`stringData` nhận dữ liệu chuỗi và Kubernetes chuyển sang biểu diễn Secret; dữ liệu base64 trong `data` không phải mã hóa bảo mật. Không commit token/private key thật trong Secret YAML chỉ vì kind là Secret. Cần dùng cơ chế quản lý bí mật của nền tảng, quyền đọc hạn chế và cấu hình bảo vệ phù hợp. [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)

Khi bootstrap Argo CD, bảo đảm credentials đọc được cấp từ một nguồn có sẵn. Nếu Secret cần thiết chỉ nằm trong chính repository riêng tư chưa truy cập được, bạn tạo một vòng phụ thuộc không thể tự khởi đầu.

## 8. Credential templates dùng chung theo URL prefix

Nếu nhiều repository dùng cùng danh tính, Argo CD hỗ trợ credential template với nhãn Secret `argocd.argoproj.io/secret-type: repo-creds`. Template chứa URL prefix và credentials, còn các repository phù hợp có thể không cần lặp lại credentials riêng.

Ví dụ ý tưởng: template cho `https://git.example.com/platform/` được dành cho các repository dưới prefix đó. Chọn prefix đủ hẹp, review URL thật và phạm vi quyền của danh tính; một prefix quá rộng có thể áp dụng credentials ngoài tập repository dự định.

Template được chọn theo prefix phù hợp dài nhất. Repository có credentials riêng sẽ không tự bỏ credentials đó để dùng template. Vì thế khi template đã sửa mà một repository vẫn lỗi, cần kiểm tra nguồn credentials thực sự đang được áp dụng. [Credential templates](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/#credential-templates)

Template chỉ giúp cung cấp credentials, không tạo quyền Git ở provider và không thay quy tắc nguồn của AppProject. Việc template tồn tại cũng chưa chứng minh một repository cụ thể kết nối được; phải kiểm tra bằng URL repository cần dùng.

## 9. Gắn nguồn Git vào Application và kiểm tra render

### 9.1. Đúng quyền nguồn của project

AppProject có `sourceRepos` để giới hạn nguồn được dùng. Một repository truy cập thành công trong Settings vẫn có thể không được project của Application cho phép. Repository có scope theo project còn cần Application dùng project tương ứng. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)

Review cả URL và project: URL HTTPS và URL SSH là hai dạng tham chiếu khác nhau, có cách chọn credentials/trust khác nhau. Đổi giao thức trong `repoURL` cần xem lại cấu hình kết nối và rule cho phép, không chỉ sửa một chuỗi.

### 9.2. Lab Application chỉ để kiểm chứng nguồn

Giả sử Argo CD cài tại `argocd`, project `default` cho phép nguồn/đích, namespace `gitops-demo` đã được cấp và cluster tại chỗ được quản lý. Tạo file `source-check-application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: source-check
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/argoproj/argocd-example-apps.git
    targetRevision: HEAD
    path: guestbook
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-demo
```

`repoURL` chọn repository; `targetRevision` chọn ref/commit; `path` chọn thư mục tính từ gốc repository ở revision đó. Đây là ba phần riêng. Lab dùng `HEAD` để đọc nguồn ví dụ; khi cần kiểm soát phiên bản, chọn ref/SHA theo quy trình phát hành. Cấu trúc source được mô tả trong [Application Specification Reference](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Application không bật automated sync. Trên context cluster cài Argo CD, kiểm tra rồi lưu:

```bash
kubectl apply --dry-run=server -f source-check-application.yaml
kubectl apply -f source-check-application.yaml
argocd app get source-check --app-namespace argocd --refresh
argocd app manifests source-check --app-namespace argocd
```

`app manifests` cho bạn xem manifest ứng dụng được tạo từ nguồn, giúp phát hiện vấn đề path/công cụ render sau lớp kết nối. Đầu ra của một ứng dụng thực tế có thể chứa dữ liệu nhạy cảm; chỉ xem trong môi trường được phép và không đưa nguyên nội dung vào báo cáo công khai. [argocd app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/)

Với repository riêng tư của bạn, thay `repoURL`, revision và path bằng nguồn đã kết nối, kiểm tra project rồi lặp lại bằng Application lab phù hợp. Đừng đổi URL của một Application production chỉ để thử credentials mới.

### 9.3. Hiểu giới hạn của kết quả

Nếu repo kết nối đạt, Application lấy đúng revision và render được manifest, bạn đã kiểm chứng đường đọc nguồn cần thiết cho lab. Điều đó chưa chứng minh sync được lên cluster, Pod chạy hay image pull thành công.

Credentials Git dùng bởi Argo CD cũng khác `imagePullSecrets` mà kubelet dùng để tải container image. Repository private đọc được không tự cấp quyền cho cluster kéo image từ registry private.

Nếu nguồn dùng submodule, chart dependency hoặc đầu vào từ repository khác, kiểm tra các phụ thuộc đó trong lần render thực tế. Quyền vào repository chính không bảo đảm mọi nguồn phụ đều truy cập được.

## 10. Khoanh vùng lỗi kết nối và nguồn

| Dấu hiệu | Điều nên kiểm tra |
| --- | --- |
| DNS error, timeout, connection refused | Host/cổng, DNS, egress, proxy và route từ Argo CD tới Git |
| Redirect hoặc URL trả trang HTML | URL clone, hậu tố `.git`, URL web bị dùng nhầm |
| HTTPS x509 unknown authority | CA tin cậy ở phía Argo CD cho đúng Git hostname |
| Chứng chỉ hết hạn hoặc hostname mismatch | Chứng chỉ/hostname thật; không chỉ thêm token |
| Authentication required, 401/403 | Phương thức, username, token, thời hạn và quyền tổ chức/repository |
| Repository not found | Đường dẫn đúng và quyền thấy repository của danh tính được cấu hình |
| SSH host key verification failed | Host/cổng và known_hosts đã xác minh |
| Permission denied publickey | Private key, public key được cấp ở provider, username SSH và quyền đọc |
| Template mới không được dùng | Prefix URL và credentials riêng trên repository |
| Repo đạt nhưng Application bị từ chối | `sourceRepos`, project scope và project của Application |
| Không tìm được revision/path | Ref tồn tại trên remote, nội dung đã push, path đúng tại revision đó |
| Manifest generation error | File nguồn, công cụ render và phụ thuộc; không đồng nhất với lỗi credentials |

Để kiểm tra lại danh sách nguồn mà không dựa mãi vào trạng thái cache:

```bash
argocd repo list --refresh hard
```

Lệnh hỗ trợ làm mới trạng thái kết nối. Với nhiều nguồn, ưu tiên truy vấn đúng URL đang điều tra để giữ kết quả dễ đọc. Không chép token, private key hoặc bản xuất Secret vào ticket; ghi URL không có credentials, thời điểm kiểm tra, loại lỗi và message đã loại bỏ thông tin bí mật. [argocd repo list](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_repo_list/)

## 11. Giữ kết nối hoạt động sau lần cấu hình đầu

Ghi lại phương thức truy cập, phạm vi repository/project, người sở hữu credentials, thời hạn và cách xoay vòng. Khi thay token/key, cập nhật tại nguồn đang quản lý credentials, kiểm tra kết nối mới và render ứng dụng đại diện trước khi thu hồi phần cũ theo quy trình của đội.

Nếu một credential template dùng chung cho nhiều repository, kiểm tra các nguồn bị ảnh hưởng bởi thay đổi đó. Nếu Git host thay CA/host key, xử lý trust theo thông tin đã xác minh; không trộn việc đổi host trust với thay quyền người dùng khi không có liên hệ.

Khi kết thúc lab, chỉ gỡ đăng ký hoặc credentials riêng của lab sau khi xác nhận không có Application nào khác phụ thuộc. Việc gỡ cấu hình nguồn không tự xóa workload đang chạy và không phải thao tác rollback ứng dụng.

Bạn nên chứng minh được bốn điều sau bài học: Argo CD đang dùng URL clone nào; danh tính nào được cấp quyền đọc; server được tin cậy bằng cơ chế nào; Application đã lấy đúng revision/path và render được gì. Đây là nền tảng để tiếp tục triển khai ứng dụng bằng GitOps với nguồn công khai hoặc riêng tư.
