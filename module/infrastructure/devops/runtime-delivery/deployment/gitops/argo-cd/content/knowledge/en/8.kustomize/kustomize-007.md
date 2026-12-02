# Quản lý remote base cùng quyền truy cập nguồn phụ thuộc

Một Application có thể clone repository cấu hình thành công nhưng vẫn không tạo được manifests. Với Kustomize, nguyên nhân có thể nằm ở remote base: quá trình build cần tải thêm cấu hình từ repository khác, bằng mạng, thông tin xác thực và công cụ của môi trường repo-server.

Remote base cần được quản lý như một dependency triển khai. Bài học tập trung vào cách khai báo nguồn, khóa revision, xác định identity thực sự được dùng và chọn phương án phù hợp khi dependency yêu cầu credential riêng.

Ví dụ dùng hai repository Git và một ConfigMap. Các URL, tên ref và credential đều là dữ liệu minh họa; không cần workload đang chạy để kiểm tra cấu trúc và kết quả render.

## 1. Remote base nằm trong bước render

Luồng đơn giản:

~~~mermaid
flowchart LR
    A["Application trỏ repository cấu hình"] --> B["Repo-server lấy revision cấu hình"]
    B --> C["Kustomize đọc overlay"]
    C --> D["Tải remote base ở repository khác"]
    D --> E["Kết hợp resource và patch"]
    E --> F["Desired manifests"]
    F --> G["Argo CD so sánh với cluster"]
~~~

Kết nối thành công đến repository chính mới xác nhận một phần của đường đi. Kustomize còn có thể gặp lỗi khi tải base, chọn ref, tìm thư mục hoặc xử lý dependency lồng bên trong base.

Remote base không phải một Application khác được Argo CD sync trước. Nó cung cấp tài liệu đầu vào cho lần build của Application đang xét.

Cần phân biệt:

| Nguồn hoặc dependency | Ai truy cập? | Thời điểm |
| --- | --- | --- |
| Repository chính của Application | Thành phần lấy và render nguồn của Argo CD | Khi chuẩn bị nguồn |
| Remote base Git | Kustomize/Git trong môi trường render | Khi build |
| Container image | Kubelet/container runtime qua cấu hình workload | Khi chạy Pod |
| API dịch vụ bên ngoài | Ứng dụng hoặc Job | Khi workload hoạt động |

`imagePullSecret` của Pod không tự cấp quyền tải remote base cho repo-server. Tương tự, quyền kubeconfig vào cluster không thay thế quyền đọc Git.

## 2. Đọc đúng URL repository, thư mục và ref

Một tham chiếu Git remote base có dạng:

~~~yaml
resources:
  - 'https://git.example.com/platform/k8s-bases.git//apps/orders/base?ref=v1.4.2'
~~~

Trong ví dụ:

- `https://git.example.com/platform/k8s-bases.git` là URL Git repository.
- `//apps/orders/base` chọn thư mục Kustomization bên trong repository.
- `ref=v1.4.2` chọn ref Git dùng để lấy nội dung.

