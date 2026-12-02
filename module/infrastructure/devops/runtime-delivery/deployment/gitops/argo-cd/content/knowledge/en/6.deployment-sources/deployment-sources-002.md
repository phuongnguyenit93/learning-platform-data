# Xác thực Git bằng HTTPS token, SSH key hoặc GitHub App khi hỗ trợ

## Mục tiêu bài học

Sau bài này, bạn có thể chọn phương thức xác thực Git phù hợp cho Argo CD, hiểu các field credential trong repository Secret, tách xác thực khỏi kiểm tra danh tính máy chủ và chẩn đoán lỗi truy cập nguồn mà không nhầm với quyền triển khai Kubernetes.

Bài thuộc chương **Nguồn triển khai** của module `DEVOPS_ARGO_CD`. GitOps cần Argo CD đọc được nguồn cấu hình một cách có kiểm soát; credential của người dùng trên laptop không tự trở thành credential của repo-server.

## 1. Xác thực Git nằm ở đâu trong luồng triển khai?

```mermaid
flowchart LR
    APP[Application: repoURL, revision, path] --> ARGO[Argo CD lấy và render source]
    CREDS[Credential được quản lý cho repository] --> ARGO
    TRUST[Trust TLS hoặc SSH host key] --> ARGO
    ARGO --> GIT[Git server]
    GIT --> MAN[Manifest mong muốn]
    MAN --> SYNC[Luồng đối soát và sync Kubernetes]
```

Có ít nhất ba câu hỏi riêng:

| Câu hỏi | Lớp xử lý |
| --- | --- |
| Có kết nối tới Git server không? | DNS, mạng, proxy và endpoint |
| Máy chủ có đúng danh tính được tin cậy không? | TLS certificate hoặc SSH host key |
| Argo CD được đọc repository không? | Credential, quyền và chính sách của Git provider |

Sau khi lấy source thành công, AppProject và quyền Kubernetes vẫn phải cho phép triển khai. Token đọc Git không tự cấp quyền tạo Deployment; quyền Kubernetes rộng cũng không sửa được token Git hết hạn.

Argo CD hỗ trợ HTTPS và SSH Git credentials, cùng GitHub App cho những nguồn GitHub phù hợp. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

## 2. Chọn phương thức theo loại nguồn và trách nhiệm quản lý

| Phương thức | Credential chính | Phù hợp khi | Điểm cần vận hành |
| --- | --- | --- | --- |
| HTTPS token | Username theo provider và access token | Hạ tầng cho phép HTTPS, có cơ chế cấp token phù hợp | Phạm vi repository/quyền, hạn dùng và chủ sở hữu token |
| SSH key | Private key của danh tính/deploy key | Git provider hỗ trợ SSH và mô hình key phù hợp | Public key ở provider, private key và known hosts |
| GitHub App | App ID, installation và private key của App | GitHub.com hoặc GitHub Enterprise có hỗ trợ và đã cài App | Quyền App, tập repo được cài và vòng đời khóa/token |

Với Argo CD chỉ đọc cấu hình, bắt đầu từ quyền đọc những repository cần thiết. Công cụ khác ghi ngược vào Git, chẳng hạn một luồng cập nhật image, có nhu cầu quyền khác; không cấp quyền ghi cho mọi kết nối chỉ vì cùng tham gia GitOps.

GitHub phân biệt PAT gắn với người tạo và GitHub App cho tích hợp tổ chức/lâu dài. Fine-grained PAT có thể giới hạn repository và quyền, nhưng còn phụ thuộc khả năng hỗ trợ và chính sách tổ chức. [Quản lý PAT trên GitHub](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens).

Không có phương thức tự phù hợp mọi provider. GitHub App không phải credential chung cho mọi máy chủ Git chỉ vì repository dùng HTTPS.

## 3. Argo CD lưu repository credential theo khai báo thế nào?

Repository có thể được cấu hình bằng Secret trong namespace quản lý Argo CD. Label sau cho Argo CD biết loại cấu hình:

```yaml
metadata:
  labels:
    argocd.argoproj.io/secret-type: repository
```

Các field như URL, loại repository và credential nằm trong dữ liệu Secret theo schema được hỗ trợ. [Declarative Setup cho repository](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/).

Trong các mẫu bên dưới:

- Namespace minh họa là `argocd`.
- Domain/repository và ID là giá trị ví dụ.
- Những giá trị `REPLACE_WITH_...` phải được cấp từ cơ chế quản lý bí mật của bạn; mẫu chưa phải credential hoạt động.
- Không commit file chứa token hoặc private key thật dạng rõ vào repository cấu hình.

`stringData` giúp nhập chuỗi khi tạo Secret, nhưng không mã hóa bảo mật dữ liệu. Base64 trong field `data` cũng không biến token thành dữ liệu có thể công khai. Cần dùng cơ chế quản lý Secret phù hợp với môi trường và quyền truy cập Kubernetes.

## 4. HTTPS token: tách URL và thông tin xác thực

Source của Application chỉ cần URL repository:

```yaml
source:
  repoURL: https://github.com/example-org/catalog-deploy.git
  targetRevision: main
  path: environments/dev
```

Credential có thể được quản lý riêng:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-git-https
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: https://github.com/example-org/catalog-deploy.git
  username: REPLACE_WITH_PROVIDER_USERNAME
  password: REPLACE_WITH_READ_ONLY_TOKEN
```

Tên `password` là field credential của Argo CD; giá trị có thể là token theo cách Git provider yêu cầu, không mặc định là mật khẩu đăng nhập tài khoản trên web.

Các bước chuẩn bị:

1. Xác định tài khoản/danh tính hoặc loại token được tổ chức cho phép.
2. Chọn repository và quyền cần thiết để đọc nội dung Git.
3. Thiết lập hạn dùng, phê duyệt hoặc điều kiện tổ chức nếu có.
4. Cấp credential vào Argo CD bằng cơ chế được quản lý.
5. Kiểm tra kết nối và khả năng tạo manifest của Application.

Không đặt token trong URL kiểu `https://token@...` rồi lưu vào Application. URL nên mô tả nguồn; bí mật nên đi qua kênh credential.

Một token còn hiệu lực vẫn có thể không đọc được repository nếu người sở hữu mất quyền, token không được duyệt hoặc phạm vi repo chưa đúng. Trên GitHub, token không tạo thêm quyền vượt quá quyền của người sở hữu. [Hành vi và quyền PAT](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens).

Với GitLab hoặc provider khác, username đặc biệt và phạm vi token có thể khác. Dùng tài liệu provider tương ứng thay vì sao chép máy móc username của GitHub.

## 5. SSH key: public key ở provider, private key ở Argo CD

Với SSH, Git server xác thực dựa vào khóa. Argo CD cần private key tương ứng với public key đã được cấp quyền.

```text
Public key  → đăng ký ở Git provider theo mô hình danh tính/deploy key
Private key → cấp riêng cho Argo CD qua cơ chế Secret
Host key    → danh tính Git server được Argo CD tin cậy
```

Public key và SSH host key là hai loại khóa khác nhau. Public key của client cho phép server xác thực Argo CD; host key giúp client xác thực server.

Mẫu repository Secret:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-git-ssh
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: git@github.com:example-org/catalog-deploy.git
  sshPrivateKey: |
    REPLACE_WITH_SUPPORTED_SSH_PRIVATE_KEY
```

Khi cấp key thật, giữ đúng định dạng và xuống dòng; dùng thuật toán/định dạng được phiên bản Argo CD và Git server hỗ trợ. Nếu key cần cơ chế giải mã hoặc tương tác đặc biệt, phải kiểm tra khả năng hỗ trợ trước khi chọn cho automation.

Trên GitHub, deploy key gắn public key trực tiếp với một repository; có thể dùng mô hình chỉ đọc khi chỉ cần lấy cấu hình. Private key phải được quản lý tại bên sử dụng. [Managing Deploy Keys](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys).

Với server dùng cổng SSH không tiêu chuẩn, dùng URL thể hiện cổng rõ ràng, chẳng hạn:

```text
ssh://git@git.example.com:2222/platform/catalog-deploy.git
```

Dạng scp `git@host:path` không có vị trí biểu diễn port như URL trên. Phải chọn URL phù hợp với kết nối thực tế.

## 6. GitHub App: quyền theo installation thay vì một mật khẩu cá nhân

Argo CD có thể sử dụng GitHub App cho repository trên GitHub.com hoặc GitHub Enterprise khi cấu hình được hỗ trợ. Quyền tối thiểu được tài liệu Argo CD nêu cho việc đọc Git là `Contents: Read-only`; App còn phải được cài với quyền truy cập repository cần dùng. [GitHub App Credential](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

Những thành phần cần phân biệt:

| Thành phần | Ý nghĩa |
| --- | --- |
| App ID | Định danh GitHub App |
| Installation ID | Định danh một lần cài App trên tài khoản/tổ chức |
| Private key của App | Cho phép xác thực với tư cách App để lấy credential phù hợp |
| Installation access token | Token dùng với quyền và repository của installation |

GitHub hỗ trợ dùng installation access token cho Git qua HTTP và token có thời hạn. Argo CD tích hợp phương thức App để thực hiện luồng xác thực phù hợp; private key của App vẫn là bí mật cần quản lý. [Authentication as a GitHub App installation](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation).

Mẫu Secret:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-github-app
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: https://github.com/example-org/catalog-deploy.git
  githubAppID: "123456"
  githubAppInstallationID: "7890123"
  githubAppPrivateKey: |
    REPLACE_WITH_GITHUB_APP_PRIVATE_KEY
```