Kustomize hỗ trợ remote directory qua URL Git HTTPS hoặc SSH với thư mục và query phù hợp. `ref` có thể là branch, tag hoặc full commit hash mà Git server cho phép fetch; short hash không được hỗ trợ trong cú pháp remote ref được tài liệu mô tả. Xem [Kustomize remote targets](https://github.com/kubernetes-sigs/kustomize/blob/master/examples/remoteBuild.md).

Đường dẫn có `//` sau repository khác với hai dấu gạch chéo trong `https://`. Nếu đặt sai ranh giới, Kustomize có thể hiểu nhầm thư mục là một phần repository hoặc không tìm thấy Kustomization.

Đặt URL trong dấu nháy giúp thể hiện rõ một chuỗi YAML, nhất là khi thêm query như `&submodules=false`. Việc quote URL không mã hóa credential và không làm nguồn trở nên đáng tin cậy hơn.

Bài này xét remote base Git. Một URL trả về file YAML trực tiếp có cơ chế tải và điều kiện truy cập khác; không suy ra mọi URL HTTP đều sử dụng cùng quy trình clone và credential.

## 3. Khóa revision của dependency riêng với revision Application

Giả sử Application dùng:

~~~yaml
source:
  repoURL: https://git.example.com/teams/orders/runtime-config.git
  targetRevision: main
  path: environments/dev
~~~

Còn Kustomization bên trong dùng remote base `?ref=main`. Có hai branch khác nhau, ở hai repository khác nhau. Chúng không tự đồng bộ commit hoặc được Argo CD biến thành một revision chung.

Ngay cả khi Application khóa repository chính vào một commit, remote base vẫn có thể đổi nếu nó theo branch thay đổi được. Muốn tái tạo lần render, cần ghi lại revision của mọi đầu vào có thể ảnh hưởng.

Dạng khóa theo commit:

~~~yaml
resources:
  - 'https://git.example.com/platform/k8s-bases.git//apps/orders/base?ref=REPLACE_WITH_FULL_BASE_COMMIT_SHA'
~~~

Đây là mẫu có placeholder. Thay bằng full commit SHA đã xác minh trong repository base trước khi build. Không dùng chuỗi viết tắt chỉ vì nó phân biệt được commit trên máy cá nhân.

| Lựa chọn ref | Hệ quả vận hành |
| --- | --- |
| Branch | Có thể nhận nội dung mới mà không sửa tham chiếu trong overlay |
| Tag | Dễ liên hệ với bản phát hành; cần chính sách tránh di chuyển tag |
| Full commit | Chỉ rõ nội dung Git; vẫn cần repository và commit còn fetch được |

Pin commit không tự chứng minh nguồn được review hoặc người phát hành đáng tin. Nó giúp giữ định danh nội dung khi dependency đã được lựa chọn.

Nếu base đó tiếp tục tham chiếu một remote base theo branch, chuỗi dependency vẫn chưa được khóa toàn bộ. Cần đi theo đồ thị tham chiếu đến các đầu vào thực sự.

## 4. Ví dụ hai repository tự chứa

Repository base:

~~~text
k8s-bases/
└── apps/
    └── orders/
        └── base/
            ├── kustomization.yaml
            └── configmap.yaml
~~~

`apps/orders/base/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
~~~

`apps/orders/base/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime
data:
  LOG_LEVEL: info
  AUDIT_ENABLED: "false"
~~~

Repository cấu hình Application:

~~~text
runtime-config/
├── environments/
│   └── dev/
│       ├── kustomization.yaml
│       └── patch-environment.yaml
└── applications/
    └── orders-dev.yaml
~~~

`environments/dev/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - 'https://git.example.com/platform/k8s-bases.git//apps/orders/base?ref=REPLACE_WITH_FULL_BASE_COMMIT_SHA'

namespace: orders-dev

patches:
  - path: patch-environment.yaml
    target:
      version: v1
      kind: ConfigMap
      name: orders-runtime
~~~

`environments/dev/patch-environment.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime
data:
  LOG_LEVEL: debug
  ENVIRONMENT: dev
~~~

Kết quả mong muốn là ConfigMap `orders-runtime` trong `orders-dev`, có `LOG_LEVEL: debug`, `ENVIRONMENT: dev` và vẫn giữ `AUDIT_ENABLED: "false"` từ base.

Repository chính chỉ lưu khác biệt môi trường và tham chiếu dependency. Nó không tự chứa toàn bộ dữ liệu để build khi nguồn base không truy cập được.

## 5. Application và credential của repository chính

Application mẫu:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: https://git.example.com/teams/orders/runtime-config.git
    targetRevision: main
    path: environments/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
~~~

Ví dụ chưa bật auto-sync. Namespace đích cần được chuẩn bị, project phải cho phép nguồn, đích và ConfigMap.

Với repository chính private qua HTTPS, Secret có thể có cấu trúc:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-runtime-config
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: https://git.example.com/teams/orders/runtime-config.git
  username: orders-config-reader
  password: REPLACE_WITH_READ_ONLY_TOKEN
~~~

Secret chỉ chứa placeholder minh họa. Token thật cần được cấp và quản lý bằng cơ chế bí mật của môi trường, không commit dạng rõ. Identity `orders-config-reader` trong ví dụ được dự kiến đọc repository chính và repository base đã được cho phép ở phía Git provider.

Điều quan trọng là **credential được chọn cho repository Application**, không phải tên Kubernetes Secret của một repository bất kỳ. Một Secret lưu riêng cho base chưa tạo ra cơ chế tự chuyển identity trong bước Kustomize tải dependency.

## 6. Hiểu giới hạn credential kế thừa

Theo tài liệu Argo CD, private remote base dùng HTTPS username/password hoặc SSH private key có thể kế thừa thông tin xác thực từ repository của Application. Cách này hoạt động khi remote base dùng cùng credential hoặc private key phù hợp. Nó không tự lấy credential khác của những repository mà Argo CD đã biết. Xem [Private Remote Bases](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#private-remote-bases).

Ma trận để suy luận:

| Repository chính và base | Điều cần kiểm tra |
| --- | --- |
| Cả hai public | Mạng, trust, URL, ref và khả năng build |
| Chính private, base private dùng cùng identity | Identity đó có quyền đọc cả hai repository và cơ chế kế thừa phù hợp không |
| Chính private, base private cần identity khác | Không kỳ vọng Argo CD tự chọn Secret riêng của base |
| Chính public không cấu hình credential, base private | Không có identity hợp lệ để kế thừa chỉ từ kết nối public |
| Base tiếp tục dùng dependency private khác | Quyền và cơ chế truy cập cần đáp ứng cả chuỗi phụ thuộc |

Cùng host không có nghĩa cùng quyền. Một token hoặc deploy key được cấp cho repository A có thể không được phép đọc B. Cùng tên người dùng cũng không chứng minh cùng credential hoặc scope.

Nếu đang dùng loại xác thực khác như ứng dụng tích hợp của Git provider, workload identity hay client certificate, cần kiểm tra hỗ trợ remote-base của phiên bản và đường tải thực tế. Không suy rộng mô tả username/password hoặc SSH key thành bảo đảm cho mọi loại credential.

Credential template có thể giúp Argo CD chọn credential cho repository chính. Nó không biến toàn bộ Secret repository trong cluster thành một kho credential để Kustomize tự tra theo từng dependency.

## 7. Quyền Git, trust, mạng và quyền triển khai là các lớp riêng

Một lần tải base thành công cần nhiều điều kiện cùng đúng:

1. Repo-server phân giải và kết nối được Git host.
2. Client tin cậy server TLS hoặc SSH host key.
3. Credential xác thực thành công.
4. Git provider cho identity đọc repository và ref cần lấy.
5. Kustomize tìm được thư mục và build hợp lệ.

Kubernetes RBAC và AppProject liên quan bước triển khai sau đó; chúng không cấp quyền đọc Git.

Với HTTPS dùng CA riêng, cần cấu hình trust phù hợp trong Argo CD. CA repository được quản lý qua `argocd-tls-certs-cm`. Với SSH, known host keys được quản lý qua `argocd-ssh-known-hosts-cm`. Xem [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

Không thay lỗi CA bằng cách tăng scope token. Không thay lỗi quyền repository bằng việc tắt kiểm tra TLS. Khi có custom tooling hoặc cách tải dependency riêng, cần xác nhận nó thật sự sử dụng trust store đã cấu hình.

Mạng của laptop khác mạng repo-server. Proxy, DNS, firewall hoặc NetworkPolicy có thể cho phép repository chính nhưng chặn host của base. Nếu base dùng dependency ở host thứ ba, cần đưa host đó vào sơ đồ phụ thuộc thay vì chỉ kiểm tra hai URL đầu tiên.

Khi Git host đổi chứng thư hoặc SSH key, xử lý xác minh và cập nhật trust theo nguồn đáng tin cậy. Không tự động tin mọi key vừa quan sát từ mạng chỉ để build thành công.

## 8. Repository allow-list không phải bộ lọc toàn chuỗi dependency

Tài liệu security của Argo CD nêu repository allow-list chỉ giới hạn repository ban đầu được clone. Các khả năng của Kustomize như remote base có thể theo thêm repository khác ngoài danh sách đó. Xem [Remote bases and Helm chart dependencies](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#remote-bases-and-helm-chart-dependencies).

Hệ quả: người có quyền sửa một repository được tin cậy có thể thay tham chiếu dependency và làm thay đổi tài nguyên được render. Vì vậy, khi review một pull request, URL remote base và ref cũng là nội dung triển khai cần kiểm tra.

Không diễn giải `sourceRepos` như một allow-list tự động cho mọi Git URL được Kustomize tải tiếp. Nó vẫn có vai trò ở nguồn Application, nhưng không thay thế các biện pháp quản lý dependency.

Một thiết kế có thể kết hợp:

- Giới hạn người sửa tham chiếu nguồn và yêu cầu review phù hợp.
- Pin ref đã được chấp nhận và giữ hồ sơ nguồn gốc.
- Dùng quyền Git đọc đúng những repository cần thiết.
- Quản lý egress của môi trường render theo kiến trúc.
- Dùng nguồn mirror hoặc nội dung đã vendor khi cần tách ranh giới quyền.

Credential kế thừa cũng là lý do cần xem xét kỹ nguồn dependency. Không đưa token vào URL trong `resources`; URL có thể xuất hiện trong Git, log lỗi và lịch sử thao tác.

## 9. Khi dependency thật sự cần credential khác

Nếu repository chính và base thuộc hai miền quyền không thể dùng cùng identity, hãy thay đổi cách cung cấp dependency thay vì chỉ thêm Secret của base rồi lặp lại sync.

Các phương án:

| Phương án | Lợi ích | Công việc phải quản lý |
| --- | --- | --- |
| Identity đọc một tập repository đã xác định | Giữ remote base trực tiếp nếu cơ chế kế thừa phù hợp | Scope, thu hồi và phạm vi tin cậy |
| Vendor base vào repository cấu hình | Build không cần credential Git thứ hai | Quy trình cập nhật và truy vết upstream |
| Mirror base vào nguồn nội bộ phù hợp | Giữ nguồn phân phối chủ động | Đồng bộ mirror, quyền và ref |
| CI lấy từng nguồn bằng credential riêng rồi xuất đầu vào đã kiểm chứng | Tách việc lấy dependency khỏi repo-server | Artifact, provenance và quy trình promotion |

Đây là các lựa chọn kiến trúc, không phải tính năng tự động mà một Secret có thể bật. Chọn theo ranh giới tổ chức và yêu cầu vận hành.

Một pipeline CI có thể được cấp hai identity riêng để chuẩn bị gói cấu hình. Việc đó không có nghĩa nên đưa cả hai credential thành biến môi trường chung cho mọi Application trong repo-server.

Không cần cấp token quản trị rộng toàn tổ chức chỉ để tránh lỗi auth của một base. Nếu giải pháp dùng chung identity, ghi rõ tập repository mà identity đó được đọc và kiểm tra provider thực thi đúng scope.

## 10. Vendor dependency nhưng vẫn giữ truy vết

Một cấu trúc vendor:

~~~text
runtime-config/
├── vendor/
│   └── orders-base/
│       ├── kustomization.yaml
│       ├── configmap.yaml
│       └── upstream-metadata.yaml
└── environments/
    └── dev/
        ├── kustomization.yaml
        └── patch-environment.yaml
~~~

Overlay chuyển sang:

~~~yaml
resources:
  - ../../vendor/orders-base
~~~

`upstream-metadata.yaml` có thể lưu dữ liệu quy trình, chẳng hạn:

~~~yaml
upstreamRepository: https://git.example.com/platform/k8s-bases.git
upstreamPath: apps/orders/base
upstreamCommit: REPLACE_WITH_VERIFIED_COMMIT
importedFor: orders
~~~

File metadata này không phải Kubernetes resource và không được đưa vào `resources` của Kustomization. Nó phục vụ cập nhật, review và truy vết.

Quy trình cập nhật nên lấy revision upstream cụ thể, so sánh nội dung, build các overlay sử dụng rồi review thay đổi. Tránh sửa âm thầm bản vendor mà không ghi nhận phần khác upstream.

Vendor base không bảo đảm build hoàn toàn offline. Nếu nội dung đã vendor vẫn chứa remote resource, component từ xa, submodule hoặc plugin gọi mạng, cần xử lý các dependency đó. Kiểm tra đồ thị đầu vào thay vì chỉ thấy thư mục `vendor`.

## 11. Kiểm tra dependency ngoài cache và môi trường cá nhân

Build local:

~~~powershell
kustomize version
kustomize build ./environments/dev
~~~

Nếu dùng Kustomize nhúng trong kubectl:

~~~powershell
kubectl version --client
kubectl kustomize ./environments/dev
~~~

Build remote có thể truy cập mạng ngay cả khi chưa apply lên cluster. Nó cũng có thể sử dụng credential helper, SSH agent, known_hosts và proxy của máy cá nhân. Kết quả thành công ở laptop chưa chứng minh môi trường repo-server có cùng điều kiện.

Có thể kiểm tra ref đã công bố trong một môi trường được phép truy cập:

~~~powershell
git ls-remote https://git.example.com/platform/k8s-bases.git 'refs/heads/main' 'refs/tags/v1.4.2' 'refs/tags/v1.4.2^{}'
~~~

Với annotated tag, cần phân biệt tag object và commit mà tag trỏ đến. Lấy full commit đã xác minh để pin, không chọn ngẫu nhiên dòng hash đầu tiên của output.

Lệnh Git trên chỉ kiểm tra theo identity và môi trường nơi lệnh chạy. Nó không kiểm tra patch trong overlay hoặc kết quả Kubernetes manifests.

Khi kiểm tra xoay vòng credential hay khôi phục sau sự cố, cần một lần đọc nguồn mới có bằng chứng. Cache đang chứa manifests cũ có thể làm một lần xem kết quả trông bình thường dù quyền fetch mới đã hỏng. Không xóa cache diện rộng như bước mặc định; dùng cơ chế refresh phù hợp với Application và theo dõi kết quả.

## 12. Đọc kết quả từ Argo CD theo từng lớp

Các lệnh tham khảo:

~~~powershell
argocd repo list
argocd app get orders-dev
argocd app get orders-dev --hard-refresh
argocd app manifests orders-dev
argocd app diff orders-dev
~~~

Tách các kết luận:

- Repository chính kết nối được: chưa xác nhận remote base đọc được.
- Không còn lỗi sinh manifest: cần kiểm tra nội dung desired có đúng không.
- Desired manifests đúng: chưa xác nhận live đã sync.
- Sync thành công: cần đánh giá resource và chức năng ứng dụng theo mục tiêu vận hành.

Trên Application bật auto-sync, refresh phát hiện thay đổi có thể dẫn đến sync theo chính sách hiện có. Dùng Application thử nghiệm chưa bật auto-sync khi chỉ muốn kiểm tra dependency.

Nếu có lỗi, đọc thông báo cụ thể của bước manifest generation. Một lỗi auth hoặc checkout base thường xảy ra trước khi có một bộ desired manifests mới hợp lệ. Tăng quyền apply trong Kubernetes không giải quyết được lỗi tải Git.

Đối với lỗi render, không bật `allowEmpty` hay force sync như cách xử lý chung. Mục tiêu là khôi phục đầu vào đúng để Argo CD tạo được bộ tài nguyên mong muốn.

Thông tin nên ghi nhận gồm Application, source revision, URL/ref dependency, thời điểm, công cụ và lỗi đã loại bỏ dữ liệu nhạy cảm. Không đính kèm token, private key hoặc toàn bộ repository Secret.

## 13. Phân loại lỗi remote base

| Lỗi hoặc quan sát | Khả năng cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Main repository kết nối được, build báo auth với base | Credential kế thừa không có quyền hoặc base cần identity khác | Xác định identity của repository chính và quyền provider |
| Đã thêm Secret riêng cho base nhưng vẫn lỗi | Giả định tự chọn credential theo dependency | Đối chiếu giới hạn tích hợp, chọn cách cung cấp dependency phù hợp |
| Repository not found | URL sai, thiếu quyền hoặc provider che repository private | Kiểm tra bằng identity dự kiến, không chỉ từ tài khoản cá nhân |
| Ref không fetch được | Sai ref, short hash hoặc commit không còn truy cập được | Xác minh full ref/commit và khả năng fetch của server |
| Không tìm thấy Kustomization | Sai đường dẫn sau `//` hoặc nội dung ref khác dự kiến | Xem cấu trúc tại đúng revision |
| x509 hoặc certificate lỗi | CA, hostname hoặc trust chain | Cập nhật trust đúng host và xác minh chứng thư |
| Host key verification failed | Known host thiếu hoặc key thay đổi | Xác minh host key rồi cập nhật nguồn trust |
| Permission denied publickey | SSH identity hoặc quyền repository | Kiểm tra key được kế thừa và quyền read |
| Timeout | DNS, mạng, proxy, Git server hoặc giới hạn thời gian | Xác định giai đoạn chậm trước khi đổi timeout |
| Build chỉ chạy ở laptop | Môi trường cá nhân có agent/helper/quyền khác | So sánh môi trường render thực tế |
| Root và base đúng nhưng vẫn lỗi ở URL khác | Dependency lồng hoặc submodule | Mở rộng sơ đồ nguồn và kiểm tra quyền ở tầng đó |
| Desired đổi dù root commit không đổi | Có ref dependency thay đổi được hoặc đầu vào ngoài | Kiểm tra chuỗi revision, pin và build lại có truy vết |

Kustomize có query điều khiển fetch như timeout và submodules theo phiên bản. Chỉ đổi timeout sau khi hiểu nơi đang chờ; giới hạn của Kustomize và timeout của quá trình render Argo CD là những lớp khác nhau.

Không giả định token mới tự sửa trust, hoặc CA mới tự cấp quyền. Giữ kết quả kiểm tra theo từng lớp giúp tránh thay nhiều cấu hình mà không biết yếu tố nào thực sự giải quyết lỗi.

## 14. Cập nhật, rollback và xoay vòng quyền dependency

**Cập nhật base:** đổi ref trong repository cấu hình bằng một thay đổi có thể review. Build mọi overlay dùng ref đó, xem resource thêm/xóa và các field đổi giá trị. Khi chấp nhận, triển khai theo chính sách của môi trường.

**Rollback:** đưa tham chiếu và các patch liên quan về bộ đầu vào đã biết. Nếu chỉ đổi base ref mà patch đã được sửa theo schema mới, tổ hợp cũ có thể không build được. Giữ bộ reference và cấu hình tương thích cùng nhau.

**Xoay vòng credential:** lập danh sách Application và dependency đang dùng identity cũ, cấp credential mới với scope cần thiết, cập nhật nguồn Secret có thẩm quyền rồi kiểm tra một lần fetch mới. Chỉ thu hồi credential cũ sau khi xác nhận đường đi theo quy trình.

**Thay đổi quyền của base:** trước khi chuyển repository từ public sang private hoặc đổi nhóm sở hữu, kiểm tra những Application phụ thuộc. Một thay đổi access ở Git có thể làm nhiều lần render thất bại dù các repository Application không đổi.

**Giữ nguồn cũ:** pin commit không giúp rollback nếu repository đã bị xóa hoặc commit không còn fetch được. Chính sách mirror, lưu giữ và backup cần phù hợp thời gian giữ bản triển khai.

Những thao tác trên thuộc quản lý dependency và quyền truy cập. Chúng không đòi hỏi xóa workload đang chạy chỉ để chứng minh rằng một base có thể tải lại.

## 15. Bài thực hành có kiểm soát

Chuẩn bị hai repository thử nghiệm đúng cấu trúc của bài. Dùng ConfigMap để tránh phụ thuộc image và ứng dụng bên ngoài.

Thực hiện lần lượt:

1. Commit base, ghi nhận full commit SHA và thay placeholder trong overlay.
2. Build overlay dev, kiểm tra ba giá trị data cùng namespace.
3. Tạo Application thử nghiệm trỏ repository cấu hình, chưa bật auto-sync.
4. Kiểm tra manifests do Argo CD tạo và đối chiếu với local.
5. Tạo commit mới ở base nhưng chưa đổi ref trong overlay; chứng minh đầu vào đã pin vẫn chọn nội dung cũ.
6. Cập nhật ref qua một thay đổi có review và quan sát diff.
7. Nếu thử private base, dùng identity read được đúng hai repository theo kế hoạch.
8. Ghi lại phương án nếu base bắt buộc dùng credential riêng không phù hợp cơ chế kế thừa.

Có thể thử một lỗi không tác động quyền thật bằng cách đặt sai path của base ở nhánh thử nghiệm, quan sát lỗi rồi khôi phục. Nếu cần thử lỗi quyền, chỉ dùng identity và repository lab dành riêng, không thu hồi credential của hệ thống đang sử dụng.

Bạn cần giải thích được:

- Vì sao `repo list` thành công chưa chứng minh remote base hợp lệ?
- Credential nào được kỳ vọng dùng để tải base?
- Vì sao thêm một repository Secret khác chưa chắc sửa được lỗi?
- Root commit và base commit đóng vai trò gì?
- Repository allow-list bảo vệ phạm vi nào?
- Khi nào vendor hoặc mirror phù hợp hơn tải remote trực tiếp?

Mẫu hồ sơ dependency:

~~~text
Application:
Primary repository/revision/path:
Remote base repository/path:
Pinned full commit:
Nested dependencies:
Credential identity and owner:
Provider read scope:
TLS/SSH trust source:
Repo-server network path:
Kustomize version:
Fetch and render validation:
Update/rollback procedure:
~~~

Bài học hoàn thành khi bạn truy vết được toàn bộ nguồn dùng để render, xác định đúng quyền truy cập của môi trường repo-server và tái tạo được kết quả từ bộ revision đã ghi nhận.