Các ID chỉ để minh họa định dạng, không dùng để kết nối thật. Khóa App khác SSH private key của deploy key; không thay chúng cho nhau vì cùng là chuỗi PEM/key.

Với GitHub Enterprise, có thể cần thêm base API URL đúng, ví dụ field:

```yaml
githubAppEnterpriseBaseUrl: https://ghe.example.com/api/v3
```

Địa chỉ API khác với URL repository. Kiểm tra phiên bản, provider và cấu hình proxy/CA nếu enterprise dùng hạ tầng nội bộ. [Các field GitHub App theo khai báo](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/).

Một App tạo thành công nhưng chưa cài cho repository hoặc chưa được cấp đúng quyền vẫn không đọc source được. App ID, installation và private key phải thuộc cùng cấu hình hợp lệ.

## 7. Trust TLS và SSH host key không được thay bằng credential

| Giao thức | Danh tính server được kiểm tra bằng | Credential client giải quyết việc gì? |
| --- | --- | --- |
| HTTPS | Chứng chỉ và CA/hostname | Quyền đọc repository |
| SSH | Known hosts và host key | Quyền client sử dụng private key để đọc repo |

Nếu HTTPS báo chứng chỉ không được tin cậy, thay token khác chưa chắc giúp được. Nếu SSH báo host key không được chấp nhận, tạo lại client key cũng chưa giải quyết đúng vấn đề.

Argo CD có các cấu hình trust tương ứng, như cấu hình CA cho Git qua HTTPS và dữ liệu SSH known hosts. Với CA nội bộ hoặc host key mới, lấy thông tin từ nguồn được xác minh của tổ chức/provider rồi cập nhật qua quy trình quản lý.

Không coi kết quả thu thập host key từ một kết nối mạng bất kỳ là bằng chứng tự xác thực. Cần đối chiếu danh tính mong muốn trước khi tin cậy.

Bỏ kiểm tra TLS hoặc SSH host key có thể làm lệnh kết nối qua được nhưng làm mất bảo đảm về danh tính server. Trong vận hành, xử lý đúng trust của nguồn thay vì biến ngoại lệ chẩn đoán thành cấu hình lâu dài.

## 8. Credential templates cho nhiều repository

Khi nhiều repository dùng cùng một credential, có thể dùng Secret kiểu `repo-creds` với URL prefix thay vì chép bí mật vào từng bản ghi:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: example-org-git-credentials
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repo-creds
type: Opaque
stringData:
  type: git
  url: https://github.com/example-org/
  username: REPLACE_WITH_PROVIDER_USERNAME
  password: REPLACE_WITH_SCOPED_TOKEN
```

Prefix cần khớp URL repository. Repository đã cấu hình credential riêng sẽ không mặc nhiên được template ghi đè; khi có nhiều prefix phù hợp, cấu hình khớp cụ thể hơn có thể được chọn. [Credential templates](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

Ví dụ, template HTTPS không tự khớp URL SSH `git@github.com:...`. Trước khi chẩn đoán token, kiểm tra Argo CD thực sự đang chọn credential nào theo URL và cấu hình hiện có.

Prefix quá rộng cũng có thể chia sẻ cùng credential cho nhiều nguồn ngoài dự định. Phạm vi của credential ở provider vẫn cần giới hạn phù hợp; prefix không tự cấp quyền Git mới.

## 9. Kiểm tra kết nối và luồng render

Sau khi credential được cấp qua quy trình của bạn, kiểm tra kết nối trong khu vực quản lý repository của UI hoặc CLI:

```bash
argocd repo list
```

Khi có Application dùng nguồn đó:

```bash
argocd app get catalog-dev --refresh
argocd app manifests catalog-dev
```

Nếu cần cập nhật lại cả target manifests cache khi điều tra, có thể dùng hard refresh theo mục đích. Refresh không trực tiếp là yêu cầu sync, nhưng Application có auto-sync vẫn có thể tiếp tục triển khai khi phát hiện thay đổi theo policy.

Kết quả kiểm tra tốt cần chứng minh nhiều hơn một nhãn kết nối:

- Argo CD đọc được đúng repository.
- Revision và path được resolve đúng.
- Manifest được render với các dependency cần thiết.
- Credential đang dùng có phạm vi và vòng đời đúng mong muốn.

Repository chính đọc được không chứng minh Git submodule, Kustomize remote base hoặc Helm dependency cũng truy cập được. Các nguồn phụ có quy tắc credential và trust riêng cần được kiểm tra theo công cụ tương ứng.

Không cần xuất toàn bộ Secret để chứng minh kết nối thành công. Kiểm tra tên, label, URL và trạng thái bằng cách không đưa giá trị bí mật vào kết quả chia sẻ.

## 10. Chẩn đoán theo lớp lỗi

| Triệu chứng | Kiểm tra trước |
| --- | --- |
| DNS hoặc timeout | Endpoint và mạng từ Argo CD, proxy/firewall |
| TLS certificate error | CA, hostname, certificate chain và trust |
| SSH host key error | Known hosts và danh tính server đã xác minh |
| Authentication required/failed | Phương thức và credential thực sự được chọn |
| Permission denied/repository not found | Tập repo và quyền của token/key/installation; provider có thể che sự tồn tại repo |
| GitHub App lỗi | App ID, installation, key, quyền Contents, repository được cài và Enterprise API URL |
| Credential template không áp dụng | Prefix, giao thức URL và credential riêng đang có |
| Redirect khi lấy Git | URL clone và hậu tố `.git` khi provider yêu cầu |
| Repo đọc được nhưng render lỗi nguồn phụ | Credential/trust cho submodule, remote base hoặc dependency |
| Source đọc được nhưng sync Forbidden | Chuyển sang kiểm tra project và quyền Kubernetes |

Một số Git host, như GitLab trong cấu hình liên quan, có thể yêu cầu hậu tố `.git`; Argo CD không tự đi theo mọi HTTP redirect của URL repository. [Lưu ý về URL repository](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

Đừng kết luận token hết hạn chỉ từ một lỗi chung. Ghi nhận thời điểm, URL đã che thông tin nhạy cảm, phương thức và thông báo lỗi để xác định đúng lớp.

## 11. Luân chuyển và thu hồi credential

Một quy trình luân chuyển nên có:

1. Xác định repository và Application dùng credential hiện tại.
2. Cấp credential mới có quyền phù hợp.
3. Cập nhật nguồn Secret được quản lý.
4. Kiểm tra kết nối và việc lấy/render source bằng cấu hình mới.
5. Thu hồi credential cũ sau khi đã xác nhận chuyển đổi thành công.
6. Ghi nhận người sở hữu, hạn dùng và lần kiểm tra tiếp theo theo quy trình vận hành.

Với PAT, thay đổi quyền tài khoản có thể ảnh hưởng tích hợp. Với SSH, quản lý cả public key ở provider và private key phía Argo CD. Với GitHub App, quản lý installation/repository access, private key và khả năng lấy token mới.

Nếu credential được sinh bởi hệ thống bí mật hoặc một controller khác, cập nhật ở nguồn đó. Sửa trực tiếp Secret rồi để controller ghi lại giá trị cũ sẽ làm việc khắc phục không bền vững.

Quyền đọc repository có thể ảnh hưởng tới dữ liệu cấu hình nhạy cảm. Đồng thời, quyền ghi vào repository được Argo CD tin cậy có thể tác động đến tài nguyên triển khai. Cần quản lý cả hai phía của quan hệ tin cậy. [Git repositories và bảo mật Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/).

## 12. Bài tập chọn và kiểm chứng phương thức

Một đội có ba tình huống:

1. Một repository lab trên Git provider chỉ cho HTTPS token.
2. Một repository nội bộ có SSH, CA/host key được đội hạ tầng quản lý.
3. Nhiều repository GitHub của tổ chức muốn tích hợp không gắn lâu dài với PAT của một cá nhân.

Hãy đề xuất cho từng tình huống:

- Credential nào được cấp và ai sở hữu?
- URL source có dạng nào?
- Trust server cần chuẩn bị ra sao?
- Quyền đọc repository và hạn dùng/luân chuyển được xác định thế nào?
- Kiểm tra gì để chứng minh repo-server đọc và render được source?

Sau đó giải thích vì sao “clone được trên laptop” chưa đủ, vì sao token/key không thay thế CA/known hosts và vì sao một GitHub App chưa cài đúng repository vẫn không có quyền đọc.

Hoàn thành bài khi bạn tách được **kết nối mạng, trust server, danh tính client và quyền repository**, rồi cấu hình đúng phương thức HTTPS/SSH/GitHub App được môi trường hỗ trợ. Đây là cơ sở để nguồn GitOps truy cập được và có vòng đời credential rõ ràng.